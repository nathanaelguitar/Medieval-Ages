/* window.js: the global tile map, chunk generation, resources, settlement sites, the window shift and the dormant store, on the baked world.
   A 224 x 224 tile map (8 x 8 chunks of 28) centred on Rouen: sea, the Seine, a city with a port, towns around. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

var G = 224, F = 4, WIN = 56, CH = 28, NC = 8;
var world = null, home = null;
function freshCtx(withEnc) {
  var c = H.makeContext({ map: WIN });
  H.load(c, 'cities.js'); H.load(c, 'window.js');
  if (withEnc) { H.load(c, 'encounters.js'); H.load(c, 'roamenc.js'); }
  return c;
}
function inst(c, o) { c.__w = world; c.__o = Object.assign({ G: G, F: F, win: WIN, cx: home.x + 0.5, cy: home.y + 0.5 }, o || {}); return H.ev(c, 'PE_WINDOW.create(__w, __o)'); }
function layerBytes(st, cx, cy) { var out = []; ['T', 'E', 'FD', 'WD', 'CI', 'DC', 'FL'].forEach(function (L) { for (var y = cy * CH; y < cy * CH + CH; y++) for (var x = cx * CH; x < cx * CH + CH; x++) out.push(st[L][y * st.G + x]); }); return out; }
async function setup() { if (!world) { world = await H.bakedWorld(); home = world.nodes.filter(function (n) { return n.id === 'fr-rouen'; })[0]; } }

test('helpers: hash2 in [0,1), value noise in [0,1], deterministic; memory is 7 bytes a tile', async function (t) {
  await setup(); var c = freshCtx(), PW = H.ev(c, 'PE_WINDOW'), lo = 1, hi = 0, vlo = 1, vhi = 0;
  for (var i = -200; i < 200; i += 3) for (var j = -50; j < 50; j += 7) { var h = PW.hash2(i, j, 17), v = PW.vn(i * 0.13, j * 0.11, 5); lo = Math.min(lo, h); hi = Math.max(hi, h); vlo = Math.min(vlo, v); vhi = Math.max(vhi, v); }
  t.ge(lo, 0); t.lt(hi, 1); t.ge(vlo, 0); t.le(vhi, 1); t.eq(PW.hash2(3, 4, 5), PW.hash2(3, 4, 5)); t.ne(PW.hash2(3, 4, 5), PW.hash2(4, 3, 5));
  var st = inst(c); t.eq(st.NC, NC); t.eq(st.CH, CH); t.deep(PW.memory(st), { G: G, bytesPerTile: 7, bytes: G * G * 7, mb: +(G * G * 7 / 1048576).toFixed(2) });
  t.eq(PW.winChunks(st, 0, 0).length, 4, 'a window is 2 x 2 chunks'); t.deep(PW.winChunks(st, 28, 56), [[1, 2], [2, 2], [1, 3], [2, 3]]);
});

function code(file) { return H.gameSrc(file).replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, ''); }
test('no Math.random in the generators; the hash and the value noise are integer-only (no Math.sin)', function (t) {
  ['window.js', 'cities.js', 'endless.js', 'home.js', 'scout.js', 'roamenc.js', 'encounters.js', 'village.js'].forEach(function (f) { t.eq(code(f).indexOf('Math.random()'), -1, f + ' calls Math.random'); });
  var w = code('window.js'), hv = w.slice(w.indexOf('function hash2'), w.indexOf('function mulberry'));
  t.gt(hv.length, 100); t.eq(hv.indexOf('Math.sin'), -1, 'hash2 / vn use no trigonometry');
});

test('chunk generation is deterministic: the same chunk on two fresh instances gives the same bytes and checksum, in any generation order', async function (t) {
  await setup();
  var cA = freshCtx(), cB = freshCtx(), A = inst(cA), B = inst(cB), PA = H.ev(cA, 'PE_WINDOW'), PB = H.ev(cB, 'PE_WINDOW');
  /* A: row-major over every chunk; B: reverse order. Then compare every chunk */
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) PA.ensure(A, cx, cy);
  for (cy = NC - 1; cy >= 0; cy--) for (cx = NC - 1; cx >= 0; cx--) PB.ensure(B, cx, cy);
  var diff = [];
  for (cy = 0; cy < NC; cy++) for (cx = 0; cx < NC; cx++) if (PA.chunkSum(A, cx, cy) !== PB.chunkSum(B, cx, cy)) diff.push(cx + ',' + cy);
  t.none(diff, 'chunks that differ with the generation order');
  t.deep(layerBytes(A, 3, 4), layerBytes(B, 3, 4), 'raw bytes of chunk 3,4');
  /* a third instance builds ONE chunk alone: same as when its neighbours were built first */
  var cC = freshCtx(), Cc = inst(cC), PC = H.ev(cC, 'PE_WINDOW');
  t.eq(PC.chunkSum(Cc, 5, 2), PA.chunkSum(A, 5, 2), 'a lone chunk equals the same chunk among neighbours'); t.eq(Cc.nBuilt, 1, 'only that chunk was generated');
  t.eq(PA.chunkSum(A, 5, 2), PA.chunkSum(A, 5, 2), 'checksum is stable'); t.eq(A.nBuilt, NC * NC);
});

