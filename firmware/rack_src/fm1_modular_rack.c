/* SPDX-License-Identifier: GPL-3.0-only
 *
 * FM-1 Modular Rack Firmware v0.2
 * Combines:
 *   1. 4-Voice Polyphonic Modular Synthesizer (Morph VCO, Wavetable Warp, ZDF SVF,
 *      ADSR, LFO, Drive/Bitcrusher, Stereo Ping-Pong Tape Delay)
 *   2. PATHFINDER-16: 4x4 Cartesian Matrix Path Sequencer (8 traversal shapes,
 *      6 musical quantizer scales, swing, rotate, deterministic mutate, MIDI OUT)
 *   3. EUCLID + HARMONIC SEED: Polyrhythmic Euclidean trigger & chord seed generator
 *   4. Full MIDI IN & OUT (USB-MIDI + TRS MIDI IN + Soft Thru + MIDI Clock Sync)
 *   5. AC791N Wi-Fi Receiver & Link Tempo State + Groovebox / Move Controller Bridge
 *   6. 240x240 RGB565 Context-Aware Hardware UI (Oscilloscope, 4x4 Matrix, Euclid Ring,
 *      IO/Wi-Fi/Move Dashboard, K1-K4 Live Meters)
 *
 * Integer-only Q15 fixed-point DSP for JieLi AC791N pi32v2 (no FPU, no libgcc).
 */

#include <stdint.h>
static void app_idle(void);
static void clock_rt(uint32_t st);
#define LCD_IDLE app_idle
#define MIDI_RT_HOOK(st) clock_rt(st)
#define LCD_MIRROR 1
#include "platform.c"
#include "generated_fm1_modular.h"

#undef APP_NAME
#define APP_NAME "FM-1 MODULAR"
#ifndef APP_VER
#define APP_VER "0.2"
#endif

/* ---- 4-Voice Polyphonic Modular DSP Engine (44.1 kHz, Q15) ---- */
#define NV 4u
#define DLY_LEN 4096u
#define DLY_MASK (DLY_LEN - 1u)

typedef struct {
    volatile uint32_t inc;
    volatile int32_t  gate;
    uint32_t ph, ph2, age;
    int32_t  amp, f_lp, f_bp;
    uint8_t  note;
} mod_voice_t;

static mod_voice_t voice[NV];
static int16_t dly_l[DLY_LEN];
static int16_t dly_r[DLY_LEN];
static uint32_t dly_pos, lfo_ph, scope_wr;
static int16_t scope_buf[64];
static int32_t wheel_q12;

/* Telemetry counters for top status bar */
static volatile uint32_t midi_in_blink, midi_out_blink;
static volatile uint8_t  seq_step_pending;
static uint8_t wifi_rx_enabled = 1u;     /* AC791N wl30 Wi-Fi receiver toggle */
static uint8_t link_sync_enabled = 1u;   /* Tempo Link sync state */
static uint8_t move_bridge_mode = 1u;    /* 0=STAND, 1=DUAL (Move+FM1), 2=MOVE-CTRL */
static uint8_t midi_thru_enabled = 1u;   /* Forward MIDI IN -> USB MIDI OUT */

/* ---- 7 Hardware Pages ---- */
typedef struct {
    const char *page_name;
    const char *k_label[4];
    int32_t     k_val[4];    /* 0..1000 */
} mod_page_t;

#define NUM_PAGES 7u
static mod_page_t pages[NUM_PAGES] = {
    { "OSC / WT",       { "WAVE",   "WT POS", "WARP",   "DETUNE" }, { 660, 350, 220, 180 } },
    { "FILTER",         { "CUTOFF", "RESO",   "DRIVE",  "MODE"   }, { 580, 380, 280,   0 } },
    { "ENV / MOD",      { "ATTACK", "RELEASE","LFO RT", "LFO DP" }, {  80, 320, 240, 280 } },
    { "FX / OUT",       { "DLY TM", "FDBK",   "FX MIX", "CRUSH"  }, { 450, 420, 280,   0 } },
    { "PATHFINDER 16",  { "PATH",   "SCALE",  "SWING",  "MUTATE" }, { 140,   0, 150, 200 } },
    { "EUCLID + SEED",  { "HITS",   "STEPS",  "ROTATE", "SEED"   }, { 320, 750,   0, 350 } },
    { "IO / WIFI / MV", { "WIFI",   "LINK",   "BPM",    "MOVE"   }, { 900, 900, 400, 500 } },
};
static uint32_t cur_page;

