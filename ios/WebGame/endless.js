/* Medieval Ages: THE ENDLESS OPEN MAP (roam slice R3, docs/OVERWORLD_DESIGN.md "Open map, compressed like AoE2 campaign scenarios, no dark edges").
 *
 * The engine still simulates only the 56 tile ACTIVE WINDOW (window.js). This file makes sure the window is never SEEN as an edge:
 *   1. GHOST GROUND: every chunk of the global map in view (and every chunk beyond the baked data: endless sea in the west / north / south, endless wild
 *      impassable mountain and forest in the east) is painted from the global layers into a small cached texture (4 px per tile, bilinear, smooth coasts,
 *      forest canopy, hill shading, rivers, city footprints) and drawn through the iso transform, one drawImage per chunk. City parts that are not whole
 *      inside the window are drawn as the real building art (zoomed in) so towns continue over the window edge. Nothing in the ghost is an entity: it
 *      cannot be selected, and a click on it is a move target (roam.js sends the group there by hops; the window follows).
 *   2. FOG OF WAR (gentle): a persistent discovered grid, 1 byte per 2x2 tiles (saved as run lengths), plus a live visibility field from the sight of
 *      your units and buildings. Undiscovered = a soft blue-grey mist with feathered edges (never black; K.hint is how much land shape shows through),
 *      discovered but not in sight = lightly dimmed, in sight = clear. Hostile units are drawn only in sight.
 *   3. MINIMAP of the world: the baked classes at one pixel per cell (the "overview"), the discovered mask, cities, your units and buildings, the camera.
 *
 * Everything keys on GLOBAL tile coordinates; the window origin only enters when a texture is drawn. Deterministic: a ghost chunk is a pure function of
 * (world, seed, chunk), checksummed by E.chunkSum. Loaded after window.js and before roam.js; inert unless PE_ROAM is active.
 */
