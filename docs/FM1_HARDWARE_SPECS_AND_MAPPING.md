# M-VAVE FM-1 Hardware Specifications, Chipset & Mapping Reference

Consolidated from `vendor/fm1/FM-1-RE`, `vendor/fm1/fm1_open`, `vendor/fm1/dinghy`, `vendor/fm1/MvaveFM1-Designer`, `vendor/fm1/pi32v2-isa`, and `vendor/fm1/awesome-fm-1`.

---

## 1. SoC & Chipset Architecture

| Subsystem | Specification |
| :--- | :--- |
| **SoC** | **JieLi AC791N (WL82 family)** |
| **CPU Cores** | Dual-core 32-bit proprietary **JieLi `pi32v2`** (`-target pi32v2 -mcpu=r3 -mfprev1`), clocked up to 320–360 MHz |
| **Internal SRAM** | 1 MiB (`0x01C00000` – `0x01CFFFFF`), used for `.ram_text` / `.volatile_ram_code` audio ISR code, DMA buffers, and DSP state |
| **SPI NOR Flash (XIP)** | 1 MiB (`0x000000` – `0x0FFFFF`, XIP mapped at `0x02000000`, entry `0x02000120`) |
| **Flash Part Variants** | Early units: **Puya `P25Q80`** (JEDEC `0x856014`) · Late-2026 units: **`UC25HQ80`** (JEDEC `0xB36014`) |
| **Audio Output / Codec** | Hardware **ALNK0 I2S** stereo DMA (`44.1 kHz` or `48 kHz`, 128-frame Q23 or 256-frame Q15 blocks), 3.5 mm stereo headphone/line out + class-compliant **USB Audio** |
| **Display** | **240×240 RGB565** ST7789-class TFT LCD on **SPI1** (`PC9` CLK, `PC10` MOSI/DO, `PC7` CS, `PC8` D/C, `PA2` Backlight active-low, polled/async DMA) |
| **Wireless** | Integrated **Wi-Fi (2.4 GHz)** + **Bluetooth Classic (A2DP) & BLE MIDI** (peripheral & central) |
| **Connectivity** | USB-C (USB-MIDI + USB Audio + SysEx OTA + mask-ROM USB download), 3.5 mm TRS MIDI IN (UART), 3.5 mm Audio Out, internal LiPo battery + ADC meter |

---

## 2. Flash Memory Layout (`1 MiB`)

### Standard `fm1_open` Layout (`sdk/Package.cs`)
| Region | Flash Offset | Size | Purpose |
| :--- | :--- | :--- | :--- |
| Boot Directory + `uboot.boot` + `isd_config.ini` | `0x000000` | `16 KiB` (`0x4000`) | Encrypted boot header & SPL |
| App Area (`app.bin` + `cfg_tool.bin`) | `0x004000` | Up to `~456 KiB` | XIP firmware code (`entry 0x02000120`) |
| `VM` (System Settings) | Dynamic | `>= 32 KiB` | JieLi VM key-value store |
| `BTIF` | `0x07B000` | `4 KiB` | Bluetooth pairing/MAC storage |
| `USER` Partition | `0x07C000` | `524 KiB` (`536,576 B`) | Projects, DX7 library, 8 sample slots |
| `key_mac` | `0x0FF000` | `4 KiB` | Factory calibration & chip key |

### Bare-Metal Modular Layout (`dinghy` / `FM1_MODULAR_RACK`)
- Base platform image: **~64 KiB** out of **581,564 B** app slot (**>515 KiB free** for modular synth engines, wavetables, filters, FX, and graphics!)
- Persistent CRC-verified storage: `settings` (`4 KiB`), 8 user `blobs` (`4 KiB` each), 8 modular `slots` (`16 KiB` each), plus **USB Rescue Mode** (hold `OCT−` on power-on; auto-enters after 2 boot faults).

---

## 3. Physical Panel, Button, Key, Encoder & LED Mappings

### Keys (27 Physical Keys: `F3` to `G5`)
- Bitmask `keys` bits `0..26`: `key_index = 0` is MIDI note **53 (`F3`)**, `key_index = 26` is MIDI note **79 (`G5`)**.
- Key LED IDs: **`KEY_LED(k) = 14 + k`** (`14..40`).

### Buttons (14 Physical Buttons, LED IDs `0..13`)
| Bit / LED ID | Macro Name | Printed Label | Default Modular Studio Role |
| :---: | :--- | :--- | :--- |
| `0` | `BTN_OCT_DOWN` | `OCT −` | Octave down (hold at power-on = USB Rescue) |
| `1` | `BTN_OCT_UP` | `OCT +` | Octave up |
| `2` | `BTN_FX` | `FX` | Jump to **FX / OUT** modular page |
| `3` | `BTN_SEL` | `SEL` | Cycle active module / rack focus |
| `4` | `BTN_ENV` | `ENV` | Jump to **ENV / MOD** modular page |
| `5` | `BTN_LFO` | `LFO` | Toggle / edit LFO & modulation matrix |
| `6` | `BTN_EDIT` | `EDIT` | Next hardware parameter page |
| `7` | `BTN_GLO` | `GLO` | Global MIDI / Clock / Audio settings |
| `8` | `BTN_HOME` | `HOME` | Return to main Modular Rack overview |
| `9` | `BTN_SAVE` | `SAVE` | Save active bank pack to flash slot |
| `10` | `BTN_ARP` | `ARP` | Arpeggiator / trigger mode |
| `11` | `BTN_SEQ` | `SEQ` | Step sequencer / clock transport |
| `12` | `BTN_PLAY` | `PLAY` | Play / audition sequence / hold chord |
| `13` | `BTN_REC` | `REC` | Record / latch / parameter lock |

