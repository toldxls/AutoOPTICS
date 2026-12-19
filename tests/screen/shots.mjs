#!/usr/bin/env node
// Takes pictures of the screen for a person to look at: light and dark, wide
// and narrow, idle and holding with two matches. Not part of the pass/fail run.
//   node tests/screen/shots.mjs <folder>
import fs from 'node:fs';
import path from 'node:path';
import { withChrome, newSite, buildCopy, writeCopy } from './harness.mjs';

const out = path.resolve(process.argv[2] || 'screen-shots');
fs.mkdirSync(out, { recursive: true });
const OIL = JSON.stringify({ nRef: 1.7, tRef: 25, dndt: -0.00068 });

await withChrome(async ({ chrome, wrapPage, KIT }) => {
  for (const dark of [false, true]) {
    for (const [w, h] of [[1380, 900], [800, 1100]].concat(process.env.SHOTS_TALL ? [[1380, 1500]] : [])) {
      for (const state of ['idle', 'holding', 'fault', 'prefs', 'cal']) {
        const site = newSite();
        const url = writeCopy(site, buildCopy(site));
        const before = `window.__kitOptions = { granted: ${state === 'cal'} };\n` +
          (state === 'idle' ? '' : `try { localStorage.setItem('autooptics.oil.v1', ${JSON.stringify(OIL)}); } catch (e) {}\n`) + KIT;
        const page = wrapPage(await chrome.newPage({ width: w, height: h, dark, before }));
        await page.open(url);
        await page.fn(async state => {
          const D = AUTOOPTICS.dev;
          await __kit.go(300);
          if (state === 'prefs') { document.querySelector('#viewSeg [data-view=prefs]').click(); return; }
          if (state === 'idle') return;
          if (state === 'cal') {                              // a real (pretend) board, calibrated on gallium
            __kit.board.knobs.fixOil = 29.64;
            await __kit.go(70000);
            __kit.$('calBox').open = true;
            __kit.click('calGaBtn');
            await __kit.go(70000);
            scrollTo(0, 0);
            return;
          }
          __kit.click('simBtn');
          await __kit.go(200);
          __kit.change('spInput', '23.5');
          await __kit.go(50);
          __kit.click('powerBtn');
          await __kit.go(200);
          D.link.step(1500);
          __kit.type('mGrain', '1'); __kit.type('mDir', 'ω'); __kit.type('mNote', 'warming'); __kit.$('mNote').blur();
          __kit.click('matchBtn');
          D.link.step(90);
          __kit.type('mDir', 'ε'); __kit.$('mDir').blur();
          __kit.click('matchBtn');
          D.link.step(20);
          if (state === 'fault') { __kit.click('simBreak'); D.link.step(3); await __kit.go(3200); }
          await __kit.go(4000);
          document.activeElement && document.activeElement.blur();
          scrollTo(0, 0);
        }, state);
        await new Promise(r => setTimeout(r, 150));
        const file = path.join(out, `${state}-${dark ? 'dark' : 'light'}-${w}x${h}.png`);
        await page.screenshot(file);
        console.log(file);
        await page.close();
      }
    }
  }
});
