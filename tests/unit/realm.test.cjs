/* enemy realms (docs/ENEMY_REALMS.md): the PURE rules of realm.js: rank, tier, garrison roster by rank/tier/distance/civ (deterministic, first towns weak), tribute, away catch-up caps,
   the capture timer, regrow, and the plan over the baked world (nearest enemy town of each civ is 60+ km away, tier 1, 4 to 6 men). The engine glue is covered in tests/test_roam_realms.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function setup() { var c = H.makeContext({ map: 56 }); H.load(c, 'encounters.js'); H.load(c, 'realm.js'); return c; }
function R(c, code) { return H.ev(c, code); }
var HOMES = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos' };

test('defaults are the documented ones and wrong-typed overrides are ignored', function (t) {
  var c = setup(), k = R(c, 'PE_REALM.tune()');
  t.eq(k.realmMinKm, 18); t.eq(k.realmCaptureSec, 20); t.eq(k.realmTributeIntervalMin, 5); t.eq(k.realmSurpriseSec, 20); t.eq(k.realmRegrowMin, 120);
  var k2 = R(c, 'PE_REALM.tune({ realmMinKm: 90, realmCaptureSec: "x", realmLeash: NaN, realmEnabled: false })');
  t.eq(k2.realmMinKm, 90); t.eq(k2.realmCaptureSec, 20); t.eq(k2.realmLeash, 9); t.eq(k2.realmEnabled, false);
});

test('rank: hamlet / village by population, town, city, capital', function (t) {
  var c = setup(), r = function (a, b, d) { return R(c, 'PE_REALM.rankOf(' + a + ',' + b + ',' + d + ')'); };
  t.eq(r(4, 3000, false), 'hamlet'); t.eq(r(4, 30000, false), 'village'); t.eq(r(3, 90000, false), 'town'); t.eq(r(2, 300000, false), 'city'); t.eq(r(1, 2000000, false), 'city'); t.eq(r(1, 2000000, true), 'capital');
});

test('tier by distance from home: none under 18 km, 1 up to 168 km, +1 every 150 km, capped at 4; a capital is at least tier 2', function (t) {
  var c = setup(), f = function (km, rank) { return R(c, 'PE_REALM.tierFor(' + km + ',"' + rank + '")'); };
  t.eq(f(17.9, 'town'), 0); t.eq(f(18, 'town'), 1); t.eq(f(167, 'town'), 1); t.eq(f(168, 'town'), 2); t.eq(f(318, 'town'), 3); t.eq(f(468, 'town'), 4); t.eq(f(5000, 'town'), 4);
  t.eq(f(100, 'capital'), 2); t.eq(f(400, 'capital'), 3);
  var last = 0; for (var km = 18; km < 900; km += 7) { var v = f(km, 'hamlet'); t.ge(v, last, 'monotone'); last = v; }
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

test('tribute is a trickle: by rank (6 / 9 / 15 / 30 / 60), +15% per tier, one conscript per rank; the purse is capped', function (t) {
  var c = setup(), tr = function (rk, ti) { return R(c, 'PE_REALM.tributeOf("' + rk + '",' + ti + ')'); };
  t.deep(tr('hamlet', 1), { gold: 6, men: 1 }); t.deep(tr('village', 1), { gold: 9, men: 1 }); t.deep(tr('town', 1), { gold: 15, men: 1 }); t.deep(tr('city', 1), { gold: 30, men: 1 }); t.deep(tr('capital', 1), { gold: 60, men: 1 }); t.eq(tr('town', 3).gold, Math.round(15 * 1.3));
  t.eq(R(c, 'PE_REALM.purseOf("capital",4)'), 900); t.eq(R(c, 'PE_REALM.purseOf("hamlet",1)'), 60); t.ge(R(c, 'PE_REALM.purseOf("town",2)'), R(c, 'PE_REALM.purseOf("town",1)'));
});

test('snowball control: diminishing returns per tributary, hard cap per interval, a quarter of recent income, no tribute past half the revolt countdown, conscripts 1 per 3 payments', function (t) {
  var c = setup();
  t.eq(R(c, 'PE_REALM.tributeScale(0)'), 1); t.near(R(c, 'PE_REALM.tributeScale(1)'), 1 / 1.3, 1e-9); t.near(R(c, 'PE_REALM.tributeScale(4)'), 1 / 2.2, 1e-9);
  t.eq(R(c, 'PE_REALM.tributePay(60, 0, 0, 120)'), 60); t.eq(R(c, 'PE_REALM.tributePay(60, 1, 0, 120)'), 46); t.eq(R(c, 'PE_REALM.tributePay(60, 0, 100, 120)'), 20, 'capped by what the cap still has room for'); t.eq(R(c, 'PE_REALM.tributePay(60, 0, 130, 120)'), 0);
  // ten towns of 60 gold: the n-th pays 60/(1+0.3n): the total stays under the hard cap of 120 per interval
  var tot = 0, paid = 0; for (var i = 0; i < 10; i++) { var p = R(c, 'PE_REALM.tributePay(60,' + i + ',' + paid + ', 120)'); paid += p; tot += p; } t.le(tot, 120); t.ge(tot, 100);
  t.eq(R(c, 'PE_REALM.tributeCap(0)'), 15, 'no income known: the floor'); t.eq(R(c, 'PE_REALM.tributeCap(400)'), 50, '25% of 400 gold per 10 min = 50 per 5 min'); t.eq(R(c, 'PE_REALM.tributeCap(99999)'), 120, 'the flat cap');
  t.eq(R(c, 'PE_REALM.revoltHalf(9 * 60)'), false); t.eq(R(c, 'PE_REALM.revoltHalf(10 * 60)'), true);
  t.deep([1, 2, 3, 4, 5, 6].map(function (n) { return R(c, 'PE_REALM.conscriptDue(' + n + ')'); }), [false, false, true, false, false, true]);
});

test('tributeAdvance: whole payments every interval, remainder kept, never negative', function (t) {
  var c = setup(), a = function (acc, dt) { return R(c, 'PE_REALM.tributeAdvance(' + acc + ',' + dt + ',300)'); };
  t.deep(a(0, 299), { acc: 299, n: 0 }); t.deep(a(299, 1), { acc: 0, n: 1 }); t.deep(a(10, 610), { acc: 20, n: 2 }); t.deep(a(0, -50), { acc: 0, n: 0 }); t.deep(a(-5, 0), { acc: 0, n: 0 });
});

test('awayTribute: scaled by realmAwayScale, diminishing, capped, conscripts 1 per 3 payments, no negative, order independent', function (t) {
  var c = setup(), towns = [{ id: 'b', rank: 'town', tier: 1, acc: 100, pend: 7 }, { id: 'a', rank: 'hamlet', tier: 1, acc: 0, pend: 0 }];
  c.__t = towns; c.__t2 = towns.slice().reverse();
  var o = R(c, 'PE_REALM.awayTribute(__t, 3 * 3600)'), o2 = R(c, 'PE_REALM.awayTribute(__t2, 3 * 3600)');
  t.deep(o, o2, 'order independent');
  // 3 h x 0.2 = 36 game min = 7 payments each; the town (15) is the richest (x1), the hamlet (6) the 2nd (x1/1.3 = 4)
  t.eq(o.per[0].id, 'a'); t.eq(o.per[0].n, 7); t.eq(o.per[1].n, 7); t.eq(o.gold, 7 * 15 + 7 * 4);
  t.eq(o.per[1].pend, 8, 'conscripts waiting are capped at 8'); t.eq(o.per[0].pend, 2, '7 payments = 2 conscripts');
  var big = R(c, 'PE_REALM.awayTribute(__t, 1000 * 3600)'); t.eq(big.per[0].n, 12, 'cap of 12 payments'); t.eq(big.gold, 12 * 15 + 12 * 4);
  var many = []; for (var i = 0; i < 20; i++) many.push({ id: 'm' + i, rank: 'capital', tier: 1, acc: 0, pend: 0 }); c.__m = many;
  var cap = R(c, 'PE_REALM.awayTribute(__m, 1000 * 3600)'); t.le(cap.gold, 120 * 12, 'the hard cap holds for twenty tributaries');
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

test('plan over the baked world: deterministic, no town in the home region, none under 18 km, nearest first, first town tier 1 with 4 to 6 men for every civ', async function (t) {
  var c = setup(), w = await H.bakedWorld();
  c.__w = w; var out = {};
  Object.keys(HOMES).forEach(function (civ) {
    var home = w.nodes.filter(function (n) { return n.id === HOMES[civ]; })[0]; c.__h = { x: home.x, y: home.y };
    var p = R(c, 'PE_REALM.plan(__w.nodes, __h, ' + home.k + ')'), p2 = R(c, 'PE_REALM.plan(__w.nodes, __h, ' + home.k + ')');
    t.deep(p, p2); t.gt(p.length, 500); t.gt(p.filter(function (x) { return x.own; }).length, 5, 'own-country towns are neutral city-states'); t.eq(p.filter(function (x) { return x.own !== (x.k === (home.k === 13 ? 12 : home.k)); }).length, 0, 'own flag = the home realm'); t.eq(p.filter(function (x) { return x.id === home.id; }).length, 0, 'the home site itself is never a target');
    t.eq(p.filter(function (x) { return x.km < 18; }).length, 0);
    for (var i = 1; i < p.length; i++) t.ge(p[i].km, p[i - 1].km);
    t.eq(p.filter(function (x) { return x.k === 13; }).length, 0, 'Aragon is folded into Spain (12)');
    if (civ === 'spa') t.eq(p.filter(function (x) { return x.k === 12 && !x.own; }).length, 0, 'every Castile or Aragon town is own-country for a Spaniard'); else t.gt(p.filter(function (x) { return x.k === 12 && !x.own; }).length, 50, 'Castile + Aragon are one realm of enemy towns for the others');
    var f = p.filter(function (x) { return !x.ft; })[0]; t.eq(f.tier, 1, civ); t.ge(f.men, 4); t.le(f.men, 6); t.ge(f.km, 18); t.le(f.km, 70, 'the nearest AI town is close'); t.eq(p.filter(function (x) { return x.km < 130; }).length >= 5, true, 'a handful more within 130 km');
    out[civ] = { name: f.name, km: Math.round(f.km), rank: f.rank, men: f.men, own: f.own, next: p.slice(1, 4).map(function (x) { return x.name + ' ' + Math.round(x.km); }) };
    p.slice(0, 12).forEach(function (x) { if (x.rank === 'capital' || x.km >= 168) return; t.eq(x.tier, 1, 'early towns are tier 1 (by distance)'); if (!x.ft) t.le(x.men, 6); else { t.ge(x.gt, 2, 'a fortified town has at least the garrison tier of its fort level'); t.ge(x.men, 13); } });
    var pOff = R(c, 'PE_REALM.plan(__w.nodes, __h, ' + home.k + ', PE_REALM.tune({ fortEnabled: false }))'); t.eq(pOff.filter(function (x) { return x.ft; }).length, 0, 'fortEnabled false = no fortified town'); pOff.slice(0, 12).forEach(function (x) { if (x.rank !== 'capital' && x.km < 168) t.le(x.men, 6, 'the old plan'); });
    t.eq(p.filter(function (x) { return x.rank === 'capital' && x.t <= 2; }).every(function (x) { return x.tier >= 2; }), true);
  });
  console.log('first enemy towns ' + JSON.stringify(out));
});

test('fort level: town 2, city 3, capital 4, +1 from distance tier 3, capped by the distance (no fortress under 120 km, no citadel under 250 km), none for hamlets or under fortMinKm', function (t) {
  var c = setup(), f = function (rank, tier, km) { return R(c, 'PE_REALM.fortLevel("' + rank + '",' + tier + ',' + km + ')'); };
  t.eq(f('hamlet', 1, 100), 0); t.eq(f('village', 1, 100), 0); t.eq(f('town', 1, 100), 2); t.eq(f('town', 1, 29), 0, 'under fortMinKm'); t.eq(f('city', 1, 119), 2, 'a city under 120 km is only fort 2'); t.eq(f('city', 1, 120), 3); t.eq(f('capital', 2, 200), 3); t.eq(f('capital', 2, 250), 4);
  t.eq(f('town', 3, 400), 3, 'distance tier 3: +1'); t.eq(f('city', 3, 400), 4); t.eq(f('town', 1, 100) , R(c, 'PE_REALM.fortLevel("town",1,100,PE_REALM.tune({fortEnabled:true}))')); t.eq(R(c, 'PE_REALM.fortLevel("town",1,100,PE_REALM.tune({fortEnabled:false}))'), 0);
});

test('fortify: gt = max(tier, ft), men from gt; GUARANTEE: with no fortified town in 150 km the nearest village / hamlet is promoted to fort 2; deterministic', function (t) {
  var c = setup(); c.__t = [{ id: 'a', rank: 'hamlet', tier: 1, km: 40 }, { id: 'b', rank: 'village', tier: 1, km: 90 }, { id: 'c', rank: 'town', tier: 1, km: 200 }, { id: 'd', rank: 'hamlet', tier: 1, km: 10 }];
  var o = R(c, 'PE_REALM.fortify(__t.map(function (x) { return Object.assign({}, x); }))');
  t.eq(o[0].ft, 2, 'the nearest hamlet in range is promoted'); t.eq(o[0].promoted, 1); t.eq(o[1].ft, 0); t.eq(o[2].ft, 2); t.eq(o[3].ft, 0, 'under fortMinKm: never');
  t.eq(o[0].gt, 2); t.ge(o[0].men, 8, 'a fort 2 hamlet has the tier-2 garrison'); t.eq(o[1].gt, 1); t.le(o[1].men, 6);
  c.__t = [{ id: 'a', rank: 'town', tier: 1, km: 60 }, { id: 'b', rank: 'hamlet', tier: 1, km: 40 }]; var o2 = R(c, 'PE_REALM.fortify(__t.map(function (x) { return Object.assign({}, x); }))'); t.eq(o2[1].ft, 0, 'a town already within the guarantee: no promotion'); t.eq(o2[0].ft, 2);
  t.deep(R(c, 'PE_REALM.fortify(__t.map(function (x) { return Object.assign({}, x); }))'), o2);
});

test('stockpile by rank (about 30% lower), a repeat plunder within realmRegrowMin yields 25%, then it recovers; the subjugation purse is small', function (t) {
  var c = setup(), sp = function (rk, ti) { return R(c, 'PE_REALM.stockpileOf("' + rk + '",' + ti + ')'); };
  t.deep(sp('hamlet', 1), { g: 100, f: 100, w: 0, s: 0 }); t.deep(sp('village', 1), { g: 200, f: 170, w: 0, s: 0 }); t.deep(sp('town', 1), { g: 420, f: 350, w: 140, s: 70 }); t.deep(sp('city', 1), { g: 1000, f: 700, w: 350, s: 200 });
  t.eq(sp('town', 3).g, Math.round(420 * 1.4));
  t.eq(R(c, 'PE_REALM.stockFraction(0, 1e12)'), 1, 'never plundered: all of it');
  t.eq(R(c, 'PE_REALM.stockFraction(1000, 1000)'), 0.25); t.eq(R(c, 'PE_REALM.stockFraction(1000, 1000 + 119 * 60000)'), 0.25, 'within realmRegrowMin: a quarter');
  t.near(R(c, 'PE_REALM.stockFraction(1000, 1000 + (120 + 90) * 60000)'), 0.625, 1e-9); t.eq(R(c, 'PE_REALM.stockFraction(1000, 1000 + 999 * 60000)'), 1);
  t.deep(R(c, 'PE_REALM.stockAvail("town", 1, 1000, 1000)'), { g: 105, f: 87, w: 35, s: 17 });
  t.eq(R(c, 'PE_REALM.subjugatePurse("town", 1)'), Math.floor(R(c, 'PE_REALM.purseOf("town", 1)') * 0.25)); t.lt(R(c, 'PE_REALM.subjugatePurse("city", 2)'), R(c, 'PE_REALM.purseOf("city", 2)'));
});

test('raze: the timer needs realmRazeMen soldiers, siege halves it, too few men let it fall away; the raze gold is small and capped; rebuild after the delay', function (t) {
  var c = setup(), st = function (a, dt, men, siege) { return R(c, 'PE_REALM.razeStep(' + a + ',' + dt + ',' + men + ',' + siege + ')'); };
  t.deep(st(0, 5, 8, false), { t: 5, done: false, rate: 1 }); t.deep(st(40, 5, 8, false), { t: 45, done: true, rate: 1 }); t.deep(st(0, 5, 20, true), { t: 10, done: false, rate: 2 }); t.eq(st(22.5, 22.5, 8, true).done, true, 'siege: 22.5 s');
  t.deep(st(10, 4, 7, false), { t: 8, done: false, rate: 0 }); t.eq(st(1, 4, 0, false).t, 0, 'never negative');
  var n = 0, tt = 0; for (; n < 100; n++) { var r = st(tt, 1, 8, false); tt = r.t; if (r.done) break; } t.eq(n + 1, 45);
  c.__ty = []; for (var i = 0; i < 20; i++) c.__ty.push('house'); c.__ty.push('castle');
  var g = R(c, 'PE_REALM.razeGold(__ty, function (ty) { return ty === "castle" ? { w: 300, s: 300 } : { w: 25 }; })'); t.eq(g, Math.round(20 * 3 + Math.max(3, 600 * 0.04)), 'flat 3 per scenery part, 4% of a real cost'); t.eq(g, 84);
  c.__big = []; for (var j = 0; j < 400; j++) c.__big.push('house'); t.eq(R(c, 'PE_REALM.razeGold(__big, function () { return { w: 25 }; })'), 120, 'capped at 120 per town');
  t.eq(R(c, 'PE_REALM.rebuildDue(100, 100 + 89 * 60)'), false); t.eq(R(c, 'PE_REALM.rebuildDue(100, 100 + 90 * 60)'), true); t.eq(R(c, 'PE_REALM.rebuildDue(0, 1e9)'), false);
});

test('revolt: only after realmRevoltAfterMin without a guard, by a seeded roll (deterministic, about realmRevoltChance of the rolls)', function (t) {
  var c = setup(); t.eq(R(c, 'PE_REALM.revoltDue(19 * 60)'), false); t.eq(R(c, 'PE_REALM.revoltDue(20 * 60)'), true);
  var n = 0; for (var i = 1; i <= 400; i++) { var a = R(c, 'PE_REALM.revoltRoll("en-berwick",' + i + ')'); t.eq(a, R(c, 'PE_REALM.revoltRoll("en-berwick",' + i + ')')); if (a) n++; }
  t.ge(n, 60); t.le(n, 140, 'about 25% of 400'); t.eq(R(c, 'PE_REALM.revoltRoll("x", 1, PE_REALM.tune({ realmRevoltChance: 0 }))'), false); t.eq(R(c, 'PE_REALM.revoltRoll("x", 1, PE_REALM.tune({ realmRevoltChance: 1.01 }))'), true);
});
H.run();