(function (root) {
  'use strict';
  var PW = root.PE_WINDOW, doc = root.document; if (!PW) return;
  var K = {
    px: 4,              /* texture pixels per tile */
    sightMul: 2.0,      /* a km-scale world: units and buildings see this many times their engine sight radius */
    hint: 0.14,         /* TUNING KNOB: how much land shape shows through the undiscovered mist (0 = fully misted, 0.3 = plainly readable) */
    dim: 0.22,          /* discovered but out of sight: how dark (alpha) */
    homeR: 36,          /* the home region is discovered at the start (tiles) */
    ext: 800,           /* how far past the global map the camera may look (tiles) */
    zmin: 0.3,          /* lowest zoom in the roam world */
    spriteZoom: 0.55,   /* below this the ghost cities are footprints only (cheaper far-out style) */
    texMax: 240, texPerFrame: 4, texBudgetMs: 6,
    fogN: 256, fogEvery: 0.25,
    mm: 128, mmRegion: 560
  };
  var E = root.PE_ENDLESS = { K: K, stats: { ghostMs: 0, chunks: 0, built: 0, buildMs: 0, missing: 0, fogMs: 0, fogRuns: 0, sprites: 0, cityMs: 0 } };
  var now = function () { return root.performance ? root.performance.now() : Date.now(); };
  var hash2 = PW.hash2, vn = PW.vn;
  function clampn(v, a, b) { return v < a ? a : v > b ? b : v; }
  function tt(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function hex(h) { return [parseInt(h.substr(1, 2), 16), parseInt(h.substr(3, 2), 16), parseInt(h.substr(5, 2), 16)]; }
  var PALS = null;
  function pals() { if (!PALS) PALS = { g: GRASS.map(hex), d: DIRT.map(hex), s: SAND.map(hex) }; return PALS; }
  E.on = function () { var r = root.PE_ROAM; return !!(r && r.active && r.ready && PW.state()); };
  var HIL = [0, 0, 0, 0, 0.1, 1.0, 1.7, 2.2], FOR = [0, 0, 0, 0.08, 0.75, 0.25, 0.1, 0];

  /* ---------------------------------------------------------------- terrain sampling (inside the global map, and endlessly beyond it) ---------------------------------------------------------------- */
  function inG(st, x, y) { return x >= 0 && y >= 0 && x < st.G && y < st.G; }
  function outTile(st, x, y, o) {
    var kd = PW.baseKind(st, x, y);
    o.dc = 0;
    if (kd === 1) { o.t = 2; o.e = 0; o.fd = 0; o.ci = 0; o.fl = 0; o.wd = clampn(Math.round(70 + vn(x * 0.06, y * 0.06, 13) * 150), 60, 255); return; }
    if (kd === 2) {      /* the wilderness: a wall of rock, with forested foothills where it meets the land (as window.js genChunk) */
      var foot = PW.baseKind(st, x - 3, y) === 0 || PW.baseKind(st, x + 3, y) === 0 || PW.baseKind(st, x, y - 3) === 0 || PW.baseKind(st, x, y + 3) === 0;
      o.wd = 0;
      if (foot && vn(x * 0.2, y * 0.2, 51) > 0.3) { o.t = 0; o.e = 1; o.fd = 255; o.ci = clampn(Math.round(vn(x * 0.3, y * 0.3, 3) * 3), 0, 6); o.fl = 0; }
      else { o.t = 1; o.e = 2; o.fd = 0; o.ci = clampn(Math.round(vn(x * 0.3, y * 0.3, 3) * 4), 0, 4); o.fl = 4; }
      return;
    }
    /* land beyond a small global map (the #roam demo): the baked class of the cell, without rivers or sites */
    var w = st.world, fx = st.c0x + (x + 0.5) / st.F, fy = st.c0y + (y + 0.5) / st.F, i = Math.floor(fx), j = Math.floor(fy);
    var c = (i < 0 || j < 0 || i >= w.W || j >= w.H) ? 3 : w.terrain[j * w.W + i]; if (c > 7) c = 3;
    var hil = HIL[c] + (vn(x * 0.08, y * 0.08, 21) - 0.5), fo = FOR[c];
    o.t = 0; o.e = hil > 1.8 ? 2 : hil > 1.05 ? 1 : 0; o.fl = (c >= 6 && o.e === 2) ? 4 : 0; o.wd = 0;
    if (o.fl) { o.t = 1; o.ci = clampn(Math.round(vn(x * 0.3, y * 0.3, 3) * 4), 0, 4); o.fd = 0; return; }
    var nn = vn(x * 0.09, y * 0.09, 4) * 0.34 + vn(x * 0.17, y * 0.17, 1) * 0.44 + vn(x * 0.46, y * 0.46, 2) * 0.22; nn = clampn((nn - 0.5) * 1.45 + 0.55, 0, 1);
    o.ci = clampn(Math.round(nn * 6 + (hash2(x, y, 5) - 0.5) * 0.8), 0, 6);
    o.fd = clampn(Math.round(255 * (fo + (vn(x * 0.1, y * 0.1, 31) - 0.5) * 0.6 + (vn(x * 0.3, y * 0.3, 32) - 0.5) * 0.2)), 0, 255);
  }
  function samp(st, x, y, o) {
    if (inG(st, x, y)) {
      var cx = (x / st.CH) | 0, cy = (y / st.CH) | 0;
      if (!st.built[cy * st.NC + cx]) PW.genChunk(st, cx, cy);
      var gi = y * st.G + x; o.t = st.T[gi]; o.e = st.E[gi]; o.fd = st.FD[gi]; o.wd = st.WD[gi]; o.ci = st.CI[gi]; o.dc = st.DC[gi]; o.fl = st.FL[gi]; return o;
    }
    outTile(st, x, y, o); return o;
  }
  E.sample = function (gx, gy) { var o = {}; samp(PW.state(), gx | 0, gy | 0, o); return o; };
  /* a checksum of a ghost chunk's terrain, valid inside and outside the global map: determinism test */
  E.chunkSum = function (cx, cy) {
    var st = PW.state(), CH = st.CH, o = {}, s = 2166136261, x, y;
    for (y = cy * CH; y < cy * CH + CH; y++) for (x = cx * CH; x < cx * CH + CH; x++) {
      samp(st, x, y, o); s = Math.imul(s ^ o.t, 16777619); s = Math.imul(s ^ o.e, 16777619); s = Math.imul(s ^ o.fd, 16777619); s = Math.imul(s ^ o.wd, 16777619); s = Math.imul(s ^ o.ci, 16777619); s = Math.imul(s ^ o.fl, 16777619);
    }
    return s >>> 0;
  };
  /* "At sea", "The Wilds", or '' (land): the place the HUD names when no settlement is near */
  E.where = function (gx, gy) {
    var st = PW.state(), o = {}; gx = Math.round(gx); gy = Math.round(gy); samp(st, gx, gy, o);
    if (o.t === 2 && !(o.fl & 1)) return 'sea';
    if (PW.baseKind(st, gx, gy) === 2 || PW.baseKind(st, gx - 5, gy) === 2 || PW.baseKind(st, gx + 5, gy) === 2 || PW.baseKind(st, gx, gy - 5) === 2 || PW.baseKind(st, gx, gy + 5) === 2) return 'wilds';
    return '';
  };

  /* ---------------------------------------------------------------- the overview: the baked world, one pixel per 4 tiles ---------------------------------------------------------------- */
  var OV = null, OVS = 4;
  var CLS = [[58, 104, 154], [84, 132, 172], [74, 122, 168], [112, 148, 78], [64, 100, 52], [134, 130, 84], [124, 116, 104], [228, 232, 236]];
  function buildOverview(st) {
    var n = Math.ceil(st.G / OVS), cv = doc.createElement('canvas'); cv.width = cv.height = n;
    var c = cv.getContext('2d'), img = c.createImageData(n, n), d = img.data, w = st.world, i, j;
    for (j = 0; j < n; j++) for (i = 0; i < n; i++) {
      var gx = i * OVS + OVS / 2, gy = j * OVS + OVS / 2, fx = st.c0x + gx / st.F, fy = st.c0y + gy / st.F, ci = Math.floor(fx), cj = Math.floor(fy), k = 255, col;
      if (ci >= 0 && cj >= 0 && ci < w.W && cj < w.H) k = w.terrain[cj * w.W + ci];
      var kd = PW.baseKind(st, gx, gy);
      if (kd === 2) col = [100, 94, 86]; else if (kd === 1) col = [58, 104, 154]; else col = CLS[k > 7 ? 3 : k];
      var j2 = ((hash2(i, j, 91) - 0.5) * 8) | 0, q = (j * n + i) * 4;
      d[q] = clampn(col[0] + j2, 0, 255); d[q + 1] = clampn(col[1] + j2, 0, 255); d[q + 2] = clampn(col[2] + j2, 0, 255); d[q + 3] = 255;
    }
    c.putImageData(img, 0, 0);
    c.strokeStyle = 'rgba(96,150,196,.9)'; c.lineWidth = 1; c.beginPath();
    st.segs.forEach(function (s) { c.moveTo(s.ax / OVS, s.ay / OVS); c.lineTo(s.bx / OVS, s.by / OVS); }); c.stroke();
    return { cv: cv, n: n };
  }
  function ov() { var st = PW.state(); if (!OV || OV.st !== st) { var o = buildOverview(st); o.st = st; OV = o; } return OV; }

  /* ---------------------------------------------------------------- ghost chunk textures ---------------------------------------------------------------- */
  var TEX = new Map(), TMP = { t: 0, e: 0, fd: 0, wd: 0, ci: 0, dc: 0, fl: 0 }, TEXST = null;
  var PCOL = { house: [150, 92, 62], stonewall: [128, 124, 116], gate: [92, 80, 66], tower: [158, 154, 146], castle: [176, 170, 156], barracks: [188, 180, 164], market: [184, 140, 80], farm: [176, 156, 72], mill: [150, 116, 84], woodyard: [112, 86, 54] };
  function buildTex(st, cx, cy) {
    var t0 = now(), CH = st.CH, PX = K.px, N = CH + 2, M = N + 2, S = N * PX, P = pals(), o = TMP, i, j, k;
    var x0 = cx * CH - 2, y0 = cy * CH - 2;                              /* array tile i <-> global x0 + i; the texture covers array tiles 1..N (the chunk plus one tile all round) */
    var wt = new Uint8Array(M * M), wdv = new Uint8Array(M * M), rv = new Uint8Array(M * M), ev = new Uint8Array(M * M), ro = new Uint8Array(M * M), fdv = new Uint8Array(M * M), lc = new Uint8Array(M * M * 3), sh = new Int8Array(M * M);
    for (j = 0; j < M; j++) for (i = 0; i < M; i++) {
      k = j * M + i; samp(st, x0 + i, y0 + j, o);
      ev[k] = o.e; fdv[k] = o.fd;
      if (o.t === 2) { wt[k] = 1; wdv[k] = o.wd; rv[k] = (o.fl & 1) ? 1 : 0; continue; }
      var b = o.t === 0 ? P.g[o.ci % 7] : o.t === 1 ? P.d[o.ci % 5] : P.s[o.ci % 4], r = b[0], g = b[1], bl = b[2];
      if (o.fl & 4) { ro[k] = 1; r = r * 0.35 + 122 * 0.65; g = g * 0.35 + 118 * 0.65; bl = bl * 0.35 + 110 * 0.65; if (o.e === 2) { r += 14; g += 14; bl += 14; } }
      else if (o.e === 1) { r *= 1.05; g *= 1.04; bl *= 1.0; }
      else if (o.e === 2) { r = r * 0.8 + 150 * 0.2; g = g * 0.8 + 146 * 0.2; bl = bl * 0.8 + 134 * 0.2; }
      if (o.fd > 90 && !(o.fl & 4)) { var f = (o.fd - 90) / 165 * 0.34; r = r * (1 - f) + 44 * f; g = g * (1 - f) + 78 * f; bl = bl * (1 - f) + 36 * f; }
      lc[k * 3] = r; lc[k * 3 + 1] = g; lc[k * 3 + 2] = bl;
    }
    for (j = 1; j < M - 1; j++) for (i = 1; i < M - 1; i++) { k = j * M + i; sh[k] = clampn((ev[k - 1] + ev[k - M] - ev[k + 1] - ev[k + M]) * 6, -26, 26); }
    var cv = doc.createElement('canvas'); cv.width = cv.height = S; var c = cv.getContext('2d'), img = c.createImageData(S, S), d = img.data;
    var px, py, q = 0, s0 = (cx * CH - 1) * PX, s1 = (cy * CH - 1) * PX;
    for (py = 0; py < S; py++) {
      var sv = (py + 0.5) / PX + 0.5, j0 = Math.floor(sv), fv = sv - j0;
      for (px = 0; px < S; px++, q += 4) {
        var su = (px + 0.5) / PX + 0.5, i0 = Math.floor(su), fu = su - i0, a = j0 * M + i0, b2 = a + 1, c2 = a + M, d2 = c2 + 1;
        var w00 = (1 - fu) * (1 - fv), w10 = fu * (1 - fv), w01 = (1 - fu) * fv, w11 = fu * fv;
        var wv = w00 * wt[a] + w10 * wt[b2] + w01 * wt[c2] + w11 * wt[d2], R, G, B;
        var gr = ((Math.imul((px + s0) | 0, 73856093) ^ Math.imul((py + s1) | 0, 19349663)) >>> 11 & 15) - 7.5;
        if (wv > 0.5) {
          var ww0 = w00 * wt[a], ww1 = w10 * wt[b2], ww2 = w01 * wt[c2], ww3 = w11 * wt[d2], ws = ww0 + ww1 + ww2 + ww3;
          var dep = (ww0 * wdv[a] + ww1 * wdv[b2] + ww2 * wdv[c2] + ww3 * wdv[d2]) / ws, rvf = (ww0 * rv[a] + ww1 * rv[b2] + ww2 * rv[c2] + ww3 * rv[d2]) / ws;
          var tn = clampn((dep - 60) / 195, 0, 1);
          R = 96 - 58 * tn; G = 152 - 68 * tn; B = 188 - 60 * tn;
          if (rvf > 0.5) { R = 80; G = 134; B = 178; }
          if (wv < 0.6) { var fo = (0.6 - wv) / 0.1 * 0.18; R += (200 - R) * fo; G += (214 - G) * fo; B += (222 - B) * fo; }
          R += gr * 0.4; G += gr * 0.4; B += gr * 0.5;
        } else {
          var l0 = w00 * (1 - wt[a]), l1 = w10 * (1 - wt[b2]), l2 = w01 * (1 - wt[c2]), l3 = w11 * (1 - wt[d2]), ls = l0 + l1 + l2 + l3 || 1, a3 = a * 3, b3 = b2 * 3, c3 = c2 * 3, d3 = d2 * 3;
          R = (l0 * lc[a3] + l1 * lc[b3] + l2 * lc[c3] + l3 * lc[d3]) / ls; G = (l0 * lc[a3 + 1] + l1 * lc[b3 + 1] + l2 * lc[c3 + 1] + l3 * lc[d3 + 1]) / ls; B = (l0 * lc[a3 + 2] + l1 * lc[b3 + 2] + l2 * lc[c3 + 2] + l3 * lc[d3 + 2]) / ls;
          var shd = (l0 * sh[a] + l1 * sh[b2] + l2 * sh[c2] + l3 * sh[d2]) / ls; R += shd; G += shd; B += shd;
          if (wv > 0.3) { var rk = (l0 * ro[a] + l1 * ro[b2] + l2 * ro[c2] + l3 * ro[d2]) / ls; if (rk < 0.5) { var sb = (wv - 0.3) / 0.2 * 0.8; R += (204 - R) * sb; G += (190 - G) * sb; B += (124 - B) * sb; } }
          R += gr * 0.6; G += gr * 0.6; B += gr * 0.6;
        }
        d[q] = R; d[q + 1] = G; d[q + 2] = B; d[q + 3] = 255;
      }
    }
    /* forest canopy: dark blobs (2 x 2 px) scattered by the density layer; bilinear scaling turns them into soft tree clumps */
    for (j = 1; j <= N; j++) for (i = 1; i <= N; i++) {
      k = j * M + i; var fd = fdv[k]; if (fd <= 90 || wt[k] || ro[k]) continue;
      var nd = (fd - 90) / 165 * 3.3, gx = x0 + i, gy = y0 + j, nn = Math.floor(nd) + (hash2(gx, gy, 61) < nd - Math.floor(nd) ? 1 : 0);
      for (var z = 0; z < nn; z++) {
        var h = Math.imul(Math.imul(gx, 73856093) ^ Math.imul(gy, 19349663) ^ Math.imul(z + 1, 83492791), 2246822519); h ^= h >>> 15;
        var tx = (i - 1) * PX + ((h >>> 3) % (PX - 1)), ty = (j - 1) * PX + ((h >>> 7) % (PX - 1)), v = (h >>> 11) & 15;
        for (var yy = 0; yy < 2; yy++) for (var xx = 0; xx < 2; xx++) {
          var qq = ((ty + yy) * S + tx + xx) * 4, hl = (xx === 0 && yy === 0) ? 16 : 0;
          d[qq] = 30 + v + hl; d[qq + 1] = 62 + v + hl * 1.4; d[qq + 2] = 26 + v * 0.5 + hl * 0.5;
        }
      }
    }
    /* settlements: footprints of every part of the cities that touch this chunk (the real art takes over zoomed in) */
    if (cx >= 0 && cy >= 0 && cx < st.NC && cy < st.NC) {
      var sites = st.siteB.get(cy * st.NC + cx) || [], t1 = now();
      sites.forEach(function (s) {
        PW.cityOf(st, s).parts.forEach(function (p) {
          var col = PCOL[p.type] || PCOL.house, ax = (p.x - (cx * CH - 1)) * PX, ay = (p.y - (cy * CH - 1)) * PX, sz = p.size * PX;
          if (ax >= S || ay >= S || ax + sz <= 0 || ay + sz <= 0) return;
          for (var yy = Math.max(0, ay); yy < Math.min(S, ay + sz); yy++) for (var xx = Math.max(0, ax); xx < Math.min(S, ax + sz); xx++) {
            var qq = (yy * S + xx) * 4, edge = (xx >= ax + sz - 1 || yy >= ay + sz - 1) ? 0.72 : 1;
            d[qq] = col[0] * edge; d[qq + 1] = col[1] * edge; d[qq + 2] = col[2] * edge;
          }
        });
      });
      E.stats.cityMs += now() - t1;
    }
    c.putImageData(img, 0, 0);
    E.stats.built++; E.stats.buildMs += now() - t0;
    return { cv: cv };
  }
  function getTex(st, cx, cy, mayBuild) {
    var key = cx + ',' + cy, t = TEX.get(key);
    if (t) { TEX.delete(key); TEX.set(key, t); return t; }
    if (!mayBuild) return null;
    t = buildTex(st, cx, cy); TEX.set(key, t);
    if (TEX.size > K.texMax) { var it = TEX.keys().next().value; TEX.delete(it); }
    return t;
  }
  /* the camera as a GLOBAL tile (the view centre), ignoring hills */
  function camTile(st) { var lx = (camY / TH2 + camX / TW2) / 2, ly = (camY / TH2 - camX / TW2) / 2; return { x: lx + st.ox, y: ly + st.oy, lx: lx, ly: ly }; }
  E.camTile = function () { return camTile(PW.state()); };
  function tileOf(X, Y) { return [(Y / TH2 + X / TW2) / 2, (Y / TH2 - X / TW2) / 2]; }

  E.drawGround = function (c, L, R, T, B, zoom) {
    var st = PW.state(), t0 = now(), ox = st.ox, oy = st.oy, CH = st.CH, W = st.WIN, i, j;
    if (TEXST !== st) { TEX.clear(); TEXST = st; }
    var q = [tileOf(L, T), tileOf(R, T), tileOf(L, B), tileOf(R, B)], mnx = 1e9, mxx = -1e9, mny = 1e9, mxy = -1e9;
    q.forEach(function (p) { mnx = Math.min(mnx, p[0]); mxx = Math.max(mxx, p[0]); mny = Math.min(mny, p[1]); mxy = Math.max(mxy, p[1]); });
    var c0 = Math.floor((mnx + ox) / CH), c1 = Math.floor((mxx + ox) / CH), r0 = Math.floor((mny + oy) / CH), r1 = Math.floor((mxy + oy) / CH), ct = camTile(st), list = [];
    for (j = r0; j <= r1; j++) for (i = c0; i <= c1; i++) {
      var lx0 = i * CH - ox, ly0 = j * CH - oy;
      if (lx0 >= 0 && ly0 >= 0 && lx0 + CH <= W && ly0 + CH <= W) continue;            /* wholly inside the window: the engine draws it */
      var bx0 = (lx0 - ly0 - CH) * TW2, bx1 = (lx0 - ly0 + CH) * TW2, by0 = (lx0 + ly0) * TH2, by1 = (lx0 + ly0 + 2 * CH) * TH2;
      if (bx1 < L || bx0 > R || by1 < T || by0 > B) continue;
      list.push({ cx: i, cy: j, d: Math.abs(i * CH + CH / 2 - ct.x) + Math.abs(j * CH + CH / 2 - ct.y) });
    }
    list.sort(function (a, b) { return a.d - b.d; });
    var built = 0, missing = 0, tb = now();
    list.forEach(function (e) {
      var may = built < K.texPerFrame && now() - tb < K.texBudgetMs, was = TEX.has(e.cx + ',' + e.cy);
      e.tex = getTex(st, e.cx, e.cy, may); if (!e.tex) missing++; else if (!was) built++;
    });
    c.save(); c.imageSmoothingEnabled = true;
    if (missing) {                                                                   /* the overview stands in for chunks still being painted */
      var o = ov(); c.save(); c.transform(TW2 * OVS, TH2 * OVS, -TW2 * OVS, TH2 * OVS, (oy - ox) * TW2, (-ox - oy) * TH2); c.drawImage(o.cv, 0, 0); c.restore();
    }
    var PX = K.px;
    list.forEach(function (e) {
      if (!e.tex) return;
      var lx0 = e.cx * CH - 1 - ox, ly0 = e.cy * CH - 1 - oy;
      c.save(); c.transform(TW2 / PX, TH2 / PX, -TW2 / PX, TH2 / PX, (lx0 - ly0) * TW2, (lx0 + ly0) * TH2); c.drawImage(e.tex.cv, 0, 0); c.restore();
    });
    c.restore();
    var s = E.stats; s.chunks = list.length; s.missing = missing; s.ghostMs = now() - t0;
  };

  /* ghost city art: the parts that are not WHOLLY inside the window (the engine holds those), as building-shaped objects for the depth-sorted pass */
  var FB = 900000000;
  function fake(p) {
    var D = DEFS[p.type]; if (!D) return null;
    return { kind: 'bld', id: FB++, team: 1, type: p.type, tx: 0, ty: 0, size: p.size, hh: D.hh, hp: 1, maxhp: 1, done: true, progress: 1, paidCost: null, queue: [], garrison: [], gcap: 0, rally: null, rallyRes: null, flash: 0, alertT: 0, popT: 0, smk: 0, cd: 1, cx: 0, cy: 0, dead: false, scenery: true, ghostPart: true, axis: p.axis, role: p.role, gx: 0, gy: 0, amt: 300 };
  }
  var fbList = [];
  E.ghostB = function (L, R, T, B, zoom) {
    fbList.length = 0; if (zoom < K.spriteZoom) { E.stats.sprites = 0; return fbList; }
    var st = PW.state(), ox = st.ox, oy = st.oy, W = st.WIN, newCity = 0, tc = now();
    for (var i = 0; i < st.sites.length; i++) {
      var s = st.sites[i], lx = s.gx - ox, ly = s.gy - oy, sx = (lx - ly) * TW2, sy = (lx + ly) * TH2, m = 30 * TW2;
      if (sx + m < L || sx - m > R || sy + 30 * TH2 < T || sy - 30 * TH2 > B) continue;
      if (!st.cities.has(s.idx)) { if (newCity >= 2 || now() - tc > 6) continue; newCity++; }
      var ps = PW.cityOf(st, s).parts;
      for (var k = 0; k < ps.length; k++) {
        var p = ps[k];
        if (p.x >= ox && p.y >= oy && p.x + p.size <= ox + W && p.y + p.size <= oy + W) continue;      /* whole inside the window: the engine's own scenery */
        var px = ((p.x - ox) - (p.y - oy)) * TW2, py = ((p.x - ox) + (p.y - oy)) * TH2;
        if (px < L - 90 || px > R + 90 || py < T - 90 || py > B + 160) continue;
        var f = p.fb || (p.fb = fake(p)); if (!f) continue;
        f.tx = p.x - ox; f.ty = p.y - oy; f.cx = f.tx + p.size / 2; f.cy = f.ty + p.size / 2; f.gx = f.cx; f.gy = f.cy; fbList.push(f);
      }
    }
    E.stats.sprites = fbList.length; return fbList;
  };

  /* ---------------------------------------------------------------- fog of war ---------------------------------------------------------------- */
  var F = null;
  function fogFor(st) {
    if (F && F.st === st) return F;
    var CW = Math.ceil(st.G / 2), CM = Math.ceil(st.G / 8), N = K.fogN, cv = doc.createElement('canvas'); cv.width = cv.height = N;
    F = { st: st, CW: CW, CM: CM, disc: new Uint8Array(CW * CW), coarse: new Uint8Array(CM * CM), N: N, vis: new Float32Array(N * N), ci0: 0, cj0: 0, cv: cv, cx: cv.getContext('2d'), img: null, next: 0, dirty: true, nDisc: 0, t: -1, ready: false };
    F.img = F.cx.createImageData(N, N); return F;
  }
  function setDisc(f, ci, cj) {
    if (ci < 0 || cj < 0 || ci >= f.CW || cj >= f.CW) return;
    var k = cj * f.CW + ci; if (f.disc[k]) return; f.disc[k] = 1; f.nDisc++; f.coarse[(cj >> 2) * f.CM + (ci >> 2)] = 1; f.dirty = true;
  }
  function discAt(f, ci, cj) { return f.disc[clampn(cj, 0, f.CW - 1) * f.CW + clampn(ci, 0, f.CW - 1)]; }
  E.discovered = function (gx, gy) { var f = F; if (!f) return true; return !!discAt(f, Math.floor(gx / 2), Math.floor(gy / 2)); };
  /* reveal a disc (tiles) for good: the home region at the start, a scout's report */
  E.discoverDisc = function (gx, gy, r) {
    var f = fogFor(PW.state()), cx = gx / 2, cy = gy / 2, rc = r / 2;
    for (var j = Math.floor(cy - rc - 1); j <= Math.ceil(cy + rc + 1); j++) for (var i = Math.floor(cx - rc - 1); i <= Math.ceil(cx + rc + 1); i++) if (Math.hypot(i + 0.5 - cx, j + 0.5 - cy) <= rc) setDisc(f, i, j);
    f.next = 0;
  };
  function light(f, gx, gy, r) {
    var cx = gx / 2, cy = gy / 2, rc = r / 2, N = f.N, vis = f.vis, i, j;
    for (j = Math.floor(cy - rc - 1); j <= Math.ceil(cy + rc + 1); j++) for (i = Math.floor(cx - rc - 1); i <= Math.ceil(cx + rc + 1); i++) {
      var d = Math.hypot(i + 0.5 - cx, j + 0.5 - cy); if (d > rc + 0.75) continue;
      var v = clampn((rc + 0.75 - d) / 1.5, 0, 1); if (v > 0.3) setDisc(f, i, j);
      var li = i - f.ci0, lj = j - f.cj0; if (li >= 0 && lj >= 0 && li < N && lj < N) { var k = lj * N + li; if (v > vis[k]) vis[k] = v; }
    }
  }
  function sightU(u) { try { return sightOf(u) * K.sightMul; } catch (_) { return 6 * K.sightMul; } }
  function refresh() {
    var st = PW.state(), f = fogFor(st), t0 = now(), N = f.N, ox = st.ox, oy = st.oy, i, j, ct = camTile(st);
    f.ci0 = Math.floor(ct.x / 2) - N / 2; f.cj0 = Math.floor(ct.y / 2) - N / 2; f.vis.fill(0);
    for (i = 0; i < units.length; i++) { var u = units[i]; if (u.dead || u.garrisoned || u.team !== 0) continue; light(f, u.x + ox, u.y + oy, sightU(u)); }
    for (i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead || b.team !== 0 || !b.done || b.scenery) continue; light(f, b.cx + ox, b.cy + oy, ((BSIGHT[b.type] || 6) + b.size / 2) * K.sightMul); }
    var d = f.img.data, mist = 1 - K.hint, dim = K.dim, vis = f.vis, ci0 = f.ci0, cj0 = f.cj0, CW = f.CW, disc = f.disc, M = [160, 176, 194], D = [18, 26, 38], k = 0;
    function dv(ci, cj) { return disc[clampn(cj, 0, CW - 1) * CW + clampn(ci, 0, CW - 1)]; }
    for (j = 0; j < N; j++) for (i = 0; i < N; i++, k++) {
      var ci = ci0 + i, cj = cj0 + j;
      var dd = (dv(ci - 1, cj - 1) + 2 * dv(ci, cj - 1) + dv(ci + 1, cj - 1) + 2 * dv(ci - 1, cj) + 4 * dv(ci, cj) + 2 * dv(ci + 1, cj) + dv(ci - 1, cj + 1) + 2 * dv(ci, cj + 1) + dv(ci + 1, cj + 1)) / 16;
      var mod = 0.94 + 0.06 * hash2(ci, cj, 17), aM = mist * (1 - dd) * mod, aD = dim * dd * (1 - Math.min(1, vis[k] * 1.1)), a = aM + aD * (1 - aM), q = k * 4;
      if (a < 0.004) { d[q + 3] = 0; continue; }
      var wm = aM / (aM + aD * (1 - aM) + 1e-6);
      d[q] = M[0] * wm + D[0] * (1 - wm); d[q + 1] = M[1] * wm + D[1] * (1 - wm); d[q + 2] = M[2] * wm + D[2] * (1 - wm); d[q + 3] = a * 255;
    }
    f.cx.putImageData(f.img, 0, 0); f.ready = true; E.stats.fogMs = now() - t0; E.stats.fogRuns++;
  }
  E.refresh = function () { if (E.on()) { refresh(); var f = fogFor(PW.state()); f.next = (typeof time !== 'undefined' ? time : 0) + K.fogEvery; } };
  E.update = function () {
    var st = PW.state(), f = fogFor(st), tm = typeof time !== 'undefined' ? time : 0; if (tm < f.t) f.next = 0; f.t = tm;
    if (tm >= f.next) { f.next = tm + K.fogEvery; refresh(); }
    mmCheck();
  };
  E.drawFog = function (c) {
    var st = PW.state(), f = fogFor(st); if (!f.ready) refresh();
    var ct = camTile(st); if (Math.abs(ct.x / 2 - (f.ci0 + f.N / 2)) > f.N * 0.2 || Math.abs(ct.y / 2 - (f.cj0 + f.N / 2)) > f.N * 0.2) { refresh(); f.next = (typeof time !== 'undefined' ? time : 0) + K.fogEvery; }
    var lx0 = 2 * f.ci0 - st.ox, ly0 = 2 * f.cj0 - st.oy;
    c.save(); c.imageSmoothingEnabled = true; c.transform(2 * TW2, 2 * TH2, -2 * TW2, 2 * TH2, (lx0 - ly0) * TW2, (lx0 + ly0) * TH2); c.drawImage(f.cv, 0, 0); c.restore();
  };
  /* in sight right now? (local tile coordinates) */
  E.sees = function (lx, ly) {
    var st = PW.state(), f = F; if (!f) return true;
    var i = Math.floor((lx + st.ox) / 2) - f.ci0, j = Math.floor((ly + st.oy) / 2) - f.cj0;
    return i >= 0 && j >= 0 && i < f.N && j < f.N && f.vis[j * f.N + i] > 0.5;
  };
  /* hostile units and wild game are drawn and picked only in sight */
  E.hides = function (e) {
    if (!F || e.team === 0 || !E.on()) return false;
    if (e.kind === 'unit') return !E.sees(e.x, e.y);
    if (e.animal) return !E.sees(e.gx, e.gy);
    return false;
  };
  E.exportFog = function () {
    var f = F; if (!f) return null; var runs = [], cur = 0, n = 0, d = f.disc;
    for (var k = 0; k < d.length; k++) { if (d[k] === cur) n++; else { runs.push(n); cur = d[k]; n = 1; } }
    runs.push(n); return { v: 1, G: f.st.G, CW: f.CW, runs: runs };
  };
  E.importFog = function (o) {
    var st = PW.state(), f = fogFor(st); if (!o || o.v !== 1 || o.CW !== f.CW) return false;
    f.disc.fill(0); f.coarse.fill(0); f.nDisc = 0; var k = 0, cur = 0;
    o.runs.forEach(function (n) { if (cur) for (var q = 0; q < n; q++) { f.disc[k + q] = 1; f.nDisc++; } k += n; cur ^= 1; });
    for (var j = 0; j < f.CW; j++) for (var i = 0; i < f.CW; i++) if (f.disc[j * f.CW + i]) f.coarse[(j >> 2) * f.CM + (i >> 2)] = 1;
    f.dirty = true; f.next = 0; return true;
  };
  E.fogInfo = function () { var f = fogFor(PW.state()); return { cells: f.CW, discovered: f.nDisc, share: f.nDisc / (f.CW * f.CW) }; };
  E.begin = function (o) {
    o = o || {}; F = null; OV = null; TEX.clear(); TEXST = null; var st = PW.state(); fogFor(st); ov();
    if (o.fog) E.importFog(o.fog);
    if (o.home && (!o.fog || o.fresh)) E.discoverDisc(o.home.x, o.home.y, K.homeR);
    mm.mode = 'world'; mm.dirty = true; mmInit(); refresh(); fogFor(st).next = (typeof time !== 'undefined' ? time : 0) + K.fogEvery;
  };

  /* ---------------------------------------------------------------- camera ---------------------------------------------------------------- */
  E.clampCam = function () {
    var st = PW.state(), x = (camY / TH2 + camX / TW2) / 2, y = (camY / TH2 - camX / TW2) / 2, lo = -st.ox - K.ext, hi = st.G - st.ox + K.ext, cx = clampn(x, lo, hi), cy = clampn(y, -st.oy - K.ext, st.G - st.oy + K.ext);
    if (cx !== x || cy !== y) { camX = (cx - cy) * TW2; camY = (cx + cy) * TH2; }
  };
  E.zoomMin = function () { return K.zmin; };

  /* ---------------------------------------------------------------- minimap of the world ---------------------------------------------------------------- */
  var mm = { mode: 'world', size: 0, base: null, fogC: null, dirty: true, btn: null, lastBase: 0, view: null, inited: false, saved: null };
  function mmInit() {
    if (mm.inited) return; mm.inited = true;
    var cv = doc.getElementById('mm'), wrap = doc.getElementById('mmWrap'); if (!cv || !wrap) return;
    mm.saved = { w: cv.width, h: cv.height };
    var css = doc.createElement('style');
    css.textContent = '#mmZoom{position:absolute;left:5px;bottom:5px;width:22px;height:22px;border-radius:11px;font:700 14px/20px Palatino,Georgia,serif;color:#fff3d0;background:rgba(10,14,9,.82);border:1px solid #c9a253;text-align:center;padding:0;cursor:pointer;touch-action:manipulation}';
    doc.head.appendChild(css);
    var b = doc.createElement('button'); b.id = 'mmZoom'; b.type = 'button'; b.textContent = '+'; b.title = tt('Zoom the minimap');
    b.addEventListener('pointerdown', function (ev) { ev.stopPropagation(); });
    b.addEventListener('click', function (ev) { ev.stopPropagation(); E.mmToggle(); });
    wrap.appendChild(b); mm.btn = b;
  }
  E.mmToggle = function (mode) { mm.mode = mode || (mm.mode === 'world' ? 'region' : 'world'); mm.dirty = true; if (mm.btn) mm.btn.textContent = mm.mode === 'world' ? '+' : '−'; return mm.mode; };
  E.mmMode = function () { return mm.mode; };
  function mmCheck() {
    var cv = doc.getElementById('mm'); if (!cv) return;
    if (cv.width !== K.mm || cv.height !== K.mm) { cv.width = cv.height = K.mm; mm.dirty = true; }
  }
  function mmViewBox(st) {
    if (mm.mode === 'world') return { x0: 0, y0: 0, span: st.G };
    var ct = camTile(st), s = K.mmRegion; return { x0: ct.x - s / 2, y0: ct.y - s / 2, span: s };
  }
  function mmBase(st, v, S) {
    var c = mm.base.getContext('2d'), k = S / v.span, o = ov(), f = fogFor(st);
    c.setTransform(1, 0, 0, 1, 0, 0); c.fillStyle = '#3a6a99'; c.fillRect(0, 0, S, S);
    c.imageSmoothingEnabled = true; c.setTransform(k * OVS, 0, 0, k * OVS, -v.x0 * k, -v.y0 * k); c.drawImage(o.cv, 0, 0);
    /* the discovered mask: mist where undiscovered (8 tiles a pixel, smoothed) */
    if (!mm.fogC) { mm.fogC = doc.createElement('canvas'); mm.fogC.width = mm.fogC.height = f.CM; mm.fogImg = mm.fogC.getContext('2d').createImageData(f.CM, f.CM); }
    if (f.dirtyMM !== false) {
      var d = mm.fogImg.data, mist = (1 - K.hint * 0.8) * 255;
      for (var i = 0; i < f.coarse.length; i++) { var q = i * 4; d[q] = 168; d[q + 1] = 182; d[q + 2] = 198; d[q + 3] = f.coarse[i] ? 0 : mist; }
      mm.fogC.getContext('2d').putImageData(mm.fogImg, 0, 0); f.dirtyMM = false;
    }
    c.setTransform(k * 8, 0, 0, k * 8, -v.x0 * k, -v.y0 * k); c.drawImage(mm.fogC, 0, 0);
    c.setTransform(1, 0, 0, 1, 0, 0);
  }
  /* returns true when the roam minimap drew (index.html's renderMM then does nothing) */
  E.drawMM = function (c, cv) {
    if (!E.on()) { if (mm.saved && cv && (cv.width !== mm.saved.w || cv.height !== mm.saved.h) && mm.restored !== true) { cv.width = mm.saved.w; cv.height = mm.saved.h; mm.restored = true; } return false; }
    mm.restored = false; mmInit(); mmCheck();
    var st = PW.state(), S = cv.width, f = fogFor(st), v = mmViewBox(st), k = S / v.span, i;
    if (!mm.base || mm.base.width !== S) { mm.base = doc.createElement('canvas'); mm.base.width = mm.base.height = S; mm.dirty = true; }
    var tnow = now();
    if (f.dirty && tnow - mm.lastBase > 400) { f.dirty = false; f.dirtyMM = true; mm.dirty = true; }
    if (mm.dirty || mm.mode === 'region') { mmBase(st, v, S); mm.dirty = false; mm.lastBase = tnow; }
    mm.view = v;
    c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(mm.base, 0, 0);
    function X(gx) { return (gx - v.x0) * k; } function Y(gy) { return (gy - v.y0) * k; }
    /* cities you have found */
    st.sites.forEach(function (s) {
      if (!discAt(f, s.gx >> 1, s.gy >> 1)) return; var x = X(s.gx), y = Y(s.gy); if (x < -3 || y < -3 || x > S + 3 || y > S + 3) return;
      var r = s.t <= 1 ? 2.6 : s.t === 2 ? 2.1 : s.t === 3 ? 1.6 : 1.1; c.fillStyle = '#f4ecd2'; c.fillRect(x - r, y - r, r * 2, r * 2); c.strokeStyle = 'rgba(20,16,8,.8)'; c.lineWidth = 0.6; c.strokeRect(x - r, y - r, r * 2, r * 2);
    });
    var ox = st.ox, oy = st.oy;
    function dot(gx, gy, sz, col) { var x = X(gx), y = Y(gy); if (x < 0 || y < 0 || x > S || y > S) return; c.fillStyle = col; c.fillRect(x - sz / 2, y - sz / 2, sz, sz); }
    st.dormant.forEach(function (rec) {
      rec.buildings.forEach(function (b) { if (!b.dead && b.team === 0 && !b.scenery) dot(b.cx !== undefined ? b.cx : b.tx + 1, b.cy !== undefined ? b.cy : b.ty + 1, b.type === 'tc' ? 5 : 3.2, '#4d84dd'); });
      rec.units.forEach(function (u) { if (!u.dead && u.team === 0) dot(u.x, u.y, 2.6, '#9dbcf0'); });
    });
    for (i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead || b.team !== 0 || b.scenery) continue; dot(b.cx + ox, b.cy + oy, b.type === 'tc' ? 5 : 3.2, '#4d84dd'); }
    for (i = 0; i < units.length; i++) { var u = units[i]; if (u.dead || u.team !== 0 || u.garrisoned) continue; dot(u.x + ox, u.y + oy, 2.6, '#bcd2ff'); }
    /* the camera: the screen's four corners, back on the ground */
    c.strokeStyle = 'rgba(255,255,255,.92)'; c.lineWidth = 1; c.beginPath();
    [[0, 0], [cw, 0], [cw, ch], [0, ch]].forEach(function (p, n) {
      var w = scr2wS(p[0], p[1]), t = tileOf(w[0], w[1]), x = X(t[0] + ox), y = Y(t[1] + oy); if (n) c.lineTo(x, y); else c.moveTo(x, y);
    });
    c.closePath(); c.stroke();
    c.strokeStyle = 'rgba(0,0,0,.45)'; c.strokeRect(0.5, 0.5, S - 1, S - 1);
    return true;
  };
  /* tap or drag on the minimap: the camera goes there (returns true when handled) */
  E.mmNav = function (e, cv) {
    if (!E.on()) return false;
    var st = PW.state(), r = cv.getBoundingClientRect(), S = cv.width, v = mm.view || mmViewBox(st), px = (e.clientX - r.left) * (cv.width / r.width), py = (e.clientY - r.top) * (cv.height / r.height);
    var gx = v.x0 + px / S * v.span, gy = v.y0 + py / S * v.span;
    E.lookAt(gx, gy); return true;
  };
  /* put the camera on a GLOBAL tile; the camera is then free of the army until the next order or the Army button */
  E.lookAt = function (gx, gy) {
    var st = PW.state(), lx = gx - st.ox, ly = gy - st.oy; camX = (lx - ly) * TW2; camY = (lx + ly) * TH2; E.clampCam();
    if (typeof followMute !== 'undefined') followMute = 2.5;
    if (root.PE_ROAM) root.PE_ROAM.free = true;
    E.refresh(); mm.dirty = true;
  };
  E.mmInfo = function () { var cv = doc.getElementById('mm'); return { mode: mm.mode, size: cv ? cv.width : 0, view: mm.view }; };
})(typeof self !== 'undefined' ? self : this);
