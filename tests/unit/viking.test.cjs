/* Vikings (slice D3, ios/WebGame/viking.js, docs/VIKINGS.md): the pure parts. The threat amount formula (clamps, growth, determinism), the longboat roster, the seeded clock draws,
   the truce / mercenary rule, the save round trip (and an old save without `vk`), and which civ homes can be reached by longboat from the REAL baked world (sea cells connected to the
   Scandinavian coast, rivers that run out of that sea). The clock, the card, the boat and the raid itself run in the browser (tests/test_roam_vikings.py). */
'use strict';
var H = require('./harness.cjs'), test = H.test;
var HOMES = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos' };

async function setup() {
  var c = H.makeContext({ map: 56 }), w = await H.bakedWorld();
  H.load(c, 'cities.js'); H.load(c, 'window.js'); H.load(c, 'home.js'); H.load(c, 'viking.js'); c.__w = w;
  H.ev(c, 'window.PE_OW = { econ: { tune: { seed: 20261120 }, squadOf: function (t) { return { type: t, n: 4, price: 400 }; } } }; window.PE_DIPLO = { _s: "neutral", stance: function () { return this._s; } };');
  return c;
}
function dm(c, inp, over) { c.__i = inp; c.__o = over || null; return H.ev(c, 'PE_VIKING.demand(__i, PE_VIKING.tune(__o))'); }

test('defaults are the documented ones; tune merges PE_OW.econ.tune.viking* overrides and ignores wrong types', async function (t) {
  var c = await setup(), K = H.ev(c, 'PE_VIKING.tune()');
  t.eq(K.enabled, true); t.eq(K.lateFeudalMin, 12); t.eq(K.threatMin, 5); t.eq(K.warnSec, 90); t.eq(K.truceMin, 30); t.eq(K.baseGold, 60); t.eq(K.maxGold, 400); t.eq(K.minGold, 50); t.eq(K.stockPct, 0.75); t.eq(K.reach, 14);
  H.ev(c, 'PE_OW.econ.tune.vikingThreatMin = 4; PE_OW.econ.tune.vikingMaxGold = "x"; PE_OW.econ.tune.vikingEnabled = false');
  var k2 = H.ev(c, 'PE_VIKING.tune()'); t.eq(k2.threatMin, 4); t.eq(k2.maxGold, 400, 'a wrong type is ignored'); t.eq(k2.enabled, false);
});

test('the demand: base + per pop + per town, x age, x what you paid before; rounded to 5, clamped by min, max and a share of the stock', async function (t) {
  var c = await setup();
  t.eq(dm(c, { pop: 35, towns: 1, age: 2, stock: 500, paid: 0 }), 190, 'late Feudal village: 60 + 3x35 + 25');
  t.eq(dm(c, { pop: 35, towns: 1, age: 3, stock: 2000, paid: 0 }), 255, 'the same village in the Castle Age: x1.35');
  t.eq(dm(c, { pop: 70, towns: 2, age: 3, stock: 5000, paid: 0 }), 400, 'a big Castle Age town hits the cap (vikingMaxGold)');
  t.eq(dm(c, { pop: 35, towns: 1, age: 2, stock: 500, paid: 1 }), 240, 'they come back with a bigger demand after you paid (x1.25)');
  t.eq(dm(c, { pop: 35, towns: 1, age: 2, stock: 100, paid: 0 }), 75, 'never more than 75% of the stock (100 gold: 75)');
  t.eq(dm(c, { pop: 35, towns: 1, age: 2, stock: 0, paid: 0 }), 50, 'but never under vikingMinGold: a poor village still has a price (the Pay button then says Need 50 gold)');
  t.eq(dm(c, { pop: 35, towns: 1, age: 2, stock: 500, paid: 0 }, { vikingBaseGold: 100 }), 230, 'a tuning key moves it');
  var last = 0; for (var pop = 0; pop <= 120; pop += 5) { var d = dm(c, { pop: pop, towns: 1, age: 2, stock: 1e6, paid: 0 }); t.ge(d, last, 'monotone in pop'); t.eq(d % 5, 0); last = d; }
  for (var age = 2; age <= 4; age++) { var a1 = dm(c, { pop: 40, towns: 1, age: age, stock: 1e6, paid: 0 }), a2 = dm(c, { pop: 40, towns: 1, age: age + 1, stock: 1e6, paid: 0 }); t.ge(a2, a1, 'monotone in age'); }
  for (var s = 0; s < 3000; s += 50) { var v = dm(c, { pop: 200, towns: 5, age: 4, stock: s, paid: 3 }); t.le(v, 400, 'capped like the other raid losses'); t.ge(v, 50); }
  t.eq(dm(c, { pop: 35, towns: 1, age: 2, stock: 500, paid: 0 }), dm(await setup(), { pop: 35, towns: 1, age: 2, stock: 500, paid: 0 }), 'deterministic (a fresh engine gives the same number)');
});

