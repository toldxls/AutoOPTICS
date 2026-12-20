// A very small driver for headless Chrome, with no packages to install.
// Chrome is started with --remote-debugging-pipe: it then reads DevTools
// protocol messages on file descriptor 3 and answers on 4, each one a line of
// JSON ending in a zero byte.
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export function findChrome() {
  const named = [process.env.CHROME, process.env.CHROME_BIN,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium'];
  for (const p of named) if (p && fs.existsSync(p)) return p;
  for (const name of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser']) {
    const found = spawnSync('which', [name], { encoding: 'utf8' });
    if (found.status === 0 && found.stdout.trim()) return found.stdout.trim();
  }
  throw new Error('Chrome was not found. Install Google Chrome or Chromium, or set CHROME to its path.');
}

// Every run gets a profile folder of its own, removed afterwards.
export function scratchDir(prefix) {
  const base = process.env.AUTOOPTICS_TEST_TMP || os.tmpdir();
  fs.mkdirSync(base, { recursive: true });
  return fs.mkdtempSync(path.join(base, prefix));
}

export async function launch() {
  const profile = scratchDir('autooptics-chrome-');
  const args = ['--headless=new', '--remote-debugging-pipe', `--user-data-dir=${profile}`,
    '--no-first-run', '--no-default-browser-check', '--disable-gpu', '--hide-scrollbars',
    '--disable-background-networking', '--disable-component-update', '--disable-sync',
    '--disable-extensions', '--mute-audio', '--force-color-profile=srgb', 'about:blank'];
  if (process.platform === 'linux' || process.env.CHROME_NO_SANDBOX) args.unshift('--no-sandbox', '--disable-dev-shm-usage');
  const child = spawn(findChrome(), args, { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
  const toChrome = child.stdio[3], fromChrome = child.stdio[4];

  let nextId = 1, buffered = Buffer.alloc(0), dead = null;
  const waiting = new Map();          // id -> {resolve, reject}
  const listeners = new Set();        // fn(message)
  const fail = why => {
    dead = dead || why;
    for (const w of waiting.values()) w.reject(new Error(dead));
    waiting.clear();
  };
  fromChrome.on('data', chunk => {
    buffered = Buffer.concat([buffered, chunk]);
    let end;
    while ((end = buffered.indexOf(0)) >= 0) {
      const message = JSON.parse(buffered.subarray(0, end).toString('utf8'));
      buffered = buffered.subarray(end + 1);
      if (message.id && waiting.has(message.id)) {
        const w = waiting.get(message.id);
        waiting.delete(message.id);
        if (message.error) w.reject(new Error(`${w.method}: ${message.error.message}`));
        else w.resolve(message.result);
      } else {
        for (const fn of listeners) fn(message);
      }
    }
  });
  child.on('exit', code => fail(`Chrome exited (${code})`));
  toChrome.on('error', () => {});

  function send(method, params, sessionId) {
    if (dead) return Promise.reject(new Error(dead));
    const id = nextId++;
    return new Promise((resolve, reject) => {
      waiting.set(id, { resolve, reject, method });
      toChrome.write(JSON.stringify({ id, method, params: params || {}, sessionId }) + '\0');
    });
  }

  // One page per test, in the ordinary profile, as a real copy runs: its
  // storage is kept on disk. (A private-browsing context of its own per test
  // was tried first; on Linux those sometimes lose their storage across a
  // reload, which is exactly what the update tests depend on.) So that tests
  // cannot see each other, each new tab empties the storage the first time it
  // loads a page (the kept readings in the browser's database included); tests run one at a time.
  const FRESH = `try { if (!sessionStorage.getItem('__fresh')) { localStorage.clear(); sessionStorage.setItem('__fresh', '1'); indexedDB.deleteDatabase('autooptics.readings'); } } catch (e) {}\n`;
  async function newPage({ width = 1380, height = 900, dark = false, before = '', clean = true } = {}) {
    const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const call = (method, params) => send(method, params, sessionId);
    const errors = [], dialogs = [];
    const onMessage = m => {
      if (m.sessionId !== sessionId) return;
      if (m.method === 'Runtime.exceptionThrown') {
        const d = m.params.exceptionDetails;
        errors.push((d.exception && (d.exception.description || d.exception.value)) || d.text);
      } else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') {
        errors.push('console.error: ' + m.params.args.map(a => a.value !== undefined ? a.value : a.description).join(' '));
      } else if (m.method === 'Page.javascriptDialogOpening') {
        // "Leave this page?" and the like would otherwise hold the page, and the test, for ever.
        dialogs.push(m.params.type);
        call('Page.handleJavaScriptDialog', { accept: true }).catch(() => {});
      }
    };
    listeners.add(onMessage);
    await call('Page.enable');
    await call('Runtime.enable');
    await call('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
    await call('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: dark ? 'dark' : 'light' }] });
    if (clean || before) await call('Page.addScriptToEvaluateOnNewDocument', { source: (clean ? FRESH : '') + before });

    const page = {
      errors, dialogs, call,
      // Run an expression in the page and return its value; promises are awaited.
      // Anything in the page that never finishes fails after three minutes; it does not hold the whole run up.
      async run(expression) {
        let timer;
        const late = new Promise((resolve, reject) => { timer = setTimeout(() => reject(new Error('in page: no answer after 180 s')), 180000); });
        const r = await Promise.race([call('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true }), late]).finally(() => clearTimeout(timer));
        if (r.exceptionDetails) {
          const d = r.exceptionDetails;
          throw new Error('in page: ' + ((d.exception && d.exception.description) || d.text));
        }
        return r.result.value;
      },
      async open(url) {
        const loaded = new Promise(resolve => {
          const fn = m => {
            if (m.sessionId === sessionId && m.method === 'Page.loadEventFired') { listeners.delete(fn); resolve(); }
          };
          listeners.add(fn);
        });
        await call('Page.navigate', { url });
        await loaded;
      },
      async resize(w, h) { await call('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false }); },
      async screenshot(file) {
        const { data } = await call('Page.captureScreenshot', { format: 'png' });
        fs.writeFileSync(file, Buffer.from(data, 'base64'));
      },
      async key(key, opts = {}) {
        const base = { key, code: opts.code || (key.length === 1 ? 'Key' + key.toUpperCase() : key),
          windowsVirtualKeyCode: opts.vk || (key.length === 1 ? key.toUpperCase().charCodeAt(0) : key === 'Enter' ? 13 : 0),
          autoRepeat: !!opts.repeat };
        await call('Input.dispatchKeyEvent', Object.assign({ type: 'rawKeyDown' }, base));
        if (key === 'Enter') await call('Input.dispatchKeyEvent', Object.assign({ type: 'char', text: '\r' }, base));
        await call('Input.dispatchKeyEvent', Object.assign({ type: 'keyUp' }, base));
      },
      async close() {
        listeners.delete(onMessage);
        try { await send('Target.closeTarget', { targetId }); } catch (e) { /* already gone */ }
      },
    };
    return page;
  }

  async function close() {
    try { await send('Browser.close'); } catch (e) { /* already gone */ }
    await new Promise(resolve => { if (child.exitCode !== null) resolve(); else { child.once('exit', resolve); setTimeout(resolve, 3000); } });
    if (child.exitCode === null) child.kill('SIGKILL');
    try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 3 }); } catch (e) { /* leave it */ }
  }
  return { newPage, close };
}
