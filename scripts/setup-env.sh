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

COLAB_FAST=0
if [ "${1:-}" = "--colab-fast" ]; then COLAB_FAST=1; fi

# 1. System build / audio / headless VNC dependencies (Ubuntu 22.04 & 24.04 safe — no obsolete libgtk2.0-dev)
if command -v apt-get >/dev/null 2>&1; then
  SUDO=""
  if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then SUDO="sudo"; fi
  if [ "$COLAB_FAST" -eq 1 ]; then
    if ! command -v ninja >/dev/null 2>&1 || ! command -v xz >/dev/null 2>&1; then
      $SUDO DEBIAN_FRONTEND=noninteractive apt-get update -qq || true
      $SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
        cmake ninja-build unzip xz-utils libsndfile1-dev libasound2-dev curl git || true
    fi
  elif ! dpkg -s cmake libasound2-dev ninja-build libjack-jackd2-dev novnc >/dev/null 2>&1; then
    $SUDO DEBIAN_FRONTEND=noninteractive apt-get update -qq || true
    $SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
      cmake ninja-build pkg-config clang lld unzip xz-utils \
      libasound2-dev libjack-jackd2-dev portaudio19-dev libsndfile1-dev \
      sox ffmpeg fluidsynth alsa-utils libusb-1.0-0-dev \
      libx11-dev libglu1-mesa-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev \
      zlib1g-dev libgtk-3-dev jq zstd libpulse-dev autoconf libtool \
      xvfb fluxbox x11vnc novnc websockify libgl1-mesa-dri \
      python3-dev build-essential curl git || true
  fi
fi

# 2. Python core Web Studio, Audio & Notebook packages (always succeeds fast on Colab)
if ! python3 -c "import fastapi, uvicorn, websockets, httpx, pydantic, PIL, numpy, soundfile" >/dev/null 2>&1; then
  python3 -m pip install -q --upgrade \
    fastapi uvicorn websockets httpx pydantic Pillow numpy soundfile python-dotenv nbformat ipywidgets matplotlib
fi
# Optional MIDI/MCP extras (non-fatal if system ALSA/PortAudio headers absent)
if ! python3 -c "import mido, mcp" >/dev/null 2>&1; then
  python3 -m pip install -q --upgrade mido mcp || true
fi
if [ "$COLAB_FAST" -eq 0 ]; then
  python3 -c "import rtmidi, sounddevice" >/dev/null 2>&1 || python3 -m pip install -q python-rtmidi sounddevice || true
fi

# 3. FM-1 Linux Emulator (fm1-emu v0.6.0)
if [ ! -x "$HOME/.local/bin/fm1-emu" ]; then
  if curl -fsSL --connect-timeout 15 --max-time 120 --retry 3 https://github.com/joakimeriksson/fm1-emu/releases/download/v0.6.0/fm1-emu-0.6.0-linux-x86_64.tar.gz -o /tmp/fm1-emu.tar.gz; then
    mkdir -p /tmp/fm1_emu_extract
    tar -xzf /tmp/fm1-emu.tar.gz -C /tmp/fm1_emu_extract
    find /tmp/fm1_emu_extract -maxdepth 3 -type f \( -name 'fm1-emu' -o -name 'fm1-live' \) -exec install -m 755 {} "$HOME/.local/bin/" \;
    rm -rf /tmp/fm1-emu.tar.gz /tmp/fm1_emu_extract
  else
    echo "[warn] fm1-emu download skipped"
  fi
fi

# 4. JieLi pi32v2 Linux toolchain & AC791N SDK (required to compile .fwsc firmware)
if [ ! -e "$HOME/.jieli/toolchain" ]; then
  if curl -fL --connect-timeout 15 --max-time 180 --retry 3 https://pkgman.jieliapp.com/s/linux-toolchain -o /tmp/jieli-tc.tar.xz; then
    tar -xJf /tmp/jieli-tc.tar.xz -C "$HOME/.jieli"
    rm -f /tmp/jieli-tc.tar.xz
    TC="$(ls -d "$HOME/.jieli"/jieli-linux-toolchains-* | sort | tail -1)"
    ln -sfn "$(basename "$TC")" "$HOME/.jieli/toolchain"
  else
    echo "[warn] JieLi pi32v2 toolchain download failed — check network and re-run setup-env.sh"
  fi
fi
if [ ! -d "$HOME/fw-AC79_AIoT_SDK/.git" ]; then
  GIT_TERMINAL_PROMPT=0 timeout 180 git clone --depth 1 --branch AC79NN_SDK_V1.2.1_2023-12-13 \
    https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK.git "$HOME/fw-AC79_AIoT_SDK" || echo "[warn] AC79 SDK clone skipped"
fi

# Fast Colab mode stops after core FM-1 repos so the Visual Suite opens quickly with full .fwsc compiler!
if [ "$COLAB_FAST" -eq 1 ]; then
  bash "$ROOT/scripts/fetch-vendor.sh" --core-only
  echo "=== FM-1 Modular Studio Colab Fast Environment Ready ==="
  exit 0
fi

# 5. uv + google-colab-cli
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh || true
  export PATH="$HOME/.local/bin:$PATH"
fi
if command -v uv >/dev/null 2>&1 && ! command -v colab >/dev/null 2>&1; then
  uv tool install --with keyrings.alt google-colab-cli || true
