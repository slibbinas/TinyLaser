// Copyright (c) 2026 TinyLaser
// Use of this source code is governed by a GPLv3 license that can be found in the LICENSE file.

/*
    Beeps made by the X stepper motor (the T1 has no buzzer).

    The motor is stepped back and forth around its position at a fixed step
    rate, so it sounds a tone and ends where it started.  Beeps are queued
    from any task and played from the main loop only while the machine is
    Idle or in Alarm (never during a job or homing), with the laser off.
    Bench test 2026-12-08: 700 and 1000 mm/min (1250 and 1780 steps/s) were
    clearly audible, 300 mm/min was not.  A 0.11 mm swing was too weak to notice
    on the engraver (2026-12-10), so the swing is 0.5 mm.
*/

#pragma once

namespace Beeper {
    enum class Pattern { None, Short, Long, Double, Triple };  // Double lasts as long as Long

    void request(Pattern p);  // safe from any task; played in order, up to 8 waiting
    void poll();              // main loop only
    void play(Pattern p);     // now, blocking; for power-on, before anything else moves
    void bootCheck();         // at start: three short beeps when this firmware runs for the first time
}
