#!/usr/bin/env bash
set -euo pipefail

ROOT="${FM1_STUDIO_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
mkdir -p "$ROOT/vendor/fm1/workbenches" "$ROOT/vendor/fm1/recovery" "$ROOT/vendor/fm1/build-tools" "$ROOT/vendor/vcv/modules" "$ROOT/vendor/dsp"

MODE="${1:-all}"

clone_shallow() {
  local repo="$1"
  local dest="$ROOT/$2"
  mkdir -p "$(dirname "$dest")"
  if [ -d "$dest/.git" ]; then
    echo "[ok] $2"
  else
    echo "[clone] $repo -> $2"
    git clone --depth 1 "https://github.com/${repo}.git" "$dest" || echo "[warn] skipped $repo"
  fi
}

# Single-library on-demand import: fetch-vendor.sh --repo <owner/repo> <rel_dir>
if [ "$MODE" = "--repo" ]; then
  clone_shallow "$2" "$3"
  exit 0
fi

# FM-1 Firmware Hub rescue script (tiny, always fetch)
if [ ! -f "$ROOT/vendor/fm1/recovery/fm1_rescue.py" ]; then
  curl -fsSL "https://thefirmwarehub.com/rescue/fm1_rescue.py" -o "$ROOT/vendor/fm1/recovery/fm1_rescue.py" || echo "[warn] fm1_rescue.py skipped"
else
  echo "[ok] vendor/fm1/recovery/fm1_rescue.py"
fi

# Fast Colab bootstrap: only core firmware build & rescue repos (~5 seconds)
if [ "$MODE" = "--core-only" ]; then
  clone_shallow "zvenson/dinghy" "vendor/fm1/dinghy"
  clone_shallow "m-vave/fm1_open" "vendor/fm1/fm1_open"
  clone_shallow "aroum/fm1-custom-fw" "vendor/fm1/fm1-custom-fw"
  clone_shallow "Quixotic7/MvaveFM1Unbricker" "vendor/fm1/recovery/MvaveFM1Unbricker"
  echo "=== Core FM-1 vendor hydration complete (import more libraries on demand in Studio!) ==="
  exit 0
fi

# VCV Rack 2.6.6 Linux x64 SDK
if [ ! -d "$ROOT/vendor/vcv/Rack-SDK" ]; then
  echo "[download] VCV Rack 2.6.6 Linux x64 SDK"
  if curl -fsSL "https://vcvrack.com/downloads/Rack-SDK-2.6.6-lin-x64.zip" -o /tmp/Rack-SDK.zip; then
    unzip -qo /tmp/Rack-SDK.zip -d "$ROOT/vendor/vcv"
    rm -f /tmp/Rack-SDK.zip
  else
    echo "[warn] Rack-SDK download skipped"
  fi
else
  echo "[ok] vendor/vcv/Rack-SDK"
fi

# VCV Rack 2.6.6 Free Linux x64 runtime (drop licensed VCV Rack Pro 2 binary into vendor/vcv/Rack2Pro/ if owned)
if [ ! -d "$ROOT/vendor/vcv/Rack2Free" ]; then
  echo "[download] VCV Rack 2.6.6 Free Linux x64"
  if curl -fsSL "https://vcvrack.com/downloads/RackFree-2.6.6-lin-x64.zip" -o /tmp/RackFree.zip; then
    unzip -qo /tmp/RackFree.zip -d "$ROOT/vendor/vcv"
    rm -f /tmp/RackFree.zip
  else
    echo "[warn] RackFree-2.6.6-lin-x64.zip unavailable"
  fi
else
  echo "[ok] vendor/vcv/Rack2Free"
fi

# Hydrate all repos declared in vendor/MANIFEST.json
python3 - "$ROOT/vendor/MANIFEST.json" <<'PY' | while IFS='|' read -r repo dir; do
import json, sys
data = json.load(open(sys.argv[1]))
for section in ("fm1", "fm1_workbenches", "fm1_recovery", "fm1_build_tools", "fm1_wireless_and_ui", "vcv", "dsp"):
    for item in data.get(section, []):
        if "repo" in item:
            print(f"{item['repo']}|{item['dir']}")
PY
  clone_shallow "$repo" "$dir"
done

echo "=== Vendor hydration complete ==="