test('different chunks differ; a different seed changes resources but not terrain (terrain is a function of the world only)', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), sums = new Set();
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) sums.add(PW.chunkSum(st, cx, cy));
  t.eq(sums.size, NC * NC, 'all 64 chunk checksums distinct');
  /* the seed moves the river fords (hash2(river, 77, seed)), nothing else in the terrain: every tile that differs is within 2 tiles of a river */
  var c2 = freshCtx(), st2 = inst(c2, { seed: 99 }), P2 = H.ev(c2, 'PE_WINDOW'), far = [], nd = 0;
  for (cy = 0; cy < NC; cy++) for (cx = 0; cx < NC; cx++) P2.ensure(st2, cx, cy);
  for (var y = 0; y < G; y++) for (var x = 0; x < G; x++) {
    var q = y * G + x; if (st.T[q] === st2.T[q] && st.E[q] === st2.E[q] && st.FD[q] === st2.FD[q] && st.FL[q] === st2.FL[q]) continue; nd++;
    var near = false; for (var j = -2; j <= 2 && !near; j++) for (var i = -2; i <= 2; i++) { var r = q + j * G + i; if (r >= 0 && r < G * G && ((st.FL[r] & 1) || (st2.FL[r] & 1))) { near = true; break; } }
    for (var si = 0; si < st.sites.length && !near; si++) { var sx = Math.abs(x - st.sites[si].gx), sy = Math.abs(y - st.sites[si].gy); if (Math.min(sx, sy) <= 3 && Math.max(sx, sy) <= 20) near = true; }   /* the town bridges depend on where the fords fall */
    if (!near) far.push(x + ',' + y);
  }
  t.gt(nd, 0, 'the fords moved'); t.none(far, 'seed-dependent terrain away from the rivers');
  var r1 = PW.resSum(PW.chunkRes(st, 4, 4)), r2 = P2.resSum(P2.chunkRes(st2, 4, 4)); t.ne(r1, r2, 'resources depend on the seed');
});

test('neighbours agree on shared edges: land beside water across a chunk border is a flat bare shore on both sides', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), bad = [], pairs = 0;
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) PW.ensure(st, cx, cy);
  function chk(x, y, x2, y2) {
    var a = y * G + x, b = y2 * G + x2; pairs++;
    [[a, b], [b, a]].forEach(function (p) { if (st.T[p[0]] !== 2 && !(st.FL[p[0]] & 4) && st.T[p[1]] === 2 && (st.E[p[0]] !== 0 || st.FD[p[0]] !== 0 || (st.T[p[0]] !== 3 && st.T[p[0]] !== 1))) bad.push([x, y, x2, y2].join(',')); });
  }
  for (var k = 1; k < NC; k++) for (var i = 0; i < G; i++) { chk(k * CH - 1, i, k * CH, i); chk(i, k * CH - 1, i, k * CH); }
  t.gt(pairs, 3000); t.none(bad, 'border tiles that break the shore rule');
  /* the shore rule inside chunks too (the margin is what makes the border case work) */
  var inner = [];
  for (var y = 1; y < G - 1; y++) for (var x = 1; x < G - 1; x++) { var q = y * G + x; if (st.T[q] === 2 || (st.FL[q] & 4) || st.T[q] === undefined) continue; if ((st.T[q - 1] === 2 || st.T[q + 1] === 2 || st.T[q - G] === 2 || st.T[q + G] === 2) && st.E[q] !== 0) inner.push(x + ',' + y); }
  t.none(inner, 'raised tiles beside water');
});

