/* Medieval Ages: OVERWORLD screen (phase 3, first slice; docs/OPEN_WORLD_DATA.md).
 *
 * A plain classic script. It adds a "World" card to the main menu ONLY when the URL hash is #world or localStorage pe_world is "1";
 * otherwise it touches nothing. Opening the card lazily loads world_decode.js + world_inline.js (bundled beside index.html, no
 * network), decodes the baked map of Western Europe and draws it to a canvas: terrain colours with hillshade from the elevation
 * layer, rivers, region borders, settlements (size by rank) and ports. The map is pre-rendered ONCE into offscreen canvases (a 1 px
 * and a 3 px per cell level); a frame is one drawImage of the visible part plus the settlement dots and labels, and frames are
 * drawn only when the view changed. Drag to pan, pinch / wheel / buttons to zoom, tap a settlement for its card.
 *
 * Slice 2 (docs/OVERWORLD_DESIGN.md): one ARMY marker (a banner in the civ colour, sprite pre-rendered once), two play styles on one world
 * state. Walk (follow-army): drag to steer, or tap land and the army auto-walks (A* over the land nav layer, straightened); the camera
 * follows. Map (whole map): pan / zoom freely; a discovered settlement's card has Go (the CAMERA jumps, the army stays) and Send army.
 * A tap across water walks to the nearest port, sails the sea lanes to the port nearest the target, then walks on (no menu). Settlements
 * start hidden and are discovered when the army comes within the sight radius; undiscovered ground is dimmed by one pre-rendered fog layer
 * (1 px per cell, rebuilt only when the army crosses half a cell or a place is found, one drawImage per frame). State (army, discovered ids,
 * civ) lives in localStorage 'pe_world_v1'. Marches run in real time only while the screen is open. All knobs are in TUNE below.
 *
 *   Slice 4 (the world economy): ECON table above, places registry (gold deposits, mercenary camps), treasury + army roster in pe_world_v1; PE_OW.econ.*
 *   window.PE_OW  open() close() isOpen() whenReady() state() setView(cx,cy,sc) screenOf(id) enabled()
 *                 orderTo(cx,cy) sendArmy(id) goTo(id) setFollow(bool) advance(sec) reveal(ids|'all') tune
 */