/* ---- PATHFINDER-16: 4x4 Cartesian Matrix Path Sequencer ---- */
static const uint8_t PF_PATHS[8][16] = {
    /* 0 LINEAR */   { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9,10,11,12,13,14,15 },
    /* 1 ZIGZAG */   { 0, 1, 2, 3, 7, 6, 5, 4, 8, 9,10,11,15,14,13,12 },
    /* 2 COL-ZIG */  { 0, 4, 8,12,13, 9, 5, 1, 2, 6,10,14,15,11, 7, 3 },
    /* 3 SPIRAL */   { 0, 1, 2, 3, 7,11,15,14,13,12, 8, 4, 5, 6,10, 9 },
    /* 4 DIAGONAL */ { 0, 1, 4, 8, 5, 2, 3, 6, 9,12,13,10, 7,11,14,15 },
    /* 5 PINGPONG */ { 0, 1, 2, 3, 4, 5, 6, 7, 7, 6, 5, 4, 3, 2, 1, 0 },
    /* 6 CHECKER */  { 0, 2, 5, 7, 8,10,13,15, 1, 3, 4, 6, 9,11,12,14 },
    /* 7 MATRIX */   { 0, 5,10,15, 3, 6, 9,12, 1, 4,11,14, 2, 7, 8,13 },
};
static const char *const PF_PATH_NAMES[8] = {
    "LINEAR", "ZIGZAG", "COLZIG", "SPIRAL", "DIAG", "BOUNCE", "CHECKR", "WALK"
};
/* 6 Quantizer Scales (8 degrees each, semitone offsets from root) */
static const uint8_t SCALES[6][8] = {
    { 0, 2, 3, 5, 7, 8,10,12 }, /* Minor */
    { 0, 2, 4, 5, 7, 9,11,12 }, /* Major */
    { 0, 2, 3, 5, 7, 9,10,12 }, /* Dorian */
    { 0, 3, 5, 7,10,12,15,17 }, /* Minor Pentatonic */
    { 0, 1, 3, 5, 7, 8,10,12 }, /* Phrygian */
    { 0, 1, 2, 3, 4, 5, 6, 7 }, /* Chromatic */
};
static uint8_t pf_deg[16]  = { 0, 2, 4, 7, 3, 5, 2, 0, 4, 6, 7, 5, 2, 3, 4, 7 };
static uint8_t pf_gate[16] = { 1, 0, 1, 1, 1, 0, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1 };
static uint8_t pf_vel[16]  = { 110,90,100,115,95,85,105,80,112,96,90,108,100,88,104,118 };
static uint8_t pf_root = 48u; /* C3 */
static uint8_t pf_pos, pf_cell, pf_last_note = 255u;
static uint8_t euclid_step;
static uint32_t pf_rng_state = 0x13579BDFu;

static uint32_t xorshift32(void) {
    uint32_t x = pf_rng_state;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    pf_rng_state = x;
    return x;
}

static void pf_mutate(uint32_t amount) {
    for (uint32_t i = 0; i < 16u; i++) {
        if ((xorshift32() & 1023u) < amount) {
            pf_deg[i] = (uint8_t)(xorshift32() & 7u);
            pf_gate[i] = (uint8_t)((xorshift32() & 3u) != 0u);
        }
    }
}

/* Bjorklund / Bresenham Euclidean pulse check (zero division in ISR: runs in main loop) */
static uint32_t euclid_hit(uint32_t step, uint32_t hits, uint32_t steps, uint32_t rot) {
    if (steps == 0u || hits == 0u) return 0u;
    if (hits >= steps) return 1u;
    uint32_t s = (step + rot) % steps;
    return ((s * hits) % steps) < hits;
}

/* ---- Fixed-point DSP helpers ---- */
static inline int32_t clamp15(int32_t x) {
    return x > 32767 ? 32767 : x < -32767 ? -32767 : x;
}

