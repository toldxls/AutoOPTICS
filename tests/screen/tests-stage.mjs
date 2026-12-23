// Tests of the Stage view against the pretend board (see page-kit.js).
// Inside page.fn(...) the code runs in the page: __kit is the page kit,
// AUTOOPTICS.dev the screen's own inspection hooks.
import { test, BUILT_IN } from './harness.mjs';

const OIL = { nRef: 1.7, tRef: 25, dndt: -0.00068 };
const READINGS_HEAD = 'iso_time,elapsed_s,board_s,oil_C,block_C,oil_ohm,block_ohm,setpoint_C,duty,mode,fault,oil_index,oil_err_C,block_err_C,oil_correction_C'
  + ',kp,ki,max_duty,cutoff_C,firmware,screen,oil_label_index,oil_label_temp_C,oil_dndt_per_C,oil_label_light_nm,oil_target_C,heater_A,heater_V,camera_outline';
const seedOil = `localStorage.setItem('autooptics.oil.v1', ${JSON.stringify(JSON.stringify(OIL))});`;

test('first look', async t => {
  const p = await t.open({ kit: { granted: false } });
  const s = await p.fn(async () => {
    await __kit.go(500);
    const q = sel => document.querySelector(sel);
    const steps = Array.from(document.querySelectorAll('#empty .steps li')).map(li => `${li.children[0].textContent} ${li.children[1].textContent}`);
    const header = q('header');
    return {
      ver: __kit.text('verTag'), status: __kit.text('statusText'), steps, emptyShown: __kit.shown('empty'), tryBtn: __kit.shown('simBtn2'),
      sticky: getComputedStyle(header).position, inHeader: ['connectBtn', 'viewSeg', 'status'].every(id => header.contains(__kit.$(id))), matchInCard: __kit.$('matchCard').contains(__kit.$('matchBtn')),
      powerInCard: __kit.$('heaterCard').contains(__kit.$('powerBtn')),
      tips: { sp: __kit.$('spInput').closest('.field').title, kp: __kit.$('kp').closest('.field').title, mode: q('#modeSeg button').title,
              power: __kit.$('powerBtn').title, match: __kit.$('matchBtn').title, rec: __kit.$('recBtn').title, diag: __kit.$('diagBtn').title },
      disabled: ['powerBtn', 'matchBtn', 'recBtn', 'spInput', 'kp', 'diagBtn'].every(id => __kit.$(id).disabled),
      ph: [__kit.$('nRef').placeholder, __kit.$('dndt').placeholder],
      modes: Array.from(__kit.$('prefUpdate').options).map(o => o.textContent),
      tabRoles: document.querySelectorAll('[role=tab], [role=tablist]').length,
      segs: Array.from(document.querySelectorAll('.seg')).map(s => ({ role: s.getAttribute('role'), named: !!(s.getAttribute('aria-label') || s.getAttribute('aria-labelledby')),
        pressed: Array.from(s.children).every(b => b.tagName === 'BUTTON' && b.hasAttribute('aria-pressed')) })),
      live: ['hint', 'statusText', 'matchDone'].map(id => __kit.$(id).getAttribute('aria-live')),
      names: { card: q('#matchCard h2').textContent, save: __kit.text('matchSaveBtn'), clear: __kit.text('matchClearBtn'), del: __kit.text('clearDataBtn'),
               wave: q('label:has(#mWave)').textContent, sim: __kit.text('simBreak'), recent: q('#tableDetails summary').textContent,
               modeBtns: Array.from(document.querySelectorAll('#modeSeg button')).map(b => b.textContent), chart: document.querySelectorAll('.chart-head h2')[1].textContent,
               maxPower: q('label[for=maxduty]').textContent, manPower: q('label[for=dutyRange]').textContent },
      dutyWords: Array.from(document.querySelectorAll('body *')).filter(e => e.children.length === 0 && /\bduty\b/i.test(e.textContent) && !['SCRIPT', 'STYLE'].includes(e.tagName)).map(e => e.textContent),
      sampleWords: Array.from(document.querySelectorAll('body *')).filter(e => e.children.length === 0 && /\bsamples?\b/i.test(e.textContent) && !['SCRIPT', 'STYLE'].includes(e.tagName)).map(e => e.textContent),
      setBtn: !!__kit.$('spSet'),
      critical: getComputedStyle(document.documentElement).getPropertyValue('--critical').trim(),
      requests: __kit.serial.requests.length,
    };
  });
  t.check('19 header shows the version, small, beside the title', s.ver === `v${BUILT_IN}`, s.ver);
  t.check('19 the top bar is sticky and holds status, views and Connect', s.sticky === 'sticky' && s.inHeader, s);
  t.check('19 the Match button is in the Measurements box', s.matchInCard === true);
  t.check('19 the heater button is in the Heater control card, at its top', s.powerInCard === true);
  t.check('27 an empty plot shows the three numbered steps and a Try button', s.emptyShown && s.tryBtn && s.steps.length === 3
    && s.steps[0] === '1 Plug in the stage and click Connect.' && s.steps[1] === '2 Type the oil’s index and coefficient from the bottle.'
    && s.steps[2] === '3 Turn the heater on; press M when the grain’s outline disappears.', s.steps);
  t.check('27 controls that need the board are disabled and say "Connect to the board first."', s.disabled
    && Object.values(s.tips).every(x => x === 'Connect to the board first.'), s.tips);
  t.check('27 oil placeholders read "e.g. 1.7000" and "e.g. −0.00068"', s.ph[0] === 'e.g. 1.7000' && s.ph[1] === 'e.g. −0.00068', s.ph);
  t.check('A exactly two update modes: install automatically, ask me first', s.modes.join('|') === 'Install automatically|Ask me first', s.modes);
  t.check('31 segmented controls are pressed-state buttons in a named group, not tabs', s.tabRoles === 0
    && s.segs.every(g => g.role === 'group' && g.named && g.pressed), s.segs);
  t.check('31 hint, status and match confirmation are announced politely', s.live.every(v => v === 'polite'), s.live);
  t.check('28 names: Measurements, Save matches as CSV, Clear matches, Delete readings, Wavelength, Break block sensor', s.names.card === 'Measurements'
    && s.names.save === 'Save matches as CSV' && s.names.clear === 'Clear matches' && s.names.del === 'Delete readings'
    && s.names.wave.startsWith('Wavelength, nm') && s.names.sim === 'Break block sensor' && s.names.recent === 'Recent readings', s.names);
  t.check('24 the two heater choices are "Hold temperature" and "Manual"', s.names.modeBtns.join('|') === 'Hold temperature|Manual', s.names.modeBtns);
  t.check('22 "power" replaces "duty" everywhere on screen', s.dutyWords.length === 0 && s.names.chart === 'Heater power, %'
    && s.names.maxPower === 'Max power' && s.names.manPower === 'Manual power', s.dutyWords.concat([s.names.chart]));
  t.check('28 "readings", never "samples", on screen', s.sampleWords.length === 0, s.sampleWords);
  t.check('10 there is no Set button for the setpoint', s.setBtn === false);
  t.check('31 the alarm red is #cf3233', s.critical.toLowerCase() === '#cf3233', s.critical);
  t.check('3 nothing asks for a serial port until Connect is clicked', s.requests === 0 && s.status === 'Not connected', s);
});

test('storage that throws', async t => {
  const p = await t.open({ kit: { granted: true }, before: `
    Storage.prototype.getItem = function () { throw new DOMException('blocked', 'SecurityError'); };
    Storage.prototype.setItem = function () { throw new DOMException('full', 'QuotaExceededError'); };
    Storage.prototype.removeItem = function () { throw new DOMException('blocked', 'SecurityError'); };` });
  const s = await p.fn(async () => {
    await __kit.go(1500);
    __kit.change('nRef', '1.7'); __kit.change('dndt', '-0.00068'); __kit.change('kp', '2');
    await __kit.go(25000);
    __kit.click('matchBtn');
    await __kit.go(1000);
    return { started: AUTOOPTICS.started, status: __kit.text('statusText'), oil: __kit.text('oilVal'), matches: AUTOOPTICS.dev.matches.length, hint: __kit.text('hint') };
  });
  t.check('4 the screen starts, connects and records a match when browser storage throws', s.started && /^Connected/.test(s.status) && /^\d\d\.\d\d/.test(s.oil) && s.matches === 1, s);
  t.check('4 it says so when a match could not be kept in the browser', /Couldn’t save the matches/.test(s.hint), s.hint);
});

test('connecting', async t => {
  const p = await t.open({ kit: { granted: true, ignoreGet: 2 } });
  const s = await p.fn(async () => {
    const out = {};
    await __kit.go(1200);
    out.opened = __kit.port.opened; out.baud = __kit.port.baud; out.signals = __kit.port.signals;
    out.status1 = __kit.text('statusText');
    out.before = { disabled: __kit.$('powerBtn').disabled, tip: __kit.$('powerBtn').title, sp: __kit.$('spInput').disabled };
    await __kit.go(3600);
    out.gets = __kit.sentOf('^get$').map(r => r.at);
    out.status2 = __kit.text('statusText');
    out.after = { disabled: __kit.$('powerBtn').disabled, sp: __kit.$('spInput').disabled, spValue: __kit.$('spInput').value };
    await __kit.go(6000);
    out.getsLater = __kit.sentOf('^get$').length;
    out.requests = __kit.serial.requests.length;
    return out;
  });
  t.check('3 a stage port that was allowed before is opened by itself, with DTR raised', s.opened && s.baud === 115200 && s.signals && s.signals.dataTerminalReady === true && s.requests === 0, s);
  t.check('1 the heater button stays disabled until the board has sent its settings', s.before.disabled && s.before.sp && s.before.tip === 'Waiting for the stage.', s.before);
  t.check('5 "get" is sent again every 2 s while the settings are missing', s.gets.length === 3 && s.gets[1] - s.gets[0] >= 2000 && s.gets[2] - s.gets[1] >= 2000, s.gets);
  t.check('5 once the settings arrive the controls unlock and "get" stops', !s.after.disabled && !s.after.sp && s.after.spValue === '25.00' && s.getsLater === 3 && /firmware 0\.9\.9-test/.test(s.status2), s);

  const dog = await t.open({ kit: { granted: true, wdt: 1 } });
  const w = await dog.fn(async () => { await __kit.go(1200); return { hint: __kit.text('hint'), log: __kit.logText(), power: __kit.$('powerBtn').disabled }; });
  t.check('E a board that says its watchdog restarted it ("wdt") gets a plain sentence, once', w.hint === 'The stage restarted itself after it stopped responding. The heater is off.'
    && w.log.filter(l => l === w.hint).length === 1 && !w.power, w);

  const other = await t.open({ kit: { granted: true, vid: 0x2341, pid: 0x0043 } });
  const o = await other.fn(async () => { await __kit.go(1500); return { opened: __kit.port.opens, status: __kit.text('statusText') }; });
  t.check('3 a serial device that is not the stage is never opened by itself', o.opened === 0 && o.status === 'Not connected', o);

  const busy = await t.open({ kit: { granted: false, busy: true } });
  const b = await busy.fn(async () => {
    __kit.click('connectBtn');
    await __kit.go(100);
    const hint = __kit.text('hint'), shown = __kit.shown('hint');
    await __kit.go(6200);
    return { hint, shown, later: __kit.shown('hint'), log: __kit.logText(), status: __kit.text('statusText') };
  });
  t.check('26 a board in use elsewhere: "Couldn’t connect: another window is already using the board. Close that one and try again."',
    b.shown && b.hint === 'Couldn’t connect: another window is already using the board. Close that one and try again.' && b.status === 'Not connected', b);
  t.check('26 the hint goes away after about 6 s and is kept in the log', !b.later && b.log.some(l => l.startsWith('Couldn’t connect: another window is already using the board')), b);

  const sig = await t.open({ kit: { granted: false, failSignals: true } });
  const g = await sig.fn(async () => {
    __kit.click('connectBtn');
    await __kit.go(100);
    return { opens: __kit.port.opens, closes: __kit.port.closes, opened: __kit.port.opened, status: __kit.text('statusText'), hint: __kit.text('hint') };
  });
  t.check('3 if raising DTR fails after opening, the port is closed again', g.opens === 1 && g.closes === 1 && !g.opened && g.status === 'Not connected' && /^Couldn’t connect/.test(g.hint), g);

  const cancel = await t.open({ kit: { granted: false } });
  const c = await cancel.fn(async () => {
    __kit.serial.choose = null;
    __kit.click('connectBtn');
    await __kit.go(100);
    return { hint: __kit.shown('hint'), status: __kit.text('statusText') };
  });
  t.check('3 closing the port chooser without picking is not an error', !c.hint && c.status === 'Not connected', c);

  // The chooser is open while the board connects by itself: the pick must not open it twice.
  const race = await t.open({ kit: { granted: false } });
  const r = await race.fn(async () => {
    let release;
    __kit.serial.gate = new Promise(res => { release = res; });
    __kit.click('connectBtn');
    await __kit.go(50);
    __kit.serial.granted.push(__kit.port);
    __kit.fire('connect', __kit.port);
    await __kit.go(1200);
    const mid = { opens: __kit.port.opens, status: __kit.text('statusText') };
    release();
    await __kit.go(1200);
    return { mid, opens: __kit.port.opens, closes: __kit.port.closes, status: __kit.text('statusText'), oil: __kit.text('oilVal') };
  });
  t.check('3 a connection made while the chooser was open is kept, not opened twice', r.mid.opens === 1 && r.opens === 1 && r.closes === 0 && /^Connected/.test(r.status), r);
});

test('heater button', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, btn = __kit.$('powerBtn');
    const snap = () => ({ text: btn.textContent, disabled: btn.disabled, cls: btn.className, at: __kit.now() });
    await __kit.go(1200);
    out.idle = snap();
    out.tile0 = [__kit.text('heatVal'), __kit.text('modeSub'), __kit.text('heatSub')];

    out.tOn = __kit.now();
    __kit.click('powerBtn'); __kit.click('powerBtn');
    out.turningOn = snap();
    await __kit.go(0);
    out.onLines = __kit.sent(out.tOn);
    await __kit.go(1000);
    out.on = snap();
    out.tile1 = [__kit.text('heatVal'), __kit.text('modeSub'), __kit.text('heatSub')];
    out.duty1 = AUTOOPTICS.dev.latest.duty;

    __kit.board.s.tb = 24.99; __kit.board.s.integ = 0.3;
    await __kit.go(2000);
    out.tile2 = [__kit.text('heatVal'), __kit.text('modeSub'), __kit.text('heatSub')];
    out.duty2 = AUTOOPTICS.dev.latest.duty;
    out.blkErr = __kit.text('blkErr');
    __kit.board.s.tb = 25.09;                 // inside the 0.15 band: still "Holding"
    await __kit.go(1000);
    out.tile3 = __kit.text('modeSub');
    __kit.board.s.tb = 25.6;
    await __kit.go(1000);
    out.tile4 = __kit.text('modeSub');
    __kit.board.s.tb = 24.99;

    // Thirty seconds of holding: the screen's pings must keep the board's link watchdog fed.
    await __kit.go(30000);
    out.tripAfterHold = __kit.board.s.trip; out.pings = __kit.sentOf('^ping$').length; out.stillOn = __kit.board.s.mode;

    out.tOff = __kit.now();
    __kit.click('powerBtn');
    out.turningOff = snap();
    await __kit.go(0);
    out.offLines = __kit.sentOf('^off$', out.tOff).map(r => r.at - out.tOff);
    await __kit.go(1000);
    out.justOff = snap(); out.justOffTip = btn.title;
    __kit.click('powerBtn');                  // too soon: nothing may be sent
    await __kit.go(600);
    out.tooSoon = __kit.sentOf('^mode', out.tOff).length;
    await __kit.go(600);                      // 2.2 s after the off click
    out.ready = snap();
    __kit.click('powerBtn');
    await __kit.go(1000);
    out.backOn = snap();
    out.modeAfterOff = __kit.sentOf('^mode (pi|man)', out.tOff).map(r => r.at - out.tOff);

    // Off, then straight away another control that would ask for heat (the board has not yet said it is off).
    out.tOff2 = __kit.now();
    __kit.click('powerBtn');
    document.querySelector('#modeSeg [data-mode=man]').click();
    await __kit.go(1000);
    document.querySelector('#modeSeg [data-mode=pi]').click();
    await __kit.go(1200);
    out.sneak = __kit.sentOf('^mode', out.tOff2).length; out.sneakMode = __kit.board.s.mode;
    __kit.click('powerBtn');
    await __kit.go(1100);

    // A board that does not answer: the waiting label gives up after 3 s.
    __kit.board.knobs.deaf = true;
    out.tDeaf = __kit.now();
    __kit.click('powerBtn');
    out.deaf0 = snap();
    await __kit.go(2000);
    out.deaf2 = snap();
    await __kit.go(1200);
    out.deaf3 = snap();
    __kit.board.knobs.deaf = false;
    out.all = __kit.board.rx.map(r => [r.at, r.line]);
    return out;
  });
  t.check('1 off: "Turn heater on", enabled once the board is ready', s.idle.text === 'Turn heater on' && !s.idle.disabled, s.idle);
  t.check('22 heater tile when off: headline "Off", "0 % power"', s.tile0[0] === 'Off' && s.tile0[2] === '0 % power', s.tile0);
  t.check('1 turning on: label "Turning on…", disabled, and a double click sends one "mode pi"',
    s.turningOn.text === 'Turning on…' && s.turningOn.disabled && s.onLines.filter(l => l === 'mode pi').length === 1 && !s.onLines.some(l => /^sp |^duty /.test(l)), [s.turningOn, s.onLines]);
  t.check('1 once the board reports it, the button reads "Turn heater off" in red', s.on.text === 'Turn heater off' && !s.on.disabled && s.on.cls === 'stop', s.on);
  t.check('22 heater tile when heating: "On", "Heating to 25.00 °C"', s.tile1[0] === 'On' && s.tile1[1] === 'Heating to 25.00 °C', s.tile1);
  const est = d => `${(d * 100).toFixed(0)} % power` + (d > 0 ? ` · ≈${(d * 0.5).toFixed(2)} A, ${(d * 0.5 * 0.5 * 1.27).toFixed(2)} W (estimated)` : '');
  t.check('22 third line reads like "85 % power · ≈0.43 A, 0.27 W (estimated)" and matches the board', s.tile1[2] === est(s.duty1) && s.tile2[2] === est(s.duty2), [s.tile1[2], est(s.duty1)]);
  t.check('22 within 0.05 °C of the setpoint it reads "Holding 25.00 °C"', s.tile2[1] === 'Holding 25.00 °C' && s.tile3 === 'Holding 25.00 °C', [s.tile2, s.tile3]);
  t.check('22 above the setpoint it reads "Cooling to 25.00 °C"', s.tile4 === 'Cooling to 25.00 °C', s.tile4);
  t.check('21 block tile keeps "x.xx °C from setpoint" while holding', /^[+−]0\.0\d °C from setpoint$/.test(s.blkErr), s.blkErr);
  t.check('B the screen keeps talking, so 30 s of holding does not trip the link fault', s.tripAfterHold === 0 && s.stillOn === 'pi' && s.pings >= 10, [s.tripAfterHold, s.stillOn, s.pings]);
  t.check('1 "off" is sent the instant the button is clicked', s.offLines.length === 1 && s.offLines[0] === 0 && s.turningOff.text === 'Turning off…' && s.turningOff.disabled, [s.offLines, s.turningOff]);
  t.check('1 for 2 s after "off" the button cannot turn the heater on', s.justOff.text === 'Turn heater on' && s.justOff.disabled && s.tooSoon === 0, [s.justOff, s.justOffTip, s.tooSoon]);
  t.check('1 after 2 s it works again', !s.ready.disabled && s.backOn.text === 'Turn heater off' && s.modeAfterOff.length === 1 && s.modeAfterOff[0] >= 2000, [s.ready, s.modeAfterOff]);
  let lastOff = -Infinity, soonest = Infinity;
  for (const [at, line] of s.all) {
    if (line === 'off' || line === 'mode off') lastOff = at;
    else if (/^mode (pi|man)/.test(line)) soonest = Math.min(soonest, at - lastOff);
  }
  t.check('1 right after "off", switching Hold/Manual does not turn the heater back on', s.sneak === 0 && s.sneakMode === 'off', [s.sneak, s.sneakMode]);
  t.check('1 no "on" was ever sent within 2 s of an "off"', soonest >= 2000, soonest);
  t.check('1 with no answer from the board the waiting label gives up after 3 s', s.deaf0.text === 'Turning off…' && s.deaf2.text === 'Turning off…' && s.deaf2.disabled
    && s.deaf3.text === 'Turn heater off' && !s.deaf3.disabled, [s.deaf0, s.deaf2, s.deaf3]);
});

test('setpoint and manual power', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, sp = __kit.$('spInput');
    await __kit.go(1200);
    out.boxes0 = [__kit.shown('holdBox'), __kit.shown('manBox')];
    out.caption = document.querySelector('#holdBox .muted').textContent;

    // Typed and committed: sent at once, shown at once.
    let t0 = __kit.now();
    __kit.change('spInput', '26');
    await __kit.go(0);
    out.sent1 = __kit.sent(t0).filter(l => l.startsWith('sp'));
    await __kit.go(1100);
    out.shown1 = sp.value; out.board1 = __kit.board.s.sp;

    // The board is slow to take it: old telemetry must not put the old number back.
    __kit.board.knobs.holdSp = true;
    t0 = __kit.now();
    __kit.click('spUp'); __kit.click('spUp'); __kit.click('spDown'); __kit.click('spUp');
    await __kit.go(0);
    out.nudges = __kit.sent(t0).filter(l => l.startsWith('sp'));
    out.pending0 = sp.value;
    await __kit.go(2000);
    out.pending2 = sp.value;
    await __kit.go(1500);
    out.afterGiveUp = sp.value;
    __kit.board.knobs.holdSp = false;

    // Too high: caught here, said in plain words, field put back.
    t0 = __kit.now();
    __kit.change('spInput', '45');
    await __kit.go(0);
    out.high = { sent: __kit.sent(t0).filter(l => l.startsWith('sp')), hint: __kit.text('hint'), value: sp.value };

    // The board itself refuses (its limit is lower than the screen knows), while the field still has the focus.
    __kit.board.s.tmax = 30;
    __kit.type('spInput', '35');
    sp.dispatchEvent(new Event('change', { bubbles: true }));
    out.focusBefore = document.activeElement === sp;
    await __kit.go(50);
    out.refused = { value: sp.value, focused: document.activeElement === sp, hint: __kit.text('hint'), log: __kit.logText()[0] };
    __kit.board.s.tmax = 40;
    sp.blur();
    await __kit.go(6200);
    out.hintGone = !__kit.shown('hint');

    // Manual from off sends the mode and the slider's power.
    __kit.click(document.querySelector('#modeSeg [data-mode=man]').id = 'manBtn');
    out.boxes1 = [__kit.shown('holdBox'), __kit.shown('manBox')];
    out.caption2 = document.querySelector('#manBox .muted').textContent;
    const range = __kit.$('dutyRange');
    range.value = '30'; range.dispatchEvent(new Event('input', { bubbles: true })); range.dispatchEvent(new Event('change', { bubbles: true }));
    await __kit.go(0);
    out.sliderWhileOff = __kit.sentOf('^duty').length;
    t0 = __kit.now();
    __kit.click('powerBtn');
    await __kit.go(1100);
    out.manStart = __kit.sent(t0).filter(l => !/^ping/.test(l));
    out.manTile = [__kit.text('heatVal'), __kit.text('modeSub')];
    // Moving the slider in Manual sends the power.
    t0 = __kit.now();
    range.value = '40'; range.dispatchEvent(new Event('input', { bubbles: true })); range.dispatchEvent(new Event('change', { bubbles: true }));
    await __kit.go(1100);
    out.manMove = __kit.sent(t0).filter(l => l.startsWith('duty'));
    // The board changes its own power (say the max-power limit bites): the slider follows.
    __kit.board.s.man = 0.2;
    await __kit.go(4000);
    out.follow = [range.value, __kit.text('dutyLabel')];

    // Manual to Hold while running, and back: only the mode goes out.
    document.querySelector('#modeSeg [data-mode=pi]').id = 'piBtn';
    t0 = __kit.now();
    __kit.click('piBtn');
    out.pressedAtOnce = __kit.$('piBtn').getAttribute('aria-pressed');
    await __kit.go(1100);
    out.toHold = __kit.sent(t0).filter(l => !/^ping/.test(l));
    t0 = __kit.now();
    __kit.click('manBtn');
    await __kit.go(1100);
    out.toMan = __kit.sent(t0).filter(l => !/^ping/.test(l));
    out.modeNow = __kit.board.s.mode;
    out.sliderAfter = range.value; out.boardDuty = Math.round(__kit.board.s.duty * 100);
    return out;
  });
  t.check('24 Hold shows the setpoint row only, with its one-line caption', s.boxes0[0] && !s.boxes0[1]
    && s.caption === 'The heater holds the block at this temperature. The oil runs a little cooler.', [s.boxes0, s.caption]);
  t.check('10 a changed setpoint is sent at once, with no Set button', s.sent1.join() === 'sp 26.000' && s.shown1 === '26.00' && s.board1 === 26, s.sent1);
  t.check('10 − and + work from the value just asked for, not the last one reported', s.nudges.join() === 'sp 26.100,sp 26.200,sp 26.100,sp 26.200', s.nudges);
  t.check('10 the field keeps what was asked for until the board reports it', s.pending0 === '26.20' && s.pending2 === '26.20', [s.pending0, s.pending2]);
  t.check('10 with no word from the board after 3 s it shows the board\'s value again', s.afterGiveUp === '26.00', s.afterGiveUp);
  t.check('26 a setpoint above the limit: "Setpoint must be 39 °C or lower (1 °C under the cutoff)."', s.high.sent.length === 0 && s.high.value === '26.00'
    && s.high.hint === 'Setpoint must be 39 °C or lower (1 °C under the cutoff).', s.high);
  t.check('10 when the board refuses, the field is put back even while it has the focus', s.focusBefore && s.refused.focused && s.refused.value === '26.00', s.refused);
  t.check('26 a refusal is said in plain words and kept in the log', /^Setpoint must be/.test(s.refused.hint) && /^refused: setpoint/.test(s.refused.log) && s.hintGone, s.refused);
  t.check('24 Manual shows the slider only', !s.boxes1[0] && s.boxes1[1] && s.caption2 === 'The heater runs at this power. Nothing controls the temperature.', [s.boxes1, s.caption2]);
  t.check('14 moving the slider with the heater off sends nothing', s.sliderWhileOff === 0, s.sliderWhileOff);
  t.check('14 Manual started from off sends the mode and the slider\'s power', s.manStart.join() === 'mode man,duty 0.300' && s.manTile.join() === 'On,Manual', [s.manStart, s.manTile]);
  t.check('14 moving the slider in Manual sends the power', s.manMove.join() === 'duty 0.400', s.manMove);
  t.check('14 the slider follows the board\'s power when it is not being moved', s.follow[0] === '20' && s.follow[1] === '20 %', s.follow);
  t.check('14 Manual → Hold and Hold → Manual while running send only the mode', s.toHold.join() === 'mode pi' && s.toMan.join() === 'mode man' && s.modeNow === 'man', [s.toHold, s.toMan]);
  t.check('14 the choice shows pressed at once and the slider lands on the carried-over power', s.pressedAtOnce === 'true' && +s.sliderAfter === s.boardDuty, [s.pressedAtOnce, s.sliderAfter, s.boardDuty]);
});

