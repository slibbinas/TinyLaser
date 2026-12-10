// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

#include "Beeper.h"

#include "Machine/Axes.h"
#include "Stepping.h"
#include "State.h"
#include "System.h"
#include "GCode.h"

#include <Arduino.h>
#include <atomic>

namespace {
    std::atomic<int> pending { int(Beeper::Pattern::None) };

    constexpr uint32_t STEP_RATE_HZ   = 1780;  // the louder of the two audible bench rates (1000 mm/min)
    constexpr int      HALF_SWING     = 53;    // steps each way, ~0.5 mm at 106.66 steps/mm: felt by hand, not only heard
    constexpr uint32_t SHORT_MS       = 150;
    constexpr uint32_t LONG_MS        = 600;
    constexpr uint32_t GAP_MS         = 120;
    constexpr AxisMask X_MASK         = AxisMask(1) << X_AXIS;

    void tone(uint32_t ms) {
        const uint32_t period_us = 1000000 / STEP_RATE_HZ;
        // whole swings only, so the motor ends where it started
        uint32_t swings = (ms * 1000) / (period_us * 2 * HALF_SWING);
        if (swings == 0) {
            swings = 1;
        }
        for (uint32_t s = 0; s < swings; s++) {
            for (int half = 0; half < 2; half++) {
                AxisMask dir = half ? X_MASK : 0;
                for (int i = 0; i < HALF_SWING; i++) {
                    Machine::Stepping::step(X_MASK, dir);
                    delayMicroseconds(period_us / 2);
                    Machine::Stepping::unstep();
                    delayMicroseconds(period_us - period_us / 2);
                }
            }
        }
    }

    bool allowed() {
        return (state_is(State::Idle) || state_is(State::Alarm)) && !inMotionState() && gc_state.modal.spindle == SpindleState::Disable;
    }
}

void Beeper::request(Pattern p) {
    pending.store(int(p));
}

void Beeper::poll() {
    if (pending.load() == int(Pattern::None) || !allowed()) {
        return;
    }
    play(Pattern(pending.exchange(int(Pattern::None))));
}

void Beeper::play(Pattern p) {
    Machine::Axes::set_disable(false, true);
    delay(5);
    switch (p) {
        case Pattern::Short:
            tone(SHORT_MS);
            break;
        case Pattern::Long:
            tone(LONG_MS);
            break;
        case Pattern::Double:
            tone(SHORT_MS);
            delay(GAP_MS);
            tone(SHORT_MS);
            break;
        case Pattern::DoubleLong:
            tone(LONG_MS);
            delay(GAP_MS * 2);
            tone(LONG_MS);
            break;
        case Pattern::None:
            break;
    }
    Machine::Axes::set_disable(true, false);
}
