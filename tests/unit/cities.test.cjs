/* cities.js: the city layout generator (PE_CITY.layout) on synthetic terrain probes. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

var C = H.hostScript('cities.js').PE_CITY;   /* pure: no engine globals */
var G = 4096;
function flat() { return function () { return 1; }; }
/* water beyond `d` tiles from (cx, cy) in direction dir ('N' 'S' 'E' 'W') */
function waterSide(cx, cy, dir, d) {
  return function (x, y) {
    var dx = x - cx, dy = y - cy;
    if (dir === 'S' && dy > d) return 0; if (dir === 'N' && dy < -d) return 0; if (dir === 'E' && dx > d) return 0; if (dir === 'W' && dx < -d) return 0;
    return 1;
  };
}
function lay(id, t, cx, cy, probe, taken) { return C.layout({ id: id, t: t, gx: cx, gy: cy, G: G }, probe || flat(), taken || null); }
var CACHE = {};   /* the flat-land layouts at (1000, 1000), computed once */
function flatLay(id, t) { var k = id + '/' + t; return CACHE[k] || (CACHE[k] = lay(id, t, 1000, 1000)); }
function cells(p) { var l = []; for (var b = 0; b < p.size; b++) for (var a = 0; a < p.size; a++) l.push((p.x + a) + ',' + (p.y + b)); return l; }
var IDS = []; for (var i = 0; i < 24; i++) IDS.push('xx-town-' + i);
IDS.push('fr-paris', 'en-london', 'sc-stirling', 'es-burgos', 'fr-tours', 'en-winchester');

test('fortified layouts (site.fort): fort 0 / 1 / unset are the old layout; counts of walls, gates, towers and keep by level; a promoted village gets a small ring', function (t) {
  var cnt = function (l) { var c = { wall: 0, gate: 0, tower: 0, keep: 0 }; l.parts.forEach(function (q) { if (c[q.role] !== undefined) c[q.role]++; }); return c; };
  var mk = function (id, rk, fort) { return C.layout({ id: id, t: rk, gx: 1000, gy: 1000, G: G, fort: fort }, flat(), null); };
  t.eq(JSON.stringify(mk('u1', 3, 0).parts), JSON.stringify(lay('u1', 3, 1000, 1000).parts)); t.eq(JSON.stringify(mk('u1', 3, 1).parts), JSON.stringify(lay('u1', 3, 1000, 1000).parts)); t.eq(JSON.stringify(mk('u2', 4, undefined).parts), JSON.stringify(lay('u2', 4, 1000, 1000).parts));
  var f2 = cnt(mk('u3', 3, 2)), f3 = cnt(mk('u4', 2, 3)), f4 = cnt(mk('u5', 1, 4)), v = mk('u6', 4, 2);
  t.eq(f2.gate, 1); t.eq(f2.tower, 2); t.eq(f2.keep, 0); t.ge(f2.wall, 40); t.eq(f3.gate, 2); t.eq(f3.tower, 8); t.eq(f3.keep, 1); t.eq(f4.gate, 4); t.eq(f4.tower, 12); t.eq(f4.keep, 1);
  t.eq(v.r, 6); t.eq(cnt(v).gate, 1); t.eq(v.fort, 2); t.eq(mk('u3', 3, 2).fort, 2); t.eq(mk('u3', 3, 0).fort, 0);
  t.eq(JSON.stringify(mk('u3', 3, 3).parts), JSON.stringify(mk('u3', 3, 3).parts), 'deterministic');
  [2, 3, 4].forEach(function (fl) { t.le(C.extent(fl === 4 ? 1 : fl === 3 ? 2 : 3), 26); });
});

test('rank table: hamlet has no wall, town 1 gate (N), city 2 (NS), great city 4 (NSEW); extent covers walls plus suburbs', function (t) {
  t.eq(C.RANKS[4].r, 0); t.eq(C.RANKS[3].gates, 'N'); t.eq(C.RANKS[2].gates, 'NS'); t.eq(C.RANKS[1].gates, 'NSEW');
  t.eq(C.rankOf(99), C.RANKS[4], 'unknown rank is a hamlet'); t.eq(C.rankOf(undefined), C.RANKS[4]);
  [1, 2, 3, 4].forEach(function (r) { t.le(C.extent(r), 26, 'window.js buckets a site 26 tiles wide: extent ' + r); });
});

