/* Telemetry V2 (docs/TELEMETRY_V2.md): window.PE_V2. Deeper anonymous analytics on top of the PET pipeline, built for the free D1 tier.
   - Every event is a small enum or a bucket INDEX (an integer into a fixed bucket list): no email, no free text, no coordinates, no ids beyond the existing
     pe_iid install id (PET adds it). The table V2 below is identical to telemetry-worker/src/v2.js (tests/test_telemetry_v2.py asserts it).
   - Everything goes through PET.ev, so the "Share anonymous stats" toggle stops it all (PET.enabled() is checked on every send) and the stored-once flags
     are not used up while stats are off.
   - Cost control from the remote config (no release): telemetry_v2 (kill switch for v2) and telemetry_sample (percent of installs, by install id: the same
     slice of the id the Worker uses, so a sampled install is complete and an unsampled one sends NOTHING, v1 events included: PET.flush asks PE_V2.drop()).
   - Batching: a session is ONE d_sess at the moment the app goes to the background, perf is ONE d_perf a day, the 5-minute checkpoint is ONE d_snap.
     Milestones (m_*) are sent once per install (a localStorage guard; the Worker guards again).
   - Offline: events made while navigator.onLine is false wait in a buffer of at most BUF_MAX; beyond that they are DROPPED, not queued. A page life
     sends at most LIFE_MAX v2 events.
   - It only OBSERVES: wrappers call the original function first and ignore every error; nothing here changes how the game plays.
   Loaded right after retention.js, before the main game script (the hooks to game state install themselves once those objects exist). */
