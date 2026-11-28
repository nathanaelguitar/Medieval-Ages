/* Medieval Ages: ENTER A SETTLEMENT (overworld slice 3, behind the hidden World flag; docs/OVERWORLD_DESIGN.md).
 *
 * A plain classic script. overworld.js calls PE_VILLAGE.enter(spec) when the army enters a settlement. This opens a playable village on the
 * EXISTING skirmish engine (no new engine): a 56x56 map generated deterministically from the settlement id and the terrain around its world
 * cell, a Town Center and villagers for the player, a peaceful start, and (only if the settlement is held by a rival realm) a quiet neighbour.
 * Terrain placement draws from a seeded generator (mulberry32 of the id); Math.random is swapped for it only while the map is generated, so
 * gameplay randomness elsewhere is untouched. The village is saved with SaveV1 into its own slot 'pe_save_v1:s<id>' (autosave is routed there
 * while inside, see autosaveNow in index.html); Back saves it and reloads the page, which returns to the overworld walk view at the same spot
 * (a reload is the clean way to drop every engine timer; localStorage pe_ow_return asks overworld.js to reopen itself).
 *
 *   window.PE_VILLAGE  enter(spec) back() active() slot() info() generate(spec) (test hook: map checksum only, no start)
 *   spec = { id, name, t (rank 1 great city .. 4 market town), k (region), civ, foe (civ or null), p: {sea, sd:[x,y], river, forest, hills, mtn, lake} }
 */
