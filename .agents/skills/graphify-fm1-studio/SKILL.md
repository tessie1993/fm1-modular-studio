---
name: graphify-fm1-studio
description: Always-on Graphify knowledge graph navigation and MCP integration for tessie1993/fm1-modular-studio. Use FIRST before broad grepping or multi-file reads whenever exploring the FM-1 modular firmware, Studio web editor, MCP server, Rust/C++ DSP modules, or build scripts.
---
# Graphify Knowledge Graph Skill (`fm1-modular-studio`)

`/home/antigravity/tessie1993/fm1-modular-studio` is indexed with **Graphify** at:
- Project graph: `/home/antigravity/tessie1993/fm1-modular-studio/graphify-out/graph.json`
- Architecture report: `/home/antigravity/tessie1993/fm1-modular-studio/graphify-out/GRAPH_REPORT.md`
- Interactive HTML graph: `/home/antigravity/tessie1993/fm1-modular-studio/graphify-out/graph.html`
- Global merged graph: `/home/antigravity/.graphify/global-graph.json`

## Mandatory Rule: Query Graphify First
Whenever `graphify-out/graph.json` exists, query Graphify first before using `rg`, `grep`, `find`, or multi-file reads:
1. **Via `graphify` MCP tools**: `query_graph`, `affected`, `get_node`, `get_section`, `get_neighbors`, `get_community`, `god_nodes`, `graph_stats`, `shortest_path`, `import_cycles`.
2. **Via `graphify` CLI**: `graphify outline <FILE>`, `graphify def <SYMBOL>`, `graphify callers <SYMBOL>`, `graphify explain "<CONCEPT>"`, `graphify query "<QUESTION>" --budget 1500`.

## Refreshing the Graph
Git hooks (`post-commit`, `post-checkout`, `post-merge`, `post-rewrite`) are installed. To refresh manually:
```bash
graphify extract . --code-only --cargo --global --as fm1-modular-studio
graphify cluster-only .
```
