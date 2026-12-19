AutoOPTICS Stage - control screen for the heated immersion-oil stage
====================================================================

To start
--------
  Mac:      open the "Mac" folder and double-click "AutoOPTICS Stage"
  Windows:  open the "Windows" folder and double-click "AutoOPTICS Stage"
            (the file whose type is "Windows Batch File")
  Other:    open Windows/app/index.html in Google Chrome or Microsoft Edge

Extract the whole zip first. On Windows: right-click the zip, choose
"Extract All". The launcher does not work from inside the zip.

Then click Connect and choose the Feather board. To look around without
any hardware, click "Try without the board".

It needs Google Chrome or Microsoft Edge. Safari and Firefox cannot talk
to the board.

You can move the "AutoOPTICS Stage" app (Mac) anywhere you like. On
Windows, keep "AutoOPTICS Stage" and the "app" folder together; to start
it from the desktop, right-click the launcher and choose "Create
shortcut", then move the shortcut.

If the Mac refuses to open it
-----------------------------
macOS blocks apps downloaded from the internet that are not signed by a
registered developer. Try to open it once, then go to System Settings >
Privacy & Security, scroll down, and click "Open Anyway". On older
versions of macOS: right-click "AutoOPTICS Stage", choose Open, then
Open again. This is needed only the first time.

If Windows shows a security warning
-----------------------------------
Windows warns before running a downloaded launcher. If it says "Windows
protected your PC", click "More info", then "Run anyway". If it asks "Do
you want to open this file?", click Open (untick "Always ask before
opening this file" to stop it asking).

Updates
-------
The screen checks GitHub for a newer version and installs it the next
time it starts. Updates are signed: the screen installs only a version
made with this project's key. Choose "Ask me first" under Preferences >
Updates to approve each one.

Notes
-----
- The Windows launcher has not yet been tested on a Windows PC.
- The board must already carry the AutoOPTICS firmware. The .bin file
  is on the same download page; flashing instructions are in the README
  at https://github.com/toldxls/AutoOPTICS
- This drives a heater. Do not leave it running unattended.
