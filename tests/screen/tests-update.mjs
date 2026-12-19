// Tests of the self-update: what gets installed, and above all what does not.
// Releases are signed here with a throw-away key (KEY); the copies under test
// carry its public half in place of the real one.
import fs from 'node:fs';
import { test, BUILT_IN, KEY, OTHER_KEY, sign, buildCopy, newSite } from './harness.mjs';

// These tests open the page from the pretend server (http://127.0.0.1), as the
// Mac launcher does, not from a file. They depend on the browser keeping what
// a page stored when it reloads, and headless Chrome on Linux sometimes loses
// that for pages opened from a file (see probe-storage.mjs, which measures it).
const NEW = '9.9.9';
const STATUS = `document.getElementById('updateStatus').textContent`;
// After a restart the screen pauses for a moment (on its own clock) before it
// reloads, so this wait moves that clock along while it watches.
const restarted = (p, v) => p.until(`(window.__kit && __kit.go(100), ${RUNNING(v)})`);
const RUNNING = v => `!!window.AUTOOPTICS && AUTOOPTICS.started === true && AUTOOPTICS.version === '${v}'`;
// Some build or other has started. Tests wait for this and then check which one,
// so that the wrong build running shows up as a named failure, not as a time-out.
const STARTED = `!!window.AUTOOPTICS && AUTOOPTICS.started === true && document.readyState === 'complete'`;
const NEWER_RUNS = `(!!window.AUTOOPTICS && AUTOOPTICS.started === true && AUTOOPTICS.version === '9.9.9')`;

// Publish version NEW on a site. o.key: who signs it. o.tamper: change the page after signing.
function release(site, o = {}) {
  const html = buildCopy(site, Object.assign({ version: NEW, mark: 'release' }, o.copy || {}));
  const sig = o.noSig ? null : sign(o.key || KEY, html);
  site.release(NEW, o.tamper ? html.replace('<h1>AutoOPTICS stage', '<h1>AutoOPTICS stage!') : html, sig);
  return { html, sig };
}
// A script that puts a build into browser storage before the page starts, once.
function plant(entry, extra = '') {
  return `try { if (!localStorage.getItem('__planted')) { localStorage.setItem('__planted', '1');
    localStorage.setItem('autooptics.update.v1', ${JSON.stringify(JSON.stringify(entry))}); ${extra} } } catch (e) {}`;
}
const state = p => p.fn(() => ({
  version: AUTOOPTICS.version, installed: AUTOOPTICS.installed, started: AUTOOPTICS.started, ran: window.__ran || [],
  stored: (() => { try { const u = JSON.parse(localStorage.getItem('autooptics.update.v1')); return u ? { version: u.version, sig: typeof u.sig, html: typeof u.html } : null; } catch (e) { return 'unreadable'; } })(),
  pending: localStorage.getItem('autooptics.update.pending'), bad: localStorage.getItem('autooptics.update.bad'),
  status: document.getElementById('updateStatus').textContent, tag: document.getElementById('verTag').textContent,
  bar: __kit.shown('updateBar') ? [__kit.text('updateTitle'), __kit.text('updateText'), __kit.text('updateBtn')] : null,
  hint: __kit.shown('hint') ? __kit.text('hint') : '', log: __kit.logText(),
}));

