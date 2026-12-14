# Graph Report - fm1-modular-studio  (2026-12-14)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 303 nodes · 594 edges · 15 communities (11 shown, 4 thin omitted)
- Extraction: 97% EXTRACTED · 3% INFERRED · 0% AMBIGUOUS · INFERRED: 16 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `54e8445d`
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

## Communities (15 total, 4 thin omitted)

### Community 0 - "server.py"
Cohesion: 0.08
Nodes (45): AddModuleReq, api_add_mod_route(), api_add_module(), api_banks(), api_build_firmware(), api_catalog(), api_connect_cable(), api_design_ui() (+37 more)

### Community 1 - "json"
Cohesion: 0.08
Nodes (23): _req(), studio_add_mod_route(), studio_add_module(), studio_agent_command(), studio_build_firmware(), studio_configure_page(), studio_connect_cable(), studio_design_ui() (+15 more)

### Community 2 - "lib.rs"
Cohesion: 0.06
Nodes (30): Adsr, fm1_modular_init(), fm1_modular_tick(), Fm1ModularVoice, GLOBAL_VOICE, ladder_filter_self_oscillates_safely(), LadderFilter, MAX_CABLES (+22 more)

### Community 3 - "build_fm1_open_modular.py"
Cohesion: 0.16
Nodes (13): build_modular_rack_fw(), ensure_generated_header(), build_firmware(), encode_boot(), jl_cipher(), jl_crc(), package_fwsc(), put_num() (+5 more)

### Community 4 - "fm1_modular_rack.c"
Cohesion: 0.12
Nodes (15): app_audio(), app_main(), apply_generated_studio_config(), clamp15(), draw_modular_screen(), euclid_hit(), eval_osc(), fast_sine() (+7 more)

### Community 5 - "StereoTapeDelayModule"
Cohesion: 0.11
Nodes (14): StereoTapeDelayModule, bufL_, bufR_, feedback_, inL, inR, kMaxSamples, lpStateL_ (+6 more)

### Community 6 - "DualSyncOscModule"
Cohesion: 0.13
Nodes (10): DualSyncOscModule, detuneSemi_, oscMix_, outAudio, phaseA_, phaseB_, polyMod, pw_ (+2 more)

### Community 7 - "modular_rack.cpp"
Cohesion: 0.20
Nodes (8): DualSyncOscModule::getParam(), DualSyncOscModule::process(), DualSyncOscModule::reset(), DualSyncOscModule::setParam(), polyBlep(), StereoTapeDelayModule::getParam(), StereoTapeDelayModule::reset(), StereoTapeDelayModule::setParam()

### Community 9 - "setup-env.sh"
Cohesion: 0.33
Nodes (4): fetch-vendor.sh script, PATH, persist_env(), setup-env.sh script

### Community 11 - "ProcessArgs"
Cohesion: 0.40
Nodes (5): ProcessArgs, frame, sampleRate, sampleTime, StereoTapeDelayModule::process()

### Community 12 - "start-studio.sh"
Cohesion: 0.50
Nodes (3): FM1_STUDIO_HOST, FM1_STUDIO_PORT, start-studio.sh script

## Knowledge Gaps
- **40 isolated node(s):** `frame`, `sampleRate`, `sampleTime`, `FM1_STUDIO_HOST`, `FM1_STUDIO_PORT` (+35 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 121 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `StereoTapeDelayModule` connect `StereoTapeDelayModule` to `Module`, `fm1_module_api.hpp`, `ProcessArgs`, `modular_rack.cpp`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **What connects `frame`, `sampleRate`, `sampleTime` to the rest of the system?**
  _40 weakly-connected nodes found - possible missing edges._
- **Should `server.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08013640238704177 - nodes in this community are weakly interconnected._
- **Why does `DualSyncOscModule` connect `DualSyncOscModule` to `Module`, `fm1_module_api.hpp`, `modular_rack.cpp`?**
  _High betweenness centrality (0.019) - this node is a cross-community bridge._
- **Should `json` be split into smaller, more focused modules?**
  _Cohesion score 0.08127721335268505 - nodes in this community are weakly interconnected._
- **Why does `api_plain_english_command()` connect `server.py` to `json`?**
  _High betweenness centrality (0.015) - this node is a cross-community bridge._
- **Should `lib.rs` be split into smaller, more focused modules?**
  _Cohesion score 0.06294326241134751 - nodes in this community are weakly interconnected._