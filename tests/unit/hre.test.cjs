/* Unit tests for the Holy Roman Empire's open-world side (civ 'hre'; ios/WebGame/homepick.js, hre.js): a non-empty home pool in the Empire's own region (16), the
   start settlement id de-ulm is a real settlement of that region, pick is deterministic per seed, Bohemia (20) is not a start region. The browser side is tests/test_hre.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, P = H.umd('homepick.js'), fs = require('fs'), path = require('path');

test('the Empire has a start pool: hamlets, villages and towns of region 16 only', async function (t) {
  var w = await H.bakedWorld(), p = P.pool(w, 'hre');
  t.deep(P.REGIONS.hre, [16]); t.ge(p.length, 6, 'pool size ' + p.length);
  p.forEach(function (n) { t.eq(n.k, 16, n.id + ' region'); t.ok(['hamlet', 'village', 'town'].indexOf(n.rank) >= 0, n.id + ' rank ' + n.rank); t.ge(n.rivalKm, 18, n.id + ' rival km'); });
});
test('pick is deterministic per seed and always lands in the pool (German, Austrian or Swiss ground)', async function (t) {
  var w = await H.bakedWorld(), ids = P.pool(w, 'hre').map(function (n) { return n.id; });
  [0, 1, 7, 12345, 4294967295, 20261121].forEach(function (s) { var a = P.pick(w, 'hre', s), b = P.pick(w, 'hre', s); t.eq(a.id, b.id, 'seed ' + s); t.ok(ids.indexOf(a.id) >= 0, a.id + ' in pool'); });
  var seen = {}; for (var s = 0; s < 40; s++) seen[P.pick(w, 'hre', s).id] = 1; t.ge(Object.keys(seen).length, 4, 'different seeds give different homes');
});
test('the default start settlement de-ulm is a real node of region 16 and roam.js / overworld.js / encounters.js agree on it', async function (t) {
  var w = await H.bakedWorld(), n = w.nodes.filter(function (m) { return m.id === 'de-ulm'; })[0];
  t.ok(n, 'de-ulm exists'); t.eq(n.k, 16, 'region 16');
  ['roam.js', 'overworld.js', 'encounters.js'].forEach(function (f) { var s = fs.readFileSync(path.join(__dirname, '..', '..', 'ios', 'WebGame', f), 'utf8'); t.ok(/hre: 'de-ulm'/.test(s), f + ' lists hre: de-ulm'); });
});
test('the other civs\' pools are unchanged (Bohemia and the Empire are nobody else\'s home)', async function (t) {
  var w = await H.bakedWorld(); t.deep(P.REGIONS.sco, [3]); t.deep(P.REGIONS.spa, [12, 13]);
  ['sco', 'eng', 'fra', 'spa'].forEach(function (c) { P.pool(w, c).forEach(function (n) { t.ok(n.k !== 16 && n.k !== 20, c + ' ' + n.id); }); });
});
H.run();
