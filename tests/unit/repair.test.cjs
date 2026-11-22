/* repair.js: the PURE repair model (docs/REPAIR.md): rules, rates, costs, stepwise payment, stopping when poor. The walking, the hammer and the UI are in tests/test_repair.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, fs = require('fs'), path = require('path'), vm = require('vm');
var GAME = H.GAME || path.resolve(__dirname, '..', '..', 'ios', 'WebGame');
function load() {
  var ctx = vm.createContext({ Math: Math });
  vm.runInContext(H.fromIndex(['DEFS']), ctx);
  vm.runInContext(fs.readFileSync(path.join(GAME, 'repair.js'), 'utf8'), ctx);
  return { R: ctx.REPAIR, D: vm.runInContext('DEFS', ctx) };
}
var bld = function (D, type, o) { var d = D[type]; return Object.assign({ kind: 'bld', team: 0, type: type, tx: 10, ty: 10, size: d.size, cx: 10 + d.size / 2, cy: 10 + d.size / 2, done: true, hp: d.hp, maxhp: d.hp }, o || {}); };
var unit = function (D, type, o) { var d = D[type]; return Object.assign({ kind: 'unit', team: 0, type: type, x: 5, y: 5, hp: d.hp, maxhp: d.hp }, o || {}); };
var pool = function (o) { return Object.assign({ w: 0, f: 0, g: 0, s: 0 }, o || {}); };
/* one villager repairing for `secs` in 1/30 s ticks */
function go(R, tg, secs, p, n) { var v = {}, last = null; for (var i = 0; i < secs * 30; i++) { last = R.work(tg, v, n || 1, 1 / 30, p); if (last.status !== 'ok') break; } return last; }

