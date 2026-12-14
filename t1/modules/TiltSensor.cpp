// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

#include "TiltSensor.h"
#include "Driver/fluidnc_i2c.h"
#include "Beeper.h"
#include "SelfUpdate.h"
#include "Telemetry.h"
#include "LogRing.h"
#include "Stats.h"

#include "Machine/MachineConfig.h"
#include "Machine/I2CBus.h"
#include "MotionControl.h"
#include "GCode.h"
#include "Settings.h"
#include "WebUI/Authentication.h"
#include "State.h"
#include "System.h"

#include <Arduino.h>
#include <WiFi.h>
#include <cmath>

namespace {
    // WHO_AM_I register and answers, shared by both chips
    constexpr uint8_t WHO_AM_I    = 0x0F;
    constexpr uint8_t ID_LIS2DH12 = 0x33;
    constexpr uint8_t ID_LIS2DW12 = 0x44;

    // LIS2DH12: CTRL_REG1 0x57 = 100 Hz, normal mode, XYZ on; CTRL_REG4 0x88 = BDU, high resolution, +-2 g.
    // Multi-byte reads need bit 7 of the register address set (auto-increment).
    // LIS2DW12: CTRL1 0x54 = 100 Hz high-performance; CTRL2 0x0C = BDU + address auto-increment;
    // CTRL6 0x00 = +-2 g.
    // Both chips: OUT_X_L at 0x28, six bytes, 16-bit left-justified, so raw / 16384 = g at +-2 g.
    constexpr uint8_t OUT_X_L = 0x28;

    constexpr uint32_t SAMPLE_MS    = 20;    // 50 Hz
    constexpr float    FILTER_ALPHA = 0.1f;  // time constant ~200 ms at 50 Hz
    constexpr int      MAX_FAILURES = 5;     // consecutive read errors before the sensor counts as lost

    TiltSensor* tiltInstance = nullptr;

    // WiFi/Mode picked by the pose at power-on, read by WiFiConfig before it starts WiFi
    const char* powerOnWifiMode = nullptr;

    // Survives esp_restart(): the boot right after an erase skips the countdown,
    // so an engraver left lying on its front does not erase again and again.
    constexpr uint32_t JUST_ERASED = 0x7E5E7ED0;
    RTC_NOINIT_ATTR uint32_t eraseMarker;

    Error showTilt(const char* value, AuthenticationLevel auth_level, Channel& out) {
        if (!tiltInstance) {
            log_msg_to(out, "Tilt: no tilt section in config");
            return Error::Ok;
        }
        tiltInstance->show(out);
        return Error::Ok;
    }

    bool dangerous() {
        auto s = gc_state.modal.spindle;
        return inMotionState() || s == SpindleState::Cw || s == SpindleState::Ccw;
    }
}

bool TiltSensor::writeReg(uint8_t reg, uint8_t value) {
    uint8_t buf[2] = { reg, value };
    return config->_i2c[_i2c_num]->write(_address, buf, 2) == 2;
}

// The register address is sent without I2CBus::write(), which logs a warning on every miss: the first TF card
// identification after power-on makes the sensor miss about two reads (40 ms, seen 2026-12-11; later mounts do
// not). Single misses are expected and counted in pollLine(); five in a row still stop the machine with an error.
bool TiltSensor::readRegs(uint8_t reg, uint8_t* data, size_t count) {
    auto bus = config->_i2c[_i2c_num];
    if (i2c_write(bus->_busNumber, _address, &reg, 1) != 1) {
        return false;
    }
    return bus->read(_address, data, count) == int(count);
}

bool TiltSensor::detect() {
    for (uint8_t addr : { uint8_t(0x18), uint8_t(0x19) }) {
        _address   = addr;
        uint8_t id = 0;
        // A quiet probe first: the bus's own write logs "Error writing to I2C device" for every address that does
        // not answer, and the T1's chip sits at 0x19, so each start printed that warning once for 0x18.
        uint8_t reg = WHO_AM_I;
        if (i2c_write(config->_i2c[_i2c_num]->_busNumber, addr, &reg, 1) != 1) {
            continue;
        }
        if (!readRegs(WHO_AM_I, &id, 1)) {
            continue;
        }
        _chip_id = id;
        if (id == ID_LIS2DH12) {
            return writeReg(0x20, 0x57) && writeReg(0x23, 0x88);
        }
        if (id == ID_LIS2DW12) {
            return writeReg(0x21, 0x0C) && writeReg(0x25, 0x00) && writeReg(0x20, 0x54);
        }
        log_error("Tilt: unknown accelerometer ID " << to_hex(id) << " at " << to_hex(addr));
        return false;
    }
    _address = 0;
    log_error("Tilt: no accelerometer at 0x18 or 0x19");
    return false;
}