test('layer invariants: water has no elevation/forest/decor, rivers are water with the river flag, rock is impassable dirt, elevation 0..2', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), bad = [], nRiver = 0, nWater = 0, nRock = 0, nHill = 0;
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) PW.ensure(st, cx, cy);
  for (var i = 0; i < G * G; i++) {
    var T = st.T[i], E = st.E[i], fl = st.FL[i];
    if (T > 3 || E > 2 || st.CI[i] > 6 || st.DC[i] > 6) bad.push('range ' + i);
    if (T === 2) { nWater++; if (E || st.FD[i] || st.DC[i] || st.CI[i]) bad.push('water ' + i); if (fl & 1) { nRiver++; if (st.WD[i] !== 215) bad.push('river depth ' + i); } else if (st.WD[i] < 60) bad.push('sea depth ' + i); }
    else { if (fl & 1) bad.push('river flag on land ' + i); if (st.WD[i]) bad.push('depth on land ' + i); }
    if (fl & 4) { nRock++; if (T !== 1) bad.push('rock not dirt ' + i); }
    if (E) nHill++;
  }
  t.none(bad, 'layer violations'); t.gt(nWater, 1000, 'sea present'); t.gt(nRiver, 50, 'the Seine is stamped');   /* Normandy is flat: hills and rock are checked on the hill fixture below */
});

test('settlement sites: flagged (FL & 2), never rock or a slope, one flag per site; the sea never covers a site', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), bad = [], flags = 0;
  t.gt(st.sites.length, 8, 'sites inside the map');
  st.sites.forEach(function (s) { PW.ensure(st, Math.floor(s.gx / CH), Math.floor(s.gy / CH)); var q = s.gy * G + s.gx; if (!(st.FL[q] & 2) || (st.FL[q] & 4) || st.E[q] !== 0 || (st.T[q] === 2 && !(st.FL[q] & 1))) bad.push(s.id + ' T' + st.T[q] + ' E' + st.E[q] + ' FL' + st.FL[q]); });
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) PW.ensure(st, cx, cy);
  for (var i = 0; i < G * G; i++) if (st.FL[i] & 2) flags++;
  t.none(bad, 'sites on water, rock or a slope'); t.eq(flags, st.sites.length, 'site flags');
  var rouen = st.sites.filter(function (s) { return s.id === 'fr-rouen'; })[0];
  t.ok(rouen, 'the start site is on the map'); t.le(Math.abs(rouen.gx - G / 2), 4); t.le(Math.abs(rouen.gy - G / 2), 4);
});

/* F3: a river polyline is stamped straight over the site tile of a river city (Paris, Rouen, Abbeville here): the settlement flag sits on water. */
test('every settlement site tile is dry land (no river stamped over the town itself)', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), wet = [];
  st.sites.forEach(function (s) { PW.ensure(st, Math.floor(s.gx / CH), Math.floor(s.gy / CH)); if (st.T[s.gy * G + s.gx] === 2) wet.push(s.id); });
  t.none(wet, 'sites on a river tile');
});

