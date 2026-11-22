/* The Trebuchet's baked sprite set (key 'trebuchet'; art/source/trebuchet/README.md, run_trebuchet_v1.sh, rig_trebuchet.py).
   Owner, 2026-11-21: "the trebuchet looked out of place: follow the same process as with the other units". It used to be drawn by canvas
   vector code (drawTreb in index.html); that code now runs only as the fallback while this set's manifest and frames load, and for a set
   that never arrives (a manifest that fails to load).

   Clips (8 facings, units' camera and scale; the crew are part of the sprite):
     idle   cocked and ready (the long end low at the rear, the sling hanging, the crew standing by)
     fire   16 frames, 2.08 s, impact frame 5 = 0.65 s = the moment the stone leaves (siegeCombat: u.tp = u.fire + def.release || 0.65, released
            in updUnit by spawnStone): phased off u.fire, so the sling lets go on screen exactly when the stone appears
     wind   12 frames: the crew turn the windlass and draw the arm back down against the box; played ONCE across the last 3 s of the reload
            (progress, not a loop: the arm re-cocks continuously), then idle until the next shot
     move   the engine on its wheels, the crew hauling (frame by distance walked, like every unit)
     death  the frame breaks (the corpse code plays it where the engine fell)
   Nothing here changes a gameplay number. */
(function (root) {
  'use strict';
  var SET = 'trebuchet';
  var S = root.PE_TREB = { set: SET, state: 'idle', sprite: 0, fallback: 0, fireLast: null };
  var CLIPS = ['idle', 'fire', 'wind', 'move', 'death'];

  function manifest() { return root.POCKET_EMPIRES_SPRITES && root.POCKET_EMPIRES_SPRITES[SET]; }
  function register() {   /* the tables loadArt() builds for a directional set, for a manifest that arrived after it ran; idempotent */
    var M = root.POCKET_EMPIRES_SPRITES || {}, n = 0;
    for (var k in M) {
      if (k.indexOf(SET + '_') !== 0) continue;
      var v = M[k];
      if (v.group === 'animation' && Array.isArray(v.files)) {
        if (!ANIM[k] && /_d\d$/.test(k)) ANIM[k] = { fps: v.fps || 6, keys: v.files.map(function (f) { return f.replace(/\.png$/, ''); }), loop: v.loop !== false, impact: v.impact_frame || 0, frames: null, dir: true, ready: false };
      } else if (v.file && !SPRM[k]) { SPRM[k] = [v.file, v.fp_w, v.fp_cx, v.fp_cy, v.w, v.h]; }
      n++;
    }
    if (n) { DIR_UNIT.treb = SET; S.state = 'ready'; }
    return n;
  }
  S.load = function () {   /* the manifest tag is added the first time a trebuchet is drawn (or asked for), never at start-up */
    if (S.state !== 'idle') return;
    S.state = 'loading';
    if (manifest()) { register(); return; }
    try {
      var s = document.createElement('script'); s.src = 'sprites/manifest_trebuchet.js';
      s.onload = function () { if (!register()) S.state = 'failed'; };
      s.onerror = function () { S.state = 'failed'; };
      document.head.appendChild(s);
    } catch (_) { S.state = 'failed'; }
  };
  S.ready = function () { if (S.state === 'idle') S.load(); if (S.state === 'loading' && manifest()) register(); return S.state === 'ready'; };

  function anim(team, clip, d) { var t = teamAnim(SET, team, clip, d); return t && t.a ? t.a : null; }
  /* which clip and frame at this moment (exported for the tests) */
  S.pick = function (u, tnow) {
    var d = dirIndex(u.hd), cd = (typeof ucdr === 'function' ? ucdr(u) : DEFS.treb.cdr), T = tnow - u.fire;
    var fire = anim(u.team, 'fire', d), wind = anim(u.team, 'wind', d), idle = anim(u.team, 'idle', d), mv = anim(u.team, 'move', d);
    if (!idle) return null;
    if (u.moving && mv) return { clip: 'move', i: Math.floor(u.anim * mv.fps / 7) };
    if (fire && u.fire >= 0 && T >= 0 && T < cd) {
      var nf = fire.keys.length, tf = nf / fire.fps;
      if (T < tf) return { clip: 'fire', i: Math.min(nf - 1, Math.floor(T * fire.fps)) };
      if (wind) {
        var w1 = cd - 0.3, w0 = Math.max(tf + 0.1, cd - 3.0);
        if (T >= w0 && T < w1) return { clip: 'wind', i: Math.min(wind.keys.length - 1, Math.floor((T - w0) / (w1 - w0) * wind.keys.length)) };
        if (T < w0) return { clip: 'fire', i: nf - 1 };   /* spent: the arm up, the box down */
      }
    }
    return { clip: 'idle', i: Math.floor((tnow + u.id * 0.37) * idle.fps) };
  };
  var BAR = 46;   /* the frame is about 31 screen px tall (the arm and the sling swing higher in a shot): the bar sits just above the post */
  /* draws the baked trebuchet; false = not ready (the caller draws the canvas fallback) */
  S.draw = function (u, sx, sy) {
    if (!S.ready()) { S.fallback++; return false; }
    trackHeading(u);
    var d = dirIndex(u.hd), p = S.pick(u, time), f = null;
    if (p) {
      f = dirFrame(SET, u.team, p.clip, d, p.i);
      if (p.clip === 'fire' || p.clip === 'wind') S.fireLast = { clip: p.clip, i: p.i, t: time, key: f && f.key };
      if (!u._trebWarm) { u._trebWarm = 1; for (var c = 0; c < CLIPS.length; c++) { try { dirFrame(SET, u.team, CLIPS[c], d, 0); } catch (_) {} } }   /* the clips load on first touch: ask for them all now, so the first shot is not a held frame */
    }
    if (f) u._lastF = f; else if (u._lastF && u._lastF.key && u._lastF.key.indexOf(SET + '_') === 0) f = u._lastF;
    if (!f) { S.fallback++; return false; }
    S.sprite++; u._dir = true;
    drawDirFrame(f, sx, sy, 1);
    if (u.flash > 0) { ctx.globalAlpha = Math.min(0.7, u.flash * 5); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.ellipse(sx, sy - 22, 20, 17, 0, 0, 7); ctx.fill(); ctx.globalAlpha = 1; }
    if (showHP(u)) drawBar(sx, sy - BAR, 26, u.hp / u.maxhp);
    return true;
  };
  S.stats = function () { return { state: S.state, sprite: S.sprite, fallback: S.fallback, last: S.fireLast }; };
})(window);
