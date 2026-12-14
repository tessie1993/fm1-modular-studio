#include "fm1_module_api.hpp"
#include <algorithm>
#include <cmath>
#include <iterator>

namespace fm1::modular {

namespace {
inline float polyBlep(float t, float dt) {
    if (t < dt) {
        float x = t / dt;
        return x + x - x * x - 1.0f;
    }
    if (t > 1.0f - dt) {
        float x = (t - 1.0f) / dt;
        return x * x + x + x + 1.0f;
    }
    return 0.0f;
}
} // namespace

void ProphetDualOscModule::reset() {
    phaseA_ = 0.0f;
    phaseB_ = 0.0f;
    outAudio = 0.0f;
}

void ProphetDualOscModule::setParam(int index, float value) {
    switch (index) {
        case 0: detuneSemi_ = std::clamp(value, -12.0f, 12.0f); break;
        case 1: oscMix_ = std::clamp(value, 0.0f, 1.0f); break;
        case 2: syncAmount_ = std::clamp(value, 0.0f, 1.0f); break;
        case 3: pw_ = std::clamp(value, 0.05f, 0.95f); break;
        default: break;
    }
}

float ProphetDualOscModule::getParam(int index) const {
    switch (index) {
        case 0: return detuneSemi_;
        case 1: return oscMix_;
        case 2: return syncAmount_;
        case 3: return pw_;
        default: return 0.0f;
    }
}

void ProphetDualOscModule::process(const ProcessArgs& args) {
    float freqA = 261.6256f * std::pow(2.0f, vOct + polyMod * 0.25f);
    float freqB = freqA * std::pow(2.0f, detuneSemi_ / 12.0f);
    float dtA = std::clamp(freqA * args.sampleTime, 1e-5f, 0.45f);
    float dtB = std::clamp(freqB * args.sampleTime, 1e-5f, 0.45f);

    float sawA = 2.0f * phaseA_ - 1.0f - polyBlep(phaseA_, dtA);
    float pulseB = (phaseB_ < pw_ ? 1.0f : -1.0f) + polyBlep(phaseB_, dtB)
                 - polyBlep(std::fmod(phaseB_ + 1.0f - pw_, 1.0f), dtB);

    phaseA_ += dtA;
    bool wrappedA = false;
    if (phaseA_ >= 1.0f) {
        phaseA_ -= 1.0f;
        wrappedA = true;
    }
    if (wrappedA && syncAmount_ > 0.5f) {
        phaseB_ = 0.0f;
    } else {
        phaseB_ += dtB;
        if (phaseB_ >= 1.0f) phaseB_ -= 1.0f;
    }

    outAudio = sawA * (1.0f - oscMix_) + pulseB * oscMix_;
}

void StereoTapeDelayModule::reset() {
    std::fill(std::begin(bufL_), std::end(bufL_), 0.0f);
    std::fill(std::begin(bufR_), std::end(bufR_), 0.0f);
    writeIdx_ = 0;
    lpStateL_ = 0.0f;
    lpStateR_ = 0.0f;
}

void StereoTapeDelayModule::setParam(int index, float value) {
    switch (index) {
        case 0: timeSamples_ = std::clamp(value, 64.0f, static_cast<float>(kMaxSamples - 2)); break;
        case 1: feedback_ = std::clamp(value, 0.0f, 0.92f); break;
        case 2: mix_ = std::clamp(value, 0.0f, 1.0f); break;
        default: break;
    }
}

float StereoTapeDelayModule::getParam(int index) const {
    switch (index) {
        case 0: return timeSamples_;
        case 1: return feedback_;
        case 2: return mix_;
        default: return 0.0f;
    }
}

void StereoTapeDelayModule::process(const ProcessArgs&) {
    int delaySamps = static_cast<int>(timeSamples_);
    int readIdx = (writeIdx_ - delaySamps + kMaxSamples) % kMaxSamples;
    float dL = bufL_[readIdx];
    float dR = bufR_[readIdx];

    // Warm tape lowpass in feedback path
    lpStateL_ += 0.35f * (dL - lpStateL_);
    lpStateR_ += 0.35f * (dR - lpStateR_);

    // Ping-pong cross-feedback
    bufL_[writeIdx_] = std::tanh(inL + lpStateR_ * feedback_);
    bufR_[writeIdx_] = std::tanh(inR + lpStateL_ * feedback_);
    writeIdx_ = (writeIdx_ + 1) % kMaxSamples;

    outL = inL * (1.0f - mix_) + dL * mix_;
    outR = inR * (1.0f - mix_) + dR * mix_;
}

} // namespace fm1::modular