test('fault banner', async t => {
  const p = await t.open({ kit: { granted: true } });
  const want = {
    1: 'Heater turned off: the oil sensor isn’t reading. Check its two wires.',
    2: 'Heater turned off: the block sensor isn’t reading. Check its two wires.',
    4: 'Heater turned off: it reached 41.2 °C, above the 40 °C limit. Let it cool down.',
    8: 'Heater turned off: the sensor board isn’t answering. Check the small cable between the boards.',
    16: 'Heater turned off: the stage lost contact with this computer. Did it go to sleep?',
    32: 'Heater turned off: the block didn’t warm up at full power, or the oil read hotter than the block. Check that the block sensor is in the block and the heater supply is on.',
  };
  const got = await p.fn(async bits => {
    await __kit.go(1200);
    const out = { shownAtStart: __kit.shown('banner') };
    for (const bit of bits) {
      const k = __kit.board.knobs, s = __kit.board.s;
      if (bit === 4) s.tb = 41.25; else if (bit === 1) k.nullOil = true; else if (bit === 2) k.nullBlk = true; else k.forceLive = bit;
      s.trip = bit;
      await __kit.go(1100);
      const live = { text: __kit.text('bannerText'), shown: __kit.shown('banner'), button: __kit.shown('clearBtn'), role: __kit.$('banner').getAttribute('role'),
                     power: __kit.text('powerBtn'), powerOff: __kit.$('powerBtn').disabled, tile: __kit.text('modeSub') };
      if (bit === 4) s.tb = 30;
      k.nullOil = k.nullBlk = false; k.forceLive = 0;
      await __kit.go(1100);
      const gone = { text: __kit.text('bannerText'), button: __kit.shown('clearBtn'), label: __kit.text('clearBtn'), power: __kit.text('powerBtn') };
      const t0 = __kit.now();
      __kit.click('clearBtn');
      await __kit.go(1100);
      out[bit] = { live, gone, sent: __kit.sent(t0).filter(l => l === 'clear').length, after: __kit.shown('banner'), powerAfter: __kit.$('powerBtn').disabled };
    }
    // A fault that is present but did not trip anything (the heater was off): no button to press.
    __kit.board.knobs.nullBlk = true;
    await __kit.go(1100);
    out.liveOnly = { text: __kit.text('bannerText'), button: __kit.shown('clearBtn'), blk: __kit.text('blkVal') };
    __kit.board.knobs.nullBlk = false;
    await __kit.go(1100);
    out.liveGone = __kit.shown('banner');
    return out;
  }, Object.keys(want).map(Number));
  for (const bit of Object.keys(want)) {
    const g = got[bit];
    t.check(`25 fault ${bit}: "${want[bit]}"`, g.live.shown && g.live.text === want[bit] && g.live.role === 'alert', g.live.text);
    t.check(`25 fault ${bit}: no button while the cause is there; then "Clear fault" sends "clear"`,
      !g.live.button && g.gone.button && g.gone.label === 'Clear fault' && g.sent === 1 && !g.after, g);
    t.check(`1 fault ${bit}: the heater button reads "Heater off (fault)" and is disabled until cleared`,
      g.live.power === 'Heater off (fault)' && g.live.powerOff && g.gone.power === 'Heater off (fault)' && !g.powerAfter, [g.live.power, g.gone.power, g.powerAfter]);
  }
  t.check('25 a fault that tripped nothing shows the sentence without a button, and clears by itself', !got.shownAtStart
    && got.liveOnly.text === want[2] && !got.liveOnly.button && got.liveOnly.blk === '–' && !got.liveGone, got.liveOnly);
});

test('stale readings and unplugging', async t => {
  const p = await t.open({ kit: { granted: true }, before: seedOil });
  const s = await p.fn(async () => {
    const out = {};
    const D = AUTOOPTICS.dev;
    await __kit.go(70000);
    out.fresh = { err: D.latest.eo !== null, match: !__kit.$('matchBtn').disabled, opacity: getComputedStyle(__kit.$('tiles')).opacity, notice: __kit.shown('notice') };
    out.n0 = D.samples.length; out.seg0 = D.latest.seg; out.x0 = D.latest.x;

    __kit.click('powerBtn');
    await __kit.go(1100);
    __kit.board.knobs.silent = true;
    await __kit.go(4200);
    __kit.$('tiles').style.transition = 'none';
    out.stale = { cls: __kit.$('tiles').className, opacity: getComputedStyle(__kit.$('tiles')).opacity, notice: __kit.text('noticeText'), shown: __kit.shown('notice'),
                  status: __kit.text('statusText'), match: __kit.$('matchBtn').disabled, matchTip: __kit.$('matchBtn').title, hint: __kit.text('matchHint'),
                  power: [__kit.text('powerBtn'), __kit.$('powerBtn').disabled] };
    const before = D.matches.length;
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'm', bubbles: true }));
    __kit.click('matchBtn');
    out.matchWhileStale = D.matches.length - before;
    __kit.board.knobs.silent = false;
    await __kit.go(1100);
    out.back = { cls: __kit.$('tiles').className, shown: __kit.shown('notice'), match: __kit.$('matchBtn').disabled };

    // Another serial device is unplugged: nothing to do with us.
    __kit.fire('disconnect', __kit.otherPort);
    await __kit.go(100);
    out.otherGone = __kit.text('statusText');

    // Ours is unplugged.
    __kit.unplug();
    await __kit.go(100);
    out.unplugged = { status: __kit.text('statusText'), pill: __kit.$('status').className, notice: __kit.text('noticeText'), shown: __kit.shown('notice'),
                      closed: !__kit.port.opened, power: __kit.$('powerBtn').disabled, oil: __kit.text('oilVal'), readings: D.samples.length > 60 };
    await __kit.go(30000);
    __kit.replug();
    await __kit.go(1300);
    out.replugged = { status: __kit.text('statusText'), notice: __kit.shown('notice'), opens: __kit.port.opens, seg: D.latest.seg, gap: D.latest.x - out.x0,
                      err: D.latest.eo, trend: __kit.text('oilSub'), kept: D.samples.length > out.n0 };
    await __kit.go(22000);
    out.errBack = D.latest.eo !== null;

    // The board restarts by itself (its clock starts again from zero).
    const xBefore = D.latest.x, segBefore = D.latest.seg;
    __kit.board.restart();
    await __kit.go(1100);
    out.restart = { seg: D.latest.seg - segBefore, dx: D.latest.x - xBefore, log: __kit.logText().includes('The board restarted'), err: D.latest.eo };
    let ordered = true;
    for (let i = 1; i < D.samples.length; i++) if (!(D.samples[i].x > D.samples[i - 1].x)) ordered = false;
    out.ordered = ordered;
    out.runs = document.querySelectorAll('#tempChart path')[1].getAttribute('d').split('M').length - 1;

    // Disconnect on purpose, then a plug-in event: it must stay disconnected.
    __kit.click('connectBtn');
    await __kit.go(400);
    out.manual = { status: __kit.text('statusText'), closed: !__kit.port.opened, sentOff: __kit.sent().slice(-1)[0], notice: __kit.shown('notice') };
    __kit.fire('connect', __kit.port);
    await __kit.go(1500);
    out.stayedOff = __kit.text('statusText');
    return out;
  });
  t.check('2 fresh readings: tiles at full strength, no banner', s.fresh.opacity === '1' && !s.fresh.notice && s.fresh.match && s.fresh.err, s.fresh);
  t.check('2 after 3 s without readings the tiles dim to 0.4', /\bold\b/.test(s.stale.cls) && s.stale.opacity === '0.4', s.stale);
  t.check('2 stale banner: "No readings for 4 s, so the numbers below are out of date. After 10 s without contact the stage switches its heater off."',
    s.stale.shown && s.stale.notice === 'No readings for 4 s, so the numbers below are out of date. After 10 s without contact the stage switches its heater off.', s.stale.notice);
  t.check('2 Match is disabled while stale, by button and by M', s.stale.match && s.matchWhileStale === 0 && s.stale.hint === 'Waiting for a fresh reading.', [s.stale.match, s.matchWhileStale, s.stale.hint]);
  t.check('2 the heater can still be turned off while stale', s.stale.power[0] === 'Turn heater off' && s.stale.power[1] === false, s.stale.power);
  t.check('2 it all comes back with the next reading', !/\bold\b/.test(s.back.cls) && !s.back.shown && !s.back.match, s.back);
  t.check('3 another serial device being unplugged is ignored', /^Connected/.test(s.otherGone), s.otherGone);
  t.check('3 unplugged: status "Board unplugged" in red, port closed, readings kept', s.unplugged.status === 'Board unplugged' && /\bstale\b/.test(s.unplugged.pill)
    && s.unplugged.closed && s.unplugged.oil === '–' && s.unplugged.readings, s.unplugged);
  t.check('3 unplugged banner: "The stage was unplugged. Its heater switches off within 10 seconds. Plug it back in to carry on."',
    s.unplugged.shown && s.unplugged.notice === 'The stage was unplugged. Its heater switches off within 10 seconds. Plug it back in to carry on.', s.unplugged.notice);
  t.check('3 plugging it back in reconnects by itself', /^Connected/.test(s.replugged.status) && !s.replugged.notice && s.replugged.opens === 2 && s.replugged.kept, s.replugged);
  t.check('9 a reconnect starts a new run of readings and moves the time axis on by the real gap', s.replugged.seg === s.seg0 + 1 && s.replugged.gap > 35 && s.replugged.gap < 45, [s.replugged.seg, s.replugged.gap]);
  t.check('9 uncertainty and trend use only the new run: none until it has enough readings', s.replugged.err === null && s.replugged.trend.trim() === '' && s.errBack, [s.replugged.err, s.replugged.trend, s.errBack]);
  t.check('9 a board restart also starts a new run, and time never goes backwards', s.restart.seg === 1 && s.restart.dx >= 1 && s.restart.dx < 3 && s.restart.log && s.restart.err === null && s.ordered, s.restart);
  t.check('9 the plot leaves a gap between runs instead of joining them', s.runs === 3, s.runs);
  t.check('3 Disconnect turns the heater off, closes the port and shows no alarm', s.manual.status === 'Not connected' && s.manual.closed && s.manual.sentOff === 'off' && !s.manual.notice, s.manual);
  t.check('3 after Disconnect a plug-in does not reconnect by itself', s.stayedOff === 'Not connected', s.stayedOff);
});

test('bad lines from the board', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    await __kit.go(2200);
    const D = AUTOOPTICS.dev, n0 = D.samples.length;
    __kit.board.emit('{"cfg":1,"fw":"x"}');             // settings with the numbers missing
    __kit.board.emit('{"cfg":1,"fw":"x"}');
    __kit.board.emit('{"t":"soon","oil":1}');           // a reading without a usable time
    __kit.board.emit('{not json');
    __kit.board.emit('null');
    __kit.board.emit('{"msg":"hello"}');
    await __kit.go(100);
    const log = __kit.logText();
    await __kit.go(3000);
    const moved = D.samples.length - n0;
    __kit.board.knobs.nullOil = true;                   // an out-of-range reading now arrives as null
    await __kit.go(2100);
    const nullOil = { oil: __kit.text('oilVal'), match: __kit.$('matchBtn').disabled, hint: __kit.text('matchHint'), idx: __kit.shown('oilIdxRow') };
    return { log, moved, nullOil, cfgFw: D.cfg.fw, errors: log.filter(l => l.startsWith('Screen error:')).length };
  });
  t.check('4 a line the screen cannot use is logged as "Screen error: …" and reading carries on', s.errors === 2 && s.moved >= 3 && s.log.includes('hello') && s.cfgFw === '0.9.9-test', s);
  t.check('4 the same error twice in a row is logged once', s.log.filter(l => /settings are missing/.test(l)).length === 1, s.log);
  t.check('2 a missing oil reading shows "–" and disables Match', s.nullOil.oil === '–' && s.nullOil.match && s.nullOil.hint === 'Waiting for an oil temperature.', s.nullOil);
});

test('wiring check', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    await __kit.go(1200);
    const out = {};
    const run = async diag => {
      __kit.board.knobs.diag = diag;
      const before = __kit.logText().length;
      __kit.click('diagBtn');
      await __kit.go(100);
      const log = __kit.logText();
      return { lines: log.slice(0, log.length - before), hint: __kit.text('hint') };
    };
    const base = { diag: 1, ok: 1, a0_v: 0.331, a1_v: 0.336, a2_v: 0.004, a3_v: 0.003, vref_v: 3.297, vref_push_v: 3.297, avdd_v: 3.301 };
    out.good = await run(base);
    out.notOk = await run(Object.assign({}, base, { ok: 0, vref_v: 0.4, vref_push_v: 0.4 }));
    out.noRef = await run(Object.assign({}, base, { vref_v: null }));
    out.pushNull = await run(Object.assign({}, base, { vref_v: 0.4, vref_push_v: null }));
    out.pushSame = await run(Object.assign({}, base, { vref_v: 0.4, vref_push_v: 0.41 }));
    out.pushMoved = await run(Object.assign({}, base, { vref_v: 0.4, vref_push_v: 2.0 }));
    out.nullInput = await run(Object.assign({}, base, { a0_v: null }));
    // Refused while the heater is on.
    __kit.click('powerBtn');
    await __kit.go(1100);
    __kit.board.knobs.diag = null;
    __kit.click('diagBtn');
    await __kit.go(100);
    out.whileOn = __kit.text('hint');
    return out;
  });
  const all = o => o.lines.join(' | ');
  t.check('13 a good board: both sensors "Looks right."', /A0 \(block\).*Looks right\./.test(all(s.good)) && /A1 \(oil\).*Looks right\./.test(all(s.good)) && s.good.hint === 'Wiring check: both sensors look right.', s.good);
  t.check('13 a check that did not complete says so and draws no conclusions about Ref+ or Ref−', /couldn’t run/.test(all(s.notOk)) && !/Ref[+−]/.test(all(s.notOk)) && /couldn’t run/.test(s.notOk.hint), s.notOk);
  t.check('13 a missing reference reading is treated the same way', /couldn’t run/.test(all(s.noRef)) && !/Ref[+−]/.test(all(s.noRef)) && !/NaN|null/.test(all(s.noRef)), s.noRef);
  t.check('13 a missing follow-up reading is not reported as "did not move"', /gave no reading, so it cannot tell/.test(all(s.pushNull)) && !/did not move/.test(all(s.pushNull)), s.pushNull);
  t.check('13 "did not move" and "not connected" are still told apart when the reading is there', /did not move it/.test(all(s.pushSame)) && /not connected to anything/.test(all(s.pushMoved)), [all(s.pushSame), all(s.pushMoved)]);
  t.check('13 a missing input reading is reported, not skipped or shown as NaN', /A0 \(block\) gave no reading/.test(all(s.nullInput)) && !/NaN/.test(all(s.nullInput)), s.nullInput);
  t.check('26 a wiring check with the heater on: "Turn the heater off first, then try again."', s.whileOn === 'Turn the heater off first, then try again.', s.whileOn);
});

test('matches', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(25000);
    out.hintNoOil = __kit.text('matchHint');
    __kit.click('matchBtn');                              // before the oil's numbers are typed in
    await __kit.go(100);
    out.first = { n: D.matches[0].n, done: __kit.text('matchDone'), flash: __kit.$('matchBtn').classList.contains('flash'), cell: document.querySelector('#matchBody tr td:nth-child(7)').textContent };
    await __kit.go(700);
    out.flashGone = !__kit.$('matchBtn').classList.contains('flash');
    __kit.change('nRef', '1.7'); __kit.change('tRef', '25'); __kit.change('dndt', '0.00068');
    out.signWarn = [__kit.shown('dndtWarn'), __kit.text('dndtWarn'), getComputedStyle(__kit.$('dndtWarn')).color !== getComputedStyle(__kit.$('nErr')).color];
    __kit.change('dndt', '-0.00068');
    out.signOk = __kit.shown('dndtWarn');
    out.fill = [__kit.shown('matchFillBtn'), __kit.text('matchFillBtn')];
    __kit.click('matchFillBtn');
    out.filled = { n: D.matches[0].n, cell: document.querySelector('#matchBody tr td:nth-child(7)').textContent, btn: __kit.shown('matchFillBtn') };
    out.oilTile = { shown: __kit.shown('oilIdxRow'), text: __kit.text('oilIdx'), now: __kit.text('nNow'), errSize: parseFloat(getComputedStyle(document.querySelector('#oilVal .err')).fontSize) / parseFloat(getComputedStyle(__kit.$('oilVal')).fontSize),
                    oilSize: getComputedStyle(__kit.$('oilVal')).fontSize, blkSize: getComputedStyle(__kit.$('blkVal')).fontSize,
                    nErr: __kit.text('nErr'), sub: __kit.text('oilSub'), subSize: getComputedStyle(__kit.$('oilSub')).fontSize, tip: __kit.$('oilTile').title };
    await __kit.go(3000);
    out.doneGone = __kit.text('matchDone');
    return out;
  });
  t.check('11 a match with no oil numbers saves the temperature and says so beside the button', s.first.n === null && /^Match 1 saved: \d\d\.\d\d\(\d+\) °C$/.test(s.first.done) && s.first.cell === '–', s.first);
  t.check('11 the button flashes, briefly', s.first.flash && s.flashGone, [s.first.flash, s.flashGone]);
  t.check('11 the confirmation goes after 3 s', s.doneGone === '', s.doneGone);
  t.check('12 a positive coefficient shows the sign warning, in the warning colour', s.signWarn[0] && s.signWarn[2]
    && s.signWarn[1] === 'Check the sign: index falls as oil warms, so this should be negative, e.g. −0.00068.' && !s.signOk, s.signWarn);
  t.check('18 one button: "Work out the index for 1 earlier match", and it does', s.fill[0] && s.fill[1] === 'Work out the index for 1 earlier match'
    && typeof s.filled.n === 'number' && /^1\.70\d{2}\(\d\)$/.test(s.filled.cell) && !s.filled.btn, [s.fill, s.filled]);
  t.check('20 the oil tile shows the index on a second large line once the oil numbers are in', s.oilTile.shown && /^1\.70\d{2}\(\d\)$/.test(s.oilTile.text) && s.oilTile.text === s.oilTile.now, s.oilTile);
  t.check('20 the bracket is drawn the same size as the digits it belongs to', Math.abs(s.oilTile.errSize - 1) < 0.01, s.oilTile.errSize);
  t.check('20 block temperature is drawn the same size as oil temperature', s.oilTile.blkSize === s.oilTile.oilSize, [s.oilTile.oilSize, s.oilTile.blkSize]);
  t.check('21 tile sub-line is the trend in plain words at 14 px; resistance is in the tooltip', /^(steady|warming \d\.\d\d °C\/min|cooling \d\.\d\d °C\/min)$/.test(s.oilTile.sub)
    && s.oilTile.subSize === '14px' && /Sensor: \d+\.\d{3} kΩ\./.test(s.oilTile.tip), s.oilTile);
  t.check('29 the oil card explains the brackets in one line, and asks for the ± from the bottle while it is missing',
    s.oilTile.nErr === 'Brackets = uncertainty in the last digit. Type the ± from the bottle to include it.', s.oilTile.nErr);

  // The keyboard: real key presses through the browser.
  await p.run('document.activeElement && document.activeElement.blur()');
  await p.key('m');
  await p.key('m', { repeat: true });
  await p.key('m', { repeat: true });
  const k = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(100);
    out.afterM = D.matches.length; out.done = __kit.text('matchDone'); out.hint = __kit.text('matchHint');
    __kit.$('mGrain').focus();
    out.hintInField = __kit.text('matchHint');
    return out;
  });
  await p.key('m');                 // typing in the Grain box: not a match
  await p.key('Enter');
  const k2 = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    out.count = D.matches.length; out.blurred = document.activeElement !== __kit.$('mGrain'); out.hint = __kit.text('matchHint');
    return out;
  });
  await p.key('m');
  const k3 = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, body = __kit.$('matchBody');
    await __kit.go(100);
    out.count = D.matches.length; out.ids = D.matches.map(m => m.id);
    // Typing in the table while readings keep arriving: the row must not be rebuilt under the cursor.
    const input = body.querySelector('tr td:nth-child(3) input');
    out.label = input.getAttribute('aria-label');
    input.focus(); input.value = 'q7';
    await __kit.go(2100);
    out.sameInput = input.isConnected && document.activeElement === input;
    input.dispatchEvent(new Event('change', { bubbles: true }));
    out.saved = D.matches[D.matches.length - 1].grain;
    // Delete the newest with its button (which then has the focus) and check the row really goes.
    const del = body.querySelector('tr button');
    out.delSize = [del.getBoundingClientRect().width, del.getBoundingClientRect().height]; out.delTip = del.title;
    del.focus(); del.click();
    out.rowsAfterDelete = body.querySelectorAll('tr').length; out.afterDelete = D.matches.map(m => m.id);
    __kit.click('matchBtn');
    await __kit.go(100);
    out.idsAfterNew = D.matches.map(m => m.id);
    out.stored = [JSON.parse(localStorage.getItem('autooptics.matches.v1')).map(m => m.id), localStorage.getItem('autooptics.matches.seq')];
    out.marks = Array.from(document.querySelectorAll('#tempChart circle + text')).map(x => x.textContent);
    out.noteAlign = getComputedStyle(body.querySelector('td.note input')).textAlign;
    out.approach = Array.from(body.querySelectorAll('tr td:nth-child(8)')).map(td => td.textContent);
    return out;
  });
  t.check('11 M saves one match; holding the key down does not save more', k.afterM === 2 && /^Match 2 saved: 1\.70\d{2}\(\d\)$/.test(k.done), k);
  t.check('11 with the cursor in a Matches field the hint reads "Press Enter, then M."', k.hintInField === 'Press Enter, then M.' && k.hint === 'Press M the moment the grain’s outline disappears.', k);
  t.check('11 Enter leaves the field, and M works again', k2.count === 2 && k2.blurred && k2.hint === 'Press M the moment the grain’s outline disappears.' && k3.count === 3, [k2, k3.count]);
  t.check('28 table fields have readable labels', k3.label === 'Grain of match 3', k3.label);
  t.check('6 the table is not rebuilt under a field being typed in', k3.sameInput && k3.saved === 'q7', [k3.sameInput, k3.saved]);
  t.check('6 the × button removes its row even though it holds the focus', k3.rowsAfterDelete === 2 && k3.afterDelete.join() === '1,2', k3);
  t.check('6 a deleted match\'s number is never handed out again, and the counter is saved', k3.idsAfterNew.join() === '1,2,4' && k3.stored[0].join() === '1,2,4' && k3.stored[1] === '4', k3.stored);
  t.check('31 × is at least 28 × 28 px and the note is left-aligned', k3.delSize[0] >= 28 && k3.delSize[1] >= 28 && k3.noteAlign === 'left' && k3.delTip === 'Delete this match.', [k3.delSize, k3.noteAlign]);
  t.check('E matches are marked on the temperature plot by number', k3.marks.join() === '1,2,4', k3.marks);
  t.check('21 the table gives the approach in the same plain words as the tile', k3.approach.every(a => /^(steady|warming \d\.\d\d °C\/min|cooling \d\.\d\d °C\/min)$/.test(a)), k3.approach);
});

