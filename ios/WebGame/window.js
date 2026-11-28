/* Medieval Ages: SLIDING ACTIVE WINDOW over a global compressed tile map (engine spike, docs/ENGINE_WINDOW_SPIKE.md).
 *
 * A plain classic script, inert unless the URL hash starts with #roam. It does two things:
 *   1. At load time (before the game script) it publishes window.PE_WIN_SIZE (56 or 96, #roam&win=96) so that index.html's
 *      `const MAP=window.PE_WIN_SIZE||56` sizes every engine array to the window. That is the only change the engine needs.
 *   2. PE_WINDOW: a global G x G tile map (typed arrays) derived deterministically from the baked world (world_decode.js:
 *      terrain class, elevation, rivers, settlements), generated lazily per chunk (CH = window/2), resources placed per chunk by a
 *      seeded generator (no Math.random), and the window machinery: copy the window out of the global map, shift the window
 *      by one chunk when the group nears the edge, translate every live entity, park the rest as dormant per chunk key
 *      (an in-memory Map, exportable as JSON), restore them when their chunk returns.
 *
 * Global tile (gx,gy): 1 tile = 4000/F m, F world-cell compression (default 4: 1 km per tile, London-Edinburgh ~530 tiles).
 * Engine tile codes: 0 grass 1 dirt 2 water 3 sand. Engine entities live in LOCAL window coordinates; global = local + origin.
 */
