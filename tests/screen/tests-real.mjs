// Tests against the real stage, as far as that can be done without it:
//   - part of a recording made on the stage on 19 December 2026 (a hold at 26 °C, fifteen minutes
//     at full power towards 30 °C, and the cooling back) played back through the screen one
//     reading a second, to see what the screen would have shown. The whole recording is in the
//     "Recordings" release on GitHub; the part used here is in fixtures/;
//   - a stand-in for the stage built from that recording (how far and how fast the block warms, how
//     the oil follows it, how its reading wanders), with the screen doing the steering.
// These are the checks that found what was wrong with the first time estimate and the first oil
// hold. They used to live in a scratch folder; a change that breaks either now fails here.
import fs from 'node:fs';
import path from 'node:path';
import { test, ROOT } from './harness.mjs';

const text = fs.readFileSync(path.join(ROOT, 'tests', 'screen', 'fixtures', 'recording-20261219-2500s-4388s.csv'), 'utf8').trim().split('\n').filter(l => l[0] !== '#');
const head = text[0].split(','), col = name => head.indexOf(name);
const recorded = text.slice(1).map(l => l.split(',')).map(c => ({ e: +c[col('elapsed_s')], x: +c[col('board_s')], blk: +c[col('block_C')], oil: +c[col('oil_C')], sp: +c[col('setpoint_C')], duty: +c[col('duty')], mode: c[col('mode')] }));
const between = (a, b) => recorded.filter(r => r.e >= a && r.e < b);

// Play rows through the pretend board: it says what the recording says, whatever the screen sends.
const play = `async (rows, gains) => {
  const D = AUTOOPTICS.dev, B = __kit.board, out = [];
  let i = 0;
  B.tick = function () { const r = rows[i++]; if (!r) return; this.s.lastCmd = this.s.t; this.emit({ t: r.x, oil: r.oil, blk: r.blk, ro: 10000, rb: 10000, sp: r.sp, duty: r.duty, mode: r.mode, fault: 0, live: 0, trip: 0 }); };
  await __kit.go(1500);
  Object.assign(B.s, gains); B.cfg(); await __kit.go(20);
  if (!D.cfg || D.cfg.kp !== gains.kp) throw new Error('the screen did not take the gains');
  while (i < rows.length) {
    await __kit.go(1000);
    const s = D.latest;
    if (s) out.push({ e: rows[i - 1].e, sp: s.sp, blk: s.blk, mode: s.mode, text: __kit.text('modeSub').replace(/\\u00a0/g, '').trim(), word: D.approachNow().word });
  }
  return out;
}`;
const changes = list => list.filter((o, i) => i === 0 || o.text !== list[i - 1].text).map(o => o.text);
const tail = textShown => (textShown.split(' · ')[1] || '');
// Minutes quoted in a text: "about 4 min" -> [4]; "3 to 6 min" -> [3, 6]; "1 h 10 min or more" -> [70].
const minutes = textShown => Array.from(tail(textShown).matchAll(/(?:(\d+) h )?(\d+) min/g)).map(m => (+m[1] || 0) * 60 + +m[2]);

