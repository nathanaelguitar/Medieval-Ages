/* Trebuchet accuracy and friendly fire (docs/IMPERIAL_AGE.md "Trebuchet accuracy"). Classic script, no dependencies; the pure functions also load in Node
 * (tests/unit/trebacc.test.cjs). The trebuchet is NOT a gun: it keeps its own model, apart from gunacc.js (GUNACC / GUN_RNG are never touched here).
 * index.html hooks (all guarded by `window.TREBACC`):
 *   spawnStone()   -> TREBACC.land(...)       only for DEFS.treb: the stone lands at a random point of a scatter disc around the aim point (a building target is clamped so it always hits)
 *   stoneLands()   -> TREBACC.friendlyMul(t)  damage multiplier on the shooter's own side (treb 1.0: it hurts; every other stone engine keeps 0.5)
 *                  -> TREBACC.friendlyFire()  the "Friendly fire!" toast, once per fight
 * Owner (2026-11-22): "trebs should be pretty inaccurate but have splash damage. So they hit the radius of what you want, and if it's a building it'll hit,
 * but if it's a unit it might miss or hit a different unit nearby", and a friendly stone must hurt.
 * Landing: uniform over a disc (r = S sqrt(u)) whose radius S grows linearly with the distance of the aim point, from scatterMin at the minimum range
 * to scatterMax at the maximum range. The splash itself (DEFS.treb.splash, damage x (1 - 0.4 d / R)) is unchanged: it falls where the stone really lands. */
(function (root) {
  'use strict';
  var T = {
    scatterMin: 1.2,    /* tiles: the scatter disc at the minimum range (DEFS.treb.minRng) */
    scatterMax: 3.0,    /* tiles: the scatter disc at the maximum range (DEFS.treb.rng) */
    friendly: 1.0,      /* x damage a trebuchet stone does to the shooter's own units and buildings (0.5 before 2026-11-22) */
    friendlyOther: 0.5, /* every other stone engine (mangonel, Onager, bombard) keeps half damage on its own side */
    bldMargin: 0.15,    /* a stone aimed at a building must land with the footprint within (splash - bldMargin) of it, or it is pulled onto the footprint */
    toastEvery: 25      /* s: the friendly-fire toast comes again only after this long without a friendly hit (one "fight") */
  };
  var clamp = function (v, a, b) { return v < a ? a : v > b ? b : v; };

  /* the RNG hook: the game's rnd() unless a test seeds it (mulberry32); its own stream, so seeding it never disturbs GUN_RNG */
  var TREB_RNG = {
    f: null,
    seed: function (s) { var a = s >>> 0; this.f = function () { a = (a + 0x6D2B79F5) >>> 0; var t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; },
    unseed: function () { this.f = null; },
    next: function () { return this.f ? this.f() : (typeof root.rnd === 'function' ? root.rnd() : Math.random()); }
  };

  /* scatter disc radius for an aim point d tiles away from an engine of range [minRng, rng] */
  function scatterRadius(d, minRng, rng) {
    var span = (rng - minRng) > 0 ? rng - minRng : 1, k = clamp((d - minRng) / span, 0, 1);
    return T.scatterMin + (T.scatterMax - T.scatterMin) * k;
  }
  /* a uniform random point in the disc of radius S around (ax, ay) */
  function scatterPoint(ax, ay, S) {
    var r = S * Math.sqrt(TREB_RNG.next()), a = TREB_RNG.next() * 6.283185307179586;
    return [ax + Math.cos(a) * r, ay + Math.sin(a) * r];
  }
  /* a building is a big target: a landing point whose footprint is not within the splash is pulled to the nearest footprint point */
  function clampToBuilding(x, y, b, R) {
    var cx = clamp(x, b.tx, b.tx + b.size), cy = clamp(y, b.ty, b.ty + b.size);
    return Math.hypot(cx - x, cy - y) > R - T.bldMargin ? [cx, cy] : [x, y];
  }
  /* where the stone of an engine at (sx, sy) aimed at (gx, gy) really lands. def: DEFS entry (rng, minRng, splash); bld: the targeted building or null.
     mapMax (optional): keep the landing point on the map. */
  function land(sx, sy, gx, gy, def, bld, mapMax) {
    var d = Math.hypot(gx - sx, gy - sy), S = scatterRadius(d, def.minRng || 0, def.rng || 16), p = scatterPoint(gx, gy, S);
    if (bld) p = clampToBuilding(p[0], p[1], bld, def.splash || 1.3);
    if (mapMax > 0) { p[0] = clamp(p[0], 0.5, mapMax - 0.5); p[1] = clamp(p[1], 0.5, mapMax - 0.5); }
    return p;
  }
  /* damage multiplier on the shooter's own side, by engine type */
  function friendlyMul(type) { return type === 'treb' ? T.friendly : T.friendlyOther; }
  /* the toast: true when it should show now (first friendly hit of a fight); `now` is the game clock */
  var lastFF = -1e9;
  function friendlyFire(now) {
    var show = now - lastFF > T.toastEvery; lastFF = now; return show;
  }
  function resetToast() { lastFF = -1e9; }

  root.TREB_ACC = T; root.TREB_RNG = TREB_RNG;
  root.TREBACC = { T: T, RNG: TREB_RNG, scatterRadius: scatterRadius, scatterPoint: scatterPoint, clampToBuilding: clampToBuilding, land: land, friendlyMul: friendlyMul, friendlyFire: friendlyFire, resetToast: resetToast };
})(typeof window !== 'undefined' ? window : this);
