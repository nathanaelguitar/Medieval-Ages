/* scout.js: the Hobelar's auto-explore planner (nearest frontier, breadth first over 4-tile blocks), the camp margin rule, the parked party step.
   A real PE_WINDOW instance over a synthetic world (plains, a sea strip in the west, a lake); the fog is a fake PE_ENDLESS whose discovered()
   is a predicate the test sets. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

var HOME = { x: 112, y: 112 }, SLOT = { x: 112.5, y: 116.5 };
function setup() {
  var c = H.makeContext({ map: 56 });
  H.load(c, 'cities.js'); H.load(c, 'window.js'); H.load(c, 'scout.js');
  /* cells: sea x < 6, a lake round cell (52, 40), plains elsewhere. Tiles = (cell - c0) * 4 with c0 = 40 - 28 = 12: the sea is tiles x < -24 (off the map,
     so the west edge is land), the lake sits at tiles (160, 112) radius ~12 */
  c.__w = H.synthWorld(80, 80, { paint: function (x, y) { return x < 6 ? 0 : Math.hypot(x - 52, y - 40) < 3.2 ? 2 : 3; } });
  c.__o = { G: 224, F: 4, win: 56, cx: 40, cy: 40, ox: 84, oy: 84 };
  H.ev(c, 'PE_WINDOW.open(__w, __o); var __disc = function () { return false; }; window.PE_ENDLESS = { K: { sightMul: 2.5 }, discovered: function (x, y) { return __disc(x, y); }, discoverDisc: function () {}, fogInfo: function () { return { discovered: 0 }; } };');
  var S = H.ev(c, 'PE_SCOUT'), st = H.ev(c, 'PE_WINDOW.state()');
  return { c: c, S: S, X: S._test, st: st, disc: function (fn) { c.__disc = fn; } };
}
function plan(s, g, R0, camps, margin, mode, rt) { return s.X.plan(s.st, g, HOME, R0, camps || [], margin || 10, mode || 'x', SLOT, rt || null); }
function water(s, x, y) { H.ev(s.c, 'PE_WINDOW').ensure(s.st, Math.floor(x / 28), Math.floor(y / 28)); var q = Math.floor(y) * s.st.G + Math.floor(x); return s.st.T[q] === 2; }

test('the K table and the ECON knobs: radius 80, camp margin 10, idle 150 s, 4-tile blocks', function (t) {
  var s = setup(); t.eq(s.S.K.radius, 80); t.eq(s.S.K.margin, 10); t.eq(s.S.K.idleS, 150); t.eq(s.S.K.bs, 4);
  t.eq(water(s, 160, 112), true, 'the lake is where the test expects it'); t.eq(water(s, 112, 112), false, 'home is dry');
});

test('nearest frontier: everything within 20 tiles of home is discovered; the plan ends at an undiscovered block next to that disc', function (t) {
  var s = setup(); s.disc(function (x, y) { return Math.hypot(x - HOME.x, y - HOME.y) <= 20; });
  var p = plan(s, HOME, 80);
  t.ok(p && p.length, 'a route'); var end = p[p.length - 1], d = Math.hypot(end.x - HOME.x, end.y - HOME.y);
  t.gt(d, 20, 'the goal is undiscovered'); t.le(d, 20 + 4 * Math.SQRT2 + 0.01, 'and it is the nearest ring of blocks');
  for (var i = 0; i < p.length - 1; i++) t.ok(Math.hypot(p[i].x - HOME.x, p[i].y - HOME.y) <= 20 + 6, 'waypoints stay near home until the frontier');
  t.eq(p.length, Math.max.apply(null, [Math.abs(Math.floor(end.x / 4) - 28), Math.abs(Math.floor(end.y / 4) - 28)]), 'breadth first: one waypoint per block step (diagonals count one)');
});

test('the start block itself undiscovered: the route is that one block', function (t) {
  var s = setup(); var p = plan(s, HOME, 80);
  t.eq(p.length, 1); t.deep(p[0], { x: 114, y: 114 });
});

