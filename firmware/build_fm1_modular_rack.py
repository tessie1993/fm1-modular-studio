#!/usr/bin/env python3
"""
Build `build/FM1_MODULAR_RACK.fwsc` from our Web Editor's live modular patch!

Uses the verified Linux JieLi pi32v2 toolchain + AC791N SDK + Dinghy hardware
abstraction layer (`vendor/fm1/dinghy`) to compile `firmware/rack_src/fm1_modular_rack.c`
with `build/generated/generated_fm1_modular.h` into a real, flashable & fm1-emu-bootable
`.fwsc` firmware package.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DINGHY_DIR = ROOT / "vendor" / "fm1" / "dinghy"
STAGE_DIR = ROOT / "build" / "rack_fw_stage"
GENERATED_H = ROOT / "build" / "generated" / "generated_fm1_modular.h"
RACK_APP_C = ROOT / "firmware" / "rack_src" / "fm1_modular_rack.c"
OUT_FWSC = ROOT / "build" / "FM1_MODULAR_RACK.fwsc"


def ensure_generated_header() -> None:
    if not GENERATED_H.exists():
        GENERATED_H.parent.mkdir(parents=True, exist_ok=True)
        GENERATED_H.write_text(
            "#pragma once\n"
            "#define FM1_MODULAR_MODULE_COUNT 6\n"
            "#define FM1_MODULAR_CABLE_COUNT  5\n"
            "#define FM1_MODULAR_PAGE_COUNT   4\n"
            "typedef struct { const char* name; const char* k1_label; const char* k2_label; const char* k3_label; const char* k4_label; } fm1_page_desc_t;\n"
            'static const fm1_page_desc_t FM1_HARDWARE_PAGES[] = {\n'
            '  { "OSC / WT", "WAVE", "WT POS", "WARP", "DETUNE" },\n'
            '  { "FILTER", "CUTOFF", "RESO", "DRIVE", "MODE" },\n'
            '  { "ENV / MOD", "ATTACK", "RELEASE", "LFO RT", "LFO DP" },\n'
            '  { "FX / OUT", "DLY TM", "FDBK", "FX MIX", "CRUSH" },\n'
            "};\n",
            encoding="utf-8",
        )


def build_modular_rack_fw() -> dict:
    ensure_generated_header()
    if not DINGHY_DIR.exists():
        raise FileNotFoundError(f"Dinghy platform not found at {DINGHY_DIR}")

    # Stage clean copy of dinghy build tree so we never mutate vendor/fm1/dinghy
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    shutil.copytree(DINGHY_DIR / "firmware", STAGE_DIR / "firmware")
    shutil.copytree(DINGHY_DIR / "tools", STAGE_DIR / "tools")
    shutil.copy2(DINGHY_DIR / "build.sh", STAGE_DIR / "build.sh")

    # Inject our modular firmware C source and generated Web-Editor patch header
    shutil.copy2(RACK_APP_C, STAGE_DIR / "firmware" / "src" / "dinghy.c")
    shutil.copy2(GENERATED_H, STAGE_DIR / "firmware" / "src" / "generated_fm1_modular.h")

    # Customize firmware branding in staged build.py
    build_py = STAGE_DIR / "tools" / "build.py"
    txt = build_py.read_text(encoding="utf-8")
    txt = txt.replace('DATA_FAMILY = "DINGHY"', 'DATA_FAMILY = "FM1MOD"')
    txt = txt.replace('SCREEN_NAME = "DINGHY"', 'SCREEN_NAME = "FM1MOD"')
    build_py.write_text(txt, encoding="utf-8")

    env = dict(os.environ)
    env.setdefault("JIELI_TOOLCHAIN", str(Path.home() / ".jieli/toolchain"))
    env.setdefault("AC79_SDK", str(Path.home() / "fw-AC79_AIoT_SDK"))

    proc = subprocess.run(
        ["bash", "build.sh"],
        cwd=str(STAGE_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FM1_MODULAR_RACK build failed:\n{proc.stdout}\n{proc.stderr}")

    built_fwsc = STAGE_DIR / "build" / "dinghy.fwsc"
    OUT_FWSC.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(built_fwsc, OUT_FWSC)
    data = OUT_FWSC.read_bytes()
    return {
        "ok": True,
        "fwsc": str(OUT_FWSC),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "build_log": proc.stdout.strip(),
    }


if __name__ == "__main__":
    print(json.dumps(build_modular_rack_fw(), indent=2))
