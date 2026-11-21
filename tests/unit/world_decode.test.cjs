/* world_decode.js: the baked world bundle (world_inline.js) decoded in Node, checked against the manifest and docs/OPEN_WORLD_DATA.md. */
'use strict';
var H = require('./harness.cjs'), test = H.test, crypto = require('crypto');

function sha1(u8) { return crypto.createHash('sha1').update(Buffer.from(u8.buffer, u8.byteOffset, u8.byteLength)).digest('hex'); }
var LAYERS = ['terrain', 'elev', 'river', 'nav', 'region'];

test('dimensions are 756 x 687 and every layer is W*H bytes', async function (t) {
  var w = await H.bakedWorld();
  t.eq(w.W, 756); t.eq(w.H, 687);
  t.eq(w.manifest.grid.width, 756); t.eq(w.manifest.grid.height, 687);
  LAYERS.forEach(function (k) { t.eq(w[k].length, w.W * w.H, k + ' length'); });
});

test('every layer inflates to the bytes the manifest hashes (SHA-1), lanes included', function (t) {
  var o = H.inlineWorld();
  Object.keys(o.manifest.layers).forEach(function (k) {
    var raw = new Uint8Array(H.zlib.inflateSync(Buffer.from(k === 'lanes' ? o.lanes : o.layers[k], 'base64')));
    t.eq(raw.length, o.manifest.layers[k].raw, k + ' raw size');
    t.eq(sha1(raw), o.manifest.layers[k].sha1, k + ' sha1');
  });
});

test('elev is the running sum (mod 256) of the delta-filtered rows', async function (t) {
  var o = H.inlineWorld(), w = await H.bakedWorld(), raw = new Uint8Array(H.zlib.inflateSync(Buffer.from(o.layers.elev, 'base64'))), bad = [];
  for (var y = 0; y < w.H; y += 7) { var acc = 0; for (var x = 0; x < w.W; x++) { acc = x ? (acc + raw[y * w.W + x]) & 255 : raw[y * w.W]; if (w.elev[y * w.W + x] !== acc) { bad.push([x, y]); break; } } }
  t.none(bad, 'decoded elevation rows');
  t.eq(w.elevMeters(0), 0); t.eq(w.elevMeters(255), 4800); t.near(w.elevMeters(128), 4800 * (128 / 255) * (128 / 255), 1e-9);
});

test('terrain classes are 0..7 only: no void (255) cell is emitted', async function (t) {
  var w = await H.bakedWorld(), hist = new Array(256).fill(0);
  for (var i = 0; i < w.terrain.length; i++) hist[w.terrain[i]]++;
  t.eq(hist[255], 0, 'void cells');
  var other = 0; for (var c = 8; c < 256; c++) other += hist[c]; t.eq(other, 0, 'classes above 7');
  [0, 1, 3, 4, 5, 6].forEach(function (c) { t.gt(hist[c], 1000, 'class ' + c + ' present'); });
});

test('nav bit semantics: walk (1) only on land classes 3..6, sail (2) only on sea/coast, never both; lakes have neither', async function (t) {
  var w = await H.bakedWorld(), walkBad = [], sailBad = [], both = [], lakeBad = [], high = [];
  for (var i = 0; i < w.nav.length; i++) {
    var n = w.nav[i], c = w.terrain[i];
    if (n & ~15) high.push(i);
    if ((n & 1) && (c < 3 || c > 6)) walkBad.push(i);
    if ((n & 2) && c > 1) sailBad.push(i);
    if ((n & 1) && (n & 2)) both.push(i);
    if (c === 2 && (n & 3)) lakeBad.push(i);
  }
  t.none(high, 'only bits 1|2|4|8'); t.none(walkBad, 'walk only on 3..6'); t.none(sailBad, 'sail only on 0..1'); t.none(both, 'walk and sail overlap'); t.none(lakeBad, 'lakes');
  t.eq(w.isWalk(-1, 0), false); t.eq(w.isWalk(0, -1), false); t.eq(w.isWalk(w.W, 0), false); t.eq(w.isWalk(0, w.H), false);
  var mism = []; for (var y = 0; y < w.H; y += 3) for (var x = 0; x < w.W; x += 3) if (w.isWalk(x, y) !== ((w.nav[y * w.W + x] & 1) !== 0) || w.isSail(x, y) !== ((w.nav[y * w.W + x] & 2) !== 0)) mism.push([x, y]);
  t.none(mism, 'isWalk / isSail agree with nav&1 / nav&2');
});

/* docs/OPEN_WORLD_DATA.md "Mountain passes": the carved corridors stay open. 14 cells carry the pass bit with the walk bit cleared (Brenner 478,370..372,
   St Gotthard / Simplon 423..429,381..393, Roncesvalles 224,492, Puymorens 316,499..500). The routes still connect (Innsbruck reaches Bolzano), so these are
   stray pass flags on blocked edge cells of the corridors: a bake data inconsistency, see docs/UNIT_TEST_FINDINGS.md F1. */
