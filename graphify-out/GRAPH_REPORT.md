# Graph Report - fm1-modular-studio  (2026-12-14)

## Corpus Check
- 25 files · ~35,283 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .example 1, .ipynb 1)

## Summary
- 402 nodes · 876 edges · 17 communities (13 shown, 4 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 40 edges (avg confidence: 0.85)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `f9e8513c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- json
- json
- server.py
- colab_suite.py
- fm1_modular_rack.c
- StereoTapeDelayModule
- run_colab_notebook.py
- modular_rack.cpp
- setup-env.sh
- start-studio.sh
- launch-vcv-rack.sh
- fm1-dsp-core
- launch-vcv-rack.sh
- fm1-dsp-core
- start-studio.sh
- launch-vcv-rack.sh
- fm1-dsp-core

## God Nodes (most connected - your core abstractions)
1. `_req()` - 28 edges
2. `api_plain_english_command()` - 27 edges
3. `StereoTapeDelayModule` - 25 edges
4. `DualSyncOscModule` - 21 edges
5. `ensure_project_meta()` - 15 edges
6. `launch_design_deck_widgets()` - 14 edges
7. `ModuleKind` - 12 edges
8. `studio_request()` - 11 edges
9. `api_import_library()` - 11 edges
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

## Communities (17 total, 4 thin omitted)

### Community 0 - "json"
Cohesion: 0.07
Nodes (29): _req(), studio_add_mod_route(), studio_add_module(), studio_agent_command(), studio_build_firmware(), studio_configure_page(), studio_connect_cable(), studio_design_ui() (+21 more)

### Community 1 - "json"
Cohesion: 0.06
Nodes (30): Adsr, fm1_modular_init(), fm1_modular_tick(), Fm1ModularVoice, GLOBAL_VOICE, ladder_filter_self_oscillates_safely(), LadderFilter, MAX_CABLES (+22 more)

### Community 2 - "server.py"
Cohesion: 0.06
Nodes (72): AddModuleReq, api_add_mod_route(), api_add_module(), api_banks(), api_build_firmware(), api_catalog(), api_connect_cable(), api_design_ui() (+64 more)

### Community 3 - "colab_suite.py"
Cohesion: 0.08
Nodes (19): backup_to_drive(), build_and_emulate(), in_colab(), is_interactive_colab(), launch_design_deck_widgets(), _do_ai(), _do_apply(), _do_backup() (+11 more)

### Community 4 - "fm1_modular_rack.c"
Cohesion: 0.12
Nodes (15): app_audio(), app_main(), apply_generated_studio_config(), clamp15(), draw_modular_screen(), euclid_hit(), eval_osc(), fast_sine() (+7 more)

### Community 5 - "StereoTapeDelayModule"
Cohesion: 0.14
Nodes (15): build_modular_rack_fw(), ensure_generated_header(), build_firmware(), encode_boot(), jl_cipher(), jl_crc(), package_fwsc(), put_num() (+7 more)

### Community 6 - "run_colab_notebook.py"
Cohesion: 0.28
Nodes (8): _colab_base(), exec_cell(), _get_session_url(), load_notebook_code_cells(), main(), provision_session(), _run_cmd(), verify_local_artifacts()

### Community 7 - "modular_rack.cpp"
Cohesion: 0.11
Nodes (14): StereoTapeDelayModule, bufL_, bufR_, feedback_, inL, inR, kMaxSamples, lpStateL_ (+6 more)

### Community 9 - "setup-env.sh"
Cohesion: 0.13
Nodes (10): DualSyncOscModule, detuneSemi_, oscMix_, outAudio, phaseA_, phaseB_, polyMod, pw_ (+2 more)

### Community 12 - "start-studio.sh"
Cohesion: 0.20
Nodes (8): DualSyncOscModule::getParam(), DualSyncOscModule::process(), DualSyncOscModule::reset(), DualSyncOscModule::setParam(), polyBlep(), StereoTapeDelayModule::getParam(), StereoTapeDelayModule::reset(), StereoTapeDelayModule::setParam()

### Community 14 - "fm1-dsp-core"
Cohesion: 0.38
Nodes (5): clone_shallow(), fetch-vendor.sh script, PATH, persist_env(), setup-env.sh script

### Community 16 - "fm1-dsp-core"
Cohesion: 0.40
Nodes (5): ProcessArgs, frame, sampleRate, sampleTime, StereoTapeDelayModule::process()

### Community 18 - "start-studio.sh"
Cohesion: 0.50
Nodes (3): FM1_STUDIO_HOST, FM1_STUDIO_PORT, start-studio.sh script

## Knowledge Gaps
- **40 isolated node(s):** `PATH`, `FM1_STUDIO_HOST`, `FM1_STUDIO_PORT`, `AdsrEnv`, `DualSyncOsc` (+35 more)
  These have ≤1 connection - possible missing edges. (Counts symbols only; 148 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `api_plain_english_command()` connect `server.py` to `json`, `StereoTapeDelayModule`, `run_colab_notebook.py`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `api_plain_english_command()` (e.g. with `.broadcast()` and `.record_event()`) actually correct?**
  _`api_plain_english_command()` has 3 INFERRED edges - model-reasoned connections that need verification._
- **What connects `PATH`, `FM1_STUDIO_HOST`, `FM1_STUDIO_PORT` to the rest of the system?**
  _40 weakly-connected nodes found - possible missing edges._
- **Should `json` be split into smaller, more focused modules?**
  _Cohesion score 0.06713286713286713 - nodes in this community are weakly interconnected._
- **Why does `StereoTapeDelayModule` connect `modular_rack.cpp` to `fm1-dsp-core`, `start-studio.sh`, `launch-vcv-rack.sh`, `launch-vcv-rack.sh`?**
  _High betweenness centrality (0.013) - this node is a cross-community bridge._
- **Should `json` be split into smaller, more focused modules?**
  _Cohesion score 0.06294326241134751 - nodes in this community are weakly interconnected._
- **Should `server.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06303030303030303 - nodes in this community are weakly interconnected._