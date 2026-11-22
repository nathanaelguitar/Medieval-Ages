/* monk.js: the Monastery's monk. Pure helpers (target choice, heal arithmetic, flee and stand-off spots) and the per-tick glue with a fake engine
   (units, DEFS, time, passable, setPath). The heal is 6 hp/s within 3 tiles, soldiers, villagers and other monks (villagers can be switched off with K.healVillagers), the most wounded
   first, never above maxhp; an idle monk follows the most wounded soldier in 8 tiles to 2.5 tiles, never to a spot within 4 tiles of an enemy. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function setup() {
  var c = H.makeContext({ map: 56 });
  H.ev(c, `var MAP = 56, time = 0, units = [], DEFS = { monk: { atk: 0 }, swords: { atk: 9 }, vill: { atk: 3 }, ram: { atk: 4, engine: true } };
    var passable = function () { return true; }, __paths = [], setPath = function (u, x, y) { u.path = [[x, y]]; __paths.push([x, y]); }, followPath = function () { return false; };
    var selUnits = function () { return []; }, ping = function () {}, sfx = function () {};
    var __id = 1, mk = function (team, type, x, y, hp, maxhp) { var u = { kind: 'unit', id: __id++, team: team, type: type, x: x, y: y, hp: hp, maxhp: maxhp, order: { type: 'idle' }, nT: 0 }; units.push(u); return u; };`);
  H.load(c, 'monk.js');
  return { c: c, M: H.ev(c, 'PE_MONK'), mk: function (team, type, x, y, hp, maxhp) { return H.ev(c, 'mk')(team, type, x, y, hp, maxhp); }, ev: function (js) { return H.ev(c, js); } };
}
function tick(s, secs, dt) { dt = dt || 1 / 30; for (var i = 0; i < secs / dt; i++) { s.ev('time += ' + dt); s.ev('units.forEach(function (u) { if (u.type === "monk") { PE_MONK.pre(u, ' + dt + '); if (u.order.type === "idle") PE_MONK.idle(u, ' + dt + '); else if (u.order.type === "heal") PE_MONK.order(u, ' + dt + '); } })'); } }

test('the tuning table: 3 tiles, 6 hp/s, villagers off, follow 8 -> 2.5, flee 4', function (t) {
  var K = setup().M.K; t.eq(K.healR, 3); t.eq(K.healRate, 6); t.eq(K.healVillagers, true); t.eq(K.followSight, 8); t.eq(K.followDist, 2.5); t.eq(K.fleeR, 4);
});

test('pickTarget: the most wounded within range; unhurt and out-of-range are ignored; ties go to the nearer then the lower id', function (t) {
  var M = setup().M, m = { x: 0, y: 0 };
  t.eq(M.pickTarget(m, [{ id: 1, x: 1, y: 0, hp: 50, maxhp: 100 }, { id: 2, x: 2, y: 0, hp: 20, maxhp: 100 }, { id: 3, x: 1, y: 1, hp: 100, maxhp: 100 }], 3).id, 2);
  t.eq(M.pickTarget(m, [{ id: 1, x: 3.1, y: 0, hp: 1, maxhp: 100 }], 3), null, 'out of range');
  t.eq(M.pickTarget(m, [{ id: 1, x: 1, y: 0, hp: 100, maxhp: 100 }], 3), null, 'nobody hurt');
  t.eq(M.pickTarget(m, [{ id: 5, x: 2, y: 0, hp: 50, maxhp: 100 }, { id: 4, x: 1, y: 0, hp: 50, maxhp: 100 }], 3).id, 4, 'nearer first');
  t.eq(M.pickTarget(m, [{ id: 9, x: 2, y: 0, hp: 50, maxhp: 100 }, { id: 4, x: 0, y: 2, hp: 50, maxhp: 100 }], 3).id, 4, 'then the lower id');
  t.eq(M.pickTarget(m, [{ id: 1, x: 1, y: 0, hp: 90, maxhp: 100 }, { id: 2, x: 1, y: 1, hp: 80, maxhp: 400 }], 3).id, 2, 'by fraction, not by missing hp');
});

test('heal: 6 hp per second, capped at maxhp, returns what was given', function (t) {
  var M = setup().M, u = { hp: 10, maxhp: 100 };
  t.near(M.heal(u, 6, 0.5), 3, 1e-9); t.near(u.hp, 13, 1e-9);
  u.hp = 99; t.near(M.heal(u, 6, 1), 1, 1e-9); t.eq(u.hp, 100);
  t.eq(M.heal(u, 6, 1), 0);
});

test('fleeSpot: straight away from the foes, fans out around a blocked line, null when boxed in', function (t) {
  var M = setup().M, K = M.K, m = { x: 10, y: 10 };
  var p = M.fleeSpot(m, [{ x: 8, y: 10 }], K, function () { return true; });
  t.near(p.x, 15, 1e-6); t.near(p.y, 10, 1e-6);
  var q = M.fleeSpot(m, [{ x: 8, y: 10 }], K, function (x, y) { return !(x > 14 && Math.abs(y - 10) < 1); });
  t.ok(q && q.x > 10 && Math.abs(q.y - 10) > 1, 'a 45-degree turn');
  t.eq(M.fleeSpot(m, [{ x: 8, y: 10 }], K, function () { return false; }), null);
  var far = M.fleeSpot(m, [{ x: 1, y: 10 }], K, function () { return true; }); t.ok(far, 'a foe out of range still gives a spot');
});

test('standSpot: 2.5 tiles from the patient on the far side from the nearest foe, else on the monk side', function (t) {
  var M = setup().M, K = M.K, tg = { x: 10, y: 10 };
  var a = M.standSpot(tg, { x: 4, y: 10 }, [{ x: 12, y: 10 }], K); t.near(a.x, 7.5, 1e-9); t.near(a.y, 10, 1e-9);
  var b = M.standSpot(tg, { x: 10, y: 16 }, [], K); t.near(b.x, 10, 1e-9); t.near(b.y, 12.5, 1e-9);
});

test('pre: an idle monk heals a wounded soldier in 3 tiles at 6 hp/s, and the beam is set', function (t) {
  var s = setup(), m = s.mk(0, 'monk', 5, 5, 30, 30), w = s.mk(0, 'swords', 7, 5, 50, 95);
  tick(s, 2); t.near(w.hp, 62, 0.4, '2 s x 6 hp/s'); t.ok(m._mk.beam === w);
  tick(s, 20); t.eq(w.hp, 95, 'capped'); t.eq(m._mk.beam, null);
});

test('pre: nothing beyond 3 tiles, nothing for siege engines; enemies and other teams are not healed', function (t) {
  var s = setup(), m = s.mk(0, 'monk', 5, 5, 30, 30);
  var far = s.mk(0, 'swords', 8.2, 5, 10, 95), ram = s.mk(0, 'ram', 6, 5, 10, 220), vl = s.mk(0, 'vill', 5, 6, 10, 40), mm = s.mk(0, 'monk', 5, 2.5, 5, 30), foe = s.mk(1, 'swords', 4, 5, 10, 95);
  s.ev('units.forEach(function (u) { u.fixed = 1; })');
  /* the monk would run from the foe at 1 tile: pin the foe's team away by testing healing alone */
  s.ev('PE_MONK.K.fleeR = 0');
  tick(s, 3);
  t.eq(far.hp, 10, 'beyond 3 tiles'); t.eq(ram.hp, 10, 'a siege engine'); t.eq(foe.hp, 10, 'an enemy'); t.gt(vl.hp, 10, 'a villager is healed'); t.gt(mm.hp, 5, 'another monk is healed');
  s.ev('PE_MONK.K.healVillagers = false'); vl.hp = 10; tick(s, 1); t.eq(vl.hp, 10, 'villagers when the flag is off');
});

