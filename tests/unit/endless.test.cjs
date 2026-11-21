/* endless.js: fog of war math (discovered grid, sight discs, the 3 x 3 feather, easing, run-length export/import) and the ghost terrain beyond the map.
   A synthetic all-plains world (no engine rendering): the fog works on the GLOBAL tile grid of the window instance. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

var G = 224, CW = 112;
function setup(o) {
  var c = H.makeContext({ map: 56 });
  H.load(c, 'cities.js'); H.load(c, 'window.js'); H.load(c, 'endless.js');
  c.__w = H.synthWorld(80, 80, { paint: function (x, y) { return x < 6 ? 0 : 3; } });   /* a strip of sea in the west, plains elsewhere */
  c.__o = Object.assign({ G: G, F: 4, win: 56, cx: 40, cy: 40, ox: 84, oy: 84 }, o || {});
  H.ev(c, 'PE_WINDOW.open(__w, __o)');
  var E = H.ev(c, 'PE_ENDLESS'); E._test.fogFor(H.ev(c, 'PE_WINDOW.state()'));
  return { c: c, E: E, X: E._test, f: E._test.fog() };
}
function countDisc(f) { var n = 0; for (var i = 0; i < f.disc.length; i++) n += f.disc[i]; return n; }

test('fog grid: one cell per 2 x 2 tiles (CW = G/2), starts empty, discovered() is false everywhere', function (t) {
  var s = setup();
  t.eq(s.f.CW, CW); t.eq(s.f.disc.length, CW * CW); t.eq(countDisc(s.f), 0);
  t.deep(s.E.fogInfo(), { cells: CW, discovered: 0, share: 0 });
  t.eq(s.E.discovered(10, 10), false); t.eq(s.E.discovered(-5, 300), false, 'clamped lookups outside the grid');
});

test('sight disc coverage: discoverDisc reveals exactly the cells whose centre lies within r tiles (any centre, any radius)', function (t) {
  [[100, 100, 6], [100.7, 99.2, 9], [50, 61.5, 15], [3, 3, 10], [221, 110, 12], [111, 40, 0.5]].forEach(function (q) {
    var s = setup(), gx = q[0], gy = q[1], r = q[2], miss = [], extra = 0, expect = 0;
    s.E.discoverDisc(gx, gy, r);
    for (var j = 0; j < CW; j++) for (var i = 0; i < CW; i++) {
      var inside = Math.hypot(i + 0.5 - gx / 2, j + 0.5 - gy / 2) <= r / 2, d = s.f.disc[j * CW + i];
      if (inside) { expect++; if (!d) miss.push(i + ',' + j); } else if (d) extra++;
    }
    t.none(miss, 'cells inside the disc ' + q); t.eq(extra, 0, 'cells outside the disc ' + q);
    t.eq(s.E.fogInfo().discovered, expect, 'nDisc counts the disc ' + q);
  });
});

test('discoverDisc is idempotent and order independent (union of discs)', function (t) {
  var a = setup(), b = setup();
  a.E.discoverDisc(60, 60, 10); a.E.discoverDisc(70, 64, 8); a.E.discoverDisc(60, 60, 10);
  b.E.discoverDisc(70, 64, 8); b.E.discoverDisc(60, 60, 10);
  t.deep(a.E.exportFog(), b.E.exportFog()); t.eq(a.E.fogInfo().discovered, countDisc(a.f), 'nDisc never double-counts');
});

test('the feather (3 x 3 binomial blur): values in [0, 255] (0..1 shown), 0 far away, 255 deep inside, 64 for a lone cell', function (t) {
  var s = setup(), f = s.f, lo = 999, hi = -1;
  s.X.setDisc(f, 20, 20);
  t.eq(f.blur[20 * CW + 20], Math.round(4 * 255 / 16), 'lone cell'); t.eq(f.blur[20 * CW + 21], Math.round(2 * 255 / 16), 'edge neighbour'); t.eq(f.blur[21 * CW + 21], Math.round(255 / 16), 'corner neighbour');
  s.E.discoverDisc(120, 120, 20);
  for (var i = 0; i < f.blur.length; i++) { lo = Math.min(lo, f.blur[i]); hi = Math.max(hi, f.blur[i]); }
  t.ge(lo, 0); t.le(hi, 255); t.eq(f.blur[60 * CW + 60], 255, 'deep inside'); t.eq(f.blur[90 * CW + 90], 0, 'far away');
  /* the cached blur equals a fresh blurAt everywhere */
  var stale = []; for (var j = 0; j < CW; j++) for (var k = 0; k < CW; k++) if (f.blur[j * CW + k] !== s.X.blurAt(f, k, j)) stale.push(k + ',' + j);
  t.none(stale, 'cached blur out of date');
});

