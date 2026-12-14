# Graph Report - fm1-modular-studio  (2026-12-14)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 328 nodes · 633 edges · 17 communities (13 shown, 4 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 19 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `72bdcb98`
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

## God Nodes (most connected - your core abstractions)
1. `StereoTapeDelayModule` - 25 edges
2. `DualSyncOscModule` - 21 edges
3. `_req()` - 20 edges
4. `api_plain_english_command()` - 20 edges
5. `ModuleKind` - 12 edges
6. `package_fwsc()` - 10 edges
7. `Module` - 9 edges
8. `api_emulate()` - 9 edges
9. `ensure_project_meta()` - 9 edges
10. `Fm1ModularVoice` - 9 edges

## Surprising Connections (you probably didn't know these)
- `main()` --references--> `DualSyncOscModule`  [INFERRED]
  cpp/fm1-modules/src/test_rack.cpp → cpp/fm1-modules/include/fm1_module_api.hpp
- `main()` --references--> `StereoTapeDelayModule`  [INFERRED]
  cpp/fm1-modules/src/test_rack.cpp → cpp/fm1-modules/include/fm1_module_api.hpp
- `DualSyncOscModule::process()` --references--> `ProcessArgs`  [EXTRACTED]
  cpp/fm1-modules/src/modular_rack.cpp → cpp/fm1-modules/include/fm1_module_api.hpp
- `StereoTapeDelayModule::process()` --references--> `ProcessArgs`  [EXTRACTED]
  cpp/fm1-modules/src/modular_rack.cpp → cpp/fm1-modules/include/fm1_module_api.hpp
- `setup-env.sh script` --calls--> `fetch-vendor.sh script`  [EXTRACTED]
  scripts/setup-env.sh → scripts/fetch-vendor.sh

## Import Cycles
- None detected.

## Communities (17 total, 4 thin omitted)

### Community 0 - "server.py"
Cohesion: 0.08
Nodes (44): AddModuleReq, api_add_mod_route(), api_add_module(), api_banks(), api_catalog(), api_connect_cable(), api_design_ui(), api_disconnect_cable() (+36 more)

### Community 1 - "json"
Cohesion: 0.08
Nodes (22): _req(), studio_add_mod_route(), studio_add_module(), studio_agent_command(), studio_build_firmware(), studio_configure_page(), studio_connect_cable(), studio_design_ui() (+14 more)

### Community 2 - "lib.rs"
Cohesion: 0.09
Nodes (18): Adsr, fm1_modular_init(), fm1_modular_tick(), Fm1ModularVoice, GLOBAL_VOICE, ladder_filter_self_oscillates_safely(), LadderFilter, MAX_CABLES (+10 more)

### Community 3 - "build_fm1_open_modular.py"
Cohesion: 0.14
Nodes (15): build_modular_rack_fw(), ensure_generated_header(), build_firmware(), encode_boot(), jl_cipher(), jl_crc(), package_fwsc(), put_num() (+7 more)

### Community 4 - "fm1_modular_rack.c"
Cohesion: 0.12
Nodes (15): app_audio(), app_main(), apply_generated_studio_config(), clamp15(), draw_modular_screen(), euclid_hit(), eval_osc(), fast_sine() (+7 more)

### Community 5 - "StereoTapeDelayModule"
Cohesion: 0.11
Nodes (10): backup_to_drive(), build_and_emulate(), launch_design_deck_widgets(), _on_ai(), _on_apply(), _on_build(), start_colab_ai_bridge(), start_studio() (+2 more)

### Community 6 - "DualSyncOscModule"
Cohesion: 0.11
Nodes (14): StereoTapeDelayModule, bufL_, bufR_, feedback_, inL, inR, kMaxSamples, lpStateL_ (+6 more)

### Community 7 - "modular_rack.cpp"
Cohesion: 0.13
Nodes (10): DualSyncOscModule, detuneSemi_, oscMix_, outAudio, phaseA_, phaseB_, polyMod, pw_ (+2 more)

### Community 8 - "Module"
Cohesion: 0.17
Nodes (12): ModuleKind, AdsrEnv, DualSyncOsc, FxDriveCrush, FxTapeDelay, Ladder24dB, Lfo, MacroHarmonics (+4 more)

### Community 9 - "setup-env.sh"
Cohesion: 0.20
Nodes (8): DualSyncOscModule::getParam(), DualSyncOscModule::process(), DualSyncOscModule::reset(), DualSyncOscModule::setParam(), polyBlep(), StereoTapeDelayModule::getParam(), StereoTapeDelayModule::reset(), StereoTapeDelayModule::setParam()

### Community 11 - "ProcessArgs"
Cohesion: 0.33
Nodes (4): fetch-vendor.sh script, PATH, persist_env(), setup-env.sh script

### Community 13 - "launch-vcv-rack.sh"
Cohesion: 0.40
Nodes (5): ProcessArgs, frame, sampleRate, sampleTime, StereoTapeDelayModule::process()

### Community 14 - "fm1-dsp-core"
Cohesion: 0.50
Nodes (3): FM1_STUDIO_HOST, FM1_STUDIO_PORT, start-studio.sh script

## Knowledge Gaps
- **40 isolated node(s):** `PATH`, `frame`, `sampleRate`, `sampleTime`, `FM1_STUDIO_HOST` (+35 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 134 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `StereoTapeDelayModule` connect `DualSyncOscModule` to `setup-env.sh`, `fm1_module_api.hpp`, `start-studio.sh`, `launch-vcv-rack.sh`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **What connects `PATH`, `frame`, `sampleRate` to the rest of the system?**
  _40 weakly-connected nodes found - possible missing edges._
- **Should `server.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08033362598770852 - nodes in this community are weakly interconnected._
- **Why does `DualSyncOscModule` connect `modular_rack.cpp` to `setup-env.sh`, `fm1_module_api.hpp`, `start-studio.sh`?**
  _High betweenness centrality (0.016) - this node is a cross-community bridge._
- **Should `json` be split into smaller, more focused modules?**
  _Cohesion score 0.08144796380090498 - nodes in this community are weakly interconnected._
- **Why does `api_plain_english_command()` connect `server.py` to `json`, `build_fm1_open_modular.py`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Should `lib.rs` be split into smaller, more focused modules?**
  _Cohesion score 0.09365079365079365 - nodes in this community are weakly interconnected._