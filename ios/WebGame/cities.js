/* Medieval Ages: CITY LAYOUT GENERATOR for the open world (docs/OVERWORLD_DESIGN.md "Cities", roam slice R1).
 *
 * A plain classic script, no engine access: PE_CITY.layout(site, probe, taken) is a PURE function of the site (id, rank, position) and the terrain
 * probe, so a city is the same on every device and every visit (no Math.random, integer hash only). It returns a list of parts
 * { type, x, y, size, role, axis } in GLOBAL tile coordinates, using only the building art the game already has (house, market, barracks as the
 * nave of a church, tower as its bell tower and the wall towers, stonewall, gate, castle as the keep, farm fields, mill, woodyard on the quay).
 *
 * Rank (the world's `t`): 4 hamlet, 3 town, 2 city, 1 great city. Walls and a gate from a town up. A city on a river or a coast has its quay on the
 * water side: no wall there, a market and wood yards on the bank. The layout is built "virtually" (gate road north-south, quay to the south) and
 * then rotated so the quay faces the real water (or a hashed direction inland) and mirrored by the hash, so no two cities look the same.
 *
 *   probe(x, y) -> 0 water or out of the map, 1 free flat land, 2 land that cannot be built on (rock, slope)
 *   taken       a Set of tile keys (y * G + x) already used by a more important neighbour (its parts and a 1 tile margin)
 *   returns { parts, r (wall half size), ext (half size with suburbs), dir [dx,dy] (the free side, away from the quay), water [dx,dy] | null, rank }
 */