test('pre: a monk walking on a move order does not heal; an explicit heal order does', function (t) {
  var s = setup(), m = s.mk(0, 'monk', 5, 5, 30, 30), w = s.mk(0, 'swords', 6, 5, 50, 95);
  m.order = { type: 'move' }; tick(s, 1); t.eq(w.hp, 50);
  m.order = { type: 'heal', target: w }; tick(s, 1); t.gt(w.hp, 50);
});

test('idle: follows the most wounded soldier within 8 tiles (not 9), as an auto heal order, and stops at 2.5 tiles', function (t) {
  var s = setup(), m = s.mk(0, 'monk', 5, 5, 30, 30), w1 = s.mk(0, 'swords', 12, 5, 80, 95), w2 = s.mk(0, 'swords', 5, 12, 20, 95), w3 = s.mk(0, 'swords', 14.5, 5, 1, 95);
  tick(s, 0.5);
  t.eq(m.order.type, 'heal'); t.ok(m.order.auto); t.ok(m.order.target === w2, 'most wounded in sight (w3 is 9.5 tiles away)');
  t.eq(m.order.target === w3, false);
  m.x = 5; m.y = 10; tick(s, 0.1); t.eq(m.path, null, 'within 2.5 tiles it stops'); t.gt(w2.hp, 20, 'and heals');
});

