// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

#include "LcPwm.h"

void LcPwm::init() {
    if (_pin.undefined()) {
        log_error("LC PWM: pin is not set");
        return;
    }
    _pin.setAttr(Pin::Attr::PWM, _frequency_hz);
    _pin.setDuty(uint32_t((_duty_percent * _pin.maxDuty()) / 100.0f + 0.5f));
    log_info("LC PWM: " << _pin.name() << " " << _frequency_hz << " Hz, " << _duty_percent << " %");
}

namespace {
    ConfigurableModuleFactory::InstanceBuilder<LcPwm> registration("lc_pwm");
}
