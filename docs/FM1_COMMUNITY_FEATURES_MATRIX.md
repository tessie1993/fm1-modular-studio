# M-VAVE FM-1 Community Firmware Features Matrix

Automatically scraped from `vendor/fm1/workbenches/atlas-fm-1/data/firmwares.json` and `vendor/fm1/awesome-fm-1`.
Use this matrix to compare synthesis engines, sequencers, FX chains, MIDI/wireless features, and UI paradigms when designing custom modules for **FM-1 Modular Studio**.

**Total cataloged firmwares:** 67

## Top Architectural Patterns Worth Adopting in FM-1 Modular

- **Modular Flash Slots (`fm1-dock`)**: Host firmware + hot-swappable synth and effect add-on modules deployed over USB-MIDI SysEx, leaving 472–744 KiB of flash for modular units.
- **Minimal Bare-Metal Platform (`dinghy` / `felucca-bsp` / `fm1-base`)**: ~64 KiB base image with USB Audio (44.1/48 kHz), USB+TRS MIDI, MIDI clock PI sync, FM-1 Mirror live screen streaming, USB rescue (`OCT-` on boot), dual flash chip support (`P25Q80` + `UC25HQ80`), and SMK-37 board abstraction.
- **Official SDK & Track Roles (`fm1_open` V14)**: 8 tracks, DX7 128-voice library, step recording, per-track microtuning API, and 128-frame Q23 audio callback.
- **Multi-Engine DSP & Sequencer Innovations**:
  - *Felucca / SLOOP / Caravel / Mini-Tone*: 12–14 engines (VA, 4-op/6-op FM, Phase Distortion, Wavetable, Mutable Braids/Plaits, Karplus-Strong, Grain, Organ, Chiptune), polymetric 1–64 step sequencers, parameter locks, punch-in FX.
  - *Guru-600*: Dual-oscillator Poly-Mod, 24dB filter, Morph/Mutate macros, Wi-Fi MIDI, BLE MIDI, Ableton Link, screen reader, animated per-page 240×240 visualizers.
  - *FM-106 / X0X / Bubba Machine / LOOM-8 / FiMba-1*: Real-time oscilloscope on 240×240 TFT, physical modeling, chord grids, scene chaining, crash-safe CRC wear-leveled flash storage.

## Scraped Firmware Catalog

