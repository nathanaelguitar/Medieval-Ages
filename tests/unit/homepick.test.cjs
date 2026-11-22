/* Unit tests for ios/WebGame/homepick.js: the per-player start settlement of the open world (pure; the browser side is covered by tests/test_roam_civ_picker.py).
   Deterministic from the seed, never a capital / city / great city, on land, a real settlement of the civ's realm, the first rival settlement at least 60 km away,
   a non-empty pool for sco / eng / fra / spa, different seeds give different homes, avoid / near for the future clans. */
'use strict';
var H = require('./harness.cjs'), test = H.test, P = H.umd('homepick.js');
var CIVS = ['sco', 'eng', 'fra', 'spa'];

test('the pool is non-empty for every playable civ and holds only hamlets, villages and towns of the civ\'s own regions', async function (t) {
  var w = await H.bakedWorld();
  CIVS.forEach(function (c) {
    var p = P.pool(w, c); t.ge(p.length, 6, c + ' pool size ' + p.length);
    p.forEach(function (n) { t.ok(P.REGIONS[c].indexOf(n.k) >= 0, c + ' region of ' + n.id); t.ok(['hamlet', 'village', 'town'].indexOf(n.rank) >= 0, n.id + ' rank ' + n.rank); t.ge(n.t, 3, n.id + ' is not a city or great city'); });
  });
});
test('every candidate is land, away from the map edge, not a river centre, and its nearest other settlement is 18 km or more away (and within 35 km unless the region is sparse)', async function (t) {
  var w = await H.bakedWorld();
  CIVS.forEach(function (c) {
    P.pool(w, c).forEach(function (n) {
      t.ok(w.isWalk(n.x, n.y), n.id + ' walkable'); t.no(w.river[n.y * w.W + n.x], n.id + ' not on a river centre');
      t.ge(n.x, 6); t.ge(n.y, 6); t.lt(n.x, w.W - 6); t.lt(n.y, w.H - 6);
      var best = Infinity; w.nodes.forEach(function (m) { if (m.id !== n.id) best = Math.min(best, Math.hypot(m.x - n.x, m.y - n.y) * 4); });   // any settlement: the own country's towns count too
      t.ge(best, 18, n.id + ' nearest settlement ' + Math.round(best) + ' km'); t.near(best, n.rivalKm, 0.001);
      if (!n.widened) t.le(best, 35, n.id + ' nearest within 35 km');
    });
    var by = {}; P.pool(w, c).forEach(function (n) { by[n.k] = (by[n.k] || 0) + 1; }); Object.keys(by).forEach(function (r) { t.ge(by[r], 4, c + ' region ' + r + ' keeps several settlements'); });
  });
});
test('no pool settlement is the capital of its region', async function (t) {
  var w = await H.bakedWorld(), cap = {}; w.nodes.forEach(function (n) { if (n.k > 0) { var c = cap[n.k]; if (!c || n.t < c.t || (n.t === c.t && (n.pop || 0) > (c.pop || 0))) cap[n.k] = n; } });
  CIVS.forEach(function (c) { P.pool(w, c).forEach(function (n) { t.ne(cap[n.k].id, n.id, c + ' ' + n.id); }); });
});
test('pick is deterministic: the same seed, civ and world give the same settlement; the result is in the pool', async function (t) {
  var w = await H.bakedWorld();
  CIVS.forEach(function (c) { var ids = P.pool(w, c).map(function (n) { return n.id; }); [0, 1, 7, 12345, 4294967295, 20261121].forEach(function (s) { var a = P.pick(w, c, s), b = P.pick(w, c, s); t.eq(a.id, b.id); t.ok(ids.indexOf(a.id) >= 0); }); });
});
test('Spain is Castile AND Aragon: both regions are in the pool, Navarre and Portugal are not, and Aragon towns count as neighbours like any other', async function (t) {
  var w = await H.bakedWorld(), p = P.pool(w, 'spa'), ks = {}; p.forEach(function (n) { ks[n.k] = 1; });
  t.deep(P.REGIONS.spa, [12, 13]); t.ok(ks[12] && ks[13], 'pool regions ' + Object.keys(ks)); t.no(ks[14] || ks[15], 'no Navarre / Portugal home');
  t.ge(p.length, 12);
  var cast = p.filter(function (n) { return n.k === 12; }), arag = p.filter(function (n) { return n.k === 13; }); t.ge(cast.length, 6); t.ge(arag.length, 6);
  var set = {}; for (var s = 1; s <= 80; s++) set[P.pick(w, 'spa', s * 2654435761).k] = 1; t.ok(set[12] && set[13], 'seeds reach both regions');
});
test('different seeds give different homes (several per civ), so players do not all start in one city', async function (t) {
  var w = await H.bakedWorld();
  CIVS.forEach(function (c) { var set = {}; for (var s = 1; s <= 60; s++) set[P.pick(w, c, s * 2654435761).id] = 1; t.ge(Object.keys(set).length, 4, c + ' distinct homes ' + Object.keys(set).length); });
});
test('an unknown civ has no pool; the tune is overridable and wrong types are ignored', async function (t) {
  var w = await H.bakedWorld(); t.eq(P.pick(w, 'xyz', 1), null); t.eq(P.pool(w, 'xyz').length, 0);
  var k = P.tune({ roamHomeMinRivalKm: 25, roamHomeEdgeCells: 'x', roamHomePool: ['town'] }); t.eq(k.roamHomeMinRivalKm, 25); t.eq(k.roamHomeEdgeCells, 6); t.deep(k.roamHomePool, ['town']);
  var strict = P.pool(w, 'eng', { roamHomeMinRivalKm: 25 }); t.ge(strict.length, 1); strict.forEach(function (n) { t.ge(n.rivalKm, 25); });
  P.pool(w, 'eng', { roamHomePool: ['town'] }).forEach(function (n) { t.eq(n.rank, 'town'); });
});
test('avoid keeps a second player away from the first; near keeps a clan mate close to the leader', async function (t) {
  var w = await H.bakedWorld(), first = P.pick(w, 'fra', 99);
  for (var s = 1; s <= 30; s++) { var b = P.pick(w, 'fra', s, [first]); t.ge(Math.hypot(b.x - first.x, b.y - first.y) * 4, 40, 'avoid ' + b.id); }
  for (s = 1; s <= 30; s++) { var m = P.pick(w, 'fra', s, null, { near: { x: first.x, y: first.y, maxKm: 150 } }); t.le(Math.hypot(m.x - first.x, m.y - first.y) * 4, 150, 'near ' + m.id); }
  var far = P.pick(w, 'fra', 3, null, { near: { x: 0, y: 0, maxKm: 1 } }); t.ok(far && far.id, 'nothing within range: the nearest one');
});
test('the classic homes are valid pool members or at least real settlements (the fixed ids stay usable by begin() without randomHome)', async function (t) {
  var w = await H.bakedWorld(), ids = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos' };
  Object.keys(ids).forEach(function (c) { t.ok(w.nodes.some(function (n) { return n.id === ids[c]; }), ids[c]); });
});
H.run();
