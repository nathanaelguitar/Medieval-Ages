/* gunacc.js: the PURE accuracy model (docs/OVERWORLD_DESIGN.md "Gun accuracy"). The lane flight and the roam rules are in tests/test_gun_accuracy.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, fs = require('fs'), path = require('path'), vm = require('vm');
function load() {
  var src = fs.readFileSync(path.join(H.GAME || path.resolve(__dirname, '..', '..', 'ios', 'WebGame'), 'gunacc.js'), 'utf8'), m = { exports: {} };
  vm.compileFunction(src, ['module', 'exports'], {})(m, m.exports); return m.exports;
}

test('range: 100% of base at point-blank falling linearly to 60% at max range; clamped past it', function (t) {
  var G = load(), a = function (d) { return G.accuracy({ base: 0.8, dist: d, rng: 4 }); };
  t.near(a(0), 0.8, 1e-9); t.near(a(2), 0.8 * 0.8, 1e-9); t.near(a(4), 0.8 * 0.6, 1e-9); t.near(a(9), 0.8 * 0.6, 1e-9);
  for (var d = 0; d < 4; d += 0.25) t.ge(a(d), a(d + 0.25));
});
test('point-blank: distance 0 and 0.1 keep the full base accuracy (no muzzle offset, no divide by zero)', function (t) {
  var G = load(), a = function (d, base, rng) { return G.accuracy({ base: base === undefined ? 0.58 : base, dist: d, rng: rng === undefined ? 4 : rng }); };
  t.near(a(0), 0.58, 1e-12); t.near(a(0.1), 0.58 * (1 - 0.4 * 0.1 / 4), 1e-12);
  t.gt(a(0), a(0.1)); t.gt(a(0.1), a(0.2));
  t.near(a(0, 0.95, 4.5), 0.95, 1e-12);                 /* an arquebus on the target's feet */
  t.near(a(-2), 0.58, 1e-12);                           /* a negative distance clamps to point-blank */
  t.near(a(0, 0.58, 0), 0.58, 1e-12);                   /* rng 0 falls back to 1, never NaN */
  t.near(G.accuracy({ base: 0.58, dist: 0, rng: 4, tMoving: true }), 0.58 * 0.85, 1e-12);
});