test('never leaves the radius: every waypoint is within R - block of home; all explored inside = null (he rides home)', function (t) {
  var s = setup(), R0 = 30;
  s.disc(function (x, y) { return Math.hypot(x - HOME.x, y - HOME.y) <= 18 || x < 100; });
  var p = plan(s, HOME, R0), out = [];
  t.ok(p, 'a frontier inside the radius'); p.forEach(function (q) { if (Math.hypot(q.x - HOME.x, q.y - HOME.y) > R0 - 4 + 1e-9) out.push(q); });
  t.none(out, 'waypoints outside the radius');
  s.disc(function (x, y) { return Math.hypot(x - HOME.x, y - HOME.y) <= R0 + 2; });
  t.eq(plan(s, HOME, R0), null, 'nothing unexplored inside the radius');
  s.disc(function () { return true; });
  t.eq(plan(s, HOME, 80), null, 'the whole world explored');
});

test('the lake is never crossed: a frontier beyond it is reached round it, no waypoint on water', function (t) {
  var s = setup(); s.disc(function (x, y) { return x < 175; });
  var p = plan(s, { x: 140, y: 112 }, 200), wet = [];
  t.ok(p, 'a route round the lake'); p.forEach(function (q) { if (water(s, q.x, q.y)) wet.push(q); });
  t.none(wet, 'waypoints on water'); t.ge(p[p.length - 1].x, 175, 'reached the east side');
});

test('camp margin: no waypoint within margin + 1.5 of a camp he has seen; from inside the margin he only moves away', function (t) {
  var s = setup(), camp = { id: 'c1', x: 130, y: 112 };
  s.disc(function (x, y) { return x < 150; });
  var p = plan(s, HOME, 80, [camp], 10), near = [];
  t.ok(p, 'route'); p.forEach(function (q) { if (Math.hypot(q.x - camp.x, q.y - camp.y) < 10 + 1.5) near.push(q); });
  t.none(near, 'waypoints in the camp margin');
  var g = { x: 126, y: 112 }, d0 = Math.hypot(g.x - camp.x, g.y - camp.y), p2 = plan(s, g, 80, [camp], 10), closer = [];
  t.ok(p2, 'a way out'); p2.forEach(function (q) { var d = Math.hypot(q.x - camp.x, q.y - camp.y); if (d < 11.5 && d < d0 - 0.5) closer.push(q); });
  t.none(closer, 'steps toward the camp from inside the margin');
});

test('campOK: outside the margin always yes; inside the margin with no previous point no; no camps yes', function (t) {
  var s = setup(), cs = [{ x: 0, y: 0 }];
  t.eq(s.X.campOK(cs, 20, 0, undefined, undefined, 10), true);
  t.eq(s.X.campOK(cs, 10, 0, 9, 0, 10), true, 'stepping out onto the rim');
  t.eq(s.X.campOK(cs, 5, 0, undefined, undefined, 10), false);
  t.eq(s.X.campOK([], 0, 0, undefined, undefined, 10), true, 'no camps');
});
/* F6 (fixed): regression note. Before the fix campOK let every step INTO a camp's margin through: `d >= dist(from) - 0.01` returns false only for a step that does not get closer, so stepping
   from outside the margin to inside it is allowed, a step toward the camp inside it is allowed, and a step AWAY from it inside it is refused.
   partyStep (the parked scout: exploring, riding home, long walks) uses it, so the margin is never enforced on the parked half. */
test('F6: campOK: a step from outside into the margin is refused; inside it, away is allowed and closer refused', function (t) {
  var s = setup(), cs = [{ x: 0, y: 0 }];
  t.eq(s.X.campOK(cs, 9, 0, 11, 0, 10), false, 'entering the margin from outside');
  t.eq(s.X.campOK(cs, 6, 0, 5, 0, 10), true, 'moving away');
  t.eq(s.X.campOK(cs, 4, 0, 5, 0, 10), false, 'moving closer');
  t.eq(s.X.campOK(cs, 5, 3, 5, 0, 10), true, 'sideways at the same distance'); t.eq(s.X.campOK(cs, 12, 0, 13, 0, 10), true, 'outside stays free');
});
test('F6: a parked EXPLORING scout never walks into the margin of a camp he has seen', function (t) {
  var s = setup(), c = s.c;
  H.ev(c, 'var __v = { kind: "unit", id: 901, team: 0, type: "hob", x: 95.5, y: 112.5, lx: 0, ly: 0, dx: 0, dy: 0, sc: { m: "x", r: 80 }, dead: false }; PE_WINDOW.recOf("3,4").units.push(__v);');
  var u = H.ev(c, '__v'), camp = { x: 106, y: 112.5 }, rt = s.X.rtOf(u), minD = 1e9;
  for (var i = 0; i < 6; i++) { s.X.partyStep(u, { x: u.x, y: u.y }, 130, 112.5, 0.5, s.st, [camp], 10, u.sc, rt, HOME); minD = Math.min(minD, Math.hypot(u.x - camp.x, u.y - camp.y)); }
  t.ge(minD, 10, 'closest approach to the camp (margin 10), from 10.5 tiles out toward a target past it');
});