test('calibrating the oil sensor on gallium', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, K = __kit.board.knobs;
    const tile = () => __kit.text('oilVal');
    __kit.change('nRef', '1.7'); __kit.change('tRef', '25'); __kit.change('dndt', '-0.00068');
    K.fixOil = 29.64;                                     // the sensor reads 0.1246 low at the melt
    await __kit.go(70000);
    out.start = { btn: __kit.$('calGaBtn').disabled, note: __kit.text('calNote'), box: __kit.$('calOil').value, tile: tile(), index: __kit.text('nNow'), open: __kit.$('calBox').open };
    out.before = D.latest.oil;
    await __kit.go(100);
    return out;
  });
  await p.key('g');                                       // the box is shut: G does nothing
  const shut = await p.fn(async () => { await __kit.go(200); return { corr: AUTOOPTICS.dev.cal.oil }; });
  await p.fn(() => { __kit.$('calBox').open = true; });
  await p.key('g');
  const g = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, K = __kit.board.knobs;
    await __kit.go(100);
    out.corr = D.cal.oil; out.how = D.cal.how; out.hint = __kit.text('hint'); out.log = __kit.logText().filter(l => /gallium/i.test(l));
    out.stored = JSON.parse(localStorage.getItem('autooptics.cal.v1'));
    await __kit.go(70000);
    out.after = { oil: D.latest.oil, raw: D.latest.oilRaw, tile: __kit.text('oilVal'), index: __kit.text('nNow'), note: __kit.text('calNote'), box: __kit.$('calOil').value };
    out.calErr = [D.calErrAt(29.7646), D.calErrAt(24.7646)];
    out.csv = D.csvText(D.samples.slice(-1)).split('\n')[1].split(',')[14];
    __kit.click('matchBtn'); await __kit.go(100);
    out.match = { corr: D.matches[0].corr, calC: D.matches[0].calC, cell: document.querySelector('#matchBody tr td:nth-child(7)').textContent };
    // Far from the melt: refused.
    K.fixOil = 24.2; await __kit.go(5000);
    __kit.click('calGaBtn'); await __kit.go(100);
    out.far = { corr: D.cal.oil, hint: __kit.text('hint') };
    // Typed in by hand, then removed.
    __kit.change('calOil', '0.2'); await __kit.go(100);
    out.typed = { corr: D.cal.oil, how: D.cal.how, note: __kit.text('calNote') };
    __kit.change('calOil', '5'); await __kit.go(100);
    out.tooBig = { corr: D.cal.oil, box: __kit.$('calOil').value };
    __kit.change('calOil', '0'); await __kit.go(3000);
    out.removed = { corr: D.cal.oil, at: D.cal.at, note: __kit.text('calNote'), oil: D.latest.oil, raw: D.latest.oilRaw, calErr: D.calErrAt(25) };
    return out;
  });
  t.check('B the box starts shut, with no correction: "No correction yet. The sensor is used as it comes, good to about ±0.26 °C."',
    !s.start.open && !s.start.btn && s.start.box === '0' && s.start.note === 'No correction yet. The sensor is used as it comes, good to about ±0.26 °C.' && /^29\.64\(\d\)$/.test(s.start.tile), s.start);
  t.check('B G does nothing while the box is shut', shut.corr === 0, shut);
  t.check('B with the box open, G at the melt stores 29.7646 minus the reading', Math.abs(g.corr - 0.1246) < 0.001 && g.how === 'gallium' && Math.abs(g.stored.oil - g.corr) < 1e-9, [g.corr, g.stored]);
  t.check('B it says so: "Oil sensor correction set to +0.12 °C, good to about ±0.03 °C." and logs the reading it was taken from',
    g.hint === 'Oil sensor correction set to +0.12 °C, good to about ±0.03 °C.' && g.log.length === 1 && /sensor read 29\.6\d\d °C, correction \+0\.12 °C, good to about ±0\.03 °C at the melt \(the readings were scattering 0\.00\d °C\)$/.test(g.log[0]), [g.hint, g.log]);
  t.check('B from then on every oil reading has the correction added, and the raw reading is kept', Math.abs(g.after.oil - 29.7646) < 0.002 && Math.abs(g.after.raw - 29.64) < 0.002 && /^29\.76\(\d\)$/.test(g.after.tile), g.after);
  t.check('B the note says where it came from, and the box shows it', /^Set from gallium on .+\. It is added to every oil reading from the stage\.$/.test(g.after.note) && g.after.box === '0.1246', g.after);
  t.check('B a corrected sensor is taken as good to 0.03 °C at the melt and 0.06 °C five degrees away', Math.abs(g.calErr[0] - 0.03) < 1e-9 && Math.abs(g.calErr[1] - Math.hypot(0.03, 0.05)) < 1e-9, g.calErr);
  t.check('B so the index is quoted to the fifth decimal near the melt, where it was to the fourth before', /^1\.69\d{2}\(\d\)$/.test(s.start.index) && /^1\.69\d{3}\(\d\)$/.test(g.after.index), [s.start.index, g.after.index]);
  t.check('B readings and matches both record the correction in use; the match is to the fourth decimal, as closely as the eye can judge it', g.csv === '0.1246' && Math.abs(g.match.corr - 0.1246) < 1e-9 && Math.abs(g.match.calC - 0.03) < 0.001 && /^1\.69\d{2}\(\d\)$/.test(g.match.cell), [g.csv, g.match]);
  t.check('B far from 29.76 °C it is refused and nothing changes', Math.abs(g.far.corr - 0.1246) < 0.001 && /^The oil sensor reads 24\.\d\d °C, too far from gallium’s 29\.76 °C for this to be the melt, so nothing was changed\.$/.test(g.far.hint), g.far);
  t.check('B a correction can be typed in, within ±2 °C', g.typed.corr === 0.2 && g.typed.how === 'typed' && /^Typed in on /.test(g.typed.note) && g.tooBig.corr === 0.2 && g.tooBig.box === '0.2', [g.typed, g.tooBig]);
  t.check('B typing 0 removes it: readings are raw again and the sensor is back to ±0.26 °C', g.removed.corr === 0 && g.removed.at === null && g.removed.oil === g.removed.raw && g.removed.calErr === 0.26 && /^No correction yet/.test(g.removed.note), g.removed);

  // The simulator has no sensor to correct.
  const q = await t.open({ kit: { granted: false }, before: `try { localStorage.setItem('autooptics.cal.v1', '{"oil":0.5,"at":"2026-12-19T00:00:00.000Z","how":"gallium"}'); } catch (e) {}` });
  const sim = await q.fn(async () => {
    const D = AUTOOPTICS.dev;
    await __kit.go(300); __kit.click('simBtn'); await __kit.go(5000);
    __kit.$('calBox').open = true; await __kit.go(1100);
    return { btn: __kit.$('calGaBtn').disabled, tip: __kit.$('calGaBtn').title, oil: D.latest.oil, raw: D.latest.oilRaw, corr: D.latest.corr, calErr: D.calErrAt(25), box: __kit.$('calOil').value };
  });
  t.check('B in the simulator the stored correction is left alone and not applied, and the button is off', sim.btn && sim.tip === 'This needs the real stage.' && sim.oil === sim.raw && sim.corr === 0 && sim.calErr === 0.26 && sim.box === '0.5', sim);
});

test('the sense wire setting', async t => {
  // Left out of the screen for now: the stage in use has no sense wire.
  const off = await t.open({ kit: { granted: true } });
  const d = await off.fn(async () => {
    localStorage.setItem('autooptics.tuning.v1', '{"sense":1}');
    await __kit.go(3000); document.querySelector('#tuning').open = true;
    return { shown: __kit.shown('senseRow'), sent: __kit.board.rx.map(r => r.line).filter(l => /^sense/.test(l)), cfg: AUTOOPTICS.dev.cfg.sense };
  });
  t.check('C as released the setting is not shown, and nothing is ever sent for it, even with firmware that has it', !d.shown && d.sent.length === 0 && d.cfg === 0, d);

  // The rest is the screen with the setting switched on, as it will be with a carrier.
  const old = await t.open({ copy: { senseWire: true }, kit: { granted: true, oldFirmware: true } });
  const o = await old.fn(async () => { await __kit.go(3000); document.querySelector('#tuning').open = true; return { shown: __kit.shown('senseRow'), sent: __kit.board.rx.map(r => r.line).filter(l => /^sense/.test(l)) }; });
  t.check('C firmware that does not know about the sense wire: the setting is not shown and nothing is sent', !o.shown && o.sent.length === 0, o);

  const p = await t.open({ copy: { senseWire: true }, kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(3000); document.querySelector('#tuning').open = true;
    out.start = { shown: __kit.shown('senseRow'), value: __kit.$('sense').value, tip: __kit.$('sense').closest('.field').title };
    __kit.change('sense', '1'); await __kit.go(1500);
    out.on = { sent: __kit.board.rx.map(r => r.line).filter(l => /^sense/.test(l)), cfg: D.cfg.sense, value: __kit.$('sense').value,
               saved: JSON.parse(localStorage.getItem('autooptics.tuning.v1') || '{}').sense };
    __kit.click('powerBtn'); await __kit.go(2500);
    __kit.change('sense', '0'); await __kit.go(1500);
    out.heating = { hint: __kit.text('hint'), value: __kit.$('sense').value, cfg: D.cfg.sense };
    __kit.click('powerBtn'); await __kit.go(2500);
    __kit.board.emit({ msg: 'sense wire lost: A3 is no longer tied to the sensor ground, so the sensors are read against the board ground again' });
    __kit.board.s.sense = 0; __kit.board.cfg(); await __kit.go(300);
    out.lost = { hint: __kit.text('hint'), value: __kit.$('sense').value };
    return out;
  });
  t.check('C firmware that does: the setting appears under Tuning and limits, set to the board’s ground', s.start.shown && s.start.value === '0' && /return wire/.test(s.start.tip), s.start);
  t.check('C choosing the sense wire sends "sense 1", shows what the board reports, and is remembered', s.on.sent.join() === 'sense 1' && s.on.cfg === 1 && s.on.value === '1' && s.on.saved === 1, s.on);
  t.check('C while heating it is refused in plain words and the box goes back', s.heating.hint === 'Turn the heater off first, then try again.' && s.heating.value === '1' && s.heating.cfg === 1, s.heating);
  t.check('C if the wire comes loose the screen says so and shows the board’s ground again',
    s.lost.hint === 'The sense wire came loose, so the sensors are being read against the board’s ground again.' && s.lost.value === '0', s.lost);

  const q = await t.open({ copy: { senseWire: true }, kit: { granted: true, noSenseWire: true } });
  const n = await q.fn(async () => {
    await __kit.go(3000); document.querySelector('#tuning').open = true;
    __kit.change('sense', '1'); await __kit.go(1500);
    return { hint: __kit.text('hint'), value: __kit.$('sense').value };
  });
  t.check('C on a board without the wire: "This board has no sense wire, so the sensors stay read against the board’s ground."',
    n.hint === 'This board has no sense wire, so the sensors stay read against the board’s ground.' && n.value === '0', n);
});

test('match summary and saving', async t => {
  const mk = (id, grain, dir, n, extra) => Object.assign({ id, time: '2026-01-02T03:04:05.000Z', grain, dir, wave: '589', note: '', oil: 24.5, oilErr: 0.01, blk: 25, sp: 25,
    n, nErr: n === null ? null : 0.00001, approach: 'warming', rate: 0.05, nRef: 1.7, tRef: 25, dndt: -0.00068, x: 10, plot: 'old' }, extra || {});
  const seeded = [
    mk(1, '1', 'ω', 1.700795), mk(2, '1', 'ω', 1.700965), mk(3, '1', 'ε', 1.700805), mk(4, '1', 'ε', 1.700875),
    mk(5, '2', 'α', 1.6512), mk(6, '2', 'γ', 1.6601), mk(7, '2', 'β', 1.6555),
    mk(8, '3', 'n1', 1.72), mk(9, '3', 'n2', 1.71),
    mk(10, '4', 'n', 1.5),
    mk(11, '=1+1', '-a', null, { wave: '@x', note: 'said "hi", twice', approach: '+up', oil: 23.4567 }),
    mk(12, '5', 'n', null, { note: '\tTabbed' }),
  ];
  const p = await t.open({ kit: { granted: false }, before: `localStorage.setItem('autooptics.matches.v1', ${JSON.stringify(JSON.stringify(seeded))});` });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(1000);                               // well inside the first four seconds after loading
    out.summary = Array.from(document.querySelectorAll('#matchSummary div')).map(d => d.textContent);
    out.rows = document.querySelectorAll('#matchBody tr').length;
    out.csv = D.matchesCsv().split('\n');
    out.cells = ['=1+1', '+1', '-1', '@a', '\tx', '\rx', 'plain', 'a,b', 'say "x"', '', null, 5, 'man'].map(v => D.csvCell(v));
    __kit.click('matchSaveBtn');
    await __kit.settle(60);
    out.saved = __kit.downloads[0];
    // "Clear matches" asks twice, from the very first click after loading.
    __kit.click('matchClearBtn');
    out.afterOne = { left: D.matches.length, label: __kit.text('matchClearBtn') };
    await __kit.go(4100);
    out.lapsed = { left: D.matches.length, label: __kit.text('matchClearBtn') };
    __kit.click('matchClearBtn'); __kit.click('matchClearBtn');
    out.afterTwo = { left: D.matches.length, label: __kit.text('matchClearBtn'), disabled: __kit.$('matchClearBtn').disabled, stored: localStorage.getItem('autooptics.matches.v1'), table: __kit.shown('matchWrap') };
    return out;
  });
  // Each mean carries the sensor's accuracy (0.26 °C × 0.00068 = 0.00018) and how closely a match can be judged
  // by eye (0.0002 each, so 0.00014 for a mean of two). The difference between two directions in the same oil
  // loses the sensor's accuracy but keeps the judging: two single matches cannot give a fifth decimal.
  t.check('28 summary line: "Grain 1, 589 nm: ω 1.7009(3), mean of 2, none while cooling · ε 1.7008(3), mean of 2, none while cooling · birefringence ε − ω 0.0000(3), sign not resolved"',
    s.summary[0] === 'Grain 1, 589 nm: ω 1.7009(3), mean of 2, none while cooling · ε 1.7008(3), mean of 2, none while cooling · birefringence ε − ω 0.0000(3), sign not resolved', s.summary[0]);
  t.check('28 with α and γ present the birefringence is γ − α, and from single matches it is good to the fourth decimal only',
    s.summary[1].startsWith('Grain 2, 589 nm: α 1.6512(3) · γ 1.6601(3) · β 1.6555(3) · birefringence γ − α 0.0089(3)'), s.summary[1]);
  t.check('28 with α, β and γ it gives 2V, and does not call the sign when 2V is within its uncertainty of 90°: "2V 88(4)°, sign not resolved"', s.summary[1].endsWith(' · 2V 88(4)°, sign not resolved'), s.summary[1]);
  t.check('28 otherwise it is the larger minus the smaller', /birefringence n1 − n2 0\.0100\(3\)$/.test(s.summary[2]), s.summary[2]);
  // The same matches with the judging figure set to 0 give what the screen gave before it had one.
  const p0 = await t.open({ kit: { granted: false }, before: `localStorage.setItem('autooptics.prefs.v1', '{"judge":0}'); localStorage.setItem('autooptics.matches.v1', ${JSON.stringify(JSON.stringify(seeded))});` });
  const z = await p0.fn(async () => { await __kit.go(1000); return Array.from(document.querySelectorAll('#matchSummary div')).map(d => d.textContent); });
  t.check('28 with "A match is judged to ±" set to 0 the old figures come back: 0.00890(2), 2V 88.3(2)°, positive',
    z[0] === 'Grain 1, 589 nm: ω 1.7009(2), mean of 2, none while cooling · ε 1.7008(2), mean of 2, none while cooling · birefringence ε − ω 0.0000(1), sign not resolved'
    && z[1] === 'Grain 2, 589 nm: α 1.6512(2) · γ 1.6601(2) · β 1.6555(2) · birefringence γ − α 0.00890(2) · 2V 88.3(2)°, positive', z);
  t.check('28 a grain with a single match adds no summary line', s.summary.length === 3 && s.rows === 12, s.summary);
  t.check('17 CSV cells: text starting with = + - @ tab or CR gets a leading apostrophe; commas and quotes are quoted',
    JSON.stringify(s.cells) === JSON.stringify(["'=1+1", "'+1", "'-1", "'@a", "'\tx", "\"'\rx\"", 'plain', '"a,b"', '"say ""x"""', '', '', '5', 'man']), s.cells);
  const row = s.csv.find(l => l.startsWith('11,'));
  t.check('17 every text field of a saved match goes through it, approach included', row === `11,2026-01-02T03:04:05.000Z,'=1+1,'-a,'@x,23.4567,0.0100,,,'+up,0.050,25.0000,25.000,1.70000,25.00,-0.00068,"said ""hi"", twice",stage,,,0.0000,,0.00020,,,`, row);
  t.check('17 the saved file is that text, named autooptics_matches_…csv', s.saved && /^autooptics_matches_\d{8}_\d{6}\.csv$/.test(s.saved.name) && s.saved.text === s.csv.join('\n'), s.saved && s.saved.name);
  t.check('7 the first click on "Clear matches" only arms it, even right after loading', s.afterOne.left === 12 && s.afterOne.label === 'Click again to clear', s.afterOne);
  t.check('7 left alone for 4 s it goes back to "Clear matches"', s.lapsed.left === 12 && s.lapsed.label === 'Clear matches', s.lapsed);
  t.check('7 two clicks clear the matches', s.afterTwo.left === 0 && s.afterTwo.label === 'Clear matches' && s.afterTwo.disabled && s.afterTwo.stored === '[]' && !s.afterTwo.table, s.afterTwo);
});

test('simulator', async t => {
  const p = await t.open({ kit: { granted: false } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    __kit.click('simBtn2');
    await __kit.go(200);
    out.started = { status: __kit.text('statusText'), pill: __kit.$('status').className, tools: __kit.shown('simTools'), connect: __kit.text('connectBtn'), empty: __kit.shown('empty') };
    __kit.change('spInput', '23');
    await __kit.go(100);
    __kit.click('powerBtn');
    await __kit.go(200);
    D.link.step(1500);
    await __kit.go(200);
    out.hold = { blk: D.latest.blk, sp: D.latest.sp, tile: __kit.text('modeSub'), head: __kit.text('heatVal'), oil: D.latest.oil, n: D.samples.length };

    // The same refusals as the firmware, said in plain words.
    const refusal = async (id, value) => { __kit.change(id, value); await __kit.go(50); const h = __kit.text('hint'); return [h, __kit.$(id).value]; };
    out.kp = await refusal('kp', '150');
    out.ki = await refusal('ki', '11');
    out.link0 = await refusal('link', '0');
    out.link2 = await refusal('link', '2');
    out.linkOk = await refusal('link', '30');
    out.maxduty = await refusal('maxduty', '150');
    __kit.click('diagBtn');
    await __kit.go(50);
    out.diagOn = __kit.text('hint');
    __kit.$('swap').value = '1'; __kit.$('swap').dispatchEvent(new Event('change', { bubbles: true }));
    await __kit.go(50);
    out.swapOn = [__kit.text('hint'), __kit.$('swap').value];

    __kit.click('powerBtn');
    await __kit.go(2100);
    // The wiring check's answer has the same fields as the firmware's.
    const parse = JSON.parse; let seen = null;
    JSON.parse = text => { const o = parse(text); if (o && o.diag) seen = o; return o; };
    __kit.click('diagBtn');
    await __kit.go(50);
    JSON.parse = parse;
    out.diagKeys = seen ? Object.keys(seen).sort() : null;

    // Break the block sensor: with the sensors as wired it is the block that fails...
    __kit.click('simBreak');
    await __kit.go(200);
    out.break0 = { banner: __kit.text('bannerText'), label: __kit.text('simBreak') };
    __kit.click('simBreak');
    await __kit.go(200);
    // ...and with them swapped, the same broken wire is now called the oil sensor.
    __kit.$('swap').value = '1'; __kit.$('swap').dispatchEvent(new Event('change', { bubbles: true }));
    await __kit.go(200);
    out.swapped = { cfg: D.cfg.swap, oil: D.latest.oil, blk: D.latest.blk };
    __kit.click('simBreak');
    await __kit.go(200);
    out.break1 = { banner: __kit.text('bannerText') };

    // Stop and start again: the break is mended and the button says so.
    __kit.click('connectBtn');
    await __kit.go(400);
    out.stopped = { status: __kit.text('statusText'), simBtn: __kit.shown('simBtn'), readings: D.samples.length };
    __kit.click('simBtn');
    await __kit.go(300);
    out.again = { label: __kit.text('simBreak'), banner: __kit.shown('banner'), blk: D.latest && D.latest.blk !== null, readings: D.samples.length < 50 };
    return out;
  });
  t.check('E the simulator starts from either Try button and says it is a simulation', s.started.status === 'Simulation, no hardware' && /\bsim\b/.test(s.started.pill) && s.started.tools && s.started.connect === 'Stop simulation', s.started);
  t.check('E a simulated hold reaches its setpoint and reads "Holding 23.00 °C"', Math.abs(s.hold.blk - 23) < 0.05 && s.hold.tile === 'Holding 23.00 °C' && s.hold.head === 'On' && s.hold.oil < s.hold.blk, s.hold);
  t.check('15 simulator refuses Kp above 100: "Kp must be between 0 and 100."', s.kp[0] === 'Kp must be between 0 and 100.' && s.kp[1] === '4', s.kp);
  t.check('15 simulator refuses Ki above 10: "Ki must be between 0 and 10."', s.ki[0] === 'Ki must be between 0 and 10.' && s.ki[1] === '0.016', s.ki);
  t.check('15 simulator takes a link timeout of 3 to 3600 s only (0 is refused)', s.link0[0] === 'The link timeout must be between 3 and 3600 s.' && s.link2[0] === s.link0[0] && s.link0[1] === '10' && s.linkOk[1] === '30', [s.link0, s.link2, s.linkOk]);
  t.check('26 max power above 100 %: "Max power must be between 0 and 100 %."', s.maxduty[0] === 'Max power must be between 0 and 100 %.' && s.maxduty[1] === '100', s.maxduty);
  t.check('15 simulator refuses the wiring check and a sensor swap while the heater is on', s.diagOn === 'Turn the heater off first, then try again.' && s.swapOn[0] === s.diagOn && s.swapOn[1] === '0', [s.diagOn, s.swapOn]);
  t.check('15 the simulated wiring check reports a2_v, a3_v and vref_push_v like the firmware', s.diagKeys && ['a2_v', 'a3_v', 'vref_push_v'].every(k => s.diagKeys.includes(k)), s.diagKeys);
  t.check('28 "Break block sensor" / "Fix block sensor"', s.break0.label === 'Fix block sensor' && /block sensor isn’t reading/.test(s.break0.banner), s.break0);
  t.check('15 swapping the sensors really swaps them: the broken wire becomes the oil sensor', s.swapped.cfg === 1 && s.swapped.oil > s.swapped.blk && /oil sensor isn’t reading/.test(s.break1.banner), [s.swapped, s.break1]);
  t.check('15 a new simulation starts mended, with the button reset and an empty plot', s.stopped.status === 'Not connected' && s.stopped.simBtn
    && s.again.label === 'Break block sensor' && !s.again.banner && s.again.blk && s.again.readings, [s.stopped, s.again]);
});