(function (root) {
  'use strict';
  var doc = root.document, V = null;
  function tt(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function hash(str) { var h = 2166136261; for (var i = 0; i < str.length; i++) h = Math.imul(h ^ str.charCodeAt(i), 16777619) >>> 0; return h; }
  function mulberry(a) {
    return function () { a |= 0; a = a + 0x6D2B79F5 | 0; var t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  }
  var FOE_DEF = { sco: 'eng', eng: 'sco', fra: 'eng', spa: 'fra', hre: 'fra', por: 'spa', ita: 'fra' };
  /* size and wealth by rank: 4 = hamlet (market town), 3 = town, 2 = city, 1 = great city */
  /* AoE style (owner, 2026-11-20): every village starts exactly like a skirmish in the Feudal Age: a Town Center, 5 villagers and the standard
     starting stock, and the player builds everything else. The rank only changes how rich the land around it is (`rich` scales the gold and
     stone patches and the number of tree groves), never what the player starts with. */
  var START_RES = { w: 350, f: 600, g: 250, s: 100 };
  var RANKS = {
    4: { vills: 5, houses: 0, farms: 0, extra: [], res: START_RES, foeV: 2, rich: 0.8 },
    3: { vills: 5, houses: 0, farms: 0, extra: [], res: START_RES, foeV: 3, rich: 1.0 },
    2: { vills: 5, houses: 0, farms: 0, extra: [], res: START_RES, foeV: 3, rich: 1.3 },
    1: { vills: 5, houses: 0, farms: 0, extra: [], res: START_RES, foeV: 4, rich: 1.6 }
  };
  var C = 28;   /* MAP / 2 (56); MAP is not defined yet when this script loads */

  function clearWorld() {
    units = []; buildings = []; resources = []; arrows = []; parts = []; texts = [];
    resMap.clear(); gateAt.clear(); stakeAt.clear();
    selection = []; groups.length = 0; sheepSel = []; stains = []; corpses = [];
    placing = null; box = null; groundPick = false; garrisonPick = false; selArm = false;
    if (T.on && typeof tutEnd === 'function') { try { tutEnd(true); } catch (e) {} }
    T.on = false;
    tiles.fill(0); decor.fill(0); waterD.fill(0); elev.fill(0); grid.fill(1);
    if (typeof mapRev === 'number') mapRev++;   /* the walkable grid was cleared and will be rebuilt */
    for (var i = 0; i < MAP * MAP; i++) tileCol[i] = undefined;
    FOG = null; uid = 1; time = 0;
  }

  function fits(tx, ty, sz, pad) {
    for (var j = ty - pad; j < ty + sz + pad; j++) for (var i = tx - pad; i < tx + sz + pad; i++) {
      if (i < 2 || j < 2 || i > MAP - 3 || j > MAP - 3) return false;
      var k = j * MAP + i;
      if (tiles[k] >= 2 || grid[k] !== 1 || elev[k] !== 0 || resMap.has(k)) return false;
    }
    return true;
  }
  function waterNear(cx, cy, r) {
    var n = 0;
    for (var j = Math.floor(cy - r); j <= cy + r; j++) for (var i = Math.floor(cx - r); i <= cx + r; i++) if (i >= 0 && j >= 0 && i < MAP && j < MAP && tiles[j * MAP + i] === 2) n++;
    return n;
  }
  function setWater(x, y, depth) {
    if (x < 0 || y < 0 || x >= MAP || y >= MAP) return;
    var k = y * MAP + x; tiles[k] = 2; tileCol[k] = '#3c6ea0'; waterD[k] = clamp(Math.round(depth), 40, 255); grid[k] = 0;
    if (typeof mapRev === 'number') mapRev++;   /* new water closes a tile: cached reachability must be dropped */
  }

  /* ---- terrain from the world cell's profile ---- */
  function groundAndWater(R, P, ox, oy, pref) {
    var x, y, k, i, n;
    for (y = 0; y < MAP; y++) for (x = 0; x < MAP; x++) { k = y * MAP + x; tiles[k] = 0; tileCol[k] = grassPick(x + ox, y + oy); }
    n = 5 + Math.round((P.hills || 0) * 10 + (P.mtn || 0) * 10);                 // dirt patches: drier ground in hill country
    for (i = 0; i < n; i++) {
      x = (R() * MAP) | 0; y = (R() * MAP) | 0;
      for (var s = 0; s < 24; s++) { if (x > 1 && y > 1 && x < MAP - 1 && y < MAP - 1) { tiles[y * MAP + x] = 1; tileCol[y * MAP + x] = dirtPick(x, y); } x += ((R() * 3) | 0) - 1; y += ((R() * 3) | 0) - 1; }
    }
    if (P.sea > 0.04 && P.sd) {                                                  // coast: the sea lies the way the real sea lies
      var sd = P.sd, depth = 3 + Math.min(1, P.sea) * 8, ph = R() * 6.28;
      for (y = 0; y < MAP; y++) for (x = 0; x < MAP; x++) {
        var pr = (x + 0.5 - C) * sd[0] + (y + 0.5 - C) * sd[1], al = -(x - C) * sd[1] + (y - C) * sd[0];
        var edge = C - 0.5 - depth + (vnoise((x + ox) * 0.12, (y + oy) * 0.12, 9) - 0.5) * 7 + Math.sin(al * 0.3 + ph) * 1.5;
        if (pr > edge) setWater(x, y, 70 + (pr - edge) * 28);
      }
    }
    if (P.river) {                                                               // a river between the two ends, with two fords
      var w = P.river >= 2 ? 2.1 : 1.4, dx = C - pref[0], dy = C - pref[1], L = Math.hypot(dx, dy) || 1; dx /= L; dy /= L;
      var qx = C + dx * Math.min(10, L * 0.5), qy = C + dy * Math.min(10, L * 0.5), ux = -dy, uy = dx;
      var A = 2 + R() * 3.5, f = 0.09 + R() * 0.07, ph2 = R() * 6.28, fa = -16 + R() * 10, fb = 6 + R() * 12;
      for (var s2 = -60; s2 <= 60; s2 += 0.4) {
        if (Math.abs(s2 - fa) < 2.4 || Math.abs(s2 - fb) < 2.4) continue;
        var px = qx + ux * s2 + dx * A * Math.sin(s2 * f + ph2), py = qy + uy * s2 + dy * A * Math.sin(s2 * f + ph2);
        for (y = Math.floor(py - w - 1); y <= py + w + 1; y++) for (x = Math.floor(px - w - 1); x <= px + w + 1; x++) {
          var d = Math.hypot(x + 0.5 - px, y + 0.5 - py); if (d <= w) setWater(x, y, 255 * (1 - d / (w + 0.5)));
        }
      }
    }
    if (P.lake || (!P.sea && !P.river && R() < 0.6)) {                           // a pond (or the lake of lake country)
      var rad = P.lake ? 3.6 : 2.4, lx = C - (pref[0] - C) * 0.8 + (R() - 0.5) * 8, ly = C - (pref[1] - C) * 0.8 + (R() - 0.5) * 8;
      for (y = 0; y < MAP; y++) for (x = 0; x < MAP; x++) { var d2 = dist2(x + 0.5, y + 0.5, lx, ly); if (d2 < rad * rad + R() * 2) setWater(x, y, 255 * (1 - Math.sqrt(d2) / rad)); }
    }
    for (y = 0; y < MAP; y++) for (x = 0; x < MAP; x++) {                        // beaches and banks
      k = y * MAP + x; if (tiles[k] > 1) continue;
      var wet = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(function (d3) { var a = x + d3[0], b = y + d3[1]; return a >= 0 && b >= 0 && a < MAP && b < MAP && tiles[b * MAP + a] === 2; });
      if (!wet) continue;
      if (R() < 0.6 || P.sea > 0.04) { tiles[k] = 3; tileCol[k] = SAND[(R() * SAND.length) | 0]; } else { tiles[k] = 1; tileCol[k] = dirtPick(x, y); }
    }
    for (k = 0; k < MAP * MAP; k++) { if (tiles[k] !== 0) { decor[k] = 0; continue; } var r = R(); decor[k] = r < 0.11 ? 1 : r < 0.16 ? 2 : r < 0.19 ? 3 : r < 0.22 ? 4 : r < 0.242 ? 5 : r < 0.262 ? 6 : 0; }
  }
  function findSite(sz, pad, pref, avoid) {                                      // the free spot nearest the preferred one, away from water and from `avoid`
    var best = null, bc = 1e9;
    for (var ty = 5; ty < MAP - 5 - sz; ty++) for (var tx = 5; tx < MAP - 5 - sz; tx++) {
      if (!fits(tx, ty, sz, pad)) continue;
      var cx = tx + sz / 2, cy = ty + sz / 2, c = Math.hypot(cx - pref[0], cy - pref[1]) + 2.5 * waterNear(cx, cy, 5);
      if (avoid && Math.hypot(cx - avoid[0], cy - avoid[1]) < 24) c += 200;
      if (c < bc) { bc = c; best = [tx, ty]; }
    }
    return best;
  }
  function hills(R, P, tcs) {
    var n = Math.round((P.hills || 0) * 6 + (P.mtn || 0) * 8) + (R() < 0.5 ? 1 : 0);
    for (var h = 0; h < n; h++) {
      var cx = 4 + R() * (MAP - 8), cy = 4 + R() * (MAP - 8), rad = 3.5 + R() * 2.5 + (P.mtn || 0) * 2;
      for (var y = Math.max(1, Math.floor(cy - rad - 2)); y <= Math.min(MAP - 2, cy + rad + 2); y++) for (var x = Math.max(1, Math.floor(cx - rad - 2)); x <= Math.min(MAP - 2, cx + rad + 2); x++) {
        var k = y * MAP + x; if (elevBlocked(x, y)) continue;
        if (tcs.some(function (t) { return Math.hypot(x + 0.5 - t[0], y + 0.5 - t[1]) < 10; })) continue;   // the ground round each Town Center stays flat
        if ([[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1], [1, -1], [-1, 1]].some(function (d) { var nx = x + d[0], ny = y + d[1]; return nx < 1 || ny < 1 || nx > MAP - 2 || ny > MAP - 2 || tiles[ny * MAP + nx] === 2 || tiles[ny * MAP + nx] === 3; })) continue;
        var dd = Math.hypot(x + 0.5 - cx, y + 0.5 - cy) + (vnoise(x * 0.4, y * 0.4, 6) - 0.5) * 2.2;
        if (dd > rad) continue;
        elev[k] = dd < rad * 0.45 ? 2 : 1;
      }
    }
    clampElev();
  }

  /* ---- placement ---- */
  function place(R, team, type, near, rmin, rmax) {
    var sz = DEFS[type].size, cx = near.cx, cy = near.cy;
    for (var a = 0; a < 500; a++) {
      var ang = R() * 6.2832, r = rmin + R() * (rmax - rmin), tx = Math.round(cx + Math.cos(ang) * r - sz / 2), ty = Math.round(cy + Math.sin(ang) * r - sz / 2);
      if (fits(tx, ty, sz, 1)) return mkBuilding(team, type, tx, ty, true);
    }
    for (var rr = rmin; rr < 24; rr++) for (var j = -rr; j <= rr; j++) for (var i = -rr; i <= rr; i++) { var tx2 = Math.round(cx + i - sz / 2), ty2 = Math.round(cy + j - sz / 2); if (fits(tx2, ty2, sz, 1)) return mkBuilding(team, type, tx2, ty2, true); }
    return null;
  }
  function okRes(x, y) { var k = y * MAP + x; return x >= 2 && y >= 2 && x < MAP - 2 && y < MAP - 2 && tiles[k] < 2 && grid[k] === 1 && !nearBldRaw(x, y) && !resMap.has(k); }
  function put(kind, x, y, amt) { var k = y * MAP + x, r = { kind: kind, tx: x, ty: y, gx: x + 0.5, gy: y + 0.5, amt: amt, dead: false }; resources.push(r); resMap.set(k, r); grid[k] = 0; if (typeof mapRev === 'number') mapRev++; }
  function putAnimal(R, kind, x, y, amt) {
    var r = { kind: kind, tx: x, ty: y, gx: x + 0.5, gy: y + 0.5, amt: amt, amt0: amt, dead: false, animal: true, hx: x + 0.5, hy: y + 0.5, wt: rnd(1, 4), wax: 0, way: 0, face: R() < 0.5 ? 1 : -1, flee: 0, fx: 0, fy: 0 };
    if (kind === 'boar') { r.hp = r.maxhp = 60; r.bite = 0; }
    resources.push(r);
  }
  function around(R, cx, cy, rmin, rmax, tries, f) {                              // call f(x,y) on the first spot in the ring where it returns true
    for (var i = 0; i < tries; i++) { var a = R() * 6.2832, r = rmin + R() * (rmax - rmin), x = Math.round(cx + Math.cos(a) * r), y = Math.round(cy + Math.sin(a) * r); if (x > 2 && y > 2 && x < MAP - 3 && y < MAP - 3 && f(x, y)) return true; }
    return false;
  }
  function patch(R, kind, amt, cx, cy, rmin, rmax) {                              // a 2x2 deposit
    return around(R, cx, cy, rmin, rmax, 200, function (x, y) {
      var cells = [[x, y], [x + 1, y], [x, y + 1], [x + 1, y + 1]];
      if (!cells.every(function (c) { return okRes(c[0], c[1]); })) return false;
      cells.forEach(function (c) { put(kind, c[0], c[1], amt); }); return true;
    });
  }
  function trees(R, cx, cy, n) {
    var placed = 0;
    for (var i = 0; i < n * 4 && placed < n; i++) { var x = Math.round(cx) + ((R() * 7) | 0) - 3, y = Math.round(cy) + ((R() * 7) | 0) - 3; if (!okRes(x, y) || dist2(x, y, cx, cy) > 11) continue; put('tree', x, y, 100); placed++; }
  }
  function homeRes(R, tcb) {
    var cx = tcb.cx, cy = tcb.cy;
    around(R, cx, cy, 6, 9, 200, function (x, y) { var c = [[x, y], [x + 1, y], [x, y + 1], [x + 1, y + 1], [x - 1, y]]; if (!c.every(function (q) { return okRes(q[0], q[1]); })) return false; c.forEach(function (q) { put('berry', q[0], q[1], 150); }); return true; });
    patch(R, 'stone', 500, cx, cy, 7, 11); patch(R, 'gold', 400, cx, cy, 8, 13);
    for (var i = 0; i < 2; i++) around(R, cx, cy, 6, 13, 60, function (x, y) { if (!okRes(x, y)) return false; trees(R, x, y, 14); return true; });
  }

  /* the whole map: terrain, Town Centers, buildings, resources, units. Math.random is the seeded generator for the duration. */
  function generate(spec) {
    var rand = mulberry(hash('ma-village:' + spec.id)), realRandom = Math.random;
    Math.random = rand;
    try {
      var P = spec.p || {}, rk = RANKS[spec.t] || RANKS[3], R = rand, ox = R() * 300, oy = R() * 300;
      clearWorld();
      var pa = R() * 6.2832, pref = P.sea > 0.04 && P.sd ? [C - P.sd[0] * 11 + (R() - 0.5) * 6, C - P.sd[1] * 11 + (R() - 0.5) * 6] : [C + Math.cos(pa) * 11, C + Math.sin(pa) * 11];
      pref = [clamp(pref[0], 9, MAP - 10), clamp(pref[1], 9, MAP - 10)];
      groundAndWater(R, P, ox, oy, pref);
      var s0 = findSite(3, 3, pref, null), foePref = [MAP - pref[0], MAP - pref[1]], s1 = spec.foe ? findSite(3, 3, foePref, [s0[0] + 1.5, s0[1] + 1.5]) : null;
      if (!s0) throw new Error('no site for a Town Center');
      hills(R, P, [[s0[0] + 1.5, s0[1] + 1.5]].concat(s1 ? [[s1[0] + 1.5, s1[1] + 1.5]] : []));
      var tc = mkBuilding(0, 'tc', s0[0], s0[1], true), i, b;
      var rest = rk.extra, order = [];
      for (i = 0; i < rk.houses; i++) order.push('house');
      for (i = 0; i < rk.farms; i++) order.push('farm');
      order = order.concat(rest);
      order.forEach(function (type) { place(R, 0, type, tc, type === 'farm' ? 4.5 : 4, type === 'house' ? 8 : 10); });
      var ftc = null;
      if (s1) { ftc = mkBuilding(1, 'tc', s1[0], s1[1], true); place(R, 1, 'house', ftc, 4, 8); }
      ptc = tc; etc = ftc;
      homeRes(R, tc); if (ftc) homeRes(R, ftc);
      var nForest = Math.max(3, Math.round((3 + (P.forest || 0) * 9) * rk.rich));
      for (i = 0; i < nForest; i++) around(R, C, C, 4, 24, 60, function (x, y) { if (!okRes(x, y)) return false; trees(R, x, y, 14 + ((R() * 4) | 0)); return true; });
      patch(R, 'gold', Math.round(400 * rk.rich), C, C, 6, 22); patch(R, 'stone', Math.round(500 * rk.rich), C, C, 6, 22);
      for (i = 0; i < 3; i++) around(R, C, C, 8, 22, 60, function (x, y) { if (!okRes(x, y)) return false; [[0, 0], [1, 0], [0, 1]].forEach(function (d) { if (okRes(x + d[0], y + d[1])) putAnimal(R, 'boar', x + d[0], y + d[1], 300); }); return true; });
      for (i = 0; i < 2; i++) around(R, C, C, 8, 22, 60, function (x, y) { if (!okRes(x, y)) return false; [[0, 0], [1, 0], [0, 1], [1, 1]].forEach(function (d) { if (okRes(x + d[0], y + d[1])) putAnimal(R, 'sheep', x + d[0], y + d[1], 120); }); return true; });
      var kinds = ['berry', 'tree', 'berry', 'tree', 'gold', 'tree', 'berry', 'boar', 'tree', 'stone', 'tree', 'berry'];
      for (i = 0; i < rk.vills; i++) {
        var s = freeTileAround(tc), u = mkUnit(0, 'vill', s[0] + 0.5, s[1] + 0.5), r = findResByKind(kinds[i % kinds.length], s[0], s[1], 22); if (r) setGather(u, r);
      }
      if (ftc) for (i = 0; i < rk.foeV; i++) {
        var s2 = freeTileAround(ftc), u2 = mkUnit(1, 'vill', s2[0] + 0.5, s2[1] + 0.5), r2 = findResByKind(['tree', 'berry', 'gold', 'boar'][i % 4], s2[0], s2[1], 20); if (r2) setGather(u2, r2);
      }
      recalcPop();
      res[0] = Object.assign({}, rk.res); level = 1; LV = LEVELS[0];
      res[1] = { w: Math.round(350 * LV.res), f: Math.round(350 * LV.res), g: Math.round(220 * LV.res), s: Math.round(220 * LV.res) };
      AGE[0] = ageFloor(V && V.keep); AGE[1] = 2; ai.t = 0; ai.wave = LV.wave;   // the roam world's age is the player's: an instance never lowers it (the foe starts Feudal as ever)
      var grace = ((root.PE_OW && root.PE_OW.tune && root.PE_OW.tune.graceMin) || 45) * 60;   // peaceful start: nothing attacks in the grace period
      ai.next = time + grace; delete ai.siegeOn;
      return true;
    } finally { Math.random = realRandom; }
  }

  /* ---- enter / back ---- */
  function css() {
    if (doc.getElementById('vlCss')) return;
    var st = doc.createElement('style'); st.id = 'vlCss';
    st.textContent = '#btStat{position:fixed;left:50%;top:calc(46px + env(safe-area-inset-top));transform:translateX(-50%);z-index:35;display:none;font:700 13px Palatino,Georgia,serif;color:#ecd29a;background:rgba(10,14,9,.82);border:1px solid #c9a253;border-radius:14px;padding:5px 12px;pointer-events:none;white-space:nowrap}#btStat.on{display:block}' +
      '#btEnd{position:fixed;inset:0;z-index:60;display:none;align-items:center;justify-content:center;background:rgba(5,8,4,.55);font-family:Palatino,Georgia,serif}#btEnd.on{display:flex}#btEnd div{background:rgba(10,14,9,.94);border:1px solid #c9a253;border-radius:14px;padding:16px 22px;text-align:center;color:#efe8d6;min-width:230px}#btEnd b{display:block;font-size:22px;color:#ecd29a;letter-spacing:.04em}#btEnd span{display:block;margin:6px 0 12px;font-size:15px;color:#ffe9a8}#btEnd button{font:700 15px Palatino,Georgia,serif;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:10px;padding:9px 18px;cursor:pointer}' +
      '#vlBack,#btRetreat{position:fixed;left:calc(10px + env(safe-area-inset-left));top:calc(54px + env(safe-area-inset-top));z-index:35;display:none;font:700 14px Palatino,Georgia,serif;color:#ecd29a;background:rgba(10,14,9,.86);border:1px solid #c9a253;border-radius:10px;padding:8px 13px;cursor:pointer;touch-action:manipulation}#vlBack.on,#btRetreat.on{display:block}';
    doc.head.appendChild(st);
  }
  function backBtn() {
    css(); var b = doc.getElementById('vlBack');
    if (!b) { b = doc.createElement('button'); b.id = 'vlBack'; b.addEventListener('click', function () { back(); }); doc.body.appendChild(b); }
    b.textContent = '‹ ' + tt('Back to world'); b.classList.add('on'); return b;
  }
  function fail(reason) { return { ok: false, reason: reason }; }
  /* The player's AGE belongs to the roam world (roam.js, sidecar key 'ag'), not to the instance: an instance starts at max(Feudal, the player's age) and never lowers it. */
  function ageFloor(keep) { keep = keep | 0; return keep > 2 ? keep : 2; }
  function carriedAge() { try { return root.PE_ROAM && root.PE_ROAM.carriedAge ? root.PE_ROAM.carriedAge() | 0 : 0; } catch (e) { return 0; } }
  function carryBack() { try { if (root.PE_ROAM && root.PE_ROAM.carryAge) root.PE_ROAM.carryAge(); } catch (e) {} }   // the age reached in the instance goes back to the roam world
  function enter(spec) {
    try {
      if (!spec || !spec.id) return fail('bad spec');
      if (typeof CAMP !== 'undefined' && CAMP) return fail('campaign');
      if (started && !V) return fail('busy');
      if (V && V.id !== spec.id) return fail('busy');
      var slot = 's' + spec.id, myc = spec.civ || 'sco', foe = spec.foe || FOE_DEF[myc] || 'eng';
      var keep = V ? V.keep : carriedAge();   // the roam world's age, read before the instance touches AGE
      V = { id: spec.id, slot: slot, name: spec.name || spec.id, t: spec.t, enemy: !!spec.foe, civ: myc, foe: foe, restored: false, keep: keep, army: Object.assign({}, spec.army || {}) };   /* the world's roster, which an encounter will use later */
      var snap = root.PE_SAVE && PE_SAVE.has(slot) ? PE_SAVE.load(slot) : null;
      if (snap) {
        var hr = PE_SAVE.hydrate(snap, { paused: true, gate: false, audio: false });
        if (hr && hr.ok) { V.restored = true; AGE[0] = Math.max(AGE[0] | 0, ageFloor(keep)); } else PE_SAVE.clear(slot);   // a saved village keeps the age it was left in, but never below the player's
      }
      if (!V.restored) { setCivs(myc, foe); generate(spec); }
      started = true; over = false;
      ['startOv', 'introOv', 'endOv'].forEach(function (id) { var e = doc.getElementById(id); if (e) e.style.display = 'none'; });
      try { $('pmLevel').textContent = V.name; } catch (e) {}
      try { nativeGameActivity(true); } catch (e) {}
      try { initAudio(); acResume(); initMusic(); loadBank('sfx'); loadBank('voice'); loadBank('voice_sco'); loadBank('voice_teutonic'); var vk = civ(0, 'voice'); if (vk) loadBank('voice_' + vk); } catch (e) {}
      var home = buildings.find(function (b) { return b.team === 0 && b.type === 'tc' && !b.dead; });
      if (home && !V.restored) { var c = w2s(home.cx + 2, home.cy + 2); camX = c[0]; camY = c[1]; clampCam(); }
      setPaused(false);
      try { refreshPanel(true); } catch (e) {}
      if (!V.restored && root.PE_ROAM && PE_ROAM.ensureTcInView) PE_ROAM.ensureTcInView();   // the Town Center is always in view at a start (roam.js)
      try { PELoad.warm(); PELoad.gate(V.name, function () {}); } catch (e) {}
      backBtn();
      return { ok: true, restored: V.restored, slot: slot };
    } catch (e) {
      var msg = String(e && e.message || e); V = null; return fail(msg);
    }
  }
  /* ---- a battle instance (the living road, docs/OVERWORLD_DESIGN.md "Roaming and encounters"): a small map seeded from the place, the world roster's
     SOLDIERS (never villagers) on one side, a bandit band on hold on the other. Short and throwaway: it never saves (see noSave, used by autosaveNow in
     index.html), and every way out (victory, defeat, Retreat, Resign, leaving to the menu) reports the survivors to PE_LIVINGROAD.battleDone once. ---- */
  function isSoldier(t) { return !!(typeof DEFS !== 'undefined' && DEFS[t] && !DEFS[t].size && t !== 'vill' && t !== 'monk'); }
  function spawnGroup(team, types, cx, cy) {
    var cells = [], i, j, out = [], taken = {}, k = 0;
    for (j = -9; j <= 9; j++) for (i = -9; i <= 9; i++) cells.push([i, j, i * i + j * j]);
    cells.sort(function (a, b) { return a[2] - b[2] || a[0] - b[0] || a[1] - b[1]; });
    for (var n = 0; n < types.length; n++) {
      while (k < cells.length) {
        var c = cells[k++], tx = Math.round(cx) + c[0], ty = Math.round(cy) + c[1], key = tx + ',' + ty;
        if (taken[key] || !passable(tx, ty)) continue;
        taken[key] = 1; out.push(mkUnit(team, types[n], tx + 0.5, ty + 0.5)); break;
      }
    }
    return out;
  }
  function expand(r) { var l = []; Object.keys(r || {}).forEach(function (t) { for (var n = 0; n < Math.floor(r[t]); n++) l.push(t); }); return l; }
  var FRONT = { pike: 0, swords: 1, knight: 2, hob: 3, archer: 4 };
  function byRank(a, b) { return (FRONT[a] === undefined ? 2 : FRONT[a]) - (FRONT[b] === undefined ? 2 : FRONT[b]); }
  function generateBattle(spec) {
    var rand = mulberry(hash('ma-battle:' + spec.id + ':' + (spec.seed | 0))), realRandom = Math.random;
    Math.random = rand;
    try {
      var P = spec.p || {}, R = rand, ox = R() * 300, oy = R() * 300, i;
      clearWorld();
      var pa = R() * 6.2832, pref = [C + Math.cos(pa) * 11, C + Math.sin(pa) * 11];
      groundAndWater(R, P, ox, oy, pref);
      hills(R, P, []);
      var nForest = 4 + Math.round((P.forest || 0) * 8);
      for (i = 0; i < nForest; i++) around(R, C, C, 4, 26, 60, function (x, y) { if (!okRes(x, y)) return false; trees(R, x, y, 10 + ((R() * 5) | 0)); return true; });
      ptc = null; etc = null;
      var sa = findSite(3, 2, [10, 44], null), sb = findSite(3, 2, [44, 12], sa && [sa[0] + 1.5, sa[1] + 1.5]);
      if (!sa || !sb) throw new Error('no ground for a battle');
      AGE[0] = ageFloor(V && V.keep);   // before the soldiers exist: Castle Age archers / men-at-arms have their Castle Age stats from the first frame
      var mine = expand(spec.army).filter(isSoldier).sort(byRank), foes = expand(spec.enemy).filter(function (t) { return typeof DEFS !== 'undefined' && DEFS[t]; }).sort(byRank);
      var mu = spawnGroup(0, mine, sa[0] + 1.5, sa[1] + 1.5), fu = spawnGroup(1, foes, sb[0] + 1.5, sb[1] + 1.5), hurt = Math.max(0, Math.floor(spec.wounded || 0));
      for (i = 0; i < mu.length && i < hurt; i++) mu[mu.length - 1 - i].hp = Math.max(1, Math.round(mu[mu.length - 1 - i].maxhp * 0.5));   // the wounded fight at half strength (the back rank)
      fu.forEach(function (u) { u.hold = true; u.leash = u.type === 'pike' ? 1.8 : 3; u.acq = DEFS[u.type].ranged ? 5.8 : 3.6; });   // on hold: they answer what comes near and never chase (campHold)
      recalcPop();
      res[0] = { w: 0, f: 0, g: 0, s: 0 }; res[1] = { w: 0, f: 0, g: 0, s: 0 }; level = 1; LV = LEVELS[0];
      AGE[0] = ageFloor(V && V.keep); AGE[1] = 2; ai.t = 0; ai.wave = LV.wave; ai.next = time + 1e9; delete ai.siegeOn;
      selection = mu.slice();
      return { mine: mu.length, foes: fu.length, start: [sa[0] + 1.5, sa[1] + 1.5], foe: [sb[0] + 1.5, sb[1] + 1.5] };
    } finally { Math.random = realRandom; }
  }
  function btEl(id, tag) { var e = doc.getElementById(id); if (!e) { e = doc.createElement(tag || 'div'); e.id = id; doc.body.appendChild(e); } return e; }
  function btCount() { var m = 0, f = 0; for (var i = 0; i < units.length; i++) { var u = units[i]; if (u.dead || u.garrisoned) continue; if (u.team === 0) m++; else f++; } return [m, f]; }
  function btTick() {
    if (!V || !V.battle || V.done) return;
    var c = btCount(), st = btEl('btStat'); st.className = 'on'; st.textContent = tt('You {0} · Bandits {1}', c[0], c[1]);
    if (c[1] === 0) endBattle('win'); else if (c[0] === 0) endBattle('loss');
  }
  function btDone(outcome) {      // the one place a battle reports: survivors by type, how many are hurt
    if (!V || !V.battle || V.done) return V && V.result || null;
    V.done = true; clearInterval(V.timer);
    var surv = {}, hurt = 0;
    units.forEach(function (u) { if (u.team === 0 && !u.dead && isSoldier(u.type)) { surv[u.type] = (surv[u.type] || 0) + 1; if (u.hp < u.maxhp * 0.6) hurt++; } });
    var rep = { placeId: V.pid, outcome: outcome, survivors: surv, wounded: hurt }, out = null;
    try { if (root.PE_LIVINGROAD && root.PE_LIVINGROAD.battleDone) out = root.PE_LIVINGROAD.battleDone(rep); } catch (e) {}
    V.result = out || rep; return V.result;
  }
  function endBattle(outcome) {
    var r = btDone(outcome); if (!r) return;
    try { setPaused(true, true); } catch (e) {}
    var rt = btEl('btRetreat', 'button'); rt.classList.remove('on');
    var card = btEl('btEnd'); card.innerHTML = '';
    var box = doc.createElement('div'), h = doc.createElement('b'), l = doc.createElement('span'), b = doc.createElement('button');
    h.textContent = outcome === 'win' ? tt('Victory') : tt('Your soldiers fell'); l.textContent = r.msg || '';
    b.textContent = tt('Back to world'); b.addEventListener('click', function () { leave(); });
    box.appendChild(h); box.appendChild(l); box.appendChild(b); card.appendChild(box); card.className = 'on';
  }
  function leave() {
    carryBack();
    try { localStorage.setItem('pe_ow_return', '1'); } catch (e) {}
    try { if (!location.hash) location.hash = 'menu'; } catch (e) {}
    location.reload();
  }
  function retreat() { btDone('retreat'); leave(); return { ok: true }; }
  function battle(spec) {
    try {
      if (!spec || !spec.id) return fail('bad spec');
      if (typeof CAMP !== 'undefined' && CAMP) return fail('campaign');
      if (started && !V) return fail('busy');
      if (V) return fail('busy');
      var myc = spec.civ || 'sco', foe = spec.foe && spec.foe !== myc ? spec.foe : (FOE_DEF[myc] || 'eng');
      V = { id: 'b' + spec.id, pid: spec.id, slot: 'b' + spec.id, name: spec.name || spec.id, battle: true, civ: myc, foe: foe, restored: false, keep: carriedAge(), army: Object.assign({}, spec.army || {}), done: false };
      setCivs(myc, foe);
      var g = generateBattle(spec);
      V.info = g;
      started = true; over = false;
      ['startOv', 'introOv', 'endOv'].forEach(function (id) { var e = doc.getElementById(id); if (e) e.style.display = 'none'; });
      try { $('pmLevel').textContent = V.name; } catch (e) {}
      try { nativeGameActivity(true); } catch (e) {}
      try { initAudio(); acResume(); initMusic(); loadBank('sfx'); loadBank('voice'); loadBank('voice_sco'); loadBank('voice_teutonic'); var vk = civ(0, 'voice'); if (vk) loadBank('voice_' + vk); } catch (e) {}
      var c = w2s(g.start[0] + 4, g.start[1] - 4); camX = c[0]; camY = c[1]; clampCam();
      setPaused(false);
      try { refreshPanel(true); } catch (e) {}
      try { PELoad.warm(); PELoad.gate(V.name, function () {}); } catch (e) {}
      css(); var rt = btEl('btRetreat', 'button'); rt.textContent = '\u2039 ' + tt('Retreat'); rt.className = 'on';
      if (!rt._h) { rt._h = 1; rt.addEventListener('click', function () { retreat(); }); }
      V.timer = setInterval(btTick, 400); btTick();
      return { ok: true, battle: true, mine: g.mine, foes: g.foes };
    } catch (e) { var msg = String(e && e.message || e); V = null; return fail(msg); }
  }
  root.addEventListener('pagehide', function () { if (V && V.battle && !V.done) btDone('retreat'); });   // leaving to the menu, or any reload, mid-battle is a retreat: the survivors stand

  function back() {
    if (V && V.battle) return retreat();
    if (!V) return { ok: false, reason: 'not in a village' };
    var r = { ok: false };
    try { r = PE_SAVE.autosave(V.slot); } catch (e) {}
    carryBack();
    try { localStorage.setItem('pe_ow_return', '1'); } catch (e) {}
    try { if (!location.hash) location.hash = 'menu'; } catch (e) {}
    location.reload();
    return r;
  }
  root.PE_VILLAGE = {
    enter: enter, back: back, battle: battle, noSave: function () { return !!(V && V.battle); }, battleInfo: function () { return V && V.battle ? { id: V.pid, done: V.done, result: V.result || null, mine: btCount()[0], foes: btCount()[1] } : null; }, generate: generate, active: function () { return !!V; }, slot: function () { return V ? V.slot : undefined; },
    info: function () { return V ? { id: V.id, name: V.name, t: V.t, enemy: V.enemy, restored: V.restored, slot: V.slot, army: Object.assign({}, V.army) } : null; },
    ranks: RANKS, ageFloor: ageFloor
  };
})(typeof self !== 'undefined' ? self : this);
