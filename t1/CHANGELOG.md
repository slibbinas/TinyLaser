# TinyLaser changelog

Firmware for the Hanboost T1 / T1 Pro, built on FluidNC 4.1.1. Release tool: `t1/release.py`.

## 0.1.0

First test build. Not published yet.

- Runs on the T1 Pro: laser on gpio.22 (M5 switches it off), homing, limits, tilt stop at 15°, TF card.
- Own Wi-Fi network `TinyLaser-XXXX` or your home network, reachable at `tinylaser.local`.
  Pick it by tilting the engraver at power-on; lying on the front at power-on erases all settings.
  Beeps by the X motor, the same when the network is picked by tilting and when it is up: one long -
  own access point, two - home network.
- Updates over Wi-Fi (`/updatefw`), refused while a job runs. One short beep when the upload starts, three short
  beeps at the first start of a new firmware. An upload that broke off no longer blocks the next one.
- Web page built into the firmware: Control (home, move, frame, test fire), Files (TF card, preview, start),
  New from image (threshold, dots, lines, grey, halftone, text under the picture), Job (progress, pause, stop,
  recent jobs), Settings (Wi-Fi, power-on pose, materials, firmware update, theme).
- Moves stop at the edge of the 55 mm field (soft limits); the Edge step goes straight to 0 or 55 mm.
- After a limit switch or tilt stop one press of Home resets the engraver and homes it; Reset alone
  clears the stop without moving. The alarm stays shown after a reload, and presses made while the
  engraver does not answer are dropped, not run later.
- In the file window Frame and Start home first when the engraver is not homed ("⌂ Home + Start").
- The Job picture darkens up to the head, not up to the part of the file already read. The head is
  drawn also on the way to the job and back home: a filled dot with the laser on, a ring with it off.
- Blue 450 nm beam in the page icon.
