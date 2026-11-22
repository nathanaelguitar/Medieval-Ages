/* ships.js phase A (docs/SHIPS_GAMEPLAY.md): the pure parts. Slot math (slots = round(4 x sqrt(men)), the table of real ships), the slot cost of a unit (foot 1, mounted 2, siege 3 to 5),
   the loading plan (embark counting, refusal when full), the water A* on a toy grid (never on land, around a spit, no route across a wall, smoothing keeps a margin), the coast rule for the
   Harbor, the land spots for unloading, and a ship's turning helper. The game glue (the Harbor, sailing, boarding, the window shift, save) runs in tests/test_ships_dock.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function load() { var c = H.makeContext({ map: 56 }); H.load(c, 'ships.js'); return H.ev(c, 'PE_SHIPS'); }
/* a toy sea: rows of '.' water and '#' land; water(x, y) reads it */
function grid(rows) { var Hh = rows.length, W = rows[0].length; return { W: W, H: Hh, water: function (x, y) { return rows[y][x] === '.'; } }; }
var DEFS = { swords: {}, archer: {}, knight: { mounted: true }, hob: { mounted: true }, ram: { siege: true, engine: true }, mangonel: { siege: true }, springald: { siege: true }, treb: { siege: true }, cannon: { siege: true }, vill: {} };

test('slots = round(4 x sqrt(real men)): the real-ship table (docs 3.1), 1:1 up to 16 men, hard feel at 200', function (t) {
  var P = load().core;
  t.eq(P.slotsForMen(16), 16); t.eq(P.slotsForMen(1), 4); t.eq(P.slotsForMen(35), 24, 'longboat'); t.eq(P.slotsForMen(100), 40, 'galley'); t.eq(P.slotsForMen(127), 45, 'nef');
  t.eq(P.slotsForMen(72), 34, 'cog'); t.eq(P.slotsForMen(36), 24, 'caravel'); t.eq(P.slotsForMen(215), 59, 'carrack: 59, the table keeps 60'); t.eq(P.slotsForMen(317), 71, 'galleon: 71, the table keeps 70');
  t.eq(P.slotsForMen(200), 57, 'a 200-man nau is about 57 slots, not 200');
  var S = load().SHIPS; t.eq(S.cog.cap, 34); t.eq(S.caravel.cap, 24); t.eq(S.carrack.cap, 60);
  t.eq(S.cog.cost.w, 120, 'the cog is 120 wood'); t.eq(S.cog.hp, 200); t.eq(S.carrack.hp, 600); t.eq(S.cog.atk, 0, 'the cog has no attack'); t.gt(S.caravel.spd, S.cog.spd, 'the caravel is the fast one');
  t.eq(S.cog.minAge, 2); t.eq(S.caravel.minAge, 3); t.eq(S.carrack.minAge, 4); t.eq(load().DOCK.cost.w, 150); t.eq(load().DOCK.t, 35); t.eq(load().DOCK.minAge, 2);
  t.eq(load().ES.Harbor, 'Puerto'); t.eq(load().ES.Cog, 'Coca'); t.eq(load().ES.Caravel, 'Carabela'); t.eq(load().ES.Carrack, 'Carraca');
});

test('slot cost: foot 1, mounted 2, siege 3 to 5 (ram 4, mangonel 3, springald 3, trebuchet 5, cannon 4)', function (t) {
  var P = load().core, c = function (k) { return P.slotCost(k, DEFS); };
  t.eq(c('swords'), 1); t.eq(c('archer'), 1); t.eq(c('vill'), 1); t.eq(c('knight'), 2); t.eq(c('hob'), 2);
  t.eq(c('ram'), 4); t.eq(c('mangonel'), 3); t.eq(c('springald'), 3); t.eq(c('treb'), 5); t.eq(c('cannon'), 4);
  t.eq(P.used(['swords', 'swords', 'knight', 'ram'], DEFS), 8);
});