bool TiltSensor::sample() {
    uint8_t reg = OUT_X_L;
    if (_chip_id == ID_LIS2DH12) {
        reg |= 0x80;
    }
    uint8_t raw[6];
    if (!readRegs(reg, raw, 6)) {
        return false;
    }
    float g[3];
    for (int i = 0; i < 3; i++) {
        g[i] = int16_t(raw[2 * i] | (raw[2 * i + 1] << 8)) / 16384.0f;
    }
    if (!_primed) {
        for (int i = 0; i < 3; i++) {
            _g[i] = g[i];
        }
        _primed = true;
    } else {
        for (int i = 0; i < 3; i++) {
            _g[i] += FILTER_ALPHA * (g[i] - _g[i]);
        }
    }
    float mag = sqrtf(_g[0] * _g[0] + _g[1] * _g[1] + _g[2] * _g[2]);
    if (mag < 0.1f) {
        return false;
    }
    float c = (_g[0] * _up[0] + _g[1] * _up[1] + _g[2] * _up[2]) / mag;
    c       = c > 1.0f ? 1.0f : (c < -1.0f ? -1.0f : c);
    _angle  = acosf(c) * 180.0f / float(M_PI);
    return true;
}

bool TiltSensor::parseAxis(const std::string& a, float v[3]) {
    int axis = -1;
    if (a.size() == 2 && (a[0] == '+' || a[0] == '-')) {
        switch (toupper(a[1])) {
            case 'X':
                axis = 0;
                break;
            case 'Y':
                axis = 1;
                break;
            case 'Z':
                axis = 2;
                break;
        }
    }
    if (axis < 0) {
        return false;
    }
    v[0] = v[1] = v[2] = 0;
    v[axis]            = (a[0] == '-') ? -1.0f : 1.0f;
    return true;
}

void TiltSensor::afterParse() {
    if (!parseAxis(_up_axis, _up)) {
        log_error("Tilt: up_axis must be one of +X -X +Y -Y +Z -Z, using +Z");
        _up_axis = "+Z";
        parseAxis(_up_axis, _up);
    }
}

bool TiltSensor::averageGravity(float g[3], int samples) {
    float sum[3] = { 0, 0, 0 };
    int   n      = 0;
    for (int i = 0; i < samples; i++) {
        delay(SAMPLE_MS);
        if (sample()) {
            for (int k = 0; k < 3; k++) {
                sum[k] += _g[k];
            }
            n++;
        }
    }
    if (n < samples / 2) {
        return false;
    }
    float mag = sqrtf(sum[0] * sum[0] + sum[1] * sum[1] + sum[2] * sum[2]);
    for (int k = 0; k < 3; k++) {
        g[k] = sum[k] / mag;  // unit vector
    }
    return true;
}

void TiltSensor::resetCountdown(const float side[3]) {
    constexpr int   BEEPS   = 10;
    constexpr float STAY_IN = 0.5f;  // cos 60: leaving the front by more than ~60 deg cancels
    log_warn("Tilt: lying on the front at power-on - settings erase in " << BEEPS << " s, stand it up to cancel");
    for (int i = 1; i <= BEEPS; i++) {
        Beeper::play(Beeper::Pattern::Short);
        float g[3];
        if (!averageGravity(g, 40)) {  // ~0.8 s
            log_warn("Tilt: no steady reading, settings erase cancelled");
            return;
        }
        if (g[0] * side[0] + g[1] * side[1] + g[2] * side[2] < STAY_IN) {
            log_info("Tilt: moved, settings erase cancelled after " << i << " beeps");
            Beeper::play(Beeper::Pattern::Long);
            return;
        }
    }
    log_warn("Tilt: erasing all saved settings and restarting");
    Beeper::play(Beeper::Pattern::Double);
    Setting::eraseNVS(nullptr, AuthenticationLevel::LEVEL_ADMIN, allChannels);
    eraseMarker = JUST_ERASED;
    delay(200);
    esp_restart();
}

