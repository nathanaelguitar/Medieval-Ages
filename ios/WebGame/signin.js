/* Browser sign-in gate (owner decision 2026-11-21: on the web, people create a free account before they can play).
   Docs: docs/WEB_SIGNIN_SETUP.md. Backend: referral-worker/src/auth.js (same Worker + D1 as referral).

   BROWSER BUILD ONLY. The iOS, Android and Mac apps never see this: isNativeShell() is conservative, and the gate also needs the real
   production hostname, so an app (file://, appassets.androidplatform.net) or any dev page (localhost, preview deployments) is never gated.
   The gate is ON only when ALL of these hold:
     - not a native shell (OE_NATIVE_INTRO / OE_MAC / OEAndroid / webkit.messageHandlers.oelog, file:// or appassets host)
     - the host is in PROD_HOSTS (medieval-ages.pages.dev; add a custom domain here AND in the Worker var AUTH_ORIGINS)
     - the remote flag web_signin_required is on (default ON; remoteconfig.js / the stats Worker /v1/config can turn it off for everyone)
     - on localhost, tests may pretend to be the production origin with window.__PE_ORIGIN (accepted ONLY on localhost / 127.0.0.1),
       and ?nosignin (localhost only) turns the gate off for the owner.
   Loaded in <head> before the first-launch script on purpose: while the gate is up the page opens on the main menu (#menu) instead of dropping a
   brand-new player into a battle behind the card; after sign-in the page reloads and the normal first-launch flow runs.

   Session: a random 256-bit token from the Worker, kept in localStorage (pe_sess = {t, at, exp}; no email, no name). Startup: a session validated
   within the last 7 days opens the game at once (offline play works), /me re-validates in the background; a 401 there signs the player out.
   Older than 7 days the gate asks the server first. Events (no PII, never the email): signin_shown, signin_google, signin_email_sent,
   signin_completed, signout. Google's GIS script (accounts.google.com/gsi/client) is loaded ONLY here, only when the gate is shown. */