test('every rank, 30 ids: parts never overlap, sit on free flat ground, stay inside the extent; ext bounds them', function (t) {
  var overlaps = [], offGround = [], outside = [], extBad = [], n = 0;
  [1, 2, 3, 4].forEach(function (rank) {
    IDS.forEach(function (id) {
      var cx = 1000, cy = 1000, c = flatLay(id, rank), seen = new Map(), E = C.extent(rank);
      c.parts.forEach(function (p) {
        n++;
        cells(p).forEach(function (k) { if (seen.has(k)) overlaps.push(id + ' ' + k); seen.set(k, p); var xy = k.split(',').map(Number);
          if (Math.abs(xy[0] - cx) > E || Math.abs(xy[1] - cy) > E) outside.push(id + ' r' + rank + ' ' + k);
          if (Math.abs(xy[0] - cx) > c.ext - 1 || Math.abs(xy[1] - cy) > c.ext - 1) extBad.push(id + ' ' + k); });
      });
    });
  });
  t.gt(n, 1000, 'parts generated'); t.none(overlaps, 'overlapping parts'); t.none(outside, 'parts outside PE_CITY.extent'); t.none(extBad, 'parts outside layout.ext');
  /* a rough probe: rock patches (2) and water (0): no part on anything but 1 */
  var probe = function (x, y) { var h = ((x * 73856093) ^ (y * 19349663)) >>> 0; return h % 11 === 0 ? 2 : h % 17 === 0 ? 0 : 1; };
  [1, 2, 3, 4].forEach(function (rank) { IDS.slice(0, 6).forEach(function (id) { lay(id, rank, 500, 700, probe).parts.forEach(function (p) { cells(p).forEach(function (k) { var xy = k.split(',').map(Number); if (probe(xy[0], xy[1]) !== 1) offGround.push(id + ' ' + k); }); }); }); });
  t.none(offGround, 'parts on water or rock');
});

test('taken ground (a more important neighbour) is never built on', function (t) {
  var taken = new Set(), bad = [];
  for (var y = 980; y < 1020; y++) for (var x = 1000; x < 1020; x++) taken.add(y * G + x);   /* the east half is claimed */
  [1, 2, 3, 4].forEach(function (rank) { IDS.slice(0, 5).forEach(function (id) { lay(id, rank, 1000, 1000, flat(), taken).parts.forEach(function (p) { cells(p).forEach(function (k) { var xy = k.split(',').map(Number); if (taken.has(xy[1] * G + xy[0])) bad.push(id + ' ' + k); }); }); }); });
  t.none(bad, 'parts on taken ground');
});

test('deterministic by site id: same id = same layout, translation moves it rigidly, different ids differ', function (t) {
  var differ = 0, total = 0;
  [1, 2, 3, 4].forEach(function (rank) {
    IDS.slice(0, 8).forEach(function (id) {
      var a = flatLay(id, rank), b = lay(id, rank, 1000, 1000), c = lay(id, rank, 1037, 963);
      t.deep(a, b, 'same id twice ' + id);
      t.deep(c.parts.map(function (p) { return [p.type, p.x - 37, p.y + 37, p.size, p.role, p.axis || null]; }), a.parts.map(function (p) { return [p.type, p.x, p.y, p.size, p.role, p.axis || null]; }), 'rigid translation ' + id);
    });
    for (var i = 1; i < IDS.length; i++) { total++; if (JSON.stringify(flatLay(IDS[i], rank).parts) !== JSON.stringify(flatLay(IDS[0], rank).parts)) differ++; }
  });
  t.ge(differ / total, 0.9, 'different ids give different cities (' + differ + '/' + total + ')');
});

