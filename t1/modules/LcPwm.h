// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    Constant "LC PWM" output of the Hanboost T1 / T1 Pro (THMG L1 MINI V1.3 board).

    The stock firmware drives the laser power from gpio.22 and, separately,
    puts a constant PWM on gpio.32 at boot ("LC PWM on GPIO(32) ch2
    freq1000Hz res16bits", $LC/PWM/Freq=1000, $LC/PWM/Duty=10).  That signal
    does not follow M3/M5 or S; it only changes when $LC is changed.
    This module reproduces it.  A user analog output can not be used: FluidNC
    turns those off on every reset.

    Config:
      lc_pwm:
        pin: gpio.32
        frequency_hz: 1000
        duty_percent: 10
*/

#pragma once

#include "Config.h"
#include "Module.h"
#include "Pin.h"

class LcPwm : public ConfigurableModule {
    Pin      _pin;
    uint32_t _frequency_hz = 1000;
    float    _duty_percent = 10.0f;

public:
    LcPwm(const char* name) : ConfigurableModule(name) {}

    void init() override;

    void group(Configuration::HandlerBase& handler) override {
        // @config pin
        // Output pin of the constant PWM signal.
        handler.item("pin", _pin);

        // @config frequency_hz
        // @default 1000
        handler.item("frequency_hz", _frequency_hz, 1, 100000);

        // @config duty_percent
        // @default 10
        handler.item("duty_percent", _duty_percent, 0.0f, 100.0f);
    }
};
