# TinyLaser changelog

Firmware for the Hanboost T1 / T1 Pro, built on FluidNC 4.1.1. Release tool: `t1/release.py`.

## 0.1.22

Basic picture editing, right in the Image tab: flip, crop and add text without opening another program first.

- Flip: mirror the picture left - right or top - bottom, for stamps and for burning from the back. What is drawn on it and
  the text under it are mirrored too.
- Crop: drag the frame and keep only the part you need. It stays in its place and at its size; Whole picture or Undo
  brings the rest back. Not for cutting, which follows the lines of an SVG.
- Text: a step of its own, with several lines, four fonts and alignment. T in the drawing tools puts the same kind of text
  anywhere on the picture. Edit picture brings the text back as it was, with its height.

## 0.1.21

- Control: after Stop, Repeat (or Home + Repeat) is ready also when the page was opened or reloaded while the job was
  running. Before, Start stayed grey until a file was chosen again in Files.

## 0.1.20

- Crash reports from the engraver now reach the list. After a crash the engraver starts without its config.yaml (FluidNC does so to
  avoid a restart loop), and on that start the report was not sent; the next start was a normal one, so the crash was
  lost. Now it is sent on the start right after the crash, with the place in the firmware where it happened.

## 0.1.19

- Image: Rotate 90° in the tools on the picture turns it a quarter clockwise, with what is drawn on it and the lines of an
  SVG for Cut. The middle and the scale stay; a picture that would not fit the field is made smaller.
- Image: the pen button stands first, in line with the drawing buttons it opens; Snap and Measure follow at the same height as
  in Control, then Size and place and Rotate 90°. The free-hand pen has a sign of its own.
- Image: the drawing bar hides when you start to draw; the pen button stays orange and brings it back. Its tools are
  loose buttons of one height under the numbers of the ruler, Fill is one of them.
- Image: Size and place and Rotate 90° are off while there is nothing on the field.

## 0.1.18

- Image: a picture as wide as the field (55 mm) no longer stops with a limit alarm on X. The head ran up 1 mm beside
  each line, so past the field; now the run-up ends at the edge of the field.
- Control checks every move of a file against the 55 mm field, not only the burnt lines, and says so before Start.
- Wi-Fi: a password or network name with ! ? ~ % or letters outside English (á, š) is saved right. Before, these signs
  got lost on the way, and the engraver could not join the home network and came back as its own.
- After Clear alarm ($X) no job runs before Home, wherever it is started from: this page, another phone or computer,
  LightBurn or LaserGRBL. Before, the engraver took the place where the head stood for the zero, so the 55 mm limits were
  counted from a wrong place and X or Y could run into its end. Moving the head by hand and Test fire work as before.
- A newer firmware is shown as soon as the page opens: the version in the header and a dot on Settings. Before, it was
  looked for only after Settings was opened. In the engraver's own network the page does not look for updates and says
  that they need the home Wi-Fi.
- Control, Calibrate shows the platform of the printed alignment tray: holes for pins every 10 mm from the front left corner,
  the numbers beside the field; elsewhere the picture is on paper. Calibrate fits the holes to your engraver and tray.
- Image: the picture can be dragged to its place.
- Control: the state, position and tilt stay on top; below them 1 Head and beam and 2 Job open one at a time, as the
  steps of Image, and Start / Stop are in Job. One Home under the state (Home first while the position is not known)
  replaces Clear alarm. Head and beam has two modes - Move (arrows, Beam on, Frame) and Calibrate. The Laser aim switch is gone: with it on the head could not be dragged, and Before start and Move
  head folded each other. Changing the mode switches the beam off. Frame stops by its own button (Stop frame).
- Beam on (was Test fire): the arrows and dragging move the head with the beam on, also by 0.1 mm; every move starts its
  60 s again, and the page says when it went out. Beam off glows while the beam is on, and only it stops the beam.
- Leaving Control switches the beam off and goes back to Move.
- Calibrate: you tap the hole in the picture, the head drives there, Beam on lights the laser; Save fits the picture to it.
  Before, Beam is in the hole took the nearest hole, which could be the wrong one.