test('the amounts at several stages (documented in docs/VIKINGS.md)', async function (t) {
  var c = await setup(), rows = [
    ['late Feudal, pop 30, 1 town, 300 gold', { pop: 30, towns: 1, age: 2, stock: 300, paid: 0 }, 175],
    ['late Feudal, pop 45, 1 town, 600 gold', { pop: 45, towns: 1, age: 2, stock: 600, paid: 0 }, 220],
    ['Castle, pop 60, 1 town, 800 gold', { pop: 60, towns: 1, age: 3, stock: 800, paid: 0 }, 360],
    ['Castle, pop 90, 2 towns, 2000 gold', { pop: 90, towns: 2, age: 3, stock: 2000, paid: 1 }, 400],
    ['Imperial, pop 150, 3 towns, 5000 gold', { pop: 150, towns: 3, age: 4, stock: 5000, paid: 2 }, 400]];
  rows.forEach(function (r) { t.eq(dm(c, r[1]), r[2], r[0]); });
});

test('the longboat roster: BERSERKERS ONLY at every raid (owner 2026-11-23), growing and capped; the archer minority is off unless vikingArcherFrac asks', async function (t) {
  var c = await setup(); function f(r, af) { c.__r = r; c.__af = af === undefined ? null : af; return H.ev(c, 'PE_VIKING.force(__r, __af)'); }
  t.eq(H.ev(c, 'PE_VIKING.K_DEF.archerFrac'), 0, 'the default theme has no archers');
  t.deep(f(1), { berserker: 5 }, 'the first raid is 5 berserkers'); t.deep(f(2), { berserker: 8 });
  t.deep(f(10), { berserker: 24 }, 'capped at 24'); t.deep(f(40), f(10));
  for (var r = 1; r < 30; r++) { var o = f(r); t.deep(Object.keys(o), ['berserker'], 'no axemen and no archers at raid ' + r); if (r > 1) t.ge(o.berserker, f(r - 1).berserker, 'grows'); t.le(o.berserker, 24); }
  var m = f(10, 0.25); t.eq(m.archer, 6); t.eq(m.berserker, 18); t.eq(m.berserker + m.archer, 24, 'the optional correction keeps a 25% archer minority');
  t.eq(f(10, 0.5).archer, 12, 'the share is clamped at half');
});

