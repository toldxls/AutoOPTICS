// What the screen tests share: test copies of app/index.html, a throw-away
// signing key, a tiny local server standing in for GitHub, and the check list.
//
// No test ever loads the real page as it is, because the real page asks
// GitHub for updates. Every test gets a copy in a scratch folder whose update
// addresses point at the local server and whose public key is a throw-away one.
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { launch, scratchDir } from './cdp.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const ROOT = path.resolve(HERE, '..', '..');
// AUTOOPTICS_SCREEN points the tests at another copy of the page (a built release, say).
export const SOURCE_HTML = fs.readFileSync(process.env.AUTOOPTICS_SCREEN || path.join(ROOT, 'app', 'index.html'), 'utf8');
const KIT = fs.readFileSync(path.join(HERE, 'page-kit.js'), 'utf8');
export const BUILT_IN = (SOURCE_HTML.match(/var BUILT_IN = '([0-9]+\.[0-9]+\.[0-9]+)'/) || [])[1];
if (!BUILT_IN) throw new Error("could not find var BUILT_IN = 'x.y.z' in app/index.html");

// ---- signing ------------------------------------------------------------------
export function newKey() {
  const pair = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' });
  return { pair, pub: pair.publicKey.export({ type: 'spki', format: 'der' }).toString('base64') };
}
export function sign(key, html) {
  return crypto.sign('sha256', Buffer.from(html, 'utf8'), { key: key.pair.privateKey, dsaEncoding: 'ieee-p1363' }).toString('base64');
}
export const KEY = newKey();          // the "release key" for this run
export const OTHER_KEY = newKey();    // somebody else's

