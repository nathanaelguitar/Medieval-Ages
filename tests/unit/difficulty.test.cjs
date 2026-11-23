/* difficulty levels and the adaptive multiplier (docs/DIFFICULTY.md; ios/WebGame/enemyage.js): the level table, its effect on rosters / garrisons / the stat layer / raid timing / siege,
   the adaptive math (clamp, smoothing, per-update step, decay), the state round trip (old save = Medium, adaptive) and the remote kill switch. The UI and the live game: tests/test_difficulty.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function setup(age, level) {
  var c = H.makeContext({ map: 56 });
  H.ev(c, H.fromIndex(['DEFS', 'AGE']));
  H.load(c, 'encounters.js'); H.load(c, 'realm.js');
  H.ev(c, 'window.PE_IMP = { on: function () { return true; }, T: { berserker: { 3: { pct: 10, atk: 1 }, 4: { pct: 20, atk: 2 } } }, grant: function () { return 0; }, ungrant: function () { return 0; } }; window.PE_ROAM = { active: true }; window.DIR_UNIT = { ram: 1, mangonel: 1, arquebusier: 1 };');
  var store = {}; c.localStorage = { getItem: function (k) { return k in store ? store[k] : null; }, setItem: function (k, v) { store[k] = String(v); } };
  H.load(c, 'enemyage.js');
  H.ev(c, 'AGE[0] = ' + (age || 2)); if (level) H.ev(c, 'PE_ENEMY.setLevel("' + level + '")');
  return c;
}
function F(c, tier, civ) { return H.ev(c, 'PE_ENC.banditForce(' + tier + ', ' + JSON.stringify(civ || null) + ')'); }
function men(r) { return Object.keys(r).reduce(function (n, k) { return n + r[k]; }, 0); }
var ev = H.ev;

test('the level table: every level has the same keys; Medium is the neutral row', function (t) {
  var c = setup(2), L = ev(c, 'PE_ENEMY.LEVELS'), keys = Object.keys(L.medium).sort();
  ['easy', 'medium', 'hard'].forEach(function (k) { t.deep(Object.keys(L[k]).sort(), keys); });
  t.eq(L.medium.strength, 1); t.eq(L.medium.ageOff, 0); t.eq(L.medium.garMul, 1); t.eq(L.medium.stat, 1); t.eq(L.medium.raidFreq, 1); t.eq(L.medium.warnAdd, 0); t.eq(L.medium.firstRaidMin, 0);
  t.eq(L.easy.strength, 0.6); t.eq(L.easy.ageOff, -1); t.eq(L.easy.garMul, 0.7); t.eq(L.easy.stat, 0); t.eq(L.easy.raidFreq, 0.6); t.eq(L.easy.warnAdd, 30); t.gt(L.easy.firstRaidMin, 0);
  t.eq(L.hard.strength, 1.5); t.eq(L.hard.garMul, 1.3); t.eq(L.hard.stat, 1.5); t.eq(L.hard.raidFreq, 1.35); t.eq(L.hard.warnAdd, -20); t.eq(L.hard.ahead, 1);
});

test('Medium (the default) is exactly the shipped behaviour; Feudal Medium is the old table', function (t) {
  var c = setup(3); t.eq(ev(c, 'PE_ENEMY.levelKey()'), 'medium'); t.eq(ev(c, 'PE_ENEMY.mul()'), 1); t.eq(ev(c, 'PE_ENEMY.adaptMul()'), 1); t.eq(ev(c, 'PE_ENEMY.age()'), 3);
  var m = F(c, 3, 'fra'); t.gt(m.knight, ev(c, 'PE_ENC.__enemyAge(3, "fra")').knight);
});

test('Easy: smaller forces (x0.6) of an age behind; no knights at tier 3 in the Castle Age; Feudal stays Feudal (min)', function (t) {
  var e = setup(3, 'easy'), m = setup(3, 'medium'), h = setup(3, 'hard');
  t.eq(ev(e, 'PE_ENEMY.age()'), 2); t.lt(men(F(e, 3, 'fra')), men(F(m, 3, 'fra'))); t.lt(men(F(m, 3, 'fra')), men(F(h, 3, 'fra')));
  var fe = F(e, 3, 'fra'), base = ev(e, 'PE_ENC.__enemyAge(3, "fra")'); t.le(fe.knight, base.knight, 'no Castle additions on Easy');
  var e2 = setup(2, 'easy'); t.eq(ev(e2, 'PE_ENEMY.age()'), 2); t.lt(men(F(e2, 4, 'default')), 26);
  for (var tier = 1; tier <= 4; tier++) t.le(men(F(e, tier, 'fra')), men(F(m, tier, 'fra')));
});

test('Hard: x1.5 forces; towns of tier 3+ field the NEXT age when you are Castle+ (a tier-3 camp has Imperial additions at Castle); never above Imperial; hamlets stay behind', function (t) {
  var h = setup(3, 'hard'), m = setup(3, 'medium');
  var fh = F(h, 3, 'fra'), fm = F(m, 3, 'fra'); t.gt(fh.knight, fm.knight); t.gt(men(fh), men(fm) * 1.3);
  var hi = setup(4, 'hard'); t.eq(ev(hi, 'PE_ENEMY.effAge(3)'), 4); t.eq(ev(h, 'PE_ENEMY.effAge(3)'), 4); t.eq(ev(h, 'PE_ENEMY.effAge(2)'), 3, 'tier 2 is not ahead');
  var h2 = setup(2, 'hard'); t.eq(ev(h2, 'PE_ENEMY.effAge(3)'), 2, 'Feudal players: no step ahead');
  t.eq(ev(h, 'PE_ENEMY.effAge(1, undefined, "hamlet")'), 2);
});

test('garrison size: x0.7 Easy, x1 Medium, x1.3 Hard on top of the age multiplier; the remote multiplier and the adaptive one stay on top', function (t) {
  var g = function (c) { return ev(c, 'PE_REALM.garrisonSize("town", 3)'); };
  var m = setup(3, 'medium'), e = setup(3, 'easy'), h = setup(3, 'hard'), o = ev(m, 'PE_REALM.__enemyAge("town", 3)');
  t.eq(g(m), Math.round(o * 1.25)); t.eq(g(h), Math.round(o * 1.5 * 1.3), 'Hard: tier 3 is a step ahead (Imperial x1.5) and x1.3'); t.eq(g(e), Math.round(o * 1 * 0.7), 'Easy: an age behind (x1) and x0.7');
  ev(h, 'PE_ENEMY.over.mul = 0.5'); t.lt(g(h), Math.round(o * 1.5 * 1.3)); ev(h, 'PE_ENEMY.over.mul = 1; PE_ENEMY.over.adaptive = true; PE_ENEMY.over.adaptMul = 1.35'); t.gt(g(h), Math.round(o * 1.5 * 1.3));
});

test('stat layer: none on Easy, x1.5 on Hard (HP and attack), Medium as before', function (t) {
  var e = setup(4, 'easy'), h = setup(4, 'hard'), m = setup(4, 'medium');
  ev(e, 'AGE[0] = 3'); ev(h, 'AGE[0] = 3'); ev(m, 'AGE[0] = 3');
  var hp = function (c, ty) { return ev(c, 'PE_ENEMY.hp("' + ty + '")'); }, at = function (c, ty) { return ev(c, 'PE_ENEMY.atk("' + ty + '")'); };
  t.eq(hp(e, 'knight'), 0); t.eq(at(e, 'knight'), 0); t.eq(hp(m, 'knight'), 18); t.eq(at(m, 'knight'), 1); t.eq(hp(h, 'knight'), 27); t.eq(at(h, 'knight'), 2);
  t.eq(ev(e, 'PE_ENEMY.powerMul(3)'), 1); t.gt(ev(h, 'PE_ENEMY.powerMul(3)'), ev(m, 'PE_ENEMY.powerMul(3)'));
});

test('raids: frequency, first-raid delay and warning by level; the warning never under 20 s; siege: none on Easy, more on Hard', function (t) {
  var e = setup(3, 'easy'), m = setup(3, 'medium'), h = setup(3, 'hard');
  t.eq(ev(e, 'PE_ENEMY.raidFreq()'), 0.6); t.eq(ev(m, 'PE_ENEMY.raidFreq()'), 1); t.eq(ev(h, 'PE_ENEMY.raidFreq()'), 1.35);
  t.eq(ev(e, 'PE_ENEMY.firstRaidSec()'), 360); t.eq(ev(m, 'PE_ENEMY.firstRaidSec()'), 0);
  t.eq(ev(e, 'PE_ENEMY.warnAdd(75)'), 105); t.eq(ev(m, 'PE_ENEMY.warnAdd(75)'), 75); t.eq(ev(h, 'PE_ENEMY.warnAdd(75)'), 55); t.eq(ev(h, 'PE_ENEMY.warnAdd(30)'), 20);
  var add = function (c, tier, age) { c.__r = { swords: 5, archer: 4 }; c.__s = { kind: 'realm' }; return ev(c, 'PE_ENEMY.addSiege(__r, __s, ' + tier + ', ' + age + ')'); };
  t.eq(add(m, 4, 3).ram, 2); t.eq(add(h, 4, 3).ram, 3); t.eq(add(e, 4, 4).ram, undefined, 'Easy: the age is Castle there, but no siege at all');
  t.eq(add(h, 3, 4).mangonel, 2); t.eq(add(m, 3, 4).mangonel, 1);
});

test('adaptive default: on for Easy / Medium, off for Hard unless chosen; the kill switch plays Medium, fixed', function (t) {
  var c = setup(2); t.eq(ev(c, 'PE_ENEMY.adaptive()'), true); ev(c, 'PE_ENEMY.setLevel("hard")'); t.eq(ev(c, 'PE_ENEMY.adaptive()'), false);
  ev(c, 'PE_ENEMY.setAdaptive(true)'); t.eq(ev(c, 'PE_ENEMY.adaptive()'), true); ev(c, 'PE_ENEMY.setAdaptive(null)'); t.eq(ev(c, 'PE_ENEMY.adaptive()'), false);
  ev(c, 'PE_ENEMY.setLevel("easy")'); t.eq(ev(c, 'PE_ENEMY.adaptive()'), true); ev(c, 'PE_ENEMY.setAdaptive(false)'); t.eq(ev(c, 'PE_ENEMY.adaptive()'), false); t.eq(ev(c, 'PE_ENEMY.adaptMul()'), 1);
  ev(c, 'PE_ENEMY.setAdaptive(true); window.PE_CFG = { get: function (k) { return k === "difficulty_ui" ? false : undefined; } }');
  t.eq(ev(c, 'PE_ENEMY.levelKey()'), 'medium'); t.eq(ev(c, 'PE_ENEMY.adaptive()'), false); t.eq(ev(c, 'PE_ENEMY.mul()'), 1); t.eq(ev(c, 'PE_ENEMY.L().raidFreq'), 1);
});

test('adapt math: clamped to [0.7, 1.35], at most 5% a step, smooth, drifts to 1 when nothing happens', function (t) {
  var c = setup(2), nx = function (mul, score, sig) { c.__s = sig; return ev(c, 'PE_ENEMY.adaptNext(' + mul + ', ' + score + ', __s)'); };
  var strong = { raid: 1, eco: 1, age: 1, idle: 0.5 }, weak = { raid: -1, eco: -1, age: -1, idle: -1 };
  var m = 1, s = 0, i; for (i = 0; i < 200; i++) { var r = nx(m, s, strong); t.le(Math.abs(r.mul - m), 0.05 + 1e-9); m = r.mul; s = r.score; t.le(m, 1.35 + 1e-9); }
  t.near(m, 1.35 * 0 + Math.min(1.35, 1 + 0.35 * s), 1e-6); t.gt(m, 1.2);
  m = 1; s = 0; for (i = 0; i < 200; i++) { var r2 = nx(m, s, weak); t.le(Math.abs(r2.mul - m), 0.05 + 1e-9); m = r2.mul; s = r2.score; t.ge(m, 0.7 - 1e-9); }
  t.near(m, 0.7, 1e-9);
  var one = nx(1, 0, strong); t.lt(one.mul, 1.051); t.gt(one.mul, 1);                       /* slow: one update never jumps */
  var d = nx(1.3, 0, { raid: null, eco: null, age: null, idle: null }); t.near(d.mul, 1.28, 1e-9, 'no data: decays 0.02 toward 1');
  var d2 = nx(0.8, 0, { raid: 0, eco: 0.01, age: 0, idle: 0 }); t.near(d2.mul, 0.82, 1e-9, 'neutral: drifts toward 1');
  var sm = nx(1, 0, { raid: 1, eco: 1, age: 1, idle: 1 }); t.lt(sm.score, 0.31, 'smoothed: the score takes 30% of the skill');
  var cap = nx(1.35, 1, strong); t.le(cap.mul, 1.35 + 1e-9); var fl = nx(0.7, -1, weak); t.ge(fl.mul, 0.7 - 1e-9);
  var mixed = nx(1, 0, { raid: 1, eco: -1, age: null, idle: null }); t.ok(Math.abs(mixed.skill) < 0.1, 'conflicting signals cancel: ' + mixed.skill);
});

