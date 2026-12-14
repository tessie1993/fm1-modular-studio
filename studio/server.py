#!/usr/bin/env python3
"""
FM-1 Modular Studio Backend Server (FastAPI + WebSocket + Firmware Builder + fm1-emu Bridge)

Runs identically inside the Antigravity Cloud VM and inside Google Colab.
Synchronizes in real time between:
  - The graphical Web Editor (VCV Rack 2-inspired modular patchbay, drag-and-drop mod routing,
    FM-1 hardware pages & K1-K4/button mapper, 128-slot bank librarian, WebMIDI SysEx)
  - AI Agents via REST API and the companion MCP server (`mcp/fm1_studio_mcp.py`)
  - Real FM-1 pi32v2 firmware compilation (`FM1_MODULAR_RACK.fwsc` & `FM1_MODULAR_OPEN.fwsc`)
    and live headless verification in `fm1-emu` (WAV audio + 240x240 LCD capture)
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
BANKS_DIR = ROOT_DIR / "banks"
STATIC_DIR = Path(__file__).resolve().parent / "static"
EXPORT_DIR = ROOT_DIR / "build" / "generated"
EMU_DIR = ROOT_DIR / "build" / "emu_studio"
BACKUP_DIR = ROOT_DIR / "build" / "backups"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)
(EMU_DIR / "work").mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

MODULE_CATALOG: dict[str, dict[str, Any]] = {
    "vco_polyblep": {
        "name": "VCV PolyBLEP VCO",
        "category": "Oscillator",
        "source": "crates/fm1-dsp-core/src/lib.rs :: PolyBlepVco",
        "hp": 10,
        "color": "#3b82f6",
        "inputs": ["VOCT", "FM_CV", "PW_CV"],
        "outputs": ["OUT", "SUB"],
        "default_params": {"morph": 0.66, "detune": 0.0, "pw": 0.5, "level": 0.8},
        "param_ranges": {
            "morph": [0.0, 1.0],
            "detune": [-12.0, 12.0],
            "pw": [0.05, 0.95],
            "level": [0.0, 1.0],
        },
    },
    "wt_morph": {
        "name": "Wavetable Morph Osc",
        "category": "Oscillator",
        "source": "crates/fm1-dsp-core/src/lib.rs :: WavetableMorphOsc",
        "hp": 12,
        "color": "#06b6d4",
        "inputs": ["VOCT", "WT_CV", "WARP_CV"],
        "outputs": ["OUT"],
        "default_params": {"wt_pos": 0.35, "warp": 0.22, "unison": 0.25, "level": 0.75},
        "param_ranges": {
            "wt_pos": [0.0, 1.0],
            "warp": [0.0, 1.0],
            "unison": [0.0, 1.0],
            "level": [0.0, 1.0],
        },
    },
    "dual_sync_osc": {
        "name": "Dual-Sync Analog Osc",
        "category": "Oscillator",
        "source": "cpp/fm1-modules/src/modular_rack.cpp :: DualSyncOscModule",
        "hp": 12,
        "color": "#ef4444",
        "inputs": ["VOCT", "POLYMOD"],
        "outputs": ["OUT"],
        "default_params": {"detune": 0.14, "mix": 0.5, "sync": 0.0, "pw": 0.48},
        "param_ranges": {
            "detune": [-12.0, 12.0],
            "mix": [0.0, 1.0],
            "sync": [0.0, 1.0],
            "pw": [0.05, 0.95],
        },
    },
    "mutable_braids": {
        "name": "Mutable Braids Macro Osc",
        "category": "Oscillator",
        "source": "vendor/vcv/AudibleInstruments & vendor/vcv/pichenettes-eurorack",
        "hp": 12,
        "color": "#14b8a6",
        "inputs": ["VOCT", "TIMBRE_CV", "COLOR_CV"],
        "outputs": ["OUT"],
        "default_params": {"model": 4, "timbre": 0.45, "color": 0.52, "level": 0.8},
        "param_ranges": {
            "model": [0, 15],
            "timbre": [0.0, 1.0],
            "color": [0.0, 1.0],
            "level": [0.0, 1.0],
        },
    },
    "zdf_svf": {
        "name": "ZDF State-Variable Filter",
        "category": "Filter",
        "source": "crates/fm1-dsp-core/src/lib.rs :: ZdfSvf",
        "hp": 10,
        "color": "#f59e0b",
        "inputs": ["IN", "CUT_CV", "RES_CV"],
        "outputs": ["LP", "BP", "HP"],
        "default_params": {"cutoff": 1850, "resonance": 0.38, "drive": 1.3, "mode": 0},
        "param_ranges": {
            "cutoff": [40.0, 16000.0],
            "resonance": [0.0, 0.98],
            "drive": [0.5, 4.0],
            "mode": [0, 2],
        },
    },
    "ladder_24db": {
        "name": "24dB Transistor Ladder",
        "category": "Filter",
        "source": "crates/fm1-dsp-core/src/lib.rs :: LadderFilter",
        "hp": 10,
        "color": "#f97316",
        "inputs": ["IN", "CUT_CV"],
        "outputs": ["OUT"],
        "default_params": {"cutoff": 1200, "resonance": 0.44, "drive": 1.6, "keytrack": 0.5},
        "param_ranges": {
            "cutoff": [40.0, 16000.0],
            "resonance": [0.0, 0.98],
            "drive": [0.5, 5.0],
            "keytrack": [0.0, 1.0],
        },
    },
    "adsr_env": {
        "name": "VCV ADSR Envelope",
        "category": "Modulator",
        "source": "crates/fm1-dsp-core/src/lib.rs :: Adsr",
        "hp": 8,
        "color": "#10b981",
        "inputs": ["GATE"],
        "outputs": ["ENV"],
        "default_params": {"attack": 0.01, "decay": 0.28, "sustain": 0.62, "release": 0.38},
        "param_ranges": {
            "attack": [0.001, 2.0],
            "decay": [0.005, 3.0],
            "sustain": [0.0, 1.0],
            "release": [0.005, 4.0],
        },
    },
    "lfo_mod": {
        "name": "Multi-Shape LFO",
        "category": "Modulator",
        "source": "vendor/vcv/Fundamental :: LFO",
        "hp": 8,
        "color": "#a855f7",
        "inputs": ["CLK", "RATE_CV"],
        "outputs": ["CV", "INV"],
        "default_params": {"rate": 2.4, "depth": 0.3, "shape": 0, "sync": 0},
        "param_ranges": {
            "rate": [0.05, 25.0],
            "depth": [0.0, 1.0],
            "shape": [0, 3],
            "sync": [0, 1],
        },
    },
    "tape_delay": {
        "name": "Stereo Tape Delay",
        "category": "FX",
        "source": "cpp/fm1-modules/src/modular_rack.cpp :: StereoTapeDelayModule",
        "hp": 10,
        "color": "#ec4899",
        "inputs": ["IN_L", "IN_R", "TIME_CV"],
        "outputs": ["OUT_L", "OUT_R"],
        "default_params": {"time_ms": 280, "feedback": 0.42, "mix": 0.28, "tone": 0.65},
        "param_ranges": {
            "time_ms": [20.0, 1200.0],
            "feedback": [0.0, 0.92],
            "mix": [0.0, 1.0],
            "tone": [0.05, 1.0],
        },
    },
    "fx_drive_crush": {
        "name": "SST Drive & Bitcrusher",
        "category": "FX",
        "source": "vendor/dsp/sst-waveshapers & vendor/fm1/fm1-dock",
        "hp": 8,
        "color": "#f43f5e",
        "inputs": ["IN"],
        "outputs": ["OUT"],
        "default_params": {"drive": 2.0, "bits": 12, "downsample": 1, "mix": 0.5},
        "param_ranges": {
            "drive": [0.5, 6.0],
            "bits": [4, 16],
            "downsample": [1, 16],
            "mix": [0.0, 1.0],
        },
    },
    "pathfinder_16": {
        "name": "Pathfinder-16 Matrix Seq",
        "category": "Generative Seq",
        "source": "firmware/rack_src/fm1_modular_rack.c :: PF_PATHS",
        "hp": 14,
        "color": "#a855f7",
        "inputs": ["CLK", "ROOT_MIDI", "MUTATE_TRG"],
        "outputs": ["VOCT", "GATE", "VELO", "MIDI_OUT"],
        "default_params": {"path": 1, "scale": 0, "swing": 0.15, "mutate": 0.2},
        "param_ranges": {
            "path": [0, 7],
            "scale": [0, 5],
            "swing": [0.0, 0.5],
            "mutate": [0.0, 1.0],
        },
    },
    "euclid_pulse": {
        "name": "Euclid + Harmonic Seed",
        "category": "Generative Seq",
        "source": "firmware/rack_src/fm1_modular_rack.c :: euclid_hit",
        "hp": 12,
        "color": "#10b981",
        "inputs": ["CLK", "RESET"],
        "outputs": ["TRIG", "CHORD_CV", "MIDI_OUT"],
        "default_params": {"hits": 5, "steps": 16, "rotate": 0, "density": 0.65},
        "param_ranges": {
            "hits": [1, 16],
            "steps": [4, 16],
            "rotate": [0, 15],
            "density": [0.0, 1.0],
        },
    },
    "mod_sculptor": {
        "name": "Mod-Sculptor & Chaos",
        "category": "Modulator",
        "source": "crates/fm1-dsp-core/src/lib.rs",
        "hp": 10,
        "color": "#8b5cf6",
        "inputs": ["CLK", "SYNC"],
        "outputs": ["CURVE_CV", "CHAOS_X", "CHAOS_Y"],
        "default_params": {"rate": 1.5, "curve": 0.5, "chaos": 0.35, "smooth": 0.2},
        "param_ranges": {
            "rate": [0.05, 16.0],
            "curve": [0.0, 1.0],
            "chaos": [0.0, 1.0],
            "smooth": [0.0, 1.0],
        },
    },
    "wifi_move_io": {
        "name": "MIDI I/O · Wi-Fi · Move Bridge",
        "category": "Hardware I/O",
        "source": "vendor/fm1/guru-600/firmware/bsp/chip/fm1_wifi.h & vendor/fm1/wireless-move/remoteFM14Move",
        "hp": 12,
        "color": "#f59e0b",
        "inputs": ["MIDI_IN", "TRS_IN", "WIFI_RX"],
        "outputs": ["MIDI_OUT", "LINK_CLK", "MOVE_CC"],
        "default_params": {"wifi_rx": 1, "link_sync": 1, "bpm": 120, "move_mode": 1},
        "param_ranges": {
            "wifi_rx": [0, 1],
            "link_sync": [0, 1],
            "bpm": [40, 240],
            "move_mode": [0, 2],
        },
    },
}

MOD_SOURCES = ["ENV1", "LFO1", "MACRO1", "MACRO2", "MACRO3", "MACRO4", "NOTE", "VELO", "RAND"]


DEFAULT_UI_CONFIG: dict[str, Any] = {
    "theme_name": "Cyber Cyan",
    "accent_hex": "#06b6d4",
    "bg_hex": "#070a12",
    "viewport": "scope",        # scope | pathfinder | euclid | spectrum
    "meter_style": "bars",      # bars | blocks | needle
    "header_badge": "WF+LK",
    "show_midi_strip": True,
}

DEFAULT_FEATURES: dict[str, bool] = {
    "pathfinder_16": True,
    "euclid_seed": True,
    "mod_sculptor": True,
    "midi_io": True,
    "midi_soft_thru": True,
    "wifi_rx": True,
    "link_sync": True,
    "move_bridge": True,
    "tape_delay": True,
    "drive_crush": True,
}

DEFAULT_SETTINGS: dict[str, Any] = {
    "bpm": 120,
    "polyphony": 4,
    "midi_in_ch": 1,
    "midi_out_ch": 1,
    "move_mode": "MOVE:DUAL",   # STANDALONE | MOVE:DUAL | MOVE:CTRL
    "sample_rate": 44100,
    "lcd_brightness": 90,
    "master_gain": 0.85,
}


EXAMPLE_SNIPPETS: list[dict[str, Any]] = [
    {
        "id": "q15_fm_op",
        "name": "Q15 2-Op FM Operator (pi32v2 Bare-Metal)",
        "category": "DSP / FM",
        "language": "c",
        "module_type": "vco_polyblep",
        "description": "Zero-float Q15 phase-modulated FM operator ready for AC791N audio ISR.",
        "code": (
            "/* Q15 2-Op FM Operator (integer-only, zero FPU) */\n"
            "static inline int32_t fm_op2_q15(uint32_t ph_c, uint32_t ph_m, int32_t idx_q10) {\n"
            "    int32_t mod = fast_sine(ph_m);\n"
            "    uint32_t pm = ph_c + (uint32_t)(((int64_t)mod * idx_q10) << 11);\n"
            "    return fast_sine(pm);\n"
            "}\n"
        ),
    },
    {
        "id": "q15_svf_filter",
        "name": "Q15 State-Variable Filter (LP / BP / HP)",
        "category": "DSP / Filter",
        "language": "c",
        "module_type": "zdf_svf",
        "description": "Allocation-free integer Chamberlin SVF with soft saturation for AC791N.",
        "code": (
            "/* Q15 Chamberlin State-Variable Filter */\n"
            "typedef struct { int32_t lp, bp; } q15_svf_t;\n"
            "static inline int32_t q15_svf_tick(q15_svf_t *f, int32_t x, int32_t g, int32_t damp) {\n"
            "    int32_t hp = x - f->lp - ((f->bp * damp) >> 10);\n"
            "    f->bp = soft_sat(f->bp + ((hp * g) >> 10));\n"
            "    f->lp = soft_sat(f->lp + ((f->bp * g) >> 10));\n"
            "    return f->lp;\n"
            "}\n"
        ),
    },
    {
        "id": "pathfinder_step",
        "name": "PATHFINDER-16 Matrix Step Rule",
        "category": "Sequencer",
        "language": "c",
        "module_type": "pathfinder_16",
        "description": "Custom 4x4 Cartesian matrix traversal & scale quantizer hook.",
        "code": (
            "/* Custom PATHFINDER-16 Spiral Matrix Step */\n"
            "static const uint8_t CUSTOM_SPIRAL[16] = {0,1,2,3,7,11,15,14,13,12,8,4,5,6,10,9};\n"
            "static inline uint8_t custom_pf_cell(uint8_t step) { return CUSTOM_SPIRAL[step & 15u]; }\n"
        ),
    },
    {
        "id": "euclid_rhythm",
        "name": "Bjorklund Euclidean Polyrhythm",
        "category": "Sequencer",
        "language": "c",
        "module_type": "euclid_pulse",
        "description": "Constant-time Euclidean trigger generator (hits, steps, rotation).",
        "code": (
            "/* Constant-Time Euclidean Rhythm Trigger */\n"
            "static inline uint32_t custom_euclid(uint32_t step, uint32_t hits, uint32_t steps, uint32_t rot) {\n"
            "    if (!steps || !hits) return 0u;\n"
            "    uint32_t s = (step + rot) % steps;\n"
            "    return (((s * hits) % steps) < hits) ? 1u : 0u;\n"
            "}\n"
        ),
    },
    {
        "id": "tft_scope_widget",
        "name": "240x240 RGB565 Custom TFT Bar Widget",
        "category": "Hardware UI",
        "language": "c",
        "module_type": None,
        "description": "Draw a high-contrast 64px canvas bar widget on the FM-1 ST7789 TFT.",
        "code": (
            "/* Custom 240x240 RGB565 TFT Meter Strip (fits 30,720B Dinghy pool) */\n"
            "static void draw_custom_meter_strip(int32_t val_q10, uint16_t accent) {\n"
            "    cv_begin(240, 24, RGB(12, 18, 30));\n"
            "    int32_t w = (val_q10 * 224) / 1000;\n"
            "    cv_rect(8, 6, 224, 12, RGB(26, 36, 54));\n"
            "    if (w > 0) cv_rect(8, 6, w, 12, accent);\n"
            "    cv_blit(0, 118);\n"
            "}\n"
        ),
    },
    {
        "id": "midi_soft_thru",
        "name": "USB + TRS MIDI IN/OUT & Soft Thru Hook",
        "category": "MIDI / I/O",
        "language": "c",
        "module_type": "wifi_move_io",
        "description": "Forward incoming TRS/USB MIDI notes & CC straight to USB MIDI OUT.",
        "code": (
            "/* MIDI Soft Thru + Velocity Scaling Hook */\n"
            "static inline void custom_midi_thru(uint8_t status, uint8_t d1, uint8_t d2) {\n"
            "    if (midi_thru_enabled) midi_send(status, d1, d2);\n"
            "}\n"
        ),
    },
    {
        "id": "rust_wt_osc",
        "name": "Rust Wavetable Morph Oscillator (no_std)",
        "category": "Rust DSP",
        "language": "rust",
        "module_type": "wt_morph",
        "description": "Allocation-free Rust wavetable morph + phase-distortion warp block.",
        "code": (
            "// Rust no_std Wavetable Morph Tick\n"
            "pub fn morph_wave(phase: f32, pos: f32) -> f32 {\n"
            "    let sine = (phase * core::f32::consts::TAU).sin();\n"
            "    let saw = 2.0 * phase - 1.0;\n"
            "    sine * (1.0 - pos) + saw * pos\n"
            "}\n"
        ),
    },
]


def make_blank_project(name: str = "Untitled FM-1 Firmware") -> dict[str, Any]:
    return ensure_project_meta(
        {
            "schema_version": "1.1",
            "id": "blank-canvas",
            "name": name,
            "category": "Blank Canvas",
            "author": "User",
            "description": "Clean black modular canvas — add modules, import libraries/snippets, or ask the AI Agent to build your firmware.",
            "bpm": 120,
            "modules": [],
            "cables": [],
            "mod_matrix": [],
            "pages": [
                {
                    "id": "page_1",
                    "name": "MAIN",
                    "accent": "#06b6d4",
                    "knobs": {
                        "K1": {"label": "K1", "module": "", "param": ""},
                        "K2": {"label": "K2", "module": "", "param": ""},
                        "K3": {"label": "K3", "module": "", "param": ""},
                        "K4": {"label": "K4", "module": "", "param": ""},
                    },
                    "buttons": {"ENV": "Env", "MOD": "Mod", "FX": "FX", "PLAY": "Play", "REC": "Mutate", "SAVE": "Save"},
                }
            ],
            "imported_libraries": [],
            "custom_code": "/* Custom FM-1 Firmware DSP / UI Snippets — insert examples or edit with AI Agent */\n",
        }
    )


def ensure_project_meta(project: dict[str, Any]) -> dict[str, Any]:
    ui = dict(DEFAULT_UI_CONFIG)
    ui.update(project.get("ui_config") or {})
    project["ui_config"] = ui

    feats = dict(DEFAULT_FEATURES)
    feats.update(project.get("features") or {})
    project["features"] = feats

    sets = dict(DEFAULT_SETTINGS)
    sets.update(project.get("settings") or {})
    if "bpm" in project and "bpm" not in (project.get("settings") or {}):
        sets["bpm"] = int(project["bpm"])
    project["settings"] = sets
    project["bpm"] = int(sets["bpm"])
    project.setdefault("imported_libraries", [])
    project.setdefault("custom_code", "/* Custom FM-1 Firmware DSP / UI Snippets */\n")
    return project


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = (hex_color or "#06b6d4").lstrip("#")
    if len(h) != 6:
        return (6, 182, 212)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return (6, 182, 212)


_BACKUP_SHA_CACHE: dict[tuple[str, int, int], str] = {}


def list_libraries() -> list[dict[str, Any]]:
    manifest_path = ROOT_DIR / "vendor" / "MANIFEST.json"
    libs: list[dict[str, Any]] = []
    if not manifest_path.exists():
        return libs
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        for section in ("fm1", "vcv", "dsp", "fm1_wireless_and_ui", "fm1_recovery", "fm1_workbenches", "fm1_build_tools"):
            for item in data.get(section, []):
                rel_dir = item.get("dir", "")
                if not rel_dir:
                    continue
                repo_label = item.get("repo") or item.get("url") or Path(rel_dir).name
                installed = (ROOT_DIR / rel_dir).exists()
                libs.append(
                    {
                        "repo": repo_label,
                        "dir": rel_dir,
                        "section": section,
                        "role": item.get("role", ""),
                        "installed": installed,
                        "clonable": "repo" in item,
                    }
                )
    except Exception:
        pass
    return libs


def list_backups() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for folder, kind in ((BACKUP_DIR, "backup"), (ROOT_DIR / "build", "build")):
        if not folder.exists():
            continue
        for p in sorted(folder.glob("*.fwsc"), key=lambda f: f.stat().st_mtime, reverse=True):
            if p.name in seen:
                continue
            seen.add(p.name)
            st = p.stat()
            cache_key = (str(p), st.st_mtime_ns, st.st_size)
            sha = _BACKUP_SHA_CACHE.get(cache_key)
            if sha is None:
                sha = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
                _BACKUP_SHA_CACHE[cache_key] = sha
            items.append(
                {
                    "filename": p.name,
                    "path": str(p),
                    "kind": kind,
                    "bytes": st.st_size,
                    "sha256": sha,
                    "mtime": int(st.st_mtime),
                    "download_url": f"/api/firmware/restore/download/{p.name}",
                }
            )
    return items


def get_fm1_reference() -> dict[str, Any]:
    """Structured M-VAVE FM-1 hardware specification, button/encoder map, and recovery tool inventory."""
    tools = [
        {
            "name": "FM-1-RE OTA Flasher",
            "path": "vendor/fm1/FM-1-RE/tools/fm1_ota.py",
            "installed": (ROOT_DIR / "vendor/fm1/FM-1-RE/tools/fm1_ota.py").exists(),
            "cmd": "python3 vendor/fm1/FM-1-RE/tools/fm1_ota.py build/FM1_MODULAR_RACK.fwsc",
        },
        {
            "name": "Linux Mask-ROM Rescue",
            "path": "vendor/fm1/recovery/fm1_rescue.py",
            "installed": (ROOT_DIR / "vendor/fm1/recovery/fm1_rescue.py").exists(),
            "cmd": "sudo python3 vendor/fm1/recovery/fm1_rescue.py --check build/FM1_MODULAR_RACK.fwsc",
        },
        {
            "name": "Cross-Platform Unbricker",
            "path": "vendor/fm1/recovery/MvaveFM1Unbricker/fm1_unbrick.py",
            "installed": (ROOT_DIR / "vendor/fm1/recovery/MvaveFM1Unbricker/fm1_unbrick.py").exists(),
            "cmd": "python3 vendor/fm1/recovery/MvaveFM1Unbricker/fm1_unbrick.py --dry-run recover build/FM1_MODULAR_RACK.fwsc",
        },
        {
            "name": "fm1-emu Hardware Emulator",
            "path": "~/.local/bin/fm1-emu",
            "installed": bool(shutil.which("fm1-emu") or (Path.home() / ".local/bin/fm1-emu").exists()),
            "cmd": "fm1-emu --fwsc build/FM1_MODULAR_RACK.fwsc --ms 750 --wav out.wav --snap 280,700",
        },
        {
            "name": "MvaveFM1-Designer Panel Tool",
            "path": "vendor/fm1/MvaveFM1-Designer/index.html",
            "installed": (ROOT_DIR / "vendor/fm1/MvaveFM1-Designer/index.html").exists(),
            "cmd": "Open vendor/fm1/MvaveFM1-Designer/index.html",
        },
    ]
    return {
        "hardware": {
            "device": "M-VAVE FM-1",
            "soc": "JieLi AC791N (pi32v2 dual-core, no hardware FPU — Q15 integer DSP)",
            "display": "240x240 RGB565 ST7789 TFT over SPI1 DMA (30,720 B Dinghy canvas pool)",
            "audio": "44.1 kHz stereo DAC / I2S, 128-sample DMA audio buffer",
            "flash_budget": "~512 KB user app budget (dinghy >515 KiB free; fm1_open 32 KiB VM free)",
            "usb": "USB-C MIDI + SysEx OTA + Mask-ROM Rescue (Hold OCT- on power-on)",
        },
        "buttons": ["OCT-", "OCT+", "FX", "SEL", "ENV", "LFO", "EDIT", "GLO", "HOME", "SAVE", "ARP", "SEQ", "PLAY", "REC"],
        "encoders": ["ENC_SELECT", "ENC_K1", "ENC_K2", "ENC_K3", "ENC_K4", "ENC_VOL", "ENC_PRESETS"],
        "keyboard": "27 velocity-sensitive mini keys (F3..G5) + octave shift",
        "docs": {
            "hardware_specs": (ROOT_DIR / "docs/FM1_HARDWARE_SPECS_AND_MAPPING.md").exists(),
            "community_matrix": (ROOT_DIR / "docs/FM1_COMMUNITY_FEATURES_MATRIX.md").exists(),
        },
        "tools": tools,
    }


class StudioState:
    def __init__(self) -> None:
        start_blank = os.environ.get("FM1_START_BLANK", "0").strip() in ("1", "true", "yes")
        if start_blank:
            self.active_bank_id = "blank-canvas"
            self.project = make_blank_project()
        else:
            self.active_bank_id = "vcv-modular-starter"
            self.project = ensure_project_meta(self._load_default_project())
        self.active_page_index: int = 0
        self.active_note: int | None = None
        self.events: list[dict[str, Any]] = []
        self.clients: set[WebSocket] = set()
        self.last_build: dict[str, Any] | None = None
        self.last_emulation: dict[str, Any] | None = None

    def _load_default_project(self) -> dict[str, Any]:
        starter = BANKS_DIR / "vcv-modular-starter.fm1pack.json"
        if starter.exists():
            return json.loads(starter.read_text(encoding="utf-8"))
        return make_blank_project()

    def record_event(self, actor: str, action: str, detail: str) -> None:
        self.events.append({"ts": round(time.time(), 2), "actor": actor, "action": action, "detail": detail})
        self.events = self.events[-60:]

    def snapshot(self) -> dict[str, Any]:
        ensure_project_meta(self.project)
        return {
            "active_bank_id": self.active_bank_id,
            "active_page_index": self.active_page_index,
            "active_note": self.active_note,
            "project": self.project,
            "catalog": MODULE_CATALOG,
            "mod_sources": MOD_SOURCES,
            "banks": list_banks(),
            "libraries": list_libraries(),
            "snippets": EXAMPLE_SNIPPETS,
            "backups": list_backups(),
            "events": self.events[-20:],
            "toolchain": get_toolchain_status(),
            "fm1_reference": get_fm1_reference(),
            "last_build": self.last_build,
            "last_emulation": self.last_emulation,
        }

    async def broadcast(self, event_type: str = "state_update") -> None:
        payload = json.dumps({"type": event_type, "data": self.snapshot()})
        stale: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_text(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.clients.discard(ws)


def list_banks() -> list[dict[str, Any]]:
    banks: list[dict[str, Any]] = []
    if BANKS_DIR.exists():
        for path in sorted(BANKS_DIR.glob("*.fm1pack.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                banks.append(
                    {
                        "id": data.get("id", path.stem.replace(".fm1pack", "")),
                        "name": data.get("name", path.name),
                        "category": data.get("category", "Custom"),
                        "description": data.get("description", ""),
                        "module_count": len(data.get("modules", [])),
                        "page_count": len(data.get("pages", [])),
                        "file": path.name,
                    }
                )
            except Exception:
                continue
    return banks


def get_toolchain_status() -> dict[str, Any]:
    return {
        "fm1_emu_ready": bool(shutil.which("fm1-emu") or (Path.home() / ".local/bin/fm1-emu").exists()),
        "jieli_toolchain_ready": (Path.home() / ".jieli/toolchain").exists(),
        "ac79_sdk_ready": (Path.home() / "fw-AC79_AIoT_SDK").exists(),
        "vcv_rack_sdk_ready": (ROOT_DIR / "vendor/vcv/Rack-SDK").exists(),
        "vcv_rack_free_ready": (ROOT_DIR / "vendor/vcv/Rack2Free").exists(),
        "colab_cli_ready": bool(shutil.which("colab") or (Path.home() / ".local/bin/colab").exists()),
        "agy_cli_ready": bool(shutil.which("agy") or (Path.home() / ".local/bin/agy").exists()),
        "gitkraken_cli_ready": bool(shutil.which("gk") or (Path.home() / ".local/bin/gk").exists()),
        "gpu_available": bool(shutil.which("nvidia-smi")),
        "gpu_llm_url": os.environ.get("FM1_AGENT_LLM_URL", ""),
    }


def generate_c_header(project: dict[str, Any]) -> str:
    ensure_project_meta(project)
    ui = project["ui_config"]
    feats = project["features"]
    sets = project["settings"]
    tr, tg, tb = _hex_to_rgb(ui.get("accent_hex", "#06b6d4"))
    move_map = {"STANDALONE": 0, "MOVE:DUAL": 1, "MOVE:CTRL": 2}
    move_code = move_map.get(str(sets.get("move_mode", "MOVE:DUAL")).upper(), 1)
    lines = [
        "/* Auto-generated by FM-1 Modular Studio */",
        f"/* Pack: {project.get('name', 'FM-1 Modular')} | BPM: {sets['bpm']} | UI Theme: {ui['theme_name']} */",
        "#pragma once",
        "#include <stdint.h>",
        "",
        f"#define FM1_MODULAR_MODULE_COUNT {len(project.get('modules', []))}",
        f"#define FM1_MODULAR_CABLE_COUNT  {len(project.get('cables', []))}",
        f"#define FM1_MODULAR_MOD_COUNT    {len(project.get('mod_matrix', []))}",
        f"#define FM1_MODULAR_PAGE_COUNT   {len(project.get('pages', []))}",
        "",
        "/* Firmware UI Designer & Global Settings */",
        f"#define FM1_UI_THEME_R           {tr}u",
        f"#define FM1_UI_THEME_G           {tg}u",
        f"#define FM1_UI_THEME_B           {tb}u",
        f"#define FM1_DEFAULT_BPM          {max(40, min(240, int(sets['bpm'])))}u",
        f"#define FM1_DEFAULT_MIDI_CH      {max(0, min(15, int(sets['midi_in_ch']) - 1))}u",
        f"#define FM1_DEFAULT_WIFI_RX      {1 if feats.get('wifi_rx', True) else 0}u",
        f"#define FM1_DEFAULT_LINK_SYNC    {1 if feats.get('link_sync', True) else 0}u",
        f"#define FM1_DEFAULT_MIDI_THRU    {1 if feats.get('midi_soft_thru', True) else 0}u",
        f"#define FM1_DEFAULT_MOVE_MODE    {move_code}u",
        f"#define FM1_FEAT_PATHFINDER      {1 if feats.get('pathfinder_16', True) else 0}u",
        f"#define FM1_FEAT_EUCLID          {1 if feats.get('euclid_seed', True) else 0}u",
        f"#define FM1_FEAT_TAPE_DELAY      {1 if feats.get('tape_delay', True) else 0}u",
        "",
        "typedef struct {",
        "    const char* id;",
        "    const char* type;",
        "    const char* label;",
        "    int32_t params_q10[4]; /* normalized 0..1000 fixed-point for pi32v2 */",
        "} fm1_mod_desc_t;",
        "",
        "typedef struct {",
        "    const char* name;",
        "    const char* k1_label;",
        "    const char* k2_label;",
        "    const char* k3_label;",
        "    const char* k4_label;",
        "} fm1_page_desc_t;",
        "",
        "static const fm1_mod_desc_t FM1_RACK_MODULES[] = {",
    ]
    for mod in project.get("modules", []):
        spec = MODULE_CATALOG.get(mod["type"], {})
        ranges = spec.get("param_ranges", {})
        qvals = []
        for pk, pv in list(mod.get("params", {}).items())[:4]:
            mn, mx = ranges.get(pk, [0.0, 1.0])
            norm = max(0.0, min(1.0, (float(pv) - mn) / (mx - mn if mx > mn else 1.0)))
            qvals.append(int(round(norm * 1000)))
        while len(qvals) < 4:
            qvals.append(0)
        pstr = ", ".join(str(v) for v in qvals)
        lines.append(
            f'    {{ "{mod["id"]}", "{mod["type"]}", "{mod.get("label", mod["id"])}", {{ {pstr} }} }},'
        )
    lines.append("};")
    lines.append("")
    lines.append("static const fm1_page_desc_t FM1_HARDWARE_PAGES[] = {")
    for pg in project.get("pages", []):
        knobs = pg.get("knobs", {})
        k = [knobs.get(f"K{i}", {}).get("label", f"K{i}")[:6] for i in range(1, 5)]
        lines.append(
            f'    {{ "{pg.get("name", "PAGE")[:14]}", "{k[0]}", "{k[1]}", "{k[2]}", "{k[3]}" }},'
        )
    lines.append("};")
    lines.append("")
    return "\n".join(lines)


def generate_rust_patch(project: dict[str, Any]) -> str:
    lines = [
        "// Auto-generated by FM-1 Modular Studio",
        f"// Pack: {project.get('name', 'FM-1 Modular')}",
        "use fm1_dsp_core::Fm1ModularVoice;",
        "",
        "pub fn apply_studio_patch(voice: &mut Fm1ModularVoice) {",
    ]
    for mod in project.get("modules", []):
        t = mod.get("type")
        p = mod.get("params", {})
        if t == "vco_polyblep":
            lines.append(f"    voice.vco.morph = {float(p.get('morph', 0.66)):.4};")
            lines.append(f"    voice.vco.pw = {float(p.get('pw', 0.5)):.4};")
        elif t == "wt_morph":
            lines.append(f"    voice.wt_morph.wt_pos = {float(p.get('wt_pos', 0.35)):.4};")
            lines.append(f"    voice.wt_morph.warp = {float(p.get('warp', 0.22)):.4};")
            lines.append(f"    voice.wt_morph.unison_detune = {float(p.get('unison', 0.25)) * 0.02:.5};")
        elif t == "zdf_svf":
            lines.append(f"    voice.svf.cutoff_hz = {float(p.get('cutoff', 1850)):.2};")
            lines.append(f"    voice.svf.resonance = {float(p.get('resonance', 0.38)):.4};")
            lines.append(f"    voice.drive = {float(p.get('drive', 1.3)):.4};")
            lines.append(f"    voice.filter_mode = {int(p.get('mode', 0))};")
        elif t == "ladder_24db":
            lines.append(f"    voice.ladder.cutoff_hz = {float(p.get('cutoff', 1200)):.2};")
            lines.append(f"    voice.ladder.resonance = {float(p.get('resonance', 0.44)):.4};")
            lines.append(f"    voice.ladder.drive = {float(p.get('drive', 1.6)):.4};")
            lines.append("    voice.filter_mode = 3;")
        elif t == "adsr_env":
            lines.append(f"    voice.amp_env.attack_s = {float(p.get('attack', 0.01)):.4};")
            lines.append(f"    voice.amp_env.decay_s = {float(p.get('decay', 0.28)):.4};")
            lines.append(f"    voice.amp_env.sustain = {float(p.get('sustain', 0.62)):.4};")
            lines.append(f"    voice.amp_env.release_s = {float(p.get('release', 0.38)):.4};")
    lines.append("}")
    return "\n".join(lines) + "\n"


app = FastAPI(title="FM-1 Modular Studio", version="1.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
state = StudioState()


class AddModuleReq(BaseModel):
    type: str
    label: str | None = None
    actor: str = "user"


class SetParamReq(BaseModel):
    module_id: str
    param: str
    value: float
    actor: str = "user"


class ConnectCableReq(BaseModel):
    from_module: str
    from_port: str
    to_module: str
    to_port: str
    color: str = "#38bdf8"
    actor: str = "user"


class ModRouteReq(BaseModel):
    source: str
    target_module: str
    target_param: str
    amount: float = 0.35
    actor: str = "user"


class PageUpdateReq(BaseModel):
    page_index: int = 0
    name: str | None = None
    accent: str | None = None
    knobs: dict[str, dict[str, str]] | None = None
    buttons: dict[str, str] | None = None
    actor: str = "user"


class SaveBankReq(BaseModel):
    id: str
    name: str
    category: str = "Custom"
    description: str = ""
    actor: str = "user"


class PlainEnglishReq(BaseModel):
    prompt: str
    actor: str = "user"


class BuildFirmwareReq(BaseModel):
    target: str = "modular_rack"  # "modular_rack" or "fm1_open"
    actor: str = "user"


class EmulateReq(BaseModel):
    firmware_path: str | None = None
    ms: int = Field(default=600, ge=150, le=3000)
    keys: str = "120-520:midi:903c64,180-520:midi:904064,240-520:midi:904364,300:enc2:+4"
    actor: str = "user"


@app.get("/api/state")
async def api_state() -> dict[str, Any]:
    return state.snapshot()


@app.get("/api/catalog")
async def api_catalog() -> dict[str, Any]:
    return {"modules": MODULE_CATALOG, "mod_sources": MOD_SOURCES}


@app.get("/api/banks")
async def api_banks() -> dict[str, Any]:
    return {"banks": list_banks()}


@app.post("/api/banks/{bank_id}/load")
async def api_load_bank(bank_id: str, actor: str = "user") -> dict[str, Any]:
    path = BANKS_DIR / f"{bank_id}.fm1pack.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Bank '{bank_id}' not found")
    state.project = json.loads(path.read_text(encoding="utf-8"))
    state.project.setdefault("mod_matrix", [])
    state.active_bank_id = bank_id
    state.active_page_index = 0
    state.record_event(actor, "load_bank", f"Loaded bank '{state.project.get('name', bank_id)}'")
    await state.broadcast()
    return state.snapshot()


@app.post("/api/banks/save")
async def api_save_bank(req: SaveBankReq) -> dict[str, Any]:
    safe_id = "".join(c for c in req.id.lower() if c.isalnum() or c in "-_") or f"pack-{int(time.time())}"
    state.project["id"] = safe_id
    state.project["name"] = req.name
    state.project["category"] = req.category
    state.project["description"] = req.description
    BANKS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = BANKS_DIR / f"{safe_id}.fm1pack.json"
    out_path.write_text(json.dumps(state.project, indent=2) + "\n", encoding="utf-8")
    state.active_bank_id = safe_id
    state.record_event(req.actor, "save_bank", f"Saved bank '{req.name}' ({out_path.name})")
    await state.broadcast()
    return {"saved": str(out_path), "state": state.snapshot()}


@app.post("/api/modules/add")
async def api_add_module(req: AddModuleReq) -> dict[str, Any]:
    if req.type not in MODULE_CATALOG:
        raise HTTPException(status_code=400, detail=f"Unknown module type '{req.type}'")
    spec = MODULE_CATALOG[req.type]
    existing_ids = {m["id"] for m in state.project["modules"]}
    idx = 1
    while f"{req.type}_{idx}" in existing_ids:
        idx += 1
    mod_id = f"{req.type}_{idx}"
    mod = {
        "id": mod_id,
        "type": req.type,
        "label": req.label or spec["name"],
        "hp": spec["hp"],
        "color": spec["color"],
        "params": dict(spec["default_params"]),
    }
    state.project["modules"].append(mod)
    state.record_event(req.actor, "add_module", f"Added {mod['label']} ({mod_id})")
    await state.broadcast()
    return {"module": mod, "state": state.snapshot()}


@app.delete("/api/modules/{module_id}")
async def api_remove_module(module_id: str, actor: str = "user") -> dict[str, Any]:
    before = len(state.project["modules"])
    state.project["modules"] = [m for m in state.project["modules"] if m["id"] != module_id]
    if len(state.project["modules"]) == before:
        raise HTTPException(status_code=404, detail=f"Module '{module_id}' not found")
    state.project["cables"] = [
        c for c in state.project["cables"] if c["from_module"] != module_id and c["to_module"] != module_id
    ]
    state.project["mod_matrix"] = [
        r for r in state.project.get("mod_matrix", []) if r["target_module"] != module_id
    ]
    state.record_event(actor, "remove_module", f"Removed module {module_id}")
    await state.broadcast()
    return state.snapshot()


@app.post("/api/params/set")
async def api_set_param(req: SetParamReq) -> dict[str, Any]:
    for mod in state.project["modules"]:
        if mod["id"] == req.module_id:
            mod.setdefault("params", {})[req.param] = req.value
            state.record_event(req.actor, "set_param", f"{req.module_id}.{req.param} = {req.value}")
            await state.broadcast()
            return {"module": mod, "state": state.snapshot()}
    raise HTTPException(status_code=404, detail=f"Module '{req.module_id}' not found")


@app.post("/api/cables/connect")
async def api_connect_cable(req: ConnectCableReq) -> dict[str, Any]:
    cable_id = f"c_{int(time.time() * 1000) % 100000}"
    cable = {
        "id": cable_id,
        "from_module": req.from_module,
        "from_port": req.from_port,
        "to_module": req.to_module,
        "to_port": req.to_port,
        "color": req.color,
    }
    state.project["cables"].append(cable)
    state.record_event(
        req.actor,
        "connect_cable",
        f"{req.from_module}.{req.from_port} -> {req.to_module}.{req.to_port}",
    )
    await state.broadcast()
    return {"cable": cable, "state": state.snapshot()}


@app.delete("/api/cables/{cable_id}")
async def api_disconnect_cable(cable_id: str, actor: str = "user") -> dict[str, Any]:
    state.project["cables"] = [c for c in state.project["cables"] if c["id"] != cable_id]
    state.record_event(actor, "disconnect_cable", f"Disconnected cable {cable_id}")
    await state.broadcast()
    return state.snapshot()


@app.post("/api/modmatrix/add")
async def api_add_mod_route(req: ModRouteReq) -> dict[str, Any]:
    mm = state.project.setdefault("mod_matrix", [])
    for row in mm:
        if (
            row["source"] == req.source
            and row["target_module"] == req.target_module
            and row["target_param"] == req.target_param
        ):
            row["amount"] = max(-1.0, min(1.0, req.amount))
            state.record_event(req.actor, "mod_route", f"{req.source} -> {req.target_module}.{req.target_param} ({row['amount']:+.2f})")
            await state.broadcast()
            return {"mod_matrix": mm, "state": state.snapshot()}
    mm.append(
        {
            "source": req.source,
            "target_module": req.target_module,
            "target_param": req.target_param,
            "amount": max(-1.0, min(1.0, req.amount)),
        }
    )
    state.record_event(req.actor, "mod_route", f"{req.source} -> {req.target_module}.{req.target_param} ({req.amount:+.2f})")
    await state.broadcast()
    return {"mod_matrix": mm, "state": state.snapshot()}


@app.delete("/api/modmatrix/{idx}")
async def api_remove_mod_route(idx: int, actor: str = "user") -> dict[str, Any]:
    mm = state.project.setdefault("mod_matrix", [])
    if 0 <= idx < len(mm):
        removed = mm.pop(idx)
        state.record_event(actor, "remove_mod_route", f"Removed {removed['source']} -> {removed['target_module']}.{removed['target_param']}")
        await state.broadcast()
    return state.snapshot()


@app.post("/api/pages/select/{page_index}")
async def api_select_page(page_index: int, actor: str = "user") -> dict[str, Any]:
    pages = state.project.get("pages", [])
    if not pages:
        return state.snapshot()
    state.active_page_index = max(0, min(page_index, len(pages) - 1))
    state.record_event(actor, "select_page", f"Page {state.active_page_index + 1}: {pages[state.active_page_index]['name']}")
    await state.broadcast()
    return state.snapshot()


@app.post("/api/pages/update")
async def api_update_page(req: PageUpdateReq) -> dict[str, Any]:
    pages = state.project.setdefault("pages", [])
    while len(pages) <= req.page_index:
        pages.append(
            {
                "id": f"page_{len(pages) + 1}",
                "name": f"PAGE {len(pages) + 1}",
                "accent": "#38bdf8",
                "knobs": {},
                "buttons": {},
            }
        )
    pg = pages[req.page_index]
    if req.name is not None:
        pg["name"] = req.name
    if req.accent is not None:
        pg["accent"] = req.accent
    if req.knobs is not None:
        pg["knobs"] = req.knobs
    if req.buttons is not None:
        pg["buttons"] = req.buttons
    state.active_page_index = req.page_index
    state.record_event(req.actor, "update_page", f"Updated page '{pg['name']}'")
    await state.broadcast()
    return {"page": pg, "state": state.snapshot()}


class UiDesignReq(BaseModel):
    theme_name: str | None = None
    accent_hex: str | None = None
    bg_hex: str | None = None
    viewport: str | None = None
    meter_style: str | None = None
    header_badge: str | None = None
    show_midi_strip: bool | None = None
    actor: str = "user"


class FeatureToggleReq(BaseModel):
    feature: str
    enabled: bool
    actor: str = "user"


class SettingsUpdateReq(BaseModel):
    bpm: int | None = None
    polyphony: int | None = None
    midi_in_ch: int | None = None
    midi_out_ch: int | None = None
    move_mode: str | None = None
    sample_rate: int | None = None
    lcd_brightness: int | None = None
    master_gain: float | None = None
    actor: str = "user"


@app.post("/api/ui/design")
async def api_design_ui(req: UiDesignReq) -> dict[str, Any]:
    ensure_project_meta(state.project)
    ui = state.project["ui_config"]
    updates = req.model_dump(exclude={"actor"}, exclude_none=True)
    ui.update(updates)
    if req.accent_hex and state.project.get("pages"):
        state.project["pages"][state.active_page_index]["accent"] = req.accent_hex
    state.record_event(req.actor, "design_ui", f"UI -> {ui['theme_name']} ({ui['accent_hex']}, view={ui['viewport']})")
    await state.broadcast()
    return {"ui_config": ui, "state": state.snapshot()}


@app.post("/api/features/toggle")
async def api_toggle_feature(req: FeatureToggleReq) -> dict[str, Any]:
    ensure_project_meta(state.project)
    state.project["features"][req.feature] = bool(req.enabled)
    state.record_event(req.actor, "feature_toggle", f"Feature '{req.feature}' -> {'ON' if req.enabled else 'OFF'}")
    await state.broadcast()
    return {"features": state.project["features"], "state": state.snapshot()}


@app.post("/api/settings/update")
async def api_update_settings(req: SettingsUpdateReq) -> dict[str, Any]:
    ensure_project_meta(state.project)
    sets = state.project["settings"]
    updates = req.model_dump(exclude={"actor"}, exclude_none=True)
    sets.update(updates)
    if "bpm" in updates:
        state.project["bpm"] = int(updates["bpm"])
    state.record_event(req.actor, "settings", f"Updated settings: {updates}")
    await state.broadcast()
    return {"settings": sets, "state": state.snapshot()}


@app.post("/api/agent/command")
async def api_plain_english_command(req: PlainEnglishReq) -> dict[str, Any]:
    ensure_project_meta(state.project)
    text = req.prompt.lower().strip()
    actions: list[str] = []

    # 1. Process Blank Canvas reset FIRST so subsequent theme, BPM, snippet, and module commands apply cleanly!
    is_blank_req = any(k in text for k in ("blank canvas", "black canvas", "new blank", "clear canvas", "start from scratch"))
    if is_blank_req:
        await api_new_blank_project(NewProjectReq(name="Custom FM-1 Firmware", actor=req.actor))
        actions.append("Reset workspace to Blank Black Canvas")

    # 2. Optional Colab GPU / Gemini LLM planner (google.colab.ai bridge or Ollama)
    llm_url = os.environ.get("FM1_AGENT_LLM_URL", "").strip()
    if llm_url:
        try:
            model = os.environ.get("FM1_AGENT_LLM_MODEL", "qwen2.5:3b")
            sys_msg = (
                "Return ONLY compact JSON with optional keys: theme_name, accent_hex, viewport "
                "(scope|pathfinder|euclid|spectrum), meter_style (bars|blocks|needle), bpm (int), "
                "move_mode (STANDALONE|MOVE:DUAL|MOVE:CTRL), features (dict[str,bool]), add_modules (list[str])."
            )
            async with httpx.AsyncClient(timeout=12.0) as client:
                r = await client.post(
                    llm_url,
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": sys_msg},
                            {"role": "user", "content": req.prompt},
                        ],
                        "stream": False,
                    },
                )
                if r.status_code == 200:
                    body = r.json()
                    content = (
                        body.get("message", {}).get("content")
                        or body.get("choices", [{}])[0].get("message", {}).get("content", "")
                    )
                    m_json = re.search(r"\{.*\}", content, re.S)
                    if m_json:
                        plan = json.loads(m_json.group(0))
                        ui_keys = {k: plan[k] for k in ("theme_name", "accent_hex", "viewport", "meter_style") if k in plan}
                        if ui_keys:
                            await api_design_ui(UiDesignReq(**ui_keys, actor="colab-gpu-agent"))
                            actions.append(f"GPU Agent UI -> {ui_keys}")
                        set_keys = {k: plan[k] for k in ("bpm", "move_mode", "polyphony", "midi_in_ch") if k in plan}
                        if set_keys:
                            await api_update_settings(SettingsUpdateReq(**set_keys, actor="colab-gpu-agent"))
                            actions.append(f"GPU Agent settings -> {set_keys}")
                        for fk, fv in (plan.get("features") or {}).items():
                            await api_toggle_feature(FeatureToggleReq(feature=fk, enabled=bool(fv), actor="colab-gpu-agent"))
                            actions.append(f"GPU Agent feature {fk}={'ON' if fv else 'OFF'}")
                        for mt in plan.get("add_modules") or []:
                            if mt in MODULE_CATALOG:
                                await api_add_module(AddModuleReq(type=mt, actor="colab-gpu-agent"))
                                actions.append(f"GPU Agent added module {mt}")
        except Exception:
            pass

    # 3. Explicit bank loading (only when user asks to load a bank/pack/preset and not starting from blank canvas)
    wants_bank = (not is_blank_req) and any(w in text for w in ("load ", "bank", "pack", "preset", "starter"))
    if wants_bank:
        if "pathfinder" in text or "generative" in text:
            await api_load_bank("pathfinder-generative-live", actor=req.actor)
            actions.append("Loaded Pathfinder-16 + Euclid + Move Live pack")
        elif "dual" in text or "analog" in text or "brass" in text:
            await api_load_bank("dual-sync-analog-brass", actor=req.actor)
            actions.append("Loaded Dual-Sync Analog Poly-Mod Brass pack")
        elif "wavetable" in text or "bass" in text or "wobble" in text:
            await api_load_bank("wavetable-morph-bass", actor=req.actor)
            actions.append("Loaded Wavetable Morph Sub-Bass pack")
        elif "starter" in text or "vcv" in text:
            await api_load_bank("vcv-modular-starter", actor=req.actor)
            actions.append("Loaded VCV Rack 2 Starter Modular pack")

    # 4. Library Import & Snippet Insertion commands via AI Agent
    if "import" in text:
        for lib in list_libraries():
            if not lib.get("clonable", True):
                continue
            short = lib["repo"].split("/")[-1].lower()
            if short in text or lib["repo"].lower() in text:
                await api_import_library(ImportLibraryReq(repo=lib["repo"], actor=req.actor))
                actions.append(f"Imported library {lib['repo']}")
    if "snippet" in text or "example" in text:
        snip_hints = [
            ("q15_fm_op", ("fm ", "2-op", "operator", "q15_fm")),
            ("q15_svf_filter", ("svf", "chamberlin", "filter snippet")),
            ("pathfinder_step", ("pathfinder snippet", "matrix snippet")),
            ("euclid_rhythm", ("euclid", "bjorklund", "polyrhythm")),
            ("tft_scope_widget", ("tft", "screen", "lcd", "widget")),
            ("midi_soft_thru", ("midi", "thru")),
            ("rust_wt_osc", ("rust", "wavetable", "morph")),
        ]
        matched_id = None
        for sid, hints in snip_hints:
            if sid in text or any(h in text for h in hints):
                matched_id = sid
                break
        if matched_id:
            await api_insert_snippet(InsertSnippetReq(snippet_id=matched_id, add_module=True, actor=req.actor))
            sn_name = next((s["name"] for s in EXAMPLE_SNIPPETS if s["id"] == matched_id), matched_id)
            actions.append(f"Inserted example snippet '{sn_name}'")

    # 5. UI Designer commands
    theme_map = [
        (("purple", "violet", "synthwave", "neon"), ("Synth Violet", "#a855f7")),
        (("green", "lime", "acid", "emerald"), ("Acid Lime", "#10b981")),
        (("amber", "orange", "gold", "warm"), ("Studio Amber", "#f59e0b")),
        (("red", "crimson", "rose"), ("Crimson Synth", "#f43f5e")),
        (("cyan", "blue", "cyber"), ("Cyber Cyan", "#06b6d4")),
        (("mono", "white", "oled"), ("Mono OLED", "#e2e8f0")),
    ]
    for keywords, (tname, thex) in theme_map:
        if any(k in text for k in keywords):
            await api_design_ui(UiDesignReq(theme_name=tname, accent_hex=thex, actor=req.actor))
            actions.append(f"Set 240x240 UI theme to {tname} ({thex})")
            break
    for vp in ("pathfinder", "euclid", "spectrum", "scope"):
        if f"{vp} view" in text or f"viewport {vp}" in text or (vp in ("spectrum", "scope") and vp in text):
            await api_design_ui(UiDesignReq(viewport=vp, actor=req.actor))
            actions.append(f"Set 240x240 viewport widget to {vp}")
            break
    if "block" in text and ("meter" in text or "ui" in text):
        await api_design_ui(UiDesignReq(meter_style="blocks", actor=req.actor))
        actions.append("Set K1-K4 meter style to segmented blocks")
    elif "needle" in text or "dial" in text:
        await api_design_ui(UiDesignReq(meter_style="needle", actor=req.actor))
        actions.append("Set K1-K4 meter style to rotary needle dials")

    # 6. Settings commands (BPM, MIDI channel, Move mode, Polyphony)
    m_bpm = re.search(r"\b(?:bpm|tempo)\s*(?:to|=)?\s*(\d{2,3})\b|\b(\d{2,3})\s*bpm\b", text)
    if m_bpm:
        bpm_val = max(40, min(240, int(m_bpm.group(1) or m_bpm.group(2))))
        await api_update_settings(SettingsUpdateReq(bpm=bpm_val, actor=req.actor))
        actions.append(f"Set firmware tempo to {bpm_val} BPM")
    m_ch = re.search(r"\bmidi\s*(?:ch|channel)\s*(\d{1,2})\b", text)
    if m_ch:
        ch_val = max(1, min(16, int(m_ch.group(1))))
        await api_update_settings(SettingsUpdateReq(midi_in_ch=ch_val, midi_out_ch=ch_val, actor=req.actor))
        actions.append(f"Set MIDI IN/OUT channel to {ch_val}")
    if "move" in text and "ctrl" in text:
        await api_update_settings(SettingsUpdateReq(move_mode="MOVE:CTRL", actor=req.actor))
        actions.append("Switched Move bridge to MOVE:CTRL mode")
    elif "move" in text and "dual" in text:
        await api_update_settings(SettingsUpdateReq(move_mode="MOVE:DUAL", actor=req.actor))
        actions.append("Switched Move bridge to MOVE:DUAL mode")
    elif "standalone" in text:
        await api_update_settings(SettingsUpdateReq(move_mode="STANDALONE", actor=req.actor))
        actions.append("Switched Move bridge to STANDALONE mode")

    # 7. Feature toggles
    disable = any(w in text for w in ("disable", "turn off", "off ", "remove"))
    for kw, fkey in (
        ("wifi", "wifi_rx"),
        ("link", "link_sync"),
        ("thru", "midi_soft_thru"),
        ("move", "move_bridge"),
        ("euclid", "euclid_seed"),
        ("pathfinder", "pathfinder_16"),
    ):
        if kw in text and any(w in text for w in ("enable", "disable", "turn on", "turn off", "toggle")):
            await api_toggle_feature(FeatureToggleReq(feature=fkey, enabled=not disable, actor=req.actor))
            actions.append(f"{'Disabled' if disable else 'Enabled'} firmware feature '{fkey}'")

    # 8. Module additions
    if "euclid" in text and not any(m["type"] == "euclid_pulse" for m in state.project["modules"]):
        await api_add_module(AddModuleReq(type="euclid_pulse", label="EUCLID", actor=req.actor))
        actions.append("Added Euclid + Seed Polyrhythm Generator")
    if "sculptor" in text or "shaper" in text:
        await api_add_module(AddModuleReq(type="mod_sculptor", label="SCULPTOR", actor=req.actor))
        actions.append("Added Mod-Sculptor Envelope/LFO Shaper")
    if ("move" in text or "wifi" in text or "wireless" in text) and not any(
        m["type"] == "wifi_move_io" for m in state.project["modules"]
    ):
        await api_add_module(AddModuleReq(type="wifi_move_io", label="WIFI/MOVE", actor=req.actor))
        actions.append("Added Wi-Fi / MIDI / Move Hardware Bridge")
    if "ladder" in text and not any(m["type"] == "ladder_24db" for m in state.project["modules"]):
        await api_add_module(AddModuleReq(type="ladder_24db", label="24dB LADDER", actor=req.actor))
        actions.append("Added 24dB Transistor Ladder filter")
    if "braids" in text or "mutable" in text:
        await api_add_module(AddModuleReq(type="mutable_braids", label="BRAIDS", actor=req.actor))
        actions.append("Added Mutable Braids Macro Oscillator")
    if "delay" in text and not any(m["type"] == "tape_delay" for m in state.project["modules"]):
        await api_add_module(AddModuleReq(type="tape_delay", label="TAPE DLY", actor=req.actor))
        actions.append("Added Stereo Tape Delay")
    if "crush" in text or "drive" in text or "distort" in text:
        await api_add_module(AddModuleReq(type="fx_drive_crush", label="DRIVE/CRUSH", actor=req.actor))
        actions.append("Added SST Drive & Bitcrusher")
    if "vco" in text or "oscillator" in text:
        if not any(m["type"] == "vco_polyblep" for m in state.project["modules"]):
            await api_add_module(AddModuleReq(type="vco_polyblep", label="VCO 1", actor=req.actor))
            actions.append("Added VCV PolyBLEP VCO")
    if "filter" in text or "svf" in text:
        if not any(m["type"] in ("zdf_svf", "ladder_24db") for m in state.project["modules"]):
            await api_add_module(AddModuleReq(type="zdf_svf", label="ZDF SVF", actor=req.actor))
            actions.append("Added ZDF State-Variable Filter")
    if not actions:
        state.record_event(req.actor, "note", f"Agent prompt logged: {req.prompt}")
        actions.append("Prompt logged to live Agent Feed (use MCP tools or Colab GPU LLM for custom DSP & UI edits)")
        await state.broadcast()
    return {"actions": actions, "state": state.snapshot()}


class NewProjectReq(BaseModel):
    name: str = "Untitled FM-1 Firmware"
    actor: str = "user"


class ImportProjectReq(BaseModel):
    project: dict[str, Any]
    actor: str = "user"


class CustomCodeReq(BaseModel):
    custom_code: str
    actor: str = "user"


class ImportLibraryReq(BaseModel):
    repo: str
    actor: str = "user"


class InsertSnippetReq(BaseModel):
    snippet_id: str
    add_module: bool = True
    actor: str = "user"


class SaveBackupReq(BaseModel):
    name: str = ""
    target: str = "modular_rack"
    actor: str = "user"


class RestoreUploadReq(BaseModel):
    filename: str
    data_b64: str
    actor: str = "user"


@app.post("/api/project/new")
async def api_new_blank_project(req: NewProjectReq) -> dict[str, Any]:
    state.project = make_blank_project(req.name)
    state.active_bank_id = "blank-canvas"
    state.active_page_index = 0
    state.record_event(req.actor, "new_project", f"Started Blank Black Canvas '{req.name}'")
    await state.broadcast()
    return {"ok": True, "state": state.snapshot()}


@app.get("/api/project/export")
async def api_export_project() -> JSONResponse:
    ensure_project_meta(state.project)
    fname = re.sub(r"[^a-zA-Z0-9._-]+", "-", state.project.get("name", "fm1-project")).strip("-").lower() or "fm1-project"
    return JSONResponse(
        content=state.project,
        headers={"Content-Disposition": f'attachment; filename="{fname}.fm1proj.json"'},
    )


@app.post("/api/project/import")
async def api_import_project(req: ImportProjectReq) -> dict[str, Any]:
    proj = ensure_project_meta(dict(req.project))
    proj.setdefault("modules", [])
    proj.setdefault("cables", [])
    proj.setdefault("mod_matrix", [])
    proj.setdefault("pages", [])
    state.project = proj
    state.active_bank_id = str(proj.get("id", "imported-project"))
    state.active_page_index = 0
    state.record_event(req.actor, "import_project", f"Loaded project '{proj.get('name', 'Imported')}' ({len(proj['modules'])} modules)")
    await state.broadcast()
    return {"ok": True, "state": state.snapshot()}


@app.post("/api/project/custom_code")
async def api_save_custom_code(req: CustomCodeReq) -> dict[str, Any]:
    ensure_project_meta(state.project)
    state.project["custom_code"] = req.custom_code
    state.record_event(req.actor, "custom_code", f"Updated custom firmware snippets ({len(req.custom_code)} chars)")
    await state.broadcast()
    return {"ok": True, "state": state.snapshot()}


class CloneVcvReq(BaseModel):
    slug: str
    actor: str = "user"


@app.get("/api/fm1/reference")
async def api_fm1_reference() -> dict[str, Any]:
    return get_fm1_reference()


@app.get("/api/vcv/library")
async def api_vcv_library(q: str = "", limit: int = 24) -> dict[str, Any]:
    manifests_dir = ROOT_DIR / "vendor" / "vcv" / "library" / "manifests"
    if not manifests_dir.exists():
        return {"installed": False, "total": 0, "plugins": []}
    ql = q.strip().lower()
    plugins: list[dict[str, Any]] = []
    for mp in sorted(manifests_dir.glob("*.json")):
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        slug = data.get("slug", mp.stem)
        name = data.get("name", slug)
        brand = data.get("brand", "")
        mods = data.get("modules", [])
        hay = f"{slug} {name} {brand} " + " ".join(
            f"{m.get('name', '')} {' '.join(m.get('tags', []))}" for m in mods[:20]
        )
        if ql and ql not in hay.lower():
            continue
        plugins.append(
            {
                "slug": slug,
                "name": name,
                "brand": brand,
                "license": data.get("license", ""),
                "modules": len(mods),
                "open_source": bool(data.get("sourceUrl")),
                "source_url": data.get("sourceUrl", ""),
            }
        )
        if len(plugins) >= max(1, min(100, limit)):
            break
    return {"installed": True, "total": len(plugins), "plugins": plugins}


@app.post("/api/vcv/library/clone")
async def api_vcv_library_clone(req: CloneVcvReq) -> dict[str, Any]:
    safe_slug = re.sub(r"[^a-zA-Z0-9._-]+", "", req.slug)
    if not safe_slug:
        raise HTTPException(status_code=400, detail="Invalid VCV plugin slug")
    proc = await asyncio.to_thread(
        subprocess.run,
        ["python3", str(ROOT_DIR / "scripts" / "vcv_library_fetch.py"), "clone", safe_slug],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=150,
    )
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=f"VCV clone failed: {proc.stderr or proc.stdout}")
    state.record_event(req.actor, "clone_vcv", f"Cloned VCV Library plugin '{safe_slug}'")
    await state.broadcast()
    return {"ok": True, "slug": safe_slug, "output": (proc.stdout or "").strip()[-400:], "state": state.snapshot()}


@app.get("/api/libraries")
async def api_list_libraries() -> list[dict[str, Any]]:
    return list_libraries()


@app.post("/api/libraries/import")
async def api_import_library(req: ImportLibraryReq) -> dict[str, Any]:
    libs = list_libraries()
    match = next((l for l in libs if l["repo"].lower() == req.repo.lower()), None)
    if not match:
        raise HTTPException(status_code=404, detail=f"Library '{req.repo}' not found in vendor/MANIFEST.json")
    dest = ROOT_DIR / match["dir"]
    if not dest.exists():
        proc = await asyncio.to_thread(
            subprocess.run,
            ["bash", str(ROOT_DIR / "scripts" / "fetch-vendor.sh"), "--repo", match["repo"], match["dir"]],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=150,
        )
        if proc.returncode != 0:
            raise HTTPException(status_code=500, detail=f"Library import failed: {proc.stderr or proc.stdout}")
    ensure_project_meta(state.project)
    if match["repo"] not in state.project["imported_libraries"]:
        state.project["imported_libraries"].append(match["repo"])
    state.record_event(req.actor, "import_library", f"Imported {match['repo']} -> {match['dir']}")
    await state.broadcast()
    return {"ok": True, "library": match, "state": state.snapshot()}


@app.get("/api/snippets")
async def api_list_snippets() -> list[dict[str, Any]]:
    return EXAMPLE_SNIPPETS


@app.post("/api/snippets/insert")
async def api_insert_snippet(req: InsertSnippetReq) -> dict[str, Any]:
    sn = next((s for s in EXAMPLE_SNIPPETS if s["id"] == req.snippet_id), None)
    if not sn:
        raise HTTPException(status_code=404, detail=f"Snippet '{req.snippet_id}' not found")
    ensure_project_meta(state.project)
    cur = state.project.get("custom_code", "")
    if sn["code"].strip() not in cur:
        state.project["custom_code"] = (cur.rstrip() + "\n\n" + sn["code"]).lstrip()
    if req.add_module and sn.get("module_type") and sn["module_type"] in MODULE_CATALOG:
        if not any(m["type"] == sn["module_type"] for m in state.project["modules"]):
            await api_add_module(AddModuleReq(type=sn["module_type"], actor=req.actor))
    state.record_event(req.actor, "insert_snippet", f"Inserted snippet '{sn['name']}'")
    await state.broadcast()
    return {"ok": True, "snippet": sn, "state": state.snapshot()}


@app.get("/api/firmware/backups")
async def api_list_backups() -> list[dict[str, Any]]:
    return list_backups()


@app.post("/api/firmware/backup/save")
async def api_save_backup(req: SaveBackupReq) -> dict[str, Any]:
    src = (
        ROOT_DIR / "build" / "FM1_MODULAR_OPEN.fwsc"
        if req.target == "fm1_open"
        else ROOT_DIR / "build" / "FM1_MODULAR_RACK.fwsc"
    )
    if not src.exists():
        raise HTTPException(status_code=404, detail="No compiled .fwsc found yet — click Export as Firmware first.")
    ts = time.strftime("%Y%m%d-%H%M%S")
    clean = re.sub(r"[^a-zA-Z0-9._-]+", "_", req.name).strip("_") if req.name else f"{src.stem}_{ts}"
    if not clean.endswith(".fwsc"):
        clean += ".fwsc"
    dst = BACKUP_DIR / clean
    shutil.copy2(src, dst)
    state.record_event(req.actor, "backup_firmware", f"Saved restore backup {dst.name} ({dst.stat().st_size} B)")
    await state.broadcast()
    return {"ok": True, "filename": dst.name, "bytes": dst.stat().st_size, "state": state.snapshot()}


@app.post("/api/firmware/restore/upload")
async def api_upload_restore_fwsc(req: RestoreUploadReq) -> dict[str, Any]:
    try:
        raw = base64.b64decode(req.data_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Invalid base64 firmware payload: {exc}") from exc
    if len(raw) < 1024:
        raise HTTPException(status_code=400, detail="Uploaded file is too small to be a valid FM-1 .fwsc image.")
    safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(req.filename).name)
    if not safe.endswith(".fwsc"):
        safe += ".fwsc"
    dst = BACKUP_DIR / safe
    dst.write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()[:16]
    state.record_event(req.actor, "upload_restore", f"Loaded restore image {safe} ({len(raw)} B, sha256:{sha})")
    await state.broadcast()
    return {"ok": True, "filename": safe, "bytes": len(raw), "sha256": sha, "state": state.snapshot()}


@app.get("/api/firmware/restore/download/{filename}")
async def api_download_backup(filename: str) -> FileResponse:
    safe = Path(filename).name
    for folder in (BACKUP_DIR, ROOT_DIR / "build"):
        p = folder / safe
        if p.exists() and p.is_file():
            return FileResponse(p, filename=safe, media_type="application/octet-stream")
    raise HTTPException(status_code=404, detail=f"Firmware file '{safe}' not found")


@app.get("/api/export/c", response_class=PlainTextResponse)
async def api_export_c() -> str:
    code = generate_c_header(state.project)
    (EXPORT_DIR / "generated_fm1_modular.h").write_text(code, encoding="utf-8")
    return code


@app.get("/api/export/rust", response_class=PlainTextResponse)
async def api_export_rust() -> str:
    code = generate_rust_patch(state.project)
    (EXPORT_DIR / "generated_patch.rs").write_text(code, encoding="utf-8")
    return code


@app.post("/api/firmware/build")
async def api_build_firmware(req: BuildFirmwareReq) -> dict[str, Any]:
    # Always export current rack to generated_fm1_modular.h first
    (EXPORT_DIR / "generated_fm1_modular.h").write_text(generate_c_header(state.project), encoding="utf-8")
    script = (
        ROOT_DIR / "firmware" / "build_fm1_open_modular.py"
        if req.target == "fm1_open"
        else ROOT_DIR / "firmware" / "build_fm1_modular_rack.py"
    )
    proc = await asyncio.to_thread(
        subprocess.run,
        ["python3", str(script)],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=f"Build failed:\n{proc.stdout}\n{proc.stderr}")
    res = json.loads(proc.stdout)
    res.setdefault("bytes", res.get("fwsc_bytes", 0))
    res.setdefault("ok", True)
    res["target"] = req.target
    res["download_url"] = f"/api/firmware/download/{req.target}"
    state.last_build = res
    state.record_event(req.actor, "build_firmware", f"Built {Path(res['fwsc']).name} ({res['bytes']} B)")
    await state.broadcast()
    return {**res, "state": state.snapshot()}


@app.get("/api/firmware/download/{target}")
async def api_download_firmware(target: str) -> FileResponse:
    path = (
        ROOT_DIR / "build" / "FM1_MODULAR_OPEN.fwsc"
        if target == "fm1_open"
        else ROOT_DIR / "build" / "FM1_MODULAR_RACK.fwsc"
    )
    if not path.exists():
        raise HTTPException(status_code=404, detail="Firmware not built yet; click Build .fwsc first.")
    return FileResponse(path, filename=path.name, media_type="application/octet-stream")


@app.post("/api/emulate")
async def api_emulate(req: EmulateReq) -> dict[str, Any]:
    emu_bin = shutil.which("fm1-emu") or str(Path.home() / ".local/bin/fm1-emu")
    if not Path(emu_bin).exists():
        return {"ok": False, "error": "fm1-emu binary not found; run env-setup.sh"}
    fw = Path(req.firmware_path) if req.firmware_path else (ROOT_DIR / "build" / "FM1_MODULAR_RACK.fwsc")
    if not fw.exists():
        proc = await asyncio.to_thread(subprocess.run, [emu_bin, "--version"], capture_output=True, text=True, timeout=5)
        return {
            "ok": True,
            "emulator_version": proc.stdout.strip() or proc.stderr.strip(),
            "note": "Build FM1_MODULAR_RACK.fwsc first to run full headless WAV + LCD emulation.",
        }
    (EMU_DIR / "work").mkdir(parents=True, exist_ok=True)
    out_wav = EMU_DIR / "preview.wav"
    snap_ms = max(120, req.ms - 150)
    cmd = [
        emu_bin, "--fwsc", str(fw),
        "--ms", str(req.ms),
        "--keys", req.keys,
        "--wav", str(out_wav),
        "--snap", str(snap_ms),
    ]
    proc = await asyncio.to_thread(subprocess.run, cmd, cwd=str(EMU_DIR), capture_output=True, text=True, timeout=90)
    wav_info: dict[str, Any] = {}
    if out_wav.exists():
        data, sr = sf.read(str(out_wav))
        wav_info = {
            "sample_rate": sr,
            "frames": int(len(data)),
            "peak": round(float(np.max(np.abs(data))) if len(data) else 0.0, 4),
            "rms": round(float(np.sqrt(np.mean(data**2))) if len(data) else 0.0, 4),
            "wav_url": "/api/emulate/preview.wav",
        }
    lcd_bmp = EMU_DIR / "work" / f"lcd_{snap_ms}.bmp"
    lcd_png = EMU_DIR / "lcd_latest.png"
    lcd_ok = False
    if lcd_bmp.exists():
        Image.open(lcd_bmp).save(lcd_png)
        lcd_ok = True
    res = {
        "ok": proc.returncode == 0,
        "fwsc": str(fw),
        "wav": wav_info,
        "lcd_url": f"/api/emulate/lcd.png?t={int(time.time())}" if lcd_ok else None,
        "log": (proc.stdout + "\n" + proc.stderr)[-1200:],
    }
    state.last_emulation = res
    state.record_event(req.actor, "emulate", f"fm1-emu ran {fw.name} ({req.ms}ms, peak={wav_info.get('peak', 0)})")
    await state.broadcast()
    return {**res, "state": state.snapshot()}


@app.get("/api/emulate/lcd.png")
async def api_emu_lcd() -> FileResponse:
    p = EMU_DIR / "lcd_latest.png"
    if not p.exists():
        raise HTTPException(status_code=404, detail="No emulator LCD snapshot yet")
    return FileResponse(p, media_type="image/png")


@app.get("/api/emulate/preview.wav")
async def api_emu_wav() -> FileResponse:
    p = EMU_DIR / "preview.wav"
    if not p.exists():
        raise HTTPException(status_code=404, detail="No emulator WAV yet")
    return FileResponse(p, media_type="audio/wav")


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    state.clients.add(ws)
    try:
        await ws.send_text(json.dumps({"type": "state_update", "data": state.snapshot()}))
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            if msg.get("type") == "note":
                state.active_note = msg.get("midi")
                await state.broadcast("note_update")
            elif msg.get("type") == "ping":
                await ws.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        state.clients.discard(ws)


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("FM1_STUDIO_PORT", "8765"))
    host = os.environ.get("FM1_STUDIO_HOST", "0.0.0.0")
    uvicorn.run(app, host=host, port=port, log_level="info")