test('idle: never follows to a spot within 4 tiles of an enemy, and runs from an enemy within 4 tiles', function (t) {
  var s = setup(), m = s.mk(0, 'monk', 5, 5, 30, 30), w = s.mk(0, 'swords', 11, 5, 40, 95), foe = s.mk(1, 'swords', 12, 5, 95, 95);
  tick(s, 0.5); t.eq(m.order.type, 'idle', 'a melee fight (foe 1 tile from the patient) is no place for him');
  foe.x = 8.5; foe.y = 5; tick(s, 0.5); t.eq(m.order.type, 'move'); t.ok(m.order.flee); t.ok(m.path && m.path[0][0] < 5, 'he runs away from the foe');
  var m2 = s.mk(0, 'monk', 30, 30, 30, 30), w2 = s.mk(0, 'swords', 36, 30, 40, 95), foe2 = s.mk(1, 'swords', 41, 30, 95, 95);
  tick(s, 0.5); t.eq(m2.order.type, 'heal', 'a foe 5 tiles beyond the patient is far enough (spot is 7.5 tiles from it)');
});

test('orders a monk cannot follow become idle (no attack, no gather)', function (t) {
  var s = setup(), m = s.mk(0, 'monk', 5, 5, 30, 30), foe = s.mk(1, 'swords', 40, 40, 95, 95);
  m.order = { type: 'attack', target: foe }; s.ev('PE_MONK.pre(units[0], 0.03)'); t.eq(m.order.type, 'idle');
});

test('a patient that is full, dead or garrisoned ends the heal order', function (t) {
  var s = setup(), m = s.mk(0, 'monk', 5, 5, 30, 30), w = s.mk(0, 'swords', 9, 5, 50, 95);
  m.order = { type: 'heal', target: w }; w.hp = 95; s.ev('PE_MONK.order(units[0], 0.03)'); t.eq(m.order.type, 'idle');
  w.hp = 50; m.order = { type: 'heal', target: w }; w.dead = true; s.ev('PE_MONK.order(units[0], 0.03)'); t.eq(m.order.type, 'idle');
});

test('a monk adds nothing to a village defence or a raid (no attack): raidUnitPower("monk") is 0, a swordsman is not', function (t) {
  var c = H.makeContext({ map: 56 }); H.load(c, 'cities.js'); H.load(c, 'window.js'); H.load(c, 'home.js');
  t.eq(H.ev(c, 'PE_HOME.raidUnitPower("monk")'), 0); t.gt(H.ev(c, 'PE_HOME.raidUnitPower("swords")'), 20);
  t.eq(H.ev(c, 'DEFS.monk.atk'), 0); t.eq(H.ev(c, 'DEFS.monk.hp'), 30); t.eq(H.ev(c, 'DEFS.monk.cost.g'), 100); t.eq(H.ev(c, 'DEFS.monk.t'), 14); t.eq(H.ev(c, 'DEFS.monk.at'), 'monastery');
});

