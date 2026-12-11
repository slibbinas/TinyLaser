// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

// Signed firmware updates - see SelfUpdate.h. The signature check is ported from TinyMakerWiFi
// src/Network.ino (otaSigOk); the download moved to the web page.

#include "SelfUpdate.h"
#include "update_pubkey.h"

#include "Logging.h"
#include "Settings.h"

#include <Arduino.h>
#include <mbedtls/base64.h>
#include <mbedtls/pk.h>
#include <mbedtls/sha256.h>

namespace {
    // the signed version the next upload has to be, until expectUntil (millis); empty: nothing expected
    String                  expectVer, expectSha;
    uint32_t                expectUntil = 0;
    bool                    hashing     = false;
    mbedtls_sha256_context  ctx;

    bool expecting() { return expectSha.length() == 64 && int32_t(expectUntil - millis()) > 0; }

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

    bool validVer(const String& v) {
        int a, b, c;
        char tail;
        return sscanf(v.c_str(), "%d.%d.%d%c", &a, &b, &c, &tail) == 3;
    }

    // $FW/Expect=<version>,<sha256>,<sig>
    Error expect(const char* value, AuthenticationLevel, Channel& out) {
        String v = value ? String(value) : String();
        int    a = v.indexOf(','), b = a < 0 ? -1 : v.indexOf(',', a + 1);
        if (b < 0) {
            log_msg_to(out, "FW: error=use $FW/Expect=<version>,<sha256>,<signature>");
            return Error::InvalidValue;
        }
        String ver = v.substring(0, a), sha = v.substring(a + 1, b), sig = v.substring(b + 1);
        ver.trim();
        sha.trim();
        sig.trim();
        sha.toLowerCase();
        if (!validVer(ver) || sha.length() != 64 || !sigOk(ver, sha, sig)) {
            expectSha = "";
            log_msg_to(out, "FW: error=the release is not signed by TinyLaser");
            return Error::Ok;
        }
        expectVer   = ver;
        expectSha   = sha;
        expectUntil = millis() + 10 * 60 * 1000;
        log_msg_to(out, "FW: expect ok version=" << ver.c_str());
        return Error::Ok;
    }
}

void t1_ota_begin() {
    hashing = expecting();
    if (hashing) {
        mbedtls_sha256_init(&ctx);
        mbedtls_sha256_starts(&ctx, 0);
    }
}

void t1_ota_data(const uint8_t* data, size_t len) {
    if (hashing) {
        mbedtls_sha256_update(&ctx, data, len);
    }
}

bool t1_ota_ok() {
    if (!hashing) {
        return true;  // nothing expected: a file chosen by hand
    }
    hashing = false;
    unsigned char hash[32];
    mbedtls_sha256_finish(&ctx, hash);
    mbedtls_sha256_free(&ctx);
    char hex[65];
    for (int i = 0; i < 32; i++) {
        sprintf(hex + 2 * i, "%02x", hash[i]);
    }
    bool ok   = expectSha.equalsIgnoreCase(hex);
    expectSha = "";  // one upload per signature
    if (ok) {
        log_info("FW: installed version=" << expectVer.c_str() << ", signature and hash checked");
    } else {
        log_info("FW: error=the downloaded firmware does not match the signed " << expectVer.c_str());
    }
    return ok;
}

void SelfUpdate::init() {
    new ReportCommand("FE", "FW/Expect", expect, anyState);
}
