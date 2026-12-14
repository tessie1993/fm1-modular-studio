---
name: fm1-modular-dev
description: Build, customize, emulate, and visually edit custom M-VAVE FM-1 modular synthesizer firmware (VCV Rack 2 style, Rust & C++ DSP, Shrub/FM-1 Open web editor, Colab workspace, and MCP control).
---
# FM-1 Modular Firmware Development Skill

Use this skill whenever designing modular synth components, editing FM-1 hardware pages/button mappings, porting VCV Rack 2 / Mutable / Shrub / Guru-600 DSP algorithms, or running the FM-1 Modular Studio & Colab workspace.

## Key Paths & Environment Variables
- Repo root: `$FM1_STUDIO_ROOT` (`/home/antigravity/tessie1993/fm1-modular-studio`)
- JieLi `pi32v2` toolchain: `$JIELI_TOOLCHAIN` (`~/.jieli/toolchain`)
- JieLi AC791N SDK: `$AC79_SDK` (`~/fw-AC79_AIoT_SDK`)
- VCV Rack 2 SDK: `$RACK_DIR` (`$FM1_STUDIO_ROOT/vendor/vcv/Rack-SDK`)
- FM-1 Linux emulator: `fm1-emu` & `fm1-live` (`~/.local/bin/fm1-emu`)
- Live Studio Web Editor: `scripts/start-studio.sh` (port `${FM1_STUDIO_PORT:-8765}`)
- MCP Bridge: `mcp/fm1_studio_mcp.py`

## Standard Workflows

1. **Observe & Control the Graphical Editor (Agent + Mouse Co-Editing)**:
   - Start or verify the studio server: `curl -sf http://127.0.0.1:8765/api/state`
   - Use `fm1-modular-studio` MCP tools (`studio_get_state`, `studio_add_module`, `studio_connect_cable`, `studio_set_param`, `studio_configure_page`, `studio_load_bank`, `studio_save_bank`, `studio_export_firmware_code`) to inspect and manipulate the rack live.
2. **Porting a VCV Rack 2 / DSP Algorithm to FM-1**:
   - Inspect reference source in `vendor/vcv/` (`Fundamental`, `AudibleInstruments`, `pichenettes-eurorack`, `BogaudioModules`, `surge-rack`) or `vendor/dsp/` (`DaisySP`, `sst-filters`, `sst-effects`, `signalsmith-dsp`, `airwindows`, `fundsp`).
   - Implement allocation-free DSP in `crates/fm1-dsp-core/src/lib.rs` (Rust + C ABI / WASM) or `cpp/fm1-modules/` (C++17).
   - Register the module in `studio/server.py` (`MODULE_CATALOG`) so it appears in the graphical rack and MCP catalog.
   - Verify: `cargo test`, `cargo check --target wasm32-unknown-unknown`, and `ctest --test-dir cpp/fm1-modules/build`.
3. **FM-1 Firmware Compilation & Emulation**:
   - Reference `vendor/fm1/fm1_open`, `vendor/fm1/fm1-dock`, `vendor/fm1/dinghy`, `vendor/fm1/guru-600`, and `vendor/fm1/fm1-base` for board/display/USB-MIDI plumbing.
   - Test `.fwsc` or `.elf` binaries headlessly via `fm1-emu <firmware.fwsc> --wav out.wav --seconds 2.0`.
4. **Google Colab Execution**:
   - Use `colab new` / `colab exec` (`google-colab-cli`) or `colab-mcp` to run GPU/cloud builds and open `notebooks/FM1_Modular_Studio_Colab.ipynb`.
