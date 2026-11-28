/* Medieval Ages: THE ENDLESS OPEN MAP (roam slice R3, docs/OVERWORLD_DESIGN.md "Open map, compressed like AoE2 campaign scenarios, no dark edges").
 *
 * The engine still simulates only the 56 tile ACTIVE WINDOW (window.js). This file makes sure the window is never SEEN as an edge:
 *   1. GHOST GROUND: every chunk of the global map in view (and every chunk beyond the baked data: endless sea in the west / north / south, endless wild
 *      impassable mountain and forest in the east) is painted from the global layers into a small cached texture (4 px per tile, bilinear, smooth coasts,
 *      forest canopy, hill shading, rivers, city footprints) and drawn through the iso transform, one drawImage per chunk. City parts that are not whole
 *      inside the window are drawn as the real building art (zoomed in) so towns continue over the window edge. Nothing in the ghost is an entity: it
 *      cannot be selected, and a click on it is a move target (roam.js sends the group there by hops; the window follows).
 *   2. FOG OF WAR (gentle): a persistent discovered grid, 1 byte per 2x2 tiles (saved as run lengths), plus a live visibility field from the sight of
 *      your units and buildings. Undiscovered = a flat blue-grey mist with feathered edges (never black, and no land shape shows through: queue 51),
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
    sightMul: 2.5,      /* a km-scale world: units and buildings see this many times their engine sight radius */
    hint: 0,            /* TUNING KNOB: how much land shape shows through the undiscovered mist (0 = fully misted, 0.3 = plainly readable). Keep it 0: any
                           leak of the ghost ground under the mist is the "ghost ground in the fog" the owner reported three times (queue 51) */
    dim: 0.34,          /* discovered but out of sight: how dark (alpha) */
    homeR: 36,          /* the home region is discovered at the start (tiles) */
    ext: 800,           /* how far past the global map the camera may look (tiles) */
    zmin: 0.3,          /* lowest zoom in the roam world */
    resZoom: 0.62,      /* from here in, the ghost forests and ore are the real resource art (the same descriptors the window will wake with) */
    mmMist: 0.5,        /* the minimap's mist over undiscovered land (alpha): the world shape stays readable on the map */
    spriteZoom: 0.55,   /* below this the ghost cities are footprints only (cheaper far-out style) */
    texMax: 240, texPerFrame: 2, texBudgetMs: 5, warmPerFrame: 12, warmBudgetMs: 60, warmMs: 1500,   /* after a camera jump the ground textures get a big per-frame budget for warmMs (a hitch while the camera has just jumped, instead of seconds of blurry overview) */
    patA: 0.8,          /* the live ground pattern's weight over the sharp ghost ground */
    pxHi: 8, sharp: 0.92, sharpZoom: 0.7, hiMax: 40,   /* zoomed in (>= sharpZoom) the ghost ground is painted at pxHi texels per tile with the tile's own colour (sharp tile patches like the live ground, not a smeared blur); at most hiMax such chunk textures are kept */
    bldSight: { house: 4, farm: 4, mill: 5, woodyard: 5, mine: 5, market: 6, barracks: 6, stable: 6, siege: 6, tc: 8, castle: 9, tower: 8, gate: 3, stonewall: 2, palisade: 2 },   /* what a building of yours sees (engine tiles, plus half its size; times sightMul): awake or asleep, finished or a site. Owner 2026-11-21: 'anywhere I have buildings I should have line of sight' */
    sleepSight: true,   /* the player's SLEEPING units (dormant chunks, the Home-view ghosts, the marching party) see like live ones: the ground around them is clear (false = measurement switch) */
    fogN: 256, fogEvery: 0.25, fogTauVis: 0.10, fogTauDisc: 0.35,   /* fogEvery: how often the buildings' sight is re-checked; the Tau: ease times (s) of the sight edge and of a newly discovered cell */
    seamTiles: 7, seamPasses: 7, seamMax: 0.9,   /* F14: width (tiles) of the band inside the window edge where the live ground melts into the ghost ground, the stacked passes, and the share of ghost at the very edge (0 tiles = off) */
    ghostShow: 0.9,    /* ghost city buildings and scenery show only where the eased discovered value is at least this (F12) */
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
  var WARM = 0, TEX = new Map(), TEXH = new Map(), TMP = { t: 0, e: 0, fd: 0, wd: 0, ci: 0, dc: 0, fl: 0 }, TEXST = null;
  var PCOL = { house: [150, 92, 62], stonewall: [128, 124, 116], gate: [92, 80, 66], tower: [158, 154, 146], castle: [176, 170, 156], barracks: [188, 180, 164], market: [184, 140, 80], farm: [176, 156, 72], mill: [150, 116, 84], woodyard: [112, 86, 54] };
  function buildTex(st, cx, cy, hi) {
    var t0 = now(), CH = st.CH, PX = hi ? K.pxHi : K.px, NW = hi ? K.sharp : 0.55, BL = hi ? 4 : 2, N = CH + 2, M = N + 2, S = N * PX, P = pals(), o = TMP, i, j, k;
    var x0 = cx * CH - 2, y0 = cy * CH - 2;                              /* array tile i <-> global x0 + i; the texture covers array tiles 1..N (the chunk plus one tile all round) */
    var wt = new Uint8Array(M * M), wdv = new Uint8Array(M * M), rv = new Uint8Array(M * M), tpv = new Uint8Array(M * M), ev = new Uint8Array(M * M), ro = new Uint8Array(M * M), fdv = new Uint8Array(M * M), lc = new Uint8Array(M * M * 3), sh = new Int8Array(M * M);
    for (j = 0; j < M; j++) for (i = 0; i < M; i++) {
      k = j * M + i; samp(st, x0 + i, y0 + j, o);
      ev[k] = o.e; fdv[k] = o.fd; tpv[k] = o.t;
      if (o.t === 2) { wt[k] = 1; wdv[k] = o.wd; rv[k] = (o.fl & 1) ? 1 : 0; continue; }
      var b = o.t === 0 ? P.g[o.ci % 7] : o.t === 1 ? P.d[o.ci % 5] : P.s[o.ci % 4], r = b[0], g = b[1], bl = b[2];
      if (o.t === 0) { r = r * 0.4 + 128 * 0.6; g = g * 0.4 + 132 * 0.6; bl = bl * 0.4 + 70 * 0.6; }   /* the engine's meadow texture reads olive, not the palette's pure green: match it */
      if (o.fl & 4) {                                                       /* rock: ridges and snow caps by noise, the same inside and outside the baked data (no seam at its edge) */
        ro[k] = 1; var gxx = x0 + i, gyy = y0 + j, rid = 0.8 + 0.4 * vn(gxx * 0.09, gyy * 0.09, 54), pk = vn(gxx * 0.035, gyy * 0.035, 53);
        r = (r * 0.35 + 122 * 0.65) * rid; g = (g * 0.35 + 118 * 0.65) * rid; bl = (bl * 0.35 + 110 * 0.65) * rid; if (o.e === 2) { r += 10; g += 10; bl += 10; }
        if (pk > 0.64) { var sn = Math.min(1, (pk - 0.64) * 6); r += (228 - r) * sn; g += (232 - g) * sn; bl += (236 - bl) * sn; }
      }
      else if (o.e === 1) { r *= 1.05; g *= 1.04; bl *= 1.0; }
      else if (o.e === 2) { r = r * 0.8 + 150 * 0.2; g = g * 0.8 + 146 * 0.2; bl = bl * 0.8 + 134 * 0.2; }
      if (o.fd > 90 && !(o.fl & 4)) { var f = (o.fd - 90) / 165 * 0.5; r = r * (1 - f) + 66 * f; g = g * (1 - f) + 80 * f; bl = bl * (1 - f) + 38 * f; }
      lc[k * 3] = r; lc[k * 3 + 1] = g; lc[k * 3 + 2] = bl;
    }
    for (j = 1; j < M - 1; j++) for (i = 1; i < M - 1; i++) { k = j * M + i; sh[k] = clampn((ev[k - 1] + ev[k - M] - ev[k + 1] - ev[k + M]) * 6, -26, 26); }
    var cv = doc.createElement('canvas'); cv.width = cv.height = S; var c = cv.getContext('2d'), img = c.createImageData(S, S), d = img.data;
    var px, py, q = 0, s0 = (cx * CH - 1) * PX, s1 = (cy * CH - 1) * PX;
    /* sharp mode: where the ground is plain land (not rock, forest, houses) the game's own ground pattern (the grass, dirt and sand of the live tiles) is laid over the smooth colour, one mask per kind */
    var MK = null, MI = null, PATN = ['grass_a', 'dirt', 'sand'];
    if (hi && typeof root.groundPattern === 'function') { MI = [c.createImageData(S, S), c.createImageData(S, S), c.createImageData(S, S)]; MK = [MI[0].data, MI[1].data, MI[2].data]; }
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
          R = 96 - 44 * tn; G = 118 - 44 * tn; B = 118 - 44 * tn;                       /* the engine's pond and sea tiles read teal-grey, deeper toward the middle */
          if (rvf > 0.5) { R = 62; G = 88; B = 90; }
          if (wv < 0.6) { var fo = (0.6 - wv) / 0.1 * 0.18; R += (200 - R) * fo; G += (214 - G) * fo; B += (222 - B) * fo; }
          R += gr * 0.4; G += gr * 0.4; B += gr * 0.5;
        } else {
          var l0 = w00 * (1 - wt[a]), l1 = w10 * (1 - wt[b2]), l2 = w01 * (1 - wt[c2]), l3 = w11 * (1 - wt[d2]), ls = l0 + l1 + l2 + l3 || 1, a3 = a * 3, b3 = b2 * 3, c3 = c2 * 3, d3 = d2 * 3;
          R = (l0 * lc[a3] + l1 * lc[b3] + l2 * lc[c3] + l3 * lc[d3]) / ls; G = (l0 * lc[a3 + 1] + l1 * lc[b3 + 1] + l2 * lc[c3 + 1] + l3 * lc[d3 + 1]) / ls; B = (l0 * lc[a3 + 2] + l1 * lc[b3 + 2] + l2 * lc[c3 + 2] + l3 * lc[d3 + 2]) / ls;
          var nk = ((fv > 0.5 ? c2 : a) + (fu > 0.5 ? 1 : 0)) * 3;                 /* half of the colour is the nearest tile's own (the engine's ground is patchy tile by tile), half is smoothed */
          if (MK && !ro[nk / 3]) MK[tpv[nk / 3] === 0 ? 0 : tpv[nk / 3] === 1 ? 1 : 2][q + 3] = 255;
          if (!wt[nk / 3]) { R = R * (1 - NW) + lc[nk] * NW; G = G * (1 - NW) + lc[nk + 1] * NW; B = B * (1 - NW) + lc[nk + 2] * NW; }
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
        for (var yy = 0; yy < BL; yy++) for (var xx = 0; xx < BL; xx++) {
          var qq = ((ty + yy) * S + tx + xx) * 4, hl = (xx === 0 && yy === 0) ? 16 : 0;
          if (MK) { MK[0][qq + 3] = MK[1][qq + 3] = MK[2][qq + 3] = 0; }
          d[qq] = (d[qq] + 56 + v + hl) * 0.5; d[qq + 1] = (d[qq + 1] + 84 + v + hl * 1.3) * 0.5; d[qq + 2] = (d[qq + 2] + 34 + v * 0.5 + hl * 0.5) * 0.5;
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
            d[qq] = col[0] * edge; d[qq + 1] = col[1] * edge; d[qq + 2] = col[2] * edge; if (MK) { MK[0][qq + 3] = MK[1][qq + 3] = MK[2][qq + 3] = 0; }
          }
        });
      });
      E.stats.cityMs += now() - t1;
    }
    c.putImageData(img, 0, 0);
    if (MK) {                                                              /* the pattern is laid in WORLD space (the texture is drawn through the iso transform, so the pattern is un-skewed here), anchored on GLOBAL tiles: chunks and window shifts agree */
      var a0 = TW2 / PX, b0 = TH2 / PX, c0 = -TW2 / PX, d0 = TH2 / PX, det = a0 * d0 - c0 * b0, e0 = ((cx * CH - 1) - (cy * CH - 1)) * TW2, f0 = ((cx * CH - 1) + (cy * CH - 1)) * TH2;
      var ia = d0 / det, ib = -b0 / det, ic = -c0 / det, id = a0 / det, pc = doc.createElement('canvas'), mc = doc.createElement('canvas'), pg, mg, n;
      pc.width = pc.height = mc.width = mc.height = S; pg = pc.getContext('2d'); mg = mc.getContext('2d');
      for (n = 0; n < 3; n++) {
        var pat = root.groundPattern(PATN[n]); if (!pat) continue;
        pg.setTransform(1, 0, 0, 1, 0, 0); pg.globalCompositeOperation = 'source-over'; pg.clearRect(0, 0, S, S);
        pg.setTransform(ia, ib, ic, id, -(ia * e0 + ic * f0), -(ib * e0 + id * f0)); pg.fillStyle = pat; pg.fillRect(e0 - S * a0, f0, 2 * S * a0, 2 * S * b0);
        pg.setTransform(1, 0, 0, 1, 0, 0); mg.putImageData(MI[n], 0, 0); pg.globalCompositeOperation = 'destination-in'; pg.drawImage(mc, 0, 0);
        c.globalAlpha = K.patA; c.drawImage(pc, 0, 0);
      }
      c.globalAlpha = 1;
    }
    E.stats.built++; E.stats.buildMs += now() - t0;
    return { cv: cv, px: PX };
  }
  function getTex(st, cx, cy, mayBuild, hi) {
    var key = cx + ',' + cy, M = hi ? TEXH : TEX, t = M.get(key);
    if (t) { M.delete(key); M.set(key, t); return t; }
    if (!mayBuild) return null;
    t = buildTex(st, cx, cy, hi); M.set(key, t);
    if (M.size > (hi ? K.hiMax : K.texMax)) { var it = M.keys().next().value; M.delete(it); }
    return t;
  }
  /* the camera as a GLOBAL tile (the view centre), ignoring hills */
  function camTile(st) { var lx = (camY / TH2 + camX / TW2) / 2, ly = (camY / TH2 - camX / TW2) / 2; return { x: lx + st.ox, y: ly + st.oy, lx: lx, ly: ly }; }
  E.camTile = function () { return camTile(PW.state()); };
  function tileOf(X, Y) { return [(Y / TH2 + X / TW2) / 2, (Y / TH2 - X / TW2) / 2]; }

  E.drawGround = function (c, L, R, T, B, zoom) {
    if (K.off) { E.stats.ghostMs = 0; return; }                                    /* measurement switch: no ghost ground */
    var st = PW.state(), t0 = now(), ox = st.ox, oy = st.oy, CH = st.CH, W = st.WIN, i, j;
    if (TEXST !== st) { TEX.clear(); TEXH.clear(); TEXST = st; }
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
    /* The sharp ground is not only for close zooms: a chunk that holds one of YOUR sleeping units or buildings
       is painted sharp wherever it is on screen, so the ground around your own people never reads as a smear
       while the empty world beyond stays on the cheap soft texture (owner report 2026-11-23: a conquistador
       near Home stood on blurry ground until he was tapped and his chunk woke). */
    var gh = null;
    if (zoom < K.sharpZoom) {
      gh = {}; var gr = 1;
      st.dormant.forEach(function (rec) {
        rec.units.forEach(function (u) { if (u.team === 0 && !u.dead) { var k = Math.floor(u.x / CH) + ',' + Math.floor(u.y / CH); gh[k] = 1; } });
        rec.buildings.forEach(function (b) { if (b.team === 0 && !b.dead && !b.scenery) { var k2 = Math.floor((b.tx + b.size / 2) / CH) + ',' + Math.floor((b.ty + b.size / 2) / CH); gh[k2] = 1; } });
      });
    }
    var built = 0, missing = 0, tb = now(), hi = zoom >= K.sharpZoom, wm = tb < WARM, per = wm ? K.warmPerFrame : K.texPerFrame, bud = wm ? K.warmBudgetMs : K.texBudgetMs;   /* a camera jump (Home, Army, minimap): paint the ground at the destination now, not two chunks a frame over a blurry overview */
    list.forEach(function (e) {
      var key = e.cx + ',' + e.cy, whi = hi || !!(gh && gh[key]), tx0 = whi ? TEXH : TEX;
      var may = built < per && now() - tb < bud, was = tx0.has(key);
      e.tex = getTex(st, e.cx, e.cy, may, whi); if (!e.tex && whi) e.tex = getTex(st, e.cx, e.cy, false, false);   /* the sharp texture is still being painted: the soft one already there stands in */
      if (!e.tex) missing++; else if (!was && e.tex.px === (whi ? K.pxHi : K.px)) built++;
    });
    c.save(); c.imageSmoothingEnabled = true;
    if (missing) {                                                                   /* the overview stands in for chunks still being painted */
      var o = ov(); c.save(); c.transform(TW2 * OVS, TH2 * OVS, -TW2 * OVS, TH2 * OVS, (oy - ox) * TW2, (-ox - oy) * TH2); c.drawImage(o.cv, 0, 0); c.restore();
    }
    list.forEach(function (e) {
      if (!e.tex) return;
      var PX = e.tex.px;
      var lx0 = e.cx * CH - 1 - ox, ly0 = e.cy * CH - 1 - oy;
      c.save(); c.transform(TW2 / PX, TH2 / PX, -TW2 / PX, TH2 / PX, (lx0 - ly0) * TW2, (lx0 + ly0) * TH2); c.drawImage(e.tex.cv, 0, 0); c.restore();
    });
    c.restore();
    E._list = list; var s = E.stats; s.chunks = list.length; s.missing = missing; s.ghostMs = now() - t0;
  };

  /* F14: the seam between the live window and the ghost ground. The engine's tiles end on the window's diamond; here the ghost texture of the window's own chunks is laid back over a band
     inside that edge, a few stacked passes whose alphas make the live ground melt into the ghost ground over K.seamTiles tiles (no razor line). Drawn right after the live tiles, before
     any object, so buildings and units stay crisp. Only when the band is in view. */
  E.drawSeam = function (c, L, R, T, B, zoom) {
    if (K.off || !K.seamTiles || !E.on()) { E.stats.seamMs = 0; return; }
    var t0 = now(), st = PW.state(), W = st.WIN, CH = st.CH, ox = st.ox, oy = st.oy, Bt = K.seamTiles, n = K.seamPasses, i, j, k;
    var q = [tileOf(L, T), tileOf(R, T), tileOf(L, B), tileOf(R, B)], inner = true;
    for (i = 0; i < 4; i++) { var qx = q[i][0], qy = q[i][1]; if (qx < Bt || qy < Bt || qx > W - Bt || qy > W - Bt) inner = false; }
    if (inner) { E.stats.seamMs = 0; return; }
    var mnx = Math.min(q[0][0], q[1][0], q[2][0], q[3][0]), mxx = Math.max(q[0][0], q[1][0], q[2][0], q[3][0]), mny = Math.min(q[0][1], q[1][1], q[2][1], q[3][1]), mxy = Math.max(q[0][1], q[1][1], q[2][1], q[3][1]);
    if (mxx < -2 || mnx > W + 2 || mxy < -2 || mny > W + 2) { E.stats.seamMs = 0; return; }
    var hi = zoom >= K.sharpZoom, wm = t0 < WARM, bud = wm ? K.warmBudgetMs : K.texBudgetMs, tex = [], built = 0, c0x = Math.floor(ox / CH), c0y = Math.floor(oy / CH), c1x = Math.floor((ox + W - 1) / CH), c1y = Math.floor((oy + W - 1) / CH);
    for (j = c0y; j <= c1y; j++) for (i = c0x; i <= c1x; i++) {
      var cx = i, cy = j;
      if (cx < 0 || cy < 0 || cx >= st.NC || cy >= st.NC) continue;
      var tx = getTex(st, cx, cy, (wm || built < 1) && now() - t0 < bud, hi); if (!tx && hi) tx = getTex(st, cx, cy, false, false);
      if (!tx) { tx = getTex(st, cx, cy, built < 1 && now() - t0 < K.texBudgetMs, false); if (tx) built++; } if (tx) tex.push({ cx: cx, cy: cy, t: tx });
    }
    if (!tex.length) return;
    function sx(lx, ly) { return (lx - ly) * TW2; } function sy(lx, ly) { return (lx + ly) * TH2; }
    function poly(d) { c.moveTo(sx(d, d), sy(d, d)); c.lineTo(sx(W - d, d), sy(W - d, d)); c.lineTo(sx(W - d, W - d), sy(W - d, W - d)); c.lineTo(sx(d, W - d), sy(d, W - d)); c.closePath(); }
    var prev = 0;
    c.save(); c.imageSmoothingEnabled = true;
    for (k = 1; k <= n; k++) {
      var cum = K.seamMax * k / n, a = 1 - (1 - cum) / (1 - prev); prev = cum;
      c.save(); c.beginPath(); poly(0); poly(Bt * (n - k + 1) / n); c.clip('evenodd'); c.globalAlpha = a;
      tex.forEach(function (e) {
        var PX = e.t.px, lx0 = e.cx * CH - 1 - ox, ly0 = e.cy * CH - 1 - oy;
        c.save(); c.transform(TW2 / PX, TH2 / PX, -TW2 / PX, TH2 / PX, (lx0 - ly0) * TW2, (lx0 + ly0) * TH2); c.drawImage(e.t.cv, 0, 0); c.restore();
      });
      c.restore();
    }
    c.restore(); E.stats.seamMs = now() - t0;
  };

  /* ghost forests, ore and berries: the real resource art, from the very descriptors the window wakes a chunk with (or the survivors a visited chunk kept) */
  var RESC = new Map(), RESST = null, RESSH = -1, resList = [];
  function chunkDescs(st, cx, cy, mayBuild) {
    var key = cx + ',' + cy, l = RESC.get(key); if (l) return l;
    if (!mayBuild || cx < 0 || cy < 0 || cx >= st.NC || cy >= st.NC) return cx < 0 || cy < 0 || cx >= st.NC || cy >= st.NC ? (RESC.set(key, []), []) : null;
    var rec = st.dormant.get(key), src;
    if (rec && rec.resGen) src = (rec.res || []).filter(function (r) { return !r.dead && !r.animal; }).map(function (r) { return { kind: r.kind, x: r.tx, y: r.ty, amt: r.amt }; });
    else src = PW.chunkRes(st, cx, cy).filter(function (d) { return !d.animal; });
    l = src.map(function (d) { return { kind: d.kind, X: d.x, Y: d.y, amt: d.amt, tx: 0, ty: 0, gx: 0, gy: 0, dead: false }; });
    RESC.set(key, l); return l;
  }
  E.ghostRes = function (L, R, T, B, zoom) {
    resList.length = 0; var st = PW.state(); if (RESST !== st || RESSH !== st.shifts) { RESC.clear(); RESST = st; RESSH = st.shifts; }
    if (zoom < K.resZoom || K.off || !E._list) { E.stats.gres = 0; return resList; }
    var ox = st.ox, oy = st.oy, f = fogFor(st), made = 0, list = E._list;
    for (var n = 0; n < list.length; n++) {
      var e = list[n], had = RESC.has(e.cx + ',' + e.cy), l = chunkDescs(st, e.cx, e.cy, made < 2); if (!had && l) made++; if (!l) continue;
      for (var i = 0; i < l.length; i++) {
        var r = l[i], tx = r.X - ox, ty = r.Y - oy, sx = (tx - ty) * TW2, sy = (tx + ty) * TH2;
        if (sx < L || sx > R || sy < T || sy > B) continue;
        if (!discAt(f, r.X >> 1, r.Y >> 1)) continue;                              /* undiscovered land keeps its secrets */
        r.tx = tx; r.ty = ty; r.gx = tx + 0.5; r.gy = ty + 0.5; resList.push(r);
      }
    }
    E.stats.gres = resList.length; return resList;
  };

  /* ghost city art: the parts that are not WHOLLY inside the window (the engine holds those), as building-shaped objects for the depth-sorted pass */
  /* a checksum of a ghost chunk's painted texture (determinism of the pixels, not just of the layers) */
  E.texSum = function (cx, cy) {
    var st = PW.state(), t = buildTex(st, cx, cy), d = t.cv.getContext('2d').getImageData(0, 0, t.cv.width, t.cv.height).data, s = 2166136261;
    for (var i = 0; i < d.length; i += 5) s = Math.imul(s ^ d[i], 16777619);
    return s >>> 0;
  };
  var FB = 900000000;
  function fake(p) {
    var D = DEFS[p.type]; if (!D) return null;
    return { kind: 'bld', id: FB++, team: 1, type: p.type, tx: 0, ty: 0, size: p.size, hh: D.hh, hp: 1, maxhp: 1, done: true, progress: 1, paidCost: null, queue: [], garrison: [], gcap: 0, rally: null, rallyRes: null, flash: 0, alertT: 0, popT: 0, smk: 0, cd: 1, cx: 0, cy: 0, dead: false, scenery: true, ghostPart: true, axis: p.axis, role: p.role, gx: 0, gy: 0, amt: 300 };
  }
  var fbList = [];
  E.ghostB = function (L, R, T, B, zoom) {
    fbList.length = 0; if (zoom < K.spriteZoom) { E.stats.sprites = 0; return fbList; }
    var st = PW.state(), ox = st.ox, oy = st.oy, W = st.WIN, newCity = 0, tc = now(), fg = fogFor(st);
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
        if (fg.dd[clampn(p.y >> 1, 0, fg.CW - 1) * fg.CW + clampn(p.x >> 1, 0, fg.CW - 1)] < K.ghostShow) continue;   /* F12: ghost city art obeys the fog: hidden where undiscovered (the shown, eased value, so it never pops in front of the mist) */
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
    var CW = Math.ceil(st.G / 2), CM = Math.ceil(st.G / 8), N = K.fogN, cv = doc.createElement('canvas'), n = CW * CW; cv.width = cv.height = N;
    /* the shown state lives in WORLD cells (dd: discovered feather, vs: in sight), eased toward its targets every frame; the N x N texture is only a window onto it, so re-anchoring
       the window is a pure repaint (pixel-identical in the overlap) */
    F = { st: st, CW: CW, CM: CM, disc: new Uint8Array(n), blur: new Uint8Array(n), coarse: new Uint8Array(CM * CM), N: N, ci0: 0, cj0: 0, cv: cv, cx: cv.getContext('2d'), img: null, next: 0, dirty: true, nDisc: 0, t: -1, ready: false,
      dd: new Float32Array(n), vs: new Float32Array(n), visU: new Float32Array(n), visB: new Float32Array(n), visD: new Float32Array(n), dRects: [], dSig: '', stamp: new Uint32Array(n), st0: 0, uRects: [], bRects: [], act: [], dbox: null, bSig: '', ver: 0, snap: true };
    F.img = F.cx.createImageData(N, N); return F;
  }
  function setDisc(f, ci, cj) {
    if (ci < 0 || cj < 0 || ci >= f.CW || cj >= f.CW) return;
    var k = cj * f.CW + ci; if (f.disc[k]) return; f.disc[k] = 1; f.nDisc++; f.bbDirty = true; f.coarse[(cj >> 2) * f.CM + (ci >> 2)] = 1; f.dirty = true; var db = f.dbox; if (!db) f.dbox = { i0: ci - 1, j0: cj - 1, i1: ci + 1, j1: cj + 1 }; else { if (ci - 1 < db.i0) db.i0 = ci - 1; if (cj - 1 < db.j0) db.j0 = cj - 1; if (ci + 1 > db.i1) db.i1 = ci + 1; if (cj + 1 > db.j1) db.j1 = cj + 1; }
    for (var b = cj - 1; b <= cj + 1; b++) for (var a = ci - 1; a <= ci + 1; a++) if (a >= 0 && b >= 0 && a < f.CW && b < f.CW) f.blur[b * f.CW + a] = blurAt(f, a, b);
  }
  /* the feathered discovered value of a cell (3 x 3 binomial blur of the 0/1 grid, edges clamped), cached so the fog texture is cheap to rebuild */
  function blurAt(f, ci, cj) {
    var CW = f.CW, d = f.disc;
    function dv(i, j) { return d[clampn(j, 0, CW - 1) * CW + clampn(i, 0, CW - 1)]; }
    return Math.round((dv(ci - 1, cj - 1) + 2 * dv(ci, cj - 1) + dv(ci + 1, cj - 1) + 2 * dv(ci - 1, cj) + 4 * dv(ci, cj) + 2 * dv(ci + 1, cj) + dv(ci - 1, cj + 1) + 2 * dv(ci, cj + 1) + dv(ci + 1, cj + 1)) * 255 / 16);
  }
  function blurAll(f) { for (var j = 0; j < f.CW; j++) for (var i = 0; i < f.CW; i++) f.blur[j * f.CW + i] = blurAt(f, i, j); }
  function discAt(f, ci, cj) { return f.disc[clampn(cj, 0, f.CW - 1) * f.CW + clampn(ci, 0, f.CW - 1)]; }
  /* F05: the camp's flag, banner and name need the ground to be SHOWN (discovered and the eased feather clear), so nothing is ever drawn over mist that still hides the ground */
  E.shown = function (gx, gy) { var f = F; if (!f) return true; var i = clampn(Math.floor(gx / 2), 0, f.CW - 1), j = clampn(Math.floor(gy / 2), 0, f.CW - 1); return !!f.disc[j * f.CW + i] && f.dd[j * f.CW + i] >= K.ghostShow; };
  E.discovered = function (gx, gy) { var f = F; if (!f) return true; return !!discAt(f, Math.floor(gx / 2), Math.floor(gy / 2)); };
  /* reveal a disc (tiles) for good: the home region at the start, a scout's report */
  E.discoverDisc = function (gx, gy, r) {
    var f = fogFor(PW.state()), cx = gx / 2, cy = gy / 2, rc = r / 2;
    for (var j = Math.floor(cy - rc - 1); j <= Math.ceil(cy + rc + 1); j++) for (var i = Math.floor(cx - rc - 1); i <= Math.ceil(cx + rc + 1); i++) if (Math.hypot(i + 0.5 - cx, j + 0.5 - cy) <= rc) setDisc(f, i, j);
    f.next = 0;
  };
  /* light a disc into a world-cell target array (max of overlapping discs) and return the cell box it touched */
  function light(f, arr, rects, gx, gy, r) {
    var cx = gx / 2, cy = gy / 2, rc = r / 2, CW = f.CW, i, j, i0 = Math.max(0, Math.floor(cx - rc - 1)), i1 = Math.min(CW - 1, Math.ceil(cx + rc + 1)), j0 = Math.max(0, Math.floor(cy - rc - 1)), j1 = Math.min(CW - 1, Math.ceil(cy + rc + 1));
    if (i1 < i0 || j1 < j0) return;
    for (j = j0; j <= j1; j++) for (i = i0; i <= i1; i++) {
      var d = Math.hypot(i + 0.5 - cx, j + 0.5 - cy); if (d > rc + 0.75) continue;
      var v = clampn((rc + 0.75 - d) / 1.5, 0, 1); if (v > 0.3) setDisc(f, i, j);
      var k = j * CW + i; if (v > arr[k]) arr[k] = v;
    }
    rects.push({ i0: i0, j0: j0, i1: i1, j1: j1 });
  }
  function sightU(u) { try { return sightOf(u) * K.sightMul; } catch (_) { return 6 * K.sightMul; } }
  function clearRects(f, arr, rects) { var CW = f.CW; for (var n = 0; n < rects.length; n++) { var r = rects[n]; for (var j = r.j0; j <= r.j1; j++) arr.fill(0, j * CW + r.i0, j * CW + r.i1 + 1); } }
  function relightUnits(f, ox, oy) {
    var prev = f.uRects, i; clearRects(f, f.visU, prev); var now = [];
    for (i = 0; i < units.length; i++) { var u = units[i]; if (u.dead || u.garrisoned || u.team !== 0) continue; light(f, f.visU, now, u.x + ox, u.y + oy, sightU(u)); }
    f.uRects = now; return prev;
  }
  /* the player's SLEEPING units give sight too (owner 2026-11-21: back home, the army must not stand in fog): their discs live in visD, in GLOBAL cells, relit only when the sleepers
     change (a position, a death, one more or fewer), so 100 sleepers cost nothing per frame; a newly lit disc is shown at once (no ease-in), so a wake or a Home jump shows clear ground on the first frame */
  function sleepersSig() {
    var s = 0, n = 0, H = root.PE_HOME; if (!K.sleepSight || !H || !H.eachSleeper) return '';
    H.eachSleeper(function (u) { n++; s = (s * 31 + Math.round(u.x * 4) * 7 + Math.round(u.y * 4) * 3 + (u.type.charCodeAt(0) | 0)) % 1000000007; });
    if (H.eachSleeperB) H.eachSleeperB(function (b, gx, gy) { n++; s = (s * 31 + Math.round(gx * 4) * 7 + Math.round(gy * 4) * 3 + b.size * 131 + (b.type.charCodeAt(0) | 0)) % 1000000007; });
    return n ? n + ':' + s : '';
  }
  function relightSleepers(f) {
    var prev = f.dRects; clearRects(f, f.visD, prev); var now = [], H = root.PE_HOME, n = 0;
    if (K.sleepSight && H && H.eachSleeper) n = H.eachSleeper(function (u) { light(f, f.visD, now, u.x, u.y, sightU(u)); });
    if (K.sleepSight && H && H.eachSleeperB) n += H.eachSleeperB(function (b, gx, gy) { light(f, f.visD, now, gx, gy, bldR(b)); });   /* the sleeping buildings (global centres) see too */
    f.dRects = now; E.stats.sleepers = n; return prev;
  }
  function bldR(b) { return ((K.bldSight[b.type] || 6) + b.size / 2) * K.sightMul; }
  function bSigOf(ox, oy) {
    var s = 0, n = 0; for (var i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead || b.team !== 0 || b.scenery) continue; n++; s = (s * 31 + Math.round((b.cx + ox) * 4) * 7 + Math.round((b.cy + oy) * 4) + b.size * 131 + (b.type.charCodeAt(0) | 0)) % 1000000007; }
    return n + ':' + s;
  }
  function relightBuildings(f, ox, oy) {
    var prev = f.bRects; clearRects(f, f.visB, prev); var now = [];
    for (var i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead || b.team !== 0 || b.scenery) continue; light(f, f.visB, now, b.cx + ox, b.cy + oy, bldR(b)); }
    f.bRects = now; return prev;
  }
  var NO = [160, 176, 194], ND = [18, 26, 38];
  /* repaint the world cell box (inclusive) into the texture window: the pure function of dd / vs / noise, so any window position gives the same pixels */
  function paintRange(f, ci0w, cj0w, ci1w, cj1w, flush) {
    var N = f.N, CW = f.CW, i0 = ci0w - f.ci0, i1 = ci1w - f.ci0, j0 = cj0w - f.cj0, j1 = cj1w - f.cj0;
    if (ci0w <= 0) i0 = 0; if (ci1w >= CW - 1) i1 = N - 1; if (cj0w <= 0) j0 = 0; if (cj1w >= CW - 1) j1 = N - 1;
    if (i0 < 0) i0 = 0; if (j0 < 0) j0 = 0; if (i1 > N - 1) i1 = N - 1; if (j1 > N - 1) j1 = N - 1; if (i0 > i1 || j0 > j1) return false;
    var d = f.img.data, mist = 1 - K.hint, dim = K.dim, dd = f.dd, vs = f.vs, M = NO, D = ND, i, j;
    for (j = j0; j <= j1; j++) {
      var rowc = clampn(f.cj0 + j, 0, CW - 1) * CW, q = (j * N + i0) * 4;
      for (i = i0; i <= i1; i++, q += 4) {
        var ci = f.ci0 + i, c = rowc + clampn(ci, 0, CW - 1), dv = dd[c], vv = vs[c];
        if (dv > 0.996 && vv > 0.92) { d[q + 3] = 0; continue; }
        /* the mist is fully opaque where nothing is discovered (aM = mist at dv 0), so the ghost ground under it cannot show through; the grain the
           old NOISE factor gave it was the terrain itself leaking (queue 51) */
        var aM = mist * (1 - dv), aD = dim * dv * (1 - Math.min(1, vv * 1.1)), a = aM + aD * (1 - aM);
        if (a < 0.004) { d[q + 3] = 0; continue; }
        var wm = aM / (aM + aD * (1 - aM) + 1e-6);
        d[q] = M[0] * wm + D[0] * (1 - wm); d[q + 1] = M[1] * wm + D[1] * (1 - wm); d[q + 2] = M[2] * wm + D[2] * (1 - wm); d[q + 3] = a * 255;
      }
    }
    if (flush !== false) f.cx.putImageData(f.img, 0, 0, i0, j0, i1 - i0 + 1, j1 - j0 + 1);
    return true;
  }
  /* re-centre the texture window on the camera and repaint it whole (no state change: the picture of every cell stays exactly what it was) */
  function reanchor(f, ct) {
    var t0 = now(); ct = ct || camTile(PW.state());
    f.ci0 = Math.floor(ct.x / 2) - f.N / 2; f.cj0 = Math.floor(ct.y / 2) - f.N / 2;
    paintRange(f, f.ci0, f.cj0, f.ci0 + f.N - 1, f.cj0 + f.N - 1, false); f.cx.putImageData(f.img, 0, 0);
    f.ready = true; E.stats.fogMs = now() - t0; E.stats.fogRuns++; f.ver++;
  }
  /* hard refresh: targets recomputed and shown at once (a start, a load, a tuning change), then repainted */
  function refresh() {
    var st = PW.state(), f = fogFor(st), ox = st.ox, oy = st.oy, n = f.CW * f.CW, k;
    f.visU.fill(0); f.visB.fill(0); f.uRects = []; f.bRects = []; f.act = []; f.dbox = null;
    f.visD.fill(0); f.dRects = [];
    relightUnits(f, ox, oy); relightBuildings(f, ox, oy); relightSleepers(f); f.bSig = bSigOf(ox, oy); f.dSig = sleepersSig(); f.snap = false;
    for (k = 0; k < n; k++) { var m = f.visU[k] > f.visB[k] ? f.visU[k] : f.visB[k]; f.dd[k] = f.blur[k] / 255; f.vs[k] = m > f.visD[k] ? m : f.visD[k]; }
    f.dbox = null; reanchor(f);
  }
  /* debug / test hooks: repaint the texture window around the camera without touching any state; where the window is */
  E.reanchor = function () { reanchor(fogFor(PW.state())); };
  /* the fog at a GLOBAL tile as the renderer paints it: dd (discovered feather), vs (in sight), a (the overlay alpha 0..1, the very formula of paintRange); tests and tuning */
  E.fogAt = function (gx, gy) {
    var f = fogFor(PW.state()), ci = clampn(Math.floor(gx / 2), 0, f.CW - 1), cj = clampn(Math.floor(gy / 2), 0, f.CW - 1), c = cj * f.CW + ci, dv = f.dd[c], vv = f.vs[c];
    var aM = (1 - K.hint) * (1 - dv), aD = K.dim * dv * (1 - Math.min(1, vv * 1.1));
    return { disc: f.disc[c], dd: dv, vs: vv, a: dv > 0.996 && vv > 0.92 ? 0 : aM + aD * (1 - aM) };
  };
  E.fogWindow = function () { var f = fogFor(PW.state()); return { ci0: f.ci0, cj0: f.cj0, N: f.N, ox: PW.state().ox, oy: PW.state().oy }; };
  var tmNow = function () { return typeof time !== 'undefined' ? time : 0; };
  E.refresh = function () { if (E.on()) { refresh(); var f = fogFor(PW.state()); f.next = tmNow() + K.fogEvery; f.t = tmNow(); } };
  /* one frame of the fog: the sight of your units is recomputed from where they are NOW (smooth, no 4 Hz steps), the shown values ease toward their targets (a cell that is discovered
     or lost fades over a fraction of a second instead of popping), and only the cells that moved are repainted */
  E.update = function () {
    var st = PW.state(), f = fogFor(st), tm = tmNow(), ox = st.ox, oy = st.oy, dt;
    if (f.snap || !f.ready) { refresh(); f.next = tm + K.fogEvery; f.t = tm; mmCheck(); return; }
    dt = tm - f.t; if (tm < f.t) { dt = 0; f.next = 0; } f.t = tm; dt = clampn(dt, 0, 0.1);
    var work = relightUnits(f, ox, oy).concat(f.uRects), act = f.act;
    if (tm >= f.next) {
      f.next = tm + K.fogEvery; var sg = bSigOf(ox, oy);
      if (sg !== f.bSig) { f.bSig = sg; var pb = relightBuildings(f, ox, oy); work = work.concat(pb, f.bRects); }
    }
    var sgD = sleepersSig(), fresh = null;
    if (sgD !== f.dSig) { f.dSig = sgD; var pd = relightSleepers(f); fresh = f.dRects; work = work.concat(pd); }
    if (f.dbox) { work.push(f.dbox); f.dbox = null; }
    work = work.concat(act); f.act = [];
    if (work.length) stepFog(f, work, dt);
    if (fresh && fresh.length) { var keep = f.act; stepFog(f, fresh, 1e4); f.act = keep.concat(f.act); }   /* the sleepers' new discs show at once: dt huge = both eases complete (the first frame after a Home jump or a wake is clear) */
    mmCheck();
  };
  function stepFog(f, rects, dt) {
    var CW = f.CW, dd = f.dd, vs = f.vs, blur = f.blur, vu = f.visU, vb = f.visB, vd = f.visD, stamp = f.stamp, sv = ++f.st0, av = 1 - Math.exp(-dt / K.fogTauVis), ad = 1 - Math.exp(-dt / K.fogTauDisc), nAct = [], changedAny = false;
    for (var n = 0; n < rects.length; n++) {
      var r = rects[n], pend = false, ci0 = 1e9, cj0 = 1e9, ci1 = -1, cj1 = -1;
      for (var j = r.j0; j <= r.j1; j++) for (var i = r.i0; i <= r.i1; i++) {
        if (i < 0 || j < 0 || i >= CW || j >= CW) continue;
        var k = j * CW + i; if (stamp[k] === sv) continue; stamp[k] = sv;
        var tv = vu[k] > vb[k] ? vu[k] : vb[k]; if (vd[k] > tv) tv = vd[k]; var td = blur[k] / 255, v = vs[k], d = dd[k], ch = false;
        if (v !== tv) { v += (tv - v) * av; if (Math.abs(tv - v) < 0.004) v = tv; else pend = true; if (v !== vs[k]) { vs[k] = v; ch = true; } }
        if (d !== td) { d += (td - d) * ad; if (Math.abs(td - d) < 0.004) d = td; else pend = true; if (d !== dd[k]) { dd[k] = d; ch = true; } }
        if (ch) { if (i < ci0) ci0 = i; if (i > ci1) ci1 = i; if (j < cj0) cj0 = j; if (j > cj1) cj1 = j; }
      }
      if (ci1 >= 0) { paintRange(f, ci0, cj0, ci1, cj1); changedAny = true; }
      if (pend) nAct.push(r);
    }
    f.act = nAct; if (changedAny) f.ver++;
  }
  E.drawFog = function (c) {
    if (K.off) return;
    var st = PW.state(), f = fogFor(st); if (!f.ready) refresh();
    var ct = camTile(st); if (Math.abs(ct.x / 2 - (f.ci0 + f.N / 2)) > f.N * 0.2 || Math.abs(ct.y / 2 - (f.cj0 + f.N / 2)) > f.N * 0.2) reanchor(f, ct);
    var lx0 = 2 * f.ci0 - st.ox, ly0 = 2 * f.cj0 - st.oy;
    c.save(); c.imageSmoothingEnabled = true; c.transform(2 * TW2, 2 * TH2, -2 * TW2, 2 * TH2, (lx0 - ly0) * TW2, (lx0 + ly0) * TH2); c.drawImage(f.cv, 0, 0); c.restore();
  };
  /* in sight right now? (local tile coordinates) */
  E.sees = function (lx, ly) {
    var st = PW.state(), f = F; if (!f) return true;
    var i = clampn(Math.floor((lx + st.ox) / 2), 0, f.CW - 1), j = clampn(Math.floor((ly + st.oy) / 2), 0, f.CW - 1), k = j * f.CW + i;
    return Math.max(f.visU[k], f.visB[k], f.visD[k]) > 0.5;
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
    var tot = 0, runs = o.runs; if (!Array.isArray(runs)) return false;   // a corrupt sidecar is ignored, never half-applied
    for (var ri = 0; ri < runs.length; ri++) { var rn = runs[ri]; if (typeof rn !== 'number' || !(rn >= 0) || rn !== Math.floor(rn)) return false; tot += rn; }
    if (tot !== f.CW * f.CW) return false;
    f.disc.fill(0); f.coarse.fill(0); f.nDisc = 0; var k = 0, cur = 0;
    o.runs.forEach(function (n) { if (cur) for (var q = 0; q < n; q++) { f.disc[k + q] = 1; f.nDisc++; } k += n; cur ^= 1; });
    for (var j = 0; j < f.CW; j++) for (var i = 0; i < f.CW; i++) if (f.disc[j * f.CW + i]) f.coarse[(j >> 2) * f.CM + (i >> 2)] = 1;
    blurAll(f); f.bbDirty = true; f.dirty = true; f.next = 0; f.snap = true; return true;
  };
  E.fogInfo = function () { var f = fogFor(PW.state()); return { cells: f.CW, discovered: f.nDisc, share: f.nDisc / (f.CW * f.CW) }; };
  E.begin = function (o) {
    o = o || {}; F = null; OV = null; TEX.clear(); TEXH.clear(); TEXST = null; var st = PW.state(); fogFor(st); ov();
    if (o.fog) E.importFog(o.fog);
    if (o.home && (!o.fog || o.fresh)) E.discoverDisc(o.home.x, o.home.y, K.homeR);
    mm.mode = 'world'; mm.dirty = true; mm.first = true; mm.sig = ''; mm.fogCv = null; mmInit(); refresh(); fogFor(st).next = (typeof time !== 'undefined' ? time : 0) + K.fogEvery;
  };

  /* ---------------------------------------------------------------- camera ---------------------------------------------------------------- */
  E.clampCam = function () {
    var st = PW.state(), x = (camY / TH2 + camX / TW2) / 2, y = (camY / TH2 - camX / TW2) / 2, lo = -st.ox - K.ext, hi = st.G - st.ox + K.ext, cx = clampn(x, lo, hi), cy = clampn(y, -st.oy - K.ext, st.G - st.oy + K.ext);
    if (cx !== x || cy !== y) { camX = (cx - cy) * TW2; camY = (cx + cy) * TH2; }
  };
  E.zoomMin = function () { return K.zmin; };

  /* ---------------------------------------------------------------- minimap of the world ---------------------------------------------------------------- */
  /* The minimap is a ROUND field with a thin gold rim (CSS on #mmWrap.mmRound + a circular clip) showing the SURROUNDING RADIUS of the camera at a fixed scale (K.mmMin
     tiles = km across, no auto zoom). Drag it to look further away: it then shows what was already explored there (remembered, dimmed; cities and buildings last seen; the
     home village; the marching party). Everything never discovered is a soft blue-grey mist that feathers into the circle's edge, so no outline or diamond is ever seen.
     A short tap without dragging opens the full map; the house button on the rim goes Home (Home view); the recenter button (shown when panned) snaps back (a double tap is not used: a tap already opens the map). */
  var mm = { mode: 'world', size: 0, dirty: true, lastBase: 0, view: null, inited: false, saved: null, cx: 0, cy: 0, span: 0, first: true, fogCv: null, fogImg: null, sig: '', hits: [], rimHome: false, px: 0, py: 0, home: null, rec: null, drag: null };
  K.mmMin = 100; K.mmMargin = 1.35; K.mmHint = 0.05; K.mmDim = 0.3;
  function mmInit() {
    if (mm.inited) return; mm.inited = true;
    var cv = doc.getElementById('mm'), wrap = doc.getElementById('mmWrap'); if (!cv || !wrap) return;
    mm.saved = { w: cv.width, h: cv.height };
    var css = doc.createElement('style');
    css.textContent = '#mmWrap.mmRound{border-radius:50%;padding:2px;border:2px solid #c9a253;background:rgba(10,14,9,.5);-webkit-backdrop-filter:none;backdrop-filter:none;line-height:0;box-shadow:0 2px 10px rgba(0,0,0,.55);cursor:pointer}#mmWrap.mmRound canvas{border-radius:50%;display:block}';
    css.textContent += '#mmHome,#mmRec{position:absolute;width:22px;height:22px;border-radius:11px;font:700 13px/20px Palatino,Georgia,serif;color:#fff3d0;background:rgba(10,14,9,.86);border:1px solid #c9a253;text-align:center;padding:0;cursor:pointer;touch-action:manipulation;line-height:20px}#mmHome{left:7px;top:7px}#roamHomeSend{position:absolute;left:calc(50% - 27px);top:calc(50% - 68px);width:36px;height:36px;box-sizing:border-box;border:0;border-radius:50%;padding:0;font:700 15px/36px Palatino,Georgia,serif;color:#fff3d0;text-align:center;cursor:pointer;touch-action:manipulation;display:none;background:radial-gradient(circle,rgba(10,14,9,.9) 0 9px,#c9a253 9.5px 11px,transparent 11.5px)}#mmRec{left:7px;bottom:7px;display:none}';
    doc.head.appendChild(css);
    var hb = doc.createElement('button'), rb = doc.createElement('button'), sb = doc.createElement('button');
    hb.id = 'mmHome'; hb.type = 'button'; hb.innerHTML = '&#8962;'; hb.title = tt('Home'); hb.setAttribute('aria-label', tt('Home'));
    sb.id = 'roamHomeSend'; sb.type = 'button'; sb.innerHTML = '&#187;'; sb.title = tt('Send group home'); sb.setAttribute('aria-label', tt('Send group home'));
    rb.id = 'mmRec'; rb.type = 'button'; rb.innerHTML = '&#9678;'; rb.title = tt('Recenter'); rb.setAttribute('aria-label', tt('Recenter'));
    [hb, rb, sb].forEach(function (b) { b.addEventListener('pointerdown', function (ev) { ev.stopPropagation(); }); wrap.appendChild(b); });
    /* Home: TAP = the camera jumps home; HOLD (about 450 ms) = send the group home on its long walk (the small » button beside it does the same) */
    var hold = null, held = false; function holdClear() { if (hold) { clearTimeout(hold); hold = null; } }
    function sendHome() { var R = root.PE_ROAM; if (R && R.sendHome) R.sendHome(); }
    hb.addEventListener('pointerdown', function () { held = false; holdClear(); hold = setTimeout(function () { hold = null; var R = root.PE_ROAM; if (R && R.canSendHome) { held = true; sendHome(); } }, 450); });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (n) { hb.addEventListener(n, holdClear); });
    hb.addEventListener('click', function (ev) {
      ev.stopPropagation(); if (held) { held = false; return; }
      var R = root.PE_ROAM; if (R && R.homeView) R.homeView();
      try { if (R && R.canSendHome && !localStorage.getItem('pe_hint_homehold')) { localStorage.setItem('pe_hint_homehold', '1'); setTimeout(function () { if (typeof toast === 'function') toast(tt('Hold to send the group home')); }, 1500); } } catch (_) {}
    });
    sb.addEventListener('click', function (ev) { ev.stopPropagation(); sendHome(); });
    rb.addEventListener('click', function (ev) { ev.stopPropagation(); E.mmRecenter(); });
    mm.home = hb; mm.rec = rb; mm.dip = root.PE_DIPLO && PE_DIPLO.makeButton ? PE_DIPLO.makeButton(wrap) : null;     /* the diplomacy button: the rim's top-right, opposite the house */
    /* drag = pan the minimap view; a short tap = the full map */
    function pt(ev) { var r = cv.getBoundingClientRect(); return { x: (ev.clientX - r.left) * (cv.width / r.width), y: (ev.clientY - r.top) * (cv.height / r.height) }; }
    cv.addEventListener('pointerdown', function (ev) { if (!E.on()) return; var q = pt(ev); mm.drag = { x: q.x, y: q.y, mx: 0, t: now(), moved: false }; try { cv.setPointerCapture(ev.pointerId); } catch (_) {} });
    cv.addEventListener('pointermove', function (ev) {
      var d = mm.drag; if (!d || !E.on()) return; var q = pt(ev), k = (mm.view ? mm.view.span : K.mmMin) / cv.width;
      if (!d.moved && Math.hypot(q.x - d.x, q.y - d.y) < 4) return; d.moved = true;
      mm.px -= (q.x - d.x) * k; mm.py -= (q.y - d.y) * k; d.x = q.x; d.y = q.y;
      var lim = PW.state().G * 0.75; mm.px = clampn(mm.px, -lim, lim); mm.py = clampn(mm.py, -lim, lim);
    });
    function up(ev) {
      var d = mm.drag; mm.drag = null; if (!d || !E.on()) return;
      if (d.moved) return; var q = pt(ev), tn = now();
      E.mmTap(q.x, q.y);
    }
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', function () { mm.drag = null; });
  }
  E.mmRecenter = function () { mm.px = 0; mm.py = 0; return true; };
  E.mmPan = function (dx, dy) { mm.px += dx; mm.py += dy; return [mm.px, mm.py]; };
  E.mmToggle = function (mode) { return mm.mode; };                          /* kept for old callers: the minimap no longer has modes, it auto-zooms */
  E.mmMode = function () { return mm.mode; };
  function mmCheck() {
    var cv = doc.getElementById('mm'); if (!cv) return;
    if (cv.width !== K.mm || cv.height !== K.mm) { cv.width = cv.height = K.mm; mm.dirty = true; mm.sig = ''; }
  }
  var smooth = function (a, b, t0, t1) { var t = clampn((a - t0) / (t1 - t0), 0, 1); return t * t * (3 - 2 * t); };
  /* the explored region: the bounding box (tiles) of the discovered grid, kept as cells are discovered */
  function bbox(f) {
    if (f.bbDirty) { var i0 = 1e9, j0 = 1e9, i1 = -1, j1 = -1, CW = f.CW, d = f.disc, i, j; for (j = 0; j < CW; j++) for (i = 0; i < CW; i++) if (d[j * CW + i]) { if (i < i0) i0 = i; if (i > i1) i1 = i; if (j < j0) j0 = j; if (j > j1) j1 = j; } f.bb = i1 < 0 ? null : { i0: i0, j0: j0, i1: i1, j1: j1 }; f.bbDirty = false; }
    return f.bb;
  }
  /* where the minimap looks: the camera plus the pan of the drag, at a fixed span */
  function mmTarget(st, f) { var ct = camTile(st); return { cx: ct.x + mm.px, cy: ct.y + mm.py, span: K.mmMin }; }
  function mmFog(st, f, v, S) {
    var k = v.span / S, sig = [Math.round(v.x0 / k * 4), Math.round(v.y0 / k * 4), Math.round(v.span * 4), f.nDisc, f.ver, S, K.mmHint, K.mmDim].join();
    if (mm.sig === sig && mm.fogCv) return;
    mm.sig = sig;
    if (!mm.fogCv || mm.fogCv.width !== S) { mm.fogCv = doc.createElement('canvas'); mm.fogCv.width = mm.fogCv.height = S; mm.fogImg = mm.fogCv.getContext('2d').createImageData(S, S); }
    var d = mm.fogImg.data, CW = f.CW, dd = f.dd, vs = f.vs, mist = 1 - K.mmHint, dim = K.mmDim, M = [160, 176, 194], D = [16, 24, 36], R2 = S / 2, q = 0;
    /* bilinear over the eased cell values (cell centres), so the mist feathers instead of stepping in 2-tile blocks as the map scrolls */
    function at(arr, ci, cj) { return arr[(cj < 0 ? 0 : cj >= CW ? CW - 1 : cj) * CW + (ci < 0 ? 0 : ci >= CW ? CW - 1 : ci)]; }
    for (var py = 0; py < S; py++) {
      var gy = v.y0 + (py + 0.5) * k, fy = gy / 2 - 0.5, cj = Math.floor(fy), ty = fy - cj, inY = gy >= 0 && gy < CW * 2;
      for (var px = 0; px < S; px++, q += 4) {
        var gx = v.x0 + (px + 0.5) * k, fx = gx / 2 - 0.5, ci = Math.floor(fx), tx = fx - ci, w00 = (1 - tx) * (1 - ty), w10 = tx * (1 - ty), w01 = (1 - tx) * ty, w11 = tx * ty;
        var dv = (inY && gx >= 0 && gx < CW * 2) ? at(dd, ci, cj) * w00 + at(dd, ci + 1, cj) * w10 + at(dd, ci, cj + 1) * w01 + at(dd, ci + 1, cj + 1) * w11 : 0;
        var rr = Math.hypot(px + 0.5 - R2, py + 0.5 - R2) / R2, edge = smooth(rr, 0, 0.80, 1.0);            /* the mist closes in softly toward the rim */
        var vv = at(vs, ci, cj) * w00 + at(vs, ci + 1, cj) * w10 + at(vs, ci, cj + 1) * w01 + at(vs, ci + 1, cj + 1) * w11;
        var aM = Math.min(1, mist * (1 - dv) + edge * 0.9 * (1 - (1 - dv) * mist)), aD = dim * dv * (1 - Math.min(1, vv * 1.1)) * (1 - edge), a = aM + aD * (1 - aM);
        if (a < 0.004) { d[q + 3] = 0; continue; }
        var wm = aM / (aM + aD * (1 - aM) + 1e-6);
        d[q] = M[0] * wm + D[0] * (1 - wm); d[q + 1] = M[1] * wm + D[1] * (1 - wm); d[q + 2] = M[2] * wm + D[2] * (1 - wm); d[q + 3] = a * 255;
      }
    }
    mm.fogCv.getContext('2d').putImageData(mm.fogImg, 0, 0);
  }
  E.mmView = function () { return mm.view; };
  /* returns true when the roam minimap drew (index.html's renderMM then does nothing) */
  E.drawMM = function (c, cv) {
    var wrap = doc.getElementById('mmWrap');
    if (!E.on()) { if (wrap) wrap.classList.remove('mmRound'); if (mm.home) { mm.home.style.display = 'none'; mm.rec.style.display = 'none'; } if (root.PE_DIPLO) PE_DIPLO.showButton(false); if (mm.saved && cv && (cv.width !== mm.saved.w || cv.height !== mm.saved.h) && mm.restored !== true) { cv.width = mm.saved.w; cv.height = mm.saved.h; mm.restored = true; } return false; }
    mm.restored = false; mmInit(); mmCheck(); if (wrap) wrap.classList.add('mmRound');
    if (mm.rec) mm.rec.style.display = Math.hypot(mm.px, mm.py) > 3 ? 'block' : 'none'; if (mm.home) mm.home.style.display = 'block'; if (root.PE_DIPLO) PE_DIPLO.showButton(true);
    var st = PW.state(), S = cv.width, f = fogFor(st), i, tg = mmTarget(st, f);
    if (mm.first || !mm.span) { mm.cx = tg.cx; mm.cy = tg.cy; mm.span = tg.span; mm.first = false; }
    else { var e = mm.drag ? 1 : 0.35; mm.cx += (tg.cx - mm.cx) * e; mm.cy += (tg.cy - mm.cy) * e; mm.span = tg.span; }
    var v = { x0: mm.cx - mm.span / 2, y0: mm.cy - mm.span / 2, span: mm.span }, k = S / v.span; mm.view = v; mm.target = tg;
    var o = ov(), ox = st.ox, oy = st.oy;
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, S, S); c.save(); c.beginPath(); c.arc(S / 2, S / 2, S / 2, 0, 6.2832); c.clip();
    c.fillStyle = '#3a6a99'; c.fillRect(0, 0, S, S);
    c.imageSmoothingEnabled = true; c.setTransform(k * OVS, 0, 0, k * OVS, -v.x0 * k, -v.y0 * k); c.drawImage(o.cv, 0, 0); c.setTransform(1, 0, 0, 1, 0, 0);
    mmFog(st, f, v, S); c.drawImage(mm.fogCv, 0, 0);
    function X(gx) { return (gx - v.x0) * k; } function Y(gy) { return (gy - v.y0) * k; }
    var vis = function (gx, gy) { var ci = Math.floor(gx / 2), cj = Math.floor(gy / 2); if (ci < 0 || cj < 0 || ci >= f.CW || cj >= f.CW) return false; var k = cj * f.CW + ci; return (f.visU[k] > f.visB[k] ? f.visU[k] : f.visB[k]) > 0.5; };
    /* cities you have found stay on the map for good: clear in sight, dimmed when remembered */
    st.sites.forEach(function (s) {
      if (!discAt(f, s.gx >> 1, s.gy >> 1)) return; var x = X(s.gx), y = Y(s.gy); if (x < -3 || y < -3 || x > S + 3 || y > S + 3) return;
      var r = s.t <= 1 ? 2.6 : s.t === 2 ? 2.1 : s.t === 3 ? 1.6 : 1.3; c.fillStyle = vis(s.gx, s.gy) ? '#f4ecd2' : 'rgba(214,206,176,.78)'; c.fillRect(x - r, y - r, r * 2, r * 2); c.strokeStyle = 'rgba(20,16,8,.8)'; c.lineWidth = 0.6; c.strokeRect(x - r, y - r, r * 2, r * 2);
      if (root.PE_DIPLO) PE_DIPLO.mmRing(c, x, y, r * 1.2, s);                                   /* a red ring on an Enemy realm's cities, a green one on an Ally's */
    });
    function dot(gx, gy, sz, col) { var x = X(gx), y = Y(gy); if (x < 0 || y < 0 || x > S || y > S) return; c.fillStyle = col; c.fillRect(x - sz / 2, y - sz / 2, sz, sz); }
    st.dormant.forEach(function (rec) {
      rec.buildings.forEach(function (b) { if (!b.dead && b.team === 0 && !b.scenery) dot(b.cx !== undefined ? b.cx : b.tx + 1, b.cy !== undefined ? b.cy : b.ty + 1, b.type === 'tc' ? 5 : 3.2, '#4d84dd'); });
      rec.units.forEach(function (u) { if (!u.dead && u.team === 0) { if (u.type === 'vill') dot(u.x, u.y, 2.6, '#9dbcf0'); else dot(u.x, u.y, 3.4, '#ffffff'); } });   /* sleeping soldiers: bright, you can always find your army */
    });
    for (i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead || b.team !== 0 || b.scenery) continue; dot(b.cx + ox, b.cy + oy, b.type === 'tc' ? 5 : 3.2, '#4d84dd'); }
    var gu = [];
    for (i = 0; i < units.length; i++) { var u = units[i]; if (u.dead || u.team !== 0 || u.garrisoned) continue; dot(u.x + ox, u.y + oy, 2.6, '#bcd2ff'); gu.push(u); }
    /* the camera: the screen's four corners, back on the ground; never drawn smaller than a few pixels */
    var px0 = 1e9, py0 = 1e9, px1 = -1e9, py1 = -1e9; c.strokeStyle = 'rgba(255,255,255,.92)'; c.lineWidth = 1; c.beginPath();
    [[0, 0], [cw, 0], [cw, ch], [0, ch]].forEach(function (p, n) {
      var w = scr2wS(p[0], p[1]), t = tileOf(w[0], w[1]), x = X(t[0] + ox), y = Y(t[1] + oy); if (n) c.lineTo(x, y); else c.moveTo(x, y);
      px0 = Math.min(px0, x); py0 = Math.min(py0, y); px1 = Math.max(px1, x); py1 = Math.max(py1, y);
    });
    c.closePath(); c.stroke(); mm.camBox = { w: px1 - px0, h: py1 - py0 };
    if (px1 - px0 < 7 || py1 - py0 < 7) { var mx = (px0 + px1) / 2, my = (py0 + py1) / 2; c.strokeRect(mx - 3.5, my - 3.5, 7, 7); }
    /* your group: a ring that is always legible */
    if (gu.length) { var gx = 0, gy = 0; gu.forEach(function (u) { gx += u.x; gy += u.y; }); var mx2 = X(gx / gu.length + ox), my2 = Y(gy / gu.length + oy); c.strokeStyle = '#ffffff'; c.lineWidth = 1.2; c.beginPath(); c.arc(mx2, my2, 4.2, 0, 6.2832); c.stroke(); }
    /* markers: the home village (a house, on the rim as an arrow when it is out of the circle) and the marching party (an ember diamond) */
    mm.hits = []; var HP = root.PE_ROAM && root.PE_ROAM.home, PP = root.PE_HOME && root.PE_HOME.position && root.PE_HOME.position(), R0 = S / 2;
    function rim(px, py) { var dx = px - R0, dy = py - R0, d = Math.hypot(dx, dy), lim = R0 - 7; if (d <= lim) return { x: px, y: py, out: false }; return { x: R0 + dx / d * lim, y: R0 + dy / d * lim, out: true, a: Math.atan2(dy, dx) }; }
    if (HP) {
      var m = rim(X(HP.x), Y(HP.y)); mm.rimHome = m.out; mm.hits.push({ kind: 'home', x: m.x, y: m.y });
      c.save(); c.translate(m.x, m.y); c.fillStyle = '#f2d27a'; c.strokeStyle = '#2a1e08'; c.lineWidth = 1.1;
      c.beginPath(); c.moveTo(-5, 1); c.lineTo(0, -5); c.lineTo(5, 1); c.lineTo(5, 5); c.lineTo(-5, 5); c.closePath(); c.fill(); c.stroke();
      c.fillStyle = '#6b4a14'; c.fillRect(-1.3, 1.5, 2.6, 3.5); c.restore();
    }
    if (PP) {
      var q = rim(X(PP.x), Y(PP.y)), pulse = 0.5 + 0.5 * Math.sin((typeof time !== 'undefined' ? time : 0) * 5); mm.hits.push({ kind: 'party', x: q.x, y: q.y });
      c.save(); c.translate(q.x, q.y); c.rotate(0.785); c.fillStyle = PP.goal ? '#ff9a3c' : '#c9a253'; c.strokeStyle = '#2a1608'; c.lineWidth = 1.2; c.fillRect(-3.6, -3.6, 7.2, 7.2); c.strokeRect(-3.6, -3.6, 7.2, 7.2);
      if (PP.goal) { c.rotate(-0.785); c.strokeStyle = 'rgba(255,170,80,' + (0.35 + 0.4 * pulse) + ')'; c.beginPath(); c.arc(0, 0, 6 + 2 * pulse, 0, 6.2832); c.stroke(); } c.restore();
    }
    if (root.PE_RENC && PE_RENC.active && PE_RENC.active()) {                                    /* the healing stations (map monasteries) you have found: a small pale cross */
      var sg = PE_RENC.stations({ gx: mm.cx, gy: mm.cy }); c.save(); c.lineCap = 'round';
      sg.forEach(function (q) { var x = X(q.gx), y = Y(q.gy); if (x < 3 || y < 3 || x > S - 3 || y > S - 3) return; c.strokeStyle = 'rgba(20,16,8,.85)'; c.lineWidth = 3; c.beginPath(); c.moveTo(x, y - 3.4); c.lineTo(x, y + 3.4); c.moveTo(x - 2.6, y - 1.2); c.lineTo(x + 2.6, y - 1.2); c.stroke(); c.strokeStyle = '#f4ecd2'; c.lineWidth = 1.4; c.stroke(); });
      c.restore();
    }
    if (root.PE_RAID) { try { PE_RAID.mmDraw(c, X, Y, rim); } catch (_) {} }                    /* a raid on its way: a dashed line to the village and a pulsing dot */
    if (root.PE_SIEGE) { try { PE_SIEGE.mmDraw(c, X, Y, rim); } catch (_) {} }                  /* a siege on your village: a red ring at the engines (siege.js) */
    c.restore();
    return true;
  };
  /* a short tap on the minimap opens the full map (Home is the house button on the rim) */
  E.mmTap = function (px, py) { if (typeof paused !== 'undefined' && paused) return true;   /* F08: a paused game (the pause card, the Map) ignores the minimap: closing the Map would unpause it */
    var R = root.PE_ROAM; if (R && R.openMap) R.openMap(); return true; };
  E.mmNav = function (e, cv) { return E.on(); };                              /* index.html's own pointer handlers: the minimap handles its pointers itself (mmInit) */
  /* put the camera on a GLOBAL tile; the camera is then free of the army until the next order or the Army button */
  E.warmGround = function () { WARM = now() + K.warmMs; };   /* the next frames may build many ghost ground textures at once (Home, Army, minimap and scout jumps) */
  E.lookAt = function (gx, gy) {
    var st = PW.state(), lx = gx - st.ox, ly = gy - st.oy; camX = (lx - ly) * TW2; camY = (lx + ly) * TH2; E.clampCam();
    if (typeof followMute !== 'undefined') followMute = 2.5;
    if (root.PE_ROAM) root.PE_ROAM.camFree = true;
    E.warmGround(); E.refresh(); mm.dirty = true;
  };
  E.mmInfo = function () { var cv = doc.getElementById('mm'), wrap = doc.getElementById('mmWrap'); return { mode: mm.mode, size: cv ? cv.width : 0, view: mm.view, span: mm.span, target: mm.target, round: !!(wrap && wrap.classList.contains('mmRound')), hits: mm.hits, camBox: mm.camBox }; };
  /* unit tests only (tests/unit/harness.cjs sets __PE_TEST__): the fog internals, read-only use */
  if (root.__PE_TEST__) E._test = { fog: function () { return F; }, fogFor: fogFor, blurAt: blurAt, light: light, setDisc: setDisc, stepFog: stepFog, discAt: discAt };
})(typeof self !== 'undefined' ? self : this);