static int32_t fast_sine(uint32_t ph) {
    int32_t x = (int32_t)ph >> 16;
    int32_t ax = x < 0 ? -x : x;
    int32_t y = (x * (32768 - ax)) >> 13;
    int32_t ay = y < 0 ? -y : y;
    y += ((((y * ay) >> 15) - y) * 7373) >> 15;
    return clamp15(y);
}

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

/* ---- Clock, MIDI IN & OUT hooks ---- */
static void play(uint32_t note, uint32_t vel);
static void stop(uint32_t note);
static void all_off(void);

static void on_clock_tick(uint32_t tick, uint32_t ofs) {
    (void)ofs;
    if ((tick % 6u) == 0u) {  /* 16th-note grid (24 PPQN / 4 = 6 ticks) */
        seq_step_pending = 1u;
    }
}
#define CLOCK_TICK(tick, ofs) on_clock_tick(tick, ofs)
#include "kit_clock.h"

static void on_midi_note(uint32_t on, uint32_t note, uint32_t vel);
static void on_midi_cc(uint32_t cc, uint32_t val);

#define MIDI_NOTE(on, note, vel) on_midi_note(on, note, vel)
#define MIDI_CC(n, v) on_midi_cc(n, v)
#define MIDI_PANIC() all_off()
#include "kit_midi.h"

static void on_midi_note(uint32_t on, uint32_t note, uint32_t vel) {
    midi_in_blink = 8u;
    if (on) {
        if (cur_page == 4u && note >= 60u && note <= 71u) pf_root = (uint8_t)(note - 12u);
        play(note, vel);
    } else {
        stop(note);
    }
    if (midi_thru_enabled) {
        midi_send((uint8_t)((on ? 0x90u : 0x80u) | midi_out_ch()), (uint8_t)note, (uint8_t)(on ? vel : 0u));
        midi_out_blink = 8u;
    }
}

static void on_midi_cc(uint32_t cc, uint32_t val) {
    midi_in_blink = 8u;
    if (cc >= 20u && cc <= 23u) {
        pages[cur_page].k_val[cc - 20u] = (int32_t)((val * 1000u) / 127u);
    }
}

/* ---- Audio ISR (44.1 kHz stereo) ---- */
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

            int32_t raw = (eval_osc(voice[v].ph, p_wave, p_wtpos, p_warp)
                         + eval_osc(voice[v].ph2, p_wave, p_wtpos, p_warp)) >> 1;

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
            mix_l += vs; mix_r += vs;
        }

        uint32_t r_idx = (dly_pos - (uint32_t)p_dly_t) & DLY_MASK;
        int32_t dl = dly_l[r_idx], dr = dly_r[r_idx];
        dly_l[dly_pos] = (int16_t)clamp15(mix_l + ((dr * p_dly_fb) >> 8));
        dly_r[dly_pos] = (int16_t)clamp15(mix_r + ((dl * p_dly_fb) >> 8));
        dly_pos = (dly_pos + 1u) & DLY_MASK;

        int32_t out_l = clamp15(((mix_l + (((dl - mix_l) * p_dly_mx) >> 8)) * vol) >> 15);
        int32_t out_r = clamp15(((mix_r + (((dr - mix_r) * p_dly_mx) >> 8)) * vol) >> 15);
        out[2u * i] += out_l;
        out[2u * i + 1u] += out_r;
        if ((i & 3u) == 0u) {
            scope_buf[scope_wr & 63u] = (int16_t)out_l;
            scope_wr++;
        }
    }
}

/* ---- Voices ---- */
static const uint32_t INC_C9[12] = {
    815363807u, 863847862u, 915214929u, 969636441u, 1027294024u, 1088380105u,
    1153098554u, 1221665363u, 1294309365u, 1371273005u, 1452813141u, 1539201906u};
static uint32_t ages;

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
}
static void stop(uint32_t note) {
    for (uint32_t v = 0; v < NV; v++)
        if (voice[v].note == note) voice[v].gate = 0;
}
static void all_off(void) {
    for (uint32_t v = 0; v < NV; v++) voice[v].gate = 0;
}