test('target moving -15% (relative), garrison / wall cover -20%, shooter moving -25%', function (t) {
  var G = load(), b = { base: 0.8, dist: 0, rng: 4 }, mk = function (o) { return G.accuracy(Object.assign({}, b, o)); };
  t.near(mk({ tMoving: true }), 0.8 * 0.85, 1e-9); t.near(mk({ cover: true }), 0.8 * 0.8, 1e-9); t.near(mk({ sMoving: true }), 0.8 * 0.75, 1e-9);
  t.near(mk({ tMoving: true, cover: true }), 0.8 * 0.85 * 0.8, 1e-9);
});
test('volley bonus +0.05 per other gunner, max +0.15; veteran hook is additive', function (t) {
  var G = load(), b = { base: 0.5, dist: 0, rng: 4 };
  t.near(G.accuracy(Object.assign({ volley: 1 }, b)), 0.55, 1e-9); t.near(G.accuracy(Object.assign({ volley: 3 }, b)), 0.65, 1e-9); t.near(G.accuracy(Object.assign({ volley: 9 }, b)), 0.65, 1e-9);
  t.near(G.accuracy(Object.assign({ bonus: 0.1 }, b)), 0.6, 1e-9);
});
test('clamp [0.05, 0.98]', function (t) {
  var G = load(); t.eq(G.accuracy({ base: 5, dist: 0, rng: 4 }), 0.98); t.eq(G.accuracy({ base: 0.01, dist: 4, rng: 4 }), 0.05); t.eq(G.accuracy({ base: -1, dist: 1, rng: 4 }), 0.05);
});
test('point blank: a sure hit inside the arm\'s-length radius, and the plain model right outside it', function (t) {
  var G = load(), pb = G.T.pbAt, base = { base: 0.58, rng: 5, pb: pb };
  t.gt(pb, 1, 'the radius is more than one tile');
  t.eq(G.accuracy(Object.assign({ dist: 0 }, base)), 1); t.eq(G.accuracy(Object.assign({ dist: 1 }, base)), 1); t.eq(G.accuracy(Object.assign({ dist: pb }, base)), 1);
  /* nothing multiplies it away: a moving target, cover, a moving shooter and a big volley still give a sure hit at arm's length */
  t.eq(G.accuracy(Object.assign({ dist: 0.5, tMoving: true, cover: true, sMoving: true, volley: 3 }, base)), 1);
  /* outside the radius the model is exactly what it was (0.58 hand cannon, linear to 60% of base at max range) */
  var out = pb + 0.01; t.lt(G.accuracy(Object.assign({ dist: out }, base)), 1); t.near(G.accuracy(Object.assign({ dist: out }, base)), 0.58 * (1 - 0.4 * out / 5), 1e-9);
  /* no radius passed (the sim's mid-range estimate, an old caller) means no guarantee */
  t.eq(G.accuracy({ base: 0.58, dist: 0, rng: 5 }), 0.58);
  /* the clamp cannot flatten the guarantee: 1 is returned ahead of it */
  t.eq(G.accuracy({ base: 0.05, dist: 0.2, rng: 5, pb: pb }), 1);
});
test('civ table: Portugal best, arquebus > hand cannon in every civ, England / Scotland have no land row, DEFS.acc wins', function (t) {
  var G = load(), tb = G.T.GUN_ACC_CIV, ks = Object.keys(tb);
  t.deep(ks.sort(), ['fra', 'hre', 'ita', 'por', 'spa']); t.eq(tb.eng, undefined); t.eq(tb.sco, undefined);
  ks.forEach(function (k) { if (tb[k].arq !== undefined) t.gt(tb[k].arq, tb[k].hc, k); if (k !== 'por') { t.gt(tb.por.hc, tb[k].hc); if (tb[k].arq !== undefined) t.gt(tb.por.arq, tb[k].arq); } });
  t.eq(tb.hre.hc, 0.68); t.eq(tb.hre.arq, 0.9); t.gt(tb.hre.hc, tb.spa.hc); t.gt(tb.hre.arq, tb.spa.arq); t.gt(tb.spa.hc, tb.fra.hc); t.eq(tb.fra.arq, undefined, 'France has no arquebus row'); t.eq(tb.fra.hc, 0.55);
  ['por', 'spa', 'fra', 'ita', 'hre'].forEach(function (k) { t.deep(G.civGuns(k), { handGuns: true, artillery: true, shipGuns: true }, k); }); ['eng', 'sco'].forEach(function (k) { t.deep(G.civGuns(k), { handGuns: false, artillery: true, shipGuns: true }, k); }); var sh = G.T.SHIP_GUN_ACC; t.eq(sh.eng.base, 0.6); t.eq(sh.por.base, 0.8); t.eq(sh.spa.base, 0.78); t.eq(sh.ita.base, 0.72); t.eq(sh.fra.base, 0.6); t.eq(sh.hre.base, 0.58); t.eq(sh.sco.base, 0.55);
  t.gt(sh.por.base, sh.spa.base); t.gt(sh.spa.base, sh.ita.base); t.gt(sh.ita.base, sh.fra.base); t.eq(sh.fra.base, sh.eng.base); t.gt(sh.eng.base, sh.hre.base); t.gt(sh.hre.base, sh.sco.base); t.eq(sh.eng.moving, 0.75);
  t.eq(G.gunBase('mhc', 'spa', {}), 0.58); t.eq(G.gunBase('arquebusier', 'por', {}), 0.95); t.eq(G.gunBase('mhc', 'spa', { acc: 0.3 }), 0.3); t.eq(G.gunBase('mhc', 'zzz', {}), 0.55);
  t.eq(G.civGuns('eng').handGuns, false); t.eq(G.civGuns('sco').artillery, true);
});
test('GUN_RNG is seedable and repeatable', function (t) {
  var G = load(); G.GUN_RNG.seed(7); var a = [G.GUN_RNG.next(), G.GUN_RNG.next()]; G.GUN_RNG.seed(7); t.deep([G.GUN_RNG.next(), G.GUN_RNG.next()], a);
});
test('arquebus availability: spa, por, hre, ita yes; fra, eng, sco no (fra keeps the hand cannon only)', function (t) {
  var G = load(); ['spa', 'por', 'hre', 'ita'].forEach(function (k) { t.eq(G.civArquebus(k), true, k); }); ['fra', 'eng', 'sco'].forEach(function (k) { t.eq(G.civArquebus(k), false, k); });
  t.eq(G.gunBase('arquebusier', 'fra', {}), 0.8, 'a stray French arquebusier falls back to the default');
});
test('artillery table: France top (0.85) with the Bureau bonus, Empire 0.75, others and Scotland standard 0.70, England below at 0.60', function (t) {
  var G = load(), a = G.T.ART_ACC_CIV;
  t.eq(a.fra, 0.85); ['spa', 'por', 'ita', 'sco'].forEach(function (k) { t.eq(a[k], 0.7, k); t.gt(a.fra, a[k]); }); t.eq(a.hre, 0.75); t.eq(a.eng, 0.6); t.eq(G.artBase('eng'), 0.6);
  t.eq(G.artBase('fra'), 0.85); t.eq(G.artBase('sco'), 0.7); t.eq(G.artBase('zzz'), 0.7); t.deep(G.T.ART_BONUS.fra, { cdr: 0.9, rng: 1, splash: 1.1 });
});
H.run();