/* F13: a river never splits a walled town: the centre and every gate are dry, and every gate is reachable from the centre over walkable ground (the bridge / ford on the cross streets). */
test('river towns: centre and gates on land, every gate reachable from the centre over walkable ground', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), wetC = [], noPath = [], walled = 0;
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) PW.ensure(st, cx, cy);
  function ok(q) { return st.T[q] !== 2 && !(st.FL[q] & 4); }
  st.sites.forEach(function (s) {
    var ci = PW.cityOf(st, s), q0 = s.gy * G + s.gx; if (!ok(q0)) wetC.push(s.id + ' centre');
    var gates = ci.parts.filter(function (p) { return p.role === 'gate'; }); if (!gates.length) return; walled++;
    var seen = new Set([q0]), qu = [q0], R = ci.r + 6;
    for (var h = 0; h < qu.length; h++) { var i = qu[h], x = i % G, y = (i - x) / G;
      [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) { var X = x + d[0], Y = y + d[1]; if (Math.abs(X - s.gx) > R || Math.abs(Y - s.gy) > R) return; var j = Y * G + X;
        if (!seen.has(j) && ok(j)) { seen.add(j); qu.push(j); } }); }
    gates.forEach(function (g) { var q = g.y * G + g.x; if (!ok(q)) wetC.push(s.id + ' gate'); else if (!seen.has(q)) noPath.push(s.id + ' gate ' + g.x + ',' + g.y); });
  });
  t.none(wetC, 'town centres or gates on water'); t.none(noPath, 'gates not reachable from the centre'); t.gt(walled, 3, 'walled towns checked');
  var paris = st.sites.filter(function (s) { return s.id === 'fr-paris'; })[0]; if (paris) t.eq(st.T[paris.gy * G + paris.gx] !== 2, true, 'Paris centre is land');
});

test('cities on the global map: parts on land, never overlapping another city, never in water; the scenery mask covers them', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), owner = new Map(), clash = [], wet = [], n = 0;
  st.sites.forEach(function (s) {
    var ci = PW.cityOf(st, s);
    ci.parts.forEach(function (p) { n++; for (var b = 0; b < p.size; b++) for (var a = 0; a < p.size; a++) { var k = (p.y + b) * G + p.x + a; if (owner.has(k) && owner.get(k) !== s.idx) clash.push(s.id + ' ' + k); owner.set(k, s.idx); if (st.T[k] === 2 || (st.FL[k] & 4) || st.E[k] !== 0) wet.push(s.id + ' ' + p.type + ' ' + k); } });
  });
  t.gt(n, 300, 'city parts'); t.none(clash, 'parts of two cities on one tile'); t.none(wet, 'city parts on water, rock or slopes');
  t.eq(PW.cityOf(st, st.sites[0]), PW.cityOf(st, st.sites[0]), 'cityOf is cached');
});

test('resources: never on water, river, sand, rock, a city part or next to a site (a fish shoal is the one water resource); inside their chunk; no tile twice; deterministic', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), bad = [], dup = [], all = 0, onHill = 0, kinds = {}, fish = 0, fishDry = [], fishRiver = [];
  var mask = new Set(); st.sites.forEach(function (s) { PW.cityOf(st, s).mask.forEach(function (k) { mask.add(k); }); });
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) {
    var l = PW.chunkRes(st, cx, cy), seen = new Set();
    l.forEach(function (d) {
      all++; kinds[d.kind] = (kinds[d.kind] || 0) + 1; var q = d.y * G + d.x, key = d.x + ',' + d.y;
      if (seen.has(key)) dup.push(key); seen.add(key);
      if (d.kind === 'fish') { fish++; if (st.T[q] !== 2) fishDry.push(key + ' T' + st.T[q]); if (st.FL[q] & 1) fishRiver.push(key); }   /* a shoal lives ON sea/lake water (queue item 34), never on a river tile */
      else if (st.T[q] >= 2 || (st.FL[q] & 1) || (st.FL[q] & 4)) bad.push(d.kind + ' on T' + st.T[q] + ' FL' + st.FL[q] + ' ' + key);
      if (d.x < cx * CH + 1 || d.y < cy * CH + 1 || d.x >= cx * CH + CH - 1 || d.y >= cy * CH + CH - 1) bad.push('outside chunk ' + key);
      if (mask.has(q)) bad.push('on a city ' + key);
      st.sites.forEach(function (s) { if (Math.abs(s.gx - d.x) <= 2 && Math.abs(s.gy - d.y) <= 2) bad.push('next to site ' + s.id + ' ' + key); });
      if (st.E[q]) onHill++;
      if (!(d.amt > 0) || d.x !== Math.floor(d.x)) bad.push('bad amount or tile ' + key);
    });
    t.eq(PW.resSum(PW.chunkRes(st, cx, cy)), PW.resSum(l), 'chunkRes twice ' + cx + ',' + cy);
  }
  t.gt(all, 500, 'resources placed'); t.none(dup, 'duplicate tiles'); t.none(bad, 'misplaced resources');
  t.gt(fish, 0, 'fish shoals present'); t.none(fishDry, 'shoals on dry land'); t.none(fishRiver, 'shoals on a river');
  ['tree', 'gold', 'stone', 'berry'].forEach(function (k) { t.gt(kinds[k] || 0, 0, k + ' present'); });
  /* order independence across instances */
  var c2 = freshCtx(), s2 = inst(c2), P2 = H.ev(c2, 'PE_WINDOW');
  t.eq(P2.resSum(P2.chunkRes(s2, 6, 1)), PW.resSum(PW.chunkRes(st, 6, 1)), 'a chunk asked first on a fresh instance gives the same resources');
});

