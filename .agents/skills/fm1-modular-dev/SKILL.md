---
name: fm1-modular-dev
description: Build, customize, emulate, and visually edit custom M-VAVE FM-1 modular synthesizer firmware (VCV Rack 2 style, Rust & C++ DSP, open-source web editor, Colab workspace with VCV Rack + fm1-emu, and MCP control).
---
# FM-1 Modular Firmware Development Skill

Use this skill whenever designing modular synth components, editing FM-1 hardware pages/button mappings, porting VCV Rack 2 / open-source DSP algorithms, compiling `.fwsc` firmware, or running the FM-1 Modular Studio & Colab workspace.

## Key Paths & Environment Variables
- Repo root: `$FM1_STUDIO_ROOT` (`/home/antigravity/tessie1993/fm1-modular-studio`)
- Hardware specs & button/encoder mappings: `docs/FM1_HARDWARE_SPECS_AND_MAPPING.md`
- Scraped community features matrix: `docs/FM1_COMMUNITY_FEATURES_MATRIX.md`
- JieLi `pi32v2` toolchain: `$JIELI_TOOLCHAIN` (`~/.jieli/toolchain`)
- JieLi AC791N SDK: `$AC79_SDK` (`~/fw-AC79_AIoT_SDK`)
- VCV Rack 2 SDK & runtime: `$RACK_DIR` (`$FM1_STUDIO_ROOT/vendor/vcv/Rack-SDK`), `vendor/vcv/Rack2Free`, and `scripts/vcv_library_fetch.py`
- FM-1 Linux emulator: `fm1-emu` & `fm1-live` (`~/.local/bin/fm1-emu`)
- Live Studio Web Editor: `scripts/start-studio.sh` (port `${FM1_STUDIO_PORT:-8765}`)
- MCP Bridge: `mcp/fm1_studio_mcp.py`

## Standard Workflows

1. **Observe & Control the Graphical Editor (Agent + Mouse Co-Editing)**:
   - Use `fm1-modular-studio` MCP tools (`studio_get_state`, `studio_add_module`, `studio_connect_cable`, `studio_add_mod_route`, `studio_set_param`, `studio_configure_page`, `studio_load_bank`, `studio_save_bank`, `studio_build_firmware`, `studio_run_emulator`).
2. **Build & Test Flashable `.fwsc` Firmware**:
   - Modular Rack firmware (custom VCV-style modules + 240×240 oscilloscope + K1–K4 pages):
     `python3 firmware/build_fm1_modular_rack.py` → `build/FM1_MODULAR_RACK.fwsc`
   - Official `fm1_open` V14 Linux build:
     `python3 firmware/build_fm1_open_modular.py` → `build/FM1_MODULAR_OPEN.fwsc`
   - Test headlessly in `fm1-emu`:
     `fm1-emu --fwsc build/FM1_MODULAR_RACK.fwsc --ms 750 --keys '150-650:midi:903c64,200-650:midi:904064' --wav out.wav --snap 500`
3. **Porting VCV Rack 2 & Open-Source DSP Libraries**:
   - Search 646 VCV Library plugins (5,434 modules, 442 open-source repos) with `python3 scripts/vcv_library_fetch.py search <query>`.
   - Port allocation-free DSP into `crates/fm1-dsp-core`, `cpp/fm1-modules`, and `firmware/rack_src/fm1_modular_rack.c`.
   - Verify with `cargo test`, `cargo check --target wasm32-unknown-unknown`, and `ctest --test-dir cpp/fm1-modules/build`.