test('update: a signed release installs by itself', async t => {
  const site = newSite();
  release(site);
  const p = await t.open({ viaServer: true, site, kit: { granted: false } });
  const before = await state(p);
  await p.fn(async () => { await __kit.go(3100); });
  await restarted(p, NEW);
  const s = await state(p);
  const notes = await p.run(`document.getElementById('updateNotes').href`);
  t.check('A it starts on the built-in version', before.version === BUILT_IN && before.tag === `v${BUILT_IN}` && before.ran.length === 0, before);
  t.check('A the page and its signature are fetched from the release tag', ['api', `raw/v${NEW}/app/index.html`, `raw/v${NEW}/app/index.html.sig`].every(h => site.hits.includes(h)), site.hits);
  t.check('A a correctly signed newer release is installed and running after one restart', s.version === NEW && s.installed === BUILT_IN && s.ran.join() === 'release' && s.tag === `v${NEW}`, s);
  t.check('A what is stored is the page together with its signature', s.stored && s.stored.version === NEW && s.stored.sig === 'string' && s.stored.html === 'string' && s.pending === null, s);
  t.check('30 after updating, a bar reads "Updated to 9.9.9." with a "What changed" link', s.bar && s.bar[0] === `Updated to ${NEW}.` && s.bar[2] === 'OK' && notes === `${site.url}/notes`
    && s.log.includes(`Updated to version ${NEW}`), [s.bar, notes]);
  await p.fn(() => { __kit.click('updateBtn'); });
  const dismissed = await p.run(`__kit.shown('updateBar')`);
  await p.open(p.url);
  await p.until(RUNNING(NEW));
  const again = await state(p);
  t.check('30 the bar can be dismissed and does not come back on the next start', dismissed === false && again.version === NEW && again.bar === null, [dismissed, again.bar]);
  await p.open(p.url + '?builtin');
  await p.until(RUNNING(BUILT_IN));
  const builtin = await state(p);
  t.check('A ?builtin runs the copy in the file and leaves the stored one alone', builtin.version === BUILT_IN && builtin.ran.length === 0 && builtin.stored && builtin.stored.version === NEW, builtin);
});

for (const [name, how, wantStatus] of [
  ['a release changed after it was signed', { tamper: true }, `Version ${NEW} wasn’t installed because its signature didn’t check out.`],
  ['a release signed with a different key', { key: OTHER_KEY }, `Version ${NEW} wasn’t installed because its signature didn’t check out.`],
  ['a release with no signature file', { noSig: true }, `Couldn’t download version ${NEW}. It’ll try again later.`],
]) {
  test(`update: ${name} is refused`, async t => {
    const site = newSite();
    release(site, how);
    const p = await t.open({ viaServer: true, site, kit: { granted: false } });
    await p.fn(async () => { await __kit.go(3100); });
    await p.until(`${NEWER_RUNS} || (${STATUS}.includes('${NEW}') && !${STATUS}.includes('Checking') && !${STATUS}.includes('is available'))`);
    await p.fn(async () => { await __kit.settle(150); });
    const s = await state(p);
    t.check(`A ${name}: nothing is stored and nothing new runs`, s.version === BUILT_IN && s.stored === null && s.ran.length === 0 && s.pending === null, s);
    t.check(`30 it says: "${wantStatus}"`, s.status === wantStatus && s.hint === wantStatus && s.log.some(l => l.startsWith(wantStatus)), [s.status, s.hint]);
    t.check(`A the newer version is still offered, for a later try`, s.bar && s.bar[0] === `Version ${NEW} is available.`, s.bar);
  });
}

test('update: a build planted in browser storage is never run', async t => {
  const site = newSite();
  const evil = buildCopy(site, { version: NEW, mark: 'planted' });
  const good = buildCopy(site, { version: NEW, mark: 'release' });
  const cases = [
    ['with no signature (what 0.3 stored)', { version: NEW, html: evil, accepted: true }],
    ['with a made-up signature', { version: NEW, html: evil, sig: Buffer.alloc(64, 7).toString('base64'), accepted: true }],
    ['with a signature that is not even base64', { version: NEW, html: evil, sig: '***', accepted: true }],
    ['signed with someone else\'s key', { version: NEW, html: evil, sig: sign(OTHER_KEY, evil), accepted: true }],
    ['carrying a real signature of a different page', { version: NEW, html: evil, sig: sign(KEY, good), accepted: true }],
    ['properly signed but claiming another version number', { version: '9.9.8', html: good, sig: sign(KEY, good), accepted: true }],
  ];
  for (const [what, entry] of cases) {
    const p = await t.open({ viaServer: true, site, kit: { granted: false }, before: plant(entry) });
    await p.until(STARTED);
    const s = await state(p);
    const visible = await p.run(`getComputedStyle(document.documentElement).visibility`);
    t.check(`A a planted build ${what} is not run, and is deleted`, s.version === BUILT_IN && s.ran.length === 0 && s.stored === null && s.pending === null && visible === 'visible', s);
  }
  // The control: the very same route does run a build that is signed properly.
  const ok = await t.open({ viaServer: true, site, kit: { granted: false }, before: plant({ version: NEW, html: good, sig: sign(KEY, good), accepted: true }) });
  await ok.until(RUNNING(NEW));
  const s = await state(ok);
  t.check('A (control) a stored build with a good signature does run', s.version === NEW && s.ran.join() === 'release' && s.installed === BUILT_IN, s);
});