test('recording and deleting readings', async t => {
  const p = await t.open({ kit: { granted: false } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    out.recIdle = __kit.$('recBtn').disabled;
    __kit.click('simBtn');
    await __kit.go(200);
    D.link.step(40);
    __kit.click('recBtn');
    D.link.step(20);
    out.recording = { label: __kit.text('recBtn'), info: __kit.text('recInfo'), del: __kit.$('clearDataBtn').disabled, delTip: __kit.$('clearDataBtn').title, buf: __kit.text('bufInfo') };
    __kit.click('connectBtn');                          // stop the simulation with the recording still running
    await __kit.go(400);
    out.stopped = { status: __kit.text('statusText'), rec: __kit.$('recBtn').disabled, label: __kit.text('recBtn'), del: __kit.$('clearDataBtn').disabled };
    const held = D.samples.length;
    __kit.click('simBtn');                              // refused: would wipe the recording
    await __kit.go(100);
    out.simRefused = { status: __kit.text('statusText'), hint: __kit.text('hint'), kept: D.samples.length === held && held >= 60 };
    __kit.click('connectBtn');                          // connecting the real board is refused too, for the same reason
    await __kit.go(300);
    out.boardRefused = { status: __kit.text('statusText'), hint: __kit.text('hint'), opens: __kit.port.opens };
    __kit.click('recBtn');                              // stop and save
    await __kit.settle(60);
    out.saved = __kit.downloads[0] ? { name: __kit.downloads[0].name, lines: __kit.downloads[0].text.trim().split('\n') } : null;
    out.afterSave = { label: __kit.text('recBtn'), rec: __kit.$('recBtn').disabled, del: __kit.$('clearDataBtn').disabled };

    // Now the real board: the simulator's readings are cleared.
    __kit.click('connectBtn');
    await __kit.go(3300);
    out.board = { status: __kit.text('statusText'), n: D.samples.length, buf: __kit.text('bufInfo'), x0: D.samples[0].x };
    // "Delete readings" asks twice.
    __kit.click('clearDataBtn');
    out.del1 = { n: D.samples.length, label: __kit.text('clearDataBtn') };
    __kit.click('clearDataBtn');
    out.del2 = { n: D.samples.length, label: __kit.text('clearDataBtn'), empty: __kit.shown('empty') };
    await __kit.go(3100);
    out.refilled = { n: D.samples.length, x0: D.samples[0].x };
    // Board readings in memory: starting the simulator asks twice.
    __kit.click('connectBtn');
    await __kit.go(400);
    __kit.click('simBtn');
    out.sim1 = { label: __kit.text('simBtn'), status: __kit.text('statusText'), n: D.samples.length };
    __kit.click('simBtn');
    await __kit.go(200);
    out.sim2 = { status: __kit.text('statusText'), n: D.samples.length };
    return out;
  });
  t.check('8 recording cannot start with nothing connected', s.recIdle === true, s.recIdle);
  t.check('8 while recording, "Delete readings" is disabled', s.recording.label === 'Stop and save' && /recording, 20 readings/.test(s.recording.info) && s.recording.del && s.recording.delTip === 'Stop the recording first.', s.recording);
  t.check('8 the record button stays usable after the connection ends', s.stopped.status === 'Not connected' && !s.stopped.rec && s.stopped.label === 'Stop and save' && s.stopped.del, s.stopped);
  t.check('8 starting the simulator while recording is refused, with a hint', s.simRefused.status === 'Not connected' && /^Stop the recording first/.test(s.simRefused.hint) && s.simRefused.kept, s.simRefused);
  t.check('8 connecting the board over a simulator recording is refused too', s.boardRefused.status === 'Not connected' && /^Stop the recording first/.test(s.boardRefused.hint) && s.boardRefused.opens === 0, s.boardRefused);
  t.check('8 stopping saves the 20 recorded readings as CSV', s.saved && /^autooptics_\d{8}_\d{6}\.csv$/.test(s.saved.name) && s.saved.lines.length === 21
    && s.saved.lines[0] === READINGS_HEAD && /,off,0,/.test(s.saved.lines[1]), s.saved && s.saved.lines.slice(0, 2));
  t.check('8 simulator readings are cleared automatically when the real board connects', /^Connected/.test(s.board.status) && s.board.n <= 4 && s.board.x0 === 0 && !/simulator/.test(s.board.buf) && /simulator/.test(s.recording.buf), s.board);
  t.check('8 "Delete readings" needs two clicks', s.del1.n > 0 && s.del1.label === 'Click again to delete' && s.del2.n === 0 && s.del2.label === 'Delete readings' && s.del2.empty, [s.del1, s.del2]);
  t.check('8 after deleting, new readings start a fresh plot at zero', s.refilled.n >= 2 && s.refilled.x0 === 0, s.refilled);
  t.check('8 with board readings in memory, the simulator asks twice before replacing them', s.sim1.status === 'Not connected' && s.sim1.n > 0
    && s.sim1.label === 'Click again: deletes the board’s readings' && s.sim2.status === 'Simulation, no hardware' && s.sim2.n < 10, [s.sim1, s.sim2]);
});

test('numbers', async t => {
  // Sixty readings on a slope with a known wobble; the expected error is worked out here, independently.
  const ys = [], xs = [];
  for (let i = 0; i < 60; i++) { xs.push(i * 1.0 + 7); ys.push(20 + 0.01 * i + 0.004 * Math.sin(i * 2.1) + 0.002 * Math.cos(i * 0.37)); }
  const n = xs.length, sx = xs.reduce((a, b) => a + b), sy = ys.reduce((a, b) => a + b);
  const sxx = xs.reduce((a, x) => a + x * x, 0), sxy = xs.reduce((a, x, i) => a + x * ys[i], 0);
  const slope = (n * sxy - sx * sy) / (n * sxx - sx * sx), icpt = (sy - slope * sx) / n;
  const expected = Math.sqrt(ys.reduce((a, y, i) => a + (y - icpt - slope * xs[i]) ** 2, 0) / (n - 2));
  // The trend looks at the last 30 readings only.
  const tx = xs.slice(30), ty = ys.slice(30), tmx = tx.reduce((a, b) => a + b) / 30, tmy = ty.reduce((a, b) => a + b) / 30;
  const slope30 = tx.reduce((a, x, i) => a + (x - tmx) * (ty[i] - tmy), 0) / tx.reduce((a, x) => a + (x - tmx) ** 2, 0);
  const p = await t.open({ kit: { granted: false } });
  const s = await p.fn(async (xs, ys) => {
    const D = AUTOOPTICS.dev, out = {};
    const W = D.withErr;
    out.withErr = [W(23.0449, 0.02, 2), W(1.5, null, 2), W(null, 0.1, 2), W(25, 0, 2), W(1.700884, 0.0000085, 5), W(23.04, 0.0971, 2), W(23.04, 0.1, 2), W(NaN, 1, 2), W(-0.00004, 0.00009, 5)];
    const push = (x, y, seg) => D.samples.push({ x, seg, oil: y, blk: null });
    for (let i = 0; i < 19; i++) push(xs[i], ys[i], 1);
    out.tooFew = D.measErr('oil');
    for (let i = 19; i < 60; i++) push(xs[i], ys[i], 1);
    out.err = D.measErr('oil'); out.blk = D.measErr('blk');
    out.trend = D.trend('oil');
    for (let i = 0; i < 15; i++) push(100 + i, 30 + (i % 2) * 0.5, 2);      // a new run, noisy, too short to judge
    out.newRun = D.measErr('oil'); out.spreadNewRun = D.sigma('oil');
    for (let i = 15; i < 40; i++) push(100 + i, 30, 2);
    out.newRunLater = D.measErr('oil') !== null;
    D.samples.length = 0;
    out.axis = [D.axisTime(300, false, false), D.axisTime(65, false, true), D.axisTime(3900, true, false), D.axisTime(3300, true, false), D.axisTime(3930, true, true), D.axisTime(36000, true, false)];
    // The plot itself, past the hour.
    __kit.click('simBtn');
    await __kit.go(100);
    D.link.step(4000);
    out.ticks5 = Array.from(document.querySelectorAll('#tempChart .xtick')).map(x => x.textContent);
    document.querySelector('#rangeSeg [data-range="0"]').click();
    out.ticksAll = Array.from(document.querySelectorAll('#tempChart .xtick')).map(x => x.textContent);
    out.csv = D.csvText(D.samples.slice(0, 1)).split('\n');
    // Index uncertainty. 0.01 °C of noise, coefficient −0.0007: noise 0.000007; sensor 0.26 °C → 0.000182.
    const e0 = D.indexErr(-0.0007, 0.01, null), e2 = D.indexErr(-0.0007, 0.01, 0.0002), e5 = D.indexErr(-0.0007, 0.01, 0.0005);
    out.idx = { rand: e0.rand, abs0: e0.abs, abs2: e2.abs, abs5: e5.abs,
      text: [D.idxText(1.80122, e0.abs), D.idxText(1.80122, e2.abs), D.idxText(1.80122, e5.abs), D.idxText(1.80122, e0.rand), D.idxText(1.80122, null), D.idxText(null, 1)] };
    const mk = (n, oil, tol, dndt) => ({ n, nRand: 0.00001, nTol: tol, dndt, nRef: oil, tRef: 25 });
    const a = D.groupStats('γ', [mk(1.66, 1.66, 0.0002, -0.0007)]), b = D.groupStats('α', [mk(1.65, 1.66, 0.0002, -0.0007)]);
    const c = D.groupStats('α', [mk(1.65, 1.65, 0.0002, -0.0006)]);
    out.diff = { same: D.diffErr(a, b), other: D.diffErr(a, c) };
    // Two cases worked by hand from tan²Vz = (1/α² − 1/β²) / (1/β² − 1/γ²):
    // α 1.635, β 1.651, γ 1.670 gives 2Vz = 86.0° (positive); α 1.560, β 1.594, γ 1.600 gives 2Vz = 135.2° (negative, acute 2V 44.8°).
    out.twoV = [D.twoVz(1.635, 1.651, 1.670), D.twoVz(1.560, 1.594, 1.600)];
    out.chartH = [__kit.$('tempChart').getBoundingClientRect().height, __kit.$('dutyChart').getBoundingClientRect().height];
    return out;
  }, xs, ys);
  t.check('E withErr: 23.0449 ± 0.02 → "23.04(3)", exact value → "(1)", no error → no bracket, nothing → "–"',
    JSON.stringify(s.withErr) === JSON.stringify(['23.04(3)', '1.50', '–', '25.00(1)', '1.70088(1)', '23.04(10)', '23.04(11)', '–', '-0.00004(10)']), s.withErr);
  t.check('E index uncertainty: noise alone is 0.000007, but with the sensor it is 0.00018, and more with the ± from the bottle',
    Math.abs(s.idx.rand - 7e-6) < 1e-12 && Math.abs(s.idx.abs0 - Math.hypot(7e-6, 0.26 * 0.0007)) < 1e-12
    && Math.abs(s.idx.abs2 - Math.hypot(7e-6, 0.26 * 0.0007, 0.0002)) < 1e-12 && s.idx.abs5 > s.idx.abs2 && s.idx.abs2 > s.idx.abs0, s.idx);
  t.check('E an index is written to the digit its uncertainty reaches: 1.8012(2), 1.8012(3), 1.8012(6); never 1.80122(1) for the index itself',
    JSON.stringify(s.idx.text) === JSON.stringify(['1.8012(2)', '1.8012(3)', '1.8012(6)', '1.80122(1)', '1.80122', '–']), s.idx.text);
  t.check('E a difference in the same oil keeps only the noise; in two different oils both bottles and the coefficients come in',
    Math.abs(s.diff.same - Math.hypot(1e-5, 1e-5)) < 1e-12 && Math.abs(s.diff.other - Math.hypot(1e-5, 1e-5, 0.0001 * 0.26, 0.0002, 0.0002)) < 1e-12, s.diff);
  t.check('E 2V from α, β, γ: 86.0° about Z (positive) and 135.2° about Z (negative)', Math.abs(s.twoV[0] - 85.98) < 0.1 && Math.abs(s.twoV[1] - 135.2) < 0.2, s.twoV);
  t.check('E measErr is the scatter about a straight line (matches an independent calculation)', Math.abs(s.err - expected) < 1e-12 && s.err > 0.002 && s.err < 0.004, [s.err, expected]);
  t.check('E measErr needs 20 readings, and ignores a sensor with none', s.tooFew === null && s.blk === null, [s.tooFew, s.blk]);
  t.check('E the trend of that slope is "warming" at about 0.6 °C/min (matches an independent calculation)', s.trend.word === 'warming' && Math.abs(s.trend.rate - slope30 * 60) < 1e-9 && Math.abs(s.trend.rate - 0.6) < 0.02, [s.trend, slope30 * 60]);
  t.check('9 uncertainty and 5-minute spread never reach back across a break in the readings', s.newRun === null && s.spreadNewRun === null && s.newRunLater, [s.newRun, s.spreadNewRun]);
  t.check('16 axis labels: 5:00 under an hour; 1h05, 0h55, 1h05:30, 10h00 once the axis passes an hour', s.axis.join() === '5:00,1:05,1h05,0h55,1h05:30,10h00', s.axis);
  t.check('16 on the plot, every label switches to the 1h05 form once any tick is past an hour', s.ticks5.length >= 3 && s.ticks5.every(x => /^1h\d\d$/.test(x))
    && s.ticksAll.length >= 3 && s.ticksAll.every(x => /^\dh\d\d$/.test(x)) && s.ticksAll.some(x => x.startsWith('0h')), [s.ticks5, s.ticksAll]);
  t.check('22 CSV column names are unchanged (still "duty"), with the new ones after them', s.csv[0] === READINGS_HEAD, s.csv[0]);
  t.check('23 the heater-power plot is about 90 px tall', s.chartH[0] === 320 && s.chartH[1] === 90, s.chartH);
});

test('layout', async t => {
  const p = await t.open({ kit: { granted: false }, before: seedOil, width: 1380, height: 900 });
  await p.fn(async () => {
    const D = AUTOOPTICS.dev;
    __kit.click('simBtn');
    await __kit.go(200);
    __kit.change('spInput', '23');
    __kit.click('powerBtn');
    await __kit.go(200);
    D.link.step(900);
    __kit.type('mGrain', '1'); __kit.type('mDir', 'ω'); __kit.type('mNote', 'first approach, coming up slowly from below'); __kit.$('mNote').blur();
    __kit.click('matchBtn');
    D.link.step(60);
    __kit.click('matchBtn');
    await __kit.go(3100);
  });
  const measure = () => p.fn(() => {
    const rect = id => { const r = __kit.$(id).getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, w: r.width }; };
    const inView = r => r.top >= 0 && r.bottom <= innerHeight && r.left >= 0 && r.right <= innerWidth && r.w > 0;
    const tiles = ['oilTile', 'blkTile', 'heatTile'].map(rect);
    const out = { w: innerWidth, overflow: document.documentElement.scrollWidth - innerWidth, rows: document.querySelectorAll('#matchBody tr').length,
      top: inView(rect('powerBtn')), tiles: tiles.map(r => Math.round(r.top)), tileW: tiles.map(r => Math.round(r.w)),
      wide: Array.from(document.querySelectorAll('.card')).filter(c => c.scrollWidth > c.clientWidth + 1 && __kit.shown(c)).length,
      hero: document.querySelector('#oilTile .value').scrollWidth <= __kit.$('oilTile').clientWidth };
    scrollTo(0, document.documentElement.scrollHeight);
    out.scrolled = scrollY > 0;
    scrollTo(0, 0);
    return out;
  });
  const sizes = {};
  for (const [w, h] of [[1380, 900], [1024, 900], [800, 900], [600, 900], [520, 900]]) {
    await p.resize(w, h);
    await p.fn(async () => { await __kit.settle(80); AUTOOPTICS.dev.renderAll(); });
    sizes[w] = await measure();
  }
  for (const w of [1380, 800]) {
    t.check(`E at ${w}×900 the heater button is in the first screen`, sizes[w].top, sizes[w]);
  }
  for (const w of [1380, 1024, 800]) {
    t.check(`E at ${w} px wide nothing sticks out sideways, with two matches in the table`, sizes[w].overflow <= 0 && sizes[w].rows === 2 && sizes[w].wide === 0 && sizes[w].hero, sizes[w]);
  }
  t.check('23 the three tiles sit side by side down to about 560 px', [1380, 1024, 800, 600].every(w => new Set(sizes[w].tiles).size === 1) && sizes[600].overflow <= 0 && sizes[600].hero, [sizes[800].tiles, sizes[600]]);
  t.check('23 below that they stack', new Set(sizes[520].tiles).size === 3 && sizes[520].overflow <= 0, sizes[520]);

  // Preferences: units stay on the row with their field.
  await p.resize(800, 900);
  const prefs = await p.fn(async () => {
    document.querySelector('#viewSeg [data-view=prefs]').click();
    await __kit.settle(50);
    const rows = Array.from(document.querySelectorAll('#viewPrefs .field')).map(f => {
      const kids = Array.from(f.children).filter(k => __kit.shown(k)).map(k => k.getBoundingClientRect());
      return Math.max(...kids.map(r => r.top + r.height / 2)) - Math.min(...kids.map(r => r.top + r.height / 2));
    });
    const out = { wrapped: rows.filter(d => d > 12).length, overflow: document.documentElement.scrollWidth - innerWidth, stageHidden: !__kit.shown('viewStage'),
                  link: getComputedStyle(__kit.$('updateNotes')).color, linkWant: getComputedStyle(document.documentElement).getPropertyValue('--link').trim(),
                  focusRule: Array.from(document.styleSheets[0].cssRules).filter(r => r.selectorText === '.seg button:focus-visible').map(r => r.style.outlineOffset).join() };
    const probe = document.createElement('span'); probe.style.color = out.linkWant; document.body.appendChild(probe);
    out.linkWant = getComputedStyle(probe).color; probe.remove();
    document.querySelector('#viewSeg [data-view=stage]').click();
    return out;
  });
  t.check('31 Preferences rows keep label, field and unit on one line', prefs.wrapped === 0 && prefs.overflow <= 0 && prefs.stageHidden, prefs);
  t.check('31 links use the oil blue, and segmented buttons draw their focus ring inside', prefs.link === prefs.linkWant && prefs.focusRule === '-3px', prefs);
});

test('the page as it really is', async t => {
  // No pretend clock and no pretend board here: real timers, Chrome's own Web Serial, the built-in demo.
  const p = await t.open({ noKit: true, query: '?demo=hold&builtin' });
  await p.until(`document.getElementById('updateStatus').textContent.startsWith('Up to date')`, 10000);
  const s = await p.fn(() => {
    const D = AUTOOPTICS.dev, $ = id => document.getElementById(id).textContent;
    return { status: $('statusText'), head: $('heatVal'), doing: $('modeSub'), n: D.samples.length, blk: D.latest.blk, ver: $('verTag'), serial: 'serial' in navigator,
             kit: typeof window.__kit, oil: $('oilVal'), update: $('updateStatus') };
  });
  t.check('E ?demo=hold on the real clock: simulation running, heater on and heating to 25.00 °C, with a time to get there', s.kit === 'undefined' && s.status === 'Simulation, no hardware' && s.head === 'On'
    && /^Heating to 25\.00 °C · (about \d+ min|\d+ to \d+ min|\d+ min or more)$/.test(s.doing) && s.n > 100 && s.blk > 22.05 && /^\d\d\.\d\d\(\d+\)$/.test(s.oil), s);
  t.check('E the start-up update check runs against the stand-in server and reports "Up to date"', /^Up to date\. Checked at /.test(s.update) && p.site.hits.join() === 'api', [s.update, p.site.hits]);
});

test('tooltips', async t => {
  const p = await t.open({ kit: { granted: false }, before: seedOil });
  const s = await p.fn(async () => {
    const D = AUTOOPTICS.dev;
    const audit = () => Array.from(document.querySelectorAll('button, input, select, summary, a, .chart-head h2, .tile')).filter(e => {
      const holder = e.closest('[title]');
      return !(holder && holder.title.trim().length > 8);
    }).map(e => e.id || e.outerHTML.slice(0, 60));
    const out = { idle: audit() };
    __kit.click('simBtn');
    await __kit.go(200);
    D.link.step(30);
    __kit.click('matchBtn');
    __kit.click('simBreak');
    D.link.step(3);
    out.running = audit();
    out.sentences = Array.from(document.querySelectorAll('[title]')).map(e => e.title).filter(x => !/[.!?]$/.test(x.trim()));
    out.count = document.querySelectorAll('[title]').length;
    return out;
  });
  t.check('32 every button, field, menu, link, tile and plot heading has a hover tip while disconnected', s.idle.length === 0, s.idle);
  t.check('32 and while running, with a match in the table and a fault showing', s.running.length === 0 && s.count > 60, s.running);
  t.check('32 every tip is a finished sentence', s.sentences.length === 0, s.sentences);
});

test('how sure a match is', async t => {
  const mk = (id, grain, dir, n, extra) => Object.assign({ id, time: `2026-01-02T03:04:${String(id).padStart(2, '0')}.000Z`, grain, dir, wave: '589', note: '',
    oil: 24.5, oilErr: 0.01, blk: 25, sp: 25, n, nErr: 0.00027, nRand: 0.0000068, nTol: null, nJudge: 0.0002, calC: 0.26,
    approach: 'warming', rate: 0.05, nRef: 1.7, tRef: 25, dndt: -0.00068, x: 10, plot: 'old' }, extra || {});
  const cool = { approach: 'cooling', rate: -0.05 };
  const seeded = [
    mk(1, '1', 'ω', 1.7010), mk(2, '1', 'ω', 1.7010), mk(3, '1', 'ω', 1.7010), mk(4, '1', 'ω', 1.7006, cool),
    mk(5, '1', 'ε', 1.7100), mk(6, '1', 'ε', 1.7096, cool),
    mk(7, '2', 'ω', 1.7010), mk(8, '2', 'ω', 1.7010),
    mk(9, '2', 'ω', 1.8000, { sim: true }), mk(10, '2', 'ω', 1.8000, { sim: true }),
    mk(11, '3', 'n', 1.7300, { wave: '486', wRef: 589 }), mk(12, '3', 'n', 1.7302, { wave: '486', wRef: 589 }),      // an index worked out from an oil index for other light
    mk(13, '4', 'n', 1.6400, { wave: '546' }), mk(14, '4', 'n', 1.6400, { wave: '546' }),      // saved before 0.6.0: which light the oil's index was for was not recorded
  ];
  const p = await t.open({ kit: { granted: true }, before: seedOil + `localStorage.setItem('autooptics.matches.v1', ${JSON.stringify(JSON.stringify(seeded))});` });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(25000);
    out.summary = Array.from(document.querySelectorAll('#matchSummary div')).map(d => d.textContent);
    const g = D.groupStats('ω', D.matches.filter(m => m.grain === '1' && m.dir === 'ω'));
    out.balanced = { mean: g.mean, rand: g.rand, missing: g.missing };
    // Four matches, two each way, halve what one match can claim.
    const four = D.groupStats('ω', [1.7010, 1.7010, 1.7006, 1.7006].map((n, i) => ({ n, nRand: 0, nJudge: 0.0002, approach: i < 2 ? 'warming' : 'cooling' })));
    out.four = four.rand;
    // Matches that disagree by more than the eye should allow: the scatter is believed, not the figure.
    const wild = D.groupStats('ω', [1.7000, 1.7020, 1.7040].map(n => ({ n, nRand: 0, nJudge: 0.0002, approach: 'steady' })));
    out.wild = wild.rand;

    // A new match carries the judging figure, and what made it.
    __kit.click('matchBtn'); await __kit.go(100);
    const m1 = D.matches[D.matches.length - 1];
    out.fresh = { n: m1.n, nErr: m1.nErr, nRand: m1.nRand, nJudge: m1.nJudge, wRef: m1.wRef, fw: m1.fw, scr: m1.scr };

    // Light of another colour than the oil's index is for.
    __kit.change('mWave', '486');
    out.hint486 = __kit.text('matchHint');
    __kit.click('matchBtn'); await __kit.go(100);
    const m2 = D.matches[D.matches.length - 1];
    out.other = { n: m2.n, wave: m2.wave, oil: m2.oil, done: __kit.text('matchDone'), fill: __kit.shown('matchFillBtn') };
    __kit.change('wRef', '486');                         // the oil's numbers for 486 nm typed in later
    out.fillNow = [__kit.shown('matchFillBtn'), __kit.text('matchFillBtn')];
    __kit.change('wRef', '589'); __kit.change('mWave', '589.3');
    out.hint5893 = __kit.text('matchHint');
    __kit.change('mWave', '589');

    // A number still being typed is not used.
    const before = D.samples.length;
    __kit.type('nRef', '1.');
    await __kit.go(3000);
    out.typing = { oil: D.oil.nRef, stored: JSON.parse(localStorage.getItem('autooptics.oil.v1')).nRef, n: D.latest.n, more: D.samples.length > before };
    __kit.change('nRef', '1.705');
    await __kit.go(2000);
    out.typed = { oil: D.oil.nRef, n: D.latest.n, was: D.samples[before].meta.nRef, now: D.latest.meta.nRef };
    const rows = D.csvText([D.samples[before], D.latest]).split('\n');
    out.csv = [rows[0] === undefined ? '' : rows[0].split(',').slice(15, 26).join(','), rows[1].split(',').slice(15, 26).join(','), rows[2].split(',').slice(15, 26).join(',')];

    // Numbers that cannot be right.
    const state = () => ({ warn: __kit.shown('dndtWarn') ? __kit.text('dndtWarn') : '', now: __kit.text('nNow'), tile: __kit.shown('oilIdxRow'), why: __kit.text('nErr'), hint: __kit.text('matchHint') });
    __kit.change('dndt', '-0.0068'); out.slip = state();
    __kit.change('dndt', '-6.8'); out.units = state();
    __kit.change('dndt', '-0.00068'); out.right = state();
    __kit.change('nRef', '17'); out.index = state();
    __kit.change('nRef', '1.705');
    __kit.change('nTol', '2'); out.tol = state();
    __kit.change('nTol', '0.0002');

    // The figure is a preference.
    document.querySelector('#viewSeg [data-view=prefs]').click();
    out.pref = { value: __kit.$('prefJudge').value, tip: __kit.$('prefJudge').closest('.field').title };
    __kit.change('prefJudge', '0.0005');
    document.querySelector('#viewSeg [data-view=stage]').click();
    __kit.click('matchBtn'); await __kit.go(100);
    const m3 = D.matches[D.matches.length - 1];
    out.looser = { nJudge: m3.nJudge, nErr: m3.nErr, kept: m1.nJudge, saved: D.prefs.judge };
    return out;
  });
  t.check('G three warming matches and one cooling are balanced: the mean is 1.7008, not 1.7009', Math.abs(s.balanced.mean - 1.7008) < 1e-9 && s.balanced.missing === '', s.balanced);
  t.check('G "Grain 1, 589 nm: ω 1.7008(3), mean of 4 · ε 1.7098(3), mean of 2 · birefringence ε − ω 0.0090(2), positive"',
    s.summary[0] === 'Grain 1, 589 nm: ω 1.7008(3), mean of 4 · ε 1.7098(3), mean of 2 · birefringence ε − ω 0.0090(2), positive', s.summary[0]);
  t.check('G a mean from one side only says so: "…mean of 2, none while cooling"', s.summary[1] === 'Grain 2, 589 nm: ω 1.7010(3), mean of 2, none while cooling', s.summary[1]);
  t.check('G simulator matches are kept out of it, on a line of their own marked "(simulated)"', s.summary[2] === 'Grain 2, 589 nm (simulated): ω 1.8000(3), mean of 2, none while cooling', s.summary[2]);
  t.check('G matches in light the oil’s index is not for are left out of the optical values', s.summary.length === 4 && !s.summary.some(l => /^Grain 3/.test(l)), s.summary);
  t.check('G matches from before the oil’s light was recorded are trusted as they were, in the table and in the optical values alike', /^Grain 4, 546 nm: n 1\.6400\(3\), mean of 2/.test(s.summary[3]), s.summary[3]);
  t.check('G two matches each way halve what one can claim (0.0002 → 0.0001)', Math.abs(s.four - 0.0001) < 1e-9, s.four);
  t.check('G matches that scatter more than that are believed over the figure', Math.abs(s.wild - 0.002 / Math.sqrt(3)) < 1e-9, s.wild);
  t.check('G a new match records how closely it was judged, and its index is never quoted closer than that',
    s.fresh.nJudge === 0.0002 && s.fresh.nErr > 0.0002 && s.fresh.nRand < 0.0001 && s.fresh.wRef === 589 && s.fresh.fw === '0.9.9-test' && s.fresh.scr === BUILT_IN, s.fresh);
  t.check('G at 486 nm with an oil index for 589 nm the hint says only the temperature will be saved',
    s.hint486 === 'Press M the moment the grain’s outline disappears. The oil’s index is for 589 nm light, not 486 nm, so only the temperature will be saved.', s.hint486);
  t.check('G and that is what is saved: no index', s.other.n === null && s.other.wave === '486' && typeof s.other.oil === 'number' && /^Match \d+ saved: \d\d\.\d\d\(\d+\) °C$/.test(s.other.done) && !s.other.fill, s.other);
  t.check('G once the oil’s numbers for 486 nm are in, that match can be worked out', s.fillNow[0] && s.fillNow[1] === 'Work out the index for 1 earlier match', s.fillNow);
  t.check('G 589.3 counts as the same light as 589', s.hint5893 === 'Press M the moment the grain’s outline disappears.', s.hint5893);
  t.check('G a number still being typed is not used: readings keep the index from the last finished one', s.typing.oil === 1.7 && s.typing.stored === 1.7 && s.typing.more && Math.abs(s.typing.n - 1.7) < 0.01, s.typing);
  t.check('G finishing the box takes it up, and each reading keeps the numbers it was worked out with', s.typed.oil === 1.705 && Math.abs(s.typed.n - 1.705) < 0.01 && s.typed.was === 1.7 && s.typed.now === 1.705, s.typed);
  t.check('G the readings file says how each row was made: gains, cutoff, versions and the oil’s numbers',
    s.csv[0] === 'kp,ki,max_duty,cutoff_C,firmware,screen,oil_label_index,oil_label_temp_C,oil_dndt_per_C,oil_label_light_nm,oil_target_C'
    && s.csv[1] === `4,0.016,1,40,0.9.9-test,${BUILT_IN},1.7,25,-0.00068,589,` && s.csv[2] === `4,0.016,1,40,0.9.9-test,${BUILT_IN},1.705,25,-0.00068,589,`, s.csv);
  t.check('G a slipped decimal point in the change per °C is caught, and no index is shown',
    s.slip.warn === 'Check the change per °C: oils change by about 0.0003 to 0.001. For −6.8 × 10⁻⁴, type −0.00068.' && s.slip.now === '–' && !s.slip.tile
    && s.slip.why === 'No index is worked out until the number above is put right.'
    && s.slip.hint === 'Press M the moment the grain’s outline disappears. One of the oil’s numbers needs checking, so only the temperature will be saved.', s.slip);
  t.check('G so is the coefficient typed without its 10⁻⁴', s.units.warn === s.slip.warn && s.units.now === '–', s.units);
  t.check('G put right, the index comes back', s.right.warn === '' && /^1\.70\d{2}\(\d\)$/.test(s.right.now) && s.right.tile, s.right);
  t.check('G an impossible index and an impossible ± are caught too', s.index.warn === 'Check the index: immersion oils are between about 1.3 and 2.3.' && s.index.now === '–'
    && s.tol.warn === 'Check the ± from the bottle. It’s usually 0.0002 to 0.0005.' && s.tol.now === '–', [s.index, s.tol]);
  t.check('G "A match is judged to ±" is under Preferences, 0.0002 to begin with, with a tip', s.pref.value === '0.0002' && s.pref.tip === 'How closely you can judge a match by eye, as a difference in index.', s.pref);
  t.check('G changing it applies to matches from then on, not to earlier ones', s.looser.nJudge === 0.0005 && s.looser.nErr > 0.0005 && s.looser.kept === 0.0002 && s.looser.saved === 0.0005, s.looser);
});

