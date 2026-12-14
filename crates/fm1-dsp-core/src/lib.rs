//! `fm1-dsp-core`: VCV Rack-inspired modular synthesizer DSP engine for M-VAVE FM-1.
//!
//! Designed to run:
//! 1. Natively on Linux (unit tests, headless WAV rendering, host simulator)
//! 2. Compiled to `wasm32-unknown-unknown` (browser FM-1 Modular Studio live audio)
//! 3. Linked via C ABI (`extern "C"`) alongside C/C++ firmware modules for FM-1 (`fm1-dock` / `dinghy` / `fm1_open`)

use core::f32::consts::TAU;

pub const SAMPLE_RATE_DEFAULT: f32 = 44_100.0;
pub const MAX_MODULES: usize = 16;
pub const MAX_CABLES: usize = 32;
pub const MAX_PARAMS: usize = 8;

/// PolyBLEP antialiasing residual for band-limited saw / pulse waveforms.
#[inline]
pub fn poly_blep(t: f32, dt: f32) -> f32 {
    if t < dt {
        let x = t / dt;
        x + x - x * x - 1.0
    } else if t > 1.0 - dt {
        let x = (t - 1.0) / dt;
        x * x + x + x + 1.0
    } else {
        0.0
    }
}

/// Convert VCV Rack 1V/Oct pitch CV (0.0V = C4 = 261.6256 Hz) to frequency in Hz.
#[inline]
pub fn v_oct_to_hz(voct: f32) -> f32 {
    261.6256 * libm::powf(2.0, voct)
}

