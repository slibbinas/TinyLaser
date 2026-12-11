// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

// Recent messages of every channel - see LogRing.h.

#include "LogRing.h"

#include "Logging.h"
#include "Settings.h"

#include <Arduino.h>
#include <deque>
#include <mutex>
#include <string>

namespace {
    constexpr size_t KEEP_BYTES = 4096;

    std::deque<std::string> lines;
    size_t                  bytes = 0;
    std::mutex              lock;  // not a critical section: the lines are copied, which allocates

    Error show(const char*, AuthenticationLevel, Channel& out) {
        std::deque<std::string> copy;
        {
            std::lock_guard<std::mutex> g(lock);
            copy = lines;
        }
        for (const auto& l : copy) {
            log_msg_to(out, "Log: " << l.c_str());
        }
        return Error::Ok;
    }
}

// From LogStream (FluidNC/src/Logging.cpp): messages with a level, and the ALARM lines.
void t1_log_line(MsgLevel level, const std::string& line) {
    if (line.empty() || (level == MsgLevelNone && line.rfind("ALARM", 0) != 0)) {
        return;
    }
    char stamp[16];
    snprintf(stamp, sizeof stamp, "%.1f ", millis() / 1000.0);
    std::string rec = stamp + line;
    std::unique_lock<std::mutex> g(lock, std::try_to_lock);
    if (!g.owns_lock()) {
        return;  // a message logged while $Log/Show copies: skipped rather than waited for
    }
    lines.push_back(std::move(rec));
    bytes += lines.back().size();
    while (bytes > KEEP_BYTES && !lines.empty()) {
        bytes -= lines.front().size();
        lines.pop_front();
    }
}

void LogRing::init() {
    new ReportCommand("LG", "Log/Show", show, anyState);
}