/* walls: BFS over the tiles of the extent box. blocked = a part cell (houses, walls, towers ...); gates are open or closed by `gatesOpen` */
function escapes(c, cx, cy, ext, gatesOpen) {
  var occ = new Map(); c.parts.forEach(function (p) { cells(p).forEach(function (k) { occ.set(k, p); }); });
  var seen = new Set([cx + ',' + cy]), q = [[cx, cy]], out = false, gatesHit = new Set();
  while (q.length) {
    var cur = q.shift();
    [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) {
      var x = cur[0] + d[0], y = cur[1] + d[1], k = x + ',' + y; if (seen.has(k)) return;
      if (Math.abs(x - cx) > ext || Math.abs(y - cy) > ext) { out = true; return; }
      var p = occ.get(k); if (p && p.type === 'gate') gatesHit.add(k);
      if (p && !(p.type === 'gate' && gatesOpen)) return;
      seen.add(k); q.push([x, y]);
    });
  }
  return { out: out, gates: gatesHit };
}
test('walls are closed except at the gates, and every gate is reachable from the market and from outside (flat land, no water)', function (t) {
  [1, 2, 3].forEach(function (rank) {
    IDS.forEach(function (id) {
      var cx = 1000, cy = 1000, c = flatLay(id, rank), R = C.RANKS[rank].r, gates = c.parts.filter(function (p) { return p.type === 'gate'; });
      t.eq(gates.length, C.RANKS[rank].gates.length, 'gate count ' + id + ' rank ' + rank);
      /* the ring: every tile of the square at distance R is a wall, gate or tower */
      var occ = new Map(); c.parts.forEach(function (p) { cells(p).forEach(function (k) { occ.set(k, p.type); }); });
      var holes = [];
      for (var i = -R; i <= R; i++) [[i, -R], [i, R], [-R, i], [R, i]].forEach(function (v) { var ty = occ.get((cx + v[0]) + ',' + (cy + v[1])); if (ty !== 'stonewall' && ty !== 'gate' && ty !== 'tower') holes.push(v.join(',')); });
      t.none(holes, 'holes in the wall ring ' + id + ' rank ' + rank);
      t.eq(escapes(c, cx, cy, C.extent(rank) + 2, false).out, false, 'closed gates seal the town ' + id);
      var open = escapes(c, cx, cy, C.extent(rank) + 2, true);
      t.eq(open.out, true, 'open gates lead out ' + id);
      t.eq(open.gates.size, gates.length, 'every gate reachable from the market ' + id);
    });
  });
});

test('a hamlet has no wall, no gate, no tower, no keep', function (t) {
  IDS.forEach(function (id) { var c = flatLay(id, 4); t.eq(c.parts.filter(function (p) { return /stonewall|gate|tower|castle/.test(p.type); }).length, 0, id); t.eq(c.r, 0); });
});

/* rotation to water: the quay (wood yards, the quay market) and the wall-less side face the real water, for every compass side and both mirror states */
var SIDES = { S: [0, 1], N: [0, -1], E: [1, 0], W: [-1, 0] };
function quayFacing(c, cx, cy, dir) {
  var v = SIDES[dir], q = c.parts.filter(function (p) { return p.role === 'quay'; }), good = 0;
  q.forEach(function (p) { var mx = p.x + p.size / 2 - cx, my = p.y + p.size / 2 - cy; if (mx * v[0] + my * v[1] > 0) good++; });
  return { n: q.length, good: good };
}
test('water detection: the reported water vector and the rotation k point at the water side (N/E/S/W)', function (t) {
  ['S', 'N', 'E', 'W'].forEach(function (dir) {
    IDS.slice(0, 12).forEach(function (id) {
      var c = lay(id, 2, 1000, 1000, waterSide(1000, 1000, dir, 14));
      t.ok(c.water, 'water found ' + dir);
      t.gt(c.water[0] * SIDES[dir][0] + c.water[1] * SIDES[dir][1], 3, 'water vector points ' + dir + ' ' + id);
      t.eq(c.k, { S: 0, W: 1, N: 2, E: 3 }[dir], 'k for ' + dir);
    });
  });
});
test('quay faces the water when the sea is north or south (any mirror)', function (t) {
  ['S', 'N'].forEach(function (dir) {
    IDS.forEach(function (id) { var c = lay(id, 2, 1000, 1000, waterSide(1000, 1000, dir, 14)), f = quayFacing(c, 1000, 1000, dir); t.gt(f.n, 0, 'quay parts ' + id); t.eq(f.good, f.n, 'quay toward ' + dir + ' ' + id); });
  });
});
/* F2: xf() rotates the virtual layout a quarter turn and THEN mirrors x; for a city whose water is east or west the mirror flips the quay
   (and the wall-less side) to the landward side whenever hash2(sid, 6, 1) < 0.5 (about half the ids). docs/UNIT_TEST_FINDINGS.md F2. */
