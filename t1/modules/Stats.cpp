// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

#include "Stats.h"

#include "GCode.h"
#include "Job.h"
#include "Logging.h"
#include "Settings.h"
#include "State.h"
#include "System.h"

#include <Arduino.h>
#include <Preferences.h>
#include <WiFi.h>
#include <esp_heap_caps.h>
#include <esp_system.h>

namespace {
    constexpr uint32_t SAVE_EVERY_S = 60;

    uint32_t runS = 0, laserS = 0, jobs = 0, jobS = 0, boots = 0;
    uint32_t lastTickMs = 0, unsavedS = 0;
    bool     jobWas = false;

    void save() {
        Preferences p;
        if (!p.begin("tlstats", false)) {
            return;
        }
        p.putULong("run", runS);
        p.putULong("laser", laserS);
        p.putULong("jobs", jobs);
        p.putULong("jobs_s", jobS);
        p.putULong("boots", boots);
        p.end();
        unsavedS = 0;
    }

    const char* resetReason() {
        switch (esp_reset_reason()) {
            case ESP_RST_POWERON:
                return "power-on";
            case ESP_RST_SW:
                return "restart";
            case ESP_RST_PANIC:
                return "crash";
            case ESP_RST_INT_WDT:
            case ESP_RST_TASK_WDT:
            case ESP_RST_WDT:
                return "watchdog";
            case ESP_RST_BROWNOUT:
                return "brownout";
            case ESP_RST_DEEPSLEEP:
                return "deep sleep";
            default:
                return "other";
        }
    }

    Error showStats(const char* value, AuthenticationLevel auth_level, Channel& out) {
        log_msg_to(out, "Stats: run_s=" << runS);
        log_msg_to(out, "Stats: laser_s=" << laserS);
        log_msg_to(out, "Stats: jobs=" << jobs);
        log_msg_to(out, "Stats: jobs_s=" << jobS);
        log_msg_to(out, "Stats: boots=" << boots);
        log_msg_to(out, "Stats: uptime_s=" << (millis() / 1000));
        log_msg_to(out, "Stats: reset=" << resetReason());
        if (WiFi.status() == WL_CONNECTED) {
            log_msg_to(out, "Stats: rssi=" << int(WiFi.RSSI()));
        }
        log_msg_to(out, "Stats: heap=" << esp_get_free_heap_size());
        log_msg_to(out, "Stats: heap_min=" << esp_get_minimum_free_heap_size());
        log_msg_to(out, "Stats: heap_block=" << heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));
        return Error::Ok;
    }
}

void Stats::init() {
    Preferences p;
    if (p.begin("tlstats", true)) {
        runS   = p.getULong("run", 0);
        laserS = p.getULong("laser", 0);
        jobs   = p.getULong("jobs", 0);
        jobS   = p.getULong("jobs_s", 0);
        boots  = p.getULong("boots", 0);
        p.end();
    }
    boots++;
    save();
    new ReportCommand("ST", "Stats/Show", showStats, anyState);
}

uint32_t Stats::laserSeconds() {
    return laserS;
}

void Stats::poll() {
    uint32_t now = millis();
    if (now - lastTickMs < 1000) {
        return;
    }
    lastTickMs += 1000;
    if (now - lastTickMs >= 1000) {
        lastTickMs = now;  // the loop was blocked for a while: do not count the missed seconds twice
    }

    bool counted = false;
    if (state_is(State::Cycle)) {
        runS++;
        counted = true;
        if (gc_state.modal.spindle != SpindleState::Disable && gc_state.spindle_speed > 0) {
            laserS++;
        }
    }
    bool job = Job::active();
    if (job) {
        if (!jobWas) {
            jobs++;
        }
        jobS++;
        counted = true;
    }
    if (counted) {
        unsavedS++;
    }
    // A flash write disables the cache; a step interrupt that lands in that window and reaches flash panics
    // ("Cache disabled but cached memory region accessed"). So nothing is written while the machine moves:
    // the seconds wait in RAM and are saved at the end of the job.
    bool moving = job || state_is(State::Cycle);
    if ((jobWas && !job) || (unsavedS >= SAVE_EVERY_S && !moving)) {
        save();
    }
    jobWas = job;
}