test('deterministic tie-breaking: the same plan twice and on a fresh instance; a symmetric frontier picks the same block', function (t) {
  var a = setup(), b = setup(), f = function (x, y) { return Math.hypot(x - HOME.x, y - HOME.y) <= 18; };
  a.disc(f); b.disc(f);
  var p1 = plan(a, HOME, 80), p2 = plan(a, HOME, 80), p3 = plan(b, HOME, 80);
  t.deep(p1, p2); t.deep(p1, p3);
  var cs = [{ x: 90, y: 90 }]; t.deep(plan(a, { x: 100, y: 101 }, 80, cs), plan(b, { x: 100, y: 101 }, 80, cs), 'with a camp');
});

test('home mode: the route ends exactly at the slot beside the Town Center; refused (bad) blocks are avoided until they expire', function (t) {
  var s = setup(), p = plan(s, { x: 150, y: 140 }, 80, [], 10, 'h');
  t.ok(p); t.deep(p[p.length - 1], SLOT);
  var rt = s.X.rtOf({}), blk = Math.floor(132 / 4) * 8192 + Math.floor(128 / 4); rt.bad.set(blk, 1e9);
  s.disc(function (x, y) { return !(x >= 128 && x < 136 && y >= 124 && y < 132); });
  var p2 = plan(s, { x: 120, y: 120 }, 80, [], 10, 'x', rt);
  t.ok(p2); t.no(p2.some(function (q) { return q.x === 134 && q.y === 130; }), 'the refused block is not used');
  rt.bad.set(blk, -1); var p3 = plan(s, { x: 120, y: 120 }, 80, [], 10, 'x', rt); t.ok(p3);
});

test('termination: an unreachable frontier (only beyond water and the map edge) gives null within maxNodes', function (t) {
  var s = setup(); s.disc(function (x, y) { return x >= 0; });   /* everything on the map is discovered */
  var n0 = s.S.stats.plans; t.eq(plan(s, HOME, 1e6), null); t.eq(s.S.stats.plans, n0 + 1);
});

test('the parked party step: never onto water or rock, never further than the radius when exploring, stalls when boxed in', function (t) {
  var s = setup(), c = s.c;
  H.ev(c, 'var __u = { kind: "unit", id: 900, team: 0, type: "hob", x: 147.5, y: 112.5, lx: 147.5, ly: 112.5, dx: 0, dy: 0, sc: { m: "x", r: 80 }, dead: false }; PE_WINDOW.recOf("5,4").units.push(__u);');
  var u = H.ev(c, '__u'), rt = s.X.rtOf(u), wet = [];
  for (var i = 0; i < 20; i++) { var g = { x: u.x, y: u.y }; s.X.partyStep(u, g, 175, 112.5, 0.5, s.st, [], 10, u.sc, rt, HOME); if (water(s, u.x, u.y)) wet.push([u.x, u.y]); }
  t.none(wet, 'steps on water'); t.ok(u.x !== 147.5 || u.y !== 112.5, 'he moved');
  /* radius: at the rim, a step further out is refused (slides along or stalls) */
  H.ev(c, '__u.x = 112.5 + 81; __u.y = 112.5;'); var g2 = { x: u.x, y: u.y }, d0 = Math.hypot(u.x - HOME.x, u.y - HOME.y);
  s.X.partyStep(u, g2, 220, 112.5, 1, s.st, [], 10, u.sc, rt, HOME);
  t.le(Math.hypot(u.x - HOME.x, u.y - HOME.y), d0 + 1e-9, 'never further out past the rim while exploring');
  H.ev(c, '__u.sc.m = "w"'); s.X.partyStep(u, { x: u.x, y: u.y }, 220, 112.5, 1, s.st, [], 10, u.sc, rt, HOME);
  t.gt(Math.hypot(u.x - HOME.x, u.y - HOME.y), d0, 'an ordered long walk may leave the radius');
});

H.run();
