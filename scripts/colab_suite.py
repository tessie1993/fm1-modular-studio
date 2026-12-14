#!/usr/bin/env python3
"""
FM-1 Modular Studio — Google Colab Firmware Design Suite Helpers.

Provides clean, tested helpers used by notebooks/FM1_Modular_Studio_Colab.ipynb:
  - Lifecycle management for the Studio FastAPI server (start_studio / stop_studio)
  - Zero-API-key Google Colab AI bridge (`google.colab.ai`) exposed as an OpenAI/Ollama-compatible
    local HTTP endpoint (127.0.0.1:11435/api/chat) so the Studio Web UI and ipywidgets deck can
    call Colab's built-in Gemini models natively (with fallback to Ollama GPU or deterministic NLP)
  - Interactive ipywidgets Firmware Design Deck (240x240 UI Designer, Feature Toggles, Global
    Settings, AI Prompt bar, Build .fwsc, and fm1-emu verification)
  - Side-by-side 240x240 LCD & WAV audio verification helper + Google Drive backup sync
"""

from __future__ import annotations

import http.server
import json
import os
import shutil
import socketserver
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
STUDIO_PORT = int(os.environ.get("FM1_STUDIO_PORT", "8765"))
COLAB_AI_BRIDGE_PORT = int(os.environ.get("FM1_COLAB_AI_BRIDGE_PORT", "11435"))

_STUDIO_PROC: subprocess.Popen[bytes] | None = None
_BRIDGE_SERVER: socketserver.TCPServer | None = None


def in_colab() -> bool:
    try:
        import google.colab  # type: ignore[import-not-found]  # noqa: F401
        return True
    except ImportError:
        return False