(function (root) {
  'use strict';
  function hash2(a, b, s) {
    var h = (Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263) + Math.imul(s | 0, 2246822519)) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16; return (h >>> 0) / 4294967296;
  }
  function strHash(s) { var h = 2166136261; for (var i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; }

  /* rank -> shape: r = wall half size (0 = no wall), gates = virtual sides with a gate, houses = fill chance, farms and suburbs = counts */
  var RANKS = {
    4: { name: 'Hamlet', r: 0, hr: 5, gates: '', fill: 0.62, farms: 3, burbs: 0, keep: false, church: 0, markets: 0 },
    3: { name: 'Town', r: 8, hr: 8, gates: 'N', fill: 0.78, farms: 4, burbs: 3, keep: false, church: 1, markets: 1, towers: 0 },
    2: { name: 'City', r: 11, hr: 11, gates: 'NS', fill: 0.86, farms: 6, burbs: 6, keep: true, church: 1, markets: 2, towers: 4 },
    1: { name: 'Great city', r: 14, hr: 14, gates: 'NSEW', fill: 0.92, farms: 8, burbs: 10, keep: true, church: 2, markets: 3, towers: 8 }
  };
  function rankOf(t) { return RANKS[t] || RANKS[4]; }
  /* FORTIFIED settlements (docs/FORTIFIED_TOWNS.md): an OPT-IN shape, only when the caller passes site.fort >= 2 (realm.js / fortify.js decide it, a pure function of the site). Without it the layout is byte-for-byte the old one.
     fort 2 = a gate and the two north corner towers; 3 = two gates, four corner towers and the gate towers, and a keep; 4 = four gates, eight towers and a keep. A hamlet / village promoted to fort 2 gets a small wall ring (r 6). */
  var FORT = { 2: { gates: 'N', towers: 1, cornerSel: [0, 1], keep: false }, 3: { gates: 'NS', towers: 4, keep: true }, 4: { gates: 'NSEW', towers: 8, keep: true } };

  /* virtual (x, y) with the quay at +y; mirror x (along the shore), then rotate k quarter turns so +y points at the real water (k: 0 S, 1 W, 2 N, 3 E) */
  function xf(k, mir, x, y, size) {
    var x2 = x + size - 1, y2 = y + size - 1, ax, ay, bx, by, t;
    function rot(px, py) { return k === 0 ? [px, py] : k === 1 ? [-py, px] : k === 2 ? [-px, -py] : [py, -px]; }
    if (mir) { x = -x; x2 = -x2; }                  // mirror along the shore in VIRTUAL space (before the turn), so the quay axis is never flipped
    var a = rot(x, y), b = rot(x2, y2); ax = a[0]; ay = a[1]; bx = b[0]; by = b[1];
    return [Math.min(ax, bx), Math.min(ay, by)];
  }

  function layout(site, probe, taken) {
    var rk = rankOf(site.t), F = Math.min(4, site.fort | 0);
    if (F >= 2) { rk = Object.assign({}, rk, FORT[F]); if (!(rk.r > 0)) Object.assign(rk, { r: 6, hr: 6, fill: 0.7, farms: 3, burbs: 2, church: 0, markets: 1 }); }
    var R = rk.r, HR = rk.hr, cx = site.gx, cy = site.gy, G = site.G || 0;
    var sid = strHash(site.id), parts = [], occ = new Set();
    var i, j, x, y;
    /* where is the water? sum the direction of the water tiles round the site; the dominant axis is the quay side */
    var wx = 0, wy = 0, wn = 0, scan = Math.max(HR, R) + 8;
    for (y = -scan; y <= scan; y += 2) for (x = -scan; x <= scan; x += 2) if (probe(cx + x, cy + y) === 0) { wx += x; wy += y; wn++; }
    var water = null, k = 0;
    if (wn > 6 && Math.hypot(wx, wy) / wn > 3.5) {
      water = [wx / wn, wy / wn];
      k = Math.abs(wy) >= Math.abs(wx) ? (wy > 0 ? 0 : 2) : (wx > 0 ? 3 : 1);
    } else k = Math.floor(hash2(sid, 5, 1) * 4);
    var mir = hash2(sid, 6, 1) < 0.5, quay = !!water && R > 0;
    var dirV = [0, -1], dir = (function () { var p = xf(k, mir, 0, -1, 1); return [p[0], p[1]]; })();   /* the free side (virtual north) in real terms */

    function free(px, py, size, loose) {
      for (var b = 0; b < size; b++) for (var a = 0; a < size; a++) {
        var gx = px + a, gy = py + b;
        if (occ.has(gx + ',' + gy)) return false;
        if (taken && taken.has(gy * G + gx)) return false;
        var pr = probe(gx, gy);
        if (pr !== 1 && !(loose && pr === 2)) return false;   /* a fortified ring may stand on a slope, never in water */
      }
      return true;
    }
    function put(type, vx, vy, size, role, axis, loose) {   // virtual coordinates relative to the centre
      var p = xf(k, mir, vx, vy, size), gx = cx + p[0], gy = cy + p[1];
      if (!free(gx, gy, size, loose)) return false;
      for (var b = 0; b < size; b++) for (var a = 0; a < size; a++) occ.add((gx + a) + ',' + (gy + b));
      var part = { type: type, x: gx, y: gy, size: size, role: role };
      if (axis) { var vertical = axis === 'y'; part.axis = (k & 1) ? (vertical ? 'x' : 'y') : axis; }   // quarter turns swap the wall direction
      parts.push(part); return true;
    }
    function rnd(a, b) { return hash2(a, b, sid); }

    /* a fortified town's ring must stand on land: plan it at the rank's radius, and if the coast or a slope leaves a gap, shrink it until it closes.
       A gap in a wall is a free way in, so a coastal or hilly fortress is a smaller, closed ring rather than a broken big one. On flat ground the
       planned radius fits on the first try: that layout is byte for byte the old one. */
    var loose = F >= 2, FR = R;
    function ringPlan(fr) {
      var gates = rk.gates, hasG = function (s) { return gates.indexOf(s) >= 0 && !(quay && s === 'S'); };
      var G2 = { N: hasG('N'), S: hasG('S'), E: hasG('E'), W: hasG('W') };
      if (quay && gates.indexOf('S') >= 0 && !G2.E && gates.indexOf('E') < 0) G2.E = true;   // a quay city still gets a second gate, on a flank
      /* towers: the corners, and flanking the gates (city and great city) */
      var towerAt = [];
      if (rk.towers) { var cn = [[-fr, -fr], [fr - 1, -fr], [-fr, fr - 1], [fr - 1, fr - 1]]; (rk.cornerSel || [0, 1, 2, 3]).forEach(function (ci) { towerAt.push(cn[ci]); }); }
      if (rk.towers >= 4) { if (G2.N) towerAt.push([-3, -fr], [2, -fr]); if (G2.S) towerAt.push([-3, fr - 1], [2, fr - 1]); if (rk.towers >= 8) { if (G2.E) towerAt.push([fr - 1, -3], [fr - 1, 2]); if (G2.W) towerAt.push([-fr, -3], [-fr, 2]); } }
      var towerCells = new Set(); towerAt.forEach(function (t) { for (var b = 0; b < 2; b++) for (var a = 0; a < 2; a++) towerCells.add((t[0] + a) + ',' + (t[1] + b)); });
      var out = [];
      /* the wall ring (not on the quay side), the gates in the gaps */
      for (var q = -fr; q <= fr; q++) {
        var sides = [['N', q, -fr, 'x'], ['S', q, fr, 'x'], ['W', -fr, q, 'y'], ['E', fr, q, 'y']];
        for (var j2 = 0; j2 < 4; j2++) {
          var s = sides[j2], side = s[0], px = s[1], py = s[2];
          if (quay && side === 'S') continue;
          if (towerCells.has(px + ',' + py)) continue;
          if (G2[side] && (((side === 'N' || side === 'S') && px === 0) || ((side === 'E' || side === 'W') && py === 0))) out.push({ type: 'gate', x: px, y: py, size: 1, role: 'gate', axis: s[3] });
          else out.push({ type: 'stonewall', x: px, y: py, size: 1, role: 'wall', axis: s[3] });
        }
      }
      towerAt.forEach(function (t) { out.push({ type: 'tower', x: t[0], y: t[1], size: 2, role: 'tower' }); });
      return out;
    }
    function freeV(q) { var p = xf(k, mir, q.x, q.y, q.size); return free(cx + p[0], cy + p[1], q.size, loose); }
    if (R > 0) {
      if (loose) { while (FR > 6 && !ringPlan(FR).every(freeV)) FR--; }
      ringPlan(FR).forEach(function (q) { put(q.type, q.x, q.y, q.size, q.role, q.axis, loose); });
    }
    /* the great buildings (placed before the houses so they claim their lots) */
    if (rk.keep) { var kc = [[-FR + 2, -FR + 2], [FR - 3, -FR + 2], [-FR + 2, FR - 3], [FR - 3, FR - 3]]; for (i = 0; i < kc.length && !put('castle', kc[i][0], kc[i][1], 5, 'keep', null, loose); i++); }   // the keep in the north-west of the walls (another corner if the coast is there)
    if (rk.church >= 1) { put('barracks', 3, -R + 2, 3, 'church'); put('tower', 6, -R + 2, 2, 'bell'); }
    if (rk.church >= 2) { put('barracks', 3, -R + 6, 3, 'church'); put('barracks', 6, -R + 5, 3, 'church'); put('tower', 9, -R + 2, 2, 'bell'); }
    if (R === 0) { /* hamlet: a small chapel on the green is a tower stump */ }
    /* the market square: open ground in the middle, the markets round it */
    var mk = [[2, 2], [-4, 2], [2, -4], [-4, -4], [6, 2]];
    for (i = 0; i < rk.markets; i++) put('market', mk[i][0], mk[i][1], 2, 'market');
    /* quay: wood yards and a market on the water side (a river port or a harbour) */
    if (quay) { put('market', -3, R - 3, 2, 'quay'); put('woodyard', 3, R - 2, 2, 'quay'); put('woodyard', -7, R - 2, 2, 'quay'); put('woodyard', 7, R - 3, 2, 'quay'); }
    else if (R === 0 && water) { put('woodyard', 2, 4, 2, 'quay'); }
    if (!R && !water) { /* hamlets away from water have a mill on the edge when the hash says so */ if (rnd(1, 2) < 0.5) put('mill', 3, -3, 2, 'mill'); }
    else if (!R && water) put('mill', -4, 3, 2, 'mill');
    /* houses on a lot grid (pitch 3: a 2 x 2 house and a one tile lane), the two axis streets (3 wide) and the market square kept clear */
    var lim = R > 0 ? R - 2 : HR;
    for (var gy = -lim; gy <= lim - 1; gy += 3) for (var gx = -lim; gx <= lim - 1; gx += 3) {
      if (gx + 1 >= -1 && gx <= 1) continue;                      // the north-south street
      if (gy + 1 >= -1 && gy <= 1) continue;                      // the east-west street
      if (R > 0 && Math.abs(gx + 0.5) < 4.5 && Math.abs(gy + 0.5) < 4.5) continue;   // the market square
      if (R === 0 && Math.abs(gx + 0.5) < 2.5 && Math.abs(gy + 0.5) < 2.5) continue;
      if (rnd(gx + 100, gy + 100) > rk.fill) continue;
      put('house', gx, gy, 2, 'house');
    }
    /* outside the wall: suburbs and the fields (farm sprites), on a ring of lots */
    var out = (R > 0 ? R : HR) + 2, ring = [];
    for (gy = -out - 6; gy <= out + 5; gy += 3) for (gx = -out - 6; gx <= out + 5; gx += 3) {
      var m = Math.max(Math.abs(gx + 0.5), Math.abs(gy + 0.5)); if (m < out || m > out + 6) continue;
      ring.push([gx, gy, rnd(gx + 300, gy + 300)]);
    }
    ring.sort(function (a, b) { return a[2] - b[2]; });
    var burbs = rk.burbs, farms = rk.farms;
    for (i = 0; i < ring.length && (burbs > 0 || farms > 0); i++) {
      var q = ring[i];
      if (burbs > 0 && R > 0 && Math.max(Math.abs(q[0] + 0.5), Math.abs(q[1] + 0.5)) < out + 3) { if (put('house', q[0], q[1], 2, 'house')) burbs--; continue; }
      if (farms > 0) { if (put('farm', q[0], q[1], 2, 'farm')) farms--; }
    }
    var ext = 4;
    parts.forEach(function (q) { ext = Math.max(ext, Math.abs(q.x - cx), Math.abs(q.y - cy), Math.abs(q.x + q.size - 1 - cx), Math.abs(q.y + q.size - 1 - cy)); });
    return { parts: parts, r: R, ext: ext + 1, dir: dir, water: water, rank: rk.name, k: k, fort: F >= 2 ? F : 0 };
  }

  root.PE_CITY = { layout: layout, rankOf: rankOf, RANKS: RANKS, strHash: strHash, extent: function (t) { var r = rankOf(t); return (r.r > 0 ? r.r : r.hr) + 8; } };
})(typeof self !== 'undefined' ? self : this);
