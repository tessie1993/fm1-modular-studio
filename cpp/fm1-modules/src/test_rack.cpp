#include "fm1_module_api.hpp"
#include <cmath>
#include <iostream>

int main() {
    using namespace fm1::modular;
    ProphetDualOscModule osc;
    StereoTapeDelayModule delay;
    osc.setParam(0, 0.12f);
    osc.setParam(1, 0.5f);
    delay.setParam(0, 4410.0f);
    delay.setParam(1, 0.5f);
    delay.setParam(2, 0.35f);

    ProcessArgs args{44100.0f, 1.0f / 44100.0f, 0};
    float peak = 0.0f;
    for (int i = 0; i < 4096; ++i) {
        args.frame = i;
        osc.vOct = 0.0f;
        osc.process(args);
        delay.inL = osc.outAudio;
        delay.inR = osc.outAudio * 0.9f;
        delay.process(args);
        if (!std::isfinite(delay.outL) || !std::isfinite(delay.outR)) {
            std::cerr << "Non-finite output at frame " << i << "\n";
            return 1;
        }
        peak = std::max(peak, std::abs(delay.outL));
    }
    if (peak < 0.05f) {
        std::cerr << "Unexpectedly silent output: peak=" << peak << "\n";
        return 1;
    }
    std::cout << "fm1_modules_test PASSED (peak=" << peak << ")\n";
    return 0;
}