test('feathering is monotonic: along every ray out of a discovered disc the blur never rises', function (t) {
  var s = setup(), f = s.f, bad = [];
  s.E.discoverDisc(112, 112, 30);
  for (var a = 0; a < 32; a++) {
    var ang = a / 32 * 2 * Math.PI, prev = 256;
    for (var d = 0; d < 30; d += 0.5) {
      var i = Math.floor(56 + Math.cos(ang) * d), j = Math.floor(56 + Math.sin(ang) * d), v = f.blur[j * CW + i];
      /* cells are visited in order of distance along the ray; a coarse ray can revisit a cell, so compare with a 1-step tolerance of the same cell */
      if (v > prev) bad.push(a + '@' + d + ' ' + v + '>' + prev); prev = v;
    }
  }
  t.none(bad, 'blur rising outward');
});

test('light(): sight values in [0, 1], 1 at the centre, falling monotonically to 0 by rc + 0.75 cells; cells above 0.3 are discovered', function (t) {
  var s = setup(), f = s.f, arr = new Float32Array(CW * CW), rects = [], bad = [];
  s.X.light(f, arr, rects, 100, 100, 16);
  t.eq(rects.length, 1, 'one rect touched');
  for (var j = 0; j < CW; j++) for (var i = 0; i < CW; i++) {
    var v = arr[j * CW + i], d = Math.hypot(i + 0.5 - 50, j + 0.5 - 50);
    if (v < 0 || v > 1) bad.push('range ' + v);
    if (d > 8 + 0.75 && v) bad.push('lit beyond the rim ' + i + ',' + j);
    if (v > 0.3 && !f.disc[j * CW + i]) bad.push('lit, not discovered ' + i + ',' + j);
  }
  t.none(bad, 'light values'); t.eq(arr[50 * CW + 50], 1, 'centre');
  var prev = 2, mono = []; for (var k = 0; k < 12; k++) { var v = arr[50 * CW + 50 + k]; if (v > prev) mono.push(k); prev = v; }
  t.none(mono, 'falloff monotonic');
  /* overlapping lights keep the max */
  var arr2 = new Float32Array(CW * CW); s.X.light(f, arr2, [], 100, 100, 16); s.X.light(f, arr2, [], 104, 100, 4);
  t.eq(arr2[50 * CW + 50], 1, 'max, not sum'); t.le(Math.max.apply(null, Array.from(arr2)), 1);
  /* a light far outside the grid touches nothing */
  var r3 = []; s.X.light(f, new Float32Array(CW * CW), r3, -500, -500, 10); t.eq(r3.length, 0);
});

test('easing: shown values move toward their targets monotonically and converge exactly (snap below 0.004), then go quiet', function (t) {
  var s = setup(), f = s.f;
  for (var k = 0; k < f.dd.length; k++) { f.dd[k] = f.blur[k] / 255; f.vs[k] = 0; }
  s.E.discoverDisc(100, 100, 10); f.dbox = null;
  var rect = { i0: 40, j0: 40, i1: 60, j1: 60 }, centre = 50 * CW + 50, target = f.blur[centre] / 255, last = f.dd[centre], steps = 0, mono = true;
  f.visU[centre] = 0.8;
  t.eq(target, 1); t.eq(last, 0);
  while (steps < 200) {
    s.X.stepFog(f, [rect], 0.1); steps++;
    var d = f.dd[centre]; if (d < last || d > 1) mono = false; last = d;
    if (!f.act.length) break;
  }
  t.ok(mono, 'discovered value rises monotonically'); t.eq(f.dd[centre], 1, 'converged exactly'); t.eq(f.vs[centre], Math.fround(0.8), 'sight converged exactly (Float32)');
  t.lt(steps, 60, 'converges within 60 frames (' + steps + ')'); t.gt(steps, 5, 'eases over several frames, no pop');
  var snap = f.dd.slice(); s.X.stepFog(f, [rect], 0.1); t.deep(Array.from(f.dd.slice(0, 5000)), Array.from(snap.slice(0, 5000)), 'stable once converged');
  /* dt = 0 changes nothing; a huge dt jumps straight to the targets */
  var s2 = setup(), f2 = s2.f; s2.E.discoverDisc(100, 100, 10); var before = f2.dd[centre];
  s2.X.stepFog(f2, [rect], 0); t.eq(f2.dd[centre], before, 'dt 0');
  s2.X.stepFog(f2, [rect], 1e6); t.eq(f2.dd[centre], 1, 'huge dt');
  /* fading OUT is monotone too */
  f2.visU[centre] = 1; s2.X.stepFog(f2, [rect], 1e6); f2.visU[centre] = 0; var pv = 1, down = true;
  for (var n = 0; n < 100; n++) { s2.X.stepFog(f2, [rect], 0.05); if (f2.vs[centre] > pv) down = false; pv = f2.vs[centre]; }
  t.ok(down, 'sight fades monotonically'); t.eq(f2.vs[centre], 0, 'and reaches 0');
});

