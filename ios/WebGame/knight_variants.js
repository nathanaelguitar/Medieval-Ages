/* KNIGHT VARIANTS (Imperial Phase 1): per-civ looks for ONE shared baked Gendarme body (and the Chevalier / Cavalier), made at RUNTIME from the same sprites.
   NOT WIRED into index.html yet (no script tag, no call from drawUnit): the Imperial agent loads it after the sprite manifests and calls
   PE_KNIGHTS.draw(...) after drawing the baked frame. Everything here is plain canvas 2D (no getImageData: file:// taints canvases on the phone).

   What a variant is (PE_KNIGHTS.variantFor(civ, unitType)):
     cloth   'team' (the unit's team colour through the existing cloth mask, nothing extra to do) | '#rrggbb' (cloth recoloured through the same mask) | 'steel' (cloth turned steel grey: NOT used by any civ now:
            the lance pennon is in the cloth mask too, and a steel-grey pennon read as a pale flat oval beside the health bar)
     metal   steel grade through the METAL mask strips (masks/<set>_metal_<clip>_d<dir>.png, art/pipeline/make_metal_masks.py): 'bright' | 'blued' | 'polished' | 'milan' (Italy: polished, a little warmer)
     plume   null | { style: 'fr' | 'spa' | 'hre', colors: [...] } ('team' = the unit's team colour); drawn at the baked per-frame head anchor (head_x / head_y in the frame's manifest entry)
     pattern 'none' | 'semy' (small gold motifs over the masked cloth; the French baked cloth already carries its fleurs-de-lis)
   Draw order for a frame: baked body, metal grade, cloth recolour / pattern, plume. A head layer (separate head-only sprites per civ, same cell and anchor as the body)
   would slot in between the cloth step and the plume: PE_KNIGHTS.headLayer(set) is the hook (returns null until such sets exist).

   API
     PE_KNIGHTS.variantFor(civ, type)            -> variant object (a fresh copy); unknown civ / type -> the plain default
     PE_KNIGHTS.headAnchor(entry, scale)         -> {x, y} px in the frame's own cell, ready to add to the frame's draw origin (scale 2 for the @2x files), or null
     PE_KNIGHTS.draw(ctx, o)                     o = { img, entry, dx, dy, scale, dir, t, team, teamColor, variant, mask, metalMask, k }
                                                 img/entry: the baked frame image and its manifest entry, dx/dy: where the frame's top-left was drawn (device px), scale: draw scale
                                                 of the frame (sprite px -> device px), dir: 0..7, t: seconds (sway), teamColor: '#rrggbb', mask / metalMask: the {file, bb[i]}-resolved strip
                                                 images {img, bb:[fx,fy,w,h,sx]} for this frame (null = none), k: plume size factor (default 1)
     PE_KNIGHTS.drawPlume(ctx, x, y, o)          the plume alone (used by draw; handy for tests)
   Spanish blazon, HRE bare-steel-bard and head layers are described in art/source/gendarme/README.md. */
