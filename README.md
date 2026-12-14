# FM-1 Modular Studio

**Open-Source VCV Rack 2-Inspired Modular Synthesizer Firmware, Graphical Web Editor, Linux Emulator & AI Agent Workbench for the M-VAVE FM-1**

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/tessie1993/fm1-modular-studio/blob/main/notebooks/FM1_Modular_Studio_Colab.ipynb)

## What's Inside

1. **Real Flashable FM-1 Modular Firmware (`firmware/`)**:
   - **`FM1_MODULAR_RACK.fwsc`** (`python3 firmware/build_fm1_modular_rack.py`): 4-voice polyphonic fixed-point modular synthesizer firmware compiled natively on Linux for the JieLi AC791N `pi32v2` CPU — reading your edited modules, patch topology, and `K1`–`K4` hardware page labels straight from the Web Editor (`generated_fm1_modular.h`), with a live 240×240 TFT oscilloscope, USB Audio/MIDI, TRS MIDI, FM-1 Mirror, and >500 KiB free flash.
   - **`FM1_MODULAR_OPEN.fwsc`** (`python3 firmware/build_fm1_open_modular.py`): Official `m-vave/fm1_open` V14 SDK compiled and `.fwsc`-packaged natively on Linux.
   - Verified end-to-end in the Linux **`fm1-emu`** hardware emulator (real 44.1 kHz WAV audio + 240×240 LCD capture).
2. **FM-1 Modular Studio Web Editor (`studio/`)**:
   - **VCV Rack 2-Style Modular Patchbay**: Add, swap, and cable modular synth components (`VCV PolyBLEP VCO`, `Wavetable Morph Osc`, `Dual-Sync Analog Osc`, `Mutable Braids Macro Osc`, `ZDF SVF Filter`, `24dB Transistor Ladder`, `ADSR`, `LFO`, `Stereo Tape Delay`, `SST Drive & Bitcrusher`) with live **Web Audio API** sound & **WebMIDI**.
   - **Drag-and-Drop Modulation Routing & Mod Matrix**: Drag modulation pills (`ENV1`, `LFO1`, `MACRO 1–4`, `NOTE`, `VELO`, `RAND`) directly onto module parameters, inspect bipolar mod arcs and the interactive Mod Matrix & Signal Flow overview.
   - **FM-1 Hardware Pages & Button Mapping**: Visually design FM-1 hardware **Pages**, assign physical encoders **`K1`–`K4`** and buttons (`ENV`, `MOD`, `FX`, `PLAY`, `REC`, `SAVE`), and preview the live **240×240 FM-1 TFT Screen**.
   - **128-Slot Bank Librarian & Modular Packs (`banks/*.fm1pack.json`)**: Swap entire firmware packs (modules + cables + mod matrix + hardware pages + mappings) in one click and sync over WebMIDI SysEx.
   - **One-Click Build `.fwsc` & Run `fm1-emu`**: Compile your edited modular rack directly from the browser, inspect the real emulated 240×240 FM-1 LCD image + WAV audio stats, and download the `.fwsc` file for your FM-1.
3. **Google Colab Workspace (`notebooks/FM1_Modular_Studio_Colab.ipynb`)**:
   - Runs **FM-1 Modular Studio** inside Colab (`serve_kernel_port_as_iframe(8765)`), **VCV Rack 2 Desktop** live in Colab (`Xvfb` + `noVNC`), **interactive `fm1-emu` Browser WASM + Headless CLI**, **VCV Library Explorer** (646 plugins / 5,434 modules / 442 open-source repos), and **Antigravity CLI (`agy`) + Colab MCP**.
4. **Hardware Specs & Scraped Community Feature Matrix (`docs/`)**:
   - [`docs/FM1_HARDWARE_SPECS_AND_MAPPING.md`](docs/FM1_HARDWARE_SPECS_AND_MAPPING.md) — JieLi AC791N chipset, flash map, GPIO/SPI1/ALNK0 pinouts, 27 keys, 14 buttons, 7 encoders, 41 LED IDs, and MIDI/SysEx protocols.
   - [`docs/FM1_COMMUNITY_FEATURES_MATRIX.md`](docs/FM1_COMMUNITY_FEATURES_MATRIX.md) — Scraped feature comparison across open-source FM-1 community firmwares.

## Quick Start

```bash
# 1. Run idempotent environment setup (JieLi pi32v2 toolchain, AC791N SDK, fm1-emu,
#    VCV Rack 2 Free + SDK + Library, Colab/Antigravity/GitKraken CLIs, and all vendor repos)
bash scripts/setup-env.sh

# 2. Launch FM-1 Modular Studio web editor (http://localhost:8765)
bash scripts/start-studio.sh

# 3. Compile custom modular firmware & verify in fm1-emu
python3 firmware/build_fm1_modular_rack.py
fm1-emu --fwsc build/FM1_MODULAR_RACK.fwsc --ms 750 \
  --keys '150-650:midi:903c64,200-650:midi:904064,250-650:midi:904364' \
  --wav build/preview.wav --snap 500
```
