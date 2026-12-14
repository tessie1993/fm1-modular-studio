/* SPDX-License-Identifier: GPL-3.0-only
 *
 * FM-1 Modular Rack Firmware (VCV Rack-inspired modular synthesizer for M-VAVE FM-1)
 *
 * Compiles natively on Linux with the JieLi pi32v2 toolchain into a flashable &
 * fm1-emu-bootable `FM1_MODULAR_RACK.fwsc` package.
 *
 * Individual modules, routing topology, default parameter values, and FM-1 hardware
 * K1-K4 page mappings are generated straight from the FM-1 Modular Studio Web Editor
 * into `generated_fm1_modular.h`.
 */

#include <stdint.h>
static void app_idle(void);
static void clock_rt(uint32_t st);
#define LCD_IDLE app_idle
#define MIDI_RT_HOOK(st) clock_rt(st)
#define LCD_MIRROR 1
#include "platform.c"
#include "generated_fm1_modular.h"

#define APP_NAME "FM-1 MODULAR"
#ifndef APP_VER
#define APP_VER "0.1"
#endif

/* ---- Audio DSP: 4-Voice Polyphonic Modular Engine (44.1 kHz, Q15 fixed-point) ---- */
#define NV 4u
#define DLY_LEN 4096u
#define DLY_MASK (DLY_LEN - 1u)

typedef struct {
    volatile uint32_t inc;
    volatile int32_t  gate;
    uint32_t ph;
    uint32_t ph2;
    int32_t  amp;
    int32_t  f_lp;
    int32_t  f_bp;
    uint8_t  note;
    uint32_t age;
} mod_voice_t;

static mod_voice_t voice[NV];
static int16_t dly_l[DLY_LEN];
static int16_t dly_r[DLY_LEN];
static uint32_t dly_pos;
static uint32_t lfo_ph;
static int16_t scope_buf[64];
static uint32_t scope_wr;
static int32_t wheel_q12;

/* Live runtime modular parameters (0..1000 normalized, editable via K1-K4 encoders) */
typedef struct {
    const char *page_name;
    const char *k_label[4];
    int32_t     k_val[4];    /* 0..1000 */
} mod_page_t;

#define NUM_PAGES 4u
static mod_page_t pages[NUM_PAGES] = {
    { "OSC / WT",  { "WAVE",   "WT POS", "WARP",   "DETUNE" }, { 660, 350, 220, 180 } },
    { "FILTER",    { "CUTOFF", "RESO",   "DRIVE",  "MODE"   }, { 580, 380, 280,   0 } },
    { "ENV / MOD", { "ATTACK", "RELEASE","LFO RT", "LFO DP" }, {  80, 320, 240, 280 } },
    { "FX / OUT",  { "DLY TM", "FDBK",   "FX MIX", "CRUSH"  }, { 450, 420, 280,   0 } },
};
static uint32_t cur_page;

static inline int32_t clamp15(int32_t x) {
    return x > 32767 ? 32767 : x < -32767 ? -32767 : x;
}

/* Fast Q15 parabolic sine over 32-bit phase */
static int32_t fast_sine(uint32_t ph) {
    int32_t x = (int32_t)ph >> 16;
    int32_t ax = x < 0 ? -x : x;
    int32_t y = (x * (32768 - ax)) >> 13;
    int32_t ay = y < 0 ? -y : y;
    y += ((((y * ay) >> 15) - y) * 7373) >> 15;
    return clamp15(y);
}

/* Morphing oscillator (Sine -> Tri -> Saw -> Pulse) + harmonic phase-warp */
static int32_t eval_osc(uint32_t ph, int32_t morph, int32_t wt_pos, int32_t warp) {
    int32_t s_sin = fast_sine(ph);
    int32_t saw   = (int32_t)(ph >> 16);
    int32_t tri   = (saw < 0 ? -saw : saw) * 2 - 32767;
    int32_t sqr   = (ph & 0x80000000u) ? 28000 : -28000;

    int32_t base;
    if (morph < 333) {
        int32_t t = (morph * 256) / 333;
        base = s_sin + (((tri - s_sin) * t) >> 8);
    } else if (morph < 666) {
        int32_t t = ((morph - 333) * 256) / 333;
        base = tri + (((saw - tri) * t) >> 8);
    } else {
        int32_t t = ((morph - 666) * 256) / 334;
        base = saw + (((sqr - saw) * t) >> 8);
    }

    uint32_t wph = ph + (uint32_t)((fast_sine(ph * 2u) * (warp >> 2)) << 7);
    int32_t wt = (fast_sine(wph) + (fast_sine(wph * 3u) >> 1)) >> 1;
    int32_t mix = (wt_pos * 256) / 1000;
    return clamp15(base + (((wt - base) * mix) >> 8));
}