test('encounter ground (roamenc): camps keep their reserved ground clear of resources and never sit on a city or water', async function (t) {
  await setup(); var c = freshCtx(true), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), X = H.ev(c, 'PE_RENC');
  c.__w = world; c.__h = { x: home.x, y: home.y };
  var n = H.ev(c, 'PE_RENC.init({ world: __w, civ: "fra", home: __h, state: null })'); t.gt(n, 50, 'places in the world');
  var mask = new Set(); st.sites.forEach(function (s) { PW.cityOf(st, s).mask.forEach(function (k) { mask.add(k); }); });
  var res = [], partsBad = [], placed = 0;
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) {
    var rs = X.reserved(st, cx, cy), ps = X.parts(st, cx, cy);
    if (!rs) continue; placed++;
    PW.chunkRes(st, cx, cy).forEach(function (d) { if (rs.has(d.x + ',' + d.y)) res.push(d.kind + ' ' + d.x + ',' + d.y); });
    ps.forEach(function (p) { for (var b = 0; b < p.size; b++) for (var a = 0; a < p.size; a++) { var q = (p.y + b) * G + p.x + a; if (mask.has(q) || st.T[q] === 2 || (st.FL[q] & 4)) partsBad.push(p.enc + ' ' + p.type); } });
  }
  t.gt(placed, 0, 'chunks with an encounter'); t.none(res, 'resources on reserved encounter ground'); t.none(partsBad, 'encounter parts on a city, water or rock');
});

test('encSpot: a deterministic spot with r tiles of flat open land all round, inside the chunk, or null', async function (t) {
  await setup(); var c = freshCtx(), st = inst(c), PW = H.ev(c, 'PE_WINDOW'), bad = [], found = 0;
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) {
    var s = PW.encSpot(st, cx * CH + 14, cy * CH + 14, 3, 14), s2 = PW.encSpot(st, cx * CH + 14, cy * CH + 14, 3, 14);
    t.deep(s, s2, 'encSpot twice ' + cx + ',' + cy);
    if (!s) continue; found++;
    if (Math.floor(s[0] / CH) !== cx || Math.floor(s[1] / CH) !== cy) bad.push('left the chunk');
    for (var j = -3; j <= 3; j++) for (var i = -3; i <= 3; i++) { var q = (s[1] + j) * G + s[0] + i; if (st.T[q] >= 2 || st.E[q] || (st.FL[q] & 4)) bad.push(cx + ',' + cy + ' tile ' + (s[0] + i) + ',' + (s[1] + j)); }
  }
  t.gt(found, 10); t.none(bad, 'encSpot ground');
});

