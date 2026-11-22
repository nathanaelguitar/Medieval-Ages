/* longboat_sail.js: the Viking longboat drawn from its baked set (sprites/manifest_longboat.js, clip `sail`: hull, crew, mast, bare
 * yard and rigging, NO cloth) with the SAIL AND THE STREAMER DRAWN HERE at runtime.
 *
 *   PE_LONGBOAT.dirFor(c, w2s, x, y, hx, hy)  ->  0..7, the baked heading for a travel vector in tile space
 *   PE_LONGBOAT.draw(c, sx, sy, dir, tm, opt) ->  true when drawn (false until the manifest and the frame have loaded)
 *        opt: { team: '#rrggbb' stripe colour, civ: 'vik', alpha, sail: false to lower the sail (docked), scale: extra factor,
 *               tiles: hull length in tiles (default the manifest's 6.9), still: true freezes the hull frame }
 *   PE_LONGBOAT.drawAt(c, w2s, x, y, hx, hy, alpha, tm, key, opt)   the same from tile coordinates (viking.js hook)
 *   PE_LONGBOAT.drawSail(c, sx, sy, kk, dir, frame, tm, opt)         only the cloth, the yard line and the streamer
 *
 * The sail is a square sail hung ACROSS the ship (yard perpendicular to the keel, braced round 8 degrees: the bake's bare yard),
 * so it is full-face from ahead and astern and nearly edge-on from the broadside, where only the belly's crescent shows.
 * Geometry comes from the manifest header (`longboat.sail_js`, written by art/source/longboat/bake_longboat2.py --no-cloth): per
 * heading and hull frame the yard centre, half yard, drop, one unit down wind, the masthead and the mast, in sprite pixels from
 * the anchor, so the cloth follows the ship's bob and roll exactly. It is a small mesh (stripes x rows) with a belly, a curved
 * foot, a travelling ripple, shading by which side the sun and the camera are on, seams, reef bands and a bolt rope.
 * Colours come from PE_SHIPS.sailFor(civ, 'longboat') (ship_sails.js): the field and the stripe ('team' = opt.team), so the
 * same call is the per-civ sail mechanism; any other layout sailFor returns (band, cross, saltire) is drawn on the same mesh.
 * No gameplay code lives here. Engine hooks: one tagged line in index.html and one in viking.js (LONGBOAT-SAIL).
 */