static int32_t soft_sat(int32_t x) {
    x = clamp15(x);
    int32_t x2 = (x * x) >> 15;
    int32_t x3 = (x2 * x) >> 15;
    return clamp15(x - (x3 / 3));
}

static void play(uint32_t note, uint32_t vel);
static void stop(uint32_t note);
static void all_off(void);

#define CLOCK_TICK(tick, ofs) ((void)(tick), (void)(ofs))
#include "kit_clock.h"

#define MIDI_NOTE(on, note, vel) ((on) ? play(note, vel) : stop(note))
#define MIDI_PANIC() all_off()
#include "kit_midi.h"

static void app_audio(int32_t *out, uint32_t n) {
    uint32_t v, i, scale;
    int32_t pitch, vol;
    clock_audio(n);

    int32_t p_wave   = pages[0].k_val[0];
    int32_t p_wtpos  = pages[0].k_val[1];
    int32_t p_warp   = pages[0].k_val[2];
    int32_t p_detune = pages[0].k_val[3];

    int32_t p_cut    = pages[1].k_val[0];
    int32_t p_res    = pages[1].k_val[1];
    int32_t p_drv    = pages[1].k_val[2];
    int32_t p_fmode  = pages[1].k_val[3];

    int32_t p_atk    = 12 + ((1000 - pages[2].k_val[0]) >> 3);
    int32_t p_rel    = 4 + ((1000 - pages[2].k_val[1]) >> 5);
    int32_t p_lfort  = pages[2].k_val[2];
    int32_t p_lfodp  = pages[2].k_val[3];

    int32_t p_dly_t  = 256 + ((pages[3].k_val[0] * 3500) / 1000);
    int32_t p_dly_fb = (pages[3].k_val[1] * 210) / 1000;
    int32_t p_dly_mx = (pages[3].k_val[2] * 240) / 1000;
    int32_t p_crush  = pages[3].k_val[3] / 125;

    lfo_ph += 12000000u + (uint32_t)p_lfort * 350000u;
    int32_t lfo_val = fast_sine(lfo_ph);

    pitch = bend_q12() + wheel_q12 + (((lfo_val * p_lfodp) >> 15) >> 3);
    scale = pitch_q16(pitch);
    vol = midi_vol_q15();

    int32_t cut_mod = p_cut + (((lfo_val * p_lfodp) >> 15) >> 2);
    if (cut_mod < 20) cut_mod = 20;
    if (cut_mod > 980) cut_mod = 980;
    int32_t f_q14 = 250 + ((cut_mod * cut_mod) >> 6);
    if (f_q14 > 14000) f_q14 = 14000;
    int32_t q_q14 = 16384 - ((p_res * 14500) / 1000);
    if (q_q14 < 1400) q_q14 = 1400;

    for (i = 0; i < n; i++) {
        int32_t mix_l = 0, mix_r = 0;
        for (v = 0; v < NV; v++) {
            int32_t amp = voice[v].amp, g = voice[v].gate;
            if (!amp && !g) continue;

            if (amp < g) { amp += p_atk; if (amp > g) amp = g; }
            else if (amp > g) { amp -= p_rel; if (amp < g) amp = g; }
            voice[v].amp = amp;

            uint32_t step = (uint32_t)(((uint64_t)voice[v].inc * scale) >> 16);
            uint32_t step2 = step + ((step >> 10) * (uint32_t)(1 + (p_detune >> 4)));
            voice[v].ph += step;
            voice[v].ph2 += step2;

            int32_t o1 = eval_osc(voice[v].ph, p_wave, p_wtpos, p_warp);
            int32_t o2 = eval_osc(voice[v].ph2, p_wave, p_wtpos, p_warp);
            int32_t raw = (o1 + o2) >> 1;

            int32_t hp = raw - voice[v].f_lp - ((voice[v].f_bp * q_q14) >> 14);
            int32_t bp = clamp15(voice[v].f_bp + ((f_q14 * hp) >> 14));
            int32_t lp = clamp15(voice[v].f_lp + ((f_q14 * bp) >> 14));
            voice[v].f_bp = bp;
            voice[v].f_lp = lp;

            int32_t filt = (p_fmode > 666) ? hp : (p_fmode > 333) ? bp : lp;
            int32_t driven = soft_sat(filt + ((filt * p_drv) >> 9));
            if (p_crush > 0) {
                int32_t sh = p_crush > 8 ? 8 : p_crush;
                driven = (driven >> sh) << sh;
            }

            int32_t vs = (driven * amp) >> 15;
            mix_l += vs;
            mix_r += vs;
        }

        uint32_t r_idx = (dly_pos - (uint32_t)p_dly_t) & DLY_MASK;
        int32_t dl = dly_l[r_idx];
        int32_t dr = dly_r[r_idx];
        dly_l[dly_pos] = (int16_t)clamp15(mix_l + ((dr * p_dly_fb) >> 8));
        dly_r[dly_pos] = (int16_t)clamp15(mix_r + ((dl * p_dly_fb) >> 8));
        dly_pos = (dly_pos + 1u) & DLY_MASK;

        int32_t out_l = clamp15(((mix_l + (((dl - mix_l) * p_dly_mx) >> 8)) * vol) >> 15);
        int32_t out_r = clamp15(((mix_r + (((dr - mix_r) * p_dly_mx) >> 8)) * vol) >> 15);

        out[2u * i]     += out_l;
        out[2u * i + 1u] += out_r;
        if ((i & 3u) == 0u) {
            scope_buf[scope_wr & 63u] = (int16_t)out_l;
            scope_wr++;
        }
    }
}