test('embark counting: 10 soldiers + a horse + a ram into a cog (34): 16 slots; refusal when full; a horse does not fit one slot', function (t) {
  var P = load().core, want = [], i;
  for (i = 0; i < 10; i++) want.push('swords'); want.push('knight'); want.push('ram');
  var plan = P.loadPlan([], want, 34, DEFS); t.eq(plan.take.length, 12); t.eq(plan.refused.length, 0); t.eq(plan.free, 34 - 16);
  var aboard = []; for (i = 0; i < 30; i++) aboard.push('swords');                 /* 30 of 34 used */
  plan = P.loadPlan(aboard, ['ram', 'knight', 'swords', 'swords', 'swords'], 34, DEFS);
  t.deep(plan.take, [0], 'the ram (4) fits exactly into the 4 free slots'); t.deep(plan.refused, [1, 2, 3, 4], 'then the ship is full: the horse and the soldiers stay on the shore');
  var aboard2 = []; for (i = 0; i < 33; i++) aboard2.push('swords');                /* one slot left */
  plan = P.loadPlan(aboard2, ['knight', 'swords', 'swords'], 34, DEFS);
  t.deep(plan.refused, [0, 2], 'the 2-slot horse is refused, the next foot soldier boards, the one after has no room'); t.deep(plan.take, [1]); t.eq(plan.free, 0);
  var full = []; for (i = 0; i < 34; i++) full.push('swords');
  plan = P.loadPlan(full, ['swords'], 34, DEFS); t.eq(plan.take.length, 0); t.eq(plan.refused.length, 1, 'full: refused (the engine toasts "The ship is full")');
  var cargo = P.used(full, DEFS); t.eq(cargo + '/' + 34, '34/34', 'the cargo label');
});

test('unloading counting: the nearest free land tiles around the ship, one tile each, nearest first', function (t) {
  var P = load().core, G = grid(['..........', '..........', '###.......', '###.......']);
  var land = function (x, y) { return !G.water(x, y); };
  var sp = P.landSpots(land, G.W, G.H, 3.5, 1.5, 6, 0);
  t.ok(sp.length >= 6, 'land around'); t.eq(sp[0][1], 2, 'the first spot is on the shore row'); for (var i = 1; i < sp.length; i++) t.ge(sp[i][2], sp[i - 1][2], 'nearest first');
  var few = P.landSpots(land, G.W, G.H, 3.5, 1.5, 6, 4); t.eq(few.length, 4);
  var none = P.landSpots(land, G.W, G.H, 8.5, 0.5, 3, 0); t.eq(none.length, 0, 'out at sea: no spot within 3 tiles (the engine says "Bring the ship within 3 tiles of land")');
});

test('the water route: never on land, around a spit, none across a wall, the goal must be water', function (t) {
  var P = load().core, G = grid([
    '................', '................', '......##........', '......##........', '......##........', '................', '................', '................']);
  var r = P.route(G.water, G.W, G.H, 1, 3, 14, 3); t.ok(r && r.length >= 2, 'a route around the spit');
  var prev = [1.5, 3.5]; r.forEach(function (p) {   /* every sample on the legs is water */
    for (var k = 0; k <= 20; k++) { var x = prev[0] + (p[0] - prev[0]) * k / 20, y = prev[1] + (p[1] - prev[1]) * k / 20; t.ok(G.water(Math.floor(x), Math.floor(y)), 'on water at ' + x.toFixed(1) + ',' + y.toFixed(1)); } prev = p; });
  t.deep(r[r.length - 1], [14.5, 3.5]);
  t.deep(P.route(G.water, G.W, G.H, 1, 1, 1, 1), [], 'already there');
  t.eq(P.route(G.water, G.W, G.H, 1, 3, 7, 3), null, 'a land goal: no route');
  var wall = grid(['....#....', '....#....', '....#....', '....#....']);
  t.eq(P.route(wall.water, wall.W, wall.H, 1, 1, 7, 1), null, 'no route across a wall');
  var straight = P.route(G.water, G.W, G.H, 1, 7, 14, 7); t.eq(straight.length, 1, 'open water: one leg');
  var pond = grid(['####', '#..#', '#..#', '####']); t.ok(P.route(pond.water, pond.W, pond.H, 1, 1, 2, 2), 'a pond is sailable');
});

