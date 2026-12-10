// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

#include "Beeper.h"

#include "Machine/Axes.h"
#include "Stepping.h"
#include "State.h"
#include "System.h"
#include "GCode.h"
#include "Logging.h"

#include <Arduino.h>
#include <Preferences.h>
#include <esp_app_desc.h>
#include <atomic>
#include <cstring>

namespace {
    // up to 8 queued patterns, 4 bits each, the oldest in the low bits.  The home network is joined
    // before the main loop runs, so "connected" is requested before the power-on pose beep has played.
    std::atomic<uint32_t> queued { 0 };
    constexpr uint32_t    QUEUE_GAP_MS = 500;  // between two queued patterns, so they are felt apart

    constexpr uint32_t STEP_RATE_HZ   = 1780;  // the louder of the two audible bench rates (1000 mm/min)
    constexpr int      HALF_SWING     = 53;    // steps each way, ~0.5 mm at 106.66 steps/mm: felt by hand, not only heard
    constexpr uint32_t SHORT_MS       = 150;
    constexpr uint32_t LONG_MS        = 600;
    constexpr uint32_t GAP_MS         = 120;
    constexpr uint32_t DOUBLE_MS      = (LONG_MS - GAP_MS) / 2;  // two beeps in the time of one long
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
    uint32_t q = queued.load();
    uint32_t n;
    do {
        int len = 0;
        while (len < 8 && ((q >> (4 * len)) & 0xF)) {
            len++;
        }
        if (len == 8) {
            return;  // full: drop it
        }
        n = q | (uint32_t(p) << (4 * len));
    } while (!queued.compare_exchange_weak(q, n));
}

void Beeper::poll() {
    if (!queued.load() || !allowed()) {
        return;
    }
    uint32_t q = queued.load();
    while (!queued.compare_exchange_weak(q, q >> 4)) {}
    play(Pattern(q & 0xF));
    if (q >> 4) {
        delay(QUEUE_GAP_MS);
    }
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
            tone(DOUBLE_MS);
            delay(GAP_MS);
            tone(DOUBLE_MS);
            break;
        case Pattern::Triple:
            for (int i = 0; i < 3; i++) {
                if (i) {
                    delay(GAP_MS);
                }
                tone(SHORT_MS);
            }
            break;
        case Pattern::None:
            break;
    }
    Machine::Axes::set_disable(true, false);
}

// Called by the web server once a firmware upload is accepted, before anything is written to the flash
// (weak hook in WebUIServer.cpp).  Played at once: from the main loop it would sound during the flash writes.
void t1_update_started() {
    Beeper::play(Beeper::Pattern::Short);
}

// The ELF hash differs for every build, so a new firmware is noticed even when the version string stays the same.
void Beeper::bootCheck() {
    char sha[17] = {};
    esp_app_get_elf_sha256(sha, sizeof(sha));
    Preferences prefs;
    if (!prefs.begin("tinylaser", false)) {
        return;
    }
    char seen[17] = {};
    prefs.getString("fw", seen, sizeof(seen));
    if (strcmp(seen, sha) != 0) {
        log_info("New firmware installed (" << sha << ")");
        prefs.putString("fw", sha);
        request(Pattern::Triple);
    }
    prefs.end();
}
