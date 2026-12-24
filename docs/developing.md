# Working on AutoOPTICS

Where things are, how to test a change, how the protocol is kept in one place,
and how releases are made.

## What is in here

```
app/index.html                       the screen: readouts, plots, controls, CSV capture, measurements
Mac/AutoOPTICS Stage.app             macOS launcher for the screen
Windows/AutoOPTICS Stage.bat         Windows launcher for the screen
firmware/autooptics/                 Feather STM32F405 firmware (Arduino / STM32duino)
firmware/flash.sh                    build, flash over USB DFU and check the result (macOS)
firmware/test/                       the firmware's logic run on a PC against a simulated ADC and stage
hardware/carrier/                    carrier board that the three boards mount on (designed, not yet built)
docs/                                the guides, the protocol's description, the drawings
data/                                recordings from the real stage (data/README.md)
tests/                               static checks, the screen's tests, the launchers' tests, the zips' test
tools/test.sh                        run every test
tools/screen.sh                      terminal launcher for the screen (macOS)
tools/protocol.mjs                   regenerate the protocol reference and its test cases
tools/release.sh                     sign, test, package, tag and publish a release of the screen
tools/release-firmware.sh            test, build, tag and publish a release of the firmware
tools/add-recording.sh               put a big recording on the Recordings release
CHANGELOG.md                         the notes for every release
```

The firmware is deliberately thin: it reads the sensors, runs the control loop,
switches the heater and enforces the safety cutoffs. Anything you'd want to
adjust (setpoint, mode, gains, limits) is changed live from the screen, so the
board rarely needs reflashing.

The screen is one self-contained page on purpose. A copy that's already
installed updates itself by fetching that one file and checking its signature,
so the page can't be split into several files without changing how updates
work.

## Tests

```bash
tools/test.sh           # everything below but the last
tools/test.sh --build   # and compile the firmware for the Feather (needs arduino-cli)
```

Nothing in it touches a board. It runs:

- **Static checks** (`tests/checks.sh`): every script parses, the versions are
  well-formed, the screen contacts nothing but this project's GitHub and has no
  code-injection openings, and the update signature verifies when one is
  required.
- **The firmware in simulation** (`firmware/test/run.sh`): the real sketch
  compiled against stand-ins for the Arduino core, with a register-level model
  of the ADS122C04 and a lumped thermal model of the stage, checking the
  control and safety behaviour.
- **The protocol.** The reference page and the list of test cases are checked
  against [`protocol.json`](protocol.json), and the firmware's simulation and
  the screen's tests then run every case: see "The protocol" below.
- **The screen in headless Chrome** (`tests/screen/run.sh`), which includes a
  part of a real recording played back through the screen.
- **The release zips** (`tests/package.sh`): built the way a release builds
  them, unpacked and checked file by file.
- **The Mac launcher** (`tests/launchers/mac.sh`, on a Mac only): which
  screen it opens from the repository, from a download and when dragged
  elsewhere; which browser; what it does when its usual address is taken,
  when Python is slow to start, when looking up the computer's own name takes
  half a minute, and when there's no Python at all. It also unpacks the real
  Mac zip and launches the app inside it. Nothing is opened and the screen's
  real addresses are never touched.

CI runs the same on GitHub for every push to main and every pull request, and
it's worth running `tools/test.sh` yourself after any change. CI also runs the one test that needs
Windows:

- **The Windows launcher** (`tests/launchers/windows.ps1`): the launcher as it
  ships, started the way a double-click starts it, from folders whose names
  have spaces, brackets, `#`, `%`, `!`, `&` and accents in them. It checks the
  address the browser is given, extracts the real Windows zip and does the
  same from there, then starts the real Edge and waits for the window to take
  the page's title.

## The protocol

How the board and the screen talk is written down once, in
[`protocol.json`](protocol.json). Three things implement it by hand: the
firmware, the simulator inside the screen, and the pretend board the screen's
tests use. `tools/protocol.mjs` turns the description into two files that are
committed alongside it:

- [`protocol.md`](protocol.md), the reference to read;
- `tests/protocol-cases.tsv`, a list of commands, each with the state the
  board is in beforehand and the answer it must give.

The firmware's simulation runs every case against the real firmware, and the
screen's tests run the same cases against the simulator and the pretend board.
If one of the three answers differently from the description, that test fails.

To change the protocol: edit `protocol.json`, run
`node tools/protocol.mjs write`, and then change the three implementations
until `tools/test.sh` passes. The static checks fail if the two generated files
are out of date.

Two things are the firmware's alone and the stand-ins don't implement them:
`probe` and `dfu`, and dropping a line that starts with `{` without an answer.

## Releases

The screen and the firmware are released separately, each with its own version
and its own tag.

| | Version is | Tag | Script | What is published |
|---|---|---|---|---|
| Screen | `BUILT_IN` at the top of `app/index.html` | `v1.2.3` | `tools/release.sh` | a Mac zip and a Windows zip |
| Firmware | `FW_VERSION` in the sketch | `firmware-v1.2.3` | `tools/release-firmware.sh` | the `.bin` |

For either one:

1. Raise the version and commit. For the firmware, the flashing commands in
   `docs/building.md` name the file with its version, so change those too (a
   check fails if they fall behind).
2. Write the notes under a new heading in `CHANGELOG.md`, `## Screen 1.2.3 (date)`
   or `## Firmware 1.2.3 (date)`, and commit. That section becomes the release's
   notes on GitHub, and the scripts refuse to go on without it.
3. Run the script with no arguments. It tests everything and builds the
   downloads into `dist/`, then stops.
4. Run it again with `--publish` to tag, push and create the release.

**Only a screen release may be GitHub's "latest".** Installed copies of the
screen ask GitHub for the latest release and expect a screen version there. The
firmware script and `tools/add-recording.sh` create their releases with
"latest" switched off and check afterwards that it stayed where it was.

**A screen release is signed.** `tools/release.sh` signs the page and commits
the signature before tagging. Running copies fetch `app/index.html` and
`app/index.html.sig` at the release tag, and refuse the page unless the
signature is good and the version inside matches the tag.

**The signing key.** The private key is on the release machine only, at
`~/.autooptics/update-signing-key.pem`. It is never in the repository; the
screen carries the matching public key. Keep a backup somewhere safe: if it's
lost, a new key has to be made, existing copies will refuse anything signed
with it, and everyone will need to download the new version themselves.

**CI.** GitHub runs the tests on every push to main and every pull request. A
release tag runs only the static checks, because a tag is pushed together with
main at the same commit and main's run has tested the rest. On a screen tag
those checks also require the tag to match the screen's version, the signature
to verify and the changelog to have that version's notes; on a firmware tag,
the tag to match the firmware's version and the changelog to have its notes. A
release that existing copies would refuse can't get through.

GitHub is sometimes short of Macs, and then the Mac launcher's job is cancelled
after a quarter of an hour without having run. A second workflow
(`.github/workflows/rerun.yml`, with `tools/ci-rerun.sh`) asks for such a job
again, up to four attempts in all. It leaves a test that really failed alone.

**Recordings.** A recording under 300 KB can be committed in `data/`. A bigger
one goes on the Recordings release with `tools/add-recording.sh`; see
[`data/README.md`](../data/README.md).

## While working on the screen

- `app/index.html?builtin` runs the installed copy and ignores any downloaded
  update. `?demo` and `?demo=hold` start the built-in simulator.
- `window.AUTOOPTICS.dev` in the browser's console exposes the screen's
  internals for trying things out.