(function (root) {
  'use strict';
  var K = root.PE_KNIGHTS = root.PE_KNIGHTS || {};

  var DEFAULT = { cloth: 'team', metal: 'bright', plume: null, pattern: 'none' };
  var CIV = {   /* civ id -> variant for the Gendarme; the Chevalier gets none of this but its masks */
    fra: { cloth: 'team', metal: 'bright', plume: { style: 'fr', colors: ['team', '#f4f1ea', 'team'] }, pattern: 'none' },
    esp: { cloth: '#b3262e', metal: 'blued', plume: { style: 'spa', colors: ['#c02631', '#d8b04a'] }, pattern: 'semy' },
    spa: { cloth: '#b3262e', metal: 'blued', plume: { style: 'spa', colors: ['#c02631', '#d8b04a'] }, pattern: 'semy' },
    hre: { cloth: 'team', metal: 'polished', plume: { style: 'hre', colors: ['#16130f', '#e6c230', '#16130f'] }, pattern: 'none' },   /* the Empire: its own team colour (gold) on the cloth and the pennon, black + yellow feathers */
    ita: { cloth: '#8e1f27', metal: 'milan', plume: null, pattern: 'none' },   /* Italy (owner reference 2026-11-22, art/source/gendarme_civs/italy_reference.png): Milanese plate, the finest steel (the brightest, slightly warm grade), only restrained deep-red trim, no plume (the etched harness and the comb carry it) */
    ger: { cloth: 'team', metal: 'polished', plume: { style: 'hre', colors: ['#16130f', '#e6c230', '#16130f'] }, pattern: 'none' },
    gilt: { cloth: 'team', metal: 'gilt', plume: null, pattern: 'none' }   /* not a civ: the king's Gilded Plate asks for it by this name (king.js), so the gold goes only where the metal mask says steel */
  };
  var GRADE = { bright: null, blued: 'rgb(150,164,198)', polished: 'rgb(246,247,251)', milan: 'rgb(255,250,240)',
    gilt: 'rgb(226,181,74)' };   /* the king's gilded harness: steel multiplied to gold, everything else untouched (a multiply leaves black black and a highlight bright) */

  function copy(o) { return JSON.parse(JSON.stringify(o)); }
  K.variantFor = function (civ, type) {
    if (type !== 'gendarme') return copy(DEFAULT);
    /* "fra|gilt": the realm's own look with its steel grade swapped, so the king's Gilded Plate keeps his caparison,
       plume and pattern and gains the gold only where the metal mask says steel. A bare civ id behaves as before. */
    var parts = String(civ == null ? '' : civ).split('|'), b = parts[0];
    if (parts.length > 1 && GRADE[parts[1]]) { var v = copy(CIV[b] || CIV.fra); v.metal = parts[1]; return v; }
    return copy(CIV[b] || CIV.fra);       /* any other civ that gets a Gendarme (the plume is the same: blue and white feathers in its team colour) wears the French look */
  };

  K.headAnchor = function (entry, scale) {
    if (!entry || entry.head_x == null) return null;
    var s = scale == null ? 1 : scale;
    return { x: entry.head_x * s, y: entry.head_y * s };
  };
  K.headLayer = function (/* set */) { return null; };   /* hook for per-civ head-only sprite sets */

  /* ---- plume --------------------------------------------------------------------------------------------------------------------------- */
  /* One curved feather from the socket: up, then sweeping back and down. dir = the screen-space "back" vector (unit length), tall = plume height (px). */
  function feather(ctx, x, y, bx, by, len, wid, bend, color, rib, sway) {
    var ang = bend + sway;                    /* radians away from straight up toward the back */
    var ux = Math.sin(ang) * bx, uy = -Math.cos(ang);   /* tip direction: mostly up, leaning back (bx scales the lean sideways) */
    var tipx = x + bx * len * (0.55 + 0.35 * Math.abs(Math.sin(ang))) + ux * len * 0.25;
    var tipy = y - len * 0.78 + by * len * 0.35 + Math.abs(Math.sin(sway)) * len * 0.05;
    var c1x = x + bx * len * 0.05, c1y = y - len * 1.0;                    /* the stem rises first */
    var nx = -(tipy - y), ny = (tipx - x), nl = Math.hypot(nx, ny) || 1; nx /= nl; ny /= nl;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.quadraticCurveTo(c1x + nx * wid, c1y + ny * wid, tipx, tipy);
    ctx.quadraticCurveTo(c1x - nx * wid * 0.55, c1y - ny * wid * 0.55, x, y);
    ctx.fillStyle = color; ctx.fill();
    if (rib) {
      ctx.beginPath(); ctx.moveTo(x, y); ctx.quadraticCurveTo(c1x, c1y, tipx, tipy);
      ctx.strokeStyle = rib; ctx.lineWidth = Math.max(0.6, wid * 0.12); ctx.stroke();
    }
  }
  var STYLE = {   /* length and width in px of the @2x sprite frame (draw them with the frame's own scale), per-feather bend (rad) */
    fr:  { n: 3, len: 44, wid: 13, bends: [-0.12, 0.32, 0.72] },
    spa: { n: 2, len: 28, wid: 11, bends: [0.25, 0.85], lenf: [0.8, 1.05] },   /* the gold feather is the longer one, so it shows past the red */
    hre: { n: 3, len: 50, wid: 12.5, bends: [-0.25, 0.2, 0.62] }
  };
  K.drawPlume = function (ctx, x, y, o) {
    var v = o.variant && o.variant.plume; if (!v) return;
    var st = STYLE[v.style]; if (!st) return;
    var th = Math.PI / 4 * ((o.dir | 0) - 1);                  /* the rider's facing on the screen: d1 faces right, +45 degrees per heading (y up) */
    var bx = -Math.cos(th), by = -0.5 * Math.sin(th);          /* the "back" direction on screen (ground plane squashed by the 30-degree camera pitch) */
    var s = (o.scale || 1) * (o.k || 1), t = o.t || 0;
    ctx.save();
    for (var i = st.n - 1; i >= 0; i--) {                      /* the rearmost feather first */
      var col = v.colors[i % v.colors.length]; if (col === 'team') col = o.teamColor || '#3060c0';
      var sway = Math.sin(t * 2.6 + i * 1.1) * 0.07 + Math.sin(t * 1.3 + i) * 0.04;
      feather(ctx, x, y, bx, by, st.len * s * (st.lenf ? st.lenf[i] : 1 - 0.1 * i), st.wid * s * (1 - 0.1 * i), st.bends[i], col, 'rgba(255,255,255,0.35)', sway);
    }
    ctx.restore();
  };

  /* ---- masked patches (the game's tintPatch recipe, kept local) --------------------------------------------------------------------------- */
  function patch(o, m, paint) {      /* a w x h canvas: the frame's box, painted, cut to the mask and to the sprite */
    if (!m || !m.img || !m.bb || !m.bb[2]) return null;
    var bb = m.bb, w = bb[2], h = bb[3], c = document.createElement('canvas'); c.width = w; c.height = h;
    var g = c.getContext('2d');
    for (var n = 0; n < 4; n++) g.drawImage(o.img, bb[0], bb[1], w, h, 0, 0, w, h);     /* an (almost) opaque base under the paint */
    paint(g, w, h);
    var d = document.createElement('canvas'); d.width = w; d.height = h; var e = d.getContext('2d');
    e.drawImage(m.img, bb[4], 0, w, h, 0, 0, w, h);
    e.globalCompositeOperation = 'source-in'; e.drawImage(c, 0, 0);
    e.globalCompositeOperation = 'destination-in'; e.drawImage(o.img, bb[0], bb[1], w, h, 0, 0, w, h);
    return { c: d, bb: bb };
  }
  function put(ctx, o, p) { if (p) ctx.drawImage(p.c, o.dx + p.bb[0] * o.scale, o.dy + p.bb[1] * o.scale, p.bb[2] * o.scale, p.bb[3] * o.scale); }

  K.draw = function (ctx, o) {
    var v = o.variant || DEFAULT;
    var grade = GRADE[v.metal];
    if (grade) put(ctx, o, patch(o, o.metalMask, function (g, w, h) { g.globalCompositeOperation = 'multiply'; g.fillStyle = grade; g.fillRect(0, 0, w, h); }));
    if (v.cloth === 'steel') {          /* the cloth turned steel: grey at its own luminance, lifted */
      put(ctx, o, patch(o, o.mask, function (g, w, h) {
        g.globalCompositeOperation = 'color'; g.fillStyle = '#808080'; g.fillRect(0, 0, w, h);
        g.globalCompositeOperation = 'screen'; g.fillStyle = 'rgb(90,92,100)'; g.fillRect(0, 0, w, h);
      }));
    } else if (v.cloth !== 'team') {
      put(ctx, o, patch(o, o.mask, function (g, w, h) {
        g.globalCompositeOperation = 'color'; g.fillStyle = v.cloth; g.fillRect(0, 0, w, h);                    /* the colour's hue and chroma at the cloth's own shading */
        g.globalCompositeOperation = 'screen'; g.globalAlpha = 0.45; g.fillStyle = v.cloth; g.fillRect(0, 0, w, h); g.globalAlpha = 1;   /* dark velvet needs a lift to read as the colour */
      }));
    }
    if (v.pattern === 'semy') {
      put(ctx, o, patch(o, o.mask, function (g, w, h) {
        g.globalCompositeOperation = 'source-over'; g.fillStyle = 'rgba(216,176,74,0.9)';
        for (var y = 2; y < h; y += 5) for (var x = 2 + ((y / 5) & 1) * 2.5; x < w; x += 5) { g.beginPath(); g.arc(x, y, 0.8, 0, 6.3); g.fill(); }
      }));
    }
    var a = K.headAnchor(o.entry, o.scale);   /* the anchor is the middle of the helmet: the plume sprouts from the crest, about 9 sprite px (@2x) above it */
    if (a && v.plume) K.drawPlume(ctx, o.dx + a.x, o.dy + a.y - 9 * (o.scale || 1), o);
  };

  /* ---- the game hook: PE_KNIGHTS.unit(G, ctx, f, sx, sy, u, set, big) -------------------------------------------------------------------- */
  /* Called by index.html's drawUnit instead of drawDirFrame for a knight-line unit; returns false when it did not draw (the caller draws the plain frame).
     Only the Gendarme set is varied (the knight and the Cavalier have nothing to add). G = {SPRM, DIR_K, TMASK, maskImg(file), TEAM_COL, TEAM_CIV, drawDirFrame, now()}
     handed over by index.html (the game keeps those in script scope). f = the game's frame {img, key, i, p, pb}. The steel grade and the cloth recolour are
     pre-rendered ONCE per (frame, civ, team) into an offscreen canvas (LRU, ~48 MB), never per draw; the plume is a handful of curves, drawn live. */
  K.last = {};   /* unit id -> the canvas-pixel point its plume was last drawn at (tests) */
  var LASTB = 0, GC = new Map(), GBYTES = 0, GCAP = 48e6, GMS = 0, GT = 0, STAT = K.stat = { drawn: 0, plumes: 0, graded: 0, built: 0, ms: 0, skipped: 0 };
  var KEYRE = /^(.+)_(blue|red)_([a-z0-9]+)_d(\d)_(\d+)$/;
  var VC = {};
  function variantOf(civ) { return VC[civ] || (VC[civ] = K.variantFor(civ, 'gendarme')); }
  function strip(G, set, which, clip, d) {
    var m = G.TMASK[set]; if (!m) return null; var e = which === 'metal' ? m.metal : m; var c = e && e.clips && e.clips[clip + '_d' + d];
    if (!c) return null; var im = G.maskImg(c.file); return im ? { img: im, bb: c.bb } : { wait: true };
  }
  var SC = null;   /* one shared scratch canvas for the masked layers */
  /* paint colour `color` through the mask strip onto g with blend `op`: the layer is the colour cut to the mask's alpha, then composited on the frame with the
     blend. 'multiply' / 'color' / 'screen' only touch where the layer has alpha, so the frame's own transparent pixels stay put (the masks lie on opaque pixels). */
  function layer(g, s, i, color, op, alpha) {
    var bb = s && s.bb[i]; if (!bb || !bb[2]) return;
    if (!SC) SC = document.createElement('canvas'); if (SC.width < bb[2] || SC.height < bb[3]) { SC.width = Math.max(SC.width, bb[2]); SC.height = Math.max(SC.height, bb[3]); }
    var q = SC.getContext('2d'); q.globalCompositeOperation = 'copy'; q.drawImage(s.img, bb[4], 0, bb[2], bb[3], 0, 0, bb[2], bb[3]);
    q.globalCompositeOperation = 'source-in'; q.fillStyle = color; q.fillRect(0, 0, bb[2], bb[3]);
    g.globalCompositeOperation = op; g.globalAlpha = alpha == null ? 1 : alpha; g.drawImage(SC, 0, 0, bb[2], bb[3], bb[0], bb[1], bb[2], bb[3]);
    g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1;
  }
  function restore(g, im, s, i) {   /* the frame's own pixels back where the metal mask says steel */
    var bb = s && s.bb[i]; if (!bb || !bb[2]) return;
    if (!SC) SC = document.createElement('canvas'); if (SC.width < bb[2] || SC.height < bb[3]) { SC.width = Math.max(SC.width, bb[2]); SC.height = Math.max(SC.height, bb[3]); }
    var q = SC.getContext('2d'); q.globalCompositeOperation = 'copy'; q.drawImage(im, bb[0], bb[1], bb[2], bb[3], 0, 0, bb[2], bb[3]);
    q.globalCompositeOperation = 'destination-in'; q.drawImage(s.img, bb[4], 0, bb[2], bb[3], 0, 0, bb[2], bb[3]);
    q.drawImage(s.img, bb[4], 0, bb[2], bb[3], 0, 0, bb[2], bb[3]);   /* twice: the mask's alpha squared, so only unmistakable steel is given back (a velvet highlight caught by the soft mask edge keeps its red) */
    g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; g.drawImage(SC, 0, 0, bb[2], bb[3], bb[0], bb[1], bb[2], bb[3]);
  }
  /* A clean fabric colour from the baked (dark navy) velvet, keeping its folds: the mask is boosted to a solid, feathered cover (drawn three times, source-over: a soft edge stays soft, the
     partly covered inside becomes whole, so no navy shows between patches), the frame under it is reduced to its luminance, brightened (colour-dodge), multiplied by a bright shade of the civ
     colour and screened with a dark shade (so the darkest folds become dark red, not navy). Canvas blends only: no getImageData (file:// canvases are tainted on the phone). */
  function shade(hex, k) { var n = parseInt(hex.slice(1), 16), r = (n >> 16) & 255, gg = (n >> 8) & 255, b = n & 255; return 'rgb(' + Math.min(255, Math.round(r * k)) + ',' + Math.min(255, Math.round(gg * k)) + ',' + Math.min(255, Math.round(b * k)) + ')'; }
  var CK = K.cloth = { gain: '#808080', hi: 1.2, lo: 0.3, grow: 2 };
  function region(s, i) {   /* the cloth region of frame i: the baked mask grown by CK.grow px (the mask is a SPARSE speckle: where the velvet differs most between the blue and the red bake), so the gaps close into one solid, feathered cloth (a separable grow: 2R + 2 draws) */
    var bb = s.bb[i], w = bb[2], h = bb[3], R = CK.grow, T = document.createElement('canvas'); T.width = w; T.height = h; var t = T.getContext('2d');
    for (var ox = -R; ox <= R; ox++) t.drawImage(s.img, bb[4], 0, w, h, ox, 0, w, h);
    var M = document.createElement('canvas'); M.width = w; M.height = h; var m = M.getContext('2d');
    for (var oy = -R; oy <= R; oy++) m.drawImage(T, 0, oy);
    return M;
  }
  function colourize(g, im, s, i, hex, M) {
    var bb = s && s.bb[i]; if (!bb || !bb[2]) return;
    var w = bb[2], h = bb[3], A = document.createElement('canvas'); A.width = w; A.height = h; var a = A.getContext('2d');
    a.drawImage(im, bb[0], bb[1], w, h, 0, 0, w, h);
    a.globalCompositeOperation = 'color'; a.fillStyle = '#808080'; a.fillRect(0, 0, w, h);            /* the frame's luminance, no hue */
    a.globalCompositeOperation = 'color-dodge'; a.fillStyle = CK.gain; a.fillRect(0, 0, w, h);         /* lift the dark folds' range */
    a.globalCompositeOperation = 'multiply'; a.fillStyle = shade(hex, CK.hi); a.fillRect(0, 0, w, h);  /* highlights take the civ colour */
    a.globalCompositeOperation = 'screen'; a.fillStyle = shade(hex, CK.lo); a.fillRect(0, 0, w, h);    /* the darks become a dark shade of it */
    var m = M.getContext('2d');
    m.globalCompositeOperation = 'source-in'; m.drawImage(A, 0, 0);
    g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; g.drawImage(M, bb[0], bb[1]);
  }
  function build(G, f, set, clip, d, v, col) {
    var im = f.img, c = document.createElement('canvas'); c.width = im.width; c.height = im.height; var g = c.getContext('2d');
    g.drawImage(im, 0, 0);
    var cm = strip(G, set, 'cloth', clip, d), mt = strip(G, set, 'metal', clip, d), RG = null;
    if ((cm && cm.wait) || (mt && mt.wait)) return null;
    if (cm && cm.bb[f.i] && cm.bb[f.i][2] && (v.cloth !== 'team' || v.pattern === 'semy')) RG = region(cm, f.i);   /* once per built frame, shared by the recolour and the pattern */                               /* a mask still loading: draw the plain frame and try again */
    if (v.cloth === 'team' && col !== 'blue' && !(f.p && f.p.width) && cm && cm.bb[f.i] && cm.bb[f.i][2]) return null;   /* the team-colour patch of this frame is not made yet: never cache the blue velvet under a red / gold unit */
    if (v.cloth === 'team') { if (f.p && f.p.width) g.drawImage(f.p, f.pb[0], f.pb[1], f.pb[2], f.pb[3]); }
    else if (v.cloth === 'steel') { layer(g, cm, f.i, '#808080', 'color'); layer(g, cm, f.i, 'rgb(90,92,100)', 'screen'); }
    else colourize(g, im, cm, f.i, v.cloth, RG);
    /* the cloth recolour reaches a little past the velvet (the mask is fitted on the baked red, where steel next to the caparison caught its glow): give the steel its own
       neutral pixels back through the metal mask, then grade it. Skipped for the baked blue, which was never recoloured. */
    if (!(v.cloth === 'team' && col === 'blue')) restore(g, im, mt, f.i);
    var grade = GRADE[v.metal];
    if (grade) layer(g, mt, f.i, grade, 'multiply');
    if (v.pattern === 'semy') semy(g, cm, f.i, RG);
    return c;
  }
  function semy(g, s, i, RG) {   /* small gold motifs over the cloth region */
    var bb = s && s.bb[i]; if (!bb || !bb[2]) return;
    var t = document.createElement('canvas'); t.width = bb[2]; t.height = bb[3]; var q = t.getContext('2d');
    q.fillStyle = 'rgba(224,184,78,0.95)'; for (var y = 2; y < bb[3]; y += 6) for (var x = 2 + ((y / 6) & 1) * 3; x < bb[2]; x += 6) { q.beginPath(); q.arc(x, y, 0.85, 0, 6.3); q.fill(); }
    q.globalCompositeOperation = 'destination-in'; q.drawImage(RG, 0, 0);
    g.drawImage(t, bb[0], bb[1]);
  }
  K.unit = function (G, ctx, f, sx, sy, u, set, big) {
    if (set !== 'gendarme' || !f || !f.img || !(f.img.width > 0)) return false;
    var m = KEYRE.exec(f.key); if (!m) return false;
    var clip = m[3], d = +m[4], civ = G.TEAM_CIV[u.team], col = G.TEAM_COL[u.team] || 'blue', v = variantOf(civ);
    var K0 = G.DIR_K * (big || 1), sm = G.SPRM[f.key], cx = sm ? sm[2] : f.img.width / 2, cy = sm ? sm[3] : f.img.height, x = sx - cx * K0, y = sy - cy * K0;
    var need = v.metal !== 'bright' || v.cloth !== 'team' || v.pattern !== 'none' || col !== 'blue', src = null;   /* a red / gold team's cloth patch also gets its steel back (restore) */
    if (need) {
      var key = f.key + '|' + civ + '|' + col, e = GC.get(key);
      if (e) { GC.delete(key); GC.set(key, e); src = e.c; }
      else {
        var now = performance.now(); if (now - GT > 12) { GT = now; GMS = 0; }
        var avg = STAT.built ? STAT.ms / STAT.built : 0;
        if (GMS < 3 && (avg < 6 || now - LASTB >= 60)) { var t0 = performance.now(); LASTB = t0; var c = build(G, f, set, clip, d, v, col); GMS += performance.now() - t0;   /* a slow device (software canvas): one build per 60 ms at most */
          if (c) { var b = c.width * c.height * 4; GC.set(key, { c: c, b: b }); GBYTES += b; STAT.built++; STAT.ms += performance.now() - t0; src = c;
            for (var it = GC.entries(), n = it.next(); !n.done && GBYTES > GCAP; n = it.next()) { if (n.value[0] === key) continue; GBYTES -= n.value[1].b; GC.delete(n.value[0]); } } }
        else STAT.skipped++;
        if (!src && u._kvLast) src = u._kvLast;                         /* over this frame's grading budget: hold the unit's last graded frame */
      }
      if (src) u._kvLast = src;
    }
    STAT.drawn++;
    if (src) ctx.drawImage(src, x, y, f.img.width * K0, f.img.height * K0); else G.drawDirFrame(f, sx, sy, big || 1);
    if (need && src) STAT.graded++;
    var hx = sm && sm[6] != null ? sm[6] : null;
    if (v.plume && hx != null) { STAT.plumes++; K.drawPlume(ctx, x + hx * K0, y + sm[7] * K0 - 9 * K0, { variant: v, dir: d, scale: K0, t: G.now() + (u.id || 0) * 0.37, teamColor: col === 'red' ? '#c8323a' : col === 'gold' ? '#d9a627' : '#2f56c8' }); K.last[u.id] = ctx.getTransform().transformPoint({ x: x + hx * K0, y: y + sm[7] * K0 - 9 * K0 }); }
    return true;
  };
})(typeof window !== 'undefined' ? window : this);