// The start of the page as 0.3.4 shipped it: no signatures, and whatever is in
// storage gets written into the page. People who never download a new copy
// keep opening this, so 0.4 has to live with being loaded by it.
const OLD_HOST = `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><script>
(function () {
  var BUILT_IN = '0.3.4';
  function read(key) { try { return JSON.parse(localStorage.getItem(key)); } catch (e) { return null; } }
  function newer(a, b) {
    a = String(a).replace(/^v/, '').split('.'); b = String(b).replace(/^v/, '').split('.');
    for (var i = 0; i < 3; i++) { var d = (parseInt(a[i], 10) || 0) - (parseInt(b[i], 10) || 0); if (d) return d > 0; }
    return false;
  }
  var prefs = read('autooptics.prefs.v1') || {};
  var before = window.AUTOOPTICS;
  var app = window.AUTOOPTICS = { version: BUILT_IN, installed: before ? before.installed : BUILT_IN, swapping: false, newer: newer };
  if (before) return;
  var update = read('autooptics.update.v1');
  if (!update || !update.html || !newer(update.version, BUILT_IN)) return;
  if ((prefs.update || 'auto') !== 'auto' && !update.accepted) return;
  if (localStorage.getItem('autooptics.update.pending') === update.version) {
    localStorage.removeItem('autooptics.update.v1');
    localStorage.removeItem('autooptics.update.pending');
    localStorage.setItem('autooptics.update.bad', update.version);
    return;
  }
  localStorage.setItem('autooptics.update.pending', update.version);
  app.swapping = true;
  document.documentElement.style.visibility = 'hidden';
  document.addEventListener('DOMContentLoaded', function () {
    document.open(); document.write(update.html); document.close();
  });
})();
</` + `script><title>AutoOPTICS stage</title></head><body><main>the 0.3.4 screen</main></body></html>`;

test('update: arriving from 0.3.4', async t => {
  const site = newSite();
  const current = buildCopy(site, { mark: 'current' });
  // What 0.3.4 stores after downloading this version: the page, no signature.
  const p = await t.open({ viaServer: true, site, html: OLD_HOST, kit: { granted: false }, before: plant({ version: BUILT_IN, html: current, accepted: true }) });
  await p.until(STARTED);
  await p.fn(async () => { await __kit.go(3100); });
  await p.until(`${STATUS}.startsWith('Up to date')`);
  const s = await state(p);
  t.check('A loaded by a 0.3.4 copy, this version starts and keeps its stored (unsigned) self', s.version === BUILT_IN && s.installed === '0.3.4' && s.ran.join() === 'current'
    && s.stored && s.stored.version === BUILT_IN && s.pending === null && s.bad === null, s);
  const hits = site.hits.length;
  await p.open(p.url);
  await p.until(STARTED);
  await p.fn(async () => { await __kit.go(3100); });
  await p.until(`${STATUS}.startsWith('Up to date')`);
  const again = await state(p);
  t.check('A the next start runs it again without downloading anything (no update loop)', again.version === BUILT_IN && again.ran.join() === 'current'
    && !site.hits.slice(hits).some(h => h.startsWith('raw/')), [again.version, site.hits.slice(hits)]);
  // From there, the next release is checked for its signature as usual, then installed.
  release(site);
  await p.open(p.url);
  await p.until(STARTED);
  await p.fn(async () => { await __kit.go(3100); });
  await restarted(p, NEW);
  const next = await state(p);
  t.check('A and a later signed release installs on top of it', next.version === NEW && next.installed === '0.3.4' && next.stored && next.stored.sig === 'string', next);
});

