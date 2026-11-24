/* Medieval Ages: VIKINGS (slice D3; docs/VIKINGS.md, docs/OVERWORLD_DESIGN.md "Vikings / Nordic realm"). A Viking realm (baked region 26, Scandinavia) that sends a THREAT before it raids.
 *
 *   WHO      the realm of region 26. Default stance Neutral. It is only ACTIVE (threats, raids) for a village whose home lies near a sea (or river) reachable from the Scandinavian coast:
 *            computed from the baked world (sea cells connected to the Nordic coast; rivers that run out of that sea), see build() / eligibility(). An inland home is never threatened.
 *   WHEN     late Feudal Age (PE_OW.econ.tune.vikingLateFeudalMin game minutes, or the Castle Age, whichever first) AND the grace is over (PE_RAID.graceOn). Never in the early game.
 *   THREAT   a card at the minimap rim: "Pay N gold within X minutes or we raid you" (Pay / Refuse, a countdown chip). N = a pure function (demand()) of age, pop, towns, stock and what you
 *            paid before, clamped (min, max, and a share of your stock). PAY = no Viking raid for a cooldown (vikingTruce flag, Viking mercenaries open up); REFUSE or ignore = a LONGBOAT RAID
 *            sails in at the deadline (raid.js model: first one small, telegraphed on the minimap, live fight at home / pure sim away).
 *   RAID     raid.js does the clock, the roster fit, the live raiders and the resolver; this file gives it the Viking roster, the sea route, the landing on the shore nearest the village and the boat.
 *   BOAT     a longboat drawn by the engine (vector placeholder, SPRITE_KEY 'longboat' is where the art agent's set plugs in) sails the telegraphed route, docks at the shore, leaves after the raid.
 *   MERCS    Viking mercenaries (axeman, berserker) in the mercenary camps' hire list while the stance is not Enemy and there is a truce (a paid threat) (PE_VIKING.mercOffers, roamenc.js).
 *   Every knob is PE_OW.econ.tune.viking<Key> (defaults K_DEF). Deterministic: hash(world seed, what, index), never Math.random. Save: the roam sidecar key `vk` (times relative to the clock).
 * API  PE_VIKING: tick() state() exportState() restore(o) reset() demand(inp, K) tune() eligibility() issue(o) pay() refuse() chipText() active() mercOn() mercOffers(P) realmRow(list) revealed()
 *      landing(a, tc) mmDraw(c, Xf, Yf, rim, a) draw(ctx, w2s, time) geo{build, eligibility, landing, route} */