(function () {
  'use strict';
  var X = window.PE_LONGBOAT = window.PE_LONGBOAT || {};
  var KEY = 'longboat', BASE = 'sprites/', imgs = {}, asked = false;
  var NU = 18, NR = 7;                       /* mesh: 2 columns per stripe, 7 rows */

  function man() { var S = window.POCKET_EMPIRES_SPRITES; return S && S[KEY] && S[KEY].sail_js ? S : null; }
  function need() {                          /* the manifest is loaded on first use (index.html does not preload this set) */
    if (man() || asked || typeof document === 'undefined') return; asked = true;
    var s = document.createElement('script'); s.src = BASE + 'manifest_' + KEY + '.js'; document.head.appendChild(s);
  }
  function img(file) {
    var i = imgs[file]; if (!i) { i = imgs[file] = new Image(); i.src = BASE + file; }
    return i.complete && i.naturalWidth ? i : null;
  }
  X.ready = function () { need(); return !!man(); };

  function hex(h) { h = String(h || '').replace('#', ''); if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2]; var n = parseInt(h, 16); return isNaN(n) ? [168, 32, 26] : [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function rgb(c, k) { return 'rgb(' + Math.round(Math.min(255, c[0] * k)) + ',' + Math.round(Math.min(255, c[1] * k)) + ',' + Math.round(Math.min(255, c[2] * k)) + ')'; }

  /* the baked heading of a travel vector: d0 = bow to the lower right, d1 right, d2 upper right, d3 up, d4 upper left, d5 left, d6 lower left, d7 down */
  X.dirFor = function (c, w2s, x, y, hx, hy) {
    var a = w2s(x, y), b = w2s(x + hx, y + hy), dx = b[0] - a[0], dy = (b[1] - a[1]) * 2;      /* undo the 2:1 squash */
    var th = Math.atan2(dy - dx, dx + dy);                                                    /* tile-space angle: 0 = +x (lower right) */
    return ((Math.round(-th / (Math.PI / 4)) % 8) + 8) % 8;
  };

  function cloth(sf, team) {
    var t = function (v) { return v === 'team' || !v ? team : v; };
    return { field: hex(sf && sf.field || '#d9cfae'), mark: hex(t(sf && sf.emblemCol)), layout: sf && sf.layout || 'stripes', emblem: sf && sf.emblem || 'stripes',
             band: sf && sf.band ? hex(t(sf.bandCol)) : null };
  }

  /* only the sail, the yard's shadow line and the streamer; kk = screen px per sprite px */
  X.drawSail = function (c, sx, sy, kk, dir, frame, tm, opt) {
    var S = man(); if (!S) return false;
    opt = opt || {};
    var J = S[KEY].sail_js, D = J.dirs[dir], F = D.frames[frame % D.frames.length];
    var cx = F[0], cy = F[1], ax = F[2], ay = F[3], fx = F[4], fy = F[5], nx = F[6], ny = F[7];
    var team = opt.team || '#a8201a', sf = null;
    try { sf = window.PE_SHIPS && PE_SHIPS.sailFor ? PE_SHIPS.sailFor(opt.civ || 'vik', KEY) : null; } catch (_) {}
    var col = cloth(sf, team), ns = J.stripes || 9, ph = (tm || 0) * 2.6;
    /* which side we see and how it is lit: the fore side is sunlit when D.lit > 0; the far side glows through the wool */
    var fore = D.face > 0, sunny = (D.lit > 0) === fore, base = sunny ? 1.0 : 0.80, edge = Math.min(1, Math.abs(D.face) * 2.2);
    function P(u, r) {                         /* u -1..1 across (to the windward arm), r 0..1 down */
      var cu = 1 - u * u, f = r < 0.55 ? Math.sin(1.5708 * r / 0.55) : 1 - 0.22 * Math.pow((r - 0.55) / 0.45, 2);
      var belly = (J.belly_units || 3.5) * Math.pow(cu, 0.72) * f * (1 + 0.07 * Math.sin(ph));
      belly += 0.3 * Math.sin(ph * 1.3 - 4.1 * u + 2.0 * r) * r * cu;                         /* travelling ripple */
      belly += 0.2 * Math.sin(ph * 2.2 + 5.0 * r) * Math.pow(r, 1.5) * (1 - cu) * (1 - cu);   /* the leeches tremble */
      var dr = r * (1 - 0.07 * cu * r), w = 1 + 0.05 * r;
      return [sx + (cx + ax * u * w + fx * dr + nx * belly) * kk, sy + (cy + ay * u * w + fy * dr + ny * belly) * kk];
    }
    var g = [], i, j;
    for (j = 0; j <= NR; j++) { g.push([]); for (i = 0; i <= NU; i++) g[j].push(P(-1 + 2 * i / NU, j / NR)); }
    c.save(); if (opt.alpha != null) c.globalAlpha = opt.alpha; c.lineJoin = 'round'; c.lineCap = 'round';
    for (i = 0; i < NU; i++) {
      var si = Math.floor(i * ns / NU), u0 = -1 + 2 * (i + 0.5) / NU;
      var isMark = col.layout === 'stripes' ? si % 2 === 0 : false, cc = isMark ? col.mark : col.field;
      /* shading across the belly: the side of the bulge turned to the sun is lighter */
      var sh = base * (1 + 0.10 * u0 * (D.lit > 0 ? -1 : 1) * (fore ? 1 : -1)) * (0.94 + 0.06 * edge);
      for (j = 0; j < NR; j++) {
        var k2 = sh * (1 - 0.10 * j / NR);                                                     /* the foot is dirtier and in the belly's shade */
        c.fillStyle = rgb(cc, k2); c.strokeStyle = c.fillStyle; c.lineWidth = 0.6;
        c.beginPath(); c.moveTo(g[j][i][0], g[j][i][1]); c.lineTo(g[j][i + 1][0], g[j][i + 1][1]); c.lineTo(g[j + 1][i + 1][0], g[j + 1][i + 1][1]); c.lineTo(g[j + 1][i][0], g[j + 1][i][1]);
        c.closePath(); c.fill(); c.stroke();
      }
    }
    function quadUV(u0, u1, r0, r1, fill) {    /* a patch of the cloth in sail coordinates (bands and crosses of other civs) */
      var n = 6, a, pts = [];
      for (a = 0; a <= n; a++) pts.push(P(u0 + (u1 - u0) * a / n, r0));
      for (a = n; a >= 0; a--) pts.push(P(u0 + (u1 - u0) * a / n, r1));
      c.fillStyle = fill; c.beginPath(); pts.forEach(function (p, q) { if (q) c.lineTo(p[0], p[1]); else c.moveTo(p[0], p[1]); }); c.closePath(); c.fill();
    }
    if (col.band) quadUV(-1, 1, 0.42, 0.58, rgb(col.band, base));
    if (col.layout !== 'stripes' && col.emblem === 'cross') { quadUV(-0.12, 0.12, 0.08, 0.92, rgb(col.mark, base)); quadUV(-0.8, 0.8, 0.42, 0.58, rgb(col.mark, base)); }
    if (col.layout !== 'stripes' && col.emblem === 'saltire') { for (i = 0; i < 10; i++) { var q0 = i / 10, q1 = (i + 1) / 10; quadUV(-1 + 2 * q0 - 0.1, -1 + 2 * q1 + 0.1, q0, q1, rgb(col.mark, base)); quadUV(1 - 2 * q1 - 0.1, 1 - 2 * q0 + 0.1, q0, q1, rgb(col.mark, base)); } }
    function line(pts, w, style) { c.lineWidth = w; c.strokeStyle = style; c.beginPath(); pts.forEach(function (p, q) { if (q) c.lineTo(p[0], p[1]); else c.moveTo(p[0], p[1]); }); c.stroke(); }
    var lw = Math.max(0.5, 0.9 * kk);
    for (i = 1; i < NU; i++) { var seam = []; for (j = 0; j <= NR; j++) seam.push(g[j][i]); line(seam, lw * 0.7, 'rgba(60,40,20,' + (i % 2 ? 0.10 : 0.20) + ')'); }   /* cloth seams */
    [0.70, 0.84].forEach(function (rv) {                                                       /* reef bands and reef points */
      var pts = []; for (i = 0; i <= NU; i++) pts.push(P(-1 + 2 * i / NU, rv)); line(pts, lw * 0.8, 'rgba(50,35,20,0.30)');
      for (i = 0; i < NU; i++) { var a0 = P(-1 + 2 * (i + 0.5) / NU, rv), a1 = P(-1 + 2 * (i + 0.5) / NU, rv + 0.045); line([a0, a1], lw * 0.8, 'rgba(50,35,20,0.42)'); }
    });
    var rim = []; for (i = 0; i <= NU; i++) rim.push(g[0][i]); for (j = 1; j <= NR; j++) rim.push(g[j][NU]); for (i = NU - 1; i >= 0; i--) rim.push(g[NR][i]); for (j = NR - 1; j >= 0; j--) rim.push(g[j][0]);
    line(rim, Math.max(0.8, 1.5 * kk), 'rgba(120,96,58,0.95)');                                /* bolt rope */
    /* the sheet and the tack: from the two lower corners toward the hull */
    var hullc = [sx + (cx + fx * 1.45) * kk, sy + (cy + fy * 1.45) * kk];
    line([g[NR][0], [hullc[0] - ax * 0.30 * kk, hullc[1] - ay * 0.30 * kk]], lw * 0.8, 'rgba(120,96,58,0.9)');
    line([g[NR][NU], [hullc[0] + ax * 0.30 * kk, hullc[1] + ay * 0.30 * kk]], lw * 0.8, 'rgba(120,96,58,0.9)');
    if (!fore) {                               /* seen from aft the mast stands in front of the cloth: draw it back over the sail */
      var m0 = [sx + F[10] * kk, sy + F[11] * kk], m1 = [sx + (cx - nx * 0.6) * kk, sy + (cy - ny * 0.6 - 4) * kk];
      line([m0, m1], Math.max(1.5, 10.5 * kk), '#3d2a17'); line([m0, m1], Math.max(1, 7.5 * kk), '#8a6a42');
      line([[sx + (cx - ax * 1.1) * kk, sy + (cy - ay * 1.1) * kk], [sx + (cx + ax * 1.1) * kk, sy + (cy + ay * 1.1) * kk]], Math.max(1.2, 5.5 * kk), '#6f5433');
    }
    /* the streamer at the masthead, down wind */
    var tx = F[8], ty = F[9], wx = F[12], wy = F[13], top = [], bot = [], n2 = 8, L = 8.5;
    for (i = 0; i <= n2; i++) {
      var q = i / n2, wv = 0.9 * Math.sin(ph * 2 - q * 5.5) * q, drop = 0.9 * q * q, hgt = 1.9 * (1 - 0.86 * q) * 10;
      var px = sx + (tx + wx * L * q - wy * wv) * kk, py = sy + (ty + wy * L * q + wx * wv + drop * 10) * kk;
      top.push([px, py]); bot.push([px, py + hgt * kk]);
    }
    c.fillStyle = rgb(col.mark, 0.95); c.beginPath(); top.concat(bot.reverse()).forEach(function (p, q2) { if (q2) c.lineTo(p[0], p[1]); else c.moveTo(p[0], p[1]); }); c.closePath(); c.fill();
    c.restore();
    return true;
  };

  X.draw = function (c, sx, sy, dir, tm, opt) {
    need(); var S = man(); if (!S) return false;
    opt = opt || {};
    var H = S[KEY], a = S[KEY + '_blue_sail_d' + dir]; if (!a) return false;
    var f = opt.still ? 0 : Math.floor((tm || 0) * a.fps) % a.frames, e = S[a.files[f].replace('.png', '')], im = img(e.file);
    for (var n = 1; n <= 2; n++) img(a.files[(f + n) % a.frames]);                             /* warm the next frames */
    if (!im) return false;
    var tw = typeof TW === 'number' ? TW : 64, kk = (opt.tiles || H.hull_tiles) * tw * 0.7071 / e.fp_w * (opt.scale || 1);
    c.save(); if (opt.alpha != null) c.globalAlpha = opt.alpha;
    c.drawImage(im, sx - e.fp_cx * kk, sy - e.fp_cy * kk, im.width * kk, im.height * kk);
    c.restore();
    if (opt.sail !== false) X.drawSail(c, sx, sy, kk, dir, f, tm, opt);
    return true;
  };

  X.drawAt = function (c, w2s, x, y, hx, hy, alpha, tm, key, opt) {
    var o = {}, k; for (k in (opt || {})) o[k] = opt[k];
    if (o.alpha == null) o.alpha = alpha;
    var p = w2s(x, y);
    return X.draw(c, p[0], p[1], X.dirFor(c, w2s, x, y, hx, hy), (tm || 0) + (key || 0) * 0.37, o);
  };
})();
