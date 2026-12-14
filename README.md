# FM-1 Modular Studio

**Open-Source VCV Rack 2-Inspired Modular Synthesizer Firmware, Graphical Web Editor, Linux Emulator & AI Agent Workbench for the M-VAVE FM-1**

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/tessie1993/fm1-modular-studio/blob/main/notebooks/FM1_Modular_Studio_Colab.ipynb)

## What's Inside

1. **Real Flashable FM-1 Modular Firmware (`firmware/`)**:
   - **`FM1_MODULAR_RACK.fwsc` v0.2** (`python3 firmware/build_fm1_modular_rack.py`): 4-voice polyphonic fixed-point modular synthesizer firmware compiled natively on Linux for the JieLi AC791N `pi32v2` CPU — combining **VCV Rack 2-style modular synthesis** (`OSC/WT`, `FILTER`, `ENV/MOD`, `FX/OUT`), **`PATHFINDER-16`** (4×4 Cartesian matrix path sequencer with 8 traversal paths, 6 quantizer scales, swing, mutate & MIDI OUT), **`EUCLID + SEED`** (Bjorklund polyrhythm generator), **`IO / WIFI / MV`** (full USB+TRS MIDI IN/OUT + Soft Thru, AC791N `wl30` Wi-Fi/Link state, and Ableton Move hardware bridge modes `STANDALONE` / `MOVE:DUAL` / `MOVE:CTRL`), and a 4-zone 240×240 RGB565 hardware UI with >515 KiB free flash.
   - **`FM1_MODULAR_OPEN.fwsc`** (`python3 firmware/build_fm1_open_modular.py`): Official `m-vave/fm1_open` V14 SDK compiled and `.fwsc`-packaged natively on Linux.
   - Verified end-to-end in the Linux **`fm1-emu`** hardware emulator (real 44.1 kHz WAV audio + dual 240×240 LCD captures).
2. **FM-1 Modular Studio Web Editor (`studio/`)**:
   - **VCV Rack 2 + Generative Modular Patchbay**: Add, swap, and cable modular synth & generative modules (`VCV PolyBLEP VCO`, `Wavetable Morph Osc`, `Dual-Sync Analog Osc`, `Mutable Braids Macro Osc`, `ZDF SVF Filter`, `24dB Transistor Ladder`, `ADSR`, `LFO`, `MOD-SCULPTOR`, `PATHFINDER-16`, `EUCLID + SEED`, `Wi-Fi / MIDI / Move Bridge`, `Stereo Tape Delay`, `SST Drive & Bitcrusher`) with live **Web Audio API** sound & **WebMIDI**.
   - **Drag-and-Drop Modulation Routing & Mod Matrix**: Drag modulation pills (`ENV1`, `LFO1`, `MACRO 1–4`, `NOTE`, `VELO`, `RAND`) directly onto module parameters, inspect bipolar mod arcs and the interactive Mod Matrix & Signal Flow overview.
   - **FM-1 Hardware Pages & Button Mapping**: Visually design FM-1 hardware **Pages**, assign physical encoders **`K1`–`K4`** and buttons (`ENV`, `MOD`, `FX`, `SEQ`, `PLAY`, `REC`, `GLO`, `SAVE`), and preview the live **240×240 FM-1 TFT Screen**.
   - **128-Slot Bank Librarian & Modular Packs (`banks/*.fm1pack.json`)**: Includes `vcv-modular-starter`, `wavetable-morph-bass`, `dual-sync-analog-brass`, and `pathfinder-generative-live`.
   - **One-Click Build `.fwsc` & Run `fm1-emu`**: Compile your edited modular rack directly from the browser, inspect the real emulated 240×240 FM-1 LCD image + WAV audio stats, and download the `.fwsc` file for your FM-1.