/* run-length export / import */
function roundTrip(t, s, name) {
  var o = s.E.exportFog(), n0 = s.E.fogInfo().discovered, sum = o.runs.reduce(function (a, b) { return a + b; }, 0);
  t.eq(sum, CW * CW, name + ': runs cover the grid'); t.eq(o.v, 1); t.eq(o.CW, CW);
  var json = JSON.parse(JSON.stringify(o)), b = setup();
  t.eq(b.E.importFog(json), true, name + ': import'); t.deep(b.E.exportFog(), o, name + ': export(import(x)) = x'); t.eq(b.E.fogInfo().discovered, n0, name + ': discovered count');
  var stale = []; for (var j = 0; j < CW; j += 3) for (var i = 0; i < CW; i += 3) if (b.f.blur[j * CW + i] !== b.X.blurAt(b.f, i, j)) stale.push(i + ',' + j);
  t.none(stale, name + ': blur rebuilt'); return o;
}
test('exportFog / importFog round trips: empty, full, alternating, huge runs, a mixed map', function (t) {
  var e = setup(); var oe = roundTrip(t, e, 'empty'); t.deep(oe.runs, [CW * CW], 'empty = one run');
  var full = setup(); full.f.disc.fill(1); full.f.nDisc = CW * CW; var of = roundTrip(t, full, 'full'); t.deep(of.runs, [0, CW * CW], 'full = a zero run then all');
  var alt = setup(); for (var k = 0; k < CW * CW; k++) if (k & 1) { alt.f.disc[k] = 1; alt.f.nDisc++; } var oa = roundTrip(t, alt, 'alternating'); t.eq(oa.runs.length, CW * CW, 'alternating = a run per cell');
  var huge = setup(); for (k = 5; k < CW * CW - 3; k++) { huge.f.disc[k] = 1; huge.f.nDisc++; } var oh = roundTrip(t, huge, 'huge runs'); t.deep(oh.runs, [5, CW * CW - 8, 3]);
  var mix = setup(); mix.E.discoverDisc(40, 40, 18); mix.E.discoverDisc(180, 90, 25); mix.X.setDisc(mix.f, 0, 0); mix.X.setDisc(mix.f, CW - 1, CW - 1); roundTrip(t, mix, 'mixed');
});

test('importFog refuses a foreign grid or version and leaves the fog untouched', function (t) {
  var s = setup(); s.E.discoverDisc(60, 60, 10); var before = s.E.exportFog();
  t.eq(s.E.importFog(null), false); t.eq(s.E.importFog({ v: 2, CW: CW, runs: [CW * CW] }), false); t.eq(s.E.importFog({ v: 1, CW: CW + 1, runs: [] }), false);
  t.deep(s.E.exportFog(), before, 'unchanged');
});

/* F4 (fixed): before the fix importFog trusted the run list: a corrupt or truncated sidecar throws (no runs) or counts more discovered cells than the grid has (runs past the end). */
test('F4: importFog of a corrupt sidecar (runs longer than the grid) is rejected and changes nothing', function (t) {
  var s = setup(), before = s.E.exportFog(); t.eq(s.E.importFog({ v: 1, CW: CW, runs: [0, CW * CW + 5000] }), false);
  t.eq(s.E.importFog({ v: 1, CW: CW, runs: [0, -5, CW * CW + 5] }), false, 'negative run'); t.eq(s.E.importFog({ v: 1, CW: CW, runs: [0, 1.5] }), false, 'fractional run'); t.eq(s.E.importFog({ v: 1, CW: CW, runs: [0, 10] }), false, 'short');
  t.le(s.E.fogInfo().discovered, CW * CW, 'discovered <= cells'); t.deep(s.E.exportFog(), before, 'unchanged');
});
test('F4: importFog of a sidecar without runs returns false instead of throwing', function (t) {
  var s = setup(), r; t.doesNotThrow(function () { r = s.E.importFog({ v: 1, CW: CW }); }); t.eq(r, false);
});

test('ghost terrain: E.chunkSum is deterministic inside AND outside the global map (endless sea / wilderness), sample() agrees with the layers', function (t) {
  var a = setup(), b = setup(), PWa = H.ev(a.c, 'PE_WINDOW'), st = PWa.state();
  [[0, 0], [3, 3], [-1, 2], [9, 4], [-6, -6], [20, 3], [4, 40]].forEach(function (q) { t.eq(a.E.chunkSum(q[0], q[1]), b.E.chunkSum(q[0], q[1]), 'chunk ' + q); });
  t.ne(a.E.chunkSum(-1, 2), a.E.chunkSum(-2, 2), 'beyond the map still varies');
  var bad = []; for (var y = 0; y < G; y += 5) for (var x = 0; x < G; x += 5) { var o = a.E.sample(x, y), q = y * G + x; if (o.t !== st.T[q] || o.e !== st.E[q] || o.fl !== st.FL[q]) bad.push(x + ',' + y); }
  t.none(bad, 'sample vs layers');
  t.eq(a.E.sample(-40, 100).t, 2, 'west of the data is sea');
});

H.run();
