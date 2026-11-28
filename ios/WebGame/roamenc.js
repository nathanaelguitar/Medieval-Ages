/* Medieval Ages: ENCOUNTERS INSIDE THE ROAM WORLD (slice R2; docs/OVERWORLD_DESIGN.md "Roaming and encounters", "Starting state: AoE style",
 * "Reference points: AoE gameplay, Clash of Clans meta"). A plain classic script, loaded before roam.js. It turns the deterministic places of
 * encounters.js (PE_ENC.placeAll: bandit camps, monasteries, relic shrines, ruins, merchants, hunting grounds) and the mercenary camps of the
 * world economy (PE_OW.econ places 'merc') into REAL ENTITIES in the game view, played with the normal RTS commands. No map prompt, no battle screen.
 *
 *   placement    a pure function of the world, the seed and the home site, snapped to open ground INSIDE the chunk that holds the nominal cell
 *                (PE_WINDOW.encSpot), so it is the same on every device. window.js asks for the reserved ground (no trees on a camp), the buildings
 *                (scenery parts) and wakes the chunk's due encounters (PE_RENC.wake) when the chunk enters the active window.
 *   bandits      a camp of real units (PE_ENC.banditForce) of the neutral hostile team 1 on DEFENSIVE stance: they hold their post, answer only a foe in
 *                sight, never stray past the leash (tune.enc.banditLeash) and walk back to camp. Tents (houses), stakes, towers (a fort from tier 3), a
 *                campfire and a banner. Cleared = no living bandit: PE_ENC.banditLoot is paid ONCE with a floating "+N gold", the camp regrows after
 *                tune.enc.banditRegrowMin minutes of clock time. Tier (and loot) scale with the distance from home. Camps and forts are the raid TARGETS.
 *   buildings    monastery, mercenary camp, relic shrine, ruin, merchant: scenery buildings flagged `use`. Tap one: the normal command panel offers
 *                Hire <squad> (price: the economy's squad x DEFS cost x markup) / Rest / Take relic / Search / the merchant's trades. You must be within
 *                tune.enc.useR tiles with a unit of yours. Hired soldiers appear beside your units. Gold, food, wood and stone are the home stock.
 *   hunt         a herd of boars (real animals) to hunt for food; hunted out = regrows after tune.enc.huntRegrowMin.
 *   state        {rec: {id: {sp spawned, cl cleared-at, us used-at}}, seen, relics, visited, inc}: saved in the roam sidecar, ONE source of truth with
 *                the live units (the bandits themselves sleep and wake in their chunks with the window).
 *   API          window.PE_RENC (see the bottom).
 */
