#!/usr/bin/env node
// Turns docs/protocol.json, the one description of the serial protocol, into
//   docs/protocol.md            the reference people read
//   tests/protocol-cases.tsv    commands and the answer each must get
//
//   node tools/protocol.mjs write   regenerate both
//   node tools/protocol.mjs check   fail if either is out of date (tests/checks.sh runs this)
//
// The cases file is what keeps the three implementations in step. The firmware
// (firmware/test, group "protocol"), the simulator inside the screen and the
// pretend board in the screen's tests (tests/screen/tests-protocol.mjs) are each
// run against every line of it.
//
// A case is four tab-separated columns:
//   state     off | pi | man | fault   what the board is doing beforehand
//             (fault: heater off with the block sensor open)
//   lines     the commands to send, " ; " between them
//   expect    what must come back, " && " between them:
//               msg:TEXT       a message with exactly this text
//               cfg            a configuration line
//               cfg:KEY=VALUE  ... in which KEY has this value
//               cfgfields:A,B  ... whose fields are exactly these, in this order
//               nocfg          no configuration line (nothing was changed)
//               diag           a diag line
//               none           no message, configuration or diag line at all
//               tel:KEY=VALUE  the next telemetry line has this value
//               telfields:A,B  the telemetry line's fields are exactly these, in order
//   only      empty, or "firmware" for what the stand-ins do not implement
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SPEC = path.join(ROOT, 'docs', 'protocol.json');
const DOC = path.join(ROOT, 'docs', 'protocol.md');
const CASES = path.join(ROOT, 'tests', 'protocol-cases.tsv');
const P = JSON.parse(fs.readFileSync(SPEC, 'utf8'));