test('state: export / restore round trip; an old save (none) = Medium, adaptive; wrong values are clamped; the remembered choice', function (t) {
  var c = setup(2); ev(c, 'PE_ENEMY.setLevel("hard"); PE_ENEMY.setAdaptive(true); PE_ENEMY.DF.mul = 1.2; PE_ENEMY.DF.score = 0.5; PE_ENEMY.DF.t = 900; PE_ENEMY.DF.rn = 3;');
  var s = ev(c, 'PE_ENEMY.exportState()'); t.eq(s.level, 'hard'); t.eq(s.ad, true); t.eq(s.mul, 1.2); t.eq(s.rn, 3);
  var d = setup(2); d.__s = JSON.parse(JSON.stringify(s)); ev(d, 'PE_ENEMY.restore(__s)'); t.deep(ev(d, 'PE_ENEMY.exportState()'), s);
  ev(d, 'PE_ENEMY.restore(undefined)'); t.eq(ev(d, 'PE_ENEMY.levelKey()'), 'medium'); t.eq(ev(d, 'PE_ENEMY.adaptive()'), true); t.eq(ev(d, 'PE_ENEMY.DF.mul'), 1);
  d.__s = { v: 1, level: 'nope', ad: 'x', mul: 9, score: 7 }; ev(d, 'PE_ENEMY.restore(__s)'); t.eq(ev(d, 'PE_ENEMY.levelKey()'), 'medium'); t.eq(ev(d, 'PE_ENEMY.DF.mul'), 1.35); t.eq(ev(d, 'PE_ENEMY.DF.score'), 1);
  var e = setup(2); ev(e, 'PE_ENEMY.setLevel("easy"); PE_ENEMY.setAdaptive(false)'); ev(e, 'PE_ENEMY.DF.level = "hard"; PE_ENEMY.fresh()');
  t.eq(ev(e, 'PE_ENEMY.levelKey()'), 'easy'); t.eq(ev(e, 'PE_ENEMY.adaptive()'), false); t.eq(ev(e, 'PE_ENEMY.DF.mul'), 1);
});

test('the remote-config key difficulty_ui exists (on) in the game map and the Worker map', function (t) {
  var fs = require('fs'), path = require('path'), root = path.resolve(__dirname, '..', '..');
  [fs.readFileSync(path.join(root, 'ios/WebGame/remoteconfig.js'), 'utf8'), fs.readFileSync(path.join(root, 'telemetry-worker/src/config.js'), 'utf8')].forEach(function (s) { t.ok(/difficulty_ui: true/.test(s)); });
});

H.run();
