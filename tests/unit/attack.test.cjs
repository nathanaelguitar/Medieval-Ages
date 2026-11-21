/* the one-tap attack flow (docs/ENEMY_REALMS.md "Attack sheet"): the PURE rules of attack.js. The sheet and the march are covered in tests/test_roam_realms.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test;
function setup() { var c = H.makeContext({ map: 56 }); H.load(c, 'attack.js'); return c; }
function R(c, code) { return H.ev(c, code); }

test('difficulty chip by power ratio: Easy >= 2.5, Fair >= 1.2, Hard >= 0.7, else Deadly; no foe = Easy, no army = Deadly', function (t) {
  var c = setup(), d = function (a, f) { return R(c, 'PE_ATTACK.difficulty(' + a + ',' + f + ')'); };
  t.eq(d(250, 100), 'easy'); t.eq(d(249, 100), 'fair'); t.eq(d(120, 100), 'fair'); t.eq(d(119, 100), 'hard'); t.eq(d(70, 100), 'hard'); t.eq(d(69, 100), 'deadly');
  t.eq(d(10, 0), 'easy'); t.eq(d(0, 10), 'deadly'); t.eq(d(0, 0), 'easy'); t.eq(d(-5, 10), 'deadly');
  t.eq(R(c, 'PE_ATTACK.difficulty(100, 100, PE_ATTACK.tune({ attackFair: 0.9 }))'), 'fair', 'tunable');
  var order = { easy: 0, fair: 1, hard: 2, deadly: 3 }, last = -1; for (var a = 0; a <= 400; a += 5) { var v = order[d(a, 100)]; t.ge(3 - v, last, 'monotone'); last = 3 - v; }
});

test('quickPick: the nearest Fair, else the nearest Easy, else none', function (t) {
  var c = setup(); c.__r = [{ id: 'a', dist: 5, diff: 'hard' }, { id: 'b', dist: 20, diff: 'fair' }, { id: 'c', dist: 9, diff: 'easy' }, { id: 'd', dist: 12, diff: 'fair' }];
  t.eq(R(c, 'PE_ATTACK.quickPick(__r).id'), 'd'); c.__r = [{ id: 'a', dist: 5, diff: 'hard' }, { id: 'c', dist: 9, diff: 'easy' }, { id: 'e', dist: 3, diff: 'easy' }];
  t.eq(R(c, 'PE_ATTACK.quickPick(__r).id'), 'e'); c.__r = [{ id: 'a', dist: 5, diff: 'deadly' }, { id: 'b', dist: 6, diff: 'hard' }]; t.eq(R(c, 'PE_ATTACK.quickPick(__r)'), null); t.eq(R(c, 'PE_ATTACK.quickPick([])'), null);
});

test('sortRows: nearest first, ties by id, input untouched', function (t) {
  var c = setup(); c.__r = [{ id: 'z', dist: 3 }, { id: 'a', dist: 9 }, { id: 'b', dist: 3 }];
  t.deep(R(c, 'PE_ATTACK.sortRows(__r).map(function (r) { return r.id; })'), ['b', 'z', 'a']); t.deep(R(c, '__r.map(function (r) { return r.id; })'), ['z', 'a', 'b']);
});

test('deployList: the selection exactly (villagers and monks included); nothing selected = soldiers only; excluded types dropped', function (t) {
  var c = setup(); c.__all = [{ type: 'knight' }, { type: 'knight' }, { type: 'swords' }, { type: 'vill' }, { type: 'monk' }, { type: 'hob', sc: {} }];
  c.__sel = [{ type: 'vill' }, { type: 'vill' }, { type: 'monk' }, { type: 'knight' }];
  t.eq(R(c, 'PE_ATTACK.deployList(__sel, __all).length'), 4); t.eq(R(c, 'PE_ATTACK.deployList(__sel, __all).filter(function (u) { return u.type === "vill"; }).length'), 2);
  t.deep(R(c, 'PE_ATTACK.deployList([], __all).map(function (u) { return u.type; })'), ['knight', 'knight', 'swords'], 'default: soldiers only');
  t.eq(R(c, 'PE_ATTACK.deployList(__sel, __all, { vill: true }).length'), 2); t.eq(R(c, 'PE_ATTACK.deployList([], __all, { knight: true }).length'), 1);
});

test('counts by type (header chips), support flag; villagers, monks and scouts add no power', function (t) {
  var c = setup(); c.__l = [{ type: 'knight' }, { type: 'knight' }, { type: 'knight' }, { type: 'vill' }, { type: 'vill' }, { type: 'monk' }, { type: 'hob', sc: {} }];
  t.deep(R(c, 'PE_ATTACK.counts(__l)'), [{ type: 'knight', n: 3, support: false }, { type: 'vill', n: 2, support: true }, { type: 'hob', n: 1, support: true }, { type: 'monk', n: 1, support: true }]);
  t.eq(R(c, 'PE_ATTACK.armyPower(__l, function (ty) { return ty === "knight" ? 46 : 99; })'), 138);
});

test('party speed is the slowest unit; hold point sits attackHold tiles from the target towards the army', function (t) {
  var c = setup(); t.eq(R(c, 'PE_ATTACK.partySpeed([3.2, 1.6, 2.4])'), 1.6); t.eq(R(c, 'PE_ATTACK.partySpeed([])'), 0);
  var p = R(c, 'PE_ATTACK.holdPoint({ x: 100, y: 100 }, { x: 100, y: 200 }, 14)'); t.near(p.x, 100, 1e-9); t.near(p.y, 114, 1e-9);
  var q = R(c, 'PE_ATTACK.holdPoint({ x: 100, y: 100 }, { x: 103, y: 104 }, 14)'); t.near(q.x, 103, 1e-9);
});
H.run();