test('quay faces the water when the sea is east or west (any mirror)', function (t) {
  var wrong = [];
  ['E', 'W'].forEach(function (dir) {
    IDS.forEach(function (id) { var c = lay(id, 2, 1000, 1000, waterSide(1000, 1000, dir, 14)), f = quayFacing(c, 1000, 1000, dir); if (f.good !== f.n) wrong.push(dir + ' ' + id + ' (' + f.good + '/' + f.n + ' toward the water)'); });
  });
  t.none(wrong, 'cities with the quay on the landward side');
});
test('the wall-less (quay) side of an east/west harbour faces the water', function (t) {
  var wrong = [];
  ['E', 'W'].forEach(function (dir) {
    IDS.forEach(function (id) {
      var c = lay(id, 2, 1000, 1000, waterSide(1000, 1000, dir, 14)), v = SIDES[dir], R = c.r, occ = new Set();
      c.parts.forEach(function (p) { if (p.type === 'stonewall' || p.type === 'tower' || p.type === 'gate') cells(p).forEach(function (k) { occ.add(k); }); });
      var openTiles = 0; for (var i = -R + 2; i <= R - 2; i++) if (!occ.has((1000 + v[0] * R + (v[0] ? 0 : i)) + ',' + (1000 + v[1] * R + (v[1] ? 0 : i)))) openTiles++;
      if (openTiles < R) wrong.push(dir + ' ' + id);
    });
  });
  t.none(wrong, 'walled water side');
});

test('inland cities rotate by the hash: all four orientations occur, and mirror both ways', function (t) {
  var ks = new Set(), dirs = new Set();
  IDS.forEach(function (id) { var c = flatLay(id, 1); ks.add(c.k); dirs.add(c.dir.join(',')); t.eq(c.water, null, 'no water ' + id); });
  t.eq(ks.size, 4, 'k values ' + Array.from(ks)); t.ge(dirs.size, 2, 'free-side directions');
});

test('a small pond beside a town is not a harbour: no quay', function (t) {
  var c = lay('xx-pond', 3, 1000, 1000, function (x, y) { return (x - 1003) * (x - 1003) + (y - 1003) * (y - 1003) < 2 ? 0 : 1; });
  t.eq(c.water, null, 'a tiny pond is not a harbour'); t.eq(c.parts.filter(function (p) { return p.role === 'quay'; }).length, 0);
});

test('wall axis: a north/south wall runs along x, an east/west wall along y, swapped by an odd quarter turn', function (t) {
  var bad = [];
  IDS.forEach(function (id) {
    var c = flatLay(id, 1);
    c.parts.forEach(function (p) {
      if (p.type !== 'stonewall' && p.type !== 'gate') return;
      var ns = Math.abs(p.y - 1000) === 14 && Math.abs(p.x - 1000) < 14, ew = Math.abs(p.x - 1000) === 14 && Math.abs(p.y - 1000) < 14;
      if (ns && p.axis !== 'x') bad.push(id + ' ' + p.x + ',' + p.y + ' ' + p.axis); if (ew && p.axis !== 'y') bad.push(id + ' ' + p.x + ',' + p.y + ' ' + p.axis);
    });
  });
  t.none(bad, 'wall axes');
});

H.run();
