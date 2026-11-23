/* Medieval Ages: HIDDEN LOCAL RATING, Phase 0 of docs/RATING_SYSTEM.md ("mmr_local").
 * A Glicko-2 rating (rating.js, PE_RATING) of the player against the single-player world's enemies. It is OFFLINE ONLY: nothing is sent anywhere, there is no telemetry event, no
 * endpoint, no account. It feeds three things: (1) the adaptive difficulty (enemyage.js: the first multiplier of a new world starts near the level the rating suggests, and the rating is one
 * more skill signal), (2) ONE small suggestion line ("You have been winning easily: try Hard?") on the kingdom picker and in Settings, (3) a rank line in Settings with a "Reset rating" button.
 * Rated events (roam world only): a raid on your village (hooked in raid.js finish), a camp cleared and a town captured (roamenc.js / realm.js), a camp or town fight LOST (every man you sent
 * is dead: the engagement tracker below). Not rated: sessions with a dev switch (?cheat, ?spawn=, ?spawnfoe=, #sandbox: docs/DEV_SWITCHES.md; latched at load), any session while the
 * remote key rating_local is off, the village / battle instances, skirmish, campaign, tutorial. One event moves the rating at most PE_RATING.maxStep(rd) points (20 to 40); a camp or town
 * beaten again within a week counts 1/2, 1/4, then nothing (doc 2.2). The rating is stored in localStorage pe_mmr_local (survives a new world, like pe_diff) and mirrored in the roam sidecar
 * `mm` (a reset is an epoch: the newer epoch wins, then the newer stamp). Storage is validated on read.
 * API  PE_RATING_LOCAL.on() blocked() state() tier() confident() signal(level) suggestion() dismiss() reset() raid(h, o) fight(kind, id, won, info) tick() exportState() restore(o) onChange(fn) html() */