test('loading matches back from a file', async t => {
  const mk = (id, sec, grain, dir, n, extra) => Object.assign({ id, time: `2026-01-02T03:04:${sec}.000Z`, grain, dir, wave: '589', note: '',
    oil: 24.5123, oilErr: 0.0123, blk: 25.01, sp: 25, n, nErr: 0.00027, nRand: 0.0000084, nTol: 0.0002, nJudge: 0.0003, calC: 0.031, corr: 0.12,
    approach: 'cooling', rate: -0.05, nRef: 1.7, tRef: 25, wRef: 589, dndt: -0.00068, fw: '0.3.1', scr: '0.6.0', x: 10, plot: 'old' }, extra || {});
  const seeded = [
    mk(3, '05', '1', 'ω', 1.700331), mk(4, '06', '=1+1', '-a', 1.7004, { note: 'said "hi", twice' }),
    mk(9, '07', '2', 'n', null, { wave: '486', sim: true, approach: 'steady', rate: 0 }),
  ];
  const p = await t.open({ kit: { granted: false }, before: `localStorage.setItem('autooptics.matches.v1', ${JSON.stringify(JSON.stringify(seeded))});` });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(500);
    const csv = D.matchesCsv();
    out.head = csv.split('\n')[0].split(',').slice(-5).join(',');
    out.button = [__kit.shown('matchLoadBtn'), __kit.text('matchLoadBtn'), __kit.$('matchLoadBtn').disabled, __kit.$('matchLoadBtn').title];
    const before = JSON.parse(JSON.stringify(D.matches));
    __kit.click('matchClearBtn'); __kit.click('matchClearBtn');
    out.cleared = D.matches.length;

    // Through the file chooser, as a person would.
    const give = (text, name) => {
      const dt = new DataTransfer(); dt.items.add(new File([text], name, { type: 'text/csv' }));
      __kit.$('matchFile').files = dt.files;
      __kit.$('matchFile').dispatchEvent(new Event('change', { bubbles: true }));
      return __kit.settle(80);
    };
    await give(csv, 'my matches.csv');
    out.loaded = { n: D.matches.length, hint: __kit.text('hint'), rows: document.querySelectorAll('#matchBody tr').length, stored: JSON.parse(localStorage.getItem('autooptics.matches.v1')).length };
    const close = (a, b, tol) => (a === null || a === undefined) ? (b === null || b === undefined) : Math.abs(a - b) <= tol;
    out.same = before.map((m, i) => { const g = D.matches[i];
      return g && g.id === m.id && g.time === m.time && g.grain === m.grain && g.dir === m.dir && g.wave === m.wave && g.note === m.note && g.approach === m.approach && !!g.sim === !!m.sim
        && close(g.oil, m.oil, 1e-4) && close(g.oilErr, m.oilErr, 1e-4) && close(g.n, m.n, 1e-6) && close(g.nErr, m.nErr, 1e-6) && close(g.nRand, m.nRand, 1e-6)
        && close(g.nTol, m.nTol, 1e-5) && close(g.nJudge, m.nJudge, 1e-5) && close(g.calC, m.calC, 1e-4) && close(g.corr, m.corr, 1e-4) && close(g.wRef, m.wRef, 0.1)
        && close(g.nRef, m.nRef, 1e-5) && close(g.dndt, m.dndt, 1e-6) && g.fw === m.fw && g.scr === m.scr; });
    out.next = (() => { const before = D.matches.length; return before; })();

    await give(csv, 'my matches.csv');
    out.again = { n: D.matches.length, hint: __kit.text('hint') };

    // One of them deleted here, then the file loaded: only that one comes back, with its old number.
    document.querySelector('#matchBody tr:last-child button').click();          // the oldest, match 3
    out.minus = D.matches.map(m => m.id);
    await give(csv, 'my matches.csv');
    out.back = { ids: D.matches.map(m => m.id), hint: __kit.text('hint') };

    // A file saved by an older version: fewer columns, no judging figure.
    const old = 'number,iso_time,grain,direction,light_nm,oil_C,oil_err_C,index,index_err,approach,rate_C_per_min,block_C,setpoint_C,oil_label_index,oil_label_temp_C,oil_dndt_per_C,note,source,index_noise,oil_label_tolerance,oil_correction_C\r\n'
      + '4,2025-11-30T10:00:00.000Z,7,γ,589,24.0000,0.0100,1.660000,0.000180,warming,0.050,25.0000,25.000,1.65000,25.00,-0.000680,"a, b",stage,0.000007,,0.0000\r\n';
    await give(old, 'old.csv');
    const o = D.matches[0];
    out.old = { n: D.matches.length, first: o.grain, id: o.id, nJudge: o.nJudge, nErr: o.nErr, note: o.note, hint: __kit.text('hint') };

    await give('iso_time,elapsed_s,board_s,oil_C\n2026-01-01T00:00:00.000Z,1,1,22\n', 'readings.csv');
    out.wrong = { n: D.matches.length, hint: __kit.text('hint') };
    out.parse = D.parseCsv('a,"b,""c""\nd",\r\n\r\n1,,3\n');
    return out;
  });
  t.check('H the matches file has what it takes to load it back: its last columns are sensor_accuracy_C … screen', s.head === 'sensor_accuracy_C,match_judgement,oil_label_light_nm,firmware,screen', s.head);
  t.check('H "Load matches from a file" is always there, with a tip', s.button[0] && s.button[1] === 'Load matches from a file' && !s.button[2]
    && s.button[3] === 'Add the matches from a matches file saved earlier. Ones already here are skipped.', s.button);
  t.check('H after clearing, loading the saved file brings all three back: "Loaded 3 matches from my matches.csv."',
    s.cleared === 0 && s.loaded.n === 3 && s.loaded.rows === 3 && s.loaded.stored === 3 && s.loaded.hint.startsWith('Loaded 3 matches from my matches.csv.'), [s.cleared, s.loaded]);
  t.check('H every field comes back as it was saved, numbers, text with commas and quotes, and "=1+1" without its apostrophe', s.same.length === 3 && s.same.every(Boolean), s.same);
  t.check('H the file also says which sensor correction they were made with, and the screen passes that on',
    /They were made with an oil sensor correction of \+0\.12 °C\. None is set here now: if it’s the same sensor, type it in under Calibrate the oil sensor\.$/.test(s.loaded.hint), s.loaded.hint);
  t.check('H loading the same file again adds nothing: "All 3 of those matches are already here."', s.again.n === 3 && s.again.hint === 'All 3 of those matches are already here.', s.again);
  t.check('H only a missing one is added, and it keeps its number', JSON.stringify(s.minus) === '[4,9]' && JSON.stringify(s.back.ids) === '[3,4,9]'
    && s.back.hint.startsWith('Loaded 1 match from my matches.csv. The other 2 were already here.'), [s.minus, s.back]);
  t.check('H a file from an older version loads; its match gets the judging figure in use, a free number, and its place in time',
    s.old.n === 4 && s.old.first === '7' && s.old.id === 10 && s.old.nJudge === 0.0002 && Math.abs(s.old.nErr - Math.hypot(0.00018, 0.0002)) < 1e-9 && s.old.note === 'a, b', s.old);
  t.check('H a readings file is turned away: "That isn’t a matches file saved by this screen, so nothing was loaded."',
    s.wrong.n === 4 && s.wrong.hint === 'That isn’t a matches file saved by this screen, so nothing was loaded.', s.wrong);
  t.check('H the file reader copes with quotes, commas and line breaks inside a cell, and with blank lines', JSON.stringify(s.parse) === JSON.stringify([['a', 'b,"c"\nd', ''], ['1', '', '3']]), s.parse);
});

test('readings are kept when the screen is closed', async t => {
  const rowsStored = `new Promise(done => { const r = indexedDB.open('autooptics.readings'); r.onsuccess = () => { const g = r.result.transaction('chunks').objectStore('chunks').getAll();
    g.onsuccess = () => { r.result.close(); done(g.result.reduce((a, c) => a + c.rows.length, 0)); }; }; })`;
  // Served from this computer, as the Mac launcher does. KEPT_FROM_FILE=1 opens it from a file instead, as on Windows.
  const p = await t.open({ viaServer: !process.env.KEPT_FROM_FILE, kit: { granted: true, journal: true }, before: seedOil });
  const a = await p.fn(async rowsStored => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(12500);
    __kit.click('recBtn');
    await __kit.go(13200);
    __kit.click('matchBtn');
    await __kit.go(300);
    await __kit.settle(250);
    const last = D.samples[D.samples.length - 1];
    out.n = D.samples.length; out.kept = D.kept; out.buf = __kit.text('bufInfo'); out.lastX = last.x; out.lastQ = last.q;
    out.recQ = +localStorage.getItem('autooptics.rec.v1');
    out.rings = document.querySelectorAll('#tempChart circle[r="6"]').length;
    out.stored = await eval(rowsStored);                 // what is on disk now, with the window still open
    __kit.setDateOffset(120000);                         // the next start is two minutes later
    return out;
  }, rowsStored);
  await p.load();
  const b = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    out.n0 = D.samples.length; out.kept = D.kept; out.log = __kit.logText(); out.rec = [__kit.text('recBtn'), __kit.text('recInfo')];
    out.from = D.samples.length ? D.samples[0].q : null;
    await __kit.go(6200);
    const old = D.samples[out.n0 - 1], fresh = D.samples[out.n0], last = D.samples[D.samples.length - 1];
    out.n1 = D.samples.length; out.status = __kit.text('statusText'); out.buf = __kit.text('bufInfo');
    out.join = { gap: fresh.x - old.x, segs: [old.seg, fresh.seg], q: [old.q, fresh.q], inOrder: D.samples.every((s, i) => i === 0 || (s.q === D.samples[i - 1].q + 1 && s.x > D.samples[i - 1].x)) };
    out.rings = document.querySelectorAll('#tempChart circle[r="6"]').length;
    document.querySelector('#rangeSeg [data-range="0"]').click();
    out.ringsAll = document.querySelectorAll('#tempChart circle[r="6"]').length;
    const recQ = +localStorage.getItem('autooptics.rec.v1');
    out.want = D.samples.filter(s => s.q >= recQ).length;
    __kit.click('recBtn');
    await __kit.settle(80);
    const lines = __kit.downloads[0].text.trim().split('\n');
    out.saved = { rows: lines.length - 1, first: +lines[1].split(',')[1], last: +lines[lines.length - 1].split(',')[1], oldX: old.x, recKey: localStorage.getItem('autooptics.rec.v1'), tail: lines[1].split(',').slice(15, 26).join(',') };
    __kit.click('clearDataBtn'); __kit.click('clearDataBtn');
    out.deleted = D.samples.length;
    await __kit.settle(250);
    return out;
  });
  await p.load();
  const c = await p.fn(async rowsStored => {
    const out = {}, D = AUTOOPTICS.dev;
    out.n0 = D.samples.length; out.rec = __kit.text('recBtn'); out.stored = await eval(rowsStored);
    // Simulator readings are not kept.
    __kit.click('connectBtn'); await __kit.go(400);
    __kit.click('simBtn'); __kit.click('simBtn'); await __kit.go(200);
    D.link.step(45);
    await __kit.settle(250);
    out.sim = { n: D.samples.length, status: __kit.text('statusText'), buf: __kit.text('bufInfo'), stored: await eval(rowsStored) };
    return out;
  }, rowsStored);
  await p.load();
  const d = await p.fn(async rowsStored => {
    const out = {}, D = AUTOOPTICS.dev;
    out.n0 = D.samples.length;
    await __kit.go(25300);
    await __kit.settle(250);
    out.n = D.samples.length; out.stored = await eval(rowsStored);
    __kit.setDateOffset(120000 + 25 * 3600e3);           // the next start is more than a day later; readings are kept for 24 hours
    return out;
  }, rowsStored);
  await p.load();
  const e = await p.fn(async rowsStored => {
    const D = AUTOOPTICS.dev, n0 = D.samples.length;
    await __kit.settle(250);
    return { n0, stored: await eval(rowsStored), kept: D.kept };
  }, rowsStored);

  t.check('I closing the window with a kept recording running does not ask first', p.dialogs.length === 0, p.dialogs);
  t.check('I readings from the stage are written to this computer as they arrive, every one', a.kept.on && a.n >= 25 && a.stored === a.n, a);
  t.check('I the Capture box says so: "… readings kept on this computer, not yet saved to a file."', a.buf === `${a.n} readings kept on this computer, not yet saved to a file.`, a.buf);
  t.check('I after closing and opening again they are all back, before anything new arrives', b.n0 === a.n && b.from === 1, [a.n, a.stored, b.n0]);
  t.check('I the log says so, and that the recording is still running', b.log.some(l => l === `${b.n0} readings from last time are still here, and the recording is still running`), b.log);
  t.check('I the recording carries on: "Stop and save" with its count', b.rec[0] === 'Stop and save' && new RegExp(`recording, ${b.n0 - (a.recQ - 1)} readings`).test(b.rec[1]), [b.rec, a.recQ]);
  t.check('I the board reconnects and new readings follow the old ones after a gap the length of the time away', /^Connected/.test(b.status) && b.n1 > b.n0
    && b.join.inOrder && b.join.q[1] === b.join.q[0] + 1 && b.join.segs[1] === b.join.segs[0] + 1 && b.join.gap > 60 && b.join.gap < 200, [b.status, b.n0, b.n1, b.join]);
  t.check('I a match keeps its ring on the plot after the restart', a.rings === 1 && b.ringsAll === 1, [a.rings, b.rings, b.ringsAll]);
  t.check('I "Stop and save" saves the whole recording, from before the restart to after it', b.saved.rows === b.want && b.saved.rows > 15 && b.saved.first < b.saved.oldX && b.saved.last > b.saved.oldX && b.saved.recKey === null, [b.want, b.saved]);
  t.check('I each saved row says how it was made', b.saved.tail === `4,0.016,1,40,0.9.9-test,${BUILT_IN},1.7,25,-0.00068,589,`, b.saved.tail);
  t.check('I "Delete readings" deletes the kept ones too: nothing comes back at the next start', b.deleted === 0 && c.n0 === 0 && c.stored === 0 && c.rec === 'Start recording', [b.deleted, c]);
  t.check('I simulator readings are not kept', c.sim.n >= 45 && c.sim.status === 'Simulation, no hardware' && /in memory \(simulator\)/.test(c.sim.buf) && c.sim.stored === 0 && d.n0 === 0, [c.sim, d.n0]);
  t.check('I readings older than "Readings kept" are dropped at the next start, from the plot and from the disk', d.n >= 25 && d.stored === d.n && e.n0 === 0 && e.stored === 0 && e.kept.on, [d, e]);
});

test('leaving while a recording would be lost', async t => {
  const p = await t.open({ kit: { granted: false } });
  await p.fn(async () => {
    __kit.click('simBtn'); await __kit.go(200);
    AUTOOPTICS.dev.link.step(20);
    __kit.click('recBtn');
    AUTOOPTICS.dev.link.step(5);
  });
  await p.load();                                       // the browser asks; the test answers "leave"
  t.check('I a simulator recording is only in memory, so closing the window asks first', p.dialogs.length === 1 && p.dialogs[0] === 'beforeunload', p.dialogs);
}, { dialogsExpected: true });

// The simulator and the pretend board are the same stage: room 22 °C, full power lifts the block 3.55 °C, tau 381 s.
test('time to reach the setpoint', async t => {
  const run = `async (D, sp, marks) => {
    const tile = () => __kit.text('modeSub');
    __kit.change('spInput', String(sp)); await __kit.go(50);
    if (D.latest.mode === 'off') { __kit.click('powerBtn'); await __kit.go(50); }
    const seen = []; let t = 0, arrived = null;
    while (t < 5400 && arrived === null) {
      D.link.step(10); t += 10;
      if (Math.abs(D.latest.sp - D.latest.blk) <= 0.05) arrived = t;
      else if (marks.includes(t)) { const r = D.reachEstimate(); seen.push({ t, s: r && r.s, text: tile() }); }
    }
    for (const m of seen) m.left = arrived === null ? null : arrived - m.t;
    return { arrived, seen, after: tile(), mode: D.latest.mode };
  }`;
  const p = await t.open({ kit: { granted: false } });
  const s = await p.fn(async run => {
    const out = {}, D = AUTOOPTICS.dev, move = eval(`(${run})`);
    __kit.click('simBtn'); await __kit.go(200);
    document.querySelector('#tuning').open = true;
    D.link.step(150);                                  // at rest first
    out.idle = __kit.text('modeSub');
    __kit.change('kp', '0.5'); __kit.change('ki', '0.004'); await __kit.go(50);
    out.gentle = await move(D, 23.5, [40, 100, 200, 400]);          // gentle gains: slow, carried in by the integrator
    __kit.change('kp', '4'); __kit.change('ki', '0.016'); await __kit.go(50);
    out.firm = await move(D, 24.5, [30, 60, 120]);                   // the firmware's own gains: full power most of the way
    D.link.step(60);
    out.holding = __kit.text('modeSub');
    out.cooling = await move(D, 23.6, [30, 60, 100]);                // nothing to do but wait for it to cool
    out.learned = (({ lift, tau, room, sure }) => ({ lift, tau, room, sure }))(D.plantNow());
    __kit.change('spInput', '27'); await __kit.go(50);               // more than full power can do: it tops out at 25.55
    D.link.step(60);
    out.tooFar = { text: __kit.text('modeSub'), r: D.reachEstimate() };
    __kit.change('spInput', '25.8'); await __kit.go(50);             // a little past what it can do: not clear either way
    D.link.step(30);
    out.edge = __kit.text('modeSub');
    __kit.change('spInput', '21'); await __kit.go(50);               // below the room
    D.link.step(60);
    out.tooCold = __kit.text('modeSub');
    out.tip = __kit.$('heatTile').title;
    out.stored = localStorage.getItem('autooptics.plant.v1');
    return out;
  }, run);
  const close = m => m.s !== null && Math.abs(m.s - m.left) <= Math.max(30, 0.2 * m.left);
  t.check('J with the heater off there is no estimate', s.idle === '\u00a0', s.idle);
  t.check('J heating with gentle gains (Kp 0.5, Ki 0.004): each estimate is within 20 % (or 30 s) of what then happened', s.gentle.arrived > 200 && s.gentle.seen.length >= 3 && s.gentle.seen.every(close), s.gentle);
  t.check('J the Heater tile says it: "Heating to 23.50 °C · about N min"', s.gentle.seen.every(m => /^Heating to 23\.50 °C · (about \d+ min|under a minute)$/.test(m.text)), s.gentle.seen.map(m => m.text));
  t.check('J with the firmware’s own gains too (Kp 4, Ki 0.016)', s.firm.arrived > 100 && s.firm.seen.length >= 2 && s.firm.seen.every(close), s.firm);
  t.check('J once it is holding the estimate is gone: "Holding 24.50 °C"', s.holding === 'Holding 24.50 °C', s.holding);
  t.check('J cooling to a lower setpoint is estimated as well: "Cooling to 23.60 °C · about N min"', s.cooling.arrived > 100 && s.cooling.seen.length >= 2 && s.cooling.seen.every(close)
    && s.cooling.seen.every(m => /^Cooling to 23\.60 °C · (about \d+ min|under a minute)$/.test(m.text)), s.cooling);
  t.check('J after a warm-up and a cool-down the screen knows the stage: lift within 15 % of 3.55 °C, tau within 20 % of 381 s, the room within 0.1 °C',
    s.learned.sure && Math.abs(s.learned.lift / 3.55 - 1) < 0.15 && Math.abs(s.learned.tau / 381 - 1) < 0.2 && Math.abs(s.learned.room - 22) < 0.1, s.learned);
  t.check('J a setpoint full power cannot reach: "Heating to 27.00 °C · won’t get there at this power"', s.tooFar.text === 'Heating to 27.00 °C · won’t get there at this power', s.tooFar);
  t.check('J one only just out of reach is not called flatly: "Heating to 25.80 °C · may not get there at this power" or "N min or more"', /^Heating to 25\.80 °C · (may not get there at this power|\d+ min or more)$/.test(s.edge), s.edge);
  t.check('J a setpoint below the room: "Cooling to 21.00 °C · won’t cool that far"', s.tooCold === 'Cooling to 21.00 °C · won’t cool that far', s.tooCold);
  t.check('J the Heater tile’s tip says where the time comes from', /The time to reach the setpoint is an estimate from how the stage has responded so far\.$/.test(s.tip), s.tip);
  t.check('J nothing learned in the simulator is kept for the real stage', s.stored === null, s.stored);

  // A first guess that is badly off: the supply current typed in as 0.8 A makes it expect 14 °C of lift.
  const p2 = await t.open({ kit: { granted: false }, before: `localStorage.setItem('autooptics.prefs.v1', '{"supplyA":0.8}');` });
  const w = await p2.fn(async run => {
    const out = {}, D = AUTOOPTICS.dev, move = eval(`(${run})`);
    __kit.click('simBtn'); await __kit.go(200);
    D.link.step(150);
    out.guess = D.plantPrior();
    __kit.change('spInput', '27'); await __kit.go(50);
    __kit.click('powerBtn'); await __kit.go(50);
    D.link.step(40);
    out.unsure = { text: __kit.text('modeSub'), plant: { sure: D.plantNow().sure } };          // the guess says 27 is easy; nothing has contradicted it yet
    D.link.step(200);
    const pl = D.plantNow();
    out.after4min = { rate: pl.lift / pl.tau, sure: pl.sure, text: __kit.text('modeSub') };
    return out;
  }, run);
  t.check('J the first guess scales with the square of the supply current under Preferences', Math.abs(w.guess.lift - 5.64 * (0.8 / 0.5) ** 2) < 0.01 && w.guess.tau === 590, w.guess);
  t.check('J four minutes of heating teach it how fast full power really warms the block (within 20 %)', Math.abs(w.after4min.rate / (3.55 / 381) - 1) < 0.2, w.after4min);
  t.check('J while it is still going on a guess it never says flatly that the block won’t get there, only that it may not',
    !w.unsure.plant.sure && !/won’t/.test(w.unsure.text) && !w.after4min.sure && /^Heating to 27\.00 °C · (may not get there at this power|\d+ min or more)$/.test(w.after4min.text), [w.unsure, w.after4min]);

  // On the real stage (the pretend board), what was learned is kept for next time.
  const p3 = await t.open({ kit: { granted: true } });
  const b = await p3.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(60000);
    __kit.change('spInput', '24.2'); await __kit.go(100);
    __kit.click('powerBtn');
    await __kit.go(40000);
    out.early = { text: __kit.text('modeSub'), stored: localStorage.getItem('autooptics.plant.v1') };
    await __kit.go(15 * 60000);
    __kit.click('powerBtn');                           // off, and let it cool
    await __kit.go(8 * 60000);
    out.stored = JSON.parse(localStorage.getItem('autooptics.plant.v1'));
    return out;
  });
  t.check('J on the stage the estimate shows within a minute of starting, from the first guess', /^(Heating|Cooling) to 24\.20 °C · (about \d+ min|under a minute)$/.test(b.early.text) && b.early.stored === null, b.early);
  t.check('J after a hold and a cool-down the stage’s numbers are kept for next time, with the supply current they go with',
    b.stored && Math.abs(b.stored.lift / 3.55 - 1) < 0.15 && Math.abs(b.stored.tau / 381 - 1) < 0.2 && b.stored.amps === 0.5 && typeof b.stored.at === 'string', b.stored);
});