/* the live window: open() fills the engine arrays; a shift parks units/buildings/resources as dormant and brings them back */
function openWin(c, ox, oy) { c.__w = world; c.__o = { G: G, F: F, win: WIN, cx: home.x + 0.5, cy: home.y + 0.5, ox: ox, oy: oy }; return H.ev(c, 'PE_WINDOW.open(__w, __o)'); }
test('open(): the window copies the global layers; grid blocks water and rock; scenery parts lie wholly inside the window', async function (t) {
  await setup(); var c = freshCtx(), st = openWin(c, 84, 84), bad = [];
  for (var y = 0; y < WIN; y++) for (var x = 0; x < WIN; x++) {
    var k = y * WIN + x, gi = (84 + y) * G + 84 + x, tl = H.ev(c, 'tiles')[k];
    if (tl !== st.T[gi] || H.ev(c, 'elev')[k] !== st.E[gi]) bad.push(x + ',' + y);
    if ((st.T[gi] === 2 || (st.FL[gi] & 4)) && H.ev(c, 'grid')[k] !== 0) bad.push('grid ' + x + ',' + y);
  }
  t.none(bad, 'window vs global layers');
  var sc = H.ev(c, 'buildings.filter(function(b){return b.scenery})');
  t.gt(sc.length, 0, 'scenery present'); t.none(sc.filter(function (b) { return b.tx < 0 || b.ty < 0 || b.tx + b.size > WIN || b.ty + b.size > WIN; }), 'scenery cut by the edge');
  t.gt(H.ev(c, 'resources.length'), 100, 'resources spawned');
});

test('shift away and back: a unit and a building sleep in their chunk and come back at the same global tile; a felled tree stays gone', async function (t) {
  await setup(); var c = freshCtx(), st = openWin(c, 84, 84), PW = H.ev(c, 'PE_WINDOW');
  H.ev(c, 'var __u = mkUnit(0, "vill", 20.5, 20.5), __b = mkBuilding(0, "house", 24, 24, true); __b.cx = 25; __b.cy = 25;');
  var tree = H.ev(c, 'resources.filter(function(r){return r.kind==="tree"&&r.tx<26&&r.ty<26})[0]'); t.ok(tree, 'a tree in the west half');
  var tg = [tree.tx + 84, tree.ty + 84]; tree.dead = true; tree.amt = 0;
  var r1 = PW.shiftTo(140, 84); t.ok(r1, 'shift east'); t.eq(st.ox, 140);
  t.eq(H.ev(c, 'units.indexOf(__u)'), -1, 'the unit sleeps'); t.eq(H.ev(c, 'buildings.indexOf(__b)'), -1, 'the house sleeps');
  t.eq(H.ev(c, '__u.x'), 104.5, 'parked in global coordinates'); var dc = PW.dormantCounts(); t.ge(dc.units, 1); t.ge(dc.buildings, 1);
  PW.shiftTo(84, 84);
  t.ge(H.ev(c, 'units.indexOf(__u)'), 0, 'the unit is back'); t.eq(H.ev(c, '__u.x'), 20.5, 'at the same local tile'); t.eq(H.ev(c, '__b.tx'), 24, 'house at the same tile');
  t.eq(H.ev(c, 'resources').filter(function (r) { return !r.dead && r.tx + 84 === tg[0] && r.ty + 84 === tg[1] && r.kind === 'tree'; }).length, 0, 'the felled tree did not grow back');
  t.eq(PW.shiftTo(84, 84), null, 'no-op shift');
  var cl = PW.shiftTo(9999, -50); t.eq(st.ox, G - WIN, 'origin clamped to the map'); t.eq(st.oy, 0);
});

