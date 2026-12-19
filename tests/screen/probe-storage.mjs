#!/usr/bin/env node
// Diagnostic, not a test: does this browser keep what a page stores when the
// page reloads or is opened again straight afterwards? The update tests depend
// on it. Prints one line per case: how many of the rounds kept the data.
//   node tests/screen/probe-storage.mjs [rounds]
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { launch, scratchDir } from './cdp.mjs';

const ROUNDS = +process.argv[2] || 12;
const dir = scratchDir('autooptics-probe-');
const file = path.join(dir, 'probe.html');
fs.writeFileSync(file, `<!DOCTYPE html><title>probe</title><script>
var expected = sessionStorage.getItem('expect');
var big = localStorage.getItem('big');
window.result = { expected: expected, big: big !== null && expected !== null && big.indexOf(expected) === 0,
  small: localStorage.getItem('small') === expected, keys: localStorage.length };
window.write = function (tag, size) {
  sessionStorage.setItem('expect', tag); localStorage.setItem('small', tag);
  localStorage.setItem('big', tag + new Array(size + 1).join('x'));
};
</script>`);
const url = pathToFileURL(file).href;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const chrome = await launch();
console.log(await (async () => { const p = await chrome.newPage(); const v = await p.run('navigator.userAgent'); await p.close(); return v; })());
let n = 0;
for (const how of ['reload', 'navigate']) {
  for (const size of [100, 300000]) {
    for (const wait of [0, 300, 2000]) {
      let big = 0, small = 0, sessionKept = 0;
      for (let i = 0; i < ROUNDS; i++) {
        const p = await chrome.newPage();
        await p.open(url);
        const tag = `t${++n}-`;
        await p.run(`write(${JSON.stringify(tag)}, ${size})`);
        if (wait) await sleep(wait);
        if (how === 'reload') {
          await p.run('setTimeout(function () { location.reload(); }, 0)');
          for (let k = 0; k < 200; k++) { await sleep(25); try { if ((await p.run('window.result && result.expected')) === tag) break; } catch (e) { /* mid-reload */ } }
        } else {
          await p.open(url);
        }
        let r = {};
        try { r = await p.run('window.result'); } catch (e) { /* counts as lost */ }
        if (r.expected === tag) sessionKept++;
        if (r.big) big++;
        if (r.small) small++;
        await p.close();
      }
      console.log(`${how.padEnd(8)} value of ${String(size).padStart(6)} chars, ${String(wait).padStart(4)} ms after writing: ` +
        `large kept ${big}/${ROUNDS}, small kept ${small}/${ROUNDS}, tab's own storage kept ${sessionKept}/${ROUNDS}`);
    }
  }
}
await chrome.close();
fs.rmSync(dir, { recursive: true, force: true });