test('the tunable table', function (t) {
  var R = load().R;
  t.eq(R.costShare, 0.5); t.eq(R.siegeSecs, 25); t.eq(R.bldSecsMult, 2); t.eq(R.stepFrac, 0.01); t.eq(R.continueTiles, 6); t.eq(R.ai.enemyTiles, 10); t.eq(R.stack, 0.7);
});
test('what is repairable: a damaged finished friendly building, a damaged friendly siege engine, a ship; nothing else', function (t) {
  var L = load(), R = L.R, D = L.D;
  t.ok(R.repairable(bld(D, 'house', { hp: 100 }), 0)); t.eq(R.why(bld(D, 'house'), 0), 'full', 'an undamaged one');
  t.eq(R.why(bld(D, 'house', { hp: 5 }), 1), 'invalid', 'the other team\'s'); t.eq(R.why(bld(D, 'house', { hp: 5, done: false }), 0), 'invalid', 'a building site');
  t.eq(R.why(bld(D, 'house', { hp: 5, scenery: true }), 0), 'invalid', 'scenery'); t.eq(R.why(bld(D, 'house', { hp: 5, dead: true }), 0), 'invalid', 'a destroyed one');
  t.eq(R.why(bld(D, 'house', { hp: 5, use: {} }), 0), 'invalid', 'a roam encounter building');
  ['treb', 'ram', 'mangonel', 'springald', 'cannon'].forEach(function (k) { t.ok(R.repairable(unit(D, k, { hp: 1 }), 0), k); t.no(R.repairable(unit(D, k, { hp: 1 }), 1), k + ' of the other team'); });
  t.eq(R.why(unit(D, 'swords', { hp: 1 }), 0), 'invalid', 'soldiers are healed by monks, not repaired'); t.eq(R.why(unit(D, 'vill', { hp: 1 }), 0), 'invalid');
  t.eq(R.why(unit(D, 'treb', { hp: 1, garrisoned: true }), 0), 'invalid');
  D.cog = { name: 'Cog', hp: 300, ship: true, cost: { w: 150, g: 50 } };   /* ships plug in through DEFS.ship (or kind 'ship') with no change here */
  var sh = { kind: 'unit', team: 0, type: 'cog', x: 0, y: 0, hp: 100, maxhp: 300 };
  t.ok(R.repairable(sh, 0)); t.eq(R.classOf(sh), 'ship'); t.eq(R.secs(sh), R.shipSecs);
  t.ok(R.repairable({ kind: 'ship', type: 'cog', team: 0, hp: 1, maxhp: 300 }, 0));
});
test('speed: a building maxhp / (2 x build time) per villager-second, an engine maxhp / 25 s, several stack with diminishing returns (n^0.7)', function (t) {
  var L = load(), R = L.R, D = L.D, tr = unit(D, 'treb', { hp: 0 }), ho = bld(D, 'house', { hp: 0 }), ca = bld(D, 'castle', { hp: 0 });
  t.near(R.rate(tr, 1), 150 / 25, 1e-9); t.near(R.rate(ho, 1), 250 / 20, 1e-9, 'House 250 hp, 10 s to build'); t.near(R.rate(ca, 1), 4800 / 150, 1e-9, 'Castle 4800 hp, 75 s');
  t.near(R.rate(tr, 4) * 4 / R.rate(tr, 1), Math.pow(4, 0.7), 1e-9); t.gt(R.rate(tr, 2) * 2, R.rate(tr, 1)); t.lt(R.rate(tr, 2) * 2, 2 * R.rate(tr, 1)); t.lt(R.rate(tr, 4), R.rate(tr, 1), 'each one adds less');
  var a = unit(D, 'treb', { hp: 0 }), b = unit(D, 'treb', { hp: 0 }), pa = pool({ w: 999, g: 999 }), pb = pool({ w: 999, g: 999 });
  go(R, a, 5, pa, 1); var ha = a.hp; var vs = [{}, {}, {}, {}]; for (var i = 0; i < 150; i++) vs.forEach(function (v) { R.work(b, v, 4, 1 / 30, pb); });
  t.gt(b.hp, ha * 2, 'four villagers beat two single ones'); t.lt(b.hp, ha * 4);
});
test('cost: a Trebuchet (200w 150g) fully repaired from 0 costs exactly 100 wood + 75 gold; 40% of its hit points cost 40% of that', function (t) {
  var L = load(), R = L.R, D = L.D, tr = unit(D, 'treb', { hp: 0 }), p = pool({ w: 1000, g: 1000 });
  t.deep(R.fullCost(tr), { w: 100, g: 75 }); t.eq(R.priceStr(tr), '100w 75g');
  var r = go(R, tr, 60, p); t.eq(r.status, 'done'); t.eq(tr.hp, 150); t.eq(p.w, 900); t.eq(p.g, 925); t.eq(p.f, 0, 'no food'); t.eq(p.s, 0);
  var t2 = unit(D, 'treb', { hp: 90 }), p2 = pool({ w: 1000, g: 1000 });   /* 60 of 150 hp = 40% */
  t.eq(R.priceStr(t2), '40w 30g'); go(R, t2, 60, p2); t.eq(t2.hp, 150); t.eq(p2.w, 960); t.eq(p2.g, 970);
});
test('payment is continuous: a fifth of the way up has paid a fifth, in whole resources, never ahead of the hit points', function (t) {
  var L = load(), R = L.R, D = L.D, tr = unit(D, 'treb', { hp: 0 }), p = pool({ w: 1000, g: 1000 }), v = {};
  for (var i = 0; i < 5 * 30; i++) { R.work(tr, v, 1, 1 / 30, p); var frac = tr.hp / 150; t.ge(1000 - p.w, Math.floor(100 * frac) - 1); t.le(1000 - p.w, 100 * frac + 1e-6, 'never paid ahead'); t.ok(Number.isInteger(p.w) && Number.isInteger(p.g)); }
  t.near(tr.hp, 30, 1.6); t.near(1000 - p.w, 20, 2); t.near(1000 - p.g, 15, 2);
});
test('it stops when you cannot pay, naming the resource, and carries on when you can', function (t) {
  var L = load(), R = L.R, D = L.D, tr = unit(D, 'treb', { hp: 0 }), p = pool({ w: 1000, g: 0 }), r = go(R, tr, 60, p);
  t.eq(r.status, 'poor'); t.eq(r.res, 'g'); t.lt(tr.hp, 30, 'stopped within a step or two of the empty gold'); t.ge(tr.hp, 0);
  var hp = tr.hp; p.g = 100; r = go(R, tr, 60, p); t.eq(r.status, 'done'); t.gt(tr.hp, hp);
  var t3 = unit(D, 'treb', { hp: 0 }), z = pool(); r = go(R, t3, 5, z); t.eq(r.status, 'poor'); t.eq(r.res, 'w'); t.eq(t3.hp, 0, 'with nothing in the stockpile not one hit point comes back');
  t.eq(R.lacks(t3, z), 'w'); t.eq(R.lacks(t3, pool({ w: 10, g: 10 })), null);
});
test('stone for a castle and a tower, wood for a house, the wall\'s own stone; the start Town Center and every DEFS cost use their own table', function (t) {
  var L = load(), R = L.R, D = L.D;
  var ca = bld(D, 'castle', { hp: 0 }), p = pool({ w: 1e5, s: 1e5 }); go(R, ca, 400, p, 1);
  t.eq(ca.hp, 4800); t.eq(1e5 - p.w, 100, 'castle 200w'); t.eq(1e5 - p.s, 325, 'castle 650s: half of it in stone'); t.eq(p.g, 0, 'no gold');
  var to = bld(D, 'tower', { hp: 0 }), p2 = pool({ w: 1000, s: 1000 }); go(R, to, 100, p2); t.eq(to.hp, 700); t.eq(1000 - p2.w, 40); t.eq(1000 - p2.s, 50);
  var ho = bld(D, 'house', { hp: 0 }), p3 = pool({ w: 1000 }); go(R, ho, 100, p3); t.eq(ho.hp, 250); t.eq(1000 - p3.w, 15, 'house 30w -> 15w'); t.eq(p3.s, 0);
  var sw = bld(D, 'stonewall', { hp: 0 }), p4 = pool({ s: 100 }); go(R, sw, 100, p4); t.eq(sw.hp, 480); t.eq(100 - p4.s, 12, 'stone wall 25s -> 12s (the half unit left is carried)');
  var tc = bld(D, 'tc', { hp: 0 }), p5 = pool({ w: 1000, s: 1000 }); go(R, tc, 500, p5); t.eq(tc.hp, 1400); t.eq(1000 - p5.w, 137); t.eq(1000 - p5.s, 50);
  var dead = bld(D, 'house', { hp: 0 }); D.house.cost = undefined; t.deep(R.fullCost(dead), {}, 'a thing with no cost table is free'); var p6 = pool(); t.eq(go(R, dead, 100, p6).status, 'done'); t.eq(dead.hp, 250);
});
test('siege cost split: ram 160w 75g, mangonel 160w 135g, springald 75w 75g, bombard 180w 160g -> half each', function (t) {
  var L = load(), R = L.R, D = L.D;
  [['ram', 80, 37.5], ['mangonel', 80, 67.5], ['springald', 37.5, 37.5], ['cannon', 90, 80]].forEach(function (k) {
    var u = unit(D, k[0], { hp: 0 }), c = R.fullCost(u); t.near(c.w, k[1], 1e-9, k[0] + ' wood'); t.near(c.g, k[2], 1e-9, k[0] + ' gold');
    var p = pool({ w: 1000, g: 1000 }); go(R, u, 100, p); t.eq(u.hp, u.maxhp, k[0]); t.near(1000 - p.w, k[1], 1, k[0] + ' paid wood'); t.near(1000 - p.g, k[2], 1, k[0] + ' paid gold');
  });
});
test('nearest: the closest damaged thing of the team within the tiles; skips the one just done and the enemy\'s', function (t) {
  var L = load(), R = L.R, D = L.D, a = bld(D, 'house', { hp: 10, tx: 10, ty: 10 }), b = bld(D, 'house', { hp: 10, tx: 14, ty: 10 }), c = bld(D, 'house', { hp: 10, tx: 12, ty: 10, team: 1 }), far = bld(D, 'house', { hp: 10, tx: 30, ty: 10 });
  var l = [a, b, c, far];
  t.eq(R.nearest(9, 11, 0, 6, l), a); t.eq(R.nearest(9, 11, 0, 6, l, a), b, 'skipping the finished one'); t.eq(R.nearest(9, 11, 0, 1, l, a), null, 'out of reach'); t.eq(R.nearest(9, 11, 0, 6, l, a, function (q) { return q !== b; }), null);
  t.eq(R.nearest(11, 12, 0, 40, [far, a]), a, 'the nearer'); t.eq(R.nearest(0, 0, 0, 6, [bld(D, 'house'), bld(D, 'treb' in D ? 'house' : 'house')]), null, 'nothing damaged');
});
test('contested: an enemy within the tiles of the thing; the team\'s own, the dead and garrisoned ones do not count', function (t) {
  var L = load(), R = L.R, D = L.D, b = bld(D, 'house', { hp: 1 });
  t.ok(R.contested(b, 1, 10, [{ team: 0, x: 15, y: 11 }])); t.no(R.contested(b, 1, 10, [{ team: 1, x: 15, y: 11 }])); t.no(R.contested(b, 1, 10, [{ team: 0, x: 50, y: 11 }]));
  t.no(R.contested(b, 1, 10, [{ team: 0, x: 15, y: 11, dead: true }, { team: 0, x: 15, y: 11, garrisoned: true }]));
});
H.run();
