# TinyLaser status - Chrome extension

Engraver status on the Chrome toolbar, the sister of TinyMaker status. It reads once a minute and never moves the head,
fires the laser or changes a setting.

- **Icon badge:** `42%` while burning (orange), `II` paused, a tick after a burn has ended and `!!` after an alarm
  stopped it (both until the popup is opened), `!` when the engraver does not answer, `?` until the address is saved.
- **Popup:** state, file, progress, pass, time left with the end clock, last job, number of jobs, laser time, WiFi;
  **Open TinyLaser** (switches to an open TinyLaser tab, or opens one); **Refresh**.
- **Engraver address:** popup -> *Engraver address* (default `tinylaser.local`; the IP works too). **Save** asks Chrome
  for access to that one address only.
- **Notifications** (off by default): burn ended, stopped by an alarm, engraver stopped answering while burning.

## How it reads

While the head stands: `GET /command?plain=?` (and `$ST`, `$I` for an open popup). While it moves the firmware answers
503 to those, so one status report is taken over a WebSocket with `?independent_session=1` and the socket is closed. That
parameter matters: without it the engraver would close the connection of an open TinyLaser page in the same browser.

Time left is counted from the speed the extension has seen itself; the page's own estimate knows the file and is better.

## Install

From the Chrome Web Store: [TinyLaser status](https://chromewebstore.google.com/detail/tinylaser-status/cifbijephjfmnejcanchkceefndpejpf).
Then the puzzle icon on the toolbar -> pin **TinyLaser status**.

## Install by hand (development)

1. `chrome://extensions` -> switch on **Developer mode** (top right).
2. **Load unpacked** -> pick this folder (`t1/chrome`).
3. Puzzle icon on the toolbar -> pin **TinyLaser status**.

After changing the files: the reload arrow on the extension's card.

Package for the Chrome Web Store: `python t1/pack_chrome.py [out_dir]`.