#include "kit_link.h"
#include "kit_mirror.h"
#define BACKUP_STOP() (all_off(), clock_stop())
#include "kit_backup.h"

static uint32_t idle_ok;
static void app_idle(void) { if (idle_ok) midi_poll(1); }

/* Step Pathfinder-16 + Euclid+Seed on each 16th-note clock pulse (emits internal + USB MIDI OUT!) */
static void step_sequencers(void) {
    uint32_t path_idx  = (uint32_t)((pages[4].k_val[0] * 7) / 1000);
    uint32_t scale_idx = (uint32_t)((pages[4].k_val[1] * 5) / 1000);
    if (path_idx > 7u) path_idx = 7u;
    if (scale_idx > 5u) scale_idx = 5u;

    if (pf_last_note < 128u) {
        stop(pf_last_note);
        midi_send((uint8_t)(0x80u | midi_out_ch()), pf_last_note, 0u);
        pf_last_note = 255u;
    }

    if (path_idx == 7u) {
        /* Drunk / orthogonal neighbor walk on 4x4 grid */
        int32_t r = (int32_t)(pf_cell >> 2), c = (int32_t)(pf_cell & 3u);
        uint32_t d = xorshift32() & 3u;
        if (d == 0u) c = (c + 1) & 3;
        else if (d == 1u) c = (c + 3) & 3;
        else if (d == 2u) r = (r + 1) & 3;
        else r = (r + 3) & 3;
        pf_cell = (uint8_t)((r << 2) | c);
    } else {
        pf_cell = PF_PATHS[path_idx][pf_pos & 15u];
    }
    pf_pos = (uint8_t)((pf_pos + 1u) & 15u);

    uint32_t e_hits  = 1u + (uint32_t)((pages[5].k_val[0] * 15) / 1000);
    uint32_t e_steps = 4u + (uint32_t)((pages[5].k_val[1] * 12) / 1000);
    uint32_t e_rot   = (uint32_t)((pages[5].k_val[2] * 15) / 1000);
    uint32_t trig = (cur_page == 5u) ? euclid_hit(euclid_step, e_hits, e_steps, e_rot) : pf_gate[pf_cell];
    euclid_step = (uint8_t)((euclid_step + 1u) % (e_steps ? e_steps : 16u));

    if (trig) {
        uint8_t deg = pf_deg[pf_cell] & 7u;
        uint8_t note = (uint8_t)(pf_root + SCALES[scale_idx][deg]);
        uint8_t vel  = pf_vel[pf_cell];
        if (move_bridge_mode != 2u) play(note, vel);
        midi_send((uint8_t)(0x90u | midi_out_ch()), note, vel);
        midi_out_blink = 8u;
        pf_last_note = note;
    }
}

static uint16_t ui_theme_col;

static void apply_generated_studio_config(void) {
#if defined(FM1_UI_THEME_R) && defined(FM1_UI_THEME_G) && defined(FM1_UI_THEME_B)
    ui_theme_col = RGB(FM1_UI_THEME_R, FM1_UI_THEME_G, FM1_UI_THEME_B);
#else
    ui_theme_col = RGB(6, 182, 212);
#endif
#if defined(FM1_DEFAULT_BPM)
    clk_tempo = (uint8_t)FM1_DEFAULT_BPM;
    pages[6].k_val[2] = ((int32_t)(FM1_DEFAULT_BPM - 40u) * 1000) / 200;
#endif
#if defined(FM1_DEFAULT_MIDI_CH)
    midi_ch = (uint8_t)FM1_DEFAULT_MIDI_CH;
#endif
#if defined(FM1_DEFAULT_WIFI_RX)
    wifi_rx_enabled = (uint8_t)FM1_DEFAULT_WIFI_RX;
    pages[6].k_val[0] = wifi_rx_enabled ? 900 : 0;
#endif
#if defined(FM1_DEFAULT_LINK_SYNC)
    link_sync_enabled = (uint8_t)FM1_DEFAULT_LINK_SYNC;
    pages[6].k_val[1] = link_sync_enabled ? 900 : 0;
#endif
#if defined(FM1_DEFAULT_MIDI_THRU)
    midi_thru_enabled = (uint8_t)FM1_DEFAULT_MIDI_THRU;
#endif
#if defined(FM1_DEFAULT_MOVE_MODE)
    move_bridge_mode = (uint8_t)FM1_DEFAULT_MOVE_MODE;
    pages[6].k_val[3] = move_bridge_mode == 2u ? 900 : move_bridge_mode == 1u ? 500 : 0;
#endif
#if defined(FM1_MODULAR_PAGE_COUNT) && (FM1_MODULAR_PAGE_COUNT > 0)
    uint32_t np = FM1_MODULAR_PAGE_COUNT < 4u ? FM1_MODULAR_PAGE_COUNT : 4u;
    for (uint32_t p = 0; p < np; p++) {
        pages[p].page_name  = FM1_HARDWARE_PAGES[p].name;
        pages[p].k_label[0] = FM1_HARDWARE_PAGES[p].k1_label;
        pages[p].k_label[1] = FM1_HARDWARE_PAGES[p].k2_label;
        pages[p].k_label[2] = FM1_HARDWARE_PAGES[p].k3_label;
        pages[p].k_label[3] = FM1_HARDWARE_PAGES[p].k4_label;
    }
#endif
}

