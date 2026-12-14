#!/usr/bin/env python3
"""
FM-1 Modular Studio — Remote Google Colab CLI Notebook Runner.

Executes `notebooks/FM1_Modular_Studio_Colab.ipynb` cell-by-cell on a REAL remote
Google Colab runtime via the official `colab` CLI (`google-colab-cli`), starts and
exercises the FM-1 Firmware Studio on the remote Colab VM, compiles & emulates
flashable `.fwsc` firmware(s), downloads artifacts back locally, and verifies
SHA-256, WAV audio output, and 240x240 TFT LCD PNG renders.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent


def _run_cmd(cmd: list[str], timeout: float | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout[-2000:]}\nSTDERR:\n{proc.stderr[-2000:]}"
        )
    return proc


def _colab_base(args: argparse.Namespace) -> list[str]:
    cmd = ["colab"]
    if args.auth:
        cmd.extend(["--auth", args.auth])
    if args.config:
        cmd.extend(["--config", args.config])
    return cmd


def provision_session(args: argparse.Namespace) -> tuple[str, str]:
    base = _colab_base(args)
    if args.reuse:
        chk = _run_cmd([*base, "status", "-s", args.session], timeout=30, check=False)
        if chk.returncode == 0:
            url = _get_session_url(base, args.session)
            print(f"[colab-runner] Reusing existing Colab session '{args.session}' -> {url}", flush=True)
            return args.session, url

    attempts: list[list[str]] = []
    if args.cpu:
        attempts.append([])
    else:
        req = ["--gpu", args.gpu]
        if args.high_mem:
            req.append("--high-mem")
        attempts.append(req)
        if args.fallback_cpu:
            if args.gpu.upper() != "T4":
                attempts.append(["--gpu", "T4"])
            attempts.append([])

    last_err = ""
    for extra in attempts:
        cmd = [*base, "new", "-s", args.session, *extra]
        print(f"[colab-runner] Provisioning remote Colab runtime: {' '.join(cmd)}", flush=True)
        proc = _run_cmd(cmd, timeout=180, check=False)
        if proc.returncode == 0:
            print(proc.stdout.strip(), flush=True)
            url = _get_session_url(base, args.session)
            return args.session, url
        last_err = (proc.stdout + "\n" + proc.stderr).strip()
        print(f"[colab-runner] Provision attempt failed: {last_err[:300]}", flush=True)
    raise RuntimeError(f"Failed to provision Colab session '{args.session}':\n{last_err}")


def _get_session_url(base: list[str], session: str) -> str:
    proc = _run_cmd([*base, "url", "-s", session], timeout=30, check=False)
    for line in (proc.stdout + "\n" + proc.stderr).splitlines():
        m = re.search(r"https://colab\.research\.google\.com/\S+", line)
        if m:
            return m.group(0)
    return ""


def exec_cell(
    base: list[str],
    session: str,
    label: str,
    code: str,
    timeout: float = 300.0,
    env: list[str] | None = None,
) -> dict[str, Any]:
    t0 = time.time()
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        tmp_path = Path(tf.name)
    try:
        cmd = [*base, "exec", "-s", session, "--timeout", str(timeout)]
        for item in env or []:
            cmd.extend(["--env", item])
        cmd.extend(["-f", str(tmp_path)])
        print(f"\n[colab-runner] >>> Executing {label} (timeout={int(timeout)}s)...", flush=True)
        proc = _run_cmd(cmd, timeout=max(timeout + 60.0, 120.0), check=False)
        elapsed = round(time.time() - t0, 2)
        if proc.stdout.strip():
            print(proc.stdout.rstrip(), flush=True)
        if proc.returncode != 0:
            if proc.stderr.strip():
                print(proc.stderr.rstrip(), file=sys.stderr, flush=True)
            diag = _run_cmd([*base, "log", "-s", session, "-n", "10"], timeout=30, check=False)
            raise RuntimeError(
                f"Cell '{label}' failed (rc={proc.returncode}, {elapsed}s).\n"
                f"Kernel log:\n{diag.stdout[-1500:]}"
            )
        print(f"[colab-runner] <<< {label} OK ({elapsed}s)", flush=True)
        return {
            "label": label,
            "ok": True,
            "duration_s": elapsed,
            "stdout_tail": proc.stdout[-1500:],
        }
    finally:
        tmp_path.unlink(missing_ok=True)


def load_notebook_code_cells(nb_path: Path) -> list[dict[str, str]]:
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    cells: list[dict[str, str]] = []
    for idx, cell in enumerate(nb.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        src = "".join(cell.get("source", []))
        title_m = re.search(r"#@title\s+(.+)", src)
        title = title_m.group(1).strip() if title_m else f"Cell {idx}"
        cells.append({"id": str(cell.get("id", f"cell_{idx}")), "title": title, "source": src})
    return cells


def verify_local_artifacts(out_dir: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    from PIL import Image
    import numpy as np
    import soundfile as sf

    checks: dict[str, Any] = {"ok": True, "files": {}, "errors": []}

    for target_key, build_info in manifest.get("builds", {}).items():
        fw_name = Path(build_info["fwsc"]).name
        local_fw = out_dir / fw_name
        if not local_fw.exists():
            checks["ok"] = False
            checks["errors"].append(f"Missing downloaded firmware: {fw_name}")
            continue
        sha = hashlib.sha256(local_fw.read_bytes()).hexdigest()
        match = sha == build_info.get("sha256")
        checks["files"][fw_name] = {
            "target": target_key,
            "bytes": local_fw.stat().st_size,
            "sha256": sha,
            "sha256_match": match,
        }
        if not match or local_fw.stat().st_size == 0:
            checks["ok"] = False
            checks["errors"].append(f"SHA-256 mismatch or empty firmware: {fw_name}")

    wav_local = out_dir / "out.wav"
    if wav_local.exists():
        data, sr = sf.read(str(wav_local))
        peak = round(float(np.max(np.abs(data))) if len(data) else 0.0, 4)
        rms = round(float(np.sqrt(np.mean(data**2))) if len(data) else 0.0, 4)
        checks["wav"] = {"sample_rate": int(sr), "frames": int(len(data)), "peak": peak, "rms": rms}
        if peak <= 0.0 or rms <= 0.0:
            checks["ok"] = False
            checks["errors"].append(f"Silent WAV output: peak={peak}, rms={rms}")
    else:
        checks["ok"] = False
        checks["errors"].append("Missing out.wav")

    checks["lcd_pngs"] = []
    for remote_png in manifest.get("lcd_pngs", []):
        local_png = out_dir / Path(remote_png).name
        if not local_png.exists():
            checks["ok"] = False
            checks["errors"].append(f"Missing LCD PNG: {local_png.name}")
            continue
        im = Image.open(local_png)
        arr = np.asarray(im)
        std = round(float(np.std(arr)), 2)
        ok_dim = im.size == (240, 240) and std > 1.0
        checks["lcd_pngs"].append({"file": local_png.name, "size": list(im.size), "std": std, "valid": ok_dim})
        if not ok_dim:
            checks["ok"] = False
            checks["errors"].append(f"Invalid LCD render: {local_png.name} size={im.size} std={std}")

    return checks


def main() -> int:
    ap = argparse.ArgumentParser(description="Execute FM-1 Modular Studio Colab notebook on a real remote Colab runtime via `colab` CLI.")
    ap.add_argument("--notebook", default=str(ROOT_DIR / "notebooks" / "FM1_Modular_Studio_Colab.ipynb"))
    ap.add_argument("--session", default="fm1-studio")
    ap.add_argument("--gpu", default="T4", help="Colab GPU type (T4, L4, A100, etc.)")
    ap.add_argument("--cpu", action="store_true", help="Provision CPU runtime instead of GPU")
    ap.add_argument("--high-mem", action="store_true")
    ap.add_argument("--no-fallback-cpu", dest="fallback_cpu", action="store_false", default=True)
    ap.add_argument("--reuse", action="store_true", help="Reuse an existing active Colab session with the same name")
    ap.add_argument("--auth", default="")
    ap.add_argument("--config", default="")
    ap.add_argument("--target", choices=["modular_rack", "fm1_open", "both"], default="both")
    ap.add_argument("--ai-backend", choices=["deterministic", "colab_ai", "ollama_gpu"], default="deterministic")
    ap.add_argument("--emulate-ms", type=int, default=750)
    ap.add_argument("--include-extras", action="store_true", help="Also execute Cell 5A (VCV Library search)")
    ap.add_argument("--out-dir", default=str(ROOT_DIR / "build" / "colab_run"))
    ap.add_argument("--keep", action="store_true", help="Keep the remote Colab session running after completion")
    args = ap.parse_args()

    nb_path = Path(args.notebook)
    if not nb_path.exists():
        raise FileNotFoundError(f"Notebook not found: {nb_path}")
    cells = load_notebook_code_cells(nb_path)
    cell_by_prefix = {c["title"].split(".")[0].strip(): c for c in cells}

    base = _colab_base(args)
    session, session_url = provision_session(args)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    step_logs: list[dict[str, Any]] = []
    headless_env = ["FM1_HEADLESS=1"]

    try:
        # 1. Cell 1A: Fast Zero-Error Colab Environment Bootstrap
        c1a = cell_by_prefix["1A"]
        step_logs.append(exec_cell(base, session, f"Notebook Cell {c1a['title']}", c1a["source"], timeout=600, env=headless_env))

        # 2. Cell 2A: Launch Blank-Canvas Visual Firmware Design Suite + AI Agent
        c2a = cell_by_prefix["2A"]
        src2a = re.sub(r'AI_BACKEND\s*=\s*"[^"]+"', f'AI_BACKEND = "{args.ai_backend}"', c2a["source"])
        step_logs.append(exec_cell(base, session, f"Notebook Cell {c2a['title']}", src2a, timeout=240, env=headless_env))

        # 3. Cell 3A: Notebook Control Deck (ipywidgets)
        c3a = cell_by_prefix["3A"]
        step_logs.append(exec_cell(base, session, f"Notebook Cell {c3a['title']}", c3a["source"], timeout=120, env=headless_env))

        # 4. Exercise the live Colab Firmware Studio + FM-1 resources via Studio HTTP API
        exercise_code = r'''
import json, os, sys
os.chdir("/content/fm1-modular-studio")
if "/content/fm1-modular-studio" not in sys.path:
    sys.path.insert(0, "/content/fm1-modular-studio")
from scripts.colab_suite import studio_request

st0 = studio_request("/api/state")
assert len(st0["project"]["modules"]) == 0, f"Expected blank canvas, got {len(st0['project']['modules'])} modules"
ref = studio_request("/api/fm1/reference")
print(f"FM-1 Reference loaded: SoC={ref['hardware']['soc']}, buttons={len(ref['buttons'])}, tools={len(ref['tools'])}", flush=True)

# Run AI Agent prompt starting from blank canvas -> library + snippet + modules + custom UI + BPM
ai_res = studio_request("/api/agent/command", "POST", {
    "prompt": "blank canvas, import dexed, insert fm snippet, add filter, add delay, purple UI, pathfinder view, 132 bpm",
    "actor": "colab-cli-runner",
})
print("AI Agent actions:", json.dumps(ai_res["actions"]), flush=True)

# Export C header, Rust patch, and full project JSON
c_hdr = studio_request("/api/export/c")
rs_code = studio_request("/api/export/rust")
proj = studio_request("/api/project/export")
with open("build/colab_exercised_project.fm1proj.json", "w", encoding="utf-8") as f:
    json.dump(proj, f, indent=2)

summary = {
    "project_name": proj["name"],
    "modules": [m["id"] for m in proj["modules"]],
    "imported_libraries": proj.get("imported_libraries", []),
    "custom_code_chars": len(proj.get("custom_code", "")),
    "theme": proj["ui_config"]["theme_name"],
    "viewport": proj["ui_config"]["viewport"],
    "bpm": proj["settings"]["bpm"],
    "c_header_lines": len(c_hdr.splitlines()),
    "rust_patch_lines": len(rs_code.splitlines()),
    "fm1_tools": [t["name"] for t in ref["tools"]],
}
print("FM1_STUDIO_SUMMARY=" + json.dumps(summary), flush=True)
'''
        step_logs.append(exec_cell(base, session, "Studio API & FM-1 Resources Exercise", exercise_code, timeout=180, env=headless_env))

        # 5. Cell 4A: Compile Firmware (.fwsc), Emulate on fm1-emu (WAV + Dual 240x240 LCD) & Backup
        c4a = cell_by_prefix["4A"]
        primary_target = "fm1_open" if args.target == "fm1_open" else "modular_rack"
        src4a = re.sub(r'FIRMWARE_TARGET\s*=\s*"[^"]+"', f'FIRMWARE_TARGET = "{primary_target}"', c4a["source"])
        src4a = re.sub(r"EMULATE_MS\s*=\s*\d+", f"EMULATE_MS = {args.emulate_ms}", src4a)
        manifest_footer = f'''
manifest = {{
    "builds": {{ "{primary_target}": result["build"] }},
    "wav": result["wav"],
    "lcd_pngs": result["lcd_pngs"],
}}
if "{args.target}" == "both":
    extra_res = build_and_emulate(target="fm1_open", ms=450, snaps=(280,))
    manifest["builds"]["fm1_open"] = extra_res["build"]
    print("Compiled secondary target fm1_open:", json.dumps({{"fwsc": extra_res["build"]["fwsc"], "bytes": extra_res["build"]["bytes"], "sha256": extra_res["build"]["sha256"]}}), flush=True)
with open("/content/fm1-modular-studio/build/colab_artifacts_manifest.json", "w", encoding="utf-8") as mf:
    json.dump(manifest, mf, indent=2)
print("Wrote build/colab_artifacts_manifest.json", flush=True)
'''
        step_logs.append(exec_cell(base, session, f"Notebook Cell {c4a['title']}", src4a + "\n" + manifest_footer, timeout=420, env=headless_env))

        # 6. Cell 4B (headless dry-run verification — confirms it does NOT hang!)
        if "4B" in cell_by_prefix:
            c4b = cell_by_prefix["4B"]
            step_logs.append(exec_cell(base, session, f"Notebook Cell {c4b['title']} (Headless Guard Check)", c4b["source"], timeout=60, env=headless_env))

        # 7. Optional Cell 5A (VCV Library 646-plugin catalog)
        if args.include_extras and "5A" in cell_by_prefix:
            c5a = cell_by_prefix["5A"]
            step_logs.append(exec_cell(base, session, f"Notebook Cell {c5a['title']}", c5a["source"], timeout=300, env=headless_env))

        # 8. Reset live Studio back to Blank Black Canvas ready for interactive use if --keep
        if args.keep:
            reset_code = '''
import os, sys
os.chdir("/content/fm1-modular-studio")
sys.path.insert(0, "/content/fm1-modular-studio")
from scripts.colab_suite import studio_request
studio_request("/api/project/new", "POST", {"name": "Custom FM-1 Firmware", "actor": "colab-cli-ready"})
print("Live Colab Firmware Studio is ready on port 8765 (Blank Black Canvas)!", flush=True)
'''
            step_logs.append(exec_cell(base, session, "Prepare Live Blank Canvas Studio", reset_code, timeout=60, env=headless_env))

        # 9. Download manifest + all artifacts via `colab download`
        manifest_local = out_dir / "colab_artifacts_manifest.json"
        _run_cmd([*base, "download", "-s", session, "/content/fm1-modular-studio/build/colab_artifacts_manifest.json", str(manifest_local)], timeout=60)
        manifest = json.loads(manifest_local.read_text(encoding="utf-8"))

        downloads = [
            ("/content/fm1-modular-studio/build/generated/generated_fm1_modular.h", out_dir / "generated_fm1_modular.h"),
            ("/content/fm1-modular-studio/build/colab_exercised_project.fm1proj.json", out_dir / "colab_exercised_project.fm1proj.json"),
        ]
        for binfo in manifest.get("builds", {}).values():
            downloads.append((binfo["fwsc"], out_dir / Path(binfo["fwsc"]).name))
        if manifest.get("wav", {}).get("path"):
            downloads.append((manifest["wav"]["path"], out_dir / "out.wav"))
        for png in manifest.get("lcd_pngs", []):
            downloads.append((png, out_dir / Path(png).name))

        for remote_p, local_p in downloads:
            print(f"[colab-runner] Downloading {remote_p} -> {local_p}", flush=True)
            _run_cmd([*base, "download", "-s", session, remote_p, str(local_p)], timeout=120)

        verification = verify_local_artifacts(out_dir, manifest)
        report = {
            "session": session,
            "session_url": session_url,
            "kept_alive": bool(args.keep),
            "steps": step_logs,
            "manifest": manifest,
            "verification": verification,
        }
        report_path = out_dir / "run_report.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"\n[colab-runner] === RUN REPORT ({report_path}) ===", flush=True)
        print(json.dumps({"ok": verification["ok"], "session": session, "session_url": session_url, "verification": verification}, indent=2), flush=True)
        return 0 if verification["ok"] else 1
    finally:
        if not args.keep:
            print(f"[colab-runner] Stopping Colab session '{session}' to save compute units...", flush=True)
            _run_cmd([*base, "stop", "-s", session], timeout=60, check=False)


if __name__ == "__main__":
    raise SystemExit(main())
