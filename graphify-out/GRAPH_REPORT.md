# Graph Report - fm1-modular-studio  (2026-12-14)

## Corpus Check
- 24 files · ~32,123 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .example 1, .ipynb 1)

## Summary
- 356 nodes · 750 edges · 21 communities (17 shown, 4 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 32 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `fccc5cb2`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- server.py
- json
- lib.rs
- build_fm1_open_modular.py
- fm1_modular_rack.c
- StereoTapeDelayModule
- DualSyncOscModule
- modular_rack.cpp
- Module
- setup-env.sh
- fm1_module_api.hpp
- ProcessArgs
- start-studio.sh
- launch-vcv-rack.sh
- fm1-dsp-core
- launch-vcv-rack.sh
- fm1-dsp-core
- api_new_blank_project
- start-studio.sh
- launch-vcv-rack.sh
- fm1-dsp-core

## God Nodes (most connected - your core abstractions)
1. `api_plain_english_command()` - 27 edges
2. `StereoTapeDelayModule` - 25 edges
3. `DualSyncOscModule` - 21 edges
4. `_req()` - 20 edges
5. `ensure_project_meta()` - 15 edges
6. `ModuleKind` - 12 edges
7. `launch_design_deck_widgets()` - 11 edges
8. `api_import_library()` - 11 edges
9. `studio_request()` - 10 edges
10. `package_fwsc()` - 10 edges

## Surprising Connections (you probably didn't know these)
- `main()` --references--> `DualSyncOscModule`  [INFERRED]
  cpp/fm1-modules/src/test_rack.cpp → cpp/fm1-modules/include/fm1_module_api.hpp
- `main()` --references--> `StereoTapeDelayModule`  [INFERRED]
  cpp/fm1-modules/src/test_rack.cpp → cpp/fm1-modules/include/fm1_module_api.hpp
- `DualSyncOscModule::process()` --references--> `ProcessArgs`  [EXTRACTED]
  cpp/fm1-modules/src/modular_rack.cpp → cpp/fm1-modules/include/fm1_module_api.hpp
- `setup-env.sh script` --calls--> `fetch-vendor.sh script`  [EXTRACTED]
  scripts/setup-env.sh → scripts/fetch-vendor.sh
- `StereoTapeDelayModule::process()` --references--> `ProcessArgs`  [EXTRACTED]
  cpp/fm1-modules/src/modular_rack.cpp → cpp/fm1-modules/include/fm1_module_api.hpp

## Import Cycles
- None detected.

## Communities (21 total, 4 thin omitted)

### Community 0 - "server.py"
Cohesion: 0.08
Nodes (23): _req(), studio_add_mod_route(), studio_add_module(), studio_agent_command(), studio_build_firmware(), studio_configure_page(), studio_connect_cable(), studio_design_ui() (+15 more)

### Community 1 - "json"
Cohesion: 0.09
Nodes (18): Adsr, fm1_modular_init(), fm1_modular_tick(), Fm1ModularVoice, GLOBAL_VOICE, ladder_filter_self_oscillates_safely(), LadderFilter, MAX_CABLES (+10 more)

### Community 2 - "lib.rs"
Cohesion: 0.10
Nodes (22): api_build_firmware(), api_emulate(), api_export_c(), api_import_project(), api_save_bank(), api_save_custom_code(), api_set_param(), api_update_page() (+14 more)

### Community 3 - "build_fm1_open_modular.py"
Cohesion: 0.09
Nodes (14): backup_to_drive(), build_and_emulate(), launch_design_deck_widgets(), _on_ai(), _on_apply(), _on_backup(), _on_blank(), _on_build() (+6 more)

### Community 4 - "fm1_modular_rack.c"
Cohesion: 0.12
Nodes (15): app_audio(), app_main(), apply_generated_studio_config(), clamp15(), draw_modular_screen(), euclid_hit(), eval_osc(), fast_sine() (+7 more)

### Community 5 - "StereoTapeDelayModule"
Cohesion: 0.16
Nodes (13): build_modular_rack_fw(), ensure_generated_header(), build_firmware(), encode_boot(), jl_cipher(), jl_crc(), package_fwsc(), put_num() (+5 more)

### Community 6 - "DualSyncOscModule"
Cohesion: 0.22
Nodes (13): api_add_mod_route(), api_banks(), api_connect_cable(), api_disconnect_cable(), api_list_backups(), api_remove_mod_route(), api_remove_module(), api_save_backup() (+5 more)

### Community 7 - "modular_rack.cpp"
Cohesion: 0.11
Nodes (14): StereoTapeDelayModule, bufL_, bufR_, feedback_, inL, inR, kMaxSamples, lpStateL_ (+6 more)

### Community 8 - "Module"
Cohesion: 0.25
Nodes (17): AddModuleReq, api_add_module(), api_design_ui(), api_import_library(), api_insert_snippet(), api_load_bank(), api_plain_english_command(), api_select_page() (+9 more)

### Community 9 - "setup-env.sh"
Cohesion: 0.13
Nodes (10): DualSyncOscModule, detuneSemi_, oscMix_, outAudio, phaseA_, phaseB_, polyMod, pw_ (+2 more)

### Community 10 - "fm1_module_api.hpp"
Cohesion: 0.17
Nodes (12): api_catalog(), api_download_backup(), api_download_firmware(), api_emu_lcd(), api_emu_wav(), api_export_project(), api_export_rust(), api_list_libraries() (+4 more)

### Community 11 - "ProcessArgs"
Cohesion: 0.17
Nodes (12): ModuleKind, AdsrEnv, DualSyncOsc, FxDriveCrush, FxTapeDelay, Ladder24dB, Lfo, MacroHarmonics (+4 more)

### Community 12 - "start-studio.sh"
Cohesion: 0.20
Nodes (8): DualSyncOscModule::getParam(), DualSyncOscModule::process(), DualSyncOscModule::reset(), DualSyncOscModule::setParam(), polyBlep(), StereoTapeDelayModule::getParam(), StereoTapeDelayModule::reset(), StereoTapeDelayModule::setParam()

### Community 14 - "fm1-dsp-core"
Cohesion: 0.38
Nodes (5): clone_shallow(), fetch-vendor.sh script, PATH, persist_env(), setup-env.sh script

### Community 16 - "fm1-dsp-core"
Cohesion: 0.40
Nodes (5): ProcessArgs, frame, sampleRate, sampleTime, StereoTapeDelayModule::process()

### Community 17 - "api_new_blank_project"
Cohesion: 0.50
Nodes (3): api_new_blank_project(), make_blank_project(), NewProjectReq

### Community 18 - "start-studio.sh"
Cohesion: 0.50
Nodes (3): FM1_STUDIO_HOST, FM1_STUDIO_PORT, start-studio.sh script

## Knowledge Gaps
- **40 isolated node(s):** `PATH`, `FM1_STUDIO_HOST`, `FM1_STUDIO_PORT`, `AdsrEnv`, `DualSyncOsc` (+35 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 134 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `StereoTapeDelayModule` connect `modular_rack.cpp` to `fm1-dsp-core`, `start-studio.sh`, `launch-vcv-rack.sh`, `launch-vcv-rack.sh`?**
  _High betweenness centrality (0.016) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `api_plain_english_command()` (e.g. with `.broadcast()` and `.record_event()`) actually correct?**
  _`api_plain_english_command()` has 3 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PATH`, `FM1_STUDIO_HOST`, `FM1_STUDIO_PORT` to the rest of the system?**
  _40 weakly-connected nodes found - possible missing edges._
- **Should `server.py` be split into smaller, more focused modules?**
  _Cohesion score 0.083710407239819 - nodes in this community are weakly interconnected._
- **Why does `api_plain_english_command()` connect `Module` to `server.py`, `api_new_blank_project`, `lib.rs`, `DualSyncOscModule`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Should `json` be split into smaller, more focused modules?**
  _Cohesion score 0.09365079365079365 - nodes in this community are weakly interconnected._
- **Should `lib.rs` be split into smaller, more focused modules?**
  _Cohesion score 0.09915966386554621 - nodes in this community are weakly interconnected._