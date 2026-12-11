// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    Lifetime counters for the Statistics page, kept in NVS (namespace "tlstats"):
    run time (machine in Cycle), laser-on time (Cycle with the laser on), jobs started from a file
    and their total time, power-ons.  $Stats/Show (alias $ST) reports them together with uptime,
    reset reason, Wi-Fi signal and free memory, one "[MSG:Stats: key=value]" line each.
    Counted once a second from the main loop; saved at most once a minute and when a job ends.
*/

#pragma once

#include <cstdint>

namespace Stats {
    void init();  // at start: loads the counters, counts the power-on, registers $Stats/Show
    void poll();  // main loop
    uint32_t laserSeconds();  // lifetime laser-on time, for the anonymous install ping (Telemetry)
}
