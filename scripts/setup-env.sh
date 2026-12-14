#!/usr/bin/env bash
set -euo pipefail

ROOT="${FM1_STUDIO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
mkdir -p "$HOME/.local/bin" "$HOME/.jieli"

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
persist_env 'export FM1_STUDIO_URL="http://127.0.0.1:8765"'

# 1. System audio / MIDI / build dependencies (Debian/Ubuntu)
if command -v apt-get >/dev/null 2>&1; then
  SUDO=""
  if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then SUDO="sudo"; fi
  if ! dpkg -s libasound2-dev ninja-build >/dev/null 2>&1; then
    $SUDO DEBIAN_FRONTEND=noninteractive apt-get update -qq
    $SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
      ninja-build pkg-config clang lld unzip xz-utils \
      libasound2-dev libjack-dev portaudio19-dev libsndfile1-dev \
      sox ffmpeg fluidsynth alsa-utils libusb-1.0-0-dev \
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

# 3. Python audio, MIDI, Web Studio & MCP SDK packages
if ! python3 -c "import fastapi, uvicorn, mido, mcp, httpx, soundfile, nbformat" >/dev/null 2>&1; then
  python3 -m pip install -q --upgrade \
    mido python-rtmidi Pillow numpy scipy soundfile \
    fastapi uvicorn websockets httpx mcp pydantic python-dotenv nbformat
fi

# 4. Antigravity CLI (agy)
if ! command -v agy >/dev/null 2>&1; then
  curl -fsSL https://antigravity.google/cli/install.sh | bash || true
fi

# 5. GitKraken CLI (gk) with MCP support
if ! command -v gk >/dev/null 2>&1; then
  curl -fsSL https://github.com/gitkraken/gk-cli/releases/download/v3.1.77/gk_3.1.77_linux_amd64.zip -o /tmp/gk.zip
  unzip -qo /tmp/gk.zip -d /tmp/gk_extract
  install -m 755 /tmp/gk_extract/gk "$HOME/.local/bin/gk"
  rm -rf /tmp/gk.zip /tmp/gk_extract
fi

# 6. FM-1 Linux Emulator (fm1-emu v0.6.0)
if [ ! -x "$HOME/.local/bin/fm1-emu" ]; then
  curl -fsSL https://github.com/joakimeriksson/fm1-emu/releases/download/v0.6.0/fm1-emu-0.6.0-linux-x86_64.tar.gz -o /tmp/fm1-emu.tar.gz
  mkdir -p /tmp/fm1_emu_extract
  tar -xzf /tmp/fm1-emu.tar.gz -C /tmp/fm1_emu_extract
  find /tmp/fm1_emu_extract -maxdepth 3 -type f \( -name 'fm1-emu' -o -name 'fm1-live' \) -exec install -m 755 {} "$HOME/.local/bin/" \;
  rm -rf /tmp/fm1-emu.tar.gz /tmp/fm1_emu_extract
fi

# 7. JieLi pi32v2 Linux toolchain
if [ ! -e "$HOME/.jieli/toolchain" ]; then
  curl -fL --retry 3 https://pkgman.jieliapp.com/s/linux-toolchain | tar -xJ -C "$HOME/.jieli"
  TC="$(ls -d "$HOME/.jieli"/jieli-linux-toolchains-* | sort | tail -1)"
  ln -sfn "$(basename "$TC")" "$HOME/.jieli/toolchain"
fi

# 8. JieLi AC791N SDK
if [ ! -d "$HOME/fw-AC79_AIoT_SDK/.git" ]; then
  git clone --depth 1 --branch AC79NN_SDK_V1.2.1_2023-12-13 \
    https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK.git "$HOME/fw-AC79_AIoT_SDK" || echo "[warn] AC79 SDK clone skipped"
fi

# 9. Rust WASM target
if command -v rustup >/dev/null 2>&1; then
  rustup target list --installed | grep -q '^wasm32-unknown-unknown$' || rustup target add wasm32-unknown-unknown
fi

# 10. Hydrate FM-1, VCV Rack 2, and DSP vendor repositories
bash "$ROOT/scripts/fetch-vendor.sh"

# 11. Build C++ modular DSP smoke target
if [ -f "$ROOT/cpp/fm1-modules/CMakeLists.txt" ]; then
  cmake -S "$ROOT/cpp/fm1-modules" -B "$ROOT/cpp/fm1-modules/build" -G Ninja >/dev/null
  cmake --build "$ROOT/cpp/fm1-modules/build" >/dev/null
fi

echo "=== FM-1 Modular Studio environment ready ==="
