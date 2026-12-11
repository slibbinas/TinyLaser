// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    The recent engraver messages of every channel in one place. FluidNC sends an error about a line only to the
    channel that sent it (a job started from the web page reports "Bad GCode" to that page alone), so telnet and
    the other browsers never see it. Every message with a level, and every ALARM line, is kept here as well:
    the newest ~4 KB, each with the seconds since power-on.

    $Log/Show (alias $LG)     [MSG:Log: 123.4 [MSG:ERR: ...]] one line each, oldest first
    It also answers over HTTP: /command?plain=%24LG
*/

#pragma once

namespace LogRing {
    void init();  // registers $Log/Show
}
