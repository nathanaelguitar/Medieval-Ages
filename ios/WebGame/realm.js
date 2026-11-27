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
    realmEnabled: true, realmMinKm: 18, realmTierKm: 150, realmCapitalMinTier: 2, realmTier1Max: 6, realmMaxMen: 40,
    realmMulHamlet: 0.8, realmMulVillage: 1, realmMulTown: 1.3, realmMulCity: 2, realmMulCapital: 3,
    realmLeash: 9, realmSurpriseSec: 20, realmCaptureSec: 20, realmCaptureR: 3.5, realmRevealR: 14,
    realmPurseHamlet: 60, realmPurseVillage: 90, realmPurseTown: 140, realmPurseCity: 320, realmPurseCapital: 650, realmPurseTierMul: 0.25, realmPurseCap: 900,
    realmTributeIntervalMin: 5, realmTributeHamlet: 6, realmTributeVillage: 9, realmTributeTown: 15, realmTributeCity: 30, realmTributeCapital: 60, realmTributeTierMul: 0.15,
    realmTributeDim: 0.3, realmTributeCapGold: 120, realmTributeIncomeShare: 0.25, realmTributeIncomeFloor: 15, realmConscriptEvery: 3,
    realmConscriptHamlet: 1, realmConscriptVillage: 1, realmConscriptTown: 1, realmConscriptCity: 1, realmConscriptCapital: 1, realmConscriptCap: 8,
    realmStockpile: { hamlet: { g: 100, f: 100, w: 0, s: 0 }, village: { g: 200, f: 170, w: 0, s: 0 }, town: { g: 420, f: 350, w: 140, s: 70 }, city: { g: 1000, f: 700, w: 350, s: 200 }, capital: { g: 1750, f: 1050, w: 560, s: 350 } },
    realmStockpileTierMul: 0.2, realmStockRecoverMin: 180, realmRepeatFrac: 0.25,
    realmSubjugatePurseMul: 0.25, realmRevoltChance: 0.25, realmRevoltAfterMin: 20, realmGuardKm: 40,
    realmRazeSec: 45, realmRazeMen: 8, realmRazeR: 8, realmRazeRPad: 3, realmRazeFrac: 0.04, realmRazePartGold: 3, realmRazeGoldCap: 120, realmRebuildMin: 90, realmMineR: 28,
    realmAwayScale: 0.2, realmAwayCapPeriods: 12, realmRegrowMin: 120,
    /* FORTIFIED TOWNS (docs/FORTIFIED_TOWNS.md): fort level of a town = by rank (town 2, city 3, capital 4), +1 from distance tier 3, capped by the distance from home; a town that holds a fort has the garrison / reward tier of its level */
    fortEnabled: true, fortMinKm: 30, fortNoT3Km: 120, fortNoT4Km: 250, fortGuaranteeKm: 150, fortPromoteMaxKm: 320,
    fortFirstKm: 0,  /* 0 = fortGuaranteeKm (150). PE_ENEMY.geo(): the difficulty's first fortified town, Easy 120 / Medium 80 / Hard 50 km (docs/FORTIFIED_TOWNS.md) */
    capitalKm: 0     /* 0 = off. PE_ENEMY.geoPlace().capitalKm (Hard 250): promote the nearest capital-rank town inside this distance to a fort 4 (fortify) */
  };
  var BASE = [0, 5, 10, 16, 26];                                   /* the size of a tier's garrison before the rank multiplier */
  var RANKS = ['hamlet', 'village', 'town', 'city', 'capital'];
  /* the civ whose roster a region fields (encounters.js REGION_CIV for the playable realms; the rest by cultural kin) */
  var REALM_CIV = { 1: 'eng', 2: 'eng', 3: 'sco', 4: 'eng', 5: 'fra', 6: 'fra', 7: 'fra', 8: 'fra', 9: 'fra', 10: 'fra', 11: 'fra', 12: 'spa', 13: 'spa', 14: 'spa', 15: 'por',
    16: 'hre', 17: 'ita', 19: 'fra', 20: 'hre', 21: 'fra', 22: 'spa', 23: 'fra', 24: 'sco', 25: 'spa', 26: 'eng' };
  var MERGE = { 13: 12, 20: 16 };                                          /* Spain is ONE realm (Castile + Aragon, as in 1500): same fold as diplomacy.js */
  function realmOf(k) { return MERGE[k] || k; }
  var CONSCRIPT = { sco: 'pike', eng: 'archer', fra: 'pike', spa: 'swords', hre: 'pike', por: 'swords', ita: 'pike' };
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
  /* PURE. The frontier outpost of the nearest hostile realm at `geo.hostileFirstKm` from home (Hard only; null at Easy / Medium or when there is
     no land on the way). It is a deterministic hamlet on free walkable ground toward that realm: the baked map cannot move a settlement, so the
     outpost is the one new node (docs/FORTIFIED_TOWNS.md "Enemy settlement distance by difficulty"). No Math.random: the same world gives the same cell.
     `avoid` = {x, y, r} of the encounters already placed: r is the room that place needs in CELLS (PE_RENC.clearCells), tested like window.js encSpot tests a
     settlement site (a square of r cells each side), so the outpost never takes the ground an already placed camp needs. The clearance is never relaxed: when
     the road to the realm is crowded, the outpost walks along it (wider angles, then further out) instead. */
  X.frontierNode = function (world, nodes, home, homeRegion, k, cellKm, avoid) {
    k = k || K; cellKm = cellKm || 4;
    var geo = root.PE_ENEMY && root.PE_ENEMY.geoPlace ? root.PE_ENEMY.geoPlace() : null;
    if (!geo || !(geo.hostileFirstKm > 0) || !world || !nodes) return null;
    avoid = avoid || [];
    var near = null, nd = Infinity, i;
    for (i = 0; i < nodes.length; i++) {
      var n = nodes[i]; if (!(n.k > 0)) continue; var rk = realmOf(n.k);
      if (rk === 18 || rk === homeRegion || !REALM_CIV[rk]) continue;
      var d = Math.hypot(n.x - home.x, n.y - home.y); if (d < nd) { nd = d; near = n; }
    }
    if (!near) return null;
    var realm = realmOf(near.k), W = world.W, H = world.H, want = Math.max(k.realmMinKm, geo.hostileFirstKm) / cellKm;
    var base = Math.atan2(near.y - home.y, near.x - home.x), best = null, bestScore = Infinity;
    function land(x, y) {
      if (!(x >= 1 && y >= 1 && x < W - 1 && y < H - 1)) return false;
      if (world.isWalk && !world.isWalk(x, y)) return false;
      for (var j = 0; j < nodes.length; j++) { var m = nodes[j]; if (Math.max(Math.abs(m.x - x), Math.abs(m.y - y)) < 2) return false; }
      for (j = 0; j < avoid.length; j++) { var a2 = avoid[j]; if (Math.max(Math.abs(a2.x - x), Math.abs(a2.y - y)) <= (a2.r || 3)) return false; }
      var dx = x - home.x, dy = y - home.y, D = Math.hypot(dx, dy), steps = Math.ceil(D * 2);   /* a land route from 2 cells out of home */
      for (var s = 1; s <= steps; s++) {
        var r = (s / steps) * D; if (r < 2) continue;
        var px = Math.round(home.x + dx * s / steps), py = Math.round(home.y + dy * s / steps);
        if (world.isWalk && !world.isWalk(px, py)) return false;
      }
      return true;
    }
    for (var pass = 0; pass < 3 && !best; pass++) {            /* the band around hostileFirstKm: +-4 cells, then +-8, then +-14 (a crowded road is walked, not broken) */
      var band = pass === 0 ? 4 : pass === 1 ? 8 : 14, spread = pass === 0 ? 24 : 48;
      for (var a = -spread; a <= spread; a++) {
        var ang = base + a * Math.PI / (spread * 3);           /* first up to 60 degrees either side of the hostile realm */
        for (var dr = -band; dr <= band + 0.001; dr += 0.5) {
          var rr = want + dr; if (rr < k.realmMinKm / cellKm) continue;
          var x = Math.round(home.x + Math.cos(ang) * rr), y = Math.round(home.y + Math.sin(ang) * rr);
          if (!land(x, y)) continue;
          var score = Math.abs(Math.hypot(x - home.x, y - home.y) * cellKm - geo.hostileFirstKm) * 10 + Math.abs(a) * 0.1;
          if (score < bestScore) { bestScore = score; best = { x: x, y: y }; }
        }
      }
    }
    if (!best) return null;
    var km = Math.hypot(best.x - home.x, best.y - home.y) * cellKm;
    return { id: 'op-' + realm + '-1', n: 'Outpost', k: realm, t: 4, pop: 3000, x: best.x, y: best.y, port: 0, km: km, op: 1 };
  };
  X.extraNodes = function () { return S && S.extra ? S.extra : []; };   /* the frontier outposts of this world (window.js renders them; world.nodes is never touched) */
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
  X.tributeScale = function (idx, k) { k = k || K; return 1 / (1 + k.realmTributeDim * Math.max(0, idx | 0)); };   /* the n-th tributary (0 first, richest first) pays 1/(1+0.3 n) of its base */
  X.tributeCap = function (income10, k) {                          /* gold per interval at most: the flat cap, and a quarter of your own recent income (the last 10 minutes) once known, never under the floor */
    k = k || K; var per = Math.max(0, income10 || 0) * (k.realmTributeIntervalMin / 10); return Math.min(k.realmTributeCapGold, Math.max(k.realmTributeIncomeFloor, k.realmTributeIncomeShare * per));
  };
  X.tributePay = function (base, idx, paidWindow, capNow, k) { return Math.max(0, Math.floor(Math.min(base * X.tributeScale(idx, k), Math.max(0, capNow - paidWindow)))); };
  X.conscriptDue = function (pays, k) { k = k || K; return pays > 0 && pays % k.realmConscriptEvery === 0; };   /* at most 1 conscript per 3 payments */
  X.revoltHalf = function (sinceGuardSec, k) { k = k || K; return sinceGuardSec >= k.realmRevoltAfterMin * 30; };   /* no tribute past half of the revolt countdown */
  X.purseOf = function (rank, tier, k) { k = k || K; return Math.max(0, Math.min(k.realmPurseCap, Math.round((k['realmPurse' + cap(rank)] || 0) * (1 + k.realmPurseTierMul * (Math.max(1, tier) - 1))))); };
  X.intervalSec = function (k) { return (k || K).realmTributeIntervalMin * 60; };
  X.tributeAdvance = function (acc, dt, intervalSec) {             /* game seconds since the last payment -> whole payments and the remainder; never negative */
    var a = Math.max(0, acc || 0) + Math.max(0, dt || 0), n = Math.floor(a / intervalSec); return { acc: a - n * intervalSec, n: n };
  };
  /* the app was closed `sec` wall seconds: towns = [{id, rank, tier, acc, pend}] -> gold, new conscripts waiting, per town; capped, never negative, order independent */
  X.awayTribute = function (towns, sec, k) {
    k = k || K; var scaled = Math.max(0, sec || 0) * k.realmAwayScale, gold = 0, men = 0, per = [], maxN = 0;
    var sorted = towns.slice().sort(function (a, b) { var ga = X.tributeOf(a.rank, a.tier, k).gold, gb = X.tributeOf(b.rank, b.tier, k).gold; return gb - ga || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); });
    sorted.forEach(function (t, idx) {
      var adv = X.tributeAdvance(t.acc, scaled, X.intervalSec(k)), n = Math.min(adv.n, k.realmAwayCapPeriods), tr = X.tributeOf(t.rank, t.tier, k), each = Math.floor(tr.gold * X.tributeScale(idx, k));
      var pend = Math.min(k.realmConscriptCap, Math.max(0, t.pend | 0) + (tr.men ? Math.floor(n / k.realmConscriptEvery) : 0));
      gold += n * each; maxN = Math.max(maxN, n); men += pend - Math.max(0, t.pend | 0); per.push({ id: t.id, n: n, acc: adv.acc, pend: pend });
    });
    gold = Math.min(gold, k.realmTributeCapGold * maxN);          /* the same hard cap per interval as live play */
    per.sort(function (a, b) { return a.id < b.id ? -1 : a.id > b.id ? 1 : 0; });
    return { gold: gold, men: men, per: per };
  };
  /* the capture timer: a soldier holds the centre while no garrison man lives; any hostile garrison man resets it; stepping out lets it fade */
  X.captureStep = function (t, dt, holder, hostile, k) {
    k = k || K; dt = Math.max(0, dt || 0);
    if (hostile) return { t: 0, done: false };
    var n = holder ? (t || 0) + dt : Math.max(0, (t || 0) - dt);
    return { t: n, done: holder && n >= k.realmCaptureSec };
  };
  function hashOf(s) { var h = 2166136261; for (var i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; }
  /* the stockpile an AI town holds (gold, food, wood, stone) by rank, +20% per tier above 1; what a plunder takes is that x the recovery fraction */
  X.stockpileOf = function (rank, tier, k) {
    k = k || K; var b = (k.realmStockpile && k.realmStockpile[rank]) || { g: 0, f: 0, w: 0, s: 0 }, m = 1 + k.realmStockpileTierMul * (Math.max(1, tier) - 1);
    return { g: Math.round((b.g || 0) * m), f: Math.round((b.f || 0) * m), w: Math.round((b.w || 0) * m), s: Math.round((b.s || 0) * m) };
  };
  /* the share of the stockpile that is there: all of it for a town never plundered, a quarter for a repeat within realmRegrowMin, then recovering linearly over realmStockRecoverMin wall minutes */
  X.stockFraction = function (plunderedAt, nowMs, k) {
    k = k || K; if (!(plunderedAt > 0)) return 1; var since = Math.max(0, nowMs - plunderedAt), rg = k.realmRegrowMin * 60000;
    if (since < rg) return k.realmRepeatFrac;                       /* a repeat plunder within realmRegrowMin yields only a quarter */
    return Math.min(1, k.realmRepeatFrac + (1 - k.realmRepeatFrac) * Math.min(1, (since - rg) / (k.realmStockRecoverMin * 60000)));
  };
  X.stockAvail = function (rank, tier, plunderedAt, nowMs, k) {
    var st = X.stockpileOf(rank, tier, k), f = X.stockFraction(plunderedAt, nowMs, k); return { g: Math.floor(st.g * f), f: Math.floor(st.f * f), w: Math.floor(st.w * f), s: Math.floor(st.s * f) };
  };
  X.subjugatePurse = function (rank, tier, k) { k = k || K; return Math.floor(X.purseOf(rank, tier, k) * k.realmSubjugatePurseMul); };
  /* a tributary revolts only when no soldier of yours was near for realmRevoltAfterMin game minutes, and then by a seeded roll per payment (never Math.random) */
  X.revoltDue = function (sinceGuardSec, k) { k = k || K; return sinceGuardSec >= k.realmRevoltAfterMin * 60; };
  X.revoltRoll = function (id, n, k) { k = k || K; return hashOf(id + ':' + n) / 4294967296 < k.realmRevoltChance; };
  /* RAZE: soldiers (realmRazeMen within realmRazeR tiles, or within the town's own wall ring plus realmRazeRPad) wipe the town out in
     realmRazeSec; siege engines or torches halve it; too few men and the work falls away at half speed. Owner decision 2026-11-24: a
     walled town can be burned from OUTSIDE the wall, so the radius grows with the fort (a fort-2 town ring sits 8 tiles from the centre,
     a city 11, a great city 14; a fixed 8 would only ever reach the inside of the biggest). */
  X.razeStep = function (t, dt, men, siege, k) {
    k = k || K; dt = Math.max(0, dt || 0); var rate = men >= k.realmRazeMen ? (siege ? 2 : 1) : 0, n = rate ? (t || 0) + dt * rate : Math.max(0, (t || 0) - dt * 0.5);
    return { t: n, done: rate > 0 && n >= k.realmRazeSec, rate: rate };
  };
  /* the raze gold: realmRazeFrac of each building's cost (all resources counted as gold; scenery parts count as buildings), capped; types = list of part types, costOf(type) = {w,g,s,f} */
  X.razeGold = function (types, costOf, k) {
    k = k || K; var g = 0; types.forEach(function (ty) { var c = costOf(ty) || {}; g += Math.max(k.realmRazePartGold, ((c.w || 0) + (c.g || 0) + (c.s || 0) + (c.f || 0)) * k.realmRazeFrac); });
    return Math.min(k.realmRazeGoldCap, Math.round(g));
  };
  X.rebuildDue = function (razedAtGameSec, nowGameSec, k) { k = k || K; return razedAtGameSec > 0 && nowGameSec - razedAtGameSec >= k.realmRebuildMin * 60; };
  X.regrowDue = function (clearedAt, nowMs, k) { k = k || K; return clearedAt > 0 && nowMs - clearedAt >= k.realmRegrowMin * 60000; };
  /* every attackable town of a world: nodes {id,n,k,t,pop,x,y} (cells; one cell is 4 km), your home node, your home region. Pure and sorted by distance. */
  X.plan = function (nodes, home, homeRegion, k, cellKm) {
    k = k || K; cellKm = cellKm || 4; var capOf = {}, out = [];
    var geo = root.PE_ENEMY && root.PE_ENEMY.geo ? root.PE_ENEMY.geo() : null;   /* the difficulty's distances (enemyage.js), read once at world creation */
    if (geo) {   /* the fort guarantee and the first level-3 town follow the difficulty row; the other geo rows are read by the modules that own them */
      var g2 = {};
      if (geo.fortFirstKm > 0) g2.fortFirstKm = geo.fortFirstKm;
      if (geo.fort3MinKm > 0) g2.fortNoT3Km = geo.fort3MinKm;
      if (Object.keys(g2).length) k = Object.assign({}, k, g2);
    }
    var gp = root.PE_ENEMY && root.PE_ENEMY.geoPlace ? root.PE_ENEMY.geoPlace() : null;   /* Hard only: Easy / Medium keep the baked world */
    if (gp) {
      var g3 = {};
      if (gp.tierFactor > 0) g3.realmTierKm = k.realmTierKm * gp.tierFactor;   /* towns become tier 2 / 3 / 4 sooner */
      if (gp.capitalKm > 0) g3.capitalKm = gp.capitalKm;
      if (Object.keys(g3).length) k = Object.assign({}, k, g3);
    }
    nodes.forEach(function (n) { if (n.k > 0) { var rk = realmOf(n.k), c = capOf[rk]; if (!c || n.t < c.t || (n.t === c.t && (n.pop || 0) > (c.pop || 0))) capOf[rk] = n; } });
    nodes.forEach(function (n) {
      var nk = realmOf(n.k); if (!(n.k > 0) || nk === 18 || !REALM_CIV[nk]) return;   /* own-country towns are neutral city-states: attackable too (the home site itself is closer than realmMinKm) */
      var km = Math.hypot(n.x - home.x, n.y - home.y) * cellKm, rank = X.rankOf(n.t, n.pop, capOf[nk] === n && nk !== homeRegion), tier = X.tierFor(km, n.t <= 2 ? rank : 'town', k);   /* only a real city's capital is tier 2 at least: a small capital (Pamplona) near home stays a tier 1 first town */
      if (!tier) return;
      out.push({ id: n.id, name: n.n, k: nk, t: n.t, rank: rank, tier: tier, civ: REALM_CIV[nk], km: km, men: X.garrisonSize(rank, tier, k), x: n.x, y: n.y, own: nk === homeRegion });
    });
    out.sort(function (a, b) { return a.km - b.km || (a.id < b.id ? -1 : 1); });
    X.fortify(out, k);
    return out;
  };
  /* PURE. The fort level of a town: 0 none (hamlet / village, or closer than fortMinKm), 2 walled town, 3 city fortress, 4 capital; +1 for distance tier 3 and up; capped by the distance (no fortress under fortNoT3Km, no capital-grade under fortNoT4Km). */
  X.fortLevel = function (rank, tier, km, k) {
    k = k || K; if (!k.fortEnabled || !(km >= k.fortMinKm)) return 0;
    var b = rank === 'capital' ? 4 : rank === 'city' ? 3 : rank === 'town' ? 2 : 0; if (!b) return 0;
    var l = Math.min(4, b + (tier >= 3 ? 1 : 0));
    if (km < k.fortNoT3Km) l = Math.min(l, 2); else if (km < k.fortNoT4Km) l = Math.min(l, 3);
    return l;
  };
  /* PURE. Sets ft (fort level) and gt (the garrison / reward tier: the larger of the distance tier and the fort level) on every planned town (sorted by distance) and men from gt.
     GUARANTEE: when no fortified town lies within fortGuaranteeKm, the nearest village / hamlet between fortMinKm and fortPromoteMaxKm is promoted to a small walled fort 2. */
  X.fortify = function (towns, k) {
    k = k || K; var any = false, i, t, pick = null, g = k.fortFirstKm > 0 ? k.fortFirstKm : k.fortGuaranteeKm;   /* the difficulty's distance: Easy 120, Medium 80, Hard 50 */
    towns.forEach(function (t) { t.ft = X.fortLevel(t.rank, t.tier, t.km, k); if (t.ft && t.km <= g) any = true; });
    if (k.fortEnabled && !any) {   /* the nearest unfortified town inside the radius; when the baked map has none that close, the nearest one there is */
      for (i = 0; i < towns.length && !pick; i++) { t = towns[i]; if (!t.ft && t.km >= k.fortMinKm && t.km <= g) pick = t; }
      for (i = 0; i < towns.length && !pick; i++) { t = towns[i]; if (!t.ft && t.km >= k.fortMinKm && t.km <= k.fortPromoteMaxKm) pick = t; }
      if (pick) { pick.ft = 2; pick.promoted = 1; }
    }
    if (k.fortEnabled && k.capitalKm > 0) {                        /* a capital-grade fortress is reachable inside capitalKm (Hard 250) ... */
      var capPick = null, city = null;
      towns.forEach(function (t) {
        if (t.km < k.fortNoT3Km || t.km > k.capitalKm) return;     /* ... never under the level-3 floor (Hard 60) */
        if (t.rank === 'capital') { if (!capPick || t.km < capPick.km) capPick = t; }
        else if (t.rank === 'city' && (!city || (t.t | 0) < (city.t | 0) || ((t.t | 0) === (city.t | 0) && t.km < city.km))) city = t;
      });
      capPick = capPick || city;                                   /* nearest capital, else the largest city (lower t = bigger) */
      if (capPick) capPick.ft = 4;
    }
    towns.forEach(function (t) { t.gt = t.ft >= 2 ? Math.max(t.tier, t.ft) : t.tier; t.men = X.garrisonSize(t.rank, t.gt, k); });
    return towns;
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
  function rec(id) { return S.rec[id] || (S.rec[id] = { sp: 0, cl: 0, cap: 0, at: 0, acc: 0, pend: 0, cs: 0, pl: 0, hostile: 0, indep: 0, done: 0, gd: 0, pays: 0, rz: 0, rzT: 0, rzp: 0, razing: 0, reb: 0 }); }
  function blank() { return { v: 1, rec: {}, sub: {}, st: { cap: 0, destroyed: 0, paid: 0, plundered: 0, revolts: 0, razed: 0 } }; }
  function playable(t) {
    try { if (typeof MS_ON !== 'undefined' && (t === 'mxbow' || t === 'mlong' || t === 'jn' || t === 'mhc') && !MS_ON[t]) return 'archer'; if (t === 'hob' && typeof HOB_ON !== 'undefined' && !HOB_ON) return 'knight'; } catch (_) {}
    return t;
  }
  function strHash(s) { var h = 2166136261; for (var i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; }

  X.init = function (o) {
    var k = kk(), w = o.world, regs = {}, st0 = o.state && o.state.v === 1 ? o.state : null, s = blank(), id;
    if (st0) {
      for (id in (st0.rec || {})) { var r = st0.rec[id]; if (r && typeof r === 'object') s.rec[id] = { sp: r.sp ? 1 : 0, cl: isFinite(r.cl) ? +r.cl : 0, cap: r.cap ? 1 : 0, at: isFinite(r.at) ? +r.at : 0, acc: r.acc > 0 ? +r.acc : 0, pend: r.pend > 0 ? r.pend | 0 : 0, cs: 0, pl: isFinite(r.pl) ? +r.pl : 0, hostile: r.hostile ? 1 : 0, indep: r.indep ? 1 : 0, rz: r.rz ? 1 : 0, rzT: isFinite(r.rzT) ? +r.rzT : 0, rzp: r.rzp > 0 ? +r.rzp : 0, razing: r.razing ? 1 : 0, reb: r.reb ? 1 : 0, done: r.done ? 1 : 0, gd: isFinite(r.gd) ? +r.gd : 0, pays: r.pays | 0 }; }
      for (id in (st0.sub || {})) if (st0.sub[id]) s.sub[+id] = 1;
      if (st0.st) s.st = { cap: st0.st.cap | 0, destroyed: st0.st.destroyed | 0, paid: st0.st.paid | 0, plundered: st0.st.plundered | 0, revolts: st0.st.revolts | 0, razed: st0.st.razed | 0 };
    }
    ((w.manifest && w.manifest.regions) || []).forEach(function (r) { regs[r.id] = r.name; });
    var hn = w.nodes.filter(function (n) { return Math.abs(n.x - o.home.x) < 0.5 && Math.abs(n.y - o.home.y) < 0.5; })[0], homeRegion = hn ? realmOf(hn.k) : 0; regs[12] = 'Spain'; regs[17] = 'Italy';
    var extra = [];
    try {                                                          /* Hard: one frontier outpost of the nearest hostile realm, before the plan and the window; the shared world is never modified */
      var avoid = []; try {
        var cc = root.PE_RENC && root.PE_RENC.clearCells ? root.PE_RENC.clearCells() : null;   /* the room each place needs, in world cells (roamenc.js) */
        ((root.PE_RENC && root.PE_RENC.list) ? root.PE_RENC.list() : []).forEach(function (p) {
          avoid.push({ x: p.cx, y: p.cy, r: cc && cc[p.kind] ? cc[p.kind] : 3 });
        });
      } catch (_) {}
      var op = X.frontierNode(w, w.nodes, o.home, homeRegion, k, null, avoid);
      if (op) { op.n = T('Outpost'); extra.push(op); }
    } catch (_) {}
    var towns = k.realmEnabled ? X.plan(w.nodes.concat(extra), o.home, homeRegion, k) : [];
    S = Object.assign(s, { towns: towns, byId: {}, regions: regs, civ: o.civ, home: o.home, homeRegion: homeRegion, st$: null, site: null, bk: null, lastT: 0, tkT: 0, stT: 0, sig: '' });
    S.extra = extra;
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
  X.stats = function () { return S ? { captured: S.st.cap, destroyed: S.st.destroyed, paid: S.st.paid, plundered: S.st.plundered, revolts: S.st.revolts, razed: S.st.razed } : null; };
  X.recRef = function (id) { return S && S.rec[id] || null; };   /* the live record (fortify.js) */
  X.resetSite = function (id) { var r = S && S.rec[id]; if (!r || r.cap) return false; r.sp = 0; return true; };   /* the garrison rolls again at the next wake / spawn (fortify.js lazy re-roster) */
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
  /* Discovered ground only. A spawned garrison (r.sp) or a captured town (r.cap) is not sight: the chunk
     wakes inside the live window, so counting it listed an enemy town the player had never seen. On frame 1
     that was Glasgow, "Fortified town: needs siege", under fog (QA finding F06). A capture needs no entry
     here: the Targets list skips captured towns and the tributaries list names them. */
  function seen(st, t) {
    var EN = root.PE_ENDLESS; return !!(EN && EN.discovered && EN.discovered(t.gx, t.gy));
  }

  /* ---------------------------------------------------------------- stance: war, peace, surprise */
  function atWar(realm) { var d = D(); return !!(d && d.stance(realm) === 'enemy'); }
  /* own-country towns and revolted towns are independent city-states: their war is per TOWN; the towns of another realm follow that realm's stance */
  function townWar(t) { var r = S.rec[t.id]; return t.own || (r && r.indep) ? !!(r && r.hostile) : atWar(t.k); }
  X.hostile = function (id) { var t = S && S.byId[id]; return !!(t && townWar(t)); };
  function members(id) { var out = []; if (typeof units !== 'undefined') units.forEach(function (u) { if (u.gar === id && !u.dead) out.push(u); }); return out; }
  function sleepers(id) { var n = 0, st = PW().state(); st.dormant.forEach(function (r) { r.units.forEach(function (u) { if (u.gar === id && !u.dead) n++; }); }); return n; }
  function liveCount(id) { return members(id).length + sleepers(id); }
  X.garrison = function (id) { return S ? liveCount(id) : 0; };
  function flip(realm) {                                           /* the first hostile act: Neutral (or Ally) -> Enemy, once, with the horn */
    var d = D(); if (!d || realm <= 0 || d.stance(realm) === 'enemy') return false;
    d.set(realm, 'enemy'); say(T('War: {0}', regionName(realm))); horn(); return true;
  }
  function flipTown(t) {                                           /* the first hostile act against a town: its realm (foreign) or the town alone (own country, revolted) */
    var r = rec(t.id); if (t.own || r.indep) { if (r.hostile) return false; r.hostile = 1; say(T('War: {0}', t.name)); horn(); return true; }
    return flip(t.k);
  }
  /* index.html damage(): a unit of the neutral realm was hit by one of yours. Its town holds for realmSurpriseSec (the free first strike); the rest of the realm is hostile at once. */
  X.provoked = function (u) {
    if (!S || !u || !u.gar) return;
    var t = S.byId[u.gar]; if (!t || X.captured(t.id)) return;
    var k = kk(); flipTown(t); rec(t.id).hold = (typeof time === 'number' ? time : 0) + k.realmSurpriseSec; sync(true);
  };
  function holdOn(r) { return !!(r && r.hold && typeof time === 'number' && time < r.hold); }
  function sync(force) {                                           /* peace flags of every garrison man: neu = you may not auto-attack him, peace = he does not attack */
    if (typeof units === 'undefined') return;
    units.forEach(function (u) {
      if (!u.gar || u.dead) return; var t = S.byId[u.gar]; if (!t) return;
      var war = townWar(t), hold = holdOn(S.rec[t.id]);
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
    var r = rec(t.id), k = kk(), ros = r.reb ? X.garrisonRoster('hamlet', 1, t.civ, k) : X.garrisonRoster(t.rank, (t.gt||t.tier), t.civ, k), types = [];
    if (!r.reb && root.PE_FORT) { try { ros = root.PE_FORT.roster(ros, t); } catch (_) {} }   /* fortify.js: siege defenders of a fortress */
    Object.keys(ros).sort().forEach(function (ty) { for (var i = 0; i < ros[ty]; i++) types.push(ty); });
    var slots = slotsFor(t, st, types.length), war = townWar(t);
    types.forEach(function (ty, i) {
      var p = slots[i % Math.max(1, slots.length)] || [Math.floor(t.gx - st.ox), Math.floor(t.gy - st.oy)], u = mkUnit(1, playable(ty), p[0] + 0.5, p[1] + 0.5);
      u.gar = t.id; u.slot = i; u.face = (i & 1) ? 1 : -1; u.px = p[0] + 0.5; u.py = p[1] + 0.5;
      applyStance(u, 'def'); u.leash = (root.PE_FORT && root.PE_FORT.leash(t, k.realmLeash)) || k.realmLeash; u.sallyT = 1e12; u.neu = !war; u.peace = !war;
    });
    r.sp = 1; r.cl = 0; r.done = 0; r.cs = 0; r.ch = 0; return types.length;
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
  function revolt(t) {                                             /* a tributary nobody guards turns Neutral again with a fresh garrison; you may subjugate it again */
    var r = rec(t.id); r.cap = 0; r.sp = 0; r.cl = 0; r.done = 0; r.indep = 1; r.hostile = 0; r.pend = 0; r.acc = 0; r.cs = 0; r.ch = 0; S.st.revolts++;
    say(T('{0} rises against you', t.name)); try { if (root.PE_ROAM && PE_ROAM.save) PE_ROAM.save(); } catch (_) {}
  }
  function guarded(k) {                                            /* the towns a soldier of yours is within realmGuardKm of right now (live soldiers; 1 tile = 1 km) */
    var st = PW().state(), out = {}, sol = units.filter(function (u) { return u.team === 0 && !u.dead && u.type !== 'vill' && u.type !== 'monk' && !u.animal; });
    S.towns.forEach(function (t) { var r = S.rec[t.id]; if (!r || !r.cap || t.gx === undefined) return; if (sol.some(function (u) { return Math.hypot(u.x + st.ox - t.gx, u.y + st.oy - t.gy) <= k.realmGuardKm; })) out[t.id] = 1; });
    return out;
  }
  function addG(n) { res[0].g += n; if (S.lastG !== undefined) S.lastG += n; }   /* gold this module pays does not count as your own income */
  function income10() { return (S.inc || []).reduce(function (a, e) { return a + e[1]; }, 0); }
  function rankIdx(t, k) {                                         /* 0 = the richest tributary */
    var base = X.tributeOf(t.rank, (t.gt||t.tier), k).gold, n = 0; S.towns.forEach(function (o) { var r = S.rec[o.id]; if (!r || !r.cap || o === t) return; var b = X.tributeOf(o.rank, (o.gt||o.tier), k).gold; if (b > base || (b === base && o.id < t.id)) n++; }); return n;
  }
  function tributeTick(dt) {
    var k = kk(), iv = X.intervalSec(k), g = null;
    if (typeof res !== 'undefined') { if (S.lastG === undefined) S.lastG = res[0].g; var dg = res[0].g - S.lastG; S.lastG = res[0].g; S.inc = S.inc || []; S.paidTr = S.paidTr || []; if (dg > 0) S.inc.push([time, dg]); S.inc = S.inc.filter(function (e) { return time - e[0] <= 600; }); S.paidTr = S.paidTr.filter(function (e) { return time - e[0] < iv; }); }
    S.towns.forEach(function (t) { var r = S.rec[t.id]; if (r && r.rz && X.rebuildDue(r.rzT, time, k)) rebuild(t); });
    if (!S.gdT || time - S.gdT >= 1 || time < S.gdT) { S.gdT = time; try { g = guarded(k); } catch (_) { g = null; } }
    S.towns.forEach(function (t) {
      var r = S.rec[t.id]; if (!r || !r.cap) return;
      if (g && g[t.id]) r.gd = time;
      var adv = X.tributeAdvance(r.acc, dt, iv); r.acc = adv.acc;
      for (var i = 0; i < adv.n; i++) {
        if (!X.revoltHalf(time - (r.gd || 0), k)) {                /* no tribute while the revolt countdown is past half */
          var tr = X.tributeOf(t.rank, (t.gt||t.tier), k), idx = rankIdx(t, k), win = S.paidTr.filter(function (e) { return time - e[0] < iv; }).reduce(function (a, e) { return a + e[1]; }, 0), gold = X.tributePay(tr.gold, idx, win, X.tributeCap(income10(), k), k);
          if (gold > 0) { addG(gold); S.st.paid += gold; S.paidTr.push([time, gold]); X.lastTribute = { id: t.id, gold: gold, at: clock() }; say(T('Tribute from {0}: +{1} gold', t.name, gold)); }
          r.pays = (r.pays | 0) + 1; if (tr.men && X.conscriptDue(r.pays, k)) r.pend = Math.min(k.realmConscriptCap, (r.pend | 0) + 1);
        }
        if (X.revoltDue(time - (r.gd || 0), k) && X.revoltRoll(t.id, r.pays + i + 1, k)) { revolt(t); break; }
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
  function fieldsOf(t) { var idx = S.site && S.site[t.id] ? S.site[t.id].idx : -1; return buildings.filter(function (b) { return b.scenery && b.type === 'farm' && !b.enc && b.site === idx && !b.dead; }); }
  function claimFields(t) {                                        /* a subjugated town's fields work for you: every scenery farm of its site is claimed (index.html claimFree, quietly) */
    var l = fieldsOf(t); if (!l.length) return 0;
    l.forEach(function (b) { b.team = 0; b.scenery = false; b.free = false; b.claimed = true; b.hp = b.maxhp = DEFS.farm.hp; b.flash = 0; try { if (PW().claim) PW().claim(b); } catch (_) {} });
    try { recalcPop(); } catch (_) {}
    return l.length;
  }
  X.stockText = function (st) { var o = []; [['g', 'gold'], ['f', 'food'], ['w', 'wood'], ['s', 'stone']].forEach(function (p) { if (st[p[0]] > 0) o.push(st[p[0]] + ' ' + T(p[1])); }); return o.join(', '); };
  function reset$(t) { var r = rec(t.id); r.cs = 0; r.ch = 0; hideChoice(); return r; }
  /* the garrison is dead and you held the centre: ONE small card, two big buttons (PLUNDER now, or SUBJUGATE for tribute); walking away chooses nothing and the garrison regrows */
  function plunder(st, t, k) {
    var r = rec(t.id), now = clock(), av = X.stockAvail(t.rank, (t.gt||t.tier), r.pl, now, k);
    addG(av.g); res[0].f += av.f; res[0].w += av.w; res[0].s += av.s; S.st.paid += av.g; r.pl = now; r.done = 1; r.ch = 0; r.cs = 0; hideChoice();
    flipTown(t); S.st.plundered++;
    texts.push({ x: t.gx - st.ox + 0.5, y: t.gy - st.oy - 1, str: X.stockText(av), t: 0, col: '#ffd27a' });
    say(T('You plundered {0}: {1}', t.name, X.stockText(av) || T('nothing'))); horn();
    X.lastPlunder = { id: t.id, got: av, at: now };
    try { if (root.PE_ROAM && PE_ROAM.save) PE_ROAM.save(); } catch (_) {}
  }
  function subjugate(st, t, k) {
    var r = rec(t.id); r.cap = 1; r.at = clock(); r.acc = 0; r.cs = 0; r.ch = 0; r.cl = 0; r.done = 1; r.gd = typeof time === 'number' ? time : 0; r.pays = 0; hideChoice(); S.st.cap++;
    flipTown(t);
    var purse = X.subjugatePurse(t.rank, (t.gt||t.tier), k); addG(purse); S.st.paid += purse;
    texts.push({ x: t.gx - st.ox + 0.5, y: t.gy - st.oy - 1, str: purse + ' ' + T('gold'), t: 0, col: '#ffd27a' });
    var tr = X.tributeOf(t.rank, (t.gt||t.tier), k), nf = claimFields(t);
    try { var E = root.PE_ENDLESS; if (E && E.discoverDisc) E.discoverDisc(t.gx, t.gy, k.realmRevealR); } catch (_) {}
    if (t.rank === 'capital' && !t.own && !S.sub[t.k]) { S.sub[t.k] = 1; say(T('{0} is subdued', regionName(t.k))); }
    say(T('You captured {0}: +{1} gold tribute every {2} min', t.name, tr.gold, k.realmTributeIntervalMin)); horn();
    X.lastCapture = { id: t.id, purse: purse, fields: nf, at: r.at };
    try { if (root.PE_RATING_LOCAL) root.PE_RATING_LOCAL.fight('town', t.id, true, { tier: t.tier, rank: t.rank }); } catch (_) {}   /* the hidden local rating (ratinglocal.js) */
    try { if (root.PE_ROAM && PE_ROAM.save) PE_ROAM.save(); } catch (_) {}
  }
  X.pending = function () { return S && S.choice || null; };
  /* which: 'plunder' | 'subjugate'; only while the garrison is dead, you hold the centre (the card is up) and nothing was chosen yet for this fall of the garrison */
  X.choose = function (which, id) {
    id = id || (S && S.choice); var t = S && S.byId[id], r = t && S.rec[id], st = PW() && PW().state(); if (!t || !r || !st || r.cap || r.done || !r.cl) return false;
    var k = kk(); if (which === 'plunder') plunder(st, t, k); else if (which === 'subjugate') subjugate(st, t, k); else if (which === 'raze') startRaze(t); else return false; S.choice = null; return true;
  };
  function ruinRole(role) { return role === 'wall' || role === 'tower' || role === 'gate'; }
  X.keepPart = function (siteId, p) { var r = S && S.rec[siteId]; return !(r && r.rz) || ruinRole(p.role); };   /* window.js: a razed town keeps only its broken walls, towers and gates */
  X.razed = function (id) { var r = S && S.rec[id]; return !!(r && r.rz); };
  function costOf(ty) { return typeof DEFS !== 'undefined' && DEFS[ty] ? DEFS[ty].cost : null; }
  X.razeValue = function (id) {                                    /* gold a raze pays: realmRazeFrac of the cost of every part of the town (cached) */
    var t = S && S.byId[id], st = PW() && PW().state(); if (!t || !st) return 0; if (t.rzv !== undefined) return t.rzv; sites(st); var si = S.site[id]; if (!si) return 0;
    var parts = PW().cityOf(st, si).parts; t.rzv = X.razeGold(parts.map(function (p) { return p.type; }), costOf, kk()); return t.rzv;
  };
  /* how far from the centre a man still counts as burning the place: past the town's own wall ring when it has one, so the party
     that just stormed the gate and killed the garrison can also stand outside and put it to the torch */
  function razeR(t, k) {
    var base = (k || kk()).realmRazeR, pad = (k || kk()).realmRazeRPad || 0, st = PW() && PW().state(); if (!t || !st) return base;
    var cx = t.gx - st.ox + 0.5, cy = t.gy - st.oy + 0.5, R = 0;
    if (typeof buildings !== 'undefined') buildings.forEach(function (b) {
      if (!b || b.dead || !b.fort || b.gar !== t.id || !(b.frole === 'wall' || b.frole === 'gate' || b.frole === 'tower')) return;
      var x0 = b.tx !== undefined ? b.tx : b.cx, y0 = b.ty !== undefined ? b.ty : b.cy, sz = b.size || 1;   /* a window building's tx/ty are WINDOW tiles, the town centre is converted to them */
      R = Math.max(R, Math.abs(x0 - cx), Math.abs(x0 + sz - cx), Math.abs(y0 - cy), Math.abs(y0 + sz - cy));
    });
    return R > 0 ? Math.max(base, Math.ceil(R + pad)) : base;
  }
  X.razeR = razeR;                                             /* exposed so a test can ask what the rule is on this town */
  function startRaze(t) { var r = rec(t.id); r.razing = 1; r.ch = 0; r.cs = 0; flipTown(t); hideChoice(); say(T('Razing {0}: keep 8 soldiers at the walls', t.name)); }
  function razeDone(st, t, k) {
    var r = rec(t.id), now = clock(), av = X.stockAvail(t.rank, (t.gt||t.tier), r.pl, now, k), gold = X.razeValue(t.id);
    addG(av.g + gold); res[0].f += av.f; res[0].w += av.w; res[0].s += av.s; S.st.paid += av.g + gold;
    r.rz = 1; r.rzT = typeof time === 'number' ? time : 1; r.razing = 0; r.rzp = 0; r.done = 1; r.pl = now; r.cap = 0; r.cs = 0; S.st.razed++;
    var idx = S.site && S.site[t.id] ? S.site[t.id].idx : -1, n = 0;
    claimFields(t);
    buildings.forEach(function (b) { if (b.scenery && b.site === idx && !b.dead && !ruinRole(b.role)) { b.dead = true; try { gridBlock(b, false); } catch (_) {} n++; } });
    try { PW().rebuildIndex(); } catch (_) {}
    texts.push({ x: t.gx - st.ox + 0.5, y: t.gy - st.oy - 1, str: (av.g + gold) + ' ' + T('gold'), t: 0, col: '#ffd27a' });
    say(T('{0} is razed: +{1} gold', t.name, av.g + gold)); horn(); X.lastRaze = { id: t.id, gold: gold, stock: av, razedParts: n, at: now };
    try { if (root.PE_ROAM && PE_ROAM.save) PE_ROAM.save(); } catch (_) {}
  }
  function rebuild(t) {                                            /* the AI re-founds a fresh weak settlement on the ruins (tier 1 hamlet garrison, neutral) */
    var r = rec(t.id); r.rz = 0; r.rzT = 0; r.sp = 0; r.cl = 0; r.done = 0; r.reb = 1; r.indep = 1; r.hostile = 0; r.cap = 0; r.pend = 0; r.cs = 0; r.razing = 0; r.rzp = 0;
    say(T('{0} is rebuilt', t.name));
  }
  var card = null, cardCss = false;
  function hideChoice() { S && (S.choice = null); if (card) card.style.display = 'none'; }
  function showChoice(t, k) {
    var r = S.rec[t.id]; S.choice = t.id; if (!doc) return;
    if (!cardCss) { cardCss = true; var sty = doc.createElement('style'); sty.textContent = '#rlmChoice{position:fixed;z-index:43;left:50%;top:calc(58px + env(safe-area-inset-top));transform:translateX(-50%);width:min(340px,calc(100vw - 20px));box-sizing:border-box;background:rgba(10,14,9,.95);border:1px solid #c9a253;border-radius:12px;padding:8px 10px 10px;box-shadow:0 6px 20px rgba(0,0,0,.6);font:12px/1.3 Palatino,Georgia,serif;color:#efe8d6;display:none}#rlmChoice b{display:block;color:#ecd29a;font-size:14px;margin-bottom:6px}#rlmChoice button{display:block;width:100%;min-height:46px;margin:4px 0 0;padding:6px 10px;font:700 13px Palatino,Georgia,serif;color:#fff3d0;border-radius:10px;cursor:pointer;touch-action:manipulation;text-align:left}#rlmChoice .rlmP{background:#8e2a22;border:1px solid #e0a27a}#rlmChoice .rlmS{background:#7a5a1c;border:1px solid #c9a253}#rlmChoice .rlmR{background:#3a3a3a;border:1px solid #bdb59f}#rlmChoice small{display:block;font-weight:400;color:#f0e4c2}'; doc.head.appendChild(sty); }
    if (!card) { card = doc.createElement('div'); card.id = 'rlmChoice'; ['pointerdown', 'touchstart', 'mousedown'].forEach(function (n) { card.addEventListener(n, function (ev) { ev.stopPropagation(); }); });
      card.addEventListener('click', function (ev) { ev.stopPropagation(); var b = ev.target.closest && ev.target.closest('button[data-c]'); if (b) X.choose(b.getAttribute('data-c')); }); doc.body.appendChild(card); }
    var av = X.stockAvail(t.rank, (t.gt||t.tier), r.pl, clock(), k), tr = X.tributeOf(t.rank, (t.gt||t.tier), k);
    card.innerHTML = '<b>' + esc(t.name) + '</b><button type="button" class="rlmP" data-c="plunder">' + esc(T('Plunder')) + '<small>' + esc(X.stockText(av) || T('nothing')) + '</small></button><button type="button" class="rlmS" data-c="subjugate">' + esc(T('Subjugate')) + '<small>' + esc(T('Tribute: {0} gold every {1} min', tr.gold, k.realmTributeIntervalMin)) + '</small></button><button type="button" class="rlmR" data-c="raze">' + esc(T('Raze')) + '<small>' + esc(T('Wipe it out: +{0} gold and the stockpile, no tribute', X.razeValue(t.id))) + '</small></button>';
    card.style.display = 'block';
  }
  function work(st, t, k, dt) {
    var r = S.rec[t.id]; if (!r) return;
    if (r.rz) return;                                              /* ruins: nothing lives here until the AI re-founds it (rebuild, below) */
    if (r.cap) { spawnConscripts(st, t); claimFields(t); return; }
    if (!r.sp) { if (r.indep) spawn(st, t); return; }
    if (r.cl && X.regrowDue(r.cl, clock(), k) && !ownNear(st, t, 10)) { spawn(st, t); return; }
    var live = members(t.id), left = live.length + sleepers(t.id);
    if (!left) {
      if (!r.cl) { r.cl = clock(); S.st.destroyed++; say(T('Garrison of {0} destroyed', t.name)); try { sfx('ok'); } catch (_) {} }
      if (r.razing) {
        var rr = razeR(t, k), sol = units.filter(function (u) { return u.team === 0 && !u.dead && !u.garrisoned && u.type !== 'vill' && u.type !== 'monk' && !u.animal && Math.hypot(u.x - (t.gx - st.ox + 0.5), u.y - (t.gy - st.oy + 0.5)) <= rr; });
        var siege = sol.some(function (u) { return u.type === 'ram' || (DEFS[u.type] && (DEFS[u.type].siege || DEFS[u.type].engine)); }), rs = X.razeStep(r.rzp, dt, sol.length, siege, k);
        r.rzp = rs.t; if (rs.done) razeDone(st, t, k); return;
      }
      if (r.done) return;                                          /* this fall of the garrison was already settled (plunder or subjugation): no double reward */
      var h = holder(st, t, k);
      if (r.ch) { if (!h) { r.chT = (r.chT || 0) + dt; if (r.chT > 8) { r.ch = 0; r.cs = 0; r.chT = 0; hideChoice(); } } else r.chT = 0; return; }
      var step = X.captureStep(r.cs, dt, h, false, k); r.cs = step.t;
      if (h) flipTown(t);
      if (step.done) { r.ch = 1; r.chT = 0; showChoice(t, k); }
      return;
    }
    r.cs = 0; if (r.ch) { r.ch = 0; hideChoice(); } if (r.razing) { r.razing = 0; r.rzp = 0; }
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
    S.towns.forEach(function (t) { var r = S.rec[t.id]; if (r && r.cap) list.push({ id: t.id, rank: t.rank, tier: (t.gt||t.tier), acc: r.acc, pend: r.pend }); });
    S.towns.forEach(function (t) { var r = S.rec[t.id]; if (r && r.rz && r.rzT > 0) r.rzT = Math.min(r.rzT - sec * k.realmAwayScale, r.rzT); });
    if (!list.length) return null; var out = X.awayTribute(list, sec, k);
    out.per.forEach(function (p) { var r = S.rec[p.id]; r.acc = p.acc; r.pend = p.pend; });
    if (out.gold > 0) { addG(out.gold); S.st.paid += out.gold; say(T('Your tributary towns paid {0} gold while you were away', out.gold)); }
    X.lastAway = out; return out;
  };

  /* ---------------------------------------------------------------- Targets (the Map), nearest first */
  X.minesText = function (id) {                                    /* gold and stone nodes inside the town's radius: known while its ground is in the window */
    var t = S && S.byId[id], st = PW() && PW().state(); if (!t || !st || t.gx === undefined || !awake(st, t) || typeof resources === 'undefined') return '';
    var cx = t.gx - st.ox, cy = t.gy - st.oy, g = 0, s2 = 0, R = kk().realmMineR;
    resources.forEach(function (q) { if (q.dead || (q.kind !== 'gold' && q.kind !== 'stone') || !(q.amt > 0)) return; if (Math.hypot(q.gx - cx, q.gy - cy) <= R) { if (q.kind === 'gold') g++; else s2++; } });
    var o = []; if (g) o.push(g + ' ' + T('gold')); if (s2) o.push(s2 + ' ' + T('stone')); return o.join(', ');
  };
  function info(t, from, st) {
    var r = S.rec[t.id], k = kk(), tr = X.tributeOf(t.rank, (t.gt||t.tier), k), cp = !!(r && r.cap), av = X.stockAvail(t.rank, (t.gt||t.tier), r && r.pl, clock(), k);
    return { id: t.id, town: true, name: t.name, realm: regionName(t.k), realmId: t.k, tier: t.tier, gt: t.gt || t.tier, fort: t.ft | 0, rank: t.rank, force: t.men, gx: t.gx, gy: t.gy, dist: from ? Math.hypot(t.gx - from.gx, t.gy - from.gy) : t.km,
      tribute: tr.gold, captured: cp, hostile: townWar(t), own: !!t.own, plunder: av, plunderText: X.stockText(av), purse: X.subjugatePurse(t.rank, (t.gt||t.tier), k), mines: X.minesText(t.id), razed: !!(r && r.rz), left: cp ? 0 : (r && r.sp ? liveCount(t.id) : t.men) };
  }
  X.targets = function (from) {                                    /* discovered enemy towns (not yet captured), nearest first */
    var st = PW() && PW().state(); if (!S || !st) return []; sites(st); var out = [];
    S.towns.forEach(function (t) { if (t.gx === undefined || X.captured(t.id) || !seen(st, t)) return; out.push(info(t, from, st)); });
    out.sort(function (a, b) { return a.dist - b.dist || (a.id < b.id ? -1 : 1); }); return out;
  };
  X.tributaries = function () {
    var st = PW() && PW().state(); if (!S || !st) return []; sites(st); var out = [];
    S.towns.forEach(function (t) { if (X.captured(t.id)) { var i = info(t, null, st); i.pend = S.rec[t.id].pend | 0; out.push(i); } });
    return out;
  };
  X.purseFor = function (id) { var t = S && S.byId[id]; return t ? X.subjugatePurse(t.rank, (t.gt||t.tier), kk()) : 0; };
  X.plunderOf = function (id) { var t = S && S.byId[id], r = t && S.rec[id]; return t ? X.stockAvail(t.rank, (t.gt||t.tier), r && r.pl, clock(), kk()) : null; };
  X.forcePower = function (id) {                                   /* power of the garrison still standing (its roster x left / planned), the pure unit power of home.js */
    var t = S && S.byId[id], H = root.PE_HOME; if (!t || !H || !H.raidUnitPower) return 0;
    var ros = X.garrisonRoster(t.rank, (t.gt||t.tier), t.civ, kk()), p = 0, u, r = S.rec[id]; for (u in ros) p += ros[u] * H.raidUnitPower(u);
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
    var pips = new Array((t.gt||t.tier) + 1).join('●');
    var fl = t.fort >= 2 && root.PE_FORT ? ' <span class="rtNo" style="color:#e5a85a">\u2656 ' + esc(root.PE_FORT.label(t.fort)) + '</span>' : '';
    return '<div class="rtRow" data-row="' + esc(t.id) + '"><div><span class="rtPips">' + pips + '</span> <b>' + esc(t.name) + '</b> <span class="rtNo">' + esc(t.realm) + '</span>' + fl + '<br><span class="rtNo">' + T('{0} km', Math.round(t.dist)) +
      '</span> · <span class="rtNo">' + (t.left === 1 ? T('1 man') : T('{0} men', t.left)) + '</span> · <span class="rtNo">' + T('Tribute: {0} gold every {1} min', t.tribute, kk().realmTributeIntervalMin) + '</span><br><span class="rtNo">' + T('Plunder: {0}', t.plunderText || T('nothing')) + (t.mines ? ' \u00b7 ' + T('Mines: {0}', t.mines) : '') + '</span></div><button data-id="' + esc(t.id) + '">' + T('Send group') + '</button></div>';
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
    return (i.fort >= 2 && root.PE_FORT ? root.PE_FORT.label(i.fort) + ' \u00b7 ' : '') + (i.own ? T('Neutral town') : T('Enemy town of {0}', i.realm)) + ' \u00b7 ' + (i.left === 1 ? T('1 man') : T('{0} men', i.left)) + ' \u00b7 ' + T('Plunder: {0}', i.plunderText || T('nothing')) + ' \u00b7 ' + T('Tribute: {0} gold every {1} min', i.tribute, kk().realmTributeIntervalMin);
  };
  /* the big map: a banner and a tower on every town that holds a garrison (gold flag when it is yours) */
  X.mapIcon = function (c, Xp, Yp, r, n, sc) {
    if (!S) return; var t = S.byId[n.id]; if (!t) return; var cp = X.captured(t.id), h = r + 9;
    c.save(); c.lineWidth = 1.2; c.strokeStyle = '#1b0a08'; c.fillStyle = cp ? '#e0b25a' : '#b8322a';
    c.beginPath(); c.moveTo(Xp, Yp - r); c.lineTo(Xp, Yp - h); c.stroke();
    c.beginPath(); c.moveTo(Xp, Yp - h); c.lineTo(Xp + 8, Yp - h + 2.5); c.lineTo(Xp + 5.5, Yp - h + 5.5); c.lineTo(Xp + 8, Yp - h + 8.5); c.lineTo(Xp, Yp - h + 8.5); c.closePath(); c.fill(); c.stroke();
    if (!cp) { c.fillStyle = '#5b2a22'; c.fillRect(Xp - r - 4, Yp - 3, 3, 6); c.strokeRect(Xp - r - 4, Yp - 3, 3, 6); }
    if (!cp && t.ft >= 2) { c.fillStyle = '#8a8f95'; c.strokeStyle = '#1b0a08'; c.lineWidth = 1.2; var w = 4 + t.ft; c.fillRect(Xp - w - r - 3, Yp - 2 - t.ft, w, w + 2); c.strokeRect(Xp - w - r - 3, Yp - 2 - t.ft, w, w + 2); c.fillStyle = '#1b0a08'; for (var ci = 0; ci < 3; ci++) c.fillRect(Xp - w - r - 3 + ci * (w / 3), Yp - 4 - t.ft, w / 3 - 0.5, 2); }   /* a fortified town: a crenellated tower */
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
      if (!cp) { c.fillStyle = '#e5534b'; for (var i = 0; i < (t.gt||t.tier); i++) { c.beginPath(); c.arc(sx + (i - ((t.gt||t.tier) - 1) / 2) * 7, sy - h - 8, 2.5, 0, 6.2832); c.fill(); c.stroke(); } }
      var rr = S.rec[t.id]; if (rr && rr.razing && rr.rzp > 0) { var fr = Math.min(1, rr.rzp / kk().realmRazeSec); c.save(); c.lineWidth = 5; c.strokeStyle = 'rgba(14,10,4,.7)'; c.beginPath(); c.arc(sx, sy, 26, 0, 6.2832); c.stroke(); c.strokeStyle = '#e5534b'; c.beginPath(); c.arc(sx, sy, 26, -1.5708, -1.5708 + 6.2832 * fr); c.stroke(); c.restore(); }
      c.save(); c.font = '700 12px Palatino,Georgia,serif'; c.lineJoin = 'round'; c.lineWidth = 3.4; c.strokeStyle = 'rgba(14,10,4,.9)'; var txt = t.name + ' · ' + regionName(t.k); c.strokeText(txt, sx, sy - h - 20); c.fillStyle = cp ? '#f1cf7a' : '#f3e6c0'; c.fillText(txt, sx, sy - h - 20); c.restore();
    });
    c.restore();
  };

  /* test hooks */
  X.debug = function () { return S ? { towns: S.towns.length, rec: S.rec, sub: S.sub } : null; };
})(typeof self !== 'undefined' ? self : this);