test('smoothing keeps a hull-width margin of water (no leg scrapes a corner)', function (t) {
  var P = load().core, G = grid(['..........', '..........', '.....#....', '..........', '..........']);
  var r = P.route(G.water, G.W, G.H, 1, 2, 8, 2);
  var prev = [1.5, 2.5]; r.forEach(function (p) {
    var dx = p[0] - prev[0], dy = p[1] - prev[1], d = Math.hypot(dx, dy), nx = -dy / d * 0.42, ny = dx / d * 0.42;
    for (var k = 0; k <= 30; k++) { var x = prev[0] + dx * k / 30, y = prev[1] + dy * k / 30; t.ok(G.water(Math.floor(x + nx), Math.floor(y + ny)) && G.water(Math.floor(x - nx), Math.floor(y - ny)), 'margin at ' + x.toFixed(2) + ',' + y.toFixed(2)); } prev = p; });
});

test('nearestWater: a land point sails to the nearest water (the ship stops at the shore); open water is preferred', function (t) {
  var P = load().core, G = grid(['####....', '####....', '####....', '####....']);
  t.deep(P.nearestWater(G.water, G.W, G.H, 1, 1, 8, false), [4, 1], 'from inland the first water tile');
  t.deep(P.nearestWater(G.water, G.W, G.H, 5, 1, 8, false), [5, 1], 'a water point is itself');
  var G2 = grid(['#.##....', '#.##....', '#.##....', '#.##....']);
  var o = P.nearestWater(G2.water, G2.W, G2.H, 0, 1, 8, true); t.ok(o[0] >= 5, 'the 1-wide inlet is not open water: the open sea is chosen');
  t.deep(P.nearestWater(G2.water, G2.W, G2.H, 0, 1, 8, false), [1, 1], 'without the open-water preference the inlet is the nearest');
  t.eq(P.nearestWater(G.water, G.W, G.H, 1, 1, 1, false), null, 'nothing within the radius');
});

test('the Harbor is a DOCK on the water: all water, one edge touching land, water beside it for the ships; never on land, in open water or in a closed pond', function (t) {
  var P = load().core, G = grid(['#########', '#........', '#........', '#........', '#........', '#........']);
  var ok = function (x, y, s) { return P.dockOk(G.water, function (a, b) { return !G.water(a, b); }, G.W, G.H, x, y, s); };
  t.eq(ok(1, 1, 3), true, 'on the water against the western shore'); t.eq(ok(1, 3, 3), true, 'the footprint may touch the map edge');
  t.eq(ok(4, 2, 3), false, 'open water that touches no land: refused'); t.eq(ok(0, 1, 3), false, 'a footprint on land: refused'); t.eq(ok(1, 0, 3), false, 'a footprint partly on land: refused');
  var pond = grid(['#####', '#...#', '#...#', '#...#', '#####']);
  t.eq(P.dockOk(pond.water, function (a, b) { return !pond.water(a, b); }, pond.W, pond.H, 1, 1, 3), false, 'no water beside it for a ship to leave by: refused');
  var bay = grid(['#####', '#....', '#....', '#....', '#....']); t.eq(P.dockOk(bay.water, function (a, b) { return !bay.water(a, b); }, bay.W, bay.H, 1, 1, 3), true, 'a bay');
});

test('turning helper and boarding reach', function (t) {
  var P = load().core;
  t.near(P.angDiff(0.1, 6.2), -0.1832, 0.01, 'wraps the short way'); t.near(P.angDiff(3.0, -3.0), 0.2832, 0.01); t.near(P.angDiff(1, 1), 0, 1e-9);
  t.gt(P.reach(8.5), P.reach(6), 'a bigger hull reaches further'); t.ge(P.reach(6.6), 2.5);
});
H.run();
