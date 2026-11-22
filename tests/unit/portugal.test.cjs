/* Unit tests for Portugal's open-world and unit side (civ 'por'; ios/WebGame/homepick.js, portugal.js, gunacc.js, realm.js, encounters.js, diplomacy.js): a start pool in region 15 only (the six
   widened hamlets / villages / towns the baked map offers), the default start pt-evora is a real settlement of that pool and every start table agrees on it, region 15 is Portugal's own
   realm (a 'por' roster, no longer Spain's), Portugal is friendly with England and Spain, and the Arcabuzeiro shoots with the arquebus accuracy class. The browser side is tests/test_portugal.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, P = H.umd('homepick.js'), fs = require('fs'), path = require('path'), vm = require('vm');
var GAME = path.join(__dirname, '..', '..', 'ios', 'WebGame');
function src(f) { return fs.readFileSync(path.join(GAME, f), 'utf8'); }

test('Portugal has a start pool: hamlets, villages and towns of region 15 only, the widened six (the baked map is sparse)', async function (t) {
  var w = await H.bakedWorld(), p = P.pool(w, 'por');
  t.deep(P.REGIONS.por, [15]); t.ge(p.length, 6, 'pool size ' + p.length);
  p.forEach(function (n) { t.eq(n.k, 15, n.id + ' region'); t.ok(['hamlet', 'village', 'town'].indexOf(n.rank) >= 0, n.id + ' rank ' + n.rank); t.ge(n.rivalKm, 18, n.id + ' rival km'); t.ok(/^pt-/.test(n.id), n.id); });
});
test('pick is deterministic per seed and always lands in the pool', async function (t) {
  var w = await H.bakedWorld(), ids = P.pool(w, 'por').map(function (n) { return n.id; });
  [0, 1, 7, 12345, 4294967295, 20261122].forEach(function (s) { var a = P.pick(w, 'por', s), b = P.pick(w, 'por', s); t.eq(a.id, b.id, 'seed ' + s); t.ok(ids.indexOf(a.id) >= 0, a.id + ' in pool'); });
  var seen = {}; for (var s = 0; s < 40; s++) seen[P.pick(w, 'por', s).id] = 1; t.ge(Object.keys(seen).length, 3, 'different seeds give different homes');
});
test('the default start pt-evora is a real node of region 15, in the pool, and roam.js / overworld.js / encounters.js agree on it', async function (t) {
  var w = await H.bakedWorld(), n = w.nodes.filter(function (m) { return m.id === 'pt-evora'; })[0];
  t.ok(n, 'pt-evora exists'); t.eq(n.k, 15, 'region 15'); t.ok(P.pool(w, 'por').some(function (c) { return c.id === 'pt-evora'; }), 'in the pool');
  ['roam.js', 'overworld.js', 'encounters.js'].forEach(function (f) { t.ok(/por: 'pt-evora'/.test(src(f)), f + ' lists por: pt-evora'); });
});
test('Spain does not start in Portugal and Portugal is nobody else\'s home (Navarre and Portugal stay out of the Spanish pool)', async function (t) {
  var w = await H.bakedWorld(); t.deep(P.REGIONS.spa, [12, 13]);
  ['sco', 'eng', 'fra', 'spa', 'hre'].forEach(function (c) { P.pool(w, c).forEach(function (n) { t.ok(n.k !== 15, c + ' ' + n.id); }); });
});
test('region 15 fields a Portuguese roster (realm.js, encounters.js), Navarre stays Spanish, and the Portuguese realm has a roster row in every tier', function (t) {
  var c = H.makeContext({ map: 56 }); H.load(c, 'encounters.js'); H.load(c, 'realm.js');
  t.eq(H.ev(c, 'PE_REALM.REALM_CIV[15]'), 'por'); t.eq(H.ev(c, 'PE_REALM.REALM_CIV[14]'), 'spa'); t.eq(H.ev(c, 'PE_REALM.REALM_CIV[12]'), 'spa');
  var e = src('encounters.js'); t.ok(/15: 'por'/.test(e), 'encounters REGION_CIV 15 -> por'); t.eq((e.match(/\bpor:\s+\{/g) || []).length, 4, 'a por roster row in each of the four tiers');
  t.ok(/por: 'swords'/.test(src('realm.js')), 'realm.js conscripts swordsmen');
});
test('diplomacy: Portugal is friendly with England (Windsor 1386) and Spain, England and Spain keep Portugal as a friendly realm', function (t) {
  var d = src('diplomacy.js'); t.ok(/por: \[1, 12\]/.test(d), 'por friendly table'); t.ok(/eng: \[2, 4, 8, 9, 10, 15\]/.test(d) && /spa: \[5, 14, 15\]/.test(d), 'England and Spain still list 15');
});
test('gunacc: the Arcabuzeiro uses the arquebus class (S tier 0.95), the hand cannoneer the hand cannon class (0.78); no other civ changes', function (t) {
  var s = src('gunacc.js'), m = { exports: {} }; vm.compileFunction(s, ['module', 'exports'], {})(m, m.exports); var G = m.exports;
  t.eq(G.gunClass('arc'), 'arq'); t.eq(G.gunClass('hcn'), 'hc'); t.eq(G.gunClass('mhc'), 'hc'); t.eq(G.gunClass('arquebusier'), 'arq');
  t.near(G.gunBase('arc', 'por'), 0.95, 1e-9); t.near(G.gunBase('hcn', 'por'), 0.78, 1e-9, 'the hand cannon row is unchanged');
  t.ok(G.gunBase('arc', 'por') > G.gunBase('arc', 'spa') && G.gunBase('arc', 'spa') > G.gunBase('arc', 'ita'), 'Portugal > Spain > Italy'); t.ok(G.civArquebus('por') === true, 'Portugal trains the arquebusier');
});
test('portugal.js ships the documented numbers: Castle Age unique at the Castle, 70 wood 90 gold, arquebus lag, +2 scout sight', function (t) {
  var s = src('portugal.js'); t.ok(/at: 'castle'/.test(s) && /minAge: 3/.test(s), 'Castle, Castle Age'); t.ok(/cost: \{ w: 70, g: 90 \}/.test(s), 'cost'); t.ok(/gunLag: 0\.20/.test(s), 'gunLag'); t.ok(/scoutSight: 2/.test(s), 'scout sight');
  t.ok(/por:\{voice:\['pt','pt'\],unique:\['arc','arc'\],scoutSight:2\}/.test(src('index.html')), 'CIV.por row');
});
H.run();