(function (root) {
  'use strict';
  var PROD_HOSTS = ['medieval-ages.pages.dev'];
  var DEFAULT_API = 'https://medieval-ages-play.iamrapidrocket.workers.dev';
  var GIS_SRC = 'https://accounts.google.com/gsi/client';
  var SKEY = 'pe_sess', GRACE = 7 * 864e5, LOCAL = /^(localhost|127\.0\.0\.1)$/;
  var loc = root.location, doc = root.document;
  function ls(f) { try { return f(root.localStorage); } catch (_) { return null; } }
  var local = LOCAL.test(loc.hostname);

  function isNativeShell() {
    try {
      if (root.OE_NATIVE_INTRO || root.OE_MAC || root.OEAndroid || root.OE_NATIVE) return true;
      if (root.webkit && root.webkit.messageHandlers && root.webkit.messageHandlers.oelog) return true;   /* iOS / Mac shells and the Android shim */
      if (loc.protocol === 'file:' || loc.hostname === 'appassets.androidplatform.net') return true;
      if (/OEMobile|MedievalAgesApp/i.test(root.navigator.userAgent || '')) return true;
    } catch (_) { return true; }   /* any doubt means native: never gate an app */
    return false;
  }
  function effHost() { if (local && root.__PE_ORIGIN) { try { return new URL(root.__PE_ORIGIN).hostname; } catch (_) { } } return loc.hostname; }
  function flagOn() {
    if (root.PE_CFG && typeof root.PE_CFG.get === 'function') { var v = root.PE_CFG.get('web_signin_required'); return v !== false; }
    var c = ls(function (L) { return JSON.parse(L.getItem('pe_cfg') || 'null'); });
    return !(c && c.c && c.c.web_signin_required === false);
  }
  function required() {
    if (isNativeShell()) return false;
    if (local) { if (/[?&]nosignin(&|=|$)/.test(loc.search)) return false; if (!root.__PE_ORIGIN) return false; }
    if (PROD_HOSTS.indexOf(effHost()) < 0) return false;
    return flagOn();
  }
  var api = (local && root.PE_AUTH_API) ? String(root.PE_AUTH_API).replace(/\/$/, '') : DEFAULT_API;
  if (root.PE_NOTEL) api = root.PE_NOTEL.url(api, local ? root.PE_AUTH_API : '').replace(/\/$/, '');   /* '' under PE_NOTEL (notel.js): the gate never opens and call() makes no request */

  function load() {
    var s = ls(function (L) { return JSON.parse(L.getItem(SKEY) || 'null'); });
    return s && /^[a-f0-9]{64}$/.test(s.t || '') && isFinite(s.at) && isFinite(s.exp) ? s : null;
  }
  function save(t, exp) { ls(function (L) { L.setItem(SKEY, JSON.stringify({ t: t, at: Date.now(), exp: exp * 1000 })); }); }
  function clear() { ls(function (L) { L.removeItem(SKEY); }); }
  function ev(name, st) { try { if (typeof PET !== 'undefined' && PET.ev) PET.ev(name, st ? { st: st } : {}); } catch (_) { } }
  function flush() { try { if (typeof PET !== 'undefined' && PET.flush) PET.flush(); } catch (_) { } }
  function T(s) { var a = arguments; var r = typeof root.tr === 'function' ? root.tr(s) : s; for (var i = 1; i < a.length; i++) r = r.replace('{' + (i - 1) + '}', a[i]); return r; }

  function call(method, path, body, token, ms) {
    var ctl = typeof AbortController === 'function' ? new AbortController() : null, tm = ctl && setTimeout(function () { try { ctl.abort(); } catch (_) { } }, ms || 8000);
    if (!api) return Promise.resolve({ s: 0, j: { error: 'network' } });
    var h = { 'content-type': 'application/json' }; if (token) h.authorization = 'Bearer ' + token;
    return fetch(api + path, { method: method, headers: h, body: body ? JSON.stringify(body) : undefined, cache: 'no-store', signal: ctl ? ctl.signal : undefined })
      .then(function (r) { clearTimeout(tm); return r.json().catch(function () { return {}; }).then(function (j) { return { s: r.status, j: j || {} }; }); },
        function () { clearTimeout(tm); return { s: 0, j: { error: 'network' } }; });
  }

  var S = load(), REQ = required(), gate = null, gateUp = false, unlocked = !REQ;
  var P = { required: REQ, isNativeShell: isNativeShell, signedIn: function () { return !!load(); }, up: function () { return gateUp; }, signOut: signOut, api: api };
  root.PE_SIGNIN = P;
  if (!REQ) return;

  /* ---- decide ---- */
  var fresh = !!S && Date.now() - S.at < GRACE && S.exp > Date.now();
  if (fresh) { unlocked = true; }
  else {
    /* stale or no session: open on the menu, never straight into a battle behind the card */
    try { if (!loc.hash && !/[?&]title\b/.test(loc.search)) root.history.replaceState(null, '', loc.pathname + loc.search + '#menu'); } catch (_) { }
    gateUp = true; cover();
  }

  function cover() {   /* an opaque layer from the first moment; the card is filled in once the page is parsed */
    gate = doc.createElement('div'); gate.id = 'peGate'; gate.setAttribute('role', 'dialog'); gate.setAttribute('aria-modal', 'true');
    doc.documentElement.appendChild(gate);
    try { doc.body.inert = true; } catch (_) { }
  }

  var CSS = '#peGate{position:fixed;inset:0;z-index:2147483000;display:flex;align-items:center;justify-content:center;overflow:auto;-webkit-overflow-scrolling:touch;touch-action:auto;padding:12px;' +
    'background:linear-gradient(rgba(6,10,5,.80),rgba(6,10,5,.90)),#0a0f07 url(img/keyart.jpg) center/cover;color:#efe8d6;font-family:Palatino,"Palatino Linotype",Georgia,serif}' +
    '#peGate *{box-sizing:border-box;-webkit-user-select:text;user-select:text}' +
    '#peGate button,#peGate a{-webkit-user-select:none;user-select:none}' +
    '#peCard{width:min(400px,100%);margin:auto;padding:16px 18px 14px;border-radius:14px;border:1px solid rgba(227,194,122,.38);background:rgba(10,14,9,.86);box-shadow:0 10px 34px rgba(0,0,0,.6);text-align:center}' +
    '#peArms{display:flex;justify-content:center;gap:10px;margin-bottom:6px}#peArms img{height:48px;width:auto;filter:drop-shadow(0 2px 3px rgba(0,0,0,.6))}' +
    '#peCard h1{font-size:22px;letter-spacing:.08em;color:#ecd29a;margin:4px 0 6px;font-weight:700}' +
    '#peCard p.peSub{font-size:14px;font-style:italic;color:#d9d1bd;line-height:1.35;margin:0 0 12px}' +
    '#peGoogle{display:flex;justify-content:center;min-height:44px;margin:0 0 4px}' +
    '.peOr{display:flex;align-items:center;gap:10px;margin:8px 0;color:#a89c7c;font-size:12px;letter-spacing:.1em;text-transform:uppercase}.peOr:before,.peOr:after{content:"";flex:1;border-top:1px solid rgba(255,255,255,.14)}' +
    '#peGate input[type=email],#peGate input[type=text]{width:100%;padding:11px 12px;border-radius:9px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.08);color:#efe8d6;font:16px system-ui,sans-serif;margin:0 0 8px}' +
    '#peCode{text-align:center;letter-spacing:.4em;font-size:22px!important}' +
    '.peBtn{display:block;width:100%;padding:11px 14px;border-radius:10px;border:1px solid #c9a253;background:linear-gradient(rgba(70,52,16,.9),rgba(24,20,10,.9));color:#ecd29a;font:700 15px Palatino,Georgia,serif;letter-spacing:.04em;cursor:pointer;touch-action:manipulation}' +
    '.peBtn:disabled{opacity:.55;cursor:default}.peBtn:active{transform:scale(.98)}' +
    '.peLink{background:none;border:0;color:#e3c27a;text-decoration:underline;font:13px system-ui,sans-serif;cursor:pointer;margin:6px 8px 0;padding:2px}' +
    '#peMktRow{display:flex;gap:8px;align-items:flex-start;text-align:left;margin:12px 0 6px;font:13px/1.35 system-ui,sans-serif;color:#d9d1bd}#peMkt{margin-top:2px;width:18px;height:18px;flex:none;accent-color:#d9b36a}' +
    '#peLegal,#peAge{font:12px/1.4 system-ui,sans-serif;color:#a89c7c;margin:4px 0 0}#peLegal a{color:#e3c27a}' +
    '#peMsg{min-height:18px;margin:8px 0 0;font:13px/1.35 system-ui,sans-serif;color:#e9a08a}#peMsg.ok{color:#b9d9a0}#peNote{font:12px system-ui,sans-serif;color:#a89c7c;margin:4px 0 0}' +
    '@media (max-height:520px){#peArms{display:none}#peCard{padding:10px 14px}#peCard p.peSub{margin-bottom:6px}.peOr{margin:4px 0}}';

  var cfg = null, step = 'mail', mailAddr = '', gisState = 'idle', busy = false;
  function el(id) { return doc.getElementById(id); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function msg(t, good) { var m = el('peMsg'); if (m) { m.textContent = t || ''; m.className = good ? 'ok' : ''; } }
  function errText(r) {
    var e = (r && r.j && r.j.error) || '';
    if (r.s === 0) return T('We could not reach the server. Check your connection and try again.');
    if (e === 'email_unavailable') return T('Email sign-in is not available yet. Please sign in with Google.');
    if (e === 'bad_email') return T('Enter a valid email address.');
    if (e === 'bad_code') return T('That code is not right. Check it and try again.');
    if (e === 'code_expired') return T('That code has expired. Send a new one.');
    if (e === 'too_soon') return T('Please wait a few seconds before asking for another code.');
    if (e === 'rate_limited') return T('Too many tries. Please wait a little and try again.');
    if (e === 'suspended') return T('This account is not available.');
    if (e === 'email_failed') return T('Sending the email failed. Please try again.');
    if (e === 'invalid_token' || e === 'email_conflict') return T('That Google account could not be used.');
    if (r.s === 503 || e === 'disabled') return T('Sign-in is not available right now. Please try again later.');
    return T('Something went wrong. Please try again.');
  }

  function render() {
    if (!gate || gate.firstChild) return;
    if (!el('peGateCss')) { var st = doc.createElement('style'); st.id = 'peGateCss'; st.textContent = CSS; doc.head.appendChild(st); }
    var arms = ['scotland', 'england', 'france', 'spain'].map(function (n) { return '<img src="img/herald_' + n + '.png" alt="">'; }).join('');
    var legal = esc(T('By continuing you agree to the {0} and {1}.')).replace('{0}', '<a href="https://medieval-ages.pages.dev/terms" target="_blank" rel="noopener">' + esc(T('Terms')) + '</a>')
      .replace('{1}', '<a href="https://medieval-ages.pages.dev/privacy" target="_blank" rel="noopener">' + esc(T('Privacy Policy')) + '</a>');
    gate.innerHTML = '<div id="peCard"><div id="peArms">' + arms + '</div><h1>' + esc(T('Sign in to play')) + '</h1>' +
      '<p class="peSub">' + esc(T('Create your free account to save your kingdom and play with friends.')) + '</p>' +
      '<div id="peBody"></div>' +
      '<label id="peMktRow"><input type="checkbox" id="peMkt"><span>' + esc(T('Email me about major updates (optional)')) + '</span></label>' +
      '<p id="peLegal">' + legal + '</p><p id="peAge">' + esc(T('You must be 13 or older.')) + '</p><div id="peMsg" role="status" aria-live="polite"></div></div>';
    ev('signin_shown', S ? 'expired' : 'gate');
    body('mail');
    fetchCfg();
  }
  function body(which) {
    step = which; var b = el('peBody'); if (!b) return;
    if (which === 'mail') {
      b.innerHTML = '<div id="peGoogle"></div><div class="peOr">' + esc(T('or')) + '</div>' +
        '<input id="peMail" type="email" inputmode="email" autocomplete="email" maxlength="254" placeholder="you@example.com" aria-label="' + esc(T('Email address')) + '">' +
        '<button class="peBtn" id="peMailBtn">' + esc(T('Email me a code')) + '</button><p id="peNote"></p>';
      el('peMail').value = mailAddr;
      el('peMailBtn').addEventListener('click', sendCode);
      el('peMail').addEventListener('keydown', function (e) { if (e.key === 'Enter') sendCode(); });
      if (cfg) applyCfg();
    } else {
      b.innerHTML = '<p class="peSub" id="peSent"></p><input id="peCode" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="123456" aria-label="' + esc(T('Code')) + '">' +
        '<button class="peBtn" id="peCodeBtn">' + esc(T('Sign in')) + '</button>' +
        '<button class="peLink" id="peResend">' + esc(T('Send a new code')) + '</button><button class="peLink" id="peBack">' + esc(T('Use a different email')) + '</button>';
      el('peSent').textContent = T('Enter the 6-digit code we sent to {0}.', mailAddr);
      el('peCodeBtn').addEventListener('click', verifyCode);
      el('peCode').addEventListener('keydown', function (e) { if (e.key === 'Enter') verifyCode(); });
      el('peResend').addEventListener('click', sendCode);
      el('peBack').addEventListener('click', function () { msg(''); body('mail'); });
      el('peCode').focus();
    }
  }
  function fetchCfg() {
    call('GET', '/auth/config').then(function (r) {
      if (r.s !== 200) { cfg = null; msg(errText(r)); var g = el('peGoogle'); if (g) g.innerHTML = '<button class="peLink" id="peRetry">' + esc(T('Try again')) + '</button>'; var rb = el('peRetry'); if (rb) rb.addEventListener('click', function () { msg(''); fetchCfg(); }); return; }
      cfg = r.j; applyCfg();
    });
  }
  function applyCfg() {
    var note = el('peNote'), btn = el('peMailBtn'), g = el('peGoogle'); if (!btn) return;
    if (!cfg.email_enabled) { btn.disabled = true; if (note) note.textContent = T('Email sign-in is not available yet.'); }
    if (cfg.google_client_id) loadGis(cfg.google_client_id);
    else if (g) { g.innerHTML = '<span id="peNote">' + esc(T('Google sign-in is not available yet.')) + '</span>'; }
  }

  /* ---- Google Identity Services: the official script, only here ---- */
  function loadGis(clientId) {
    if (gisState === 'ready') return renderGoogle(clientId);
    if (gisState === 'loading') return;
    gisState = 'loading';
    var s = doc.createElement('script'); s.src = GIS_SRC; s.async = true; s.defer = true;
    s.onload = function () { gisState = 'ready'; renderGoogle(clientId); };
    s.onerror = function () { gisState = 'idle'; var g = el('peGoogle'); if (g) g.innerHTML = ''; msg(T('Could not load Google sign-in. You can use an email code instead.')); };
    doc.head.appendChild(s);
  }
  function renderGoogle(clientId) {
    var g = el('peGoogle'); if (!g || !root.google || !root.google.accounts || !root.google.accounts.id) return;
    try {
      root.google.accounts.id.initialize({ client_id: clientId, callback: onCredential, auto_select: false, cancel_on_tap_outside: false, itp_support: true });
      g.innerHTML = '';
      root.google.accounts.id.renderButton(g, { type: 'standard', theme: 'filled_black', size: 'large', shape: 'pill', text: 'signin_with', width: 280 });
      if (typeof root.google.accounts.id.prompt === 'function') root.google.accounts.id.prompt();   /* One Tap, when the browser offers it */
    } catch (_) { msg(T('Could not load Google sign-in. You can use an email code instead.')); }
  }
  function consent() { var m = el('peMkt'); return !!(m && m.checked); }
  function onCredential(resp) {
    if (!resp || !resp.credential || busy) return;
    ev('signin_google'); busy = true; msg(T('Signing in...'), true);
    call('POST', '/auth/google', { credential: resp.credential, age_confirmed: true, marketing_consent: consent() }).then(done('google'));
  }
  function sendCode() {
    if (busy) return;
    var m = el('peMail'); if (m) mailAddr = m.value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(mailAddr)) { msg(T('Enter a valid email address.')); return; }
    busy = true; msg(T('Sending...'), true);
    call('POST', '/auth/email/start', { email: mailAddr, age_confirmed: true, marketing_consent: consent() }).then(function (r) {
      busy = false;
      if (r.s === 200) { ev('signin_email_sent'); body('code'); msg(T('Code sent.'), true); } else msg(errText(r));
    });
  }
  function verifyCode() {
    if (busy) return;
    var c = (el('peCode').value || '').trim();
    if (!/^\d{6}$/.test(c)) { msg(T('That code is not right. Check it and try again.')); return; }
    busy = true; msg(T('Signing in...'), true);
    call('POST', '/auth/email/verify', { email: mailAddr, code: c }).then(done('email'));
  }
  function done(method) {
    return function (r) {
      busy = false;
      if (r.s === 200 && r.j.token) { save(r.j.token, r.j.expires_at); ev('signin_completed', method); flush(); finish(); }
      else msg(errText(r));
    };
  }
  /* A signed-in page reloads into its normal route (no gate, first-launch flow intact); the timer keeps a slow flush from blocking it. */
  function finish() { setTimeout(function () { try { loc.replace(loc.pathname + loc.search); } catch (_) { loc.reload(); } }, 60); }

  /* ---- Settings: Sign out ---- */
  function signOut() {
    var s = load(); clear(); ev('signout'); flush();
    var go = function () { try { loc.hash = 'menu'; } catch (_) { } loc.reload(); };
    if (!s) return go();
    var done1 = false, t = setTimeout(function () { if (!done1) { done1 = true; go(); } }, 2000);
    call('POST', '/auth/logout', {}, s.t, 2000).then(function () { if (!done1) { done1 = true; clearTimeout(t); go(); } });
  }
  function addSignOut() {
    var m = el('pmMain'); if (!m || el('pmSignOut') || !load()) return;
    var b = doc.createElement('button'); b.className = 'pmBtn'; b.id = 'pmSignOut'; b.textContent = T('Sign out');
    b.addEventListener('click', function () { if (!b.dataset.ask) { b.dataset.ask = 1; b.textContent = T('Sign out?'); return; } signOut(); });
    var anchor = el('pmLang'); m.insertBefore(b, anchor && anchor.parentNode === m ? anchor.nextSibling : null);
  }

  /* ---- background re-validation and the remote kill switch ---- */
  function validate() {
    var s = load(); if (!s) return;
    call('GET', '/me', null, s.t, 5000).then(function (r) {
      if (r.s === 200) { save(s.t, r.j.expires_at || (s.exp / 1000)); if (gateUp) release(); }
      else if (r.s === 401) { clear(); S = null; if (!gateUp) { pauseGame(); gateUp = true; cover(); render(); } else msg(''); }
      else if (gateUp) msg(T('You are offline. Connect to the internet to sign in again.'));
      /* any other answer (offline, 5xx): inside the 7 day grace the game just keeps going */
    });
  }
  function pauseGame() { try { if (typeof setPaused === 'function' && typeof started !== 'undefined' && started) setPaused(true); } catch (_) { } }
  function release() { gateUp = false; if (gate) { gate.remove(); gate = null; } try { doc.body.inert = false; } catch (_) { } finish(); }

  function ready() {
    addSignOut();
    if (root.PE_CFG && root.PE_CFG.onChange) root.PE_CFG.onChange(function () {
      if (gateUp && !flagOn()) { gateUp = false; if (gate) { gate.remove(); gate = null; } try { doc.body.inert = false; } catch (_) { } }   /* kill switch: let everyone in */
    });
    if (gateUp) { render(); if (S) { msg(T('Checking your sign-in...'), true); setTimeout(validate, 0); } }
    else setTimeout(validate, 1200);
    var pm = el('pmMain'); if (pm && root.MutationObserver) new MutationObserver(addSignOut).observe(pm, { childList: true });
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', ready); else ready();
  P.signOutButton = addSignOut;
})(window);
