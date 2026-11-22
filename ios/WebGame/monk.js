/* monk.js: the Monastery's monk (docs/MONASTERY_RELICS.md). A fragile healer with no attack.
 *   - heals ONE wounded friendly soldier within K.healR tiles at K.healRate hp/s (never buildings or siege engines; villagers and other monks too, owner 2026-11-22; villagers can be turned off with K.healVillagers), the most wounded first; the monk is idle or walking to a patient (order {type:'heal'}) while he does it
 *   - an idle monk walks to within K.followDist tiles of the most wounded soldier within K.followSight tiles (never to a spot that is
 *     within K.fleeR tiles of an enemy), and an idle or auto-following monk RUNS from any enemy within K.fleeR tiles
 *   - the player orders it with a right click / tap on a wounded friendly soldier while only monks are selected (tapHeal)
 *   - the light beam is drawn by draw() after the unit pass: a thin pale-gold line with a soft glow, no sound
 * Everything here is a small tunable table (K). The pure helpers (pickTarget, heal, fleeSpot, standSpot) take plain data and are unit
 * tested in tests/unit/monk.test.cjs; the engine glue (pre, idle, order, draw, tapHeal) reads the game's globals at call time.
 * Hooks in index.html: updUnit (pre, case 'idle', case 'heal'), tap (tapHeal), the unit render pass (draw), the Monastery's train button.
 * Not done on purpose: relics (docs/MONASTERY_RELICS.md), AI monks, healing while the army is away in the roam world (the catch-up never heals).
 */
