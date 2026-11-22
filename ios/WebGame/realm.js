/* Medieval Ages: ENEMY REALMS in the roam world (slice D4, docs/ENEMY_REALMS.md). The towns of the other baked regions hold a GARRISON of live team-1 soldiers, can be attacked
 * at once (a neutral realm is neutral both ways, you may take its town by surprise; the first hostile act flips the realm to Enemy through PE_DIPLO), captured, and then pay TRIBUTE.
 *
 * Top half: PURE rules (no engine, no randomness): rank, tier, garrison roster, tribute, away tribute, capture timer, regrow. Tested by tests/unit/realm.test.cjs.
 * Bottom half: the engine glue (spawn on chunk wake, peace flags, capture, tribute, banners, Targets rows). Inert unless PE_REALM.init was called (roam world). Tuning keys:
 * PE_OW.econ.tune.realm<Key> (defaults in K). One-line hooks live in index.html, window.js, roam.js, roamenc.js, overworld.js, diplomacy.js, raid.js. */
(function (root) {
  'use strict';
  var doc = root.document, X = {};
  var K = {
    realmEnabled: true, realmMinKm: 60, realmTierKm: 150, realmCapitalMinTier: 2, realmTier1Max: 6, realmMaxMen: 40,
    realmMulHamlet: 0.8, realmMulVillage: 1, realmMulTown: 1.3, realmMulCity: 2, realmMulCapital: 3,
    realmLeash: 9, realmSurpriseSec: 20, realmCaptureSec: 20, realmCaptureR: 3.5, realmRevealR: 14,
    realmPurseHamlet: 60, realmPurseVillage: 90, realmPurseTown: 140, realmPurseCity: 320, realmPurseCapital: 650, realmPurseTierMul: 0.25, realmPurseCap: 900,
    realmTributeIntervalMin: 5, realmTributeHamlet: 30, realmTributeVillage: 45, realmTributeTown: 70, realmTributeCity: 160, realmTributeCapital: 360, realmTributeTierMul: 0.15,
    realmConscriptHamlet: 1, realmConscriptVillage: 1, realmConscriptTown: 1, realmConscriptCity: 2, realmConscriptCapital: 3, realmConscriptCap: 8,
    realmAwayScale: 0.2, realmAwayCapPeriods: 12, realmRegrowMin: 120
  };
  var BASE = [0, 5, 10, 16, 26];                                   /* the size of a tier's garrison before the rank multiplier */
  var RANKS = ['hamlet', 'village', 'town', 'city', 'capital'];
  /* the civ whose roster a region fields (encounters.js REGION_CIV for the playable realms; the rest by cultural kin) */
  var REALM_CIV = { 1: 'eng', 2: 'eng', 3: 'sco', 4: 'eng', 5: 'fra', 6: 'fra', 7: 'fra', 8: 'fra', 9: 'fra', 10: 'fra', 11: 'fra', 12: 'spa', 13: 'spa', 14: 'spa', 15: 'spa',
    16: 'fra', 17: 'fra', 19: 'fra', 20: 'sco', 21: 'fra', 22: 'spa', 23: 'fra', 24: 'sco', 25: 'spa', 26: 'eng' };
  var MERGE = { 13: 12 };                                          /* Spain is ONE realm (Castile + Aragon, as in 1500): same fold as diplomacy.js */
  function realmOf(k) { return MERGE[k] || k; }
  var CONSCRIPT = { sco: 'pike', eng: 'archer', fra: 'pike', spa: 'swords' };
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  /* ================================================================== PURE RULES ================================================================== */
  X.K = K; X.RANKS = RANKS; X.REALM_CIV = REALM_CIV;
  X.tune = function (over) {                                       /* defaults merged with a table of realm<Key> overrides; a wrong type is ignored */
    var k = {}, o = over || {}, n;
    for (n in K) k[n] = typeof o[n] === typeof K[n] && (typeof K[n] !== 'number' || isFinite(o[n])) ? o[n] : K[n];
    return k;
  };
  X.rankOf = function (t, pop, capital) {                          /* world rank t: 4 hamlet/village (by population), 3 town, 2 city, 1 great city (capital when it is the realm's first) */
    if (capital) return 'capital';
    return t === 1 || t === 2 ? 'city' : t === 3 ? 'town' : (pop || 0) >= 15000 ? 'village' : 'hamlet';
  };
  X.tierFor = function (km, rank, k) {                             /* 0 = too close to hold a garrison; else 1..4 by the distance from YOUR home */
    k = k || K; if (!(km >= k.realmMinKm)) return 0;
    var t = Math.max(1, Math.min(4, 1 + Math.floor((km - k.realmMinKm) / k.realmTierKm)));
    return rank === 'capital' ? Math.max(t, k.realmCapitalMinTier) : t;
  };
  X.garrisonSize = function (rank, tier, k) {
    k = k || K; tier = Math.max(1, Math.min(4, tier | 0 || 1));
    var n = Math.round(BASE[tier] * (k['realmMul' + cap(rank)] || 1));
    if (tier === 1) n = Math.min(n, k.realmTier1Max);
    return Math.max(1, Math.min(n, k.realmMaxMen));
  };
  /* the civ's bandit table of that tier, scaled to the garrison size (largest remainder, ties by unit id), so the mix of unit types is the civ's */
  X.garrisonRoster = function (rank, tier, civ, k) {
    var n = X.garrisonSize(rank, tier, k), base = root.PE_ENC.banditForce(tier, civ), keys = Object.keys(base).sort(), tot = 0, out = {}, got = 0;
    keys.forEach(function (u) { tot += base[u]; });
    var rem = keys.map(function (u) { var e = base[u] * n / tot, f = Math.floor(e); out[u] = f; got += f; return { u: u, r: e - f }; });
    rem.sort(function (a, b) { return b.r - a.r || (a.u < b.u ? -1 : 1); });
    for (var i = 0; got < n; i = (i + 1) % rem.length) { out[rem[i].u]++; got++; }
    keys.forEach(function (u) { if (!out[u]) delete out[u]; });
    return out;
  };
  X.rosterCount = function (r) { var n = 0; for (var u in r) n += r[u]; return n; };
  X.tributeOf = function (rank, tier, k) {                         /* per payment: gold, conscripts */
    k = k || K; var g = k['realmTribute' + cap(rank)] || 0;
    return { gold: Math.max(0, Math.round(g * (1 + k.realmTributeTierMul * (Math.max(1, tier) - 1)))), men: Math.max(0, k['realmConscript' + cap(rank)] | 0) };
  };
  X.purseOf = function (rank, tier, k) { k = k || K; return Math.max(0, Math.min(k.realmPurseCap, Math.round((k['realmPurse' + cap(rank)] || 0) * (1 + k.realmPurseTierMul * (Math.max(1, tier) - 1))))); };
  X.intervalSec = function (k) { return (k || K).realmTributeIntervalMin * 60; };
  X.tributeAdvance = function (acc, dt, intervalSec) {             /* game seconds since the last payment -> whole payments and the remainder; never negative */
    var a = Math.max(0, acc || 0) + Math.max(0, dt || 0), n = Math.floor(a / intervalSec); return { acc: a - n * intervalSec, n: n };
  };
  /* the app was closed `sec` wall seconds: towns = [{id, rank, tier, acc, pend}] -> gold, new conscripts waiting, per town; capped, never negative, order independent */
  X.awayTribute = function (towns, sec, k) {
    k = k || K; var scaled = Math.max(0, sec || 0) * k.realmAwayScale, gold = 0, men = 0, per = [];
    towns.slice().sort(function (a, b) { return a.id < b.id ? -1 : a.id > b.id ? 1 : 0; }).forEach(function (t) {
      var adv = X.tributeAdvance(t.acc, scaled, X.intervalSec(k)), n = Math.min(adv.n, k.realmAwayCapPeriods), tr = X.tributeOf(t.rank, t.tier, k);
      var pend = Math.min(k.realmConscriptCap, Math.max(0, t.pend | 0) + n * tr.men);
      gold += n * tr.gold; men += pend - Math.max(0, t.pend | 0); per.push({ id: t.id, n: n, acc: adv.acc, pend: pend });
    });
    return { gold: gold, men: men, per: per };
  };
  /* the capture timer: a soldier holds the centre while no garrison man lives; any hostile garrison man resets it; stepping out lets it fade */
  X.captureStep = function (t, dt, holder, hostile, k) {
    k = k || K; dt = Math.max(0, dt || 0);
    if (hostile) return { t: 0, done: false };
    var n = holder ? (t || 0) + dt : Math.max(0, (t || 0) - dt);
    return { t: n, done: holder && n >= k.realmCaptureSec };
  };
  X.regrowDue = function (clearedAt, nowMs, k) { k = k || K; return clearedAt > 0 && nowMs - clearedAt >= k.realmRegrowMin * 60000; };
  /* every attackable town of a world: nodes {id,n,k,t,pop,x,y} (cells; one cell is 4 km), your home node, your home region. Pure and sorted by distance. */
  X.plan = function (nodes, home, homeRegion, k, cellKm) {
    k = k || K; cellKm = cellKm || 4; var capOf = {}, out = [];
    nodes.forEach(function (n) { if (n.k > 0) { var rk = realmOf(n.k), c = capOf[rk]; if (!c || n.t < c.t || (n.t === c.t && (n.pop || 0) > (c.pop || 0))) capOf[rk] = n; } });
    nodes.forEach(function (n) {
      var nk = realmOf(n.k); if (!(n.k > 0) || nk === homeRegion || nk === 18 || !REALM_CIV[nk]) return;
      var km = Math.hypot(n.x - home.x, n.y - home.y) * cellKm, rank = X.rankOf(n.t, n.pop, capOf[nk] === n), tier = X.tierFor(km, n.t <= 2 ? rank : 'town', k);   /* only a real city's capital is tier 2 at least: a small capital (Pamplona) near home stays a tier 1 first town */
      if (!tier) return;
      out.push({ id: n.id, name: n.n, k: n.k, t: n.t, rank: rank, tier: tier, civ: REALM_CIV[n.k], km: km, men: X.garrisonSize(rank, tier, k), x: n.x, y: n.y });
    });
    out.sort(function (a, b) { return a.km - b.km || (a.id < b.id ? -1 : 1); });
    return out;
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = X;
  root.PE_REALM = X;
  if (!doc) return;

  /* ================================================================== ENGINE GLUE ================================================================== */
  var S = null, panelCss = false;
  function PW() { return root.PE_WINDOW; }
  function OWE() { return (root.PE_OW && root.PE_OW.econ) || null; }
  function kk() { var e = OWE(), t = e && e.tune, o = {}; if (t) for (var n in K) if (n in t) o[n] = t[n]; return X.tune(o); }
  function clock() { var e = OWE(); return e ? e.nowMs() : Date.now(); }
  function say(m) { try { toast(m); } catch (_) {} }
  function horn() { try { sfx('horn'); } catch (_) {} }
  function D() { return root.PE_DIPLO; }
  function regionName(id) { return S && S.regions[id] || ''; }
  function rec(id) { return S.rec[id] || (S.rec[id] = { sp: 0, cl: 0, cap: 0, at: 0, acc: 0, pend: 0, cs: 0 }); }
  function blank() { return { v: 1, rec: {}, sub: {}, st: { cap: 0, destroyed: 0, paid: 0 } }; }
  function playable(t) {
    try { if (typeof MS_ON !== 'undefined' && (t === 'mxbow' || t === 'mlong' || t === 'jn' || t === 'mhc') && !MS_ON[t]) return 'archer'; if (t === 'hob' && typeof HOB_ON !== 'undefined' && !HOB_ON) return 'knight'; } catch (_) {}
    return t;
  }
  function strHash(s) { var h = 2166136261; for (var i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; }

  X.init = function (o) {
    var k = kk(), w = o.world, regs = {}, st0 = o.state && o.state.v === 1 ? o.state : null, s = blank(), id;
    if (st0) {
      for (id in (st0.rec || {})) { var r = st0.rec[id]; if (r && typeof r === 'object') s.rec[id] = { sp: r.sp ? 1 : 0, cl: isFinite(r.cl) ? +r.cl : 0, cap: r.cap ? 1 : 0, at: isFinite(r.at) ? +r.at : 0, acc: r.acc > 0 ? +r.acc : 0, pend: r.pend > 0 ? r.pend | 0 : 0, cs: 0 }; }
      for (id in (st0.sub || {})) if (st0.sub[id]) s.sub[+id] = 1;
      if (st0.st) s.st = { cap: st0.st.cap | 0, destroyed: st0.st.destroyed | 0, paid: st0.st.paid | 0 };
    }
    ((w.manifest && w.manifest.regions) || []).forEach(function (r) { regs[r.id] = r.name; });
    var hn = w.nodes.filter(function (n) { return Math.abs(n.x - o.home.x) < 0.5 && Math.abs(n.y - o.home.y) < 0.5; })[0], homeRegion = hn ? realmOf(hn.k) : 0; regs[12] = 'Spain';
    var towns = k.realmEnabled ? X.plan(w.nodes, o.home, homeRegion, k) : [];
    S = Object.assign(s, { towns: towns, byId: {}, regions: regs, civ: o.civ, home: o.home, homeRegion: homeRegion, st$: null, site: null, bk: null, lastT: 0, tkT: 0, stT: 0, sig: '' });
    towns.forEach(function (t) { S.byId[t.id] = t; });
    X.on = true; return towns.length;
  };
  X.stop = function () { X.on = false; S = null; };
  X.active = function () { return !!(X.on && S); };
  X.exportState = function () { return S ? JSON.parse(JSON.stringify({ v: 1, rec: S.rec, sub: S.sub, st: S.st })) : null; };
  X.towns = function () { return S ? S.towns : []; };
  X.town = function (id) { return S && S.byId[id] || null; };
  X.subdued = function (realm) { return !!(S && S.sub[realm]); };
  X.captured = function (id) { var r = S && S.rec[id]; return !!(r && r.cap); };
  X.stats = function () { return S ? { captured: S.st.cap, destroyed: S.st.destroyed, paid: S.st.paid } : null; };
  X.recOf = function (id) { return S && S.rec[id] ? JSON.parse(JSON.stringify(S.rec[id])) : null; };

  /* tile position of a town in the window's global grid (null until the window exists) */
  function sites(st) {
    if (S.st$ !== st) {
      S.st$ = st; S.site = {}; S.bk = new Map();
      st.sites.forEach(function (s) { var t = S.byId[s.id]; if (!t) return; t.gx = s.gx; t.gy = s.gy; S.site[s.id] = s; var key = Math.floor(s.gy / st.CH) * st.NC + Math.floor(s.gx / st.CH), l = S.bk.get(key); if (!l) S.bk.set(key, l = []); l.push(t); });
    }
    return S.bk;
  }
  X.posOf = function (id) { var st = PW() && PW().state(); if (!S || !st) return null; sites(st); var t = S.byId[id]; return t && t.gx !== undefined ? { gx: t.gx, gy: t.gy } : null; };
  function awake(st, t) { var cx = Math.floor(t.gx / st.CH), cy = Math.floor(t.gy / st.CH), ox = st.ox / st.CH, oy = st.oy / st.CH, n = st.WIN / st.CH; return cx >= ox && cx < ox + n && cy >= oy && cy < oy + n; }
  function seen(st, t) {
    var r = S.rec[t.id]; if (r && (r.sp || r.cap)) return true;
    var EN = root.PE_ENDLESS; return !!(EN && EN.discovered && EN.discovered(t.gx, t.gy));
  }

  /* ---------------------------------------------------------------- stance: war, peace, surprise */
  function atWar(realm) { var d = D(); return !!(d && d.stance(realm) === 'enemy'); }
  function members(id) { var out = []; if (typeof units !== 'undefined') units.forEach(function (u) { if (u.gar === id && !u.dead) out.push(u); }); return out; }
  function sleepers(id) { var n = 0, st = PW().state(); st.dormant.forEach(function (r) { r.units.forEach(function (u) { if (u.gar === id && !u.dead) n++; }); }); return n; }
  function liveCount(id) { return members(id).length + sleepers(id); }
  X.garrison = function (id) { return S ? liveCount(id) : 0; };
  function flip(realm) {                                           /* the first hostile act: Neutral (or Ally) -> Enemy, once, with the horn */
    var d = D(); if (!d || realm <= 0 || d.stance(realm) === 'enemy') return false;
    d.set(realm, 'enemy'); say(T('War: {0}', regionName(realm))); horn(); return true;
  }
  /* index.html damage(): a unit of the neutral realm was hit by one of yours. Its town holds for realmSurpriseSec (the free first strike); the rest of the realm is hostile at once. */
  X.provoked = function (u) {
    if (!S || !u || !u.gar) return;
    var t = S.byId[u.gar]; if (!t || X.captured(t.id)) return;
    var k = kk(); flip(t.k); rec(t.id).hold = (typeof time === 'number' ? time : 0) + k.realmSurpriseSec; sync(true);
  };
  function holdOn(r) { return !!(r && r.hold && typeof time === 'number' && time < r.hold); }
  function sync(force) {                                           /* peace flags of every garrison man: neu = you may not auto-attack him, peace = he does not attack */
    if (typeof units === 'undefined') return;
    units.forEach(function (u) {
      if (!u.gar || u.dead) return; var t = S.byId[u.gar]; if (!t) return;
      var war = atWar(t.k), hold = holdOn(S.rec[t.id]);
      u.neu = !war; u.peace = !war || hold;
    });
  }

  /* ---------------------------------------------------------------- spawn (a town's chunk wakes) */
  function ownNear(st, t, d) { var x = t.gx - st.ox, y = t.gy - st.oy; return units.some(function (u) { return u.team === 0 && !u.dead && Math.hypot(u.x - x, u.y - y) < d; }); }
  function slotsFor(t, st, n) {                                    /* n free tiles round the centre (the market square), nearest first, deterministic from the id */
    var out = [], h = strHash(t.id), cx = t.gx - st.ox, cy = t.gy - st.oy;
    for (var r = 2; r <= 9 && out.length < n; r++) {
      var ring = [];
      for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) { if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue; var x = Math.floor(cx) + i, y = Math.floor(cy) + j; if (passable(x, y, 1)) ring.push([x, y, (Math.imul(x * 31 + y, h | 1) >>> 7) & 1023]); }
      ring.sort(function (a, b) { return a[2] - b[2] || a[0] - b[0] || a[1] - b[1]; });
      ring.forEach(function (p) { if (out.length < n) out.push(p); });
    }
    return out;
  }
  function spawn(st, t) {
    var r = rec(t.id), k = kk(), ros = X.garrisonRoster(t.rank, t.tier, t.civ, k), types = [];
    Object.keys(ros).sort().forEach(function (ty) { for (var i = 0; i < ros[ty]; i++) types.push(ty); });
    var slots = slotsFor(t, st, types.length), war = atWar(t.k);
    types.forEach(function (ty, i) {
      var p = slots[i % Math.max(1, slots.length)] || [Math.floor(t.gx - st.ox), Math.floor(t.gy - st.oy)], u = mkUnit(1, playable(ty), p[0] + 0.5, p[1] + 0.5);
      u.gar = t.id; u.slot = i; u.face = (i & 1) ? 1 : -1; u.px = p[0] + 0.5; u.py = p[1] + 0.5;
      applyStance(u, 'def'); u.leash = k.realmLeash; u.sallyT = 1e12; u.neu = !war; u.peace = !war;
    });
    r.sp = 1; r.cl = 0; return types.length;
  }
  X.wake = function (st, chunks) {                                 /* window.js spawnRes: chunks that enter the window */
    if (!S || !X.on) return; var bk = sites(st), k = kk();
    chunks.forEach(function (c) {
      (bk.get(c[1] * st.NC + c[0]) || []).forEach(function (t) {
        var r = S.rec[t.id]; if (r && r.cap) return;
        if (!r || !r.sp) { spawn(st, t); return; }
        if (r.cl && X.regrowDue(r.cl, clock(), k) && !ownNear(st, t, 10)) spawn(st, t);
      });
    });
  };
  X.spawn = function (id) { var st = PW().state(), t = S && S.byId[id]; if (!t) return -1; sites(st); return awake(st, t) ? spawn(st, t) : -1; };   /* test hook */

  /* ---------------------------------------------------------------- per-frame work */
  function popOk() { try { return popOf(0) + 1 <= popCap[0]; } catch (_) { return true; } }
  function conscriptType(t) { return playable(CONSCRIPT[t.civ] || 'swords'); }
  function tributeTick(dt) {
    var k = kk(), iv = X.intervalSec(k);
    S.towns.forEach(function (t) {
      var r = S.rec[t.id]; if (!r || !r.cap) return;
      var adv = X.tributeAdvance(r.acc, dt, iv); r.acc = adv.acc;
      if (adv.n > 0) {
        var tr = X.tributeOf(t.rank, t.tier, k), gold = adv.n * tr.gold; res[0].g += gold; S.st.paid += gold; r.pend = Math.min(k.realmConscriptCap, (r.pend | 0) + adv.n * tr.men);
        X.lastTribute = { id: t.id, gold: gold, at: clock() }; say(T('Tribute from {0}: +{1} gold', t.name, gold));
      }
    });
  }
  function spawnConscripts(st, t) {
    var r = S.rec[t.id]; if (!r || !r.cap || !(r.pend > 0) || !popOk()) return;
    var slots = slotsFor(t, st, 1), p = slots[0]; if (!p) return;
    var u = mkUnit(0, conscriptType(t), p[0] + 0.5, p[1] + 0.5); u.conscript = t.id; r.pend--;
  }
  function holder(st, t, k) {
    var x = t.gx - st.ox + 0.5, y = t.gy - st.oy + 0.5;
    return units.some(function (u) { return u.team === 0 && !u.dead && !u.garrisoned && u.type !== 'vill' && !u.animal && Math.hypot(u.x - x, u.y - y) <= k.realmCaptureR; });
  }
  function capture(st, t, k) {
    var r = rec(t.id); r.cap = 1; r.at = clock(); r.acc = 0; r.cs = 0; r.cl = 0; S.st.cap++;
    var purse = X.purseOf(t.rank, t.tier, k); res[0].g += purse; S.st.paid += purse;
    texts.push({ x: t.gx - st.ox + 0.5, y: t.gy - st.oy - 1, str: purse + ' ' + T('gold'), t: 0, col: '#ffd27a' });
    var tr = X.tributeOf(t.rank, t.tier, k);
    try { var E = root.PE_ENDLESS; if (E && E.discoverDisc) E.discoverDisc(t.gx, t.gy, k.realmRevealR); } catch (_) {}
    if (t.rank === 'capital' && !S.sub[t.k]) { S.sub[t.k] = 1; say(T('{0} is subdued', regionName(t.k))); }
    say(T('You captured {0}: +{1} gold tribute every {2} min', t.name, tr.gold, k.realmTributeIntervalMin)); horn();
    X.lastCapture = { id: t.id, purse: purse, at: r.at };
    try { if (root.PE_ROAM && PE_ROAM.save) PE_ROAM.save(); } catch (_) {}
  }
  function work(st, t, k, dt) {
    var r = S.rec[t.id]; if (!r) return;
    if (r.cap) { spawnConscripts(st, t); return; }
    if (!r.sp) return;
    if (r.cl && X.regrowDue(r.cl, clock(), k) && !ownNear(st, t, 10)) { spawn(st, t); return; }
    var live = members(t.id), left = live.length + sleepers(t.id);
    if (!left) {
      if (!r.cl) { r.cl = clock(); S.st.destroyed++; say(T('Garrison of {0} destroyed', t.name)); try { sfx('ok'); } catch (_) {} }
      var h = holder(st, t, k), step = X.captureStep(r.cs, dt, h, false, k); r.cs = step.t;
      if (h) flip(t.k);
      if (step.done) capture(st, t, k);
      return;
    }
    r.cs = 0;
    if (r.cl) r.cl = 0;
    live.forEach(function (u) {                                    /* back to the post after a fight */
      if (u.order && u.order.type === 'idle' && !u.moving && time > (u.pT || 0)) {
        u.pT = time + 1.5; if (u.px !== undefined && Math.hypot(u.x - u.px, u.y - u.py) > 1.1) { u.order = { type: 'move' }; u.path = null; u.nT = 0; setPath(u, u.px, u.py); }
      }
    });
  }
  X.tick = function () {
    if (!S || !X.on || typeof time === 'undefined') return; var st = PW() && PW().state(); if (!st || st.busy) return;
    var dt = time - S.lastT; S.lastT = time; if (dt < 0 || dt > 2) dt = 0;
    if (S.towns.length) tributeTick(dt);
    if (time < S.stT && S.stT - time < 1) return; S.stT = time + 0.25; sync(false);
    if (time < S.tkT && S.tkT - time < 1) return; var dd = S.tkT ? Math.min(1, time - (S.tkT - 0.5)) : 0.5; S.tkT = time + 0.5;
    var bk = sites(st), k = kk(), ox = st.ox / st.CH, oy = st.oy / st.CH, n = st.WIN / st.CH;
    for (var cy = oy; cy < oy + n; cy++) for (var cx = ox; cx < ox + n; cx++) (bk.get(cy * st.NC + cx) || []).forEach(function (t) { work(st, t, k, Math.max(0.1, dd)); });
  };
  /* the app was closed: pure away tribute from the sidecar's savedAt (called by roam.js after the world is restored) */
  X.restoreAway = function (savedAt) {
    if (!S || !(savedAt > 0)) return null; var sec = (Date.now() - savedAt) / 1000; if (!(sec > 5)) return null;
    return X.away(sec);
  };
  X.away = function (sec) {
    if (!S) return null; var k = kk(), list = [];
    S.towns.forEach(function (t) { var r = S.rec[t.id]; if (r && r.cap) list.push({ id: t.id, rank: t.rank, tier: t.tier, acc: r.acc, pend: r.pend }); });
    if (!list.length) return null; var out = X.awayTribute(list, sec, k);
    out.per.forEach(function (p) { var r = S.rec[p.id]; r.acc = p.acc; r.pend = p.pend; });
    if (out.gold > 0) { res[0].g += out.gold; S.st.paid += out.gold; say(T('Your tributary towns paid {0} gold while you were away', out.gold)); }
    X.lastAway = out; return out;
  };

  /* ---------------------------------------------------------------- Targets (the Map), nearest first */
  function info(t, from, st) {
    var r = S.rec[t.id], k = kk(), tr = X.tributeOf(t.rank, t.tier, k), cp = !!(r && r.cap);
    return { id: t.id, town: true, name: t.name, realm: regionName(t.k), realmId: t.k, tier: t.tier, rank: t.rank, force: t.men, gx: t.gx, gy: t.gy, dist: from ? Math.hypot(t.gx - from.gx, t.gy - from.gy) : t.km,
      tribute: tr.gold, captured: cp, hostile: atWar(t.k), left: cp ? 0 : (r && r.sp ? liveCount(t.id) : t.men) };
  }
  X.targets = function (from) {                                    /* seen or discovered enemy towns (not yet captured), nearest first */
    var st = PW() && PW().state(); if (!S || !st) return []; sites(st); var out = [];
    S.towns.forEach(function (t) { if (t.gx === undefined || X.captured(t.id) || !seen(st, t)) return; out.push(info(t, from, st)); });
    out.sort(function (a, b) { return a.dist - b.dist || (a.id < b.id ? -1 : 1); }); return out;
  };
  X.tributaries = function () {
    var st = PW() && PW().state(); if (!S || !st) return []; sites(st); var out = [];
    S.towns.forEach(function (t) { if (X.captured(t.id)) { var i = info(t, null, st); i.pend = S.rec[t.id].pend | 0; out.push(i); } });
    return out;
  };
  X.purseFor = function (id) { var t = S && S.byId[id]; return t ? X.purseOf(t.rank, t.tier, kk()) : 0; };
  X.forcePower = function (id) {                                   /* power of the garrison still standing (its roster x left / planned), the pure unit power of home.js */
    var t = S && S.byId[id], H = root.PE_HOME; if (!t || !H || !H.raidUnitPower) return 0;
    var ros = X.garrisonRoster(t.rank, t.tier, t.civ, kk()), p = 0, u, r = S.rec[id]; for (u in ros) p += ros[u] * H.raidUnitPower(u);
    var left = r && r.sp ? liveCount(id) : t.men; return p * Math.min(1, left / Math.max(1, t.men));
  };
  X.send = function (id) {                                         /* march the group to the edge of the town (no prompt: attack it as you like) */
    var R = root.PE_ROAM; if (!R || !R.ready) return false; var g = R.info().group, pos = X.posOf(id); if (!pos || !g.n) return false;
    var vx = g.gx - pos.gx, vy = g.gy - pos.gy, L = Math.hypot(vx, vy) || 1, stop = 14;
    if (L < stop + 1) return true;
    try { if (root.PE_OW && root.PE_OW.isOpen()) root.PE_OW.close(); } catch (_) {}
    R.go(pos.gx + vx / L * stop, pos.gy + vy / L * stop); return true;
  };
  X.rowHtml = function (t) {
    var pips = new Array(t.tier + 1).join('●');
    return '<div class="rtRow" data-row="' + esc(t.id) + '"><div><span class="rtPips">' + pips + '</span> <b>' + esc(t.name) + '</b> <span class="rtNo">' + esc(t.realm) + '</span><br><span class="rtNo">' + T('{0} km', Math.round(t.dist)) +
      '</span> · <span class="rtNo">' + (t.left === 1 ? T('1 man') : T('{0} men', t.left)) + '</span> · <span class="rtNo">' + T('Tribute {0}', t.tribute) + '</span></div><button data-id="' + esc(t.id) + '">' + T('Send group') + '</button></div>';
  };
  X.tributaryHtml = function () {
    return X.tributaries().map(function (t) { return '<div class="rtRow" data-row="' + esc(t.id) + '"><div><span class="rtPips" style="color:#e0b25a">⚑</span> <b>' + esc(t.name) + '</b> <span class="rtNo">' + esc(t.realm) + '</span><br><span class="rtNo">' + T('Tributary') + ' · +' + t.tribute + ' / ' + kk().realmTributeIntervalMin + ' min</span></div></div>'; }).join('');
  };
  X.realmNote = function (realm) {                                 /* a line for the diplomacy panel */
    if (!S) return ''; var n = 0, tot = 0; S.towns.forEach(function (t) { if (t.k === realm) { tot++; if (X.captured(t.id)) n++; } });
    if (X.subdued(realm)) return T('Subdued') + (n ? ' · ' + T('{0} tributary', n) : '');
    return n ? T('{0} tributary', n) : '';
  };
  X.cardLine = function (id) {                                     /* the big map's card for a seen town */
    if (!S || !S.byId[id]) return ''; var st = PW().state(), t = S.byId[id]; sites(st); var i = info(t, null, st);
    if (i.captured) return T('Tributary') + ' · ' + T('+{0} gold / {1} min', i.tribute, kk().realmTributeIntervalMin);
    return T('Enemy town of {0}', i.realm) + ' · ' + (i.left === 1 ? T('1 man') : T('{0} men', i.left)) + ' · ' + T('Tribute {0}', i.tribute);
  };
  /* the big map: a banner and a tower on every town that holds a garrison (gold flag when it is yours) */
  X.mapIcon = function (c, Xp, Yp, r, n, sc) {
    if (!S) return; var t = S.byId[n.id]; if (!t) return; var cp = X.captured(t.id), h = r + 9;
    c.save(); c.lineWidth = 1.2; c.strokeStyle = '#1b0a08'; c.fillStyle = cp ? '#e0b25a' : '#b8322a';
    c.beginPath(); c.moveTo(Xp, Yp - r); c.lineTo(Xp, Yp - h); c.stroke();
    c.beginPath(); c.moveTo(Xp, Yp - h); c.lineTo(Xp + 8, Yp - h + 2.5); c.lineTo(Xp + 5.5, Yp - h + 5.5); c.lineTo(Xp + 8, Yp - h + 8.5); c.lineTo(Xp, Yp - h + 8.5); c.closePath(); c.fill(); c.stroke();
    if (!cp) { c.fillStyle = '#5b2a22'; c.fillRect(Xp - r - 4, Yp - 3, 3, 6); c.strokeRect(Xp - r - 4, Yp - 3, 3, 6); }
    if (sc >= 2.4) { c.font = '600 10px Palatino,Georgia,serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineWidth = 3; c.strokeStyle = 'rgba(14,18,10,.85)'; var nm = regionName(t.k); c.strokeText(nm, Xp, Yp + r + 9); c.fillStyle = cp ? '#f1cf7a' : '#f0b0a8'; c.fillText(nm, Xp, Yp + r + 9); c.textAlign = 'start'; }
    c.restore();
  };
  /* in the game view: a red banner over every discovered garrison town in the window, gold when it is yours */
  X.draw = function (c, W, Hh) {
    if (!S || !X.on || typeof zoom === 'undefined') return; var st = PW().state(); if (!st) return; var bk = sites(st), EN = root.PE_ENDLESS, ox = st.ox / st.CH, oy = st.oy / st.CH, n = st.WIN / st.CH, z = zoom;
    c.save(); c.textAlign = 'center';
    for (var cy = oy; cy < oy + n; cy++) for (var cx = ox; cx < ox + n; cx++) (bk.get(cy * st.NC + cx) || []).forEach(function (t) {
      var p = w2s(t.gx - st.ox + 0.5, t.gy - st.oy + 0.5), sx = cw / 2 + (p[0] - camX) * z, sy = ch / 2 + (p[1] - camY) * z;
      if (sx < -80 || sy < -80 || sx > W + 80 || sy > Hh + 80) return;
      if (EN && EN.discovered && EN.on && EN.on() && !EN.discovered(t.gx, t.gy)) return;
      var cp = X.captured(t.id), h = 62 * z + 10;
      c.strokeStyle = '#1b1408'; c.lineWidth = 3.4; c.beginPath(); c.moveTo(sx, sy - 4 * z); c.lineTo(sx, sy - h); c.stroke(); c.strokeStyle = '#d9bb7a'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(sx, sy - 4 * z); c.lineTo(sx, sy - h); c.stroke();
      c.fillStyle = cp ? '#d9a93a' : '#8e1f1a'; c.strokeStyle = '#1b0a08'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(sx + 1, sy - h); c.lineTo(sx + 19, sy - h + 4); c.lineTo(sx + 14, sy - h + 11); c.lineTo(sx + 19, sy - h + 18); c.lineTo(sx + 1, sy - h + 18); c.closePath(); c.fill(); c.stroke();
      if (!cp) { c.fillStyle = '#e5534b'; for (var i = 0; i < t.tier; i++) { c.beginPath(); c.arc(sx + (i - (t.tier - 1) / 2) * 7, sy - h - 8, 2.5, 0, 6.2832); c.fill(); c.stroke(); } }
      c.save(); c.font = '700 12px Palatino,Georgia,serif'; c.lineJoin = 'round'; c.lineWidth = 3.4; c.strokeStyle = 'rgba(14,10,4,.9)'; var txt = t.name + ' · ' + regionName(t.k); c.strokeText(txt, sx, sy - h - 20); c.fillStyle = cp ? '#f1cf7a' : '#f3e6c0'; c.fillText(txt, sx, sy - h - 20); c.restore();
    });
    c.restore();
  };

  /* test hooks */
  X.debug = function () { return S ? { towns: S.towns.length, rec: S.rec, sub: S.sub } : null; };
})(typeof self !== 'undefined' ? self : this);
