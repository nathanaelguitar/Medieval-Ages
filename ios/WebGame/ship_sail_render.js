/* ship_sail_render.js: sails and flags drawn at runtime over the baked, cloth-less ship sets (cog, caravel, carrack, and any later
 * hull: the renderer knows nothing about the hull art, only the `sail_js` header of the set's manifest).
 *
 *   PE_SAILS.draw(c, set, sx, sy, dir, tm, opt)  ->  true when drawn (false until the manifest and the frame have loaded)
 *        set: 'cog' | 'caravel' | 'carrack' | ...   dir: 0..7 baked heading   tm: seconds
 *        opt: { team: '#rrggbb', civ: 'por', clip: 'sail', alpha, scale, tiles (hull length in tiles), still, sails: false (bare poles),
 *               flags: false, cloth: {..} to override what PE_SHIPS.sailFor returns }
 *   PE_SAILS.drawAt(c, w2s, set, x, y, hx, hy, tm, opt)   the same from tile coordinates and a travel vector
 *   PE_SAILS.dirFor(w2s, x, y, hx, hy)                    the baked heading of a travel vector
 *   PE_SAILS.drawCloth(c, set, sx, sy, kk, dir, frame, tm, opt, layer)   only the cloth ('sails') or the flags ('flags')
 *   PE_SAILS.ready(set), PE_SAILS.preload(set, clip)
 *
 * How a ship is put together (art/pipeline/ship_sail_js.py writes the data, bake_ship.py / bake_cog.py --no-cloth the tiles):
 *   1. the base frame: hull, masts, yards, rigging, no cloth;
 *   2. the sails, far to near (header order per heading): square sails (yard centre, half yard, drop, belly) and lateens (tack,
 *      peak, clew, belly), each a small mesh from four projected vectors per hull frame, so they ride the ship's bob and roll;
 *   3. the frame's `front` tile when it has one: everything that stands in front of a sail (masts, shrouds, castles), baked
 *      with the sails as holdouts, so the cloth is correctly behind or before the rigging from every heading;
 *   4. pennants, banners, the ensign.
 * Every sail of every ship uses the same belly, ripple and shading rules, so they look alike from all eight headings: the
 * bellied side lit when the sun is on it, the back glowing a little darker, a gradient across the bulge, seams, reef band, bolt
 * rope. The cloth (field, stripes, band, cross, saltire, quartered arms) comes from PE_SHIPS.sailFor(civ, set) (ship_sails.js)
 * when that file is loaded, otherwise from the small table below; 'team' slots take opt.team.
 * No gameplay code lives here.
 */