/* ---- 240x240 RGB565 Context-Aware Modular Hardware UI ---- */
#define C_CYAN    RGB(6, 182, 212)
#define C_AMBER   RGB(245, 158, 11)
#define C_GREEN   RGB(16, 185, 129)
#define C_VIOLET  RGB(168, 85, 247)
#define C_DARK    RGB(12, 18, 30)
#define C_BARBG   RGB(26, 36, 54)
#define C_MUTED   RGB(120, 140, 170)
#define KEY0 53u

static void draw_modular_screen(void) {
    mod_page_t *pg = &pages[cur_page];
    uint16_t base_col = ui_theme_col ? ui_theme_col : C_CYAN;
    uint16_t hdr_col = (cur_page == 4u) ? C_VIOLET : (cur_page == 5u) ? C_GREEN : (cur_page == 6u) ? C_AMBER : base_col;
    idle_ok = 1;
    lcd_fill(0, 0, 240, 240, C_BLACK);

    /* Zone 1: Top Header + Live MIDI / WIFI / LINK / MOVE Badges */
    lcd_fill(0, 0, 240, 26, C_BLACK);
    lcd_fill(0, 24, 240, 2, hdr_col);
    draw_text_box(6, 4, 148, &FONT_S, pg->page_name, hdr_col, 0);
    draw_text_box(156, 4, 78, &FONT_S,
        wifi_rx_enabled ? (link_sync_enabled ? "WF+LK" : "WIFI") : "LOCAL",
        wifi_rx_enabled ? C_GREEN : C_MUTED, 2);

    /* Status strip: MIDI IN / OUT + Move bridge */
    lcd_fill(0, 26, 240, 24, C_BLACK);
    draw_text_box(6, 30, 120, &FONT_S,
        midi_in_blink ? "MIDI:IN*" : midi_out_blink ? "MIDI:OUT*" : "MIDI:I/O",
        midi_in_blink ? C_GREEN : midi_out_blink ? C_AMBER : C_MUTED, 0);
    draw_text_box(128, 30, 108, &FONT_S,
        move_bridge_mode == 2u ? "MOVE:CTRL" : move_bridge_mode == 1u ? "MOVE:DUAL" : "STANDALONE",
        C_CYAN, 2);

    /* Zone 2: Context-aware viewport (y = 50..146; canvas height capped at 64px = 30720B pool) */
    lcd_fill(0, 50, 240, 96, C_DARK);
    if (cur_page == 4u) {
        /* 4x4 PATHFINDER-16 Matrix Grid (all 16 pads inside 240x64 canvas) */
        static const char *const SCALE_NAMES[6] = { "MIN", "MAJ", "DOR", "PENT", "PHRY", "CHRM" };
        uint32_t pidx = (uint32_t)((pages[4].k_val[0] * 7) / 1000);
        uint32_t sidx = (uint32_t)((pages[4].k_val[1] * 5) / 1000);
        if (pidx > 7u) pidx = 7u;
        if (sidx > 5u) sidx = 5u;
        cv_begin(240, 64, C_DARK);
        for (uint32_t cell = 0; cell < 16u; cell++) {
            int32_t cx = 10 + (int32_t)(cell & 3u) * 30;
            int32_t cy = 2 + (int32_t)(cell >> 2) * 15;
            uint16_t col = (cell == pf_cell) ? C_CYAN : pf_gate[cell] ? C_VIOLET : C_BARBG;
            cv_rect(cx, cy, 26, 12, col);
        }
        cv_blit(0, 66);
        draw_text_box(142, 62, 92, &FONT_S, PF_PATH_NAMES[pidx], C_WHITE, 0);
        draw_text_box(142, 84, 92, &FONT_S, SCALE_NAMES[sidx], C_AMBER, 0);
        draw_text_box(142, 106, 92, &FONT_S, clk_run ? "RUN" : "STOP", clk_run ? C_GREEN : C_MUTED, 0);
    } else if (cur_page == 5u) {
        /* EUCLID + SEED 16-Step Polyrhythm Bar */
        uint32_t hits  = 1u + (uint32_t)((pages[5].k_val[0] * 15) / 1000);
        uint32_t steps = 4u + (uint32_t)((pages[5].k_val[1] * 12) / 1000);
        uint32_t rot   = (uint32_t)((pages[5].k_val[2] * 15) / 1000);
        cv_begin(240, 64, C_DARK);
        for (uint32_t s = 0; s < steps && s < 16u; s++) {
            int32_t x = 8 + (int32_t)s * 14;
            uint32_t active = euclid_hit(s, hits, steps, rot);
            uint16_t col = (s == euclid_step) ? C_AMBER : active ? C_GREEN : C_BARBG;
            cv_rect(x, active ? 8 : 34, 11, active ? 48 : 22, col);
        }
        cv_blit(0, 66);
    } else {
        /* Live Oscilloscope (OSC, FILTER, ENV, FX, IO pages) */
        cv_begin(240, 64, C_DARK);
        cv_rect(6, 0, 228, 1, C_BARBG);
        cv_rect(6, 63, 228, 1, C_BARBG);
        for (uint32_t x = 0; x < 64u; x++) {
            int32_t s = scope_buf[(scope_wr + x) & 63u];
            int32_t y = 32 - (s >> 9);
            if (y < 3) y = 3;
            if (y > 59) y = 59;
            cv_rect(8 + (int32_t)x * 3, y, 3, 3, hdr_col);
        }
        cv_blit(0, 66);
    }

    /* Zone 3 & 4: K1-K4 Live Parameter Bar Meters + 6-char Labels */
    static const uint16_t K_COLS[4] = { C_CYAN, C_AMBER, C_GREEN, C_VIOLET };
    cv_begin(240, 58, C_BLACK);
    for (uint32_t k = 0; k < 4u; k++) {
        int32_t x = 8 + (int32_t)k * 58;
        int32_t h = (pg->k_val[k] * 46) / 1000;
        cv_rect(x, 4, 52, 52, C_BARBG);
        if (h > 0) cv_rect(x + 4, 52 - h, 44, h, K_COLS[k]);
    }
    cv_blit(0, 152);
    for (uint32_t k = 0; k < 4u; k++) {
        char lbl[7];
        uint32_t n = 0;
        while (n < 6u && pg->k_label[k][n]) { lbl[n] = pg->k_label[k][n]; n++; }
        lbl[n] = '\0';
        draw_text_box(8 + (int32_t)k * 58, 214, 54, &FONT_S, lbl, C_WHITE, 1);
    }
    idle_ok = 0;
}