test('update: a restart that does not bring the new version in', async t => {
  // As if the screen had restarted for 9.9.9 and come back up on the old copy
  // (the stored download had not arrived in time): it must not restart again.
  const site = newSite();
  release(site);
  const p = await t.open({ viaServer: true, site, kit: { granted: false },
    before: `try { if (!sessionStorage.getItem('__once')) { sessionStorage.setItem('__once', '1'); sessionStorage.setItem('autooptics.update.applied', '${NEW}'); } } catch (e) {}` });
  await p.fn(async () => { await __kit.go(3100); });
  await p.until(`${STATUS}.startsWith('Version ${NEW} is downloaded')`);
  await p.fn(async () => { await __kit.go(2000); });
  const s = await state(p);
  t.check('A it does not restart a second time for the same version', s.version === BUILT_IN && s.ran.length === 0, s);
  t.check('A it downloads the version and says it will be used at the next start', s.stored && s.stored.version === NEW && s.stored.sig === 'string'
    && s.status.includes('will load the next time you open the screen') && s.bad === null, s);
  await p.open(p.url);
  await p.until(RUNNING(NEW));
  const next = await state(p);
  t.check('A the next start runs it', next.version === NEW && next.ran.join() === 'release', next);
});

// The swap must replace the page, not add to it. If the stored build is written
// while the browser is still reading the page from disk, the browser appends it
// to what is already there: two screens, one under the other, the new code
// driving the old layout. That happened on a Windows machine with 0.4.0 on disk.
const COPIES = `({ screens: document.querySelectorAll('#viewStage').length, headers: document.querySelectorAll('header').length,
  olds: document.querySelectorAll('#oldScreen').length, version: AUTOOPTICS.version, started: AUTOOPTICS.started, ran: (window.__ran || []).join(),
  works: !!document.getElementById('connectBtn') && document.getElementById('verTag').textContent })`;
test('update: swapping in while the page is still arriving', async t => {
  // 1. This build on disk, slow to arrive, with a signed newer build in storage.
  const site = newSite();
  site.slowTail = 700;
  const good = buildCopy(site, { version: NEW, mark: 'release' });
  const p = await t.open({ site, viaServer: true, kit: { granted: false }, before: plant({ version: NEW, html: good, sig: sign(KEY, good), accepted: true }) });
  await p.until(RUNNING(NEW));
  const a = await p.run(COPIES);
  t.check('A a page still arriving is replaced by the stored build, not added to: one screen, and it is the new one',
    a.screens === 1 && a.headers === 1 && a.version === NEW && a.ran === 'release' && a.works === `v${NEW}`, a);

  // 2. The released 0.4.0 start-up script on disk (it writes too early), loading this build from storage.
  const boot040 = fs.readFileSync(new URL('./fixtures/bootstrap-0.4.0.js', import.meta.url), 'utf8')
    .replace(/UPDATE_PUBLIC_KEY = '[A-Za-z0-9+/=]+'/, `UPDATE_PUBLIC_KEY = '${KEY.pub}'`);
  const host = `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><script>${boot040}</` + `script><title>AutoOPTICS stage</title></head>
<body><main id="oldScreen"><header>the 0.4.0 screen</header><div id="viewStage">old</div></main>
<script>AUTOOPTICS.start = function () { AUTOOPTICS.started = true; window.__ran = (window.__ran || []).concat('old'); };</` + `script>
<script>AUTOOPTICS.boot();</` + `script>
</body></html>`;
  const site2 = newSite();
  site2.slowTail = 700;
  const next = buildCopy(site2, { version: NEW, mark: 'release' });
  const q = await t.open({ site: site2, viaServer: true, html: host, kit: { granted: false }, before: plant({ version: NEW, html: next, sig: sign(KEY, next), accepted: true }) });
  await q.until(RUNNING(NEW));
  await q.until(`document.readyState === 'complete'`);
  const b = await q.run(COPIES);
  t.check('A loaded too early by a 0.4.0 copy, this build notices and replaces the page itself: one screen, nothing left of the old one',
    b.screens === 1 && b.headers === 1 && b.olds === 0 && b.version === NEW && b.ran === 'release,release' && b.works === `v${NEW}`, b);   // its text is read twice: once added to the old page, once properly
  const st = await q.fn(() => ({ pending: localStorage.getItem('autooptics.update.pending'), bad: localStorage.getItem('autooptics.update.bad'),
    installed: AUTOOPTICS.installed, stored: !!localStorage.getItem('autooptics.update.v1') }));
  t.check('A and it counts as a good start: nothing marked as failed, the download kept', st.pending === null && st.bad === null && st.stored && st.installed === '0.4.0', st);
});

