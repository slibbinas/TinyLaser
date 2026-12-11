// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    Anonymous install count and crash reports, as in TinyMakerWiFi (statsPingMaybe, crashPingMaybe) and to
    the same collectors, marked "device":"tinylaser" so they are kept apart from the TinyMaker printers:
      install ping  POST https://tinymaker-stats.slibbinas.workers.dev/ping
                    {"device","id","version","hours"} - once per firmware version, the first time it is online
      crash report  POST https://tinymakerwifi.com/crash
                    {"device","id","version","reason", coredump: "task","pc","cause","vaddr","bt","elf", "run"}
                    - after a panic, a watchdog or a brownout; kept in NVS (and the coredump in flash) until sent
    id is a SHA-256 of "TinyLaser:" + the factory MAC: no name, network, IP or job data leaves the engraver.
    Both wait for the home Wi-Fi and an idle machine, and run in their own task (TLS needs a deep stack).

    $Telemetry/Enable (alias $TE)       [MSG:INFO: Telemetry: on|off]
    $Telemetry/Enable=0|1               switch it off or on (NVS "tltele"), on by default
*/

#pragma once

namespace Telemetry {
    void init();  // at start: reads the reset reason and any coredump, registers $Telemetry/Enable, starts the task
}
