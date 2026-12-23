# Using AutoOPTICS

How to open the screen, measure a grain with it, and what each part of the
screen does. It assumes a stage that's already built and working; for that, see
[Building and bringing up the stage](building.md).

## Open the screen

The screen is one web page that talks to the board over Web Serial, so it needs
Google Chrome or Microsoft Edge. Safari and Firefox won't work.

| | |
|---|---|
| **macOS** | Double-click `AutoOPTICS Stage.app` from the Mac download (in a copy of the repository it's in the `Mac` folder). |
| **Windows** | Double-click `AutoOPTICS Stage.bat` from the Windows download (in a copy of the repository it's in the `Windows` folder). Extract the zip first; it won't run from inside it. |
| **Anything else** | Open `app/index.html` in Chrome or Edge. |

The first time on macOS, the system blocks a downloaded app that isn't signed
by a registered developer. Try to open it once, then go to **System Settings >
Privacy & Security**, scroll down and click **Open Anyway**. On older versions
of macOS, right-click the app and choose Open instead. From a copy of the
repository, `tools/screen.sh` in a terminal does the same job with no prompt.

The first time on Windows, you'll get a warning before a downloaded launcher
runs. Click **More info**, then **Run anyway** (or **Open**).

Once the screen is up, click **Connect** and pick the Feather. If you just want
to look around without any hardware, click **Try without the board**, which
runs the built-in simulator, or open `app/index.html?demo=hold`.

The board needs the firmware on it first; [Building and bringing up the
stage](building.md) covers that.

## Measure a grain

The method is temperature variation. Warming the oil lowers its refractive
index by about 0.0007 per °C, while the grain's index hardly changes. Warm the
oil until the grain disappears, and the oil's index at that temperature is the
grain's index.

1. Pick an oil whose index is just above what you expect for the grain.
   Heating only lowers the oil's index, and with the supply at 0.5 A only by
   0.002 or so, so start close.
2. Start the screen, click **Connect** and pick the Feather. In the **Oil
   index** box, type in the oil's index, the temperature it's quoted at, its
   change per °C and its ± tolerance, all from the bottle.
3. Mount the grain in a drop of the oil on the stage's cover slip, with the oil
   sensor's glass bead sitting in the drop. Find an extinction position under
   crossed polars, then take the analyser out; the grain now shows the index of
   one vibration direction. In the **Measurements** box, type a name for the
   grain and the direction.
4. Turn the heater on with the button at the top of **Heater control**, and
   raise the setpoint a few tenths of a degree at a time. The Becke line
   weakens as the oil's index comes down to the grain's, and reverses once it
   has passed.
5. Click **Match**, or press M, the moment the grain's outline disappears. The
   screen records the oil's temperature and index at that instant. Then lower
   the setpoint, let the oil cool back through the match, and click again.
   Matches taken while heating and while cooling are averaged, each side
   counting equally however many there are of it, which cancels most of the
   lag between the oil and its sensor. If a direction only has matches from
   one side, the screen says so.
6. Rotate the stage 90° to the other extinction position, change the
   direction, and do the same again. The table lists every match, and
   **Optical values** underneath gives each direction's mean index and the
   birefringence between the two. You can save the lot as a CSV.

Match in yellow light at 589 nm, the wavelength the bottle's index is quoted
for. See "The light" below for why it matters and which filter to use. If the
wavelength you type for a match isn't the one the oil's index is for, the
screen saves the temperature and no index, because the oil's index in another
colour can be a few hundredths away.

An index is shown like `1.8012(3)`: the value, then its uncertainty in the last
digit. For the oil, that bracket combines three things: the oil sensor's
accuracy (a 1 % NTC is good to ±0.26 °C, which is about ±0.0002 of index), the
tolerance printed on the bottle, and the noise on the reading. A match adds a
fourth: how closely you can tell by eye that the outline has gone, taken as
±0.0002 unless you change it under Preferences. So an index is good to the
fourth decimal, not the fifth.

The difference between two matches made in the same oil is another matter. The
sensor and bottle errors are the same for both and cancel, but the judging by
eye does not, so a birefringence from one match each way is still a
fourth-decimal number. Repeating the matches is what tightens it: four matches
of a direction halve its share. If repeated matches scatter by more than the
judging figure allows, the scatter is what the screen believes.

## The light

Match in single-colour light, not white light. An oil's index changes with
colour much faster than a mineral's does, so the two only agree at one
wavelength at a time. In white light the outline never quite disappears: near
the match you see a bluish fringe moving one way and an orange one moving the
other, and judging the match from those colours is good to about ±0.001 to
0.002. In light of one colour the outline does vanish, and the match is good
to ±0.0002 to 0.0005. Simply looking for least contrast in white light is
worse still, because the eye is most sensitive in the green and the match it
picks sits about 0.003 away from the 589 nm value on the bottle.

The simplest fix is a narrow bandpass filter over the lamp. The one chosen for
this stage:

| | |
|---|---|
| Filter | Edmund Optics #65-162, TECHSPEC hard-coated bandpass |
| Centre wavelength | 589 nm ± 2 |
| Bandwidth | 10 nm ± 2 |
| Blocking | OD 4 or better from 200 to 1200 nm |
| Transmission in band | 85 % or more |
| Size | 25 mm across in a 5 mm thick ring, 21 mm clear opening |

It has to be a bandpass, not a shortpass, and the blocking matters: with only
OD 2 the white light leaking through would be about a third as bright as the
yellow. Put the filter where the light is parallel, over the light port in the
microscope's base, and keep it flat; tilted, or in the converging light just
under the condenser, an interference filter passes a shorter wavelength. The
field will look dim, because the filter keeps only a few percent of the lamp's
output. Each nanometre of error in the centre wavelength is worth about 0.0001
of index in these oils, so the ±2 nm tolerance is small beside everything else.
The same filter comes in 12.5 mm and 50 mm sizes if the port needs it.

## Watching the grain with a camera

Judging the match by eye is the largest uncertainty in an index. The screen
can watch the grain through the microscope's camera and put a number on how
strongly its outline shows, which is the groundwork for letting the camera find
the match. So far it measures and records; it doesn't judge the match for you.

Open **Watch the grain with a camera** in the Measurements box and click
**Start camera**. The browser asks once for permission. Any camera the computer
sees as a webcam will do, and if there is more than one, choose it from the
list. Drag a box round the grain on the picture: only what is inside the box is
measured.

The number is the contrast of the edges inside the box. It doesn't change when
the lamp is turned up or down, and it falls toward zero as the oil comes to
match the grain and the outline fades. It is saved with every reading (the
`camera_outline` column of the readings file), and the small plot beside the
picture shows it against oil temperature. Take the oil slowly through the
match and the plot draws a V: the bottom of the V is the match, wherever the
lamp, the focus and the grain happen to put the sides.

Keep the screen's window where you can see it while the camera runs. A browser
slows down the camera of a window that is hidden or minimised.

None of this has been tried on a real microscope camera yet, only on a drawn
picture of a grain.

## Calibrating the oil sensor

Out of the box the oil sensor is a 1 % part, good to about ±0.26 °C, and that is
most of the uncertainty in an index. A fixed point takes it out. Gallium melts
at 29.7646 °C, which sits right in the range the stage works in.

![Two ways to calibrate on gallium; the screen uses the one on the right](gallium-calibration.png)

Seal a speck of gallium in a glass capillary and lay it in the oil drop where
the grain normally sits, with the oil sensor beside it as usual. Keep gallium
itself well away from the aluminium block and the microscope: liquid gallium
ruins aluminium. Open **Calibrate the oil sensor** on the screen and warm the
stage slowly. Through the microscope the gallium goes from a faceted fragment
to a round drop as it melts; click **Gallium melted now**, or press G, at that
moment. The screen stores the difference between 29.7646 °C and what the sensor
was reading, and adds it to every oil reading from then on. What the sensor was
reading is taken from the trend of the last minute's readings, read off at the
moment of the click, because any one oil reading can sit several hundredths of
a degree from its neighbours.

Because the gallium sits where the grain does, this corrects for the sensor and
for any small difference in temperature between the sensor and the grain. Use
the melt, not the freeze: gallium supercools and will stay liquid well below
its melting point. The stage has to reach nearly 30 °C, which at 0.5 A it can
only do in a warm room; from 23 °C it needs something like 0.9 A.

Once a correction is in place the screen treats the sensor as good, at the
melting point, to how well the melt was caught. That has two parts: 0.03 °C for
judging the melt by eye, and however much the oil reading was scattering in the
minute before the click, which the screen measures and keeps with the
correction. On a quiet stage the two come to about 0.04 °C together, and to
more when the reading is restless; the screen says what it came to when it
stores the correction. Away from the melting point it widens by 1 % of the
distance (another 0.05 °C five degrees away), and the index uncertainty shrinks
to match. The 0.03 °C and the 1 % are estimates, not measurements. A correction
typed in by hand is taken as good to 0.03 °C. The correction is kept in the
browser, so it has to be typed into the **Correction** box on any other
computer you use. Only the oil sensor needs it: the block sensor just steers
the heater and never enters the index.

## The screen, part by part

- **Turn heater on / off.** One button at the top of the **Heater control**
  box. Turning it on starts whichever mode is chosen: **Hold temperature** (the
  default) runs a PI loop on the block temperature, and the oil settles a
  little below it; **Manual** runs a fixed power for open-loop tests. You can
  switch mode while the heater is on.
- **Hover tips.** Every control and readout has a one-line explanation.
- **Tuning and limits.** Kp, Ki, the power limit, the over-temperature cutoff,
  the link timeout and which input is the block sensor. The board keeps these
  in RAM and forgets them when it loses power. The screen remembers Kp, Ki, the
  power limit, the cutoff and the sensor assignment, and sends them again each
  time the board connects. The link timeout isn't remembered: it goes back to
  10 s whenever the board restarts.
- **Capture.** Start recording, and when you stop and save you get a CSV with
  time, both temperatures and resistances, setpoint, heater power (the `duty`
  column), mode, fault, oil index and the two measurement errors. The last ten
  columns say how each row was made: Kp, Ki, the power limit and the cutoff on
  the board, the firmware and screen versions, and the oil's numbers the index
  was worked out with. They're on every row because any of them can change
  part-way through a file. A recording carries on if the screen is closed and
  opened again, with a gap for the time it was away.
- **Temperature error.** Temperatures are shown as `23.04(2)`: the value, then
  its standard error (one sigma) in units of the last digit. The error is the
  standard deviation of the last minute of readings about their own
  straight-line trend, so a steady ramp isn't counted but sensor noise and
  real short-term wander both are. The rounding of the display is combined in
  and the result is rounded up, so it's never less than 1. On the first runs
  it came out as about (1) for the block and (2) for an oil bead in open air
  during a hold. This is reading noise only; it doesn't include sensor
  calibration, and the NTC's 1 % tolerance puts the absolute scale within
  about ±0.3 °C. For a minute after a sudden change it reads high.
- **Oil index.** Type in the index, the temperature and the wavelength it's
  quoted at, the change per °C and the ± tolerance from the bottle, and the
  screen shows the oil's index at its present temperature, along with the oil
  temperature you'd need for a target index. The index is written like
  `1.8012(3)`. Its bracket combines the sensor's accuracy (±0.26 °C, about
  ±0.0002 of index), the ± on the bottle and the reading noise, which is why
  it has four decimals and not five. A number is taken up when you finish its
  box (Enter, or clicking away), not while you're still typing it. Numbers no
  immersion oil could have, such as a change per °C with a slipped decimal
  point, get a warning, and no index is shown until they're put right.
- **Measurements.** While you watch the grain, click **Match** (or press M)
  the moment its outline disappears. The oil temperature and index at that
  instant go into the table with the grain, direction, wavelength and note you
  typed, and whether the oil was warming or cooling. Under the table,
  **Optical values** works out what follows from the matches: the mean index
  for each direction, the birefringence between two directions (with the optic
  sign for ε − ω), and 2V with the optic sign once α, β and γ are all there. A
  difference between two matches in the same oil keeps the reading noise and
  the judging by eye, because the sensor and bottle errors cancel. Matches
  from the simulator are worked out on a line of their own and never mixed
  with real ones. Matches survive a restart and save to their own CSV, where
  `index_err` is the combined uncertainty and `index_noise`,
  `oil_label_tolerance`, `sensor_accuracy_C` and `match_judgement` give the
  parts. **Load matches from a file** reads such a CSV back in and skips the
  matches that are already there, so a saved file is a real backup: the
  browser's own storage is emptied if its site data is ever cleared.
- **Time to reach the setpoint.** While the block is heating or cooling to a
  new setpoint, the Heater tile says how long it should take: "Heating to
  25.00 °C · about 4 min". The screen learns three things about the stage from
  its own readings (the room temperature, how far full power lifts the block
  above it, and how sluggish the block is), then runs the board's control rule
  forward on those numbers to see when a reading lands within 0.05 °C. It
  starts from the figures measured on the first stage, scaled to the supply
  current under Preferences, and corrects them as readings come in.

  What the readings pin down quickly is how fast full power warms the block.
  How far it would finally go takes a warm-up and a cool-down to learn, and a
  setpoint near that ceiling is reached in five minutes or never depending on
  it. So the forecast is run for a slower and a quicker stage as well. Where
  they agree you get one time; where they don't you get a range ("10 to
  25 min") or "12 min or more", and "may not get there at this power" when
  it looks out of reach ("won't get there" once the screen has seen enough of
  the stage to be sure). The time shown counts down steadily and doesn't jump
  about with each reading. Replayed over a 73-minute run on the real stage,
  each move to a reachable setpoint counted down cleanly, and a 30 °C setpoint
  that the heater could not reach read "may not get there" throughout. It's
  the block's time. While the oil is being held, the time shown is the
  block's to the setpoint the screen has given it; the oil follows a quarter
  of a minute behind.
- **Holding the oil.** The oil's temperature is the one that matters, and it
  sits below the block's by an amount you would otherwise have to guess. Under
  the setpoint in **Heater control**, **Hold the: Block | Oil** chooses which
  thermometer the setpoint is for. On Oil, the board still holds the block
  (the oil sensor is too slow and too jittery to steer the heater by), and the
  screen moves the block's setpoint until the oil sits on target: first
  straight to where it expects the oil to land, then, each time things have
  settled, by half of what the oil is still off. Under **Index wanted**,
  **Hold the oil there** sets the oil setpoint that gives an index. On the
  first stage the oil settles at about 0.68 of the block's rise, a quarter of
  a minute behind, and its reading wanders by about ±0.06 °C; the hold brings
  its average onto the target within a few minutes but cannot take that
  wander out. The readings file records the oil target in its last column.

  Holding the oil trusts the oil sensor, so the screen turns the heater off,
  with a red notice saying why, if that trust looks misplaced:

  - the block has moved and the oil has not gone with it (under a quarter of
    what it should have, once the block has moved 0.6 °C). This is what
    catches a sensor that is not in the oil while the stage is still warming;
  - the oil had arrived and its 30-second average is now more than 0.3 °C
    from the setpoint, as when the slide is lifted or the oil changed;
  - before the oil has arrived, keeping it on course would take the block's
    setpoint more than 0.3 °C (or a quarter of its move) from where it was
    first sent;
  - after it has arrived, keeping it there has taken the block more than
    1.5 °C from where it settled. Following the room as it warms or cools is
    what the hold is for; more than that is not the room.

  Turn the heater off yourself before changing the slide or the oil all the
  same. Readings taken while the sensor was out of the oil are left out when
  the screen works out how the oil follows the block. The simulator has its
  own Block or Oil choice and its own oil setpoint, which are not kept. On the
  stage, a 21-minute hold at 25.00 °C averaged 24.987 °C, within 0.10 °C of
  target 97 % of the time.
- **Heater current and watts** on the Heater tile are estimates, worked out
  from the power setting (the fraction of each second the heater is on), the
  supply's current limit and the heater resistance, both of which you set
  under Preferences. Nothing measures them: the MOSFET driver is only a switch.
- **Preferences** (tab at the top). Light or dark theme, what the plot shows at
  start, how many hours of readings are kept, how closely a match is judged by
  eye, the heater estimate, and updates.
- **Kept readings.** Every reading from the stage is held for the plot and for
  saving, about 25 MB per day, and written to the browser's storage on this
  computer as it arrives. Closing the screen, a restart or a crash therefore
  loses nothing but the last second or so: the readings are back the next time
  the screen opens. Readings older than the chosen span (24 hours by default)
  are dropped, so the screen can be left running. Simulator readings are not
  kept. **Delete readings** removes the stored ones too.

## Updates

The screen asks GitHub for the latest release each time it starts, and every
six hours while it stays open.

- **Install automatically** (the default): a newer version is downloaded and
  the screen restarts into it straight away at start-up. If the heater is on or
  a recording is running it waits and offers **Install and restart** instead.
- **Ask me first**: a bar offers the new version; nothing is downloaded until
  you accept.
- **Check now** (under Preferences) pops up the new version, if there is one,
  with an **Install and restart** button.

If a restart into a new version doesn't take, the screen keeps the download and
loads it the next time it's opened.

**Updates are signed.** Each release is signed with this project's private key,
and the screen installs a version only if that signature checks out. A
download that was altered on the way, or made by anyone without the key, is
thrown away and the screen carries on with the version it has.

If a downloaded version fails to start, the screen falls back to the installed
copy the next time it's opened, and won't fetch that version again on its own.
Only the screen is updated this way, never the firmware.

A note on older copies. Anything older than 0.3.0 has no updater and stays as
it is, so replace it with a current download. Copies from 0.3.0 to 0.3.4 do
update themselves, but they were made before signing existed, so their step up
to 0.4 isn't checked. From 0.4.0 on, every update is. If you're on 0.3.x, it's
worth downloading the current zip once so the installed copy is a signed one.
