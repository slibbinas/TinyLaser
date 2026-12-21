// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

// Anonymous install count and crash reports - see Telemetry.h. Ported from TinyMakerWiFi src/Network.ino
// (statsHardwareHash, statsPingMaybe, crashPingMaybe) and src/TinyMaker.ino (readBootTelemetry).

#include "Telemetry.h"
#include "Stats.h"

#include "Driver/backtrace.h"
#include "Job.h"
#include "Logging.h"
#include "Module.h"
#include "Settings.h"
#include "State.h"
#include "System.h"

#include <Arduino.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <esp_core_dump.h>
#include <esp_mac.h>
#include <esp_app_desc.h>
#include <esp_heap_caps.h>
#include <esp_system.h>
#include <mbedtls/sha256.h>

namespace {
    const char* const STATS_URL = "https://tinymaker-stats.slibbinas.workers.dev/ping";
    const char* const CRASH_URL = "https://tinymakerwifi.com/crash";
    const char* const NS        = "tltele";

    bool enabled = true;

    // This boot's crash, if any: the reset reason and the coredump summary. The reason is copied to NVS
    // ("crPend") at once, so a crash is reported even if this boot never reaches the home Wi-Fi.
    String   reason;  // empty: nothing to report
    String   excTask, bt, elf;
    uint32_t pc = 0, cause = 0, vaddr = 0;
    bool     coredump = false;

    const char* reasonName(esp_reset_reason_t r) {  // the same names as TinyMakerWiFi resetReasonName()
        switch (r) {
            case ESP_RST_PANIC:
                return "crash (panic)";
            case ESP_RST_INT_WDT:
                return "interrupt watchdog";
            case ESP_RST_TASK_WDT:
                return "task watchdog";
            case ESP_RST_WDT:
                return "watchdog";
            case ESP_RST_BROWNOUT:
                return "brownout (power dip)";
            default:
                return nullptr;  // power-on, restart, ...: nothing went wrong
        }
    }

    String hex32(uint32_t v) {
        char h[9];
        snprintf(h, sizeof h, "%08x", unsigned(v));
        return h;
    }

