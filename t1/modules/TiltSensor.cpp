// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

#include "TiltSensor.h"

#include "Machine/MachineConfig.h"
#include "Machine/I2CBus.h"
#include "MotionControl.h"
#include "GCode.h"
#include "Settings.h"
#include "State.h"
#include "System.h"

#include <Arduino.h>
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

bool TiltSensor::readRegs(uint8_t reg, uint8_t* data, size_t count) {
    auto bus = config->_i2c[_i2c_num];
    if (bus->write(_address, &reg, 1) != 1) {
        return false;
    }
    return bus->read(_address, data, count) == int(count);
}

bool TiltSensor::detect() {
    for (uint8_t addr : { uint8_t(0x18), uint8_t(0x19) }) {
        _address   = addr;
        uint8_t id = 0;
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
        log_error("Tilt: unknown accelerometer ID 0x" << to_hex(id) << " at 0x" << to_hex(addr));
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

void TiltSensor::afterParse() {
    const std::string& a    = _up_axis;
    int                axis = -1;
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
        log_error("Tilt: up_axis must be one of +X -X +Y -Y +Z -Z, using +Z");
        axis     = 2;
        _up_axis = "+Z";
    }
    _up[0] = _up[1] = _up[2] = 0;
    _up[axis]                = (_up_axis[0] == '-') ? -1.0f : 1.0f;
}

void TiltSensor::init() {
    tiltInstance = this;
    new ReportCommand("TS", "Tilt/Show", showTilt, anyState);

    if (!config->_i2c[_i2c_num]) {
        log_error("Tilt: i2c" << _i2c_num << " section must be defined");
    } else {
        _ok = detect();
    }
    if (_ok) {
        log_info("Tilt: chip 0x" << to_hex(_chip_id) << " at 0x" << to_hex(_address) << ", threshold " << _threshold_deg << " deg, up "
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
                _failures = 0;
            } else if (++_failures >= MAX_FAILURES) {
                _ok = false;
                log_error("Tilt: accelerometer stopped answering");
            }
        }
    }
    check();
    return Error::NoData;
}

void TiltSensor::show(Channel& out) {
    if (!_ok) {
        log_msg_to(out, "Tilt: sensor not available, last ID 0x" << to_hex(_chip_id) << " at 0x" << to_hex(_address));
        return;
    }
    log_msg_to(out,
               "Tilt: chip 0x" << to_hex(_chip_id) << " at 0x" << to_hex(_address) << " g=" << _g[0] << "," << _g[1] << "," << _g[2]
                               << " angle=" << _angle << " threshold=" << _threshold_deg << " up=" << _up_axis);
}

namespace {
    ConfigurableModuleFactory::InstanceBuilder<TiltSensor> registration("tilt");
}
