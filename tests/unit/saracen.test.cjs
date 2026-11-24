/* Saracen riders (ios/WebGame/saracen.js, docs/RAIDS.md "Spain: Saracen raiders"): the pure parts. Who is a target (the Iberian peninsula; never Scotland, England or France; checked on the REAL baked
   homes), the roster by tier, the share and the first raid, late Feudal, the seeded draws, the harassment helpers, the tuning keys and the save round trip (an old save without `sx`). The clock, the banner,
   the live fight and the hit-and-run run in the browser (tests/test_roam_saracens.py). */
'use strict';
var H = require('./harness.cjs'), test = H.test;
var HOMES = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos' };

async function setup() {
  var c = H.makeContext({ map: 56 }), w = await H.bakedWorld();
  H.load(c, 'cities.js'); H.load(c, 'window.js'); H.load(c, 'home.js'); H.load(c, 'saracen.js'); c.__w = w;
  H.ev(c, 'window.PE_OW = { econ: { tune: { seed: 20261120 } } }; window.time = 0; window.AGE = [2, 2];');
  return c;
}
function on(c, civ, k, age, tn) {   /* a running roam of this civ, home region k */
  H.ev(c, 'window.PE_WINDOW.state = function () { return {}; }; window.PE_ROAM = { active: true, ready: true, demo: false, civ: "' + civ + '", site: { k: ' + k + ' }, home: { x: 10, y: 10 } }; window.time = ' + (tn || 0) + '; window.AGE = [' + (age || 2) + ', 2];');
}

test('defaults are the documented ones; tune merges PE_OW.econ.tune.saracen* (and raidSaracenShare), ignores wrong types, clamps the share', async function (t) {
  var c = await setup(), K = H.ev(c, 'PE_SARACEN.tune()');
  t.eq(K.enabled, true); t.eq(K.share, 0.6); t.eq(K.lateFeudalMin, 12); t.eq(K.maxAge, 3); t.eq(K.firstRaidLethal, false); t.eq(K.warnSec, 75); t.eq(K.liveSec, 90); t.eq(K.fleeSec, 6); t.eq(K.firstMinMen, 3);
  H.ev(c, 'PE_OW.econ.tune.saracenLiveSec = 60; PE_OW.econ.tune.saracenWarnSec = "x"; PE_OW.econ.tune.saracenLateFeudalMin = 5; PE_OW.econ.tune.saracenFirstRaidLethal = true');
  var k2 = H.ev(c, 'PE_SARACEN.tune()'); t.eq(k2.liveSec, 60); t.eq(k2.warnSec, 75, 'a wrong type is ignored'); t.eq(k2.lateFeudalMin, 5); t.eq(k2.firstRaidLethal, true);
  H.ev(c, 'PE_OW.econ.tune.raidSaracenShare = 0.25'); t.eq(H.ev(c, 'PE_SARACEN.tune().share'), 0.25, 'the owner-note name works');
  H.ev(c, 'PE_OW.econ.tune.saracenShare = 7'); t.ge(H.ev(c, 'PE_SARACEN.tune().share'), 0); t.le(H.ev(c, 'PE_SARACEN.tune().share'), 1);
});

test('who: Spain and Portugal and any home in an Iberian region; never Scotland, England, France', async function (t) {
  var c = await setup(); function e(civ, k) { c.__a = [civ, k]; return H.ev(c, 'PE_SARACEN.eligibleFor(__a[0], __a[1])'); }
  t.eq(e('spa', 12), true); t.eq(e('spa', 0), true); t.eq(e('por', 15), true, 'a future Portugal civ'); t.eq(e('x', 13), true, 'Aragon'); t.eq(e('x', 14), true, 'Navarre'); t.eq(e('x', 15), true, 'Portugal region');
  t.eq(e('sco', 3), false); t.eq(e('eng', 1), false); t.eq(e('fra', 5), false); t.eq(e('fra', 12), false, 'a French civ is never a target even on a Spanish region id'); t.eq(e('x', 5), false);
});