    String deviceId() {
        uint8_t mac[6] = {};
        esp_efuse_mac_get_default(mac);
        char seed[40];
        snprintf(seed, sizeof seed, "TinyLaser:%02X%02X%02X%02X%02X%02X", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
        unsigned char d[32];
        mbedtls_sha256((const unsigned char*)seed, strlen(seed), d, 0);
        String s;
        for (auto b : d) {
            char h[3];
            snprintf(h, sizeof h, "%02x", b);
            s += h;
        }
        return s;
    }

    String runningElf() {  // first 16 hex of this build's firmware.elf SHA-256
        char e[17] = {};
        esp_app_get_elf_sha256(e, sizeof e);
        return e;
    }

    void readBoot() {
        esp_reset_reason_t rr = esp_reset_reason();
        const char*        r  = reasonName(rr);
        Preferences        p;
        if (r && p.begin(NS, false)) {
            p.putString("crPend", r);
            // The panic handler (a panic or a watchdog, not a brownout) also kept the PC and backtrace in RTC
            // memory (FluidNC esp32/coredump.c, $BS). Copied with the reason, as the ELF coredump is not
            // always there. RTC memory outlives a restart, so it is read only on the boot right after it.
            backtrace_t b       = {};
            bool        handler = rr == ESP_RST_PANIC || rr == ESP_RST_INT_WDT || rr == ESP_RST_TASK_WDT || rr == ESP_RST_WDT;
            if (!(handler && backtrace_get(&b))) {
                b = {};
            }
            String s;
            // Kept raw (window bits on top, the return address after the call): made into the call site the
            // panic print shows, 0x800d601b -> 0x400d6018.
            for (size_t i = 0; i < b.num_addresses && i < 8; i++) {
                uint32_t a = b.addresses[i];
                if (a & 0x80000000) {
                    a = (a & 0x3fffffff) | 0x40000000;
                }
                s += (i ? " " : "") + hex32(a - 3);
            }
            p.putULong("crPc", b.pc);
            p.putULong("crCause", b.exccause);
            p.putULong("crVaddr", b.excvaddr);
            p.putString("crBt", s);
            p.end();
        }
        if (p.begin(NS, true)) {
            reason  = p.getString("crPend", "");
            pc      = p.getULong("crPc", 0);
            cause   = p.getULong("crCause", 0);
            vaddr   = p.getULong("crVaddr", 0);
            bt      = p.getString("crBt", "");
            enabled = p.getBool("on", true);
            p.end();
        }
#if CONFIG_ESP_COREDUMP_ENABLE_TO_FLASH && CONFIG_ESP_COREDUMP_DATA_FORMAT_ELF
        // A panic left an ELF coredump in flash: its PC, backtrace and the build that crashed. It stays there
        // until the report is out (then erased), so it can wait for a boot with Wi-Fi.
        if (esp_core_dump_image_check() == ESP_OK) {
            auto* sum = (esp_core_dump_summary_t*)malloc(sizeof(esp_core_dump_summary_t));
            if (sum) {
                if (esp_core_dump_get_summary(sum) == ESP_OK) {
                    coredump = true;
                    pc       = sum->exc_pc;
                    cause    = sum->ex_info.exc_cause;
                    vaddr    = sum->ex_info.exc_vaddr;
                    excTask  = String(sum->exc_task).substring(0, 15);
                    bt       = "";
                    for (uint32_t i = 0; i < sum->exc_bt_info.depth && i < 8; i++) {
                        bt += (i ? " " : "") + hex32(sum->exc_bt_info.bt[i]);
                    }
                    for (const char* c = (const char*)sum->app_elf_sha256; *c && elf.length() < 16; c++) {
                        if (isxdigit((unsigned char)*c)) {
                            elf += char(tolower((unsigned char)*c));
                        }
                    }
                    if (reason.isEmpty()) {
                        reason = "crash (panic)";  // a coredump from a boot whose reason was not kept
                    }
                }
                free(sum);
            }
        }
#endif
    }

    int post(const char* url, const String& body) {
        WiFiClientSecure client;
        client.setInsecure();  // anonymous counters, nothing secret is sent or received
        HTTPClient http;
        if (!http.begin(client, url)) {
            return -1;
        }
        http.setTimeout(8000);
        http.addHeader("Content-Type", "application/json");
        int code = http.POST(body);
        http.end();
        return code;
    }

    bool installPing(const String& id) {
        Preferences p;
        String      sent;
        if (p.begin(NS, true)) {
            sent = p.getString("pingVer", "");
            p.end();
        }
        if (sent == TINYLASER_VERSION) {
            return true;
        }
        String body = String("{\"device\":\"tinylaser\",\"id\":\"") + id + "\",\"version\":\"" + TINYLASER_VERSION +
                      "\",\"hours\":" + String(Stats::laserSeconds() / 3600.0, 1) + "}";
        int code = post(STATS_URL, body);
        if (code < 200 || code >= 300) {
            return false;
        }
        if (p.begin(NS, false)) {
            p.putString("pingVer", TINYLASER_VERSION);
            p.end();
        }
        log_info("Telemetry: install ping sent");
        return true;
    }

    bool crashReport(const String& id) {
        if (reason.isEmpty()) {
            return true;
        }
        String body = String("{\"device\":\"tinylaser\",\"id\":\"") + id + "\",\"version\":\"" + TINYLASER_VERSION +
                      "\",\"reason\":\"" + reason + "\",\"task\":\"" + excTask + "\",\"pc\":\"" + hex32(pc) +
                      "\",\"cause\":" + String(cause) + ",\"vaddr\":\"" + hex32(vaddr) + "\",\"bt\":\"" + bt +
                      "\",\"elf\":\"" + elf + "\",\"run\":\"" + runningElf() + "\"}";
        int code = post(CRASH_URL, body);
        if (code == 429) {
            return false;  // the collector's one-a-minute gate: try again later
        }
        if (code < 200 || code >= 500) {
            return false;
        }
        // Sent (or refused for good, 4xx): do not send this crash again.
        Preferences p;
        if (p.begin(NS, false)) {
            for (const char* k : { "crPend", "crPc", "crCause", "crVaddr", "crBt" }) {
                p.remove(k);
            }
            p.end();
        }
#if CONFIG_ESP_COREDUMP_ENABLE_TO_FLASH && CONFIG_ESP_COREDUMP_DATA_FORMAT_ELF
        if (coredump) {
            esp_core_dump_image_erase();
        }
#endif
        reason = "";
        log_info("Telemetry: crash report sent (" << code << ")");
        return true;
    }

    // Online through the home Wi-Fi (its own access point has no internet), the machine idle and enough
    // memory for TLS: a flash write (NVS, coredump erase) while the steppers run can panic the ESP32.
    // ConfigAlarm counts as idle: after a panic FluidNC skips config.yaml and boots the built-in default
    // config into ConfigAlarm, and that is the boot that has the crash to report.
    bool ready() {
        return enabled && (WiFi.getMode() & WIFI_MODE_STA) && WiFi.status() == WL_CONNECTED && !Job::active() &&
               (state_is(State::Idle) || state_is(State::Alarm) || state_is(State::ConfigAlarm)) && !inMotionState() &&
               heap_caps_get_largest_free_block(MALLOC_CAP_8BIT) > 40000;
    }

    void run(void*) {
        String id   = deviceId();
        bool   ping = false, crash = false;
        while (!(ping && crash)) {
            vTaskDelay(pdMS_TO_TICKS(15000));
            if (!ready()) {
                continue;
            }
            if (!crash) {
                crash = crashReport(id);
            }
            // The install ping waits for a boot with config.yaml: in ConfigAlarm Stats has not read the laser hours.
            if (!ping && ready() && !state_is(State::ConfigAlarm)) {
                ping = installPing(id);
            }
        }
        vTaskDelete(nullptr);
    }

    Error enableCmd(const char* value, AuthenticationLevel, Channel& out) {
        if (value && *value) {
            bool on = !(value[0] == '0' || !strcasecmp(value, "off") || !strcasecmp(value, "false"));
            if (!(state_is(State::Idle) || state_is(State::Alarm)) || inMotionState()) {
                log_msg_to(out, "Telemetry: error=busy, try when the engraver stands");
                return Error::Ok;
            }
            Preferences p;
            if (p.begin(NS, false)) {
                p.putBool("on", on);
                p.end();
            }
            enabled = on;
        }
        log_msg_to(out, "Telemetry: " << (enabled ? "on" : "off"));
        return Error::Ok;
    }
}

void Telemetry::init() {
    readBoot();
    new ReportCommand("TE", "Telemetry/Enable", enableCmd, anyState);
    xTaskCreatePinnedToCore(run, "telemetry", 10240, nullptr, 1, nullptr, 0);
}

namespace {
    // A module FluidNC always creates, with or without config.yaml (unlike the tilt section, which a panic
    // boot does not load), so a crash is read and reported on the boot right after it.
    class TelemetryModule : public Module {
    public:
        TelemetryModule(const char* name) : Module(name) {}
        void init() override { Telemetry::init(); }
    };
    ModuleFactory::InstanceBuilder<TelemetryModule> registration("telemetry", true);
}