// The simulator's oil settles at 0.6 of the block's rise above 22 °C, 20 s behind. The screen starts out assuming 0.68.
test('holding the oil', async t => {
  const p = await t.open({ kit: { granted: false }, before: seedOil });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, sent = [];
    const tile = () => __kit.text('modeSub'), pressed = () => Array.from(__kit.$('holdSeg').children).map(b => b.getAttribute('aria-pressed')).join(',');
    const oilMean = n => { const r = D.samples.slice(-n); return r.reduce((a, x) => a + x.oil, 0) / r.length; };
    __kit.click('simBtn'); await __kit.go(200);
    const real = D.link.send; D.link.send = line => { if (!/^ping|^get/.test(line)) sent.push(line); return real.call(D.link, line); };
    document.querySelector('#tuning').open = true;
    __kit.change('kp', '4'); __kit.change('ki', '0.016'); await __kit.go(50);
    D.link.step(150);
    out.before = { pressed: pressed(), note: __kit.text('holdNote'), key: __kit.shown('oilTargetKey'), field: __kit.$('spInput').value };
    sent.length = 0;
    document.querySelector('#holdSeg [data-hold=oil]').click();
    out.chosen = { pressed: pressed(), note: __kit.text('holdNote'), key: __kit.shown('oilTargetKey'), field: __kit.$('spInput').value, sent: sent.slice(), pref: D.holdWhat, stored: D.prefs.holdWhat };
    __kit.change('spInput', '23'); await __kit.go(50);
    out.typed = { sent: sent.slice(), target: D.oilHold.target, stored: localStorage.getItem('autooptics.oilhold.v1') };
    __kit.click('powerBtn'); await __kit.go(50);
    D.link.step(5);
    out.start = { sent: sent.slice(), mode: D.latest.mode, sp: D.latest.sp, ot: D.latest.ot, tile: tile(), field: __kit.$('spInput').value };
    let peak = -Infinity;
    for (let i = 0; i < 60; i++) { D.link.step(30); peak = Math.max(peak, oilMean(10)); if (i === 9) out.at5 = { oil: oilMean(30), sp: D.latest.sp, tile: tile() }; }
    out.settled = { oil: oilMean(60), sp: D.latest.sp, blk: D.latest.blk, tile: tile(), gain: D.oilGain(), peak, moves: sent.filter(l => /^sp /.test(l)).length, field: __kit.$('spInput').value };
    // A new target: this time the screen knows how the oil follows the block.
    sent.length = 0; peak = -Infinity;
    __kit.change('spInput', '23.3'); await __kit.go(50);
    out.second = { first: sent[0] };
    for (let i = 0; i < 20; i++) { D.link.step(30); peak = Math.max(peak, oilMean(10)); }
    Object.assign(out.second, { oil: oilMean(60), tile: tile(), peak, moves: sent.filter(l => /^sp /.test(l)).length });
    const rows = D.csvText(D.samples.slice(-1)).split('\n');
    out.csv = [rows[0].split(',')[25], rows[1].split(',')[25]];
    out.dashes = document.querySelectorAll('#tempChart path[stroke-dasharray]').length;
    // The oil's wander must not be chased: left alone on target, the block's setpoint stays put.
    sent.length = 0; D.link.step(600);
    out.quiet = sent.filter(l => /^sp /.test(l)).length;
    // More than the block is allowed to do (cutoff 40 °C, so the block stops at 39).
    __kit.change('spInput', '38'); await __kit.go(50);
    D.link.step(5);
    out.capped = { sp: D.latest.sp, hint: __kit.text('hint'), tile: tile() };
    __kit.change('spInput', '41'); await __kit.go(50);
    out.refused = { target: D.oilHold.target, hint: __kit.text('hint') };
    // From the index wanted.
    __kit.change('spInput', '23.3'); await __kit.go(50);
    __kit.change('nTarget', '1.7010'); await __kit.go(50);
    out.use = { shown: __kit.shown('nTargetUse'), text: __kit.text('nTargetUse'), out: __kit.text('nTargetOut') };
    __kit.click('nTargetUse'); await __kit.go(50);
    out.used = { target: D.oilHold.target, hint: __kit.text('hint'), field: __kit.$('spInput').value };
    // Back to holding the block: nothing is sent, and the box shows the block's setpoint again.
    D.link.step(5); sent.length = 0;
    document.querySelector('#holdSeg [data-hold=blk]').click(); await __kit.go(50);
    D.link.step(5);
    out.back = { sent: sent.slice(), field: __kit.$('spInput').value, sp: D.latest.sp, ot: D.latest.ot, tile: tile(), note: __kit.text('holdNote') };
    // And to the oil again while holding: it carries on from where the oil is, with no jump.
    sent.length = 0;
    document.querySelector('#holdSeg [data-hold=oil]').click(); await __kit.go(50);
    out.again = { sent: sent.slice(), target: D.oilHold.target, oil: oilMean(30) };
    return out;
  });
  t.check('K the Heater control box has "Hold the  Block | Oil", on Block to begin with', s.before.pressed === 'true,false' && !s.before.key
    && s.before.note === 'The heater holds the block at this temperature. The oil runs a little cooler.', s.before);
  t.check('K choosing Oil sends nothing by itself; the setpoint box now means the oil, starting from where it is', s.chosen.pressed === 'false,true' && s.chosen.sent.length === 0 && s.chosen.field === '22.00'
    && s.chosen.pref === 'oil' && s.chosen.key && /^The heater holds the oil at this temperature by moving the block’s setpoint\./.test(s.chosen.note), s.chosen);
  t.check('K typing an oil setpoint with the heater off sends nothing; in the simulator neither it nor the choice of Oil is stored for the real stage', s.typed.sent.length === 0 && s.typed.target === 23 && s.typed.stored === null && s.chosen.stored === 'blk', [s.typed, s.chosen.stored]);
  t.check('K turning the heater on sends the block’s setpoint for it first (22 + 1 ÷ 0.68 = 23.471), then the hold',
    s.start.sent.length === 2 && /^sp 23\.4[67]\d$/.test(s.start.sent[0]) && s.start.sent[1] === 'mode pi' && s.start.mode === 'pi' && Math.abs(s.start.sp - 23.471) < 0.005 && s.start.ot === 23 && s.start.field === '23.00', s.start);
  t.check('K the tile says "Heating the oil to 23.00 °C", with the block’s time to get there', /^Heating the oil to 23\.00 °C( · (about \d+ min|\d+ to \d+ min|under a minute))?$/.test(s.start.tile), s.start.tile);
  t.check('K the first guess leaves the oil short; the screen then nudges the block up until the oil is within 0.05 °C of 23', Math.abs(s.settled.oil - 23) < 0.05 && s.settled.sp > 23.55 && s.settled.sp < 23.75
    && s.settled.moves >= 2 && s.settled.moves <= 6 && s.settled.tile === 'Holding the oil at 23.00 °C' && s.settled.field === '23.00', [s.at5, s.settled]);
  t.check('K it never overshoots: this stage can only cool by waiting', s.settled.peak < 23.05, s.settled.peak);
  t.check('K by then it has learned how the oil follows the block here (0.6, not the 0.68 it started with)', Math.abs(s.settled.gain - 0.6) < 0.03, s.settled.gain);
  t.check('K a new oil setpoint goes straight to the right block setpoint (24.167 for 23.3) and lands within 0.05 °C without overshoot',
    /^sp 24\.1[5-8]\d$/.test(s.second.first) && Math.abs(s.second.oil - 23.3) < 0.05 && s.second.peak < 23.35 && s.second.tile === 'Holding the oil at 23.30 °C', s.second);
  t.check('K the readings file has the oil target in its own column, and the plot draws it dashed', s.csv[0] === 'oil_target_C' && s.csv[1] === '23.300' && s.dashes === 2, [s.csv, s.dashes]);
  t.check('K settled on target, the block’s setpoint is left alone', s.quiet === 0, s.quiet);
  t.check('K an oil setpoint the block cannot be allowed to reach: the block stops at 39 °C and the screen says so', Math.abs(s.capped.sp - 39) < 0.001
    && s.capped.hint === 'The block would have to go above 39 °C to bring the oil to 38.00 °C, so it stops there.' && / · the block is at its limit$/.test(s.capped.tile), s.capped);
  t.check('K one above the cutoff itself is refused as before', s.refused.target === 38 && /^Setpoint must be 39 °C or lower/.test(s.refused.hint), s.refused);
  t.check('K "Hold the oil there" under Index wanted sets the oil setpoint that gives the index', s.use.shown && s.use.text === 'Hold the oil there'
    && Math.abs(s.used.target - (25 + (1.7010 - 1.7) / -0.00068)) < 0.006 && s.used.field === s.used.target.toFixed(2) && /^The oil setpoint is now 23\.53 °C, where its index is 1\.701\.$/.test(s.used.hint), [s.use, s.used]);
  t.check('K back on Block nothing is sent: the block stays where the oil hold left it, and the box shows its setpoint', s.back.sent.length === 0 && s.back.ot === null
    && s.back.field === s.back.sp.toFixed(2) && /^(Holding|Heating to|Cooling to)/.test(s.back.tile) && /holds the block/.test(s.back.note), s.back);
  t.check('K back on Oil while the block is still on its way, nothing is sent and the oil setpoint becomes where the oil will land (23.53)', s.again.sent.length === 0 && Math.abs(s.again.target - 23.53) < 0.05, s.again);
});

test('the oil hold turns the heater off if the oil reading strays', async t => {
  // The sensor comes out of the oil while the oil is being held.
  const p = await t.open({ kit: { granted: true } });
  const a = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, K = __kit.board.knobs;
    const state = () => ({ mode: D.latest.mode, sp: D.latest.sp, tile: __kit.text('modeSub'), notice: __kit.shown('notice') ? __kit.text('noticeText') : '', red: !__kit.$('notice').classList.contains('amber') });
    await __kit.go(3000); document.querySelector('#tuning').open = true;
    __kit.change('kp', '4'); __kit.change('ki', '0.016'); await __kit.go(1500);
    await __kit.go(60000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    out.note = __kit.text('holdNote');
    __kit.change('spInput', '23.2'); await __kit.go(100);
    __kit.click('powerBtn');
    await __kit.go(18 * 60000);
    out.holding = state(); out.oil = D.samples.slice(-60).reduce((x, r) => x + r.oil, 0) / 60;
    const at = __kit.now(), spBefore = D.latest.sp;
    K.fixOil = 22.3;                                   // the slide is lifted: the sensor now reads the room
    let took = null;
    for (let i = 1; i <= 120 && took === null; i++) { await __kit.go(1000); if (D.latest.mode === 'off') took = i; }
    out.tripped = Object.assign(state(), { took, off: __kit.sentOf('^off$', at).length, raised: __kit.sentOf('^sp ', at).length, spBefore, log: __kit.logText().find(l => /^Heater turned off/.test(l)) || '' });
    await __kit.go(30000);
    out.stays = state();
    delete K.fixOil;                                   // the sensor is back in the oil
    await __kit.go(5000);
    __kit.click('powerBtn'); await __kit.go(3000);
    out.again = state();
    return out;
  });
  t.check('L the box says what will happen: "… If the oil reading strays 0.3 °C from the setpoint, the heater turns itself off, so turn it off yourself before changing the slide or the oil."',
    / If the oil reading strays 0\.3 °C from the setpoint, the heater turns itself off, so turn it off yourself before changing the slide or the oil\.$/.test(a.note), a.note);
  t.check('L the oil is held at 23.20 °C to begin with', a.holding.mode === 'pi' && Math.abs(a.oil - 23.2) < 0.06 && a.holding.tile === 'Holding the oil at 23.20 °C' && a.holding.notice === '', [a.holding, a.oil]);
  t.check('L when the sensor leaves the oil the heater is turned off within half a minute, and the block is not pushed up first', a.tripped.took !== null && a.tripped.took <= 30 && a.tripped.off === 1 && a.tripped.raised === 0
    && a.tripped.mode === 'off', a.tripped);
  t.check('L a red notice says why: "Heater turned off: the oil reading moved N °C away from its setpoint while it was being held. Was the slide or the oil changed? Check that the oil sensor is in the oil, then turn the heater on again."',
    a.tripped.red && /^Heater turned off: the oil reading moved \d\.\d\d °C away from its setpoint while it was being held\. Was the slide or the oil changed\? Check that the oil sensor is in the oil, then turn the heater on again\.$/.test(a.tripped.notice)
    && a.tripped.log === a.tripped.notice, a.tripped);
  t.check('L it stays off and the notice stays up until someone acts', a.stays.mode === 'off' && a.stays.notice === a.tripped.notice, a.stays);
  t.check('L turning the heater on again clears the notice and takes up the hold', a.again.mode === 'pi' && a.again.notice === '' && /the oil (to|at) 23\.20 °C/.test(a.again.tile), a.again);

  // The sensor was never in the oil: its reading does not follow the block at all.
  const p2 = await t.open({ kit: { granted: true } });
  const b = await p2.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, K = __kit.board.knobs;
    await __kit.go(3000); document.querySelector('#tuning').open = true;
    __kit.change('kp', '4'); __kit.change('ki', '0.016'); await __kit.go(1500);
    K.fixOil = 22.5;
    await __kit.go(60000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '23.5'); await __kit.go(100);
    const at = __kit.now();
    __kit.click('powerBtn');
    let took = null, top = -Infinity;
    for (let i = 1; i <= 1200 && took === null; i++) { await __kit.go(1000); top = Math.max(top, D.latest.sp); if (i > 5 && D.latest.mode === 'off') took = i; }
    out.took = took; out.top = top; out.first = +__kit.sentOf('^sp ', at)[0].line.split(' ')[1]; out.moves = __kit.sentOf('^sp ', at).length;
    out.notice = __kit.shown('notice') ? __kit.text('noticeText') : ''; out.blk = D.latest.blk;
    return out;
  });
  t.check('L a sensor that never follows the block: the heater is turned off on the way up, within two minutes, and the block is sent nowhere else', b.took !== null && b.took < 120 && b.moves === 1 && Math.abs(b.top - b.first) < 0.001, b);
  t.check('L "Heater turned off: the block has moved 0.6 °C and the oil reading has not moved. Check that the oil sensor is in the oil, then turn the heater on again."',
    b.notice === 'Heater turned off: the block has moved 0.6 °C and the oil reading has not moved. Check that the oil sensor is in the oil, then turn the heater on again.', b.notice);
});

// What the audit of 19 December found in the oil hold, one case each. All on the pretend board
// (room 22 °C, oil at 0.6 of the block's rise) with the gains in use on the stage.
test('the oil hold: ways in, and changes while it is under way', async t => {
  const setup = `async () => {
    const D = AUTOOPTICS.dev;
    await __kit.go(3000); document.querySelector('#tuning').open = true;
    __kit.change('kp', '4'); __kit.change('ki', '0.016'); await __kit.go(1500);
    return D;
  }`;
  const oilMean = `n => { const r = AUTOOPTICS.dev.samples.slice(-n); return r.reduce((a, x) => a + x.oil, 0) / r.length; }`;

  // Manual, then back to Hold temperature, with Oil selected and a stale block setpoint of 30 on the board.
  const p1 = await t.open({ kit: { granted: true } });
  const a = await p1.fn(async (setup, oilMean) => {
    const D = await eval(`(${setup})`)(), mean = eval(oilMean), out = {};
    await __kit.go(30000);
    __kit.change('spInput', '30'); await __kit.go(1500);                 // the board's own setpoint is now 30
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '22.6'); await __kit.go(100);
    document.querySelector('#modeSeg [data-mode=man]').click();
    __kit.click('powerBtn'); await __kit.go(1500);
    const range = __kit.$('dutyRange'); range.value = '100'; range.dispatchEvent(new Event('input', { bubbles: true })); range.dispatchEvent(new Event('change', { bubbles: true }));
    await __kit.go(60000);
    out.manual = { mode: D.latest.mode, sp: D.latest.sp, duty: D.latest.duty };
    const at = __kit.now();
    document.querySelector('#modeSeg [data-mode=pi]').click();
    await __kit.go(3000);
    out.sent = __kit.sent(at).filter(l => !/^ping/.test(l));
    out.after = { mode: D.latest.mode, sp: D.latest.sp, ot: D.latest.ot, tile: __kit.text('modeSub') };
    await __kit.go(20 * 60000);
    out.later = { mode: D.latest.mode, oil: mean(60), sp: D.latest.sp, tile: __kit.text('modeSub'), notice: __kit.shown('notice') ? __kit.text('noticeText') : '' };
    return out;
  }, setup, oilMean);
  t.check('M Manual → Hold temperature with Oil selected sends the block’s setpoint for the oil before the hold, not the stale 30 °C', a.manual.mode === 'man' && a.manual.sp === 30
    && a.sent.length >= 2 && /^sp 2[23]\.\d+$/.test(a.sent[0]) && a.sent[1] === 'mode pi' && a.after.mode === 'pi' && a.after.sp < 24 && a.after.ot === 22.6, a);
  t.check('M and the oil is then held at 22.60 °C, with nothing tripped', a.later.mode === 'pi' && Math.abs(a.later.oil - 22.6) < 0.06 && a.later.notice === '' && a.later.tile === 'Holding the oil at 22.60 °C', a.later);

  // The target changed in the second after "Turn heater on", and again while the block is on its way.
  const p2 = await t.open({ kit: { granted: true } });
  const b = await p2.fn(async (setup, oilMean) => {
    const D = await eval(`(${setup})`)(), mean = eval(oilMean), out = {};
    await __kit.go(60000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '22.8'); await __kit.go(100);
    const at = __kit.now();
    __kit.click('powerBtn');
    __kit.change('spInput', '23.2');                                    // before the board has said it is holding
    await __kit.go(3000);
    out.sent = __kit.sent(at).filter(l => /^sp |^mode/.test(l));
    await __kit.go(57000);
    const at2 = __kit.now();
    __kit.click('spUp');                                                // 23.3, a minute into the heat-up
    await __kit.go(1500);
    out.nudge = { sent: __kit.sent(at2).filter(l => /^sp /.test(l)), target: D.oilHold.target };
    let peak = -Infinity;
    for (let i = 0; i < 50; i++) { await __kit.go(30000); peak = Math.max(peak, mean(30)); }
    out.end = { oil: mean(60), peak, mode: D.latest.mode, notice: __kit.shown('notice') ? __kit.text('noticeText') : '' };
    return out;
  }, setup, oilMean);
  const lastSp = l => +l[l.length - 1].split(' ')[1];
  t.check('M a target typed in the second after "Turn heater on" is sent as soon as the hold is running', b.sent.filter(l => /^sp /.test(l)).length >= 2
    && Math.abs(lastSp(b.sent.filter(l => /^sp /.test(l))) - (22 + 1.2 / 0.6)) < 0.45, b.sent);
  t.check('M a target changed while the block is on its way allows for the oil’s lag: the oil lands on 23.30 without going more than 0.08 °C over', b.nudge.target === 23.3 && b.nudge.sent.length === 1
    && b.end.mode === 'pi' && b.end.notice === '' && Math.abs(b.end.oil - 23.3) < 0.06 && b.end.peak < 23.38, [b.nudge, b.end]);

  // Choosing Oil while a block hold is still heating up.
  const p3 = await t.open({ kit: { granted: true } });
  const c = await p3.fn(async (setup, oilMean) => {
    const D = await eval(`(${setup})`)(), mean = eval(oilMean), out = {};
    await __kit.go(60000);
    __kit.change('spInput', '24.2'); await __kit.go(1500);
    __kit.click('powerBtn'); await __kit.go(45000);
    const at = __kit.now();
    document.querySelector('#holdSeg [data-hold=oil]').click();
    out.chosen = { target: D.oilHold.target, oilNow: mean(10), sent: __kit.sent(at).filter(l => /^sp |^mode|^off/.test(l)), field: __kit.$('spInput').value };
    await __kit.go(15 * 60000);
    out.end = { mode: D.latest.mode, oil: mean(60), target: D.oilHold.target, notice: __kit.shown('notice') ? __kit.text('noticeText') : '', tile: __kit.text('modeSub') };
    return out;
  }, setup, oilMean);
  t.check('M choosing Oil during a block heat-up sends nothing and sets the oil setpoint to where the oil is heading (22 + 0.6 × 2.2 = 23.32), not where it is', c.chosen.sent.length === 0
    && Math.abs(c.chosen.target - 23.32) < 0.25 && c.chosen.target > c.chosen.oilNow + 0.3 && c.chosen.field === c.chosen.target.toFixed(2), c.chosen);
  t.check('M and it is not turned off a minute later: the oil arrives and is held', c.end.mode === 'pi' && c.end.notice === '' && Math.abs(c.end.oil - c.end.target) < 0.08 && /^Holding the oil at/.test(c.end.tile), c.end);

  // The room warms by 0.7 °C over 70 minutes during a hold.
  const p4 = await t.open({ kit: { granted: true } });
  const d = await p4.fn(async (setup, oilMean) => {
    const D = await eval(`(${setup})`)(), mean = eval(oilMean), out = {}, K = __kit.board.knobs;
    await __kit.go(60000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '23'); await __kit.go(100);
    __kit.click('powerBtn');
    await __kit.go(15 * 60000);
    out.before = { oil: mean(60), sp: D.latest.sp, arrived: D.oilHold.arrived, budget: D.oilHold.budget };
    let worst = 0;
    for (let m = 1; m <= 70; m++) { K.room = 22 + 0.01 * m; await __kit.go(60000); worst = Math.max(worst, Math.abs(mean(60) - 23)); }
    out.after = { mode: D.latest.mode, oil: mean(60), sp: D.latest.sp, worst, notice: __kit.shown('notice') ? __kit.text('noticeText') : '' };
    return out;
  }, setup, oilMean);
  t.check('M once the oil has arrived the trims are counted afresh, with room to follow the room (1.5 °C)', d.before.arrived && d.before.budget === 1.5 && Math.abs(d.before.oil - 23) < 0.06, d.before);
  t.check('M the room warming 0.7 °C over 70 minutes is followed, not tripped on: the block comes down about 0.47 °C and the oil stays within 0.08 °C', d.after.mode === 'pi' && d.after.notice === ''
    && d.after.worst < 0.08 && d.before.sp - d.after.sp > 0.3 && d.before.sp - d.after.sp < 0.65, [d.before, d.after]);

  // Reconnecting part-way up, changing the sensor correction, Restore defaults, and what the simulator leaves behind.
  const p5 = await t.open({ kit: { granted: true } });
  const e = await p5.fn(async (setup, oilMean) => {
    const D = await eval(`(${setup})`)(), mean = eval(oilMean), out = {};
    await __kit.go(60000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '23.4'); await __kit.go(100);
    __kit.click('powerBtn'); await __kit.go(60000);
    out.kept = JSON.parse(localStorage.getItem('autooptics.oilhold.v1'));
    __kit.unplug(); await __kit.go(2000); __kit.replug(); await __kit.go(5000);
    await __kit.go(2000);
    out.resumed = { mode: D.latest.mode, aimedFor: D.oilHold.aimedFor, budget: D.oilHold.budget, what: D.holdWhat, resent: __kit.sentOf('^sp ', __kit.now() - 7000).length };
    await __kit.go(25 * 60000);
    out.held = { mode: D.latest.mode, oil: mean(60), notice: __kit.shown('notice') ? __kit.text('noticeText') : '' };
    // the sensor correction is changed by 0.4 °C during the hold
    document.querySelector('#calBox').open = true;
    const at = __kit.now(), spWas = D.latest.sp;
    __kit.change('calOil', '0.4'); await __kit.go(2000);
    out.cal = { sent: __kit.sent(at).filter(l => /^sp |^off/.test(l)), spWas };
    await __kit.go(15 * 60000);
    out.afterCal = { mode: D.latest.mode, oil: mean(60), notice: __kit.shown('notice') ? __kit.text('noticeText') : '' };
    // Restore defaults under Preferences
    document.querySelector('#viewSeg [data-view=prefs]').click();
    __kit.click('prefsResetBtn');
    document.querySelector('#viewSeg [data-view=stage]').click();
    await __kit.go(3000);
    out.reset = { what: D.holdWhat, ot: D.latest.ot, tile: __kit.text('modeSub') };
    // the simulator: its own choice and target
    __kit.click('connectBtn'); await __kit.go(600);
    __kit.click('simBtn'); __kit.click('simBtn'); await __kit.go(300);
    out.simStart = { what: D.holdWhat, target: D.oilHold.target };
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '30'); await __kit.go(100);
    out.simSet = { what: D.holdWhat, target: D.oilHold.target };
    __kit.click('connectBtn'); await __kit.go(600);
    out.backToStage = { what: D.holdWhat, target: D.oilHold.target, stored: JSON.parse(localStorage.getItem('autooptics.oilhold.v1')).target, pref: D.prefs.holdWhat };
    return out;
  }, setup, oilMean);
  t.check('M what the hold needs to carry on is kept: the target, which target the block was sent for, where to, and the allowance', e.kept.target === 23.4 && e.kept.aimedFor === 23.4
    && typeof e.kept.aimSp === 'number' && e.kept.budget > 0.3, e.kept);
  t.check('M a reconnect part-way up carries on without sending the block anywhere, with the same allowance', e.resumed.mode === 'pi' && e.resumed.aimedFor === 23.4 && e.resumed.what === 'oil'
    && Math.abs(e.resumed.budget - e.kept.budget) < 1e-9 && e.resumed.resent === 0, e.resumed);
  t.check('M and the oil is brought to 23.40 °C all the same, with nothing tripped', e.held.mode === 'pi' && e.held.notice === '' && Math.abs(e.held.oil - 23.4) < 0.06, e.held);
  t.check('M changing the sensor correction by +0.4 °C during a hold moves the block down to suit (0.4 ÷ 0.6) and does not turn the heater off', e.cal.sent.length === 1 && /^sp /.test(e.cal.sent[0])
    && Math.abs((e.cal.spWas - +e.cal.sent[0].split(' ')[1]) - 0.4 / 0.6) < 0.12 && e.afterCal.mode === 'pi' && e.afterCal.notice === '' && Math.abs(e.afterCal.oil - 23.4) < 0.08, [e.cal, e.afterCal]);
  t.check('M "Restore defaults" leaves Block or Oil alone: the oil is still being held', e.reset.what === 'oil' && e.reset.ot === 23.4 && /the oil (at|to) 23\.40 °C/.test(e.reset.tile), e.reset);
  t.check('M the simulator starts on Block with no oil target of its own, whatever the stage was doing', e.simStart.what === 'blk' && e.simStart.target === null, e.simStart);
  t.check('M and an oil target of 30 °C set in the simulator is not there when the stage is next used', e.simSet.what === 'oil' && e.simSet.target === 30
    && e.backToStage.what === 'oil' && e.backToStage.target === 23.4 && e.backToStage.stored === 23.4 && e.backToStage.pref === 'oil', [e.simSet, e.backToStage]);
});

