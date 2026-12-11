// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

// Firmware update from GitHub, signed by us - see SelfUpdate.h. Ported from TinyMakerWiFi src/Network.ino
// (otaSigOk, otaFetchManifest, otaVerifiedFlash).

#include <esp_heap_caps.h>
#include "SelfUpdate.h"
#include "update_pubkey.h"

#include "GCode.h"
#include "Logging.h"
#include "Protocol.h"
#include "Settings.h"
#include "State.h"
#include "System.h"

#include <Arduino.h>
#include <HTTPClient.h>
#include <Update.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <mbedtls/base64.h>
#include <mbedtls/pk.h>
#include <mbedtls/sha256.h>

void t1_update_started();  // Beeper: one short beep before the flash is written

namespace {
    // Everything we are willing to flash lives under this directory (gh-pages of slibbinas/TinyLaser).
    const char* const BASE = "https://slibbinas.github.io/TinyLaser/";

    volatile bool working = false;  // one check or install at a time

    // The same rule as the web upload: never rewrite the firmware while a job runs or the laser is on.
    bool machineFree() {
        return (state_is(State::Idle) || state_is(State::Alarm)) && !inMotionState() && gc_state.modal.spindle == SpindleState::Disable;
    }

    // "key":"value" from our own fixed-shape manifest (not a general JSON parser); spaces around ':' allowed.
    String field(const String& body, const char* key) {
        String pat = String("\"") + key + "\"";
        int    i   = body.indexOf(pat);
        if (i < 0) {
            return "";
        }
        i += pat.length();
        int n = body.length();
        while (i < n && (body[i] == ' ' || body[i] == '\t')) {
            i++;
        }
        if (i >= n || body[i] != ':') {
            return "";
        }
        i++;
        while (i < n && (body[i] == ' ' || body[i] == '\t')) {
            i++;
        }
        if (i >= n || body[i] != '"') {
            return "";
        }
        i++;
        int j = body.indexOf('"', i);
        return j < 0 ? "" : body.substring(i, j);
    }

    // ECDSA-P256 (DER, base64) over "tinylaser-fw-sig-v1\n<version>\n<sha256>" against UPDATE_PUBKEY_PEM.
    // The whole trust decision: everything the update does afterwards hangs off a true here.
    bool sigOk(const String& version, const String& sha, const String& sigB64) {
        String        msg = "tinylaser-fw-sig-v1\n" + version + "\n" + sha;
        unsigned char hash[32];
        mbedtls_sha256((const unsigned char*)msg.c_str(), msg.length(), hash, 0);
        unsigned char sig[80];  // a P-256 DER signature is at most 72 bytes
        size_t        sigLen = 0;
        if (mbedtls_base64_decode(sig, sizeof(sig), &sigLen, (const unsigned char*)sigB64.c_str(), sigB64.length()) != 0) {
            return false;
        }
        mbedtls_pk_context pk;
        mbedtls_pk_init(&pk);
        bool ok = false;
        if (mbedtls_pk_parse_public_key(&pk, (const unsigned char*)UPDATE_PUBKEY_PEM, strlen(UPDATE_PUBKEY_PEM) + 1) == 0) {
            ok = mbedtls_pk_verify(&pk, MBEDTLS_MD_SHA256, hash, 32, sig, sigLen) == 0;
        }
        mbedtls_pk_free(&pk);
        return ok;
    }

    // A small file from gh-pages. setInsecure on purpose (as in TinyMakerWiFi): the content is authenticated
    // by the signature, so GitHub's certificate authority does not have to be trusted.
    // Returns the HTTP status (200 with out filled), or a negative HTTPClient error when GitHub is not reached.
    int fetch(const String& url, String& out) {
        WiFiClientSecure client;
        client.setInsecure();
        HTTPClient https;
        https.setConnectTimeout(8000);
        https.setTimeout(8000);
        if (!https.begin(client, url)) {
            return -1;
        }
        int code = https.GET();
        if (code == HTTP_CODE_OK) {
            out = https.getString();
        }
        https.end();
        return code;
    }