H.knownBug('F1', 'every carved pass cell (nav & 4) is walkable (nav & 1)', async function (t) {
  var w = await H.bakedWorld(), passBad = [];
  for (var i = 0; i < w.nav.length; i++) if ((w.nav[i] & 4) && !(w.nav[i] & 1)) passBad.push([i % w.W, Math.floor(i / w.W)].join(','));
  t.none(passBad, 'pass cells that are not walkable');
});

test('the passes still connect: Innsbruck reaches Bolzano and Verona over the Brenner, Pamplona reaches Toulouse', async function (t) {
  var w = await H.bakedWorld(), W = w.W;
  function comp(n) { var c = new Uint8Array(W * w.H), q = [n.y * W + n.x]; c[q[0]] = 1; for (var h = 0; h < q.length; h++) { var i = q[h], x = i % W, y = (i - x) / W; [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(function (d) { var X = x + d[0], Y = y + d[1]; if (X < 0 || Y < 0 || X >= W || Y >= w.H) return; var j = Y * W + X; if (!c[j] && (w.nav[j] & 1)) { c[j] = 1; q.push(j); } }); } return c; }
  function node(nm) { return w.nodes.filter(function (n) { return n.n === nm; })[0]; }
  var c = comp(node('Innsbruck'));
  ['Bolzano', 'Verona', 'Pamplona', 'Toulouse', 'Paris'].forEach(function (nm) { var n = node(nm); t.eq(c[n.y * W + n.x], 1, 'Innsbruck reaches ' + nm); });
  var lon = node('London'); t.eq(c[lon.y * W + lon.x], 0, 'London is across the sea');
});

test('river bits and region ids are in range; every walkable cell has a region', async function (t) {
  var w = await H.bakedWorld(), rb = [], rg = [], noReg = [];
  for (var i = 0; i < w.river.length; i++) { if (w.river[i] & ~7) rb.push(i); if (w.region[i] > 26) rg.push(i); if ((w.nav[i] & 1) && !w.region[i]) noReg.push(i); }
  t.none(rb, 'river bits 1|2|4'); t.none(rg, 'region id <= 26'); t.none(noReg, 'walkable cells with region 0');
});

test('settlements: unique ids, one per cell, rank 1..4, every one on a walkable land cell', async function (t) {
  var w = await H.bakedWorld(), ids = new Set(), cells = new Set(), bad = [], dup = [];
  t.gt(w.nodes.length, 500, 'node count');
  w.nodes.forEach(function (n) {
    if (ids.has(n.id)) dup.push(n.id); ids.add(n.id);
    var k = n.y * w.W + n.x; if (cells.has(k)) dup.push('cell ' + n.id); cells.add(k);
    if (!(n.t >= 1 && n.t <= 4) || !w.isWalk(n.x, n.y) || w.terrain[k] < 3 || w.terrain[k] > 6) bad.push(n.id);
  });
  t.none(dup, 'duplicate ids or cells'); t.none(bad, 'settlement off walkable land or bad rank');
});

test('ports: port > 0 has a dock vertex on a sailable cell, no port has dock -1', async function (t) {
  var w = await H.bakedWorld(), L = w.lanes, bad = [], np = 0;
  w.nodes.forEach(function (n) {
    if (n.port > 0) { np++; if (!(n.dock >= 0 && n.dock < L.vx.length) || !w.isSail(L.vx[n.dock], L.vy[n.dock])) bad.push(n.id); }
    else if (n.dock !== -1) bad.push(n.id + ' dock without port');
  });
  t.gt(np, 50, 'ports'); t.none(bad, 'port docks');
});

test('sea lanes: vertices sailable, edges in range, sampling every edge each 0.25 cell only hits sailable cells', async function (t) {
  var w = await H.bakedWorld(), L = w.lanes, nv = L.vx.length, vb = [], eb = [], land = [];
  t.eq(nv, w.manifest.layers.lanes.vertices); t.eq(L.ea.length, w.manifest.layers.lanes.edges);
  for (var i = 0; i < nv; i++) if (!w.isSail(L.vx[i], L.vy[i])) vb.push(i);
  for (var e = 0; e < L.ea.length; e++) {
    var a = L.ea[e], b = L.eb[e]; if (a >= nv || b >= nv || a === b) { eb.push(e); continue; }
    var ax = L.vx[a] + 0.5, ay = L.vy[a] + 0.5, bx = L.vx[b] + 0.5, by = L.vy[b] + 0.5, steps = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / 0.25));
    for (var s = 0; s <= steps; s++) { var f = s / steps; if (!w.isSail(Math.floor(ax + (bx - ax) * f), Math.floor(ay + (by - ay) * f))) { land.push(e); break; } }
  }
  t.none(vb, 'lane vertices on sailable cells'); t.none(eb, 'edge indices'); t.none(land, 'lane edges over land');
});

