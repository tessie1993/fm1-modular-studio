#!/usr/bin/env python3
"""
VCV Rack 2 Library Authentication & Plugin Sync Helper (Linux / Antigravity Cloud)

Reads credentials ONLY from environment variables saved as Antigravity secrets:
  - VCV_LIBRARY_TOKEN   (direct token, optional)
  - VCV_EMAIL + VCV_PASSWORD  (exchanged for a token via https://api.vcvrack.com/token)

Never prints, logs, or commits credentials or tokens.
Writes the token into ~/.local/share/Rack2/settings.json (chmod 0600) so VCV Rack 2
on Linux starts already signed in to your VCV Library account.
"""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import httpx

API_URL = "https://api.vcvrack.com"
RACK_USER_DIR = Path(os.environ.get("RACK_USER_DIR", str(Path.home() / ".local/share/Rack2")))
SETTINGS_FILE = RACK_USER_DIR / "settings.json"


def obtain_token() -> str | None:
    direct = os.environ.get("VCV_LIBRARY_TOKEN", "").strip()
    if direct:
        return direct
    email = os.environ.get("VCV_EMAIL", "").strip()
    password = os.environ.get("VCV_PASSWORD", "").strip()
    if not email or not password:
        return None
    resp = httpx.post(
        f"{API_URL}/token",
        json={"email": email, "password": password},
        timeout=20.0,
    )
    resp.raise_for_status()
    data = resp.json()
    if "error" in data and data["error"]:
        raise RuntimeError(f"VCV Library login returned error: {data['error']}")
    token = data.get("token")
    if not token:
        raise RuntimeError("VCV Library response did not contain a token")
    return str(token)


def write_settings_token(token: str) -> None:
    RACK_USER_DIR.mkdir(parents=True, exist_ok=True)
    settings: dict = {}
    if SETTINGS_FILE.exists():
        try:
            settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            settings = {}
    settings["token"] = token
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    os.chmod(SETTINGS_FILE, stat.S_IRUSR | stat.S_IWUSR)


def check_library_status(token: str) -> dict:
    resp = httpx.get(f"{API_URL}/user", params={"token": token}, timeout=20.0)
    resp.raise_for_status()
    return resp.json()


def main() -> int:
    try:
        token = obtain_token()
    except Exception as exc:
        print(f"[vcv-auth] Authentication failed: {exc}", file=sys.stderr)
        return 1

    if not token:
        print("[vcv-auth] No VCV_LIBRARY_TOKEN or VCV_EMAIL/VCV_PASSWORD set in environment.")
        print("           Save them via Antigravity Settings > Environment Secrets, then re-run:")
        print("           python3 scripts/vcv_auth_sync.py")
        return 0

    write_settings_token(token)
    print(f"[vcv-auth] Saved VCV Library session token to {SETTINGS_FILE} (mode 0600).")
    try:
        info = check_library_status(token)
        plugins = info.get("plugins") or []
        print(f"[vcv-auth] VCV Library account verified ({len(plugins)} subscribed plugin records visible).")
    except Exception as exc:
        print(f"[vcv-auth] Token saved, but /user lookup skipped: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