/* ---- Notes & Voices ---- */
static const uint32_t INC_C9[12] = {
    815363807u, 863847862u, 915214929u, 969636441u, 1027294024u, 1088380105u,
    1153098554u, 1221665363u, 1294309365u, 1371273005u, 1452813141u, 1539201906u};
static uint32_t ages, last_note = 255;

static void play(uint32_t note, uint32_t vel) {
    uint32_t v, pick = 0, best = 0xFFFFFFFFu;
    if (note > 127u || !vel) return;
    for (v = 0; v < NV; v++) {
        uint32_t score = voice[v].note == note && voice[v].gate ? 0u
                       : voice[v].gate ? 0x80000000u + voice[v].age : (uint32_t)voice[v].amp + 1u;
        if (score < best) { best = score; pick = v; }
    }
    voice[pick].note = (uint8_t)note;
    voice[pick].age = ++ages;
    voice[pick].inc = INC_C9[note % 12u] >> (10u - note / 12u);
    voice[pick].gate = (int32_t)(vel * 105u);
    last_note = note;
}
static void stop(uint32_t note) {
    uint32_t v;
    for (v = 0; v < NV; v++)
        if (voice[v].note == note) voice[v].gate = 0;
}
static void all_off(void) {
    uint32_t v;
    for (v = 0; v < NV; v++) voice[v].gate = 0;
}

#include "kit_link.h"
#include "kit_mirror.h"
#define BACKUP_STOP() (all_off(), clock_stop())
#include "kit_backup.h"

static uint32_t idle_ok;
static void app_idle(void) {
    if (idle_ok) midi_poll(1);
}

static void apply_generated_studio_config(void) {
#if defined(FM1_MODULAR_PAGE_COUNT) && (FM1_MODULAR_PAGE_COUNT > 0)
    uint32_t np = FM1_MODULAR_PAGE_COUNT < NUM_PAGES ? FM1_MODULAR_PAGE_COUNT : NUM_PAGES;
    for (uint32_t p = 0; p < np; p++) {
        pages[p].page_name  = FM1_HARDWARE_PAGES[p].name;
        pages[p].k_label[0] = FM1_HARDWARE_PAGES[p].k1_label;
        pages[p].k_label[1] = FM1_HARDWARE_PAGES[p].k2_label;
        pages[p].k_label[2] = FM1_HARDWARE_PAGES[p].k3_label;
        pages[p].k_label[3] = FM1_HARDWARE_PAGES[p].k4_label;
    }
#endif
}

/* ---- 240x240 Modular Rack TFT Screen UI ---- */
#define C_CYAN   RGB(6, 182, 212)
#define C_AMBER  RGB(245, 158, 11)
#define C_DARK   RGB(14, 20, 32)
#define C_BARBG  RGB(28, 38, 56)
#define C_MUTED  RGB(120, 140, 170)
#define KEY0 53u

