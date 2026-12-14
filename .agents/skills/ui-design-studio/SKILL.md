---
name: ui-design-studio
description: UI design skill for M-VAVE FM-1 240x240 RGB565 embedded TFT screens and modular synthesizer web editors (VCV Rack panel ergonomics, Canvas/SVG visualizers, Playwright MCP visual auditing, and shadcn UI component patterns).
---
# UI Design Studio Skill (Embedded 240×240 TFT + Web Modular Editor)

Use this skill whenever designing, auditing, or upgrading:
1. **M-VAVE FM-1 240×240 RGB565 Hardware UIs** (`firmware/rack_src/fm1_modular_rack.c`, `vendor/fm1/MvaveFM1-Designer`, `vendor/fm1/ui-refs/vizardfm`)
2. **FM-1 Modular Studio Web Editor UI** (`studio/static/index.html`)

## 1. M-VAVE FM-1 240×240 Hardware UI Guidelines
- **Canvas Budget**: 240×240 px RGB565 over SPI1 DMA. Always draw offscreen bands via `cv_begin(240, h, bg)` → `cv_rect()` → `cv_blit(0, y)` to prevent flicker and keep audio ISR unblocked (`LCD_IDLE` polls MIDI during DMA).
- **4-Zone Layout (Inspired by VCV Rack + Hardware Grooveboxes)**:
  1. **Top Status Strip (`y = 0..26`)**: Page accent bar (`240×26`), active page title left, live status pills right (`MIDI IN/OUT`, `WIFI`, `LINK`, `MOVE`, `BPM`).
  2. **Primary Visual Viewport (`y = 28..148`)**: Context-aware high-contrast visualizer per page:
     - `RACK / OSC`: Live cyan oscilloscope + active module chips
     - `PATH SEQ (4×4 Matrix)`: 4×4 illuminated step grid with highlighted active traversal path & gate cells
     - `EUCLID / GEN`: Circular/bar Euclidean rhythm lanes & harmonic seed indicators
     - `WIFI / MIDI / MOVE`: Connection state, MIDI IN/OUT activity LEDs, Move controller mode, Link tempo lock
  3. **K1–K4 Meter Strip (`y = 152..210`)**: 4 equal 54px-wide high-contrast vertical meters with distinct accent colors (`Cyan`, `Amber`, `Emerald`, `Magenta`) directly aligned above the 4 physical encoders.
  4. **Parameter Labels (`y = 214..238`)**: Crisp uppercase 6–7 char labels (`FONT_S`), centered beneath each bar meter.
- **Visual Verification**: Always capture a real 240×240 frame with `fm1-emu --snap 500` and inspect the converted PNG directly.

## 2. Web Modular Editor UI & MCP Tools
- **VCV Rack Ergonomics**: Color-code Audio jacks (Amber `#f59e0b`), Pitch/CV jacks (Cyan `#38bdf8`), Gate/Trigger jacks (Emerald `#10b981`), and Modulation pills (Violet `#a855f7`).
- **Live Visual Auditing with UI MCP Servers**:
  - Use **`playwright-ui` (`@playwright/mcp`)** to open the running editor, click tabs, drag modulation pills, capture screenshots, and verify zero console errors or clipped layouts.
  - Use **`shadcn-ui` (`npx shadcn@latest mcp`)** when scaffolding accessible controls, dialogs, drawers, or theme tokens.