test('the oil hold and a sensor that is not in the oil', async t => {
  const setup = `async () => {
    const D = AUTOOPTICS.dev;
    await __kit.go(3000); document.querySelector('#tuning').open = true;
    __kit.change('kp', '4'); __kit.change('ki', '0.016'); await __kit.go(1500);
    return D;
  }`;
  // Out of the oil from the start, and a target the heater cannot reach: before, 100 % for ever with nothing said.
  const p1 = await t.open({ kit: { granted: true } });
  const a = await p1.fn(async setup => {
    const D = await eval(`(${setup})`)(), out = {}, K = __kit.board.knobs;
    K.fixOil = 22.3;
    await __kit.go(60000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '25'); await __kit.go(100);
    const at = __kit.now();
    __kit.click('powerBtn');
    let took = null;
    for (let i = 1; i <= 900 && took === null; i++) { await __kit.go(1000); if (i > 5 && D.latest.mode === 'off') took = i; }
    out.first = { took, sp: +__kit.sentOf('^sp ', at)[0].line.split(' ')[1], blk: D.latest.blk, notice: __kit.shown('notice') ? __kit.text('noticeText') : '' };
    // Turned on again three times with the sensor still out: the block is never sent further than before.
    out.aims = [];
    for (let k = 0; k < 3; k++) {
      await __kit.go(4000);
      const from = __kit.now();
      __kit.click('powerBtn'); await __kit.go(2000);
      const sp = __kit.sentOf('^sp ', from).map(r => +r.line.split(' ')[1]);
      let off = null;
      for (let i = 1; i <= 900 && off === null; i++) { await __kit.go(1000); if (D.latest.mode === 'off') off = i; }
      out.aims.push({ sp: sp[0], off });
    }
    return out;
  }, setup);
  t.check('N a sensor out of the oil from the start, with a target out of the heater’s reach: turned off within two minutes, saying the oil has not moved', a.first.took !== null && a.first.took < 120
    && /^Heater turned off: the block has moved 0\.6 °C and the oil reading has not moved\./.test(a.first.notice), a.first);
  t.check('N turning it on again with the sensor still out never sends the block further than the time before, and it is turned off again each time', a.aims.every(x => x.sp <= a.first.sp + 0.001 && x.off !== null && x.off < 300), [a.first.sp, a.aims]);

  // A slide change with the heater off: the sensor reads the room for five minutes, then goes back.
  const p2 = await t.open({ kit: { granted: true } });
  const b = await p2.fn(async setup => {
    const D = await eval(`(${setup})`)(), out = {}, K = __kit.board.knobs;
    const mean = n => { const r = D.samples.slice(-n); return r.reduce((x, y) => x + y.oil, 0) / r.length; };
    await __kit.go(60000);
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '23.2'); await __kit.go(100);
    __kit.click('powerBtn'); await __kit.go(20 * 60000);
    out.held = { oil: mean(60), sp: D.latest.sp, line: D.oilLine(), gain: JSON.parse(localStorage.getItem('autooptics.oilhold.v1')).gain };
    __kit.click('powerBtn'); await __kit.go(3000);                       // heater off for the change
    K.fixOil = 22.2; await __kit.go(5 * 60000);
    delete K.fixOil; await __kit.go(60000);
    out.lineAfter = D.oilLine(); out.gainAfter = JSON.parse(localStorage.getItem('autooptics.oilhold.v1')).gain;
    const at = __kit.now();
    __kit.click('powerBtn'); await __kit.go(2000);
    out.aim = +__kit.sentOf('^sp ', at)[0].line.split(' ')[1];
    let peak = -Infinity;
    for (let i = 0; i < 30; i++) { await __kit.go(30000); peak = Math.max(peak, mean(30)); }
    out.end = { mode: D.latest.mode, oil: mean(60), peak };
    // the fit itself, with a quarter of its readings a degree low
    const xs = [], ys = [];
    for (let i = 0; i < 900; i++) { const x = 23 + 1.5 * Math.sin(i / 140); xs.push(x); ys.push(8.8 + 0.6 * x + 0.03 * Math.sin(i * 1.3) - (i >= 300 && i < 525 ? 1 : 0)); }
    out.robust = D.fitOilLine(xs, ys);
    out.mostlyOut = D.fitOilLine(xs, ys.map((y, i) => i < 600 ? 22.2 : y));
    return out;
  }, setup);
  t.check('N five minutes of readings with the sensor out of the oil do not bend the oil-to-block line: the next aim is where the block was holding (within 0.06 °C), not 0.2 above', Math.abs(b.aim - b.held.sp) < 0.06
    && b.lineAfter && Math.abs(b.lineAfter.c - 0.6) < 0.03 && Math.abs(b.gainAfter - 0.6) < 0.03, [b.held, b.lineAfter, b.gainAfter, b.aim]);
  t.check('N so the oil comes back to 23.20 °C without overshooting', b.end.mode === 'pi' && Math.abs(b.end.oil - 23.2) < 0.06 && b.end.peak < 23.27, b.end);
  t.check('N the fit drops a quarter of its readings lying a degree low (0.6 recovered to 0.01), and gives no line at all when most of them are out', b.robust && Math.abs(b.robust.c - 0.6) < 0.01 && Math.abs(b.robust.a - 8.8) < 0.3
    && b.mostlyOut === null, [b.robust, b.mostlyOut]);
});

test('kept readings: a recording left for days, a second window, a demo window', async t => {
  const rowsStored = `new Promise(done => { const r = indexedDB.open('autooptics.readings'); r.onsuccess = () => { const g = r.result.transaction('chunks').objectStore('chunks').getAll();
    g.onsuccess = () => { r.result.close(); done(g.result.reduce((a, c) => a + c.rows.length, 0)); }; }; })`;
  const p = await t.open({ viaServer: true, kit: { granted: true, journal: true } });
  const a = await p.fn(async () => {
    const D = AUTOOPTICS.dev;
    await __kit.go(15300);
    __kit.click('recBtn');
    await __kit.go(20000);
    await __kit.settle(250);
    const out = { n: D.samples.length, rec: __kit.text('recInfo'), recKey: localStorage.getItem('autooptics.rec.v1') };
    __kit.setDateOffset(49 * 3600e3);                     // the window stays closed for two days; readings are kept for 24 hours
    return out;
  });
  await p.load();
  const b = await p.fn(async rowsStored => {
    const D = AUTOOPTICS.dev;
    await __kit.settle(250);
    return { n0: D.samples.length, rec: [__kit.text('recBtn'), __kit.text('recInfo')], log: __kit.logText(), stored: await eval(rowsStored), recKey: localStorage.getItem('autooptics.rec.v1'), firstQ: D.samples.length ? D.samples[0].q : null };
  }, rowsStored);
  t.check('O a recording left running and reopened two days later still has its readings: only those from before it are aged out', a.n >= 34 && b.n0 >= 19 && b.n0 <= 21 && b.firstQ === +a.recKey
    && b.rec[0] === 'Stop and save' && new RegExp(`recording, ${b.n0} readings`).test(b.rec[1]) && b.stored >= b.n0 && b.stored <= b.n0 + 9 && b.recKey === a.recKey, [a, b]);
  t.check('O and the log says what was dropped: "N readings from last time are still here, and the recording is still running; 15 readings older than 24 hours were dropped"',
    b.log.some(l => new RegExp(`^${b.n0} readings from last time are still here, and the recording is still running; \\d+ readings older than 24 hours were dropped$`).test(l)), b.log);

  // A second window of the screen while the first is open.
  const p2 = await t.open({ site: p.site, viaServer: true, kit: { granted: false, journal: true }, clean: false });
  const c = await p2.fn(async rowsStored => {
    const D = AUTOOPTICS.dev, out = {};
    await __kit.go(500);
    out.start = { n: D.samples.length, kept: D.kept, log: __kit.logText(), rec: __kit.text('recBtn') };
    __kit.click('simBtn'); await __kit.go(300);            // the simulator in the second window: clears its own plot
    D.link.step(30);
    await __kit.settle(250);
    out.afterSim = { stored: await eval(rowsStored), recKey: localStorage.getItem('autooptics.rec.v1') };
    return out;
  }, rowsStored);
  t.check('O a second window does not take the kept readings: it works from memory and says so', c.start.n === 0 && c.start.kept.on === false && c.start.rec === 'Start recording'
    && c.start.log.some(l => l === 'Another window of this screen is open and is keeping the readings, so this one holds its own in memory only'), c.start);
  t.check('O and starting the simulator there neither empties the first window’s store nor cancels its recording', c.afterSim.stored === b.stored && c.afterSim.recKey === a.recKey, [c.afterSim, b.stored]);

  // A ?demo window in the same browser.
  const p3 = await t.open({ site: p.site, viaServer: true, query: '?demo', kit: { granted: false, journal: true }, clean: false });
  const d = await p3.fn(async rowsStored => { await __kit.go(500); await __kit.settle(200); return { recKey: localStorage.getItem('autooptics.rec.v1'), stored: await eval(rowsStored), status: __kit.text('statusText') }; }, rowsStored);
  t.check('O nor does opening index.html?demo', d.status === 'Simulation, no hardware' && d.recKey === a.recKey && d.stored === b.stored, d);
});

test('loading matches: rows that cannot be read, and numbers that are not numbers', async t => {
  const p = await t.open({ kit: { granted: false } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    const head = 'number,iso_time,grain,direction,light_nm,oil_C,oil_err_C,index,index_err,approach,rate_C_per_min,block_C,setpoint_C,oil_label_index,oil_label_temp_C,oil_dndt_per_C,note,source,index_noise,oil_label_tolerance,oil_correction_C,sensor_accuracy_C,match_judgement,oil_label_light_nm,firmware,screen';
    const row = (n, time, extra) => `${n},${time},1,ω,589,24.5000,0.0100,1.700340,0.000270,warming,0.150,25.0000,25.000,1.70000,25.00,-0.00068,${extra || ''},stage,0.000007,0.0002,0.0000,0.2600,0.00020,589.0,0.3.1,0.9.0`;
    D.loadMatchesText([head, row(1, '2026-01-02T03:04:05.000Z'), row(2, 'the day before yesterday'), row(3, '2026-01-02T03:04:07.000Z').replace('24.5000', '')].join('\n'), 'some-bad.csv');
    out.bad = { n: D.matches.length, hint: __kit.text('hint') };
    D.loadMatchesText([head, row('9007199254740992', '2026-01-02T03:05:00.000Z'), row('-4', '2026-01-02T03:05:01.000Z'), row('2.5', '2026-01-02T03:05:02.000Z')].join('\n'), 'odd-numbers.csv');
    out.ids = D.matches.map(m => m.id);
    D.loadMatchesText(head + '\n' + Array.from({ length: 20001 }, (x, i) => row(i + 1, new Date(Date.UTC(2026, 1, 1) + i * 1000).toISOString())).join('\n'), 'huge.csv');
    out.huge = { n: D.matches.length, hint: __kit.text('hint') };
    // Text typed with a leading apostrophe comes back as typed.
    D.matches.length = 0;
    D.loadMatchesText([head, row(1, '2026-01-03T03:04:05.000Z', `'=sum`), row(2, '2026-01-03T03:04:06.000Z', `=sum`), row(3, '2026-01-03T03:04:07.000Z', `it's`)].join('\n').replace(`,'=sum,`, `,''=sum,`).replace(`,=sum,`, `,'=sum,`), 'typed.csv');
    out.notes = D.matches.map(m => m.note);
    out.again = D.parseCsv(D.matchesCsv()).slice(1).map(r => r[16]);
    out.cell = [D.csvCell("'=x"), D.csvCell("'plain"), D.csvCell('=x')];
    out.dndt = D.matchesCsv().split('\n')[1].split(',')[15];
    return out;
  });
  t.check('P rows that cannot be read are counted: "Loaded 1 match from some-bad.csv. 2 rows couldn’t be read and were left out."', s.bad.n === 1 && s.bad.hint === 'Loaded 1 match from some-bad.csv. 2 rows couldn’t be read and were left out.', s.bad);
  t.check('P a number that is not a match number (2^53, −4, 2.5) is replaced by the next free one, and numbering carries on', JSON.stringify(s.ids) === '[1,2,3,4]', s.ids);
  t.check('P a file with more rows than any matches file is turned away whole', s.huge.n === 4 && s.huge.hint === 'That file has more rows than a matches file would, so nothing was loaded.', s.huge);
  t.check('P a note typed as \'=sum, =sum or it\'s comes back as typed after saving and loading', JSON.stringify(s.notes) === JSON.stringify(["'=sum", '=sum', "it's"]) && JSON.stringify(s.again) === JSON.stringify(["''=sum", "'=sum", "it's"])
    && JSON.stringify(s.cell) === JSON.stringify(["''=x", "'plain", "'=x"]), [s.notes, s.again, s.cell]);
});

test('measurement maths: what the audit found', async t => {
  const mk = (id, grain, dir, n, extra) => Object.assign({ id, time: `2026-01-02T03:04:${String(id).padStart(2, '0')}.000Z`, grain, dir, wave: '589', note: '',
    oil: 24.5, oilErr: 0.01, blk: 25, sp: 25, n, nErr: 0.00027, nRand: 0.0000068, nTol: null, nJudge: 0.0002, calC: 0.26, wRef: 589,
    approach: 'steady', rate: 0, nRef: 1.7, tRef: 25, dndt: -0.00068, x: 10, plot: 'old' }, extra || {});
  const seeded = [
    mk(1, 'A', 'α', 1.7000), mk(2, 'A', 'β', 1.7002), mk(3, 'A', 'γ', 1.7100),                 // β within one error of α
    mk(4, 'B', 'α', 1.6512), mk(5, 'B', 'β', 1.6555), mk(6, 'B', 'γ', 1.6601),                 // well separated
    mk(7, 'C', 'ω', 1.7000, { approach: 'warming', rate: 0.3 }), mk(8, 'C', 'ω', 1.7100, { approach: 'cooling', rate: -0.3 }), mk(9, 'C', 'ε', 1.7200),
    mk(10, 'D', 'ω', 1.7010, { wave: '589' }), mk(11, 'D', 'ω', 1.7012, { wave: '' }), mk(12, 'D', 'ε', 1.7100, { wave: '589.0' }),
    mk(13, 'E', 'n1', 1.7010, { wave: 'white' }), mk(14, 'E', 'n2', 1.7110, { wave: 'white' }),
    mk(15, 'F', 'ω', 1.7000, { approach: 'heating', rate: 0.3 }), mk(16, 'F', 'ω', 1.7000, { approach: 'heating', rate: 0.3 }), mk(17, 'F', 'ω', 1.7000, { approach: 'heating', rate: 0.3 }), mk(18, 'F', 'ω', 1.7010, { approach: 'cooling', rate: -0.3 }),
  ];
  const p = await t.open({ kit: { granted: false }, before: seedOil + `localStorage.setItem('autooptics.matches.v1', ${JSON.stringify(JSON.stringify(seeded))});` });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(1000);
    out.summary = Array.from(document.querySelectorAll('#matchSummary div')).map(d => d.textContent);
    const g = (dir, grain) => D.groupStats(dir, D.matches.filter(m => m.grain === grain && m.dir === dir));
    out.gap = g('ω', 'C'); out.old = g('ω', 'F');
    const a = D.groupStats('ω', [{ n: 1.70, nRand: 0, nJudge: 0, oil: 22, dndt: -0.00068, nRef: 1.7, tRef: 25 }]), b = D.groupStats('ε', [{ n: 1.71, nRand: 0, nJudge: 0, oil: 27, dndt: -0.00068, nRef: 1.7, tRef: 25 }]);
    out.apart = D.diffErr(a, b);
    const oil = dndt => D.oilProblem({ nRef: 1.7, tRef: 25, wRef: 589, dndt, nTol: null, nTarget: null });
    out.oil = { slip: oil(-0.000068), slipUp: oil(-0.0068), right: oil(-0.00068), low: oil(-0.00035), high: oil(-0.001), sign: oil(0.00068) };
    __kit.change('dndt', '0.00068');
    out.positive = { now: __kit.text('nNow'), warn: __kit.text('dndtWarn'), tile: __kit.shown('oilIdxRow') };
    return out;
  });
  const line = grain => s.summary.find(l => l.startsWith(`Grain ${grain},`)) || '';
  t.check('Q with β within one error of α, 2V is not quoted (it was "16.3(2)°"): "… · 2V not resolved"', / · 2V not resolved$/.test(line('A')), line('A'));
  t.check('Q with the three well apart it is quoted as before: "2V 88(4)°, sign not resolved"', / · 2V 88\(4\)°, sign not resolved$/.test(line('B')), line('B'));
  t.check('Q one warming and one cooling match 0.010 apart do not make a mean good to 0.0002: the gap goes into its uncertainty (about 0.005)', Math.abs(s.gap.mean - 1.705) < 1e-9 && s.gap.rand > 0.004 && s.gap.rand < 0.0051
    && /ω 1\.705\(5\), mean of 2/.test(line('C')), [s.gap.rand, line('C')]);
  t.check('Q 589, 589.0 and an empty wavelength are the same light: one line for the grain, with its birefringence', /^Grain D, 589 nm: ω 1\.7011\(3\), mean of 2 · ε 1\.7100\(3\) · birefringence ε − ω 0\.0089\(3\), positive$/.test(line('D')), s.summary);
  t.check('Q a wavelength that is not a number is shown as typed, without "nm"', /^Grain E, white: /.test(line('E')), line('E'));
  t.check('Q matches saved by 0.3.4 as "heating" count as warming: three of them and one cooling balance to 1.7005', Math.abs(s.old.mean - 1.7005) < 1e-9 && s.old.missing === '', s.old);
  t.check('Q two directions matched 5 °C apart carry the sensor’s 1 % slope error between them (0.01 × 5 × 0.00068)', Math.abs(s.apart - 0.01 * 5 * 0.00068) < 1e-9, s.apart);
  t.check('Q a change per °C a decimal place out either way is caught (−0.000068 and −0.0068), and real ones from −0.00035 to −0.001 are not', /^Check the change per °C/.test(s.oil.slip) && /^Check the change per °C/.test(s.oil.slipUp)
    && s.oil.right === '' && s.oil.low === '' && s.oil.high === '', s.oil);
  t.check('Q a positive change per °C gives no index, only the warning about its sign', /^Check the sign/.test(s.oil.sign) && s.positive.now === '–' && !s.positive.tile && /^Check the sign/.test(s.positive.warn), [s.oil.sign, s.positive]);
});

// The correction comes from the last minute's trend, read off at the moment of the click, and how far the
// readings scatter about that trend goes into how good the calibration is taken to be. (Before 0.9.3 it
// came from the one latest reading and was called good to 0.03 °C whatever the readings were doing.)
test('gallium: the reading is the last minute’s trend, and its scatter is counted', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, K = __kit.board.knobs;
    // A stage warming 0.2 °C a minute, its oil reading 0.06 °C either side of that from one second to the next.
    const truth = i => 29.40 + 0.2 / 60 * i, wobble = i => 0.06 * (i % 2 ? 1 : -1);
    let i = 0;
    for (; i < 90; i++) { K.fixOil = truth(i) + wobble(i); await __kit.go(1000); }
    K.fixOil = truth(i) + 0.15; await __kit.go(1000);        // and the reading at the moment of the click is a poor one
    out.latest = D.latest.oilRaw; out.truth = truth(i);
    __kit.$('calBox').open = true; await __kit.go(50);
    __kit.click('calGaBtn'); await __kit.go(100);
    out.cal = Object.assign({}, D.cal); out.stored = JSON.parse(localStorage.getItem('autooptics.cal.v1'));
    out.hint = __kit.text('hint'); out.log = __kit.logText().filter(l => /gallium/i.test(l));
    out.calErr = [D.calErrAt(29.7646), D.calErrAt(24.7646)];
    // Calibrating a second time works from the uncorrected readings, so it lands in the same place.
    for (let k = 0; k < 70; k++, i++) { K.fixOil = truth(90) + wobble(i); await __kit.go(1000); }
    __kit.click('calGaBtn'); await __kit.go(100);
    out.again = { cal: D.cal.oil, want: 29.7646 - truth(90) };
    return out;
  });
  const want = 29.7646 - s.truth;
  t.check('G the correction is 29.7646 minus where the trend puts the reading (within 0.03 °C), not minus the one reading at the click, which was 0.15 °C out',
    Math.abs(s.cal.oil - want) < 0.03 && Math.abs((29.7646 - s.latest) - want) > 0.12, [s.cal.oil, want, s.latest]);
  t.check('G how far the readings were scattering (0.06 °C here) is kept with the correction, combined with the 0.03 °C for judging the melt',
    s.cal.pt > 0.06 && s.cal.pt < 0.085 && s.stored.pt === s.cal.pt && s.cal.how === 'gallium', [s.cal, s.stored]);
  t.check('G and that is what the sensor is then taken as good to at the melt, with the 1 % slope on top further away',
    Math.abs(s.calErr[0] - s.cal.pt) < 1e-9 && Math.abs(s.calErr[1] - Math.hypot(s.cal.pt, 0.05)) < 1e-9, s.calErr);
  t.check('G the hint and the log both give the figure', new RegExp(`^Oil sensor correction set to [+−]0\\.\\d\\d °C, good to about ±${s.cal.pt.toFixed(2)} °C\\.$`).test(s.hint)
    && s.log.length === 1 && /good to about ±0\.0\d °C at the melt \(the readings were scattering 0\.0\d\d °C\)$/.test(s.log[0]), [s.hint, s.log]);
  t.check('G calibrating again a minute later gives the correction for the readings as they come off the sensor, not for the corrected ones',
    Math.abs(s.again.cal - s.again.want) < 0.03, s.again);

  // In the first seconds of a connection there is no minute of readings: the one reading is used, and marked as such.
  const q = await t.open({ kit: { granted: true } });
  const early = await q.fn(async () => {
    const D = AUTOOPTICS.dev;
    __kit.board.knobs.fixOil = 29.70;
    await __kit.go(6000);
    __kit.$('calBox').open = true; await __kit.go(50);
    __kit.click('calGaBtn'); await __kit.go(100);
    return { n: D.samples.length, cal: Object.assign({}, D.cal), log: __kit.logText().filter(l => /gallium/i.test(l)) };
  });
  t.check('G six seconds after connecting, the one reading is taken and marked as only that good (0.06 °C)',
    early.n < 20 && Math.abs(early.cal.oil - 0.0646) < 0.002 && Math.abs(early.cal.pt - Math.hypot(0.03, 0.054)) < 1e-3 && /from a single reading/.test(early.log[0]), early);

  // A gallium correction stored by an earlier version came from one reading and has no figure with it.
  const r = await t.open({ kit: { granted: true }, before: `try { localStorage.setItem('autooptics.cal.v1', '{"oil":0.5,"at":"2026-12-19T00:00:00.000Z","how":"gallium"}'); } catch (e) {}` });
  const old = await r.fn(async () => { await __kit.go(3000); const D = AUTOOPTICS.dev; return { oil: D.cal.oil, calErr: D.calErrAt(29.7646) }; });
  t.check('G a gallium correction from before 0.9.3 is kept, and taken as good to what one reading is (0.06 °C), not to 0.03 °C',
    old.oil === 0.5 && Math.abs(old.calErr - Math.hypot(0.03, 0.054)) < 1e-9, old);
});