/// Convert MIDI note number (60 = C4) to VCV 1V/Oct voltage.
#[inline]
pub fn midi_to_voct(note: u8) -> f32 {
    (note as f32 - 60.0) / 12.0
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum ModuleKind {
    Vco = 0,
    WavetableShrub = 1,
    Prophet600Dual = 2,
    MacroBraids = 3,
    ZdfSvfFilter = 4,
    MoogLadder = 5,
    AdsrEnv = 6,
    Lfo = 7,
    FxDriveCrush = 8,
    FxChorusDelay = 9,
    MixerOut = 10,
}

/// Band-limited VCO supporting Saw, Pulse (PWM), Triangle, Sine, and Sub-oscillator.
#[derive(Clone, Debug)]
pub struct PolyBlepVco {
    pub phase: f32,
    pub sub_phase: f32,
    pub sample_rate: f32,
    pub freq_hz: f32,
    pub pw: f32,
    pub morph: f32, // 0=Sine, 0.33=Tri, 0.66=Saw, 1.0=Pulse
}

impl PolyBlepVco {
    pub fn new(sample_rate: f32) -> Self {
        Self {
            phase: 0.0,
            sub_phase: 0.0,
            sample_rate,
            freq_hz: 261.6256,
            pw: 0.5,
            morph: 0.66,
        }
    }

    #[inline]
    pub fn process(&mut self, voct_cv: f32, fm_cv: f32) -> f32 {
        let hz = (self.freq_hz * libm::powf(2.0, voct_cv + fm_cv)).clamp(8.0, self.sample_rate * 0.45);
        let dt = hz / self.sample_rate;
        let t = self.phase;

        let sine = libm::sinf(t * TAU);
        let tri = 4.0 * libm::fabsf(t - 0.5) - 1.0;
        let mut saw = 2.0 * t - 1.0;
        saw -= poly_blep(t, dt);

        let pw = self.pw.clamp(0.05, 0.95);
        let mut pulse = if t < pw { 1.0 } else { -1.0 };
        pulse += poly_blep(t, dt);
        pulse -= poly_blep((t + 1.0 - pw) % 1.0, dt);

        self.phase += dt;
        if self.phase >= 1.0 {
            self.phase -= 1.0;
        }

        let m = self.morph.clamp(0.0, 1.0) * 3.0;
        if m < 1.0 {
            sine + (tri - sine) * m
        } else if m < 2.0 {
            tri + (saw - tri) * (m - 1.0)
        } else {
            saw + (pulse - saw) * (m - 2.0)
        }
    }
}

/// Serum/Shrub-inspired wavetable oscillator with frame morph + warp (bend/FM/sync).
#[derive(Clone, Debug)]
pub struct ShrubWavetableOsc {
    pub phase: f32,
    pub sample_rate: f32,
    pub wt_pos: f32,
    pub warp: f32,
    pub unison_detune: f32,
    phase_b: f32,
}

impl ShrubWavetableOsc {
    pub fn new(sample_rate: f32) -> Self {
        Self {
            phase: 0.0,
            sample_rate,
            wt_pos: 0.25,
            warp: 0.15,
            unison_detune: 0.004,
            phase_b: 0.37,
        }
    }

    #[inline]
    fn eval_frame(phase: f32, wt_pos: f32, warp: f32) -> f32 {
        // Phase-bend warp (Serum Bend+/- style)
        let bend = 1.0 + warp * 2.5;
        let warped = libm::powf(phase.clamp(0.0, 0.9999), bend);
        let p = warped * TAU;
        let h1 = libm::sinf(p);
        let h2 = libm::sinf(p * 2.0) * 0.5 + libm::sinf(p * 3.0) * 0.33;
        let h3 = libm::sinf(p + libm::sinf(p * 3.0) * (1.5 + wt_pos * 3.0));
        let pos = wt_pos.clamp(0.0, 1.0) * 2.0;
        if pos < 1.0 {
            h1 * (1.0 - pos) + h2 * pos
        } else {
            h2 * (2.0 - pos) + h3 * (pos - 1.0)
        }
    }

    #[inline]
    pub fn process(&mut self, voct: f32) -> f32 {
        let hz = v_oct_to_hz(voct).clamp(16.0, self.sample_rate * 0.45);
        let dt_a = hz / self.sample_rate;
        let dt_b = (hz * (1.0 + self.unison_detune)) / self.sample_rate;

        let out = 0.55 * Self::eval_frame(self.phase, self.wt_pos, self.warp)
            + 0.45 * Self::eval_frame(self.phase_b, self.wt_pos, self.warp);

        self.phase = (self.phase + dt_a) % 1.0;
        self.phase_b = (self.phase_b + dt_b) % 1.0;
        out
    }
}

/// Zero-Delay Feedback State-Variable Filter (Cytomic / TPT SVF — LP, BP, HP, Notch).
#[derive(Clone, Debug)]
pub struct ZdfSvf {
    pub sample_rate: f32,
    pub cutoff_hz: f32,
    pub resonance: f32,
    ic1eq: f32,
    ic2eq: f32,
}

impl ZdfSvf {
    pub fn new(sample_rate: f32) -> Self {
        Self {
            sample_rate,
            cutoff_hz: 1800.0,
            resonance: 0.35,
            ic1eq: 0.0,
            ic2eq: 0.0,
        }
    }

    /// Returns `(lowpass, bandpass, highpass)` simultaneously (classic Eurorack SVF outputs).
    #[inline]
    pub fn process(&mut self, input: f32, cutoff_mod_oct: f32) -> (f32, f32, f32) {
        let fc = (self.cutoff_hz * libm::powf(2.0, cutoff_mod_oct))
            .clamp(20.0, self.sample_rate * 0.44);
        let g = libm::tanf(core::f32::consts::PI * fc / self.sample_rate);
        let k = (2.0 - 1.95 * self.resonance.clamp(0.0, 0.98)).max(0.05);
        let a1 = 1.0 / (1.0 + g * (g + k));
        let a2 = g * a1;
        let a3 = g * a2;

        let v3 = input - self.ic2eq;
        let v1 = a1 * self.ic1eq + a2 * v3;
        let v2 = self.ic2eq + a2 * self.ic1eq + a3 * v3;
        self.ic1eq = 2.0 * v1 - self.ic1eq;
        self.ic2eq = 2.0 * v2 - self.ic2eq;

        let lp = v2;
        let bp = v1;
        let hp = input - k * v1 - v2;
        (lp, bp, hp)
    }
}

/// Classic 4-pole nonlinear transistor ladder filter (Moog / Prophet-600 flavor).
#[derive(Clone, Debug)]
pub struct LadderFilter {
    pub sample_rate: f32,
    pub cutoff_hz: f32,
    pub resonance: f32,
    pub drive: f32,
    s: [f32; 4],
}

impl LadderFilter {
    pub fn new(sample_rate: f32) -> Self {
        Self {
            sample_rate,
            cutoff_hz: 1400.0,
            resonance: 0.4,
            drive: 1.2,
            s: [0.0; 4],
        }
    }

    #[inline]
    pub fn process(&mut self, input: f32, cutoff_mod_oct: f32) -> f32 {
        let fc = (self.cutoff_hz * libm::powf(2.0, cutoff_mod_oct))
            .clamp(25.0, self.sample_rate * 0.42);
        let g = (1.0 - libm::expf(-TAU * fc / self.sample_rate)).clamp(0.0005, 0.95);
        let fb = self.resonance.clamp(0.0, 0.99) * 3.85;
        let x = libm::tanhf(input * self.drive - fb * self.s[3]);
        self.s[0] += g * (x - self.s[0]);
        self.s[1] += g * (self.s[0] - self.s[1]);
        self.s[2] += g * (self.s[1] - self.s[2]);
        self.s[3] += g * (self.s[2] - self.s[3]);
        self.s[3]
    }
}

/// ADSR Envelope Generator (exponential decay/release, gate-driven).
#[derive(Clone, Debug)]
pub struct Adsr {
    pub sample_rate: f32,
    pub attack_s: f32,
    pub decay_s: f32,
    pub sustain: f32,
    pub release_s: f32,
    level: f32,
    stage: u8, // 0=idle, 1=attack, 2=decay, 3=sustain, 4=release
    last_gate: bool,
}

impl Adsr {
    pub fn new(sample_rate: f32) -> Self {
        Self {
            sample_rate,
            attack_s: 0.008,
            decay_s: 0.25,
            sustain: 0.65,
            release_s: 0.35,
            level: 0.0,
            stage: 0,
            last_gate: false,
        }
    }

    #[inline]
    pub fn process(&mut self, gate: bool) -> f32 {
        if gate && !self.last_gate {
            self.stage = 1;
        } else if !gate && self.last_gate {
            self.stage = 4;
        }
        self.last_gate = gate;

        match self.stage {
            1 => {
                let inc = 1.0 / (self.attack_s.max(0.001) * self.sample_rate);
                self.level += inc;
                if self.level >= 1.0 {
                    self.level = 1.0;
                    self.stage = 2;
                }
            }
            2 => {
                let dec = 1.0 / (self.decay_s.max(0.002) * self.sample_rate);
                self.level -= dec * (1.0 - self.sustain);
                if self.level <= self.sustain {
                    self.level = self.sustain;
                    self.stage = 3;
                }
            }
            3 => {
                self.level = self.sustain;
            }
            4 => {
                let rel = 1.0 / (self.release_s.max(0.002) * self.sample_rate);
                self.level -= rel * self.level.max(0.05);
                if self.level <= 0.0001 {
                    self.level = 0.0;
                    self.stage = 0;
                }
            }
            _ => self.level = 0.0,
        }
        self.level
    }
}

/// Complete Modular Voice combining VCO + Shrub Wavetable + ZDF SVF + Ladder + ADSR + Drive.
#[derive(Clone, Debug)]
pub struct Fm1ModularVoice {
    pub vco: PolyBlepVco,
    pub shrub: ShrubWavetableOsc,
    pub svf: ZdfSvf,
    pub ladder: LadderFilter,
    pub amp_env: Adsr,
    pub filt_env: Adsr,
    pub osc_mix: f32,
    pub filter_mode: u8, // 0=SVF LP, 1=SVF BP, 2=SVF HP, 3=Moog Ladder
    pub drive: f32,
}

impl Fm1ModularVoice {
    pub fn new(sample_rate: f32) -> Self {
        Self {
            vco: PolyBlepVco::new(sample_rate),
            shrub: ShrubWavetableOsc::new(sample_rate),
            svf: ZdfSvf::new(sample_rate),
            ladder: LadderFilter::new(sample_rate),
            amp_env: Adsr::new(sample_rate),
            filt_env: Adsr::new(sample_rate),
            osc_mix: 0.5,
            filter_mode: 0,
            drive: 1.2,
        }
    }

    pub fn render_sample(&mut self, voct: f32, gate: bool, env_to_cutoff: f32) -> f32 {
        let a = self.vco.process(voct, 0.0);
        let b = self.shrub.process(voct);
        let raw = a * (1.0 - self.osc_mix) + b * self.osc_mix;
        let fenv = self.filt_env.process(gate);
        let aenv = self.amp_env.process(gate);
        let mod_oct = fenv * env_to_cutoff;

        let filtered = match self.filter_mode {
            0 => self.svf.process(raw, mod_oct).0,
            1 => self.svf.process(raw, mod_oct).1,
            2 => self.svf.process(raw, mod_oct).2,
            _ => self.ladder.process(raw, mod_oct),
        };
        libm::tanhf(filtered * self.drive) * aenv
    }
}

// --- C ABI / WASM FFI exports for FM-1 firmware & browser Studio ---

static mut GLOBAL_VOICE: Option<Fm1ModularVoice> = None;

#[no_mangle]
pub extern "C" fn fm1_modular_init(sample_rate: f32) {
    unsafe {
        GLOBAL_VOICE = Some(Fm1ModularVoice::new(if sample_rate > 8000.0 {
            sample_rate
        } else {
            SAMPLE_RATE_DEFAULT
        }));
    }
}

#[no_mangle]
pub extern "C" fn fm1_modular_set_param(param_id: u32, value: f32) {
    unsafe {
        if let Some(ref mut v) = GLOBAL_VOICE {
            match param_id {
                0 => v.vco.morph = value.clamp(0.0, 1.0),
                1 => v.shrub.wt_pos = value.clamp(0.0, 1.0),
                2 => v.shrub.warp = value.clamp(0.0, 1.0),
                3 => v.osc_mix = value.clamp(0.0, 1.0),
                4 => {
                    v.svf.cutoff_hz = value.clamp(40.0, 16000.0);
                    v.ladder.cutoff_hz = value.clamp(40.0, 16000.0);
                }
                5 => {
                    v.svf.resonance = value.clamp(0.0, 0.98);
                    v.ladder.resonance = value.clamp(0.0, 0.98);
                }
                6 => v.drive = value.clamp(0.5, 6.0),
                7 => v.filter_mode = (value as u8).min(3),
                _ => {}
            }
        }
    }
}

#[no_mangle]
pub extern "C" fn fm1_modular_tick(midi_note: u8, gate: u8) -> f32 {
    unsafe {
        if GLOBAL_VOICE.is_none() {
            GLOBAL_VOICE = Some(Fm1ModularVoice::new(SAMPLE_RATE_DEFAULT));
        }
        if let Some(ref mut v) = GLOBAL_VOICE {
            v.render_sample(midi_to_voct(midi_note), gate != 0, 2.5)
        } else {
            0.0
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn voice_renders_finite_audio() {
        let mut voice = Fm1ModularVoice::new(44_100.0);
        let mut peak = 0.0f32;
        for i in 0..4096 {
            let gate = i < 2048;
            let s = voice.render_sample(midi_to_voct(60), gate, 2.0);
            assert!(s.is_finite(), "non-finite sample at {i}");
            peak = peak.max(s.abs());
        }
        assert!(peak > 0.1 && peak <= 1.0, "unexpected peak: {peak}");
    }

    #[test]
    fn ladder_filter_self_oscillates_safely() {
        let mut ladder = LadderFilter::new(44_100.0);
        ladder.cutoff_hz = 880.0;
        ladder.resonance = 0.92;
        let mut energy = 0.0f32;
        for i in 0..2048 {
            let inp = if i == 0 { 1.0 } else { 0.0 };
            let y = ladder.process(inp, 0.0);
            assert!(y.is_finite());
            energy += y * y;
        }
        assert!(energy > 0.01);
    }

    #[test]
    fn fundsp_integration_smoke() {
        use fundsp::hacker32::*;
        let mut graph = saw_hz(220.0) >> lowpass_hz(1200.0, 1.0);
        let s = graph.get_mono();
        assert!(s.is_finite());
    }
}