| Firmware | Base / Family | Synthesis Engines & Key Features | MIDI / Audio / Connectivity | License / Source |
| :--- | :--- | :--- | :--- | :--- |
| **Stock V15 (M-VAVE)** | Stock | 6-op FM, 32 algorithms (Dexed/msfa-derived core) | IN: USB, BLE, TRS. OUT: notes only (USB/BLE). Clock in since V13, no clock out.  | [Proprietary](https://www.m-vave.com/download) |
| **FM1 Open Firmware (fm1_open)** | Stock | Vendor audio HAL + demo synth | USB MIDI | [GPL-3.0 (app) + vendor blobs](https://github.com/m-vave/fm1_open) |
| **Felucca** | Felucca | 13: ANALOG (2 osc VA), DIGITAL (4-op FM), PHASE (Casio PD), LOFI (chiptune), SAMPLE, VOICE (formant), TRIO (3 osc), WHEEL (tonewheel organ), | IN: USB + TRS, per-track channel, MIDI LEARN. OUT: USB. Clock in 24 PPQN + Start | [GPL-3.0](https://github.com/hugelton/Felucca) |
| **Felucca [Salt]** | Felucca | Felucca's 9-13 engines | IN: USB + TRS with sustain, bend, modwheel, panic. Clock INT/USB/TRS + Start/Sto | [GPL-3.0](https://github.com/ChanceTheMaker/Felucca) |
| **Melodee** | Felucca | PROPHET (2 osc, SSI/Curtis filters, poly-mod), CZ-1 phase distortion, SID, FM6, DRUM | IN: USB + TRS, ch 1-4 tracks, ch 10 drums. Clock INT/USB/TRS + Start/Stop/Contin | [GPL-3.0](https://github.com/keremimo/melodee) |
| **ChoralRoot FM-1** | Felucca | Felucca engines | USB in | [GPL-3.0](https://github.com/Quixotic7/ChoralRootFM1) |
| **X0X** | Felucca | 909 + 808 drum models, 2x 303 (schwung), breakbeat player | USB in (Felucca stack) | [GPL-3.0](https://github.com/charlesvestal/fm1-x0x) |
| **GHOULBOX 2.0** | Felucca | Felucca engines + GURDY hurdy-gurdy, HALL reverb, TAPE/CRKL | USB in | [GPL-3.0](https://github.com/jasonpersinger/ghoulbox-fm1-dungeon-synth) |
| **Jangada** | Felucca | 10 incl. 6-op FM, superwave analog | USB in | [GPL-3.0](https://github.com/zednaked/jangada) |
| **REDACTED** | Felucca | PULSE, VOLTAGE, STATIC, GHOST layers | USB in | [GPL-3.0](https://fm1-redacted-installer.xrhetor.chatgpt.site/) |
| **Hortator** | Felucca | 808/909 models, Plaits drum models, user samples, resonators | IN: USB, TRS, BLE. Clock in all three + Start/Stop. Drum channel in GLO | [GPL-3.0](https://github.com/DeadActive/hortator) |
| **April OS** | Felucca | Sample playback + Felucca | USB in | [MIT](https://github.com/beashoko/april-os) |
| **WaveLoop FM-1** | Felucca | Felucca engines | IN: USB + TRS, MiniLab 3 fader/encoder map. Clock INT/USB/TRS. OUT: USB | [GPL-3.0](https://github.com/ELI7VH/Felucca) |
| **Rainbow mode** | Felucca | Felucca + SFX | USB in | [GPL-3.0](https://github.com/joshbartlettband-web/felucca-rainbow) |
| **fm1-chord** | Felucca | Felucca | MIDI in and out | [GPL-3.0](https://github.com/math0ne/fm1-chord) |
| **DUELL** | Felucca | 12 engines, two independent parts, morph | Per-part channel, program change, bank select, clock sync, CC for morph. Sidecha | [GPL-3.0](https://github.com/oscillr/DUELL) |
| **MAKU (幕間機)** | Felucca | DRUM, PHYS, GRAIN | IN: USB + TRS, clock follow, CC20 kick density | [GPL-3.0](https://github.com/okumurari2/maku) |
| **Polly** | Felucca | Sonivox EAS General MIDI | USB in; GM via MIDI IN | [GPL-3.0](https://github.com/charlesvestal/fm1-polly) |
| **TRIBE** | Felucca | 25: KICK W/P, 909, 808, 303, zicBox scatter FX | USB in | [GPL-3.0](https://github.com/apiel/fm1-tribe) |
| **Golana** | Felucca | 4-voice VA, 2 osc, dual LFO, patch matrix, 24/12 dB LPF, BPF, HPF, MS-20 LPF | USB in | [GPL-3.0](https://github.com/Gadlele/Golana) |
| **FANTASMA / Pelucco** | Felucca | Felucca + BELL, AMBI reverb | USB in. Rescue boot | [GPL-3.0](https://github.com/Gadlele/Pelucco) |
| **Skiff** | Felucca | 14: VA, FM, wavetable, physical, drums, noise | USB in | [GPL-3.0](https://github.com/illuminus5/skiff) |
| **Felucca 8 Patterns** | Felucca | Felucca minus SAMPLE | USB in | [GPL-3.0](https://github.com/echoe/Felucca_8_patterns) |
| **SLOOP** | SLOOP | 12: analog, FM, 6-op FM w/ DX7 import, physical, noise, drums | IN: USB + TRS. Clock USB/TRS + Start/Continue/Stop, clock-only mode. OUT: sequen | [GPL-3.0](https://github.com/isod89/sloop-fm1) |
| **sloopDX** | SLOOP | Dexed msfa 6-op FM (32 alg) + resonant LPF, FM drums | SLOOP MIDI stack (USB + TRS) | [GPL-3.0](https://github.com/zvenson/dxsloop) |
| **FM1 Move** | SLOOP | SLOOP 2.5 engines | USB | [GPL-3.0](https://github.com/Nicodesy06/FM1-MOVE) |
| **FM1 Quest** | SLOOP | SLOOP | USB | [GPL-3.0](https://github.com/hericdk/fm1-quest) |
| **JIANT FM** | SLOOP | 8: ANALOG, FM6, PHASE, LOFI bytebeat, VOICE, WHEEL, NOISE, DRUM-X | USB | [GPL-3.0](https://github.com/juanjiant-bit/JIANT) |
| **ORBIT** | SLOOP | SLOOP engines | USB | [GPL-3.0](https://github.com/dspaudio/orbit) |
| **NoteSorcery** | SLOOP | SLOOP | USB, Android app | [GPL-3.0](https://github.com/catacombius/NoteSorcery) |
| **SLOOP ALG** | SLOOP | Karplus-Strong, plucked, additive, DX7, VA | USB | [GPL-3.0](https://github.com/shaw-core/Sloop_ALG02) |
| **FM80S** | SLOOP | SLOOP/Felucca | USB | [GPL-3.0](https://github.com/y6zkcqnf5r-hue/fm1-fm80s) |
| **SLOOP DX7 Banks** | SLOOP | SLOOP FM6 | USB | [GPL-3.0](https://github.com/majnikool/sloop-fm1) |
| **SLOOP Floyd FM** | SLOOP | 4-op FM w/ custom matrices | USB | [GPL-3.0](https://github.com/renebohne/sloop-fm1) |
| **SLICE64-FM** | SLOOP | 64-slice sampler + FM | USB | [GPL-3.0](https://jeymadcat-ops.github.io/SLICE64-FM-web/) |
| **winampFM** | SLOOP | SLOOP 2.6 engines | USB | [GPL-3.0](https://github.com/hericdk/winampFM) |
| **FoMni-1** | FoMni | Harp strum + chord engine | USB | [GPL-3.0](https://github.com/charlesvestal/fm1-fomni) |
| **FuMi-1** | FoMni | FoMni | USB | [GPL-3.0](https://github.com/cartesive/fumi-1) |
| **Baud Girl FM-1+VA** | Independent | Stock 6-op FM, VA with ZDF filters, 8-bit engine with drums/game sounds | IN: USB, BLE, TRS. Clock in AND Clock Out setting. SysEx pattern writes. Full MI | [Closed](https://baudgirl.com/work/FM-1+VA) |
| **Groove OS** | Independent | 6-op FM (12 voices) + VA w/ ladder filter (8 voices) | Per-track MIDI out channel, clock in + out | [Proprietary](https://www.groove-os.com/) |
| **Bubba Machine** | Independent | TR drums (procedural), 8-slice sampler, wavetable bass, synth/mono/kit/MIDI tracks | Internal clock only (so far); MIDI track type planned | [GPL-3.0-or-later](https://github.com/Erbubar23/bubba-machine) |
| **zp12** | Independent | 12-bit 26 kHz sample playback, rate-skip pitch, 8 channels w/ resonant filters | USB | [GPL-3.0](https://github.com/zvenson/zp12) |
| **FiMba-1** | Independent | Physical model 44.1 kHz: tines, resonators, buzzers; granular cloud FX | USB | [GPL-3.0](https://github.com/jadamsowers/fm1-fimba) |
| **Lunar Modulator** | Independent | 5 Mutable-derived engines, 160+ models | USB (browser only so far) | [MIT](https://github.com/ip2k/lunar-modulator) |
| **AMB-1** | Independent | Loop model + bass + Euclidean perc | USB | [GPL-3.0](https://github.com/charlesvestal/fm1-amb) |
| **CTL-1** | Independent | GM sounds for monitoring | OUT: keys as notes, knobs as CC in 4 banks, multi-channel, USB + TRS passthrough | [GPL-3.0](https://github.com/charlesvestal/fm1-ctl) |
| **PurpleMonkey FM-1** | Independent | Pentatonic synth + beats | USB | [GPL-3.0](https://github.com/Quixotic7/PurpleMonkeyFM1) |
| **FM-1 B-Boy Edition** | Independent | 3 sample tracks + FM bass/lead | USB | [None specified](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler) |
| **fm1-polyseq** | Independent | None (HAL) | USB | [None (source public)](https://github.com/NOVALENTI/fm1-polyseq) |
| **FM-106** | Independent | KR-106 port: 6-voice DCO, chorus | USB in, USB-C audio out | [GPL-3.0](https://github.com/patttf/fm-106) |
| **ETCH** | Independent | Drawn single-cycle waves A/B morph + C modulator, 8 voices | USB | [GPL-3.0](https://github.com/SikkenWorks/ETCH) |
| **AMBII** | Independent | Melodee core | USB | [GPL-3.0](https://github.com/JalopyMusic/fm1-milkboyg-ambii) |
| **MC-1** | Independent | LA synthesis (PCM attack + synth sustain), TR drums, 303 acid | USB | [GPL-3.0](https://github.com/dspaudio/mc-1) |
| **OberVave** | Independent | 8-voice VA, 2 osc, sync, X-mod, SEM/Curtis morphing filter, drift, unison | USB | [GPL-3.0](https://github.com/zvenson/obervave) |
| **fm1-rocket-os** | Modular / Builder | X0X/Felucca | USB | [GPL-3.0](https://github.com/cmlarsen/fm1-rocket-os) |
| **Optimist** | Modular / Builder | Pick from 13 engines at compile time | USB | [GPL-3.0](https://github.com/w0ts/optimist) |
| **Dinghy** | Modular / Builder | 4-voice sine demo | USB MIDI driver included | [GPL-3.0](https://github.com/zvenson/dinghy) |
| **Modular-1** | Modular / Builder | Patchable modules, mod matrix | USB | [GPL-3.0](https://wiggismodular.github.io/Modular-1/) |
| **Hexagon Console** | Modular / Builder | — | USB-MIDI | [unknown](https://www.reddit.com/r/MVaveFM1/comments/1x5qq7z/coming_soon_hexagon_console/) |
| **FM-1 Doom** | Games / Non-audio | — | doomgeneric port, HUD, automap. | [GPL-2.0+/GPL-3.0](https://github.com/zvenson/fm1doom) |
| **FM-1 NES** | Games / Non-audio | — | 27 keys as controller, APP_UPDATES.md developer guide, no audio. | [Apache-2.0](https://github.com/Keitark/fm1-nes) |
| **Mocky** | Games / Non-audio | — | SysEx bitmaps | [GPL-3.0](https://github.com/charlesvestal/fm1-mocky) |
| **fm1-mdx** | Games / Non-audio | YM2151 FM emulation | YM2151 software emulation. | [GPL-3.0](https://github.com/Keitark/fm1-mdx) |
| **GameDude** | Games / Non-audio | — | Web ROM compiler, simulator, palettes. | [GPL-3.0](https://github.com/ChanceTheMaker/gamedude-fm1-smk) |
| **Fart Machine One** | Games / Non-audio | Sample playback | USB | [GPL-3.0](https://github.com/adamcharleswilsonmusic-code/Fart-Machine-One) |
| **FM-1 Firmware Patcher** | Stock patch | Stock 6-op FM | Stock, aftertouch disabled | [Unlicense](https://github.com/czietz/fm1-firmware-patcher) |
| **FM-1 Macropad Patch** | Stock patch | None | OUT: every key/button/knob as USB-MIDI notes | [MIT](https://github.com/smememe/fm1-macropad-patch) |
