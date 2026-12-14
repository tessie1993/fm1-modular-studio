#!/usr/bin/env bash
set -euo pipefail

ROOT="${FM1_STUDIO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
mkdir -p "$HOME/.local/bin" "$HOME/.jieli" "$HOME/.local/share/Rack2"

# Ensure ~/.bashrc works in non-interactive shells (per Antigravity env-setup skill)
sed -i '/case \$- in/,/esac/d' "$HOME/.bashrc" 2>/dev/null || true

persist_env() {
  local line="$1"
  grep -qxF "$line" "$HOME/.bashrc" 2>/dev/null || echo "$line" >> "$HOME/.bashrc"
}

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/cargo/bin:$PATH"
persist_env 'export PATH="$HOME/.local/bin:$HOME/.cargo/bin:/opt/cargo/bin:$PATH"'
persist_env "export FM1_STUDIO_ROOT=\"$ROOT\""
persist_env 'export JIELI_TOOLCHAIN="$HOME/.jieli/toolchain"'
persist_env 'export AC79_SDK="$HOME/fw-AC79_AIoT_SDK"'
persist_env "export RACK_DIR=\"$ROOT/vendor/vcv/Rack-SDK\""
persist_env 'export RACK_USER_DIR="$HOME/.local/share/Rack2"'
persist_env 'export FM1_STUDIO_URL="http://127.0.0.1:8765"'

# 1. System audio / MIDI / VCV Rack 2 / headless Xvfb+noVNC build dependencies
if command -v apt-get >/dev/null 2>&1; then
  SUDO=""
  if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then SUDO="sudo"; fi
  if ! dpkg -s cmake libasound2-dev ninja-build libjack-jackd2-dev novnc >/dev/null 2>&1; then
    $SUDO DEBIAN_FRONTEND=noninteractive apt-get update -qq
    $SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
      cmake ninja-build pkg-config clang lld unzip xz-utils \
      libasound2-dev libjack-jackd2-dev portaudio19-dev libsndfile1-dev \
      sox ffmpeg fluidsynth alsa-utils libusb-1.0-0-dev \
      libx11-dev libglu1-mesa-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev \
      zlib1g-dev libgtk2.0-dev libgtk-3-dev jq zstd libpulse-dev autoconf libtool \
      xvfb fluxbox x11vnc novnc websockify libgl1-mesa-dri \
      python3-dev build-essential curl git
  fi
fi

# 2. uv + google-colab-cli
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
if ! command -v colab >/dev/null 2>&1; then
  uv tool install google-colab-cli
fi

# 3. Python audio, MIDI, Web Studio & MCP SDK packages (including sounddevice for fm1-open-workbench MCP)
if ! python3 -c "import fastapi, uvicorn, mido, mcp, httpx, soundfile, sounddevice, nbformat" >/dev/null 2>&1; then
  python3 -m pip install -q --upgrade \
    mido python-rtmidi Pillow numpy scipy soundfile sounddevice \
    fastapi uvicorn websockets httpx mcp pydantic python-dotenv nbformat
fi

# 4. Playwright UI MCP server (Node)
if command -v npm >/dev/null 2>&1; then
  npm list -g @playwright/mcp >/dev/null 2>&1 || npm install -g @playwright/mcp >/dev/null 2>&1 || true
fi

# 5. Antigravity CLI (agy)
if ! command -v agy >/dev/null 2>&1; then
  curl -fsSL https://antigravity.google/cli/install.sh | bash || true
fi

# 6. GitKraken CLI (gk) with MCP support
if ! command -v gk >/dev/null 2>&1; then
  curl -fsSL https://github.com/gitkraken/gk-cli/releases/download/v3.1.77/gk_3.1.77_linux_amd64.zip -o /tmp/gk.zip
  unzip -qo /tmp/gk.zip -d /tmp/gk_extract
  install -m 755 /tmp/gk_extract/gk "$HOME/.local/bin/gk"
  rm -rf /tmp/gk.zip /tmp/gk_extract
fi

# 7. FM-1 Linux Emulator (fm1-emu v0.6.0)
if [ ! -x "$HOME/.local/bin/fm1-emu" ]; then
  curl -fsSL https://github.com/joakimeriksson/fm1-emu/releases/download/v0.6.0/fm1-emu-0.6.0-linux-x86_64.tar.gz -o /tmp/fm1-emu.tar.gz
  mkdir -p /tmp/fm1_emu_extract
  tar -xzf /tmp/fm1-emu.tar.gz -C /tmp/fm1_emu_extract
  find /tmp/fm1_emu_extract -maxdepth 3 -type f \( -name 'fm1-emu' -o -name 'fm1-live' \) -exec install -m 755 {} "$HOME/.local/bin/" \;
  rm -rf /tmp/fm1-emu.tar.gz /tmp/fm1_emu_extract