test('exportDormant / importDormant round trip (JSON), sleep stamps survive', async function (t) {
  await setup(); var c = freshCtx(), st = openWin(c, 84, 84), PW = H.ev(c, 'PE_WINDOW');
  H.ev(c, 'mkUnit(0, "vill", 10.5, 10.5); mkUnit(0, "swords", 12.5, 40.5); mkBuilding(0, "house", 8, 8, true); time = 100;');
  PW.shiftTo(140, 140); H.ev(c, 'time = 160');
  var j1 = PW.exportDormant(), o1 = JSON.parse(j1);
  t.eq(o1.v, 1); t.eq(o1.G, G); t.eq(o1.ox, 140); t.gt(o1.chunks.length, 0);
  var withSleep = o1.chunks.filter(function (ch) { return ch.units.length; }); t.gt(withSleep.length, 0); withSleep.forEach(function (ch) { t.eq(ch.sl, 60, 'slept 60 s ' + ch.k); });
  var n = PW.importDormant(j1); t.eq(n, st.dormant.size); t.eq(PW.exportDormant(), j1, 'export(import(export)) is identical');
  t.deep(PW.dormantCounts(), { chunks: st.dormant.size, units: 2, buildings: 1, res: PW.dormantCounts().res });
  t.eq(PW.importDormant({ chunks: [] }), 0, 'an empty import clears the store'); t.eq(JSON.parse(PW.exportDormant()).chunks.length, 0);
});

/* ---------------------------------------------------------------- a HILL fixture: hills, mountains, snow (rock), and the east wilderness ----------------------------------------------------------------
   Synthetic 80 x 80 cells: plains, hills (cells x 20..31), mountains (32..43) with a snow core (36..39, y 20..59), plains, and the void band x >= 72 that
   window.js turns into the impassable east wilderness. Sites on plains, hills and mountains. The map (G 224, F 4) covers cells 20..76. */
var HILL_NODES = [{ id: 'xx-plain', n: 'Plain', t: 2, k: 1, x: 50, y: 40 }, { id: 'xx-hill', n: 'Hill', t: 3, k: 1, x: 26, y: 30 }, { id: 'xx-hill2', n: 'Hill2', t: 4, k: 1, x: 27, y: 55 },
  { id: 'xx-mtn', n: 'Mountain', t: 3, k: 1, x: 33, y: 45 }, { id: 'xx-east', n: 'East', t: 1, k: 1, x: 62, y: 30 }, { id: 'xx-east2', n: 'East2', t: 4, k: 1, x: 66, y: 58 }];
function hillWorld() {
  return H.synthWorld(80, 80, { nodes: HILL_NODES, paint: function (x, y) { if (x >= 72) return 255; if (x >= 36 && x < 40 && y >= 20 && y < 60) return 7; if (x >= 32 && x < 44) return 6; if (x >= 20 && x < 32) return 5; return (x * 7 + y * 3) % 11 === 0 ? 4 : 3; } });
}
var HW = null;
function hillInst(c) { HW = HW || hillWorld(); c.__w = HW; c.__o = { G: G, F: F, win: WIN, cx: 48, cy: 40 }; return H.ev(c, 'PE_WINDOW.create(__w, __o)'); }

test('hill fixture: chunks deterministic in any order; hills, rock and the impassable east wilderness are present', function (t) {
  var cA = freshCtx(), cB = freshCtx(), A = hillInst(cA), B = hillInst(cB), PA = H.ev(cA, 'PE_WINDOW'), PB = H.ev(cB, 'PE_WINDOW'), diff = [];
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) PA.ensure(A, cx, cy);
  for (cy = NC - 1; cy >= 0; cy--) for (cx = NC - 1; cx >= 0; cx--) if (PB.chunkSum(B, cx, cy) !== PA.chunkSum(A, cx, cy)) diff.push(cx + ',' + cy);
  t.none(diff, 'order-dependent chunks');
  var hills = 0, high = 0, rock = 0, east = 0, eastOpen = 0, bad = [];
  for (var y = 0; y < G; y++) for (var x = 0; x < G; x++) {
    var q = y * G + x; if (A.E[q] === 1) hills++; if (A.E[q] === 2) high++; if (A.FL[q] & 4) { rock++; if (A.T[q] !== 1 || A.E[q] !== 2) bad.push('rock ' + x + ',' + y); }
    if (x >= 212) { east++; if (A.T[q] < 2 && !(A.FL[q] & 4) && !(A.FD[q] === 255 && A.E[q] === 1)) eastOpen++; }
  }
  t.gt(hills, 500, 'hill tiles'); t.gt(high, 100, 'mountain tiles'); t.gt(rock, 100, 'rock tiles'); t.none(bad, 'rock is raised impassable dirt');
  t.eq(eastOpen, 0, 'the east wilderness is rock or forested foothills only (' + east + ' tiles)');
});