test('update: older versions are never installed', async t => {
  const site = newSite();
  const old = buildCopy(site, { version: '0.0.9', mark: 'old' });
  const p = await t.open({ viaServer: true, site, kit: { granted: false }, before: plant({ version: '0.0.9', html: old, sig: sign(KEY, old), accepted: true }) });
  await p.until(STARTED);
  const s = await state(p);
  t.check('A a properly signed but older stored build is not run, and is cleared away', s.version === BUILT_IN && s.ran.length === 0 && s.stored === null, s);

  const site2 = newSite();
  site2.release('0.0.9', old, sign(KEY, old));
  const q = await t.open({ viaServer: true, site: site2, kit: { granted: false } });
  await q.fn(async () => { await __kit.go(3100); });
  await q.until(`${STATUS}.startsWith('Up to date')`);
  const s2 = await state(q);
  t.check('A a release older than what is running is not downloaded', s2.version === BUILT_IN && s2.stored === null && s2.bar === null && !site2.hits.some(h => h.startsWith('raw/')), [s2, site2.hits]);
});

test('update: a build that does not start is dropped', async t => {
  const site = newSite();
  const broken = buildCopy(site, { version: NEW, mark: 'broken', breakStart: true });
  site.release(NEW, broken, sign(KEY, broken));
  const p = await t.open({ viaServer: true, site, kit: { granted: false }, before: plant({ version: NEW, html: broken, sig: sign(KEY, broken), accepted: true }) });
  await p.until(`(window.__ran || []).includes('broken')`);
  const first = await p.fn(() => ({ ran: window.__ran, started: AUTOOPTICS.started, pending: localStorage.getItem('autooptics.update.pending'), tag: document.getElementById('verTag').textContent }));
  t.check('A the broken build is tried once, leaving its "being tried" marker', first.ran.join() === 'broken' && /^9\.9\.9@\d+$/.test(first.pending) && first.tag === '', first);
  // A quick second reload (or a second window) is not proof that it is broken.
  await p.open(p.url);
  await p.until(STARTED);
  const second = await p.fn(() => ({ ran: window.__ran || [], pending: localStorage.getItem('autooptics.update.pending'), bad: localStorage.getItem('autooptics.update.bad') }));
  t.check('A reloading within 15 s does not condemn it', second.ran.join() === 'broken' && second.pending === first.pending && second.bad === null, second);
  // Later than that, it is: back to the built-in copy.
  await p.run(`__kit.setDateOffset(20000)`);
  await p.open(p.url);
  await p.until(STARTED);
  const third = await state(p);
  t.check('A after 15 s the next start drops it and runs the built-in copy', third.version === BUILT_IN && third.ran.length === 0 && third.stored === null && third.pending === null && third.bad === NEW, third);
  const hitsBefore = site.hits.filter(h => h.startsWith('raw/')).length;
  await p.fn(async () => { await __kit.go(3100); });
  await p.until(`${STATUS}.includes('failed to start last time')`);
  const fourth = await state(p);
  t.check('A that version is not fetched again by itself', fourth.version === BUILT_IN && fourth.stored === null && site.hits.filter(h => h.startsWith('raw/')).length === hitsBefore
    && fourth.status === `Version ${NEW} failed to start last time, so it wasn’t installed again. Click Check now to retry.`, [fourth.status, site.hits]);
}, { errorsExpected: true });

test('update: "Ask me first"', async t => {
  const site = newSite();
  release(site);
  const p = await t.open({ viaServer: true, site, kit: { granted: false }, before: `try { localStorage.setItem('autooptics.prefs.v1', '{"update":"notify"}'); } catch (e) {}` });
  await p.fn(async () => { await __kit.go(3100); });
  await p.until(`${STATUS}.includes('is available')`);
  const s = await state(p);
  t.check('A in "Ask me first" nothing is downloaded until asked', s.version === BUILT_IN && s.stored === null && !site.hits.some(h => h.startsWith('raw/')), [s, site.hits]);
  t.check('A a bar offers it: "Version 9.9.9 is available." with "Install and restart"', s.bar && s.bar[0] === `Version ${NEW} is available.` && s.bar[2] === 'Install and restart', s.bar);
  await p.fn(() => { document.querySelector('#viewSeg [data-view=prefs]').click(); __kit.click('checkBtn'); });
  await p.until(`document.getElementById('updateDialog').open`);
  const d = await p.fn(() => ({ title: __kit.text('dlgTitle'), text: __kit.text('dlgText'), install: __kit.$('dlgInstall').disabled }));
  t.check('A "Check now" opens a box offering to install and restart', d.title === `Version ${NEW} is available` && d.text.includes(`You have version ${BUILT_IN}`) && !d.install, d);
  await p.fn(() => { __kit.click('dlgInstall'); });
  await restarted(p, NEW);
  const after = await state(p);
  t.check('A saying yes installs it', after.version === NEW && after.ran.join() === 'release' && after.bar && after.bar[0] === `Updated to ${NEW}.`, after);
});

