// Injected into the page before any of its own scripts. It gives the tests:
//   - a clock they control (timers, performance.now and Date only move when
//     a test says so), so nothing depends on how fast the machine is;
//   - a pretend Web Serial port with a pretend board behind it that speaks the
//     firmware's line protocol and records every line the screen sends;
//   - a record of files the screen tried to save;
//   - no database for kept readings, unless the test asks for one.
// Options come from window.__kitOptions (set by the runner just before this).
(function () {
  'use strict';
  if (window.__kit) return;
  const opt = Object.assign({ granted: true, vid: 0x0483, pid: 0x5740 }, window.__kitOptions || {});
  // The screen keeps readings in the browser's database, which answers in real
  // time and not on the tests' clock. Unless a test asks for it (journal: true)
  // the database is taken away, and the screen works from memory alone.
  if (!opt.journal) { try { Object.defineProperty(window, 'indexedDB', { value: undefined, configurable: true }); } catch (e) { /* leave it */ } }

  // ---- clock ------------------------------------------------------------------
  const real = { setTimeout: window.setTimeout.bind(window), Date: window.Date };
  let now = 0, seq = 1;
  const timers = new Map();
  let dateOffset = 0;
  try { dateOffset = +localStorage.getItem('__kit.dateOffset') || 0; } catch (e) { /* storage may be blocked on purpose */ }
  const dateBase = real.Date.now();
  const timerErrors = [];
  window.setTimeout = (fn, ms, ...args) => { const id = seq++; timers.set(id, { at: now + Math.max(0, +ms || 0), fn, args, every: 0 }); return id; };
  window.setInterval = (fn, ms, ...args) => { const id = seq++; const every = Math.max(1, +ms || 0); timers.set(id, { at: now + every, fn, args, every }); return id; };
  window.clearTimeout = window.clearInterval = id => { timers.delete(id); };
  performance.now = () => now;
  class FakeDate extends real.Date {
    constructor(...a) { if (a.length) super(...a); else super(dateBase + dateOffset + now); }
    static now() { return dateBase + dateOffset + now; }
  }
  window.Date = FakeDate;
  // One trip round the browser's task queue, in real time: lets promises,
  // streams, fetch and crypto that are already under way get on with it.
  const hop = () => new Promise(resolve => { const c = new MessageChannel(); c.port1.onmessage = () => resolve(); c.port2.postMessage(0); });
  const settle = ms => new Promise(resolve => real.setTimeout(resolve, ms === undefined ? 20 : ms));
  async function go(ms) {
    const end = now + ms;
    await hop();                 // whatever the last click set going gets its turn before time moves
    for (;;) {
      let next = null, nextId = 0;
      for (const [id, tm] of timers) if (tm.at <= end && (!next || tm.at < next.at)) { next = tm; nextId = id; }
      if (!next) break;
      now = Math.max(now, next.at);
      if (next.every) next.at += next.every; else timers.delete(nextId);
      try { next.fn(...next.args); } catch (e) { timerErrors.push(String(e && e.stack || e)); }
      await hop();
    }
    now = end;
    await hop(); await hop();
  }

  // ---- pretend board ------------------------------------------------------------
  const enc = new TextEncoder(), dec = new TextDecoder();
  const board = {
    rx: [],                      // every line the screen sent: {at, line}
    port: null,
    knobs: { silent: false, ignoreGet: 0, deaf: false, holdSp: false, forceLive: 0 },
    s: null,
    reset() {
      this.s = { t: 100, mode: 'off', sp: 25, kp: 4, ki: 0.016, maxduty: 1, tmax: 40, hardmax: 60, link: 10, swap: 0, sense: 0,
                 integ: 0, duty: 0, man: 0, live: 0, trip: 0, tb: 23, to: 22.6, lastCmd: 100 };
    },
    emit(obj) {
      const p = this.port;
      if (!p || !p.opened || p.gone || !p.rc) return;
      try { p.rc.enqueue(enc.encode((typeof obj === 'string' ? obj : JSON.stringify(obj)) + '\r\n')); } catch (e) { /* stream closed */ }
    },
    cfg() {
      const s = this.s;
      this.emit({ cfg: 1, fw: '0.9.9-test', sp: s.sp, kp: s.kp, ki: s.ki, maxduty: s.maxduty, tmax: s.tmax, hardmax: s.hardmax,
                  link: s.link, swap: s.swap, ...(this.knobs.oldFirmware ? {} : { sense: s.sense }), wdt: this.knobs.wdt ? 1 : 0,
                  // How the heater is driven and measured. A test can make this a carrier with a current monitor
                  // (knobs.monitor = { amps, volts }) or carrier rev G (knobs.drive = 'dc', knobs.ifull).
                  ...(this.knobs.oldFirmware ? {} : { drive: this.knobs.drive || 'sw', ifull: this.knobs.ifull || 0, mon: this.knobs.monitor ? 1 : 0 }) });
    },
    off() { const s = this.s; s.mode = 'off'; s.duty = 0; s.man = 0; s.integ = 0; },
    receive(text) {
      for (const raw of text.split('\n')) {
        const line = raw.trim();
        if (!line) continue;
        this.rx.push({ at: now, line });
        if (!this.knobs.deaf) this.handle(line);
      }
    },
    handle(line) {
      const s = this.s, say = msg => this.emit({ msg });
      const [cmd, arg] = line.split(/\s+/);
      const v = Number(arg);
      const known = ['ping', 'off', 'get', 'clear', 'diag', 'mode', 'swap', 'sense', 'sp', 'duty', 'kp', 'ki', 'maxduty', 'tmax', 'link'];
      if (known.includes(cmd)) s.lastCmd = s.t;              // only real commands feed the link watchdog
      if (cmd === 'ping') return;
      if (cmd === 'off') { this.off(); return say('heater off'); }
      if (cmd === 'get') { if (this.knobs.ignoreGet > 0) { this.knobs.ignoreGet--; return; } return this.cfg(); }
      if (cmd === 'clear') { s.trip = 0; this.knobs.wdt = 0; return say(s.live ? 'trip cleared; a fault is still present' : 'fault cleared'); }
      if (cmd === 'diag') {
        if (s.mode !== 'off') return say('refused: turn the heater off first');
        return this.emit(this.knobs.diag || { diag: 1, ok: 1, a0_v: 0.331, a1_v: 0.336, a2_v: 0.004, a3_v: 0.003, vref_v: 3.297, vref_push_v: 3.297, avdd_v: 3.301, c0: 1, c1: 1 });
      }
      if (cmd === 'mode') {
        if (arg === 'off') return this.off();
        if (arg !== 'pi' && arg !== 'man') return say('mode needs off, pi or man');
        if (s.live || s.trip) return say('refused: fault active, clear it first');
        if (arg === 'pi') { if (s.mode !== 'pi') s.integ = s.duty; s.mode = 'pi'; }
        else { if (s.mode !== 'man') s.man = s.duty; s.mode = 'man'; }
        return;
      }
      if (cmd === 'swap') {
        if (s.mode !== 'off') return say('refused: turn the heater off before swapping channels');
        if (arg !== '0' && arg !== '1') return say('swap needs 0 or 1');
        s.swap = +arg; return this.cfg();
      }
      if (cmd === 'sense') {
        if (this.knobs.oldFirmware) return say('refused: unknown command');
        if (s.mode !== 'off') return say('refused: turn the heater off before changing the sense wire setting');
        if (arg !== '0' && arg !== '1') return say('sense needs 0 or 1');
        if (arg === '1' && this.knobs.noSenseWire) return say('refused: A3 is not tied to the sensor ground, so the sense wire cannot be used');
        s.sense = +arg; return this.cfg();
      }
      if (!['sp', 'duty', 'kp', 'ki', 'maxduty', 'tmax', 'link'].includes(cmd)) return say('refused: unknown command');
      if (arg === undefined || !isFinite(v)) return say('refused: that command needs a number');
      if (cmd === 'sp') {
        if (this.knobs.holdSp) return;                       // as if the answer were slow in coming
        if (v < 0 || v > s.tmax - 1) return say('refused: setpoint must be 0 .. cutoff - 1 C');
        s.sp = v;
      } else if (cmd === 'duty') {
        if (v < 0 || v > 1) return say('refused: duty must be 0 .. 1');
        if (s.mode !== 'man') return say('duty ignored: not in manual mode');
        s.man = v;
      } else if (cmd === 'kp') { if (v < 0 || v > 100) return say('refused: kp must be 0 .. 100'); s.kp = v; }
      else if (cmd === 'ki') { if (v < 0 || v > 10) return say('refused: ki must be 0 .. 10'); s.ki = v; }
      else if (cmd === 'maxduty') { if (v < 0 || v > 1) return say('refused: maxduty must be 0 .. 1'); s.maxduty = v; }
      else if (cmd === 'tmax') { if (v < 20 || v > s.hardmax) return say('refused: cutoff outside the allowed range'); s.tmax = v; s.sp = Math.min(s.sp, v - 1); }
      else { if (v < 3 || v > 3600) return say('refused: link timeout must be 3 .. 3600 s'); s.link = v; }
      this.cfg();
    },
    tick() {
      const s = this.s;
      s.t += 1;
      // Like the real block (and the screen's own simulator), it answers a change in power ten seconds late.
      if (!s.late) s.late = new Array(10).fill(s.duty);
      s.late.push(s.duty);
      const room = typeof this.knobs.room === 'number' ? this.knobs.room : 22;      // a test can let the room drift
      s.tb += (0.317 * s.late.shift() - 0.0893 * (s.tb - room)) / 34;
      s.to += ((room + 0.6 * (s.tb - room)) - s.to) / 20;
      const wob = 0.0004 * Math.sin(s.t * 1.7);
      let blk = +(s.tb + wob).toFixed(4), oil = +(s.to - wob).toFixed(4);
      if (typeof this.knobs.fixOil === 'number') oil = +(this.knobs.fixOil - wob).toFixed(4);   // hold the oil sensor's reading where a test wants it
      if (this.knobs.nullOil) oil = null;
      if (this.knobs.nullBlk) blk = null;
      s.live = this.knobs.forceLive | (oil === null ? 1 : 0) | (blk === null ? 2 : 0)
        | ((blk !== null && blk > s.tmax) || (oil !== null && oil > s.tmax) ? 4 : 0);
      if (s.mode !== 'off' && s.t - s.lastCmd > s.link) s.trip |= 16;        // the screen stopped talking
      if ((s.live || (s.trip & 16)) && s.mode !== 'off') { s.trip |= s.live; this.off(); }
      if (s.mode === 'pi') {
        const err = s.sp - blk, step = s.ki * err, u = s.kp * err + s.integ + step;
        if (!((u > s.maxduty && err > 0) || (u < 0 && err < 0))) s.integ += step;
        s.integ = Math.min(s.maxduty, Math.max(0, s.integ));
        s.duty = Math.min(s.maxduty, Math.max(0, s.kp * err + s.integ));
      } else if (s.mode === 'man') s.duty = Math.min(s.maxduty, s.man);
      else s.duty = 0;
      if (this.knobs.silent) return;
      const ohm = T => T === null ? null : +(10000 * Math.exp(3435 * (1 / (T + 273.15) - 1 / 298.15))).toFixed(1);
      this.emit({ t: s.t, oil, blk, ro: ohm(oil), rb: ohm(blk), sp: s.sp, duty: +s.duty.toFixed(4), mode: s.mode,
                  fault: s.live | s.trip, live: s.live, trip: s.trip,
                  ...(this.knobs.oldFirmware ? {} : this.heaterReading()) });
    },
    // What a current monitor would report: nothing without one; on a switched board the supply's current
    // and voltage while the heater is on (if it is on for long enough in the second to read); on a
    // steady-current board the current that power asks for and the voltage it puts across the heater.
    heaterReading() {
      const m = this.knobs.monitor, s = this.s;
      if (!m || s.mode === 'off') return { i: null, v: null };
      if (this.knobs.drive === 'dc') { const i = (this.knobs.ifull || 0.78) * Math.sqrt(s.duty); return { i: +i.toFixed(4), v: +(i * (m.ohms || 1.4)).toFixed(3) }; }
      return s.duty >= 0.09 ? { i: m.amps, v: m.volts } : { i: null, v: null };
    },
    restart() { const keep = this.s; this.reset(); this.s.t = 0; this.s.lastCmd = 0; this.s.tb = keep.tb; this.s.to = keep.to; },
  };
  board.reset();
  board.knobs.ignoreGet = +opt.ignoreGet || 0;
  board.knobs.wdt = opt.wdt ? 1 : 0;
  board.knobs.oldFirmware = !!opt.oldFirmware;      // firmware from before the sense wire: no "sense" in its settings
  board.knobs.noSenseWire = !!opt.noSenseWire;      // a board without the carrier's sense wire
  window.setInterval(() => board.tick(), 1000);

  // ---- pretend Web Serial ---------------------------------------------------------
  function makePort(info, theBoard) {
    const port = {
      info, opened: false, gone: false, busy: false, failSignals: false, signals: null, rc: null, opens: 0, closes: 0,
      _readable: null, _writable: null,
      getInfo() { return this.info; },
      async open(o) {
        if (this.gone) throw new DOMException('The device has been lost.', 'NetworkError');
        if (this.busy) throw new DOMException('Failed to open serial port.', 'NetworkError');
        if (this.opened) throw new DOMException('The port is already open.', 'InvalidStateError');
        this.opened = true; this.opens++; this.baud = o && o.baudRate;
        this._readable = new ReadableStream({ start: c => { this.rc = c; } });
        this._writable = new WritableStream({ write: chunk => { if (theBoard) theBoard.receive(dec.decode(chunk)); } });
        if (theBoard) theBoard.port = this;
      },
      async setSignals(sig) {
        if (this.failSignals) throw new DOMException('Failed to set control signals.', 'NetworkError');
        this.signals = sig;
      },
      get readable() { return this.opened && !this.gone ? this._readable : null; },
      get writable() { return this.opened && !this.gone ? this._writable : null; },
      async close() {
        if (!this.opened) throw new DOMException('The port is already closed.', 'InvalidStateError');
        // Like the real thing: it cannot close while something still holds a stream.
        if ((this._readable && this._readable.locked) || (this._writable && this._writable.locked)) {
          throw new TypeError('Cannot close: a stream is still locked.');
        }
        this.opened = false; this.closes++;
      },
    };
    return port;
  }
  const port = makePort({ usbVendorId: opt.vid, usbProductId: opt.pid }, board);
  port.busy = !!opt.busy; port.failSignals = !!opt.failSignals;
  const otherPort = makePort({ usbVendorId: 0x2341, usbProductId: 0x0043 }, null);     // some other serial gadget
  const listeners = { connect: [], disconnect: [] };
  const serial = {
    granted: opt.granted ? [port] : [],
    requests: [], choose: port, gate: null,
    addEventListener(type, fn) { if (listeners[type]) listeners[type].push(fn); },
    removeEventListener(type, fn) { if (listeners[type]) listeners[type] = listeners[type].filter(f => f !== fn); },
    async getPorts() { return this.granted.slice(); },
    async requestPort(options) {
      this.requests.push(options || null);
      if (this.gate) await this.gate;                        // the chooser stays open until a test lets it go
      if (!this.choose) throw new DOMException('No port selected by the user.', 'NotFoundError');
      if (!this.granted.includes(this.choose)) this.granted.push(this.choose);
      return this.choose;
    },
  };
  if (opt.alsoOther) serial.granted.push(otherPort);
  if (!opt.noSerial) Object.defineProperty(navigator, 'serial', { value: serial, configurable: true });
  const fire = (type, p) => { for (const fn of listeners[type].slice()) fn({ type, target: p }); };

  // ---- a pretend camera -------------------------------------------------------------
  // What a microscope camera might show: a grey field with a round grain in the middle, whose
  // outline shows more or less strongly (camera.contrast, 0 = invisible) under a lamp that can be
  // turned up and down (camera.lamp). A test changes those and calls camera.draw().
  const camera = {
    contrast: 0.4, lamp: 1, deny: null, asked: [], stream: null,
    devices: [{ kind: 'videoinput', deviceId: 'scope', label: 'Microscope camera' }, { kind: 'videoinput', deviceId: 'lid', label: 'Laptop camera' }, { kind: 'audioinput', deviceId: 'mic', label: 'Microphone' }],
    canvas: document.createElement('canvas'),
    draw() {
      const c = this.canvas, g = c.getContext('2d'), shade = v => { const k = Math.round(Math.max(0, Math.min(255, v * this.lamp))); return `rgb(${k},${k},${k})`; };
      g.fillStyle = shade(120); g.fillRect(0, 0, c.width, c.height);
      g.fillStyle = shade(120 * (1 + this.contrast)); g.beginPath(); g.arc(c.width / 2, c.height / 2, 60, 0, 2 * Math.PI); g.fill();
    },
  };
  camera.canvas.width = 320; camera.canvas.height = 240;
  if (navigator.mediaDevices) {
    navigator.mediaDevices.getUserMedia = async constraints => {
      camera.asked.push(constraints);
      if (camera.deny) throw new DOMException('refused by the test', camera.deny);
      camera.draw();
      camera.stream = camera.canvas.captureStream();
      return camera.stream;
    };
    navigator.mediaDevices.enumerateDevices = async () => camera.devices.slice();
  }

  // ---- saving files ---------------------------------------------------------------
  const downloads = [];
  try { delete window.showSaveFilePicker; } catch (e) { /* not there */ }
  window.showSaveFilePicker = undefined;
  HTMLAnchorElement.prototype.click = function () {
    if (!this.download) return;
    const entry = { name: this.download, text: null };
    downloads.push(entry);
    fetch(this.href).then(r => r.text()).then(t => { entry.text = t; }).catch(() => {});
  };

  const $ = id => document.getElementById(id);
  window.__kit = {
    opt, board, port, otherPort, serial, downloads, timerErrors, go, settle, hop, real, $, camera,
    now: () => now,
    setDateOffset(ms) { dateOffset = ms; localStorage.setItem('__kit.dateOffset', String(ms)); },
    text: id => { const e = $(id); return e ? e.textContent : null; },
    shown: id => { const e = typeof id === 'string' ? $(id) : id; return !!e && !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length); },
    click: id => { $(id).click(); },
    // Type into a field and commit it the way Enter or clicking away would.
    change(id, value) { const e = $(id); e.focus(); e.value = value; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); e.blur(); },
    // Type into a field and stay in it.
    type(id, value) { const e = $(id); e.focus(); e.value = value; e.dispatchEvent(new Event('input', { bubbles: true })); },
    sent: (since) => board.rx.filter(r => since === undefined || r.at >= since).map(r => r.line),
    sentOf: (re, since) => board.rx.filter(r => (since === undefined || r.at >= since) && new RegExp(re).test(r.line)),
    unplug() {
      port.gone = true;
      try { port.rc.error(new DOMException('The device has been lost.', 'NetworkError')); } catch (e) { /* not open */ }
      fire('disconnect', port);
    },
    replug() { port.gone = false; port.opened = false; port._readable = null; port._writable = null; fire('connect', port); },
    fire,
    logText: () => Array.from($('log').children).map(d => d.textContent.replace(/^\S+(\s[AP]M)?\s+/, '')),
  };
})();
