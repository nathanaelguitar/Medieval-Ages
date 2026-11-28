/* Gun and arrow accuracy (docs/OVERWORLD_DESIGN.md "Gun accuracy"). Classic script, no dependencies; the pure functions also load in Node
 * (tests/unit/gunacc.test.cjs). The game touches it in four one-line hooks in index.html:
 *   gunFire()      -> GUNACC.fire(u,t)         a gunner's shot: on target (the old homing ball) or a MISS lane ball
 *   spawnArrow()   -> GUNACC.arrow(...)        an archer-type shot (roam world only, tuning flag ARROW_MISS): same model, true = it made a lane arrow
 *   updArrow()     -> GUNACC.upd(a,dt)         flies a missed projectile along its lane and hurts the first ENEMY it touches
 *   window.gunHitFactor(type)                  the expected-hit factor for the sim / defence strength (not used by any sim number yet)
 * Rules (owner, 2026-11-21): a miss is NOT deleted, it flies on in a straight lane, so a DENSE MASS still takes the hit; friendly fire is off;
 * gunpowder accuracy depends on the CIV and no tech ever changes it; the archers' Ballistics tech (imperial.js TECH.ballistics) raises ARROW accuracy only.
 * No audio here: a miss makes dust and uses the existing 'arrow_hit' clip when it lands on someone, like any hit. */