test('the REAL baked homes: Burgos lies in an Iberian region, Stirling, Winchester and Tours do not', async function (t) {
  var c = await setup(), w = await H.bakedWorld(), reg = {};
  Object.keys(HOMES).forEach(function (k) { var n = w.nodes.filter(function (x) { return x.id === HOMES[k]; })[0]; reg[k] = w.region[Math.floor(n.y) * w.W + Math.floor(n.x)]; c.__r = [k, reg[k]]; });
  t.ok([12, 13, 14, 15].indexOf(reg.spa) >= 0, 'Burgos region ' + reg.spa);
  ['sco', 'eng', 'fra'].forEach(function (k) { c.__a = [k, reg[k]]; t.eq(H.ev(c, 'PE_SARACEN.eligibleFor(__a[0], __a[1])'), false, k + ' region ' + reg[k]); });
  c.__a = ['spa', reg.spa]; t.eq(H.ev(c, 'PE_SARACEN.eligibleFor(__a[0], __a[1])'), true);
});

test('the roster by tier: JINETES ONLY (owner 2026-11-23), growing and capped; tier 1 is small (4 men)', async function (t) {
  var c = await setup(); function f(n) { return H.ev(c, 'PE_SARACEN.force(' + n + ')'); }
  t.deep(f(1), { jn: 4 }); t.deep(f(2), { jn: 6 }); t.deep(f(3), { jn: 8 }); t.deep(f(4), { jn: 10 }); var sum = function (o) { return Object.keys(o).reduce(function (a, k) { return a + o[k]; }, 0); };
  t.ge(sum(f(1)), 3); t.le(sum(f(1)), 6);
  for (var n = 2; n <= 4; n++) { t.ok(f(n).jn > 0, 'riders in tier ' + n); t.gt(sum(f(n)), sum(f(n - 1)), 'bigger with the tier'); Object.keys(f(n)).forEach(function (k) { t.eq(k, 'jn', 'no light foot and no archers: ' + k); }); }
  t.deep(f(9), f(4), 'capped at tier 4'); t.deep(f(0), f(1), 'never under tier 1');
  t.eq(H.ev(c, 'PE_SARACEN.tierFor(1, 4)'), 1, 'the first raid is tier 1 whatever the Age'); t.eq(H.ev(c, 'PE_SARACEN.tierFor(2, 2)'), 2); t.eq(H.ev(c, 'PE_SARACEN.tierFor(9, 2)'), 2, 'capped by the Age'); t.eq(H.ev(c, 'PE_SARACEN.tierFor(9, 4)'), 4);
});