fi
mkdir -p "$HOME/.config/python_keyring"
if [ ! -f "$HOME/.config/python_keyring/keyringrc.cfg" ]; then
  printf '[backend]\ndefault-keyring=keyrings.alt.file.PlaintextKeyring\n' > "$HOME/.config/python_keyring/keyringrc.cfg"
  chmod 600 "$HOME/.config/python_keyring/keyringrc.cfg"
fi

# 6. Playwright UI MCP & Context7 Docs MCP servers (Node)
if command -v npm >/dev/null 2>&1; then
  npm list -g @playwright/mcp >/dev/null 2>&1 || npm install -g @playwright/mcp >/dev/null 2>&1 || true
  npm list -g @upstash/context7-mcp >/dev/null 2>&1 || npm install -g @upstash/context7-mcp >/dev/null 2>&1 || true
fi

# 7. Antigravity CLI (agy) & GitKraken CLI (gk)
if ! command -v agy >/dev/null 2>&1; then
  curl -fsSL https://antigravity.google/cli/install.sh | bash || true
fi
if ! command -v gk >/dev/null 2>&1; then
  if curl -fsSL https://github.com/gitkraken/gk-cli/releases/download/v3.1.77/gk_3.1.77_linux_amd64.zip -o /tmp/gk.zip; then
    unzip -qo /tmp/gk.zip -d /tmp/gk_extract
    install -m 755 /tmp/gk_extract/gk "$HOME/.local/bin/gk"
    rm -rf /tmp/gk.zip /tmp/gk_extract
  fi
fi

# 8. Rust toolchain (rustc/cargo) + WASM target
if ! command -v cargo >/dev/null 2>&1; then
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y || true
  export PATH="$HOME/.cargo/bin:$PATH"
fi
if command -v rustup >/dev/null 2>&1; then
  rustup target list --installed | grep -q '^wasm32-unknown-unknown$' || rustup target add wasm32-unknown-unknown || true
fi

# 10. Hydrate FM-1, VCV Rack 2 (incl. VCVRack/library), and FM/DSP vendor repositories
bash "$ROOT/scripts/fetch-vendor.sh"

# 11. Link VCV Rack 2 Linux binary + sync VCV Library token from Antigravity secrets (if set)
if [ -x "$ROOT/vendor/vcv/Rack2Pro/Rack" ]; then
  ln -sfn "$ROOT/vendor/vcv/Rack2Pro/Rack" "$HOME/.local/bin/vcv-rack"
elif [ -x "$ROOT/vendor/vcv/Rack2Free/Rack" ]; then
  ln -sfn "$ROOT/vendor/vcv/Rack2Free/Rack" "$HOME/.local/bin/vcv-rack"
fi
if [ -f "$ROOT/scripts/vcv_auth_sync.py" ]; then
  python3 "$ROOT/scripts/vcv_auth_sync.py" || true
fi

# 12. Build C++ modular DSP smoke target & default FM-1 modular firmware (.fwsc)
if [ -f "$ROOT/cpp/fm1-modules/CMakeLists.txt" ] && command -v cmake >/dev/null 2>&1; then
  cmake -S "$ROOT/cpp/fm1-modules" -B "$ROOT/cpp/fm1-modules/build" -G Ninja >/dev/null || true
  cmake --build "$ROOT/cpp/fm1-modules/build" >/dev/null || true
fi
if [ ! -f "$ROOT/build/FM1_MODULAR_RACK.fwsc" ] && [ -f "$ROOT/firmware/build_fm1_modular_rack.py" ]; then
  python3 "$ROOT/firmware/build_fm1_modular_rack.py" >/dev/null || true
fi

# 13. Graphify CLI + MCP server & full Antigravity MCP config sync
if ! command -v graphify-mcp >/dev/null 2>&1; then
  uv tool install --with mcp graphifyy >/dev/null 2>&1 || python3 -m pip install -q --upgrade graphifyy mcp || true
fi
if command -v graphify >/dev/null 2>&1; then
  if [ ! -f "$ROOT/graphify-out/graph.json" ]; then
    (cd "$ROOT" && graphify extract . --code-only --cargo --global --as fm1-modular-studio >/dev/null 2>&1 || true)
  fi
  if [ -d "$ROOT/.git" ] && [ ! -f "$ROOT/.git/hooks/post-commit" ]; then
    (cd "$ROOT" && graphify hook install >/dev/null 2>&1 || true)
  fi
fi
mkdir -p "$HOME/.gemini/antigravity" "$HOME/.gemini/antigravity-cli"
if [ -f "$ROOT/.agents/mcp_config.json" ]; then
  python3 - "$ROOT" "$ROOT/.agents/mcp_config.json" "$HOME/.gemini/antigravity/mcp_config.json" "$HOME/.gemini/antigravity-cli/mcp_config.json" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
src = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")).get("mcpServers", {})
resolved = {}
for name, entry in src.items():
    item = dict(entry)
    if "args" in item:
        item["args"] = [
            str(root / a) if (isinstance(a, str) and not a.startswith(("/", "-", "http", "@", "git+")) and (root / a).exists()) else a
            for a in item["args"]
        ]
    resolved[name] = item
for dst_str in sys.argv[3:]:
    dst = Path(dst_str)
    existing = json.loads(dst.read_text(encoding="utf-8")) if dst.exists() else {}
    existing.setdefault("mcpServers", {}).update(resolved)
    dst.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
PY
fi

echo "=== FM-1 Modular Studio environment ready ==="
