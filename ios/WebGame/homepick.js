/* The start settlement of an open world is chosen per player (owner 2026-11-21: "Don't put home city. Let the engine pick, because it will differ per player. Not all
 * players need to be in the same city."). PURE rules, no DOM: PE_HOMEPICK.pick(world, civ, seed, avoid, opts) -> { id, n, x, y, k, t, rank, rivalKm } | null.
 *
 *   POOL      the settlements of the civ's home region(s) (REGIONS below: the playable realm of each civ, the same regions realm.js / diplomacy.js call its own)
 *             that are  - of a rank in tune.roamHomePool (default hamlet, village, town: never a capital, a city or a great city; realm.js rankOf),
 *                       - on open flat land (terrain class 3 or 4, not a river centre, land round it, not a small island, not within roamHomeEdgeCells of the map edge),
 *                       - with its NEAREST other settlement (any settlement of the baked world, the player's own country included: those towns are neutral AI settlements too)
 *                         between roamHomeMinRivalKm (18: no AI town next to the start) and roamHomeNearKm (35: the player finds foes / neutral settlements quickly).
 *                         The baked towns of some countries are further apart than 35 km: a region with fewer than roamHomeRegionMin settlements inside the window keeps its
 *                         roamHomeRegionMin closest-to-a-neighbour ones (`widened: true`), so the pool is never empty and a start still has a neighbour as near as the map allows.
 *             Players start in their civ's own country, spread over its home regions (the pick takes a region first, then a settlement in it).
 *   PICK      deterministic from `seed` (any integer; roam.js generates a random 32-bit one when a world is created and keeps it in the sidecar with the home id),
 *             from the pool sorted by id, so the same seed + civ + world gives the same settlement on every device.
 *   avoid     optional [{x, y}] cells (other players): settlements within tune.roamHomeSpreadKm of one are skipped (ignored if that would empty the pool).
 *   opts.near optional {x, y, maxKm}: the future clans (docs/CLANS_FRIENDS.md): pick among the pool settlements within maxKm of a leader (the nearest ones when none is).
 *   opts.exclude  optional [id]: settlements to skip (roam.js passes the ones where the window had no flat ground for a Town Center).
 *   opts.tune partial override of TUNE.
 * Cells are the world's cells; one cell is 4 km (cellKm). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(root); else root.PE_HOMEPICK = factory(root);
})(typeof self !== 'undefined' ? self : (typeof globalThis !== 'undefined' ? globalThis : this), function () {
  'use strict';
  var REGIONS = { sco: [3], eng: [1], fra: [5, 6, 7, 8, 9, 11], spa: [12, 13], hre: [16], por: [15], ita: [17] };   // 17 Italy (the baked 'Italian States': one civ and one realm, see docs/OVERWORLD_DESIGN.md); 3 Scotland; 1 England; 5-9, 11 France (Normandy, Brittany, Aquitaine, Burgundy, Languedoc); 12-13 Castile and Aragon (one civ, owner 2026-11-21; Navarre, Portugal and the Moorish south are other realms); 15 Portugal (own civ, owner 2026-11-22: 26 baked settlements, only six hamlets/villages/towns on open flat ground, all 46-53 km from their nearest neighbour, so the pool is the 'widened' six); 16 the Holy Roman Empire (the German, Austrian and Swiss lands; Bohemia, 20, is the same realm in diplomacy but not a start region)
  var TUNE = { roamHomePool: ['hamlet', 'village', 'town'], roamHomeMinRivalKm: 18, roamHomeNearKm: 35, roamHomeRegionMin: 6, roamHomeEdgeCells: 6, roamHomeSpreadKm: 40, cellKm: 4, landRadius: 3, landMin: 0.5, roamHomeLandCells: 1500 };
  function tune(o) { var k = {}, n; o = o || {}; for (n in TUNE) k[n] = typeof o[n] === typeof TUNE[n] && (typeof TUNE[n] !== 'number' || isFinite(o[n])) ? o[n] : TUNE[n]; return k; }
  function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; var t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function rankOf(t, pop, capital) { return capital ? 'capital' : t === 1 || t === 2 ? 'city' : t === 3 ? 'town' : (pop || 0) >= 15000 ? 'village' : 'hamlet'; }   // = PE_REALM.rankOf

  function capitals(w) {
    var cap = {}; w.nodes.forEach(function (n) { if (n.k > 0) { var c = cap[n.k]; if (!c || n.t < c.t || (n.t === c.t && (n.pop || 0) > (c.pop || 0))) cap[n.k] = n; } });
    return cap;
  }
  function landOk(w, n, k) {
    var i = n.y * w.W + n.x; if (!w.isWalk(n.x, n.y) || (w.river && w.river[i])) return false;
    var e = k.roamHomeEdgeCells; if (n.x < e || n.y < e || n.x >= w.W - e || n.y >= w.H - e) return false;
    var r = k.landRadius, tot = 0, ok = 0; for (var dy = -r; dy <= r; dy++) for (var dx = -r; dx <= r; dx++) { if (dx * dx + dy * dy > r * r) continue; tot++; if (w.isWalk(n.x + dx, n.y + dy)) ok++; }
    return ok >= k.landMin * tot && openGround(w, n, k) && mainland(w, n, k.roamHomeLandCells);
  }
  function openGround(w, n, k) {   // flat open ground for a Town Center and a village: the cell is open land (terrain class 3 or 4, like every classic home), not hills or mountains, and so is most of its surroundings
    var T = w.terrain, r = k.landRadius, tot = 0, ok = 0, c = T[n.y * w.W + n.x]; if (c !== 3 && c !== 4) return false;
    for (var dy = -r; dy <= r; dy++) for (var dx = -r; dx <= r; dx++) { var x = n.x + dx, y = n.y + dy; if (dx * dx + dy * dy > r * r || x < 0 || y < 0 || x >= w.W || y >= w.H) continue; tot++; var t = T[y * w.W + x]; if (t === 3 || t === 4) ok++; }
    return ok >= 0.5 * tot;
  }
  function mainland(w, n, need) {   // not a small island: a flood fill over walkable cells reaches `need` cells (capped; 4 km a cell)
    var seen = new Set([n.y * w.W + n.x]), q = [n.x, n.y], h = 0;
    while (h < q.length && seen.size < need) {
      var x = q[h++], y = q[h++];
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) { var nx = x + d[0], ny = y + d[1], i = ny * w.W + nx; if (nx >= 0 && ny >= 0 && nx < w.W && ny < w.H && !seen.has(i) && w.isWalk(nx, ny)) { seen.add(i); q.push(nx, ny); } });
    }
    return seen.size >= need;
  }
  function nearestKm(w, n, k) {   // the nearest other settlement of the world, any realm
    var best = Infinity; for (var i = 0; i < w.nodes.length; i++) { var m = w.nodes[i]; if (m === n || m.id === n.id) continue; var d = Math.hypot(m.x - n.x, m.y - n.y) * k.cellKm; if (d < best) best = d; }
    return best;
  }
  /* every eligible start settlement of a civ, sorted by id: [{ id, n, x, y, k, t, rank, rivalKm }] */
  function pool(w, civ, over) {
    var k = tune(over), regs = REGIONS[civ] || [], cap = capitals(w), out = [], byReg = {};
    w.nodes.forEach(function (n) {
      if (regs.indexOf(n.k) < 0) return;
      var rank = rankOf(n.t, n.pop, cap[n.k] === n); if (k.roamHomePool.indexOf(rank) < 0 || !landOk(w, n, k)) return;
      var rv = nearestKm(w, n, k); if (!(rv >= k.roamHomeMinRivalKm)) return;
      (byReg[n.k] = byReg[n.k] || []).push({ id: n.id, n: n.n, x: n.x, y: n.y, k: n.k, t: n.t, rank: rank, rivalKm: rv, widened: false });   // rivalKm = the distance to the nearest other settlement
    });
    Object.keys(byReg).forEach(function (r) {
      var g = byReg[r], near = g.filter(function (c) { return c.rivalKm <= k.roamHomeNearKm; });
      if (near.length < k.roamHomeRegionMin) {
        g.sort(function (a, b) { return a.rivalKm - b.rivalKm || (a.id < b.id ? -1 : 1); }); near = g.slice(0, k.roamHomeRegionMin); near.forEach(function (c) { c.widened = c.rivalKm > k.roamHomeNearKm; });
      }
      near.forEach(function (c) { out.push(c); });
    });
    out.sort(function (a, b) { return a.id < b.id ? -1 : a.id > b.id ? 1 : 0; });
    return out;
  }
  function pick(w, civ, seed, avoid, opts) {
    opts = opts || {}; var k = tune(opts.tune), p = pool(w, civ, opts.tune), ex = opts.exclude;
    if (ex && ex.length) p = p.filter(function (c) { return ex.indexOf(c.id) < 0; });   // settlements the engine found no flat ground for (roam.js tries the next one)
    if (!p.length) return null;
    function km(a, b) { return Math.hypot(a.x - b.x, a.y - b.y) * k.cellKm; }
    if (avoid && avoid.length) { var f = p.filter(function (c) { return avoid.every(function (a) { return km(c, a) >= k.roamHomeSpreadKm; }); }); if (f.length) p = f; }
    var nr = opts.near; if (nr && isFinite(nr.x) && isFinite(nr.y)) {
      var mx = isFinite(nr.maxKm) ? nr.maxKm : 60, f2 = p.filter(function (c) { return km(c, nr) <= mx; });
      if (f2.length) p = f2; else { var bd = Infinity, b = null; p.forEach(function (c) { var d = km(c, nr); if (d < bd) { bd = d; b = c; } }); p = [b]; }
    }
    var rng = mulberry32((seed >>> 0) ^ 0x9E3779B9), ks = [];   // spread over the civ's home regions: a region first (equal weight), then a settlement in it
    p.forEach(function (c) { if (ks.indexOf(c.k) < 0) ks.push(c.k); }); ks.sort(function (a, b) { return a - b; });
    var reg = ks[Math.floor(rng() * ks.length)], inReg = p.filter(function (c) { return c.k === reg; });
    return inReg[Math.floor(rng() * inReg.length)];
  }
  return { REGIONS: REGIONS, TUNE: TUNE, tune: tune, rankOf: rankOf, pool: pool, pick: pick, mulberry32: mulberry32 };
});