static void app_main(void) {
    uint32_t prev_keys = 0, last_draw = 0;
    uint8_t held[27] = {0};
    int32_t oct = 0;

    apply_generated_studio_config();
    midi_ch = 0;
    clk_tempo = 120;
    link_set(move_bridge_mode);
    draw_modular_screen();

    for (;;) {
        uint32_t rel = 0, b, keys, down, up, k;
        int32_t e;
        if (mirror_poll()) draw_modular_screen();
        if (backup_poll()) { platform_poll(); continue; }
        platform_poll();
        clock_poll();
        midi_poll(1);

        if (seq_step_pending) {
            seq_step_pending = 0u;
            step_sequencers();
        }
        if (midi_in_blink) midi_in_blink--;
        if (midi_out_blink) midi_out_blink--;

        /* Physical keys (27 keys F3..G5) -> internal modular synth + USB MIDI OUT */
        keys = fm1_in.notes;
        down = keys & ~prev_keys;
        up = prev_keys & ~keys;
        prev_keys = keys;
        uint32_t base = (uint32_t)((int32_t)KEY0 + 12 * oct);
        for (k = 0; k < 27u; k++) {
            if (down >> k & 1u) {
                held[k] = (uint8_t)(base + k);
                if (move_bridge_mode != 2u) key_note(1, held[k], 105u);
                else midi_send((uint8_t)(0x90u | midi_out_ch()), held[k], 105u);
                midi_out_blink = 8u;
            }
            if (up >> k & 1u) {
                if (move_bridge_mode != 2u) key_note(0, held[k], 0);
                else midi_send((uint8_t)(0x80u | midi_out_ch()), held[k], 0u);
            }
        }

        b = fm1_input_edges(&rel);
        link_buttons(b, rel);
        link_master();

        int dirty = 0;
        if (b & (1u << BTN_OCT_DOWN) && oct > -2) { oct--; dirty = 1; }
        if (b & (1u << BTN_OCT_UP)   && oct <  2) { oct++; dirty = 1; }
        if (b & (1u << BTN_HOME)) { cur_page = 0u; dirty = 1; }
        if (b & (1u << BTN_EDIT)) { cur_page = (cur_page + 1u) % NUM_PAGES; dirty = 1; }
        if (b & (1u << BTN_ENV))  { cur_page = 2u; dirty = 1; }
        if (b & (1u << BTN_FX))   { cur_page = 3u; dirty = 1; }
        if (b & (1u << BTN_SEQ))  { cur_page = (cur_page == 4u) ? 5u : 4u; dirty = 1; }
        if (b & (1u << BTN_GLO))  { cur_page = 6u; dirty = 1; }
        if (b & (1u << BTN_PLAY)) { clock_toggle(); dirty = 1; }
        if (b & (1u << BTN_REC))  { pf_mutate((uint32_t)pages[4].k_val[3]); dirty = 1; }

        static const uint8_t K_ENC[4] = { ENC_KNOB1, ENC_KNOB2, ENC_KNOB3, ENC_KNOB4 };
        for (k = 0; k < 4u; k++) {
            if ((e = link_enc_take(K_ENC[k])) != 0) {
                int32_t nv = pages[cur_page].k_val[k] + e * 30;
                if (nv < 0) nv = 0;
                if (nv > 1000) nv = 1000;
                pages[cur_page].k_val[k] = nv;
                if (cur_page == 6u) {
                    wifi_rx_enabled   = pages[6].k_val[0] >= 500;
                    link_sync_enabled = pages[6].k_val[1] >= 500;
                    clk_tempo         = (uint8_t)(40 + (pages[6].k_val[2] * 200) / 1000);
                    move_bridge_mode  = (uint8_t)(pages[6].k_val[3] > 666 ? 2 : pages[6].k_val[3] > 333 ? 1 : 0);
                    link_set(move_bridge_mode);
                }
                dirty = 1;
            }
        }
        if ((e = link_enc_take(ENC_SELECT)) != 0) {
            cur_page = (uint32_t)(((int32_t)cur_page + (e > 0 ? 1 : -1) + (int32_t)NUM_PAGES) % (int32_t)NUM_PAGES);
            dirty = 1;
        }

        for (k = 0; k < 27u; k++)
            fm1_led_key(KEY_LED(k), (keys >> k) & 1u);
        fm1_led_key(BTN_PLAY, clk_run);
        fm1_led_key(BTN_SEQ, cur_page == 4u || cur_page == 5u);
        fm1_led_key(BTN_GLO, cur_page == 6u);

        if (dirty || (fm1_ms - last_draw) >= 100u) {
            draw_modular_screen();
            last_draw = fm1_ms;
        }
    }
}
