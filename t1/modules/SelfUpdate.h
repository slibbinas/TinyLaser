// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    Firmware update from GitHub, as in TinyMakerWiFi 0.18: the engraver installs only what our own
    signature vouches for, not what a TLS certificate does.

    t1/release.py signs a small manifest {"version","sha256","sig"} with the TinyLaser private key and
    publishes it with the firmware on gh-pages (https://slibbinas.github.io/TinyLaser/):
      update.json, update-beta.json   newest stable / newest of any kind (beta channel)
      firmware-X.Y.Z.json + .bin      every version still offered (versions.txt lists them)
    The engraver carries the public key (update_pubkey.h). It verifies the ECDSA-P256 signature over
    "tinylaser-fw-sig-v1\n<version>\n<sha256>", streams firmware-<version>.bin into the update partition
    while hashing it, and activates the image only if the hash is the signed one. The download URL is
    built here from the version, never taken from the manifest.

    $FW/Check=stable|beta          [MSG:INFO: FW: check installed=0.1.0 latest=0.1.1 state=newer|current]
    $FW/Install=stable|beta|X.Y.Z  [MSG:INFO: FW: progress=NN] ..., then the engraver restarts
    Failures: [MSG:INFO: FW: error=<why>]. Both run in their own task; refused while a job runs.
*/

#pragma once

namespace SelfUpdate {
    void init();  // at start: registers $FW/Check and $FW/Install
}
