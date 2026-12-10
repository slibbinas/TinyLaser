// Copyright (c) 2020 -	Bart Dring
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    This is similar to the PWM Spindle except that it enables the
    M4 speed vs. power compensation.
*/

#include "LaserSpindle.h"

#include "Machine/MachineConfig.h"
#include "GCode.h"           // gc_state.modal
#include "Driver/PwmPin.h"  // PwmPin::setDuty

// ===================================== Laser ==============================================

namespace Spindles {
    bool Laser::isRateAdjusted() {
        return true;  // can use M4 (CCW) laser mode.
    }

    void Laser::config_message() {
        log_info(name() << " Ena:" << _enable_pin.name() << " Out:" << _output_pin.name() << " Freq:" << _pwm_freq
                        << "Hz Period:" << _output_pin.maxDuty() << atc_info());
    }

    void Laser::init() {
        if (_speeds.size() == 0) {
            // The default speed map for a Laser is linear from 0=0% to 255=100%
            linearSpeeds(255, 100.0f);
        }
        // A speed map is now present and PWM::init() will not set its own default

        PWM::init();

        // Turn off is_reversable regardless of what PWM::init() thinks.
        // Laser mode uses M4 for speed-dependent power instead of CCW rotation.
        is_reversable = false;

        _isr_pwm    = _output_pin.pwm();
        _isr_enable = _enable_pin.defined();
    }

    // M4 power from the step ISR. PWM::setSpeedfromISR() reaches the pins through virtual calls, and their
    // vtables sit in flash: a flash write (NVS, LittleFS, settings) disables the cache, and a step landing in
    // that window panics ("Cache disabled but cached memory region accessed", seen on the T1 Pro 2026-12-11).
    // Here the duty goes straight to the LEDC channel (PwmPin::setDuty is IRAM, not virtual), and the enable
    // pin is only touched when there is one. Laser overrides neither set_enable() nor set_output(), so the
    // result is the same as PWM::setSpeedfromISR().
    void IRAM_ATTR Laser::setSpeedfromISR(uint32_t dev_speed) {
        if (_isr_enable) {
            OnOff::set_enable(gc_state.modal.spindle != SpindleState::Disable);
        }
        if (dev_speed == _current_pwm_duty) {
            return;
        }
        _current_pwm_duty = dev_speed;
        if (_isr_pwm) {
            _isr_pwm->setDuty(dev_speed);
        } else {
            _output_pin.setDuty(dev_speed);
        }
    }

    // Configuration registration
    namespace {
        SpindleFactory::InstanceBuilder<Laser> registration("Laser");
    }

    static void IRAM_ATTR laser_speed_thunk(Spindle* s, uint32_t dev_speed) {
        static_cast<Laser*>(s)->Laser::setSpeedfromISR(dev_speed);
    }
    Spindle::IsrSpeedFn Laser::isr_speed_fn() {
        return laser_speed_thunk;
    }
}