(function (root) {
  'use strict';
  var PW = root.PE_WINDOW, H = root.PE_HOME, doc = root.document; if (!PW || !H) return;
  var X = root.PE_VIKING = {}, S = blank(), tN = 0, cardEl = null, css = false, boats = [], elCache = null;
  var REGION = 26, SPRITE_KEY = 'longboat';
  X.placeholder = true;   /* the boat is drawn by the engine until sprites/longboat exists (SPRITE_KEY) */
  var K_DEF = {
    enabled: true, lateFeudalMin: 12, firstDelayMin: 2, repeatMin: 3, afterRaidMin: 12, threatMin: 5, warnSec: 90, truceMin: 30,
    baseGold: 60, goldPerPop: 3, goldPerTown: 25, goldAgeMul: 0.35, goldGrowth: 0.25, minGold: 50, maxGold: 400, stockPct: 0.75,
    reach: 14, riverReach: 6, riverLen: 60, routeKm: 60, landKm: 26, marchSecPerKm: 0.6, marchMaxS: 150,
    enemyFirstMin: 3, enemyIntervalMin: 10, firstMinMen: 4, archerFrac: 0,   /* the raid theme: 0 = berserkers only (owner 2026-11-23); 0.25 to 0.3 adds the later correction's archer minority */
    footMarchSec: 150, footKm: 60, mercMul: 1.35, mercAxe: 4, mercBerserker: 2, mercVarangian: 2, mercNorman: 2, mercCastleAge: 3, mercNeedsTruce: true
  };
  X.K_DEF = K_DEF;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function OWT() { return (root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.tune) || {}; }
  function R() { return root.PE_ROAM; }
  function RD() { return root.PE_RAID; }
  function now() { return typeof time === 'number' ? time : 0; }
  function clampn(v, a, b) { return v < a ? a : v > b ? b : v; }
  function K(over) {
    var t = OWT(), o = Object.assign({}, K_DEF);
    [t, over].forEach(function (src) { if (!src) return; Object.keys(K_DEF).forEach(function (k) { var v = src['viking' + k.charAt(0).toUpperCase() + k.slice(1)]; if (v !== undefined && v !== null && typeof v === typeof K_DEF[k]) o[k] = v; }); });
    return o;
  }
  X.tune = K;
  function hash(a, b, c) { var h = (Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263) + Math.imul(c | 0, 2246822519)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16; return (h >>> 0) / 4294967296; }
  function rnd(tag, i, j) { return hash(((OWT().seed | 0) ^ (tag * 2654435761 + 977)) | 0, i, j); }   /* a pure function of (world seed, what, index) */
  X.rnd = rnd;
  function on() { var r = R(); return !!(r && r.active && r.ready && !r.demo && PW.state()); }
  function blank() { return { v: 1, n: 0, paid: 0, ref: 0, raids: 0, next: null, truce: false, truceUntil: 0, disc: false, enemyNext: null, th: null, hist: [] }; }
  var DIRS = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east'];
  function dirWord(a) { return DIRS[((Math.round(a / (Math.PI / 4)) % 8) + 8) % 8]; }

  /* ---------------------------------------------------------------- the units (placeholder sprites until the berserker set is wired) ---------------------------------------------------------------- */
  var DEFS_NEW = {
    vaxe: { name: 'Viking Axeman', hp: 90, atk: 11, rng: 1.1, cdr: 1.0, spd: 2.4, cost: { f: 60, g: 45 }, t: 8 },
    berserker: { name: 'Berserker', hp: 140, atk: 15, rng: 1.1, cdr: 0.95, spd: 2.8, cost: { f: 70, g: 100 }, t: 12 },
    varangian: { name: 'Varangian Guard', hp: 170, atk: 17, rng: 1.1, cdr: 0.95, spd: 2.5, cost: { f: 80, g: 130 }, t: 14, minAge: 3 },   /* Norse axe guard of the Byzantine emperors (c. 988), the Dane axe */
    normanknight: { name: 'Norman Knight', hp: 190, atk: 15, rng: 1.2, cdr: 1.2, spd: 3.3, cost: { f: 75, g: 90 }, t: 14, minAge: 3, mounted: true }   /* heavy mounted mercenary, the knight's set */
  };
  X.DEFS_NEW = DEFS_NEW;
  function ensureDefs() {   /* DEFS / DIR_UNIT are the game script's (loaded after this file): called lazily; the berserker takes his own baked set the moment its manifest is loaded */
    try {
      if (typeof DEFS === 'undefined') return false;
      Object.keys(DEFS_NEW).forEach(function (k) { if (!DEFS[k]) DEFS[k] = Object.assign({}, DEFS_NEW[k], { name: T(DEFS_NEW[k].name) }); });
      var spr = root.POCKET_EMPIRES_SPRITES || {};
      if (typeof DIR_UNIT !== 'undefined') { DIR_UNIT.vaxe = 'man_at_arms'; DIR_UNIT.berserker = spr.berserker ? 'berserker' : 'man_at_arms'; DIR_UNIT.varangian = DIR_UNIT.berserker; DIR_UNIT.normanknight = 'knight'; }
      if (typeof BONUS !== 'undefined' && BONUS.pike && !BONUS.pike.normanknight) BONUS.pike.normanknight = BONUS.pike.knight || 3;
      if (typeof SIGHT !== 'undefined') { SIGHT.vaxe = SIGHT.vaxe || 5; SIGHT.berserker = SIGHT.berserker || 5; SIGHT.varangian = SIGHT.varangian || 5; SIGHT.normanknight = SIGHT.normanknight || 6; }
      if (typeof ICON !== 'undefined' && ICON.swords) { ICON.vaxe = ICON.vaxe || ICON.swords; ICON.berserker = ICON.berserker || ICON.swords; ICON.varangian = ICON.varangian || ICON.swords; ICON.normanknight = ICON.normanknight || ICON.knight || ICON.swords; }
      return true;
    } catch (_) { return false; }
  }
  X.ensureDefs = ensureDefs;
  (root.PE_CONTENT = root.PE_CONTENT || []).push(ensureDefs);   /* mp.js's fingerprint() settles these before hashing: the zero-delay timer below can run before or after the lobby opens depending on the engine (measured: 67 keys in WebKit, 63 in Chromium) */
  /* DEFS is declared by an inline script that runs after this file, and a zero-delay timer lands after it in
     one engine and before it in another (measured 2026-11-23: WebKit had the four units at load, Chromium kept
     63 DEFS keys instead of 67, and two clients in a private match then reported different build fingerprints
     and refused to start). Retry once the document is parsed so the roster is the same in every engine. */
  if (root.setTimeout) root.setTimeout(ensureDefs, 0);
  if (root.addEventListener) { root.addEventListener('DOMContentLoaded', ensureDefs); root.addEventListener('load', ensureDefs); }

  /* ---------------------------------------------------------------- the sea, from the baked world ---------------------------------------------------------------- */
  /* build(world): the sea cells connected to the Scandinavian coast (mask 1) and the river cells that run out of that sea (mask 2, up to riverLen cells upstream), the BFS parent of every
     one of them (the route back to the Nordic coast), and the distance (cells) from every cell to the nearest sea / river cell. Cached on the world object. */
  function build(world, riverLen) {
    riverLen = riverLen || K_DEF.riverLen;
    if (world.__vk && world.__vk.riverLen === riverLen) return world.__vk;
    var W = world.W, Hh = world.H, N = W * Hh, nav = world.nav, reg = world.region, riv = world.river, sail = (world.manifest && world.manifest.nav_bits && world.manifest.nav_bits.sail) || 2;
    var mask = new Uint8Array(N), par = new Int32Array(N).fill(-2), q = new Int32Array(N), qh = 0, qt = 0, i, j, x, y, dx, dy, nx, ny;
    for (y = 0; y < Hh; y++) for (x = 0; x < W; x++) {
      i = y * W + x; if (!(nav[i] & sail)) continue; var near = false;
      for (dy = -1; dy <= 1 && !near; dy++) for (dx = -1; dx <= 1; dx++) { nx = x + dx; ny = y + dy; if (nx < 0 || ny < 0 || nx >= W || ny >= Hh) continue; j = ny * W + nx; if (reg[j] === REGION && !(nav[j] & sail)) { near = true; break; } }
      if (near) { mask[i] = 1; par[i] = -1; q[qt++] = i; }
    }
    var seeds = qt;
    while (qh < qt) {
      i = q[qh++]; x = i % W; y = (i - x) / W;
      for (dy = -1; dy <= 1; dy++) for (dx = -1; dx <= 1; dx++) { if (!dx && !dy) continue; nx = x + dx; ny = y + dy; if (nx < 0 || ny < 0 || nx >= W || ny >= Hh) continue; j = ny * W + nx; if (mask[j] || !(nav[j] & sail)) continue; mask[j] = 1; par[j] = i; q[qt++] = j; }
    }
    var seaN = qt, depth = new Uint16Array(N), sea = qt;
    qh = 0; var qr = 0, rq = new Int32Array(N);
    for (qh = 0; qh < sea; qh++) {
      i = q[qh]; x = i % W; y = (i - x) / W;
      for (dy = -1; dy <= 1; dy++) for (dx = -1; dx <= 1; dx++) { if (!dx && !dy) continue; nx = x + dx; ny = y + dy; if (nx < 0 || ny < 0 || nx >= W || ny >= Hh) continue; j = ny * W + nx; if (mask[j] || !riv[j] || (nav[j] & sail)) continue; mask[j] = 2; par[j] = i; depth[j] = 1; rq[qr++] = j; }
    }
    for (qh = 0; qh < qr; qh++) {
      i = rq[qh]; if (depth[i] >= riverLen) continue; x = i % W; y = (i - x) / W;
      for (dy = -1; dy <= 1; dy++) for (dx = -1; dx <= 1; dx++) { if (!dx && !dy) continue; nx = x + dx; ny = y + dy; if (nx < 0 || ny < 0 || nx >= W || ny >= Hh) continue; j = ny * W + nx; if (mask[j] || !riv[j] || (nav[j] & sail)) continue; mask[j] = 2; par[j] = i; depth[j] = depth[i] + 1; rq[qr++] = j; }
    }
    function chamfer(want) {
      var d = new Float32Array(N), k, xx, yy, v, R2 = 1.41421356;
      for (k = 0; k < N; k++) d[k] = mask[k] === want ? 0 : 1e9;
      for (yy = 0; yy < Hh; yy++) for (xx = 0; xx < W; xx++) { k = yy * W + xx; v = d[k]; if (xx > 0 && d[k - 1] + 1 < v) v = d[k - 1] + 1; if (yy > 0) { if (d[k - W] + 1 < v) v = d[k - W] + 1; if (xx > 0 && d[k - W - 1] + R2 < v) v = d[k - W - 1] + R2; if (xx < W - 1 && d[k - W + 1] + R2 < v) v = d[k - W + 1] + R2; } d[k] = v; }
      for (yy = Hh - 1; yy >= 0; yy--) for (xx = W - 1; xx >= 0; xx--) { k = yy * W + xx; v = d[k]; if (xx < W - 1 && d[k + 1] + 1 < v) v = d[k + 1] + 1; if (yy < Hh - 1) { if (d[k + W] + 1 < v) v = d[k + W] + 1; if (xx < W - 1 && d[k + W + 1] + R2 < v) v = d[k + W + 1] + R2; if (xx > 0 && d[k + W - 1] + R2 < v) v = d[k + W - 1] + R2; } d[k] = v; }
      return d;
    }
    var cxs = 0, cys = 0, cn = 0; for (y = 0; y < Hh; y++) for (x = 0; x < W; x++) if (reg[y * W + x] === REGION) { cxs += x; cys += y; cn++; }
    return (world.__vk = { cent: cn ? [cxs / cn, cys / cn] : [W / 2, 0], W: W, H: Hh, mask: mask, par: par, depth: depth, dSea: chamfer(1), dRiv: chamfer(2), seeds: seeds, seaN: seaN, riverN: qr, riverLen: riverLen });
  }
  /* is a village at world cell (cx, cy) reachable by longboat? coastal: the nearest Nordic sea cell within `reach` cells (4 km each); river: a river cell that runs out of that sea within `riverReach` */
  function eligibility(world, cx, cy, k) {
    k = k || K_DEF; var g = build(world, k.riverLen), W = g.W; cx = Math.floor(cx); cy = Math.floor(cy);
    if (cx < 0 || cy < 0 || cx >= W || cy >= g.H) return { ok: false, mode: 'foot', via: null, dSea: 1e9, dRiver: 1e9 };
    var i = cy * W + cx, ds = g.dSea[i], dr = g.dRiv[i];
    var okb = ds <= k.reach || dr <= k.riverReach;
    return { ok: okb, mode: okb ? 'boat' : 'foot', via: ds <= k.reach ? 'coast' : dr <= k.riverReach ? 'river' : null, dSea: Math.round(ds * 10) / 10, dRiver: Math.round(dr * 10) / 10 };
  }
  /* the landing cell: the nearest sea cell (coast) or river cell (river) to the home cell; ties by (y, x) so it is deterministic */
  function landingCell(world, cx, cy, k) {
    k = k || K_DEF; var g = build(world, k.riverLen), W = g.W, e = eligibility(world, cx, cy, k); if (!e.ok) return null;
    var want = e.via === 'coast' ? 1 : 2, rr = Math.ceil(want === 1 ? e.dSea : e.dRiver) + 1, best = null, bd = 1e9; cx = Math.floor(cx); cy = Math.floor(cy);
    for (var y = Math.max(0, cy - rr); y <= Math.min(g.H - 1, cy + rr); y++) for (var x = Math.max(0, cx - rr); x <= Math.min(W - 1, cx + rr); x++) {
      if (g.mask[y * W + x] !== want) continue; var d = Math.hypot(x - cx, y - cy); if (d < bd - 1e-9) { bd = d; best = [x, y]; }
    }
    return best;
  }
  /* the sea route from the Nordic coast to the landing cell: [[cx, cy], ...] from the far end to the landing (walks the BFS parents) */
  function routeTo(world, cell, k) {
    var g = build(world, (k || K_DEF).riverLen), W = g.W, out = [], i = cell[1] * W + cell[0], guard = 0;
    while (i >= 0 && guard++ < 200000) { out.push([i % W, (i - (i % W)) / W]); i = g.par[i]; }
    return out.reverse();
  }
  X.geo = { build: build, eligibility: eligibility, landing: landingCell, route: routeTo };
  function stateWorld() { var st = PW.state(); return st && st.world ? st : null; }
  function homeCell() { var st = stateWorld(), r = R(); if (!st || !r || !r.home) return null; return [Math.floor(st.c0x + (r.home.x + 0.5) / st.F), Math.floor(st.c0y + (r.home.y + 0.5) / st.F)]; }
  X.eligibility = function () {
    var st = stateWorld(), hc = homeCell(), k = K(); if (!st || !hc) return { ok: false, mode: 'foot', via: null };
    var key = hc[0] + ',' + hc[1] + ',' + k.reach + ',' + k.riverReach + ',' + k.riverLen;
    if (!elCache || elCache.key !== key) elCache = { key: key, e: eligibility(st.world, hc[0], hc[1], k) };
    return elCache.e;
  };
  function tileOfCell(st, c) { return [(c[0] + 0.5 - st.c0x) * st.F, (c[1] + 0.5 - st.c0y) * st.F]; }

  /* ---------------------------------------------------------------- how much (pure) ---------------------------------------------------------------- */
  /* demand({pop, towns, age, stock, paid}, K): gold asked. raw = (base + perPop pop + perTown towns) x (1 + ageMul (age - 2)) x (1 + growth paid), rounded to 5, never under minGold, never over maxGold,
     and never over stockPct of your stock (but the floor minGold holds: a poor village still has a price it may not afford, and then the Pay button says how much it needs). */
  function demand(inp, k) {
    k = k || K_DEF; inp = inp || {};
    var raw = (k.baseGold + k.goldPerPop * Math.max(0, inp.pop | 0) + k.goldPerTown * Math.max(0, inp.towns | 0)) * (1 + k.goldAgeMul * (Math.max(2, inp.age | 0 || 2) - 2)) * (1 + k.goldGrowth * Math.max(0, inp.paid | 0));
    var cap = Math.max(k.minGold, Math.min(k.maxGold, Math.floor(Math.max(0, inp.stock || 0) * k.stockPct)));
    return Math.round(clampn(Math.round(raw / 5) * 5, k.minGold, cap) / 5) * 5;
  }
  X.demand = demand;
  /* The Viking raid THEME (owner 2026-11-23: "viking raids should just be berserkers, no siege"; docs/FORTIFIED_TOWNS.md "Themed raiders by region"): berserkers only, no
     axemen, no men-at-arms, no siege, at every age and difficulty. A later owner correction allows a 25 to 30% archer minority: it is OFF by default (archerFrac 0) and
     the tuning key vikingArcherFrac 0.25 turns it on without a release. raid.js sizes the raid from the power budget (PE_ENEMY.raidMaxStrength x your defence). */
  function force(r, archerFrac) {
    var af = archerFrac === undefined || archerFrac === null ? K().archerFrac : archerFrac, n = r <= 1 ? 5 : Math.min(24, 4 + 2 * r);
    var a = Math.round(n * clampn(af || 0, 0, 0.5));
    return a > 0 ? { berserker: Math.max(1, n - a), archer: a } : { berserker: n };
  }
  X.force = force;
  /* the region rule for the GENERIC raid (raid.js sources): an Atlantic home (a sea or river route from the Nordic coast) meets Vikings, not bandits */
  X.themeOk = function () { var k = K(); if (!k.enabled || !on()) return false; try { return !!X.eligibility().ok; } catch (_) { return false; } };

  /* ---------------------------------------------------------------- the village, as numbers ---------------------------------------------------------------- */
  function townsNow() {
    var n = 0, st = PW.state(); try { buildings.forEach(function (b) { if (!b.dead && b.team === 0 && b.type === 'tc' && b.done && !b.scenery) n++; }); st.dormant.forEach(function (rec) { rec.buildings.forEach(function (b) { if (!b.dead && b.team === 0 && b.type === 'tc' && b.done) n++; }); }); } catch (_) {}
    return Math.max(1, n);
  }
  function popNow() { try { return popOf(0); } catch (_) { return 0; } }
  function ageNow() { try { return AGE[0] || 2; } catch (_) { return 2; } }
  function goldNow() { try { return Math.floor(res[0].g); } catch (_) { return 0; } }
  function inputs() { return { pop: popNow(), towns: townsNow(), age: ageNow(), stock: goldNow(), paid: S.paid }; }
  X.inputs = inputs;
  function graceOn() { var r = RD(); return r && r.graceOn ? r.graceOn() : false; }
  function villageOn() { var r = RD(); return !!(r && r.hasVillage && r.hasVillage()); }
  function stance() { var D = root.PE_DIPLO; return D && D.stance ? D.stance(REGION) : 'neutral'; }
  function atWar() { var D = root.PE_DIPLO; return !!(D && D.atWar && D.atWar(REGION)); }
  function jit(tag) { return 0.85 + 0.3 * rnd(tag, S.n, S.raids); }

  /* ---------------------------------------------------------------- the clock ---------------------------------------------------------------- */
  X.tick = function () {
    if (!on() || (typeof paused !== 'undefined' && paused) || (R().defeated)) return;
    var tn = now(); if (tn < tN && tN - tn < 5) return; tN = tn + 0.25; ensureDefs();
    var k = K();
    var rdE = RD(); if (!k.enabled || (rdE && rdE.enabled && !rdE.enabled())) { if (S.th) clearTh(); return; }   /* switched off, or raids switched off (raidEnabled): no threat either */
    syncBoats(); cardTick();
    if (S.th) { thTick(tn, k); return; }
    var rd = RD(), busy = rd && rd.active && rd.active();
    var okTime = !graceOn() && (tn >= k.lateFeudalMin * 60 || ageNow() >= 3) && villageOn();
    if (atWar()) {   /* set to Enemy by hand: no threat, the raids start */
      if (!okTime) { S.enemyNext = null; return; }
      if (S.enemyNext === null || S.enemyNext === undefined) S.enemyNext = tn + k.enemyFirstMin * 60 * jit(11);
      if (tn >= S.enemyNext && !busy) { S.disc = true; launchRaid(k, null); S.enemyNext = null; }
      return;
    }
    S.enemyNext = null;
    if (!okTime) { S.next = null; return; }
    if (S.next === null || S.next === undefined) S.next = tn + (S.n === 0 ? k.firstDelayMin : k.repeatMin) * 60 * jit(12);
    if (tn >= S.truceUntil && tn >= S.next && !busy) X.issue();
  };
  function clearTh() { S.th = null; hideCard(); }
  function thTick(tn, k) {
    var th = S.th;
    if (th.stage === 'open') { if (tn >= th.due) { th.stage = 'sail'; S.truce = false; S.ref++; hideCard(); try { toast(T('The Vikings are done waiting: longboats sail!')); } catch (_) {} } return; }
    if (th.stage === 'refused' && tn < th.sailAt) return;
    var rd = RD(); if (rd && rd.active && rd.active()) return;   /* another raid is on: wait until it is over */
    if (!villageOn()) { clearTh(); return; }
    launchRaid(k, th);
  }
  /* A threat now (the clock, and tests): the card, the horn */
  X.issue = function (o) {
    o = o || {}; if (!on() || S.th) return null;
    var k = K(), tn = now(), inp = Object.assign(inputs(), o.inp || {}), amt = o.amt || demand(inp, k);
    S.n++; S.th = { n: S.n, amt: amt, at: tn, due: tn + (o.minutes || k.threatMin) * 60, total: (o.minutes || k.threatMin) * 60, stage: 'open' }; S.disc = true; S.next = null;
    try { toast(X.eligibility().mode === 'foot' ? T('Vikings of the North: pay {0} gold within {1} minutes or their warband will raid you.', amt, Math.round(S.th.total / 60)) : T('Vikings of the North: pay {0} gold within {1} minutes or their longboats will raid you.', amt, Math.round(S.th.total / 60))); } catch (_) {}
    try { sfx('horn'); } catch (_) {}
    showCard(); save(); return Object.assign({}, S.th);
  };
  X.pay = function () {
    var th = S.th; if (!th || th.stage !== 'open') return false;
    if (goldNow() < th.amt) { try { toast(T('Not enough gold.')); } catch (_) {} return false; }
    var k = K(), tn = now(); res[0].g -= th.amt; S.paid++; S.truce = true; S.truceUntil = tn + k.truceMin * 60; S.next = S.truceUntil + k.repeatMin * 60 * jit(13);
    S.hist.push({ t: Math.round(tn), n: th.n, amt: th.amt, out: 'paid' }); if (S.hist.length > 8) S.hist.shift();
    S.th = null; hideCard(); try { toast(T('You paid {0} gold. The Vikings will leave you in peace for a while.', th.amt)); } catch (_) {}
    X.lastPay = { n: th.n, amt: th.amt, at: tn }; save(); return true;
  };
  X.refuse = function () {
    var th = S.th; if (!th || th.stage !== 'open') return false;
    var k = K(), lg = leg(k); th.stage = 'refused'; th.sailAt = Math.max(now(), th.due - (lg ? lg.warn : k.warnSec)); S.truce = false; S.ref++; hideCard();
    try { toast(T('You refuse. The longboats will come at the deadline.')); } catch (_) {}
    save(); return true;
  };
  /* the sea leg of a raid on this village: the landing cell, the route (the last routeKm of it) and the extra march seconds when the landing is out of the window; null when unreachable */
  function leg(k) {
    var st = stateWorld(), hc = homeCell(), hm = R() && R().home; if (!st || !hc || !hm) return null;
    var lc = landingCell(st.world, hc[0], hc[1], k);
    if (!lc) {   /* no sea or river within reach: they come ON FOOT from the direction of the Nordic lands (the centroid of region 26) */
      var cn = build(st.world, k.riverLen).cent, an = Math.atan2(cn[1] - hc[1], cn[0] - hc[0]), ca = Math.cos(an), sa = Math.sin(an);
      var r0 = [Math.round((hm.x + ca * k.footKm) * 10) / 10, Math.round((hm.y + sa * k.footKm) * 10) / 10], r1 = [Math.round((hm.x + ca * 8) * 10) / 10, Math.round((hm.y + sa * 8) * 10) / 10];
      return { route: [r0, r1], land: r0, extra: 0, foot: true, warn: k.footMarchSec };
    }
    var cells = routeTo(st.world, lc, k), keep = Math.max(2, Math.ceil(k.routeKm / (st.world.manifest.grid.cell_km || 4)) + 1), tail = cells.slice(Math.max(0, cells.length - keep));
    var route = tail.map(function (c) { return tileOfCell(st, c).map(function (v) { return Math.round(v * 10) / 10; }); }), land = route[route.length - 1];
    var dKm = Math.hypot(land[0] - hm.x, land[1] - hm.y), extra = dKm > k.landKm ? Math.min(k.marchMaxS, Math.round((dKm - k.landKm) * k.marchSecPerKm)) : 0;
    return { route: route, land: land, extra: extra, foot: false, warn: k.warnSec + extra };
  }
  /* build and launch the longboat raid (raid.js does the rest): the route comes from the baked sea */
  function launchRaid(k, th) {
    var rd = RD(), lg = leg(k); if (!rd || !rd.launchVk || !lg) { clearTh(); return false; }
    var rN = S.raids + 1; ensureDefs();
    var a = rd.launchVk({ src: { id: 'vikings', kind: 'viking', name: T('Vikings'), gx: lg.land[0], gy: lg.land[1] }, force: force(rN), tier: rN <= 1 ? 1 : clampn(Math.min(ageNow(), 1 + Math.floor(rN / 2)), 1, 4), minMen: rN <= 1 ? k.firstMinMen : 0, first: rN <= 1, warn: lg.warn,
      vk: { r: rN, route: lg.route, land: lg.land, berth: null, extra: lg.extra, foot: !!lg.foot, via: lg.foot ? 'foot' : (X.eligibility().via || 'coast') } });
    if (!a) return false;
    S.raids = rN; S.th = null; S.disc = true; S.truce = false; hideCard();
    var extra = lg.extra, eta = Math.max(1, Math.round(lg.warn / 60)), etaT = eta === 1 ? T('1 minute') : T('{0} minutes', eta), km = rd.armyKm ? rd.armyKm() : 0;
    var foot = !!lg.foot;
    try { toast(foot ? (km ? T('Vikings approach on foot from the {0}, about {1}. Your army is {2} km from home: tap \u00bb to send it home.', T(dirWord(a.dir)), etaT, km) : T('Vikings approach on foot from the {0}, about {1}', T(dirWord(a.dir)), etaT)) : km ? T('Longboats sail in from the {0}, about {1}. Your army is {2} km from home: tap \u00bb to send it home.', T(dirWord(a.dir)), etaT, km) : T('Longboats sail in from the {0}, about {1}', T(dirWord(a.dir)), etaT)); } catch (_) {}
    try { sfx('horn'); } catch (_) {}
    X.lastRaid = { n: rN, men: a.men, tier: a.tier, roster: Object.assign({}, a.roster), warn: lg.warn, extra: extra, foot: foot }; save(); return a;
  }
  X.launch = function (o) { o = o || {}; if (!on()) return null; var k = K(); return launchRaid(k, null) ? Object.assign({}, X.lastRaid) : null; };
  /* raid.js calls this when a Viking raid is over (repelled, withdrawn, resolved by the sim, cancelled): the next clock */
  X.raidDone = function (a, o, mode) {
    var k = K(), tn = now(); S.hist.push({ t: Math.round(tn), n: a.vk ? a.vk.r : S.raids, out: o && o.outcome || '', gold: o && o.gold | 0, men: a.men, mode: mode }); if (S.hist.length > 8) S.hist.shift();
    S.next = tn + k.afterRaidMin * 60 * jit(14); S.enemyNext = tn + k.enemyIntervalMin * 60;
    var vk = a.vk; if (vk && vk.berth) { boats = boats.filter(function (b) { return b.id !== a.n; }); boats.push({ id: a.n, st: 'leave', gx: vk.berth[0], gy: vk.berth[1], hx: vk.hx || 1, hy: vk.hy || 0, t0: tn }); }
    save();
  };

  /* ---------------------------------------------------------------- landing: the shore nearest the village ---------------------------------------------------------------- */
  /* raid.js spawnLive asks where the raiders step ashore (local tiles). The shore tile nearest the Town Center with Nordic-sea (or river) water beside it, inside the window; null when the window has no coast
     (the longboat landed further out: the raiders then arrive at the window edge as any raid, the ETA already holds the march). Records the berth (global tiles) for the boat. */
  X.landing = function (a, tc) {
    var vk = a && a.vk, st = stateWorld(); if (!vk || vk.foot || !st || typeof tiles === 'undefined' || typeof MAP === 'undefined') return null;
    var g = build(st.world, K().riverLen), W = g.W, ox = st.ox, oy = st.oy, F = st.F, best = null, bd = 1e9;
    function wet(x, y) { if (x < 0 || y < 0 || x >= MAP || y >= MAP || tiles[y * MAP + x] !== 2) return false; var cx = Math.floor(st.c0x + (ox + x + 0.5) / F), cy = Math.floor(st.c0y + (oy + y + 0.5) / F); return cx >= 0 && cy >= 0 && cx < W && cy < g.H && g.mask[cy * W + cx] > 0; }
    for (var y = 2; y < MAP - 2; y++) for (var x = 2; x < MAP - 2; x++) {
      if (!passable(x, y, 1)) continue; var wx = -1, wy = -1;
      for (var dy = -1; dy <= 1 && wx < 0; dy++) for (var dx = -1; dx <= 1; dx++) if ((dx || dy) && wet(x + dx, y + dy)) { wx = x + dx; wy = y + dy; break; }
      if (wx < 0) continue; var d = Math.hypot(x + 0.5 - tc.cx, y + 0.5 - tc.cy); if (d < bd) { bd = d; best = [x, y, wx, wy]; }
    }
    if (!best) { vk.berth = null; return null; }
    /* the berth: one more tile out to sea along the shore->water line, when that is water too */
    var bx = best[2], by = best[3], hx = best[2] - best[0], hy = best[3] - best[1], L = Math.hypot(hx, hy) || 1; if (wet(bx + hx, by + hy)) { bx += hx; by += hy; }
    vk.berth = [ox + bx + 0.5, oy + by + 0.5]; vk.hx = hx / L; vk.hy = hy / L; vk.shore = [ox + best[0] + 0.5, oy + best[1] + 0.5];
    return [best[0] + 0.5, best[1] + 0.5];
  };

  /* ---------------------------------------------------------------- the boat (vector placeholder) ---------------------------------------------------------------- */
  function actNow() { var r = RD(); return r && r.act ? r.act() : null; }
  function syncBoats() {   /* the boat of the raid that is on its way: derived from the raid state (the raid owns the data, boats[] only holds the ones sailing away) */
    var t = now(); boats = boats.filter(function (b) { return b.st !== 'leave' || t - b.t0 < 9; });
  }
  function routeAt(vk, f) {   /* a point and a heading on the route, f 0..1 */
    var r = vk.route; if (!r || r.length < 2) return null;
    var len = 0, i, seg = []; for (i = 1; i < r.length; i++) { var l = Math.hypot(r[i][0] - r[i - 1][0], r[i][1] - r[i - 1][1]); seg.push(l); len += l; }
    var want = clampn(f, 0, 1) * len, acc = 0; for (i = 0; i < seg.length; i++) { if (acc + seg[i] >= want || i === seg.length - 1) { var u = seg[i] ? clampn((want - acc) / seg[i], 0, 1) : 1, dx = r[i + 1][0] - r[i][0], dy = r[i + 1][1] - r[i][1], dl = Math.hypot(dx, dy) || 1; return { x: r[i][0] + dx * u, y: r[i][1] + dy * u, hx: dx / dl, hy: dy / dl }; } acc += seg[i]; }
    return null;
  }
  X.boatNow = function () {   /* where the active raid's boat is, in GLOBAL tiles ({gx, gy, hx, hy, st}), or null (on-foot raids have no boat) */
    var a = actNow(); if (!a || !a.vk || a.vk.foot) return null; return markerNow(a);
  };
  function markerNow(a) {
    var vk = a.vk;
    if (a.mode === 'live') { if (vk.berth) return { gx: vk.berth[0], gy: vk.berth[1], hx: vk.hx || 1, hy: vk.hy || 0, st: 'dock' }; return null; }
    var f = 1 - clampn((a.arriveAt - now()) / Math.max(1, a.total), 0, 1), p = routeAt(vk, f); return p ? { gx: p.x, gy: p.y, hx: p.hx, hy: p.hy, st: vk.foot ? 'march' : 'sail' } : null;
  }
  function drawBoat(c, w2s, x, y, hx, hy, alpha, tm, key) {
    /* LONGBOAT-SAIL: the baked longboat with its sail drawn at runtime (longboat_sail.js); the vector boat below stays the fallback until the set has loaded */
    try { var dk = key === 0 && (X.boatNow() || {}).st === 'dock'; if (window.PE_LONGBOAT && PE_LONGBOAT.drawAt(c, w2s, x, y, hx, hy, alpha, tm, key, { sail: !dk, still: dk })) return; } catch (_) {}
    var L = 2.5, B = 0.66, bob = Math.sin(tm * 1.7 + key) * 1.6;
    function P(u, v, z) { var p = w2s(x + hx * u - hy * v, y + hy * u + hx * v); return [p[0], p[1] - (z || 0) + bob]; }
    function poly(pts, fill, stroke, lw) { c.beginPath(); pts.forEach(function (p, i) { if (i) c.lineTo(p[0], p[1]); else c.moveTo(p[0], p[1]); }); c.closePath(); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.lineWidth = lw || 1.2; c.strokeStyle = stroke; c.stroke(); } }
    c.save(); c.globalAlpha = alpha; c.lineJoin = 'round'; c.lineCap = 'round';
    var wk = P(0, 0, -1); c.fillStyle = 'rgba(235,245,250,.22)'; c.beginPath(); c.ellipse(wk[0], wk[1] + 2, 78, 20, 0, 0, 6.2832); c.fill();
    poly([P(L, 0, 13), P(L * 0.6, B, 4), P(-L * 0.6, B, 4), P(-L, 0, 10), P(-L * 0.6, -B, 4), P(L * 0.6, -B, 4)], '#5b3a1c', '#1b1008', 1.6);
    poly([P(L * 0.86, 0, 11), P(L * 0.55, B * 0.7, 6), P(-L * 0.55, B * 0.7, 6), P(-L * 0.86, 0, 9), P(-L * 0.55, -B * 0.7, 6), P(L * 0.55, -B * 0.7, 6)], '#2d1b0c', null);
    for (var i = 0; i < 7; i++) { var u = -L * 0.62 + i * (L * 1.24 / 6); [1, -1].forEach(function (sd) { var p = P(u, sd * B * 0.95, 6); c.fillStyle = i % 2 ? '#d9b84a' : '#a8322a'; c.strokeStyle = '#1b1008'; c.lineWidth = 0.8; c.beginPath(); c.arc(p[0], p[1], 3.1, 0, 6.2832); c.fill(); c.stroke(); }); }
    var s0 = P(L, 0, 12), s1 = P(L + 0.28, 0, 30), s2 = P(L + 0.1, 0, 40); c.strokeStyle = '#1b1008'; c.lineWidth = 4.2; c.beginPath(); c.moveTo(s0[0], s0[1]); c.quadraticCurveTo(s1[0], s1[1] - 4, s2[0], s2[1]); c.stroke();
    c.strokeStyle = '#7a4c22'; c.lineWidth = 2.6; c.beginPath(); c.moveTo(s0[0], s0[1]); c.quadraticCurveTo(s1[0], s1[1] - 4, s2[0], s2[1]); c.stroke();
    c.fillStyle = '#7a4c22'; c.strokeStyle = '#1b1008'; c.lineWidth = 1; c.beginPath(); c.ellipse(s2[0], s2[1], 5.2, 3.4, -0.4, 0, 6.2832); c.fill(); c.stroke();   /* the dragon's head */
    var t0 = P(-L, 0, 9), t1 = P(-L - 0.2, 0, 24); c.strokeStyle = '#1b1008'; c.lineWidth = 3.4; c.beginPath(); c.moveTo(t0[0], t0[1]); c.lineTo(t1[0], t1[1]); c.stroke();
    var m0 = P(0, 0, 4), m1 = P(0, 0, 62); c.strokeStyle = '#1b1008'; c.lineWidth = 3.2; c.beginPath(); c.moveTo(m0[0], m0[1]); c.lineTo(m1[0], m1[1]); c.stroke();
    function SP(v, z) { return P(0.55 * v, v, z); }   /* the sail is turned a little off square so it never shows edge-on */
    var yl = SP(-1.15, 56), yr = SP(1.15, 56); c.lineWidth = 2.2; c.beginPath(); c.moveTo(yl[0], yl[1]); c.lineTo(yr[0], yr[1]); c.stroke();
    for (var k2 = 0; k2 < 6; k2++) { var v0 = -1.1 + k2 * (2.2 / 6), v1 = v0 + 2.2 / 6; poly([SP(v0, 56), SP(v1, 56), SP(v1 * 0.96, 24), SP(v0 * 0.96, 24)], k2 % 2 ? '#efe4c8' : '#b8322a', '#1b1008', 0.8); }
    c.restore();
  }
  X._drawBoat = drawBoat;   /* test hook */
  X.draw = function (c, w2s, tm) {   /* called from index.html render(), after the units: the longboat of the active raid and the ones sailing away */
    var st = PW.state(); if (!st) return;
    function inWin(gx, gy) { var x = gx - st.ox, y = gy - st.oy; return x > -8 && y > -8 && x < MAP + 8 && y < MAP + 8; }
    function seen(x, y) { try { return typeof FOG === 'undefined' || !FOG || typeof fogSees !== 'function' || fogSees(x, y); } catch (_) { return true; } }
    var b = X.boatNow();
    if (b && inWin(b.gx, b.gy)) { var lx = b.gx - st.ox, ly = b.gy - st.oy; if (seen(lx, ly)) drawBoat(c, w2s, lx, ly, b.hx, b.hy, 1, tm, 0); }
    boats.forEach(function (o) {
      if (o.st !== 'leave') return; var dt = now() - o.t0, d = dt * 0.9, gx = o.gx + o.hx * d, gy = o.gy + o.hy * d;
      if (inWin(gx, gy)) { var lx2 = gx - st.ox, ly2 = gy - st.oy; if (seen(lx2, ly2)) drawBoat(c, w2s, lx2, ly2, o.hx, o.hy, clampn(1 - dt / 9, 0, 1), tm, 3); }
    });
  };
  /* the minimap: the sea route as a dashed line, the longboat marker on it; the landing leg to the village (X, Y: global tile -> minimap px; rim: clamp onto the circle) */
  X.mmDraw = function (c, Xf, Yf, rim, a) {
    var vk = a && a.vk, r = R(), hm = r && r.home; if (!vk || !vk.route || !hm) return;
    var pts = vk.route.map(function (p) { return rim(Xf(p[0]), Yf(p[1])); }), pe = rim(Xf(hm.x), Yf(hm.y)), pulse = 0.5 + 0.5 * Math.sin(now() * 6);
    c.save(); c.strokeStyle = 'rgba(229,83,75,.85)'; c.lineWidth = 1.3; c.setLineDash([3, 2.5]); c.beginPath(); pts.forEach(function (p, i) { if (i) c.lineTo(p.x, p.y); else c.moveTo(p.x, p.y); }); c.lineTo(pe.x, pe.y); c.stroke(); c.setLineDash([]);
    var b = markerNow(a); if (b && vk.foot) {   /* a small marching banner */
      var q = rim(Xf(b.gx), Yf(b.gy)); c.translate(q.x, q.y); c.strokeStyle = '#2a0a08'; c.lineWidth = 1.4; c.beginPath(); c.moveTo(0, 3.5); c.lineTo(0, -6.5); c.stroke();
      c.fillStyle = '#e5534b'; c.lineWidth = 1; c.beginPath(); c.moveTo(0, -6.5); c.lineTo(5.6 + pulse, -4.6); c.lineTo(0, -2.6); c.closePath(); c.fill(); c.stroke();
    } else if (b) {
      var p = rim(Xf(b.gx), Yf(b.gy)); c.translate(p.x, p.y); var s = 1 + pulse * 0.18;
      c.fillStyle = '#e5534b'; c.strokeStyle = '#2a0a08'; c.lineWidth = 1.1; c.beginPath(); c.moveTo(-5 * s, 0); c.quadraticCurveTo(0, 3.4 * s, 5 * s, -0.6); c.lineTo(4 * s, -1.6); c.lineTo(-4 * s, -1.6); c.closePath(); c.fill(); c.stroke();
      c.beginPath(); c.moveTo(0, -1.6); c.lineTo(0, -6.4 * s); c.lineTo(3.4 * s, -2.2); c.closePath(); c.fillStyle = '#f2e8cc'; c.fill(); c.stroke();
    }
    c.restore();
  };
  X.chipText = function () {
    var th = S.th, tn = now(); if (!K().enabled || !on()) return '';
    function mm(s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }
    if (th && th.stage === 'open') return T('Vikings: {0}', mm(th.due - tn));
    if (th && th.stage === 'refused') return T(X.eligibility().mode === 'foot' ? 'Vikings in {0}' : 'Longboats in {0}', mm(th.due - tn));
    return '';
  };

  /* ---------------------------------------------------------------- diplomacy and mercenaries ---------------------------------------------------------------- */
  X.revealed = function () { return !!S.disc; };
  X.realmRow = function (out) {   /* diplomacy.js: the Viking realm is listed once a threat or a longboat has revealed it (even before any Nordic town is discovered) */
    if (!S.disc) return; for (var i = 0; i < out.length; i++) if (out[i].id === REGION) return;
    var st = PW.state(), m = st && st.world && st.world.manifest, rs = (m && m.regions) || [], ri = null; for (var j = 0; j < rs.length; j++) if (rs[j].id === REGION) ri = rs[j];
    out.push({ id: REGION, name: T('Vikings'), color: ri ? ri.color : '#7a8fa6', towns: 0, yours: false, viking: true });
  };
  X.mercOn = function () {
    var k = K(); if (!k.enabled || !S.disc || stance() === 'enemy') return false;
    return !!S.truce || (!k.mercNeedsTruce && S.raids === 0 && !S.th);
  };
  X.mercOffers = function () {   /* the Viking entries of a mercenary camp's hire list: [{type, n, price}] (price: the economy's squad price x vikingMercMul, so 'expensive') */
    ensureDefs(); if (!X.mercOn()) return [];
    var e = root.PE_OW && root.PE_OW.econ, k = K(); if (!e || !e.squadOf) return [];
    var list = [['vaxe', k.mercAxe], ['berserker', k.mercBerserker]]; if (ageNow() >= k.mercCastleAge) list.push(['varangian', k.mercVarangian], ['normanknight', k.mercNorman]);   /* Varangians and Normans: the historical mercenary forms, from the Castle Age */
    return list.map(function (q) { var sq = e.squadOf(q[0]); return { type: q[0], n: q[1], price: Math.round(sq.price / sq.n * q[1] * k.mercMul / 5) * 5, viking: true }; });
  };

  /* ---------------------------------------------------------------- the threat card ---------------------------------------------------------------- */
  function addCss() {
    if (css || !doc) return; css = true; var s = doc.createElement('style');
    s.textContent = '#vkCard{position:fixed;z-index:43;box-sizing:border-box;width:min(236px,calc(100vw - 16px));padding:8px 10px 9px;border-radius:12px;background:rgba(14,18,11,.95);border:1px solid #c9a253;color:#efe8d6;font:12px/1.35 Palatino,Georgia,serif;box-shadow:0 6px 18px rgba(0,0,0,.5);display:none}' +
      '#vkCard b{display:block;color:#ecd29a;font-size:13px;letter-spacing:.02em;margin-bottom:2px}#vkCard .vkL{color:#d9d1bd}#vkCard .vkT{font-weight:700;color:#ffd27a;font-variant-numeric:tabular-nums}' +
      '#vkCard .vkB{display:flex;gap:6px;margin-top:7px}#vkCard button{flex:1;font:700 12px Palatino,Georgia,serif;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:9px;padding:7px 8px;min-height:34px;cursor:pointer;touch-action:manipulation}' +
      '#vkCard button.ghost{background:rgba(10,14,9,.8);color:#ecd29a}#vkCard button.poor{background:#4a4030;color:#bdb59f;border-color:#6b5a34}';
    doc.head.appendChild(s);
  }
  function placeCard() {
    if (!cardEl || cardEl.style.display === 'none') return;
    var mw = doc.getElementById('mmWrap'), m = mw ? mw.getBoundingClientRect() : { left: root.innerWidth - 150, right: root.innerWidth - 10, top: 10, bottom: 150 }, vw = root.innerWidth;
    var hd = doc.getElementById('roamMm'), hb = hd && hd.style.display !== 'none' ? hd.getBoundingClientRect().bottom : m.bottom, ch = doc.getElementById('roamChip'), cb = ch && ch.style.display !== 'none' ? ch.getBoundingClientRect().bottom : 0;
    cardEl.style.top = Math.round(Math.max(m.bottom, hb, cb) + 6) + 'px'; cardEl.style.right = Math.round(Math.max(8, vw - m.right)) + 'px'; cardEl.style.left = 'auto';
  }
  function cardHtml() {
    var th = S.th; if (!th) return '';
    var poor = goldNow() < th.amt;
    return '<b>' + esc(T('Vikings of the North')) + '</b><div class="vkL">' + esc(T('Pay {0} gold within', th.amt)) + ' <span class="vkT" id="vkT">0:00</span>' + esc(T(X.eligibility().mode === 'foot' ? ', or their warband will raid your village.' : ', or their longboats will raid your village.')) + '</div>' +
      '<div class="vkB"><button type="button" data-a="pay"' + (poor ? ' class="poor" aria-disabled="true"' : '') + '>' + esc(poor ? T('Need {0} gold', th.amt) : T('Pay {0} gold', th.amt)) + '</button><button type="button" class="ghost" data-a="refuse">' + esc(T('Refuse')) + '</button></div>';
  }
  var cardSig = '';
  function showCard() {
    if (!doc || !S.th || S.th.stage !== 'open') return; addCss();
    if (!cardEl) {
      cardEl = doc.createElement('div'); cardEl.id = 'vkCard'; doc.body.appendChild(cardEl);
      ['pointerdown', 'touchstart', 'mousedown'].forEach(function (n) { cardEl.addEventListener(n, function (ev) { ev.stopPropagation(); }); });
      cardEl.addEventListener('click', function (ev) { var b = ev.target.closest ? ev.target.closest('button[data-a]') : null; if (!b) return; ev.stopPropagation(); var a = b.getAttribute('data-a'); if (a === 'pay') X.pay(); else if (a === 'refuse') X.refuse(); });
    }
    cardSig = ''; cardTick(); cardEl.style.display = 'block'; placeCard();
    if (!X._iv) X._iv = setInterval(function () { try { cardTick(); } catch (_) {} }, 500);
  }
  function hideCard() { if (cardEl) cardEl.style.display = 'none'; }
  function cardTick() {
    if (!cardEl) return; var th = S.th;
    if (!th || th.stage !== 'open') { if (cardEl.style.display !== 'none') hideCard(); return; }
    if (cardEl.style.display === 'none') cardEl.style.display = 'block';
    var sig = th.amt + ':' + (goldNow() < th.amt ? 1 : 0); if (sig !== cardSig) { cardSig = sig; cardEl.innerHTML = cardHtml(); }
    var t = doc.getElementById('vkT'), s = Math.max(0, Math.ceil(th.due - now())); if (t) t.textContent = Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2);
    placeCard();
  }
  X.cardShown = function () { return !!cardEl && cardEl.style.display !== 'none'; };

  /* ---------------------------------------------------------------- state, save / restore (the roam sidecar, key `vk`) ---------------------------------------------------------------- */
  function save() { try { var r = R(); if (r && r.save) r.save(); } catch (_) {} }
  X.state = function () { return JSON.parse(JSON.stringify(S)); };
  X.active = function () { return S.th ? { n: S.th.n, amt: S.th.amt, stage: S.th.stage, left: Math.max(0, S.th.due - now()) } : null; };
  X.exportState = function () {
    var tn = now(), th = S.th;
    return { v: 1, n: S.n, paid: S.paid, ref: S.ref, raids: S.raids, truce: S.truce ? 1 : 0, disc: S.disc ? 1 : 0, hist: S.hist.slice(-8),
      next: S.next === null || S.next === undefined ? null : S.next - tn, truceIn: Math.max(0, S.truceUntil - tn), enemyIn: S.enemyNext === null || S.enemyNext === undefined ? null : S.enemyNext - tn,
      th: th ? { n: th.n, amt: th.amt, stage: th.stage, dueIn: th.due - tn, total: th.total, sailIn: th.sailAt !== undefined ? th.sailAt - tn : null } : null };
  };
  X.restore = function (o) {
    S = blank(); tN = 0; hideCard(); boats = []; elCache = null; ensureDefs(); if (!o || o.v !== 1) return;
    var tn = now(); S.n = o.n | 0; S.paid = o.paid | 0; S.ref = o.ref | 0; S.raids = o.raids | 0; S.truce = !!o.truce; S.disc = !!o.disc; S.hist = Array.isArray(o.hist) ? o.hist.slice(-8) : [];
    S.next = o.next === null || o.next === undefined ? null : tn + o.next; S.truceUntil = tn + (o.truceIn || 0); S.enemyNext = o.enemyIn === null || o.enemyIn === undefined ? null : tn + o.enemyIn;
    var th = o.th; if (th && th.amt) { S.th = { n: th.n | 0, amt: th.amt | 0, stage: th.stage === 'refused' || th.stage === 'sail' ? th.stage : 'open', at: tn, due: tn + th.dueIn, total: th.total || 300 }; if (th.sailIn !== null && th.sailIn !== undefined) S.th.sailAt = tn + th.sailIn; if (S.th.stage === 'open') showCard(); }
  };
  X.reset = function () { S = blank(); tN = 0; hideCard(); boats = []; elCache = null; };
  X._set = function (o) { Object.keys(o || {}).forEach(function (k) { S[k] = o[k]; }); };   /* test hook */
})(typeof self !== 'undefined' ? self : this);
