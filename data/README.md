# Recordings

Readings saved from the screen while the real stage was running. Each file is
the CSV the **Capture** box writes: one row a second with both temperatures,
the setpoint, the heater's power and, from screen 0.6.0, the settings each row
was made with.

| File | What it is |
|---|---|
| `autooptics_20261218_145017.csv` | 7 minutes at rest, heater never powered: the block cooling after being handled |
| `autooptics_20261218_150544.csv` | 74 s at rest, then Manual at 60 % for 3.5 minutes. Stopped while still heating |
| `autooptics_20261218_151109.csv` | A 15-minute hold at 25 °C with the first gains (Kp 0.5, Ki 0.004), then 6 minutes of cooling. The first plant model was fitted to this |
| [`autooptics_20261219_123648.csv`](https://github.com/toldxls/AutoOPTICS/releases/download/recordings/autooptics_20261219_123648.csv) | 169 minutes with Kp 4, Ki 0.016: holds at 25 and 26 °C, fifteen minutes at full power towards 30 °C, cool-downs, and the first two oil holds. 1.7 MB, so it's kept on the Recordings release and not in the repository |

## Where recordings go

A recording under 300 KB can be committed here. A bigger one goes on the
[Recordings release](https://github.com/toldxls/AutoOPTICS/releases/tag/recordings)
with `tools/add-recording.sh <file>`, and gets a row in the table above with a
link. Git keeps every version of every file for ever, so a large recording
that's saved again as it grows would be carried by every copy of the
repository several times over.

The tests replay part of the 19 December recording. That part (the readings
from 2500 s to 4388 s, and only the columns the tests use) is kept in
`tests/screen/fixtures/`, so the tests don't need the whole file.
