// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    Firmware update from GitHub, signed by us (as TinyMakerWiFi 0.18 signs its releases).
    t1/release.py signs a small manifest {"version","sha256","sig"} with the TinyLaser private key and
    publishes it with the firmware on gh-pages (https://slibbinas.github.io/TinyLaser/):
      update.json, update-beta.json   newest stable / newest of any kind (beta channel)
      firmware-X.Y.Z.json + .bin      every version still offered (versions.txt lists them)

    The web page does the downloading: the browser reads the manifest and the .bin from GitHub (the engraver
    itself ran out of memory for a TLS connection after a while, 2026-12-11). Trust stays on the engraver:
      $FW/Expect=<version>,<sha256>,<sig>   checks the ECDSA-P256 signature over
                                            "tinylaser-fw-sig-v1\n<version>\n<sha256>" against update_pubkey.h,
                                            answers [MSG:INFO: FW: expect ok version=X.Y.Z] or FW: error=<why>
    then the page uploads the .bin to /updatefw as usual. While a signed version is expected (10 minutes,
    one upload), the upload is hashed and the image is activated only if its SHA-256 is the signed one.
    An upload with nothing expected (Settings -> Update from file) works as before.
*/

#pragma once

#include <cstddef>
#include <cstdint>

namespace SelfUpdate {
    void init();  // at start: registers $FW/Expect
}

// called by the web upload (FluidNC WebUIServer.cpp) - weak no-ops there when this module is not linked
void t1_ota_begin();
void t1_ota_data(const uint8_t* data, size_t len);
bool t1_ota_ok();  // false: a signed version was expected and this is not it