test('selection: deterministic, the first raid is always Saracen, the share rules the rest', async function (t) {
  var c = await setup(); function p(n, i, f, s) { c.__a = [n, i, f, s]; return H.ev(c, 'PE_SARACEN.pick(__a[0], __a[1], __a[2], __a[3])'); }
  for (var i = 0; i < 50; i++) t.eq(p(0, i, true), 'sx', 'first');
  var run1 = [], run2 = []; for (i = 0; i < 100; i++) { run1.push(p(3, i, false)); run2.push(p(3, i, false)); } t.deep(run1, run2); t.deep(run1, (function () { var o = []; for (var j = 0; j < 100; j++) o.push(p(3, j, false)); return o; })(), 'a pure function of (seed, n, i)');
  var fr = function (s) { var n = 0; for (var j = 0; j < 400; j++) if (p(2, j, false, s) === 'sx') n++; return n / 400; };
  t.eq(fr(0), 0, 'share 0: never'); t.eq(fr(1), 1, 'share 1: always'); t.near(fr(0.6), 0.6, 0.08, 'the default share 0.6'); t.near(fr(0.25), 0.25, 0.08);
  var d1 = H.ev(c, 'PE_SARACEN.pick(1, 4, false)'); H.ev(c, 'PE_OW.econ.tune.seed = 5'); var other = 0; for (i = 0; i < 100; i++) { c.__a = [i]; if (H.ev(c, 'PE_SARACEN.pick(1, __a[0], false)') !== run1[i]) other++; } t.gt(other, 0, 'another seed gives other draws'); t.ok(d1);
  t.ok(!/Math\.random/.test(H.gameSrc('saracen.js').replace(/\/\*[\s\S]*?\*\//g, '')), 'no Math.random in saracen.js');
});

test('the direction: south or south-east of the home, a pure function of the seed and the raid number', async function (t) {
  var c = await setup(), words = {};
  for (var r = 1; r <= 60; r++) { c.__a = [r]; var a = H.ev(c, 'PE_SARACEN.dir(__a[0])'); t.ge(a, Math.PI / 4 - 0.16); t.le(a, Math.PI / 2 + 0.16); words[H.ev(c, 'PE_SARACEN.dirWord(' + a + ')')] = 1; t.eq(a, H.ev(c, 'PE_SARACEN.dir(__a[0])')); }
  t.deep(Object.keys(words).sort(), ['south', 'south-east']);
});

test('late Feudal: lateFeudalMin game minutes or the Castle Age, whichever first; the mode of a roll: null for others, hold before late Feudal until the first Saracen raid, then sx / camp by the share', async function (t) {
  var c = await setup();
  t.eq(H.ev(c, 'PE_SARACEN.lateFeudal(100, 2)'), false); t.eq(H.ev(c, 'PE_SARACEN.lateFeudal(720, 2)'), true); t.eq(H.ev(c, 'PE_SARACEN.lateFeudal(100, 3)'), true);
  on(c, 'sco', 3, 3, 5000); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), null, 'Scotland: the generic raids'); on(c, 'fra', 5, 3, 5000); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), null);
  on(c, 'spa', 12, 2, 100); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), 'hold', 'Spain before late Feudal: the first raid waits so that it is the Saracen one');
  on(c, 'spa', 12, 2, 800); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), 'sx', 'late Feudal: the first raid is Saracen'); t.eq(H.ev(c, 'PE_SARACEN.eligible()'), true);
  on(c, 'spa', 12, 3, 100); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), 'sx', 'the Castle Age counts as late Feudal');
  H.ev(c, 'PE_SARACEN._set({ raids: 1 })'); var n = 0; for (var i = 0; i < 200; i++) { c.__a = [i]; if (H.ev(c, 'PE_SARACEN.mode(__a[0])') === 'sx') n++; } t.near(n / 200, 0.6, 0.1, 'later: about 60% Saracen, the rest the camps');
  on(c, 'spa', 12, 2, 100); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), null, 'after a Saracen raid the early game is not held any more');
  on(c, 'spa', 12, 4, 5000); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), null, 'after maxAge (Castle) the generic raids only'); t.eq(H.ev(c, 'PE_SARACEN.eligible()'), false);
  on(c, 'por', 15, 2, 800); H.ev(c, 'PE_SARACEN.reset()'); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), 'sx', 'Portugal too');
  H.ev(c, 'PE_OW.econ.tune.saracenEnabled = false'); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), null, 'switched off'); H.ev(c, 'PE_OW.econ.tune.saracenEnabled = true; PE_OW.econ.tune.saracenLateFeudalMin = 30'); on(c, 'spa', 12, 2, 800); t.eq(H.ev(c, 'PE_SARACEN.mode(0)'), 'hold', 'tunable late-Feudal time');
});

test('the first raid wounds villagers, never kills (saracenFirstRaidLethal = false); later raids may; towers and archers are what the report credits', async function (t) {
  var c = await setup(); on(c, 'spa', 12, 2, 800);
  H.ev(c, 'window.PE_RAID = { act: function () { return window.__act; } };');
  function f(r, mode, tt, amt) { c.__a = [r, mode, tt, amt]; return H.ev(c, '(function () { window.__act = { sx: { r: __a[0] }, mode: __a[1] }; return PE_SARACEN.floorU(__a[2], __a[3]); })()'); }
  var vill = { team: 0, type: 'vill', hp: 10 };
  t.eq(f(1, 'live', vill, 4), 4); t.eq(f(1, 'live', vill, 50), 9, 'wounded to 1 hp, not killed'); t.eq(f(2, 'live', vill, 50), 50, 'later raids may kill');
  t.eq(f(1, 'live', { team: 0, type: 'swords', hp: 10 }, 50), 50, 'soldiers can die'); t.eq(f(1, 'warn', vill, 50), 50);
  H.ev(c, 'PE_OW.econ.tune.saracenFirstRaidLethal = true'); t.eq(f(1, 'live', vill, 50), 50, 'tunable');
  H.ev(c, 'window.__act = null'); t.eq(H.ev(c, 'PE_SARACEN.floorU({ team: 0, type: "vill", hp: 10 }, 50)'), 50);
});