(function () {
  'use strict';
  var X = window.PE_SAILS = window.PE_SAILS || {};
  var BASE = 'sprites/', bases = {}, imgs = {}, asked = {};
  var CREAM = '#d9cfae', WHITE = '#e6e0cc';
  /* fallback cloth per hull (ship_sails.js wins when present) */
  var CLOTH = { longboat: { layout: 'stripes', field: CREAM, emblemCol: 'team' }, cog: { layout: 'band', field: CREAM, band: true, bandCol: 'team', emblem: 'none' },
                caravel: { layout: 'arms', field: WHITE, emblem: 'cross', emblemCol: '#a8201a', band: true, bandCol: 'team' },
                carrack: { layout: 'arms', field: WHITE, emblem: 'cross', emblemCol: '#a8201a', band: true, bandCol: 'team' } };

  function head(set) { var S = window.POCKET_EMPIRES_SPRITES; return S && S[set] && S[set].sail_js && S[set].sail_js.v === 2 ? S[set] : null; }
  function need(set) {
    if (head(set) || asked[set] || typeof document === 'undefined') return; asked[set] = true;
    var s = document.createElement('script'); s.src = (bases[set] || BASE) + 'manifest_' + set + '.js'; document.head.appendChild(s);
  }
  X.setBase = function (set, url) { bases[set] = url; };   /* QA: a set served from another folder */
  function img(file) { var i = imgs[file]; if (!i) { i = imgs[file] = new Image(); i.src = (bases[file.split('_')[0]] || BASE) + file; } return i.complete && i.naturalWidth ? i : null; }
  X.ready = function (set) { need(set); return !!head(set); };
  X.preload = function (set, clip) {
    need(set); var S = window.POCKET_EMPIRES_SPRITES, ok = !!head(set); if (!ok) return false;
    for (var d = 0; d < 8; d++) { var a = S[set + '_blue_' + (clip || 'sail') + '_d' + d]; if (!a) continue; a.files.forEach(function (f) { var e = S[f.replace('.png', '')]; if (!img(f)) ok = false; if (e && e.front && !img(e.front)) ok = false; }); }
    return ok;
  };

  function hex(h) { h = String(h || '').replace('#', ''); if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2]; var n = parseInt(h, 16); return isNaN(n) ? [200, 190, 160] : [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function rgb(c, k) { return 'rgb(' + Math.round(Math.min(255, c[0] * k)) + ',' + Math.round(Math.min(255, c[1] * k)) + ',' + Math.round(Math.min(255, c[2] * k)) + ')'; }

  X.dirFor = function (w2s, x, y, hx, hy) {
    var a = w2s(x, y), b = w2s(x + hx, y + hy), dx = b[0] - a[0], dy = (b[1] - a[1]) * 2, th = Math.atan2(dy - dx, dx + dy);
    return ((Math.round(-th / (Math.PI / 4)) % 8) + 8) % 8;
  };

  function clothFor(set, opt) {
    var sf = opt.cloth || null;
    if (!sf) { try { sf = window.PE_SHIPS && PE_SHIPS.sailFor ? PE_SHIPS.sailFor(opt.civ || '', set) : null; } catch (_) { sf = null; } }
    sf = sf || CLOTH[set] || { layout: 'arms', field: WHITE, emblem: 'none' };
    var team = opt.team || '#1f4fa8', t = function (v) { return v === 'team' || !v ? team : v; };
    /* a ship must show whose it is: cloth without stripes or a band gets a team-colour band (opt.teamBand: false turns it off) */
    var band = sf.band ? hex(t(sf.bandCol)) : (sf.layout !== 'stripes' && opt.teamBand !== false ? hex(team) : null);
    return { layout: sf.layout || 'arms', field: hex(sf.field || CREAM), mark: hex(t(sf.emblemCol)), emblem: sf.emblem || 'none', band: band, team: hex(team) };
  }

  /* the shape rules shared by every sail (mirrors art/pipeline/ship_sail_js.py depth() and coords()) */
  function depthOf(it, al, be, br) {
    if (it.kind === 'square') { var cu = Math.max(1 - al * al, 0), f = be < 0.55 ? Math.sin(1.5708 * be / 0.55) : 1 - 0.22 * Math.pow((be - 0.55) / 0.45, 2); return it.belly * Math.pow(cu, 0.72) * f * br; }
    var s = Math.min(be / Math.max(1 - al, 1e-6), 1);
    return it.belly * Math.pow(Math.sin(Math.PI * s), 0.85) * (1 - 0.35 * al) * Math.min(1, (1 - al) * 2.4) * br;
  }
  function maker(it, F, sx, sy, kk, tm) {       /* returns P(al, be) -> screen point */
    var ph = (tm || 0) * 2.6 + (it.phase || 0), br = 1 + 0.07 * Math.sin(ph), sq = it.kind === 'square';
    return function (al, be) {
      var k1 = al, k2 = be, dp = depthOf(it, al, be, br), rp;
      if (sq) { var cu = 1 - al * al; k1 = al * (1 + ((it.foot || 1) - 1) * be); k2 = be * (1 - (it.roach || 0) * cu * be); rp = Math.sin(ph * 1.3 - 4.1 * al + 2.0 * be) * be * cu + 0.7 * Math.sin(ph * 2.2 + 5.0 * be) * Math.pow(be, 1.5) * (1 - cu) * (1 - cu); }
      else { var s = Math.min(be / Math.max(1 - al, 1e-6), 1); rp = Math.sin(ph * 1.3 - 5.0 * s + 3.0 * al) * s * (1 - s) * 4 * (0.5 + al) * (1 - al); }
      dp += 0.085 * it.belly * rp;
      return [sx + (F[0] + F[2] * k1 + F[4] * k2 + F[6] * dp) * kk, sy + (F[1] + F[3] * k1 + F[5] * k2 + F[7] * dp) * kk];
    };
  }
  function poly(c, pts, fill, stroke, lw) { c.beginPath(); for (var q = 0; q < pts.length; q++) { if (q) c.lineTo(pts[q][0], pts[q][1]); else c.moveTo(pts[q][0], pts[q][1]); } c.closePath(); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = lw || 1; c.stroke(); } }
  function line(c, pts, w, style) { c.lineWidth = w; c.strokeStyle = style; c.beginPath(); for (var q = 0; q < pts.length; q++) { if (q) c.lineTo(pts[q][0], pts[q][1]); else c.moveTo(pts[q][0], pts[q][1]); } c.stroke(); }

  function drawSail(c, it, F, face, lit, sx, sy, kk, tm, col) {
    var P = maker(it, F, sx, sy, kk, tm), sq = it.kind === 'square', fore = face > 0, sunny = (lit > 0) === fore, base = sunny ? 1.0 : 0.80;
    var grad = (lit > 0 ? -1 : 1) * (fore ? 1 : -1), i, j, lw = Math.max(0.5, 0.9 * kk);
    var plain = it.role === 'top' || it.role === 'sprit';                       /* upper and bowsprit sails stay plain cloth */
    function patch(a0, a1, b0, b1, fill) {       /* a region of the cloth in sail coordinates, following the belly */
      var n = 6, q, pts = [];
      for (q = 0; q <= n; q++) pts.push(P(a0 + (a1 - a0) * q / n, b0));
      for (q = n; q >= 0; q--) pts.push(P(a0 + (a1 - a0) * q / n, b1));
      poly(c, pts, fill, fill, 0.5);
    }
    if (sq) {
      var NU = col.layout === 'stripes' ? 18 : 12, NR = 6, g = [];
      for (j = 0; j <= NR; j++) { g.push([]); for (i = 0; i <= NU; i++) g[j].push(P(-1 + 2 * i / NU, j / NR)); }
      for (i = 0; i < NU; i++) {
        var u0 = -1 + 2 * (i + 0.5) / NU, cc = col.layout === 'stripes' && Math.floor(i * 9 / NU) % 2 === 0 ? col.mark : col.field, sh = base * (1 + 0.10 * u0 * grad);
        for (j = 0; j < NR; j++) { var f1 = rgb(cc, sh * (1 - 0.10 * j / NR)); poly(c, [g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]], f1, f1, 0.6); }
      }
      if (!plain) {
        if (col.band) { var hasE = col.layout !== 'stripes' && col.emblem !== 'none'; patch(-1, 1, hasE ? 0.80 : 0.44, hasE ? 0.90 : 0.58, rgb(col.band, base)); }   /* under the charge when there is one */
        if (col.layout !== 'stripes') {
          if (col.emblem === 'cross') { patch(-0.11, 0.11, 0.14, 0.86, rgb(col.mark, base)); patch(-0.62, 0.62, 0.42, 0.60, rgb(col.mark, base)); }
          else if (col.emblem === 'saltire') { for (i = 0; i < 10; i++) { var q0 = i / 10, q1 = (i + 1) / 10; patch(-1 + 2 * q0 - 0.1, -1 + 2 * q1 + 0.1, q0, q1, rgb(col.mark, base)); patch(1 - 2 * q1 - 0.1, 1 - 2 * q0 + 0.1, q0, q1, rgb(col.mark, base)); } }
          else if (col.emblem === 'arms') { patch(-0.45, 0, 0.2, 0.5, rgb(col.mark, base)); patch(0, 0.45, 0.5, 0.8, rgb(col.mark, base)); patch(0, 0.45, 0.2, 0.5, rgb([201, 162, 39], base)); patch(-0.45, 0, 0.5, 0.8, rgb([201, 162, 39], base)); }
          else if (col.emblem === 'fleur') { for (i = -1; i <= 1; i++) for (j = 0; j < 3; j++) patch(i * 0.5 - 0.07, i * 0.5 + 0.07, 0.2 + j * 0.25, 0.3 + j * 0.25, rgb(col.mark, base)); }
        }
      }
      for (i = 1; i < NU; i++) { var seam = []; for (j = 0; j <= NR; j++) seam.push(g[j][i]); line(c, seam, lw * 0.7, 'rgba(60,40,20,' + (i % 2 ? 0.10 : 0.18) + ')'); }
      var rb = []; for (i = 0; i <= NU; i++) rb.push(P(-1 + 2 * i / NU, 0.80)); line(c, rb, lw * 0.8, 'rgba(50,35,20,0.28)');                 /* reef band */
      var rim = []; for (i = 0; i <= NU; i++) rim.push(g[0][i]); for (j = 1; j <= NR; j++) rim.push(g[j][NU]); for (i = NU - 1; i >= 0; i--) rim.push(g[NR][i]); for (j = NR - 1; j >= 0; j--) rim.push(g[j][0]);
      line(c, rim, Math.max(0.8, 1.4 * kk), 'rgba(120,96,58,0.95)');
    } else {
      var N = 8, row = [];
      for (i = 0; i <= N; i++) { row.push([]); for (j = 0; j <= N - i; j++) row[i].push(P(i / N, j / N)); }
      for (i = 0; i < N; i++) {                   /* strips from the foot (a = 0) up to the peak */
        var st = [], shl = base * (1 + 0.08 * (0.5 - i / N) * grad) * (1 - 0.06 * (1 - i / N));
        for (j = 0; j <= N - i; j++) st.push(row[i][j]);
        for (j = N - i - 1; j >= 0; j--) st.push(row[i + 1][j]);
        var fl = rgb(col.field, shl); poly(c, st, fl, fl, 0.6);
      }
      if (col.band) {                             /* a stripe parallel to the foot, from the luff to the leech */
        var bp = [], q2, nb = 8, a0 = 0.10, a1 = 0.18;
        for (q2 = 0; q2 <= nb; q2++) bp.push(P(a0, (1 - a0) * q2 / nb));
        for (q2 = nb; q2 >= 0; q2--) bp.push(P(a1, (1 - a1) * q2 / nb));
        var bf = rgb(col.band, base); poly(c, bp, bf, bf, 0.5);
      }
      if (col.layout !== 'stripes' && col.emblem !== 'none') {
        var ca = 0.40, cb = 0.26, m = rgb(col.mark, base);                       /* a small charge in the body of the sail */
        if (col.emblem === 'saltire') { patch(ca - 0.1, ca + 0.1, cb - 0.02, cb + 0.02, m); patch(ca - 0.02, ca + 0.02, cb - 0.1, cb + 0.1, m); }
        else { patch(ca - 0.09, ca + 0.09, cb - 0.022, cb + 0.022, m); patch(ca - 0.022, ca + 0.022, cb - 0.09, cb + 0.09, m); }
      }
      for (j = 1; j < N; j += 1) { var sm = []; for (i = 0; i <= N - j; i++) sm.push(row[i][j]); line(c, sm, lw * 0.7, 'rgba(60,40,20,0.13)'); }   /* cloths run parallel to the yard */
      var rm = []; for (i = 0; i <= N; i++) rm.push(row[i][0]); for (i = N - 1; i >= 0; i--) rm.push(row[i][N - i]); for (j = N - 1; j >= 0; j--) rm.push(row[0][j]);
      line(c, rm, Math.max(0.8, 1.4 * kk), 'rgba(120,96,58,0.95)');
    }
  }

  function drawFlag(c, it, F, ppu, sx, sy, kk, tm, col) {
    var ph = (tm || 0) * 5.2 + (it.phase || 0), n = 8, top = [], bot = [], i, q, wv, px, py, hgt;
    var cc = it.kind === 'banner' ? col.team : (it.dark ? [col.team[0] * 0.72, col.team[1] * 0.72, col.team[2] * 0.72] : col.team);
    for (i = 0; i <= n; i++) {
      q = i / n;
      if (it.kind === 'pennant') { wv = 0.9 * Math.sin(ph - q * 5.5) * q; hgt = it.h * (1 - 0.86 * q); py = 0.9 * q * q; }
      else { wv = 0.35 * Math.sin(ph - q * 4.0) * q; hgt = it.h; py = 0.25 * q * q; }
      px = sx + (F[0] + F[2] * it.len * q - F[3] * wv) * kk; py = sy + (F[1] + F[3] * it.len * q + F[2] * wv + py * ppu) * kk;
      top.push([px, py]); bot.push([px, py + hgt * ppu * kk]);
    }
    poly(c, top.concat(bot.slice().reverse()), rgb(cc, 0.95), null);
    if (it.kind === 'banner' && it.cross) {      /* a chalk cross on the team field */
      var a = top[3], b = top[5], a2 = bot[3], b2 = bot[5], m0 = [(top[0][0] + bot[0][0]) / 2, (top[0][1] + bot[0][1]) / 2], m1 = [(top[n][0] + bot[n][0]) / 2, (top[n][1] + bot[n][1]) / 2];
      poly(c, [a, b, b2, a2], 'rgba(230,224,204,0.95)', null); line(c, [m0, m1], Math.max(1, it.h * ppu * kk * 0.22), 'rgba(230,224,204,0.95)');
    }
  }

  X.drawCloth = function (c, set, sx, sy, kk, dir, frame, tm, opt, layer) {
    var H = head(set); if (!H) return false;
    opt = opt || {};
    var J = H.sail_js, st = J.states[opt.clip || 'sail']; if (!st) return true;
    var D = st.dirs[dir], FR = D.frames[frame % D.frames.length], col = clothFor(set, opt), i, k;
    c.save(); if (opt.alpha != null) c.globalAlpha = opt.alpha; c.lineJoin = 'round'; c.lineCap = 'round';
    if (layer !== 'flags') for (k = 0; k < D.order.length; k++) { i = D.order[k]; drawSail(c, J.items[i], FR[i], D.face[i], D.lit[i], sx, sy, kk, tm, col); }
    if (layer !== 'sails') for (i = 0; i < J.items.length; i++) if (J.items[i].kind === 'pennant' || J.items[i].kind === 'banner') drawFlag(c, J.items[i], FR[i], J.ppu, sx, sy, kk, tm, col);
    c.restore();
    return true;
  };

  X.draw = function (c, set, sx, sy, dir, tm, opt) {
    need(set); var H = head(set); if (!H) return false;
    opt = opt || {};
    var S = window.POCKET_EMPIRES_SPRITES, clip = opt.clip || 'sail', a = S[set + '_blue_' + clip + '_d' + dir]; if (!a) return false;
    var f = opt.still ? 0 : Math.floor((tm || 0) * a.fps) % a.frames, e = S[a.files[f].replace('.png', '')], im = img(e.file), fr = e.front ? img(e.front) : null;
    var nx = S[a.files[(f + 1) % a.frames].replace('.png', '')]; if (nx) { img(nx.file); if (nx.front) img(nx.front); }      /* warm the next frame */
    if (!im || (e.front && !fr)) return false;
    var tw = typeof TW === 'number' ? TW : 64, kk = (opt.tiles || H.hull_tiles) * tw * 0.7071 / e.fp_w * (opt.scale || 1);
    var x0 = sx - e.fp_cx * kk, y0 = sy - e.fp_cy * kk, cloth = opt.sails !== false && H.sail_js.states[clip];
    c.save(); if (opt.alpha != null) c.globalAlpha = opt.alpha; c.drawImage(im, x0, y0, im.width * kk, im.height * kk); c.restore();
    if (cloth) X.drawCloth(c, set, sx, sy, kk, dir, f, tm, opt, 'sails');
    if (cloth && fr) { c.save(); if (opt.alpha != null) c.globalAlpha = opt.alpha; c.drawImage(fr, x0, y0, fr.width * kk, fr.height * kk); c.restore(); }
    if (cloth && opt.flags !== false) X.drawCloth(c, set, sx, sy, kk, dir, f, tm, opt, 'flags');
    return true;
  };

  X.drawAt = function (c, w2s, set, x, y, hx, hy, tm, opt) { var p = w2s(x, y); return X.draw(c, set, p[0], p[1], X.dirFor(w2s, x, y, hx, hy), tm, opt); };
})();