// ---- the cases ----------------------------------------------------------------
function cases() {
  const out = [];
  const add = (state, lines, expect, only = '') => out.push([state, [].concat(lines).join(' ; '), [].concat(expect).join(' && '), only]);
  const d = P.defaults;
  const limit = v => typeof v === 'number' ? v : v === 'tmax-1' ? d.tmax - 1 : v === 'hardmax' ? d.hardmax : NaN;
  const num = v => String(+v.toFixed(6));
  const names = list => list.map(f => f.name).join(',');

  add('off', 'get', `cfgfields:${names(P.config.fields)}`);
  add('off', 'get', Object.keys(d).map(k => `cfg:${k}=${d[k]}`));
  add('off', 'ping', `telfields:${names(P.telemetry.fields)}`);
  add('off', 'frobnicate', [`msg:${P.messages.unknown}`, 'nocfg']);
  add('off', 'frobnicate 1', [`msg:${P.messages.unknown}`, 'nocfg']);
  add('off', '{"t":1}', 'none', 'firmware');

  for (const c of P.commands) {
    const only = c.only || '';
    if (c.kind === 'plain') {
      if (c.name === 'off') {
        add('pi', 'off', [`msg:${c.says}`, 'tel:mode=off', 'tel:duty=0']);
        add('man', 'off', [`msg:${c.says}`, 'tel:mode=off']);
        add('off', 'off', `msg:${c.says}`);
      } else if (c.answer === 'msg') {
        add('off', c.name, `msg:${c.says}`);
        if (c.saysInFault) add('fault', c.name, `msg:${c.saysInFault}`);
      } else if (c.answer === 'cfg') {
        add('off', c.name, 'cfg'); add('pi', c.name, 'cfg');
      } else if (c.answer === 'none') {
        add('off', c.name, 'none'); add('pi', c.name, 'none');
      } else if (c.answer === 'diag') {
        add('off', c.name, 'diag');
      }
      if (c.whileOff) for (const state of ['pi', 'man']) add(state, c.name, [`msg:${c.whileOff}`, `tel:mode=${state}`]);
    } else if (c.kind === 'choice') {
      add('off', `${c.name} pi`, ['none', 'tel:mode=pi']);
      add('off', `${c.name} man`, ['none', 'tel:mode=man']);
      add('pi', `${c.name} man`, ['none', 'tel:mode=man']);
      add('pi', `${c.name} off`, ['none', 'tel:mode=off']);
      add('off', c.name, `msg:${c.wrong}`);
      add('off', `${c.name} on`, [`msg:${c.wrong}`, 'tel:mode=off']);
      for (const r of c.refusals || []) for (const a of r.args) add(r.state, `${c.name} ${a}`, [`msg:${r.says}`, 'tel:mode=off']);
      add('fault', `${c.name} off`, 'none');
    } else if (c.kind === 'number') {
      const lo = limit(c.min), hi = limit(c.max);
      const state = c.onlyIn || 'off';
      const took = v => c.sets ? [`cfg:${c.sets}=${num(v)}`] : ['cfg'];
      add(state, `${c.name} ${num(lo)}`, took(lo));
      add(state, `${c.name} ${num(hi)}`, took(hi));
      add(state, `${c.name} ${num(lo - 0.001)}`, [`msg:${c.refused}`, 'nocfg']);
      add(state, `${c.name} ${num(hi + 0.001)}`, [`msg:${c.refused}`, 'nocfg']);
      add(state, c.name, [`msg:${P.messages.notANumber}`, 'nocfg']);
      add(state, `${c.name} abc`, [`msg:${P.messages.notANumber}`, 'nocfg']);
      add(state, `${c.name} 1x`, [`msg:${P.messages.notANumber}`, 'nocfg']);
      if (c.onlyIn) {
        add(c.onlyIn, `${c.name} 0.5`, ['cfg', `tel:${c.name}=0.5`]);
        for (const other of ['off', 'pi'].filter(s => s !== c.onlyIn)) add(other, `${c.name} 0.5`, [`msg:${c.otherwise}`, 'nocfg']);
      }
    } else if (c.kind === 'flag') {
      add('off', `${c.name} 1`, `cfg:${c.sets}=1`);
      add('off', [`${c.name} 1`, `${c.name} 0`], `cfg:${c.sets}=0`);
      add('off', c.name, [`msg:${c.wrong}`, 'nocfg']);
      add('off', `${c.name} 2`, [`msg:${c.wrong}`, 'nocfg']);
      for (const state of ['pi', 'man']) add(state, `${c.name} 1`, [`msg:${c.whileOff}`, 'nocfg']);
    } else if (c.kind === 'special') {
      for (const state of ['pi', 'man']) add(state, c.name === 'probe' ? 'probe 85 2 0 0' : c.name, [`msg:${c.whileOff}`, `tel:mode=${state}`], only);
      if (c.wrong) { add('off', `${c.name} zz`, `msg:${c.wrong}`, only); add('off', `${c.name} 1 2 3`, `msg:${c.wrong}`, only); }
    }
  }
  // What a setting does to another one.
  add('off', ['sp 35', 'tmax 30'], ['cfg:tmax=30', 'cfg:sp=29']);
  add('off', ['tmax 30', 'sp 29.001'], [`msg:${P.commands.find(c => c.name === 'sp').refused}`, 'cfg:sp=25']);
  add('man', ['maxduty 0.3', 'duty 1'], ['cfg:maxduty=0.3', 'tel:duty=0.3']);
  return out;
}
function casesText() {
  const head = [
    '# Generated by tools/protocol.mjs from docs/protocol.json. Do not edit: change the',
    '# description and run `node tools/protocol.mjs write`. The columns are explained',
    '# at the top of tools/protocol.mjs.',
    '# state\tlines\texpect\tonly',
  ];
  return head.concat(cases().map(c => c.join('\t'))).join('\n') + '\n';
}