test('real recording: the time to the setpoint, as the screen would have shown it', async t => {
  const rows = between(2500, 4388);                      // a hold at 26, fifteen minutes at full power towards 30, cooling back to 26
  const p = await t.open({ kit: { granted: true } });
  const out = await p.fn(async (play, rows) => eval(`(${play})`)(rows, { kp: 4, ki: 0.016, maxduty: 1 }), play, rows);
  const part = (a, b) => out.filter(o => o.e >= a && o.e < b);
  const up = part(2664, 2990), top = part(3089, 3978), down = part(3999, 4388), held = part(2990, 3089);
  const upTexts = changes(up), arrived = up.findIndex(o => /^Holding/.test(o.text));
  const quoted = upTexts.filter(x => minutes(x).length).map(x => minutes(x)[0]);
  t.check('R the move to 26 °C counts down without going back up, from 4 to 6 minutes, and ends "Holding 26.00 °C" (it took 4 min 51 s)',
    quoted.length >= 4 && quoted[0] >= 4 && quoted[0] <= 6 && quoted.every((m, i) => i === 0 || m <= quoted[i - 1]) && arrived > 250 && arrived < 320 && upTexts.length <= 9, upTexts);
  const topTexts = changes(top);
  t.check('R a quarter of an hour at full power towards 30 °C, which the heater cannot reach: "may not get there" or "won’t get there" throughout, no time quoted, the wording changing at most twice',
    topTexts.every(x => /^Heating to 30\.00 °C · (may not|won’t) get there at this power$/.test(x)) && topTexts.length <= 3, topTexts);
  const downTexts = changes(down), downQuoted = downTexts.filter(x => /about \d+ min/.test(x)).map(x => minutes(x)[0]);
  t.check('R cooling from 28.5 back to 26 °C counts down from about 7 minutes without going back up', downQuoted.length >= 5 && downQuoted[0] >= 6 && downQuoted[0] <= 8
    && downQuoted.every((m, i) => i === 0 || m < downQuoted[i - 1]) && downTexts.length <= 10, downTexts);
  const steady = held.filter(o => o.word === 'steady').length / held.length;
  t.check('R with the block held at 26 °C a match would be recorded as "steady" at least nine times in ten (the tile’s own word is "warming" or "cooling" most of the time)', held.length > 80 && steady >= 0.9, [held.length, steady]);

  // The same quarter of an hour with the setpoint put just under what full power was heading for (about 29.3 °C):
  // the readings are what they were, since the heater was flat out either way.
  const p2 = await t.open({ kit: { granted: true } });
  const near = between(2500, 3978).map(r => r.e >= 3089 ? Object.assign({}, r, { sp: 28.9 }) : r);
  const out2 = await p2.fn(async (play, rows) => eval(`(${play})`)(rows, { kp: 4, ki: 0.016, maxduty: 1 }), play, near);
  const edge = changes(out2.filter(o => o.e >= 3089));
  const longest = Math.max(0, ...edge.flatMap(minutes));
  t.check('R with the setpoint just short of the ceiling (28.9 °C) the tile changes about as often as a countdown would in a quarter of an hour (60 times at most; it was 226), and no time past 90 minutes is quoted',
    edge.length <= 60 && longest <= 90, [edge.length, longest, edge.slice(0, 14)]);
});

// The stage as the 169-minute recording shows it: full power lifts the block 5.64 °C with a time constant of 590 s,
// answering 10 s late; the oil settles at 7.36 + 0.683 × block (in a 23.67 °C room: 0.683 of the block's rise above the
// room, less 0.14 °C), 17 s behind; and its reading wanders by about
// ±0.05 °C over half a minute. The noise is made from a fixed seed, so the run is the same every time.
const standIn = `(seed, room) => {
  const B = __kit.board;
  let a = seed * 7919; const rnd = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let x = Math.imul(a ^ a >>> 15, 1 | a); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; };
  const gauss = () => { let s = 0; for (let i = 0; i < 6; i++) s += rnd(); return (s - 3) * Math.SQRT2; };
  const late = new Array(10).fill(0), state = { room, T: room, oil: 7.36 + 0.683 * room, out: false };
  let bw = 0, ow = 0;
  Object.assign(B.s, { kp: 4, ki: 0.016, maxduty: 1 });
  B.tick = function () {
    const s = this.s; s.t += 1; s.lastCmd = s.t;
    late.push(s.duty); state.T += (state.room + 5.64 * late.shift() - state.T) / 590;
    state.oil += (0.317 * state.room - 0.143 + 0.683 * state.T - state.oil) / 17;
    bw += -bw / 30 + gauss() * 0.010 * Math.sqrt(2 / 30); ow += -ow / 25 + gauss() * 0.055 * Math.sqrt(2 / 25);
    const blk = +(state.T + bw + gauss() * 0.0024).toFixed(4), oil = +((state.out ? state.room + 0.1 : state.oil) + ow + gauss() * 0.012).toFixed(4);
    if (s.mode === 'pi') { const err = s.sp - blk, step = s.ki * err, u = s.kp * err + s.integ + step;
      if (!((u > s.maxduty && err > 0) || (u < 0 && err < 0))) s.integ += step;
      s.integ = Math.min(s.maxduty, Math.max(0, s.integ)); s.duty = Math.min(s.maxduty, Math.max(0, s.kp * err + s.integ)); } else s.duty = 0;
    this.emit({ t: s.t, oil, blk, ro: 10000, rb: 10000, sp: s.sp, duty: +s.duty.toFixed(4), mode: s.mode, fault: 0, live: 0, trip: 0 });
  };
  return state;
}`;

