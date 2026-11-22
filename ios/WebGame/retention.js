/* Retention (plan phases 1 and 4): window.PE_RET.
   1. EVENTS: the one client-side table of the retention/referral telemetry events (the Worker's table is telemetry-worker/src/events.js,
      tests/test_telemetry_events.py asserts they are identical; docs/TELEMETRY_EVENTS.md explains each). Events go through PET.ev, so they follow
      the "Share anonymous stats" toggle, and carry only small enums/integers: no email, code, token or free text.
   2. Hooks on the existing PET.ev calls (first_launch, session_return, mode_selected, first match started/completed), so index.html needs no
      per-event edits.
   3. The Settings "Updates" card: game announcements by email (the existing /notify endpoint), a notifications toggle that stays HIDDEN until push
      exists, a "Rate Medieval Ages" link that opens the store page, the privacy link. No account, nothing shown on first launch.
   4. reviewAsk(): the guarded native rating request (natural moments only, rate limits and spacing respected, never mentions a reward).
   Loaded right after the PET block: it never blocks start, every part degrades to a no-op when PET, the DOM or a bridge is missing. */
(function (root) {
  'use strict';
  var ID = /^[a-z0-9_]{1,24}$/;
  var EVENTS = {
    first_launch:           { st: null, x: null, live: true },
    session_return:         { st: ['1', '2-3', '4-7', '8-30', '31+'], x: null, live: true },
    mode_selected:          { st: ['campaign', 'skirmish', 'world'], x: null, live: true },
    first_match_started:    { st: ['campaign', 'skirmish', 'tutorial'], x: null, live: true },
    first_match_completed:  { st: ['win', 'loss', 'resign'], x: ['campaign', 'skirmish'], live: true },
    review_prompt_shown:    { st: ['skirmish', 'campaign'], x: null, live: true },
    newsletter_subscribed:  { st: ['settings', 'menu'], x: null, live: true },
    push_permission:        { st: ['granted', 'declined'], x: null, live: false },
    referral_link_shared:   { st: ['share', 'copy'], x: null, live: false },
    referral_verified:      { st: null, x: null, live: false },
    dlc_reward_earned:      { st: ID, x: null, live: false },
    dlc_reward_redeemed:    { st: ID, x: null, live: false },
    promo_shown:            { st: ID, x: ['a', 'b'], live: false },
    promo_dismissed:        { st: ID, x: ['dismiss', 'invite'], live: false },
    invite_button_tapped:   { st: ['menu', 'settings', 'promo'], x: null, live: false }
  };
  var CONSENT_V = 'updates-v1';   /* the wording id stored with the email in D1 (consent_v); the text is CONSENT_TEXT below and in docs/RETENTION_PHASE1.md */
  var STORE_IOS = 'https://apps.apple.com/app/id6821430069?action=write-review';
  var STORE_ANDROID = 'https://play.google.com/store/apps/details?id=com.nathanaelguitar.medievalages';
  var DAY = 864e5;

  function L(f, d) { try { return f(root.localStorage); } catch (_) { return d; } }
  function getn(k) { return parseInt(L(function (s) { return s.getItem(k); }, ''), 10) || 0; }
  function set(k, v) { L(function (s) { s.setItem(k, String(v)); }); }
  function T(s, a) { try { return typeof root.tr === 'function' ? root.tr(s, a) : (a === undefined ? s : String(s).replace('{0}', a)); } catch (_) { return s; } }
  function $(id) { return document.getElementById(id); }
  function has() { return typeof PET !== 'undefined' && !!PET.has; }
  function flag(k) { return !!root.PE_CFG && PE_CFG.flag(k); }
  function num(k) { return root.PE_CFG ? PE_CFG.get(k) : 0; }
  function bridge(n) { return root.webkit && root.webkit.messageHandlers && root.webkit.messageHandlers[n]; }

  /* ---- events ---- */
  var petEv = null;   /* the real PET.ev, captured before the hook below wraps it */
  function okVal(rule, v) { return rule === null ? (v === undefined || v === '') : Array.isArray(rule) ? rule.indexOf(v) >= 0 : rule.test(String(v === undefined ? '' : v)); }
  function ev(name, p) {
    var spec = EVENTS[name]; p = p || {};
    if (!spec || !petEv || !okVal(spec.st, p.st) || !okVal(spec.x, p.x)) return false;
    var o = {};
    if (spec.st !== null) o.st = String(p.st);
    if (spec.x !== null) o.x = String(p.x);
    if (p.lv > 0) o.lv = Math.round(p.lv);
    if (p.t > 0) o.t = Math.round(p.t);
    petEv.call(PET, name, o);
    return true;
  }
  /* once per install, and only while stats are on (so an opted-out player's "first" is not used up unseen) */
  function once(key, name, p) {
    if (!has() || !PET.enabled() || L(function (s) { return s.getItem(key); }, '1') === '1') return;
    if (ev(name, p)) set(key, 1);
  }
  function bucket(d) { return d < 2 ? '1' : d < 4 ? '2-3' : d < 8 ? '4-7' : d < 31 ? '8-30' : '31+'; }

  /* the existing PET.ev calls tell us everything the funnel needs */
  function legacy(e, p) {
    if (e === 'menu') { if (p.st === 'camp') ev('mode_selected', { st: 'campaign' }); else if (p.st === 'skirmish') ev('mode_selected', { st: 'skirmish' }); }
    else if (e === 'camp_start') once('pe_ret_ms', 'first_match_started', { st: 'campaign' });
    else if (e === 'start') once('pe_ret_ms', 'first_match_started', { st: p.tut ? 'tutorial' : 'skirmish' });
    else if (e === 'camp_end') once('pe_ret_mc', 'first_match_completed', { st: p.win ? 'win' : 'loss', x: 'campaign', t: p.t });
    else if (e === 'end') once('pe_ret_mc', 'first_match_completed', { st: p.win ? 'win' : p.r ? 'resign' : 'loss', x: 'skirmish', t: p.t });
    else if (e === 'err') set('pe_ret_err', Date.now());
  }
  if (has() && typeof PET.ev === 'function') {
    petEv = PET.ev;
    PET.ev = function (e, p) { petEv.apply(PET, arguments); try { legacy(e, p || {}); } catch (_) { } };
    var notify0 = PET.notify;   /* a successful subscribe (from this card or the older "Coming soon" card) is an event; unsubscribing is not */
    PET.notify = function (email, on, o) {
      var r = notify0.apply(PET, arguments);
      return on ? r.then(function (v) { ev('newsletter_subscribed', { st: o && o.src === 'settings' ? 'settings' : 'menu' }); return v; }) : r;
    };
  }

  /* ---- sessions: first launch / return ---- */
  function launch() {
    var n = getn('pe_ret_sess') + 1; set('pe_ret_sess', n);
    if (!has()) return;
    var d = PET.day();
    if (L(function (s) { return s.getItem('pe_ret_fl'); }, '1') !== '1') {
      /* only a brand new install (day 0) reports first_launch; an upgrade from a build without this flag must not look new */
      if (d === 0) { if (PET.enabled() && ev('first_launch', {})) set('pe_ret_fl', 1); }
      else set('pe_ret_fl', 1);
    }
    if (d >= 1) {
      var today = new Date().toISOString().slice(0, 10);   /* one return event per calendar day */
      if (L(function (s) { return s.getItem('pe_ret_rd'); }, '') !== today && PET.enabled() && ev('session_return', { st: bucket(d) })) set('pe_ret_rd', today);
    }
  }

  /* ---- native review request (plan 4.2) ---- */
  /* A "natural moment" is the result card after a won skirmish (level 2+) or a won campaign battle (2nd win on). On top of that:
     enough history (launches or days), not while the feedback card is up, not soon after a crash, and our own spacing (a stored list of the
     times we asked; Apple shows at most three a year, Play's quota is undisclosed). The native side still allows one request per app version.
     The spacing/history/crash numbers come from remote config and default to OFF (0), so the original v1.1 triggers fire unchanged; only the 3-a-year cap
     (Apple's own limit), the feedback-card check and the native once-per-version guard always apply.
     No sentiment test, no reward, no button anywhere calls this: it only runs from the end-of-battle hooks in index.html. The feedback card's PRIVATE star
     rating is never read here: it does not gate, route or condition this request. */
  function stamps() { return (L(function (s) { return JSON.parse(s.getItem('pe_review_ts') || '[]'); }, []) || []).filter(function (t) { return +t > 0; }); }
  function reviewOk() {
    if (!bridge('requestReview') || !flag('review_prompt')) return false;
    var now = Date.now(), first = getn('pe_first');
    var days = first ? Math.floor((now - first) / DAY) : 0;
    if (getn('pe_ret_sess') < num('review_min_sessions') && days < num('review_min_days')) return false;
    var fb = $('fbOv'); if (fb && fb.style.display === 'flex') return false;
    if (num('review_crash_days') && now - getn('pe_ret_err') < num('review_crash_days') * DAY) return false;
    var s = stamps().filter(function (t) { return now - t < 365 * DAY; });
    if (s.length >= num('review_max_per_year')) return false;
    if (s.length && now - Math.max.apply(null, s) < num('review_min_gap_days') * DAY) return false;
    return true;
  }
  /* kind: 'skirmish' | 'campaign'. Returns true when a request is scheduled (the caller then skips the feedback card for this result). */
  function reviewAsk(kind, delay, arg) {
    if (!reviewOk()) return false;
    setTimeout(function () {
      var end = $('endOv'), h = bridge('requestReview');
      if (!h || !end || end.style.display !== 'flex' || !reviewOk()) return;
      var s = stamps().filter(function (t) { return Date.now() - t < 365 * DAY; }); s.push(Date.now());
      L(function (st) { st.setItem('pe_review_ts', JSON.stringify(s.slice(-10))); });
      try { h.postMessage(arg || 0); } catch (_) { return; }
      ev('review_prompt_shown', { st: kind });   /* "requested": neither platform says whether the card was actually displayed */
    }, delay || 1500);
    return true;
  }
  function rateUrl() { return !bridge('openURL') ? '' : /Android/i.test(navigator.userAgent) ? STORE_ANDROID : STORE_IOS; }
  function openURL(u) { var h = bridge('openURL'); if (h) { try { h.postMessage(u); } catch (_) { } return true; } try { root.open(u, '_blank', 'noopener'); } catch (_) { } return false; }

  /* ---- Settings: "Updates" card ---- */
  var CONSENT_TEXT = 'I am 13 or older and agree to get these emails. I can unsubscribe here at any time.';
  var CSS = '#updOv{position:fixed;inset:0;z-index:61;display:none;align-items:center;justify-content:center;background:rgba(6,10,5,.6)}' +
    '#updCard{width:min(420px,92vw);max-height:94vh;overflow:auto;padding:14px 16px 12px;border-radius:14px;background:rgba(14,18,11,.97);border:1px solid rgba(255,255,255,.18);box-shadow:0 10px 30px rgba(0,0,0,.6);color:#efe8d6;text-align:center;font-family:inherit}' +
    '#updCard h3{margin:10px 0 2px;font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:#e3c27a}' +
    '#updCard p{margin:4px 0 8px;font-size:13px;color:#d9d1bd;line-height:1.35}' +
    '#updMail{box-sizing:border-box;width:100%;padding:10px;border-radius:8px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.07);color:#efe8d6;font:16px inherit;font-family:inherit}' +
    '#updConsent{display:flex;gap:8px;align-items:center;margin:8px 0 2px;font-size:13px;text-align:left;color:#d9d1bd}' +
    '#updErr{color:#e9a08a!important}#updOk2{color:#b9d9a0!important}' +
    '#updCard .howLink{margin:6px 8px 0}#updCard .pmBtn[hidden],#updCard [hidden]{display:none}' +
    '#updCard hr{border:0;border-top:1px solid rgba(255,255,255,.12);margin:10px 0 2px}' +
    '@media (max-height:520px){#updCard{padding:8px 12px}#updCard p{margin:2px 0 4px;font-size:12px}#updCard h3{margin:6px 0 0}}';
  function build() {
    if ($('updOv')) return;
    var st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);
    var ov = document.createElement('div'); ov.id = 'updOv';
    ov.innerHTML = '<div id="updCard" role="dialog" aria-label="Updates"><div class="pmTitle" data-t="Updates"></div>' +
      '<h3 data-t="Game announcements"></h3>' +
      '<p data-t="Optional. We email you when something big arrives: a new civilization, a new campaign or multiplayer. No account needed."></p>' +
      '<div id="updForm"><input id="updMail" type="email" inputmode="email" autocomplete="email" maxlength="120" placeholder="you@example.com">' +
      '<label id="updConsent"><input type="checkbox" id="updOk"><span data-t="' + CONSENT_TEXT + '"></span></label>' +
      '<button class="pmBtn" id="updSub" data-t="Subscribe"></button></div>' +
      '<p id="updOk2" hidden></p><p id="updErr" hidden></p>' +
      '<button class="howLink" id="updUns" data-t="Unsubscribe"></button>' +
      '<div id="updPushRow" hidden><hr><h3 data-t="Notifications"></h3><button class="pmBtn" id="updPush"></button></div>' +
      '<div id="updRateRow" hidden><hr><button class="pmBtn" id="updRate" data-t="Rate Medieval Ages"></button></div>' +
      '<hr><button class="howLink" id="updPriv" data-t="Privacy Policy"></button>' +
      '<button class="pmBtn" id="updDone" data-t="Done"></button></div>';
    ov.querySelectorAll('[data-t]').forEach(function (n) { n.textContent = T(n.getAttribute('data-t')); });
    document.body.appendChild(ov);
    ov.addEventListener('click', function (e) { if (e.target === ov) close(); });
    $('updDone').addEventListener('click', close);
    $('updSub').addEventListener('click', subscribe);
    $('updUns').addEventListener('click', unsubscribe);
    $('updPriv').addEventListener('click', function () { openURL('https://medieval-ages.pages.dev/privacy'); });
    $('updRate').addEventListener('click', function () { var u = rateUrl(); if (u) openURL(u); });   /* the store page, never the in-app review API */
    $('updPush').addEventListener('click', pushToggle);
  }
  var src = 'settings';
  function say(t, good) {
    var e = $('updErr'), g = $('updOk2');
    e.hidden = !(t && !good); g.hidden = !(t && good); (good ? g : e).textContent = t || '';
  }
  function validMail(v) { return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v); }
  function subscribed() { return L(function (s) { return s.getItem('pe_notify'); }, '') === '1'; }
  function storedMail() { return L(function (s) { return s.getItem('pe_notify_mail'); }, '') || ''; }
  function sync() {
    var pb = $('pmUpd'), mb = $('mmUpd'), show = has() && flag('updates_ui');   /* the entry points first: the card itself is built on first open */
    if (pb) pb.hidden = !show; if (mb) mb.hidden = !show;
    if (!$('updOv')) return;
    var on = subscribed(), m = storedMail();
    $('updForm').hidden = on;
    if (on) say(m ? T('Subscribed as {0}', m) : T('Subscribed.'), true);
    $('updUns').textContent = T(on ? 'Unsubscribe' : 'Unsubscribe an email address');
    $('updRateRow').hidden = !rateUrl();
    $('updPushRow').hidden = !pushAvailable();
    $('updPush').textContent = T(L(function (s) { return s.getItem('pe_push_on'); }, '') === '1' ? 'Notifications: On' : 'Notifications: Off');
  }
  function open(from) {
    build(); src = from === 'menu' ? 'menu' : 'settings'; say(''); $('updOk').checked = false; sync();
    $('updOv').style.display = 'flex';
  }
  function close() { var o = $('updOv'); if (o) o.style.display = 'none'; }
  function subscribe() {
    var v = $('updMail').value.trim().toLowerCase();
    if (!validMail(v)) { say(T('Please enter a valid email.')); return; }
    if (!$('updOk').checked) { say(T('Tick the box to confirm.')); return; }
    $('updSub').disabled = true;
    PET.notify(v, 1, { consent: CONSENT_V, src: src }).then(function () {
      L(function (s) { s.setItem('pe_notify', '1'); s.setItem('pe_notify_mail', v); }); $('updSub').disabled = false; sync();
    }).catch(function () { $('updSub').disabled = false; say(T('Could not send. Check your connection and try again.')); });
  }
  function unsubscribe() {
    var v = subscribed() && storedMail() ? storedMail() : $('updMail').value.trim().toLowerCase();
    if (!validMail(v)) { say(T('To unsubscribe, type your email above and press Unsubscribe.')); $('updForm').hidden = false; return; }
    PET.notify(v, 0, { src: src }).then(function () {
      L(function (s) { s.removeItem('pe_notify'); s.removeItem('pe_notify_mail'); }); sync(); say(T('Removed.'), true);
    }).catch(function () { say(T('Could not send. Try again.')); });
  }
  /* Notifications toggle: a real control only when push can exist (flag on AND the native pushRegister bridge present); hidden otherwise.
     The native side answers with PE_RET.pushResult('granted'|'declined') (phase 3). */
  function pushAvailable() { return flag('push_ui') && !!bridge('pushRegister'); }
  function pushToggle() {
    var h = bridge('pushRegister'); if (!h || !flag('push_ui')) return;
    var on = L(function (s) { return s.getItem('pe_push_on'); }, '') !== '1';
    try { h.postMessage(on ? 'on' : 'off'); } catch (_) { return; }
    if (!on) { set('pe_push_on', 0); sync(); }
  }
  function pushResult(state) {
    if (state !== 'granted' && state !== 'declined') return;
    set('pe_push_on', state === 'granted' ? 1 : 0); ev('push_permission', { st: state }); sync();
  }

  function mount() {
    if (!has()) return;
    var mm = document.querySelector('#mainMenu .mmLinks'), pm = $('pmFb');
    if (mm && !$('mmUpd')) { var b = document.createElement('button'); b.className = 'howLink'; b.id = 'mmUpd'; b.hidden = true; b.textContent = T('Updates'); b.addEventListener('click', function () { if (typeof root.sfx === 'function') try { root.sfx('sel'); } catch (_) { } open('menu'); }); mm.insertBefore(b, mm.firstChild); }
    if (pm && !$('pmUpd')) { var c = document.createElement('button'); c.className = 'pmBtn'; c.id = 'pmUpd'; c.hidden = true; c.textContent = T('Updates'); c.addEventListener('click', function () { open('settings'); }); pm.parentNode.insertBefore(c, pm); }
    sync();
  }

  /* ---- start ---- */
  function init() {
    try { launch(); } catch (_) { }
    try { mount(); } catch (_) { }
    try { if (root.PE_CFG) PE_CFG.onChange(sync); } catch (_) { }
    try {   /* the open world: PE_ROAM.begin is called from the main-menu / map button; the first call of a visit is the mode choice */
      var R = root.PE_ROAM;
      if (R && typeof R.begin === 'function' && has()) {
        var b0 = R.begin;
        R.begin = function () { if (!R.active && !R.starting) ev('mode_selected', { st: 'world' }); return b0.apply(this, arguments); };
      }
    } catch (_) { }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();

  root.PE_RET = { EVENTS: EVENTS, ev: ev, reviewAsk: reviewAsk, reviewOk: reviewOk, rateUrl: rateUrl, open: open, close: close, pushResult: pushResult,
    CONSENT_V: CONSENT_V, CONSENT_TEXT: CONSENT_TEXT, bucket: bucket };
})(window);
