# FM-1 Modular Studio

**VCV Rack 2-inspired Modular Synthesizer Firmware, Graphical Web Editor, Linux Emulator & AI Agent Workbench for the M-VAVE FM-1**

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/tessie1993/fm1-modular-studio/blob/main/notebooks/FM1_Modular_Studio_Colab.ipynb)

## What's Inside

1. **FM-1 Modular Studio Web Editor (`studio/`)**:
   - **VCV Rack 2-style Modular Patchbay**: Add, swap, and cable modular synth components (`VCV PolyBLEP VCO`, `Shrub / Serum Wavetable`, `Guru-600 Prophet Dual Osc`, `Mutable Braids Macro Osc`, `ZDF SVF Filter`, `24dB Moog Ladder`, `ADSR`, `LFO`, `Stereo Tape Delay`, `SST Drive & Bitcrusher`) with live **Web Audio API** sound & **WebMIDI**.
   - **FM-1 Hardware Pages & Button Mapping**: Visually design FM-1 hardware **Pages**, assign physical encoders **`K1`–`K4`** and buttons (`ENV`, `MOD`, `FX`, `PLAY`, `REC`, `SAVE`), and watch the live **240×240 FM-1 TFT Screen Simulator**.
   - **Serum / Shrub-Style Banks & Packs (`banks/*.fm1pack.json`)**: Swap entire firmware packs (modules + cables + hardware pages + mappings) in one click.
   - **Live Rust & C/C++ Firmware Codegen + `fm1-emu` Linux Emulator Bridge**.
2. **Real-Time Agent Integration (`mcp/fm1_studio_mcp.py` & `.agents/`)**:
   - Bidirectional WebSocket + REST + **Model Context Protocol (MCP)** bridge so **Antigravity (`agy`)** and **Google Colab** agents can **observe** your live rack/screen and **control** the editor alongside manual mouse editing.
   - Pre-configured `.agents/mcp_config.json` linking:
     - `fm1-modular-studio` (live graphical editor MCP)
     - `colab-mcp` (`googlecolab/colab-mcp`)
     - `gitkraken` (`gk mcp`)
     - `google-developer-knowledge` (`developerknowledge.googleapis.com/mcp`)
     - `fm1-workbench` (`thegiantsnail/fm1-workbench-public`)
3. **Rust & C++ Modular DSP Libraries (`crates/fm1-dsp-core` & `cpp/fm1-modules`)**:
   - `crates/fm1-dsp-core`: Allocation-free Rust modular DSP engine targeting native Linux, `wasm32-unknown-unknown`, and C ABI (`extern "C"`), tested with `fundsp` & `dasp`.
   - `cpp/fm1-modules`: VCV Rack-inspired C++17 module framework wired to vendored `Signalsmith DSP`, `SST Filters`, `DaisySP`, and Mutable Instruments algorithms.
4. **Full Upstream Ecosystem (`vendor/MANIFEST.json`, hydrated via `scripts/fetch-vendor.sh`)**:
   - **FM-1 Firmware Templates & Tools**: `m-vave/fm1_open`, `MarcGoudy/guru-600`, `joakimeriksson/fm1-dock`, `joakimeriksson/fm1-emu`, `hugelton/Felucca`, `felucca-bsp`, `Felucca-Engines`, `zvenson/dinghy`, `charlesvestal/fm1-base`, `Quixotic7/MvaveFM1-Designer`, `thegiantsnail/fm1-workbench-public`, `cicloid/awesome-fm-1`, `aroum/fm1-custom-fw`, `AL-255/FM-1-RE`, `DimmKirr/fm1-playwright`, `maxfridbe/mvave-fm1`, `jvitkauskas/pi32v2-isa`.
   - **VCV Rack 2**: `Rack-SDK-2.6.6-lin-x64`, `VCVRack/Rack`, `Fundamental`, `AudibleInstruments`, `Befaco`, `ESeries`, `pichenettes-eurorack`, `BogaudioModules`, `surge-rack`.
   - **Audio DSP Libraries**: `DaisySP`, `sst-filters`, `sst-effects`, `sst-waveshapers`, `signalsmith-dsp`, `airwindows`, `fundsp`, `nih-plug`.

## Quick Start

```bash
# 1. Run idempotent environment setup (installs JieLi pi32v2 toolchain, AC79 SDK,
#    fm1-emu, colab CLI, agy CLI, GitKraken CLI, VCV Rack 2 SDK, and all vendor repos)
bash scripts/setup-env.sh

# 2. Launch FM-1 Modular Studio web editor (http://localhost:8765)
bash scripts/start-studio.sh

# 3. Run Rust & C++ DSP tests
cargo test
cargo check --target wasm32-unknown-unknown
ctest --test-dir cpp/fm1-modules/build --output-on-failure
```

## Google Colab Workflow

Open [`notebooks/FM1_Modular_Studio_Colab.ipynb`](notebooks/FM1_Modular_Studio_Colab.ipynb) directly in Google Colab, or provision a Colab runtime from your terminal using the installed Google Colab CLI:

```bash
colab new --gpu T4
colab exec -f scripts/setup-env.sh
```