test('K.playerMonastery is off: no Monastery to build, no Monk to train (the switch exists, default false); the station and mercenary knobs', function (t) {
  var K = setup().M.K; t.eq(K.playerMonastery, false); t.eq(K.stationR, 3); t.eq(K.stationRate, 4); t.eq(K.mercAge, 3); t.eq(K.mercN, 2); t.eq(K.mercPrice, 170);
  t.eq(K.beam, false, 'no healing line');
});

test('healing station: 4 hp/s within 3 tiles of the walls, villagers and monks included, nothing beyond, enemies never, capped at maxhp, no double healing', function (t) {
  var s = setup(), M = s.M, st = [{ cx: 20, cy: 20, size: 3 }], fx = 0;
  var a = s.mk(0, 'swords', 20, 24, 50, 95), b = s.mk(0, 'swords', 20, 26, 50, 95), v = s.mk(0, 'vill', 24, 20, 10, 25), m = s.mk(0, 'monk', 16, 20, 5, 30), e = s.mk(1, 'swords', 20, 24, 50, 95);
  var n = M.stationTick(s.ev('units'), st, 1, function () { fx++; });
  t.near(a.hp, 54, 1e-9, '4 hp in one second at 4.0 tiles from the centre (2.5 from the walls)'); t.eq(b.hp, 50, '6 tiles from the centre = 4.5 from the walls: out of reach');
  t.near(v.hp, 14, 1e-9, 'a villager is healed'); t.near(m.hp, 9, 1e-9, 'a monk is healed'); t.eq(e.hp, 50, 'an enemy never');
  t.near(n, 12, 1e-9); t.eq(fx, 3, 'one sparkle callback per healed unit');
  a.hp = 94.5; M.stationTick(s.ev('units'), st, 1); t.eq(a.hp, 95, 'never above maxhp');
  var c = s.mk(0, 'swords', 20, 22, 50, 95); M.stationTick(s.ev('units'), [{ cx: 20, cy: 20, size: 3 }, { cx: 21, cy: 20, size: 3 }], 1); t.near(c.hp, 54, 1e-9, 'two stations in reach heal once, not twice');
  var g = s.mk(0, 'swords', 20, 22, 50, 95); g.garrisoned = true; var r = s.mk(0, 'ram', 20, 22, 20, 100); M.stationTick(s.ev('units'), st, 1); t.eq(g.hp, 50, 'a sheltered unit is skipped'); t.eq(r.hp, 20, 'a siege engine is not healed');
});

test('inStation measures from the walls: size 3 means 1.5 tiles of wall, so 4.5 tiles from the centre is the edge', function (t) {
  var M = setup().M, b = { cx: 10, cy: 10, size: 3 };
  t.ok(M.inStation({ x: 14.5, y: 10 }, b, M.K)); t.ok(!M.inStation({ x: 14.6, y: 10 }, b, M.K)); t.ok(M.inStation({ x: 10, y: 5.6 }, b, M.K));
});

test('mercOffer: two monks for 170 gold from the Castle Age (age 3), nothing in the Feudal Age', function (t) {
  var M = setup().M; t.eq(M.mercOffer(2).length, 0); var o = M.mercOffer(3); t.eq(o.length, 1); t.eq(o[0].type, 'monk'); t.eq(o[0].n, 2); t.eq(o[0].price, 170); t.eq(M.mercOffer(4).length, 1);
});

test('a monk marching with the army (move order with rg) heals as he walks; a fleeing monk (move without rg) does not', function (t) {
  var s = setup(), m = s.mk(0, 'monk', 5, 5, 30, 30), w = s.mk(0, 'swords', 6, 5, 50, 95);
  m.order = { type: 'move', rg: 1 }; s.ev('PE_MONK.pre(units[0], 1)'); t.near(w.hp, 56, 1e-9); t.eq(m.order.type, 'move');
  m.order = { type: 'move', flee: true }; w.hp = 50; s.ev('PE_MONK.pre(units[0], 1)'); t.eq(w.hp, 50);
});

H.run();