test('update: it never restarts once the screen is in use', async t => {
  // The check comes back late (a slow connection): more than 10 s after opening.
  const site = newSite();
  release(site);
  let let_go;
  site.hold = new Promise(resolve => { let_go = resolve; });
  const p = await t.open({ viaServer: true, site, kit: { granted: false } });
  await p.fn(async () => { await __kit.go(11500); });
  let_go(); site.hold = null;
  await p.until(`${NEWER_RUNS} || ${STATUS}.includes('is downloaded')`);
  await p.fn(async () => { await __kit.settle(150); });
  const s = await state(p);
  t.check('A a check that finishes more than 10 s after opening does not restart the screen', s.version === BUILT_IN && s.stored && s.stored.version === NEW
    && s.status === `Version ${NEW} is downloaded and will load the next time you open the screen.` && s.bar && s.bar[1] === 'It’ll load the next time you open the screen.', s);
  await p.open(p.url);
  await p.until(RUNNING(NEW));
  t.check('A it is used at the next start', true);

  // The simulator is running.
  const site2 = newSite();
  release(site2);
  const q = await t.open({ viaServer: true, site: site2, kit: { granted: false } });
  await q.fn(async () => { __kit.click('simBtn'); await __kit.go(3100); });
  await q.until(`${NEWER_RUNS} || ${STATUS}.includes('is downloaded')`);
  await q.fn(async () => { await __kit.settle(150); });
  const s2 = await state(q);
  const sim = await q.run(`__kit.text('statusText')`);
  t.check('A nor while the simulator is running', s2.version === BUILT_IN && sim === 'Simulation, no hardware' && s2.stored && s2.stored.version === NEW, [s2.status, sim]);

  // A real board with readings coming in, heater on: installing by hand is refused too.
  const site3 = newSite();
  release(site3);
  const r = await t.open({ viaServer: true, site: site3, kit: { granted: true } });
  await r.fn(async () => { await __kit.go(1200); __kit.click('powerBtn'); await __kit.go(2000); });
  await r.until(`${NEWER_RUNS} || ${STATUS}.includes('is downloaded')`);
  const s3 = await r.fn(async () => {
    await __kit.settle(150);
    __kit.click('updateBtn');
    await __kit.go(100);
    return { version: AUTOOPTICS.version, hint: __kit.text('hint'), status: __kit.text('statusText'), mode: __kit.board.s.mode };
  });
  t.check('A nor with readings coming in; and with the heater on, "Install and restart" is refused', s3.version === BUILT_IN && s3.mode === 'pi'
    && s3.hint === `Version ${NEW} can’t be installed while the heater is on.` && /^Connected/.test(s3.status), s3);
});