(function (root) {
  'use strict';
  var MODES = ['camp', 'skirm', 'world'], WHY = ['win', 'loss', 'resign', 'destroyed', 'stranded'];
  var V2 = {
    d_day:    { k: 'ctr', f: { lang: ['en', 'es', 'other'] } },
    d_sess:   { k: 'ctr', f: { dur: 6, bm: 2 } },
    d_perf:   { k: 'ctr', f: { p50: 4, p95: 4, lf: 4, mem: 2, ld: 4, af: 3, dc: 3, os: 11, sc: 4 } },
    d_snap:   { k: 'ctr', f: { mode: MODES, pop: 5, bld: 5, rs: 5, q: 2, rep: 2, atk: 2, map: 2, dip: 2, inp: ['ptr', 'key', 'both'], snd: ['on', 'off'] } },
    d_tutq:   { k: 'ctr', f: { step: 41 } },
    d_set:    { k: 'ctr', f: { s: ['sound', 'music', 'stats'], v: ['on', 'off'] } },
    d_end:    { k: 'ctr', f: { mode: MODES, why: WHY } },
    m_act:    { k: 'ms', f: { tt: 5 } },
    m_match:  { k: 'ms', f: { mode: ['camp', 'skirm', 'tut'], dur: 6 } },
    m_wtap:   { k: 'ms', f: {} },
    m_wciv:   { k: 'ms', f: { civ: 'civ' } },
    m_wstart: { k: 'ms', f: { civ: 'civ' } },
    m_5min:   { k: 'ms', f: { acts: 4 } },
    m_age:    { k: 'ms', key: 'age', f: { age: ['castle', 'imperial'], mins: 6 } },
    m_raidw:  { k: 'ms', f: { mins: 6 } },
    m_raido:  { k: 'ms', f: { out: ['repelled', 'partial', 'breached'], mins: 6 } },
    m_town:   { k: 'ms', key: 'st', f: { st: ['found', 'attacked', 'plundered', 'subjugated'], mins: 6 } },
    m_monk:   { k: 'ms', key: 'st', f: { st: ['monastery', 'monk'], mins: 6 } },
    m_army:   { k: 'ms', key: 'at', f: { at: ['10', '20', '40'], army: 6 } },
    m_defeat: { k: 'ms', f: { why: WHY, ses: 4 } }
  };
  var ARM_FLAGS = ['referral_ui', 'referral_promo_card', 'notify_prompt', 'push_ui', 'store_ui', 'updates_ui'];
  var MIN_FRAMES = 120, BUF_MAX = 30, LIFE_MAX = 150, DAY = 864e5;
  var CUT = { tt: [5, 15, 60, 180], dur: [30, 120, 300, 900, 1800], mins: [5, 10, 20, 40, 60], ft: [17, 25, 40], lf: [1, 6, 31], ld: [1, 3, 8], af: [1, 3],
    pop: [10, 20, 40, 80], bld: [5, 10, 20, 40], rs: [500, 1000, 3000, 10000], army: [1, 10, 25, 50, 100], ses: [2, 3, 5], acts: [1, 6, 21], sc: [360, 430, 700] };
  function bk(name, v) { var c = CUT[name], i = 0; v = +v || 0; while (i < c.length && v >= c[i]) i++; return i; }

  function L(f, d) { try { return f(root.localStorage); } catch (_) { return d; } }
  function lget(k) { return L(function (s) { return s.getItem(k); }, null); }
  function lset(k, v) { L(function (s) { s.setItem(k, String(v)); }); }
  function has() { return typeof PET !== 'undefined' && !!PET.has; }
  function flag(k) { return !!root.PE_CFG && PE_CFG.flag(k); }
  function num(k) { return root.PE_CFG ? PE_CFG.get(k) : 0; }
  /* top-level let/const of the game script, read by name (no eval: a TDZ or a missing name just gives undefined) */
  var GV = {
    started: function () { return started; }, over: function () { return over; }, paused: function () { return paused; }, T: function () { return T; }, time: function () { return time; },
    CAMP: function () { return CAMP; }, res: function () { return res; }, units: function () { return units; }, buildings: function () { return buildings; }, popOf: function () { return popOf; },
    muted: function () { return muted; }, musicOn: function () { return musicOn; }, LANG: function () { return LANG; }
  };
  function g(name) { try { return GV[name](); } catch (_) { return undefined; } }

  /* ---- sampling and the on/off decision ---- */
  function inSample(iid, pct) { return pct >= 100 ? true : pct <= 0 ? false : (parseInt(String(iid).slice(0, 4), 16) % 100) < pct; }
  function on() {
    try {
      if (!has() || !PET.enabled() || !flag('telemetry_v2')) return false;
      return inSample(lget('pe_iid') || '', num('telemetry_sample'));
    } catch (_) { return false; }
  }
  /* true when this install is outside telemetry_sample: PET.flush (index.html) then sends nothing at all, v1 events included */
  function drop() { try { return has() && !inSample(lget('pe_iid') || '', num('telemetry_sample')); } catch (_) { return false; } }
  function arm() { return ARM_FLAGS.map(function (f) { return flag(f) ? '1' : '0'; }).join(''); }

  /* ---- validation: the same rules as the Worker ---- */
  function fieldOk(s, v) { return typeof s === 'number' ? (v === (v | 0) && v >= 0 && v < s) : Array.isArray(s) ? typeof v === 'string' && s.indexOf(v) >= 0 : s === 'civ' ? typeof v === 'string' && /^[a-z]{3,4}$/.test(v) : false; }
  function clean(name, p) {
    var sp = V2[name]; if (!sp) return null; p = p || {}; var o = {};
    for (var f in sp.f) { if (!fieldOk(sp.f[f], p[f])) return null; o[f] = p[f]; }
    o.a = arm(); return o;
  }

  /* ---- sending ---- */
  var buf = [], life = 0, petEv = null;
  function send(name, o) { life++; try { (petEv || PET.ev).call(PET, name, o); return true; } catch (_) { return false; } }
  function ev(name, p) {
    if (!on() || life >= LIFE_MAX) return false;
    var o = clean(name, p); if (!o) return false;
    if (root.navigator && navigator.onLine === false) { if (buf.length >= BUF_MAX) return false; buf.push([name, o]); return true; }   /* offline: a short wait, then dropped */
    return send(name, o);
  }
  function drain() { var b = buf; buf = []; if (!on()) return; b.forEach(function (x) { if (life < LIFE_MAX) send(x[0], x[1]); }); }
  /* a milestone: once per install (key = name, or name.keyvalue). Not marked while stats are off or the install is outside the sample. */
  function once(name, p) {
    var sp = V2[name]; if (!sp || !on()) return false;
    var key = sp.key && p ? name + '.' + p[sp.key] : name;
    var m = L(function (s) { return JSON.parse(s.getItem('pe_v2_m') || '{}'); }, {}) || {};
    if (m[key]) return false;
    if (!ev(name, p)) return false;
    m[key] = 1; L(function (s) { s.setItem('pe_v2_m', JSON.stringify(m)); }); return true;
  }
  function did(key) { var m = L(function (s) { return JSON.parse(s.getItem('pe_v2_m') || '{}'); }, {}) || {}; return !!m[key]; }

  /* ---- what is running ---- */
  function worldOn() { var R = root.PE_ROAM; return !!(R && R.active && R.ready && !R.defeated); }
  function modeNow() { return root.PE_ROAM && PE_ROAM.active ? 'world' : g('CAMP') ? 'camp' : 'skirm'; }
  function playing() { return g('started') === true && g('over') !== true; }
  function tut() { var T = g('T'); return !!(T && T.on); }
  function gameT() { var t = g('time'); return typeof t === 'number' && isFinite(t) ? t : 0; }
  function mins() { return bk('mins', gameT() / 60); }
  function sessions() { return bk('ses', parseInt(lget('pe_ret_sess'), 10) || 1); }

  /* ---- per-match usage flags (the 5-minute snapshot) ---- */
  var U = { q: 0, rep: 0, atk: 0, map: 0, dip: 0, key: 0, ptr: 0, taps: 0 };
  function resetU() { U = { q: 0, rep: 0, atk: 0, map: 0, dip: 0, key: 0, ptr: 0, taps: 0 }; }
  function inp() { return U.key && U.ptr ? 'both' : U.key ? 'key' : 'ptr'; }
  function snapshot() {
    var res = g('res'), r0 = res && res[0] || {}, units = g('units'), blds = g('buildings'), popOf = g('popOf');
    var pop = 0, bld = 0;
    try { pop = typeof popOf === 'function' ? popOf(0) : (units || []).filter(function (u) { return u.team === 0 && !u.dead; }).length; } catch (_) { }
    try { bld = (blds || []).filter(function (b) { return b.team === 0 && !b.dead && b.done && !b.scenery; }).length; } catch (_) { }
    var muted = g('muted');
    ev('d_snap', { mode: modeNow(), pop: bk('pop', pop), bld: bk('bld', bld), rs: bk('rs', (r0.w | 0) + (r0.f | 0) + (r0.g | 0) + (r0.s | 0)),
      q: U.q, rep: U.rep, atk: U.atk, map: U.map, dip: U.dip, inp: inp(), snd: muted === true ? 'off' : 'on' });
  }

  /* ---- performance: frame times while a match is running ---- */
  var EDGE = [0, 8, 12, 17, 21, 25, 33, 40, 50, 100], bins = EDGE.map(function () { return 0; }), nfr = 0, nlong = 0, af = 0, mem = 0, lastF = 0;
  function frame(t) {
    try {
      if (lastF && !document.hidden && playing() && g('paused') !== true) {
        var dt = t - lastF;
        if (dt > 0 && dt < 1000) { var i = EDGE.length - 1; while (i > 0 && dt < EDGE[i]) i--; bins[i]++; nfr++; if (dt >= 50) nlong++; }
      }
      lastF = t;
    } catch (_) { }
    root.requestAnimationFrame(frame);
  }
  function pct(q) { var need = nfr * q, c = 0; for (var i = 0; i < bins.length; i++) { c += bins[i]; if (c >= need) return EDGE[i]; } return EDGE[EDGE.length - 1]; }
  function osBucket() {
    var ua = navigator.userAgent || '', m;
    if (/iPhone|iPad|iPod/.test(ua) || (root.webkit && root.webkit.messageHandlers && root.webkit.messageHandlers.oelog)) { m = /OS (\d+)[_.]/.exec(ua); var v = m ? +m[1] : 0; return !v ? 10 : v < 16 ? 0 : v === 16 ? 1 : v === 17 ? 2 : v === 18 ? 3 : 4; }
    if (/Android/i.test(ua)) { m = /Android (\d+)/.exec(ua); var a = m ? +m[1] : 0; return !a ? 10 : a < 10 ? 5 : a < 12 ? 6 : a < 14 ? 7 : 8; }
    return /Macintosh|Windows|Linux|CrOS/.test(ua) ? 9 : 10;
  }
  function loadSec() {
    try { var n = performance.getEntriesByType('navigation')[0]; if (n && n.loadEventEnd > 0) return n.loadEventEnd / 1000; var t = performance.timing; if (t && t.loadEventEnd) return (t.loadEventEnd - t.navigationStart) / 1000; } catch (_) { }
    return 0;
  }
  function perfOnce() {
    var today = new Date().toISOString().slice(0, 10);
    if (nfr < MIN_FRAMES || lget('pe_v2_perf') === today) return;
    var cores = navigator.hardwareConcurrency || 4;
    if (ev('d_perf', { p50: bk('ft', pct(0.5)), p95: bk('ft', pct(0.95)), lf: bk('lf', nlong), mem: mem ? 1 : 0, ld: bk('ld', loadSec()), af: bk('af', af),
      dc: cores <= 4 ? 0 : cores <= 6 ? 1 : 2, os: osBucket(), sc: bk('sc', Math.min(root.innerWidth || 0, root.innerHeight || 0)) })) lset('pe_v2_perf', today);
  }

  /* ---- sessions ---- */
  var vis0 = document.hidden ? 0 : performance.now();
  function hidden() {
    var now = performance.now(), dur = vis0 ? (now - vis0) / 1000 : 0; vis0 = 0;
    if (dur >= 2) ev('d_sess', { dur: bk('dur', dur), bm: playing() && !tut() ? 1 : 0 });
    if (tut()) { var T = g('T'); ev('d_tutq', { step: Math.max(0, Math.min(40, (T && T.i) | 0)) }); }
    try { perfOnce(); } catch (_) { }
  }
  function shown() { vis0 = performance.now(); }
  function dayOnce() {
    if (!on()) return;
    var today = new Date().toISOString().slice(0, 10);
    if (lget('pe_v2_day') === today) return;
    var l = g('LANG'); if (ev('d_day', { lang: l === 'es' ? 'es' : l === 'en' ? 'en' : 'other' })) lset('pe_v2_day', today);
  }

  /* ---- hooks into the game: observe only ---- */
  var done = {}, tries = 0, prevT = 0, mKey = '', plWorldSeen = {}, lastRaidN = -1, nextSlow = 0;
  function wrap(obj, name, after) {   /* once: call the original, then `after(args, result)`; every error is swallowed */
    var f = obj && obj[name]; if (typeof f !== 'function' || f._v2) return !!(f && f._v2);
    var w = function () { var r = f.apply(this, arguments); try { after(arguments, r); } catch (_) { } return r; }; w._v2 = 1; obj[name] = w; return true;
  }
  function hook() {
    var R = root.PE_ROAM, ok = true;
    if (!done.pet && has() && typeof PET.ev === 'function') {   /* the match results: first match (m_match) and how a match ended (d_end) */
      var p0 = PET.ev;
      petEv = p0;   /* sends go to the function that was PET.ev when we hooked: they must not re-enter the wrapper below */
      PET.ev = function (e, p) {
        p0.apply(PET, arguments);
        try {
          p = p || {};
          if (e === 'end') { var why = p.win ? 'win' : p.r ? 'resign' : 'loss'; ev('d_end', { mode: 'skirm', why: why }); once('m_match', { mode: 'skirm', dur: bk('dur', p.t) }); }
          else if (e === 'camp_end') { ev('d_end', { mode: 'camp', why: p.win ? 'win' : 'loss' }); once('m_match', { mode: 'camp', dur: bk('dur', p.t) }); }
          else if (e === 'tut_end') once('m_match', { mode: 'tut', dur: bk('dur', p.t) });
        } catch (_) { }
      };
      done.pet = 1;
    }
    if (!done.civ && root.PE_CIVPICK) done.civ = wrap(PE_CIVPICK, 'open', function () { once('m_wtap', {}); });
    if (!done.begin && R && typeof R.begin === 'function') done.begin = wrap(R, 'begin', function (a, r) {
      var o = a[0] || {}, civ = o.civ || lget('pe_civ') || '';
      once('m_wciv', { civ: String(civ) });
      Promise.resolve(r).then(function () { if (R.active && R.ready) once('m_wstart', { civ: String(o.civ || lget('pe_civ') || '') }); }, function () { });
    });
    if (!done.defeat && R && typeof R.defeat === 'function') {
      var d0 = R.defeat;
      if (!d0._v2) {
        R.defeat = function (why) {
          var fresh = R.active && !R.defeated, r = d0.apply(this, arguments);
          try { if (fresh && R.defeated) { var w = R.defeated === 'resigned' ? 'resign' : R.defeated === 'destroyed' ? 'destroyed' : R.defeated === 'stranded' ? 'stranded' : 'loss'; ev('d_end', { mode: 'world', why: w }); once('m_defeat', { why: w, ses: sessions() }); } } catch (_) { }
          return r;
        };
        R.defeat._v2 = 1;
      }
      done.defeat = 1;
    }
    if (!done.rt && typeof root.toggleRepeat === 'function') done.rt = wrap(root, 'toggleRepeat', function (a, r) { if (r) U.rep = 1; });
    if (!done.tq && typeof root.tryQueue === 'function') done.tq = wrap(root, 'tryQueue', function (a) { if (a[0] && a[0].team === 0) U.q = 1; });
    if (!done.atk && root.PE_ATTACK && typeof PE_ATTACK.go === 'function') done.atk = wrap(PE_ATTACK, 'go', function () { once('m_town', { st: 'attacked', mins: mins() }); });
    if (!done.rlm && root.PE_REALM && typeof PE_REALM.choose === 'function') done.rlm = wrap(PE_REALM, 'choose', function (a, r) {
      if (r) { var w = a[0] === 'plunder' ? 'plundered' : a[0] === 'subjugate' ? 'subjugated' : ''; if (w) once('m_town', { st: w, mins: mins() }); }
    });
    ok = done.pet && done.civ && done.begin && done.defeat && done.rt && done.tq && done.atk && done.rlm;
    return ok;
  }
  function onAge(e) {
    var d = e && e.detail; if (!d || d.team !== 0 || !root.PE_ROAM || !PE_ROAM.active) return;
    var a = d.age >= 4 ? 'imperial' : d.age >= 3 ? 'castle' : ''; if (a) once('m_age', { age: a, mins: mins() });
  }

  /* ---- the 1-second poll: checkpoints, usage flags, world milestones ---- */
  function tick() {
    if (document.hidden || !on()) return;
    try { if (tries < 90 && !hook()) tries++; } catch (_) { }   /* the game's modules load in turn: retry for a minute and a half, then stop */
    var t = gameT(), run = playing() && !tut(), mk = (modeNow()) + ':' + (run ? 1 : 0);
    if (!run) { prevT = t; mKey = ''; return; }
    if (mKey !== mk || t < prevT - 5) { resetU(); plWorldSeen = {}; mKey = mk; prevT = t; }   /* a new match (or world session) */
    var A = root.PE_ATTACK, D = root.PE_DIPLO, R = root.PE_ROAM;
    try { if (A && A.isOpen && A.isOpen()) U.atk = 1; if (D && D.isOpen && D.isOpen()) U.dip = 1; if (R && R.mapOpen) U.map = 1; } catch (_) { }
    if (prevT < 300 && t >= 300 && t < 330) {   /* the 5-minute checkpoint, seen live (a saved world resumed at 40 minutes does not count) */
      snapshot();
      if (modeNow() === 'world') once('m_5min', { acts: bk('acts', U.taps) });
    }
    if (modeNow() === 'world' && worldOn()) {
      [['10', 600], ['20', 1200], ['40', 2400]].forEach(function (m) {
        if (prevT < m[1] && t >= m[1] && t < m[1] + 30) { try { once('m_army', { at: m[0], army: bk('army', PE_ROAM.info().army | 0) }); } catch (_) { } }
      });
      var now = Date.now();
      if (now >= nextSlow) {   /* every 5 s: raids, towns, monks (cheap reads of public state) */
        nextSlow = now + 5000;
        try {
          var Rd = root.PE_RAID;
          if (Rd && Rd.history) {
            var h = Rd.history(), top = h.reduce(function (a, x) { return Math.max(a, x.n | 0); }, 0);
            if (lastRaidN < 0) lastRaidN = top;
            else if (top > lastRaidN) { var last = h.filter(function (x) { return x.n === top; })[0]; lastRaidN = top; if (last && ['repelled', 'partial', 'breached'].indexOf(last.out) >= 0) once('m_raido', { out: last.out, mins: mins() }); }
            if (Rd.act && Rd.act()) once('m_raidw', { mins: mins() });
          }
          if (!did('m_town.found') && root.PE_REALM && PE_REALM.active && PE_REALM.active() && root.PE_ATTACK) { var tg = PE_REALM.targets(PE_ATTACK.center()); if (tg && tg.length) once('m_town', { st: 'found', mins: mins() }); }
          var bl = g('buildings'), un = g('units');
          if (!did('m_monk.monastery') && bl && bl.some(function (b) { return b.team === 0 && b.type === 'monastery' && b.done && !b.dead && !b.scenery; })) once('m_monk', { st: 'monastery', mins: mins() });
          if (!did('m_monk.monk') && un && un.some(function (u) { return u.team === 0 && u.type === 'monk' && !u.dead; })) once('m_monk', { st: 'monk', mins: mins() });
        } catch (_) { }
      }
    }
    prevT = t;
  }

  /* ---- input, settings, errors ---- */
  function onPointer(e) {
    if (!has()) return;
    U.ptr = 1; if (gameT() < 300 && playing()) U.taps++;
    if (!did('m_act') && PET.day && PET.day() === 0) once('m_act', { tt: bk('tt', performance.now() / 1000) });
  }
  function onKey(e) {
    if (e && /^(Shift|Control|Alt|Meta)$/.test(e.key || '')) return;
    U.key = 1;
    if (!did('m_act') && PET.day && PET.day() === 0) once('m_act', { tt: bk('tt', performance.now() / 1000) });
  }
  function onClick(e) {
    var t = e.target && e.target.closest ? e.target.closest('#muteBtn,#pmMusic,#mmMusic,#pmTel') : null; if (!t) return;
    var id = t.id;
    setTimeout(function () {   /* after the game's own handler flipped the setting */
      try {
        if (id === 'muteBtn') ev('d_set', { s: 'sound', v: g('muted') === true ? 'off' : 'on' });
        else if (id === 'pmMusic' || id === 'mmMusic') ev('d_set', { s: 'music', v: g('musicOn') === false ? 'off' : 'on' });
        else if (id === 'pmTel' && has() && PET.enabled()) ev('d_set', { s: 'stats', v: 'on' });   /* turning stats OFF sends nothing, by design */
      } catch (_) { }
    }, 60);
  }

  function init() {
    if (!has()) return;
    document.addEventListener('visibilitychange', function () { if (document.hidden) hidden(); else shown(); });
    document.addEventListener('pointerdown', onPointer, true);
    document.addEventListener('keydown', onKey, true);
    document.addEventListener('click', onClick, true);
    root.addEventListener('online', drain);
    root.addEventListener('pe:age', onAge);
    root.addEventListener('pe:memwarn', function () { mem = 1; });
    root.addEventListener('webglcontextlost', function () { mem = 1; }, true);
    root.addEventListener('error', function (e) { var t = e && e.target; if (t && t !== root && /^(IMG|SCRIPT|LINK|AUDIO|VIDEO|SOURCE)$/.test(t.tagName || '')) af++; }, true);
    root.requestAnimationFrame(frame);
    setInterval(tick, 1000);
    setTimeout(function () { try { hook(); dayOnce(); } catch (_) { } }, 1600);   /* after PE_CFG had its moment: a cached telemetry flag is read synchronously, a fresh one lands by the next day */
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();

  root.PE_V2 = { frames: function () { return nfr; }, CUT: CUT, drop: drop, V2: V2, ARM_FLAGS: ARM_FLAGS, ev: ev, once: once, on: on, arm: arm, inSample: inSample, bk: bk, buffered: function () { return buf.length; }, drain: drain, hook: hook, snapshot: snapshot,
    BUF_MAX: BUF_MAX, LIFE_MAX: LIFE_MAX };
})(window);