test('save round trip: the count, the hint, the revealed flag and the Enemy clock (relative to the clock); an old save without sx is a clean state', async function (t) {
  var c = await setup();
  H.ev(c, 'window.time = 1000; PE_SARACEN.restore({ v: 1, raids: 2, hinted: 1, disc: 1, hist: [{ t: 5, n: 1 }], enemyIn: 120 })');
  var s = H.ev(c, 'PE_SARACEN.state()'); t.eq(s.raids, 2); t.eq(s.hinted, true); t.eq(s.disc, true); t.eq(s.enemyNext, 1120); t.eq(s.hist.length, 1);
  H.ev(c, 'window.time = 1050'); var e = H.ev(c, 'PE_SARACEN.exportState()'); t.eq(e.raids, 2); t.eq(e.hinted, 1); t.eq(e.disc, 1); t.eq(e.enemyIn, 70);
  H.ev(c, 'PE_SARACEN.restore(undefined)'); var z = H.ev(c, 'PE_SARACEN.state()'); t.eq(z.raids, 0); t.eq(z.disc, false); t.eq(z.hinted, false); t.eq(z.enemyNext, null);
  H.ev(c, 'PE_SARACEN.restore({ v: 9, raids: 4 })'); t.eq(H.ev(c, 'PE_SARACEN.state().raids'), 0, 'an unknown version is ignored');
});

test('the Saracens are a region-less pseudo-realm (id 90) with the Almoravid herald, listed once the first raid revealed them and only for an Iberian home', async function (t) {
  var c = await setup(); on(c, 'spa', 12, 2, 800);
  function rows() { return H.ev(c, '(function () { var o = [{ id: 12, name: "Castile" }]; PE_SARACEN.realmRow(o); return o; })()'); }
  t.eq(rows().length, 1, 'not before the first raid'); H.ev(c, 'PE_SARACEN._set({ disc: true })'); var r = rows(); t.eq(r.length, 2); t.eq(r[1].id, 90); t.eq(r[1].name, 'Saracens'); t.eq(r[1].saracen, true); t.eq(r[1].arms, 'img/herald_almoravid.png'); t.eq(r[1].yours, false);
  on(c, 'sco', 3, 2, 800); t.eq(rows().length, 1, 'never for a Scottish village');
  var fs = require('fs'), path = require('path'); t.ok(fs.existsSync(path.join(__dirname, '..', '..', 'ios', 'WebGame', 'img', 'herald_almoravid.png')), 'the herald image is in the game');
});

test('Spanish strings exist for every Saracen text and none mentions AI; the toast says riders, not jinetes, in English', async function (t) {
  var src = H.gameSrc('lang_es.js'), keys = ['Saracens', 'Saracens in {0}', 'Riders', 'Saracen riders come from the {0}, about {1}', 'Saracen riders come from the {0}, about {1}. Archers and towers keep them off.', 'The Saracens ride away', 'Saracen riders raid your village', 'Repelled by towers and archers', 'Repelled by towers', 'Repelled by archers'];
  keys.forEach(function (k) { t.ok(src.indexOf(JSON.stringify(k)) >= 0, 'es: ' + k); });
  t.ok(!/\b(AI|IA|inteligencia artificial)\b/i.test(src.slice(src.indexOf('Saracen riders (ios'))), 'no AI mention');
  var s = H.gameSrc('saracen.js').replace(/\/\*[\s\S]*?\*\//g, ''); t.ok(!/Saracen jinetes/.test(s), 'no "Saracen jinetes" in player-facing text');
});

H.run();