    // A signed manifest: update.json / update-beta.json or firmware-X.Y.Z.json. False if missing or forged.
    bool manifest(const String& name, String& ver, String& sha, String& why) {
        String body;
        int    code = fetch(String(BASE) + name, body);
        if (code == HTTP_CODE_NOT_FOUND) {
            why = name == "update.json" ? "no stable release yet - try the Beta channel" : "not published: " + name;
            return false;
        }
        if (code != HTTP_CODE_OK) {
            why = code < 0 ? "cannot reach GitHub (" + HTTPClient::errorToString(code) + ", largest free block " +
                                     String(heap_caps_get_largest_free_block(MALLOC_CAP_8BIT)) + " B)"
                           : "GitHub answered " + String(code) + " for " + name;
            return false;
        }
        ver        = field(body, "version");
        sha        = field(body, "sha256");
        String sig = field(body, "sig");
        if (ver.length() == 0 || sha.length() != 64 || !sigOk(ver, sha, sig)) {
            why = name + " is not signed by TinyLaser";
            return false;
        }
        return true;
    }

    // -1 / 0 / 1 for X.Y.Z
    int cmpVer(const String& a, const String& b) {
        int x[3] = { 0, 0, 0 }, y[3] = { 0, 0, 0 };
        sscanf(a.c_str(), "%d.%d.%d", &x[0], &x[1], &x[2]);
        sscanf(b.c_str(), "%d.%d.%d", &y[0], &y[1], &y[2]);
        for (int i = 0; i < 3; i++) {
            if (x[i] != y[i]) {
                return x[i] < y[i] ? -1 : 1;
            }
        }
        return 0;
    }

    bool validVer(const String& v) {
        int a, b, c;
        char tail;
        return sscanf(v.c_str(), "%d.%d.%d%c", &a, &b, &c, &tail) == 3;
    }

    // Streams firmware-<ver>.bin into the update partition while hashing it; activates it only if the hash
    // is the signed one, then restarts. Aborts if the machine starts working meanwhile.
    void install(const String& ver, const String& sha) {
        String           url = String(BASE) + "firmware-" + ver + ".bin";
        WiFiClientSecure client;
        client.setInsecure();
        HTTPClient https;
        https.setConnectTimeout(15000);
        https.setTimeout(15000);
        if (!https.begin(client, url)) {
            log_info("FW: error=cannot connect");
            return;
        }
        int code = https.GET();
        int len  = https.getSize();
        if (code != HTTP_CODE_OK || len <= 0) {
            https.end();
            log_info("FW: error=download HTTP " << code);
            return;
        }
        if (Update.isRunning()) {
            Update.abort();
        }
        if (!Update.begin(len)) {
            https.end();
            log_info("FW: error=no space for " << len << " bytes");
            return;
        }
        t1_update_started();
        log_info("FW: progress=0 version=" << ver.c_str());

        mbedtls_sha256_context sh;
        mbedtls_sha256_init(&sh);
        mbedtls_sha256_starts(&sh, 0);
        WiFiClient*   stream    = https.getStreamPtr();
        static uint8_t buf[1024];
        int           remaining = len, shown = 0;
        String        why;
        uint32_t      lastData = millis();
        while (remaining > 0 && (https.connected() || stream->available())) {
            if (!machineFree()) {
                why = "the engraver started working";
                break;
            }
            size_t avail = stream->available();
            if (avail) {
                int n = stream->readBytes(buf, avail > sizeof(buf) ? sizeof(buf) : avail);
                if (n <= 0) {
                    why = "download error";
                    break;
                }
                mbedtls_sha256_update(&sh, buf, n);
                if (Update.write(buf, n) != (size_t)n) {
                    why = "flash write failed";
                    break;
                }
                remaining -= n;
                lastData = millis();
                int pct  = int(int64_t(len - remaining) * 100 / len);
                if (pct >= shown + 10) {
                    shown = pct - pct % 10;
                    log_info("FW: progress=" << shown);
                }
            } else {
                if (millis() - lastData > 15000) {
                    why = "download stalled";
                    break;
                }
                delay(1);
            }
        }
        unsigned char dig[32];
        mbedtls_sha256_finish(&sh, dig);
        mbedtls_sha256_free(&sh);
        https.end();
        char hex[65];
        for (int i = 0; i < 32; i++) {
            sprintf(hex + i * 2, "%02x", dig[i]);
        }
        hex[64] = 0;
        // the image is written but not active: anything off and it is never booted
        if (why.length() == 0 && remaining != 0) {
            why = "download cut short";
        }
        if (why.length() == 0 && !sha.equalsIgnoreCase(hex)) {
            why = "checksum is not the signed one";
        }
        if (why.length()) {
            Update.abort();
            log_info("FW: error=" << why.c_str());
            return;
        }
        if (!Update.end(true)) {
            log_info("FW: error=" << Update.errorString());
            return;
        }
        log_info("FW: progress=100 installed - restarting");
        delay(800);
        ESP.restart();
    }

