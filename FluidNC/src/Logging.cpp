// Copyright (c) 2021 -  Stefan de Bruijn
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

#include "Config.h"
#include "Protocol.h"
#include "Serial.h"
#include "SettingsDefinitions.h"
#include "Channel.h"

const EnumItem messageLevels2[] = { { MsgLevelNone, "None" }, { MsgLevelError, "Error" }, { MsgLevelWarning, "Warn" },
                                    { MsgLevelInfo, "Info" }, { MsgLevelDebug, "Debug" }, { MsgLevelVerbose, "Verbose" },
                                    EnumItem(MsgLevelNone) };

bool atMsgLevel(MsgLevel level) {
    return message_level == nullptr || message_level->get() >= level;
}

LogStream::LogStream(Channel& channel, MsgLevel level) : _channel(channel), _level(level) {
    _line = new std::string();
}

LogStream::LogStream(Channel& channel, MsgLevel level, const char* name) : LogStream(channel, level) {
    print(name);
}

LogStream::LogStream(Channel& channel, const char* name) : LogStream(channel, MsgLevelNone, name) {}
LogStream::LogStream(MsgLevel level, const char* name) : LogStream(allChannels, level, name) {}

size_t LogStream::write(uint8_t c) {
    *_line += (char)c;
    return 1;
}

// TinyLaser keeps the recent messages of every channel for $Log/Show (t1/modules/LogRing.cpp); a no-op otherwise.
__attribute__((weak)) void t1_log_line(MsgLevel level, const std::string& line) {}

LogStream::~LogStream() {
    if ((*_line).length() && (*_line)[0] == '[') {
        *_line += ']';
    }
    t1_log_line(_level, *_line);
    _channel.sendLine(_level, _line);
}
