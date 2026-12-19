#!/usr/bin/env node
// Diagnostic, not a test: does this browser keep what a page stores when the
// page reloads or is opened again straight afterwards? The update tests depend
// on it. Prints one line per case: how many of the rounds kept the data.
//   node tests/screen/probe-storage.mjs [rounds]
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import http from 'node:http';
import { launch, scratchDir } from './cdp.mjs';

const ROUNDS = +process.argv[2] || 12;
const dir = scratchDir('autooptics-probe-');
const file = path.join(dir, 'probe.html');
fs.writeFileSync(file, `<!DOCTYPE html><title>probe</title><script>
var tag = decodeURIComponent(location.hash.slice(1));
var big = localStorage.getItem('big');
window.result = { tag: tag, session: tag !== '' && sessionStorage.getItem('expect') === tag,
  big: tag !== '' && big !== null && big.indexOf(tag) === 0, small: tag !== '' && localStorage.getItem('small') === tag };
window.write = function (tag, size) {
  sessionStorage.setItem('expect', tag); localStorage.setItem('small', tag);
  localStorage.setItem('big', tag + new Array(size + 1).join('x'));
};
</script>`);
const server = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'text/html' }); res.end(fs.readFileSync(file)); });
await new Promise(r => server.listen(0, '127.0.0.1', r));
const ADDRESS = { 'file:': pathToFileURL(file).href, 'http:': `http://127.0.0.1:${server.address().port}/probe.html` };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const chrome = await launch();
console.log(await (async () => { const p = await chrome.newPage(); const v = await p.run('navigator.userAgent'); await p.close(); return v; })());
let n = 0;
for (const scheme of ['file:', 'http:']) {
  const url = ADDRESS[scheme];
  for (const how of ['reload', 'navigate']) {
    for (const wait of [0, 300, 2000]) {
      const size = 300000;
      let big = 0, small = 0, sessionKept = 0;
      for (let i = 0; i < ROUNDS; i++) {
        const p = await chrome.newPage({ clean: false });
        const tag = `t${++n}-`;
        await p.open(url);
        await p.run(`write(${JSON.stringify(tag)}, ${size})`);
        if (wait) await sleep(wait);
        if (how === 'reload') {
          await p.run(`location.hash = ${JSON.stringify(tag)}; setTimeout(function () { location.reload(); }, 0)`);
          for (let k = 0; k < 200; k++) { await sleep(25); try { if ((await p.run('window.result && result.tag')) === tag) break; } catch (e) { /* mid-reload */ } }
        } else {
          await p.open(url + '?' + n + '#' + tag);
        }
        let r = {};
        try { r = await p.run('window.result'); } catch (e) { /* counts as lost */ }
        if (r.session) sessionKept++;
        if (r.big) big++;
        if (r.small) small++;
        await p.close();
      }
      console.log(`${scheme.padEnd(6)}${how.padEnd(9)}${String(wait).padStart(4)} ms after writing: ` +
        `large kept ${big}/${ROUNDS}, small kept ${small}/${ROUNDS}, tab's own storage kept ${sessionKept}/${ROUNDS}`);
    }
  }
}
server.close();
await chrome.close();
fs.rmSync(dir, { recursive: true, force: true });