// ---- the reference page -------------------------------------------------------
function docText() {
  const cell = s => String(s).replace(/\|/g, '\\|');
  const table = (head, rows) => [`| ${head.join(' | ')} |`, `|${head.map(() => '---').join('|')}|`, ...rows.map(r => `| ${r.map(cell).join(' | ')} |`)].join('\n');
  const d = P.defaults;
  const range = c => c.kind !== 'number' ? '' : `${c.min} to ${c.max === 'tmax-1' ? 'cutoff − 1' : c.max === 'hardmax' ? d.hardmax : c.max}`;
  const refusals = [];
  refusals.push([P.messages.unknown, 'a command the board does not know']);
  refusals.push([P.messages.notANumber, 'a setting that takes a number was given none, or something that is not one']);
  for (const c of P.commands) {
    if (c.refused) refusals.push([c.refused, `\`${c.name}\` outside ${range(c)}`]);
    if (c.wrong) refusals.push([c.wrong, `\`${c.name}\` with anything else`]);
    if (c.otherwise) refusals.push([c.otherwise, `\`${c.name}\` in any mode but \`${c.onlyIn}\``]);
    for (const r of c.refusals || []) refusals.push([r.says, `\`${c.name} ${r.args.join('`, `' + c.name + ' ')}\` while a fault is present or latched`]);
    if (c.whileOff) refusals.push([c.whileOff, `\`${c.name}\` while the heater is on`]);
  }
  for (const m of P.messages.others) refusals.push([m.says, m.when]);
  const seen = new Map();
  for (const [says, when] of refusals) seen.set(says, seen.has(says) ? `${seen.get(says)}; ${when}` : when);

  return `<!-- Generated by tools/protocol.mjs from docs/protocol.json. Do not edit this file:
     change the description and run \`node tools/protocol.mjs write\`. -->

# Serial protocol

${P.link.transport} ${P.link.framing}

${P.link.notes.map(n => `- ${n}`).join('\n')}

This page is generated from [\`protocol.json\`](protocol.json), and so are the
test cases that the firmware, the screen's simulator and the tests' pretend
board are all run against (\`tests/protocol-cases.tsv\`). To change the protocol,
change that file first.

## What the board sends

### Telemetry

${P.telemetry.about}

\`\`\`
${P.telemetry.example}
\`\`\`

${table(['Field', 'Meaning'], P.telemetry.fields.map(f => [`\`${f.name}\``, f.is]))}

### Fault bits

${table(['Bit', 'Meaning'], P.faults.map(f => [f.bit, f.is]))}

### Configuration

${P.config.about}

${table(['Field', 'Meaning', 'At power-up'], P.config.fields.map(f => [`\`${f.name}\``, f.is, f.name in d ? d[f.name] : '']))}

### Messages

${P.messages.about}

${table(['Message', 'Sent for'], [...seen].map(([says, when]) => [`\`${says}\``, when]))}

### The wiring check

${P.diag.about}

${table(['Field', 'Meaning'], P.diag.fields.map(f => [`\`${f.name}\``, f.is]))}

## What the host sends

One command per line.

${table(['Command', 'Meaning', 'Answer'], P.commands.map(c => [`\`${c.form}\``, c.does,
    c.answer === 'cfg' ? 'configuration' : c.answer === 'msg' ? `\`${c.says}\`` : c.answer === 'diag' ? 'a diag line' : c.kind === 'special' ? (c.name === 'dfu' ? '`entering bootloader`' : 'a probe line') : 'nothing']))}

\`probe\` and \`dfu\` are for bring-up and flashing. The simulator and the tests'
pretend board do not implement them.
`;
}

// ---- write or check -----------------------------------------------------------
const want = [[DOC, docText()], [CASES, casesText()]];
const mode = process.argv[2];
if (mode === 'write') {
  for (const [file, text] of want) { fs.writeFileSync(file, text); console.log(`wrote ${path.relative(ROOT, file)}`); }
} else if (mode === 'check') {
  const stale = want.filter(([file, text]) => !fs.existsSync(file) || fs.readFileSync(file, 'utf8') !== text).map(([file]) => path.relative(ROOT, file));
  if (stale.length) { console.error(`out of date: ${stale.join(', ')}. Run: node tools/protocol.mjs write`); process.exit(1); }
  console.log(`${cases().length} protocol cases; the reference page and the cases file are up to date`);
} else {
  console.error('usage: node tools/protocol.mjs write|check'); process.exit(2);
}