test('hill fixture: sites flat and not rock; city parts never on rock, water or a slope; encSpot ground flat and open', function (t) {
  var c = freshCtx(), st = hillInst(c), PW = H.ev(c, 'PE_WINDOW'), sb = [], pb = [], eb = [], n = 0, spots = 0;
  t.eq(st.sites.length, HILL_NODES.length, 'every site on the map');
  st.sites.forEach(function (s) {
    PW.ensure(st, Math.floor(s.gx / CH), Math.floor(s.gy / CH)); var q = s.gy * G + s.gx; if (st.E[q] || (st.FL[q] & 4) || st.T[q] === 2) sb.push(s.id + ' E' + st.E[q] + ' FL' + st.FL[q]);
    PW.cityOf(st, s).parts.forEach(function (p) { n++; for (var b = 0; b < p.size; b++) for (var a = 0; a < p.size; a++) { var k = (p.y + b) * G + p.x + a; if (st.T[k] === 2 || st.E[k] || (st.FL[k] & 4)) pb.push(s.id + ' ' + p.type); } });
  });
  t.none(sb, 'sites on a slope or rock'); t.gt(n, 50, 'city parts'); t.none(pb, 'city parts on rock, water or a slope');
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) { var sp = PW.encSpot(st, cx * CH + 14, cy * CH + 14, 3, 14); if (!sp) continue; spots++; for (var j = -3; j <= 3; j++) for (var i = -3; i <= 3; i++) { var k2 = (sp[1] + j) * G + sp[0] + i; if (st.T[k2] >= 2 || st.E[k2] || (st.FL[k2] & 4)) eb.push(cx + ',' + cy); } }
  t.gt(spots, 5); t.none(eb, 'encSpot on a slope or rock');
});

test('hill fixture: resources never on water, sand, rock (snow / wilderness), a city or outside their chunk', function (t) {
  var c = freshCtx(), st = hillInst(c), PW = H.ev(c, 'PE_WINDOW'), bad = [], all = 0;
  var mask = new Set(); st.sites.forEach(function (s) { PW.cityOf(st, s).mask.forEach(function (k) { mask.add(k); }); });
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) PW.chunkRes(st, cx, cy).forEach(function (d) {
    all++; var q = d.y * G + d.x; if (st.T[q] >= 2 || (st.FL[q] & 4) || mask.has(q)) bad.push(d.kind + ' ' + d.x + ',' + d.y + ' T' + st.T[q] + ' FL' + st.FL[q]);
  });
  t.gt(all, 300); t.none(bad, 'resources on water, sand, rock or a city');
});

/* Q1 (spec question, docs/UNIT_TEST_FINDINGS.md): the request says resources are never placed on hills; chunkRes has no elevation test (ore is weighted
   toward hilly chunks by design). Strict expected failure: if hills are meant to stay clear, add `st.E[gi] === 0` to chunkRes ok() and this flips to XPASS. */
H.knownBug('Q1', 'no resource is placed on a raised (hill or mountain) tile', function (t) {
  var c = freshCtx(), st = hillInst(c), PW = H.ev(c, 'PE_WINDOW'), up = [], all = 0;
  for (var cy = 0; cy < NC; cy++) for (var cx = 0; cx < NC; cx++) PW.chunkRes(st, cx, cy).forEach(function (d) { all++; if (st.E[d.y * G + d.x]) up.push(d.kind + ' E' + st.E[d.y * G + d.x] + ' ' + d.x + ',' + d.y); });
  t.none(up, 'resources on raised tiles (of ' + all + ')');
});

H.run();