test('seeded draws: a pure function of (world seed, what, index), never Math.random', async function (t) {
  var c = await setup(), r1 = H.ev(c, '[PE_VIKING.rnd(11, 0, 0), PE_VIKING.rnd(12, 1, 0), PE_VIKING.rnd(13, 2, 3)]');
  t.deep(H.ev(c, '[PE_VIKING.rnd(11, 0, 0), PE_VIKING.rnd(12, 1, 0), PE_VIKING.rnd(13, 2, 3)]'), r1); t.deep(H.ev(await setup(), '[PE_VIKING.rnd(11, 0, 0), PE_VIKING.rnd(12, 1, 0), PE_VIKING.rnd(13, 2, 3)]'), r1);
  r1.forEach(function (v) { t.ok(v >= 0 && v < 1); });
  var a = H.ev(c, 'PE_VIKING.rnd(11, 0, 0)'); H.ev(c, 'PE_OW.econ.tune.seed = 5'); t.ne(H.ev(c, 'PE_VIKING.rnd(11, 0, 0)'), a, 'another world seed gives other draws');
  t.ok(!/Math\.random/.test(H.gameSrc('viking.js').replace(/\/\*[\s\S]*?\*\//g, '')), 'no Math.random in viking.js');
});

test('truce logic: mercenaries need contact, a stance that is not Enemy, and a truce (a paid threat); a refusal or a timeout breaks it', async function (t) {
  var c = await setup(); function m() { return H.ev(c, 'PE_VIKING.mercOn()'); }
  t.eq(m(), false, 'unknown Vikings sell nothing');
  H.ev(c, 'PE_VIKING._set({ disc: true })'); t.eq(m(), false, 'contact alone is not a truce (a threat is pending or they have raided)');
  H.ev(c, 'PE_VIKING._set({ truce: true })'); t.eq(m(), true, 'a paid threat opens the camps');
  H.ev(c, 'PE_DIPLO._s = "enemy"'); t.eq(m(), false, 'set to Enemy by hand: no hiring');
  H.ev(c, 'PE_DIPLO._s = "ally"'); t.eq(m(), true, 'Ally (the realm refuses, still not Enemy): hiring stays open');
  H.ev(c, 'PE_DIPLO._s = "neutral"; PE_VIKING._set({ truce: false })'); t.eq(m(), false, 'a refusal broke the truce');
  H.ev(c, 'PE_OW.econ.tune.vikingMercNeedsTruce = false'); t.eq(m(), true, 'rule 2 (tunable): never raided and no threat pending is peace too');
  H.ev(c, 'PE_VIKING._set({ raids: 1 })'); t.eq(m(), false, '... until they have raided you');
  H.ev(c, 'PE_OW.econ.tune.vikingEnabled = false; PE_VIKING._set({ truce: true })'); t.eq(m(), false, 'switched off');
});

test('mercenary offers: axemen and berserkers at the economy squad price x vikingMercMul, only while the truce holds', async function (t) {
  var c = await setup(); H.ev(c, 'window.DEFS = window.DEFS || {}; PE_VIKING._set({ disc: true })');
  t.deep(H.ev(c, 'PE_VIKING.mercOffers({})'), [], 'no truce, no offers');
  H.ev(c, 'PE_VIKING._set({ truce: true })'); var o = H.ev(c, 'PE_VIKING.mercOffers({})');
  t.eq(o.length, 2); t.eq(o[0].type, 'vaxe'); t.eq(o[1].type, 'berserker'); t.eq(o[0].n, 4); t.eq(o[1].n, 2);
  t.eq(H.ev(c, 'window.AGE = [3, 2]; PE_VIKING.mercOffers({}).map(function (x) { return x.type; }).join()'), 'vaxe,berserker,varangian,normanknight', 'from the Castle Age the Varangian Guard and the Norman Knights join');
  H.ev(c, 'window.AGE = [2, 2]'); t.eq(H.ev(c, 'PE_VIKING.mercOffers({}).length'), 2, 'Feudal: raider mercenaries only');
  t.eq(o[0].price, Math.round(400 / 4 * 4 * 1.35 / 5) * 5, 'squad price x 1.35'); t.eq(o[1].price, Math.round(400 / 4 * 2 * 1.35 / 5) * 5);
});

test('save round trip: the clock, the truce, the paid count and a threat on the table (times relative to the clock); an old save without vk is a clean state', async function (t) {
  var c = await setup();
  H.ev(c, 'window.time = 1000; PE_VIKING.restore({ v: 1, n: 2, paid: 1, ref: 1, raids: 1, truce: 1, disc: 1, hist: [{ t: 5, n: 1 }], next: 120, truceIn: 600, enemyIn: null, th: { n: 2, amt: 190, stage: "refused", dueIn: 200, total: 300, sailIn: 110 } })');
  var s = H.ev(c, 'PE_VIKING.state()'); t.eq(s.n, 2); t.eq(s.paid, 1); t.eq(s.raids, 1); t.eq(s.truce, true); t.eq(s.disc, true); t.eq(s.next, 1120); t.eq(s.truceUntil, 1600); t.eq(s.th.amt, 190); t.eq(s.th.stage, 'refused'); t.eq(s.th.due, 1200); t.eq(s.th.sailAt, 1110);
  H.ev(c, 'window.time = 1050'); var e = H.ev(c, 'PE_VIKING.exportState()');
  t.eq(e.n, 2); t.eq(e.next, 70); t.eq(e.truceIn, 550); t.eq(e.th.dueIn, 150); t.eq(e.th.sailIn, 60); t.eq(e.th.amt, 190);
  H.ev(c, 'PE_VIKING.restore(undefined)'); var z = H.ev(c, 'PE_VIKING.state()'); t.eq(z.n, 0); t.eq(z.th, null); t.eq(z.truce, false); t.eq(z.next, null);
  H.ev(c, 'PE_VIKING.restore({ v: 9 })'); t.eq(H.ev(c, 'PE_VIKING.state().n'), 0, 'an unknown version is ignored');
});

test('the Viking realm shows in the diplomacy list only after a threat or a longboat revealed it', async function (t) {
  var c = await setup(); H.ev(c, 'window.PE_WINDOW.state = function () { return { world: { manifest: { regions: [{ id: 26, name: "Scandinavia", color: "#7a8fa6" }] } } }; };');
  function rows() { return H.ev(c, '(function () { var o = [{ id: 3, name: "Scotland" }]; PE_VIKING.realmRow(o); return o; })()'); }
  t.eq(rows().length, 1); H.ev(c, 'PE_VIKING._set({ disc: true })'); var r = rows(); t.eq(r.length, 2); t.eq(r[1].id, 26); t.eq(r[1].name, 'Vikings'); t.eq(r[1].viking, true);
});

/* ---- which homes can a longboat reach: computed from the REAL baked world ---- */
test('reach from the baked world: every civ home is threatened; Scotland and England by longboat (coast), France and Spain ON FOOT (mode foot)', async function (t) {
  var c = await setup(), w = await H.bakedWorld(), res = {};
  Object.keys(HOMES).forEach(function (k) { c.__n = w.nodes.filter(function (n) { return n.id === HOMES[k]; })[0]; res[k] = H.ev(c, 'PE_VIKING.geo.eligibility(__w, __n.x, __n.y, PE_VIKING.tune())'); });
  t.eq(res.sco.mode, 'boat', 'Stirling: ' + JSON.stringify(res.sco)); t.eq(res.sco.via, 'coast'); t.eq(res.eng.mode, 'boat', 'Winchester: ' + JSON.stringify(res.eng)); t.eq(res.eng.via, 'coast');
  t.eq(res.fra.mode, 'foot', 'Tours: ' + JSON.stringify(res.fra)); t.eq(res.spa.mode, 'foot', 'Burgos: ' + JSON.stringify(res.spa));
  t.lt(res.eng.dSea, res.sco.dSea, 'Winchester is the closer to the sea'); t.gt(res.fra.dSea, 14); t.gt(res.spa.dSea, 14);
  console.log('  reach (cells of 4 km to the nearest Nordic-connected sea): ' + Object.keys(res).map(function (k) { return k + ' ' + res[k].dSea + ' ' + res[k].mode; }).join(', '));
});

test('on foot: the Nordic centroid lies north of every home (the warband comes from the north), and an inland home has no landing cell', async function (t) {
  var c = await setup(), w = await H.bakedWorld(), g = H.ev(c, 'PE_VIKING.geo.build(__w).cent');
  Object.keys(HOMES).forEach(function (k) { var n = w.nodes.filter(function (x) { return x.id === HOMES[k]; })[0]; t.lt(g[1], n.y, k + ': the Nordic centroid is north of the home (y ' + g[1].toFixed(0) + ' < ' + n.y + ')'); });
  c.__n = w.nodes.filter(function (x) { return x.id === 'fr-tours'; })[0]; t.eq(H.ev(c, 'PE_VIKING.geo.landing(__w, __n.x, __n.y, PE_VIKING.tune())'), null);
  t.eq(H.ev(c, 'PE_VIKING.tune().footMarchSec'), 150);
});

test('the sea network: seeds on the Scandinavian coast, the Nordic-connected sea reaches the Channel and the Irish Sea; inland cells are not sea; the route walks back to the Scandinavian coast', async function (t) {
  var c = await setup(), w = await H.bakedWorld(); c.__nd = w.nodes.filter(function (n) { return n.id === 'en-portsmouth'; })[0];
  var g = H.ev(c, '(function () { var g = PE_VIKING.geo.build(__w); return { seeds: g.seeds, sea: g.seaN }; })()'); t.gt(g.seeds, 500); t.gt(g.sea, 100000);
  var l = H.ev(c, 'PE_VIKING.geo.landing(__w, __nd.x, __nd.y, PE_VIKING.tune())'); t.ok(l, 'Portsmouth has a landing cell');
  c.__l = l; var rt = H.ev(c, 'PE_VIKING.geo.route(__w, __l)'); t.gt(rt.length, 20, 'a long sea route'); t.deep(rt[rt.length - 1], l, 'the route ends at the landing cell');
  var st = rt[0], reg = w.region, ok = false; for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) if (reg[(st[1] + dy) * w.W + st[0] + dx] === 26) ok = true; t.ok(ok, 'the route starts beside Scandinavian land');
  t.eq(H.ev(c, 'PE_VIKING.geo.landing(__w, 275, 368, PE_VIKING.tune())'), null, 'no landing for an inland home');
  c.__n2 = w.nodes.filter(function (n) { return n.id === 'en-plymouth'; })[0]; t.eq(H.ev(c, 'PE_VIKING.geo.eligibility(__w, __n2.x, __n2.y, PE_VIKING.tune()).ok'), true, 'Plymouth (a port) is reachable');
});

test('rivers: a home near a river that runs out of the Nordic sea is reachable (vikingRiverReach); the tunable reach moves the border', async function (t) {
  var c = await setup(), w = await H.bakedWorld(); c.__n = w.nodes.filter(function (n) { return n.id === 'fr-tours'; })[0];
  t.eq(H.ev(c, 'PE_VIKING.geo.eligibility(__w, __n.x, __n.y, PE_VIKING.tune()).mode'), 'foot');
  t.eq(H.ev(c, 'PE_VIKING.geo.eligibility(__w, __n.x, __n.y, PE_VIKING.tune({ vikingReach: 60 })).mode'), 'boat', 'with a 60 cell reach even Tours is within boat range');
  c.__n3 = w.nodes.filter(function (n) { return n.id === 'sc-stirling'; })[0]; t.eq(H.ev(c, 'PE_VIKING.geo.eligibility(__w, __n3.x, __n3.y, PE_VIKING.tune({ vikingReach: 5 })).mode'), 'foot', 'a 5 cell reach makes Stirling a foot home');
});

H.run();