test('update: when the internet is not there', async t => {
  const site = newSite();
  site.down = true;
  const p = await t.open({ viaServer: true, site, kit: { granted: false } });
  await p.fn(async () => { await __kit.go(3100); });
  await p.until(`${STATUS}.startsWith('Couldn’t')`);
  const s = await state(p);
  t.check('30 "Couldn’t check for a new version. Are you online? It’ll try again later."', s.status === 'Couldn’t check for a new version. Are you online? It’ll try again later.' && s.version === BUILT_IN, s.status);
  t.check('30 the check made by itself at start-up does not put up a hint; it is in the log', s.hint === '' && s.log.some(l => l.startsWith('Couldn’t check for a new version')), [s.hint, s.log]);
  await p.fn(() => { __kit.click('checkBtn'); });
  await p.until(`__kit.shown('hint')`);
  const manual = await p.run(`__kit.text('hint')`);
  t.check('26 "Check now" failing says so in the hint', manual === 'Couldn’t check for a new version. Are you online? It’ll try again later.', manual);

  const site2 = newSite();
  site2.tag = `v${NEW}`;                     // announced, but the files are not there
  const q = await t.open({ viaServer: true, site: site2, kit: { granted: false } });
  await q.fn(async () => { await __kit.go(3100); });
  await q.until(`${STATUS}.startsWith('Couldn’t')`);
  const s2 = await state(q);
  t.check('30 "Couldn’t download version 9.9.9. It’ll try again later."', s2.status === `Couldn’t download version ${NEW}. It’ll try again later.` && s2.hint === s2.status && s2.stored === null, s2.status);
});

test('update: the address to update from cannot be redirected', async t => {
  // 0.3 let a value in browser storage redirect the updater when the page was
  // on 127.0.0.1. Serve the page from 127.0.0.1 with that value planted.
  const site = newSite();
  const evil = { api: `${site.url}/evil-api`, raw: `${site.url}/evil-raw/{tag}/index.html`, notes: `${site.url}/evil-notes` };
  const p = await t.open({ viaServer: true, site, kit: { granted: true },
    before: `try { localStorage.setItem('autooptics.update.source', ${JSON.stringify(JSON.stringify(evil))}); } catch (e) {}` });
  await p.fn(async () => { await __kit.go(3100); });
  await p.until(`${STATUS}.startsWith('Up to date')`);
  const s = await p.fn(() => ({ host: location.hostname, protocol: location.protocol, notes: __kit.$('updateNotes').href, status: __kit.text('statusText'), secure: isSecureContext }));
  t.check('A "autooptics.update.source" in storage is ignored, even on 127.0.0.1', s.host === '127.0.0.1' && site.hits.includes('api') && !site.hits.some(h => h.startsWith('evil'))
    && s.notes === `${site.url}/notes`, [s, site.hits]);
  t.check('E served over http from this computer, the screen starts and connects as it does from a file', s.protocol === 'http:' && s.secure && /^Connected/.test(s.status), s);
});

test('update: a copy on a web address', async t => {
  const site = newSite();
  const good = buildCopy(site, { version: NEW, mark: 'release' });
  const p = await t.open({ viaServer: true, site, copy: { hosted: true }, kit: { granted: true }, before: plant({ version: NEW, html: good, sig: sign(KEY, good), accepted: true }) });
  await p.until(STARTED);
  const s = await p.fn(async () => {
    await __kit.go(1500);
    const out = { version: AUTOOPTICS.version, connect: __kit.$('connectBtn').disabled, tip: __kit.$('connectBtn').title, hint: __kit.text('hint'), shown: __kit.shown('hint'), status: __kit.text('statusText'),
                  opens: __kit.port.opens, stored: localStorage.getItem('autooptics.update.v1'), ran: window.__ran || [] };
    __kit.click('connectBtn');
    await __kit.go(200);
    out.requests = __kit.serial.requests.length;
    __kit.click('simBtn');
    await __kit.go(200);
    out.sim = __kit.text('statusText');
    return out;
  });
  t.check('A on a web address a stored build is never run, even a properly signed one, and is removed', s.ran.length === 0 && s.stored === null && s.version === BUILT_IN, s);
  t.check('A at an address that is not on the approved list, Connect is disabled and a hint says why', s.connect && s.shown && s.opens === 0 && s.requests === 0 && s.status !== 'Connected'
    && s.hint === 'This copy isn’t at an approved address, so it can’t connect to the stage. Use the copy on your computer.', s);
  t.check('A the simulator still works there', s.sim === 'Simulation, no hardware', s.sim);

  const q = await t.open({ viaServer: true, copy: { hosted: true, allowed: ['127.0.0.1'] }, kit: { granted: true } });
  const a = await q.fn(async () => { await __kit.go(1500); return { connect: __kit.text('connectBtn'), hint: __kit.shown('hint'), status: __kit.text('statusText') }; });
  t.check('A at an approved address it connects as usual', /^Connected/.test(a.status) && a.connect === 'Disconnect' && !a.hint, a);
});
