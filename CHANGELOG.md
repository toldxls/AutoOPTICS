# Release notes

Every release of the screen and of the firmware, newest first. The two are
numbered and released separately: a screen release is tagged `v` and its
version, a firmware release `firmware-v` and its version.

The notes for a release are written here first. `tools/release.sh` and
`tools/release-firmware.sh` publish the section for the version being released
as that release's notes on GitHub, and refuse to go on without one.

## Firmware 0.5.0 (31 December 2026)

Support for carrier revision H, the board that takes everything from the
Feather's USB-C socket. Nothing changes on any earlier board.

- **Revision H is recognised** by a second pin tied to ground (pin 12, beside
  revision G's pin 11). It is driven exactly as revision G is: the same
  current drive, cutoff latch, wait for the heater rail and heater check.
- **Two lights.** `LINK` (pin A5) is lit while the screen is talking to the
  board. `FAULT` (pin A4) is lit steadily once a fault has turned the heater
  off and until it is cleared, and flashes while a fault is present that has
  turned nothing off, such as a sensor unplugged with the heater off. The
  board's `POWER` and `HEAT` lights need no firmware. Earlier boards have
  nothing on those two pins, and the firmware leaves them alone there.
- **A missing heater supply is described as what it is.** On revision H there
  is no adapter. Fault 128 now says "no steady heater supply: the USB port is
  not holding its voltage under the heater's load. Try another port, or a
  shorter cable", or, if the board's input switch raised its flag, "no steady
  heater supply: the board's input switch is limiting the current, which a
  sound board never makes it do". Revision G keeps its message about the
  adapter.

- **The board now tells the computer what it is and what it needs:** a device
  powered from the USB cable that may take up to 500 mA. Until now it used
  the Arduino core's defaults and described itself as having its own supply
  and needing 100 mA. Revision H can take 0.49 A, so the old description was
  wrong for it. This applies to every board, because the description is built
  into the image: an unpowered hub, which allows each port 100 mA, will now
  refuse the board where it used to accept it.

The screen's own sentence for fault 128 still mentions an adapter; the
board's message appears beside it in the log.

416 checks, up from 401, with a revision H board in the tests' model. No
revision H board exists yet, so none of this has run on one.

## Firmware 0.4.1 (29 December 2026)

Two changes, both for carrier revision G, which isn't built yet. On every
board that exists this behaves as 0.4.0 did. Like 0.4.0 it has run in
simulation only.

Both come out of a review of the revision G design.

- **No current is asked for until the heater rail is really there.** 0.4.0
  waited 20 ms after enabling the supply and then asked, whether or not an
  adapter was plugged in. With no rail the board's current regulator winds
  itself up, and overshoots when the rail arrives: about 1.1 A for a
  millisecond, often enough to trip the board's own cutoff and blame the
  board. The firmware now watches the rail on the current monitor and asks
  only once it reads 1.5 V or more. If the rail drops during a run the request
  goes back to zero within a fifth of a second and comes back by itself when
  the rail does.
- **A missing or weak adapter is its own message.** After three seconds
  without a steady rail the heater turns off with fault 128 and "no steady
  heater supply: check that the adapter is plugged in, and that it can give
  1 A". That covers an adapter whose voltage collapses each time the heater
  draws current, and it is judged at any power: 0.4.0 could not tell below
  about 0.1 A. "No heater current" now means the heater's leads only.
- **`swap 1` is refused on revision G.** The board's own cutoff is wired to the
  `NTC BLOCK` terminal. With the two sensors exchanged and swapped back in
  software it would have been watching the oil, which runs well below the
  block. The block sensor has to be on `NTC BLOCK`; `swap 0` is accepted as
  before, and earlier boards still take either.

One thing it can't do: a dip in the supply shorter than about 50 ms is over
before the firmware sees it. The regulator overshoots as before and the
board's cutoff answers it.

### Tests

401 checks, up from 374. The tests' model of the board now has an adapter
that can be unplugged or too weak, a regulator that winds up, and a current
monitor that averages over 35 ms as the real one is set to. Seventeen
deliberate faults were put into the new code; sixteen were caught, and the
last makes no difference to what the board does.

## Screen 0.10.0 (23 December 2026)

Two additions: a camera that watches the grain, and support for firmware 0.4.0
and the boards that measure their heater current. Nothing changes with older
firmware, and nothing changes at all unless the camera is started.

### Watching the grain with a camera

The match is judged by eye, and that is the largest uncertainty in an index.
This is the groundwork for letting a camera judge it. It measures and records;
it doesn't decide the match yet.

- **Watch the grain with a camera**, a new section of the Measurements box,
  shows any camera the computer sees as a webcam. Drag a box round the grain
  on the picture.
- **One number per reading** says how strongly the grain's outline shows
  inside the box. It is a contrast, so turning the lamp up or down doesn't move
  it, and it falls toward zero as the oil comes to match the grain.
- **It is saved with the readings** (`camera_outline`, the last column of the
  readings file) and plotted against oil temperature beside the picture. A
  slow sweep through the match draws a V with the match at the bottom.
- The box and the camera chosen are remembered. The camera is only ever
  started by its button.

It has been tried on a drawn picture of a grain, not yet on a microscope.

### Heater current, and carrier revision G

- **Measured amps and watts.** On a board with a current monitor, the Heater
  tile shows the current and power as measured, in place of the estimate worked
  out from the two numbers under Preferences. The estimate is still used, and
  still marked as one, when nothing measures them. The readings file gains two
  columns at the end, `heater_A` and `heater_V`.
- **The time estimate uses the real current.** It scaled its first guess by the
  supply current typed under Preferences; it now uses the board's figure when
  there is one.
- **Carrier revision G.** Its cutoff shows as a fault in plain words, a cutoff
  remembered from another board isn't sent to one that allows less, and the
  simulator and the tests' pretend board speak the new fields.

## Firmware 0.4.0 (23 December 2026)

One firmware for every board, including the carrier that isn't built yet. It
finds out which board it is on when it starts, and on the boards that exist it
behaves as 0.3.2 did. It has run in simulation only, like 0.3.2 before it: the
first real board is still on 0.2.4.

### The heater current is read where a board measures it

Carriers from revision C have a current monitor beside the heater supply that
the firmware never used. It is now read once a second, while the heater is on,
and each reading carries two new figures: `i`, the heater current, and `v`, the
voltage on the heater. A board without the monitor, or a second in which the
heater was on too briefly to read, reports them as `null`. `cfg` says whether a
monitor is fitted (`mon`).

### Carrier revision G

Revision G has its own heater supply: a steady current set by the firmware
instead of a MOSFET switched on and off each second, and a cutoff on the board
that needs no firmware. The firmware tells it by one pin tied to ground.

- **Power means the same thing as before.** 100 % is 0.78 A, and the current
  goes as the square root of the power asked for, so the gains, the power
  limit and every figure learned on the switched boards carry over.
- **The board's own cutoff is fault 64.** If the block passes about 38 °C, the
  block sensor's lead opens, the current is too high or the supply misbehaves,
  the board cuts the heater by itself. The firmware notices within a
  millisecond, turns everything else off, and says so. Heating is refused for
  as long as the cutoff won't reset.
- **The over-temperature cutoff stops at 37 °C** on this board, so that the
  firmware's own cutoff acts first and can say why. The highest setpoint is
  therefore 36 °C.
- **A heater that isn't taking its current is fault 128.** The board measures
  the heater's current and the voltage across it, and the firmware turns the
  heater off after three seconds of hardly any current when some was asked for
  (heater unplugged, a broken lead, the adapter not plugged in), clearly more
  than was asked for, or current with no voltage across the heater (its leads
  shorted together). Without this the first would only show as a block that
  fails to warm, five minutes later.
- **The current is only asked for once the supply is up.** The request stays
  at zero while the heater supply is disabled and for 20 ms after it is
  enabled, because the board's current regulator would otherwise wind itself
  up and overshoot as the supply arrives.
- `cfg` reports how the heater is driven (`drive`: `sw` or `dc`) and the
  current at full power (`ifull`).

### Tests

374 checks, up from 313, with the new board modelled from its simulated
design. Twenty-three deliberate faults put into the new code were each caught.

## Screen 0.9.3 (22 December 2026)

Four faults found by a review of the whole project, all in the screen. Three
of them could make the heater do something nobody asked for. None of the fixes
has run on the stage yet: they were tried on the pretend board and on the
stand-in built from the 19 December recording, where each fault was reproduced
first and then seen gone.

### The link timeout can no longer be switched off

If the screen stops talking to the board, the board turns its heater off after
the link timeout, ten seconds unless it's been changed. Firmware before 0.3.0,
which is what the first board still runs, took a timeout of 0 to mean "never",
and the screen sent whatever was typed into the box. So typing 0 left the
heater with nothing to turn it off, and the screen went on saying it would be.

- The screen now checks the Link timeout box itself and refuses anything
  outside 3 to 3600 s. The other boxes under **Tuning and limits** are checked
  the same way before anything is sent.
- A board found with its timeout switched off is put back to 10 s when it
  connects, with a line in the log.
- The notices for "no readings" and "the stage was unplugged" give the board's
  own figure. The second used to say "within 10 seconds" whatever it was.
- The note under the boxes no longer says the link timeout is remembered. It
  isn't: it goes back to 10 s whenever the board restarts.

### "Hold the oil there" changes nothing when it can't be done

With the heater holding the block, typing an index the oil only reaches below
0 °C and clicking **Hold the oil there** was refused, but only after the screen
had switched to holding the oil. It then went after whatever oil setpoint was
left from the last time, which could be days old and several degrees up. The
temperature is now checked before anything changes, and the button isn't
offered for a temperature below 0 °C, as it already wasn't for one above the
cutoff.

### Changing a slide after a long hold

After half an hour or more of holding the oil steady, turning the heater off to
change the slide and on again soon after sent the block more than a degree too
high, and the oil most of a degree over, before the screen gave up and turned
the heater off. The oil sensor had just been in the air and its recent readings
were low; the screen aimed from those. It now goes back to the block setpoint
it last saw holding the oil on target, if that was within the last half hour.

Reloading the screen in the middle of an oil hold used to leave it, for a
while, without the check that turns the heater off when the oil reading falls
away. That check now carries over a reload.

### Calibrating on gallium uses more than one reading

The correction was taken from the single oil reading at the moment of the
click and then treated as good to 0.03 °C. One oil reading can easily sit
0.05 °C from its neighbours, so that figure was too small, and every index
measured afterwards inherited it.

- The reading is now the trend of the last minute's readings, read off at the
  moment of the click.
- How much the readings were scattering in that minute is measured, kept with
  the correction and counted in the uncertainty of every index after it. The
  screen says what the calibration is good to when it stores it.
- A gallium correction stored by an earlier version is kept, and taken as good
  to about 0.06 °C, which is what one reading is worth.
- The drawing in the guide said to press Match at the melt. It's
  **Gallium melted now**, or G.

## Screen 0.9.2 (20 December 2026)

Screen 0.9.2. The screen itself hasn't changed: this release is for the Mac
app that opens it, and for the downloads. Copies that are already installed
will move to 0.9.2 by themselves, but to get the fixed Mac app you need to
download the Mac zip again.

### The Mac app opens promptly on a slow network

The app starts a small server on your Mac and opens the screen from it, which
is what lets the browser remember the USB port and keep your readings, matches
and calibration between sessions. Two things could go wrong with that.

- **The server could take half a minute to start.** Python's ready-made server
  looks up the computer's own name before it starts listening, and on some
  networks that lookup is very slow. The app now starts the same server without
  the lookup. On a Mac where the lookup takes 30 seconds, the screen used to
  take 30 seconds to open; it now opens in under one.
- **If the server was slow, the app gave up after three seconds**, tried its
  three other addresses, left a server running on each, and opened the screen
  straight from disk. Opened that way the screen looks empty, because
  everything it keeps is stored under the server's address. The app now waits
  for its server for as long as it's still starting, and stops any it doesn't
  use. (This part was already in the Mac zip that replaced the first one on
  the 0.9.1 page.)

### The downloads

- This page has the two zips only. The firmware has releases of its own now:
  look for the newest one named **Firmware** on the releases page.
- The Windows launcher is no longer described as untested. It's run on a
  Windows machine by the automated tests before every release: from folders
  with awkward names, from the real zip extracted the way "Extract All" does,
  and with the real Edge, waiting for the window to take the page's title.
- Both zips are built, unpacked and checked file by file by the tests, and
  each launcher is started from its own unpacked zip.

### For anyone working on it

- The serial protocol is written down once (`docs/protocol.json`), and the
  firmware, the screen's simulator and the tests' stand-in board are all run
  against the same hundred cases made from it.
- The README is now a front page; its contents moved into a user guide, a
  build guide and a developer guide under `docs/`.
- Release notes live in `CHANGELOG.md`, and big recordings on a Recordings
  release.

## Firmware 0.3.2 (20 December 2026)

Firmware 0.3.2 for the Adafruit Feather STM32F405. It's the first firmware
released by itself; earlier versions came attached to a screen release, and
this same file was attached to screen 0.9.1.

- **Starting gains.** The board starts with Kp 4, Ki 0.016 in place of the old
  Kp 0.5, Ki 0.004, which were only ever stand-ins. The new ones came from the
  model fitted to the stage and were then used for the whole of the
  19 December session: moves of 1 to 2 °C arrived within 0.05 °C of the
  setpoint in three to five minutes and never went more than 0.02 °C over.
- **Nothing else has changed** since 0.3.1.

You don't need to flash the board just for this: the screen remembers the gains
you've set and sends them each time it connects.

This version has passed its simulated tests, which now include every case of
the written protocol (`docs/protocol.md`), but it hasn't been run on the real
board yet. The stage in use is still on 0.2.4.

To flash it, see "Flash the firmware" in `docs/building.md`.

## Screen 0.9.1 (20 December 2026)

Screen 0.9.1 and firmware 0.3.2. The carrier board hasn't changed.

Copies of the screen that are already installed pick this up by themselves the next time they start.

### The firmware's starting gains

The board now starts with **Kp 4, Ki 0.016** in place of the old Kp 0.5, Ki 0.004, which were only ever stand-ins. The new ones came from the model fitted to the stage and were then used for the whole of the 19 December session: moves of 1 to 2 °C arrived within 0.05 °C of the setpoint in three to five minutes and never went more than 0.02 °C over. The old ones overshot by 0.27 °C and took about twelve minutes to settle.

You don't need to flash the board just for this. The screen remembers the gains you've set and sends them each time it connects, whatever the firmware's own starting values are. Firmware 0.3.2 has passed its simulated tests but hasn't been run on the real board yet.

The simulator in the screen starts with the same gains, so it behaves like the board. That's the only change to the screen.

### The downloads

There are now three files, each with its version in its name:

- `AutoOPTICS-Stage-0.9.1-Mac.zip` and `AutoOPTICS-Stage-0.9.1-Windows.zip`: the screen, one zip for each system. Unzip the one for your computer and double-click **AutoOPTICS Stage**.
- `autooptics-firmware-0.3.2.bin`: the firmware, which has its own version number.

The screen keeps itself up to date, so the number on a zip is only the version it started as.

The Mac zip was replaced later on 20 December. Its launcher now waits for the screen's local server when the Mac is slow to start it; before, it could give up after three seconds and open the screen from disk, where your kept readings and matches don't show. The screen itself is the same.

### Where things are in the repository

- The Mac launcher is in `Mac/` and the Windows launcher in `Windows/`. Both find the screen's `app` folder from there.
- `screen.sh` is now `tools/screen.sh`.
- The wiring drawings are in `docs/`.
- `PLAN.md` is gone. The order to bring a new stage up in is now a short list in the README, under "Bring it up in order".

### Worth knowing

- The Windows launcher has one new line, for finding the screen from its new folder in the repository. Like the rest of that file, it hasn't been tried on a Windows PC.
- In the simulator, the time shown for the first warm-up after starting now runs about two minutes short on a five-minute move, because the simulated stage isn't quite the one the screen first assumes. Once it has watched one warm-up the times are right again. The real stage isn't affected.

## Screen 0.9.0 (19 December 2026)

Screen 0.9.0. The firmware is still 0.3.1 and the carrier board hasn't changed.

Copies of the screen that are already installed pick this up by themselves the next time they start.

This release fixes what an audit of the last few versions found. Most of it is in the oil hold.

### Holding the oil

- **Going from Manual back to Hold temperature with Oil selected** used to send the board nothing but "hold", so it held whatever block setpoint it last had while the screen showed your oil setpoint. It now sends the block's setpoint for the oil first. The same goes for a setpoint typed in the second after turning the heater on.
- **A sensor that isn't in the oil is caught while the stage is still warming.** If the block has moved 0.6 °C and the oil reading hasn't gone with it, the heater is turned off. Before, with a setpoint the heater couldn't reach, it sat at full power with nothing said.
- **Turning the heater on again with the sensor still out** never sends the block further than the time before.
- **The room warming or cooling no longer turns the heater off.** Once the oil has arrived, the screen may move the block up to 1.5 °C to keep it there, which is what the hold is for.
- **Changing things part-way works.** A new setpoint while the block is still moving allows for the oil's lag. Choosing Oil during a block heat-up sets the oil setpoint to where the oil is heading and sends nothing. A reconnect carries on where it was.
- **Readings taken while the sensor was out of the oil** no longer throw off where the block is sent afterwards.
- Changing the sensor correction during a hold moves the block to suit and doesn't turn the heater off. "Restore defaults" leaves Block or Oil alone. The simulator has its own Block or Oil choice and its own setpoint, which aren't kept for the real stage.
- While the oil is on its way, the tile shows the block's time to get there, including "may not get there at this power".

### Kept readings and files

- **A recording left running keeps its readings** however long the screen stays closed. It used to be thrown away, with nothing said, if the screen was reopened after longer than "Readings kept". The log now says what was aged out.
- **Only one window keeps the readings.** A second window of the screen, or a demo window, works from memory and says so. It can't empty the first window's readings or cancel its recording any more.
- **Loading matches from a file** now tells you how many rows it couldn't read, copes with a damaged match number, and takes a file whole or not at all.

### Measurements

- **Warming, cooling or steady, as recorded with a match**, is now judged over a minute and a half. On the real stage a steadily held oil was being recorded as warming or cooling most of the time, and those labels decide how matches are averaged. The words on the tiles are unchanged.
- **A warming and a cooling match that disagree** now show it in the uncertainty of their mean.
- **2V reads "not resolved"** when two of the three indices could change places within their uncertainties. It used to quote a figure with far too small an uncertainty.
- **The check on the oil's numbers** now catches a change per °C a decimal place too small, and a positive one gives no index.
- 589, 589.0 and an empty wavelength count as the same light.

### The time to the setpoint

Near the top of what the heater can do, the wording changes far less often, and no time past an hour and a half is quoted. The screen is also slower to say flatly that the block "won't get there".

### Still as it was

- With firm gains the time can read "about 1 min" for the whole of the last minute or two.
- Two windows of the screen can still overwrite each other's matches.

### What has and hasn't been tried

Everything here was checked against the pretend board, against the session recorded on the real stage played back reading by reading, and against a stand-in built from that session. Those checks are now part of the tests. None of it has run on the stage itself yet.

## Screen 0.8.2 (19 December 2026)

Screen 0.8.2. The firmware is still 0.3.1 and the carrier board hasn't changed.

Copies of the screen that are already installed pick this up by themselves the next time they start.

### The oil hold turns the heater off if the oil reading strays

Holding the oil trusts the oil sensor, and that goes wrong the moment the sensor isn't in the oil. Lift the slide or change the oil and its reading drops, and a hold that only watched the oil would push the block hotter and hotter after it.

So the screen now turns the heater off, and says why in a red notice, in two cases:

- The oil had arrived on its setpoint, and its 30-second average is now more than 0.3 °C away from it. On the real stage the oil strayed 0.14 °C at most in a quarter of an hour, so this is about twice the worst wander seen.
- The oil isn't following the block. If keeping the oil on target would mean moving the block's setpoint more than 0.3 °C from where it was first sent (or a quarter of the block's move, if that's more), the screen stops instead of pushing on.

The heater stays off until you turn it on again, which also clears the notice.

Two things to know:

- When the sensor comes out of the oil during a hold, the heater goes off within about half a minute, before the block has been moved at all.
- If the sensor was never in the oil, the block goes to where it was first sent, settles there, and the heater goes off a few minutes later. It isn't pushed beyond that point.

It's still best to turn the heater off yourself before changing the slide or the oil; the note under the setpoint now says so. The board's own limits are all still there underneath: the cutoff, the setpoint limit and the link timeout.

### Calmer trimming

A 21-minute oil hold at 25.00 °C on the real stage averaged 24.987 °C from the time it arrived, with the 30-second average within 0.10 °C of target 97 % of the time. During it the screen nudged the block up by 0.03 °C at twelve minutes and back down at seventeen. Both were the oil's own wander, not a real offset.

The screen now averages the oil over all the time the block has been settled, up to five minutes, and acts only when the offset is clear of that wander. Replayed over both real holds, it would not have moved the block at all. A first aim that lands well off is still put right soon after arriving.

### What has and hasn't been tried

The automatic heater-off was tried against the pretend board, with the oil sensor pulled out mid-hold and with one that never followed the block. It has not been tried on the stage. On a stand-in with the real oil's wander it never fired in normal holding.

## Screen 0.8.1 (19 December 2026)

Screen 0.8.1. The firmware is still 0.3.1 and the carrier board hasn't changed.

Copies of the screen that are already installed pick this up by themselves the next time they start.

### Holding the oil, after its first run on the stage

Hold the oil has now run on the real stage. Asked for 25.00 °C from an oil at 23.78 °C, the oil's 30-second average was within 0.05 °C of the target after four and a half minutes, and over the last two minutes of the run it averaged 25.004 °C, with a scatter of about ±0.05 °C.

That run showed one thing to tighten. About five minutes in, the screen nudged the block up by 0.06 °C when the oil had in fact just arrived. It was averaging the last minute and a half of oil readings, and those still included readings from the way up, so the oil looked lower than it was. On a stage that can only cool by waiting, pushing up for nothing is the wrong way to err.

The screen now also waits until the block has sat on its setpoint for 100 seconds before it trims, so the average only covers readings from after the oil arrived.

### What has and hasn't been tried

The fix was checked in the simulator and against a stand-in built from a real session. The real run was seven minutes long, so how the hold behaves over an hour, or while the room drifts, hasn't been seen yet.

## Screen 0.8.0 (19 December 2026)

Screen 0.8.0. The firmware is still 0.3.1 and the carrier board hasn't changed.

Copies of the screen that are already installed pick this up by themselves the next time they start.

### Hold the oil, not just the block

The oil's temperature is the one that matters, and it sits below the block's by an amount you'd otherwise have to guess. Under the setpoint in Heater control there's now a choice: **Hold the: Block | Oil**. It starts on Block, so nothing changes until you choose Oil.

On Oil, the setpoint is the oil's temperature. The board still holds the block, because the oil sensor is too slow and too jittery to steer the heater by, and the screen moves the block's setpoint for you:

- When you set a target, the block goes straight to where the screen expects the oil to land on it.
- After that, each time things have settled, it takes out half of whatever the oil is still off by.

Other things that come with it:

- Under Index wanted, **Hold the oil there** sets the oil setpoint that gives that index.
- The plot shows the oil target as a dashed blue line.
- The readings file records the oil target in a new last column.
- If the block would have to go above its limit to get the oil there, it stops at the limit and the screen says so.

A few things to expect:

- On the first stage the oil settles at about 0.68 of the block's rise, a quarter of a minute behind. The screen learns the figure for your stage as it goes.
- The oil's reading wanders by about ±0.06 °C on its own. The hold brings its average onto the target within a few minutes, but it can't take that wander out. A lid over the cover slip would.
- There's no time estimate yet while the oil is being held.

### The time to the setpoint, checked against a real session

A 73-minute session on the real stage showed two things the earlier, shorter run had hidden. Full power lifts the block about 5.6 °C above the room, not 3.8, and a 30 °C setpoint from a 23.7 °C room was simply out of reach. The screen now starts from those figures.

Near the top of what the heater can do, the message used to change its mind every few seconds. Now:

- It has to mean it for twenty seconds before the wording changes.
- It says "may not get there at this power" when a setpoint looks out of reach, and "won't get there at this power" once it has seen enough of the stage to be sure. It no longer quotes the temperature it expects to level off at, because the figure it gave was more than half a degree out.
- It doesn't quote times past an hour and a half.

Replayed over that session, each move to a reachable setpoint counted down cleanly, and the 30 °C setpoint read "may not get there at this power" for the whole quarter of an hour it was tried.

### What has and hasn't been tried

Hold the oil was tried in the simulator and against a stand-in built from the real session, with the screen doing the steering. It has not yet run on the stage itself. The time estimate was checked by replaying that session; it hasn't been watched live since.

## Screen 0.7.1 (19 December 2026)

Screen 0.7.1. The firmware is still 0.3.1 and the carrier board hasn't changed.

Copies of the screen that are already installed pick this up by themselves the next time they start.

### A steadier, more honest time to the setpoint

The time to reach the setpoint that arrived in 0.7.0 turned out to be unreliable on the real stage. It flipped between two and four minutes with a third of a degree to go, and at a setpoint near the top of what the heater can do it first showed nothing and then a figure that was far out. This release reworks it.

What was wrong:

- With only a minute or two of readings, the screen kept changing its mind about how far full power lifts the block, and the time swung with it.
- It ignored the ten seconds or so the block takes to answer a change in power.
- It expected a smooth creep into the last 0.05 °C. Real readings wander a little, so one lands inside sooner than that.
- Near the heater's ceiling it claimed a precision it didn't have. Whether such a setpoint takes five minutes or half an hour hangs on something the screen only learns by watching the stage warm up and cool down.

What it does now:

- The time counts down steadily. It follows a real change within a few seconds but no longer jumps about with each reading.
- Where it can't know, it says so: a range such as "10 to 25 min", or "12 min or more", or "may not get there at this power". It doesn't go blank.
- Ordinary moves well below the ceiling still get a single figure, such as "about 3 min".

Two things to expect:

- With firm control gains the range can be wide at the start of a move, and narrows as it goes.
- If the supply current under Preferences isn't what the supply is really set to, the first half minute of a move can be off before the screen corrects itself.

### The simulator

The built-in simulator now answers a change in power about ten seconds late, like the real block.

### What has and hasn't been tried

This was judged on one hold recorded on the real stage, which now reads "about 2 min, about 1 min, under a minute" on the way in, and on a noisy stand-in for the stage, where every case counts down without reversing. It hasn't yet been checked against a fresh run on the live stage. That's the next step.

## Screen 0.7.0 (19 December 2026)

Screen 0.7.0. The firmware is still 0.3.1 and the carrier board hasn't changed.

Copies of the screen that are already installed pick this up by themselves the next time they start.

### How long until the setpoint

While the block is heating or cooling to a new setpoint, the Heater tile now says how long it should take, for example "Heating to 24.50 °C · about 6 min". The time goes away once the tile says "Holding", which is when the block is within 0.05 °C of the setpoint.

The screen works it out from the stage's own readings. It learns the room temperature, how far full power lifts the block above the room, and how sluggish the block is, then runs the board's control rule forward on those numbers to see when the block arrives. Nothing changes on the board.

It starts from the figures measured on the first stage, scaled to the supply current you've typed in under Preferences, and corrects them as readings come in. What it learns on the real stage is kept for next time.

### When the setpoint is out of reach

Once the screen has watched the stage warm up and cool down in the same run, it knows what full power can do, and it'll tell you when a setpoint is beyond that:

- "will level off near 25.6 °C" when full power clearly can't get there
- "may not get there at this power" when it's too close to call
- "won't go below about 22.0 °C" for a setpoint below the room

It doesn't say any of these while it's still going on a first guess.

### How good it is

Replayed over a real hold recorded on the stage, the estimates were within about 15 seconds of what actually happened, even when started from a badly wrong first guess. In the simulator they were within 20 % or half a minute, heating and cooling, with gentle and firm control gains.

A few things to keep in mind:

- It's the block's time. The oil follows a little behind.
- If you change the supply current, change it under Preferences too. Otherwise the first few minutes of estimates will be off while the screen relearns.
- This hasn't been watched on the live stage yet, only on recordings from it and on the simulator.

## Screen 0.6.0 (19 December 2026)

Screen 0.6.0. The firmware is still 0.3.1 and the carrier board hasn't changed.

Copies of the screen that are already installed pick this up by themselves the next time they start.

### How sure a match is

Until now, the uncertainty on a match left out the biggest thing: how closely you can tell, by eye, that the grain's outline has gone. A birefringence from one match in each direction was shown to the fifth decimal, which nobody can honestly claim.

- Every match now includes that judging. It starts at ±0.0002 and you can change it under Preferences, in the new Matches box. A birefringence from single matches now reads like `0.0089(3)`.
- Repeating the matches is what tightens it. Four matches of a direction halve its share. If repeated matches scatter by more than the figure allows, the screen believes the scatter.
- Matches made while warming and while cooling now count equally, however many there are of each, so three one way and one the other no longer lean to one side. If a direction only has matches from one side, the summary says so.
- Matches you already have pick up the ±0.0002 when they load, so their brackets widen a little. Setting the figure to 0 gives the old numbers back.

### The colour of the light

The index on the bottle is for one wavelength, nearly always 589 nm, and these oils change by a few hundredths across the visible range. The Oil index box has a new line for it, "in light of". If the wavelength you type for a match is a different one, the screen saves the temperature and no index, and tells you so before you press M.

### Mistyped oil numbers

- A number is used once you finish its box, with Enter or by clicking away. Before, readings that arrived while you were still typing were given an index from half a number.
- Numbers no immersion oil could have get a warning, and no index is shown until they're put right. That catches a slipped decimal point in the change per °C, which used to give an index that looked perfectly reasonable.

### Simulator matches

Matches made in the simulator are now worked out on a line of their own, marked "(simulated)". They used to be averaged in with real ones for the same grain.

### Readings are kept when the screen closes

Readings from the stage are now written to the computer as they arrive. Close the screen, restart it or have the browser crash, and they're back the next time it opens, with a gap for the time it was away. A recording that was running carries on, and the rings marking your matches stay on the plot.

- They're kept for as long as "Readings kept" under Preferences says, 24 hours unless you change it.
- "Delete readings" removes the stored ones too.
- Simulator readings aren't kept.
- The screen now only asks "leave this page?" when closing would really lose a recording.

### Loading matches back

There's a new button in the Measurements box, "Load matches from a file". It reads a matches CSV you saved earlier and skips any matches that are already there. Matches otherwise live in the browser's storage, which is emptied if its site data is ever cleared, so a saved file is now a real backup.

### What's in the saved files

- Every row of a readings file now says how it was made: Kp, Ki, the power limit, the cutoff, the firmware and screen versions, and the oil's numbers its index came from. The files are about a third bigger for it.
- The matches file has five new columns at the end, including the sensor accuracy and the judging figure that went into each match.
- All the earlier columns are where they were.

### What has and hasn't been tried

All of this was tested against a simulated board. Keeping readings across a restart was tried in Chrome on a Mac, both from the launcher and with the page opened straight from disk the way the Windows launcher does it, but not on a Windows machine. The ±0.0002 starting figure and the limits used to catch mistyped oil numbers are estimates, so say if they don't suit your oils.

## Screen 0.5.0 (19 December 2026)

Screen 0.5.0, firmware 0.3.1, carrier board rev C.

### Calibrating the oil sensor on gallium

Out of the box the oil sensor is good to about ±0.26 °C, and that is most of the uncertainty in an index. Gallium melts at 29.7646 °C, right in the stage's working range, so it makes a handy fixed point.

Seal a speck of gallium in a glass capillary and lay it in the oil drop where the grain normally sits. Open **Calibrate the oil sensor** (under Oil index), warm the stage slowly, and click **Gallium melted now**, or press G, the moment the fragment slumps into a round drop. The screen stores the difference between 29.7646 °C and what the sensor read, and adds it to every oil reading from then on. The index uncertainty tightens to match.

A few practical points:

- Keep gallium away from the aluminium block and the microscope. Liquid gallium ruins aluminium.
- The stage has to reach nearly 30 °C, which at 0.5 A it can only do in a warm room.
- The correction is kept in the browser. There's a Correction box for typing it in on another computer; typing 0 removes it.
- This has been tried against a simulated board only, not yet with real gallium.

There's a drawing of the set-up in the README.

### Firmware 0.3.1

The firmware can now read each sensor against a separate sense wire for the sensors' ground, which the rev C carrier provides. It's off unless asked for, the firmware refuses to turn it on if the wire isn't there, and the screen doesn't offer the setting yet. On a hand-wired stage nothing changes.

Like 0.3.0, this firmware has been tested against a simulated stage only and has not yet run on a real board.

### Carrier board rev C

- The two NTC return leads now have a ground of their own, joined to the board's ground at one point, with a sense wire back to the ADC. Voltage drops in the ground wiring no longer reach the readings once the firmware setting is in use.
- Each sensor input has a 1 kΩ resistor in series and a stable capacitor at the ADC, to guard against static from handling the bare leads and to keep radio pickup out.
- The parts list now carries the board house's part numbers, and the divider resistors are 10 ppm/°C thin film.

The carrier has not been built yet.

## Screen 0.4.2 (18 December 2026)

Screen 0.4.2. The firmware is unchanged at 0.3.0.

### Fixes the doubled screen after an update

After updating itself, the screen could come up with two copies of everything, one under the other, and the top one laid out like the previous version. It happened when the new version was loaded before the browser had finished reading the old page from disk, so the new page was added to the old one rather than replacing it. Whether it happened depended on timing, and it showed up on Windows.

The screen now waits for the old page to finish loading before it replaces it. Copies that still have 0.4.0 on disk are covered too: when this version finds it has been added to an old page, it clears the page and loads itself again properly.

If your screen is showing double right now, it will pick up this version on its own and come back as a single screen after the restart.

## Screen 0.4.1 (18 December 2026)

Screen 0.4.1. The firmware is unchanged at 0.3.0.

### A more honest index

The uncertainty on the oil's index used to count only the wobble in the temperature reading, which gave figures like 1.80122(1). Nobody should believe the fifth decimal of that. The bracket now also includes the oil sensor's accuracy (about ±0.26 °C, worth roughly ±0.0002 of index) and the tolerance printed on the bottle, which you can type into a new box under Oil index. A typical reading now looks like 1.8012(3).

Differences are a different story. When two matches are made in the same oil, the sensor and bottle errors are the same for both and drop out, so birefringence is still quoted to the fifth decimal.

### Measurements

The box under the plots is called Measurements again. It holds the Match button, the table of matches, and a new Optical values section that works out what it can from them: the mean index for each direction, the birefringence between two directions, the optic sign, and 2V once α, β and γ have all been matched for a grain.

### Things put back

0.4.0 moved and resized a few things that were better where they were.

- The heater on/off button is back at the top of the Heater control box.
- The Match button is back in the Measurements box.
- Oil temperature, block temperature and the heater's On/Off are the same size again.
- The bracketed uncertainty is drawn like the rest of the number, not small and grey.

### Wording

Messages across the screen were rewritten to read the way a person would say them. "Pretend stage" is now "simulator", and the button that lets the heater run again after a fault says "Clear fault".

### Updates

If the screen restarts for an update and the new version doesn't come up, it keeps the download and loads it the next time you open the screen.

## Screen 0.4.0 (18 December 2026)

Screen 0.4.0, firmware 0.3.0, carrier board rev B.

### Upgrading from 0.3.x

Your copy will update itself to 0.4.0 as usual. This release also adds signed updates, and that check only starts working once the copy on your computer is 0.4.0. So it is worth downloading `AutoOPTICS-Stage.zip` below and replacing your old folder with it.

The zip is laid out more clearly now: a read-me, a `Mac` folder and a `Windows` folder.

### Screen

- The heater on/off button and the Match button are in a bar that stays at the top of the window.
- The oil tile shows the oil's index under its temperature.
- Each tile says "steady", "warming" or "cooling" in place of the noise figure.
- Faults are one plain sentence saying what to check. When readings stop, the old numbers are dimmed and a banner says so.
- Unplugging the board is shown, and the screen reconnects when it is plugged back in.
- Turning the heater off is sent at once; the heater cannot be turned back on by a stray second click.
- The setpoint is sent when you press Enter or leave the box. Refusals from the board appear on the screen.
- "Matches", "readings" and "power" replace "measurements", "samples" and "duty" on screen. CSV column names are unchanged.
- Fixes to the matches table, recording, the simulator, CSV files opened in a spreadsheet, and narrow windows.

The screen works with boards on firmware 0.2.x as well as 0.3.0.

### Firmware 0.3.0

- New protection: if the heater has been at full power for five minutes and the block reading has not risen, or the oil reads well above the block, the heater turns off. This catches a block sensor that has come out of the block.
- The computer-link timeout can no longer be switched off, and only real commands keep it alive.
- Switching from Manual to Hold no longer makes the power jump.
- A restart by the watchdog is reported.

**This firmware has been tested against a simulated stage only. It has not yet run on a real board.** If `firmware/flash.sh` cannot put the board into its bootloader, jumper B0 to 3.3V and press reset, as for a blank board.

To flash the prebuilt file: `firmware/flash.sh --bin autooptics-firmware.bin`

### Carrier board rev B

- Copper is kept clear of every mounting hole.
- A reversed ADC breakout no longer puts 3.3 V on the ground plane.
- Nothing is screwed through the ADC breakout or the MOSFET driver; their soldered pins in the sockets hold them.
- Build guide with a shopping list and numbered assembly steps.

The carrier has not been built yet.

### For developers

- `tools/test.sh` runs the static checks, the firmware simulation and the screen tests; GitHub Actions runs the same on every push and tag.
- `tools/release.sh` signs, tests, packages and publishes.

## Screen 0.3.4 (18 December 2026)

### What to download

- **AutoOPTICS-Stage.zip** — the control screen with launchers for macOS and Windows.
- **autooptics-firmware.bin** — firmware 0.2.4 (unchanged).

Copies of the screen from 0.3.0 or later update themselves.

### Changes in the screen (0.3.4)

- **Measurements.** Watching the grain, click **Match** (or press M) the moment its outline disappears. The oil temperature and index at that instant are logged with the grain, direction, light and note you typed, and whether the oil was heating or cooling.
- Matches of the same grain and direction are averaged, and the difference between directions is shown.
- Results survive a restart, can be edited, and save to their own CSV. Each match is marked on the temperature plot.
- After disconnecting, the readouts and buttons now go idle properly.

### Known limits

- The error shown on an index covers the temperature reading only, not the judgement of when the outline vanishes.
- The Mac app is not signed; right-click and choose Open the first time.
- The firmware's default gains are placeholders. Kp 4, Ki 0.016 is suggested by the first characterisation run and is not yet confirmed on hardware.

## Screen 0.3.3 (18 December 2026)

### What to download

- **AutoOPTICS-Stage.zip** — the control screen with launchers for macOS and Windows.
- **autooptics-firmware.bin** — firmware 0.2.4 (unchanged).

Copies of the screen from 0.3.0 or later update themselves.

### Changes in the screen (0.3.3)

- **One heater button.** "Turn heater on" starts the heater and brings the block to the setpoint; the same button, now red, turns it off. A two-way choice under it selects Hold setpoint (the default) or Manual, and can be switched while the heater is on. The separate off button is gone.
- **Hover tips.** Every control and readout has a one-line, plain-language explanation.
- Groundwork for installing the screen as an app with its own icon. It is not switched on yet.

### Known limits

- The Mac app is not signed; right-click and choose Open the first time.
- The firmware's default gains are placeholders. Kp 4, Ki 0.016 is suggested by the first characterisation run and is not yet confirmed on hardware.

## Screen 0.3.2 (18 December 2026)

### What to download

- **AutoOPTICS-Stage.zip** — the control screen with launchers for macOS and Windows.
- **autooptics-firmware.bin** — firmware 0.2.4 (unchanged).

Copies of the screen from 0.3.0 or later update themselves. A copy older than that has no updater: delete it and use this download.

### Changes in the screen (0.3.2)

- **Updates install themselves.** With "Install automatically" (the default) the screen restarts into a new version as soon as it finds one at start-up. It waits, and offers a button instead, if the heater is on or a recording is running.
- **Check now** pops up the new version with an **Install and restart** button.
- "Never check" is gone. The choices are **Install automatically** and **Ask me first**.
- The Updates card shows just the running version.
- A version that fails to start is not fetched again automatically.

### Known limits

- The Mac app is not signed; right-click and choose Open the first time.
- The firmware's default gains are placeholders. Kp 4, Ki 0.016 is suggested by the first characterisation run and is not yet confirmed on hardware.

## Screen 0.3.1 (18 December 2026)

### What to download

- **AutoOPTICS-Stage.zip** — the control screen with launchers for macOS and Windows.
- **autooptics-firmware.bin** — firmware 0.2.4 (unchanged).

Copies of the screen from 0.3.0 pick this version up by themselves at their next start, unless updates were switched off under Preferences.

### Changes in the screen (0.3.1)

- **Measurement error in the reading.** Temperatures are shown as `23.04(2)`: the value, then its standard error (one sigma) in units of the last digit. The error is the standard deviation of the last minute of readings about their own straight-line trend, with the display's rounding combined in, rounded up. A steady ramp is not counted; sensor noise and real short-term wander both are. Sensor calibration is not included. The oil index uses the same notation, and captures gain `oil_err_C` and `block_err_C` columns.
- The separate "noise" and "absolute" lines, and the sensor-tolerance preferences behind them, are gone.
- **Memory is bounded.** Readings older than a chosen span (24 hours by default, under Preferences) are dropped, so the screen can be left running. A recording cannot be longer than that span.

### Known limits

- The Windows launcher has not been formally tested.
- The Mac app is not signed; right-click and choose Open the first time.
- The firmware's default gains are placeholders. Kp 4, Ki 0.016 is suggested by the first characterisation run and is not yet confirmed on hardware.

## Screen 0.3.0 (18 December 2026)

### What to download

- **AutoOPTICS-Stage.zip** — the control screen with launchers for macOS and Windows. Unzip, then double-click `AutoOPTICS Stage` (Mac) or `AutoOPTICS Stage.bat` (Windows). It needs Google Chrome, or Edge on Windows.
- **autooptics-firmware.bin** — firmware 0.2.4 for the Adafruit Feather STM32F405 (unchanged from the previous release). Write it to `0x08000000` over USB DFU.

### New in the screen (0.3.0)

- **Preferences tab**: light or dark theme, what the plot shows at start, the sensor tolerances behind the error figure, the heater estimate, and updates.
- **Self-update**: the screen checks GitHub for a newer release, downloads it in the background and uses it from the next start. It can be set to ask first or switched off, and it only ever updates the screen, not the firmware.
- Temperatures shown to two decimals and centred.
- Capture controls moved under the graphs.
- The Heater tile shows an estimated average current and power, worked out from the duty. Nothing measures the heater current; the MOSFET driver is only a switch.
- Temperature error figures and the oil index calculator, from the previous release.

### Known limits

- The Windows launcher has not been tested on a Windows PC yet.
- The Mac app is not signed. If macOS refuses to open it, right-click it and choose Open, or use System Settings > Privacy & Security > Open Anyway.
- Self-update has been exercised against a stand-in server; this is the first release it can be offered from, so a real update has not happened yet.
- The firmware's default gains are placeholders. The first characterisation run suggests Kp 4, Ki 0.016, not yet confirmed on hardware.
- With the supply limited to 0.5 A the stage tops out about 3.5 °C above ambient.

## Screen 0.2.4 (18 December 2026)

First downloadable release. Early bring-up: read the Status section of the README before relying on it.

### What to download

- **AutoOPTICS-Stage.zip** — the control screen with launchers for macOS and Windows. Unzip, then double-click `AutoOPTICS Stage` (Mac) or `AutoOPTICS Stage.bat` (Windows). It needs Google Chrome, or Edge on Windows.
- **autooptics-firmware.bin** — firmware 0.2.4 for the Adafruit Feather STM32F405, already built. Write it to `0x08000000` over USB DFU (`dfu-util -a 0 --dfuse-address 0x08000000:leave -D autooptics-firmware.bin`, or STM32CubeProgrammer). A blank board needs B0 jumpered to 3.3V and a press of RESET first.

### Known limits

- The Windows launcher has not been tested on a Windows PC yet.
- The Mac app is not signed. If macOS refuses to open it, right-click it and choose Open, or use System Settings > Privacy & Security > Open Anyway.
- The firmware's default gains are placeholders. The first characterisation run suggests Kp 4, Ki 0.016, which has not been confirmed on hardware.
- With the supply limited to 0.5 A the stage tops out about 3.5 °C above ambient.

### In this release

- Firmware: ratiometric NTC sensing, PI hold on the block, manual duty, sensor-fault / over-temperature / link-timeout interlocks, wiring diagnostics, software entry to the bootloader.
- Screen: live readouts and plots, controls, tuning, CSV capture, temperature error figures, oil index calculator, built-in simulator.
