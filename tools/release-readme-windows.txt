AutoOPTICS Stage for Windows - control screen for the heated immersion-oil stage
================================================================================

To start
--------
Extract the whole zip first: right-click it and choose "Extract All". The
launcher won't work from inside the zip.

Then double-click "AutoOPTICS Stage" (the file whose type is "Windows
Batch File").

Once it's open, click Connect and choose the Feather board. If you just
want to look around without any hardware, click "Try without the board",
which runs a simulator.

It needs Google Chrome or Microsoft Edge. Firefox can't talk to the
board.

Keep "AutoOPTICS Stage" and the "app" folder together. To start it from
the desktop, right-click the launcher and choose "Create shortcut", then
move the shortcut.

On a computer that is neither Windows nor a Mac, open app/index.html
from this folder in Chrome or Edge.

If Windows shows a security warning
-----------------------------------
Windows warns before running a downloaded launcher. If it says "Windows
protected your PC", click "More info", then "Run anyway". If it asks "Do
you want to open this file?", click Open (untick "Always ask before
opening this file" to stop it asking).

Updates
-------
The screen checks GitHub for a newer version each time it starts and
installs it. Updates are signed, so it only ever installs a version made
with this project's key. If you'd rather approve each update yourself,
choose "Ask me first" under Preferences > Updates.

The number in the zip's name is the version you downloaded. Once the
screen has updated itself it will be newer than that; Preferences >
Updates shows the version that's running.

If you're replacing a copy older than 0.4, delete the old folder so you
don't open it by mistake.

Notes
-----
- The board needs the AutoOPTICS firmware on it already. It has its own
  releases: the .bin file is under "Firmware" at
  https://github.com/toldxls/AutoOPTICS/releases and the build guide
  linked from https://github.com/toldxls/AutoOPTICS says how to flash it.
- This drives a heater, so don't leave it running unattended.
