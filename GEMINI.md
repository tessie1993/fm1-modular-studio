# FM-1 Modular Studio — Antigravity Project Rules

This repository is the **M-VAVE FM-1 Modular Firmware & Visual Editor Suite** (`tessie1993/fm1-modular-studio`), 100% open-source with clean original naming.

## Hardware Target & Specs
- See [`docs/FM1_HARDWARE_SPECS_AND_MAPPING.md`](docs/FM1_HARDWARE_SPECS_AND_MAPPING.md) and [`docs/FM1_COMMUNITY_FEATURES_MATRIX.md`](docs/FM1_COMMUNITY_FEATURES_MATRIX.md).
- **SoC**: JieLi AC791N (WL82), dual-core 32-bit `pi32v2` (`-target pi32v2 -mcpu=r3`), 1 MiB SRAM, 1 MiB SPI NOR Flash (`P25Q80` / `UC25HQ80`).
- **I/O**: 240×240 RGB565 ST7789 SPI1 TFT LCD, 27 keys (`F3..G5`), 14 buttons (`BTN_*`), 7 rotary encoders (`ENC_SELECT`, `ENC_ALGORITHM`, `ENC_KNOB1..4`, `ENC_PRESETS`), USB-C (MIDI + Audio + SysEx OTA), TRS MIDI IN, BLE/Wi-Fi.
- **Firmware Build Targets**:
  - `python3 firmware/build_fm1_modular_rack.py` → `build/FM1_MODULAR_RACK.fwsc` (4-voice VCV-style modular rack compiled from Web Editor `generated_fm1_modular.h`, >500 KiB free flash, fast boot in `fm1-emu`).
  - `python3 firmware/build_fm1_open_modular.py` → `build/FM1_MODULAR_OPEN.fwsc` (official `m-vave/fm1_open` V14 SDK compiled natively on Linux).

## Live Editor, Graphify, Context7 & Colab MCP Integration
- **Graphify Knowledge Graph (`graphify-out/graph.json`)**: Always query Graphify first (via the `graphify` MCP server or `graphify def/callers/callees/outline/query/explain` CLI) before running broad `rg` or multi-file reads. Refresh with `graphify extract . --code-only --cargo --global --as fm1-modular-studio` (also maintained automatically by installed git hooks).
- **Context7 MCP (`@upstash/context7-mcp`)**: Use Context7 MCP for up-to-date library documentation and code examples across FastAPI, Colab, Rust, C++, and audio DSP crates.
- **Google Colab CLI & Colab MCP (`colab`, `googlecolab/colab-mcp`)**: Provision/manage remote Colab GPU runtimes (`colab new -s fm1 --gpu T4`, `colab upload`, `colab run`, `colab ls`) and bridge live Colab notebooks via `colab-mcp`.
- The graphical Blank-Canvas Visual Firmware Design Suite runs via `bash scripts/start-studio.sh` on port `${FM1_STUDIO_PORT:-8765}` (set `FM1_START_BLANK=1` to boot on a blank black canvas).
- Use the `fm1-modular-studio` MCP server (`mcp/fm1_studio_mcp.py`) to inspect and control the live modular rack, patch cables, drag-and-drop mod matrix, 240×240 TFT UI Designer, firmware features/settings, FM-1 hardware pages, button/knob mappings, `.fm1pack.json` banks, `.fwsc` builds, and `fm1-emu` runs.
- Keep embedded DSP code allocation-free (`crates/fm1-dsp-core`, `cpp/fm1-modules`, `firmware/rack_src/fm1_modular_rack.c`; integer-only Q15 fixed-point for `pi32v2` bare-metal).
- Do not include references to proprietary software brands or closed-source synth names in project code, UI, or docs.
- Never commit secrets or `.env` files.
