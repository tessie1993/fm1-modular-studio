#!/usr/bin/env bash
set -euo pipefail

ROOT="${FM1_STUDIO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
RACK_BIN="$ROOT/vendor/vcv/Rack2Pro/Rack"
[ -x "$RACK_BIN" ] || RACK_BIN="$ROOT/vendor/vcv/Rack2Free/Rack"

if [ ! -x "$RACK_BIN" ]; then
  echo "VCV Rack 2 binary not found. Run: bash scripts/setup-env.sh" >&2
  exit 1
fi

# Sync VCV Library token from Antigravity secrets if present
python3 "$ROOT/scripts/vcv_auth_sync.py" || true

# Use native DISPLAY if set, otherwise boot headless Xvfb + noVNC on port 6080
if [ -z "${DISPLAY:-}" ]; then
  export DISPLAY=":99"
  export LIBGL_ALWAYS_SOFTWARE="1"
  pgrep -f "Xvfb :99" >/dev/null || Xvfb :99 -screen 0 1280x800x24 &
  sleep 1
  pgrep -f "fluxbox" >/dev/null || DISPLAY=:99 fluxbox >/dev/null 2>&1 &
  pgrep -f "x11vnc.*5900" >/dev/null || x11vnc -display :99 -nopw -forever -shared -rfbport 5900 >/dev/null 2>&1 &
  pgrep -f "websockify.*6080" >/dev/null || websockify --web /usr/share/novnc 6080 localhost:5900 >/dev/null 2>&1 &
  echo "VCV Rack 2 launching on virtual display :99 (noVNC port 6080)..."
fi

exec "$RACK_BIN" -u "${RACK_USER_DIR:-$HOME/.local/share/Rack2}" "$@"