test('ports connect through the lane graph (Dover-Calais short, Southampton-Bayonne, Dover-Edinburgh, Bordeaux-Marseille)', async function (t) {
  var w = await H.bakedWorld(), L = w.lanes, nv = L.vx.length, adj = [], i;
  for (i = 0; i < nv; i++) adj.push([]);
  for (i = 0; i < L.ea.length; i++) { var a = L.ea[i], b = L.eb[i], d = Math.hypot(L.vx[a] - L.vx[b], L.vy[a] - L.vy[b]); adj[a].push([b, d]); adj[b].push([a, d]); }
  function byName(nm) { return w.nodes.filter(function (n) { return n.n === nm && n.port > 0; })[0]; }
  function route(A, B) {
    var dist = new Float64Array(nv).fill(Infinity), done = new Uint8Array(nv), src = byName(A).dock, dst = byName(B).dock; dist[src] = 0;
    for (;;) { var u = -1, best = Infinity; for (var k = 0; k < nv; k++) if (!done[k] && dist[k] < best) { best = dist[k]; u = k; } if (u < 0) return Infinity; if (u === dst) return best; done[u] = 1; adj[u].forEach(function (q) { if (best + q[1] < dist[q[0]]) dist[q[0]] = best + q[1]; }); }
  }
  t.lt(route('Dover', 'Calais') * w.manifest.grid.cell_km, 90, 'Dover-Calais under 90 km');
  t.lt(route('Southampton', 'Bayonne'), Infinity); t.lt(route('Dover', 'Edinburgh'), Infinity); t.lt(route('Bordeaux', 'Marseille'), Infinity, 'Atlantic to the Mediterranean');
});

test('projection: unproject(project(lon, lat)) round-trips; Paris projects within a cell of its node', async function (t) {
  var w = await H.bakedWorld();
  [[-5, 40], [2.35, 48.86], [10, 55], [-9, 38.7], [20, 45]].forEach(function (p) { var c = w.project(p[0], p[1]), q = w.unproject(c[0], c[1]); t.near(q[0], p[0], 1e-6, 'lon'); t.near(q[1], p[1], 1e-6, 'lat'); });
  var paris = w.nodes.filter(function (n) { return n.id === 'fr-paris'; })[0], c = w.project(paris.lon, paris.lat);
  t.le(Math.abs(c[0] - (paris.x + 0.5)), 1.5, 'paris x'); t.le(Math.abs(c[1] - (paris.y + 0.5)), 1.5, 'paris y');
});

test('decoding is deterministic, and the browser paths (DecompressionStream, and the fflate fallback = overworld.js unzlibSync) give the same bytes as node zlib', async function (t) {
  var o = H.inlineWorld(), w = await H.bakedWorld(), w2 = await H.umd('world_decode.js').fromInline(o);
  LAYERS.forEach(function (k) { t.eq(sha1(w2[k]), sha1(w[k]), 'node decode twice: ' + k); });
  /* the browser path: no process, no require: DecompressionStream */
  var c1 = H.makeContext({ engine: false, dom: false }); H.load(c1, 'world_decode.js');
  c1.__o = o; var wb = await H.ev(c1, 'MAWorld.fromInline(__o)');
  LAYERS.forEach(function (k) { t.eq(sha1(new Uint8Array(wb[k])), sha1(w[k]), 'DecompressionStream decode: ' + k); });
  /* the WebView fallback without DecompressionStream: overworld.js installs its own inflate as window.fflate */
  var c2 = H.makeContext({ engine: false, streams: false }); H.load(c2, 'overworld.js'); H.load(c2, 'world_decode.js');
  t.eq(typeof H.ev(c2, 'window.fflate && fflate.unzlibSync'), 'function', 'overworld.js installed the fflate fallback');
  c2.__o = o; var wf = await H.ev(c2, 'MAWorld.fromInline(__o)');
  LAYERS.forEach(function (k) { t.eq(sha1(new Uint8Array(wf[k])), sha1(w[k]), 'fflate fallback decode: ' + k); });
  t.deep(Array.from(wf.lanes.ea.slice(0, 50)), Array.from(w.lanes.ea.slice(0, 50)), 'lanes through the fallback');
});

test('the fallback inflater rejects corrupt input instead of returning garbage', function (t) {
  var c = H.makeContext({ engine: false, streams: false }); H.load(c, 'overworld.js');
  var good = new Uint8Array(H.zlib.deflateSync(Buffer.from('medieval ages '.repeat(50))));
  t.eq(Buffer.from(H.ev(c, 'PE_OW.unzlib')(good)).toString(), 'medieval ages '.repeat(50), 'round trip');
  var trunc = good.slice(0, Math.floor(good.length / 2));
  t.throws(function () { H.ev(c, 'PE_OW.unzlib')(trunc); }, /inflate/, 'truncated stream throws');
  var stored = new Uint8Array(H.zlib.deflateSync(Buffer.alloc(3000, 7), { level: 0 }));
  t.eq(H.ev(c, 'PE_OW.unzlib')(stored).length, 3000, 'stored (type 0) blocks');
});

H.run();