- Until Home nothing moves: the arrows are off and the state says Not homed. Before, an arrow unlocked the engraver and
  moved the head blind, and the state showed a green Idle.
- Files with ! ~ % or letters outside English in their names (Kalėdos.nc) can be started.
- During Beam on the buttons and the state in Control stand still; they jumped twice a second. After Beam off they come
  back once, when the laser is off.
- The page learns from the engraver that it is not homed, also when another page or program cleared the alarm.
- On a phone: the delete button of a file is taller.
- Image: Snap under the picture - Off, Grid (edges or middle to the 5 mm lines) or Pins (for the printed tray: the
  picture touches filament pins in the holes, and orange dots show which holes). The pins are kept in the file, so
  Control shows them too.
- Calibrate: the calibration hole 30 / 10 is marked with the tray's arrow and offered first; on the new tray the beam
  shows through it.
- Materials: thin plywood (1-1.5 mm) has the engraving recipes of birch plywood 3 mm (tones, contrast, fill, outline),
  marked as not tried yet; before, it could only be cut.
- Test patterns always start in the middle of the field (after Snap one could land outside it). Once burnt, a tap on
  the square you like takes its values: Power x speed sets power and feed, Line spacing the dot. On the grey ramp two
  taps - the darkest patch still different from black, then the lightest one still seen - set Brightness and Contrast.
- Materials: the built-in ones stay as they are - a changed recipe is saved under a name of your own, and Undo changes
  returns the recipe's values. Your own material has Delete beside it in Image.