### Rotary Encoders & Analog Potentiometer
| Index | Macro Name | Hardware Control | Default Modular Studio Role |
| :---: | :--- | :--- | :--- |
| `0` | `ENC_SELECT` | Select encoder | Scroll modular rack pages / modules |
| `1` | `ENC_ALGORITHM` | Algorithm encoder | Switch synth topology / bank pack |
| `2` | `ENC_KNOB1` | **K1** encoder | Active page **K1** mapped parameter |
| `3` | `ENC_KNOB2` | **K2** encoder | Active page **K2** mapped parameter |
| `4` | `ENC_KNOB3` | **K3** encoder | Active page **K3** mapped parameter |
| `5` | `ENC_KNOB4` | **K4** encoder | Active page **K4** mapped parameter |
| `6` | `ENC_PRESETS` | Presets encoder | Browse modular bank slots (`1..128`) |
| ADC | `knob` (`0..1023`) | **MASTER** pot | Master stereo output volume |

---

## 4. MIDI, SysEx & OTA Protocols

- **USB-MIDI & TRS MIDI IN**: Standard Note On/Off (`0x80`/`0x90`), CC (`0xB0`, incl. CC1 Mod Wheel, CC7 Volume, CC64 Sustain, CC120/123 All Sound/Notes Off), Program Change (`0xC0`), Pitch Bend (`0xE0`), Realtime Clock (`0xF8`/`0xFA`/`0xFB`/`0xFC`).
- **Official `fm1_open` Project Transfer SysEx**:
  - Frame: `F0 7D 'F' 'M' 02 <cmd> <tok_lo> <tok_hi> <7bit-packed-payload> <checksum> F7`
  - Checksum: sum of bytes from `7D` through `<checksum>` equals `0 (mod 128)`.
- **FM-1 Modular Studio Live Parameter SysEx**:
  - Frame: `F0 7D 'M' 'R' <cmd> <module_idx> <param_idx> <val_hi_7b> <val_lo_7b> F7`
  - Enables zero-latency live editing from the browser WebMIDI Studio directly to hardware or `fm1-emu`.
- **Firmware Update & Recovery**:
  - Normal install: USB-MIDI SysEx `.fwsc` upload via browser WebMIDI or `vendor/fm1/fm1-custom-fw/fm1_flasher.py` / `vendor/fm1/AL-255/FM-1-RE/tools/fm1_ota.py`.
  - Soft-brick recovery: `vendor/fm1/recovery/m-flasher`, `vendor/fm1/recovery/fm1_rescue.py`, `vendor/fm1/recovery/MvaveFM1Unbricker`, or RP2040 USB-key dongle (`vendor/fm1/recovery/FM-1-transporter`).

---

## 5. AC791N Wi-Fi Receiver, Link Sync & Ableton Move Bridge

- **AC791N `wl30` Wi-Fi MAC (`vendor/fm1/guru-600/firmware/bsp/chip/fm1_wifi.h`)**:
  - Ralink RT3070-compatible MAC registers mapped at `0x30000 + offset`; TX/RX DMA rings at `0x30F00–0x30F1C`; clock/reset control at `0x14040–0x1405C`.
  - TX DMA buffers MUST reside in RAM below `0x01C20000`.
  - Radio startup initializes RF calibration via `fm1_ble_rf_init` and loads WLC baseband tables (`fm1_wifi_wlc.h`).
  - Reference wireless & Link implementations cloned in `vendor/fm1/guru-600/firmware/firmware/radio/`, `vendor/fm1/wireless-move/FM-1-Again`, and `vendor/fm1/wireless-move/fm1-radio`.
- **Full MIDI IN & OUT + Soft Thru (`kit_midi.h`)**:
  - Receives Note On/Off, CC, Pitch Bend, and Realtime Clock over USB-MIDI & TRS MIDI IN; transmits generated `PATHFINDER-16` / `EUCLID + SEED` sequences and 27-key play events over USB-MIDI OUT, with optional Soft Thru forwarding.
- **Ableton Move Controller Bridge (`kit_link.h`, `vendor/fm1/wireless-move/remoteFM14Move`)**:
  - 3 live modes selectable on Page 7 (`IO / WIFI / MV` → `K4 MOVE`): `STANDALONE` (`0`), `MOVE:DUAL` (`1`, simultaneous synth + Move control), `MOVE:CTRL` (`2`, pure Move USB-MIDI controller).
  - Maps FM-1 encoders (`ENC_SELECT`, `K1`–`K4`, `ALGORITHM`, `PRESETS`) to Move CCs `20–26` and FM-1 front buttons to Move transport/pad CCs `40–65`.

---

## 6. Related Hardware Compatibility (`M-VAVE SMK-37`)
- Uses the same **JieLi AC791N** SoC with 37 velocity-sensitive keys, 16 WS2812 RGB pads (SPI1 group B on `PC10`), pitch/mod wheels, 8 encoders, and fader banks.
- Never flash an FM-1 `.fwsc` onto an SMK-37 or vice versa; build with `--board smk37` when targeting SMK-37.