(function (root) {
  'use strict';
  var T = {
    /* gun accuracy per CIV: hc = hand cannon / Conquistador (foot or mounted), arq = arquebusier. Arquebus is always better than the hand cannon in a civ.
       por (Portugal) is not in the game yet: its row works the day the civ lands. DEFS.<type>.acc still wins over the table when a unit sets it. */
    GUN_ACC_CIV: {
      por: { hc: 0.78, arq: 0.95 },
      spa: { hc: 0.58, arq: 0.82 },
      fra: { hc: 0.55 },   /* France kept hand cannoneers but never got the arquebusier (Cerignola 1503) */
      ita: { hc: 0.55, arq: 0.80 },
      hre: { hc: 0.68, arq: 0.90 }   /* the Empire made the gunpowder: A tier, just under Portugal */
    },   /* England and Scotland have NO hand guns (owner rule): no row, they never train hand cannoneers or arquebusiers */
    /* who trains the ARQUEBUSIER (Imperial Age): Spain, Portugal, the Empire, Italy; not France, England or Scotland. Hand cannoneers (Castle Age): fra, spa, por, hre, ita. */
    ARQUEBUS: { spa: true, por: true, hre: true, ita: true, fra: false, eng: false, sco: false },
    /* ARTILLERY (the Bombard's cannonball, separate from hand gunpowder): France is the top tier (the Bureau brothers: Formigny 1450, Castillon 1453); the Empire's gun-makers a notch above standard;
       England is BELOW standard (0.60: longbows); Scotland standard (Mons Meg); a civ with no row falls back to 0.70. CIV.fra.artillery is the civ bonus: reload x0.90, +1 range, splash x1.10 (wired in index.html for the Bombard). */
    ART_ACC_CIV: { fra: 0.85, hre: 0.75, spa: 0.70, por: 0.70, ita: 0.70, sco: 0.70, eng: 0.60 }, ART_DEFAULT: 0.70, artFar: 0.7,
    ART_BONUS: { fra: { cdr: 0.90, rng: 1, splash: 1.10 } },
    /* three independent capability flags per civ: handGuns (hand cannoneers, arquebusiers), artillery (land cannons / Bombard), shipGuns (naval guns).
       England and Scotland have NO hand guns (the English leaned on longbows) but do have artillery (Scotland: Mons Meg, the royal gun foundry) and ship guns. */
    CIV_GUNS: { fra: { handGuns: true, artillery: true, shipGuns: true }, spa: { handGuns: true, artillery: true, shipGuns: true }, por: { handGuns: true, artillery: true, shipGuns: true },
      ita: { handGuns: true, artillery: true, shipGuns: true }, hre: { handGuns: true, artillery: true, shipGuns: true },
      eng: { handGuns: false, artillery: true, shipGuns: true }, sco: { handGuns: false, artillery: true, shipGuns: true } },
    /* naval cannons (placeholder: no ship code in the engine yet). base = accuracy at range vs a stationary target; moving = multiplier vs a moving ship / target.
       Best = the Atlantic and Mediterranean powers (S/A: por, spa), good Italian galleys and galleasses (A-: ita), France and England the same standard (0.60), Scotland a bit below (0.55: the Great Michael, 1511, a gunned cannon galleon; still NO land gunpowder),
       the Empire B- (0.58: Hanse cogs and later gunned ships; low priority, the open world rarely needs them except for crossings to England), */
    SHIP_GUN_ACC: { por: { base: 0.80, moving: 0.75 }, spa: { base: 0.78, moving: 0.75 }, ita: { base: 0.72, moving: 0.75 }, fra: { base: 0.60, moving: 0.75 },
      eng: { base: 0.60, moving: 0.75 }, hre: { base: 0.58, moving: 0.75 }, sco: { base: 0.55, moving: 0.75 } },
    GUN_ACC_DEFAULT: { hc: 0.55, arq: 0.80 },
    far: 0.6,               /* accuracy at max range as a share of the point-blank value (linear in between) */
    /* At close range a gun cannot miss (owner: "point blank should just hit"; then "one or two tiles away").
       Inside this radius the shot is a sure hit whatever the target is doing, because there is no line for it to
       leave: a man a stride from the muzzle is not a 58 percent shot. It does not change the model's own
       point-blank value (base at distance 0) and it stops at 2 tiles, so the falloff curve beyond is untouched. */
    pbAt: 2,
    movingTarget: 0.85,     /* x vs a moving target (guns) */
    cover: 0.80,            /* x vs a target in a garrison or tucked against one of its own walls / towers */
    shooterMoving: 0.75,    /* x when the shooter is moving as he fires (gunners stop to shoot, so this is a safety hook) */
    volleyStep: 0.05, volleyMax: 0.15, volleyWindow: 0.5,   /* +0.05 per other gunner of the team on the same target within 0.5 s, max +0.15 */
    devMin: 2, devMax: 8,   /* a miss leaves the line by 2-8 degrees, either side */
    lane: 0.45,             /* the ball's lane (hit radius, tiles) */
    min: 0.05, max: 0.98,
    ARROW_MISS: true,       /* arrows miss too, but only in the roam world (skirmish / campaign / tutorial keep homing arrows) */
    /* ARROWS are real projectiles (roam only). Without Ballistics the archer aims at the target's position NOW; with it he aims at where a constant-velocity target will be
       (lead x N(ball.lead, ball.leadSd) per arrow: the archer judges the target's pace imperfectly). Every arrow has a lateral scatter, sigma(d) = sigma * (0.25 + 1.5 d / rng) tiles (x ball.scatter with Ballistics). It flies at `sp`,
       can only strike once it is `hitFrom` of the way to its aim point (it flies over the ranks in front), hurts the first enemy within `radius` of its path, and
       flies on `extra` tiles past the aim point so a miss can still hit a unit behind. */
    arrow: { sp: 9, sigma: 0.32, radius: 0.5, hitFrom: 0.7, extra: 2.5, ball: { lead: 0.7, leadSd: 0.3, scatter: 0.8 } }
  };
  var clamp = function (v, a, b) { return v < a ? a : v > b ? b : v; };

  /* the RNG hook: the game's rnd() unless a test seeds it (mulberry32) */
  var GUN_RNG = {
    f: null,
    seed: function (s) { var a = s >>> 0; this.f = function () { a = (a + 0x6D2B79F5) >>> 0; var t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; },
    unseed: function () { this.f = null; },
    next: function () { return this.f ? this.f() : (typeof root.rnd === 'function' ? root.rnd() : Math.random()); }
  };

  function volleyBonus(n) { return Math.min(T.volleyMax, T.volleyStep * Math.max(0, n)); }
  /* the pure model. p: base (accuracy at point-blank, stationary target), dist, rng (the shooter's range), far (default T.far), tMoving, cover, sMoving,
     movingMul (default T.movingTarget), volley (number of other gunners on the same target), bonus (additive, a hook for veterancy; techs never feed guns) */
  function accuracy(p) {
    var far = p.far === undefined ? T.far : p.far, rng = p.rng > 0 ? p.rng : 1, k = clamp((p.dist || 0) / rng, 0, 1);
    var a = p.base * (1 - (1 - far) * k);
    if (p.pb > 0 && (p.dist || 0) <= p.pb) return 1;   /* point blank: a sure hit, ahead of every multiplier and the clamp */
    if (p.tMoving) a *= (p.movingMul === undefined ? T.movingTarget : p.movingMul);
    if (p.cover) a *= T.cover;
    if (p.sMoving) a *= T.shooterMoving;
    a += (p.bonus || 0) + volleyBonus(p.volley || 0);
    return clamp(a, T.min, T.max);
  }
  function gunClass(type) { return type === 'arquebusier' || type === 'arc' ? 'arq' : 'hc'; }   /* arc = Portugal's Arcabuzeiro (portugal.js): an arquebus from the Castle Age */
  function gunBase(type, civId, def) {
    if (def && typeof def.acc === 'number') return def.acc;
    var row = T.GUN_ACC_CIV[civId] || T.GUN_ACC_DEFAULT, v = row[gunClass(type)];
    return v === undefined ? T.GUN_ACC_DEFAULT[gunClass(type)] : v;   /* a civ without an arquebus row (France) that is handed one anyway: the default */
  }
  function civArquebus(civId) { return T.ARQUEBUS[civId] === undefined ? false : !!T.ARQUEBUS[civId]; }
  function artBase(civId) { var v = T.ART_ACC_CIV[civId]; return typeof v === 'number' ? v : T.ART_DEFAULT; }
  function civGuns(civId) { var c = typeof root.CIV !== 'undefined' && root.CIV && root.CIV[civId], g = c && c.guns; return g || T.CIV_GUNS[civId] || { handGuns: true, artillery: true, shipGuns: true }; }   /* { handGuns, artillery, shipGuns } */
  var API = { civGuns: civGuns, civArquebus: civArquebus, artBase: artBase, T: T, GUN_RNG: GUN_RNG, accuracy: accuracy, volleyBonus: volleyBonus, gunBase: gunBase, gunClass: gunClass,
    stats: { shots: 0, hits: 0, miss: 0, laneHits: 0, laneBld: 0, friendly: 0, ashots: 0, ahits: 0, amiss: 0 }, roam: null };
  /* safe defaults: a hook can never throw, whatever has or has not loaded (the game side below replaces them) */
  API.artMul = function () { return 1; }; API.artAdd = function () { return 0; }; API.arrow = function () { return false; };
  API.cannon = function (src, ux, uy, d0, L, gx, gy) { return { ux: ux, uy: uy, L: L, tx: gx, ty: gy, miss: false }; };
  API.fire = function (u, t) { spawnArrow(u, t, uatk(u), 'shot'); }; API.upd = function (a) { a.dead = true; };
  if (typeof module !== 'undefined' && module.exports) module.exports = API;
  if (typeof root.document === 'undefined' || typeof root.DEFS === 'undefined' && typeof DEFS === 'undefined') { root.GUNACC = root.GUNACC || API; root.GUN_RNG = GUN_RNG; return; }

  /* ---------------------------------------------------------------- game side (lazy: everything is looked up when called) ---------------------------------------------------------------- */
  function civOf(team) { try { return TEAM_CIV[team]; } catch (_) { return null; } }
  function isGunDef(d) { return !!(d && d.gun); }
  function isRoam() { if (API.roam) return !!API.roam(); try { return !!(root.PE_ROAM && root.PE_ROAM.active); } catch (_) { return false; } }
  function sheltered(t) {   /* garrisoned, or standing against one of its own side's walls / towers / gates */
    if (t.garrisoned) return true;
    if (t.kind !== 'unit') return false;
    for (var i = 0; i < buildings.length; i++) {
      var b = buildings[i];
      if (b.dead || b.team !== t.team || !(b.type === 'stonewall' || b.type === 'tower' || b.type === 'gate' || b.type === 'wall' || b.type === 'palisade')) continue;
      var cx = clamp(t.x, b.tx, b.tx + b.size), cy = clamp(t.y, b.ty, b.ty + b.size);
      if ((cx - t.x) * (cx - t.x) + (cy - t.y) * (cy - t.y) < 1.0) return true;
    }
    return false;
  }
  function volleyCount(t, src) {   /* other gunners of the shooter's team that fired at this target within the window; records this shot */
    var now = time, list = t._gv || (t._gv = []), n = 0, keep = [];
    for (var i = 0; i < list.length; i++) { var e = list[i]; if (Math.abs(now - e.t) <= T.volleyWindow) { keep.push(e); if (e.s !== src && e.team === src.team) n++; } }
    keep.push({ s: src, t: now, team: src.team }); t._gv = keep; return n;
  }
  function gunAcc(u, t, d) {
    var def = DEFS[u.type], base = gunBase(u.type, civOf(u.team), def);
    return accuracy({ base: base, dist: d, rng: urng(u), pb: T.pbAt, tMoving: !!t.moving, cover: sheltered(t), sMoving: !!u.moving, volley: volleyCount(t, u) });
  }
  function isArcher(u) {
    if (!u || u.kind !== 'unit') return false;
    var d = DEFS[u.type]; return !!(d && d.ranged && !d.gun && !d.siege && !d.engine && u.type !== 'springald' && u.type !== 'treb');
  }
  function gauss() { var u = Math.max(1e-9, GUN_RNG.next()), v = GUN_RNG.next(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
  var lastVel = 0;
  function velOf(t) {   /* the target's velocity (tiles / s): a hint (tests, AI), else its path's next waypoint at its speed, else its recent displacement */
    var v = [0, 0];
    if (t._v) v = t._v;
    else if (t.moving) {
      var wp = t.path && t.path[t.pi];
      if (wp) { var dx = wp[0] - t.x, dy = wp[1] - t.y, dl = Math.hypot(dx, dy) || 1, sp = (typeof uspd === 'function' ? uspd(t) : 2); v = [dx / dl * sp, dy / dl * sp]; }
      else if (t._gp && time - t._gp.t > 0.04 && time - t._gp.t < 1.5) v = [(t.x - t._gp.x) / (time - t._gp.t), (t.y - t._gp.y) / (time - t._gp.t)];
    }
    t._gp = { x: t.x, y: t.y, t: time };
    return v;
  }
  function ballistics(u) { return !!(root.PE_IMP && PE_IMP.has && PE_IMP.has(u.team, 'ballistics')); }
  /* an archer's arrow: where it is aimed (current position, or the lead) plus its scatter, flown as a lane projectile */
  function shootArrow(src, t, dmg, kind) {
    var A = T.arrow, ball = ballistics(src), v = velOf(t), sx = src.x, sy = src.y, ax = t.x, ay = t.y, i, ld = ball ? clamp(A.ball.lead + A.ball.leadSd * gauss(), 0, 1.1) : 0;
    if (ball) for (i = 0; i < 2; i++) { var tf = Math.hypot(ax - sx, ay - sy) / A.sp; ax = t.x + v[0] * tf * ld; ay = t.y + v[1] * tf * ld; }
    var dx = ax - sx, dy = ay - sy, d0 = Math.hypot(dx, dy) || 1, rng = urng(src) || 1, ux = dx / d0, uy = dy / d0;
    var sg = A.sigma * (0.25 + 1.5 * Math.min(1.3, d0 / rng)) * (ball ? A.ball.scatter : 1), e = gauss() * sg;
    ax += -uy * e; ay += ux * e; dx = ax - sx; dy = ay - sy; d0 = Math.hypot(dx, dy) || 1; ux = dx / d0; uy = dy / d0;
    var L = d0 + A.extra, jav = kind === 'jav', o = 0.3;
    arrows.push({ kind: jav ? 'jav' : undefined, miss: true, phys: true, x: sx + ux * o, y: sy + uy * o, px: sx, py: sy, ux: ux, uy: uy, tx: ax, ty: ay, L: L, aimD: d0, trav: 0, rem: d0, hitFrom: d0 * A.hitFrom,
      target: null, src: src, sp: A.sp, dmg: dmg, team: src.team, life: L / A.sp + 1.5, dead: false, lane: A.radius, h0: src.kind === 'bld' ? 30 : jav ? 22 : 20, h1: jav ? 12 : 14,
      arc: jav ? Math.min(18, 5 + d0 * 1.8) : Math.min(46, 8 + d0 * 3.6), trail: [], arrowish: true });
  }
  /* the missed projectile: the same arrays and drawing as every arrow/ball, flagged `miss` (updArrow hands it to upd) */
  function spawnMiss(src, t, dmg, kind, dev) {   /* a missed ball: leaves 2-8 degrees off the line and flies on to max range */
    var c = closestPoint(t, src.x, src.y), dx = c[0] - src.x, dy = c[1] - src.y, d0 = Math.hypot(dx, dy) || 1;
    if (dev === undefined) dev = (T.devMin + (T.devMax - T.devMin) * GUN_RNG.next()) * Math.PI / 180 * (GUN_RNG.next() < 0.5 ? -1 : 1);
    var ca = Math.cos(dev), sa = Math.sin(dev), bx = dx / d0, by = dy / d0, ux = bx * ca - by * sa, uy = bx * sa + by * ca, L = urng(src) + 0.5, o = 0.3;
    arrows.push({ kind: kind, miss: true, skip: t, x: src.x + ux * o, y: src.y + uy * o, px: src.x, py: src.y, ux: ux, uy: uy, tx: src.x + ux * L, ty: src.y + uy * L, L: L, trav: 0, rem: L, hitFrom: 0,
      target: null, src: src, sp: 19, dmg: dmg, team: src.team, life: L / 19 + 1.5, dead: false, lane: T.lane, h0: 19, h1: 6, arc: Math.min(5, 1 + d0 * 0.6), trail: [] });
  }
  function artMul(u, k) {   /* the civ's artillery bonus for the Bombard: cdr and splash multipliers (default 1) */
    if (!u || u.type !== 'cannon') return 1; var b = T.ART_BONUS[civOf(u.team)]; return b && b[k] ? b[k] : 1;
  }
  function artAdd(u, k) { if (!u || u.type !== 'cannon') return 0; var b = T.ART_BONUS[civOf(u.team)]; return b && b[k] ? b[k] : 0; }
  /* One fixed 3-draw roll per shot: hit/miss, deviation size, side. A hit discards the last two, so a hit
     and a miss cost the lockstep RNG the same count. Two seats that agree on the state therefore stay on
     the same GUN_RNG stream whatever the outcome, and a divergence cannot be amplified by the branch.
     Lockstep: inside PE_MP.sim Math.random is mp-core's PCG32, seeded by PE_MP.init from the match seed. */
  function shotRoll(acc) {
    var r = GUN_RNG.next(), dev = T.devMin + (T.devMax - T.devMin) * GUN_RNG.next(), sgn = GUN_RNG.next() < 0.5 ? -1 : 1;
    return { hit: r < acc, dev: dev * Math.PI / 180 * sgn };
  }
  function cannon(src, ux, uy, d0, L, gx, gy) {   /* the Bombard's shot: on the aim point, or a miss that deviates 2-8 degrees and ploughs on to max range along its lane */
    var out = { ux: ux, uy: uy, L: L, tx: gx, ty: gy, miss: false };
    var acc = accuracy({ base: artBase(civOf(src.team)), dist: d0, rng: urng(src) || 1, far: T.artFar, pb: T.pbAt });
    API.stats.cshots = (API.stats.cshots || 0) + 1;
    var r = shotRoll(acc);
    if (r.hit) return out;
    var dev = r.dev, ca = Math.cos(dev), sa = Math.sin(dev);
    out.ux = ux * ca - uy * sa; out.uy = ux * sa + uy * ca; out.L = urng(src) + 0.5; out.tx = src.x + out.ux * out.L; out.ty = src.y + out.uy * out.L; out.miss = true;
    API.stats.cmiss = (API.stats.cmiss || 0) + 1; return out;
  }
  function fire(u, t) {   /* a gunner's ball leaves: the decision, then either the old homing ball or a lane ball */
    var S = API.stats, acc = 1;
    if (t.kind === 'unit' && !t.animal) {
      var c = closestPoint(t, u.x, u.y), d = Math.hypot(c[0] - u.x, c[1] - u.y);
      acc = gunAcc(u, t, d);
    }   /* a building (a big target) and a hunted animal are always hit, as before */
    var r = shotRoll(acc);
    S.shots++;
    if (r.hit) { S.hits++; spawnArrow(u, t, uatk(u), 'shot'); } else { S.miss++; spawnMiss(u, t, uatk(u), 'shot', r.dev); }
  }
  function arrow(src, target, dmg, kind) {   /* true = shot as a physical lane arrow (the caller returns); false = the old homing arrow */
    if (!T.ARROW_MISS || kind === 'shot' || !target || target.kind !== 'unit' || target.animal || !isArcher(src) || !isRoam()) return false;
    API.stats.ashots++; shootArrow(src, target, dmg, kind); return true;
  }
  function land(a, x, y) {   /* dust where it comes down: a few particles, no sound */
    if (a.arrowish) { burst(x, y, '#b9a47a', 3, 16); return; }
    burst(x, y, '#b9a47a', 6, 26);
    var s = w2s(x, y); for (var i = 0; i < 3; i++) { var an = rnd(Math.PI * 2); parts.push({ x: s[0], y: s[1] - 2, vx: Math.cos(an) * rnd(6, 18), vy: -rnd(2, 8), g: -6, life: 0, max: rnd(0.5, 0.9), r: rnd(2, 3.4), col: 'rgba(176,160,128,.45)' }); }
  }
  function upd(a, dt) {   /* straight along the lane; the first enemy unit within `lane` of this step's segment takes the shot (damage as a normal hit), else an enemy building, else dust */
    a.px = a.x; a.py = a.y;
    var st = Math.min(a.sp * dt, a.L - a.trav), nx = a.x + a.ux * st, ny = a.y + a.uy * st, R = a.lane, best = null, bk = 1e9, i;
    for (i = 0; i < units.length; i++) {
      var t = units[i];
      if (a.trav + st < a.hitFrom || t.dead || t.garrisoned || t.animal || t.team === a.team || t === a.skip) continue;   /* friendly fire off: only the other team is ever touched */
      var wx = t.x - a.x, wy = t.y - a.y, k = clamp(wx * a.ux + wy * a.uy, 0, st), ex = wx - a.ux * k, ey = wy - a.uy * k;
      if (ex * ex + ey * ey <= R * R && k < bk) { bk = k; best = t; }
    }
    var S = API.stats;
    if (best) { damage(best, a.dmg, a.team, a.src); hitFx(best.x, best.y); playAt('arrow_hit', best.x, best.y, 0.8); if (a.phys) S.ahits++; else S.laneHits++; a.dead = true; return; }
    for (i = 0; a.trav + st >= a.hitFrom && i < buildings.length; i++) {
      var b = buildings[i];
      if (b.dead || b.team === a.team || b.type === 'farm' || b.scenery) continue;
      if (nx > b.tx && nx < b.tx + b.size && ny > b.ty && ny < b.ty + b.size) { damage(b, a.dmg, a.team, a.src); hitFx(nx, ny); S.laneBld++; a.dead = true; return; }
    }
    a.x = nx; a.y = ny; a.trav += st; a.rem = a.phys ? Math.max(0, a.aimD - a.trav) : a.L - a.trav; a.life -= dt;
    if (a.trav >= a.L - 1e-4 || a.life <= 0) { a.tx = a.x; a.ty = a.y; land(a, a.x, a.y); a.dead = true; }
  }
  /* expected-hit factor for the sim / defence strength (stationary target at half range, no volley); 1 for anything that is not a gun */
  function gunHitFactor(type, civId) {
    var d = DEFS[type]; if (!isGunDef(d)) return 1;
    return accuracy({ base: gunBase(type, civId === undefined ? civOf(0) : civId, d), dist: 0.5 * (d.rng || 1), rng: d.rng || 1 });
  }
  API.fire = fire; API.cannon = cannon; API.artMul = artMul; API.artAdd = artAdd; API.arrow = arrow; API.upd = upd; API.gunHitFactor = gunHitFactor; API.sheltered = sheltered; API.velOf = velOf; API.gunAcc = gunAcc; API.isArcher = isArcher;
  try { if (typeof CIV !== 'undefined' && CIV.fra && !CIV.fra.artillery) CIV.fra.artillery = T.ART_BONUS.fra; Object.keys(T.ARQUEBUS).forEach(function (k) { if (CIV[k] && CIV[k].arquebus === undefined) CIV[k].arquebus = T.ARQUEBUS[k]; }); } catch (_) {}
  try { Object.keys(T.CIV_GUNS).forEach(function (k) { if (typeof CIV !== 'undefined' && CIV[k] && CIV[k].guns === undefined) CIV[k].guns = T.CIV_GUNS[k]; }); } catch (_) {}
  root.GUNACC = API; root.GUN_RNG = GUN_RNG; root.gunHitFactor = gunHitFactor; root.civGuns = civGuns; root.civArquebus = civArquebus;
})(typeof window !== 'undefined' ? window : this);
