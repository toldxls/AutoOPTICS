AutoOPTICS Stage for Mac - control screen for the heated immersion-oil stage
============================================================================

To start
--------
Double-click "AutoOPTICS Stage". You can move it anywhere you like: it
carries its own copy of the screen.

Once it's open, click Connect and choose the Feather board. If you just
want to look around without any hardware, click "Try without the board",
which runs a simulator.

It needs Google Chrome or Microsoft Edge. Safari and Firefox can't talk
to the board.

If the Mac refuses to open it
-----------------------------
macOS blocks apps downloaded from the internet that aren't signed by a
registered developer. Try to open it once, then go to System Settings >
Privacy & Security, scroll down, and click "Open Anyway". On older
versions of macOS, right-click "AutoOPTICS Stage", choose Open, then
Open again. You only need to do this the first time.

Updates
-------
The screen checks GitHub for a newer version each time it starts and
installs it. Updates are signed, so it only ever installs a version made
with this project's key. If you'd rather approve each update yourself,
choose "Ask me first" under Preferences > Updates.

The number in the zip's name is the version you downloaded. Once the
screen has updated itself it will be newer than that; Preferences >
Updates shows the version that's running.

If you're replacing a copy older than 0.4, delete the old one so you
don't open it by mistake.

Notes
-----
- The board needs the AutoOPTICS firmware on it already. It has its own
  releases: the .bin file is under "Firmware" at
  https://github.com/toldxls/AutoOPTICS/releases and the build guide
  linked from https://github.com/toldxls/AutoOPTICS says how to flash it.
- This drives a heater, so don't leave it running unattended.