// The link timeout is what turns the heater off if this screen goes away. The firmware on the first board
// (0.2.4) takes "link 0" to mean never, so the screen has to refuse it itself, and put a board right that
// it finds that way.
test('the link timeout cannot be switched off from the screen', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, B = __kit.board;
    await __kit.go(1500);
    // A board that takes anything, as 0.2.4 does: if the screen sent it, it would be accepted.
    const real = B.handle.bind(B);
    B.handle = line => { const m = /^link (\S+)$/.exec(line); if (m && isFinite(+m[1])) { B.s.link = +m[1]; B.s.lastCmd = B.s.t; return B.cfg(); } return real(line); };
    const tryIt = async (id, value) => { const at = __kit.now(); __kit.change(id, value); await __kit.go(300); return { hint: __kit.text('hint'), box: __kit.$(id).value, sent: __kit.sent(at).filter(l => l !== 'ping' && l !== 'get'), board: B.s.link }; };
    out.zero = await tryIt('link', '0');
    out.two = await tryIt('link', '2');
    out.big = await tryIt('link', '4000');
    out.ok = await tryIt('link', '30');
    out.kp = await tryIt('kp', '150');
    out.cutoff = await tryIt('tmax', '10');
    out.power = await tryIt('maxduty', '150');
    out.powerOk = await tryIt('maxduty', '80');
    // The two notices use the board's own figure.
    B.knobs.silent = true; await __kit.go(6000);
    out.stale = __kit.text('noticeText');
    B.knobs.silent = false; await __kit.go(2000);
    __kit.unplug(); await __kit.go(500);
    out.unplugged = __kit.text('noticeText');
    return out;
  });
  const refused = (r, say, box) => r.hint === say && r.sent.length === 0 && r.box === box;
  t.check('L a link timeout of 0 is refused here and never sent: "The link timeout must be between 3 and 3600 s.", and the box goes back to 10',
    refused(s.zero, 'The link timeout must be between 3 and 3600 s.', '10') && s.zero.board === 10, s.zero);
  t.check('L so are 2 and 4000', refused(s.two, 'The link timeout must be between 3 and 3600 s.', '10') && refused(s.big, 'The link timeout must be between 3 and 3600 s.', '10'), [s.two, s.big]);
  t.check('L 30 is sent and taken', s.ok.sent.join() === 'link 30' && s.ok.box === '30' && s.ok.board === 30, s.ok);
  t.check('L the other boxes are checked here in the same way: Kp 150, a cutoff of 10 °C and Max power 150 % are refused with their sentences and not sent',
    refused(s.kp, 'Kp must be between 0 and 100.', '4') && refused(s.cutoff, 'The cutoff must be between 20 and 60 °C.', '40') && refused(s.power, 'Max power must be between 0 and 100 %.', '100'), [s.kp, s.cutoff, s.power]);
  t.check('L Max power 80 goes out as a fraction', s.powerOk.sent.join() === 'maxduty 0.8' && s.powerOk.box === '80', s.powerOk);
  t.check('L with no readings the notice gives the board’s own figure: "After 30 s without contact the stage switches its heater off."', /After 30 s without contact the stage switches its heater off\.$/.test(s.stale), s.stale);
  t.check('L and so does the one for a board pulled out: "Its heater switches off within 30 seconds."', s.unplugged === 'The stage was unplugged. Its heater switches off within 30 seconds. Plug it back in to carry on.', s.unplugged);

  // A board found with its link timeout off (left that way by an older screen) is put back to 10 s.
  const q = await t.open({ kit: { granted: true } });
  const found = await q.fn(async () => {
    const out = {}, B = __kit.board;
    await __kit.go(1500);
    const real = B.handle.bind(B);
    let takes = true;
    B.handle = line => { const m = /^link (\S+)$/.exec(line); if (m) { if (takes) B.s.link = +m[1]; B.s.lastCmd = B.s.t; return B.cfg(); } return real(line); };
    __kit.unplug(); await __kit.go(300);
    B.s.link = 0;
    let at = __kit.now();
    __kit.replug(); await __kit.go(2500);
    out.mended = { sent: __kit.sentOf('^link ', at).map(r => r.line), board: B.s.link, box: __kit.$('link').value, log: __kit.logText().filter(l => /link timeout/.test(l)) };
    // One that will not take it: said once, plainly.
    __kit.unplug(); await __kit.go(300);
    B.s.link = 0; takes = false; at = __kit.now();
    __kit.replug(); await __kit.go(2500);
    B.knobs.silent = true; await __kit.go(8000);
    out.stuck = { sent: __kit.sentOf('^link ', at).map(r => r.line), log: __kit.logText().filter(l => /didn’t take a new one/.test(l)), stale: __kit.text('noticeText') };
    return out;
  });
  t.check('L a board found with its link timeout switched off is sent "link 10" on connecting, and the log says so',
    found.mended.sent.join() === 'link 10' && found.mended.board === 10 && found.mended.box === '10' && found.mended.log.some(l => l === 'The board’s link timeout was switched off. It has been set back to 10 s.'), found.mended);
  t.check('L one that will not take it is asked once and complained about once, and the no-readings notice no longer promises the heater turns off',
    found.stuck.sent.join() === 'link 10' && found.stuck.log.length === 1 && /link timeout was switched off, so nothing turns its heater off for you\. Check it yourself\.$/.test(found.stuck.stale), found.stuck);
});

// "Hold the oil there" with an index the oil only has below 0 °C. (Before 0.9.3 the screen refused the
// temperature but had already switched from holding the block to holding the oil, at whatever oil setpoint was
// left from the last time, and the heater went after that.)
test('“Hold the oil there” changes nothing when the temperature is out of range', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev;
    await __kit.go(60000);
    // An oil hold at 30 °C from some earlier day is still remembered.
    document.querySelector('#holdSeg [data-hold=oil]').click();
    __kit.change('spInput', '30'); await __kit.go(100);
    document.querySelector('#holdSeg [data-hold=blk]').click(); await __kit.go(100);
    out.kept = JSON.parse(localStorage.getItem('autooptics.oilhold.v1')).target;
    // Today the block is held at 23.5.
    __kit.change('spInput', '23.5'); await __kit.go(1200);
    __kit.click('powerBtn'); await __kit.go(5 * 60000);
    __kit.change('nRef', '1.700'); __kit.change('tRef', '25'); __kit.change('dndt', '-0.00068'); __kit.change('nTarget', '1.725');
    await __kit.go(1100);
    out.offer = { shown: __kit.shown('nTargetUse'), says: __kit.text('nTargetOut') };
    const at = __kit.now();
    __kit.$('nTargetUse').click();                           // even if it were still there to click
    await __kit.go(5000);
    out.after = { hold: D.holdWhat, sent: __kit.sent(at).filter(l => l !== 'ping' && l !== 'get'), sp: D.latest.sp, mode: D.latest.mode, box: __kit.$('spInput').value, tile: __kit.text('modeSub').trim() };
    // An index the oil does have, a little way up: that still works.
    __kit.change('nTarget', '1.6996'); await __kit.go(1100);
    out.offer2 = __kit.shown('nTargetUse');
    __kit.click('nTargetUse'); await __kit.go(3000);
    out.ok = { hold: D.holdWhat, box: __kit.$('spInput').value, target: D.oilHold.target };
    return out;
  });
  t.check('H an index that needs the oil at −11.76 °C: the screen says so and offers no button', s.kept === 30 && !s.offer.shown && /^The oil must be at -11\.76 °C/.test(s.offer.says), [s.kept, s.offer]);
  t.check('H and were it clicked all the same, the block hold carries on at 23.50 °C: still Block, nothing sent, the old 30 °C oil setpoint not gone after',
    s.after.hold === 'blk' && s.after.sent.length === 0 && s.after.sp === 23.5 && s.after.mode === 'pi' && s.after.box === '23.50' && /23\.50 °C/.test(s.after.tile), s.after);
  t.check('H an index within reach still switches to the oil and sets its setpoint (1.6996 is 25.59 °C)', s.offer2 && s.ok.hold === 'oil' && s.ok.box === '25.59' && s.ok.target === 25.59, s.ok);
});

// Boards that measure the heater's current (firmware 0.4.0): the carriers up to rev F, where the heater is
// switched and the monitor is read while it is on, and carrier rev G, which sets a steady current itself and
// has its own cutoff.
test('boards that measure the heater current, and carrier rev G', async t => {
  // A hand-wired stage first: nothing measured, so the estimate from Preferences, marked as one.
  const a = await t.open({ kit: { granted: true } });
  const plain = await a.fn(async () => {
    await __kit.go(2000);
    document.querySelector('#modeSeg [data-mode=man]').click(); await __kit.go(100);
    __kit.$('dutyRange').value = 50; __kit.$('dutyRange').dispatchEvent(new Event('input', { bubbles: true }));
    __kit.click('powerBtn'); await __kit.go(4000);
    const D = AUTOOPTICS.dev;
    return { sub: __kit.text('heatSub'), ha: D.latest.ha, csv: D.csvText(D.samples.slice(-1)).split('\n').map(l => l.split(',').slice(26, 28).join(',')) };
  });
  t.check('M with nothing measuring the current the Heater tile gives the estimate, and says it is one: "50 % power · ≈0.25 A, 0.16 W (estimated)"',
    plain.sub === '50 % power · ≈0.25 A, 0.16 W (estimated)' && plain.ha === null, plain);
  t.check('M the readings file has heater_A and heater_V columns, empty when nothing measures them', plain.csv[0] === 'heater_A,heater_V' && plain.csv[1] === ',', plain.csv);

  // A carrier with a monitor beside a switched heater: 0.48 A and 0.69 V while the heater is on.
  const b = await t.open({ kit: { granted: true } });
  const sw = await b.fn(async () => {
    const K = __kit.board.knobs, D = AUTOOPTICS.dev;
    K.monitor = { amps: 0.48, volts: 0.69 };
    await __kit.go(2000); __kit.board.cfg(); await __kit.go(100);
    document.querySelector('#modeSeg [data-mode=man]').click(); await __kit.go(100);
    __kit.$('dutyRange').value = 50; __kit.$('dutyRange').dispatchEvent(new Event('input', { bubbles: true }));
    __kit.click('powerBtn'); await __kit.go(4000);
    const out = { sub: __kit.text('heatSub'), ha: D.latest.ha, hv: D.latest.hv, csv: D.csvText(D.samples.slice(-1)).split('\n')[1].split(',').slice(26, 28).join(',') };
    __kit.$('dutyRange').value = 5; __kit.$('dutyRange').dispatchEvent(new Event('input', { bubbles: true })); __kit.$('dutyRange').dispatchEvent(new Event('change', { bubbles: true }));
    await __kit.go(3000);
    out.brief = __kit.text('heatSub');
    return out;
  });
  t.check('M with a monitor it gives what was measured, averaged over the second: "50 % power · 0.24 A, 0.17 W" (0.48 A and 0.69 V for half of it)',
    sw.sub === '50 % power · 0.24 A, 0.17 W' && sw.ha === 0.48 && sw.hv === 0.69, sw);
  t.check('M and writes it to the readings file as measured: 0.4800 A, 0.690 V', sw.csv === '0.4800,0.690', sw.csv);
  t.check('M when the heater is on too briefly for the board to measure, the tile goes back to the estimate', sw.brief === '5 % power · ≈0.03 A, 0.02 W (estimated)', sw.brief);

  // Carrier rev G: a steady current the board sets, a 37 °C ceiling on the cutoff, and its own cutoff as fault 64.
  const c = await t.open({ kit: { granted: true }, before: `try { localStorage.setItem('autooptics.tuning.v1', '{"kp":4,"ki":0.016,"maxduty":1,"tmax":45,"swap":0}'); } catch (e) {}` });
  const g = await c.fn(async () => {
    const B = __kit.board, K = B.knobs, D = AUTOOPTICS.dev, out = {};
    // The board as rev G starts: steady current, 0.78 A at full power, cutoff 37 and no higher.
    __kit.unplug(); await __kit.go(300);
    Object.assign(K, { drive: 'dc', ifull: 0.78, monitor: { ohms: 1.4 } }); Object.assign(B.s, { tmax: 37, hardmax: 37 });
    const at = __kit.now();
    __kit.replug(); await __kit.go(3000);
    out.sent = __kit.sent(at).filter(l => /^tmax/.test(l)); out.cutoffBox = __kit.$('tmax').value; out.max = __kit.$('tmax').max;
    document.querySelector('#modeSeg [data-mode=man]').click(); await __kit.go(100);
    __kit.$('dutyRange').value = 25; __kit.$('dutyRange').dispatchEvent(new Event('input', { bubbles: true }));
    __kit.click('powerBtn'); await __kit.go(4000);
    out.sub = __kit.text('heatSub'); out.ha = D.latest.ha;
    __kit.change('tmax', '40'); await __kit.go(300);
    out.refused = { hint: __kit.text('hint'), box: __kit.$('tmax').value };
    __kit.change('spInput', '36.5'); await __kit.go(300);
    out.sp = __kit.text('hint');
    // The board's own cutoff trips.
    B.s.trip |= 64; B.off(); await __kit.go(2500);
    out.fault = { banner: __kit.text('bannerText'), shown: __kit.shown('banner'), btn: __kit.text('powerBtn') };
    B.s.trip = 128; await __kit.go(2500);
    out.heater = __kit.text('bannerText');
    // And will not reset: the firmware's refusal, in plain words.
    B.emit({ msg: "refused: the board's own cutoff will not reset" }); await __kit.go(100);
    out.wont = __kit.text('hint');
    return out;
  });
  t.check('G a cutoff of 45 °C remembered from another board is not sent to one that allows 37 at the most', g.sent.length === 0 && g.cutoffBox === '37' && g.max === '37', [g.sent, g.cutoffBox, g.max]);
  t.check('G at 25 % power a steady-current board is running half its full current: "25 % power · 0.39 A, 0.21 W"', g.sub === '25 % power · 0.39 A, 0.21 W' && Math.abs(g.ha - 0.39) < 1e-9, [g.sub, g.ha]);
  t.check('G a cutoff of 40 °C is refused here, with the board’s own ceiling in the sentence: "The cutoff must be between 20 and 37 °C."', g.refused.hint === 'The cutoff must be between 20 and 37 °C.' && g.refused.box === '37', g.refused);
  t.check('G and so is a setpoint of 36.5 °C: "Setpoint must be 36 °C or lower (1 °C under the cutoff)."', g.sp === 'Setpoint must be 36 °C or lower (1 °C under the cutoff).', g.sp);
  t.check('G fault 64 is said in words: the board’s own cutoff, and the four things it can mean',
    g.fault.shown && g.fault.banner === 'Heater turned off by the board’s own cutoff: the block got too hot, the block sensor’s lead is open, the heater current was too high, or the heater supply is faulty.', g.fault);
  t.check('G fault 128 too: "Heater turned off: the heater isn’t taking the current it was asked to. Check its two leads, and that the adapter is plugged in."',
    g.heater === 'Heater turned off: the heater isn’t taking the current it was asked to. Check its two leads, and that the adapter is plugged in.', g.heater);
  t.check('G "the board\'s own cutoff will not reset" becomes "The board’s own cutoff won’t reset. Let the block cool, check the block sensor’s wires and the heater supply, then try again."',
    g.wont === 'The board’s own cutoff won’t reset. Let the block cool, check the block sensor’s wires and the heater supply, then try again.', g.wont);
});

// The camera: its picture, a box round the grain, and a number for how strongly the grain's outline shows
// inside the box, saved with every reading. (The tests' camera is a drawing of a round grain; see page-kit.js.)
test('watching the grain with a camera', async t => {
  const p = await t.open({ kit: { granted: true } });
  const s = await p.fn(async () => {
    const out = {}, D = AUTOOPTICS.dev, C = __kit.camera, K = __kit.board.knobs;
    const frame = async () => { C.draw(); await __kit.settle(150); };                    // a new picture, and time for the video to show it
    const reading = async () => { await frame(); await __kit.go(2000); return D.latest.cam; };   // measured over two seconds of readings
    const drag = (x0, y0, x1, y1) => {
      const b = __kit.$('camStage').getBoundingClientRect(), ev = (type, x, y) => __kit.$('camStage').dispatchEvent(new PointerEvent(type, { bubbles: true, clientX: b.left + x * b.width, clientY: b.top + y * b.height, pointerId: 1 }));
      ev('pointerdown', x0, y0); ev('pointermove', (x0 + x1) / 2, (y0 + y1) / 2); ev('pointerup', x1, y1);
    };
    await __kit.go(3000);
    out.before = { open: __kit.$('camBox').open, cam: D.latest.cam, asked: C.asked.length, csvHead: D.csvText([]).trim().split(',').pop() };
    __kit.$('camBox').open = true; await __kit.go(50);
    out.shut = { btn: __kit.text('camBtn'), stage: __kit.shown('camStage') };
    __kit.click('camBtn'); await __kit.settle(300); await __kit.go(100);
    out.started = { btn: __kit.text('camBtn'), stage: __kit.shown('camStage'), asked: C.asked.slice(), note: __kit.text('camNote'), log: __kit.logText().filter(l => /camera/i.test(l)),
                    picks: Array.from(__kit.$('camPick').options).map(o => o.textContent), roi: Object.assign({}, D.cam.roi) };
    C.contrast = 0.4; out.mid = await reading();
    out.now = __kit.text('camNow'); out.csv = D.csvText(D.samples.slice(-1)).split('\n')[1].split(',').pop();
    C.contrast = 0.8; out.strong = await reading();
    C.contrast = 0.1; out.faint = await reading();
    C.contrast = 0; out.none = await reading();
    // The lamp turned down by half changes the picture, not the number.
    C.contrast = 0.4; C.lamp = 0.5; out.dim = await reading(); C.lamp = 1;
    // A box drawn over an empty corner of the picture: nothing to see there.
    drag(0.02, 0.02, 0.22, 0.22); await __kit.go(50);
    out.corner = { roi: Object.assign({}, D.cam.roi), kept: JSON.parse(localStorage.getItem('autooptics.cam.v1')).roi, value: await reading() };
    // A click, or a box too small to measure in, changes nothing.
    drag(0.5, 0.5, 0.51, 0.51); await __kit.go(50);
    out.click = Object.assign({}, D.cam.roi);
    // Back round the grain, and a sweep: the oil warms through the match at 25.00 °C, and the grain's outline fades and returns.
    drag(0.25, 0.2, 0.75, 0.8); await __kit.go(50);
    for (let i = 0; i <= 40; i++) { const oil = 24.0 + 0.05 * i; K.fixOil = oil; C.contrast = 0.6 * Math.abs(oil - 25.0); await frame(); await __kit.go(1000); }
    const rows = D.samples.slice(-38).filter(r => r.cam !== null);
    const low = rows.reduce((a, b) => b.cam < a.cam ? b : a);
    out.sweep = { n: rows.length, lowAt: low.oil, low: low.cam, first: rows[0].cam, plot: __kit.shown('camPlotWrap'), dots: __kit.$('camPlot').querySelectorAll('circle').length };
    const track = C.stream.getVideoTracks()[0];
    __kit.click('camBtn'); await __kit.go(2500);
    out.stopped = { btn: __kit.text('camBtn'), stage: __kit.shown('camStage'), cam: D.latest.cam, track: track.readyState, now: __kit.text('camNow') };
    // Not allowed, and no camera at all.
    C.deny = 'NotAllowedError'; __kit.click('camBtn'); await __kit.settle(50); await __kit.go(50);
    out.denied = { note: __kit.text('camNote'), btn: __kit.text('camBtn') };
    C.deny = 'NotFoundError'; __kit.click('camBtn'); await __kit.settle(50); await __kit.go(50);
    out.missing = __kit.text('camNote');
    return out;
  });
  t.check('V nothing asks for a camera until it is started, and readings then carry no outline figure (the file’s last column is camera_outline, empty)',
    !s.before.open && s.before.cam === null && s.before.asked === 0 && s.before.csvHead === 'camera_outline' && s.shut.btn === 'Start camera' && !s.shut.stage, [s.before, s.shut]);
  t.check('V Start camera asks the browser for video only, shows the picture and lists the cameras by name',
    s.started.btn === 'Stop camera' && s.started.stage && s.started.asked.length === 1 && s.started.asked[0].video === true && s.started.asked[0].audio === false
    && s.started.picks.join('|') === 'the default one|Microscope camera|Laptop camera' && s.started.log.includes('Camera started'), s.started);
  t.check('V it says what to do: "Drag a box round the grain on the picture. …"', /^Drag a box round the grain on the picture\./.test(s.started.note), s.started.note);
  t.check('V each reading then carries a number for the outline, shown as "Outline 0.0xx" and written to the file', typeof s.mid === 'number' && s.mid > 0.01 && /^Outline 0\.\d{3}$/.test(s.now) && Math.abs(+s.csv - s.mid) < 1e-9, [s.mid, s.now, s.csv]);
  t.check('V a stronger outline gives a larger number, a fainter one a smaller, and none at all gives zero', s.strong > 1.5 * s.mid && s.faint < 0.5 * s.mid && s.faint > 0 && s.none < 0.002, [s.none, s.faint, s.mid, s.strong]);
  t.check('V turning the lamp down by half leaves it where it was (within a tenth): it is a contrast, not a brightness', Math.abs(s.dim - s.mid) < 0.1 * s.mid, [s.mid, s.dim]);
  t.check('V a box dragged over an empty corner is taken up, remembered, and measures nothing there',
    Math.abs(s.corner.roi.x - 0.02) < 0.01 && Math.abs(s.corner.roi.w - 0.2) < 0.01 && Math.abs(s.corner.kept.x - s.corner.roi.x) < 1e-9 && s.corner.value < 0.002, s.corner);
  t.check('V a click on the picture, with no box to speak of, changes nothing', Math.abs(s.click.x - s.corner.roi.x) < 1e-9 && Math.abs(s.click.w - s.corner.roi.w) < 1e-9, s.click);
  t.check('V taken through the match, the outline bottoms out at the match: lowest at 25.00 °C to within 0.06 °C, a small fraction of where the sweep began',
    s.sweep.n >= 30 && Math.abs(s.sweep.lowAt - 25.0) <= 0.06 && s.sweep.low < 0.15 * s.sweep.first, s.sweep);
  t.check('V and the little plot of outline against oil temperature is drawn, a dot a reading', s.sweep.plot && s.sweep.dots >= 30, s.sweep);
  t.check('V Stop camera lets the camera go, and readings stop carrying a figure', s.stopped.btn === 'Start camera' && !s.stopped.stage && s.stopped.cam === null && s.stopped.track === 'ended' && s.stopped.now === '', s.stopped);
  t.check('V refused by the browser: "The browser wasn’t allowed to use the camera. Allow it for this page, then try again."',
    s.denied.note === 'The browser wasn’t allowed to use the camera. Allow it for this page, then try again.' && s.denied.btn === 'Start camera', s.denied);
  t.check('V no camera plugged in: "No camera was found. Check that the microscope’s camera is plugged in and shows up as a webcam."', s.missing === 'No camera was found. Check that the microscope’s camera is plugged in and shows up as a webcam.', s.missing);

  // The box and the camera chosen are remembered for next time.
  await p.load();
  const again = await p.fn(async () => { await __kit.go(1000); return { roi: AUTOOPTICS.dev.cam.roi, running: !!AUTOOPTICS.dev.cam.stream }; });
  t.check('V after a restart the box is where it was left, and the camera waits to be started', Math.abs(again.roi.x - 0.25) < 0.01 && Math.abs(again.roi.h - 0.6) < 0.01 && !again.running, again);
});
