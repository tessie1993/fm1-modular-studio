#!/usr/bin/env bash
set -euo pipefail
ROOT="${FM1_STUDIO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
export FM1_STUDIO_HOST="${FM1_STUDIO_HOST:-0.0.0.0}"
export FM1_STUDIO_PORT="${FM1_STUDIO_PORT:-8765}"
exec python3 "$ROOT/studio/server.py"