// ---- stand-in for GitHub --------------------------------------------------------
const sites = new Map();
let server = null, base = '';
export async function startServer() {
  server = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://x');
    const m = url.pathname.match(/^\/s\/([^/]+)\/(.*)$/);
    const site = m && sites.get(m[1]);
    const send = (status, type, body) => {
      res.writeHead(status, { 'Content-Type': type, 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' });
      res.end(body);
    };
    if (!site) return send(404, 'text/plain', 'no such site');
    const what = m[2];
    if (!what.startsWith('page/')) site.hits.push(what);
    const answer = () => {
      if (site.down) return send(503, 'text/plain', 'down');
      if (what === 'api') return send(200, 'application/json', JSON.stringify({ tag_name: site.tag }));
      if (Object.prototype.hasOwnProperty.call(site.files, what)) {
        const body = site.files[what];
        return send(200, what.endsWith('.html') ? 'text/html; charset=utf-8' : 'text/plain; charset=utf-8', body);
      }
      send(404, 'text/plain', 'not found');
    };
    // A held or downed site stands for GitHub being slow or away; the page itself still loads.
    if (what.startsWith('page/')) {
      const body = site.files[what];
      if (body === undefined) return send(404, 'text/plain', 'not found');
      if (!site.slowTail) return send(200, 'text/html; charset=utf-8', body);
      // A page that is slow to finish arriving: everything up to the end of its
      // last script at once, the closing tags a while later. The browser is
      // then still reading the page when that script's work completes.
      const cut = body.lastIndexOf('</body>');
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
      res.write(body.slice(0, cut) + '<!-- ' + 'still arriving '.repeat(4000) + '-->');
      setTimeout(() => res.end(body.slice(cut)), site.slowTail);
      return;
    }
    if (site.hold) site.hold.then(answer); else answer();
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  if (port === 8765) throw new Error('refusing to use port 8765 (the launcher lives there)');
  base = `http://127.0.0.1:${port}`;
  return base;
}
export function stopServer() { return new Promise(resolve => server.close(resolve)); }

let siteSeq = 0;
// A site is one test's own "GitHub": what its latest release is, and the files of each release.
export function newSite() {
  const id = `t${++siteSeq}`;
  const site = { id, tag: `v${BUILT_IN}`, files: {}, hits: [], down: false, hold: null, url: `${base}/s/${id}` };
  // Publish a release: the page for that version, and its signature.
  site.release = (version, html, sig) => {
    site.tag = `v${version}`;
    site.files[`raw/v${version}/app/index.html`] = html;
    if (sig !== null) site.files[`raw/v${version}/app/index.html.sig`] = sig + '\n';
  };
  sites.set(id, site);
  return site;
}

// ---- test copies of the page ------------------------------------------------------
// o.version: what the copy says it is. o.pub: the public key built into it.
// o.hosted: make it believe it is served from a web address. o.allowed: its list of approved hosts.
// o.breakStart: make the app throw as it starts (a "broken build").
export function buildCopy(site, o = {}) {
  let html = SOURCE_HTML;
  const rep = (from, to) => {
    if (!html.includes(from)) throw new Error(`test copy: "${from}" was not found in app/index.html`);
    html = html.split(from).join(to);
  };
  rep(`var BUILT_IN = '${BUILT_IN}'`, `var BUILT_IN = '${o.version || BUILT_IN}'`);
  if (!/UPDATE_PUBLIC_KEY = '[A-Za-z0-9+/=]+'/.test(html)) throw new Error('test copy: UPDATE_PUBLIC_KEY was not found');
  html = html.replace(/UPDATE_PUBLIC_KEY = '[A-Za-z0-9+/=]+'/, `UPDATE_PUBLIC_KEY = '${o.pub || KEY.pub}'`);
  rep('https://api.github.com/repos/toldxls/AutoOPTICS/releases/latest', `${site.url}/api`);
  rep('https://raw.githubusercontent.com/toldxls/AutoOPTICS/', `${site.url}/raw/`);
  rep('https://github.com/toldxls/AutoOPTICS/releases', `${site.url}/notes`);
  if (o.hosted) rep("var hosted = location.protocol === 'https:';", 'var hosted = true;');
  if (o.senseWire) rep('const SENSE_WIRE = false;', 'const SENSE_WIRE = true;');
  if (o.allowed) rep('var ALLOWED_HOSTS = [];', `var ALLOWED_HOSTS = ${JSON.stringify(o.allowed)};`);
  if (o.breakStart) rep('APP.started = true;', "APP.started = true; throw new Error('this build is broken on purpose');");
  if (o.mark) rep('<title>', `<script>window.__ran = (window.__ran || []).concat(${JSON.stringify(o.mark)});</script><title>`);
  if (/github\.com|githubusercontent/i.test(html)) throw new Error('test copy still holds a GitHub address: it could reach the real site');
  return html;
}

let scratch = null, chrome = null;
export function scratchRoot() { if (!scratch) scratch = scratchDir('autooptics-screen-'); return scratch; }
// Write a copy where Chrome can open it; returns its file: address.
export function writeCopy(site, html) {
  const dir = path.join(scratchRoot(), site.id);
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, 'index.html');
  fs.writeFileSync(file, html);
  return pathToFileURL(file).href;
}

// ---- checks -------------------------------------------------------------------
export const results = [];
const only = process.argv.slice(2).filter(a => !a.startsWith('-'));
const tests = [];
export function test(name, fn, o = {}) { tests.push({ name, fn, o }); }

function wrapPage(page) {
  // Run a function inside the page: page.fn((a, b) => ..., 1, 2). It may be async.
  page.fn = (fn, ...args) => page.run(`(${fn.toString()})(${args.map(a => JSON.stringify(a)).join(',')})`);
  // Wait (in real time) for something to become true in the page, across reloads.
  page.until = async (expression, ms = 8000) => {
    const end = Date.now() + ms;
    let last = null;
    for (;;) {
      try { if (await page.run(expression)) return true; } catch (e) { last = e; }
      if (Date.now() > end) {
        // Say what the page was doing, so a failure on another machine can be read from its log.
        let seen = '';
        try {
          seen = await page.run(`JSON.stringify({ href: location.href, ready: document.readyState, clock: Math.round(performance.now()),
            version: window.AUTOOPTICS && AUTOOPTICS.version, started: window.AUTOOPTICS && AUTOOPTICS.started,
            update: (document.getElementById('updateStatus') || {}).textContent,
            stored: Object.keys(localStorage).filter(k => k.includes('update')).map(k => k + '=' + String(localStorage.getItem(k)).slice(0, 60)),
            session: Object.keys(sessionStorage).map(k => k + '=' + String(sessionStorage.getItem(k)).slice(0, 60)),
            log: [].concat(window.__kit && __kit.logText ? __kit.logText() : []).slice(-8) })`);
        } catch (e) { seen = 'the page did not answer: ' + e.message; }
        throw new Error(`timed out waiting for: ${expression}${last ? ' (' + last.message + ')' : ''}\n          page: ${seen}`);
      }
      await new Promise(r => setTimeout(r, 40));
    }
  };
  return page;
}

export async function runAll() {
  chrome = await launch();
  await startServer();
  let failed = 0, passed = 0;
  for (const t of tests) {
    if (only.length && !only.some(word => t.name.includes(word))) continue;
    console.log(`\n${t.name}`);
    const pages = [];
    const ctx = {
      check(label, ok, detail) {
        results.push({ test: t.name, label, ok: !!ok });
        if (ok) { passed++; console.log(`  ok    ${label}`); }
        else { failed++; console.log(`  FAIL  ${label}${detail !== undefined ? `\n          got: ${typeof detail === 'string' ? detail : JSON.stringify(detail)}` : ''}`); }
      },
      // Open a test copy. o.kit: options for the page kit. o.copy: options for buildCopy.
      // o.query: what follows index.html. o.site: reuse a site. o.html: use this page text as it is.
      async open(o = {}) {
        const site = o.site || newSite();
        const html = o.html || buildCopy(site, o.copy || {});
        const url = (o.viaServer ? (site.files['page/index.html'] = html, `${site.url}/page/index.html`) : writeCopy(site, html)) + (o.query || '');
        // o.noKit: the page as it really is, on the real clock, with no pretend board.
        const before = o.noKit ? (o.before || '') : `window.__kitOptions = ${JSON.stringify(o.kit || {})};\n${o.before || ''}\n${KIT}`;
        // o.clean === false: a further window in the same browser as an earlier one; storage is left as it is.
        const page = wrapPage(await chrome.newPage({ width: o.width || 1380, height: o.height || 900, dark: !!o.dark, before, clean: o.clean !== false }));
        page.site = site; page.url = url;
        pages.push(page);
        // Load (or load again) and, where the test uses the kept readings, wait
        // in real time until the screen has read them back.
        page.load = async () => {
          await page.open(url);
          if (o.kit && o.kit.journal) await page.until('window.AUTOOPTICS && AUTOOPTICS.dev && AUTOOPTICS.dev.kept.loaded');
        };
        await page.load();
        return page;
      },
    };
    try {
      await t.fn(ctx);
      if (!t.o.errorsExpected) {
        const errors = [];
        for (const p of pages) {
          errors.push(...p.errors);
          // A dialog the test did not expect ("Leave this page?") is a failure, not something to click through unnoticed.
          if (!t.o.dialogsExpected) errors.push(...p.dialogs.map(d => 'unexpected dialog: ' + d));
          try { errors.push(...(await p.run('window.__kit ? __kit.timerErrors : []'))); } catch (e) { /* page gone */ }
        }
        ctx.check(`${t.name}: no uncaught errors in the page`, errors.length === 0, errors.slice(0, 3));
      }
    } catch (e) {
      ctx.check(`${t.name}: ran to the end`, false, String(e && e.stack || e));
    }
    for (const p of pages) await p.close();
  }
  await chrome.close();
  await stopServer();
  if (scratch && !process.env.AUTOOPTICS_KEEP_TMP) { try { fs.rmSync(scratch, { recursive: true, force: true }); } catch (e) { /* leave it */ } }
  console.log(`\n${passed} passed, ${failed} failed`);
  return failed;
}
export async function withChrome(fn) {
  chrome = await launch();
  await startServer();
  try { await fn({ chrome, wrapPage, KIT }); } finally {
    await chrome.close(); await stopServer();
    if (scratch && !process.env.AUTOOPTICS_KEEP_TMP) { try { fs.rmSync(scratch, { recursive: true, force: true }); } catch (e) { /* leave it */ } }
  }
}
