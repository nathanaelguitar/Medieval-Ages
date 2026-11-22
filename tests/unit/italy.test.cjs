/* Unit tests for Italy's open-world side (civ 'ita'; ios/WebGame/homepick.js, realm.js, diplomacy.js, italy.js, civ_unlock.js): a non-empty home pool in the Italian States
   region (17), the default start settlement it-siena is a real node of region 17 and every table agrees on it, pick is deterministic per seed, the realm maps to the Italian roster,
   the Condottieri-tradition price rule and the paid-civ list parsing. The browser side is tests/test_italy.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, P = H.umd('homepick.js'), fs = require('fs'), path = require('path');
function src(f) { return fs.readFileSync(path.join(__dirname, '..', '..', 'ios', 'WebGame', f), 'utf8'); }

test('Italy has a start pool: hamlets, villages and towns of region 17 only', async function (t) {
  var w = await H.bakedWorld(), p = P.pool(w, 'ita');
  t.deep(P.REGIONS.ita, [17]); t.ge(p.length, 6, 'pool size ' + p.length);
  p.forEach(function (n) { t.eq(n.k, 17, n.id + ' region'); t.ok(['hamlet', 'village', 'town'].indexOf(n.rank) >= 0, n.id + ' rank ' + n.rank); t.ge(n.rivalKm, 18, n.id + ' rival km'); });
});
test('pick is deterministic per seed and always lands in the pool (Italian ground)', async function (t) {
  var w = await H.bakedWorld(), ids = P.pool(w, 'ita').map(function (n) { return n.id; });
  [0, 1, 7, 12345, 4294967295, 20261122].forEach(function (s) { var a = P.pick(w, 'ita', s), b = P.pick(w, 'ita', s); t.eq(a.id, b.id, 'seed ' + s); t.ok(ids.indexOf(a.id) >= 0, a.id + ' in pool'); });
  var seen = {}; for (var s = 0; s < 40; s++) seen[P.pick(w, 'ita', s).id] = 1; t.ge(Object.keys(seen).length, 3, 'different seeds give different homes');
});
test('the default start settlement it-siena is a real node of region 17 and roam.js / overworld.js / encounters.js agree on it', async function (t) {
  var w = await H.bakedWorld(), n = w.nodes.filter(function (m) { return m.id === 'it-siena'; })[0];
  t.ok(n, 'it-siena exists'); t.eq(n.k, 17, 'region 17');
  ['roam.js', 'overworld.js', 'encounters.js'].forEach(function (f) { t.ok(/ita: 'it-siena'/.test(src(f)), f + ' lists ita: it-siena'); });
});
test('region 17 is the Italian realm: ita roster in realm.js, one diplomacy row named Italy, the Italian garrison tables exist', async function (t) {
  var r = src('realm.js'), d = src('diplomacy.js'), e = src('encounters.js');
  t.ok(/17: 'ita'/.test(r), 'REALM_CIV 17 is ita'); t.ok(/ita: 'pike'/.test(r), 'conscript');
  t.ok(/17: 'Italy'/.test(d), 'diplomacy names the realm Italy'); t.ok(!/MERGE = \{[^}]*17/.test(d), 'region 17 is not folded into another realm');
  t.eq((e.match(/ita:\s+\{/g) || []).length, 4, 'garrison rows for ita in all four tiers');
});
test('the other civs\' pools are unchanged (Italy is nobody else\'s home; Savoy 19 stays French-roster)', async function (t) {
  var w = await H.bakedWorld(); t.deep(P.REGIONS.sco, [3]); t.deep(P.REGIONS.spa, [12, 13]);
  ['sco', 'eng', 'fra', 'spa', 'hre'].forEach(function (c) { P.pool(w, c).forEach(function (n) { t.ok(n.k !== 17, c + ' ' + n.id); }); });
  t.ok(/19: 'fra'/.test(src('realm.js')), 'Savoy stays 19: fra');
});
test('Condottieri tradition: Italian squads cost 15% less in steps of 5, nobody else changes', function () {
  var g = { TEAM_CIV: ['ita', 'fra'], CIV: { ita: { merc: 0.85 } } }, vm = require('vm'), c = vm.createContext(Object.assign({ self: {} }, g));
  vm.runInContext(src('italy.js') + '\nthis.X = self.PE_ITALY;', c);
  var X = c.X;
  var run = function (civ, p) { c.TEAM_CIV[0] = civ; return X.mercOffer({ type: 'swords', n: 4, price: p }).price; };
  var T = { eq: function (a, b, m) { require('assert').strictEqual(a, b, m); } };
  T.eq(run('ita', 100), 85); T.eq(run('ita', 330), 280); T.eq(run('ita', 5), 5); T.eq(run('fra', 100), 100); T.eq(X.merc(), 0.85);
});
test('civ_unlock parses the remote list (comma string or array) and respects owned civs', function () {
  var vm = require('vm'), store = {}, ls = { getItem: function (k) { return k in store ? store[k] : null; }, setItem: function (k, v) { store[k] = String(v); } };
  var cfg = { v: 'ita, por' }, self_ = { localStorage: ls, PE_CFG: { get: function () { return cfg.v; }, onChange: function () {} } };
  var c = vm.createContext({ self: self_ }); vm.runInContext(src('civ_unlock.js') + '\nthis.U = self.PE_CIVUNLOCK;', c);
  var U = c.U, a = require('assert');
  a.deepStrictEqual(Array.from(U.paid()), ['ita', 'por']); a.ok(U.locked('ita')); a.ok(!U.locked('fra'));
  cfg.v = ['ita']; a.deepStrictEqual(Array.from(U.paid()), ['ita']); cfg.v = ''; a.strictEqual(U.paid().length, 0); a.ok(!U.locked('ita'));
  cfg.v = 'ita'; U.unlock('ita'); a.ok(!U.locked('ita')); a.ok(U.owned('ita'));
  store.pe_civ_paid = 'spa'; a.ok(U.locked('spa'), 'the dev override list');
  a.strictEqual(U.request('ita'), false, 'no purchase handler registered'); var got; U.onRequest(function (x) { got = x; }); a.strictEqual(U.request('ita'), true); a.strictEqual(got, 'ita');
});
H.run();
