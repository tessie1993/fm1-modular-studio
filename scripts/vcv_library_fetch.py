#!/usr/bin/env python3
"""
VCV Rack 2 Library Explorer & Bulk Module Repo Fetcher

Uses the official `vendor/vcv/library/manifests/*.json` database (all VCV Rack 2 plugins)
so you or an AI agent can search by tag/keyword/slug or clone ANY open-source VCV Rack 2
module repository directly into `vendor/vcv/modules/` (in Antigravity Cloud VM or Colab).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_DIR = ROOT / "vendor" / "vcv" / "library" / "manifests"
OUT_DIR = ROOT / "vendor" / "vcv" / "modules"


def load_manifests() -> list[dict]:
    if not MANIFEST_DIR.exists():
        print(f"Manifest directory not found: {MANIFEST_DIR}", file=sys.stderr)
        print("Run `bash scripts/fetch-vendor.sh` first.", file=sys.stderr)
        sys.exit(1)
    items = []
    for p in sorted(MANIFEST_DIR.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            items.append(data)
        except Exception:
            continue
    return items


def main() -> None:
    ap = argparse.ArgumentParser(description="Search & fetch open-source VCV Rack 2 module repos from VCV Library")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s_stats = sub.add_parser("stats", help="Show total VCV Library plugins, modules, and open-source repos")
    s_search = sub.add_parser("search", help="Search VCV Rack 2 plugins/modules by keyword or tag")
    s_search.add_argument("query", help="Search string (e.g. filter, wavetable, reverb, mutable, oscillator)")
    s_search.add_argument("--limit", type=int, default=25)

    s_clone = sub.add_parser("clone", help="Clone one or more open-source VCV plugin repos by slug or --all-oss")
    s_clone.add_argument("slugs", nargs="*", help="Plugin slugs to clone (e.g. Fundamental Bogaudio Valley)")
    s_clone.add_argument("--limit", type=int, default=20, help="Max repos when using --all-oss")
    s_clone.add_argument("--all-oss", action="store_true", help="Clone open-source repos with GitHub URLs (bounded by --limit)")

    args = ap.parse_args()
    manifests = load_manifests()

    if args.cmd == "stats":
        total_mods = sum(len(m.get("modules", [])) for m in manifests)
        oss = [m for m in manifests if (m.get("sourceUrl") or "").startswith("https://github.com/")]
        print(f"VCV Library manifests: {len(manifests)} plugins, {total_mods} modules, {len(oss)} GitHub open-source repos")
        return

    if args.cmd == "search":
        q = args.query.lower()
        hits = []
        for m in manifests:
            blob = json.dumps(m).lower()
            if q in blob:
                hits.append(m)
        for m in hits[: args.limit]:
            src = m.get("sourceUrl") or "(closed/no sourceUrl)"
            print(f"{m.get('slug','?'):24s} | {len(m.get('modules',[])):3d} mods | {m.get('name','')} | {src}")
        print(f"Total matches: {len(hits)}")
        return

    if args.cmd == "clone":
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        targets = []
        if args.all_oss:
            for m in manifests:
                url = m.get("sourceUrl") or ""
                if url.startswith("https://github.com/"):
                    targets.append((m["slug"], url))
            targets = targets[: args.limit]
        else:
            by_slug = {m.get("slug", "").lower(): m for m in manifests}
            for s in args.slugs:
                m = by_slug.get(s.lower())
                if not m:
                    print(f"[warn] slug not found: {s}")
                    continue
                url = m.get("sourceUrl") or ""
                if not url:
                    print(f"[warn] no sourceUrl for {s} (may be commercial/closed source)")
                    continue
                targets.append((m["slug"], url))

        for slug, url in targets:
            dest = OUT_DIR / slug
            if (dest / ".git").exists():
                print(f"[ok] {dest}")
                continue
            git_url = url.rstrip("/")
            if not git_url.endswith(".git"):
                git_url += ".git"
            print(f"[clone] {slug} <- {git_url}")
            subprocess.run(["git", "clone", "--depth", "1", git_url, str(dest)], check=False)


if __name__ == "__main__":
    main()
