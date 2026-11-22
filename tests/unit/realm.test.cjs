/* enemy realms (docs/ENEMY_REALMS.md): the PURE rules of realm.js: rank, tier, garrison roster by rank/tier/distance/civ (deterministic, first towns weak), tribute, away catch-up caps,
   the capture timer, regrow, and the plan over the baked world (nearest enemy town of each civ is 60+ km away, tier 1, 4 to 6 men). The engine glue is covered in tests/test_roam_realms.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function setup() { var c = H.makeContext({ map: 56 }); H.load(c, 'encounters.js'); H.load(c, 'realm.js'); return c; }
function R(c, code) { return H.ev(c, code); }
var HOMES = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos' };

test('defaults are the documented ones and wrong-typed overrides are ignored', function (t) {
  var c = setup(), k = R(c, 'PE_REALM.tune()');
  t.eq(k.realmMinKm, 60); t.eq(k.realmCaptureSec, 20); t.eq(k.realmTributeIntervalMin, 5); t.eq(k.realmSurpriseSec, 20); t.eq(k.realmRegrowMin, 120);
  var k2 = R(c, 'PE_REALM.tune({ realmMinKm: 90, realmCaptureSec: "x", realmLeash: NaN, realmEnabled: false })');
  t.eq(k2.realmMinKm, 90); t.eq(k2.realmCaptureSec, 20); t.eq(k2.realmLeash, 9); t.eq(k2.realmEnabled, false);
});

test('rank: hamlet / village by population, town, city, capital', function (t) {
  var c = setup(), r = function (a, b, d) { return R(c, 'PE_REALM.rankOf(' + a + ',' + b + ',' + d + ')'); };
  t.eq(r(4, 3000, false), 'hamlet'); t.eq(r(4, 30000, false), 'village'); t.eq(r(3, 90000, false), 'town'); t.eq(r(2, 300000, false), 'city'); t.eq(r(1, 2000000, false), 'city'); t.eq(r(1, 2000000, true), 'capital');
});

test('tier by distance from home: none under 60 km, 1 up to 210 km, +1 every 150 km, capped at 4; a capital is at least tier 2', function (t) {
  var c = setup(), f = function (km, rank) { return R(c, 'PE_REALM.tierFor(' + km + ',"' + rank + '")'); };
  t.eq(f(59.9, 'town'), 0); t.eq(f(60, 'town'), 1); t.eq(f(209, 'town'), 1); t.eq(f(210, 'town'), 2); t.eq(f(360, 'town'), 3); t.eq(f(510, 'town'), 4); t.eq(f(5000, 'town'), 4);
  t.eq(f(100, 'capital'), 2); t.eq(f(400, 'capital'), 3);
  var last = 0; for (var km = 60; km < 900; km += 7) { var v = f(km, 'hamlet'); t.ge(v, last, 'monotone'); last = v; }
});

test('garrison size by rank and tier: tier 1 never above 6 (first towns 4 to 6 weak men), never above 40, grows with tier and rank', function (t) {
  var c = setup(), n = function (rank, tier) { return R(c, 'PE_REALM.garrisonSize("' + rank + '",' + tier + ')'); };
  t.eq(n('hamlet', 1), 4); t.eq(n('village', 1), 5); t.eq(n('town', 1), 6); t.eq(n('city', 1), 6); t.eq(n('capital', 1), 6);
  t.eq(n('hamlet', 2), 8); t.eq(n('town', 3), 21); t.eq(n('capital', 2), 30); t.eq(n('capital', 4), 40); t.eq(n('city', 4), 40);
  ['hamlet', 'village', 'town', 'city', 'capital'].forEach(function (rk) { var last = 0; [1, 2, 3, 4].forEach(function (ti) { var v = n(rk, ti); t.ge(v, last); t.le(v, 40); last = v; }); });
});

test('roster: the civ\'s own unit mix, exactly the garrison size, deterministic, only known unit ids', function (t) {
  var c = setup(), ids = R(c, 'PE_ENC.UNIT_IDS');
  ['sco', 'eng', 'fra', 'spa'].forEach(function (civ) {
    ['hamlet', 'town', 'city', 'capital'].forEach(function (rk) {
      [1, 2, 3, 4].forEach(function (ti) {
        var a = R(c, 'PE_REALM.garrisonRoster("' + rk + '",' + ti + ',"' + civ + '")'), b = R(c, 'PE_REALM.garrisonRoster("' + rk + '",' + ti + ',"' + civ + '")'), n = 0;
        t.deep(a, b); Object.keys(a).forEach(function (u) { n += a[u]; t.ok(ids.indexOf(u) >= 0, u); t.gt(a[u], 0); });
        t.eq(n, R(c, 'PE_REALM.garrisonSize("' + rk + '",' + ti + ')'));
      });
    });
  });
  t.ok(R(c, 'PE_REALM.garrisonRoster("town",3,"eng")').mlong > 0 || R(c, 'PE_REALM.garrisonRoster("capital",3,"eng")').mlong > 0, 'English realms field longbowmen');
  t.eq(R(c, 'PE_REALM.garrisonRoster("hamlet",1,"fra")').knight, undefined, 'a tier 1 garrison has no knights');
});

test('tribute: by rank, +15% per tier, conscripts by rank; the purse is capped', function (t) {
  var c = setup(), tr = function (rk, ti) { return R(c, 'PE_REALM.tributeOf("' + rk + '",' + ti + ')'); };
  t.deep(tr('hamlet', 1), { gold: 30, men: 1 }); t.deep(tr('capital', 1), { gold: 360, men: 3 }); t.eq(tr('town', 3).gold, Math.round(70 * 1.3)); t.eq(tr('city', 1).men, 2);
  t.eq(R(c, 'PE_REALM.purseOf("capital",4)'), 900); t.eq(R(c, 'PE_REALM.purseOf("hamlet",1)'), 60); t.ge(R(c, 'PE_REALM.purseOf("town",2)'), R(c, 'PE_REALM.purseOf("town",1)'));
});

test('tributeAdvance: whole payments every interval, remainder kept, never negative', function (t) {
  var c = setup(), a = function (acc, dt) { return R(c, 'PE_REALM.tributeAdvance(' + acc + ',' + dt + ',300)'); };
  t.deep(a(0, 299), { acc: 299, n: 0 }); t.deep(a(299, 1), { acc: 0, n: 1 }); t.deep(a(10, 610), { acc: 20, n: 2 }); t.deep(a(0, -50), { acc: 0, n: 0 }); t.deep(a(-5, 0), { acc: 0, n: 0 });
});

test('awayTribute: scaled by realmAwayScale, capped at realmAwayCapPeriods per town, conscripts capped, no negative, order independent', function (t) {
  var c = setup(), towns = [{ id: 'b', rank: 'town', tier: 1, acc: 100, pend: 7 }, { id: 'a', rank: 'hamlet', tier: 1, acc: 0, pend: 0 }];
  c.__t = towns; c.__t2 = towns.slice().reverse();
  var o = R(c, 'PE_REALM.awayTribute(__t, 3 * 3600)'), o2 = R(c, 'PE_REALM.awayTribute(__t2, 3 * 3600)');
  t.deep(o, o2, 'order independent');
  // 3 h x 0.2 = 36 game min = 7 payments (+ the 100 s already on the clock = 7)
  t.eq(o.per[0].id, 'a'); t.eq(o.per[0].n, 7); t.eq(o.per[1].n, 7); t.eq(o.gold, 7 * 30 + 7 * 70);
  t.eq(o.per[1].pend, 8, 'conscripts waiting are capped at 8'); t.eq(o.per[0].pend, 7);
  var big = R(c, 'PE_REALM.awayTribute(__t, 1000 * 3600)'); t.eq(big.per[0].n, 12, 'cap of 12 payments'); t.eq(big.gold, 12 * 30 + 12 * 70);
  var z = R(c, 'PE_REALM.awayTribute(__t, -100)'); t.eq(z.gold, 0); t.ge(z.men, 0); t.eq(R(c, 'PE_REALM.awayTribute([], 99999)').gold, 0);
  t.eq(R(c, 'PE_REALM.awayTribute(__t, 60).gold'), 0, 'a minute closed pays nothing');
});

test('captureStep: holds fill the timer, leaving drains it, a hostile garrison man resets it, done at realmCaptureSec', function (t) {
  var c = setup(), s = function (a, dt, h, hos) { return R(c, 'PE_REALM.captureStep(' + a + ',' + dt + ',' + h + ',' + hos + ')'); };
  t.deep(s(0, 5, true, false), { t: 5, done: false }); t.deep(s(15, 5, true, false), { t: 20, done: true }); t.deep(s(12, 5, false, false), { t: 7, done: false });
  t.deep(s(3, 5, false, false), { t: 0, done: false }); t.deep(s(19, 5, true, true), { t: 0, done: false }); t.eq(s(0, -4, true, false).t, 0);
  var tt = 0, n = 0; for (; n < 100; n++) { var r = s(tt, 1, true, false); tt = r.t; if (r.done) break; } t.eq(n + 1, 20);
});

test('regrowDue: only after realmRegrowMin of wall clock since the garrison fell', function (t) {
  var c = setup(); t.eq(R(c, 'PE_REALM.regrowDue(0, 1e12)'), false); t.eq(R(c, 'PE_REALM.regrowDue(1000, 1000 + 119 * 60000)'), false); t.eq(R(c, 'PE_REALM.regrowDue(1000, 1000 + 120 * 60000)'), true);
});

test('plan over the baked world: deterministic, no town in the home region, none under 60 km, nearest first, first town tier 1 with 4 to 6 men for every civ', async function (t) {
  var c = setup(), w = await H.bakedWorld();
  c.__w = w; var out = {};
  Object.keys(HOMES).forEach(function (civ) {
    var home = w.nodes.filter(function (n) { return n.id === HOMES[civ]; })[0]; c.__h = { x: home.x, y: home.y };
    var p = R(c, 'PE_REALM.plan(__w.nodes, __h, ' + home.k + ')'), p2 = R(c, 'PE_REALM.plan(__w.nodes, __h, ' + home.k + ')');
    t.deep(p, p2); t.gt(p.length, 500); t.eq(p.filter(function (x) { return x.k === home.k; }).length, 0, 'no town of the home region');
    t.eq(p.filter(function (x) { return x.km < 60; }).length, 0);
    for (var i = 1; i < p.length; i++) t.ge(p[i].km, p[i - 1].km);
    t.eq(p.filter(function (x) { return x.k === 13; }).length, 0, 'Aragon is folded into Spain (12)');
    if (civ === 'spa') t.eq(p.filter(function (x) { return x.k === 12; }).length, 0, 'a Spanish player has no enemy towns in Castile or Aragon'); else t.gt(p.filter(function (x) { return x.k === 12; }).length, 50, 'Castile + Aragon are one realm of enemy towns for the others');
    var f = p[0]; t.eq(f.tier, 1, civ); t.ge(f.men, 4); t.le(f.men, 6); t.ge(f.km, 60);
    out[civ] = { name: f.name, km: Math.round(f.km), rank: f.rank, men: f.men };
    p.slice(0, 12).forEach(function (x) { if (x.rank === 'capital' || x.km >= 210) return; t.eq(x.tier, 1, 'early towns are tier 1'); t.le(x.men, 6); });
    t.eq(p.filter(function (x) { return x.rank === 'capital' && x.t <= 2; }).every(function (x) { return x.tier >= 2; }), true);
  });
  console.log('first enemy towns ' + JSON.stringify(out));
});
H.run();