def start_colab_ai_bridge(model_name: str = "google/gemini-2.5-flash", port: int = COLAB_AI_BRIDGE_PORT) -> str:
    """Start a local HTTP bridge wrapping `google.colab.ai.generate_text` for FM-1 Studio."""
    global _BRIDGE_SERVER
    url = f"http://127.0.0.1:{port}/api/chat"
    if _BRIDGE_SERVER is not None:
        return url

    try:
        from google.colab import ai as colab_ai  # type: ignore[import-not-found]
    except ImportError:
        return ""

    class _Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
                msgs = body.get("messages") or []
                prompt = "\n\n".join(f"{m.get('role', 'user').upper()}: {m.get('content', '')}" for m in msgs)
                try:
                    reply = colab_ai.generate_text(prompt, model_name=model_name)
                except TypeError:
                    reply = colab_ai.generate_text(prompt)
                payload = json.dumps({"message": {"role": "assistant", "content": str(reply)}}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                err = json.dumps({"error": str(exc)}).encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(err)

    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.TCPServer(("127.0.0.1", port), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _BRIDGE_SERVER = srv
    os.environ["FM1_AGENT_LLM_URL"] = url
    os.environ["FM1_AGENT_LLM_MODEL"] = model_name
    return url


def stop_studio() -> None:
    global _STUDIO_PROC
    if _STUDIO_PROC is not None and _STUDIO_PROC.poll() is None:
        _STUDIO_PROC.terminate()
        try:
            _STUDIO_PROC.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _STUDIO_PROC.kill()
    _STUDIO_PROC = None


def start_studio(port: int = STUDIO_PORT, restart: bool = False, start_blank: bool = True) -> str:
    """Start FM-1 Modular Studio server in the background and wait until /api/state responds."""
    global _STUDIO_PROC
    base_url = f"http://127.0.0.1:{port}"
    if not restart:
        try:
            urllib.request.urlopen(f"{base_url}/api/state", timeout=1)
            return base_url
        except Exception:
            pass
    else:
        stop_studio()

    env = os.environ.copy()
    env["FM1_STUDIO_PORT"] = str(port)
    env["FM1_START_BLANK"] = "1" if start_blank else "0"
    log_path = Path("/tmp/fm1_studio.log")
    _STUDIO_PROC = subprocess.Popen(
        ["python3", str(ROOT_DIR / "studio" / "server.py")],
        cwd=str(ROOT_DIR),
        env=env,
        stdout=open(log_path, "wb"),
        stderr=subprocess.STDOUT,
    )
    for _ in range(40):
        try:
            urllib.request.urlopen(f"{base_url}/api/state", timeout=1)
            return base_url
        except Exception:
            time.sleep(0.25)
    tail = log_path.read_text(encoding="utf-8", errors="ignore")[-1200:] if log_path.exists() else ""
    raise RuntimeError(f"FM-1 Studio failed to start on port {port}.\nLog:\n{tail}")


def studio_request(path: str, method: str = "GET", body: dict[str, Any] | None = None, port: int = STUDIO_PORT) -> Any:
    url = f"http://127.0.0.1:{port}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(req, timeout=120) as resp:
        raw = resp.read().decode("utf-8")
        if "application/json" in resp.headers.get("content-type", ""):
            return json.loads(raw)
        return raw


def build_and_emulate(
    target: str = "modular_rack",
    ms: int = 750,
    keys: str = "100-320:midi:903c64,120-320:midi:904064,140-320:midi:904364,340-390:seq,450-500:play",
    snaps: tuple[int, int] = (280, 700),
    port: int = STUDIO_PORT,
) -> dict[str, Any]:
    """Export Studio C header, compile .fwsc, and run fm1-emu with dual 240x240 LCD captures."""
    try:
        studio_request("/api/export/c", method="GET", port=port)
    except Exception:
        pass

    builder = (
        ROOT_DIR / "firmware" / "build_fm1_open_modular.py"
        if target == "fm1_open"
        else ROOT_DIR / "firmware" / "build_fm1_modular_rack.py"
    )
    build_proc = subprocess.run(["python3", str(builder)], cwd=str(ROOT_DIR), capture_output=True, text=True, check=True)
    build_info = json.loads(build_proc.stdout)

    emu_dir = ROOT_DIR / "build" / "emu_colab"
    (emu_dir / "work").mkdir(parents=True, exist_ok=True)
    wav_path = emu_dir / "out.wav"
    emu_bin = shutil.which("fm1-emu") or str(Path.home() / ".local/bin/fm1-emu")
    snap_arg = ",".join(str(s) for s in snaps)

    emu_proc = subprocess.run(
        [
            emu_bin,
            "--fwsc",
            build_info["fwsc"],
            "--ms",
            str(ms),
            "--keys",
            keys,
            "--wav",
            str(wav_path),
            "--snap",
            snap_arg,
        ],
        cwd=str(emu_dir),
        capture_output=True,
        text=True,
        check=True,
    )

    from PIL import Image
    import numpy as np
    import soundfile as sf

    lcd_pngs: list[str] = []
    for s in snaps:
        bmp = emu_dir / "work" / f"lcd_{s}.bmp"
        if bmp.exists():
            png = emu_dir / f"lcd_{s}.png"
            Image.open(bmp).save(png)
            lcd_pngs.append(str(png))

    wav_stats: dict[str, Any] = {}
    if wav_path.exists():
        samples, sr = sf.read(str(wav_path))
        wav_stats = {
            "path": str(wav_path),
            "sample_rate": int(sr),
            "frames": int(len(samples)),
            "peak": round(float(np.max(np.abs(samples))) if len(samples) else 0.0, 4),
            "rms": round(float(np.sqrt(np.mean(samples**2))) if len(samples) else 0.0, 4),
        }

    return {
        "build": build_info,
        "wav": wav_stats,
        "lcd_pngs": lcd_pngs,
        "emu_log_tail": (emu_proc.stdout + "\n" + emu_proc.stderr)[-900:],
    }


def backup_to_drive(drive_dir: str = "/content/drive/MyDrive/FM1_Modular_Studio") -> dict[str, int]:
    """Copy compiled .fwsc binaries, custom banks, and generated C/Rust headers to Google Drive."""
    dst = Path(drive_dir)
    if not dst.parent.exists():
        return {"copied": 0}
    (dst / "firmware").mkdir(parents=True, exist_ok=True)
    (dst / "banks").mkdir(parents=True, exist_ok=True)
    (dst / "generated").mkdir(parents=True, exist_ok=True)
    copied = 0
    for fw in (ROOT_DIR / "build").glob("*.fwsc"):
        shutil.copy2(fw, dst / "firmware" / fw.name)
        copied += 1
    for bk in (ROOT_DIR / "banks").glob("*.fm1pack.json"):
        shutil.copy2(bk, dst / "banks" / bk.name)
        copied += 1
    for gen in (ROOT_DIR / "build" / "generated").glob("*"):
        if gen.is_file():
            shutil.copy2(gen, dst / "generated" / gen.name)
            copied += 1
    return {"copied": copied}


def launch_design_deck_widgets(port: int = STUDIO_PORT) -> Any:
    """Render an interactive ipywidgets FM-1 Firmware Design Deck right inside a Colab cell."""
    import ipywidgets as w
    from IPython.display import Audio, Image as IPImage, clear_output, display

    snap = studio_request("/api/state", port=port)
    ui = snap["project"]["ui_config"]
    sets = snap["project"]["settings"]
    feats = snap["project"]["features"]

    theme_dd = w.Dropdown(
        options=[
            ("Cyber Cyan", "Cyber Cyan|#06b6d4"),
            ("Synth Violet", "Synth Violet|#a855f7"),
            ("Acid Lime", "Acid Lime|#10b981"),
            ("Studio Amber", "Studio Amber|#f59e0b"),
            ("Crimson Synth", "Crimson Synth|#f43f5e"),
            ("Mono OLED", "Mono OLED|#e2e8f0"),
        ],
        value="Cyber Cyan|#06b6d4",
        description="Theme:",
    )
    vp_dd = w.Dropdown(
        options=[("Oscilloscope", "scope"), ("PATHFINDER-16 (4x4)", "pathfinder"), ("EUCLID + SEED", "euclid"), ("Spectrum", "spectrum")],
        value=ui.get("viewport", "scope"),
        description="Viewport:",
    )
    meter_dd = w.Dropdown(
        options=[("Bars", "bars"), ("LED Blocks", "blocks"), ("Rotary Arcs", "needle")],
        value=ui.get("meter_style", "bars"),
        description="Meters:",
    )
    bpm_sl = w.IntSlider(value=int(sets.get("bpm", 120)), min=40, max=240, description="BPM:")
    poly_dd = w.Dropdown(options=[1, 2, 4, 6], value=int(sets.get("polyphony", 4)), description="Voices:")
    midi_sl = w.IntSlider(value=int(sets.get("midi_in_ch", 1)), min=1, max=16, description="MIDI Ch:")
    move_dd = w.Dropdown(options=["STANDALONE", "MOVE:DUAL", "MOVE:CTRL"], value=sets.get("move_mode", "MOVE:DUAL"), description="Move:")

    feat_checks = {
        k: w.Checkbox(value=bool(v), description=k.replace("_", " ").title(), indent=False)
        for k, v in feats.items()
    }

    libs = snap.get("libraries") or []
    snippets = snap.get("snippets") or []
    lib_dd = w.Dropdown(
        options=[(f"{l['repo']} ({'local' if l['installed'] else 'cloud'})", l["repo"]) for l in libs] or [("asb2m10/dexed", "asb2m10/dexed")],
        description="Library:",
        layout=w.Layout(width="55%"),
    )
    lib_btn = w.Button(description="📚 Import Library", button_style="warning")
    sn_dd = w.Dropdown(
        options=[(f"{s['name']} [{s['category']}]", s["id"]) for s in snippets] or [("Q15 2-Op FM", "q15_fm_op")],
        description="Snippet:",
        layout=w.Layout(width="55%"),
    )
    sn_btn = w.Button(description="🧩 Insert Snippet", button_style="info")

    prompt_tb = w.Text(
        placeholder="e.g. blank canvas, import dexed, insert fm snippet, purple UI, pathfinder view, 132 bpm",
        description="AI Agent:",
        layout=w.Layout(width="76%"),
    )
    ai_btn = w.Button(description="✨ Run AI Agent", button_style="primary")
    blank_btn = w.Button(description="⬛ New Blank Canvas")
    apply_btn = w.Button(description="💾 Apply UI & Settings", button_style="info")
    build_btn = w.Button(description="⚙️ Export .fwsc & Emulate", button_style="success")
    backup_btn = w.Button(description="🔄 Save Restore Backup")
    out = w.Output()

    def _on_blank(_: Any) -> None:
        with out:
            clear_output(wait=True)
            studio_request("/api/project/new", "POST", {"name": "Custom FM-1 Firmware", "actor": "colab-deck"}, port=port)
            print("Reset workspace to Blank Black Canvas! Add modules, import libraries/snippets, or ask the AI Agent.")

    def _on_lib(_: Any) -> None:
        with out:
            clear_output(wait=True)
            print(f"Importing {lib_dd.value}...")
            res = studio_request("/api/libraries/import", "POST", {"repo": lib_dd.value, "actor": "colab-deck"}, port=port)
            print(f"Imported {res['library']['repo']} -> {res['library']['dir']}")

    def _on_snip(_: Any) -> None:
        with out:
            clear_output(wait=True)
            res = studio_request("/api/snippets/insert", "POST", {"snippet_id": sn_dd.value, "add_module": True, "actor": "colab-deck"}, port=port)
            print(f"Inserted snippet: {res['snippet']['name']}")

    def _on_apply(_: Any) -> None:
        with out:
            clear_output(wait=True)
            tname, thex = theme_dd.value.split("|")
            studio_request(
                "/api/ui/design",
                "POST",
                {"theme_name": tname, "accent_hex": thex, "viewport": vp_dd.value, "meter_style": meter_dd.value, "actor": "colab-deck"},
                port=port,
            )
            studio_request(
                "/api/settings/update",
                "POST",
                {
                    "bpm": bpm_sl.value,
                    "polyphony": poly_dd.value,
                    "midi_in_ch": midi_sl.value,
                    "midi_out_ch": midi_sl.value,
                    "move_mode": move_dd.value,
                    "actor": "colab-deck",
                },
                port=port,
            )
            for fk, cb in feat_checks.items():
                studio_request("/api/features/toggle", "POST", {"feature": fk, "enabled": cb.value, "actor": "colab-deck"}, port=port)
            print(f"Synced UI ({tname}, {vp_dd.value}, {meter_dd.value}), {bpm_sl.value} BPM, {move_dd.value}, and features!")

    def _on_ai(_: Any) -> None:
        with out:
            clear_output(wait=True)
            if not prompt_tb.value.strip():
                print("Type a plain-English firmware/UI/library/snippet prompt first.")
                return
            res = studio_request("/api/agent/command", "POST", {"prompt": prompt_tb.value, "actor": "colab-ai-deck"}, port=port)
            print("AI Actions:", json.dumps(res.get("actions", []), indent=2))

    def _on_build(_: Any) -> None:
        with out:
            clear_output(wait=True)
            print("Compiling FM1_MODULAR_RACK.fwsc and running fm1-emu...")
            res = build_and_emulate(port=port)
            print(f"Exported {res['build']['fwsc']} ({res['build']['bytes']} B) | WAV peak={res['wav'].get('peak')}")
            for p in res["lcd_pngs"]:
                display(IPImage(p))
            if res["wav"].get("path"):
                display(Audio(res["wav"]["path"]))

    def _on_backup(_: Any) -> None:
        with out:
            clear_output(wait=True)
            res = studio_request("/api/firmware/backup/save", "POST", {"target": "modular_rack", "actor": "colab-deck"}, port=port)
            drv = backup_to_drive()
            print(f"Saved restore snapshot: {res['filename']} ({res['bytes']} B) | Drive copies: {drv['copied']}")

    blank_btn.on_click(_on_blank)
    lib_btn.on_click(_on_lib)
    sn_btn.on_click(_on_snip)
    apply_btn.on_click(_on_apply)
    ai_btn.on_click(_on_ai)
    build_btn.on_click(_on_build)
    backup_btn.on_click(_on_backup)

    deck = w.VBox(
        [
            w.HTML("<h3>⬛ FM-1 Visual Firmware Design Deck (Blank Canvas • AI • Libraries • Snippets • Export &amp; Restore)</h3>"),
            w.HBox([prompt_tb, ai_btn]),
            w.HBox([lib_dd, lib_btn]),
            w.HBox([sn_dd, sn_btn]),
            w.HBox([w.VBox([theme_dd, vp_dd, meter_dd]), w.VBox([bpm_sl, poly_dd, midi_sl, move_dd])]),
            w.HTML("<b>Firmware Features:</b>"),
            w.GridBox(list(feat_checks.values()), layout=w.Layout(grid_template_columns="repeat(3, 220px)")),
            w.HBox([blank_btn, apply_btn, build_btn, backup_btn]),
            out,
        ]
    )
    display(deck)
    return deck
