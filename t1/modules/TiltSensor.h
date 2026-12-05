// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    Tilt protection for the Hanboost T1 / T1 Pro (THMG L1 MINI V1.3 board).

    The board carries an ST accelerometer on I2C (SCL gpio.4, SDA gpio.0).
    The original firmware reports it as LIS2DH12 with ID 0x44; 0x44 is the
    WHO_AM_I value of LIS2DW12, while LIS2DH12 answers 0x33, so both register
    maps are supported and picked by WHO_AM_I.

    The gravity vector is low-pass filtered (~200 ms) and compared with the
    configured "up" axis.  When the angle exceeds threshold_deg while the
    machine moves or the laser is on, the job is stopped with a Hard Stop
    alarm (spindle off_on_alarm must be true).  A missing or failing sensor
    is treated the same way: no motion and no laser without tilt protection.

    Config:
      tilt:
        i2c_num: 0
        threshold_deg: 15
        up_axis: +Z      # sensor axis that reads +1 g when the engraver stands level

    Command: $Tilt/Show ($TS) prints chip, address, filtered gravity and angle.
*/

#pragma once

#include "Config.h"
#include "Module.h"
#include "Channel.h"

class TiltSensor : public Channel, public ConfigurableModule {
    uint32_t    _i2c_num       = 0;
    float       _threshold_deg = 15.0f;
    std::string _up_axis       = "+Z";

    float   _up[3]    = { 0, 0, 1 };
    uint8_t _address  = 0;
    uint8_t _chip_id  = 0;
    bool    _ok       = false;
    bool    _primed   = false;
    float   _g[3]     = { 0, 0, 0 };
    float   _angle    = 0;
    int     _failures = 0;
    bool    _tripped  = false;

    uint32_t _last_sample_ms = 0;

    bool writeReg(uint8_t reg, uint8_t value);
    bool readRegs(uint8_t reg, uint8_t* data, size_t count);
    bool detect();
    bool sample();
    void check();

public:
    TiltSensor(const char* name) : Channel(name), ConfigurableModule(name) {}

    TiltSensor(const TiltSensor&)            = delete;
    TiltSensor(TiltSensor&&)                 = delete;
    TiltSensor& operator=(const TiltSensor&) = delete;
    TiltSensor& operator=(TiltSensor&&)      = delete;

    virtual ~TiltSensor() = default;

    void init() override;

    size_t write(uint8_t data) override { return 1; }
    Error  pollLine(char* line) override;
    void   flushRx() override {}
    bool   lineComplete(char*, char) override { return false; }
    size_t timedReadBytes(char* buffer, size_t length, TickType_t timeout) override { return 0; }

    void show(Channel& out);

    void validate() override {}
    void afterParse() override;

    void group(Configuration::HandlerBase& handler) override {
        // @config i2c_num
        // @default 0
        // I2C bus the accelerometer is on (i2c0 on the T1).
        handler.item("i2c_num", _i2c_num, 0, MAX_N_I2C - 1);

        // @config threshold_deg
        // @default 15
        // Tilt angle from level, in degrees, that stops motion and the laser.
        handler.item("threshold_deg", _threshold_deg, 1.0f, 90.0f);

        // @config up_axis
        // @default +Z
        // Sensor axis that reads +1 g when the engraver stands level: +X -X +Y -Y +Z -Z.
        handler.item("up_axis", _up_axis, 2, 2);
    }
};
