# TinyLaser changelog

Firmware for the Hanboost T1 / T1 Pro, built on FluidNC 4.1.1. Release tool: `t1/release.py`.

## 0.1.0

First test build. Not published yet.

- Runs on the T1 Pro: laser on gpio.22 (M5 switches it off), homing, limits, tilt stop at 15°, TF card.
- Own Wi-Fi network `TinyLaser-XXXX` or your home network, reachable at `tinylaser.local`.
  Pick it by tilting the engraver at power-on; lying on the front at power-on erases all settings.
  Beeps by the X motor: two long - own network, one long - home network, two short - connected.
- Updates over Wi-Fi (`/updatefw`), refused while a job runs.
- Web page built into the firmware: Control (home, move, frame, test fire), Files (TF card, preview, start),
  New from image (threshold, dots, lines, grey, halftone, text under the picture), Job (progress, pause, stop,
  recent jobs), Settings (Wi-Fi, power-on pose, materials, firmware update, theme).