test('stand-in for the real stage: holding the oil with its real wander', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async standIn => {
    const D = AUTOOPTICS.dev, state = eval(standIn)(3, 23.67), out = {};
    await __kit.go(1500); __kit.board.cfg(); await __kit.go(100);
    await __kit.go(120000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    const mean = n => { const r = D.samples.slice(-n); return r.reduce((x, y) => x + y.oil, 0) / r.length; };
    const hold = async (target, mins) => {
      __kit.change('spInput', String(target)); await __kit.go(50);
      if (D.latest.mode === 'off') { __kit.click('powerBtn'); await __kit.go(50); }
      const from = __kit.now(); let within = null;
      for (let m = 1; m <= mins; m++) { await __kit.go(60000); if (within === null && Math.abs(mean(60) - target) <= 0.05) within = m; }
      return { target, within, off: mean(600) - target, moves: __kit.sentOf('^sp ', __kit.now() - 600000).length, allMoves: __kit.sentOf('^sp ', from).length,
               mode: D.latest.mode, notice: __kit.shown('notice') ? __kit.text('noticeText') : '', tile: __kit.text('modeSub') };
    };
    out.first = await hold(24.5, 25);
    out.second = await hold(25.0, 20);
    out.gain = D.oilGain();
    // The room cools 0.8 °C over 40 minutes.
    let worst = 0;
    for (let m = 1; m <= 40; m++) { state.room = 23.67 - 0.02 * m; await __kit.go(60000); if (m > 5) worst = Math.max(worst, Math.abs(mean(120) - 25)); }
    out.drift = { mode: D.latest.mode, worst, notice: __kit.shown('notice') ? __kit.text('noticeText') : '' };
    // The slide is lifted.
    state.out = true;
    let took = null;
    for (let i = 1; i <= 120 && took === null; i++) { await __kit.go(1000); if (D.latest.mode === 'off') took = i; }
    out.lifted = { took, notice: __kit.shown('notice') ? __kit.text('noticeText') : '' };
    return out;
  }, standIn);
  const good = h => h.mode === 'pi' && h.notice === '' && h.within !== null && h.within <= 8 && Math.abs(h.off) < 0.04 && h.moves <= 3 && new RegExp(`^Holding the oil at ${h.target.toFixed(2)} °C$`).test(h.tile);
  t.check('S the oil is brought to 24.50 °C within 8 minutes and its ten-minute mean stays within 0.04 °C, with the block’s setpoint moved at most three times in that ten minutes', good(s.first), s.first);
  t.check('S and to 25.00 °C the same way, by then knowing roughly how the oil follows the block (0.683 here; learned to within 0.1)', good(s.second) && Math.abs(s.gain - 0.683) < 0.1, [s.second, s.gain]);
  t.check('S the room cooling 0.8 °C in 40 minutes, which would take the oil 0.25 °C down, is followed: its two-minute mean stays within 0.15 °C and nothing is turned off', s.drift.mode === 'pi' && s.drift.notice === '' && s.drift.worst < 0.15, s.drift);
  t.check('S the slide lifted: the heater is off within a minute, with the reason shown', s.lifted.took !== null && s.lifted.took <= 60 && /^Heater turned off: the oil reading moved/.test(s.lifted.notice), s.lifted);
});

// A slide change after a long, steady hold. With the block hardly moving for half an hour there is no
// oil-to-block line to aim by, and the oil's reading is no guide either: the sensor has just been in the
// air. The screen goes back to the setpoint it saw holding the oil on target. (Before 0.9.3 it aimed
// from the reading, sent the block 1.1 °C too high and took the oil 0.7 °C over.)
test('stand-in for the real stage: a slide change after a long hold', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async standIn => {
    const D = AUTOOPTICS.dev, state = eval(standIn)(3, 23.67), out = {};
    await __kit.go(1500); __kit.board.cfg(); await __kit.go(100);
    await __kit.go(120000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '25'); await __kit.go(50);
    __kit.click('powerBtn');
    await __kit.go(50 * 60000);
    out.held = { sp: D.latest.sp, line: D.oilLine(), mode: D.latest.mode };
    __kit.click('powerBtn'); await __kit.go(3000);            // heater off for the change
    state.out = true; await __kit.go(90000);                  // the sensor is out of the oil for a minute and a half
    state.out = false; await __kit.go(10000);                 // back in, and the heater on ten seconds later
    const mean30 = D.samples.slice(-30).reduce((x, y) => x + y.oil, 0) / 30;
    out.atOn = { oilTrue: state.oil, mean30, line: D.oilLine() };
    const at = __kit.now();
    __kit.click('powerBtn'); await __kit.go(1500);
    let peak = -Infinity, off = null;
    for (let i = 1; i <= 900 && off === null; i++) { await __kit.go(1000); peak = Math.max(peak, state.oil); if (D.latest.mode === 'off') off = i; }
    out.after = { first: __kit.sentOf('^sp ', at).map(r => +r.line.split(' ')[1])[0], peak, off, notice: __kit.shown('notice') ? __kit.text('noticeText') : '', tile: __kit.text('modeSub').trim() };
    return out;
  }, standIn);
  t.check('S after 50 minutes of steady holding there is no line to aim by, and the oil’s 30-second mean still reads half a degree low from its time in the air',
    s.held.mode === 'pi' && s.held.line === null && s.atOn.line === null && s.atOn.oilTrue - s.atOn.mean30 > 0.4, [s.held, s.atOn]);
  t.check('S turned on again, the block is sent to within 0.1 °C of the setpoint that was holding the oil, not after the low reading',
    Math.abs(s.after.first - s.held.sp) <= 0.1, [s.after.first, s.held.sp]);
  t.check('S the oil comes back to 25.00 °C without going more than 0.15 °C over, and nothing is turned off',
    s.after.peak <= 25.15 && s.after.off === null && s.after.notice === '' && s.after.tile === 'Holding the oil at 25.00 °C', s.after);
});

