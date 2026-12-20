// The serial protocol, case by case, against the two stand-ins for the board that
// live in JavaScript: the simulator inside the screen and the pretend board the
// other tests use. The cases come from docs/protocol.json by way of
// tools/protocol.mjs, which explains their columns; the firmware itself is run
// against the same file by firmware/test (group "protocol"). A stand-in that
// answers differently from the firmware fails here.
import fs from 'node:fs';
import path from 'node:path';
import { test, ROOT } from './harness.mjs';

const rows = fs.readFileSync(path.join(ROOT, 'tests', 'protocol-cases.tsv'), 'utf8').split('\n')
  .filter(l => l && l[0] !== '#').map(l => l.split('\t'))
  .map(([state, lines, expect, only]) => ({ state, lines: lines.split(' ; '), expect: expect.split(' && '), only: only || '' }))
  .filter(c => !c.only);                       // "firmware" cases are for the firmware alone

// Runs in the page. `board` is an adapter: reset(), state(name), send(line), tick(n) and
// heard (every line the board has put out since it was last emptied, parsed).
const runCases = `async (cases, board) => {
  const failures = {}, counts = {};
  for (const c of cases) {
    await board.reset();
    await board.state(c.state);
    board.heard.length = 0;
    for (const line of c.lines) await board.send(line);
    await board.tick(2);
    const msgs = board.heard.filter(m => typeof m.msg === 'string').map(m => m.msg);
    const cfgs = board.heard.filter(m => m.cfg), diags = board.heard.filter(m => m.diag);
    const tels = board.heard.filter(m => 'oil' in m);
    const cfg = cfgs[cfgs.length - 1], tel = tels[tels.length - 1];
    const names = o => o ? Object.keys(o).join(',') : '';
    const missed = c.expect.filter(want => {
      if (want.startsWith('msg:')) return !msgs.includes(want.slice(4));
      if (want === 'cfg') return !cfgs.length;
      if (want === 'nocfg') return cfgs.length > 0;
      if (want === 'diag') return !diags.some(d => d.ok === 1);
      if (want === 'none') return msgs.length || cfgs.length || diags.length;
      if (want.startsWith('cfgfields:')) return names(cfg) !== 'cfg,' + want.slice(10);
      if (want.startsWith('telfields:')) return names(tel) !== want.slice(10);
      const from = want.startsWith('cfg:') ? cfg : tel, [key, value] = want.slice(4).split('=');
      if (!from) return true;
      return key === 'mode' ? from[key] !== value : !(Math.abs(from[key] - Number(value)) < (want.startsWith('cfg:') ? 1e-6 : 1e-3));
    });
    const group = c.lines[0].split(' ')[0];
    counts[group] = (counts[group] || 0) + 1;
    if (missed.length) (failures[group] = failures[group] || []).push({ state: c.state, sent: c.lines.join(' ; '), notMet: missed, msgs, cfg, tel });
  }
  return { failures, counts };
}`;
const report = (t, who, out) => {
  for (const group of Object.keys(out.counts)) {
    t.check(`${who}: ${group} answers as docs/protocol.json says (${out.counts[group]} case${out.counts[group] === 1 ? '' : 's'})`, !out.failures[group], out.failures[group]);
  }
  t.check(`${who}: every case was run (${rows.length})`, Object.values(out.counts).reduce((a, b) => a + b, 0) === rows.length && rows.length >= 80, out.counts);
};

test('protocol: the simulator inside the screen', async t => {
  const p = await t.open({ kit: { granted: false } });
  const out = await p.fn(async (runCases, cases) => {
    // Everything the simulator says reaches the screen as a line of JSON; listen in where it is parsed.
    const heard = [], parse = JSON.parse;
    JSON.parse = function (text) {
      const v = parse.apply(this, arguments);
      if (typeof text === 'string' && text[0] === '{' && v && (v.cfg || v.diag || typeof v.msg === 'string' || 'oil' in v)) heard.push(v);
      return v;
    };
    __kit.click('simBtn'); await __kit.go(200);
    const L = AUTOOPTICS.dev.link;
    const say = async line => { L.send(line); await __kit.go(5); };
    const board = {
      heard,
      async reset() {
        L.setOpen(false); L.step(1);
        for (const line of ['off', 'clear', 'tmax 40', 'sp 25', 'kp 4', 'ki 0.016', 'maxduty 1', 'link 10', 'swap 0', 'sense 0']) L.send(line);
        await __kit.go(5);
      },
      async state(name) {
        if (name === 'pi' || name === 'man') { await say('mode ' + name); L.step(2); }
        else if (name === 'fault') { L.setOpen(true); L.step(2); }
        await __kit.go(5);
      },
      send: say,
      async tick(n) { L.step(n); await __kit.go(5); },
    };
    try { return await eval(`(${runCases})`)(cases, board); } finally { JSON.parse = parse; }
  }, runCases, rows);
  report(t, 'the simulator', out);
});

test('protocol: the pretend board the other tests use', async t => {
  const p = await t.open({ kit: { granted: false } });
  const out = await p.fn(async (runCases, cases) => {
    const B = __kit.board, heard = [];
    B.emit = obj => { heard.push(typeof obj === 'string' ? JSON.parse(obj) : JSON.parse(JSON.stringify(obj))); };
    const board = {
      heard,
      async reset() { B.reset(); B.knobs.forceLive = 0; B.tick(); },
      async state(name) {
        if (name === 'pi' || name === 'man') { B.handle('mode ' + name); B.tick(); B.tick(); }
        else if (name === 'fault') { B.knobs.forceLive = 2; B.tick(); B.tick(); }
      },
      async send(line) { B.handle(line); },
      async tick(n) { for (let i = 0; i < n; i++) B.tick(); },
    };
    return eval(`(${runCases})`)(cases, board);
  }, runCases, rows);
  report(t, 'the pretend board', out);
});
