/* Medieval Ages: OVERWORLD screen (phase 3, first slice; docs/OPEN_WORLD_DATA.md).
 *
 * A plain classic script. It adds a "World" card to the main menu ONLY when the URL hash is #world or localStorage pe_world is "1";
 * otherwise it touches nothing. Opening the card lazily loads world_decode.js + world_inline.js (bundled beside index.html, no
 * network), decodes the baked map of Western Europe and draws it to a canvas: terrain colours with hillshade from the elevation
 * layer, rivers, region borders, settlements (size by rank) and ports. The map is pre-rendered ONCE into offscreen canvases (a 1 px
 * and a 3 px per cell level); a frame is one drawImage of the visible part plus the settlement dots and labels, and frames are
 * drawn only when the view changed. Drag to pan, pinch / wheel / buttons to zoom, tap a settlement for its card.
 *
 *   window.PE_OW  open() close() isOpen() whenReady() state() setView(cx,cy,sc) screenOf(id) enabled()
 */
(function (root) {
  'use strict';
  var doc = root.document;
  function enabled() {
    try { if (/^#world\b/.test(root.location.hash)) return true; } catch (_) {}
    try { return root.localStorage.getItem('pe_world') === '1'; } catch (_) {}
    return false;
  }
  function T(s) { return typeof root.tr === 'function' ? root.tr(s) : s; }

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
    5: [168, 158, 106], 6: [140, 122, 100], 7: [236, 238, 240], 255: [14, 18, 12]
  };
  var MAXSC = 16;

  var S = { ready: false, loading: null, open: false, w: null, cv: null, ctx: null, vw: 0, vh: 0, dpr: 1, cx: 0, cy: 0, sc: 1, minSc: 0.5,
            dirty: true, raf: 0, frames: 0, sel: null, drawn: [], lod: 0, lastMs: 0, pointers: {}, tap: null, lods: null, err: null };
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
    for (y = 0; y < H; y++) for (x = 0; x < W; x++) {
      i = y * W + x; var t = w.terrain[i], b = COL[t] || COL[3], r = b[0], g = b[1], bl = b[2];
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
      S.prepMs = { decode: tDec, total: Date.now() - t0 };
      S.ready = true;
    })();
    try { await S.loading; } catch (e) { S.err = String(e && e.message || e); S.loading = null; throw e; }
  }

  /* ---- view ---- */
  function clampView() {
    var W = S.w.W, H = S.w.H, vw = S.vw, vh = S.vh;
    S.minSc = Math.min(vw / W, vh / H);
    S.sc = Math.max(S.minSc, Math.min(MAXSC, S.sc));
    var hw = vw / 2 / S.sc, hh = vh / 2 / S.sc;
    S.cx = W * S.sc <= vw ? W / 2 : Math.max(hw, Math.min(W - hw, S.cx));
    S.cy = H * S.sc <= vh ? H / 2 : Math.max(hh, Math.min(H - hh, S.cy));
  }
  function setView(cx, cy, sc) { if (!S.w) return; S.cx = cx; S.cy = cy; if (sc) S.sc = sc; clampView(); dirty(); return state(); }
  function zoomAt(f, ax, ay) {
    var wx = S.cx + (ax - S.vw / 2) / S.sc, wy = S.cy + (ay - S.vh / 2) / S.sc;
    S.sc = Math.max(S.minSc, Math.min(MAXSC, S.sc * f));
    S.cx = wx - (ax - S.vw / 2) / S.sc; S.cy = wy - (ay - S.vh / 2) / S.sc;
    clampView(); dirty();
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
    if (n.t === 1) return true;
    if (n.t === 2) return sc >= 0.9;
    if (n.t === 3) return sc >= (n.cur ? 1.4 : 2.2);
    return sc >= (n.cur ? 2.6 : 4.5);
  }
  var RAD = [0, 5.4, 4.5, 3.6, 2.8];

  function draw() {
    S.raf = 0; if (!S.open || !S.ready) return;
    var t0 = performance.now(), c = S.ctx, sc = S.sc, vw = S.vw, vh = S.vh, W = S.w.W, H = S.w.H;
    c.setTransform(S.dpr, 0, 0, S.dpr, 0, 0);
    c.fillStyle = '#0e120c'; c.fillRect(0, 0, vw, vh);
    var lod = sc < 1.5 ? 0 : 1, k = lod ? 3 : 1, img = S.lods[lod];
    var x0 = S.cx - vw / 2 / sc, y0 = S.cy - vh / 2 / sc;                     // top-left of the screen in cell units
    var sx = Math.max(0, x0), sy = Math.max(0, y0), ex = Math.min(W, x0 + vw / sc), ey = Math.min(H, y0 + vh / sc);
    if (ex > sx && ey > sy) {
      c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high';
      c.drawImage(img, sx * k, sy * k, (ex - sx) * k, (ey - sy) * k, (sx - x0) * sc, (sy - y0) * sc, (ex - sx) * sc, (ey - sy) * sc);
    }
    S.lod = lod;
    // settlements
    var nodes = S.w.nodes, drawn = [], boxes = [], sel = S.sel;
    c.font = '600 11px Palatino,Georgia,serif'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    var order = [];
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i]; if (!visible(n, sc)) continue;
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
      if (n.port) { c.fillStyle = '#245f8f'; c.beginPath(); c.arc(X, Y, Math.max(1.1, r * 0.34), 0, 6.2832); c.fill(); }
      drawn.push({ id: n.id, x: X, y: Y, r: r });
    }
    for (i = order.length - 1; i >= 0 && boxes.length < 60; i--) {          // labels, biggest first, no overlaps
      n = order[i][0]; if (n.t > 2 && sc < (n.cur ? 2.2 : 3.2)) continue; if (n.t === 2 && sc < 1.2) continue;
      X = order[i][1]; Y = order[i][2];
      var tw = c.measureText(n.n).width, bx = X + RAD[n.t] + 4, by = Y - 7, ok = true;
      for (var q = 0; q < boxes.length; q++) { var bo = boxes[q]; if (bx < bo[2] && bx + tw > bo[0] && by < bo[3] && by + 14 > bo[1]) { ok = false; break; } }
      if (!ok) continue;
      boxes.push([bx, by, bx + tw, by + 14]);
      c.lineWidth = 3; c.strokeStyle = 'rgba(14,18,10,.8)'; c.strokeText(n.n, bx, Y); c.fillStyle = '#f4ecd6'; c.fillText(n.n, bx, Y);
    }
    if (sel) {
      var sn = S.ids[sel]; if (sn) {
        X = (sn.x + 0.5 - x0) * sc; Y = (sn.y + 0.5 - y0) * sc;
        c.lineWidth = 2.2; c.strokeStyle = '#ffd24a'; c.beginPath(); c.arc(X, Y, RAD[sn.t] + 6, 0, 6.2832); c.stroke();
      }
    }
    S.drawn = drawn; S.frames++; S.lastMs = performance.now() - t0;
  }
  function dirty() { S.dirty = true; if (!S.raf && S.open && S.ready) S.raf = root.requestAnimationFrame(draw); }

  /* ---- info card ---- */
  function showCard(n) {
    S.sel = n ? n.id : null;
    if (!n) { el.card.hidden = true; dirty(); return; }
    var regs = S.w.manifest.regions, rn = '';
    for (var i = 0; i < regs.length; i++) if (regs[i].id === n.k) rn = regs[i].name;
    var prov = S.w.admin1 && S.w.admin1[n.a] && S.w.admin1[n.a] !== n.n ? S.w.admin1[n.a] : '';
    el.cName.textContent = n.n;
    el.cSub.textContent = T(RANK[n.t] || 'Town') + (rn ? ' · ' + rn : '') + (prov ? ' · ' + prov : '');
    el.cPort.textContent = n.port ? T(n.port === 2 ? 'River port: ships can dock here.' : 'Seaport: ships can dock here.') : '';
    el.cPort.style.display = n.port ? '' : 'none';
    el.card.hidden = false; dirty();
  }
  function hit(px, py) {
    var best = null, bd = 26 * 26;
    for (var i = 0; i < S.drawn.length; i++) {
      var d = S.drawn[i], dx = d.x - px, dy = d.y - py, dd = dx * dx + dy * dy;
      if (dd < bd) { bd = dd; best = d; }
    }
    return best ? S.ids[best.id] : null;
  }

  /* ---- pointers ---- */
  function pos(e) { var r = el.cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  function pdist() { var ks = Object.keys(S.pointers); if (ks.length < 2) return 0; var a = S.pointers[ks[0]], b = S.pointers[ks[1]]; return Math.hypot(a[0] - b[0], a[1] - b[1]); }
  function pmid() { var ks = Object.keys(S.pointers), a = S.pointers[ks[0]], b = S.pointers[ks[1]]; return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]; }
  function onDown(e) {
    if (!S.ready) return;
    try { el.cv.setPointerCapture(e.pointerId); } catch (_) {}
    var p = pos(e); S.pointers[e.pointerId] = p;
    var n = Object.keys(S.pointers).length;
    S.tap = n === 1 ? { x: p[0], y: p[1], moved: false } : null;
    S.pd = pdist(); e.preventDefault();
  }
  function onMove(e) {
    var old = S.pointers[e.pointerId]; if (!old || !S.ready) return;
    var p = pos(e), ks = Object.keys(S.pointers);
    if (ks.length === 1) {
      if (S.tap && !S.tap.moved && Math.hypot(p[0] - S.tap.x, p[1] - S.tap.y) > 7) S.tap.moved = true;
      if (!S.tap || S.tap.moved) { S.cx -= (p[0] - old[0]) / S.sc; S.cy -= (p[1] - old[1]) / S.sc; clampView(); dirty(); }
      S.pointers[e.pointerId] = p;
    } else if (ks.length >= 2) {
      var m0 = pmid(), d0 = pdist(); S.pointers[e.pointerId] = p; var m1 = pmid(), d1 = pdist();
      S.cx -= (m1[0] - m0[0]) / S.sc; S.cy -= (m1[1] - m0[1]) / S.sc;
      if (d0 > 0 && d1 > 0) zoomAt(d1 / d0, m1[0], m1[1]); else { clampView(); dirty(); }
      if (S.tap) S.tap.moved = true;
    }
    e.preventDefault();
  }
  function onUp(e) {
    var p = S.pointers[e.pointerId]; if (!p) return;
    delete S.pointers[e.pointerId];
    if (e.type === 'pointerup' && S.tap && !S.tap.moved && Object.keys(S.pointers).length === 0) showCard(hit(S.tap.x, S.tap.y));
    if (!Object.keys(S.pointers).length) S.tap = null;
  }
  function onWheel(e) {
    if (!S.ready) return; var p = pos(e);
    zoomAt(Math.exp(-e.deltaY * (e.deltaMode === 1 ? 0.05 : 0.0016)), p[0], p[1]); e.preventDefault();
  }

  /* ---- DOM ---- */
  var CSS = '#owOv{position:fixed;inset:0;z-index:42;display:none;background:#0e120c;color:#efe8d6;font-family:Palatino,"Palatino Linotype",Georgia,serif;-webkit-user-select:none;user-select:none;overflow:hidden}' +
    '#owOv canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none;display:block}' +
    '#owBar{position:absolute;left:0;right:0;top:0;display:flex;align-items:center;gap:10px;padding:calc(8px + env(safe-area-inset-top)) calc(12px + env(safe-area-inset-right)) 8px calc(12px + env(safe-area-inset-left));pointer-events:none}' +
    '#owOv button{font:700 14px Palatino,Georgia,serif;color:#ecd29a;background:rgba(10,14,9,.82);border:1px solid #c9a253;border-radius:10px;padding:8px 14px;cursor:pointer;pointer-events:auto;touch-action:manipulation}' +
    '#owTitle{font-size:16px;letter-spacing:.08em;text-shadow:0 1px 3px #000;color:#ecd29a}' +
    '#owZoom{position:absolute;right:calc(12px + env(safe-area-inset-right));bottom:calc(34px + env(safe-area-inset-bottom));display:flex;flex-direction:column;gap:8px}' +
    '#owZoom button{width:42px;height:42px;padding:0;font-size:22px;line-height:1}' +
    '#owCard{position:absolute;left:50%;transform:translateX(-50%);bottom:calc(34px + env(safe-area-inset-bottom));width:min(340px,calc(100% - 140px));background:rgba(10,14,9,.9);border:1px solid #c9a253;border-radius:12px;padding:10px 14px 12px;box-shadow:0 6px 18px rgba(0,0,0,.5)}' +
    '#owCard[hidden]{display:none}#owCard b{display:block;font-size:19px;letter-spacing:.04em;color:#ecd29a}#owCard span{display:block;margin-top:3px;font-size:13px;color:#d9d1bd}' +
    '#owCard #owPort{font-style:italic;color:#9cc9e8}' +
    '#owHint{position:absolute;left:0;right:0;bottom:calc(6px + env(safe-area-inset-bottom));text-align:center;font-size:10px;color:rgba(239,232,214,.62);text-shadow:0 1px 2px #000;padding:0 10px;pointer-events:none}' +
    '#owLoad{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:16px;letter-spacing:.08em;color:#ecd29a;background:#0e120c}';

  function buildDom() {
    if (el.ov) return;
    var st = doc.createElement('style'); st.textContent = CSS; doc.head.appendChild(st);
    var ov = doc.createElement('div'); ov.id = 'owOv';
    ov.innerHTML = '<canvas id="owCv"></canvas><div id="owBar"><button id="owBack"></button><div id="owTitle"></div></div>' +
      '<div id="owZoom"><button id="owIn" aria-label="Zoom in">+</button><button id="owOut" aria-label="Zoom out">−</button></div>' +
      '<div id="owCard" hidden><b id="owName"></b><span id="owSub"></span><span id="owPort"></span></div><div id="owHint"></div><div id="owLoad"></div>';
    doc.body.appendChild(ov);
    el = { ov: ov, cv: ov.querySelector('#owCv'), card: ov.querySelector('#owCard'), cName: ov.querySelector('#owName'), cSub: ov.querySelector('#owSub'),
           cPort: ov.querySelector('#owPort'), load: ov.querySelector('#owLoad'), hint: ov.querySelector('#owHint') };
    S.ctx = el.cv.getContext('2d');
    ov.querySelector('#owBack').textContent = T('Back'); ov.querySelector('#owTitle').textContent = T('World');
    el.hint.textContent = T('Drag to move, pinch to zoom.') + ' ' + T('Map data: Natural Earth (public domain), Copernicus DEM, GeoNames (CC BY 4.0).');
    ov.querySelector('#owBack').addEventListener('click', close);
    ov.querySelector('#owIn').addEventListener('click', function () { zoomAt(1.6, S.vw / 2, S.vh / 2); });
    ov.querySelector('#owOut').addEventListener('click', function () { zoomAt(1 / 1.6, S.vw / 2, S.vh / 2); });
    el.cv.addEventListener('pointerdown', onDown); el.cv.addEventListener('pointermove', onMove);
    el.cv.addEventListener('pointerup', onUp); el.cv.addEventListener('pointercancel', onUp);
    el.cv.addEventListener('wheel', onWheel, { passive: false });
    root.addEventListener('resize', resize); root.addEventListener('orientationchange', function () { setTimeout(resize, 200); });
    doc.addEventListener('keydown', function (e) { if (S.open && e.key === 'Escape') close(); });
  }

  async function open() {
    buildDom(); S.open = true; el.ov.style.display = 'block'; el.load.style.display = 'flex'; el.load.textContent = T('Loading the map...');
    resize();
    try { await prepare(); } catch (e) { el.load.textContent = T('The map could not be loaded.'); return; }
    if (!S.open) return;
    el.load.style.display = 'none'; resize();
    if (!S.inited) {                                          // first view: the Channel, about 150 cells (600 km) across
      var p = S.w.project(-1.0, 49.0); S.cx = p[0]; S.cy = p[1]; S.sc = S.vw / 150; S.inited = true;
    }
    clampView(); dirty();
  }
  function close() {
    S.open = false; S.pointers = {}; if (el.ov) el.ov.style.display = 'none'; if (el.card) el.card.hidden = true; S.sel = null;
    if (S.raf) { root.cancelAnimationFrame(S.raf); S.raf = 0; }
  }
  function state() {
    return { open: S.open, ready: S.ready, sc: S.sc, cx: S.cx, cy: S.cy, minSc: S.minSc, maxSc: MAXSC, vw: S.vw, vh: S.vh, frames: S.frames, lod: S.lod,
             selected: S.sel, drawn: S.drawn.length, lastMs: S.lastMs, prepMs: S.prepMs || null, cardShown: !!(el.card && !el.card.hidden), err: S.err };
  }
  function screenOf(id) {
    var n = S.ids && S.ids[id]; if (!n) return null;
    return [(n.x + 0.5 - (S.cx - S.vw / 2 / S.sc)) * S.sc, (n.y + 0.5 - (S.cy - S.vh / 2 / S.sc)) * S.sc];
  }
  root.PE_OW = { open: open, close: close, isOpen: function () { return S.open; }, whenReady: prepare, state: state, setView: setView, screenOf: screenOf,
                 enabled: enabled, unzlib: unzlibSync, world: function () { return S.w; }, drawnIds: function () { return S.drawn.map(function (d) { return d.id; }); } };

  /* ---- the menu card (only when enabled) ---- */
  function addCard() {
    if (!enabled()) return;
    var mm = doc.getElementById('mainMenu'), learn = doc.getElementById('mmLearn');
    if (!mm || doc.getElementById('mmWorld')) return;
    var b = doc.createElement('button'); b.className = 'mmCard'; b.id = 'mmWorld';
    var h = doc.createElement('b'); h.textContent = T('World'); var sp = doc.createElement('span'); sp.textContent = T('Survey the lands of Western Europe, from Scotland to Castile.');
    b.appendChild(h); b.appendChild(sp);
    b.addEventListener('click', function () { try { if (typeof root.sfx === 'function') root.sfx('sel'); } catch (_) {} open(); });
    mm.insertBefore(b, learn || null);
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', addCard); else addCard();
})(typeof self !== 'undefined' ? self : this);