static void draw_modular_screen(void) {
    mod_page_t *pg = &pages[cur_page];
    idle_ok = 1;
    lcd_fill(0, 0, 240, 240, C_BLACK);

    lcd_fill(0, 0, 240, 30, C_CYAN);
    draw_text_box(8, 7, 224, &FONT_S, pg->page_name, C_BLACK, 0);
    draw_text_box(8, 36, 224, &FONT_S, APP_NAME "  v" APP_VER, C_MUTED, 0);

    cv_begin(240, 72, C_DARK);
    cv_rect(6, 0, 228, 1, C_BARBG);
    cv_rect(6, 71, 228, 1, C_BARBG);
    for (uint32_t x = 0; x < 64u; x++) {
        int32_t s = scope_buf[(scope_wr + x) & 63u];
        int32_t y = 36 - (s >> 10);
        if (y < 3) y = 3;
        if (y > 68) y = 68;
        cv_rect(8 + (int32_t)x * 3, y, 3, 3, C_CYAN);
    }
    cv_blit(0, 62);

    cv_begin(240, 68, C_BLACK);
    for (uint32_t k = 0; k < 4u; k++) {
        int32_t x = 8 + (int32_t)k * 58;
        int32_t h = (pg->k_val[k] * 48) / 1000;
        cv_rect(x, 4, 52, 60, C_BARBG);
        if (h > 0) cv_rect(x + 4, 60 - h, 44, h, k & 1u ? C_AMBER : C_CYAN);
    }
    cv_blit(0, 144);
    for (uint32_t k = 0; k < 4u; k++) {
        draw_text_box(8 + (int32_t)k * 58, 214, 54, &FONT_S, pg->k_label[k], C_WHITE, 1);
    }
    idle_ok = 0;
}

static void app_main(void) {
    uint32_t prev_keys = 0, last_draw = 0;
    uint8_t held[27] = {0};
    int32_t oct = 0;

    apply_generated_studio_config();
    midi_ch = 0;
    draw_modular_screen();

    for (;;) {
        uint32_t rel = 0, b, keys, down, up, k;
        int32_t e;
        if (mirror_poll()) draw_modular_screen();
        if (backup_poll()) { platform_poll(); continue; }
        platform_poll();
        clock_poll();
        midi_poll(1);

        keys = fm1_in.notes;
        down = keys & ~prev_keys;
        up = prev_keys & ~keys;
        prev_keys = keys;
        uint32_t base = (uint32_t)((int32_t)KEY0 + 12 * oct);
        for (k = 0; k < 27u; k++) {
            if (down >> k & 1u) { held[k] = (uint8_t)(base + k); key_note(1, held[k], 105u); }
            if (up >> k & 1u)   { key_note(0, held[k], 0); }
        }

        b = fm1_input_edges(&rel);
        int dirty = 0;
        if (b & (1u << BTN_OCT_DOWN) && oct > -2) { oct--; dirty = 1; }
        if (b & (1u << BTN_OCT_UP)   && oct <  2) { oct++; dirty = 1; }
        if (b & (1u << BTN_HOME)) { cur_page = 0; dirty = 1; }
        if (b & (1u << BTN_EDIT)) { cur_page = (cur_page + 1u) % NUM_PAGES; dirty = 1; }
        if (b & (1u << BTN_ENV))  { cur_page = 2; dirty = 1; }
        if (b & (1u << BTN_FX))   { cur_page = 3; dirty = 1; }

        static const uint8_t K_ENC[4] = { ENC_KNOB1, ENC_KNOB2, ENC_KNOB3, ENC_KNOB4 };
        for (k = 0; k < 4u; k++) {
            if ((e = link_enc_take(K_ENC[k])) != 0) {
                int32_t nv = pages[cur_page].k_val[k] + e * 25;
                if (nv < 0) nv = 0;
                if (nv > 1000) nv = 1000;
                pages[cur_page].k_val[k] = nv;
                dirty = 1;
            }
        }
        if ((e = link_enc_take(ENC_SELECT)) != 0) {
            cur_page = (uint32_t)(((int32_t)cur_page + (e > 0 ? 1 : -1) + (int32_t)NUM_PAGES) % (int32_t)NUM_PAGES);
            dirty = 1;
        }

        for (k = 0; k < 27u; k++)
            fm1_led_key(KEY_LED(k), (keys >> k) & 1u);

        if (dirty || (fm1_ms - last_draw) >= 120u) {
            draw_modular_screen();
            last_draw = fm1_ms;
        }
    }
}