(function (root) {
  'use strict';
  var K = {
    healR: 3,              // tiles: a monk heals a wounded soldier this close
    healRate: 6,           // hp per second
    healVillagers: true,   // villagers are healed too (owner 2026-11-22: monks heal villagers and other monks)
    followSight: 8,        // tiles: an idle monk goes to the most wounded soldier within this
    followDist: 2.5,       // tiles: ... and stops this close to him
    fleeR: 4,              // tiles: an idle or following monk runs from an enemy this close, and never goes to a spot this close to one
    fleeStep: 5,           // tiles: how far one run goes
    calmS: 3,              // seconds after a run before he follows anybody again
    scanS: 0.3,            // seconds between the monk's looks around (the heal itself runs every tick)
    playerMonastery: false, // owner 2026-11-22: players cannot build a Monastery (no build entry, no hotkey, no AI Monastery, no Monk to train); flip to true to bring the building back (skirmish and campaign too)
    stationR: 3,           // tiles from the walls of a MAP monastery (a healing station of the open world, roamenc.js) within which a unit of yours heals
    stationRate: 4,        // hp per second at a station (every unit of yours, villagers and monks too; enemies and bandits never use it)
    stationGarrison: 2,    // x: the garrison bonus (a unit sheltered inside heals faster): skipped, the map monastery cannot be garrisoned yet
    mercAge: 3,            // the Monk joins every mercenary camp's hire list from this age (Castle Age)
    mercN: 2,              // a hired squad is two monks ...
    mercPrice: 170,        // ... for this much gold (85 each; the trained Monk cost 100); Italy's civ.merc discount is applied by roamenc.js like for any camp offer
    beam: false            // draw the healing light line (owner 2026-11-21: no line between the monk and the unit he heals; the heal clip is enough)
  };

  /* ------------------------------------------------------------ pure helpers (plain data: {x, y, hp, maxhp, id}) */
  function dist(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }
  /* the most wounded (lowest hp / maxhp) of the candidates within r tiles of m; ties go to the nearer, then the lower id; null if none is wounded */
  function pickTarget(m, cands, r) {
    var best = null, bf = 2, bd = 0, i, c, f, d;
    for (i = 0; i < cands.length; i++) {
      c = cands[i]; if (!(c.hp < c.maxhp) || !(c.hp > 0)) continue;
      d = dist(m, c); if (d > r) continue;
      f = c.hp / c.maxhp;
      if (best === null || f < bf - 1e-9 || (Math.abs(f - bf) <= 1e-9 && (d < bd - 1e-9 || (Math.abs(d - bd) <= 1e-9 && c.id < best.id)))) { best = c; bf = f; bd = d; }
    }
    return best;
  }
  /* heal t by rate * dt, never above maxhp; returns the hp given */
  function heal(t, rate, dt) { var n = Math.min(t.maxhp, t.hp + rate * dt), g = n - t.hp; t.hp = n; return g; }
  /* the nearest foe within r of the point, or null */
  function nearestFoe(x, y, foes, r) {
    var best = null, bd = r * r, i, f, d;
    for (i = 0; i < foes.length; i++) { f = foes[i]; d = (f.x - x) * (f.x - x) + (f.y - y) * (f.y - y); if (d < bd) { bd = d; best = f; } }
    return best;
  }
  /* where a monk runs: K.fleeStep tiles away from the foes near him; tries the straight-away line first, then fans out 45 degrees at a time.
     ok(x, y) says whether a spot may be stood on; null when nowhere is open */
  function fleeSpot(m, foes, k, ok) {
    var vx = 0, vy = 0, i, f, d, a0, n, s, a, x, y, step = k.fleeStep;
    for (i = 0; i < foes.length; i++) { f = foes[i]; d = Math.hypot(m.x - f.x, m.y - f.y); if (d > k.fleeR || d < 1e-6) continue; vx += (m.x - f.x) / d * (k.fleeR - d + 0.5); vy += (m.y - f.y) / d * (k.fleeR - d + 0.5); }
    if (!vx && !vy) { vx = 1; vy = 0; }
    a0 = Math.atan2(vy, vx);
    for (n = 0; n < 8; n++) {
      s = n % 2 ? -1 : 1; a = a0 + s * Math.ceil(n / 2) * Math.PI / 4;
      x = m.x + Math.cos(a) * step; y = m.y + Math.sin(a) * step;
      if (ok(x, y)) return { x: x, y: y };
    }
    return null;
  }
  /* where an idle monk stands to heal t: followDist from him, on the monk's own side, pushed to the far side of t from the nearest foe if there is one */
  function standSpot(t, m, foes, k) {
    var f = nearestFoe(t.x, t.y, foes, 99), dx, dy, L;
    if (f) { dx = t.x - f.x; dy = t.y - f.y; } else { dx = m.x - t.x; dy = m.y - t.y; }
    L = Math.hypot(dx, dy); if (L < 1e-6) { dx = 1; dy = 0; L = 1; }
    return { x: t.x + dx / L * k.followDist, y: t.y + dy / L * k.followDist };
  }

  /* a unit of team `team` that a station may heal: alive, in the open, wounded, not an animal / building / siege engine (ok(u) is the engine's own check, default yes) */
  function stationUnit(u, team, ok) {
    return !!u && u.kind === 'unit' && u.team === team && !u.dead && !u.garrisoned && !u.animal && u.hp > 0 && u.hp < u.maxhp && (!ok || ok(u));
  }
  /* is u within stationR tiles of the WALLS of station b (centre cx, cy; size tiles square)? */
  function inStation(u, b, k) { return Math.hypot(u.x - b.cx, u.y - b.cy) - (b.size || 3) / 2 <= k.stationR; }
  /* one tick of every healing station: heals each wounded unit of the player's team (0) near any station by stationRate * dt (once per unit, never above maxhp);
     fx(u) is called for every unit healed (the sparkle). Returns the hp given in all. */
  function stationTick(list, stations, dt, fx, k, ok) {
    var i, j, u, n = 0; k = k || K; ok = ok || function (x) { var D = typeof DEFS !== 'undefined' ? DEFS[x.type] : null; return !D || (!D.engine && !D.size); };
    for (i = 0; i < list.length; i++) {
      u = list[i]; if (!stationUnit(u, 0, ok)) continue;
      for (j = 0; j < stations.length; j++) if (!stations[j].dead && inStation(u, stations[j], k)) { n += heal(u, k.stationRate, dt); if (fx) fx(u); break; }
    }
    return n;
  }
  /* the Monk's entry in a mercenary camp's hire list, from the Castle Age: [{type, n, price}] (a list so callers can concat it) */
  function mercOffer(age, k) { k = k || K; return age >= k.mercAge ? [{ type: 'monk', n: k.mercN, price: k.mercPrice }] : []; }

  /* ------------------------------------------------------------ engine glue */
  var isMonk = function (u) { return u && u.kind === 'unit' && u.type === 'monk'; };
  function healable(m, u) {
    var D;
    if (!u || u === m || u.dead || u.garrisoned || u.kind !== 'unit' || u.team !== m.team || u.animal) return false;
    D = DEFS[u.type]; if (!D || D.engine || D.size) return false;
    if (u.type === 'vill' && !K.healVillagers) return false;
    return u.hp > 0 && u.hp < u.maxhp;
  }
  function foesOf(m) {
    var out = [], i, u, D;
    for (i = 0; i < units.length; i++) {
      u = units[i]; if (u.dead || u.garrisoned || u.team === m.team) continue;
      D = DEFS[u.type]; if (!D || D.engine || D.size || !(D.atk > 0)) continue;
      out.push(u);
    }
    return out;
  }
  function candidates(m, r) {
    var out = [], i, u;
    for (i = 0; i < units.length; i++) { u = units[i]; if (healable(m, u) && dist(m, u) <= r) out.push(u); }
    return out;
  }
  function st(u) { return u._mk || (u._mk = { scan: 0, calm: 0, beam: null, beamT: -9 }); }

  /* called every tick for every monk, before the order switch in updUnit: orders a monk cannot follow are dropped, he runs from foes when he is
     idle or auto-following, and he heals (idle, or following / ordered to a patient) */
  function pre(u, dt) {
    var s = st(u), o = u.order, foes, tgt, spot, i;
    if (u.dead || u.garrisoned) return;
    if (o.type !== 'idle' && o.type !== 'move' && o.type !== 'heal') { u.order = o = { type: 'idle' }; u.path = null; u.nT = 0; }
    if (K.fleeR > 0 && (o.type === 'idle' || (o.type === 'heal' && o.auto))) {
      s.scan -= dt;
      if (s.scan <= 0) {
        s.scan = K.scanS; foes = foesOf(u);
        if (nearestFoe(u.x, u.y, foes, K.fleeR)) {
          spot = fleeSpot(u, foes, K, function (x, y) { return x > 0.5 && y > 0.5 && x < MAP - 0.5 && y < MAP - 0.5 && passable(Math.floor(x), Math.floor(y), u.team); });
          s.calm = time + K.calmS;
          if (spot) { u.order = o = { type: 'move', flee: true }; u.nT = 0; setPath(u, spot.x, spot.y); }
        }
      }
    }
    s.beam = null;
    if (!(o.type === 'idle' || o.type === 'heal' || (o.type === 'move' && o.rg))) return;   // (a monk walking with the army on a long march heals as he goes)
    tgt = o.type === 'heal' && o.target && healable(u, o.target) && dist(u, o.target) <= K.healR ? o.target : null;
    if (!tgt) tgt = pickTarget(u, candidates(u, K.healR), K.healR);
    if (!tgt) return;
    heal(tgt, K.healRate, dt);
    s.beam = tgt; s.beamT = time; u.workClip = 'heal'; u.workT = time;
    u.face = (tgt.x - tgt.y) - (u.x - u.y) >= 0 ? 1 : -1;
  }
  /* case 'idle' in updUnit: no fighting; a monk with nobody in reach walks to the most wounded soldier in sight */
  function idle(u, dt) {
    var s = st(u), foes, c, spot, t, i;
    if (s.beam && s.beam.hp < s.beam.maxhp) return;     // healing now: stand
    if (time < s.calm) return;
    s.scan2 = (s.scan2 || 0) - dt; if (s.scan2 > 0) return;
    s.scan2 = K.scanS;
    c = candidates(u, K.followSight); foes = null;
    while (c.length) {
      t = pickTarget(u, c, K.followSight); if (!t) return;
      foes = foes || foesOf(u); spot = standSpot(t, u, foes, K);
      if (!nearestFoe(spot.x, spot.y, foes, K.fleeR) && !nearestFoe(t.x, t.y, foes, K.fleeR - K.followDist)) { u.order = { type: 'heal', target: t, auto: true }; u.path = null; u.nT = 0; return; }
      c.splice(c.indexOf(t), 1);
    }
  }
  /* case 'heal' in updUnit: walk to within followDist of the patient; the heal itself is in pre */
  function order(u, dt) {
    var o = u.order, t = o.target, d, foes;
    if (!t || !healable(u, t)) { u.order = { type: 'idle' }; u.path = null; return; }
    d = dist(u, t);
    if (d <= K.followDist) { u.path = null; return; }
    if (o.auto) {   // the way has turned dangerous: let him go
      foes = foesOf(u);
      if (nearestFoe(t.x, t.y, foes, K.fleeR - K.followDist)) { u.order = { type: 'idle' }; u.path = null; st(u).calm = time + K.calmS; return; }
    }
    if (time > u.nT || !u.path) { u.nT = time + 0.5; setPath(u, t.x, t.y); }
    if (u.path) followPath(u, dt);
  }
  /* tap / right-click on a wounded friendly soldier while only monks are selected: heal him */
  function tapHeal(e) {
    var all = selUnits(0), ms = all.filter(isMonk);
    if (!ms.length || ms.length !== all.length || !e || e.kind !== 'unit' || e.team !== 0 || !healable(ms[0], e)) return false;
    ms.forEach(function (m) { m.oq = null; m.order = { type: 'heal', target: e }; m.path = null; m.nT = 0; });
    ping(e.x, e.y, '#f2d98a'); sfx('ok');
    return true;
  }
  /* the healing light, after the unit pass: a pale-gold line with a soft glow from the monk's hands to the patient's chest; fades in a little */
  function draw(c, w2s, now) {
    var i, u, s, a, b, k, al;
    var ph = typeof DIR_UNIT !== 'undefined' && DIR_UNIT.monk === 'villager';   // PLACEHOLDER art (the villager's set): a small gold cross over the head so a monk reads as a monk
    if (ph) for (i = 0; i < units.length; i++) {
      u = units[i]; if (u.type !== 'monk' || u.dead || u.garrisoned) continue;
      a = w2s(u.x, u.y); c.save(); c.strokeStyle = '#1b140d'; c.lineWidth = 3.2; c.lineCap = 'round';
      for (k = 0; k < 2; k++) { if (k) { c.strokeStyle = '#f0d27a'; c.lineWidth = 1.5; } c.beginPath(); c.moveTo(a[0], a[1] - 41); c.lineTo(a[0], a[1] - 33); c.moveTo(a[0] - 3, a[1] - 38); c.lineTo(a[0] + 3, a[1] - 38); c.stroke(); }
      c.restore();
    }
    if (!K.beam) return;
    for (i = 0; i < units.length; i++) {
      u = units[i]; if (u.type !== 'monk' || u.dead || u.garrisoned || !(s = u._mk) || !s.beam || now - s.beamT > 0.25 || s.beam.dead) continue;
      a = w2s(u.x, u.y); b = w2s(s.beam.x, s.beam.y);
      al = 0.75 + 0.25 * Math.sin(now * 7 + u.id);
      c.save(); c.lineCap = 'round'; c.globalCompositeOperation = 'lighter';
      for (k = 0; k < 2; k++) {
        c.strokeStyle = k ? 'rgba(255,238,170,' + (0.9 * al) + ')' : 'rgba(255,220,130,' + (0.13 * al) + ')';
        c.lineWidth = k ? 1.2 : 5;
        c.beginPath(); c.moveTo(a[0], a[1] - 15); c.lineTo(b[0], b[1] - 11); c.stroke();
      }
      c.fillStyle = 'rgba(255,240,180,' + (0.25 * al) + ')'; c.beginPath(); c.arc(b[0], b[1] - 11, 5, 0, 7); c.fill();
      c.restore();
    }
  }

  root.PE_MONK = { K: K, stationUnit: stationUnit, inStation: inStation, stationTick: stationTick, mercOffer: mercOffer, pre: pre, idle: idle, order: order, tapHeal: tapHeal, draw: draw, healable: healable,
    pickTarget: pickTarget, heal: heal, nearestFoe: nearestFoe, fleeSpot: fleeSpot, standSpot: standSpot };
})(typeof window !== 'undefined' ? window : this);