void TiltSensor::powerOnPose() {
    float g[3];
    if (!averageGravity(g, 25)) {  // half a second; the sensor runs at 100 Hz
        log_warn("Tilt: no steady reading at power-on, pose ignored");
        return;
    }

    bool just_erased = eraseMarker == JUST_ERASED;
    eraseMarker      = 0;

    float reset_side[3];
    if (just_erased) {
        log_info("Tilt: settings were erased on the previous start, no countdown this time");
    } else if (_reset_by_pose && parseAxis(_reset_side, reset_side)) {
        constexpr float LYING = 0.707f;  // cos 45
        if (g[0] * reset_side[0] + g[1] * reset_side[1] + g[2] * reset_side[2] >= LYING) {
            resetCountdown(reset_side);
            return;  // cancelled: no WiFi choice from this pose
        }
    } else if (_reset_by_pose) {
        log_error("Tilt: reset_side must be one of +X -X +Y -Y +Z -Z, reset by pose is off");
    }

    if (!_wifi_by_pose) {
        return;
    }
    float side[3];
    if (!parseAxis(_ap_side, side)) {
        log_error("Tilt: ap_side must be one of +X -X +Y -Y +Z -Z, WiFi by pose is off");
        return;
    }
    float s    = g[0] * side[0] + g[1] * side[1] + g[2] * side[2];
    s          = s > 1.0f ? 1.0f : (s < -1.0f ? -1.0f : s);
    float lean = asinf(s) * 180.0f / float(M_PI);  // + towards the AP side, - towards the other side

    if (lean >= _wifi_pose_deg) {
        powerOnWifiMode = "AP";
        Beeper::request(Beeper::Pattern::Long);
    } else if (lean <= -_wifi_pose_deg) {
        powerOnWifiMode = "STA>AP";
        Beeper::request(Beeper::Pattern::Double);
    }
    log_info("Tilt: power-on lean " << lean << " deg, WiFi " << (powerOnWifiMode ? powerOnWifiMode : "as saved"));

    // the same signal again once the network is up: one long - own access point, two - home network
    WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t) { Beeper::request(Beeper::Pattern::Long); },
                 ARDUINO_EVENT_WIFI_AP_START);
    WiFi.onEvent([](arduino_event_id_t, arduino_event_info_t) { Beeper::request(Beeper::Pattern::Double); },
                 ARDUINO_EVENT_WIFI_STA_GOT_IP);
}

void TiltSensor::init() {
    tiltInstance = this;
    new ReportCommand("TS", "Tilt/Show", showTilt, anyState);

    if (!config->_i2c[_i2c_num]) {
        log_error("Tilt: i2c" << _i2c_num << " section must be defined");
    } else {
        _ok = detect();
    }
    Beeper::bootCheck();  // queued first: "new firmware" comes before the network beeps
    Stats::init();
    SelfUpdate::init();
    Telemetry::init();
    LogRing::init();
    if (_ok && (_wifi_by_pose || _reset_by_pose)) {
        powerOnPose();
    }
    if (_ok) {
        log_info("Tilt: chip " << to_hex(_chip_id) << " at " << to_hex(_address) << ", threshold " << _threshold_deg << " deg, up "
                                 << _up_axis);
    } else {
        log_error("Tilt: sensor not available - motion and laser are blocked");
    }
    allChannels.registration(this);
}

void TiltSensor::check() {
    bool danger = dangerous();
    if (!danger) {
        _tripped = false;
        return;
    }
    if (_tripped) {
        return;
    }
    if (!_ok) {
        _tripped = true;
        log_error("Tilt: sensor not available - stopping");
        mc_critical(ExecAlarm::HardStop);
        return;
    }
    if (_angle > _threshold_deg) {
        _tripped = true;
        log_error("Tilt: " << _angle << " deg > " << _threshold_deg << " deg - laser off, motion stopped");
        mc_critical(ExecAlarm::HardStop);
    }
}

Error TiltSensor::pollLine(char* line) {
    uint32_t now = millis();
    if (now - _last_sample_ms >= SAMPLE_MS) {
        _last_sample_ms = now;
        if (_ok) {
            if (sample()) {
                if (_failures) {  // a short miss is information, not a warning
                    log_info("Tilt: sensor missed " << _failures << " read(s), answering again");
                }
                _failures = 0;
            } else if (++_failures >= MAX_FAILURES) {
                _ok = false;
                log_error("Tilt: accelerometer stopped answering");
            }
        }
    }
    check();
    Beeper::poll();
    Stats::poll();
    return Error::NoData;
}

void TiltSensor::show(Channel& out) {
    if (!_ok) {
        log_msg_to(out, "Tilt: sensor not available, last ID " << to_hex(_chip_id) << " at " << to_hex(_address));
        return;
    }
    log_msg_to(out,
               "Tilt: chip " << to_hex(_chip_id) << " at " << to_hex(_address) << " g=" << _g[0] << "," << _g[1] << "," << _g[2]
                               << " angle=" << _angle << " threshold=" << _threshold_deg << " up=" << _up_axis
                               << " homed=" << (Machine::Homing::unhomed_axes() ? 0 : 1));
}

const char* boot_wifi_mode() {
    return powerOnWifiMode;
}

namespace {
    ConfigurableModuleFactory::InstanceBuilder<TiltSensor> registration("tilt");
}
