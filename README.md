# TinyLaser

Open-source firmware for the Hanboost T1 and T1 Pro laser engraver, built on [FluidNC](https://github.com/bdring/FluidNC).

TinyLaser is an independent project by TinyOwl and is not affiliated with or endorsed by Hanboost.
Hanboost and T1 are trademarks of their respective owners.

![TinyLaser: the whole app lives inside the laser - features, the web page and the T1 Pro on the alignment tray](docs/img/tinylaser-card.png)

🧪 **[Live demo](https://slibbinas.github.io/TinyLaser/demo/)** - the real TinyLaser web page driving a pretend engraver:
home it, frame and run a job, turn a photo into a job, draw, move the head by hand. Nothing to install, no engraver needed.

## What it looks like

The engraver serves this page itself: open it in any browser on a phone, a tablet or a computer.

| Control | Image |
|---|---|
| ![Control: the job on the 55 x 55 mm area, pass 1 of 3, material and passes](docs/img/control.png) | ![Image: a picture turned into a job, with text under it and the editing tools](docs/img/image.png) |
| **Files** | **Statistics** |
| ![Files on the TF card](docs/img/files.png) | ![Statistics: jobs, laser time, Wi-Fi](docs/img/statistics.png) |

<details><summary>Settings: Wi-Fi, materials, firmware updates, backup</summary>

![Settings](docs/img/settings.png)

</details>

> ⚠️ **Tested on one board only: THMG L1 MINI V1.3** (printed on the board; the stock firmware V1.0.6 also names it on start: `Board:THMG L1 MINI V1.3`).
> Hanboost has also published a beta firmware for an earlier board, **V1.0**, where the laser sits on another pin (GPIO32 instead of GPIO22).
> On a V1.0 board TinyLaser would move the head but not control the laser, and could keep it on at low power. If yours is not V1.3, do not install TinyLaser yet
> and tell us at https://tinymakerwifi.com/feedback/?device=tinylaser.

**The web flasher** backs up the original firmware first, then installs TinyLaser over USB from Chrome or Edge -
[flash.tinyowllabs.com/tinylaser](https://flash.tinyowllabs.com/tinylaser). Connect both USB-C cables:
lower = power, upper = data. Later updates come over Wi-Fi.

![The TinyLaser web flasher](docs/img/flasher.png)

A power x speed test grid burnt on 3 mm birch plywood with a T1 Pro:

<img src="docs/img/calibration-grid.jpg" alt="Power x speed test grid on 3 mm birch plywood" width="360">

## Status

Ready to use, on the way to 1.0. The stable release is on the [Releases page](https://github.com/slibbinas/TinyLaser/releases/latest);
an engraver on TinyLaser updates over Wi-Fi from there (Settings -> Firmware). Back up the original firmware with the
flasher before the first install: that copy is the only way back.

**New features are frozen until 1.0** - now it is about finding and fixing bugs. If you miss something important, ask:
a feature many people need can still get in. [Report a problem or an idea](https://tinymakerwifi.com/feedback/?device=tinylaser)

## What it does

- Join your home Wi-Fi, and fall back to its own access point when it can't.
- Run from a web page in any browser, with no app to install.
- Stop and turn the laser off if the engraver tilts more than 15° while moving or with the laser on.
  If the motion sensor does not answer, it will not move or fire the laser.
- Material profiles, and test patterns to find the right power and speed for your own material.
- Frame the job at 1 %, or move the head by hand on the picture - with Test fire the beam shows where the job goes.
- Repeat the last job on the next piece with one button; the engraver remembers it and the pieces are counted.
- Run a file several times in a row (passes) for cutting; the engraver runs them by itself.
- Made for the alignment tray: a free 3D printed tray with pin holes every 10 mm, calibrated in Control - [MakerWorld](https://makerworld.com/en/models/3828163).
- Turn a photo or an SVG into a job right in the browser.
- Edit the picture there too: rotate, flip, crop, draw, add text in several lines and fonts.
- Updates over Wi-Fi, with a stable and a beta channel.
- Burn progress on the Chrome toolbar with the [TinyLaser status](https://chromewebstore.google.com/detail/tinylaser-status/cifbijephjfmnejcanchkceefndpejpf) extension.

## Links

- Live demo: https://slibbinas.github.io/TinyLaser/demo/
- Product page: https://tinyowllabs.com/tinylaser/
- Alignment tray (free 3D print): https://makerworld.com/en/models/3828163
- Magnetic platform for the tray (paid 3D model): https://www.printables.com/model/1961999
- Firmware flasher (backup, install, restore the original): https://flash.tinyowllabs.com/tinylaser
- User manual: https://slibbinas.github.io/TinyLaser/manual/
- Quick start, one printable page with pictures: https://slibbinas.github.io/TinyLaser/quickstart/
- Chrome extension (status on the toolbar): https://chromewebstore.google.com/detail/tinylaser-status/cifbijephjfmnejcanchkceefndpejpf
- Problems and ideas: https://tinymakerwifi.com/feedback/?device=tinylaser

## What is ours

TinyLaser is a fork of FluidNC. The T1-specific parts live in [`t1/`](t1/):

- `t1/t1.ini` - build environment `t1` (ESP32, 8 MB flash)
- `t1/data/config.yaml` - machine setup: pins, axes, homing, laser
- `t1/modules/TiltSensor.*` - tilt protection (LIS2DH12 or LIS2DW12 accelerometer)

Build with [PlatformIO](https://platformio.org/):

```
pio run -e t1                   # firmware
pio run -e t1 -t buildfs        # file system with config.yaml
pio run -e t1 -t build_merged   # one 8 MB image to write from 0x0
```

Everything else is FluidNC. For FluidNC itself, its config file and commands, see the [FluidNC wiki](http://wiki.fluidnc.com).

## Safety

A diode laser engraver like the T1 is a Class 4 laser. It can start fires and damage your eyes and skin, including
from reflected light. Wear laser safety glasses for its wavelength, never leave it running alone, and use this
firmware at your own risk.

## Credits and license

[FluidNC](https://github.com/bdring/FluidNC) is by Bart Dring and contributors, the next generation of
[Grbl_ESP32](https://github.com/bdring/Grbl_Esp32). The original [Grbl](https://github.com/gnea/grbl) is by
Sungeon (Sonny) Jeon. The Wi-Fi and Web UI are based on [ESP3D-WEBUI](https://github.com/luc-github/ESP3D-WEBUI).

TinyLaser is licensed under GPL-3.0, like FluidNC. See [LICENSE](LICENSE).