(function (root) {
  'use strict';
  var doc = root.document;
  function enabled() {
    try { if (/^#world\b/.test(root.location.hash)) return true; } catch (_) {}
    try { return root.localStorage.getItem('pe_world') === '1'; } catch (_) {}
    return false;
  }
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }

  /* ---- tuning (peaceful start, docs/OVERWORLD_DESIGN.md): distances in map cells (1 cell = 4 km), times in seconds ---- */
  var TUNE = {
    sight: 14,            // the army discovers settlements this close (about 56 km)
    startSight: 26,       // the home region is discovered this far around the start settlement
    walkSpeed: 3,         // cells per second; the same in Walk and Map style (a march across the Channel coast takes about a minute)
    crossHold: 0.6,       // seconds a crossing waits before it starts, so the water comment can be read first (no longer than this)
    sailMul: 2.2,         // ships cover the sea lanes this much faster than the army walks
    followZoom: 120,      // follow view shows about this many cells across the screen
    graceMin: 25,         // the home grace period (no attacks; camps near home stand their ground): HARD CAP in minutes of play. It ends earlier by awareness (below)
    graceAfterCastleMin: 7,   // ... it ends this many minutes after the player reaches the Castle Age (see PE_ENC.graceActive, docs/OVERWORLD_DESIGN.md "Pacing")
    graceFloorMin: 6,     // ... but never before this many minutes of play, unless a bandit camp has been seen
    graceOnSeen: 1,       // 1 = the grace ends the moment the player has SEEN a bandit camp (e.g. the Hobelar's explore); 0 = clock and age only
    saveMs: 1500,         // while marching, save the world state at most this often
    tapSnap: 2,           // cells a tap may miss the land by and still march to its shore (the whole map is about half a pixel per cell on a phone)
    enterR: 2.5           // the army can enter a discovered settlement this close (the 'Enter <name>' prompt appears inside it)
  };
  /* ---- world economy (slice 4, docs/OVERWORLD_DESIGN.md "gold first"): ONE tuning table. Placement is a pure function of ECON.seed, the map and the
     civ's home (no Math.random): the same map every time. Distances in cells (1 cell = 4 km); times in minutes. ---- */
  var ECON = {
    seed: 20261120,
    block: 8,                                         // placement block (cells): at most a few deposits per block, so they never clump
    goldPer100: { 3: 0.9, 4: 1.1, 5: 1.8, 6: 2.4, 7: 2.0 },   // gold deposits per 100 land cells by terrain class (3 plain, 4 forest, 5 hills, 6 mountain, 7 snow)
    farMul: 2, farD: 220,                             // density grows linearly to this multiple at farD cells from home (richer further out)
    regionMul: {},                                    // optional per region id density multiplier, e.g. { 9: 1.5 }
    purse: { 3: 60, 4: 75, 5: 100, 6: 140, 7: 120 }, // gold in one deposit by terrain class, near home
    purseFar: 3, remoteD: 320, remoteMul: 1.6,        // purse x3 at farD; x1.6 more past remoteD: remote places hold the richest
    jitter: 0.2, bigAt: 160,                          // +-20% per deposit (hash of the cell); a deposit this big draws as a heavier coin pile
    regrowMin: 90,                                    // minutes until a collected deposit holds gold again (clock time, also while the app is closed)
    touchR: 1.1, seeR: 12, litR: 9,                   // pick-up radius; a place is discovered inside seeR of the army, or litR of a discovered settlement
    dotScale: 0.5, coinScale: 1.6, campScale: 1.0,    // map zoom (px per cell) from which markers show as dots / sprites
    discoverPurse: { 1: 400, 2: 250, 3: 150, 4: 80 }, // one-time purse for discovering a settlement by rank (also grows with distance from home)
    popMax: 200,                                      // population ceiling in the open world (skirmish stays 60); the owner may raise it to 300
    startGold: 100,
    scoutRadius: 80, scoutCampMargin: 10, scoutIdleS: 150,   // the starting Hobelar's auto-explore (scout.js): how far from home (tiles = km), how far he keeps from a bandit camp he has seen, seconds without a new discovery before he rides home
    startRoster: { vill: 5 },                         // AoE start (owner): a settler party of 5 villagers, no soldiers; troops come from villages or camps (unit types are DEFS keys)
    campsPerRegion: 3, homeCamp: 1, campMin: 3, campMax: 7,   // mercenary camps near settlements (hash picked); homeCamp = extra camps near the start town
    offers: 3, squad: 4, markup: 1.6, resValue: { g: 1, f: 0.5, w: 0.5, s: 0.75 },   // price of a squad = squad x (DEFS cost in gold terms) x markup
    pool: [['swords', 'archer', 'pike'], ['swords', 'archer', 'pike', 'hob'], ['swords', 'archer', 'pike', 'hob', 'knight']],   // offer pool by distance tier
    tierD: [110, 230],                                // tier 1 from this distance from home, tier 2 from the second
    touchMerc: 1.8, leaveMerc: 3.2,                   // the prompt opens inside touchMerc and closes (or re-arms) outside leaveMerc
    home: { capGameS: 1800, offlineScale: 0.2, offlineCapS: 21600, march: 1, toastMin: 6, minAwayS: 2, nodeR: 14 }   // roam home village (home.js): sleeping chunks are caught up by game seconds (cap), the app closed counts wall seconds x scale (cap); the marching party walks at march x its slowest unit's speed
  };
  var STATE_KEY = 'pe_world_v1';
  /* quiet start settlement per civ (small towns, away from the contested coasts) and the banner colour of the civ */
  var HOME = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos', hre: 'de-ulm', por: 'pt-evora', ita: 'it-siena' };
  var CIVCOL = { sco: '#2f6fd0', eng: '#c4372d', fra: '#2a54b8', spa: '#2a5cb8', hre: '#c4372d', por: '#c4372d', ita: '#2a54b8' };

  /* ---- zlib inflate fallback for WebViews without DecompressionStream (iOS 15 .. 16.3); world_decode.js picks up window.fflate ---- */
  function unzlibSync(src) {
    var pos = 2, bb = 0, bc = 0, out = new Uint8Array(Math.max(1024, src.length * 4)), op = 0;
    var LB = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
    var LE = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
    var DB = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
    var DE = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
    var ORD = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
    function bits(n) {
      while (bc < n) { if (pos >= src.length) throw new Error('inflate: eof'); bb |= src[pos++] << bc; bc += 8; }
      var v = bb & ((1 << n) - 1); bb >>>= n; bc -= n; return v;
    }
    function build(len, n) {
      var count = new Uint16Array(16), offs = new Uint16Array(16), sym = new Uint16Array(n), i;
      for (i = 0; i < n; i++) count[len[i]]++;
      for (i = 1; i < 15; i++) offs[i + 1] = offs[i] + count[i];
      for (i = 0; i < n; i++) if (len[i]) sym[offs[len[i]]++] = i;
      return { count: count, sym: sym };
    }
    function dec(h) {
      var code = 0, first = 0, index = 0;
      for (var l = 1; l <= 15; l++) {
        code |= bits(1); var c = h.count[l];
        if (code - c < first) return h.sym[index + (code - first)];
        index += c; first += c; first <<= 1; code <<= 1;
      }
      throw new Error('inflate: bad code');
    }
    function room(n) { if (op + n > out.length) { var o2 = new Uint8Array(Math.max(out.length * 2, op + n)); o2.set(out); out = o2; } }
    function codes(lc, dc) {
      for (;;) {
        var s = dec(lc);
        if (s < 256) { room(1); out[op++] = s; }
        else if (s === 256) return;
        else {
          s -= 257; var len = LB[s] + bits(LE[s]), d = dec(dc), dist = DB[d] + bits(DE[d]);
          if (dist > op) throw new Error('inflate: bad distance');
          room(len); for (var i = 0; i < len; i++, op++) out[op] = out[op - dist];
        }
      }
    }
    var last, fl = null, fd = null, i;
    do {
      last = bits(1); var type = bits(2);
      if (type === 0) {
        bb = 0; bc = 0; var n = src[pos] | (src[pos + 1] << 8); pos += 4;
        room(n); for (i = 0; i < n; i++) out[op++] = src[pos++];
      } else if (type === 1) {
        if (!fl) {
          var l = new Uint8Array(288); for (i = 0; i < 288; i++) l[i] = i < 144 ? 8 : i < 256 ? 9 : i < 280 ? 7 : 8;
          fl = build(l, 288); var d5 = new Uint8Array(30).fill(5); fd = build(d5, 30);
        }
        codes(fl, fd);
      } else if (type === 2) {
        var nl = bits(5) + 257, nd = bits(5) + 1, nc = bits(4) + 4, lens = new Uint8Array(320);
        for (i = 0; i < nc; i++) lens[ORD[i]] = bits(3);
        var ch = build(lens.subarray(0, 19), 19); lens = new Uint8Array(320); var k = 0;
        while (k < nl + nd) {
          var sy = dec(ch);
          if (sy < 16) lens[k++] = sy;
          else {
            var prev = 0, rep;
            if (sy === 16) { prev = lens[k - 1]; rep = 3 + bits(2); } else if (sy === 17) rep = 3 + bits(3); else rep = 11 + bits(7);
            while (rep--) lens[k++] = prev;
          }
        }
        codes(build(lens.subarray(0, nl), nl), build(lens.subarray(nl, nl + nd), nd));
      } else throw new Error('inflate: bad block');
    } while (!last);
    return out.slice(0, op);
  }
  if (typeof root.DecompressionStream === 'undefined' && !root.fflate) root.fflate = { unzlibSync: unzlibSync };

  /* ---- palette ---- */
  var COL = {                         // terrain class -> [r,g,b]
    0: [58, 108, 150], 1: [92, 152, 190], 2: [84, 140, 184], 3: [176, 190, 118], 4: [96, 134, 78],
    5: [168, 158, 106], 6: [140, 122, 100], 7: [236, 238, 240], 255: [58, 70, 82]   // the void east of the data is fog of war (owner); the void west of it is open Atlantic, drawn as sea (see cellColours)
  };
  var MAXSC = 16;

  var S = { ready: false, loading: null, open: false, w: null, cv: null, ctx: null, vw: 0, vh: 0, dpr: 1, cx: 0, cy: 0, sc: 1, minSc: 0.5,
            dirty: true, raf: 0, frames: 0, sel: null, drawn: [], lod: 0, lastMs: 0, pointers: {}, tap: null, lods: null, err: null,
            army: null, civ: 'sco', disc: {}, path: null, dest: null, route: null, steer: false, steerP: null, follow: true, followSc: 0, last: 0, pulses: [],
            enterOn: null, enterReady: null, near: null, eco: null, places: null, pb: null, pbw: 0, home: null, floats: [], merc: null, mercOff: null, kinds: {}, chipKey: '', chip: null, fog: null, fogBase: null, fogAt: null, comp: null, lastLand: null, saveAt: 0, toastT: 0, toastC: 0, spr: null, adj: null, ports: null, tapP: null, dbl: null };
  var el = {};

  function loadScript(src) {
    return new Promise(function (res, rej) {
      var s = doc.createElement('script'); s.src = src; s.onload = function () { res(); }; s.onerror = function () { rej(new Error('missing ' + src)); };
      doc.head.appendChild(s);
    });
  }

  /* ---- pre-render ---- */
  function cellColours(w) {           // per cell r,g,b (land gets an elevation tint) and a shade value from the elevation layer
    var W = w.W, H = w.H, n = W * H, col = new Uint8Array(n * 3), shade = new Float32Array(n), m = new Float32Array(n), i, x, y;
    var rg = {}, regs = w.manifest.regions;
    for (i = 0; i < regs.length; i++) { var c = regs[i].color; rg[regs[i].id] = [parseInt(c.substr(1, 2), 16), parseInt(c.substr(3, 2), 16), parseInt(c.substr(5, 2), 16)]; }
    for (i = 0; i < n; i++) m[i] = w.elevMeters(w.elev[i]);
    for (y = 0; y < H; y++) {
      var first = 0; while (first < W && w.terrain[y * W + first] === 255) first++;   // the first cell of data in this row: the void to its left is open Atlantic, drawn as ocean (owner)
      for (x = 0; x < first; x++) { i = y * W + x; col[i * 3] = COL[0][0]; col[i * 3 + 1] = COL[0][1]; col[i * 3 + 2] = COL[0][2]; }
    }
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) {
      i = y * W + x; var t = w.terrain[i], b = COL[t] || COL[3], r = b[0], g = b[1], bl = b[2];
      if (t === 255 && col[i * 3] === COL[0][0] && col[i * 3 + 1] === COL[0][1] && col[i * 3 + 2] === COL[0][2]) continue;   // west void already ocean
      if (t >= 3 && t !== 255) {
        var e = Math.min(1, m[i] / 2600);
        r += (205 - r) * e * 0.35; g += (190 - g) * e * 0.3; bl += (170 - bl) * e * 0.3;      // higher ground: paler, drier
        var rc = rg[w.region[i]];
        if (rc && t < 7) { r += (rc[0] - r) * 0.12; g += (rc[1] - g) * 0.12; bl += (rc[2] - bl) * 0.12; }   // faint kingdom tint
        var x0 = x > 0 ? i - 1 : i, x1 = x < W - 1 ? i + 1 : i, y0 = y > 0 ? i - W : i, y1 = y < H - 1 ? i + W : i;
        var gx = (m[x1] - m[x0]) / 8000, gy = (m[y1] - m[y0]) / 8000;   // slope over 2 cells of 4 km
        shade[i] = Math.max(-0.45, Math.min(0.45, (-gx - gy) * 5.2));          // light from the north-west
      }
      col[i * 3] = r; col[i * 3 + 1] = g; col[i * 3 + 2] = bl;
    }
    // the east edge of the data fades into the fog of war over ~14 cells instead of ending in a hard line (gentle, owner)
    var FOGC = COL[255], FEATHER = 14;
    for (y = 0; y < H; y++) {
      var last = W - 1; while (last >= 0 && w.terrain[y * W + last] === 255) last--;
      if (last < 0 || last >= W - 1) continue;
      var li = y * W + last, lr = col[li * 3], lg = col[li * 3 + 1], lb = col[li * 3 + 2];
      for (x = last + 1; x < W && x <= last + FEATHER; x++) {
        var u = 1 - (x - last) / FEATHER; u = u * u * (3 - 2 * u); u *= 0.9;
        i = y * W + x; col[i * 3] = FOGC[0] + (lr - FOGC[0]) * u; col[i * 3 + 1] = FOGC[1] + (lg - FOGC[1]) * u; col[i * 3 + 2] = FOGC[2] + (lb - FOGC[2]) * u;
      }
    }
    return { col: col, shade: shade };
  }

  function yieldTick() { return new Promise(function (r) { setTimeout(r, 0); }); }

  async function renderLod(w, cc, s) {
    var W = w.W, H = w.H, PW = W * s, PH = H * s, cv = doc.createElement('canvas');
    cv.width = PW; cv.height = PH;
    var ctx = cv.getContext('2d'), img = ctx.createImageData(PW, PH), d = img.data, T0 = w.terrain, R0 = w.region, col = cc.col, sh = cc.shade;
    for (var py = 0; py < PH; py++) {
      var fy = (py + 0.5) / s, cj = Math.min(H - 1, fy | 0), gy = fy - 0.5, j0 = Math.max(0, Math.min(H - 2, Math.floor(gy))), ty = Math.max(0, Math.min(1, gy - j0));
      var nj = Math.min(H - 1, ((py + 1) / s) | 0);
      for (var px = 0; px < PW; px++) {
        var fx = (px + 0.5) / s, ci = Math.min(W - 1, fx | 0), i = cj * W + ci, o = (py * PW + px) * 4, t = T0[i];
        var r = col[i * 3], g = col[i * 3 + 1], b = col[i * 3 + 2];
        if (t >= 3 && t !== 255) {
          var gx = fx - 0.5, i0 = Math.max(0, Math.min(W - 2, Math.floor(gx))), tx = Math.max(0, Math.min(1, gx - i0)), a = j0 * W + i0;
          var sv = (sh[a] * (1 - tx) + sh[a + 1] * tx) * (1 - ty) + (sh[a + W] * (1 - tx) + sh[a + W + 1] * tx) * ty;
          var k = 1 + sv;
          r *= k; g *= k; b *= k;
          var nr = Math.min(W - 1, ((px + 1) / s) | 0), ri = cj * W + nr, rj = nj * W + ci;   // right / below neighbours
          var tr_ = T0[ri], tb = T0[rj];
          if (tr_ <= 2 || tb <= 2) { r *= 0.62; g *= 0.68; b *= 0.72; }                                            // coast line
          else if ((R0[ri] !== R0[i] && R0[ri] > 0) || (R0[rj] !== R0[i] && R0[rj] > 0)) { r = r * 0.45 + 40; g = g * 0.4 + 14; b = b * 0.4 + 14; }   // region border
        }
        d[o] = r; d[o + 1] = g; d[o + 2] = b; d[o + 3] = 255;
      }
      if ((py & 127) === 127) await yieldTick();
    }
    ctx.putImageData(img, 0, 0);
    // rivers and lake outlines, vector on top of the colour pass
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    for (var q = 0; q < w.rivers.length; q++) {
      var rv = w.rivers[q], p = rv.p; if (p.length < 4) continue;
      ctx.strokeStyle = rv.m ? 'rgba(52,112,176,.95)' : 'rgba(74,132,190,.85)'; ctx.lineWidth = (rv.m ? 0.75 : 0.42) * s;
      ctx.beginPath(); ctx.moveTo(p[0] / 4 * s, p[1] / 4 * s);
      for (var z = 2; z < p.length; z += 2) ctx.lineTo(p[z] / 4 * s, p[z + 1] / 4 * s);
      ctx.stroke();
    }
    return cv;
  }

  async function prepare() {
    if (S.ready) return;
    if (S.loading) return S.loading;
    S.loading = (async function () {
      if (!root.MAWorld) await loadScript('world_decode.js');
      if (!root.MA_WORLD) await loadScript('world_inline.js');
      var t0 = Date.now();
      S.w = await root.MAWorld.fromInline(root.MA_WORLD);
      var tDec = Date.now() - t0; await yieldTick();
      var cc = cellColours(S.w); await yieldTick();
      var l1 = await renderLod(S.w, cc, 1), l3 = await renderLod(S.w, cc, 3);
      S.lods = [l1, l3]; S.ids = {}; for (var i = 0; i < S.w.nodes.length; i++) S.ids[S.w.nodes[i].id] = S.w.nodes[i];
      S.comp = landComponents(S.w);
      S.prepMs = { decode: tDec, total: Date.now() - t0 };
      S.ready = true;
    })();
    try { await S.loading; } catch (e) { S.err = String(e && e.message || e); S.loading = null; throw e; }
  }

  /* ---- army world: land navigation, sea lanes, discovery, fog, persistence ---- */
  var NB = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, 1.4142], [1, -1, 1.4142], [-1, 1, 1.4142], [-1, -1, 1.4142]];
  function walkable(i) { return (S.w.nav[i] & 1) !== 0; }
  function walkAt(x, y) { return S.w.isWalk(Math.floor(x), Math.floor(y)); }
  function landComponents(w) {        // connected land (same move rule as the path finder: diagonals never cut a blocked corner)
    var W = w.W, H = w.H, n = W * H, comp = new Int32Array(n), q = new Int32Array(n), id = 0, i, h, t, k;
    for (i = 0; i < n; i++) {
      if (comp[i] || !(w.nav[i] & 1)) continue;
      id++; comp[i] = id; h = 0; t = 0; q[t++] = i;
      while (h < t) {
        var c = q[h++], cx = c % W, cy = (c - cx) / W;
        for (k = 0; k < 8; k++) {
          var nx = cx + NB[k][0], ny = cy + NB[k][1]; if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
          var j = ny * W + nx; if (comp[j] || !(w.nav[j] & 1)) continue;
          if (NB[k][2] > 1 && (!(w.nav[cy * W + nx] & 1) || !(w.nav[ny * W + cx] & 1))) continue;
          comp[j] = id; q[t++] = j;
        }
      }
    }
    return comp;
  }
  function clearLine(x0, y0, x1, y1) {
    var d = Math.hypot(x1 - x0, y1 - y0), n = Math.max(1, Math.ceil(d / 0.35));
    for (var i = 1; i <= n; i++) if (!walkAt(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n)) return false;
    return true;
  }
  function astar(sx, sy, tx, ty) {    // cells (ints) -> [{x,y}] cell centres, or null
    var w = S.w, W = w.W, n = W * w.H, g = new Float32Array(n).fill(1e9), par = new Int32Array(n).fill(-1), done = new Uint8Array(n);
    var hf = [], hi = [];
    function push(f, i) { var k = hf.length; hf.push(f); hi.push(i); while (k > 0) { var p = (k - 1) >> 1; if (hf[p] <= f) break; hf[k] = hf[p]; hi[k] = hi[p]; k = p; } hf[k] = f; hi[k] = i; }
    function pop() {
      var top = hi[0], lf = hf.pop(), li = hi.pop(), m = hf.length;
      if (m) { var k = 0; for (;;) { var c = 2 * k + 1; if (c >= m) break; if (c + 1 < m && hf[c + 1] < hf[c]) c++; if (hf[c] >= lf) break; hf[k] = hf[c]; hi[k] = hi[c]; k = c; } hf[k] = lf; hi[k] = li; }
      return top;
    }
    function hh(x, y) { var dx = Math.abs(x - tx), dy = Math.abs(y - ty); return Math.max(dx, dy) + 0.4142 * Math.min(dx, dy); }
    var s = sy * W + sx, t = ty * W + tx; g[s] = 0; push(hh(sx, sy), s);
    while (hf.length) {
      var c = pop(); if (done[c]) continue; done[c] = 1; if (c === t) break;
      var cx = c % W, cy = (c - cx) / W;
      for (var k = 0; k < 8; k++) {
        var nx = cx + NB[k][0], ny = cy + NB[k][1]; if (nx < 0 || ny < 0 || nx >= W || ny >= w.H) continue;
        var j = ny * W + nx; if (done[j] || !walkable(j)) continue;
        if (NB[k][2] > 1 && (!walkable(cy * W + nx) || !walkable(ny * W + cx))) continue;
        var ng = g[c] + NB[k][2]; if (ng < g[j]) { g[j] = ng; par[j] = c; push(ng + hh(nx, ny), j); }
      }
    }
    if (!done[t]) return null;
    var out = []; for (var q = t; q !== -1; q = par[q]) out.push({ x: (q % W) + 0.5, y: Math.floor(q / W) + 0.5 });
    return out.reverse();
  }
  function walkPath(fx, fy, tx, ty) { // exact start point, target cell -> straightened waypoints (start excluded), or null
    var cells = astar(Math.floor(fx), Math.floor(fy), tx, ty); if (!cells) return null;
    if (cells.length === 1) return [{ x: fx, y: fy }];   // the army is in the target cell already: keep the exact spot, do not shuffle to the cell centre
    var pts = [{ x: fx, y: fy }].concat(cells.slice(1)); pts[pts.length - 1] = { x: tx + 0.5, y: ty + 0.5 };
    var out = [], i = 0, last = pts.length - 1;
    while (i < last) {
      var j = i + 1; while (j < last && clearLine(pts[i].x, pts[i].y, pts[j + 1].x, pts[j + 1].y)) j++;
      out.push({ x: pts[j].x, y: pts[j].y }); i = j;
    }
    return out;
  }
  function laneGraph() {
    if (S.adj) return S.adj;
    var L = S.w.lanes, adj = []; for (var i = 0; i < L.vx.length; i++) adj.push([]);
    for (i = 0; i < L.ea.length; i++) {
      var a = L.ea[i], b = L.eb[i], d = Math.hypot(L.vx[a] - L.vx[b], L.vy[a] - L.vy[b]); adj[a].push([b, d]); adj[b].push([a, d]);
    }
    return (S.adj = adj);
  }
  function dijkstra(src) {            // all sea-lane distances from one vertex (3.4k vertices: cheap)
    var adj = laneGraph(), n = adj.length, dist = new Float64Array(n).fill(Infinity), par = new Int32Array(n).fill(-1), done = new Uint8Array(n);
    dist[src] = 0;
    for (;;) {
      var u = -1, bd = Infinity; for (var i = 0; i < n; i++) if (!done[i] && dist[i] < bd) { bd = dist[i]; u = i; }
      if (u < 0) break; done[u] = 1;
      for (var e = 0; e < adj[u].length; e++) { var v = adj[u][e][0], nd = bd + adj[u][e][1]; if (nd < dist[v]) { dist[v] = nd; par[v] = u; } }
    }
    return { dist: dist, par: par };
  }
  function portList() { if (!S.ports) S.ports = S.w.nodes.filter(function (n) { return n.port > 0 && n.dock >= 0; }); return S.ports; }
  function seaRoute(fx, fy, tx, ty) { // seaports first (a river port's dock can be many cells from its town); any port only when no seaport route exists
    return seaRouteVia(fx, fy, tx, ty, 1) || seaRouteVia(fx, fy, tx, ty, 0);
  }
  function seaRouteVia(fx, fy, tx, ty, onlyKind) { // walk to the port nearest the army, sail to the (reachable) port nearest the target, walk on
    var w = S.w, W = w.W, ca = S.comp[Math.floor(fy) * W + Math.floor(fx)], ct = S.comp[ty * W + tx], ports = portList().filter(function (p) { return !onlyKind || p.port === onlyKind; });
    var A = ports.filter(function (p) { return S.comp[p.y * W + p.x] === ca; }).sort(function (a, b) { return Math.hypot(a.x + .5 - fx, a.y + .5 - fy) - Math.hypot(b.x + .5 - fx, b.y + .5 - fy); }).slice(0, 8);
    var B = ports.filter(function (p) { return S.comp[p.y * W + p.x] === ct; }).sort(function (a, b) { return Math.hypot(a.x - tx, a.y - ty) - Math.hypot(b.x - tx, b.y - ty); }).slice(0, 8);
    for (var i = 0; i < A.length; i++) {
      var dj = dijkstra(A[i].dock);
      for (var j = 0; j < B.length; j++) {
        if (!isFinite(dj.dist[B[j].dock])) continue;
        var walk1 = walkPath(fx, fy, A[i].x, A[i].y), walk2 = walkPath(B[j].x + .5, B[j].y + .5, tx, ty); if (!walk1 || !walk2) continue;
        var vs = [], v = B[j].dock; while (v !== -1) { vs.push(v); v = dj.par[v]; } vs.reverse();
        var pts = walk1.slice(), L = w.lanes;
        for (var q = 0; q < vs.length; q++) pts.push({ x: L.vx[vs[q]] + .5, y: L.vy[vs[q]] + .5, s: 1 });
        pts.push({ x: B[j].x + .5, y: B[j].y + .5, s: 1 }); pts = pts.concat(walk2);
        return { pts: pts, from: A[i], to: B[j] };
      }
    }
    return null;
  }

  /* What separates the army from the ground it was sent to, read from the map's own layers rather than
     assumed: the sailing legs of a route sit on sailable cells, and w.river marks the cells a river runs
     through. A river is walkable in this bake, so it can only ever be the word when the bake changes
     that; the helpers follow the data either way. */
  function waterWord(sea, lake, river) { return sea ? 'sea' : lake ? 'lake' : river ? 'river' : 'water'; }
  function waterLine(kind) {
    return kind === 'sea' ? T('The sea lies between us and that ground.') : kind === 'lake' ? T('A lake lies between us and that ground.') :
           kind === 'river' ? T('A river lies between us and that ground.') : T('Water lies between us and that ground.');
  }
  /* How to get across it. Only the open sea answers "build a boat": a lake takes no ship, and a
     river is crossed at a ford or a bridge. Same words the roam world uses before its own march. */
  function waterWay(kind) {
    return !kind || kind === 'sea' ? T('Build a boat, or march round the coast.') :
      kind === 'lake' ? T('March round the lake.') : T('Find a ford or a bridge.');
  }
  function hasCarrier() { var S = root.PE_SHIPS; return !!(S && S.hasCarrier && S.hasCarrier()); }   /* ships.js: a live or sleeping hull with deck slots */
  /* The words for an order that has no sailing route: name the water, name the one shore missing
     its harbour, then say what would get the army over. Only the open sea involves a harbour at
     all; a lake takes no ship and a river is crossed dry, so those two get the water and the way
     over it and nothing about ports. With no ship of his own the player is told to build a boat;
     with one, the line names the shore that lacks the harbour the boats would sail from or to.
     When both shores have a harbour there is nothing to build, so that case keeps the plain answer. */
  function noportLine(gw, nearP, farP, ships) {
    if (gw !== 'sea') return waterLine(gw) + ' ' + waterWay(gw);
    if (ships) return waterLine(gw) + ' ' + (!nearP ? T('The boats cannot take us from this shore: there is no harbour here.') :
      !farP ? T('The boats cannot land us on the far shore: there is no harbour there.') : T('No way through to that ground from here.'));
    var miss = nearP ? (farP ? '' : T('No harbour on the far shore to sail to.')) : T('No harbour on this shore to sail from.');
    return waterLine(gw) + ' ' + (miss ? miss + ' ' + waterWay(gw) : T('No way through to that ground from here.'));
  }
  /* the land component a point on or beside a shore belongs to: a dock's middle may be on the water */
  function shoreComp(x, y) {
    if (!S.w || !S.comp) return 0;
    var W = S.w.W, H = S.w.H, xi = Math.floor(x), yi = Math.floor(y);
    for (var r = 0; r <= 3; r++) for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) {
      if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
      var px = xi + i, py = yi + j;
      if (px < 0 || py < 0 || px >= W || py >= H || !S.w.isWalk(px, py)) continue;
      var c = S.comp[py * W + px]; if (c) return c;
    }
    return 0;
  }
  /* The harbours on the two shores, by the map's own list (portList), plus the player's own finished
     Harbors (docks: world-cell points) so the roam world says the same thing this map does before a
     march and still knows about the harbour the player built. fx, fy and tx, ty are world cells. */
  function portCounts(fx, fy, tx, ty, docks) {
    var none = { near: 0, far: 0, nearComp: 0, farComp: 0 };
    if (!S.w || !S.comp) return none;
    var W = S.w.W, H = S.w.H, ax = Math.floor(fx), ay = Math.floor(fy), bx = Math.floor(tx), by = Math.floor(ty);
    if (ax < 0 || ay < 0 || ax >= W || ay >= H || bx < 0 || by < 0 || bx >= W || by >= H) return none;
    var ca = S.comp[ay * W + ax], ct = S.comp[by * W + bx], near = 0, far = 0, ps = portList();
    for (var i = 0; i < ps.length; i++) { var p = ps[i], c = S.comp[p.y * W + p.x]; if (c === ca && ca) near++; else if (c === ct && ct) far++; }
    if (docks) for (var d = 0; d < docks.length; d++) { var dc = shoreComp(docks[d][0], docks[d][1]); if (dc === ca && ca) near++; else if (dc === ct && ct) far++; }
    return { near: near, far: far, nearComp: ca, farComp: ct };
  }
  function routeWater(sr) {           // the water the chosen crossing actually sails over
    var w = S.w, W = w.W, sea = 0, lake = 0, river = 0;
    /* Every sailing point of the route, wherever it sits in the list: the route is a walk to the near
       port, a run along the sea lanes, then a walk from the far port, so the water is in the middle. */
    for (var i = 0; i < sr.pts.length; i++) {
      if (!sr.pts[i].s) continue;
      var j = Math.floor(sr.pts[i].y) * W + Math.floor(sr.pts[i].x), t = w.terrain[j];
      if ((w.river[j] & 1) && (t === 2 || t <= 1)) river++; else if (t === 2) lake++; else sea++;
    }
    return waterWord(sea, lake, river);
  }
  function gapWord(fx, fy, tx, ty) {  // no route: the straight band between the two shores, by the same layers
    var w = S.w, W = w.W, dx = tx - fx, dy = ty - fy, n = Math.max(2, Math.ceil(Math.hypot(dx, dy) / 0.25)), sea = 0, lake = 0, river = 0, land = 0;
    for (var i = 1; i < n; i++) {
      var x = Math.floor(fx + dx * i / n), y = Math.floor(fy + dy * i / n), j = y * W + x, t = w.terrain[j];
      if (w.isWalk(x, y)) continue;
      if ((w.river[j] & 1) && (t === 2 || t <= 1)) river++; else if (t === 2) lake++; else if (t <= 1) sea++; else land++;
    }
    return sea || lake || river ? waterWord(sea, lake, river) : land ? 'land' : 'water';
  }
  function startMotion() { S.last = 0; dirty(); }
  function cancelHold() {             // a new tap while a crossing waits out its comment: that order is abandoned
    if (S.path && S.path.hold > 0) { S.path = null; S.route = null; S.routeInfo = null; S.enterOn = null; S.sailing = false; dirty(); }
  }
  function hushToast() {              // a new order takes the screen: the old comment goes with the old order
    if (!el.toast) return;
    clearTimeout(S.toastT); clearTimeout(S.toastC);
    el.toast.classList.remove('on');
    el.toast.textContent = '';
  }
  function nearestComp(cid, tx, ty) { // the cell of this land component nearest the target: where a no-harbour order makes for
    if (!cid) return null;
    var W = S.w.W, n = W * S.w.H, best = -1, bd = Infinity;
    for (var i = 0; i < n; i++) {
      if (S.comp[i] !== cid) continue;
      var x = i % W, y = (i - x) / W, dx = x + 0.5 - tx, dy = y + 0.5 - ty, dd = dx * dx + dy * dy;
      if (dd < bd) { bd = dd; best = i; }
    }
    return best < 0 ? null : [best % W, Math.floor(best / W)];
  }
  function orderTo(cx, cy) {          // one-tap march; returns {ok, reason, route, partial}
    if (!S.army || !S.ready) return { ok: false, reason: 'notready' };
    cancelHold();                     // this order replaces any crossing still waiting out its comment
    hushToast();                      // and its words: a dry march must not leave the old water note on screen
    var w = S.w, W = w.W;
    if (S.sailing) { toast(T('The army is at sea.')); return { ok: false, reason: 'sailing' }; }
    if (!w.isWalk(cx, cy)) {
      /* A tap that lands on water. The old answer was a flat refusal ("Armies march on land only") and
         no order at all, which is the owner's own request answered backwards: he picks a spot with
         water in the way and expects a word about it, not a rejected tap. The roam world is the one
         that walks by hops and can make honest progress toward a shore, so there the order stands and
         the water is named. Outside the roam world nothing can cross, so the refusal still holds. */
      if (!ROAM) { toast(T('Armies march on land only.')); return { ok: false, reason: 'water' }; }
      return orderOverWater(cx, cy);
    }
    var a = S.army, ai = Math.floor(a.y) * W + Math.floor(a.x), ti = cy * W + cx, pts = null, route = 'walk', partial = false, wait = 0;
    /* An army standing on a cell that is not walkable (just off a pier, say) belongs to no land
       component: send it from the last ground it held instead of treating the whole sea as home. */
    if (!S.comp[ai] && S.lastLand) ai = Math.floor(S.lastLand.y) * W + Math.floor(S.lastLand.x);
    if (S.comp[ai] === S.comp[ti]) pts = walkPath(a.x, a.y, cx, cy);
    else if (ROAM) {
      /* The roam world owns the march: here the Map only marks where the order points. Draw the proxy
         marker along its own shore, but keep the tapped ground as the order's destination; roam.js walks
         there by hops and speaks for the water once, when the Map closes. */
      var nearR = nearestComp(S.comp[ai], cx + 0.5, cy + 0.5);
      if (nearR) pts = walkPath(a.x, a.y, nearR[0], nearR[1]);
    } else {
      /* Water between the army and the tapped ground. Say so before it starts marching, and name the
         two harbours it will use: a crossing is a boat's work, not a walk. With no harbour on this
         shore there is nothing to sail from, and that is the honest answer rather than a silence. */
      var sr = seaRoute(a.x, a.y, cx, cy);
      if (sr) { pts = sr.pts; route = 'sail'; wait = TUNE.crossHold; toast(waterLine(routeWater(sr)) + ' ' + T('The army marches to {0} and sails from there to {1}.', sr.from.n, sr.to.n)); S.routeInfo = { from: sr.from.id, to: sr.to.id }; }
      else {
        var gw = gapWord(a.x, a.y, cx + 0.5, cy + 0.5), ac = S.comp[ai];
        if (gw !== 'land') {
          /* No harbour route: the men still make for the closest ground they can reach on this side,
             so a far tap never leaves them standing where they were. The comment comes first. */
          var near = nearestComp(ac, cx + 0.5, cy + 0.5);
          if (near) { pts = walkPath(a.x, a.y, near[0], near[1]); partial = true; wait = TUNE.crossHold; }
          /* Name the water, the shore that is missing its harbour, and what would carry the men
             over it: a boat for the open sea, a march round a lake, a ford or bridge for a river. */
          var nearP = 0, farP = 0, ps = portList();
          for (var pi = 0; pi < ps.length; pi++) { var pp = ps[pi], pc = S.comp[pp.y * W + pp.x]; if (pc === ac) nearP++; else if (pc === S.comp[ti]) farP++; }
          toast(noportLine(gw, nearP, farP, hasCarrier()));
        } else toast(T('Impassable country lies between us and that ground, and no way round it from here.'));
        if (!pts || !pts.length) return { ok: false, reason: 'noport' };
      }
    }
    if (!pts || !pts.length) {
      if (!ROAM) { toast(T('No way through to that ground from here.')); return { ok: false, reason: 'noroute' }; }
      /* The roam world walks by hops, so the Map needs no line of its own: the order stands on the
         tapped ground alone and roam.js makes the march when the Map closes. */
      S.pend = null; syncPend(); S.enterOn = null; S.steer = false;
      S.dest = { x: cx + 0.5, y: cy + 0.5 };
      S.path = null; S.route = null; S.routeInfo = null; S.sailing = false;
      startMotion(); return { ok: true, route: 'walk' };
    }
    S.pend = null; syncPend(); S.enterOn = null; S.steer = false;
    S.dest = { x: cx + 0.5, y: cy + 0.5 };        // the ground that was ordered, kept for the roam glue
    /* A crossing waits out the comment: the route line is drawn and the words are read before the men
       move. A plain walk starts at once. Any new order replaces S.path, so an abandoned hold can never
       march the army to the old spot. */
    S.path = { pts: pts, i: 0, hold: wait };
    S.route = route; if (route === 'walk') S.routeInfo = null;
    startMotion(); return partial ? { ok: false, reason: 'noport', route: route, partial: true } : { ok: true, route: route };
  }
  /* The land component of the nearest shore beyond a point: what a tap on water is aiming AT. A tap in
     open sea has no far shore, and that is the honest answer (nothing to land at), not a silence. */
  function shoreCompNear(cx, cy, r) {
    var w = S.w;
    for (var d = 1; d <= r; d++) {
      for (var j = -d; j <= d; j++) for (var i = -d; i <= d; i++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== d) continue;
        var x = cx + i, y = cy + j; if (!w.isWalk(x, y)) continue;
        var c = S.comp[y * w.W + x]; if (c) return c;
      }
    }
    return 0;
  }
  /* A tap on water, in the roam world: the men march to the shore of the land they stand on, and the
     comment says what is in the way and what would carry them over it. This is the order the owner
     asked for ("a little comment about it before I start marching"), not the refusal that was here. */
  function orderOverWater(cx, cy) {
    var w = S.w, W = w.W, a = S.army, ai = Math.floor(a.y) * W + Math.floor(a.x), ac = S.comp[ai];
    if (!ac && S.lastLand) ac = S.comp[Math.floor(S.lastLand.y) * W + Math.floor(S.lastLand.x)];
    var near = ac ? nearestComp(ac, cx + 0.5, cy + 0.5) : null;
    if (!near) { toast(T('No way through to that ground from here.')); return { ok: false, reason: 'noroute' }; }
    var pts = walkPath(a.x, a.y, near[0], near[1]), gw = gapWord(a.x, a.y, cx + 0.5, cy + 0.5);
    if (gw === 'land') gw = 'water';
    var farC = shoreCompNear(cx, cy, 12), nearP = 0, farP = 0, ps = portList();
    for (var pi = 0; pi < ps.length; pi++) {
      var pp = ps[pi], pc = S.comp[pp.y * W + pp.x];
      if (pc === ac) nearP++; else if (farC && pc === farC) farP++;
    }
    toast(noportLine(gw, nearP, farP, hasCarrier()));
    S.pend = null; syncPend(); S.enterOn = null; S.steer = false;
    S.dest = { x: cx + 0.5, y: cy + 0.5 };          // the tapped water stays the order, so the roam walk aims there
    S.path = pts && pts.length ? { pts: pts, i: 0, hold: TUNE.crossHold } : null;
    S.route = 'walk'; S.routeInfo = null; S.sailing = false;
    startMotion();
    return { ok: false, reason: 'noport', route: 'walk', partial: true };
  }
  function armyGoal() {               // where the Map last sent the army: the ordered ground, else the route end, else where it stands
    if (S.dest) return { x: S.dest.x, y: S.dest.y };
    if (S.path && S.path.pts && S.path.pts.length) { var p = S.path.pts[S.path.pts.length - 1]; return { x: p.x, y: p.y }; }
    return S.army ? { x: S.army.x, y: S.army.y } : null;
  }
  function sendArmy(id) { var n = S.ids[id]; if (!n || !S.disc[id]) return { ok: false, reason: 'unknown' }; showCard(null); var r = orderTo(n.x, n.y); if (r.ok) S.enterOn = id; return r; }   // arriving opens the settlement
  function goTo(id) {                  // jump the CAMERA only; the army stays where it is
    var n = S.ids[id]; if (!n || !S.disc[id]) return null;
    S.inertia = null; S.follow = false; S.cx = n.x + 0.5; S.cy = n.y + 0.5; S.sc = Math.max(S.sc, 3); clampView(); syncFollowBtn(); showCard(null); dirty(); return state();
  }
  function setFollow(on) {
    on = !!on; S.inertia = null; if (!S.w) { S.follow = on; return; }
    if (on) { S.follow = true; S.sc = Math.max(S.minSc, Math.min(MAXSC, S.followSc || S.vw / TUNE.followZoom)); if (S.army) { S.cx = S.army.x; S.cy = S.army.y; } }
    else { S.follow = false; if (!(S.gate && fitKnown())) { S.sc = S.minSc; S.cx = S.w.W / 2; S.cy = S.w.H / 2; } }
    clampView(); syncFollowBtn(); dirty();
  }

  /* ---- discovery and fog ---- */
  function toast(msg) {
    if (!el.toast) return; el.toast.textContent = msg; el.toast.classList.add('on');
    clearTimeout(S.toastT); clearTimeout(S.toastC);
    /* the words go when the fade is over (#owToast fades over 0.25 s), so state().toast never reports a comment the player cannot see */
    S.toastT = setTimeout(function () { el.toast.classList.remove('on'); S.toastC = setTimeout(function () { el.toast.textContent = ''; }, 260); }, 2600);
  }
  function discoverNear(r, quiet) {
    var a = S.army, nodes = S.w.nodes, found = [];
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i]; if (S.disc[n.id]) continue;
      if (Math.hypot(n.x + 0.5 - a.x, n.y + 0.5 - a.y) <= r) { S.disc[n.id] = 1; found.push(n); }
    }
    for (i = 0; i < found.length; i++) litNode(found[i]);
    if (found.length && !quiet) {
      var now = performance.now(), purse = 0;
      for (i = 0; i < found.length; i++) { S.pulses.push({ x: found[i].x + 0.5, y: found[i].y + 0.5, t0: now }); purse += discoverPurse(found[i]); }
      toast(T('Discovered {0}', found[0].n) + (found.length > 1 ? ' +' + (found.length - 1) : '') + (purse ? ' · ' + T('+{0} gold', purse) : ''));
    }
    if (found.length) { buildFogBase(); S.fogAt = null; if (!quiet) saveState(); }
    return found.length;
  }
  function holeAt(c, x, y, r) {
    var g = c.createRadialGradient(x, y, r * 0.55, x, y, r); g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 6.2832); c.fill();
  }
  function buildFogBase() {            // dim layer (1 px per cell) with a light hole round every discovered settlement
    var w = S.w; if (!S.fogBase) { S.fogBase = doc.createElement('canvas'); S.fogBase.width = w.W; S.fogBase.height = w.H; S.fog = doc.createElement('canvas'); S.fog.width = w.W; S.fog.height = w.H; }
    var c = S.fogBase.getContext('2d'); c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, w.W, w.H);
    if (S.gate) {                      // the roam Map: only what the player discovered shows (the home region and the sight of the units), the rest is near-opaque mist
      var im = c.createImageData(w.W, w.H), d = im.data, X, Y, k;
      for (Y = 0; Y < w.H; Y++) for (X = 0; X < w.W; X++) { k = (Y * w.W + X) * 4; d[k] = 12; d[k + 1] = 17; d[k + 2] = 14; d[k + 3] = S.gate(X + 0.5, Y + 0.5) ? 0 : 238; }
      c.putImageData(im, 0, 0); return;
    }
    c.fillStyle = 'rgba(8,12,8,.58)'; c.fillRect(0, 0, w.W, w.H); c.globalCompositeOperation = 'destination-out';
    for (var id in S.disc) { var n = S.ids[id]; if (n) holeAt(c, n.x + 0.5, n.y + 0.5, TUNE.sight * 0.8); }
  }
  function buildFog() {                // base + the hole round the army; rebuilt only when the army moved half a cell
    var a = S.army; if (!S.fogBase) buildFogBase();
    if (S.fogAt && Math.hypot(S.fogAt[0] - a.x, S.fogAt[1] - a.y) < 0.5) return;
    var c = S.fog.getContext('2d'); c.globalCompositeOperation = 'source-over'; c.clearRect(0, 0, S.w.W, S.w.H); c.drawImage(S.fogBase, 0, 0);
    if (!S.gate) { c.globalCompositeOperation = 'destination-out'; holeAt(c, a.x, a.y, TUNE.sight * 1.1); } S.fogAt = [a.x, a.y];
  }

  /* ---- entering a settlement (slice 3): the village instance lives in village.js ---- */
  var REALM = { sco: [3], eng: [1, 2, 4], fra: [5, 6, 7, 8, 9, 10, 11], spa: [12, 13, 14], hre: [16, 20], por: [15], ita: [17] };   // regions held by a playable civ's realm; any other region is neutral ground
  function nearestSettlement() {          // the nearest discovered settlement within enterR of the army (not at sea)
    var a = S.army, best = null, bd = TUNE.enterR; if (!a || S.sailing || !S.w || ROAM) return null;   // in the roam world the settlements are real places on the ground: no Enter prompt
    for (var id in S.disc) { var n = S.ids[id]; if (!n) continue; var d = Math.hypot(n.x + 0.5 - a.x, n.y + 0.5 - a.y); if (d <= bd) { bd = d; best = n; } }
    return best;
  }
  function syncEnter() {                  // the small prompt in the walk view, and the Enter button on an open card
    if (!el.prompt) return;
    var n = S.open && S.ready ? nearestSettlement() : null;
    S.promptId = n ? n.id : null;
    el.prompt.style.display = n && el.card.hidden ? '' : 'none'; if (n) el.prompt.textContent = T('Enter {0}', n.n);
    if (S.sel) { var sn = S.ids[S.sel], ok = !!(sn && n && n.id === sn.id); el.enter.style.display = ok ? '' : 'none'; }
  }
  function profileOf(n) {                 // what the ground round the settlement is like (9 x 9 cells), for the village's terrain
    var w = S.w, W = w.W, H = w.H, tot = 0, c = { sea: 0, lake: 0, forest: 0, hills: 0, mtn: 0 }, sx = 0, sy = 0, river = 0;
    for (var dy = -4; dy <= 4; dy++) for (var dx = -4; dx <= 4; dx++) {
      var x = n.x + dx, y = n.y + dy; if (x < 0 || y < 0 || x >= W || y >= H) continue; tot++;
      var i = y * W + x, t = w.terrain[i];
      if (t <= 1) { c.sea++; sx += dx; sy += dy; } else if (t === 2) c.lake++; else if (t === 4) c.forest++; else if (t === 5) c.hills++; else if (t >= 6 && t !== 255) c.mtn++;
      if (Math.abs(dx) <= 2 && Math.abs(dy) <= 2 && (w.river[i] & 1)) river = Math.max(river, (w.river[i] & 2) ? 2 : 1);
    }
    var tx = sx + sy, ty = sy - sx, L = Math.hypot(tx, ty);       // world (east, south) to village tile axes: x = (dx+dy)/2, y = (dy-dx)/2
    function f(v, k) { return Math.round(Math.min(1, v / tot * k) * 100) / 100; }
    return { sea: f(c.sea, 2), sd: L > 0 ? [Math.round(tx / L * 100) / 100, Math.round(ty / L * 100) / 100] : null, lake: c.lake > 3 ? 1 : 0, river: river, forest: f(c.forest, 2), hills: f(c.hills, 2), mtn: f(c.mtn, 2) };
  }
  function specOf(n) {
    var foe = null;
    for (var civ in REALM) if (civ !== S.civ && REALM[civ].indexOf(n.k) >= 0) foe = civ;     // held by a rival realm: a quiet neighbour lives there
    return { id: n.id, name: n.n, t: n.t, k: n.k, civ: S.civ, foe: foe, p: profileOf(n), army: S.eco ? Object.assign({}, S.eco.r) : {} };
  }
  function enter(id) {
    var n = S.ids && S.ids[id]; if (!n || !S.disc[id]) return { ok: false, reason: 'unknown' };
    var near = nearestSettlement(); if (!near || near.id !== id) { toast(T('The army must be at the settlement.')); return { ok: false, reason: 'far' }; }
    if (!root.PE_VILLAGE) return { ok: false, reason: 'novillage' };
    saveState();
    var r = root.PE_VILLAGE.enter(specOf(n));
    if (!r.ok) { toast(T('Could not enter {0}.', n.n)); return r; }
    close(); return r;
  }
  function runEnter() { var id = S.enterReady; S.enterReady = null; if (id) enter(id); }

  /* ---- persistence ---- */
  function loadState() {
    try { var o = JSON.parse(root.localStorage.getItem(STATE_KEY)); if (o && o.v === 1 && HOME[o.civ] && isFinite(o.x) && isFinite(o.y) && Array.isArray(o.disc)) return o; } catch (_) {}
    return null;
  }
  function saveState() {
    if (!S.army) return; var p = S.sailing && S.lastLand ? S.lastLand : S.army; S.saveAt = performance.now();
    var o = { v: 1, civ: S.civ, x: +p.x.toFixed(2), y: +p.y.toFixed(2), disc: Object.keys(S.disc) };
    if (S.eco) o.e = { g: S.eco.g, r: S.eco.r, tk: S.eco.tk, sn: Object.keys(S.eco.sn), x: S.eco.x };
    try { root.localStorage.setItem(STATE_KEY, JSON.stringify(o)); } catch (_) {}
  }
  function initWorld() {
    if (S.army) return;
    var st = loadState(), civ = null; try { civ = root.localStorage.getItem('pe_civ'); } catch (_) {}
    if (!HOME[civ]) civ = 'sco';
    S.disc = {};
    var restored = st && S.w.isWalk(Math.floor(st.x), Math.floor(st.y)) && !(S.forceCiv && (S.forceFresh || st.civ !== S.forceCiv));   // the roam world names the civ (and a fresh run forgets the old map state)
    if (S.forceCiv) civ = S.forceCiv;
    if (restored) civ = st.civ;
    S.civ = civ; S.hid = S.forceHome && S.ids[S.forceHome] ? S.forceHome : HOME[civ]; S.home = { x: S.ids[S.hid].x + 0.5, y: S.ids[S.hid].y + 0.5 };   // the roam world may name another start settlement (roam.js pickHome): S.forceHome
    S.eco = restored && st.e && isFinite(st.e.g) ? { g: Math.max(0, Math.floor(st.e.g)), r: cleanRoster(st.e.r), tk: st.e.tk && typeof st.e.tk === 'object' ? st.e.tk : {}, sn: {}, x: st.e.x && typeof st.e.x === 'object' && !Array.isArray(st.e.x) ? st.e.x : {} } : { g: ECON.startGold, r: cleanRoster(ECON.startRoster), tk: {}, sn: {}, x: {} };
    if (restored && st.e && Array.isArray(st.e.sn)) for (var q = 0; q < st.e.sn.length; q++) S.eco.sn[st.e.sn[q]] = 1;
    buildPlaces();
    if (restored) {
      S.army = { x: st.x, y: st.y };
      for (var i = 0; i < st.disc.length; i++) if (S.ids[st.disc[i]]) S.disc[st.disc[i]] = 1;
      discoverNear(TUNE.sight, true);
    } else {
      var h = S.ids[S.hid]; S.army = { x: h.x + 0.5, y: h.y + 0.5 };
      discoverNear(TUNE.startSight, true); S.disc[h.id] = 1; buildFogBase();
    }
    litAll(); econStep(true);
    S.lastLand = { x: S.army.x, y: S.army.y }; S.sailing = false; buildSprites(); buildFog(); saveState();
  }
  function reveal(ids) {               // test / debug hook: mark settlements discovered ('all' or a list of ids)
    var list = ids === 'all' ? S.w.nodes.map(function (n) { return n.id; }) : ids || [];
    for (var i = 0; i < list.length; i++) if (S.ids[list[i]]) S.disc[list[i]] = 1;
    litAll(); buildFogBase(); S.fogAt = null; buildFog(); saveState(); dirty();
  }

  /* ---- the army marker: banner sprites pre-rendered once (2x), one drawImage per frame ---- */
  function buildSprites() {
    var col = CIVCOL[S.civ] || '#2f6fd0';
    function mk(boat) {
      var cv = doc.createElement('canvas'); cv.width = 64; cv.height = 84; var c = cv.getContext('2d'); c.scale(2, 2);
      c.fillStyle = 'rgba(0,0,0,.35)'; c.beginPath(); c.ellipse(15, 38, 9, 3, 0, 0, 6.2832); c.fill();
      if (boat) { c.fillStyle = '#5a3d1e'; c.strokeStyle = '#1b1408'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(3, 32); c.lineTo(27, 32); c.lineTo(23, 38); c.lineTo(7, 38); c.closePath(); c.fill(); c.stroke(); }
      c.lineJoin = 'round'; c.lineCap = 'round';
      c.strokeStyle = '#1b1408'; c.lineWidth = 3.2; c.beginPath(); c.moveTo(14, boat ? 32 : 36); c.lineTo(14, 5); c.stroke();
      c.strokeStyle = '#d9bb7a'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(14, boat ? 32 : 36); c.lineTo(14, 5); c.stroke();
      c.beginPath(); c.moveTo(15, 6); c.lineTo(29, 8.5); c.lineTo(25, 14); c.lineTo(29, 19.5); c.lineTo(15, 19.5); c.closePath();
      c.lineWidth = 3.4; c.strokeStyle = '#f6efd8'; c.stroke(); c.fillStyle = col; c.fill(); c.lineWidth = 1.2; c.strokeStyle = '#111'; c.stroke();
      c.fillStyle = '#f1cf7a'; c.beginPath(); c.arc(14, 4.5, 2.2, 0, 6.2832); c.fill(); c.stroke();
      return cv;
    }
    S.spr = [mk(false), mk(true)];
    S.coin = [coinSprite(false), coinSprite(true)]; S.campSpr = campSprite();
  }

  /* ---- world economy (slice 4): treasury, army roster, and a PLACES registry. A place is { id, kind, x, y, ... } with cell-centre x,y; places live in
     blocks (S.pb) so contact and drawing only look at the blocks near the army / in view. Other slices add kinds with PE_OW.registerKind(name,
     { touch(p, quiet), draw(c, X, Y, sc, p) }) and generators with PE_OW.registerPlaces(fn) (fn adds places through PE_OW.addPlace; it runs when the
     world is built, so it must be deterministic: use PE_OW.hash). ---- */
  var KINDS = S.kinds, GENS = [], STEPS = [], OPENS = [], CLOSES = [], ROAM = false;   // STEPS: after every move (a, quiet); OPENS: when the screen opens (the DOM exists)
  var FALLBACK_COST = { vill: { f: 50 }, swords: { f: 60, g: 20 }, archer: { w: 40, g: 30 }, pike: { f: 45, w: 25 }, hob: { f: 80 }, knight: { f: 70, g: 80 } };
  var ROSTER_ORDER = ['vill', 'swords', 'archer', 'pike', 'hob', 'knight', 'monk'];
  function h32(a, b, c) {                          // deterministic hash of three ints, uniform in [0,1)
    var h = (ECON.seed | 0) ^ Math.imul(a | 0, -1640531535);
    h = Math.imul(h ^ (h >>> 15), -2048144789) ^ Math.imul((b | 0) + 2135587861, -1028477387);
    h = Math.imul(h ^ (h >>> 13), 668265263) ^ Math.imul((c | 0) + 374761393, -1640531535);
    h ^= h >>> 16; return (h >>> 0) / 4294967296;
  }
  function strHash(s) { var h = 2166136261; for (var i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; }
  function nowMs() { return ECON.now ? ECON.now() : Date.now(); }
  function r5(v) { return Math.max(5, Math.round(v / 5) * 5); }
  function distHome(x, y) { return S.home ? Math.hypot(x - S.home.x, y - S.home.y) : 0; }
  function densMul(d) { return 1 + (ECON.farMul - 1) * Math.min(1, d / ECON.farD); }
  function richMul(d) { var m = 1 + (ECON.purseFar - 1) * Math.min(1, d / ECON.farD); return d > ECON.remoteD ? m * ECON.remoteMul : m; }
  function cleanRoster(r) { var o = {}; for (var k in (r || {})) { var n = Math.floor(r[k]); if (isFinite(n) && n > 0) o[k] = n; } return o; }
  function rosterTotal() { var n = 0; for (var k in S.eco.r) n += S.eco.r[k]; return n; }
  function addPlace(p) {
    p.lit = false; S.places.push(p);
    var bx = Math.floor(p.x / ECON.block), by = Math.floor(p.y / ECON.block), k = by * S.pbw + bx; (S.pb[k] || (S.pb[k] = [])).push(p); return p;
  }
  function blockCells(bx, by) {                     // walkable cells of one block, and the expected number of gold deposits there
    var w = S.w, W = w.W, B = ECON.block, cells = [], e = 0;
    for (var y = by * B; y < Math.min(w.H, (by + 1) * B); y++) for (var x = bx * B; x < Math.min(W, (bx + 1) * B); x++) {
      var i = y * W + x; if (!walkable(i)) continue; cells.push(i);
      var r = ECON.goldPer100[w.terrain[i]]; if (r) e += r / 100 * (ECON.regionMul[w.region[i]] || 1);
    }
    return { cells: cells, e: e * densMul(distHome(bx * B + B / 2, by * B + B / 2)) };
  }
  function genGold() {
    var w = S.w, W = w.W, B = ECON.block, nbx = S.pbw, nby = Math.ceil(w.H / B);
    for (var by = 0; by < nby; by++) for (var bx = 0; bx < nbx; bx++) {
      var bc = blockCells(bx, by), cells = bc.cells; if (!cells.length) continue;
      var k = Math.floor(bc.e + h32(bx, by, 1));
      for (var j = 0; j < k && cells.length; j++) {
        var ci = Math.floor(h32(bx, by, 10 + j) * cells.length), i = cells.splice(ci, 1)[0], x = i % W, y = (i - x) / W, t = w.terrain[i], d = distHome(x + 0.5, y + 0.5);
        var amt = r5((ECON.purse[t] || 60) * richMul(d) * (1 + (h32(i, 2, 3) * 2 - 1) * ECON.jitter));
        addPlace({ id: 'g' + i, kind: 'gold', x: x + 0.5, y: y + 0.5, i: i, t: t, k: w.region[i], amt: amt, d: d });
      }
    }
  }
  function placeCamp(n, tag) {
    var w = S.w, W = w.W, hn = strHash(n.id);
    for (var t = 0; t < 16; t++) {
      var ang = h32(hn, tag, 5 + t) * 6.2832, r = ECON.campMin + h32(hn, tag, 40 + t) * (ECON.campMax - ECON.campMin);
      var cx = Math.floor(n.x + 0.5 + Math.cos(ang) * r), cy = Math.floor(n.y + 0.5 + Math.sin(ang) * r);
      if (cx < 0 || cy < 0 || cx >= W || cy >= w.H || !walkable(cy * W + cx)) continue;
      var clash = false; for (var q = 0; q < S.places.length; q++) { var o = S.places[q]; if (o.kind === 'merc' && Math.hypot(o.x - cx - 0.5, o.y - cy - 0.5) < 3) { clash = true; break; } }
      if (clash) continue;
      return addPlace({ id: 'm' + (cy * W + cx), kind: 'merc', x: cx + 0.5, y: cy + 0.5, i: cy * W + cx, near: n.id, d: distHome(cx + 0.5, cy + 0.5), k: n.k });
    }
    return null;
  }
  function genCamps() {
    var nodes = S.w.nodes, byReg = {}, i, j;
    for (i = 0; i < nodes.length; i++) if (nodes[i].k) (byReg[nodes[i].k] || (byReg[nodes[i].k] = [])).push(nodes[i]);
    for (var k in byReg) {
      var l = byReg[k].slice().sort(function (a, b) { return h32(strHash(a.id), 71, 0) - h32(strHash(b.id), 71, 0); });
      for (j = 0; j < ECON.campsPerRegion && j < l.length; j++) placeCamp(l[j], j);
    }
    var hn = S.ids[S.hid || HOME[S.civ]]; for (j = 0; j < ECON.homeCamp; j++) placeCamp(hn, 100 + j);   // a camp close to the start town, so the first hour has one to find
  }
  function buildPlaces() {
    var w = S.w; S.pbw = Math.ceil(w.W / ECON.block); S.pbh = Math.ceil(w.H / ECON.block); S.places = []; S.pb = {};
    genGold(); genCamps(); for (var i = 0; i < GENS.length; i++) GENS[i]();
    litAll();
  }
  function nearPlaces(x, y, r, f) {                 // call f(p, dist) for every place within r cells of (x, y)
    var B = ECON.block, rr = Math.ceil(r / B), bx = Math.floor(x / B), by = Math.floor(y / B);
    for (var dy = -rr; dy <= rr; dy++) for (var dx = -rr; dx <= rr; dx++) {
      var cx = bx + dx, cy = by + dy; if (cx < 0 || cy < 0 || cx >= S.pbw || cy >= S.pbh) continue;
      var l = S.pb[cy * S.pbw + cx]; if (!l) continue;
      for (var i = 0; i < l.length; i++) { var d = Math.hypot(l[i].x - x, l[i].y - y); if (d <= r) f(l[i], d); }
    }
  }
  function litNode(n) { if (S.pb) nearPlaces(n.x + 0.5, n.y + 0.5, ECON.litR, function (p) { p.lit = true; }); }
  function litAll() { if (S.pb) for (var id in S.disc) if (S.ids[id]) litNode(S.ids[id]); }
  function placeVisible(p) { return (p.lit || !!(S.eco && S.eco.sn[p.id])) && (!S.gate || S.gate(p.x + 0.5, p.y + 0.5)); }   // discovered: lit by a discovered settlement, or seen by the army (saved)

  function goldAvail(p) {
    var t = S.eco.tk[p.id]; if (!t) return true;
    if (nowMs() - t >= ECON.regrowMin * 60000) { delete S.eco.tk[p.id]; return true; }
    return false;
  }
  function touchGold(p) {
    if (!goldAvail(p)) return false;
    S.eco.tk[p.id] = nowMs(); S.eco.g += p.amt; S.floats.push({ x: p.x, y: p.y, t0: performance.now(), txt: '+' + p.amt });
    toast(T('+{0} gold', p.amt)); syncHud(); saveState(); dirty(); return true;
  }
  function discoverPurse(n) {                       // one-time purse; a settlement is in S.disc forever after, so it can never pay twice
    var amt = r5((ECON.discoverPurse[n.t] || 60) * richMul(distHome(n.x + 0.5, n.y + 0.5)));
    S.eco.g += amt; S.floats.push({ x: n.x + 0.5, y: n.y + 0.5, t0: performance.now(), txt: '+' + amt }); syncHud(); return amt;
  }
  /* ---- army roster and mercenaries ---- */
  function unitCost(type) {                         // DEFS cost in gold terms (the engine's table when present)
    var cost = (typeof DEFS !== 'undefined' && DEFS[type] && DEFS[type].cost) || FALLBACK_COST[type] || { g: 50 }, v = 0;
    for (var r in cost) v += cost[r] * (ECON.resValue[r] || 0.5);
    return v * ECON.markup;
  }
  function unitName(type) { return (typeof DEFS !== 'undefined' && DEFS[type] && DEFS[type].name) || type; }
  function offersOf(p) {
    var tier = p.d >= ECON.tierD[1] ? 2 : p.d >= ECON.tierD[0] ? 1 : 0, pool = ECON.pool[Math.min(tier, ECON.pool.length - 1)].slice(), hp = strHash(p.id);
    pool.sort(function (a, b) { return h32(hp, strHash(a), 9) - h32(hp, strHash(b), 9); });
    return pool.slice(0, ECON.offers).map(function (t) { return { type: t, n: ECON.squad, price: r5(unitCost(t) * ECON.squad) }; });
  }
  function hire(idx, campId) {
    var p = campId ? S.places.filter(function (q) { return q.id === campId; })[0] : S.merc;
    if (!p || p.kind !== 'merc' || !S.army) return { ok: false, reason: 'nocamp' };
    if (Math.hypot(p.x - S.army.x, p.y - S.army.y) > ECON.leaveMerc) return { ok: false, reason: 'far' };
    var o = offersOf(p)[idx]; if (!o) return { ok: false, reason: 'nooffer' };
    if (S.eco.g < o.price) { toast(T('Not enough gold.')); return { ok: false, reason: 'gold', price: o.price, gold: S.eco.g }; }
    S.eco.g -= o.price; S.eco.r[o.type] = (S.eco.r[o.type] || 0) + o.n;
    toast(T('Hired {0} {1}', o.n, unitName(o.type))); S.chipKey = ''; syncHud(); mercRows(); saveState(); dirty();
    return { ok: true, type: o.type, n: o.n, price: o.price, gold: S.eco.g };
  }
  function econStep(quiet) {                        // after every move: mark what the army sees, pick up what it touches, open or close a camp prompt
    var a = S.army; if (!a || !S.pb || !S.eco || S.sailing) return;
    var camp = null, cd = 1e9, spot = 0, touched = [];
    nearPlaces(a.x, a.y, ECON.seeR, function (p, d) {
      if (!S.eco.sn[p.id]) { S.eco.sn[p.id] = 1; if (p.kind === 'merc' && !p.lit) spot++; }
      if (d <= ECON.touchR && KINDS[p.kind] && KINDS[p.kind].touch) touched.push(p);
      if (p.kind === 'merc' && d < cd) { cd = d; camp = p; }
    });
    for (var i = 0; i < touched.length; i++) KINDS[touched[i].kind].touch(touched[i], quiet);
    if (spot && !quiet) toast(T('Mercenary camp spotted'));
    for (var si = 0; si < STEPS.length; si++) { try { STEPS[si](a, quiet); } catch (_) {} }
    if (S.mercOff && Math.hypot(S.mercOff.x - a.x, S.mercOff.y - a.y) > ECON.leaveMerc) S.mercOff = null;
    if (ROAM || S.roamWorld) { S.merc = null; }                                                   // in the roam world a mercenary camp is a real building you walk up to (roamenc.js), never a map prompt
    else if (camp && cd <= ECON.touchMerc && S.mercOff !== camp) { if (S.merc !== camp) { S.merc = camp; mercRows(); } }
    else if (S.merc && Math.hypot(S.merc.x - a.x, S.merc.y - a.y) > ECON.leaveMerc) { S.merc = null; }
    mercShow();
  }
  /* ---- drawing: markers on the existing overlay, only blocks in view, only discovered places ---- */
  function drawPlaces(c, x0, y0, sc, vw, vh) {
    S.pn = 0; if (!S.pb || sc < ECON.dotScale) return;
    var B = ECON.block, b0 = Math.max(0, Math.floor(x0 / B)), b1 = Math.min(S.pbw - 1, Math.floor((x0 + vw / sc) / B)), r0 = Math.max(0, Math.floor(y0 / B)), r1 = Math.min(S.pbh - 1, Math.floor((y0 + vh / sc) / B));
    for (var by = r0; by <= r1; by++) for (var bx = b0; bx <= b1; bx++) {
      var l = S.pb[by * S.pbw + bx]; if (!l) continue;
      for (var i = 0; i < l.length; i++) {
        var p = l[i], def = KINDS[p.kind]; if (!def || !def.draw || !placeVisible(p)) continue;
        def.draw(c, (p.x - x0) * sc, (p.y - y0) * sc, sc, p); S.pn++;
      }
    }
  }
  KINDS.gold = {
    touch: touchGold,
    draw: function (c, X, Y, sc, p) {
      if (!goldAvail(p)) return;
      if (sc < ECON.coinScale) { c.fillStyle = '#f2c230'; c.strokeStyle = '#2a1c05'; c.lineWidth = 1; c.beginPath(); c.arc(X, Y, 2.4, 0, 6.2832); c.fill(); c.stroke(); return; }
      c.drawImage(S.coin[p.amt >= ECON.bigAt ? 1 : 0], X - 10, Y - 10, 20, 20);
    }
  };
  KINDS.merc = {
    draw: function (c, X, Y, sc) {
      if (sc < ECON.campScale) { c.fillStyle = '#b8322a'; c.strokeStyle = '#1b1408'; c.lineWidth = 1; c.beginPath(); c.arc(X, Y, 3, 0, 6.2832); c.fill(); c.stroke(); return; }
      c.drawImage(S.campSpr, X - 13, Y - 22, 26, 30);
    }
  };
  function drawFloats(c, x0, y0, sc) {
    var now = performance.now(), live = [];
    c.font = '700 15px Palatino,Georgia,serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    for (var i = 0; i < S.floats.length; i++) {
      var f = S.floats[i], age = (now - f.t0) / 1300; if (age >= 1) continue; live.push(f);
      var X = (f.x - x0) * sc, Y = (f.y - y0) * sc - 14 - age * 34; c.globalAlpha = Math.min(1, 2 * (1 - age));
      c.lineWidth = 3.5; c.strokeStyle = 'rgba(30,18,0,.9)'; c.strokeText(f.txt, X, Y); c.fillStyle = '#ffd24a'; c.fillText(f.txt, X, Y);
    }
    c.globalAlpha = 1; c.textAlign = 'start'; S.floats = live;
  }
  var ICON = {
    vill: function (c, x, y) { c.beginPath(); c.arc(x - 3, y - 3, 2.2, 0, 6.2832); c.arc(x + 3, y - 3, 2.2, 0, 6.2832); c.fill(); c.beginPath(); c.moveTo(x - 6, y + 6); c.quadraticCurveTo(x - 3, y - 1, x, y + 5); c.quadraticCurveTo(x + 3, y - 1, x + 6, y + 6); c.stroke(); },
    swords: function (c, x, y) { c.beginPath(); c.moveTo(x - 4, y + 5); c.lineTo(x + 4, y - 5); c.moveTo(x - 4, y + 1); c.lineTo(x, y + 5); c.stroke(); },
    archer: function (c, x, y) { c.beginPath(); c.arc(x - 4, y, 7, -1.1, 1.1); c.stroke(); c.beginPath(); c.moveTo(x - 4 + 7 * Math.cos(-1.1), y + 7 * Math.sin(-1.1)); c.lineTo(x - 4 + 7 * Math.cos(1.1), y + 7 * Math.sin(1.1)); c.moveTo(x - 6, y); c.lineTo(x + 5, y); c.stroke(); },
    monk: function (c, x, y) { c.beginPath(); c.moveTo(x, y - 7); c.lineTo(x, y + 6); c.moveTo(x - 4, y - 2); c.lineTo(x + 4, y - 2); c.stroke(); },
    pike: function (c, x, y) { c.beginPath(); c.moveTo(x, y + 7); c.lineTo(x, y - 3); c.stroke(); c.beginPath(); c.moveTo(x - 2.5, y - 3); c.lineTo(x, y - 8); c.lineTo(x + 2.5, y - 3); c.closePath(); c.fill(); }
  };
  function chipSprite() {                           // compact roster chip, drawn once per roster change: an icon and a count per unit type
    var r = S.eco.r, key = JSON.stringify(r) + S.civ; if (S.chipKey === key) return S.chip;
    S.chipKey = key; var types = ROSTER_ORDER.filter(function (k) { return r[k] > 0; }).concat(Object.keys(r).filter(function (k) { return ROSTER_ORDER.indexOf(k) < 0 && r[k] > 0; }));
    if (!types.length) { S.chip = null; return null; }
    var seg = 36, w = types.length * seg + 6, h = 20, cv = doc.createElement('canvas'); cv.width = w * 2; cv.height = h * 2;
    var c = cv.getContext('2d'); c.scale(2, 2);
    c.fillStyle = 'rgba(10,14,9,.88)'; c.strokeStyle = '#c9a253'; c.lineWidth = 1; c.beginPath();
    if (c.roundRect) c.roundRect(0.5, 0.5, w - 1, h - 1, 9); else c.rect(0.5, 0.5, w - 1, h - 1);
    c.fill(); c.stroke();
    c.strokeStyle = '#ecd29a'; c.fillStyle = '#ecd29a'; c.lineWidth = 1.5; c.lineCap = 'round'; c.font = '700 12px Palatino,Georgia,serif'; c.textBaseline = 'middle';
    for (var i = 0; i < types.length; i++) {
      var x = 14 + i * seg, t = types[i];
      if (ICON[t]) ICON[t](c, x, h / 2); else c.fillText(unitName(t).charAt(0), x - 4, h / 2 + 1);
      c.fillText(String(r[t]), x + 9, h / 2 + 1);
    }
    return (S.chip = cv);
  }
  function coinSprite(big) {
    var cv = doc.createElement('canvas'); cv.width = 40; cv.height = 40; var c = cv.getContext('2d'); c.scale(2, 2);
    function coin(x, y, r) {
      var g = c.createRadialGradient(x - r * 0.3, y - r * 0.3, r * 0.1, x, y, r); g.addColorStop(0, '#fff0a0'); g.addColorStop(1, '#d19a14');
      c.fillStyle = g; c.strokeStyle = '#3a2704'; c.lineWidth = 1.2; c.beginPath(); c.arc(x, y, r, 0, 6.2832); c.fill(); c.stroke();
      c.strokeStyle = 'rgba(120,80,0,.7)'; c.lineWidth = 0.8; c.beginPath(); c.arc(x, y, r * 0.58, 0, 6.2832); c.stroke();
    }
    c.fillStyle = 'rgba(0,0,0,.3)'; c.beginPath(); c.ellipse(10, 15, 8, 2.6, 0, 0, 6.2832); c.fill();
    if (big) { coin(6.5, 11, 4.6); coin(13.5, 11.5, 4.6); coin(10, 7, 5); } else coin(10, 9.5, 5.4);
    return cv;
  }
  function campSprite() {
    var cv = doc.createElement('canvas'); cv.width = 52; cv.height = 60; var c = cv.getContext('2d'); c.scale(2, 2);
    c.fillStyle = 'rgba(0,0,0,.3)'; c.beginPath(); c.ellipse(13, 26, 11, 3, 0, 0, 6.2832); c.fill();
    c.lineJoin = 'round'; c.fillStyle = '#d8c79a'; c.strokeStyle = '#1b1408'; c.lineWidth = 1.3;
    c.beginPath(); c.moveTo(2, 25); c.lineTo(13, 9); c.lineTo(24, 25); c.closePath(); c.fill(); c.stroke();
    c.fillStyle = '#3b2a14'; c.beginPath(); c.moveTo(10, 25); c.lineTo(13, 17); c.lineTo(16, 25); c.closePath(); c.fill();
    c.strokeStyle = '#1b1408'; c.lineWidth = 1.4; c.beginPath(); c.moveTo(13, 9); c.lineTo(13, 2); c.stroke();
    c.fillStyle = '#b8322a'; c.beginPath(); c.moveTo(13, 2); c.lineTo(22, 4.5); c.lineTo(13, 7); c.closePath(); c.fill(); c.lineWidth = 1; c.stroke();
    return cv;
  }
  /* ---- HUD (treasury, top bar) and the non-blocking Hire prompt ---- */
  function syncHud() { if (el.goldN && S.eco) el.goldN.textContent = String(S.eco.g); }
  function mercRows() {
    if (!el.merc || !S.merc || !S.eco) return;
    var offs = offersOf(S.merc); el.mRows.innerHTML = '';
    offs.forEach(function (o, i) {
      var b = doc.createElement('button'); b.className = 'owMRow' + (S.eco.g < o.price ? ' poor' : ''); b.setAttribute('data-i', i);
      var s1 = doc.createElement('span'); s1.textContent = o.n + ' × ' + unitName(o.type);
      var s2 = doc.createElement('em'); s2.textContent = String(o.price);
      b.appendChild(s1); b.appendChild(s2); b.addEventListener('click', function () { hire(i); }); el.mRows.appendChild(b);
    });
  }
  function mercShow() { if (el.merc) el.merc.style.display = S.merc && S.open && !S.sailing ? '' : 'none'; }

  /* ---- simulation: one step of dt seconds (march, steer, discover, follow) ---- */
  function steerStep(dt) {
    var a = S.army, p = S.steerP; if (!p) return false;
    var tx = S.cx + (p[0] - S.vw / 2) / S.sc, ty = S.cy + (p[1] - S.vh / 2) / S.sc, dx = tx - a.x, dy = ty - a.y, d = Math.hypot(dx, dy);
    if (d < 0.25) return false;
    var mv = Math.min(d, TUNE.walkSpeed * dt), base = Math.atan2(dy, dx), tries = [0, 0.5, -0.5, 1.0, -1.0, 1.5, -1.5];
    for (var i = 0; i < tries.length; i++) {
      var an = base + tries[i], nx = a.x + Math.cos(an) * mv, ny = a.y + Math.sin(an) * mv;
      if (walkAt(nx, ny) && walkAt((a.x + nx) / 2, (a.y + ny) / 2)) { a.x = nx; a.y = ny; return true; }
    }
    return false;
  }
  function step(dt) {
    var a = S.army, moved = false, arrived = false;
    if (S.steer) moved = steerStep(dt);
    else if (S.path) {
      if (S.path.hold > 0) { S.path.hold = Math.max(0, S.path.hold - dt); if (!S.path.hold) dirty(); return; }   // the readable beat before a crossing
      var rem = dt;
      while (rem > 1e-9 && S.path) {
        var p = S.path.pts[S.path.i], sp = TUNE.walkSpeed * (p.s ? TUNE.sailMul : 1), dx = p.x - a.x, dy = p.y - a.y, d = Math.hypot(dx, dy), can = sp * rem;
        S.sailing = !!p.s;
        if (d <= can) { a.x = p.x; a.y = p.y; rem -= d / sp; if (++S.path.i >= S.path.pts.length) { S.path = null; S.sailing = false; arrived = true; if (S.enterOn) { S.enterReady = S.enterOn; S.enterOn = null; } } }
        else { a.x += dx / d * can; a.y += dy / d * can; rem = 0; }
        moved = true;
      }
    }
    if (!moved) return;
    if (!S.sailing && walkAt(a.x, a.y)) S.lastLand = { x: a.x, y: a.y };
    discoverNear(TUNE.sight, false); econStep(false); buildFog(); syncEnter();
    if (S.follow) { S.cx = a.x; S.cy = a.y; clampView(); }
    if (arrived || performance.now() - S.saveAt > TUNE.saveMs) saveState();
  }
  function advance(sec) {              // run the simulation without the frame loop (tests, and a future app-closed catch-up)
    var n = Math.ceil(sec / 0.05), dt = sec / Math.max(1, n); for (var i = 0; i < n && !S.enterReady; i++) step(dt);
    saveState(); dirty(); runEnter(); return state();
  }
  function moving() { return !!(S.path || (S.steer && S.steerP)); }

  /* ---- view ---- */
  function clampView() {
    var W = S.w.W, H = S.w.H, vw = S.vw, vh = S.vh;
    S.minSc = Math.min(vw / W, vh / H);
    S.sc = Math.max(S.minSc, Math.min(MAXSC, S.sc));
    var hw = vw / 2 / S.sc, hh = vh / 2 / S.sc;
    S.cx = W * S.sc <= vw ? W / 2 : Math.max(hw, Math.min(W - hw, S.cx));
    S.cy = H * S.sc <= vh ? H / 2 : Math.max(hh, Math.min(H - hh, S.cy));
  }
  /* the known area: what the player may pan over. Roam Map: sampled from the discovery gate; standalone: the discovered settlements. The army is always inside. */
  var PANM = 12;                         // margin round the known area, in cells (48 km)
  function knownBox() {
    var w = S.w, A = S.army, key, K = S.known, x, y, b = null;
    if (S.gate) key = 'g' + (S.knownV || 0); else key = 'd' + Object.keys(S.disc).length;
    if (!K || K.key !== key) {
      function add(px, py) { if (!b) b = [px, py, px, py]; else { if (px < b[0]) b[0] = px; if (py < b[1]) b[1] = py; if (px > b[2]) b[2] = px; if (py > b[3]) b[3] = py; } }
      if (S.gate) { for (y = 0; y < w.H; y += 4) for (x = 0; x < w.W; x += 4) { if (S.gate(x + 0.5, y + 0.5)) add(x, y); } if (b) { b[2] += 4; b[3] += 4; } }
      else for (var id in S.disc) { var n = S.ids[id]; if (n) add(n.x, n.y); }
      K = S.known = { key: key, b: b };
    }
    var r = K.b ? K.b.slice() : null;
    if (A) { if (!r) r = [A.x, A.y, A.x, A.y]; else { r[0] = Math.min(r[0], A.x); r[1] = Math.min(r[1], A.y); r[2] = Math.max(r[2], A.x); r[3] = Math.max(r[3], A.y); } }
    return r;
  }
  function clampKnown() {              // the user's pan / zoom keeps the view centre inside the known area plus a margin
    if (!S.w || !S.gate) return;       // only the roam Map has a discovered area to keep to (the standalone world map pans over the whole world)
    var b = knownBox(); if (!b) return;
    S.cx = Math.max(b[0] - PANM, Math.min(b[2] + PANM, S.cx)); S.cy = Math.max(b[1] - PANM, Math.min(b[3] + PANM, S.cy));
  }
  function fitKnown() {                // Whole map in the roam Map: the whole discovered world fills the screen
    var b = knownBox(); if (!b) return false;
    var bw = b[2] - b[0] + 2 * PANM, bh = b[3] - b[1] + 2 * PANM;
    S.sc = Math.max(S.minSc, Math.min(MAXSC, Math.min(S.vw / bw, S.vh / bh))); S.cx = (b[0] + b[2]) / 2; S.cy = (b[1] + b[3]) / 2; return true;
  }
  function setView(cx, cy, sc) { if (!S.w) return; if (S.follow) { S.follow = false; syncFollowBtn(); } S.cx = cx; S.cy = cy; if (sc) S.sc = sc; clampView(); dirty(); return state(); }
  function zoomAt(f, ax, ay, free) {       // free: a gesture (pinch / wheel / double tap) zooms about the finger and lets go of the army
    S.inertia = null;
    if (free && S.follow) { S.follow = false; syncFollowBtn(); }
    if (S.follow && S.army) { ax = S.vw / 2; ay = S.vh / 2; }
    var wx = S.cx + (ax - S.vw / 2) / S.sc, wy = S.cy + (ay - S.vh / 2) / S.sc;
    S.sc = Math.max(S.minSc, Math.min(MAXSC, S.sc * f));
    S.cx = wx - (ax - S.vw / 2) / S.sc; S.cy = wy - (ay - S.vh / 2) / S.sc;
    if (S.follow && S.army) { S.cx = S.army.x; S.cy = S.army.y; S.followSc = S.sc; }
    clampView(); if (free) clampKnown(); dirty();
  }
  function resize() {
    if (!S.open || !el.cv) return;
    var r = el.ov.getBoundingClientRect();
    S.vw = Math.max(50, r.width); S.vh = Math.max(50, r.height); S.dpr = Math.min(2, root.devicePixelRatio || 1);
    el.cv.width = Math.round(S.vw * S.dpr); el.cv.height = Math.round(S.vh * S.dpr);
    if (S.w) { clampView(); dirty(); }
  }

  /* ---- settlements ---- */
  var RANK = ['', 'Great city', 'City', 'Town', 'Market town'];
  function visible(n, sc) {
    if (n.t === 1 || (S.near && S.near.indexOf(n.id) >= 0)) return true;   // places close to the army always show, so the walk view never needs the map
    if (n.t === 2) return sc >= 0.9;
    if (n.t === 3) return sc >= (n.cur ? 1.4 : 2.2);
    return sc >= (n.cur ? 2.6 : 4.5);
  }
  var RAD = [0, 5.4, 4.5, 3.6, 2.8];

  function draw() {
    S.raf = 0; if (!S.open || !S.ready) return;
    var t0 = performance.now(), dt = S.last ? Math.min(0.1, (t0 - S.last) / 1000) : 0; S.last = t0;
    if (S.army && dt > 0 && moving()) step(dt);
    if (S.enterReady) { runEnter(); return; }
    var c = S.ctx, sc = S.sc, vw = S.vw, vh = S.vh, W = S.w.W, H = S.w.H;
    c.setTransform(S.dpr, 0, 0, S.dpr, 0, 0);
    c.fillStyle = 'rgb(29,36,39)'; c.fillRect(0, 0, vw, vh);   // fog of war beyond the map to the east
    { var mid = (W / 2 - (S.cx - vw / 2 / sc)) * sc; if (mid > 0) { c.fillStyle = 'rgb(29,52,68)'; c.fillRect(0, 0, Math.min(vw, mid), vh); } }   // open Atlantic to the west, the same tone as the dimmed sea inside the map
    var lod = sc < 1.5 ? 0 : 1, k = lod ? 3 : 1, img = S.lods[lod];
    var x0 = S.cx - vw / 2 / sc, y0 = S.cy - vh / 2 / sc;                     // top-left of the screen in cell units
    var sx = Math.max(0, x0), sy = Math.max(0, y0), ex = Math.min(W, x0 + vw / sc), ey = Math.min(H, y0 + vh / sc);
    if (ex > sx && ey > sy) {
      c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high';
      c.drawImage(img, sx * k, sy * k, (ex - sx) * k, (ey - sy) * k, (sx - x0) * sc, (sy - y0) * sc, (ex - sx) * sc, (ey - sy) * sc);
    }
    S.lod = lod;
    if (S.fog && ex > sx && ey > sy) { c.imageSmoothingEnabled = true; c.drawImage(S.fog, sx, sy, ex - sx, ey - sy, (sx - x0) * sc, (sy - y0) * sc, (ex - sx) * sc, (ey - sy) * sc); }
    // settlements
    if (S.army) { S.near = []; for (var ni = 0; ni < S.w.nodes.length; ni++) { var nn = S.w.nodes[ni]; if (S.disc[nn.id] && Math.abs(nn.x + 0.5 - S.army.x) < 10 && Math.abs(nn.y + 0.5 - S.army.y) < 10) S.near.push(nn.id); } }
    var nodes = S.w.nodes, drawn = [], boxes = [], sel = S.sel;
    if (S.army) { var lax = (S.army.x - x0) * sc, lay = (S.army.y - y0) * sc; boxes.push([lax - 26, lay - 52, lax + 26, lay + 40]); }   // the army flag and its roster chip keep their room: no label is drawn over them
    S.lbl = boxes;   // the label boxes already placed this frame: the places' labels (livingroad.js) avoid them through E.labelRoom
    c.font = '600 11px Palatino,Georgia,serif'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    var order = [];
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i]; if (!S.disc[n.id] || !visible(n, sc) || (S.gate && !S.gate(n.x + 0.5, n.y + 0.5))) continue;
      var X = (n.x + 0.5 - x0) * sc, Y = (n.y + 0.5 - y0) * sc;
      if (X < -20 || Y < -20 || X > vw + 20 || Y > vh + 20) continue;
      order.push([n, X, Y]);
    }
    order.sort(function (a, b) { return b[0].t - a[0].t; });                    // small first, big on top
    for (i = 0; i < order.length; i++) {
      n = order[i][0]; X = order[i][1]; Y = order[i][2];
      var r = RAD[n.t] * (sc > 6 ? 1.25 : 1);
      c.lineWidth = 1.4; c.strokeStyle = '#1b1408'; c.fillStyle = n.cur ? '#f1cf7a' : '#efe6cf';
      c.beginPath();
      if (n.port) { r += 0.8; c.moveTo(X, Y - r * 1.2); c.lineTo(X + r * 1.2, Y); c.lineTo(X, Y + r * 1.2); c.lineTo(X - r * 1.2, Y); c.closePath(); }
      else c.arc(X, Y, r, 0, 6.2832);
      c.fill(); c.stroke();
      if (ROAM && root.PE_DIPLO) PE_DIPLO.mapRing(c, X, Y, r, n);
      if (ROAM && root.PE_REALM) PE_REALM.mapIcon(c, X, Y, r, n, sc);                    // a red banner on a town that holds a garrison (gold when it is yours)                        // a red ring on an Enemy realm's places, green on an Ally's (roam world only)
      if (n.port) { c.fillStyle = '#245f8f'; c.beginPath(); c.arc(X, Y, Math.max(1.1, r * 0.34), 0, 6.2832); c.fill(); }
      drawn.push({ id: n.id, x: X, y: Y, r: r });
    }
    for (i = order.length - 1; i >= 0 && boxes.length < 60; i--) {          // labels, biggest first, no overlaps
      n = order[i][0]; if (!(S.near && S.near.indexOf(n.id) >= 0)) { if (n.t > 2 && sc < (n.cur ? 2.2 : 3.2)) continue; if (n.t === 2 && sc < 1.2) continue; }
      X = order[i][1]; Y = order[i][2];
      var tw = c.measureText(n.n).width, bx = X + RAD[n.t] + 4, by = Y - 7, ok = true;
      for (var q = 0; q < boxes.length; q++) { var bo = boxes[q]; if (bx < bo[2] && bx + tw > bo[0] && by < bo[3] && by + 14 > bo[1]) { ok = false; break; } }
      if (!ok) continue;
      boxes.push([bx, by, bx + tw, by + 14]);
      c.lineWidth = 3; c.strokeStyle = 'rgba(14,18,10,.8)'; c.strokeText(n.n, bx, Y); c.fillStyle = '#f4ecd6'; c.fillText(n.n, bx, Y);
    }
    drawPlaces(c, x0, y0, sc, vw, vh);
    if (sel) {
      var sn = S.ids[sel]; if (sn) {
        X = (sn.x + 0.5 - x0) * sc; Y = (sn.y + 0.5 - y0) * sc;
        c.lineWidth = 2.2; c.strokeStyle = '#ffd24a'; c.beginPath(); c.arc(X, Y, RAD[sn.t] + 6, 0, 6.2832); c.stroke();
      }
    }
    // march line, pulses, army banner
    var A = S.army;
    if (A && S.path) {
      var ptsN = S.path.pts.length;
      for (var pass = 0; pass < 2; pass++) {   // a dark under-stroke, then the bright dashes: readable over both sea and snow
        c.setLineDash([7, 6]); c.lineCap = 'round'; c.lineWidth = pass ? 3.2 : 6; c.strokeStyle = pass ? 'rgba(255,240,180,.98)' : 'rgba(20,14,6,.55)';
        c.beginPath(); c.moveTo((A.x - x0) * sc, (A.y - y0) * sc);
        for (i = S.path.i; i < ptsN; i++) c.lineTo((S.path.pts[i].x - x0) * sc, (S.path.pts[i].y - y0) * sc);
        c.stroke();
      }
      c.setLineDash([]);
      var E = S.path.pts[ptsN - 1], EX = (E.x - x0) * sc, EY = (E.y - y0) * sc;   // the destination: a ring with a dot
      c.lineWidth = 3; c.strokeStyle = 'rgba(20,14,6,.6)'; c.beginPath(); c.arc(EX, EY, 9, 0, 6.2832); c.stroke();
      c.lineWidth = 2; c.strokeStyle = '#ffe9a0'; c.beginPath(); c.arc(EX, EY, 9, 0, 6.2832); c.stroke();
      c.fillStyle = '#ffe9a0'; c.beginPath(); c.arc(EX, EY, 2.6, 0, 6.2832); c.fill();
    }
    if (S.pend && A) {                 // a far march waiting for its confirmation: a straight line and a ring on the spot
      var PX = (S.pend.x - x0) * sc, PY = (S.pend.y - y0) * sc;
      for (pass = 0; pass < 2; pass++) { c.setLineDash([4, 7]); c.lineCap = 'round'; c.lineWidth = pass ? 2.4 : 5; c.strokeStyle = pass ? 'rgba(255,240,180,.9)' : 'rgba(20,14,6,.5)'; c.beginPath(); c.moveTo((A.x - x0) * sc, (A.y - y0) * sc); c.lineTo(PX, PY); c.stroke(); }
      c.setLineDash([]); c.lineWidth = 3; c.strokeStyle = 'rgba(20,14,6,.6)'; c.beginPath(); c.arc(PX, PY, 10, 0, 6.2832); c.stroke();
      c.lineWidth = 2; c.strokeStyle = '#ffe9a0'; c.beginPath(); c.arc(PX, PY, 10, 0, 6.2832); c.stroke(); c.beginPath(); c.moveTo(PX - 14, PY); c.lineTo(PX + 14, PY); c.moveTo(PX, PY - 14); c.lineTo(PX, PY + 14); c.stroke();
    }
    var nowT = performance.now(), live = [];
    for (i = 0; i < S.pulses.length; i++) {
      var pu = S.pulses[i], age = (nowT - pu.t0) / 1100; if (age >= 1) continue; live.push(pu);
      c.lineWidth = 3; c.strokeStyle = 'rgba(255,224,120,' + (0.9 * (1 - age)).toFixed(2) + ')'; c.beginPath();
      c.arc((pu.x - x0) * sc, (pu.y - y0) * sc, 8 + age * 38, 0, 6.2832); c.stroke();
    }
    S.pulses = live;
    if (A && S.spr) { var AX = (A.x - x0) * sc, AY = (A.y - y0) * sc; if (AX > -50 && AY > -60 && AX < vw + 50 && AY < vh + 50) {
      c.lineWidth = 3; c.strokeStyle = 'rgba(20,14,6,.55)'; c.beginPath(); c.arc(AX, AY, 13, 0, 6.2832); c.stroke();   // a ring on the ground so the marker never gets lost on busy terrain
      c.lineWidth = 1.6; c.strokeStyle = CIVCOL[S.civ] || '#2f6fd0'; c.beginPath(); c.arc(AX, AY, 13, 0, 6.2832); c.stroke();
      c.drawImage(S.spr[S.sailing ? 1 : 0], AX - 20, AY - 50, 44, 58);
      if (S.eco) { var ch = chipSprite(); if (ch) c.drawImage(ch, AX - ch.width / 4, AY + 16, ch.width / 2, ch.height / 2); } } }
    drawFloats(c, x0, y0, sc);
    S.drawn = drawn; S.frames++; S.lastMs = performance.now() - t0;
    if (moving() || S.pulses.length || S.floats.length) S.raf = root.requestAnimationFrame(draw); else S.last = 0;
  }
  function dirty() { S.dirty = true; if (!S.raf && S.open && S.ready) S.raf = root.requestAnimationFrame(draw); }

  /* ---- info card ---- */
  function showCard(n) {
    S.sel = n ? n.id : null; if (n && S.pend) { S.pend = null; syncPend(); }
    if (!n) { el.card.hidden = true; syncEnter(); dirty(); return; }
    var regs = S.w.manifest.regions, rn = '';
    for (var i = 0; i < regs.length; i++) if (regs[i].id === n.k) rn = regs[i].name;
    var prov = n.t > 1 && S.w.admin1 && S.w.admin1[n.a] && S.w.admin1[n.a] !== n.n ? S.w.admin1[n.a] : '';   // great cities show the region only (no borough names)
    el.cName.textContent = n.n;
    el.cSub.textContent = T(RANK[n.t] || 'Town') + (rn ? ' · ' + rn : '') + (prov ? ' · ' + prov : '');
    el.cPort.textContent = n.port ? T(n.port === 2 ? 'River port: ships can dock here.' : 'Seaport: ships can dock here.') : '';
    el.cPort.style.display = n.port ? '' : 'none';
    if (ROAM && root.PE_REALM) { var rl = el.card.querySelector('#owRealm'); if (!rl) { rl = doc.createElement('span'); rl.id = 'owRealm'; rl.style.color = '#f0b0a8'; el.cPort.parentNode.insertBefore(rl, el.cPort.nextSibling); } rl.textContent = PE_REALM.cardLine(n.id); rl.style.display = rl.textContent ? '' : 'none'; }   // the realm, garrison and tribute of an enemy town (realm.js)
    el.card.hidden = false; syncEnter(); dirty();
  }
  /* A settlement is picked by its own drawn dot plus a finger's pad. The old flat 26 px radius
     was about a sixth of the whole-map canvas, so a tap on empty ground near a town opened its
     card instead of ordering the march the player aimed at (owner: "my army doesn't even go there"). */
  function hit(px, py) {
    var best = null, bd = Infinity;
    for (var i = 0; i < S.drawn.length; i++) {
      var d = S.drawn[i], dx = d.x - px, dy = d.y - py, dd = dx * dx + dy * dy, rr = Math.max(8, (d.r || 0) + 6);
      if (dd <= rr * rr && dd < bd) { bd = dd; best = d; }
    }
    return best ? S.ids[best.id] : null;
  }

  /* ---- pointers ---- */
  function pos(e) { var r = el.cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  function pdist() { var ks = Object.keys(S.pointers); if (ks.length < 2) return 0; var a = S.pointers[ks[0]], b = S.pointers[ks[1]]; return Math.hypot(a[0] - b[0], a[1] - b[1]); }
  function pmid() { var ks = Object.keys(S.pointers), a = S.pointers[ks[0]], b = S.pointers[ks[1]]; return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; }
  /* Controls (owner, 2026-11-21): a DRAG pans the view over the map (with inertia, inside the known area) and never moves the army; pinch / wheel / double tap zoom;
     a TAP (under 8 px and 400 ms) marches there, and a march farther than 20 km asks once (tap the same spot again, or press Go). */
  var TAPPX = 8, TAPMS = 400, DBLMS = 280, FARCELLS = 5, PENDMS = 12000;
  function now() { return root.performance ? root.performance.now() : Date.now(); }
  function panBy(dx, dy) {
    if (S.follow) { S.follow = false; syncFollowBtn(); }
    S.steer = false; S.steerP = null; S.cx -= dx / S.sc; S.cy -= dy / S.sc; clampView(); clampKnown(); dirty();
  }
  function inertiaTick() {
    var I = S.inertia; if (!I || !S.open) { S.inertia = null; return; }
    var t = now(), dt = Math.min(50, Math.max(1, t - I.t)), x0 = S.cx, y0 = S.cy; I.t = t;
    S.cx -= I.vx * dt / S.sc; S.cy -= I.vy * dt / S.sc; clampView(); clampKnown();
    if (S.cx === x0) I.vx = 0; if (S.cy === y0) I.vy = 0;
    var f = Math.exp(-dt / 320); I.vx *= f; I.vy *= f; dirty();
    if (Math.hypot(I.vx, I.vy) < 0.02) { S.inertia = null; return; }
    root.requestAnimationFrame(inertiaTick);
  }
  function syncPend() {
    if (el.goM) el.goM.style.display = S.pend && !S.sailing ? '' : 'none';
    clearTimeout(S.pendT); if (S.pend) S.pendT = setTimeout(function () { S.pend = null; syncPend(); dirty(); }, PENDMS);
    dirty();
  }
  function confirmMarch() { var p = S.pend; if (!p) return; S.pend = null; syncPend(); orderTo(Math.floor(p.x), Math.floor(p.y)); }
  /* How long ago a finger touched, in ms, from the event stamps. A browser that stamps a pointer
     event against the epoch instead of performance.now() would make every subtraction enormous,
     so a negative or absurd reading falls back to the wall clock this page kept at the touch. */
  function since(stamp, tp) {
    var d = stamp - tp.t, dn = now() - tp.tn;
    return d >= 0 && d < 1e5 ? d : dn;
  }
  function onDown(e) {
    if (!S.ready) return;
    S.inertia = null;
    try { el.cv.setPointerCapture(e.pointerId); } catch (_) {}
    var p = pos(e); S.pointers[e.pointerId] = p;
    var n = Object.keys(S.pointers).length, t = now();
    /* The tap's own clock: the pointer event stamps its creation in the browser, not the moment
       the main thread gets round to it. A busy frame (the Map still drawing in) used to stretch a
       100 ms tap past TAPMS, so the tap read as a long press and the order was dropped. */
    S.tap = n === 1 ? { x: p[0], y: p[1], moved: false, t: e.timeStamp, tn: t } : null;
    /* A press that starts soon after the last tap is the start of a double tap: hold the first tap's
       march now, so its timer cannot fire while this finger is still down, and zoom on its release
       (onUp). A slower press is a new single tap and marches as before. */
    S.dbl = S.tap && S.lastTap && since(e.timeStamp, S.lastTap) < DBLMS && Math.hypot(p[0] - S.lastTap.x, p[1] - S.lastTap.y) < 30
      ? { x: p[0], y: p[1] } : null;
    if (S.dbl) { S.lastTap = null; clearTimeout(S.tapT); S.tapT = 0; S.tapP = null; }
    S.vel = { x: 0, y: 0, t: t };
    S.pd = pdist(); e.preventDefault();
  }
  function onMove(e) {
    var old = S.pointers[e.pointerId]; if (!old || !S.ready) return;
    var p = pos(e), ks = Object.keys(S.pointers);
    if (ks.length === 1) {
      if (S.tap && !S.tap.moved && Math.hypot(p[0] - S.tap.x, p[1] - S.tap.y) > TAPPX) S.tap.moved = true;
      if (!S.tap || S.tap.moved) {
        var t = now(), dt = Math.max(1, t - S.vel.t);
        S.vel.x = 0.6 * S.vel.x + 0.4 * (p[0] - old[0]) / dt; S.vel.y = 0.6 * S.vel.y + 0.4 * (p[1] - old[1]) / dt; S.vel.t = t;
        panBy(p[0] - old[0], p[1] - old[1]);
      }
      S.pointers[e.pointerId] = p;
    } else if (ks.length >= 2) {
      var m0 = pmid(), d0 = pdist(); S.pointers[e.pointerId] = p; var m1 = pmid(), d1 = pdist();
      panBy(m1[0] - m0[0], m1[1] - m0[1]);
      if (d0 > 0 && d1 > 0) zoomAt(d1 / d0, m1[0], m1[1], true); else { clampView(); dirty(); }
      if (S.tap) S.tap.moved = true;
    }
    e.preventDefault();
  }
  function nearestLand(cx, cy) {       // the tap's own cell, or the nearest walkable cell within TUNE.tapSnap of it
    if (S.w.isWalk(cx, cy)) return [cx, cy];
    for (var d = 1; d <= TUNE.tapSnap; d++) {
      var best = null, bd = Infinity, x, y, i, j;
      for (j = -d; j <= d; j++) for (i = -d; i <= d; i++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== d) continue;
        x = cx + i; y = cy + j; if (!S.w.isWalk(x, y)) continue;
        var dd = i * i + j * j; if (dd < bd) { bd = dd; best = [x, y]; }
      }
      if (best) return best;
    }
    return null;
  }
  function landTap(px, py) {           // an empty-ground tap: close an open card, else march there
    if (!S.ready || !S.open) return;
    if (!el.card.hidden) { showCard(null); return; }
    var cx = Math.floor(S.cx + (px - S.vw / 2) / S.sc), cy = Math.floor(S.cy + (py - S.vh / 2) / S.sc);
    /* With the whole map on a phone one screen pixel is about two cells, so a tap aimed at a far
       shore can resolve to the water cell beside it. Take the nearest land within TUNE.tapSnap;
       open water farther out is still refused by orderTo, with the same words as before. */
    var land = nearestLand(cx, cy); if (land) { cx = land[0]; cy = land[1]; }
    /* The old rule asked a second time for any march past 20 km ("March here? tap again"), and the
       owner's report was that a far tap simply did nothing. The army now leaves on the first tap at
       any distance; the only thing that still says anything before it goes is water, in orderTo. */
    S.pend = null; syncPend(); orderTo(cx, cy);
  }
  function tapAt(px, py, stamp) {      // a settlement card first; land waits out the double-tap window, then marches
    var t = stamp == null ? now() : stamp, n = hit(px, py);
    S.lastTap = { x: px, y: py, t: t, tn: now() };
    cancelHold();                     // a new tap abandons a crossing still waiting out its comment, at once
    if (n) { clearTimeout(S.tapT); S.tapT = 0; S.tapP = null; showCard(n); return; }
    clearTimeout(S.tapT); S.tapP = [px, py];     // kept so close() can flush a tap that lands inside the window
    S.tapT = setTimeout(function () { S.tapT = 0; S.tapP = null; landTap(px, py); }, DBLMS);
  }
  function onUp(e) {
    var p = S.pointers[e.pointerId]; if (!p) return;
    delete S.pointers[e.pointerId];
    if (S.steer) { S.steer = false; S.steerP = null; saveState(); }
    var none = Object.keys(S.pointers).length === 0, tp = S.tap, db = S.dbl;
    if (e.type === 'pointerup' && tp && none) {
      if (db) {
        if (!tp.moved && since(e.timeStamp, tp) < TAPMS) { S.tap = null; S.dbl = null; zoomAt(2, db.x, db.y, true); return; }
        /* the second press became a drag or a long press: it was not a double tap, and the held order is dropped */
      }
      else if (!tp.moved && since(e.timeStamp, tp) < TAPMS) tapAt(tp.x, tp.y, e.timeStamp);
      if (tp.moved && now() - S.vel.t < 90 && Math.hypot(S.vel.x, S.vel.y) > 0.1) { var vm = Math.hypot(S.vel.x, S.vel.y), vk = vm > 3 ? 3 / vm : 1; S.inertia = { vx: S.vel.x * vk, vy: S.vel.y * vk, t: now() }; root.requestAnimationFrame(inertiaTick); }
    }
    if (none) { S.tap = null; S.dbl = null; }
  }
  function onWheel(e) {
    if (!S.ready) return; var p = pos(e);
    zoomAt(Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0016)), p[0], p[1], true); e.preventDefault();
  }

  /* ---- DOM ---- */
  var CSS = '#owOv{position:fixed;inset:0;z-index:42;display:none;background:#0e120c;color:#efe8d6;font-family:Palatino,"Palatino Linotype",Georgia,serif;-webkit-user-select:none;user-select:none;overflow:hidden}' +
    '#owOv canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none;display:block}' +
    '#owBar{position:absolute;left:0;right:0;top:0;display:flex;align-items:center;gap:10px;padding:calc(8px + env(safe-area-inset-top)) calc(12px + env(safe-area-inset-right)) 8px calc(12px + env(safe-area-inset-left));pointer-events:none}' +
    '#owOv button{font:700 14px Palatino,Georgia,serif;color:#ecd29a;background:rgba(10,14,9,.82);border:1px solid #c9a253;border-radius:10px;padding:8px 14px;cursor:pointer;pointer-events:auto;touch-action:manipulation}' +
    '#owTitle{font-size:16px;letter-spacing:.08em;text-shadow:0 1px 3px #000;color:#ecd29a}' +
    '#owCentre{margin-left:auto}#owFollow,#owCentre{font-size:13px;padding:7px 12px}#owOv #owGoM{position:absolute;left:50%;transform:translateX(-50%);bottom:calc(58px + env(safe-area-inset-bottom));z-index:3;font-size:15px;padding:9px 26px;background:#7a5a1c;color:#fff3d0}@media (max-width:600px){#owTitle{display:none}#owOv #owBar button{padding:6px 9px;font-size:12px}}' +
    '#owZoom{position:absolute;right:calc(12px + env(safe-area-inset-right));top:50%;transform:translateY(-50%);display:flex;flex-direction:column;gap:8px;z-index:3}' +
    '#owZoom button{width:42px;height:42px;padding:0;font-size:22px;line-height:1}' +
    '#owCard{position:absolute;left:50%;transform:translateX(-50%);bottom:calc(52px + env(safe-area-inset-bottom));width:min(340px,calc(100% - 150px));background:rgba(10,14,9,.9);border:1px solid #c9a253;border-radius:12px;padding:10px 14px 12px;box-shadow:0 6px 18px rgba(0,0,0,.5)}' +
    '#owCard[hidden]{display:none}#owCard b{display:block;font-size:19px;letter-spacing:.04em;color:#ecd29a}#owCard span{display:block;margin-top:3px;font-size:13px;color:#d9d1bd}' +
    '#owCard #owPort{font-style:italic;color:#9cc9e8}' +
    '#owBtns{display:flex;gap:8px;margin-top:9px}#owBtns button{flex:1;padding:8px 6px;font-size:14px}#owSend,#owEnter{background:#7a5a1c !important;color:#fff3d0 !important}#owOv #owEnterP{position:absolute;left:50%;transform:translateX(-50%);bottom:calc(46px + env(safe-area-inset-bottom));background:rgba(122,90,28,.94);color:#fff3d0;font-size:16px;padding:10px 20px;border-radius:22px;box-shadow:0 4px 14px rgba(0,0,0,.5)}#owCard~#owEnterP{z-index:2}' +
    '#owToast{position:absolute;left:50%;top:calc(58px + env(safe-area-inset-top));transform:translateX(-50%);max-width:calc(100% - 40px);text-align:center;background:rgba(10,14,9,.92);border:1px solid #c9a253;border-radius:18px;padding:7px 16px;font-size:14px;color:#ffe9a8;opacity:0;transition:opacity .25s;pointer-events:none}#owToast.on{opacity:1}' +
    '#owHint{position:absolute;left:0;right:0;bottom:0;text-align:center;font-size:10px;line-height:1.35;color:rgba(239,232,214,.9);background:rgba(10,14,9,.86);border-top:1px solid rgba(201,162,83,.35);padding:5px 10px calc(5px + env(safe-area-inset-bottom));pointer-events:none}' +
    '#owGold{display:flex;align-items:center;gap:6px;background:rgba(10,14,9,.82);border:1px solid #c9a253;border-radius:16px;padding:4px 12px 4px 8px;font-size:15px;font-weight:700;color:#ffe08a;pointer-events:none}#owGold i{width:15px;height:15px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#fff0a0,#d19a14);border:1.5px solid #3a2704;box-sizing:border-box}' +
    '#owMerc{position:absolute;left:calc(12px + env(safe-area-inset-left));bottom:calc(34px + env(safe-area-inset-bottom));width:min(250px,calc(100% - 90px));background:rgba(10,14,9,.9);border:1px solid #c9a253;border-radius:12px;padding:8px 10px 10px;box-shadow:0 6px 18px rgba(0,0,0,.5);z-index:1}' +
    '#owMerc .owMH{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px}#owMerc .owMH b{font-size:15px;color:#ecd29a;letter-spacing:.03em}#owOv #owMX{padding:0 8px;font-size:18px;line-height:24px;border-radius:8px}' +
    '#owOv .owMRow{display:flex;width:100%;justify-content:space-between;align-items:center;gap:8px;margin-top:5px;padding:7px 10px;font-size:13px;background:#7a5a1c;color:#fff3d0}#owOv .owMRow em{font-style:normal;color:#ffe08a;white-space:nowrap}#owOv .owMRow em::after{content:"";display:inline-block;width:10px;height:10px;margin-left:5px;border-radius:50%;background:#e8b422;border:1px solid #3a2704;vertical-align:-1px}#owOv .owMRow.poor{opacity:.55}' +
    '#owLoad{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:16px;letter-spacing:.08em;color:#ecd29a;background:#0e120c}';

  function buildDom() {
    if (el.ov) return;
    var st = doc.createElement('style'); st.textContent = CSS; doc.head.appendChild(st);
    var ov = doc.createElement('div'); ov.id = 'owOv';
    ov.innerHTML = '<canvas id="owCv"></canvas><div id="owBar"><button id="owBack"></button><div id="owTitle"></div><div id="owGold" title="Gold"><i></i><b id="owGoldN">0</b></div><button id="owCentre"></button><button id="owFollow"></button></div>' +
      '<div id="owZoom"><button id="owIn" aria-label="Zoom in">+</button><button id="owOut" aria-label="Zoom out">−</button></div>' +
      '<button id="owGoM" style="display:none"></button><div id="owCard" hidden><b id="owName"></b><span id="owSub"></span><span id="owPort"></span><div id="owBtns"><button id="owGo"></button><button id="owSend"></button><button id="owEnter" style="display:none"></button></div></div><button id="owEnterP" style="display:none"></button><div id="owMerc" style="display:none"><div class="owMH"><b id="owMT"></b><button id="owMX" aria-label="Close">×</button></div><div id="owMRows"></div></div><div id="owToast"></div><div id="owHint"></div><div id="owLoad"></div>';
    doc.body.appendChild(ov);
    el = { ov: ov, cv: ov.querySelector('#owCv'), card: ov.querySelector('#owCard'), cName: ov.querySelector('#owName'), cSub: ov.querySelector('#owSub'),
           cPort: ov.querySelector('#owPort'), load: ov.querySelector('#owLoad'), hint: ov.querySelector('#owHint'),
           toast: ov.querySelector('#owToast'), follow: ov.querySelector('#owFollow'), centre: ov.querySelector('#owCentre'), goM: ov.querySelector('#owGoM'), enter: ov.querySelector('#owEnter'), prompt: ov.querySelector('#owEnterP'), go: ov.querySelector('#owGo'), send: ov.querySelector('#owSend'), goldN: ov.querySelector('#owGoldN'), merc: ov.querySelector('#owMerc'), mRows: ov.querySelector('#owMRows') };
    S.ctx = el.cv.getContext('2d');
    ov.querySelector('#owBack').textContent = T('Back'); ov.querySelector('#owTitle').textContent = T('World');
    el.enter.textContent = T('Enter'); ov.querySelector('#owMT').textContent = T('Hire mercenaries'); ov.querySelector('#owGold').title = T('Gold');
    ov.querySelector('#owMX').addEventListener('click', function () { S.mercOff = S.merc; S.merc = null; mercShow(); });
    el.enter.addEventListener('click', function () { if (S.sel) enter(S.sel); });
    el.prompt.addEventListener('click', function () { if (S.promptId) enter(S.promptId); });
    el.go.textContent = T('Go'); el.send.textContent = T('Send army');
    el.go.addEventListener('click', function () { if (S.sel) goTo(S.sel); });
    el.send.addEventListener('click', function () { if (S.sel) sendArmy(S.sel); });
    el.follow.addEventListener('click', function () { setFollow(false); });
    el.centre.addEventListener('click', function () { setFollow(true); });
    el.goM.textContent = T('Go'); el.goM.addEventListener('click', confirmMarch);
    syncFollowBtn();
    root.addEventListener('pagehide', saveState);
    doc.addEventListener('visibilitychange', function () { if (doc.hidden) saveState(); });
    ov.querySelector('#owBack').addEventListener('click', close);
    ov.querySelector('#owIn').addEventListener('click', function () { zoomAt(1.6, S.vw / 2, S.vh / 2); });
    ov.querySelector('#owOut').addEventListener('click', function () { zoomAt(1 / 1.6, S.vw / 2, S.vh / 2); });
    el.cv.addEventListener('pointerdown', onDown); el.cv.addEventListener('pointermove', onMove);
    el.cv.addEventListener('pointerup', onUp); el.cv.addEventListener('pointercancel', onUp);
    el.cv.addEventListener('wheel', onWheel, { passive: false });
    root.addEventListener('resize', resize); root.addEventListener('orientationchange', function () { setTimeout(resize, 200); });
    doc.addEventListener('keydown', function (e) { if (S.open && e.key === 'Escape') close(); });
  }

  var CREDITS = 'Map data: Natural Earth (public domain), Copernicus DEM, GeoNames (CC BY 4.0).';
  function syncFollowBtn() {
    if (!el.follow) return;
    el.follow.textContent = T('Whole map'); el.centre.textContent = T('Centre on group');
    el.hint.textContent = T('Drag to look around · Tap to march · Pinch to zoom') + '. ' + T(CREDITS);
  }
  async function open() {
    S.dest = null; S.tapP = null;     // a fresh session: only an order given while it is open counts for the roam glue
    buildDom(); S.open = true; el.ov.style.display = 'block'; el.load.style.display = 'flex'; el.load.textContent = T('Loading the map...');
    resize();
    try { await prepare(); } catch (e) { el.load.textContent = T('The map could not be loaded.'); return; }
    if (!S.open) return;
    el.load.style.display = 'none'; resize();
    initWorld();
    if (!S.inited) {                                          // first view: follow the army, about 120 cells (480 km) across
      S.sc = S.vw / TUNE.followZoom; S.followSc = S.sc; S.follow = true; S.inited = true;
    }
    if (S.follow) { S.cx = S.army.x; S.cy = S.army.y; }
    clampView(); syncFollowBtn(); S.last = 0; syncEnter(); syncHud(); mercShow(); dirty();
    for (var oi = 0; oi < OPENS.length; oi++) { try { OPENS[oi](); } catch (_) {} }
  }
  function close() {
    var wasOpen = S.open;
    /* A tap is held for the double-tap window: closing the Map inside that window must not lose the
       order (owner's live far-tap bug). Flush it now, while the view still says which cell it was. */
    var tp = S.tapP; S.tapP = null;
    if (wasOpen && S.tapT) { clearTimeout(S.tapT); S.tapT = 0; if (tp) landTap(tp[0], tp[1]); }
    saveState(); S.open = false; S.pointers = {}; S.dbl = null; S.steer = false; S.steerP = null; S.inertia = null; S.pend = null; clearTimeout(S.pendT); if (el.goM) el.goM.style.display = 'none'; if (el.ov) el.ov.style.display = 'none'; if (el.card) el.card.hidden = true; if (el.prompt) el.prompt.style.display = 'none'; S.sel = null; if (el.merc) el.merc.style.display = 'none';
    if (S.raf) { root.cancelAnimationFrame(S.raf); S.raf = 0; }
    if (wasOpen) for (var ci = 0; ci < CLOSES.length; ci++) { try { CLOSES[ci](); } catch (_) {} }
  }
  function state() {
    return { open: S.open, ready: S.ready, sc: S.sc, cx: S.cx, cy: S.cy, minSc: S.minSc, maxSc: MAXSC, vw: S.vw, vh: S.vh, frames: S.frames, lod: S.lod,
             selected: S.sel, drawn: S.drawn.length, lastMs: S.lastMs, prepMs: S.prepMs || null, cardShown: !!(el.card && !el.card.hidden), err: S.err,
             hold: S.path && S.path.hold ? S.path.hold : 0,
             army: S.army ? { x: S.army.x, y: S.army.y } : null, civ: S.civ, follow: S.follow, discovered: Object.keys(S.disc), moving: moving(), sailing: !!S.sailing,
             route: S.path ? S.route : null, routeInfo: S.routeInfo || null, toast: el.toast ? el.toast.textContent : '', pulses: S.pulses.length, known: S.w ? knownBox() : null, pending: !!S.pend, pend: S.pend ? { x: S.pend.x, y: S.pend.y } : null, inertia: !!S.inertia };
  }
  function screenOf(id) {
    var n = S.ids && S.ids[id]; if (!n) return null;
    return [(n.x + 0.5 - (S.cx - S.vw / 2 / S.sc)) * S.sc, (n.y + 0.5 - (S.cy - S.vh / 2 / S.sc)) * S.sc];
  }
  var ECO_API = {
    tune: ECON, gold: function () { return S.eco ? S.eco.g : 0; }, addGold: function (n) { S.eco.g += n; syncHud(); saveState(); },
    roster: function () { return S.eco ? Object.assign({}, S.eco.r) : {}; }, troops: function () { return S.eco ? rosterTotal() : 0; },
    places: function (kind) { return (S.places || []).filter(function (p) { return !kind || p.kind === kind; }); },
    visible: placeVisible, avail: function (p) { return goldAvail(p); }, seen: function (id) { return !!(S.eco && S.eco.sn[id]); },
    offers: function (id) { var p = S.places.filter(function (q) { return q.id === id; })[0]; return p ? offersOf(p) : []; },
    camp: function () { return S.merc ? S.merc.id : null; }, hire: hire, unitCost: unitCost,
    expected: function () { var e = 0, nby = Math.ceil(S.w.H / ECON.block); for (var by = 0; by < nby; by++) for (var bx = 0; bx < S.pbw; bx++) e += blockCells(bx, by).e; return e; },
    home: function () { return S.home; }, distHome: distHome, richMul: richMul, densMul: densMul, rebuild: function () { buildPlaces(); }, floats: function () { return S.floats.length; }, drawn: function () { return S.pn | 0; },
    ext: function () { return S.eco ? S.eco.x : null; }, save: saveState, toast: toast, army: function () { return S.army ? { x: S.army.x, y: S.army.y } : null; }, armyGoal: armyGoal,
    setGold: function (n) { S.eco.g = Math.max(0, Math.floor(n)); syncHud(); }, setRoster: function (r) { S.eco.r = cleanRoster(r); S.chipKey = ''; dirty(); },
    float: function (x, y, txt) { S.floats.push({ x: x, y: y, t0: performance.now(), txt: txt }); dirty(); }, dom: function () { return el.ov || null; }, dirty: dirty, isOpen: function () { return S.open; },
    onStep: function (fn) { STEPS.push(fn); }, onOpen: function (fn) { OPENS.push(fn); }, onClose: function (fn) { CLOSES.push(fn); },
    /* the roam world (roam.js) owns the gold: bind the treasury to the home village's stock so there is ONE honest economy */
    bindGold: function (get, set) { if (S.eco) Object.defineProperty(S.eco, 'g', { get: get, set: function (v) { set(Math.max(0, Math.floor(v))); }, configurable: true, enumerable: true }); syncHud(); },
    setGate: function (fn) { S.gate = fn || null; S.knownV = (S.knownV || 0) + 1; if (S.w && S.fogBase) { S.fogAt = null; buildFogBase(); if (S.army) buildFog(); dirty(); } },   // roam.js: show on the Map only the ground the player discovered
    roamMode: function (on) { ROAM = !!on; syncEnter(); }, roamWorld: function (on) { S.roamWorld = !!on; }, isRoam: function () { return ROAM || !!S.roamWorld; },
    /* the roam world (roam.js) builds the places for its own civ without opening the map: prepare() first, then init(civ, fresh) */
    init: function (civ, fresh, homeId) { if (!S.ready || !HOME[civ]) return false; if (S.army && S.civ === civ && !fresh && (!homeId || homeId === S.hid)) return true; S.army = null; S.forceCiv = civ; S.forceFresh = !!fresh; S.forceHome = homeId || null; try { initWorld(); } finally { S.forceCiv = null; S.forceFresh = false; S.forceHome = null; } return true; },
    /* ONE roster: in the roam world the chip is the live count of the group's units (roam.js binds it), nothing is bookkept here */
    bindRoster: function (get) { if (S.eco) Object.defineProperty(S.eco, 'r', { get: function () { return get() || {}; }, set: function () {}, configurable: true, enumerable: true }); S.chipKey = ''; dirty(); },
    offersFor: function (p) { return offersOf(p); }, squadOf: function (type) { return { type: type, n: ECON.squad, price: r5(unitCost(type) * ECON.squad) }; },
    unitName: unitName, homeId: function (civ) { return HOME[civ] || null; }, nowMs: nowMs, civ: function () { return S.civ; }, profileAt: function (x, y) { return profileOf({ x: Math.floor(x), y: Math.floor(y) }); },
    warp: function (x, y) {   // test hook: put the army on a land cell and run the same bookkeeping as a step
      if (!S.army || !S.w.isWalk(Math.floor(x), Math.floor(y))) return false; S.army.x = x; S.army.y = y; S.lastLand = { x: x, y: y }; S.path = null; S.dest = null; S.route = null; S.routeInfo = null; S.sailing = false;
      discoverNear(TUNE.sight, false); econStep(false); buildFog(); syncEnter(); if (S.follow) { S.cx = x; S.cy = y; clampView(); } saveState(); dirty(); return true;
    },
    registerKind: function (name, def) { KINDS[name] = def; }, labelRoom: function (x, y, w) { var b = S.lbl; if (!b) return true; var bx = x - w / 2, by = y - 7; for (var q = 0; q < b.length; q++) { var o = b[q]; if (bx < o[2] && bx + w > o[0] && by < o[3] && by + 14 > o[1]) return false; } b.push([bx, by, bx + w, by + 14]); return true; }, registerPlaces: function (fn) { GENS.push(fn); }, addPlace: addPlace, hash: h32, strHash: strHash
  };
  root.PE_OW = { econ: ECO_API, open: open, close: close, isOpen: function () { return S.open; }, whenReady: prepare, state: state, setView: setView, screenOf: screenOf,
                 enabled: enabled, enter: enter, nearby: function () { var n = nearestSettlement(); return n ? n.id : null; }, spec: function (id) { return S.ids && S.ids[id] ? specOf(S.ids[id]) : null; }, orderTo: orderTo, sendArmy: sendArmy, goTo: goTo, setFollow: setFollow, advance: advance, reveal: reveal, tune: TUNE, unzlib: unzlibSync, walkPath: walkPath, world: function () { return S.w; }, fogCv: function () { return S.fog; }, drawnIds: function () { return S.drawn.map(function (d) { return d.id; }); }, armyGoal: armyGoal,
                 noportLine: noportLine, portCounts: portCounts,   /* the no-route comment and its harbour counts, for both worlds */ };

  /* ---- the menu card (only when enabled) ---- */
  /* a hidden switch for testing on a phone (no URL hash there): press and hold the game title for 2 seconds on the main menu to turn the World card on or off */
  function titleSwitch() {
    var t = doc.querySelector('#startOv .title'); if (!t || t._owSw) return; t._owSw = 1;
    var timer = 0;
    function go() { try { var on = root.localStorage.getItem('pe_world') === '1'; if (on) root.localStorage.removeItem('pe_world'); else root.localStorage.setItem('pe_world', '1'); } catch (_) { return; } root.location.reload(); }
    t.addEventListener('pointerdown', function () { clearTimeout(timer); timer = setTimeout(go, 2000); });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (e) { t.addEventListener(e, function () { clearTimeout(timer); }); });
  }
  function addCard() {
    titleSwitch();
    if (!enabled()) return;
    var mm = doc.getElementById('mainMenu'), learn = doc.getElementById('mmLearn');
    if (!mm || doc.getElementById('mmWorld')) return;
    var b = doc.createElement('button'); b.className = 'mmCard'; b.id = 'mmWorld';
    var h = doc.createElement('b'); h.textContent = T('World'); var sp = doc.createElement('span'); sp.textContent = T('Survey the lands of Western Europe, from Scotland to Castile.');
    b.appendChild(h); b.appendChild(sp);
    b.addEventListener('click', function () { try { if (typeof root.sfx === 'function') root.sfx('sel'); } catch (_) {} if (root.PE_CIVPICK && !root.PE_SKIP_CIVPICK) root.PE_CIVPICK.open(); else if (root.PE_ROAM && root.PE_ROAM.begin) root.PE_ROAM.begin(); else open(); });   // the World opens in the game view (roam.js); the overview map is the optional 'Map' button there
    mm.insertBefore(b, learn || null);
    try { if (root.localStorage.getItem('pe_ow_return') === '1') { root.localStorage.removeItem('pe_ow_return'); setTimeout(open, 0); } } catch (_) {}   // back from a village: straight to the walk view
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', addCard); else addCard();
})(typeof self !== 'undefined' ? self : this);
