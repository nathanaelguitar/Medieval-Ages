/* village.js: the deterministic settlement map (PE_VILLAGE.generate) on the engine fakes with the real terrain helpers of index.html
   (vnoise, grassPick, dirtPick, clampElev, findResByKind ...). Math.random throws in the context: generate() must use only its seeded generator. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function setup() {
  var c = H.makeContext({ map: 56 });
  H.ev(c, 'var LEVELS = [{ name: "Easy", res: 1, wave: 1 }], LV = LEVELS[0];');
  H.load(c, 'village.js');
  return c;
}
var FP = '(function () { var h = 2166136261; function f(v) { h = Math.imul(h ^ (v | 0), 16777619) >>> 0; } for (var i = 0; i < MAP * MAP; i++) { f(tiles[i]); f(decor[i]); f(waterD[i]); f(elev[i]); f(grid[i]); var s = tileCol[i] || ""; for (var k = 0; k < s.length; k++) f(s.charCodeAt(k)); }' +
  ' resources.forEach(function (r) { f(r.tx); f(r.ty); f(r.amt); f(r.kind.length); }); buildings.forEach(function (b) { f(b.tx); f(b.ty); f(b.team); f(b.type.length); }); units.forEach(function (u) { f(u.x * 2); f(u.y * 2); f(u.team); }); return h; })()';
function gen(c, spec) { c.__spec = spec; H.ev(c, 'PE_VILLAGE.generate(__spec)'); return H.ev(c, FP); }
var SPECS = [
  { id: 'fr-reims', t: 3, p: { forest: 0.3, hills: 0.2 } },
  { id: 'fr-rouen', t: 2, p: { sea: 0.3, sd: [0, 1], river: 2, forest: 0.2 } },
  { id: 'en-london', t: 1, p: { sea: 0.1, sd: [1, 0], river: 2 }, foe: 'fra' },
  { id: 'sc-stirling', t: 3, p: { hills: 0.6, mtn: 0.3, lake: 1 } },
  { id: 'es-burgos', t: 4, p: {} }
];

test('generate() is a pure function of the settlement: the same id twice gives the same map, resources, buildings and units', function (t) {
  var c = setup();
  SPECS.forEach(function (sp) { var a = gen(c, sp), b = gen(c, sp), d = gen(setup(), sp); t.eq(a, b, sp.id + ' twice'); t.eq(a, d, sp.id + ' in a fresh page'); });
});

test('different settlements differ; the same id with another terrain profile differs', function (t) {
  var c = setup(), seen = new Set();
  SPECS.forEach(function (sp) { seen.add(gen(c, sp)); }); t.eq(seen.size, SPECS.length);
  t.ne(gen(c, { id: 'fr-reims', t: 3, p: {} }), gen(c, { id: 'fr-reims', t: 3, p: { sea: 0.5, sd: [-1, 0] } }));
  t.ne(gen(c, { id: 'xx-a', t: 3, p: {} }), gen(c, { id: 'xx-b', t: 3, p: {} }));
});

test('no unseeded randomness: generate() runs with Math.random throwing and leaves it as it found it', function (t) {
  var c = setup(); gen(c, SPECS[1]);
  t.throws(function () { H.ev(c, 'Math.random()'); }, /unseeded/, 'the context\'s Math.random is restored');
  t.eq(H.gameSrc('village.js').replace(/\/\*[\s\S]*?\*\//g, '').indexOf('Math.random()'), -1);
});

test('AoE start whatever the rank: one Town Center, 5 villagers, 350 w / 600 f / 250 g / 100 s, Feudal Age; a rival gets its own TC and villagers', function (t) {
  var c = setup();
  [1, 2, 3, 4].forEach(function (rank) {
    gen(c, { id: 'xx-rank-' + rank, t: rank, p: {} });
    t.eq(H.ev(c, 'buildings.filter(function (b) { return b.team === 0 && b.type === "tc"; }).length'), 1);
    t.eq(H.ev(c, 'units.filter(function (u) { return u.team === 0 && u.type === "vill"; }).length'), 5);
    t.deep(H.ev(c, 'res[0]'), { w: 350, f: 600, g: 250, s: 100 }); t.deep(H.ev(c, 'AGE'), [2, 2]);
    t.eq(H.ev(c, 'units.filter(function (u) { return u.team === 1; }).length'), 0, 'no rival without spec.foe');
  });
  gen(c, SPECS[2]);
  t.eq(H.ev(c, 'buildings.filter(function (b) { return b.team === 1 && b.type === "tc"; }).length'), 1); t.eq(H.ev(c, 'units.filter(function (u) { return u.team === 1; }).length'), 4, 'great city rival: 4 villagers');
  var d = H.ev(c, '(function () { var a = buildings.filter(function (b) { return b.type === "tc"; }); return Math.hypot(a[0].cx - a[1].cx, a[0].cy - a[1].cy); })()'); t.ge(d, 20, 'the two Town Centers are far apart');
});

test('rank scales the land, not the start: the middle gold patch holds round(400 x rich)', function (t) {
  var c = setup(), rich = { 1: 1.6, 2: 1.3, 3: 1.0, 4: 0.8 };
  [1, 2, 3, 4].forEach(function (rank) {
    gen(c, { id: 'xx-gold-' + rank, t: rank, p: {} });
    var amts = H.ev(c, 'resources.filter(function (r) { return r.kind === "gold"; }).map(function (r) { return r.amt; })');
    t.eq(amts.filter(function (a) { return a === Math.round(400 * rich[rank]); }).length, rank === 3 ? 8 : 4, 'rank ' + rank + ' middle gold ' + JSON.stringify(amts)); t.eq(amts.filter(function (a) { return a === 400; }).length, rank === 3 ? 8 : 4, 'the home patch is always 400');
  });
});

test('layout rules: Town Center on dry flat ground; no resource on water or under a building; one resource per tile; the coast lies toward the sea', function (t) {
  var c = setup();
  SPECS.forEach(function (sp) {
    gen(c, sp);
    var bad = H.ev(c, '(function () { var out = []; buildings.forEach(function (b) { for (var j = 0; j < b.size; j++) for (var i = 0; i < b.size; i++) { var k = (b.ty + j) * MAP + b.tx + i; if (tiles[k] >= 2 || elev[k]) out.push(b.type + "@" + (b.tx + i) + "," + (b.ty + j)); } });' +
      ' var seen = {}; resources.forEach(function (r) { var k = r.ty * MAP + r.tx; if (tiles[k] === 2) out.push("res on water " + r.kind); if (!r.animal) { if (seen[k]) out.push("two resources on " + k); seen[k] = 1; }' +
      ' buildings.forEach(function (b) { if (r.tx >= b.tx && r.tx < b.tx + b.size && r.ty >= b.ty && r.ty < b.ty + b.size) out.push("res under " + b.type); }); }); return out; })()');
    t.none(bad, sp.id);
    if (sp.p.sea) {
      var sd = sp.p.sd, side = H.ev(c, '(function () { var a = 0, b = 0; for (var y = 0; y < MAP; y++) for (var x = 0; x < MAP; x++) if (tiles[y * MAP + x] === 2) { var p = (x + 0.5 - 28) * ' + sd[0] + ' + (y + 0.5 - 28) * ' + sd[1] + '; if (p > 0) a++; else b++; } return [a, b]; })()');
      t.gt(side[0], side[1] * 2, sp.id + ': the sea is on the ' + sd + ' side');
    }
  });
});

test('the player\'s age is the roam world\'s: ageFloor never goes below Feudal, generate() keeps the carried age, the foe starts Feudal', function (t) {
  var c = setup(), f = function (k) { c.__k = k; return H.ev(c, 'PE_VILLAGE.ageFloor(__k)'); };
  t.eq(f(undefined), 2); t.eq(f(0), 2); t.eq(f(2), 2); t.eq(f(3), 3); t.eq(f(4), 4);
  gen(c, SPECS[0]); t.deep(H.ev(c, 'AGE'), [2, 2], 'no world: the instance starts Feudal');
  c.__spec = SPECS[0]; var r = H.ev(c, 'PE_ROAM = { carriedAge: function () { return 3; } }; AGE[0] = 1; started = false; var setCivs = function () {}, setPaused = function () {}, refreshPanel = function () {}; PE_VILLAGE.enter(__spec)');
  t.ok(r && r.ok, 'enter() opened ' + JSON.stringify(r));
  t.deep(H.ev(c, 'AGE'), [3, 2], 'a village entered from a Castle Age world keeps it; the foe is Feudal');
});

H.run();
