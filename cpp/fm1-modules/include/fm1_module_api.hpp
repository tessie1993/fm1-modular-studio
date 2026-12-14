#pragma once
#include <cstdint>

namespace fm1::modular {

struct ProcessArgs {
    float sampleRate;
    float sampleTime;
    int64_t frame;
};

/// VCV Rack-inspired lightweight C++ Module base class compatible with both
/// native desktop / VCV Rack 2 plugins and FM-1 embedded firmware builds.
class Module {
public:
    virtual ~Module() = default;
    virtual const char* slug() const = 0;
    virtual void reset() {}
    virtual void setParam(int index, float value) { (void)index; (void)value; }
    virtual float getParam(int index) const { (void)index; return 0.0f; }
    virtual void process(const ProcessArgs& args) = 0;
};

/// Prophet-600 / Guru-600 inspired Dual-Oscillator + Poly-Mod + 24dB Ladder Module.
class ProphetDualOscModule final : public Module {
public:
    float vOct = 0.0f;
    float polyMod = 0.0f;
    float outAudio = 0.0f;

    const char* slug() const override { return "Prophet600DualOsc"; }
    void reset() override;
    void setParam(int index, float value) override;
    float getParam(int index) const override;
    void process(const ProcessArgs& args) override;

private:
    float phaseA_ = 0.0f;
    float phaseB_ = 0.0f;
    float detuneSemi_ = 0.08f;
    float oscMix_ = 0.5f;
    float syncAmount_ = 0.0f;
    float pw_ = 0.5f;
};

/// Stereo Ping-Pong Delay + Chorus FX Module (fixed-size buffer, zero heap allocation).
class StereoTapeDelayModule final : public Module {
public:
    static constexpr int kMaxSamples = 16384;
    float inL = 0.0f;
    float inR = 0.0f;
    float outL = 0.0f;
    float outR = 0.0f;

    const char* slug() const override { return "StereoTapeDelay"; }
    void reset() override;
    void setParam(int index, float value) override;
    float getParam(int index) const override;
    void process(const ProcessArgs& args) override;

private:
    float bufL_[kMaxSamples]{};
    float bufR_[kMaxSamples]{};
    int writeIdx_ = 0;
    float timeSamples_ = 6615.0f; // ~150 ms at 44.1 kHz
    float feedback_ = 0.42f;
    float mix_ = 0.3f;
    float lpStateL_ = 0.0f;
    float lpStateR_ = 0.0f;
};

} // namespace fm1::modular
