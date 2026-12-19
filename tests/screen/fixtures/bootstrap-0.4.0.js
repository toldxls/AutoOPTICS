// The start-up script of the released screen 0.4.0, word for word (git tag v0.4.0, app/index.html).
// Copies with this on disk are in use; a newer build has to survive being loaded by it.
// Bootstrap. Keep this first in the file. It applies the chosen theme before
// anything is drawn, and it decides which build of this page runs: the one in
// this file, or a newer one that was downloaded earlier (see "Updates" under
// Preferences). A downloaded build is only ever run if its signature checks out
// against UPDATE_PUBLIC_KEY, and it is checked every time, not only when it was
// fetched: browser storage can be written by anything else that shares it.
(function () {
  var BUILT_IN = '0.4.0';
  // Public half of the key that signs releases (tools/sign-update.mjs).
  var UPDATE_PUBLIC_KEY = 'MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEtosP7FITCL5ylj2DUfNqAj7oVaOmShHHj0Onic+b8H3lzjXhcbKOeiK+eOkzYhuTUWxkT7cTCCJdG0zq0BvZcA==';
  // Web addresses (host names) this page may be served from and still be
  // allowed to talk to the stage. None yet. A copy opened from a file, or from
  // the launcher on this computer, is not affected by the list.
  var ALLOWED_HOSTS = [];
  var UPDATE_KEY = 'autooptics.update.v1', PENDING_KEY = 'autooptics.update.pending', BAD_KEY = 'autooptics.update.bad';

  // Browser storage that never throws (it can be full, switched off or blocked).
  function area(which) {
    return {
      get: function (key) { try { return window[which].getItem(key); } catch (e) { return null; } },
      set: function (key, value) { try { window[which].setItem(key, value); return true; } catch (e) { return false; } },
      del: function (key) { try { window[which].removeItem(key); } catch (e) { /* nothing to do */ } }
    };
  }
  var store = area('localStorage'), session = area('sessionStorage');
  function read(key) { try { return JSON.parse(store.get(key)); } catch (e) { return null; } }
  function newer(a, b) {
    a = String(a).replace(/^v/, '').split('.'); b = String(b).replace(/^v/, '').split('.');
    for (var i = 0; i < 3; i++) { var d = (parseInt(a[i], 10) || 0) - (parseInt(b[i], 10) || 0); if (d) return d > 0; }
    return false;
  }
  function bytes(b64) {
    var raw = atob(b64), out = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
    return out;
  }
  // Resolves true only if sig is a valid signature of exactly this text.
  function verify(html, sig) {
    try {
      return crypto.subtle.importKey('spki', bytes(UPDATE_PUBLIC_KEY), { name: 'ECDSA', namedCurve: 'P-256' }, false, ['verify'])
        .then(function (key) {
          return crypto.subtle.verify({ name: 'ECDSA', hash: 'SHA-256' }, key, bytes(String(sig).trim()), new TextEncoder().encode(html));
        })
        .then(function (ok) { return ok === true; }, function () { return false; });
    } catch (e) { return Promise.resolve(false); }
  }

  var prefs = read('autooptics.prefs.v1') || {};
  if (prefs.theme === 'light' || prefs.theme === 'dark') document.documentElement.setAttribute('data-theme', prefs.theme);

  var before = window.AUTOOPTICS;          // present when this is a downloaded build that was just swapped in
  var hosted = location.protocol === 'https:';
  var app = window.AUTOOPTICS = {
    version: BUILT_IN, installed: before ? before.installed : BUILT_IN,
    newer: newer, verify: verify, store: store, session: session,
    hosted: hosted, hostOk: !hosted || ALLOWED_HOSTS.indexOf(location.hostname) >= 0,
    start: null, started: false
  };

  // Called by the last script in the file, once the app below has registered
  // app.start. Either starts this build or replaces the page with a newer one.
  app.boot = function () {
    function startHere() {
      document.documentElement.style.visibility = '';
      if (typeof app.start === 'function') app.start();
    }
    if (before) return startHere();        // this is the downloaded build; it was verified just before the swap
    // A copy served from a web address is refreshed simply by loading it, and
    // must never run code taken from storage.
    if (hosted || /[?&]builtin\b/.test(location.search)) return startHere();

    var update = read(UPDATE_KEY);
    if (!update || typeof update.html !== 'string' || typeof update.sig !== 'string' ||
        typeof update.version !== 'string' || !newer(update.version, BUILT_IN)) return startHere();
    if (prefs.update === 'notify' && !update.accepted) return startHere();
    // A build that starts up clears this marker. Finding it still there, and
    // not from a moment ago (a quick second reload, or a second window), means
    // the downloaded build did not get as far as running: drop it and remember
    // not to fetch that version again automatically.
    var mark = String(store.get(PENDING_KEY) || '').split('@');
    var tried = mark[0] === update.version;
    if (tried && !(Date.now() - (+mark[1] || 0) < 15000)) {
      store.del(UPDATE_KEY); store.del(PENDING_KEY); store.set(BAD_KEY, update.version);
      return startHere();
    }
    document.documentElement.style.visibility = 'hidden';
    verify(update.html, update.sig).then(function (ok) {
      if (!ok || update.html.indexOf("var BUILT_IN = '" + update.version + "'") < 0) {
        store.del(UPDATE_KEY); store.del(PENDING_KEY);     // not ours, or damaged: never run it
        return startHere();
      }
      if (!tried) store.set(PENDING_KEY, update.version + '@' + Date.now());
      document.open(); document.write(update.html); document.close();
    });
  };
})();
