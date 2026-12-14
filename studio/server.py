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

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
BANKS_DIR = ROOT_DIR / "banks"
STATIC_DIR = Path(__file__).resolve().parent / "static"
EXPORT_DIR = ROOT_DIR / "build" / "generated"
EMU_DIR = ROOT_DIR / "build" / "emu_studio"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)
(EMU_DIR / "work").mkdir(parents=True, exist_ok=True)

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
}

MOD_SOURCES = ["ENV1", "LFO1", "MACRO1", "MACRO2", "MACRO3", "MACRO4", "NOTE", "VELO", "RAND"]


class StudioState:
    def __init__(self) -> None:
        self.active_bank_id: str = "vcv-modular-starter"
        self.project: dict[str, Any] = self._load_default_project()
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
        return {
            "schema_version": "1.0",
            "id": "default",
            "name": "FM-1 Modular Rack",
            "category": "Modular",
            "author": "User",
            "description": "Default modular firmware project",
            "bpm": 120,
            "modules": [],
            "cables": [],
            "mod_matrix": [],
            "pages": [],
        }

    def record_event(self, actor: str, action: str, detail: str) -> None:
        self.events.append({"ts": round(time.time(), 2), "actor": actor, "action": action, "detail": detail})
        self.events = self.events[-60:]

    def snapshot(self) -> dict[str, Any]:
        return {
            "active_bank_id": self.active_bank_id,
            "active_page_index": self.active_page_index,
            "active_note": self.active_note,
            "project": self.project,
            "catalog": MODULE_CATALOG,
            "mod_sources": MOD_SOURCES,
            "banks": list_banks(),
            "events": self.events[-20:],
            "toolchain": get_toolchain_status(),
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
    }


def generate_c_header(project: dict[str, Any]) -> str:
    lines = [
        "/* Auto-generated by FM-1 Modular Studio */",
        f"/* Pack: {project.get('name', 'FM-1 Modular')} | BPM: {project.get('bpm', 120)} */",
        "#pragma once",
        "#include <stdint.h>",
        "",
        f"#define FM1_MODULAR_MODULE_COUNT {len(project.get('modules', []))}",
        f"#define FM1_MODULAR_CABLE_COUNT  {len(project.get('cables', []))}",
        f"#define FM1_MODULAR_MOD_COUNT    {len(project.get('mod_matrix', []))}",
        f"#define FM1_MODULAR_PAGE_COUNT   {len(project.get('pages', []))}",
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
        k = [knobs.get(f"K{i}", {}).get("label", f"K{i}")[:8] for i in range(1, 5)]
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
            return {"module": mod}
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
    return {"cable": cable}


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
            return {"mod_matrix": mm}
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
    return {"mod_matrix": mm}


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


@app.post("/api/agent/command")
async def api_plain_english_command(req: PlainEnglishReq) -> dict[str, Any]:
    text = req.prompt.lower().strip()
    actions: list[str] = []
    if "dual" in text or "analog" in text or "brass" in text:
        await api_load_bank("dual-sync-analog-brass", actor=req.actor)
        actions.append("Loaded Dual-Sync Analog Poly-Mod Brass pack")
    elif "wavetable" in text or "bass" in text or "wobble" in text:
        await api_load_bank("wavetable-morph-bass", actor=req.actor)
        actions.append("Loaded Wavetable Morph Sub-Bass pack")
    elif "starter" in text or "reset" in text or "vcv" in text:
        await api_load_bank("vcv-modular-starter", actor=req.actor)
        actions.append("Loaded VCV Rack 2 Starter Modular pack")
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
    if not actions:
        state.record_event(req.actor, "note", f"Agent prompt logged: {req.prompt}")
        actions.append("Prompt logged to live Agent Feed (use MCP tools for custom DSP & firmware edits)")
        await state.broadcast()
    return {"actions": actions, "state": state.snapshot()}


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
    proc = subprocess.run(["python3", str(script)], cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=f"Build failed:\n{proc.stdout}\n{proc.stderr}")
    res = json.loads(proc.stdout)
    res["target"] = req.target
    res["download_url"] = f"/api/firmware/download/{req.target}"
    state.last_build = res
    state.record_event(req.actor, "build_firmware", f"Built {Path(res['fwsc']).name} ({res.get('bytes', res.get('fwsc_bytes'))} B)")
    await state.broadcast()
    return res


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
        proc = subprocess.run([emu_bin, "--version"], capture_output=True, text=True, timeout=5)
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
    proc = subprocess.run(cmd, cwd=str(EMU_DIR), capture_output=True, text=True, timeout=90)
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
    return res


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