(function (root) {
  'use strict';
  var ENC = root.PE_ENC, PW = root.PE_WINDOW, doc = root.document;
  if (!ENC || !PW) return;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function OWE() { return (root.PE_OW && root.PE_OW.econ) || null; }
  function tune() { var e = OWE(); return (e && e.tune && e.tune.enc) || ENC.tuneDefault(); }
  function kn(k, d) { var v = tune()[k]; return typeof v === 'number' && isFinite(v) ? v : d; }
  function clock() { var e = OWE(); return e ? e.nowMs() : Date.now(); }
  function strHash(s) { var h = 2166136261; for (var i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; }
  function mulberry(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; var t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

  var X = { on: false }, S = null;
  var NAME = { bandits: 'Bandit camp', fort: 'Bandit fort', monastery: 'Monastery', relic: 'Relic shrine', ruin: 'Ruins', merchant: 'Merchant', hunt: 'Hunting ground', merc: 'Mercenary camp' };
  var RESN = { g: 'gold', f: 'food', w: 'wood', s: 'stone' };
  var CLEAR_R = { bandits: 6, monastery: 5, merc: 5, relic: 4, ruin: 4, merchant: 4, hunt: 5 };
  /* the room a place needs around its centre, in WORLD cells (realm.js frontierNode puts the Hard outpost on ground the camps leave free): the window grid is
     st.F tiles per cell and encSpot keeps a site r + 3 tiles clear, so the tile radius CLEAR_R is a third of a cell, not a cell. */
  X.clearCells = function () {
    var st = PW.state(), F = st && st.F > 0 ? st.F : 4, o = {};
    for (var k in CLEAR_R) o[k] = Math.ceil((CLEAR_R[k] + 4) / F);   /* encSpot keeps a site CLEAR_R + 3 tiles away; one tile more for the rounding */
    return o;
  };

  function blank() { return { v: 1, rec: {}, seen: {}, relics: [], visited: {}, inc: 0, gr: { ca: 0, sn: 0, ts: 0 } }; }   // gr: the awareness clock of the home grace period (ca = second the Castle Age was reached, sn = second the first camp was seen, ts = its toast was shown); absent in old saves
  function clean(o) {
    var s = blank(), k;
    for (k in (o.rec || {})) { var r = o.rec[k]; if (r && typeof r === 'object') s.rec[k] = { sp: r.sp ? 1 : 0, cl: isFinite(r.cl) ? r.cl : 0, us: isFinite(r.us) ? r.us : 0, tk: r.tk ? 1 : 0 }; }
    for (k in (o.seen || {})) s.seen[k] = 1;
    s.relics = Array.isArray(o.relics) ? o.relics.filter(function (x) { return typeof x === 'string'; }) : [];
    for (k in (o.visited || {})) s.visited[k] = 1;
    s.inc = isFinite(o.inc) ? o.inc : 0;
    if (o.gr && typeof o.gr === 'object') s.gr = { ca: o.gr.ca > 0 ? +o.gr.ca : 0, sn: o.gr.sn > 0 ? +o.gr.sn : 0, ts: o.gr.ts ? 1 : 0 };
    else s.gr.ts = 1;                                                      // an old save (no awareness clock): the grace follows the cap, but no 'camp spotted' toast for ground it already knew
    return s;
  }
  function rec(id) { return S.rec[id] || (S.rec[id] = { sp: 0, cl: 0, us: 0, tk: 0 }); }

  /* ------------------------------------------------------------------ init */
  X.init = function (o) {
    var w = o.world, h = o.home, t = Object.assign({}, tune(), { home: { x: h.x, y: h.y }, withStations: true }), e = OWE(), seed = e ? e.tune.seed : 1, list = [];
    var g = root.PE_ENEMY && root.PE_ENEMY.geoPlace ? root.PE_ENEMY.geoPlace() : null;   /* Hard only: the first camp closer, camps tougher sooner */
    if (g) { if (g.campFirstKm > 0) t.firstContactKm = g.campFirstKm; if (g.tierFactor > 0) t.tierFactor = g.tierFactor; }
    ENC.placeAll(w, seed, t).forEach(function (q) { list.push({ id: q.id, kind: q.kind, tier: q.tier, data: q.data, cx: q.x + 0.5, cy: q.y + 0.5 }); });
    if (e) e.places('merc').forEach(function (p) { list.push({ id: p.id, kind: 'merc', tier: 0, data: { name: NAME.merc }, cx: p.x, cy: p.y }); });
    list.forEach(function (p) { p.d = Math.hypot(p.cx - (h.x + 0.5), p.cy - (h.y + 0.5)); });
    S = Object.assign(o.state && o.state.v === 1 ? clean(o.state) : blank(), { world: w, civ: o.civ, home: h, list: list, byId: {}, cacheSt: null, cache: new Map(), bk: null, at: {}, fxT: 0, tkT: 0, lastT: 0, sig: '', ow: null });   // the saved state (rec, seen, relics, visited, inc) and the runtime in one object
    list.forEach(function (p) { S.byId[p.id] = p; });
    migrateRelics();
    X.on = true; return list.length;
  };
  /* an old save held the plain relic type ('true_cross'), when every shrine of that type shared it: it now stands for the first untaken shrine of that type (its id becomes that shrine's own), so nothing taken is lost and income stays the same */
  function migrateRelics() {
    S.relics = S.relics.map(function (id) {
      if (id.indexOf('@') >= 0) return id;
      for (var i = 0; i < S.list.length; i++) { var P = S.list[i]; if (P.kind === 'relic' && P.data.relicKind === id && !S.visited[P.id] && S.relics.indexOf(P.data.relicId) < 0) { S.visited[P.id] = 1; return P.data.relicId; } }
      return id;
    });
  }
  X.stop = function () { if (root.PE_CHANT) { try { PE_CHANT.stop(); } catch (_) { } } X.on = false; S = null; };
  X.active = function () { return X.on && !!S; };
  X.export = function () { return S ? JSON.parse(JSON.stringify({ v: 1, rec: S.rec, seen: S.seen, relics: S.relics, visited: S.visited, inc: S.inc, gr: S.gr })) : null; };
  X.state = X.export;

  /* ------------------------------------------------------------- placement */
  function buckets(st) {
    if (S.cacheSt !== st) {
      S.cacheSt = st; S.cache = new Map(); S.bk = new Map(); S.at = {};
      S.list.forEach(function (p) {
        var gx = Math.floor((p.cx - st.c0x) * st.F), gy = Math.floor((p.cy - st.c0y) * st.F);
        if (gx < 6 || gy < 6 || gx >= st.G - 6 || gy >= st.G - 6) return;
        var k = Math.floor(gy / st.CH) * st.NC + Math.floor(gx / st.CH), l = S.bk.get(k); if (!l) S.bk.set(k, l = []); l.push({ p: p, gx: gx, gy: gy }); S.at[p.id] = k;
      });
    }
    return S.bk;
  }
  function angDiff(a, b) { var d = Math.abs(a - b) % 6.2832; return d > 3.1416 ? 6.2832 - d : d; }
  /* the name of a place: a monastery is just 'Monastery' / 'Monasterio' (a healing station of the open world, owner 2026-11-22), with the abbey's name when it stands at a real abbey site */
  function monName(P) { return P.kind === 'monastery' ? (P.data.abbey ? T('Monastery') + ' · ' + P.data.abbey : T('Monastery')) : T(P.kind === 'merc' ? NAME.merc : P.data.name || NAME[P.kind]); }
  /* the buildings, the fires and the unit posts of one place, relative to its centre (dx, dy); deterministic from the id */
  function build(P, gx, gy) {
    var seed = strHash(P.id), R = mulberry(seed), parts = [], occ = new Set(), fires = [], slots = [], i, j;
    function put(type, dx, dy, size, extra) {
      for (i = 0; i < size; i++) for (j = 0; j < size; j++) if (occ.has((dx + i) + ',' + (dy + j))) return false;
      for (i = 0; i < size; i++) for (j = 0; j < size; j++) occ.add((dx + i) + ',' + (dy + j));
      var o = { type: type, x: gx + dx, y: gy + dy, size: size, enc: P.id }; if (extra) for (var k in extra) o[k] = extra[k]; parts.push(o); return true;
    }
    var home = S.home, ent = Math.atan2(home.y + 0.5 - P.cy, home.x + 0.5 - P.cx), nm = monName(P);
    if (P.kind === 'bandits') {
      var tier = P.tier, nt = 1 + (tier >= 2 ? 1 : 0) + (tier >= 4 ? 1 : 0);
      occ.add('0,0'); fires.push([0, 0]);
      for (var k = 0; k < nt; k++) { var a = ent + 3.1416 + (k - (nt - 1) / 2) * 1.15; put('house', Math.round(Math.cos(a) * 3.7) - 1, Math.round(Math.sin(a) * 3.7) - 1, 2, { role: 'tent' }); }
      if (tier >= 2) for (var q = 0; q < 14; q++) { var b = q / 14 * 6.2832; if (angDiff(b, ent) < 0.6) continue; put('palisade', Math.round(Math.cos(b) * 5.2), Math.round(Math.sin(b) * 5.2), 1, { role: 'stake' }); }
      for (var t2 = 0; t2 < tier - 2; t2++) { var c = ent + 1.57 + t2 * 3.1416; put('tower', Math.round(Math.cos(c) * 4.4) - 1, Math.round(Math.sin(c) * 4.4) - 1, 2, { role: 'watch' }); }
      for (var sy = -4; sy <= 4; sy++) for (var sx = -4; sx <= 4; sx++) { var dd = Math.hypot(sx, sy); if (dd >= 1.2 && dd <= 3.7 && !occ.has(sx + ',' + sy)) slots.push([sx, sy]); }
      for (var m = slots.length - 1; m > 0; m--) { var r2 = Math.floor(R() * (m + 1)), tmp = slots[m]; slots[m] = slots[r2]; slots[r2] = tmp; }
    } else if (P.kind === 'monastery') {
      put('monastery', -1, -1, 3, { use: 1, name: nm, role: 'church' });   // its own sprite (chapel, bell tower and cloister wall in one 3x3 footprint)
    } else if (P.kind === 'merc') {
      put('stable', -1, -1, 3, { use: 1, name: nm, role: 'camp' }); put('house', 3, -1, 2, { role: 'tent' }); put('palisade', -3, 2, 1); put('palisade', -2, 2, 1); occ.add('0,3'); fires.push([0, 3]);
    } else if (P.kind === 'relic') {
      put('house', -1, -1, 2, { use: 1, name: nm, role: 'shrine' }); put('palisade', -2, -2, 1); put('palisade', 2, -2, 1); put('palisade', -2, 2, 1); put('palisade', 2, 2, 1);
    } else if (P.kind === 'ruin') {
      put('tower', -1, -1, 2, { use: 1, name: nm, role: 'ruin' }); put('stonewall', 2, -1, 1); put('stonewall', 2, 0, 1); put('stonewall', -3, 0, 1); put('stonewall', -1, 2, 1); put('stonewall', 0, 2, 1);
    } else if (P.kind === 'merchant') {
      put('market', -1, -1, 2, { use: 1, name: nm, role: 'stall' }); put('house', 2, -1, 2, { role: 'cart' });
    }
    return { parts: parts, fires: fires, slots: slots, name: nm };
  }
  function layout(st, n, placed) {
    var P = n.p, r = CLEAR_R[P.kind] + (P.kind === 'bandits' && P.tier >= 3 ? 1 : 0), spot = PW.encSpot(st, n.gx, n.gy, r, 16);
    if (!spot && r > 4) { r = 4; spot = PW.encSpot(st, n.gx, n.gy, r, 16); }
    for (var tries = 0; spot && tries < 6; tries++) {            // keep two places of one chunk apart (their cleared ground never overlaps)
      var clash = placed.some(function (o) { return Math.abs(o.gx - spot[0]) <= o.r + r + 1 && Math.abs(o.gy - spot[1]) <= o.r + r + 1; });
      if (!clash) break;
      var a = tries * 1.05 + (strHash(P.id) & 7), s2 = PW.encSpot(st, n.gx + Math.round(Math.cos(a) * (r + 6)), n.gy + Math.round(Math.sin(a) * (r + 6)), r, 16); spot = s2;
      if (tries === 5) spot = null;
    }
    if (!spot) return null;
    var b = build(P, spot[0], spot[1]);
    return { id: P.id, kind: P.kind, tier: P.tier, data: P.data, d: P.d, gx: spot[0], gy: spot[1], r: r, parts: b.parts, fires: b.fires, slots: b.slots, name: b.name, cell: { x: P.cx, y: P.cy } };
  }
  function placedIn(st, cx, cy) {
    if (!S) return []; var bk = buckets(st), k = cy * st.NC + cx, c = S.cache.get(k); if (c) return c;
    c = []; S.cache.set(k, c);
    (bk.get(k) || []).forEach(function (n) { var P = layout(st, n, c); if (P) c.push(P); });
    return c;
  }
  X.reserved = function (st, cx, cy) {
    if (!S) return null; var l = placedIn(st, cx, cy); if (!l.length) return null;
    var set = new Set(); l.forEach(function (P) { for (var j = -P.r; j <= P.r; j++) for (var i = -P.r; i <= P.r; i++) set.add((P.gx + i) + ',' + (P.gy + j)); });
    return set;
  };
  X.parts = function (st, cx, cy) { if (!S) return []; var out = []; placedIn(st, cx, cy).forEach(function (P) { P.parts.forEach(function (p) { out.push(p); }); }); return out; };
  function chunkOf(st, P) { return [Math.floor(P.gx / st.CH), Math.floor(P.gy / st.CH)]; }
  function awake(st, P) { var c = chunkOf(st, P), ox = st.ox / st.CH, oy = st.oy / st.CH, n = st.WIN / st.CH; return c[0] >= ox && c[0] < ox + n && c[1] >= oy && c[1] < oy + n; }
  function findP(id) {
    var st = PW.state(); if (!S || !st || !S.byId[id]) return null; buckets(st); var k = S.at[id]; if (k === undefined) return null;
    var l = placedIn(st, k % st.NC, Math.floor(k / st.NC)); for (var i = 0; i < l.length; i++) if (l[i].id === id) return l[i]; return null;
  }
  X.place = findP;
  X.posOf = function (id) { var P = findP(id); return P ? { gx: P.gx, gy: P.gy } : null; };

  /* --------------------------------------------------------------- spawning */
  function regrowMs(kind) { return (kind === 'bandits' ? kn('banditRegrowMin', 180) : kind === 'ruin' ? kn('ruinRegrowMin', 240) : kn('huntRegrowMin', 120)) * 60000; }
  function playable(t) {
    try { if (typeof MS_ON !== 'undefined' && (t === 'mxbow' || t === 'mlong' || t === 'jn' || t === 'mhc') && !MS_ON[t]) return 'archer'; if (t === 'hob' && typeof HOB_ON !== 'undefined' && !HOB_ON) return 'knight'; } catch (_) {}
    return t;
  }
  function slotAt(P, slot, st) { var o = P.slots[slot % Math.max(1, P.slots.length)] || [0, 1]; return { x: P.gx + o[0] - st.ox + 0.5, y: P.gy + o[1] - st.oy + 0.5 }; }
  /* the home grace period is an AWARENESS model (PE_ENC.graceActive): it ends at the earliest of the cap (PE_OW.tune.graceMin), graceAfterCastleMin after the
     Castle Age (not before graceFloorMin) and the moment the first bandit camp is seen. Camps near home (graceRadius x graceZone cells) stand their ground meanwhile. */
  function graceInfo() { var t = root.PE_OW && root.PE_OW.tune; return t && S && typeof time !== 'undefined' ? ENC.graceActive(time, S.gr, t) : { active: false, end: 0, why: 'cap' }; }
  function graceNow(P) { return graceInfo().active && P.d < kn('graceRadius', 8) * kn('graceZone', 1.6); }
  function forceOf(P) {   /* enemyage.js: a camp's strength follows the player's power (ctx.camp); the gentle first camp keeps its pacing table */
    var E = root.PE_ENEMY, o = E && E.ctx;
    if (E) E.ctx = { camp: true };
    try { return ENC.banditForce(P.tier, P.data.civ, P.data.gentle ? (tune().firstContactForce || true) : 0); }
    finally { if (E) E.ctx = o; }
  }
  function spawn(st, P) {
    var r = rec(P.id), made = 0;
    if (P.kind === 'bandits') {
      var ros = forceOf(P), types = [];
      Object.keys(ros).sort().forEach(function (t) { for (var i = 0; i < ros[t]; i++) types.push(t); });
      types.forEach(function (t, i) {
        var pos = slotAt(P, i, st), u = mkUnit(1, playable(t), pos.x, pos.y);
        u.enc = P.id; u.slot = i; u.face = (i & 1) ? 1 : -1;
        applyStance(u, graceNow(P) ? 'stand' : 'def'); if (u.stance === 'def') u.leash = kn('banditLeash', 5);
        u.sallyT = 1e12;                                              /* a bandit never charges a shooter from afar: it holds (damage() sally) */
        made++;
      });
    } else if (P.kind === 'hunt') {
      var n = Math.max(3, Math.min(7, Math.round((P.data.food || 200) / 60))), per = Math.max(60, Math.round((P.data.food || 200) * 1.5 / n));
      for (var k = 0; k < n; k++) {
        var a = k / n * 6.2832 + P.tier, rr = 1.5 + (k % 3) * 1.1, tx = P.gx + Math.round(Math.cos(a) * rr), ty = P.gy + Math.round(Math.sin(a) * rr);
        var an = PW.spawnAnimal({ kind: 'boar', x: tx, y: ty, amt: per, animal: true }); if (an) { an.enc = P.id; made++; }
      }
    }
    r.sp = 1; r.cl = 0; r.us = 0; return made;
  }
  function due(P) {
    if (P.kind !== 'bandits' && P.kind !== 'hunt') return false;
    var r = S.rec[P.id]; if (!r || !r.sp) return true;
    var at = P.kind === 'bandits' ? r.cl : r.us; return !!at && clock() - at >= regrowMs(P.kind);
  }
  X.wake = function (st, chunks) {
    if (!S) return;
    chunks.forEach(function (c) {
      placedIn(st, c[0], c[1]).forEach(function (P) { S.seen[P.id] = 1; if (due(P)) spawn(st, P); });
    });
  };
  X.resetSite = function (id) { var r = S && S.rec[id]; if (!r) return false; r.sp = 0; return true; };   /* fortify.js lazy re-roster: the camp rolls again at its next wake / spawn */
  X.spawn = function (id) { var st = PW.state(), P = findP(id); return P && awake(st, P) ? spawn(st, P) : -1; };   // test hook: (re)populate an awake place now

  /* ----------------------------------------------------------- state queries */
  function liveBandits(id) { var n = 0; for (var i = 0; i < units.length; i++) if (units[i].enc === id && !units[i].dead) n++; return n; }
  function liveHerd(id) { var n = 0; for (var i = 0; i < resources.length; i++) { var r = resources[i]; if (r.enc === id && !r.dead && (r.amt > 0 || !r.slain)) n++; } return n; }
  X.cleared = function (id) {
    if (!S) return false; var P = S.byId[id], r = S.rec[id]; if (!P) return false;
    if (P.kind === 'bandits') return !!(r && r.cl) && clock() - r.cl < regrowMs('bandits');
    if (P.kind === 'relic') return S.relics.indexOf(P.data.relicId) >= 0;
    if (P.kind === 'ruin' || P.kind === 'hunt') return !!(r && (r.us)) && clock() - r.us < regrowMs(P.kind);
    return false;
  };
  X.relics = function () { return S ? S.relics.slice() : []; };
  X.seen = function (id) { return !!(S && S.seen[id]); };
  X.markSeen = function (id) { if (S && S.byId[id]) S.seen[id] = 1; };   // a scout's report: the camp was seen from afar (its chunk never woke)
  X.list = function (kind) { return S ? S.list.filter(function (p) { return !kind || p.kind === kind; }) : []; };

  /* --------------------------------------------------------------- the panel */
  function near(b) {
    var rr = b.size / 2 + kn('useR', 8);
    for (var i = 0; i < units.length; i++) { var u = units[i]; if (u.team === 0 && !u.dead && !u.garrisoned && Math.hypot(u.x - b.cx, u.y - b.cy) <= rr) return true; }
    return false;
  }
  function nearestOwn(b) { var best = null, bd = 1e9; units.forEach(function (u) { if (u.team !== 0 || u.dead || u.garrisoned) return; var d = Math.hypot(u.x - b.cx, u.y - b.cy); if (d < bd) { bd = d; best = u; } }); return best; }
  function say(msg) { try { toast(msg); } catch (_) {} }
  function floatAt(b, str, col) { texts.push({ x: b.cx, y: b.cy - 1, str: str, t: 0, col: col || '#ffd27a' }); }
  function afterUse() { try { refreshPanel(true); } catch (_) {} try { if (root.PE_ROAM && PE_ROAM.save) PE_ROAM.save(); } catch (_) {} }
  function gate(b) { if (near(b)) return true; say(T('Walk up to it first')); try { sfx('no'); } catch (_) {} return false; }
  function freeSpots(cx, cy, n) {
    var out = [], taken = function (i, j) { return units.some(function (u) { return !u.dead && !u.garrisoned && Math.abs(u.x - (i + 0.5)) < 0.6 && Math.abs(u.y - (j + 0.5)) < 0.6; }) || out.some(function (o) { return o[0] === i && o[1] === j; }); };
    for (var r = 0; r < 9 && out.length < n; r++) for (var j = -r; j <= r && out.length < n; j++) for (var i = -r; i <= r && out.length < n; i++) {
      if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue; var x = Math.floor(cx) + i, y = Math.floor(cy) + j;
      if (passable(x, y, 0) && !taken(x, y)) out.push([x, y]);
    }
    return out;
  }
  /* names of a squad: 'Pikeman' / '4 Pikemen' (English: man -> men, else -s/-es; Spanish: the table's word, pluralised) */
  function unitLbl(type, n, short) {   // short: the narrow command-bar label (Spanish has abbreviations in ES['btn::<name>'], which stay as they are)
    var nm = OWE() ? OWE().unitName(type) : type, es = typeof LANG !== 'undefined' && LANG === 'es', base = es && root.ES && root.ES[nm] ? root.ES[nm] : nm;
    if (short && es && root.ES && root.ES['btn::' + base]) { base = root.ES['btn::' + base]; if (/\./.test(base)) return base; }
    if (n === 1) return base;
    function pl(w) {
      if (es) { if (/[íó]n$/i.test(w)) return w.replace(/í/i, 'i').replace(/ó/i, 'o') + 'es'; if (/[aeiouáéíóú]$/i.test(w)) return w + 's'; if (/z$/i.test(w)) return w.slice(0, -1) + 'ces'; return w + 'es'; }
      if (/-at-Arms$/.test(w)) return w.replace('Man-', 'Men-'); if (/man$/.test(w)) return w.slice(0, -3) + 'men'; if (/(s|x|ch|sh)$/i.test(w)) return w + 'es'; return w + 's';
    }
    var ws = base.split(' ');
    if (es) return ws.length > 1 && ws[1] === 'de' ? [pl(ws[0])].concat(ws.slice(1)).join(' ') : ws.map(pl).join(' ');
    var i = ws.length - 1; ws[i] = pl(ws[i]); return ws.join(' ');
  }
  function hire(b, P, o) {
    if (!gate(b)) return false;
    if (res[0].g < o.price) { say(T('Not enough gold.')); try { sfx('no'); } catch (_) {} return false; }
    /* owner decision 2026-11-21: mercenaries may exceed the population cap (pop 55/50 is fine); only TRAINING in buildings checks the cap */
    var own = nearestOwn(b) || { x: b.cx, y: b.cy + b.size }, spots = freeSpots(own.x, own.y, o.n), made = [];
    res[0].g -= o.price;
    for (var i = 0; i < o.n; i++) { var s = spots[i] || spots[0] || [Math.floor(own.x), Math.floor(own.y)]; var hu = mkUnit(0, playable(o.type), s[0] + 0.5, s[1] + 0.5); hu.hired = 1; made.push(hu); }
    var grp = units.filter(function (u) { return u.team === 0 && !u.dead && !u.garrisoned && Math.hypot(u.x - b.cx, u.y - b.cy) < 16; });
    selection = grp; say(T('Hired {0} {1}', o.n, unitLbl(o.type, o.n).toLowerCase())); try { sfx('ok'); } catch (_) {}
    afterUse(); return made.length;
  }
  /* the monastery's Teutonic Knight (queue item 48): one per house, hired for gold from the Castle Age. hire() does the gate,
     the price, the free-spot search and the save; this wrapper owns the once-only mark. */
  function hireTeutonic(b, P) {
    if (!root.PE_TEUTONIC) return false;
    if (rec(P.id).tk) { say(T('No more Teutonic Knights here')); try { sfx('no'); } catch (_) {} return false; }
    var n = hire(b, P, PE_TEUTONIC.offer());
    if (n) { rec(P.id).tk = 1; try { if (root.PE_ROAM && PE_ROAM.save) PE_ROAM.save(); } catch (_) {} }
    return n;
  }
  function rest(b) {
    if (!gate(b)) return false; var n = 0, hr = kn('healR', 14);
    units.forEach(function (u) { if (u.team === 0 && !u.dead && Math.hypot(u.x - b.cx, u.y - b.cy) <= hr && u.hp < u.maxhp) { u.hp = u.maxhp; n++; } });
    say(n ? T('Rested: the wounded are healed') : T('Rested')); try { sfx('ok'); } catch (_) {} afterUse(); return true;
  }
  function takeRelic(b, P) {
    if (!gate(b)) return false; var id = P.data.relicId; if (!id) return false;
    if (S.relics.indexOf(id) < 0) S.relics.push(id); S.visited[P.id] = 1;
    var nm = P.data.relicName || id; say(P.kind === 'monastery' ? T('The monks entrust you with the {0}', T(nm)) : T('Relic: {0}', T(nm))); try { sfx('ok'); } catch (_) {}
    afterUse(); return true;
  }
  function search(b, P) {
    if (!gate(b)) return false; if (X.cleared(P.id)) { say(T('Nothing left here')); return false; }
    var g = P.data.gold | 0; res[0].g += g; rec(P.id).us = clock(); floatAt(b, g + ' ' + T('gold')); say(T('+{0} gold', g)); try { sfx('ok'); } catch (_) {}
    afterUse(); return true;
  }
  function trade(b, P, i) {
    if (!gate(b)) return false;
    var r = ENC.interact({ id: P.id, kind: 'merchant', data: P.data }, ENC.newState(), {}, { g: res[0].g, f: res[0].f, w: res[0].w, s: res[0].s }, { offerIndex: i });
    if (!r.ok) { say(T('Not enough resources.')); try { sfx('no'); } catch (_) {} return false; }
    ['g', 'f', 'w', 's'].forEach(function (k) { res[0][k] = r.treasury[k] || 0; });
    var o = r.offer; say(resText(o.give) + ' → ' + resText(o.get)); try { sfx('ok'); } catch (_) {} afterUse(); return true;
  }
  function resText(x) { return x.qty + ' ' + T(RESN[x.res] || x.res); }
  var IC = {
    rest: '<svg viewBox="0 0 20 20"><path d="M10 3v14M3 10h14" stroke="#e8e2d2" stroke-width="2.6" stroke-linecap="round"/><circle cx="10" cy="10" r="7.6" fill="none" stroke="#c89b52" stroke-width="1.3"/></svg>',
    relic: '<svg viewBox="0 0 20 20"><path d="M6 4h8l-1.6 6h-4.8zM10 10v5M6.5 17h7" fill="none" stroke="#e8e2d2" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><circle cx="10" cy="2.6" r="1" fill="#c89b52"/></svg>',
    search: '<svg viewBox="0 0 20 20"><circle cx="8.5" cy="8.5" r="5" fill="none" stroke="#e8e2d2" stroke-width="1.8"/><path d="M12.3 12.3 17 17" stroke="#c89b52" stroke-width="2.2" stroke-linecap="round"/></svg>'
  };
  /* the command panel's header glyph of an encounter building: the encounter's own, never the Barracks / House icon of the sprite it borrows */
  var PIC = {
    church: '<svg viewBox="0 0 20 20"><path d="M10 1.8v5M7.6 4h4.8" stroke="#c89b52" stroke-width="1.6" stroke-linecap="round"/><path d="M4 18V9.5L10 7l6 2.5V18z" fill="#e8e2d2"/><path d="M8.2 18v-4.2a1.8 1.8 0 013.6 0V18z" fill="#5b4a33"/></svg>',
    camp: '<svg viewBox="0 0 20 20"><path d="M10 3 2.5 17h15z" fill="#e8e2d2"/><path d="M10 3v14M10 17l-3-5.6M10 17l3-5.6" stroke="#5b4a33" stroke-width="1.2" fill="none"/><path d="M1.5 17h17" stroke="#c89b52" stroke-width="1.4" stroke-linecap="round"/></svg>',
    shrine: '<svg viewBox="0 0 20 20"><path d="M6 4h8l-1.6 6H7.6zM10 10v5M6.5 17h7" fill="#e8e2d2" stroke="#e8e2d2" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="10" cy="2.2" r="1.1" fill="#c89b52"/></svg>',
    ruin: '<svg viewBox="0 0 20 20"><path d="M4 18V8l2.2-2 1.8 1.6L10 4.6V18zM12.4 18v-6.5l1.8-1.6 1.8 1.4V18z" fill="#e8e2d2"/><path d="M2.5 18h15" stroke="#c89b52" stroke-width="1.4" stroke-linecap="round"/></svg>',
    stall: '<svg viewBox="0 0 20 20"><path d="M3 8.4 4.6 4h10.8L17 8.4z" fill="#c89b52"/><path d="M4.4 8.4V17M15.6 8.4V17M4.4 12.4h11.2" stroke="#e8e2d2" stroke-width="1.5" fill="none"/><circle cx="10" cy="14.7" r="1.4" fill="#e8e2d2"/></svg>'
  };
  X.icon = function (b) { return (b && b.enc && PIC[b.role]) || ''; };
  X.acts = function (b) {
    var P = S && b && b.enc ? S.byId[b.enc] && findP(b.enc) : null; if (!P) return [];
    var acts = [], e = OWE();
    if (P.kind === 'merc' && e) {
      e.offersFor({ id: P.id, d: P.d }).concat(root.PE_VIKING ? PE_VIKING.mercOffers(P) : []).concat(root.PE_MONK && PE_MONK.mercOffer && typeof AGE !== 'undefined' ? PE_MONK.mercOffer(AGE[0]) : []).map(function (o) { return root.PE_ITALY ? PE_ITALY.mercOffer(o) : o; }).forEach(function (o) {   /* + the Viking axemen and berserkers while there is a truce (viking.js) */
        var sq = unitLbl(o.type, o.n);
        acts.push({ l: T('Hire {0} {1}: {2}g', o.n, sq, o.price), s: o.n + ' ' + unitLbl(o.type, o.n, true), c: o.price + 'g', t: 'enc', ic: (typeof ICON !== 'undefined' && ICON[o.type]) || undefined, off: res[0].g < o.price, offf: function () { return res[0].g < o.price; }, fn: function () { hire(b, P, o); } });
      });
    } else if (P.kind === 'monastery') {
      acts.push({ l: T('Rest'), s: T('Rest'), c: '', t: 'enc', ic: IC.rest, fn: function () { rest(b); } });
      if (P.data.relicId && !S.visited[P.id]) acts.push({ l: T('Take relic'), s: T('Relic'), c: '', t: 'enc', ic: IC.relic, fn: function () { takeRelic(b, P); } });
      if (root.PE_TEUTONIC && PE_TEUTONIC.ready && typeof AGE !== 'undefined' && AGE[0] >= PE_TEUTONIC.K.minAge && !(S.rec[P.id] && S.rec[P.id].tk)) {
        var to = PE_TEUTONIC.offer();
        acts.push({ l: T('Hire {0} {1}: {2}g', to.n, unitLbl(to.type, to.n), to.price), s: T('Teutonic Knight'), c: to.price + 'g', t: 'enc', ic: (typeof ICON !== 'undefined' && ICON.teutonic) || undefined, off: res[0].g < to.price, offf: function () { return res[0].g < to.price; }, fn: function () { hireTeutonic(b, P); } });
      }
    } else if (P.kind === 'relic') {
      if (!X.cleared(P.id)) acts.push({ l: T('Take relic'), s: T('Relic'), c: '', t: 'enc', ic: IC.relic, fn: function () { takeRelic(b, P); } });
    } else if (P.kind === 'ruin') {
      if (!X.cleared(P.id)) acts.push({ l: T('Search the ruins'), s: T('Search'), c: '', t: 'enc', ic: IC.search, fn: function () { search(b, P); } });
    } else if (P.kind === 'merchant') {
      (P.data.offers || []).forEach(function (o, i) {
        var buy = o.give.res === 'g', other = buy ? o.get : o.give, gold = buy ? o.give : o.get;
        var l = T(buy ? 'Buy {0} {1}: {2}g' : 'Sell {0} {1}: +{2}g', other.qty, T(RESN[other.res]), gold.qty);
        acts.push({ l: l, s: T(buy ? 'Buy {0} {1}' : 'Sell {0} {1}', other.qty, T(RESN[other.res])), c: (buy ? '' : '+') + gold.qty + 'g', t: 'enc', ic: (typeof ICON !== 'undefined' && ICON.trade) || undefined, off: (res[0][o.give.res] || 0) < o.give.qty, fn: function () { trade(b, P, i); } });
      });
    }
    return acts;
  };
  X.title = function (b) { var P = S && b && b.enc ? S.byId[b.enc] : null; return P ? monName(P) : ''; };
  X.use = function (id, label) {   // test hook: press the panel button whose label starts with `label` on the awake place `id`
    var st = PW.state(), P = findP(id); if (!P || !awake(st, P)) return false;
    var b = buildings.filter(function (q) { return q.enc === id && q.use; })[0]; if (!b) return false;
    var a = X.acts(b).filter(function (q) { return q.l.indexOf(label) === 0; })[0]; if (!a) return false; a.fn(); return true;
  };

  /* ------------------------------------------------------------ per-frame work */
  function relicIncome(dt) {
    if (!S.relics.length || dt <= 0 || dt > 5) return;
    S.inc += S.relics.length * 24 / 60 * dt; if (S.inc >= 1) { var g = Math.floor(S.inc); S.inc -= g; res[0].g += g; }
  }
  function flame(st, P) {
    P.fires.forEach(function (f) {
      var p = w2s(P.gx + f[0] - st.ox + 0.5, P.gy + f[1] - st.oy + 0.5);
      for (var i = 0; i < 2; i++) parts.push({ x: p[0] + rnd(-3, 3), y: p[1] - 4, vx: rnd(-4, 4), vy: -rnd(18, 42), g: -6, life: 0, max: rnd(0.35, 0.7), r: rnd(1.8, 3.2), col: i ? '#ffd27a' : '#ff8a2a' });
    });
  }
  X.tick = function () {
    if (!S || !X.on || typeof time === 'undefined') return; var st = PW.state(); if (!st || st.busy) return;
    var dt = time - S.lastT; S.lastT = time; relicIncome(dt); awareness(); stationHeal(dt);
    if (root.PE_CHANT) { try { PE_CHANT.tick(); } catch (_) { } }   /* monastery-proximity chant (chant.js): audio never breaks the world */
    var ox = st.ox / st.CH, oy = st.oy / st.CH, n = st.WIN / st.CH, cx, cy;
    if (time >= S.fxT || S.fxT - time > 1) { S.fxT = time + 0.12; for (cy = oy; cy < oy + n; cy++) for (cx = ox; cx < ox + n; cx++) placedIn(st, cx, cy).forEach(function (P) { if (P.fires.length && burning(P)) flame(st, P); }); }
    if (time < S.tkT && S.tkT - time < 1) return; S.tkT = time + 0.5;
    for (cy = oy; cy < oy + n; cy++) for (cx = ox; cx < ox + n; cx++) placedIn(st, cx, cy).forEach(function (P) { work(st, P); });
    selSig();
  };
  /* HEALING STATIONS (owner 2026-11-22): a map monastery heals every unit of yours within K.stationR tiles of its walls at K.stationRate hp/s (villagers and monks too); enemies and bandits do not use it.
     No beam: a few gold sparkles rise from the unit being healed. The awake monasteries are the buildings of the window (cached half a second). */
  function stationHeal(dt) {
    var M = root.PE_MONK; if (!M || !M.stationTick || !(dt > 0)) return; if (dt > 0.25) dt = 0.25;
    var wk = PW.state(); wk = wk.ox + ',' + wk.oy; if (!S.stL || S.stK !== wk || time >= S.stT || S.stT - time > 2) { S.stK = wk; S.stT = time + 0.5; S.stL = buildings.filter(function (b) { return b.enc && b.type === 'monastery' && !b.dead; }); }
    if (!S.stL.length) return;
    M.stationTick(units, S.stL, dt, function (u) {
      if (time < (u._stFx || 0)) return; u._stFx = time + 0.22;
      var p = w2s(u.x, u.y);
      for (var i = 0; i < 2; i++) parts.push({ x: p[0] + rnd(-6, 6), y: p[1] - rnd(4, 18), vx: rnd(-3, 3), vy: -rnd(14, 26), g: -4, life: 0, max: rnd(0.5, 0.9), r: rnd(1.7, 2.8), col: i ? '#fff3c0' : '#f2d27a' });
    });
  }
  /* AWARENESS: the clock of the home grace period. The Castle Age and the first bandit camp the player has seen (its ground is in the discovered fog:
     the Hobelar's light, a building's sight; it also enters the Map's Targets list as before) are recorded once; the first camp gives one small toast, no sound, no panel. */
  var DIRS = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east'];
  function campSeen(p) {        // in the player's own discovered fog (the Hobelar's light, a building's sight); the home region revealed at the start does not count
    var st = PW.state(), E = root.PE_ENDLESS; if (!st || !E || !E.discovered) return false;
    if (p.d * st.F <= (E.K && E.K.homeR || 36) + 2) return false;
    return !!E.discovered((p.cx - st.c0x) * st.F, (p.cy - st.c0y) * st.F);   // the nominal cell centre: cheap (findP would lay out and generate every far chunk)
  }
  function awareness() {
    var g = S.gr; if (!g) return;
    if (!g.ca && typeof AGE !== 'undefined' && AGE[0] >= 3) g.ca = Math.max(1, time);
    if (g.sn || time < S.awT && S.awT - time < 5) return; S.awT = time + 1;
    var first = null;
    S.list.forEach(function (p) { if (p.kind === 'bandits' && campSeen(p) && (!first || p.d < first.d)) first = p; });
    if (!first) return;
    g.sn = Math.max(1, time); S.seen[first.id] = 1;
    if (!g.ts) {
      g.ts = 1; var st = PW.state(), ang = Math.atan2(first.cy - (S.home.y + 0.5), first.cx - (S.home.x + 0.5)), km = Math.round(first.d * (st ? st.F : 4));
      say(T('Bandit camp spotted {0} km {1}', km, T(DIRS[((Math.round(ang / (Math.PI / 4)) % 8) + 8) % 8])));
    }
  }
  X.grace = function () { var i = graceInfo(); return { active: i.active, end: i.end, why: i.why, ca: S ? S.gr.ca : 0, sn: S ? S.gr.sn : 0, toast: S ? S.gr.ts : 0 }; };
  function burning(P) { var r = S.rec[P.id]; return P.kind === 'merc' || (P.kind === 'bandits' && !!r && !!r.sp && !r.cl); }
  function work(st, P) {
    var r = S.rec[P.id];
    if (P.kind === 'bandits') {
      if (!r || !r.sp) return;
      if (r.cl) { if (due(P) && !ownNear(st, P, 10)) spawn(st, P); return; }
      var live = [], i; for (i = 0; i < units.length; i++) if (units[i].enc === P.id && !units[i].dead) live.push(units[i]);
      if (!live.length) { cleared(st, P); return; }
      var grace = graceNow(P), leash = kn('banditLeash', 5);
      live.forEach(function (u) {
        var want = grace ? 'stand' : 'def'; if (u.stance !== want) { applyStance(u, want); if (!grace) u.leash = leash; }
        if (!grace && u.leash !== leash) u.leash = leash;
        if (u.order && u.order.type === 'idle' && !u.moving && time > (u.pT || 0)) {            /* back to the post (the engine walks them back to where the fight began; this closes the gap) */
          u.pT = time + 1.5; var pos = slotAt(P, u.slot || 0, st);
          if (Math.hypot(u.x - pos.x, u.y - pos.y) > 1.1) { u.order = { type: 'move' }; u.path = null; u.nT = 0; setPath(u, pos.x, pos.y); }
        }
      });
    } else if (P.kind === 'hunt') {
      if (!r || !r.sp) return;
      if (r.us) { if (due(P) && !ownNear(st, P, 10)) spawn(st, P); return; }
      if (!liveHerd(P.id)) r.us = clock();
    }
  }
  function ownNear(st, P, d) { var x = P.gx - st.ox, y = P.gy - st.oy; return units.some(function (u) { return u.team === 0 && !u.dead && Math.hypot(u.x - x, u.y - y) < d; }); }
  function cleared(st, P) {
    var r = rec(P.id), loot = ENC.banditLoot(P.tier, tune()); r.cl = clock(); res[0].g += loot;
    texts.push({ x: P.gx - st.ox + 0.5, y: P.gy - st.oy - 1, str: loot + ' ' + T('gold'), t: 0, col: '#ffd27a' });
    say(T('+{0} gold', loot) + ' · ' + T('The camp is cleared')); try { sfx('ok'); } catch (_) {}
    X.lastLoot = { id: P.id, loot: loot, at: r.cl };
    try { if (root.PE_RATING_LOCAL) root.PE_RATING_LOCAL.fight('camp', P.id, true, { tier: P.tier }); } catch (_) {}   /* the hidden local rating (ratinglocal.js) */
  }
  function selSig() {   // the open panel of a monastery / camp / merchant follows the stock and the distance
    var s = selection.length === 1 && selection[0].kind === 'bld' && selection[0].use ? selection[0] : null;
    var sig = s ? s.id + '|' + X.acts(s).map(function (a) { return a.l + (a.off ? '!' : ''); }).join(',') + '|' + (near(s) ? 1 : 0) : '';
    if (sig !== S.sig) { S.sig = sig; if (s) { try { refreshPanel(true); } catch (_) {} } }
  }

  /* -------------------------------------------------- overlay: banners and names */
  X.draw = function (c, W, Hh) {
    if (!S || !X.on || typeof zoom === 'undefined') return; var st = PW.state(); if (!st) return;
    var ox = st.ox / st.CH, oy = st.oy / st.CH, n = st.WIN / st.CH, z = zoom, EN = root.PE_ENDLESS;
    c.textAlign = 'center';
    for (var cy = oy; cy < oy + n; cy++) for (var cx = ox; cx < ox + n; cx++) placedIn(st, cx, cy).forEach(function (P) {
      var lx = P.gx - st.ox + 0.5, ly = P.gy - st.oy + 0.5, p = w2s(lx, ly), sx = cw / 2 + (p[0] - camX) * z, sy = ch / 2 + (p[1] - camY) * z;
      if (sx < -80 || sy < -80 || sx > W + 80 || sy > Hh + 80) return;
      if (EN && EN.shown && EN.on && EN.on() && !EN.shown(P.gx, P.gy)) return;   /* undiscovered ground keeps its camps, flags and names secret */
      var bandit = P.kind === 'bandits', gone = bandit ? !!(S.rec[P.id] && S.rec[P.id].cl) : (P.kind === 'ruin' || P.kind === 'relic' || P.kind === 'hunt') && X.cleared(P.id);
      if (bandit && !gone) {
        var h = 46 * z + 8; c.strokeStyle = '#1b1408'; c.lineWidth = 3.4; c.beginPath(); c.moveTo(sx, sy - 4 * z); c.lineTo(sx, sy - h); c.stroke();
        c.strokeStyle = '#d9bb7a'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(sx, sy - 4 * z); c.lineTo(sx, sy - h); c.stroke();
        c.fillStyle = '#b8322a'; c.strokeStyle = '#1b0a08'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(sx + 1, sy - h); c.lineTo(sx + 17, sy - h + 4); c.lineTo(sx + 12, sy - h + 10); c.lineTo(sx + 17, sy - h + 16); c.lineTo(sx + 1, sy - h + 16); c.closePath(); c.fill(); c.stroke();
        c.fillStyle = '#e5534b'; for (var i = 0; i < P.tier; i++) { c.beginPath(); c.arc(sx + (i - (P.tier - 1) / 2) * 7, sy - h - 8, 2.5, 0, 6.2832); c.fill(); c.stroke(); }
        label(c, T(P.tier >= 3 ? NAME.fort : NAME.bandits), sx, sy - h - 20);
      } else if (!bandit && P.kind !== 'hunt' && !gone) { label(c, P.name, sx, sy - (P.kind === 'monastery' ? 66 : 40) * z - 6); }   // the monastery is taller: its name floats above the bell tower
      else if (P.kind === 'hunt' && !gone) label(c, T(P.data.name || NAME.hunt), sx, sy - 30 * z);
    });
    c.textAlign = 'start';
  };
  function label(c, txt, X0, Y0) { c.save(); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over'; c.shadowBlur = 0; c.shadowColor = 'rgba(0,0,0,0)'; c.filter = 'none'; c.font = '700 12px Palatino,Georgia,serif'; c.lineJoin = 'round'; c.lineWidth = 3.4; c.strokeStyle = 'rgba(14,10,4,.9)'; c.strokeText(txt, X0, Y0); c.fillStyle = '#f3e6c0'; c.fillText(txt, X0, Y0); c.restore(); }   /* F22: the label sets its own state (a leaked alpha/composite/filter left some labels black-only in WebKit) */

  /* ------------------------------------------------------ raid targets (the Map) */
  function owPlace(id) {
    var e = OWE(); if (!e) return null;
    if (!S.ow) { S.ow = {}; e.places('bandits').forEach(function (p) { S.ow[p.id] = p; }); }
    return S.ow[id] || null;
  }
  /* camps and forts, nearest first: the ones the group has seen (their chunk woke) or the map shows; a camp pays once per regrow period */
  X.targets = function (from) {
    if (!S) return []; var st = PW.state(), e = OWE(), out = [];
    S.list.forEach(function (p) {
      if (p.kind !== 'bandits' || X.cleared(p.id)) return;
      var EN = root.PE_ENDLESS, gx0 = Math.floor((p.cx - st.c0x) * st.F), gy0 = Math.floor((p.cy - st.c0y) * st.F);   // F06: only SEEN camps: the group saw them, or their ground is in the discovered fog
      if (!S.seen[p.id] && !(EN && EN.discovered && EN.discovered(gx0, gy0))) return;
      var gx = Math.floor((p.cx - st.c0x) * st.F), gy = Math.floor((p.cy - st.c0y) * st.F), P = findP(p.id);
      if (P) { gx = P.gx; gy = P.gy; }
      out.push({ id: p.id, name: T(p.tier >= 3 ? NAME.fort : NAME.bandits), fort: p.tier >= 3, tier: p.tier, gx: gx, gy: gy, dist: Math.hypot(gx - from.gx, gy - from.gy), loot: ENC.banditLoot(p.tier, tune()), force: Object.keys(forceOf(p)).reduce(function (n, k) { return n + forceOf(p)[k]; }, 0) });
    });
    out.sort(function (a, b) { return a.dist - b.dist || (a.id < b.id ? -1 : 1); });
    return out;
  };
  /* the healing stations (map monasteries) the group has seen or the map shows, nearest first: {id, name, abbey, gx, gy, dist}. They are NOT raid targets (no loot, never attacked) */
  X.stations = function (from, n) {
    if (!S) return []; var st = PW.state(), EN = root.PE_ENDLESS, out = [];
    S.list.forEach(function (p) {
      if (p.kind !== 'monastery') return;
      var gx = Math.floor((p.cx - st.c0x) * st.F), gy = Math.floor((p.cy - st.c0y) * st.F);
      if (!S.seen[p.id] && !(EN && EN.discovered && EN.discovered(gx, gy))) return;
      out.push({ id: p.id, name: T('Healing station'), abbey: p.data.abbey || '', gx: gx, gy: gy, dist: Math.hypot(gx - from.gx, gy - from.gy) });
    });
    out.sort(function (a, b) { return a.dist - b.dist || (a.id < b.id ? -1 : 1); }); return n ? out.slice(0, n) : out;
  };
  X.visit = function (id) {   // march the group to the walls of a healing station
    var R = root.PE_ROAM; if (!R || !R.ready) return false; var pos = X.posOf(id); if (!pos || !R.go) return false;
    try { if (root.PE_OW && root.PE_OW.isOpen()) root.PE_OW.close(); } catch (_) {}
    R.go(pos.gx, pos.gy + 3); return true;
  };
  X.send = function (id) {     // march the group to the edge of the camp (the fight is then played with the normal commands)
    if (root.PE_REALM && PE_REALM.town(id)) return PE_REALM.send(id);   // an enemy town: no prompt, the group just marches there
    var R = root.PE_ROAM; if (!R || !R.ready) return false; var g = R.info().group, pos = X.posOf(id); if (!pos || !g.n) return false;
    var vx = g.gx - pos.gx, vy = g.gy - pos.gy, L = Math.hypot(vx, vy) || 1, stop = 10;
    if (L < stop + 1) { return true; }
    try { if (root.PE_OW && root.PE_OW.isOpen()) root.PE_OW.close(); } catch (_) {}
    R.go(pos.gx + vx / L * stop, pos.gy + vy / L * stop); return true;
  };
  var panel = null, CSS = '#rtTargets{position:absolute;right:calc(64px + env(safe-area-inset-right));top:calc(54px + env(safe-area-inset-top));width:min(260px,calc(100% - 140px - env(safe-area-inset-right)));box-sizing:border-box;background:rgba(10,14,9,.92);border:1px solid #c9a253;border-radius:12px;padding:8px 10px;z-index:2;max-height:56%;overflow:auto;font:12px/1.3 Palatino,Georgia,serif;color:#d9d1bd}' +
    '#rtTargets h4{display:flex;align-items:center;justify-content:space-between;gap:6px;margin:0 0 4px;font-size:13px;color:#ecd29a;letter-spacing:.03em}#rtTargets .rtRow{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:4px 0;border-top:1px solid rgba(201,162,83,.25)}' +
    '#rtTargets .rtPips{color:#e5534b;letter-spacing:1px;white-space:nowrap}#rtTargets .rtRow>div:first-child{min-width:0}#rtTargets .rtNo{white-space:normal}#rtTargets .rtRow>button{flex:none}#rtTargets b{color:#f3e6c0;font-size:12px}#rtTargets button{font:700 11px Palatino,Georgia,serif;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:8px;padding:5px 9px;cursor:pointer;white-space:nowrap}' +
    '#rtTargets .rtNone{opacity:.7}#rtTargets .rtSiege{border-top:1px solid rgba(224,106,90,.55)}#rtTargets .rtSiege b{color:#ff9a8a}#rtTargets .rtSiege .rtPips{color:#ffb08a}';
  function renderTargets() {
    var e = OWE(), ov = e && e.dom(); if (!ov || !S || !root.PE_ROAM) return;
    if (!panel) {
      var st = doc.createElement('style'); st.textContent = CSS; doc.head.appendChild(st);
      panel = doc.createElement('div'); panel.id = 'rtTargets'; ov.appendChild(panel);
      panel.addEventListener('click', function (ev) { var a = ev.target.closest && ev.target.closest('button[data-atk]'); if (a && root.PE_ATTACK) { try { if (root.PE_OW && PE_OW.isOpen()) PE_OW.close(); } catch (_) {} PE_ATTACK.open(); return; } var so = ev.target.closest && ev.target.closest('button[data-sortie]'); if (so && root.PE_SIEGE) { try { if (root.PE_OW && PE_OW.isOpen()) PE_OW.close(); } catch (_) {} PE_SIEGE.sortie(so.getAttribute('data-sortie')); return; } var v = ev.target.closest && ev.target.closest('button[data-st]'); if (v) { X.visit(v.getAttribute('data-st')); return; } var b = ev.target.closest && ev.target.closest('button[data-id]'); if (b && !(root.PE_ATTACK && PE_ATTACK.go(b.getAttribute('data-id')))) X.send(b.getAttribute('data-id')); });
      panel.addEventListener('pointerdown', function (ev) { ev.stopPropagation(); });
    }
    var g = PE_ROAM.info().group, l = X.targets(g), h = '<h4>' + T('Targets') + (root.PE_ATTACK ? ' <button data-atk="1">' + T('Attack') + '</button>' : '') + '</h4>';
    if (root.PE_SIEGE) PE_SIEGE.rows().slice(0, 2).forEach(function (s) {   /* a siege on your village: the alert's row, with the Sortie button (siege.js) */
      var d = Math.round(Math.hypot(s.gx - g.gx, s.gy - g.gy));
      h += '<div class="rtRow rtSiege" data-siege="' + esc(s.id) + '"><div><span class="rtPips">!</span> <b>' + esc(s.text) + '</b><br><span class="rtNo">' + T('{0} km', d) + '</span></div><button data-sortie="' + esc(s.id) + '">' + T('Sortie') + '</button></div>';
    });
    if (root.PE_REALM && PE_REALM.active()) l = l.concat(PE_REALM.targets(g)).sort(function (a, b) { return a.dist - b.dist; });   /* the seen enemy towns (realm.js) */
    l = l.slice(0, 6);
    if (!l.length && !X.stations(g, 1).length) h += '<div class="rtNone">' + T('No camps found yet. Explore to find them.') + '</div>';
    l.forEach(function (t) {
      if (t.town) { h += PE_REALM.rowHtml(t); return; }
      h += '<div class="rtRow" data-row="' + t.id + '"><div><span class="rtPips">' + new Array(t.tier + 1).join('●') + '</span> <b>' + t.name + '</b><br><span class="rtNo">' + T('{0} km', Math.round(t.dist)) + '</span> · <span class="rtNo">' + (t.force === 1 ? T('1 man') : T('{0} men', t.force)) + '</span> · <span class="rtNo">' + T('Loot {0}', t.loot) + '</span></div><button data-id="' + t.id + '">' + T('Send group') + '</button></div>';
    });
    X.stations(g, 2).forEach(function (t) { h += '<div class="rtRow" data-row="' + t.id + '"><div><b>' + t.name + '</b>' + (t.abbey ? ' · ' + t.abbey : '') + '<br><span class="rtNo">' + T('{0} km', Math.round(t.dist)) + '</span> · <span class="rtNo">' + T('No loot') + '</span></div><button data-st="' + t.id + '">' + T('Go there') + '</button></div>'; });
    if (root.PE_REALM && PE_REALM.active()) h += PE_REALM.tributaryHtml();
    if (panel.innerHTML !== h) panel.innerHTML = h;
  }
  X.renderTargets = renderTargets;
  X.mapOpened = function () { renderTargets(); if (!X._iv) X._iv = setInterval(function () { try { if (root.PE_OW && PE_OW.isOpen()) renderTargets(); } catch (_) {} }, 1000); };
  X.stranded = null;

  root.PE_RENC = X;
})(typeof self !== 'undefined' ? self : this);