(function (root) {
  'use strict';
  var H = (root.location && root.location.hash) || '', ON = /^#roam/.test(H);
  function hp(name, def) { var m = new RegExp('[&?#]' + name + '=([^&]+)').exec(H); return m ? m[1] : def; }
  if (ON) { var wn = parseInt(hp('win', '56'), 10); root.PE_WIN_SIZE = (wn >= 32 && wn <= 160 && wn % 2 === 0) ? wn : 56; }

  /* ---------------- deterministic helpers (integer hash, no Math.random, no Math.sin) ---------------- */
  function hash2(a, b, s) {
    var h = (Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263) + Math.imul(s | 0, 2246822519)) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16; return (h >>> 0) / 4294967296;
  }
  function vn(x, y, s) {
    var xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
    var a = hash2(xi, yi, s), b = hash2(xi + 1, yi, s), c = hash2(xi, yi + 1, s), d = hash2(xi + 1, yi + 1, s);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  }
  function mulberry(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; var t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function fnv(s, v) { return (Math.imul(s ^ (v | 0), 16777619)) >>> 0; }
  function clampn(v, a, b) { return v < a ? a : v > b ? b : v; }
  var now = function () { return root.performance ? root.performance.now() : Date.now(); };

  /* world terrain classes: 0 sea 1 coast 2 lake 3 plains 4 forest 5 hills 6 mountains 7 snow 255 void */
  var HIL = [0, 0, 0, 0, 0.1, 1.0, 1.7, 2.2], FOR = [0, 0, 0, 0.08, 0.75, 0.25, 0.1, 0];
  var NLAYER = 7;   /* bytes per global tile: T E FD WD CI DC FL */

  var S = null;     /* the active spike instance */

  function create(world, o) {
    o = o || {};
    var G = o.G || 1024, F = o.F || 4, WIN = o.win || 56, CH = WIN / 2, seed = o.seed || 1415, N = G * G, i, j;
    var NC = Math.ceil(G / CH);
    var st = {
      world: world, G: G, F: F, WIN: WIN, CH: CH, NC: NC, seed: seed, margin: o.margin || 8,
      T: new Uint8Array(N), E: new Uint8Array(N), FD: new Uint8Array(N), WD: new Uint8Array(N), CI: new Uint8Array(N), DC: new Uint8Array(N), FL: new Uint8Array(N),
      built: new Uint8Array(NC * NC), nBuilt: 0, genMs: 0, ox: 0, oy: 0, dormant: new Map(), log: [], shifts: 0,
      sites: [], siteB: new Map(), rivB: new Map(), segs: [], busy: false, fade: !!o.fade, cities: new Map()
    };
    /* origin cell: the start settlement (or the middle of the data) sits at the centre of the global map */
    var cx0 = o.cx, cy0 = o.cy;
    if (cx0 === undefined) { cx0 = world.W / 2; cy0 = world.H / 2; }
    st.c0x = cx0 - G / (2 * F); st.c0y = cy0 - G / (2 * F);
    /* settlements -> sites (o.nodes: the difficulty's frontier outposts, realm.js; the baked world itself is never modified) */
    var allNodes = o.nodes && o.nodes.length ? world.nodes.concat(o.nodes) : world.nodes;
    for (i = 0; i < allNodes.length; i++) {
      var n = allNodes[i], gx = Math.floor((n.x + 0.5 - st.c0x) * F), gy = Math.floor((n.y + 0.5 - st.c0y) * F);
      if (gx < 4 || gy < 4 || gx >= G - 4 || gy >= G - 4) continue;
      st.sites.push({ id: n.id, name: n.n, t: n.t, k: n.k, port: n.port || 0, gx: gx, gy: gy, idx: st.sites.length });
    }
    st.sites.forEach(function (s) { addBucket(st, st.siteB, s.gx - 26, s.gy - 26, s.gx + 26, s.gy + 26, s);   /* wide enough for the biggest city (walls 14 + suburbs) */ });
    /* rivers: polylines (quarter cells) -> global tile segments, bucketed per chunk with a 3 tile margin */
    for (i = 0; i < world.rivers.length; i++) {
      var rv = world.rivers[i], p = rv.p, s0 = 0, px = null, py = null;
      for (j = 0; j + 1 < p.length; j += 2) {
        var qx = (p[j] / 4 - st.c0x) * F, qy = (p[j + 1] / 4 - st.c0y) * F;
        if (px !== null) {
          var L = Math.hypot(qx - px, qy - py);
          if (!(Math.max(px, qx) < -3 || Math.min(px, qx) > G + 3 || Math.max(py, qy) < -3 || Math.min(py, qy) > G + 3)) {
            var sg = { ax: px, ay: py, bx: qx, by: qy, s0: s0, L: L, r: rv.m ? 1.25 : 0.8, id: i, off: Math.floor(hash2(i, 77, seed) * 40) };
            st.segs.push(sg);
            addBucket(st, st.rivB, Math.min(px, qx) - 3, Math.min(py, qy) - 3, Math.max(px, qx) + 3, Math.max(py, qy) + 3, sg);
          }
          s0 += L;
        }
        px = qx; py = qy;
      }
    }
    return st;
  }
  function addBucket(st, map, x0, y0, x1, y1, item) {
    var c0 = Math.max(0, Math.floor(x0 / st.CH)), c1 = Math.min(st.NC - 1, Math.floor(x1 / st.CH)), r0 = Math.max(0, Math.floor(y0 / st.CH)), r1 = Math.min(st.NC - 1, Math.floor(y1 / st.CH));
    for (var r = r0; r <= r1; r++) for (var c = c0; c <= c1; c++) { var k = r * st.NC + c, l = map.get(k); if (!l) map.set(k, l = []); l.push(item); }
  }

  /* ---------------- sampling the world ---------------- */
  function cellAt(w, fx, fy) { var i = Math.floor(fx), j = Math.floor(fy); return (i < 0 || j < 0 || i >= w.W || j >= w.H) ? 255 : w.terrain[j * w.W + i]; }
  function bil(w, tab, fx, fy) {
    var x = fx - 0.5, y = fy - 0.5, i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j;
    function t(a, b) { var c = cellAt(w, a, b); return c > 7 ? 0 : tab[c]; }
    var a = t(i, j), b = t(i + 1, j), c = t(i, j + 1), d = t(i + 1, j + 1);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  }
  /* 0 land, 1 water, 2 wilderness. The void of the bake is the sea in the west and north (the Atlantic corner) but the EAST frontier is
     impassable mountain and forest wilderness, never water and never black (docs/OVERWORLD_DESIGN.md "no dark edges"). */
  function baseKind(st, gx, gy) {
    var fx = st.c0x + (gx + 0.5) / st.F, fy = st.c0y + (gy + 0.5) / st.F, w = st.world;
    var jx = fx + (vn(gx * 0.07, gy * 0.07, 11) - 0.5) * 0.9, jy = fy + (vn(gx * 0.07 + 50, gy * 0.07 + 50, 12) - 0.5) * 0.9;
    var c = cellAt(w, jx, jy);
    if (c <= 2) return 1;
    if (c > 7) return (jx >= w.W * 0.55 && jy >= 0 && jy < w.H) ? 2 : 1;
    return 0;
  }
  function baseWater(st, gx, gy) { return baseKind(st, gx, gy) === 1; }

  /* ---------------- chunk generation (pure function of the world, the seed and the chunk key) ---------------- */
  function genChunk(st, cx, cy) {
    var k = cy * st.NC + cx; if (st.built[k]) return; var t0 = now();
    var G = st.G, CH = st.CH, x0 = cx * CH, y0 = cy * CH, x1 = Math.min(G, x0 + CH), y1 = Math.min(G, y0 + CH), B = CH + 2, w = st.world, x, y, i;
    var wb = new Uint8Array(B * B), rv = new Uint8Array(B * B), wl = new Uint8Array(B * B);          /* water (1) with the 1 tile margin; river (1); wilderness (1) */
    for (y = y0 - 1; y <= y1; y++) for (x = x0 - 1; x <= x1; x++) {
      var bi = (y - y0 + 1) * B + (x - x0 + 1);
      if (x < 0 || y < 0 || x >= G || y >= G) wb[bi] = 1; else { var kd = baseKind(st, x, y); wb[bi] = kd === 1 ? 1 : 0; wl[bi] = kd === 2 ? 1 : 0; }
    }
    var sg = st.rivB.get(k);
    if (sg) for (i = 0; i < sg.length; i++) {
      var s = sg[i], steps = Math.max(1, Math.ceil(s.L / 0.35));
      for (var q = 0; q <= steps; q++) {
        var f = q / steps, ps = s.s0 + s.L * f;
        if ((ps + s.off) % 36 < 5) continue;                              /* a ford: the river is not stamped here */
        var px = s.ax + (s.bx - s.ax) * f, py = s.ay + (s.by - s.ay) * f, rr = s.r;
        for (y = Math.floor(py - rr); y <= py + rr; y++) for (x = Math.floor(px - rr); x <= px + rr; x++) {
          if (x < x0 - 1 || x > x1 || y < y0 - 1 || y > y1) continue;
          var dx = x + 0.5 - px, dy = y + 0.5 - py; if (dx * dx + dy * dy > rr * rr) continue;
          var bj = (y - y0 + 1) * B + (x - x0 + 1); wb[bj] = 1; rv[bj] = 1;
        }
      }
    }
    var sites = st.siteB.get(k) || [], br = null;
    /* a river never runs over a town: the two 3 tile wide cross streets of every settlement (and its 5 x 5 centre) are a bridge / ford (dry sand) where the
       river would cross them, so the centre, the gates and the road between them are land; the rest of the river inside the walls stays water */
    if (sites.length && rv.some(function (v) { return v; })) {
      br = new Uint8Array(B * B);
      for (i = 0; i < sites.length; i++) {
        var si = sites[i], rkb = root.PE_CITY && root.PE_CITY.rankOf ? root.PE_CITY.rankOf(si.t) : { r: 8, hr: 8 }, EB = (rkb.r > 0 ? rkb.r : rkb.hr) + 4;
        for (y = Math.max(y0 - 1, si.gy - EB); y <= Math.min(y1, si.gy + EB); y++) for (x = Math.max(x0 - 1, si.gx - EB); x <= Math.min(x1, si.gx + EB); x++) {
          var ddx = Math.abs(x - si.gx), ddy = Math.abs(y - si.gy);
          if (!(ddx <= 1 || ddy <= 1 || (ddx <= 2 && ddy <= 2))) continue;
          var bk = (y - y0 + 1) * B + (x - x0 + 1);
          if (rv[bk] && !baseWater(st, x, y)) { rv[bk] = 0; wb[bk] = 0; br[bk] = 1; }
        }
      }
    }
    for (y = y0; y < y1; y++) for (x = x0; x < x1; x++) {
      var gi = y * G + x, bi2 = (y - y0 + 1) * B + (x - x0 + 1), fx = st.c0x + (x + 0.5) / st.F, fy = st.c0y + (y + 0.5) / st.F;
      if (wb[bi2]) {
        st.T[gi] = 2; st.E[gi] = 0; st.FD[gi] = 0; st.DC[gi] = 0; st.CI[gi] = 0;
        st.WD[gi] = rv[bi2] ? 215 : clampn(Math.round(70 + vn(x * 0.06, y * 0.06, 13) * 150), 60, 255);
        st.FL[gi] = rv[bi2] ? 1 : 0; continue;
      }
      if (wl[bi2]) {                                                       /* wilderness: a wall of rock, with forested foothills where it meets the land */
        var foot = baseKind(st, x - 3, y) === 0 || baseKind(st, x + 3, y) === 0 || baseKind(st, x, y - 3) === 0 || baseKind(st, x, y + 3) === 0;
        if (foot && vn(x * 0.2, y * 0.2, 51) > 0.3) { st.T[gi] = 0; st.E[gi] = 1; st.FD[gi] = 255; st.WD[gi] = 0; st.CI[gi] = clampn(Math.round(vn(x * 0.3, y * 0.3, 3) * 3), 0, 6); st.DC[gi] = 0; st.FL[gi] = 0; }
        else { st.T[gi] = 1; st.E[gi] = 2; st.FD[gi] = 0; st.WD[gi] = 0; st.CI[gi] = clampn(Math.round(vn(x * 0.3, y * 0.3, 3) * 4), 0, 4); st.DC[gi] = 0; st.FL[gi] = 4; }
        continue;
      }
      var near = wb[bi2 - 1] || wb[bi2 + 1] || wb[bi2 - B] || wb[bi2 + B];
      if (br && br[bi2]) { st.T[gi] = 3; st.E[gi] = 0; st.FD[gi] = 0; st.WD[gi] = 0; st.CI[gi] = Math.floor(hash2(x, y, 8) * 4); st.DC[gi] = 0; st.FL[gi] = 0; continue; }   /* the bridge / ford */
      var hil = bil(w, HIL, fx, fy), fo = bil(w, FOR, fx, fy), fl = 0;
      var sd = 99; for (i = 0; i < sites.length; i++) { var dd = Math.hypot(x + 0.5 - sites[i].gx, y + 0.5 - sites[i].gy); if (dd < sd) sd = dd; }
      var h = hil + (vn(x * 0.08, y * 0.08, 21) - 0.5) * 1.0 - Math.max(0, 12 - sd) * 0.25;
      var e = near ? 0 : (h > 1.8 ? 2 : h > 1.05 ? 1 : 0);
      if (hil > 2.0 && e === 2) fl |= 4;                                    /* snow: impassable rock */
      var t, ci, rocky = vn(x * 0.12, y * 0.12, 41) > 0.74 - hil * 0.2 && sd > 6;
      if (near) {
        if (hash2(x, y, 6) < 0.6 || fo === 0) { t = 3; ci = Math.floor(hash2(x, y, 8) * 4); } else { t = 1; ci = clampn(Math.round(vn(x * 0.3, y * 0.3, 3) * 4), 0, 4); }
      } else if (rocky || (fl & 4)) { t = 1; ci = clampn(Math.round(vn(x * 0.3, y * 0.3, 3) * 4), 0, 4); }
      else {
        t = 0; var nn = vn(x * 0.09, y * 0.09, 4) * 0.34 + vn(x * 0.17, y * 0.17, 1) * 0.44 + vn(x * 0.46, y * 0.46, 2) * 0.22;
        nn = clampn((nn - 0.5) * 1.45 + 0.55, 0, 1); ci = clampn(Math.round(nn * 6 + (hash2(x, y, 5) - 0.5) * 0.8), 0, 6);
      }
      var dc = 0; if (t === 0) { var r = hash2(x, y, 7); dc = r < 0.11 ? 1 : r < 0.16 ? 2 : r < 0.19 ? 3 : r < 0.22 ? 4 : r < 0.242 ? 5 : r < 0.262 ? 6 : 0; }
      var fdv = near ? 0 : clampn(Math.round(255 * (fo + (vn(x * 0.1, y * 0.1, 31) - 0.5) * 0.6 + (vn(x * 0.3, y * 0.3, 32) - 0.5) * 0.2 - Math.max(0, 8 - sd) * 0.1)), 0, 255);
      st.T[gi] = t; st.E[gi] = e; st.FD[gi] = fdv; st.WD[gi] = 0; st.CI[gi] = ci; st.DC[gi] = dc; st.FL[gi] = fl;
    }
    for (i = 0; i < sites.length; i++) if (sites[i].gx >= x0 && sites[i].gx < x1 && sites[i].gy >= y0 && sites[i].gy < y1) st.FL[sites[i].gy * G + sites[i].gx] |= 2;
    st.built[k] = 1; st.nBuilt++; st.genMs += now() - t0;
  }
  function ensure(st, cx, cy) { if (cx >= 0 && cy >= 0 && cx < st.NC && cy < st.NC) genChunk(st, cx, cy); }

  function chunkSum(st, cx, cy) {
    ensure(st, cx, cy);
    var s = 2166136261, G = st.G, CH = st.CH, x, y, gi;
    for (y = cy * CH; y < Math.min(G, cy * CH + CH); y++) for (x = cx * CH; x < Math.min(G, cx * CH + CH); x++) {
      gi = y * G + x; s = fnv(s, st.T[gi]); s = fnv(s, st.E[gi]); s = fnv(s, st.FD[gi]); s = fnv(s, st.WD[gi]); s = fnv(s, st.CI[gi]); s = fnv(s, st.DC[gi]); s = fnv(s, st.FL[gi]);
    }
    return s;
  }

  /* ---------------- settlements as real places: the city layout generator (cities.js) over the global map ---------------- */
  function cityProbe(st) {
    return function (x, y) {
      if (x < 0 || y < 0 || x >= st.G || y >= st.G) return 0;
      var cx = Math.floor(x / st.CH), cy = Math.floor(y / st.CH); if (!st.built[cy * st.NC + cx]) genChunk(st, cx, cy);
      var gi = y * st.G + x; if (st.T[gi] === 2) return 0;
      return (st.E[gi] !== 0 || (st.FL[gi] & 4)) ? 2 : 1;
    };
  }
  function cityBetter(a, b) { return a.t !== b.t ? a.t < b.t : a.idx < b.idx; }   /* the more important site (lower rank number, then index) claims the ground first */
  function cityOf(st, s) {
    var c = st.cities.get(s.idx); if (c) return c;
    if (!root.PE_CITY) return { parts: [], mask: new Set(), r: 0, ext: 0, dir: [0, -1], water: null, rank: '' };
    var taken = new Set(), G = st.G;
    for (var i = 0; i < st.sites.length; i++) {
      var o = st.sites[i]; if (o === s || Math.abs(o.gx - s.gx) > 40 || Math.abs(o.gy - s.gy) > 40 || !cityBetter(o, s)) continue;
      cityOf(st, o).mask.forEach(function (k) { taken.add(k); });
    }
    c = root.PE_CITY.layout({ id: s.id, t: s.t, gx: s.gx, gy: s.gy, G: G, fort: root.PE_REALM && root.PE_REALM.fortOf ? root.PE_REALM.fortOf(s.id) : 0 }, cityProbe(st), taken);   /* a fortified town of the realms (realm.js fortOf) gets walls, gates, towers and a keep */
    var mask = new Set(); c.parts.forEach(function (p) { for (var b = -1; b <= p.size; b++) for (var a = -1; a <= p.size; a++) mask.add((p.y + b) * G + p.x + a); });
    c.mask = mask; c.parts.forEach(function (p) { p.site = s.idx; });
    st.cities.set(s.idx, c); return c;
  }
  function cityBlocked(st, list, x, y) { var k = y * st.G + x; for (var i = 0; i < list.length; i++) if (cityOf(st, list[i]).mask.has(k)) return true; return false; }

  /* resources of one chunk: a pure list of descriptors {kind,x,y,amt,animal} in GLOBAL tile coordinates. Seeded from (seed, chunk) only. */
  var FISH = { tile: 250 };   /* food in one shoal tile (a shoal is 4 to 6 tiles: 1 000 to 1 500 food); the boat's rate and carry live in ships.js */
  function chunkRes(st, cx, cy) {
    ensure(st, cx, cy);
    var CH = st.CH, G = st.G, x0 = cx * CH, y0 = cy * CH, x1 = Math.min(G, x0 + CH), y1 = Math.min(G, y0 + CH), R = mulberry((Math.imul(cx + 1, 73856093) ^ Math.imul(cy + 1, 19349663) ^ Math.imul(st.seed, 83492791)) >>> 0);
    var out = [], taken = new Set(), x, y, i, sumFD = 0, hillN = 0, land = 0, water = 0, sites = (st.siteB.get(cy * st.NC + cx) || []).filter(function (s) { return s.gx >= x0 && s.gx < x1 && s.gy >= y0 && s.gy < y1; });
    for (y = y0; y < y1; y++) for (x = x0; x < x1; x++) { var gi = y * G + x; if (st.T[gi] < 2) { land++; sumFD += st.FD[gi] / 255; if (st.E[gi]) hillN++; } else water++; }
    var near = st.siteB.get(cy * st.NC + cx) || [];
    var encRes = root.PE_RENC && root.PE_RENC.reserved ? root.PE_RENC.reserved(st, cx, cy) : null;   /* the camps, monasteries and shrines of this chunk keep their ground clear */
    function ok(x, y) {
      if (x < x0 + 1 || y < y0 + 1 || x >= x1 - 1 || y >= y1 - 1) return false;
      var gi = y * G + x, kk = x + ',' + y; if (st.T[gi] >= 2 || (st.FL[gi] & 4) || taken.has(kk) || (encRes && encRes.has(kk))) return false;
      for (var s = 0; s < sites.length; s++) if (Math.abs(x - sites[s].gx) <= 2 && Math.abs(y - sites[s].gy) <= 2) return false;
      return !cityBlocked(st, near, x, y);                                  /* the houses, walls and fields of the cities round here */
    }
    function put(kind, x, y, amt, animal) { taken.add(x + ',' + y); var d = { kind: kind, x: x, y: y, amt: amt }; if (animal) d.animal = true; out.push(d); }
    function around(cx0, cy0, rmin, rmax, tries, f) {
      for (var t = 0; t < tries; t++) { var a = R() * 6.2832, r = rmin + R() * (rmax - rmin), x = Math.round(cx0 + Math.cos(a) * r), y = Math.round(cy0 + Math.sin(a) * r); if (f(x, y)) return true; }
      return false;
    }
    function patch(kind, amt, cx0, cy0, rmin, rmax) {
      return around(cx0, cy0, rmin, rmax, 120, function (x, y) { var c = [[x, y], [x + 1, y], [x, y + 1], [x + 1, y + 1]]; if (!c.every(function (q) { return ok(q[0], q[1]); })) return false; c.forEach(function (q) { put(kind, q[0], q[1], amt); }); return true; });
    }
    function berries(cx0, cy0, rmin, rmax) {
      return around(cx0, cy0, rmin, rmax, 120, function (x, y) { var c = [[x, y], [x + 1, y], [x, y + 1], [x + 1, y + 1], [x - 1, y]]; if (!c.every(function (q) { return ok(q[0], q[1]); })) return false; c.forEach(function (q) { put('berry', q[0], q[1], 150); }); return true; });
    }
    function clump(cx0, cy0, n) { var placed = 0; for (var t = 0; t < n * 4 && placed < n; t++) { var x = Math.round(cx0) + ((R() * 7) | 0) - 3, y = Math.round(cy0) + ((R() * 7) | 0) - 3; if (!ok(x, y) || (x - cx0) * (x - cx0) + (y - cy0) * (y - cy0) > 11) continue; put('tree', x, y, 100); placed++; } }
    /* home resources of a settlement site, as in village.js homeRes (inside this chunk only) */
    sites.forEach(function (s) {
      var ce = cityOf(st, s), e0 = Math.max(0, ce.ext - 5);               /* the ring starts outside the city (its fields reach `ext`) */
      berries(s.gx, s.gy, 6 + e0, 9 + e0); patch('stone', 500, s.gx, s.gy, 7 + e0, 11 + e0); patch('gold', 400, s.gx, s.gy, 8 + e0, 13 + e0);
      for (i = 0; i < 2; i++) around(s.gx, s.gy, 6 + e0, 13 + e0, 60, function (x, y) { if (!ok(x, y)) return false; clump(x, y, 14); return true; });
    });
    /* forests from the density layer */
    var nClump = Math.min(46, Math.round(sumFD / 40));
    for (i = 0; i < nClump; i++) around(x0 + CH / 2, y0 + CH / 2, 0, CH * 0.75, 40, function (x, y) { if (!ok(x, y)) return false; if (R() * 1.15 > st.FD[y * G + x] / 255) return false; clump(x, y, 14 + ((R() * 4) | 0)); return true; });
    /* sparse single trees in open land */
    var lone = Math.round(land * 0.004); for (i = 0; i < lone; i++) around(x0 + CH / 2, y0 + CH / 2, 0, CH * 0.75, 20, function (x, y) { if (!ok(x, y)) return false; put('tree', x, y, 100); return true; });
    var hs = land ? hillN / land : 0;
    var nGold = Math.floor(0.3 + hs * 1.6 + R()), nStone = Math.floor(0.25 + hs * 1.4 + R());
    for (i = 0; i < nGold; i++) patch('gold', 400, x0 + CH / 2, y0 + CH / 2, 2, CH * 0.6);
    for (i = 0; i < nStone; i++) patch('stone', 500, x0 + CH / 2, y0 + CH / 2, 2, CH * 0.6);
    if (R() < 0.65) berries(x0 + CH / 2, y0 + CH / 2, 2, CH * 0.6);
    if (R() < 0.55) around(x0 + CH / 2, y0 + CH / 2, 2, CH * 0.6, 60, function (x, y) { if (!ok(x, y)) return false; [[0, 0], [1, 0], [0, 1]].forEach(function (d) { if (ok(x + d[0], y + d[1])) put('boar', x + d[0], y + d[1], 300, true); }); return true; });

    /* FISH SHOALS (queue item 34; docs/SHIPS_GAMEPLAY.md 3.11): a fishing boat works them and they run out. One or two per chunk that holds both sea and shore,
       each a small cluster of water tiles far enough from land for a hull to lie over it and close enough to a shore to read as a fishing ground. They are drawn
       from their OWN seeded stream, so every land resource above sits exactly where it did before; and they claim no resMap / grid slot (like game animals), so a
       shoal never blocks a Harbor's pad or a villager's path. */
    function fishOk(x, y) {
      if (x < x0 + 1 || y < y0 + 1 || x >= x1 - 1 || y >= y1 - 1) return false;
      var gi = y * G + x; if (st.T[gi] !== 2 || (st.FL[gi] & 1) || taken.has(x + ',' + y)) return false;   /* sea or lake water, never a river tile */
      var wet = 0, j, i2;
      for (j = -1; j <= 1; j++) for (i2 = -1; i2 <= 1; i2++) { if (!i2 && !j) continue; var nx = x + i2, ny = y + j; if (nx >= 0 && ny >= 0 && nx < G && ny < G && st.T[ny * G + nx] === 2) wet++; }
      if (wet < 5) return false;                                                                          /* open water: a hull has room to lie there */
      var shore = false;
      for (j = -2; j <= 2 && !shore; j++) for (i2 = -2; i2 <= 2 && !shore; i2++) { var mx = x + i2, my = y + j; if (!i2 && !j) continue; if (mx >= 0 && my >= 0 && mx < G && my < G && st.T[my * G + mx] < 2) shore = true; }
      if (!shore) return false;                                                                           /* a shoal lies near a shore, as the owner sees it */
      return !cityBlocked(st, near, x, y);                                                                /* not under a town's harbour works */
    }
    if (water >= 8 && land >= 8) {
      var FR = mulberry((Math.imul(cx + 7, 2654435761) ^ Math.imul(cy + 13, 40503) ^ Math.imul(st.seed, 97531)) >>> 0);
      for (var nSh = 1 + (FR() < 0.45 ? 1 : 0); nSh > 0; nSh--) {
        var c0 = null, t;
        for (t = 0; t < 50 && !c0; t++) { var fx = x0 + 1 + ((FR() * (x1 - x0 - 2)) | 0), fy = y0 + 1 + ((FR() * (y1 - y0 - 2)) | 0); if (fishOk(fx, fy)) c0 = [fx, fy]; }
        if (!c0) continue;
        var cells = [c0], want = 4 + ((FR() * 3) | 0);                                                    /* 4 to 6 tiles */
        for (t = 0; t < 30 && cells.length < want; t++) {
          var b = cells[(FR() * cells.length) | 0], dx = ((FR() * 3) | 0) - 1, dy = ((FR() * 3) | 0) - 1, q = [b[0] + dx, b[1] + dy];
          if ((!dx && !dy) || !fishOk(q[0], q[1])) continue;
          if (!cells.some(function (c) { return c[0] === q[0] && c[1] === q[1]; })) cells.push(q);
        }
        cells.forEach(function (c) { put('fish', c[0], c[1], FISH.tile); });
      }
    }
    return out;
  }
  function resSum(list) { var s = 2166136261; list.forEach(function (d) { for (var c = 0; c < d.kind.length; c++) s = fnv(s, d.kind.charCodeAt(c)); s = fnv(s, d.x); s = fnv(s, d.y); s = fnv(s, d.amt); }); return s; }

  /* ---------------- the window: engine arrays <-> global map ---------------- */
  var PAL = null;
  function pal() { if (!PAL) PAL = [GRASS, DIRT, null, SAND]; return PAL; }   /* GRASS/DIRT/SAND are the game script's colour tables */
  function chunkKey(cx, cy) { return cx + ',' + cy; }
  function winChunks(st, ox, oy) { var l = [], c0 = ox / st.CH, r0 = oy / st.CH, n = st.WIN / st.CH; for (var r = 0; r < n; r++) for (var c = 0; c < n; c++) l.push([c0 + c, r0 + r]); return l; }

  function fillWindow(st) {
    var ox = st.ox, oy = st.oy, G = st.G, P = pal(), x, y, k, gi, t;
    winChunks(st, ox, oy).forEach(function (c) { ensure(st, c[0], c[1]); });
    for (y = 0; y < MAP; y++) for (x = 0; x < MAP; x++) {
      k = y * MAP + x; gi = (oy + y) * G + ox + x; t = st.T[gi];
      tiles[k] = t; elev[k] = st.E[gi]; waterD[k] = st.WD[gi]; decor[k] = st.DC[gi];
      tileCol[k] = t === 2 ? '#3c6ea0' : P[t][st.CI[gi]];
      grid[k] = (t === 2 || (st.FL[gi] & 4)) ? 0 : 1;
    }
    if (typeof mapRev === 'number') mapRev++;   /* the whole grid was rewritten: any cached reachability is stale */
    rebuildVH();
  }
  function instRes(d, ox, oy) {
    var x = d.x - ox, y = d.y - oy, r = { kind: d.kind, tx: x, ty: y, gx: x + 0.5, gy: y + 0.5, amt: d.amt, dead: false };
    if (d.animal) {   /* animals take their idle jitter from the engine (cosmetic only) */
      r.amt0 = d.amt; r.animal = true; r.hx = x + 0.5; r.hy = y + 0.5; r.wt = 1 + (hash2(d.x, d.y, 3) * 3); r.wax = 0; r.way = 0; r.face = hash2(d.x, d.y, 4) < 0.5 ? 1 : -1; r.flee = 0; r.fx = 0; r.fy = 0;
      if (d.kind === 'boar') { r.hp = r.maxhp = 60; r.bite = 0; }
    }
    return r;
  }
  function rebuildIndex() {
    resMap.clear(); gateAt.clear(); stakeAt.clear();
    var k, i;
    if (typeof mapRev === 'number') mapRev++;   /* every walkable tile is recomputed below from tiles and FL */
    for (k = 0; k < MAP * MAP; k++) grid[k] = (tiles[k] === 2 || (S.FL[(S.oy + ((k / MAP) | 0)) * S.G + S.ox + (k % MAP)] & 4)) ? 0 : 1;
    for (i = 0; i < resources.length; i++) { var r = resources[i]; if (r.dead || r.animal || r.kind === 'fish') continue; k = r.ty * MAP + r.tx; resMap.set(k, r); grid[k] = 0; }   /* a shoal is water and never claims the tile (like game animals) */
    for (i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead) continue; if (b.type === 'gate') { if (!b.scenery || b.fclosed) gateBlock(b, true); } else gridBlock(b, true); }   /* a city gate is an open arch: everyone walks through */
  }
  /* SCENERY RULE (deterministic, tested): a city part exists in the engine iff its whole footprint lies inside the active window. Scenery is never
     parked or saved; a shift drops it all and re-creates the parts of the new window (so a part cut by the window edge is simply absent until a window
     holds it whole). Parts are team 1 buildings flagged `scenery`: never targeted, shooting, selectable, counted for pop or for victory. */
  function sceneryParts(st) {
    var ox = st.ox, oy = st.oy, W = st.WIN, seen = new Set(), out = [];
    winChunks(st, ox, oy).forEach(function (c) {
      (st.siteB.get(c[1] * st.NC + c[0]) || []).forEach(function (s) {
        if (seen.has(s.idx)) return; seen.add(s.idx);
        cityOf(st, s).parts.forEach(function (p) { if (root.PE_REALM && root.PE_REALM.keepPart && !root.PE_REALM.keepPart(s.id, p)) return; /* a razed town is ruins (realm.js) */ if (p.x >= ox && p.y >= oy && p.x + p.size <= ox + W && p.y + p.size <= oy + W) out.push(p); });
      });
      if (root.PE_RENC && root.PE_RENC.parts) root.PE_RENC.parts(st, c[0], c[1]).forEach(function (p) { if (p.x >= ox && p.y >= oy && p.x + p.size <= ox + W && p.y + p.size <= oy + W) out.push(p); });   /* encounter buildings and camp tents */
    });
    return out;
  }
  /* a field the player claimed (an ordinary team 0 farm from then on): remembered by position, and read back from the farms he owns (live or asleep) so it also survives a reload */
  function fieldClaimed(st, key) {
    if (st.claimed && st.claimed.has(key)) return true;
    var ox = st.ox, oy = st.oy, hit = false;
    buildings.forEach(function (b) { if (!b.dead && !b.scenery && b.team === 0 && b.type === 'farm' && (b.tx + ox) + ',' + (b.ty + oy) === key) hit = true; });
    if (!hit) st.dormant.forEach(function (r) { r.buildings.forEach(function (b) { if (!b.dead && b.team === 0 && b.type === 'farm' && b.tx + ',' + b.ty === key) hit = true; }); });
    return hit;
  }
  function claimField(b) { var st = S; if (!st || !b.fkey) return; (st.claimed || (st.claimed = new Set())).add(b.fkey); }
  function spawnScenery(st) {
    st = st || S; var n = 0;
    sceneryParts(st).forEach(function (p) {
      if (p.type === 'farm' && !p.enc && fieldClaimed(st, p.x + ',' + p.y)) return;      /* claimed by the player: it is his farm now, never scenery again */
      var b = mkBuilding(1, p.type, p.x - st.ox, p.y - st.oy, true);
      b.scenery = true; b.hp = b.maxhp = 1e6; b.site = p.site; b.role = p.role;
      if (p.axis) b.axis = p.axis;
      if (root.PE_FORT) root.PE_FORT.part(b, p, st);   /* a fortified town's wall / gate / tower / keep: real hit points, a closed gate while the town is hostile (fortify.js) */
      if (p.type === 'farm' && !p.enc) { b.free = true; b.fkey = p.x + ',' + p.y; }   /* a city's field: a villager ordered onto it claims it (index.html claimFree) */
      if (p.enc) { b.enc = p.enc; if (p.use) b.use = true; if (p.name) b.encName = p.name; }
      if (p.type === 'gate') gateBlock(b, !!b.fclosed);
      n++;
    });
    return n;
  }

  /* entity translation (local <-> global <-> local): add (dx,dy) to every coordinate an entity carries */
  function addPt(a, dx, dy) { if (a && a.length >= 2) { a[0] += dx; a[1] += dy; } }
  function trUnit(u, dx, dy) {
    u.x += dx; u.y += dy; u.lx += dx; u.ly += dy; u.dx += dx; u.dy += dy;
    if (u.sax !== undefined) { u.sax += dx; u.say += dy; }
    if (u.px !== undefined && u.gar) { u.px += dx; u.py += dy; }   /* a garrison man's post (realm.js) */
    if (u.lpx !== undefined) { u.lpx += dx; u.lpy += dy; }   /* trackHeading's last position: left behind, the next frame read the shift as a 28 tile move and turned every unit toward it for good */
    if (u.workAt) addPt(u.workAt, dx, dy);
    if (u.path) for (var i = 0; i < u.path.length; i++) addPt(u.path[i], dx, dy);
    var o = u.order; if (o) { if (o.x !== undefined) { o.x += dx; o.y += dy; } if (o.ax !== undefined) { o.ax += dx; o.ay += dy; } if (o.pt) { o.pt.x += dx; o.pt.y += dy; } }
    if (u.oq) u.oq.forEach(function (q) { if (q && q.x !== undefined) { q.x += dx; q.y += dy; } });
    if (root.PE_SHIPS && u.sh) root.PE_SHIPS.trUnit(u, dx, dy);   /* ships.js: the ship's goal */
    u.detour = null;
  }
  function trBld(b, dx, dy) { b.tx += dx; b.ty += dy; b.cx += dx; b.cy += dy; if (b.gx !== undefined) { b.gx += dx; b.gy += dy; } if (b.rally) { b.rally.x += dx; b.rally.y += dy; } }
  function trRes(r, dx, dy) {
    r.tx += dx; r.ty += dy; r.gx += dx; r.gy += dy;
    if (r.hx !== undefined) { r.hx += dx; r.hy += dy; }
    if (r.goal && r.goal.length >= 2) addPt(r.goal, dx, dy); else if (r.goal && r.goal.x !== undefined) { r.goal.x += dx; r.goal.y += dy; }
  }
  function trArrow(a, dx, dy) { a.x += dx; a.y += dy; a.px += dx; a.py += dy; a.tx += dx; a.ty += dy; }

  /* a chunk that receives sleepers is stamped with the game time it fell asleep (rec.t): home.js catches its village up by the elapsed time when it wakes */
  function parkRec(st, key) { var r = recOf(st, key); if (r.t === undefined) r.t = typeof time === 'number' ? time : 0; return r; }
  function recOf(st, key) { var r = st.dormant.get(key); if (!r) st.dormant.set(key, r = { units: [], buildings: [], res: null, resGen: false }); return r; }

  /* Build the very first window (no entities yet). Returns the instance. */
  function open(world, o) {
    S = create(world, o); S.ox = o.ox | 0; S.oy = o.oy | 0;
    clearWorld(); fillWindow(S); spawnRes(S, winChunks(S, S.ox, S.oy)); spawnScenery(S); rebuildIndex();
    return S;
  }
  function clearWorld() {
    units = []; buildings = []; resources = []; arrows = []; parts = []; texts = [];
    resMap.clear(); gateAt.clear(); stakeAt.clear(); selection = []; groups.length = 0; sheepSel = []; stains = []; corpses = [];
    placing = null; box = null; groundPick = false; garrisonPick = false; selArm = false;
    if (T.on && typeof tutEnd === 'function') { try { tutEnd(true); } catch (e) {} }
    T.on = false; tiles.fill(0); decor.fill(0); waterD.fill(0); elev.fill(0); grid.fill(1);
    for (var i = 0; i < MAP * MAP; i++) tileCol[i] = undefined;
    FOG = null; uid = 1; time = 0;
  }
  function spawnRes(st, chunks) {
    chunks.forEach(function (c) {
      var rec = st.dormant.get(chunkKey(c[0], c[1]));
      if (rec && rec.resGen) { (rec.res || []).forEach(function (r) { trRes(r, -st.ox, -st.oy); resources.push(r); }); rec.res = null; }
      else { chunkRes(st, c[0], c[1]).forEach(function (d) { resources.push(instRes(d, st.ox, st.oy)); }); recOf(st, chunkKey(c[0], c[1])).resGen = true; }
    });
    if (root.PE_RENC && root.PE_RENC.wake) root.PE_RENC.wake(st, chunks);   if (root.PE_REALM && root.PE_REALM.wake) root.PE_REALM.wake(st, chunks);   /* encounters that are due (never met, or regrown) appear when their chunk wakes */
  }

  /* A worker whose node or site fell out of the window (parked, or used up) does not simply go idle: he is bound to the equivalent live object (the nearest of the same
     kind to where the old one stood, a farm for a farmer), and when there is none in reach he keeps his job as plain GLOBAL data (u.job) so home.js re-issues it when
     work is near again. A parked node still carries global coordinates here (a depleted one is not translated: its worker's own position is the anchor). */
  function rebindOrder(u, o, nox, noy) {
    try {
      var r = o.res, b = o.b, ax, ay;
      if (o.type === 'gather' && r) {
        if (!r.dead && r.gx !== undefined && !(r.kind === 'bld' ? buildings.indexOf(r) >= 0 : resources.indexOf(r) >= 0)) { ax = r.gx - nox; ay = r.gy - noy; } else { ax = u.x; ay = u.y; }
        var farm = o.kind === 'farm', r2 = null;
        if (farm) { var bd = 22 * 22; buildings.forEach(function (q) { if (q.type !== 'farm' || q.dead || !q.done || q.team !== u.team || !(q.amt > 0) || q.rest) return; var d = (q.cx - ax) * (q.cx - ax) + (q.cy - ay) * (q.cy - ay); if (d < bd) { bd = d; r2 = q; } }); }
        else if (typeof findResByKind === 'function') r2 = findResByKind(o.kind, ax, ay, 22);
        if (r2) { var ph = o.phase, carry = u.carry; setGather(u, r2); if (ph === 'ret' && carry > 0 && u.order) { u.order.phase = 'ret'; u.path = null; } return true; }
        u.job = { t: 'g', k: o.kind, c: o.ctype || 'f', x: ax + nox, y: ay + noy }; return false;
      }
      if (o.type === 'build' && b && !b.dead && !b.done && b.tx !== undefined && !(buildings.indexOf(b) >= 0)) { u.job = { t: 'b', x: b.tx, y: b.ty }; return false; }
      if (o.type === 'fish') {   /* a fishing boat whose shoal fell out of the window keeps fishing the nearest one it can still see (ships.js owns the order) */
        if ((!r || r.dead || !(r.amt > 0) || resources.indexOf(r) < 0) && o.phase !== 'ret') {   /* a parked shoal is no longer in resources (it carries global coords): rebind to a live one */
          var ax2 = r && r.gx !== undefined ? r.gx - nox : u.x, ay2 = r && r.gy !== undefined ? r.gy - noy : u.y, f2 = null, fbd = 14 * 14;
          for (var fi = 0; fi < resources.length; fi++) { var fq = resources[fi]; if (fq.dead || fq.kind !== 'fish' || !(fq.amt > 0)) continue; var fd = (fq.gx - ax2) * (fq.gx - ax2) + (fq.gy - ay2) * (fq.gy - ay2); if (fd < fbd) { fbd = fd; f2 = fq; } }   /* not findResByKind: its openBeside test wants a land neighbour, and a shoal sits in the water */
          if (!f2) return false;
          u.order = { type: 'fish', res: f2, phase: 'go' }; u.path = null; u.nT = 0;
        }
        return true;
      }
    } catch (e) {}
    return false;
  }
  /* ---------------- the shift ---------------- */
  function inSet(set, gx, gy, CH) { return set.has(Math.floor(gx / CH) + ',' + Math.floor(gy / CH)); }
  function shiftTo(nox, noy) {
    var st = S, t0 = now(); nox = clampn(nox, 0, Math.floor((st.G - st.WIN) / st.CH) * st.CH); noy = clampn(noy, 0, Math.floor((st.G - st.WIN) / st.CH) * st.CH);
    var dx = nox - st.ox, dy = noy - st.oy; if (!dx && !dy) return null;
    st.busy = true;
    var oxO = st.ox, oyO = st.oy, CH = st.CH, i, newSet = new Set(), oldSet = new Set(), newCh = winChunks(st, nox, noy), oldCh = winChunks(st, oxO, oyO);
    newCh.forEach(function (c) { newSet.add(chunkKey(c[0], c[1])); }); oldCh.forEach(function (c) { oldSet.add(chunkKey(c[0], c[1])); });
    var nU = units.length, nB = buildings.length, nR = resources.length, parked = { u: 0, b: 0, r: 0 }, back = { u: 0, b: 0, r: 0 };
    var tg0 = now(); newCh.forEach(function (c) { ensure(st, c[0], c[1]); }); var tGen = now() - tg0;
    /* 1. partition what lives in the old window */
    var keepB = [], liveB = new Set();
    function bldIn(b) { var g0x = b.tx + oxO, g0y = b.ty + oyO; return inSet(newSet, g0x, g0y, CH) && inSet(newSet, g0x + b.size - 0.01, g0y + b.size - 0.01, CH) && inSet(newSet, g0x + b.size - 0.01, g0y, CH) && inSet(newSet, g0x, g0y + b.size - 0.01, CH); }
    for (i = 0; i < buildings.length; i++) {
      var b = buildings[i]; if (b.dead || b.scenery) continue;                      /* scenery is re-created below, never parked */
      if (bldIn(b)) { trBld(b, oxO - nox, oyO - noy); keepB.push(b); liveB.add(b); }
      else { trBld(b, oxO, oyO); parkRec(st, chunkKey(Math.floor(b.tx / CH), Math.floor(b.ty / CH))).buildings.push(b); parked.b++; }
    }
    var keepU = [], liveU = new Set(), aboardL = [];
    for (i = 0; i < units.length; i++) {
      var u = units[i]; if (u.dead) continue;
      var gh = u.garrisoned && typeof u.garrisoned === 'object' ? u.garrisoned : null, inside;
      if (gh && (gh.ship || gh.kind === 'unit')) { aboardL.push(u); continue; }   /* a man aboard a ship, or the crew of a ram, follows his holder (below, ships.js / index.html RAMX) */
      if (gh && gh.kind === 'bld') inside = liveB.has(gh); else inside = inSet(newSet, u.x + oxO, u.y + oyO, CH);   /* a garrisoned man follows his building */
      if (inside) { trUnit(u, oxO - nox, oyO - noy); keepU.push(u); liveU.add(u); }
      else { trUnit(u, oxO, oyO); parkRec(st, chunkKey(Math.floor(u.x / CH), Math.floor(u.y / CH))).units.push(u); parked.u++; if (u.team === 0 && !u.garrisoned) (parked.own || (parked.own = [])).push(u); }   /* home.js onShift: your soldiers left behind by this shift are never lost (parked.own) */
    }
    aboardL.forEach(function (u) {   /* the cargo of a ship: with the ship, in the ship's window or in the ship's parked chunk (ships.js) */
      var gh = u.garrisoned; if (gh.kind === 'unit' && !gh.ship) { var sh = liveU.has(gh); trUnit(u, sh ? oxO - nox : oxO, sh ? oyO - noy : oyO); }   /* a ram's crew is shifted by trUnit like any unit (every positional field), then snapped to the ram */
      u.x = gh.x; u.y = gh.y; u.lx = u.x; u.ly = u.y; u.dx = u.x; u.dy = u.y; u.path = null;
      if (liveU.has(gh)) { keepU.push(u); liveU.add(u); } else { parkRec(st, chunkKey(Math.floor(u.x / CH), Math.floor(u.y / CH))).units.push(u); parked.u++; }
    });
    var keepR = [], liveR = new Set(), leave = new Map();
    for (i = 0; i < resources.length; i++) {
      var r = resources[i]; if (r.dead) continue;
      if (inSet(newSet, r.tx + oxO, r.ty + oyO, CH)) { trRes(r, oxO - nox, oyO - noy); keepR.push(r); liveR.add(r); }
      else { trRes(r, oxO, oyO); var kk = chunkKey(Math.floor(r.tx / CH), Math.floor(r.ty / CH)), l = leave.get(kk); if (!l) leave.set(kk, l = []); l.push(r); parked.r++; }
    }
    /* a chunk that leaves keeps ITS live resources (depleted ones stay gone): resGen true, res = the survivors */
    oldCh.forEach(function (c) { var key = chunkKey(c[0], c[1]); if (newSet.has(key)) return; var rec = recOf(st, key); rec.resGen = true; rec.res = leave.get(key) || []; });
    /* 2. arrows and floating text: keep what is wholly inside, translate */
    var keepA = [];
    for (i = 0; i < arrows.length; i++) { var a = arrows[i]; if (a.dead) continue; if ((a.target && !liveU.has(a.target) && !liveB.has(a.target) && !liveR.has(a.target)) || (a.src && !liveU.has(a.src) && !liveB.has(a.src))) continue; if (!inSet(newSet, a.x + oxO, a.y + oyO, CH)) continue; trArrow(a, oxO - nox, oyO - noy); keepA.push(a); }
    var keepT = []; for (i = 0; i < texts.length; i++) { var tx = texts[i]; tx.x += oxO - nox; tx.y += oyO - noy; keepT.push(tx); }
    /* 3. the new window */
    st.ox = nox; st.oy = noy;
    units = keepU; buildings = keepB; resources = keepR; arrows = keepA; texts = keepT; stains = []; corpses = [];
    var sdx = (-dx + dy) * TW2, sdy = (-dx - dy) * TH2;                    /* the same shift in iso screen pixels */
    for (i = 0; i < parts.length; i++) { parts[i].x += sdx; parts[i].y += sdy; }
    camX += sdx; camY += sdy;
    fillWindow(st);
    /* 4. chunks entering the window: restore what slept there, or generate */
    var enter = newCh.filter(function (c) { return !oldSet.has(chunkKey(c[0], c[1])); });
    if (typeof st.beforeWake === 'function') try { st.beforeWake(enter.map(function (c) { return chunkKey(c[0], c[1]); })); } catch (e) { st.wakeErr = String(e && e.stack || e); }   /* home.js: catch the sleeping village up before it wakes */
    spawnRes(st, enter);
    enter.forEach(function (c) {
      var rec = st.dormant.get(chunkKey(c[0], c[1])); if (!rec) return;
      var us = rec.units; rec.units = []; us.forEach(function (u) { trUnit(u, -nox, -noy); units.push(u); liveU.add(u); back.u++; });
      var bs = rec.buildings; rec.buildings = [];
      bs.forEach(function (b) { if (bldIn2(b)) { trBld(b, -nox, -noy); buildings.push(b); liveB.add(b); back.b++; } else rec.buildings.push(b); });
    });
    function bldIn2(b) { return inSet(newSet, b.tx, b.ty, CH) && inSet(newSet, b.tx + b.size - 0.01, b.ty + b.size - 0.01, CH) && inSet(newSet, b.tx + b.size - 0.01, b.ty, CH) && inSet(newSet, b.tx, b.ty + b.size - 0.01, CH); }
    resources.forEach(function (r) { liveR.add(r); });
    spawnScenery(st);
    rebuildIndex();
    /* 5. repair references that now point at sleeping things */
    var live = function (o) { return !o || typeof o !== 'object' || o.kind === undefined || liveU.has(o) || liveB.has(o) || liveR.has(o); };
    units.forEach(function (u) {
      var o = u.order; if (!o) return;
      if (!live(o.res) || !live(o.b) || !live(o.building) || !live(o.target) || !live(o.ram)) { if (!rebindOrder(u, o, nox, noy)) { u.order = { type: 'idle' }; u.path = null; u.nT = 0; } }
      if (u.lastTask && !live(u.lastTask.res)) u.lastTask = null;
      if (!live(u.gres)) u.gres = null; if (!live(u.lastRes)) u.lastRes = null;
    });
    selection = selection.filter(function (e) { return liveU.has(e) || liveB.has(e) || liveR.has(e); });
    for (i = 0; i < groups.length; i++) if (Array.isArray(groups[i])) groups[i] = groups[i].filter(function (e) { return liveU.has(e) || liveB.has(e); });
    sheepSel = sheepSel.filter(function (e) { return liveR.has(e); });
    ptc = buildings.find(function (b) { return b.team === 0 && b.type === 'tc' && !b.dead; }) || null; etc = null;
    recalcPop(); try { refreshPanel(true); } catch (e) {}
    st.dp = null; recalcPop();                                           /* the dormant tally changed */
    st.shifts++; st.busy = false;
    var ms = now() - t0, rec = { n: st.shifts, dx: dx, dy: dy, ms: ms, genMs: tGen, units: nU, bld: nB, res: nR, parked: parked, back: back, ox: nox, oy: noy };
    st.log.push(rec); if (typeof st.onShift === 'function') try { st.onShift(rec); } catch (e) {}
    return rec;
  }

  /* group = the selected units of the player, else all of them; the window follows its centre */
  var lastGroup = [];
  function group() {
    if (selection.length && selection.every(function (e) { return e.kind === 'bld' && e.use; })) {   /* a monastery or camp selected to be used: the window keeps following the group you had */
      var keep = lastGroup.filter(function (e) { return !e.dead && !e.garrisoned && units.indexOf(e) >= 0; }); if (keep.length) return keep;
    }
    /* the window follows the village / the focus, never a scout that is out exploring (scout.js: u.sc.m 'x' or 'h'): it rides on its own and becomes its own marching party */
    var scoutOut = function (e) { return !!(e.sc && (e.sc.m === 'x' || e.sc.m === 'h')); }, own = function (e) { return e.team === 0 && !e.dead && !e.garrisoned; };
    var g = selection.filter(function (e) { return e.kind === 'unit' && own(e); }), g2 = g.filter(function (e) { return !scoutOut(e); });
    if (g2.length) g = g2; else if (g.length) { var v = units.filter(function (e) { return own(e) && !scoutOut(e); }); if (v.length) g = v; }
    if (!g.length) { g = units.filter(function (e) { return own(e) && !scoutOut(e); }); if (!g.length) g = units.filter(own); }
    lastGroup = g; return g;
  }
  /* a live unit of the player leaves the active window and sleeps in its chunk (a scout that rode to the edge; scout.js carries it on as its own marching party) */
  function parkUnit(u) {
    var st = S, i = units.indexOf(u); if (!st || i < 0 || u.dead) return false;
    units.splice(i, 1); var voy = !!(u.ship && u.sh && u.sh.fx !== undefined && u.sh.fy !== undefined);   /* a ship under a long voyage (ships.js) resumes it when the window comes back */
    u.order = voy ? { type: 'move' } : { type: 'idle' }; u.path = null; u.nT = 0; u.moving = false; u.job = null; u.lastTask = null;
    trUnit(u, st.ox, st.oy); parkRec(st, chunkKey(Math.floor(u.x / st.CH), Math.floor(u.y / st.CH))).units.push(u);
    selection = selection.filter(function (e) { return e !== u; });
    for (var k = 0; k < groups.length; k++) if (Array.isArray(groups[k])) groups[k] = groups[k].filter(function (e) { return e !== u; });
    st.dp = null; try { recalcPop(); refreshPanel(true); } catch (e) {}
    return true;
  }
  function tick() {
    var st = S; if (!st || st.busy || !started) return null;
    var g = group(); if (!g.length) return null;
    /* A ship under a long voyage (ships.js X.far) is a marching party: the window follows her, or a hop planned in a window she is leaving
       finds no water nearer her goal and she stalls in open sea. She joins the centre only when the player has not picked someone else,
       because a unit 200 tiles out would drag the average away from the ground the player is looking at on the first frame. With a pick in
       hand she waits for the edge and pulls instead (below), so the shift happens when she reaches it and not before. */
    var fg = units.filter(function (u) { return u.ship && u.team === 0 && !u.dead && u.sh && u.sh.fx !== undefined && u.sh.fy !== undefined; });
    var picked = selection.some(function (e) { return e && !e.dead && !e.ship && e.kind === 'unit'; });
    if (!picked) for (var fi = 0; fi < fg.length; fi++) if (g.indexOf(fg[fi]) < 0) g = g.concat([fg[fi]]);
    var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= g.length; cy /= g.length;
    var m = st.margin, sx = cx < m ? -1 : cx > MAP - m ? 1 : 0, sy = cy < m ? -1 : cy > MAP - m ? 1 : 0;
    /* A ship under a long voyage pulls the window herself when the average does not reach the line. She has to: the voyage is the thing that must
       reach its goal (the owner's complaint was a tap the army never walked to), and one unit among a standing party never moves the average.
       One chunk per tick, as any shift. A unit the player picked that the shift leaves behind sleeps in her chunk by the ordinary straggler rule:
       the roam toast says the party stayed behind, Back to group brings it back, and the voyage is never stopped for her. */

    if (!sx && !sy) for (var vi = 0; vi < fg.length; vi++) { var vu = fg[vi]; if (vu.x < m) { sx = -1; } else if (vu.x > MAP - m) { sx = 1; } if (vu.y < m) { sy = -1; } else if (vu.y > MAP - m) { sy = 1; } if (sx || sy) break; }
    if (sx || sy) return shiftTo(st.ox + sx * st.CH, st.oy + sy * st.CH);
    /* idle time: warm the chunks the group is heading for, one per tick, so the shift itself is cheap */
    var px = st.ox / st.CH, py = st.oy / st.CH, n = st.WIN / st.CH;
    var cand = [];
    if (cx < MAP * 0.5) cand.push([px - 1, py], [px - 1, py + 1]); else cand.push([px + n, py], [px + n, py + 1]);
    if (cy < MAP * 0.5) cand.push([px, py - 1], [px + 1, py - 1]); else cand.push([px, py + n], [px + 1, py + n]);
    for (var i = 0; i < cand.length; i++) { var c = cand[i]; if (c[0] >= 0 && c[1] >= 0 && c[0] < st.NC && c[1] < st.NC && !st.built[c[1] * st.NC + c[0]]) { ensure(st, c[0], c[1]); chunkRes(st, c[0], c[1]); break; } }
    return null;
  }

  /* ---------------- dormant state as JSON (PE_SAVE-style: plain data, references become ids or are dropped) ---------------- */
  function plain(o, drop) { var c = {}; for (var k in o) { if (drop.indexOf(k) >= 0) continue; var v = o[k]; if (v && typeof v === 'object' && !Array.isArray(v) && v.kind !== undefined) continue; c[k] = v; } return c; }
  function exportDormant(asObject) {
    var out = { v: 1, G: S.G, F: S.F, win: S.WIN, ox: S.ox, oy: S.oy, chunks: [] };
    S.dormant.forEach(function (rec, key) {
      if (!rec.units.length && !rec.buildings.length && !(rec.res && rec.res.length) && !rec.resGen) return;
      out.chunks.push({ k: key, resGen: rec.resGen, sl: rec.t !== undefined && typeof time === 'number' ? Math.max(0, time - rec.t) : undefined,
        units: rec.units.map(function (u) { var c = plain(u, ['garrisoned', 'gres', 'lastRes', 'garrison']); if (u.garrisoned && (u.garrisoned.ship || u.garrisoned.kind === 'unit')) c.abd = u.garrisoned.id; if ((u.ship || u.type === 'ram') && u.garrison) c.cargo = u.garrison.map(function (g) { return g.id; }); if (root.PE_HOME && root.PE_HOME.pack) c.job = root.PE_HOME.pack(u); c.order = { type: 'idle' }; c.lastTask = null; c.path = null; return c; }),
        buildings: rec.buildings.map(function (b) { var c = plain(b, ['focus']); c.garrison = []; c.rallyRes = null; return c; }),
        res: rec.res ? rec.res.map(function (r) { return plain(r, []); }) : null });
    });
    return asObject ? out : JSON.stringify(out);
  }
  function importDormant(json) {
    var o = typeof json === 'string' ? JSON.parse(json) : json; S.dormant = new Map(); S.dp = null;
    o.chunks.forEach(function (c) { var r = { units: c.units, buildings: c.buildings, res: c.res, resGen: !!c.resGen }; if (c.sl !== undefined && typeof time === 'number') r.t = time - c.sl; S.dormant.set(c.k, r); });
    var byId = {}; S.dormant.forEach(function (rec) { rec.units.forEach(function (u) { if (u.ship || (u.type === 'ram' && u.gcap)) { byId[u.id] = u; u.garrison = []; } }); });   /* ships.js: relink the men aboard a parked ship (or the crew in a parked ram) */
    S.dormant.forEach(function (rec) { rec.units.forEach(function (u) { if (u.ship && u.sh && u.sh.fx !== undefined && (!u.order || u.order.type !== 'move')) u.order = { type: 'move' }; }); });   /* a ship asleep mid-voyage comes back as 'move' (exportDormant writes 'idle'), so her global goal sails on. A shoal or gun order cleared her goal when it was given (ships.js X.upd), so she cannot be revived as a voyage */
    S.dormant.forEach(function (rec) { rec.units.forEach(function (u) { if (u.abd !== undefined && byId[u.abd]) { u.garrisoned = byId[u.abd]; byId[u.abd].garrison.push(u); if (byId[u.abd].type === 'ram') u.order = { type: 'garrison', building: byId[u.abd] }; } delete u.abd; }); });
    return S.dormant.size;
  }
  /* the pop cap and the pop of what sleeps in dormant chunks still count for the player (a House or Town Center far behind you still houses people) */
  function dormantPop(team) {
    var st = S; if (!st) return { cap: 0, units: 0 };
    if (!st.dp) { st.dp = [{ cap: 0, units: 0 }, { cap: 0, units: 0 }]; st.dormant.forEach(function (rec) {
      rec.units.forEach(function (u) { if (!u.dead && st.dp[u.team]) st.dp[u.team].units++; });
      rec.buildings.forEach(function (b) { if (!b.dead && b.done && st.dp[b.team] && !b.scenery) st.dp[b.team].cap += (DEFS[b.type].pop || 0); });
    }); }
    return st.dp[team] || { cap: 0, units: 0 };
  }
  function dormantCounts() { var u = 0, b = 0, r = 0, ch = 0; S.dormant.forEach(function (rec) { u += rec.units.length; b += rec.buildings.length; r += rec.res ? rec.res.length : 0; ch++; }); return { chunks: ch, units: u, buildings: b, res: r }; }
  function memory(st) { st = st || S; return { G: st.G, bytesPerTile: NLAYER, bytes: st.T.byteLength * NLAYER, mb: +(st.T.byteLength * NLAYER / 1048576).toFixed(2) }; }

  /* wake dormant units of the player by hand (home.js: the marching party arrives in the window): they leave their chunk record and become live, in local coordinates */
  function crewOf(u) { return u && u.type === 'ram' && u.garrison && u.garrison.length ? u.garrison : null; }   /* the infantry riding in a ram sleep, walk and wake with it */
  function wakeUnits(list) {
    var st = S, n = 0; if (!st) return 0;
    list = list.slice(); list.slice().forEach(function (c) { var cr = crewOf(c); if (cr) cr.forEach(function (m) { if (list.indexOf(m) < 0) list.push(m); }); });
    st.dormant.forEach(function (rec) {
      for (var i = rec.units.length - 1; i >= 0; i--) { var u = rec.units[i]; if (list.indexOf(u) < 0) continue; rec.units.splice(i, 1); trUnit(u, -st.ox, -st.oy); u.x = clampn(u.x, 1.5, MAP - 2.5); u.y = clampn(u.y, 1.5, MAP - 2.5); u.lx = u.x; u.ly = u.y; units.push(u); n++; }
    });
    st.dp = null; return n;
  }
  /* wake dormant BUILDINGS by hand: a building that straddles chunks can stay in its record when the window comes over it (a shift only wakes the chunks that ENTER);
     the ones now wholly inside the window become live, in local coordinates (home.js pullBld: tapping a sleeping building of the player) */
  function wakeBuildings(list) {
    var st = S, n = 0; if (!st) return 0; var W = st.WIN;
    st.dormant.forEach(function (rec) {
      for (var i = rec.buildings.length - 1; i >= 0; i--) {
        var b = rec.buildings[i]; if (list.indexOf(b) < 0 || b.dead) continue;
        var lx = b.tx - st.ox, ly = b.ty - st.oy; if (lx < 0 || ly < 0 || lx + b.size > W || ly + b.size > W) continue;
        rec.buildings.splice(i, 1); trBld(b, -st.ox, -st.oy); buildings.push(b); n++;
      }
    });
    if (n) { rebuildIndex(); ptc = buildings.find(function (b) { return b.team === 0 && b.type === 'tc' && !b.dead; }) || ptc; st.dp = null; recalcPop(); }
    return n;
  }
  function moveUnit(u, nx, ny) {
    var cr = crewOf(u), dx0 = nx - u.x, dy0 = ny - u.y; moveOne(u, nx, ny);
    if (cr) cr.forEach(function (m) { moveOne(m, m.x + dx0, m.y + dy0); });
  }
  function moveOne(u, nx, ny) {   /* a sleeping unit walks on in global coordinates and changes chunk record when it crosses a chunk edge */
    var st = S, CH = st.CH, ok = Math.floor(u.x / CH) + ',' + Math.floor(u.y / CH), dx = nx - u.x, dy = ny - u.y;
    u.x = nx; u.y = ny; u.lx += dx; u.ly += dy; u.dx += dx; u.dy += dy;
    var nk = Math.floor(nx / CH) + ',' + Math.floor(ny / CH); if (nk === ok) return;
    var a = st.dormant.get(ok), i = a ? a.units.indexOf(u) : -1; if (i >= 0) a.units.splice(i, 1);
    parkRec(st, nk).units.push(u); st.dp = null;
  }
  function siteNear(gx, gy, maxD) {
    var best = null, bd = maxD || 1e9; if (!S) return null;
    var k = Math.floor(gy / S.CH) * S.NC + Math.floor(gx / S.CH), l = S.siteB.get(k) || [];
    l.forEach(function (s) { var d = Math.hypot(s.gx - gx, s.gy - gy); if (d < bd) { bd = d; best = { site: s, d: d }; } });
    return best;
  }
  /* a deterministic open spot for an encounter near (gx, gy), kept inside the chunk, `r` tiles clear on every side: land, flat, not rock, not water, not a city part or a site */
  function encSpot(st, gx, gy, r, tries) {
    var CH = st.CH, G = st.G, cx = Math.floor(gx / CH), cy = Math.floor(gy / CH), x0 = cx * CH, y0 = cy * CH, M = r + 2;
    ensure(st, cx, cy);
    var near = st.siteB.get(cy * st.NC + cx) || [], sites = near;
    gx = clampn(gx, x0 + M, x0 + CH - 1 - M); gy = clampn(gy, y0 + M, y0 + CH - 1 - M);
    function good(x, y) {
      if (x - r < x0 + 2 || y - r < y0 + 2 || x + r > x0 + CH - 3 || y + r > y0 + CH - 3) return false;
      for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) {
        var q = (y + j) * G + x + i;
        if (st.T[q] >= 2 || st.E[q] !== 0 || (st.FL[q] & 4) || cityBlocked(st, near, x + i, y + j)) return false;
      }
      for (var s = 0; s < sites.length; s++) if (Math.abs(x - sites[s].gx) <= r + 3 && Math.abs(y - sites[s].gy) <= r + 3) return false;
      return true;
    }
    for (var rr = 0; rr <= (tries || 14); rr++) for (var a = 0; a < Math.max(1, rr * 8); a++) {
      var ang = a / Math.max(1, rr * 8) * 6.2832, x = Math.round(gx + Math.cos(ang) * rr), y = Math.round(gy + Math.sin(ang) * rr);
      if (good(x, y)) return [x, y];
    }
    return null;
  }
  function buildAll(st) { var t0 = now(); for (var cy = 0; cy < st.NC; cy++) for (var cx = 0; cx < st.NC; cx++) genChunk(st, cx, cy); return now() - t0; }

  root.PE_WINDOW = {
    on: ON, create: create, open: open, shiftTo: shiftTo, tick: tick, group: group, genChunk: genChunk, ensure: ensure, chunkSum: chunkSum, chunkRes: chunkRes, resSum: resSum,
    exportDormant: exportDormant, importDormant: importDormant, dormantCounts: dormantCounts, memory: memory, siteNear: siteNear, buildAll: buildAll,
    hash2: hash2, vn: vn, state: function () { return S; }, fillWindow: function () { fillWindow(S); }, rebuildIndex: rebuildIndex, clearWorld: clearWorld, spawnRes: spawnRes, winChunks: winChunks, FISH: FISH,
    hp: hp, encSpot: encSpot, spawnAnimal: function (d) { var st = S; if (!st) return null; var r = instRes(d, st.ox, st.oy); resources.push(r); return r; }, dormantPop: dormantPop, wakeUnits: wakeUnits, wakeBuildings: wakeBuildings, parkUnit: parkUnit, moveUnit: moveUnit, recOf: function (k) { return recOf(S, k); }, trUnit: trUnit, cityOf: cityOf, spawnScenery: spawnScenery, claim: claimField, sceneryParts: sceneryParts, baseKind: baseKind
  };
})(typeof self !== 'undefined' ? self : this);