- One action at a time: while the beam is on, Frame or Home runs or a job runs, what would mix with it is folded or
  locked and says what to finish first. Settings and the TF card list wait during a job, Frame or Home (before, the
  tilt switches could write the engraver's settings in the middle of a job); Image can prepare a picture, Save waits.
- Image tools on the picture: Size, Snap, Draw and Ruler stand in a column in its top right corner; each opens its
  panel beside it. Drag the picture to move it and its corners to resize it; Size and place left the steps. A new
  picture takes half the field, in the middle (Fit field makes it fill the field). The picture may stand past the
  edge: only the part inside the field burns, the edge it crosses turns red, 1 mm of it stays in.
- Control: the same Snap for the head - Grid to the 5 mm lines, Pins to the middle of a tray hole; with Pins the
  holes show on the picture.
- The ? tips open upwards and no longer push the page sideways.
- The panels on the picture shut when a choice is made, on a tap beside them (the picture does not move then) and when
  you go to another tab. Snap Pins takes hold within 2 mm of a hole, as Grid within 1 mm of a line.
- Size has a width slider; Text under the picture has its own height slider (2-10 mm). Numbers with decimals always
  show them ("23.0", "22.5"), also while stepping, so the caret no longer jumps.
- Drawing: the bar stands at the top of the picture; Undo brings back what Blank replaced.
- While a job, Frame or Home runs, Job stays open, Edit picture waits, and Image, Files (with Recent jobs) and
  Settings are locked whole, under a yellow note with a lock. A locked section has a grey number and no text beside it;
  section titles stay on one line.
- Move: bigger arrows and step buttons - 0.1 and 1 beside X- / X+, 10 and Edge beside Y-; more room under Beam on.
- Home stops by its own button: while it homes it is a red Stop, and Job no longer opens (it looked like a job had
  started). The calibration hole 30 / 10 has an orange arrow and a pulsing orange ring until a hole is chosen.
- Quick Start beside Manual and Feedback at the top: the first steps, drawn.
- Tilted during Frame: Frame ends at once and Home first is ready (before, the buttons stayed grey for up to 30 s).
- Stop keeps the position: Stop frame, the job Stop and a stopped drive no longer ask for Home - the head is held first and stopped where it stands.
- Driving to a calibration hole: Home turns into a red Stop. The job Stop is active only while a job runs or is paused.
- During Frame the step buttons (0.1 / 1 / 10 / Edge) are grey together with the arrows.
- A grey button that works has orange text, so it no longer looks like a disabled one; while a job runs the Files buttons look disabled too.
- With the beam on, the note above Beam off follows the theme (dark or light) with a violet frame, instead of a light violet box.
- Frame lights the beam at 1 %, and now shows it: Stop frame is violet like Beam off, and the note says the beam is on.
- A picture past the edge of the field: "Burns only the part inside the field" is a red label on the field itself, not in the Result line.
- Image, 1 Picture: Blank starts on an empty field with the drawing tools open, without choosing a picture first.
- A material name, its new name and the text of the drawing tool are asked in the page's own sheet, not the browser's box.
- The "Burns only the part inside the field" label stays on top; the drawing bar and the Size and place box move under it.
- Start, Repeat, Delete and the other questions no longer show an empty text field.
- Calibrate: the hole the head drives to is orange on the way; once there only the arrow stays and the violet head.
- The tilt message no longer points to Clear alarm, which is gone; "Stopped" no longer covers the reason of an alarm.

## 0.1.17

Stable release, with the fixes of 0.1.16, which was not released. New features are frozen until 1.0: now it is about
finding and fixing bugs.

- Control: when a job ends, Start turns into Repeat - the same file, passes, feed and power on the next piece, with a count
  of the pieces done. The engraver remembers the job, so any phone or computer can repeat it, also after a power-off.
  Another file or other settings make it Start again. A stopped piece does not count; Reset count sets it back to 0.
- Stop during Frame, Home or a hand move: Home, Frame and Clear alarm can be used at once. Before, they stayed disabled for
  up to 30 seconds, as if the page was stuck.
- A Frame that takes longer than 30 seconds (many laps) is no longer taken for an engraver that does not answer.
- Dragging the head during Test fire works every time. Before, the engraver sometimes refused the move or Test fire ended.
- The page asks the engraver for less: the Wi-Fi signal every 30 seconds (before: with every status, up to 7 times a
  second), and settings, materials and files one after another when it opens.
- Image: Save and choose stays off until there is a job that fits the 55 mm field. Before, it came back on by itself with
  no picture or with the picture outside the field.
- On a phone: the bar with Save and choose is whole on the screen, switches and the small buttons (steps, pages, update
  channel) are taller.

## 0.1.15

Sixteenth test build (beta).

- The page open in two tabs or windows of one browser: the one used last keeps the connection, the other waits until it
  is shown or clicked. Before, both reconnected every two seconds and pushed each other out, and commands got lost.
- A connection lost while homing, during Frame or while the head is dragged no longer leaves Home and the other buttons
  disabled until a reload.
- A command given while there is no connection is refused ("not connected") instead of waiting. After Frame or Test
  fire was cut off by a lost connection, the beam is switched off as soon as the connection is back.

## 0.1.14

Fifteenth test build (beta).

- Control with no file chosen: a quiet "No file chosen" instead of a bold hint over two lines.
- Frame and Test fire light up violet inside the button; the glow around it was cut off by the card edge.

## 0.1.13

Fourteenth test build (beta).

- Settings → Firmware: the progress bar sits right under the update message.
- The orange "waits for homing" banner is a button: "Home now ›" homes the engraver and opens Control, from any tab.

## 0.1.12

Thirteenth test build (beta).

- Files, Recent jobs and Materials are split into pages (Files 8, Recent jobs 14, Materials 6 rows, ‹ 1 / 3 ›) instead of scrolling inside the card - easier on a phone, and the cards keep their height. Files show the newest first.
- Image burns object by object: each object (a logo, a line of text, an icon) is filled on its own, top to bottom, so the head no longer runs across the empty space between objects on every row.
- Image, step 5: "Order" - Row by row, Object by object (default) or Outline + fill (black and white only: each object's outline traced after its fill, like a 3D printer's perimeter - sharp edges, takes longer). Each choice shows its time; the result pulses when it changes, and shows minutes and seconds.
- A file uploaded in Files opens in Control at once.
- Files and Recent jobs: the pager and the buttons stand at the foot of both cards, at one height. Image step 5: Dot and Order on one row, so the open step fits beside the picture. Console starts with the engraver's own log since power-on, or says that nothing came yet.
- Update from GitHub: this page downloads the release and sends it to the engraver; the engraver still checks the TinyLaser signature ($FW/Expect) and the firmware's SHA-256 while writing it. Before, the engraver downloaded it itself and after a while ran out of memory for the TLS connection ("cannot reach GitHub"). $FW/Check and $FW/Install are gone.
- Accordions (Image steps, Before start / Move head) slide open and shut instead of jumping.
- Recent jobs look like the TF card list: name above, date, time and result below; ✕ removes one, "Clear the list" all; up to 50 kept.
- TF card shows a small picture of each file this browser has opened or made.
- Image: smaller ? and ! marks and more room between the fields; Firmware: A specific version set apart from Install latest; buttons light up under the pointer, Frame and Test fire in violet.
- Image on a computer: the settings column no longer scrolls inside itself (two scrollbars moved at once); it is as tall as the picture and grows with an opened step, the page scrolls and Save stays at the screen's foot.
- Time left is counted from the file's own time estimate at the place the engraver reads, scaled by how fast the engraver really goes, and includes the remaining passes. Before, it was counted from the share of the file read, which ran ahead of the time and made "left" grow.
- Reloading the page (or opening it on another device) during a job shows the burnt part again, and Elapsed goes on from the job's start. Before, a job further than 2000 lines in showed nothing burnt after a reload.

## 0.1.11

Twelfth test build (beta).

- Feedback opens the feedback form with the firmware version and build attached; notes are marked as from a
  TinyLaser engraver.
- Home is orange while the engraver is not homed, or the head stands away from home (moved by hand).
- Start, Pause, Stop and Home icons are one size.
- Materials and Console keep their height; a long list or log scrolls inside.
- Image: the five steps fold like an accordion - one open at a time, each closed one shows its value - so the settings fit without scrolling; Brightness, Contrast and Invert evenly spaced; Material and What to make full width.
- Statistics: the engraver count is one line, not its own block.
- Settings card (was At power-on): Auto home - Frame and head moves home first when needed, Start asks "Not homed - home and start?" (off: they wait for Home); Frame laps - how many times Frame traces the outline. Kept on the engraver for every browser.
- A picture chosen in Image takes the largest size that fits the 55 x 55 area (a 42.5 x 55 mm half card comes out 42.5 x 55), centred.
- About: Live demo link.
- Nothing is written to the TF card while a job runs: Save and choose in Image, Upload and removing files in Files wait until the job ends (the job reads its file from the card).
- $Log/Show ($LG): the engraver keeps its recent messages from every channel (about 4 KB), so an error reported only to the page that started a job can be read over telnet or HTTP too.
- Fixed: a file made in Image could stop at line 1 with "Line too long" (ALARM 17) - its first comment line was longer than the 127 characters FluidNC takes. It is kept short now, and Control refuses to start any file with a longer line and says which one.
- Frame, Test fire and Save and choose icons as the other buttons; File name and Save and choose each on their own line.
- A step move of the head does not home: it moves from where the head stands, also before Home.
- No "Error writing to I2C device" warning at each start (the tilt sensor search probes quietly).
- Header as in TinyMakerWiFi: a version badge that opens Settings -> Firmware (marked when an update is waiting) and Wi-Fi bars that show the signal and the address.

## 0.1.10

Eleventh test build (beta).

- Statistics shows the community too: how many engravers run TinyLaser and the version most of them are on.

## 0.1.9

Tenth test build (beta).

- Anonymous install count and crash reports, as in TinyMakerWiFi and to the same collectors, marked as a
  TinyLaser engraver: once per version the engraver sends a hash of its chip id, the version and its laser
  hours; after a crash, a watchdog or a power dip it sends the reason and where in the firmware it happened
  (kept until it is online). No name, network, IP or job data. Switch: Settings -> Firmware -> "Anonymous
  install count and crash reports" (on by default).
- Settings -> Firmware shows how many engravers run TinyLaser and the version most of them are on.

## 0.1.8

Ninth test build (beta).

- Passes in Control: run any file from the TF card several times in a row, also one made elsewhere (LightBurn,
  LaserGRBL). The engraver runs all the passes itself, so they go on with the page closed; Stop ends them all.
  Cut materials are back in Control's list and fill in their passes; the job shows "pass 3 / 20".

## 0.1.7

Eighth test build (beta).

- After a firmware update the page reloads and says "Updated: TinyLaser 0.1.6 → 0.1.7" (or, if the engraver still
  runs the old version, that the update did not take).
- Hand framing, as meant: with Laser aim off the head moves freely without the beam; with Laser aim on it waits for
  Frame or Test fire, and during Test fire it can be dragged with the beam on, so the beam shows exactly where the
  job goes. Test fire lasts up to 60 s.

## 0.1.6

Seventh test build (beta).

- Moving the head by hand works with a finger on a phone: the drag no longer scrolls the page and is no longer cut
  short after a few millimetres. A finger elsewhere on the picture still scrolls the page.

## 0.1.5

Sixth test build (beta).

- Move the head by hand without the beam: drag it on the picture whenever the engraver is homed and free. The Laser
  switch is now called Laser aim: with it on the beam shows at 1 % while the head moves, and it stays on for the next
  move (Frame and Test fire still turn it off). The first move without it says how to see the beam.
- Live demo on GitHub Pages (slibbinas.github.io/TinyLaser/demo), rebuilt with every release.

## 0.1.4

Fifth test build (beta).

- Hand framing as on a map: drag the head marker and a pulsing target shows where it is going while the head
  stays; let go and the head goes there with the beam at 1 % (the real marker shows it on the way). The pointer is
  not taken until the head has arrived; then the laser goes off and the Laser switch turns itself off.
- Image on a phone works as on a computer: the picture at full width with the pen and ruler buttons on its corners
  and the drawing bar over it; the picture no longer shrinks to a third of the screen, the enlarge button is gone.

## 0.1.3

Fourth test build (beta).

- Hand framing in Control: with the Laser switch on, the head marker fills, a light wave pulses around it and arrows
  show for a moment; drag it with the mouse or a finger and the head follows with the beam at 1 %. Letting go
  switches the laser off and the switch turns itself off.
- After a firmware update (from GitHub or a file) the page reloads by itself when the engraver is back.
- The version list in Settings -> Firmware is wider, so the date and "(installed)" fit.
- "SD: card refuses CRC" is said once per power-on as information, not as a warning on every file list.

## 0.1.2

Third test build (beta).

- Image: the result, file name and Save and choose sit at the bottom of the settings card; the drawing tools are a
  bar over the picture, opened with the pen button in its corner (under the picture on a phone).
- Settings -> Firmware shows the release date of the installed and the latest version, links to their release
  notes on GitHub, and dates in the version list.
- The FluidNC version in [VER:...] and the welcome line is FluidNC's own again (4.1), not the TinyLaser release.

## 0.1.1

Second test build (beta), the first one installed over the update from GitHub.

- Drawing in Image, as in the THXYLaser app: pen, line, rectangle, circle (outline or filled), text, eraser, undo /
  redo, on the picture or on a blank field; the drawing goes through the same mode and material.
- Control on a computer: Before start and Move head share the space under the job (one open, the other folded), so
  the column keeps the picture's height; Move head is compact. On a phone both stay open.
- The picture field is centred and the same size in Control and Image.
- The firmware is named "TinyLaser 0.1.1 (build)", without FluidNC.
- Measure works only after the ruler button.
- Update messages say plainly when there is no stable release yet or GitHub cannot be reached.

## 0.1.0

First test build (beta, 2026-12-11).

- Runs on the T1 Pro: laser on gpio.22 (M5 switches it off), homing, limits, tilt stop at 15°, TF card.
- Own Wi-Fi network `TinyLaser-XXXX` or your home network, reachable at `tinylaser.local`.
  Pick it by tilting the engraver at power-on; lying on the front at power-on erases all settings.
  Beeps by the X motor, the same when the network is picked by tilting and when it is up: one long -
  own access point, two - home network.
- Update from GitHub in Settings -> Firmware: Stable or Beta channel, Install latest or a specific version. The
  engraver downloads the release itself and installs it only if it carries the TinyLaser signature (ECDSA-P256
  over the version and the SHA-256 of firmware.bin, after TinyMakerWiFi); needs the home network.
- Updates over Wi-Fi (`/updatefw`), refused while a job runs. One short beep when the upload starts, three short
  beeps at the first start of a new firmware. An upload that broke off no longer blocks the next one.
- Web page built into the firmware, five tabs. Control: the picture with the head on the left; on the right the
  job (state, the chosen file or the running job, Start / Pause, Stop and Home), Before start (Laser switch,
  Frame, Test fire) and Move, folded. Image: settings on the left in the order of the work (picture, material and
  what to make, look, size and place, more), the picture on the right; on a phone the picture stays on top and
  Save and choose at the bottom. Files: the TF card (a tapped file opens in Control) and recent jobs. Settings:
  Wi-Fi, power-on pose, materials, firmware update, backup, about, console. Statistics: jobs, laser on-time,
  moving time, power-ons, Wi-Fi signal, memory. Theme switch in the header.
- Materials are a material plus what to make on it: photo with tones, black and white, fill and text, outline,
  cut through. Each gives the mode, power, feed, dot and passes; entries are marked tested on a T1 Pro, start
  values (from other small diode lasers, to be checked) or Hanboost table.
- Image modes: black and white, dots (Jarvis, Stucki, Floyd-Steinberg), halftone, lines, grey by power, sketch,
  and Cut, which follows the lines of an SVG drawing pass after pass. Passes for every mode.
- Test patterns in Image: power x speed (25 squares with labels), line spacing (5 dot sizes) and a grey ramp.
- A file made in Image keeps what it was made with in its first line. Control shows it and, when this browser
  kept the picture, Edit picture takes you back to Image with the picture and all settings; the material
  override is only offered for other files.
- Material in Control: the job runs with feed and laser overrides (10-200 %) so that its fastest feed and
  strongest power become the material's; "As in the file" keeps the file's own values.
- Frame and Test fire start without a question: the Laser switch above them arms one of them and turns
  itself off after it. Test fire lasts up to 30 s; a second press (or Stop) ends it within half a second.
  Test fire needs no homing (it burns where the head stands); Frame, Start and moves home first when needed,
  and the picture shows no head until the position is known.
- Help texts sit behind ? bubbles (hover, or tap on a phone). Control cards line up in rows of one height.
- Moves stop at the edge of the 55 mm field (soft limits); the Edge step goes straight to 0 or 55 mm.
- After a limit switch or tilt stop one press of Home resets the engraver and homes it; Reset alone
  clears the stop without moving. The alarm stays shown after a reload, and presses made while the
  engraver does not answer are dropped, not run later.
- Frame and Start home first when the engraver is not homed ("⌂ Home + Start").
- The Control picture darkens up to the head, not up to the part of the file already read. The head is
  drawn also on the way to the job and back home: a filled dot with the laser on, a ring with it off.
- Blue 450 nm beam in the page icon.
- Fixed: the engraver restarted 4-6 minutes into laser jobs ("Cache disabled but cached memory region accessed").
  Statistics are no longer written to flash while it moves, and the laser power set by each step reaches the
  LEDC channel without code or tables in flash, so any flash write during a job is safe.
- Image: Take photo (a phone opens its camera), Sketch (pencil outlines), Brightness and Contrast
  sliders and Invert. The picture stays in the browser and is cut down to 2048 px once; only the G-code
  goes to the engraver.
- The pictures have a mm ruler along the top and left edges; drag across a picture to measure (on a phone
  after the ruler button).
- Backup like the TinyMaker dashboard: Download backup, Backup to SD, Restore from file, Restore from SD and
  Reset to defaults (settings TinyLaser came with, own materials removed, Wi-Fi kept).
- Control buttons: one orange button is the next step (Home when that is all there is to do), Stop is red
  only while there is something to stop, an alarm is amber, buttons that cannot be pressed are grey.
