#!/usr/bin/env python3
"""
FM-1 Modular Studio MCP Server (Model Context Protocol)

Lets Antigravity, Colab CLI, and any MCP-capable AI agent:
  - SEE the live state of the FM-1 Modular Studio web editor (modules, cables, mod matrix,
    FM-1 pages, K1-K4/button mappings, active bank, toolchain status, and events)
  - CONTROL the editor in real time (add/remove/swap VCV-style modules, connect patch cables,
    route drag-and-drop modulation matrix sources, edit FM-1 pages/buttons, load/save banks,
    compile real .fwsc firmware images, and run fm1-emu WAV + LCD verification)
"""

from __future__ import annotations

import json
import os
from typing import Any

import httpx
try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP

STUDIO_URL = os.environ.get("FM1_STUDIO_URL", "http://127.0.0.1:8765").rstrip("/")
TIMEOUT = float(os.environ.get("FM1_STUDIO_TIMEOUT", "120"))

mcp = FastMCP("fm1-modular-studio")


def _req(method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
    url = f"{STUDIO_URL}{path}"
    with httpx.Client(timeout=TIMEOUT) as client:
        resp = client.request(method, url, json=payload)
        resp.raise_for_status()
        ct = resp.headers.get("content-type", "")
        if "application/json" in ct:
            return resp.json()
        return resp.text


@mcp.tool()
def studio_get_state() -> str:
    """Inspect the full live state of FM-1 Modular Studio (modules, cables, mod matrix, FM-1 pages, knob/button mappings, active bank, last firmware build, and last fm1-emu run)."""
    return json.dumps(_req("GET", "/api/state"), indent=2)


@mcp.tool()
def studio_new_blank_project(name: str = "Custom FM-1 Firmware") -> str:
    """Reset the Studio workspace to a clean Blank Black Canvas project."""
    return json.dumps(_req("POST", "/api/project/new", {"name": name, "actor": "agent-mcp"}), indent=2)


@mcp.tool()
def studio_export_project() -> str:
    """Export the full current Studio project (.fm1proj.json)."""
    return json.dumps(_req("GET", "/api/project/export"), indent=2)


@mcp.tool()
def studio_fm1_reference() -> str:
    """Return M-VAVE FM-1 hardware specs, 14-button/7-encoder map, flash/Q15 budgets, and verified Flash/Rescue/Unbricker CLI tools."""
    return json.dumps(_req("GET", "/api/fm1/reference"), indent=2)


@mcp.tool()
def studio_list_module_catalog() -> str:
    """List all available modular synth components (VCV PolyBLEP VCO, Wavetable Morph Osc, Dual-Sync Analog Osc, Mutable Braids Macro, ZDF SVF, 24dB Ladder, ADSR, LFO, Stereo Tape Delay, SST Drive & Bitcrusher) and modulation sources."""
    return json.dumps(_req("GET", "/api/catalog"), indent=2)


@mcp.tool()
def studio_add_module(module_type: str, label: str = "") -> str:
    """Add a modular synth component to the live FM-1 rack."""
    payload = {"type": module_type, "label": label or None, "actor": "agent-mcp"}
    return json.dumps(_req("POST", "/api/modules/add", payload), indent=2)


@mcp.tool()
def studio_remove_module(module_id: str) -> str:
    """Remove a module and its connected patch cables / modulation routes from the live rack."""
    return json.dumps(_req("DELETE", f"/api/modules/{module_id}?actor=agent-mcp"), indent=2)


@mcp.tool()
def studio_set_param(module_id: str, param: str, value: float) -> str:
    """Set a parameter value on a module in the live rack."""
    payload = {"module_id": module_id, "param": param, "value": value, "actor": "agent-mcp"}
    return json.dumps(_req("POST", "/api/params/set", payload), indent=2)


@mcp.tool()
def studio_connect_cable(from_module: str, from_port: str, to_module: str, to_port: str, color: str = "#38bdf8") -> str:
    """Patch a CV or audio cable between two modules in the live rack."""
    payload = {
        "from_module": from_module,
        "from_port": from_port,
        "to_module": to_module,
        "to_port": to_port,
        "color": color,
        "actor": "agent-mcp",
    }
    return json.dumps(_req("POST", "/api/cables/connect", payload), indent=2)


@mcp.tool()
def studio_add_mod_route(source: str, target_module: str, target_param: str, amount: float = 0.4) -> str:
    """Add or update a bipolar modulation matrix route (sources: ENV1, LFO1, MACRO1..4, NOTE, VELO, RAND)."""
    payload = {
        "source": source,
        "target_module": target_module,
        "target_param": target_param,
        "amount": amount,
        "actor": "agent-mcp",
    }
    return json.dumps(_req("POST", "/api/modmatrix/add", payload), indent=2)


@mcp.tool()
def studio_configure_page(
    page_index: int,
    name: str,
    knobs_json: str = "",
    buttons_json: str = "",
    accent: str = "#06b6d4",
) -> str:
    """Create or update an FM-1 hardware Page (K1-K4 knob assignments and physical button mappings)."""
    payload: dict[str, Any] = {
        "page_index": page_index,
        "name": name,
        "accent": accent,
        "actor": "agent-mcp",
    }
    if knobs_json:
        payload["knobs"] = json.loads(knobs_json)
    if buttons_json:
        payload["buttons"] = json.loads(buttons_json)
    return json.dumps(_req("POST", "/api/pages/update", payload), indent=2)


@mcp.tool()
def studio_load_bank(bank_id: str) -> str:
    """Load a complete FM-1 modular firmware bank pack (modules, cables, mod matrix, pages, button mappings)."""
    return json.dumps(_req("POST", f"/api/banks/{bank_id}/load?actor=agent-mcp"), indent=2)


@mcp.tool()
def studio_save_bank(bank_id: str, name: str, category: str = "Custom", description: str = "") -> str:
    """Save the current modular rack, pages, and button mappings as a reusable .fm1pack.json bank."""
    payload = {"id": bank_id, "name": name, "category": category, "description": description, "actor": "agent-mcp"}
    return json.dumps(_req("POST", "/api/banks/save", payload), indent=2)


@mcp.tool()
def studio_import_library(repo: str) -> str:
    """Clone (if needed) and link an open-source FM-1, VCV, or DSP library from vendor/MANIFEST.json into the active project."""
    return json.dumps(_req("POST", "/api/libraries/import", {"repo": repo, "actor": "agent-mcp"}), indent=2)


@mcp.tool()
def studio_insert_snippet(snippet_id: str, add_module: bool = True) -> str:
    """Insert an example FM-1 C/Rust DSP or UI snippet into the project buffer (and optionally add its paired module)."""
    return json.dumps(
        _req("POST", "/api/snippets/insert", {"snippet_id": snippet_id, "add_module": add_module, "actor": "agent-mcp"}),
        indent=2,
    )


@mcp.tool()
def studio_search_vcv_library(query: str = "", limit: int = 15) -> str:
    """Search the 646-plugin VCV Rack 2 Library manifests for open-source modular synth algorithms to port to FM-1."""
    return json.dumps(_req("GET", f"/api/vcv/library?q={query}&limit={limit}"), indent=2)


@mcp.tool()
def studio_export_firmware_code(language: str = "both") -> str:
    """Generate Rust and/or C/C++ firmware patch & hardware page header files from the current live rack."""
    out: dict[str, str] = {}
    if language in ("c", "cpp", "both"):
        out["c_header"] = _req("GET", "/api/export/c")
    if language in ("rust", "rs", "both"):
        out["rust_patch"] = _req("GET", "/api/export/rust")
    return json.dumps(out, indent=2)


@mcp.tool()
def studio_build_firmware(target: str = "modular_rack") -> str:
    """Compile the current live modular rack into a flashable .fwsc FM-1 firmware image ('modular_rack' or 'fm1_open')."""
    return json.dumps(_req("POST", "/api/firmware/build", {"target": target, "actor": "agent-mcp"}), indent=2)


@mcp.tool()
def studio_list_backups() -> str:
    """List compiled and uploaded .fwsc firmware images and restore snapshots."""
    return json.dumps(_req("GET", "/api/firmware/backups"), indent=2)


@mcp.tool()
def studio_save_backup(name: str = "", target: str = "modular_rack") -> str:
    """Save a timestamped or named .fwsc restore snapshot for hardware update/recovery."""
    return json.dumps(_req("POST", "/api/firmware/backup/save", {"name": name, "target": target, "actor": "agent-mcp"}), indent=2)


@mcp.tool()
def studio_design_ui(
    theme_name: str = "Cyber Cyan",
    accent_hex: str = "#06b6d4",
    viewport: str = "scope",
    meter_style: str = "bars",
    header_badge: str = "WF+LK",
) -> str:
    """Design the 240x240 FM-1 firmware TFT UI (theme, accent color, viewport widget: scope/pathfinder/euclid/spectrum, meter style: bars/blocks/needle, header badge)."""
    payload = {
        "theme_name": theme_name,
        "accent_hex": accent_hex,
        "viewport": viewport,
        "meter_style": meter_style,
        "header_badge": header_badge,
        "actor": "agent-mcp",
    }
    return json.dumps(_req("POST", "/api/ui/design", payload), indent=2)


@mcp.tool()
def studio_toggle_feature(feature: str, enabled: bool) -> str:
    """Enable or disable a firmware feature (pathfinder_16, euclid_seed, mod_sculptor, midi_io, midi_soft_thru, wifi_rx, link_sync, move_bridge, tape_delay, drive_crush)."""
    return json.dumps(
        _req("POST", "/api/features/toggle", {"feature": feature, "enabled": enabled, "actor": "agent-mcp"}),
        indent=2,
    )


@mcp.tool()
def studio_update_settings(
    bpm: int | None = None,
    polyphony: int | None = None,
    midi_in_ch: int | None = None,
    midi_out_ch: int | None = None,
    move_mode: str | None = None,
    lcd_brightness: int | None = None,
) -> str:
    """Update global FM-1 firmware settings (bpm, polyphony, midi_in_ch, midi_out_ch, move_mode: STANDALONE/MOVE:DUAL/MOVE:CTRL, lcd_brightness)."""
    payload: dict[str, Any] = {"actor": "agent-mcp"}
    for k, v in {
        "bpm": bpm,
        "polyphony": polyphony,
        "midi_in_ch": midi_in_ch,
        "midi_out_ch": midi_out_ch,
        "move_mode": move_mode,
        "lcd_brightness": lcd_brightness,
    }.items():
        if v is not None:
            payload[k] = v
    return json.dumps(_req("POST", "/api/settings/update", payload), indent=2)


@mcp.tool()
def studio_agent_command(prompt: str) -> str:
    """Send a plain-English firmware, UI, feature, or settings instruction to the Studio AI Agent console."""
    return json.dumps(_req("POST", "/api/agent/command", {"prompt": prompt, "actor": "agent-mcp"}), indent=2)


@mcp.tool()
def studio_run_emulator(firmware_path: str = "", ms: int = 600) -> str:
    """Run the Linux fm1-emu emulator headlessly on the compiled .fwsc firmware and return WAV peak/RMS + 240x240 LCD capture."""
    payload = {"firmware_path": firmware_path or None, "ms": ms, "actor": "agent-mcp"}
    return json.dumps(_req("POST", "/api/emulate", payload), indent=2)


if __name__ == "__main__":
    mcp.run()