(function (root) {
  'use strict';
  var R = root.PE_RATING; if (!R) return;
  var X = {}, KEY = 'pe_mmr_local', DAY = 864e5, subs = [];
  var K = { lootRef: 200,                       /* gold per raid tier that counts as a full-margin partial (doc 2.2 margin m for a raid) */
    repW: [1, 0.5, 0.25], repDays: 7,           /* the n-th rated result against the same camp / town within a week (doc 2.2): 1, 1/2, 1/4, then 0 */
    histMax: 12, repMax: 40, ownMin: 3, nearTiles: 9, awayTiles: 16, tickMs: 1000 };
  X.K = K;
  var DEV = false;
  try { var q = (root.location && (root.location.search + root.location.hash)) || ''; DEV = /[?&#](cheat\b|spawn=|spawnfoe=|spawnn=|sandbox\b)/.test(q); } catch (_) {}   /* latched once: the same switches as the index.html guard, plus #sandbox */
  var taint = DEV;
  X.blocked = function () { return taint; };
  X.taint = function () { taint = true; };      /* a dev tool that changes the game on purpose can latch the session as unrated */
  function ls(f) { try { return f(root.localStorage); } catch (_) { return null; } }
  function cfgOn() { var v; try { if (root.PE_CFG) v = root.PE_CFG.get('rating_local'); } catch (_) {} return typeof v === 'boolean' ? v : true; }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function n(v, d) { return typeof v === 'number' && isFinite(v) ? v : d; }
  function fresh(ep) { return { v: 1, ep: ep || 0, st: 0, r: R.C.centre, rd: R.C.rd0, vol: R.C.vol0, n: 0, w: 0, t: 0, hist: [], rep: {}, run: 0, rlv: '', dis: null, num: false, seeded: false }; }
  function clean(o) {   /* validate and clamp whatever came out of storage / a sidecar: a bad value never throws and never leaves the legal range */
    var s = fresh(); if (!o || typeof o !== 'object' || o.v !== 1) return null;
    s.ep = Math.max(0, n(o.ep, 0)); s.st = Math.max(0, n(o.st, 0)); s.r = clamp(n(o.r, s.r), R.C.floor, 5000); s.rd = clamp(n(o.rd, s.rd), R.C.rdMin, R.C.rdMax); s.vol = clamp(n(o.vol, s.vol), 0.01, 0.2);
    s.n = Math.max(0, Math.min(1e6, n(o.n, 0) | 0)); s.w = clamp(n(o.w, 0) | 0, 0, s.n); s.t = Math.max(0, n(o.t, 0)); s.run = clamp(n(o.run, 0) | 0, 0, 1000);
    s.rlv = R.SUGGEST.order.indexOf(o.rlv) >= 0 ? o.rlv : ''; s.num = o.num === true; s.seeded = o.seeded === true;
    s.hist = Array.isArray(o.hist) ? o.hist.filter(function (h) { return Array.isArray(h) && h.length >= 4; }).slice(-K.histMax).map(function (h) { return [n(h[0], 0), String(h[1]).slice(0, 8), n(h[2], 0), n(h[3], 0), n(h[4], 0)]; }) : [];
    if (o.rep && typeof o.rep === 'object') Object.keys(o.rep).slice(0, K.repMax).forEach(function (k) { var e = o.rep[k]; if (Array.isArray(e) && n(e[0], 0) > 0) s.rep[String(k).slice(0, 60)] = [e[0] | 0, n(e[1], 0)]; });
    if (o.dis && typeof o.dis === 'object' && R.SUGGEST.order.indexOf(o.dis.to) >= 0) s.dis = { to: o.dis.to, r: n(o.dis.r, s.r) };
    return s;
  }
  var S = (function () {
    var s = clean(ls(function (L) { return JSON.parse(L.getItem(KEY) || 'null'); })), now = Date.now();
    if (!s) s = fresh(0);   /* never reset: epoch 0, stamp 0 (a sidecar with any history is newer) */
    if (s.t && now > s.t) { var per = Math.floor((now - s.t) / (R.C.periodDays * DAY)); if (per > 0) { var p = R.inactive(s, per); s.rd = clamp(p.rd, R.C.rdMin, R.C.rdMax); s.t = s.t + per * R.C.periodDays * DAY; } }   /* inactivity: RD grows by the weeks missed */
    return s;
  })();
  function fire() { subs.slice().forEach(function (f) { try { f(); } catch (_) {} }); }
  function save(touch) {
    if (touch !== false) S.st = Date.now();
    ls(function (L) { L.setItem(KEY, JSON.stringify(X.exportState())); });
  }
  X.onChange = function (f) { if (typeof f === 'function') subs.push(f); };
  X.state = function () { return JSON.parse(JSON.stringify(S)); };
  X.exportState = function () { return { v: 1, ep: S.ep, st: S.st, r: Math.round(S.r * 100) / 100, rd: Math.round(S.rd * 100) / 100, vol: Math.round(S.vol * 1e5) / 1e5, n: S.n, w: S.w, t: S.t, hist: S.hist.slice(-K.histMax), rep: S.rep, run: S.run, rlv: S.rlv, dis: S.dis, num: S.num, seeded: S.seeded }; };
  X.restore = function (o) {   /* the roam sidecar: take it only when it is newer (a later epoch = a reset since; then a later stamp); an old save has none */
    var c = clean(o); if (!c) return false;
    if (c.ep > S.ep || (c.ep === S.ep && c.st > S.st)) { S = c; save(false); fire(); return true; }
    return false;
  };
  function level() { try { return root.PE_ENEMY ? root.PE_ENEMY.levelKey() : 'medium'; } catch (_) { return 'medium'; } }
  function inWorld() { try { var r = root.PE_ROAM; return !!(r && r.active && r.ready && !r.demo && !r.defeated); } catch (_) { return false; } }
  X.on = function () { return cfgOn() && !taint && inWorld(); };     /* may an event change the rating right now */
  X.enabled = function () { return cfgOn(); };                        /* kill switch only: the UI and the adaptive reading */
  X.confident = function () { return cfgOn() && S.n >= R.SUGGEST.minEvents && S.rd <= R.SUGGEST.maxRd; };
  X.signal = function (lv) { return X.confident() ? R.skillSignal(S.r, lv || level()) : null; };
  X.tier = function () { var t = R.tierOf(S.r, S.rd); t.r = Math.round(S.r); t.rd = Math.round(S.rd); t.n = S.n; return t; };

  /* ---------------------------------------------------------------- one rated event */
  function oppFor(kind, tier, rank) {
    var E = root.PE_ENEMY, age = 2, mul = 1; tier = clamp(Math.round(n(tier, 2)), 1, 4);
    try { if (E) { age = kind === 'raid' ? E.effAge(tier, undefined, undefined, true) : E.effAge(tier, undefined, rank); mul = E.mulG(); } } catch (_) {}
    return R.oppRating({ tier: tier, age: age, level: level(), mul: mul, kind: kind });
  }
  function repWeight(kind, id, ms) {   /* per-opponent diminishing returns; returns the weight and records the result */
    if (id === undefined || id === null || id === '') return 1;
    var k = kind + ':' + id, e = S.rep[k], c = 0;
    if (e && ms - e[1] < K.repDays * DAY) c = e[0];
    var w = c < K.repW.length ? K.repW[c] : 0;
    S.rep[k] = [c + 1, c ? e[1] : ms];
    var ks = Object.keys(S.rep); if (ks.length > K.repMax) ks.sort(function (a, b) { return S.rep[a][1] - S.rep[b][1]; }).slice(0, ks.length - K.repMax).forEach(function (x) { delete S.rep[x]; });
    return w;
  }
  function apply(kind, id, s, opp, extra) {
    if (!X.on()) return null;
    var ms = Date.now(), w = repWeight(kind, id, ms); if (w <= 0) { save(); return { skipped: true, w: 0 }; }
    var out = R.step({ r: S.r, rd: S.rd, vol: S.vol }, [{ r: opp.r, rd: opp.rd, s: s, w: w }]);
    S.r = out.r; S.rd = out.rd; S.vol = out.vol; S.n++; if (s > 0.5) S.w++; S.t = ms;
    S.hist.push([Math.round(ms / 1000), kind, Math.round(opp.r), Math.round(s * 100) / 100, Math.round(out.d * 10) / 10]); if (S.hist.length > K.histMax) S.hist.shift();
    var lv = level(), sg = S.n >= R.SUGGEST.minEvents && S.rd <= R.SUGGEST.maxRd ? R.suggestFor(lv, S.r) : null;
    if (S.rlv !== lv) { S.rlv = lv; S.run = 0; }
    S.run = sg ? S.run + 1 : 0;
    save(); fire();
    return { d: out.d, r: S.r, rd: S.rd, s: s, w: w, opp: opp.r, kind: kind };
  }
  /* a raid on your village (raid.js finish): h = the history entry {n, tier, out, gold, bounty ...}; o = the resolver's answer. Defender's score: repelled 1, breached 0, partial 0.5 - 0.3 m. */
  X.raid = function (h, o) {
    try {
      if (!h || !X.on()) return null;
      var m = clamp(n(h.gold, 0) / (K.lootRef * Math.max(1, n(h.tier, 1))), 0, 1), s = R.defenceScore(h.out, m);
      return apply('raid', null, s, oppFor('raid', h.tier), null);
    } catch (_) { return null; }
  };
  /* a camp / town fight: kind 'camp' | 'town'; won true (cleared / captured) or false (every man sent died). info = { tier, rank, m } with m = the margin when known */
  X.fight = function (kind, id, won, info) {
    try {
      if (!X.on()) return null; info = info || {};
      var m = typeof info.m === 'number' ? info.m : won ? ownMargin(kind, id) : 0;
      return apply(kind, id, R.fightScore(!!won, m), oppFor(kind, info.tier, info.rank), info);
    } catch (_) { return null; }
  };

  /* ---------------------------------------------------------------- the engagement tracker (losses; the margin of a win) */
  var eng = {};
  function eachUnit(fn) { try { units.forEach(fn); } catch (_) {} }
  function ownMargin(kind, id) {   /* share of the men you sent that are still standing when the fight is won (0.5 when the fight was not watched) */
    var e = eng[(kind === 'town' ? 'g:' : 'e:') + id]; if (!e || !e.own.length) return 0.5;
    var alive = 0; e.own.forEach(function (u) { if (!u.dead) alive++; }); return clamp(alive / e.own.length, 0, 1);
  }
  function lookup(key) {   /* tier / rank of the camp or town behind a group key */
    try {
      var id = key.slice(2);
      if (key[0] === 'e' && root.PE_RENC) { var l = root.PE_RENC.list('bandits'); for (var i = 0; i < l.length; i++) if (l[i].id === id) return { kind: 'camp', tier: l[i].tier }; return { kind: 'camp', tier: 2 }; }
      if (root.PE_REALM) { var ts = root.PE_REALM.towns(); for (var j = 0; j < ts.length; j++) if (ts[j].id === id) return { kind: 'town', tier: ts[j].tier, rank: ts[j].rank }; }
    } catch (_) {}
    return { kind: key[0] === 'e' ? 'camp' : 'town', tier: 2 };
  }
  X.tick = function () {
    if (!X.on() || typeof units === 'undefined') { eng = {}; return; }
    var groups = {}, army = [];
    eachUnit(function (u) {
      if (u.dead) return;
      if (u.team === 1) { var k = u.enc ? 'e:' + u.enc : u.gar ? 'g:' + u.gar : null; if (k) { var g = groups[k] || (groups[k] = { n: 0, x: 0, y: 0 }); g.n++; g.x += u.x; g.y += u.y; } }
      else if (u.team === 0 && u.type !== 'vill' && !u.garrisoned) army.push(u);
    });
    var nr2 = K.nearTiles * K.nearTiles, ar2 = K.awayTiles * K.awayTiles;
    Object.keys(groups).forEach(function (k) {
      var g = groups[k]; g.x /= g.n; g.y /= g.n;
      var near = army.filter(function (u) { var dx = u.x - g.x, dy = u.y - g.y; return dx * dx + dy * dy <= nr2; }), e = eng[k];
      if (near.length >= K.ownMin) {
        if (!e) e = eng[k] = { own: [], n0: g.n };
        near.forEach(function (u) { if (e.own.indexOf(u) < 0 && e.own.length < 80) e.own.push(u); });
        e.n0 = Math.max(e.n0, g.n);
      }
    });
    Object.keys(eng).forEach(function (k) {
      var e = eng[k], g = groups[k];
      if (!g) { e.gone = e.gone || Date.now(); if (Date.now() - e.gone > 5000) delete eng[k]; return; }   /* the camp is gone: cleared (roamenc / realm report the win, reading the margin from here) or despawned */
      var alive = e.own.filter(function (u) { return !u.dead; });
      if (e.own.length >= K.ownMin && !alive.length) {                         /* every man sent is dead and the enemy still stands: a lost fight */
        var info = lookup(k); info.m = clamp(1 - g.n / Math.max(1, e.n0), 0, 1);
        delete eng[k]; X.fight(info.kind, k.slice(2), false, info); return;
      }
      var away = alive.every(function (u) { var dx = u.x - g.x, dy = u.y - g.y; return dx * dx + dy * dy > ar2; });
      if (away) delete eng[k];                                                  /* walked away: no result */
    });
  };
  X._eng = function () { return eng; };

  /* ---------------------------------------------------------------- suggestion and reset */
  X.suggestion = function () {
    if (!cfgOn() || S.run < R.SUGGEST.streak || S.n < R.SUGGEST.minEvents || S.rd > R.SUGGEST.maxRd) return null;
    var lv = level(); if (S.rlv !== lv) return null;
    var to = R.suggestFor(lv, S.r); if (!to) return null;
    if (S.dis && S.dis.to === to) { var up = R.SUGGEST.order.indexOf(to) > R.SUGGEST.order.indexOf(lv); if (up ? S.r < S.dis.r + R.SUGGEST.redo : S.r > S.dis.r - R.SUGGEST.redo) return null; }   /* dismissed: only again when the rating moved `redo` further */
    return { to: to, from: lv, up: R.SUGGEST.order.indexOf(to) > R.SUGGEST.order.indexOf(lv) };
  };
  X.dismiss = function () { var s = X.suggestion(); if (!s) return false; S.dis = { to: s.to, r: S.r }; S.run = 0; save(); fire(); return true; };
  X.reset = function () { var ep = Date.now(); S = fresh(ep); S.st = ep; save(false); eng = {}; fire(); return true; };   /* a new epoch: an older sidecar can never bring the old rating back */
  X.showNumber = function (b) { S.num = !!b; save(); fire(); };
  if (root.PE_ENEMY && root.PE_ENEMY.onChange) root.PE_ENEMY.onChange(function () { var lv = level(); if (S.rlv !== lv) { S.rlv = lv; S.run = 0; save(false); } });

  /* ---------------------------------------------------------------- the Settings rank line */
  var doc = root.document, armed = false;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function css() {
    if (!doc || doc.getElementById('rtCss')) return; var st = doc.createElement('style'); st.id = 'rtCss';
    st.textContent = '#pmRating{margin:2px 0 6px;text-align:center;color:#efe8d6;font-family:inherit}.rtLine{font-size:13px;color:#d9d1bd}.rtName{color:#ecd29a;font-weight:700}.rtNew{color:#cfc7b2;font-style:italic}' +
      '.rtBtn{margin:4px 4px 0;padding:3px 9px;border-radius:8px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.07);color:#d9d1bd;font-size:11px;font-family:inherit;cursor:pointer;touch-action:manipulation}';
    doc.head.appendChild(st);
  }
  X.html = function () {
    if (!cfgOn()) return '';
    var t = X.tier(), name = t.provisional ? '<span class="rtNew">' + esc(T('New player')) + '</span>' : '<span class="rtName">' + esc(T(t.name)) + (t.sub ? ' ' + t.sub : '') + '</span>';
    return '<div class="rtLine">' + esc(T('Rank')) + ': ' + name + (S.num && !t.provisional ? ' <span>(' + t.r + ')</span>' : '') + '</div>' +
      '<div>' + (t.provisional ? '' : '<button type="button" class="rtBtn" data-rt="num">' + esc(T(S.num ? 'Hide my rating' : 'Show my rating')) + '</button>') +
      '<button type="button" class="rtBtn" data-rt="reset">' + esc(armed ? T('Tap again to reset') : T('Reset rating')) + '</button></div>';
  };
  var el = null;
  function render() {
    if (!el) return; var show = cfgOn() && !!(root.PE_ROAM && root.PE_ROAM.active);
    el.style.display = show ? '' : 'none'; el.innerHTML = show ? X.html() : '';
  }
  function boot() {
    el = doc && doc.getElementById('pmRating'); if (!el) return; css();
    el.addEventListener('click', function (ev) {
      var b = ev.target.closest && ev.target.closest('button'); if (!b) return; ev.stopPropagation();
      var a = b.getAttribute('data-rt');
      if (a === 'num') X.showNumber(!S.num);
      else if (a === 'reset') { if (!armed) { armed = true; render(); root.setTimeout(function () { armed = false; render(); }, 4000); return; } armed = false; X.reset(); }
      try { if (typeof root.sfx === 'function') root.sfx('sel'); } catch (_) {}
    });
    X.onChange(render);
    var ov = doc.getElementById('pauseOv'); if (ov && root.MutationObserver) new MutationObserver(render).observe(ov, { attributes: true, attributeFilter: ['style', 'class'] });
    render();
  }
  if (doc) { if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', boot); else boot(); }
  if (root.setInterval && doc) root.setInterval(function () { try { X.tick(); } catch (_) {} }, K.tickMs);
  root.PE_RATING_LOCAL = X;
  if (typeof module !== 'undefined' && module.exports) module.exports = X;
})(typeof window !== 'undefined' ? window : this);