    struct Job {
        bool   install;
        String what;  // stable | beta | X.Y.Z
    };

    void task(void* arg) {
        Job* j = static_cast<Job*>(arg);
        String ver, sha, why;
        bool   ok;
        if (validVer(j->what)) {
            ok = manifest("firmware-" + j->what + ".json", ver, sha, why);
            if (ok && ver != j->what) {
                ok  = false;
                why = "manifest is for another version";
            }
        } else {
            ok = manifest(j->what == "beta" ? "update-beta.json" : "update.json", ver, sha, why);
        }
        if (!ok) {
            log_info("FW: error=" << why.c_str());
        } else if (!j->install) {
            int c = cmpVer(ver, TINYLASER_VERSION);
            log_info("FW: check installed=" << TINYLASER_VERSION << " latest=" << ver.c_str() << " channel=" << j->what.c_str()
                                             << " state=" << (c > 0 ? "newer" : "current"));
        } else if (!machineFree()) {
            log_info("FW: error=the engraver is working");
        } else {
            install(ver, sha);  // restarts on success
        }
        delete j;
        working = false;
        vTaskDelete(nullptr);
    }

    Error start(const char* value, Channel& out, bool doInstall) {
        String what = value ? String(value) : String("stable");
        what.trim();
        if (what.length() == 0) {
            what = "stable";
        }
        if (what != "stable" && what != "beta" && !validVer(what)) {
            log_msg_to(out, "FW: error=use stable, beta or X.Y.Z");
            return Error::InvalidValue;
        }
        if (WiFi.status() != WL_CONNECTED) {
            log_msg_to(out, "FW: error=no internet - the engraver is on its own network");
            return Error::Ok;
        }
        if (doInstall && !machineFree()) {
            log_msg_to(out, "FW: error=the engraver is working");
            return Error::Ok;
        }
        if (working) {
            log_msg_to(out, "FW: error=an update check is already running");
            return Error::Ok;
        }
        working = true;
        // TLS needs a deep stack; the task keeps the main loop (status, motion, web page) running meanwhile
        if (xTaskCreatePinnedToCore(task, "fwupdate", 12288, new Job { doInstall, what }, 1, nullptr, 0) != pdPASS) {
            working = false;
            log_msg_to(out, "FW: error=no memory for the update task");
        }
        return Error::Ok;
    }

    Error check(const char* value, AuthenticationLevel, Channel& out) { return start(value, out, false); }
    Error installCmd(const char* value, AuthenticationLevel, Channel& out) { return start(value, out, true); }
}

void SelfUpdate::init() {
    new ReportCommand("FC", "FW/Check", check, anyState);
    new ReportCommand("FI", "FW/Install", installCmd, anyState);
}
