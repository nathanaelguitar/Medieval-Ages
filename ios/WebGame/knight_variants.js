/* KNIGHT VARIANTS (Imperial Phase 1): per-civ looks for ONE shared baked Gendarme body (and the Chevalier / Cavalier), made at RUNTIME from the same sprites.
   NOT WIRED into index.html yet (no script tag, no call from drawUnit): the Imperial agent loads it after the sprite manifests and calls
   PE_KNIGHTS.draw(...) after drawing the baked frame. Everything here is plain canvas 2D (no getImageData: file:// taints canvases on the phone).

   What a variant is (PE_KNIGHTS.variantFor(civ, unitType)):
     cloth   'team' (the unit's team colour through the existing cloth mask, nothing extra to do) | '#rrggbb' (cloth recoloured through the same mask) | 'steel' (cloth turned steel grey: the bare fluted bard look)
     metal   steel grade through the METAL mask strips (masks/<set>_metal_<clip>_d<dir>.png, art/pipeline/make_metal_masks.py): 'bright' | 'blued' | 'polished'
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
    hre: { cloth: 'steel', metal: 'polished', plume: { style: 'hre', colors: ['#16130f', '#e6c230'] }, pattern: 'none' },
    ger: { cloth: 'steel', metal: 'polished', plume: { style: 'hre', colors: ['#16130f', '#e6c230'] }, pattern: 'none' }
  };
  var GRADE = { bright: null, blued: 'rgb(150,164,198)', polished: 'rgb(238,240,246)' };

  function copy(o) { return JSON.parse(JSON.stringify(o)); }
  K.variantFor = function (civ, type) {
    if (type !== 'gendarme') return copy(DEFAULT);
    return copy(CIV[civ] || (civ ? DEFAULT : CIV.fra));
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
    fr:  { n: 3, len: 40, wid: 9.5, bends: [-0.12, 0.32, 0.72] },
    spa: { n: 2, len: 24, wid: 7.5, bends: [0.25, 0.85] },
    hre: { n: 3, len: 46, wid: 8.5, bends: [-0.25, 0.2, 0.62] }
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
      feather(ctx, x, y, bx, by, st.len * s * (1 - 0.1 * i), st.wid * s * (1 - 0.1 * i), st.bends[i], col, 'rgba(255,255,255,0.35)', sway);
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
})(typeof window !== 'undefined' ? window : this);