fi

# 8. JieLi pi32v2 Linux toolchain
if [ ! -e "$HOME/.jieli/toolchain" ]; then
  curl -fL --retry 3 https://pkgman.jieliapp.com/s/linux-toolchain | tar -xJ -C "$HOME/.jieli"
  TC="$(ls -d "$HOME/.jieli"/jieli-linux-toolchains-* | sort | tail -1)"
  ln -sfn "$(basename "$TC")" "$HOME/.jieli/toolchain"
fi

# 9. JieLi AC791N SDK
if [ ! -d "$HOME/fw-AC79_AIoT_SDK/.git" ]; then
  git clone --depth 1 --branch AC79NN_SDK_V1.2.1_2023-12-13 \
    https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK.git "$HOME/fw-AC79_AIoT_SDK" || echo "[warn] AC79 SDK clone skipped"
fi

# 10. Rust toolchain (rustc/cargo) + WASM target
if ! command -v cargo >/dev/null 2>&1; then
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
  export PATH="$HOME/.cargo/bin:$PATH"
fi
if command -v rustup >/dev/null 2>&1; then
  rustup target list --installed | grep -q '^wasm32-unknown-unknown$' || rustup target add wasm32-unknown-unknown
fi

# 11. Hydrate FM-1, VCV Rack 2 (incl. VCVRack/library), and FM/DSP vendor repositories
bash "$ROOT/scripts/fetch-vendor.sh"

# 12. Link VCV Rack 2 Linux binary + sync VCV Library token from Antigravity secrets (if set)
if [ -x "$ROOT/vendor/vcv/Rack2Pro/Rack" ]; then
  ln -sfn "$ROOT/vendor/vcv/Rack2Pro/Rack" "$HOME/.local/bin/vcv-rack"
elif [ -x "$ROOT/vendor/vcv/Rack2Free/Rack" ]; then
  ln -sfn "$ROOT/vendor/vcv/Rack2Free/Rack" "$HOME/.local/bin/vcv-rack"
fi
if [ -f "$ROOT/scripts/vcv_auth_sync.py" ]; then
  python3 "$ROOT/scripts/vcv_auth_sync.py" || true
fi

# 13. Build C++ modular DSP smoke target & default FM-1 modular firmware (.fwsc)
if [ -f "$ROOT/cpp/fm1-modules/CMakeLists.txt" ]; then
  cmake -S "$ROOT/cpp/fm1-modules" -B "$ROOT/cpp/fm1-modules/build" -G Ninja >/dev/null
  cmake --build "$ROOT/cpp/fm1-modules/build" >/dev/null
fi
if [ ! -f "$ROOT/build/FM1_MODULAR_RACK.fwsc" ] && [ -f "$ROOT/firmware/build_fm1_modular_rack.py" ]; then
  python3 "$ROOT/firmware/build_fm1_modular_rack.py" >/dev/null
fi

# 14. Graphify CLI + MCP server (knowledge graph navigation for Antigravity)
if ! command -v graphify-mcp >/dev/null 2>&1; then
  uv tool install --with mcp graphifyy >/dev/null 2>&1 || python3 -m pip install -q --upgrade graphifyy mcp
fi
if command -v graphify >/dev/null 2>&1; then
  if [ ! -f "$ROOT/graphify-out/graph.json" ]; then
    (cd "$ROOT" && graphify extract . --code-only --cargo --global --as fm1-modular-studio >/dev/null 2>&1 || true)
  fi
  mkdir -p "$HOME/.gemini/antigravity"
  python3 - "$HOME/.gemini/antigravity/mcp_config.json" "$HOME/.local/bin/graphify-mcp" "$ROOT/graphify-out/graph.json" <<'PY'
import json, sys
from pathlib import Path
cfg_path, bin_path, graph_path = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
data = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
servers = data.setdefault("mcpServers", {})
servers["graphify"] = {"command": bin_path, "args": [graph_path]}
cfg_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
PY
fi

echo "=== FM-1 Modular Studio environment ready ==="
