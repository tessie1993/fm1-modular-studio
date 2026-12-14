# FM-1 Modular Studio — Antigravity Project Rules

This repository is the **M-VAVE FM-1 Modular Firmware & Visual Editor Suite** (`tessie1993/fm1-modular-studio`).

## Hardware Target
- **Device**: M-VAVE FM-1 Pocket Synthesizer (also SMK-37 compatible where board layers match)
- **SoC / CPU**: JieLi AC791N, dual-core 32-bit `pi32v2` (`-target pi32v2`)
- **Display**: 240×240 TFT LCD
- **Controls**: 25-key mini keyboard, 4 rotary encoders (`K1`–`K4`), hardware buttons (`HOME`, `PLAY`, `REC`, `SEQ`, `ENV`, `MOD`, `FX`, `SAVE`), USB-C (MIDI + Audio + OTA), TRS MIDI, BLE/Wi-Fi
- **Toolchain**: JieLi Linux toolchain at `$JIELI_TOOLCHAIN` (`~/.jieli/toolchain`), AC791N SDK at `$AC79_SDK` (`~/fw-AC79_AIoT_SDK`), Linux emulator `fm1-emu` at `~/.local/bin/fm1-emu`

## Architecture & Upstream Libraries (`vendor/`)
- **Firmware Templates (`vendor/fm1/`)**: `fm1_open` (official M-VAVE V14 template), `guru-600` (Prophet-600 Rust/C synth), `fm1-dock` (modular flash-slot architecture), `Felucca`, `felucca-bsp`, `Felucca-Engines`, `dinghy`, `fm1-base`, `fm1-emu`, `MvaveFM1-Designer`, `fm1-workbench`, `awesome-fm-1`, `fm1-custom-fw`, `FM-1-RE`
- **VCV Rack 2 & Modules (`vendor/vcv/`)**: `Rack`, `Rack-SDK` (`$RACK_DIR`), `Fundamental`, `AudibleInstruments`, `Befaco`, `BogaudioModules`, `ESeries`, `pichenettes-eurorack`, `surge-rack`
- **Rust & C++ DSP Libraries (`vendor/dsp/`)**: `DaisySP`, `sst-filters`, `sst-effects`, `sst-waveshapers`, `signalsmith-dsp`, `airwindows`, `fundsp`, `nih-plug`

## Live Editor & Agent Integration
- The graphical web editor runs via `python3 studio/server.py` on port `${FM1_STUDIO_PORT:-8765}`.
- Use the `fm1-modular-studio` MCP server (`mcp/fm1_studio_mcp.py`) to inspect and control the live rack, patch cables, FM-1 hardware pages, button/knob mappings, and `.fm1pack.json` banks in real time alongside the user.
- Keep embedded DSP code (`crates/fm1-dsp-core`, `cpp/fm1-modules`) allocation-free in the audio callback (`no_std`-friendly in Rust, fixed buffers in C/C++).
- Always run `cargo test`, `ctest --test-dir cpp/fm1-modules/build`, and `fm1-emu` checks after DSP or firmware edits.
- Never commit secrets or `.env` files.