// The page is reloaded in the middle of an oil hold (the board carries on: same USB port, a second or two
// of silence), and a few seconds later the slide is lifted. "Arrived" comes back with the rest of the hold,
// so the check that goes with it is in force. (Before 0.9.3 it did not, and the block was trimmed a
// degree up over nine minutes before the heater was turned off.)
test('stand-in for the real stage: a reload in the middle of an oil hold', async t => {
  const p = await t.open({ kit: { granted: true } });
  const saved = await p.fn(async standIn => {
    const D = AUTOOPTICS.dev, state = eval(standIn)(3, 23.67);
    await __kit.go(1500); __kit.board.cfg(); await __kit.go(100);
    await __kit.go(120000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '25'); await __kit.go(50);
    __kit.click('powerBtn');
    await __kit.go(20 * 60000);
    return JSON.stringify({ board: __kit.board.s, state, arrived: D.oilHold.arrived, sp: D.latest.sp, kept: JSON.parse(localStorage.getItem('autooptics.oilhold.v1')) });
  }, standIn);
  const before = JSON.parse(saved);
  const resume = `async (standIn, saved) => {
    const k = JSON.parse(saved), state = eval(standIn)(3, k.state.room);
    Object.assign(state, k.state); Object.assign(__kit.board.s, k.board);
    await __kit.go(1200); __kit.board.cfg(); await __kit.go(100);
    return state;
  }`;
  const run = async liftAfter => {
    await p.load();
    return p.fn(async (standIn, resume, saved, liftAfter) => {
      const state = await eval(`(${resume})`)(standIn, saved), D = AUTOOPTICS.dev, out = { arrived: D.oilHold.arrived, budget: D.oilHold.budget, sp0: D.latest.sp };
      const at = __kit.now();
      let off = null;
      for (let i = 1; i <= 600 && off === null; i++) {
        if (i === liftAfter) state.out = true;
        await __kit.go(1000);
        if (D.latest.mode === 'off') off = i;
      }
      out.off = off; out.moves = __kit.sentOf('^sp ', at).map(r => +r.line.split(' ')[1]);
      out.notice = __kit.shown('notice') ? __kit.text('noticeText') : ''; out.tile = __kit.text('modeSub').trim();
      return out;
    }, standIn, resume, saved, liftAfter);
  };
  const quiet = await run(0);
  t.check('S the hold had arrived, and that is kept with it', before.arrived === true && before.kept.arrived === true && before.kept.budget === 1.5, before.kept);
  t.check('S after a reload with nothing else happening the hold carries on as arrived: no jump, nothing turned off in ten minutes',
    quiet.arrived === true && quiet.budget === 1.5 && quiet.off === null && quiet.notice === '' && quiet.tile === 'Holding the oil at 25.00 °C' && quiet.moves.every(sp => Math.abs(sp - quiet.sp0) < 0.1), quiet);
  const lifted = await run(5);
  t.check('S the slide lifted five seconds after a reload: the heater is off within a minute, and the block was never sent higher',
    lifted.off !== null && lifted.off <= 60 && lifted.moves.length === 0 && /^Heater turned off: the oil reading moved/.test(lifted.notice), lifted);
});
