AutoOPTICS Stage - control screen for the heated immersion-oil stage
====================================================================

To start
--------
  Mac:      open the "Mac" folder and double-click "AutoOPTICS Stage"
  Windows:  open the "Windows" folder and double-click "AutoOPTICS Stage"
            (the file whose type is "Windows Batch File")
  Other:    open Windows/app/index.html in Google Chrome or Microsoft Edge

Extract the whole zip first. On Windows, right-click the zip and choose
"Extract All"; the launcher won't work from inside the zip.

Once it's open, click Connect and choose the Feather board. If you just
want to look around without any hardware, click "Try without the board",
which runs a simulator.

It needs Google Chrome or Microsoft Edge. Safari and Firefox can't talk
to the board.

You can move the "AutoOPTICS Stage" app (Mac) anywhere you like. On
Windows, keep "AutoOPTICS Stage" and the "app" folder together; to start
it from the desktop, right-click the launcher and choose "Create
shortcut", then move the shortcut.

If the Mac refuses to open it
-----------------------------
macOS blocks apps downloaded from the internet that aren't signed by a
registered developer. Try to open it once, then go to System Settings >
Privacy & Security, scroll down, and click "Open Anyway". On older
versions of macOS, right-click "AutoOPTICS Stage", choose Open, then
Open again. You only need to do this the first time.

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

If you're replacing a copy older than 0.4, delete the old folder so you
don't open it by mistake.

Notes
-----
- The Windows launcher hasn't been tested on a Windows PC yet.
- The board needs the AutoOPTICS firmware on it already. The .bin file
  is on the same download page, and the README at
  https://github.com/toldxls/AutoOPTICS explains how to flash it.
- This drives a heater, so don't leave it running unattended.