3. **VCV Rack 2 Linux Installation & Secret-Backed Auth (`scripts/vcv_auth_sync.py`, `scripts/launch-vcv-rack.sh`)**:
   - Official VCV Rack 2 Linux x64 binary (`~/.local/bin/vcv-rack`), Rack SDK, full Rack source, 646-plugin Library index (5,434 modules / 442 open-source repos), and 14 flagship open-source module packs.
   - Authenticates headless with `VCV_EMAIL` / `VCV_PASSWORD` (or `VCV_LIBRARY_TOKEN`) stored as Antigravity environment secrets into `~/.local/share/Rack2/settings.json` (never committed to git).
4. **MCP Servers, Graphify Knowledge Graph & Antigravity Skills (`.agents/mcp_config.json`, `.agents/skills/`, `graphify-out/`)**:
   - **9 MCP servers**: `graphify` (`~/.local/bin/graphify-mcp`), `context7` (`@upstash/context7-mcp`), `colab-mcp` (`googlecolab/colab-mcp`), `fm1-modular-studio`, `fm1-open-workbench`, `playwright-ui` (`@playwright/mcp`), `shadcn-ui`, `gitkraken`, and `google-developer-knowledge`.
   - **3 Antigravity skills**: `fm1-modular-dev`, `ui-design-studio`, and `graphify-fm1-studio` (plus native Graphify `.agents/rules/graphify.md` & git hooks).
5. **Blank-Canvas Visual Firmware Suite in Google Colab (`notebooks/FM1_Modular_Studio_Colab.ipynb`) + Colab CLI**:
   - Boots in ~30s via `scripts/setup-env.sh --colab-fast` on CPU or GPU (T4/L4/A100), starts on a **Blank Black Canvas**, supports **Load/Export Project**, **On-Demand Library & Example Snippets Importer**, **native `google.colab.ai` / Ollama GPU AI Agent**, **Export as Firmware (`.fwsc`)**, and a **WebMIDI + Rescue Hardware Update & Restore Tool**.
   - Control remote Colab GPU runtimes from terminal via `google-colab-cli` (`colab new -s fm1 --gpu T4`, `colab upload`, `colab run`, `colab ls`, `colab sessions`) or bridge directly via `colab-mcp`.
6. **Hardware Specs & Scraped Community Feature Matrix (`docs/`)**:
   - [`docs/FM1_HARDWARE_SPECS_AND_MAPPING.md`](docs/FM1_HARDWARE_SPECS_AND_MAPPING.md) — JieLi AC791N chipset, flash map, GPIO/SPI1/ALNK0 pinouts, 27 keys, 14 buttons, 7 encoders, 41 LED IDs, Wi-Fi `wl30` MMIO, MIDI/SysEx, and Move bridge mappings.
   - [`docs/FM1_COMMUNITY_FEATURES_MATRIX.md`](docs/FM1_COMMUNITY_FEATURES_MATRIX.md) — Scraped feature comparison across open-source FM-1 community firmwares.

## Quick Start

```bash
# 1. Run idempotent environment setup (JieLi pi32v2 toolchain, AC791N SDK, fm1-emu,
#    VCV Rack 2 Free + SDK + Library, MCP servers, Colab/Antigravity/GitKraken CLIs, and all vendor repos)
bash scripts/setup-env.sh

# 2. (Optional) Sync VCV Rack 2 Library auth from Antigravity secrets & launch VCV Rack 2
python3 scripts/vcv_auth_sync.py
bash scripts/launch-vcv-rack.sh

# 3. Launch FM-1 Modular Studio web editor (http://localhost:8765)
bash scripts/start-studio.sh

# 4. Compile custom modular firmware v0.2 & verify in fm1-emu
python3 firmware/build_fm1_modular_rack.py
fm1-emu --fwsc build/FM1_MODULAR_RACK.fwsc --ms 750 \
  --keys '100-320:midi:903c64,120-320:midi:904064,140-320:midi:904364,340-390:seq,450-500:play' \
  --wav build/preview.wav --snap 280,700
```
