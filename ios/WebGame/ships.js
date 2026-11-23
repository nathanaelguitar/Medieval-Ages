/* Medieval Ages: SHIPS, phase A (docs/SHIPS_GAMEPLAY.md "Phase A done"). Classic script, loaded after the game script (it needs DEFS, units, tiles ...) and after ship_sails.js / ship_sail_render.js.
 *
 *   WHAT   the Harbor (DEFS.dock, 'Puerto'): a coast-only building that trains the three ships; the ships (cog, caravel, carrack) as ordinary units (u.ship = true, u.sh = the ship's own state) that sail on WATER tiles only;
 *          land units board a ship at the shore (right-click it, or the Board button) and step off at a shore (Unload buttons); ranged men aboard and the ship's own bow / guns fire at foes in range.
 *   WHERE  one table, SHIPS, below. Everything the engine needs is attached to it at load (install()): DEFS rows, icons, hotkeys, Spanish strings.
 *   HOW    pure functions first (PE_SHIPS.core: slot math, the water A* route, coast test, loading plan; node-testable, tests/unit/ships.test.cjs); the engine glue after them reaches the game's bindings at call time.
 *   HOOKS  index.html: spawnFrom, updUnit (PE_SHIPS.upd, the 'boardship' order), drawUnit (PE_SHIPS.draw), drawBuilding (PE_SHIPS.pier), canPlace (dock on a coast), tap (PE_SHIPS.tap), the command card (PE_SHIPS.acts),
 *          kill (PE_SHIPS.onSink), mkUnit (PE_SHIPS.init), ungarrison (PE_SHIPS.unload). window.js trUnit shifts the ship's goal and exportDormant / importDormant carry cargo by id. save.js saves `sh`.
 *   NOT    grapple / boarding fights, galleys / nef / galleon, trade, fishing (docs/SHIPS_GAMEPLAY.md phase B); siege fires from the deck only in phase B; the realistic cog_r / longboat_r sets are NOT used.
 * Repair hook: PE_SHIPS.repairable(u) is the generic test the Repair feature plugs ships into (true for a hurt ship of yours). */
(function (root) {
  'use strict';
  var X = root.PE_SHIPS = root.PE_SHIPS || {};

  /* ---------------------------------------------------------------- the table (name / cost / time / hp ... in one place) ---------------------------------------------------------------- */
  var SHIPS = {
    /* cap = deck slots (docs/SHIPS_GAMEPLAY.md 3.1: slots = round(4 x sqrt(real fighting men)): cog 34, caravel 24, carrack 60); spd in tiles per second; ring = selection ellipse scale; the bow / guns: atk, rng, cdr */
    cog:     { name: 'Cog',     es: 'Coca',     hp: 200, cost: { w: 120 },          t: 25, minAge: 2, spd: 3.1, turn: 1.9, cap: 34, atk: 0,  rng: 0,   cdr: 0,   ring: 6,   guns: 0, note: 'Transport' },
    caravel: { name: 'Caravel', es: 'Carabela', hp: 260, cost: { w: 150, g: 60 },   t: 30, minAge: 3, spd: 5.0, turn: 2.6, cap: 24, atk: 6,  rng: 6.5, cdr: 1.4, ring: 5.4, guns: 0, note: 'Scout' },
    carrack: { name: 'Carrack', es: 'Carraca',  hp: 600, cost: { w: 220, g: 180 },  t: 48, minAge: 4, spd: 3.6, turn: 1.5, cap: 60, atk: 22, rng: 9.5, cdr: 4.0, ring: 7.4, guns: 3, note: 'Gun ports' }
  };
  var DOCK = { name: 'Harbor', es: 'Puerto', hp: 700, size: 3, hh: 30, t: 35, cost: { w: 150 }, minAge: 2 };
  X.SHIPS = SHIPS; X.DOCK = DOCK;
  var SLOT_SIEGE = { ram: 4, mangonel: 3, springald: 3, treb: 5, cannon: 4 };   /* docs 3.1: siege 3 to 5 */
  var BOARD_REACH_K = 0.6;
  var ES = {
    'Harbor': 'Puerto', 'Cog': 'Coca', 'Caravel': 'Carabela', 'Carrack': 'Carraca', 'Board': 'Embarcar', 'Unload all': 'Desembarcar todo', 'Unload': 'Desembarcar', 'Unload {0}': 'Desembarcar {0}',
    'Transport': 'Transporte', 'Scout': 'Explorador', 'Gun ports': 'Troneras', 'Port': 'Puerto', 'Harbor: the coast only': 'Puerto: solo en la costa',
    'The ship is full · {0}/{1}': 'El barco está lleno · {0}/{1}', 'Bring the ship to the shore': 'Lleva el barco a la orilla', 'Bring the ship within 3 tiles of land': 'Lleva el barco a menos de 3 casillas de tierra',
    '{0} boarded · {1}/{2} aboard': '{0} a bordo · {1}/{2} embarcados', '{0} landed · {1}/{2} aboard': '{0} desembarcados · {1}/{2} a bordo', 'No sea route there': 'No hay ruta por mar',
    'Tap the ship to board': 'Toca el barco para embarcar', 'Board cancelled': 'Embarque cancelado', 'Nobody is aboard': 'Nadie está a bordo', '{0} aboard': '{0} a bordo', 'The ship went down · {0} lost': 'El barco se hundió · {0} perdidos',
    'Ships sail on water': 'Los barcos navegan por el agua', 'Deck': 'Cubierta', 'Needs water nearby': 'Hace falta agua cerca'
  };
  X.ES = ES;

  /* ---------------------------------------------------------------- PURE: slots, routes, coast (node-testable) ---------------------------------------------------------------- */
  var core = X.core = {};
  core.slotsForMen = function (men) { return Math.round(4 * Math.sqrt(Math.max(0, men))); };
  /* slot cost of a unit type: foot 1, mounted 2, siege 3 to 5 (defs = the game's DEFS or any {type: {mounted}} table) */
  core.slotCost = function (type, defs) {
    if (SLOT_SIEGE[type]) return SLOT_SIEGE[type];
    var d = defs && defs[type]; if (d && d.siege) return 4;
    return d && d.mounted ? 2 : 1;
  };
  core.used = function (types, defs) { var n = 0; for (var i = 0; i < types.length; i++) n += core.slotCost(types[i], defs); return n; };
  /* which of the wanted types go aboard now: greedy in order, a unit that does not fit is refused (a 2-slot horse with 1 slot left stays on the shore, the next foot soldier may still board) */
  core.loadPlan = function (aboardTypes, wantTypes, cap, defs) {
    var free = cap - core.used(aboardTypes, defs), take = [], refused = [];
    for (var i = 0; i < wantTypes.length; i++) { var c = core.slotCost(wantTypes[i], defs); if (c <= free) { take.push(i); free -= c; } else refused.push(i); }
    return { take: take, refused: refused, free: free };
  };
  core.reach = function (hullTiles) { return 2 + (hullTiles || 6) * 0.5 * BOARD_REACH_K - 0.8; };   /* how far from the ship's middle a man may stand to step aboard */

  /* water(x, y) -> true on a tile a ship may be on (false off the map). A* over the 8 neighbours, no corner cutting, tiles next to land cost extra so the route keeps off the shore,
     then a straight-line smoothing that needs a margin of water. Returns [[x + .5, y + .5], ...] (the start excluded) or null. */
  core.route = function (water, W, H, sx, sy, gx, gy, opt) {
    sx = Math.floor(sx); sy = Math.floor(sy); gx = Math.floor(gx); gy = Math.floor(gy);
    function ok(x, y) { return x >= 0 && y >= 0 && x < W && y < H && water(x, y); }
    if (!ok(gx, gy)) return null;
    if (sx === gx && sy === gy) return [];
    var lim = (opt && opt.limit) || 9000, N = W * H, g = new Float32Array(N).fill(1e9), from = new Int32Array(N).fill(-1), closed = new Uint8Array(N), heap = [], it = 0;
    function shore(x, y) { for (var j = -1; j <= 1; j++) for (var i = -1; i <= 1; i++) if (!ok(x + i, y + j)) return true; return false; }
    function oct(x, y) { var dx = Math.abs(x - gx), dy = Math.abs(y - gy); return Math.max(dx, dy) + 0.42 * Math.min(dx, dy); }
    function push(k, f) { heap.push([f, k]); var i = heap.length - 1; while (i > 0) { var p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; var t = heap[p]; heap[p] = heap[i]; heap[i] = t; i = p; } }
    function pop() { var top = heap[0], last = heap.pop(); if (heap.length) { heap[0] = last; var i = 0; for (;;) { var l = 2 * i + 1, r = l + 1, m = i; if (l < heap.length && heap[l][0] < heap[m][0]) m = l; if (r < heap.length && heap[r][0] < heap[m][0]) m = r; if (m === i) break; var t = heap[m]; heap[m] = heap[i]; heap[i] = t; i = m; } } return top; }
    var s0 = sy * W + sx; g[s0] = 0; push(s0, oct(sx, sy));
    var D8 = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, 1.414], [1, -1, 1.414], [-1, 1, 1.414], [-1, -1, 1.414]], found = false;
    while (heap.length && it++ < lim) {
      var c = pop()[1]; if (closed[c]) continue; closed[c] = 1; var cx = c % W, cy = (c - cx) / W;
      if (cx === gx && cy === gy) { found = true; break; }
      for (var d = 0; d < 8; d++) {
        var nx = cx + D8[d][0], ny = cy + D8[d][1]; if (!ok(nx, ny)) continue;
        if (D8[d][0] && D8[d][1] && (!ok(cx + D8[d][0], cy) || !ok(cx, cy + D8[d][1]))) continue;
        var k = ny * W + nx, ng = g[c] + D8[d][2] + (shore(nx, ny) && !(nx === gx && ny === gy) ? 0.9 : 0);
        if (ng < g[k]) { g[k] = ng; from[k] = c; push(k, ng + oct(nx, ny)); }
      }
    }
    if (!found) return null;
    var pts = [], k2 = gy * W + gx; while (k2 !== s0) { pts.push([k2 % W + 0.5, ((k2 / W) | 0) + 0.5]); k2 = from[k2]; }
    pts.reverse();
    var src = [[sx + 0.5, sy + 0.5]].concat(pts), out = [], i0 = 0;
    function los(a, b) {   /* the whole line, and a hull's width either side of it, is water */
      var dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy), n = Math.max(1, Math.ceil(d / 0.3)), nx2 = -dy / (d || 1) * 0.42, ny2 = dx / (d || 1) * 0.42;
      for (var i = 1; i <= n; i++) { var x = a[0] + dx * i / n, y = a[1] + dy * i / n; if (!ok(Math.floor(x), Math.floor(y)) || !ok(Math.floor(x + nx2), Math.floor(y + ny2)) || !ok(Math.floor(x - nx2), Math.floor(y - ny2))) return false; }
      return true;
    }
    while (i0 < src.length - 1) { var j = src.length - 1; for (; j > i0 + 1; j--) if (los(src[i0], src[j])) break; out.push(src[j]); i0 = j; }
    return out;
  };
  /* the water tile nearest to (x, y) within maxR tiles (ring search, ties by distance), preferring open water (>= 5 of the 8 neighbours wet); null when none */
  core.nearestWater = function (water, W, H, x, y, maxR, open) {
    x = Math.floor(x); y = Math.floor(y);
    function ok(a, b) { return a >= 0 && b >= 0 && a < W && b < H && water(a, b); }
    function wet8(a, b) { var n = 0; for (var j = -1; j <= 1; j++) for (var i = -1; i <= 1; i++) if ((i || j) && ok(a + i, b + j)) n++; return n; }
    var best = null, bd = 1e9, fallback = null, fd = 1e9;
    for (var r = 0; r <= (maxR || 8); r++) {
      for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== r || !ok(x + i, y + j)) continue;
        var d = i * i + j * j; if (d < fd) { fd = d; fallback = [x + i, y + j]; }
        if (open && wet8(x + i, y + j) < 6) continue; if (d < bd) { bd = d; best = [x + i, y + j]; }
      }
      if (best && r * r > bd + 1) break;
    }
    return best || fallback;
  };
  /* a DOCK footprint (the AoE-style Harbor): every tile water (raw sea, the tiles of other docks are the caller's business), at least one edge tile touching LAND (4 neighbours: land(x, y)),
     and at least one more water tile beside it for the ships to leave by */
  core.dockOk = function (water, land, W, H, tx, ty, size) {
    function inb(x, y) { return x >= 0 && y >= 0 && x < W && y < H; }
    var i, j, touch = false, exit = false;
    for (j = 0; j < size; j++) for (i = 0; i < size; i++) if (!inb(tx + i, ty + j) || !water(tx + i, ty + j)) return false;
    for (i = -1; i <= size; i++) for (j = -1; j <= size; j++) {
      if ((i >= 0 && i < size) === (j >= 0 && j < size)) continue;   /* the ring touching an edge, not the corners, not the inside */
      var x = tx + i, y = ty + j; if (!inb(x, y)) continue;
      if (land(x, y)) touch = true; else if (water(x, y)) exit = true;
    }
    return touch && exit;
  };
  /* land tiles around (x, y) nearest first (for unloading): land(x, y) true on a free walkable tile */
  core.landSpots = function (land, W, H, x, y, maxR, n) {
    var out = [], fx = Math.floor(x), fy = Math.floor(y), r = Math.ceil(maxR), i, j;
    for (j = fy - r; j <= fy + r; j++) for (i = fx - r; i <= fx + r; i++) {
      if (i < 0 || j < 0 || i >= W || j >= H || !land(i, j)) continue;
      var d = Math.hypot(i + 0.5 - x, j + 0.5 - y); if (d <= maxR) out.push([i, j, d]);
    }
    out.sort(function (a, b) { return a[2] - b[2] || a[1] - b[1] || a[0] - b[0]; });
    return n ? out.slice(0, n) : out;
  };
  core.angDiff = function (a, b) { var d = (b - a) % (Math.PI * 2); if (d > Math.PI) d -= Math.PI * 2; if (d < -Math.PI) d += Math.PI * 2; return d; };

  /* ---------------------------------------------------------------- engine glue ---------------------------------------------------------------- */
  function E() { return typeof DEFS !== 'undefined' && typeof units !== 'undefined' && typeof tiles !== 'undefined'; }
  function T(s) { return typeof tr === 'function' ? tr.apply(null, arguments) : s; }
  function Dof(type) { return SHIPS[type] || null; }
  function now() { return typeof time === 'number' ? time : 0; }
  var dc = { t: -9, n: -1, list: [] };
  function docks() {   /* the Harbors standing on the water: their tiles are water that is not sailable */
    if (dc.n !== buildings.length || now() - dc.t > 0.2 || now() < dc.t) { dc.n = buildings.length; dc.t = now(); dc.list = buildings.filter(function (b) { return b.type === 'dock' && !b.dead; }); }
    return dc.list;
  }
  function dockTile(x, y) { var l = docks(); for (var i = 0; i < l.length; i++) { var b = l[i]; if (x >= b.tx && x < b.tx + b.size && y >= b.ty && y < b.ty + b.size) return true; } return false; }
  function rawWater(x, y) { return tiles[y * MAP + x] === 2; }
  function water(x, y) { return tiles[y * MAP + x] === 2 && !dockTile(x, y); }   /* sailable water: the sea minus the docks' tiles */
  function isW(x, y) { return x >= 0 && y >= 0 && x < MAP && y < MAP && water(Math.floor(x), Math.floor(y)); }
  X.isWater = isW;
  function hasWater() { if (!E()) return false; var n = 0; for (var k = 0; k < tiles.length; k++) if (tiles[k] === 2 && ++n >= 12) return true; return false; }
  X.hasWater = hasWater;
  function walk(x, y) { return typeof passable === 'function' && passable(x, y, 0) && tiles[y * MAP + x] !== 2; }
  function slotOf(u) { return core.slotCost(u.type, DEFS); }
  function usedBy(s) { var n = 0; for (var i = 0; i < s.garrison.length; i++) n += slotOf(s.garrison[i]); return n; }
  function pendingFor(s, except) { var n = 0; for (var i = 0; i < units.length; i++) { var u = units[i]; if (!u.dead && !u.garrisoned && u.order && u.order.type === 'boardship' && u.order.ram === s && except.indexOf(u) < 0) n += slotOf(u); } return n; }
  X.used = usedBy;
  function civOf(team) { try { return TEAM_CIV[team]; } catch (_) { return ''; } }
  function teamHex(team) { try { return TEAMC[team].m; } catch (_) { return '#4d84dd'; } }
  function hullTiles(type) { try { var m = POCKET_EMPIRES_SPRITES[type]; if (m && m.hull_tiles) return m.hull_tiles; } catch (_) {} return { cog: 6.6, caravel: 6.0, carrack: 8.5 }[type] || 6; }
  X.canBoard = function (u) { return !!u && u.kind === 'unit' && !u.ship && !u.dead && !u.garrisoned && u.team === 0 && !u.animal; };
  X.repairable = function (u) { return !!(u && u.ship && !u.dead && u.hp < u.maxhp); };   /* the generic hook for the Repair feature */

  function install() {
    if (!E() || install.done) return; install.done = true;
    var k;
    try { window.ES = Object.assign(window.ES || {}, ES); } catch (_) {}   /* the Spanish strings first: the names below go through tr() */
    for (k in SHIPS) { var s = SHIPS[k]; DEFS[k] = { name: T(s.name), hp: s.hp, atk: s.atk, rng: s.rng, cdr: s.cdr || 1, spd: s.spd, cost: s.cost, t: s.t, minAge: s.minAge, at: 'dock', ship: true, gcap: s.cap, ring: s.ring }; }
    DEFS.dock = { name: T(DOCK.name), hp: DOCK.hp, size: DOCK.size, hh: DOCK.hh, t: DOCK.t, cost: DOCK.cost, minAge: DOCK.minAge, dock: true };
    try { BLD.dock = { w1: '#b9915e', w2: '#8e673e', roof: '#6d4326', trim: '#4f301e' }; } catch (_) {}
    try {
      HK.dock = 'V'; HK.cog = 'Q'; HK.caravel = 'W'; HK.carrack = 'E'; HK.boardship = 'B';
      ICON.dock = '<svg viewBox="0 0 20 20"><path d="M2 14.5c2.2 1.4 3.8 1.4 6 0s3.8-1.4 6 0 2.6 1 4 0" fill="none" stroke="#7fb4e6" stroke-width="1.5" stroke-linecap="round"/><path d="M3 11.5h14M5 11.5v4M10 11.5v4M15 11.5v4" stroke="#c89b52" stroke-width="1.6" stroke-linecap="round"/><path d="M6 11.5V6.5L10 4l4 2.5v5" fill="none" stroke="#e8e2d2" stroke-width="1.4" stroke-linejoin="round"/></svg>';
      var hull = function (sail) { return '<svg viewBox="0 0 20 20"><path d="M2.5 12.5h15l-2.2 4H4.7z" fill="#c89b52" stroke="#e8e2d2" stroke-width="1"/><path d="M10 12V3.2" stroke="#e8e2d2" stroke-width="1.4"/>' + sail + '</svg>'; };
      ICON.cog = hull('<path d="M10.4 4.2h5.2v6.6h-5.2z" fill="#e8e2d2"/><path d="M3 12.5V9.5h3v3" fill="none" stroke="#e8e2d2" stroke-width="1"/>');
      ICON.caravel = hull('<path d="M10.4 4 16 10.8h-5.6z" fill="#e8e2d2"/><path d="M9.6 5.5 5.5 10.8h4.1z" fill="#d9cfae"/>');
      ICON.carrack = hull('<path d="M5 6h4.6v5H5zM10.4 4h5.2v7h-5.2z" fill="#e8e2d2"/><path d="M3.2 12.5V8.8h2.4" fill="none" stroke="#e8e2d2" stroke-width="1"/>');
    } catch (_) {}
    try { SIGHT.cog = 7; SIGHT.caravel = 10; SIGHT.carrack = 8; } catch (_) {}   /* how far a ship sees (the fog) */
    try { if (root.PE_SAILS) ['cog', 'caravel', 'carrack'].forEach(function (s) { root.PE_SAILS.ready(s); }); } catch (_) {}   /* the manifests load now, the frames when a ship is drawn */
  }
  X.install = install;

  /* mkUnit hook: a ship carries its own state */
  X.init = function (u) { u.ship = true; if (!u.sh) u.sh = { h: 0.8, cd: 0, fc: 0 }; };

  /* the Harbor stands ON the water, touching the shore */
  function landTile(x, y) { return x >= 0 && y >= 0 && x < MAP && y < MAP && tiles[y * MAP + x] !== 2 && walk(x, y); }
  X.dockOk = function (tx, ty, size) {
    if (!core.dockOk(rawWater, landTile, MAP, MAP, tx, ty, size)) return false;
    var i, j;
    for (i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead) continue; if (tx < b.tx + b.size && tx + size > b.tx && ty < b.ty + b.size && ty + size > b.ty) return false; }
    for (j = 0; j < size; j++) for (i = 0; i < size; i++) if (resMap.has((ty + j) * MAP + tx + i)) return false;
    for (i = 0; i < units.length; i++) { var u = units[i]; if (!u.dead && !u.garrisoned && u.x >= tx - 0.5 && u.x < tx + size + 0.5 && u.y >= ty - 0.5 && u.y < ty + size + 0.5) return false; }   /* a ship in the way */
    return true;
  };
  X.snap = function (tx, ty, size) {   /* the ghost snaps to the nearest valid shore-water pad within 3 tiles */
    if (X.dockOk(tx, ty, size)) return [tx, ty];
    var best = null, bd = 1e9;
    for (var j = -3; j <= 3; j++) for (var i = -3; i <= 3; i++) { var x = tx + i, y = ty + j; if (x < 0 || y < 0 || x + size > MAP || y + size > MAP) continue; var d = i * i + j * j; if (d < bd && X.dockOk(x, y, size)) { bd = d; best = [x, y]; } }
    return best || [tx, ty];
  };
  X.landSide = function (b) {   /* the side of the dock that touches the land: [dx, dy], cached */
    if (b._ls) return b._ls;
    var best = null, bn = -1, sides = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    sides.forEach(function (s) {
      var n = 0; for (var t = 0; t < b.size; t++) {
        var x = s[0] ? (s[0] > 0 ? b.tx + b.size : b.tx - 1) : b.tx + t, y = s[1] ? (s[1] > 0 ? b.ty + b.size : b.ty - 1) : b.ty + t;
        if (landTile(x, y)) n++;
      }
      if (n > bn) { bn = n; best = s; }
    });
    return (b._ls = best || [1, 0]);
  };
  X.accessTile = function (b, fx, fy) {   /* the land tile beside the footprint nearest (fx, fy): where the builders and the men stand */
    var best = null, bd = 1e9, sz = b.size;
    for (var i = -1; i <= sz; i++) for (var j = -1; j <= sz; j++) {
      if ((i >= 0 && i < sz) === (j >= 0 && j < sz)) continue; var x = b.tx + i, y = b.ty + j;
      if (!landTile(x, y)) continue; var d = Math.hypot(x + 0.5 - fx, y + 0.5 - fy); if (d < bd) { bd = d; best = [x, y]; }
    }
    return best;
  };
  /* where a new ship starts: the open water tile out from the dock, on the side away from the land */
  X.spawnTile = function (b) {
    var s = X.landSide(b), r = b.size / 2 + 3.6, cx = b.cx - s[0] * r, cy = b.cy - s[1] * r;
    return core.nearestWater(water, MAP, MAP, Math.min(MAP - 1, Math.max(0, cx)), Math.min(MAP - 1, Math.max(0, cy)), 14, true);
  };
  X.dockOf = function (u) {   /* your finished dock a ship lies against (its middle within 6.5 tiles of the footprint: a hull's half length plus the berth) */
    var l = docks();
    for (var i = 0; i < l.length; i++) { var b = l[i]; if (!b.done || b.team !== u.team) continue; var c = [Math.max(b.tx, Math.min(b.tx + b.size, u.x)), Math.max(b.ty, Math.min(b.ty + b.size, u.y))]; if (Math.hypot(c[0] - u.x, c[1] - u.y) <= 6.5) return b; }
    return null;
  };
  X.spawn = function (b, type) {
    var w = X.spawnTile(b); if (!w) { if (b.team === 0) { toast(T('Needs water nearby')); sfx('no'); } for (var k in DEFS[type].cost) res[b.team][k] += DEFS[type].cost[k]; return null; }
    var u = mkUnit(b.team, type, w[0] + 0.5, w[1] + 0.5), s = X.landSide(b);
    u.sh.h = Math.atan2(-s[1], -s[0]); u.order = { type: 'idle' };
    var r = b.rally; if (r && isW(r.x, r.y)) X.move([u], r.x, r.y, true);
    return u;
  };

  /* ---------------------------------------------------------------- sailing ---------------------------------------------------------------- */
  function setRoute(u, tx, ty) {   /* tx, ty a water tile; returns false when there is no sea route */
    var r = core.route(water, MAP, MAP, u.x, u.y, tx, ty);
    if (!r) return false;
    u.path = r; u.pi = 0; u.dx = tx + 0.5; u.dy = ty + 0.5; u.sh.gx = tx + 0.5; u.sh.gy = ty + 0.5; u.sh.blk = 0; u.order = { type: 'move' }; u.nT = 0;
    return true;
  }
  /* list of ships to a point (tile coordinates, float): a land point sails to the nearest water (the ship stops at the shore); several ships take different water tiles around it */
  X.move = function (list, wx, wy, quiet) {
    var taken = {}, n = 0, fail = 0;
    list.forEach(function (u, i) {
      if (!u.ship || u.dead) return;
      var cand = core.nearestWater(water, MAP, MAP, Math.floor(wx), Math.floor(wy), 10, false), goal = null;
      if (cand) {
        goal = cand;
        for (var r = 0; r < 4 && (taken[goal[0] + ',' + goal[1]]); r++) {   /* a free neighbour tile for the next ship */
          var alt = null; for (var j = -1 - r; j <= 1 + r && !alt; j++) for (var q = -1 - r; q <= 1 + r; q++) { var xx = cand[0] + q * 2, yy = cand[1] + j * 2; if (isW(xx, yy) && !taken[xx + ',' + yy]) { alt = [xx, yy]; break; } }
          if (alt) goal = alt;
        }
        taken[goal[0] + ',' + goal[1]] = 1;
      }
      if (goal && setRoute(u, goal[0], goal[1])) n++; else fail++;
    });
    if (!quiet && fail && !n) { toast(T('No sea route there')); sfx('no'); }
    return n;
  };
  function seaOk(u, x, y, h) {
    if (!isW(x, y)) return false;
    return isW(x + Math.cos(h) * 0.75, y + Math.sin(h) * 0.75);
  }
  function wake(u, sx, sy, moving) {
    var S = u.sh; S.wk = (S.wk || 0) - 1; if (!moving || S.wk > 0) return; S.wk = 5;
    try {
      var h = S.h, back = hullTiles(u.type) * 0.42, p = w2s(u.x - Math.cos(h) * back, u.y - Math.sin(h) * back), bw = w2s(u.x + Math.cos(h) * back * 0.9, u.y + Math.sin(h) * back * 0.9);
      for (var i = 0; i < 2; i++) parts.push({ x: p[0] + (Math.random() - 0.5) * 14, y: p[1] + 3 + Math.random() * 3, vx: (Math.random() - 0.5) * 12, vy: 2 + Math.random() * 3, g: 0, life: 0, max: 0.9 + Math.random() * 0.4, r: 2.2 + Math.random() * 1.8, col: 'rgba(238,246,252,.62)' });
      parts.push({ x: bw[0] + (Math.random() - 0.5) * 8, y: bw[1] + 4, vx: 0, vy: 3, g: 0, life: 0, max: 0.7, r: 2.4, col: 'rgba(238,246,252,.5)' });
    } catch (_) {}
  }
  /* the ship's turn of updUnit: aboard men ride (updUnit does that for them), sail along u.path, steer, fire */
  X.upd = function (u, dt) {
    var S = u.sh || (u.sh = { h: 0, cd: 0, fc: 0 }), D = SHIPS[u.type] || { spd: 2, turn: 2 };
    u.moving = false;
    if (!isW(u.x, u.y)) { var nw = core.nearestWater(water, MAP, MAP, u.x, u.y, 6, false); if (nw) { u.x = nw[0] + 0.5; u.y = nw[1] + 0.5; u.path = null; } }   /* a safety net: a ship that ended up on land goes back to the nearest water */
    if (u.order && u.order.type !== 'move') u.order = { type: 'idle' };   /* a ship takes no other order (a foe's blow sets 'attack' on it) */
    var wp = u.path && u.path[u.pi];
    if (wp && !isW(Math.floor(wp[0]), Math.floor(wp[1])) && u.path.length) { u.path = null; wp = null; }   /* a LAND path put there by a generic move order (setPath): a ship never follows it */
    if (wp) {
      var dx = wp[0] - u.x, dy = wp[1] - u.y, d = Math.hypot(dx, dy);
      if (d < 0.5 + (u.pi === u.path.length - 1 ? 0 : 0.35)) { u.pi++; if (u.pi >= u.path.length) { u.path = null; u.order = { type: 'idle' }; } }
      else {
        var want = Math.atan2(dy, dx), df = core.angDiff(S.h, want), st = Math.min(Math.abs(df), D.turn * dt);
        S.h += (df < 0 ? -1 : 1) * st;
        var f = Math.abs(df) < Math.PI / 2 ? Math.max(0.3, Math.cos(df)) : 0.2, sp = D.spd * f * (u.hp < u.maxhp * 0.35 ? 0.7 : 1) * dt;
        var nx = u.x + Math.cos(S.h) * sp, ny = u.y + Math.sin(S.h) * sp;
        if (seaOk(u, nx, ny, S.h)) { u.x = nx; u.y = ny; u.moving = true; S.blk = 0; }
        else {   /* a land tile ahead: re-plan from here, or stop at the shore */
          S.blk = (S.blk || 0) + 1;
          if (d < 1.3 && u.pi < u.path.length - 1) { u.pi++; S.blk = 0; }   /* the bow is over a corner just past this waypoint: it counts as reached (else the ship waits for a turn it cannot start) */
          else if (u.pi >= u.path.length - 1 && d < 1.8) { u.path = null; u.order = { type: 'idle' }; S.blk = 0; }   /* the last leg ends at a shore: the ship has arrived (it stops at the shore) */
          else if (S.blk > 6) { S.blk = 0; var ok = S.gx !== undefined && setRoute(u, Math.floor(S.gx), Math.floor(S.gy)); if (!ok) { u.path = null; u.order = { type: 'idle' }; } }
        }
      }
    }
    if (u.moving) u.anim += dt;
    S.hz = now();
    deck(u, dt);
  };
  X.trUnit = function (u, dx, dy) { if (u.sh && u.sh.gx !== undefined) { u.sh.gx += dx; u.sh.gy += dy; } };

  /* ---------------------------------------------------------------- boarding and unloading ---------------------------------------------------------------- */
  function shorePoint(s) {   /* the land tile a man walks to: beside the dock the ship lies against, else the walkable tile nearest the ship's middle within the boarding reach */
    var d = X.dockOf(s), a = d && X.accessTile(d, s.x, s.y);
    if (a) return [a[0] + 0.5, a[1] + 0.5, Math.hypot(a[0] + 0.5 - s.x, a[1] + 0.5 - s.y)];
    var r = core.reach(hullTiles(s.type)), sp = core.landSpots(walk, MAP, MAP, s.x, s.y, r, 1);
    return sp.length ? [sp[0][0] + 0.5, sp[0][1] + 0.5, sp[0][2]] : null;
  }
  X.shorePoint = shorePoint;
  function near(u, s) {
    if (Math.hypot(u.x - s.x, u.y - s.y) <= core.reach(hullTiles(s.type)) + 0.2) return true;
    var d = X.dockOf(s), a = d && X.accessTile(d, s.x, s.y); return !!(a && Math.hypot(u.x - (a[0] + 0.5), u.y - (a[1] + 0.5)) <= 1.7);   /* at the dock's shore end */
  }
  function enter(u, s) { enterGarrison(u, s); u.order = { type: 'garrison', building: s }; }
  /* list: the men that want aboard; ship: your ship. Returns how many went (or are walking to it) */
  X.board = function (list, s) {
    if (!s || s.dead || !s.ship || s.team !== 0) return 0;
    var men = list.filter(X.canBoard);
    if (!men.length) return 0;
    var sp = shorePoint(s);
    if (!sp) { toast(T('Bring the ship to the shore')); sfx('no'); return 0; }
    men.sort(function (a, b) { return dist2(a.x, a.y, s.x, s.y) - dist2(b.x, b.y, s.x, s.y); });
    var aboardTypes = s.garrison.map(function (g) { return g.type; }), pend = pendingFor(s, men), cap = s.gcap - pend;
    var plan = core.loadPlan(aboardTypes, men.map(function (m) { return m.type; }), cap, DEFS), put = plan.take.map(function (i) { return men[i]; });
    if (!put.length) { toast(T('The ship is full · {0}/{1}', usedBy(s), s.gcap)); sfx('no'); return 0; }
    if (plan.refused.length) { toast(T('The ship is full · {0}/{1}', usedBy(s) + pend, s.gcap)); }
    put.forEach(function (u) {
      if (near(u, s)) enter(u, s);
      else { rememberTask(u); u.oq = null; u.order = { type: 'boardship', ram: s }; u.path = null; u.nT = 0; setPath(u, sp[0], sp[1]); }
    });
    var here = put.filter(function (u) { return u.garrisoned === s; }).length;
    if (here) { toast(T('{0} boarded · {1}/{2} aboard', here, usedBy(s), s.gcap)); sfx('ok'); }
    return put.length;
  };
  /* the 'boardship' order of updUnit: walk to the shore point beside the ship, step aboard on arrival */
  X.boardStep = function (u, dt) {
    var o = u.order, s = o.ram;
    if (!s || s.dead || s.team !== u.team || usedBy(s) + slotOf(u) > s.gcap) { u.order = { type: 'idle' }; u.path = null; return; }
    if (near(u, s)) { enter(u, s); if (u.team === 0 && now() > (window.boardT || 0)) { window.boardT = now() + 0.8; toast(T('{0} aboard', usedBy(s) + '/' + s.gcap)); } return; }
    if (!u.path || now() > (u.nT || 0) + 1.2) {   /* the ship may have moved: a new shore point; none left = the order is dropped */
      var sp = shorePoint(s); if (!sp) { u.order = { type: 'idle' }; u.path = null; return; }
      u.nT = now() + 1.2; setPath(u, sp[0], sp[1]);
    }
    if (u.path) followPath(u, dt);
    else if (now() > (u.nT || 0)) u.order = { type: 'idle' };
  };
  /* all = everybody, else the last n boarded. The ship must be within 3 tiles of land. */
  X.unload = function (s, all, n) {
    if (!s || !s.garrison || !s.garrison.length) { toast(T('Nobody is aboard')); sfx('no'); return []; }
    var dk = X.dockOf(s), da = dk && X.accessTile(dk, s.x, s.y), uc = da ? [da[0] + 0.5, da[1] + 0.5] : [s.x, s.y];   /* at a dock the men step off onto the land beside it */
    var spots = core.landSpots(function (x, y) { return walk(x, y) && !units.some(function (q) { return !q.dead && !q.garrisoned && Math.abs(q.x - (x + 0.5)) < 0.45 && Math.abs(q.y - (y + 0.5)) < 0.45; }); }, MAP, MAP, uc[0], uc[1], 6.5);
    if (!spots.length || (!dk && spots[0][2] > 3 + hullTiles(s.type) * 0.3)) { toast(T('Bring the ship within 3 tiles of land')); sfx('no'); return []; }
    var list = all ? s.garrison.slice() : s.garrison.slice(-(n || 1)), out = [];
    list.forEach(function (u, i) {
      var sp = spots[Math.min(i, spots.length - 1)]; s.garrison.splice(s.garrison.indexOf(u), 1);   /* each man a tile of his own while there are tiles */
      u.garrisoned = null; u.x = sp[0] + 0.5; u.y = sp[1] + 0.5; u.lx = u.x; u.ly = u.y; u.order = { type: 'idle' }; u.path = null; u.moving = false; out.push(u);
    });
    toast(T('{0} landed · {1}/{2} aboard', out.length, usedBy(s), s.gcap)); sfx('ok');
    return out;
  };
  /* a sunk ship: each man aboard is lost with a 50% chance (seeded by the ship and the man); the rest swim ashore to the nearest land within 6 tiles, else they are lost too */
  X.onSink = function (s) {
    var lost = 0, list = (s.garrison || []).splice(0);
    var spots = core.landSpots(function (x, y) { return walk(x, y); }, MAP, MAP, s.x, s.y, 6);
    list.forEach(function (u, i) {
      var die = ((Math.imul((s.id | 0) * 7919 + (u.id | 0) * 104729 + 13, 2654435761) >>> 0) / 4294967296) < 0.5 || !spots.length;
      u.garrisoned = null;
      if (die) { lost++; u.x = s.x; u.y = s.y; u.dead = true; u.hp = 0; }
      else { var sp = spots[i % spots.length]; u.x = sp[0] + 0.5; u.y = sp[1] + 0.5; u.lx = u.x; u.ly = u.y; u.order = { type: 'idle' }; u.path = null; }
    });
    try { burst(s.x, s.y, '#8a6238', 24, 80); burst(s.x, s.y, '#5a3d20', 12, 50); burst(s.x, s.y, '#e6f1f8', 14, 40); playAt('building_collapse', s.x, s.y, 0.6); } catch (_) {}
    if (s.team === 0 && (list.length || true)) { toast(T('The ship went down · {0} lost', lost)); }
    return lost;
  };

  /* ---------------------------------------------------------------- the deck fight ---------------------------------------------------------------- */
  function inRange(u, t, r) { var c = closestPoint(t, u.x, u.y); return Math.hypot(c[0] - u.x, c[1] - u.y) <= r; }
  function foeNear(u, r) {
    var best = null, bd = r * r + 1, i;
    for (i = 0; i < units.length; i++) { var t = units[i]; if (t.dead || t.garrisoned || t.team === u.team || t.animal || t.captured || t.neu || (t.peace && !t.rdn)) continue; var d = dist2(u.x, u.y, t.x, t.y); if (d < bd && d <= r * r) { bd = d; best = t; } }
    if (best) return best;
    for (i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead || b.team === u.team || b.scenery || b.type === 'farm' || b.type === 'palisade') continue; var c = closestPoint(b, u.x, u.y), d2 = dist2(u.x, u.y, c[0], c[1]); if (d2 < bd && d2 <= r * r) { bd = d2; best = b; } }
    return best;
  }
  function deck(u, dt) {
    var S = u.sh, D = SHIPS[u.type]; if (!D) return;
    S.fc = (S.fc || 0) - dt; if (S.fc > 0) return; S.fc = 0.5;
    /* the men aboard: ranged foot (bows and crossbows) shoot at range, -15% on a rolling deck (x0.85 damage, and the game's own arrow scatter applies); guns and siege stay silent until phase B */
    for (var i = 0; i < u.garrison.length; i++) {
      var m = u.garrison[i], md = DEFS[m.type]; if (m.dead || !md || !md.ranged || md.siege || md.engine || md.gun || md.mounted) continue;
      if (m.cd > 0) continue;
      var t = foeNear(u, urng(m)); if (!t) continue;
      m.cd = ucdr(m); m.fire = now();
      try { spawnArrow(m, t, uatk(m) * 0.85); playAt('bow_release', u.x, u.y, 0.6); } catch (_) {}
    }
    /* the ship's own weapon: the caravel's bow / swivel, the carrack's gun ports (hit chance = the civ's naval gun accuracy, gunacc.js SHIP_GUN_ACC, x0.75 against a moving target, x0.85 rolling deck) */
    if (D.atk > 0) {
      S.cd = (S.cd || 0) - 0.5; if (S.cd > 0) return;
      var tg = foeNear(u, D.rng); if (!tg) { S.cd = 0; return; }
      S.cd = D.cdr; u.fire = now();
      if (D.guns) {
        var acc = 0.6; try { var a = root.GUNACC && GUNACC.T && GUNACC.T.SHIP_GUN_ACC && GUNACC.T.SHIP_GUN_ACC[civOf(u.team)]; if (a) acc = a.base * (tg.moving || u.moving ? a.moving : 1); } catch (_) {}
        acc *= 0.85;
        for (var g = 0; g < D.guns; g++) {
          var hit = Math.random() < acc;
          try { burst(u.x + (Math.random() - 0.5) * 2, u.y + (Math.random() - 0.5) * 2, '#d9d9d9', 5, 26); playAt('bow_release', u.x, u.y, 0.5); } catch (_) {}
          if (hit) { try { spawnArrow(u, tg, D.atk, 'shot'); } catch (_) {} }
          else { try { var tx = (tg.x !== undefined ? tg.x : tg.cx) + (Math.random() - 0.5) * 3, ty = (tg.y !== undefined ? tg.y : tg.cy) + (Math.random() - 0.5) * 3; burst(tx, ty, '#cfe3f5', 6, 30); } catch (_) {} }
        }
      } else { try { spawnArrow(u, tg, D.atk); playAt('bow_release', u.x, u.y, 0.5); } catch (_) {} }
    }
  }
  /* damage taken by a ship (index.html damage()): arrows and building volleys do 35% to a hull */
  X.hull = function (t, src, amt) { return src && (src.kind === 'bld' || (src.kind === 'unit' && DEFS[src.type] && DEFS[src.type].ranged && !DEFS[src.type].siege)) ? amt * 0.35 : amt; };

  /* ---------------------------------------------------------------- drawing ---------------------------------------------------------------- */
  X.draw = function (u, sx, sy) {
    var S = u.sh || (u.sh = { h: 0 }), D = SHIPS[u.type], set = u.type, bob = Math.sin(now() * 1.7 + u.id) * (u.moving ? 1.6 : 1.1);
    var hx = Math.cos(S.h), hy = Math.sin(S.h), dir = 0, ok = false;
    try { dir = root.PE_SAILS.dirFor(w2s, u.x, u.y, hx, hy); } catch (_) {}
    /* team ring on the water: whose ship it is, from far off */
    var rz = (D && D.ring) || 5;
    ctx.save(); ctx.globalAlpha = 0.55; ctx.strokeStyle = teamHex(u.team); ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(sx, sy + 2, 11 * rz * 0.72, 5.5 * rz * 0.72, 0, 0, 7); ctx.stroke(); ctx.restore();
    wake(u, sx, sy, u.moving);
    try {
      ok = root.PE_SAILS.draw(ctx, set, sx, sy + bob, dir, now() + u.id * 0.37, { team: teamHex(u.team), civ: civOf(u.team), clip: u.moving || now() < (u.sh.sa || 0) ? 'sail' : 'moored', still: !(u.moving || now() < (u.sh.sa || 0)) });
      if (u.moving) u.sh.sa = now() + 0.6;
    } catch (_) { ok = false; }
    if (!ok) {   /* the set's frames are still loading: a plain hull, counted so a test can see it */
      root.__shipFallback = (root.__shipFallback | 0) + 1;
      ctx.save(); ctx.translate(sx, sy + bob); ctx.fillStyle = '#7a5a36'; ctx.strokeStyle = '#2b1d10'; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.ellipse(0, -6, 11 * rz * 0.8, 5.5 * rz * 0.7, 0, 0, 7); ctx.fill(); ctx.stroke(); ctx.restore();
    } else root.__shipDrawn = (root.__shipDrawn | 0) + 1;
    var top = hullTiles(u.type) * 8 + 14;
    if (u.flash > 0) { ctx.globalAlpha = Math.min(0.5, u.flash * 4); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.ellipse(sx, sy - 16, 11 * rz * 0.7, 6 * rz * 0.6, 0, 0, 7); ctx.fill(); ctx.globalAlpha = 1; }
    if (showHP(u)) drawBar(sx, sy - top, 40, u.hp / u.maxhp);
    var n = usedBy(u);
    if (u.team === 0 && (n > 0 || selection.indexOf(u) >= 0)) {   /* the cargo count: 12/34 */
      var tx = n + '/' + u.gcap; ctx.save(); ctx.font = 'bold 10px system-ui,sans-serif'; var w = ctx.measureText(tx).width + 8;
      ctx.fillStyle = 'rgba(20,16,10,.72)'; ctx.fillRect(sx - w / 2, sy - top - 14, w, 13); ctx.fillStyle = n >= u.gcap ? '#ffb070' : '#f0e6c8'; ctx.textAlign = 'center'; ctx.fillText(tx, sx, sy - top - 4); ctx.restore();
    }
  };
  /* the Harbor drawn over the water (the engine draws nothing else for it): a deck of planks on posts covering the footprint, water showing in the gaps and between the posts, the land end touching the
     shore, a small warehouse with a crane at the water end. Returns true (drawBuilding returns). */
  /* the baked Harbor (med_harbor, med_harbor_f; art/source/harbor): which sprite and whether it is mirrored, by the side the shore is on. The sprites are baked with the shore on the back-left edge (x = tx: land WEST)
     and on the front-right edge (land EAST); a mirror about the footprint centre gives land NORTH (back-right) and SOUTH (front-left). */
  X.sprKey = function (b) { var s = X.landSide(b); return (s[0] < 0 || s[1] < 0) ? 'med_harbor' : 'med_harbor_f'; };
  X.flip = function (b) { return X.landSide(b)[1] !== 0; };
  X.pier = function (b, ghost) {
    if (!ghost) root.__harborCanvas = (root.__harborCanvas | 0) + 1;   /* the canvas placeholder: only while the baked sprite is still loading (a test reads this) */
    var s = X.landSide(b), sz = b.size, p = b.done ? 1 : Math.max(0.15, b.progress || 0), horiz = s[0] !== 0, i, k;
    /* W(u, v): u counted from the LAND end (0) to the water end (sz), v across; a tile coordinate */
    var W = function (u, v) { return horiz ? [b.tx + (s[0] > 0 ? sz - u : u), b.ty + v] : [b.tx + v, b.ty + (s[1] > 0 ? sz - u : u)]; };
    var poly = function (pts, fill, stroke, lw) { ctx.beginPath(); pts.forEach(function (q, n) { n ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]); }); ctx.closePath(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || 1; ctx.stroke(); } };
    ctx.save(); ctx.globalAlpha = ghost ? 0.6 : (b.done ? 1 : 0.55 + 0.45 * p);
    /* u runs from the LAND end (0) to the water end (sz): W() maps it onto the tiles */
    var Wl = W;
    var PL = function (u, v, z) { var q = Wl(u, v), a = w2s(q[0], q[1]); return [a[0], a[1] - z]; };
    var Z = 6;
    poly([PL(0, 0, 0), PL(sz, 0, 0), PL(sz, sz, 0), PL(0, sz, 0)], 'rgba(8,28,48,.30)');                       /* the shade under the deck */
    /* posts: a grid through the footprint, dark, from the water to the deck */
    ctx.lineCap = 'butt';
    for (i = 0; i <= 2; i++) for (k = 0; k <= 2; k++) { var u = i * sz / 2, v = k * sz / 2, a0 = PL(u, v, -3), a1 = PL(u, v, Z); ctx.strokeStyle = '#3a2614'; ctx.lineWidth = 3.2; ctx.beginPath(); ctx.moveTo(a0[0], a0[1]); ctx.lineTo(a1[0], a1[1]); ctx.stroke(); ctx.strokeStyle = 'rgba(210,235,250,.5)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(a0[0] - 3, a0[1]); ctx.lineTo(a0[0] + 3, a0[1]); ctx.stroke(); }
    /* the deck: planks across, a gap of water between each */
    var n = sz * 4, g = 0.09;
    for (i = 0; i < n; i++) {
      var v0 = i * sz / n + g / 2, v1 = (i + 1) * sz / n - g / 2, col = i % 2 ? '#a6804f' : '#9b7648';
      poly([PL(0, v0, Z), PL(sz, v0, Z), PL(sz, v1, Z), PL(0, v1, Z)], col, 'rgba(60,38,20,.6)', 0.7);
    }
    /* the two camera-facing edges get a plank thickness */
    [[sz, 0, sz, sz], [0, sz, sz, sz]].forEach(function (e) { var a = PL(e[0], e[1], Z), c = PL(e[2], e[3], Z), a2 = PL(e[0], e[1], Z - 4), c2 = PL(e[2], e[3], Z - 4); poly([a, c, c2, a2], '#5e3f22'); });
    /* the land end: a stone-and-timber abutment on the shore */
    var l0 = PL(0, 0, Z), l1 = PL(0, sz, Z); ctx.strokeStyle = '#6c5a44'; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(l0[0], l0[1]); ctx.lineTo(l1[0], l1[1]); ctx.stroke();
    if (p > 0.55 || ghost) {   /* the warehouse at the water end (one tile) and a crane */
      var u0 = sz - 1.05, u1 = sz - 0.1, v0 = sz / 2 - 0.5, v1 = sz / 2 + 0.5, hh = 20, r0 = PL(u0, v0, Z), r1 = PL(u1, v0, Z), r2 = PL(u1, v1, Z), r3 = PL(u0, v1, Z);
      var t0 = PL(u0, v0, Z + hh), t1 = PL(u1, v0, Z + hh), t2 = PL(u1, v1, Z + hh), t3 = PL(u0, v1, Z + hh);
      var pal = (typeof BLD !== 'undefined' && BLD.dock) || { w1: '#b9915e', w2: '#8e673e', roof: '#6d4326', trim: '#4f301e' };
      poly([r3, r2, t2, t3], pal.w2, 'rgba(26,20,12,.55)', 1); poly([r2, r1, t1, t2], pal.w1, 'rgba(26,20,12,.55)', 1);
      var ap = [(t0[0] + t2[0]) / 2, (t0[1] + t2[1]) / 2 - 9];
      poly([t0, t1, ap], '#5c3a20', 'rgba(26,20,12,.5)', 0.9); poly([t1, t2, ap], '#7a4f2c', 'rgba(26,20,12,.5)', 0.9); poly([t2, t3, ap], '#8d5c33', 'rgba(26,20,12,.5)', 0.9); poly([t3, t0, ap], '#6d4326', 'rgba(26,20,12,.5)', 0.9);
      var door = PL((u0 + u1) / 2, v1, Z); ctx.fillStyle = '#2d2014'; ctx.fillRect(door[0] - 3, door[1] - 11, 6, 11);
      var c0 = PL(sz - 0.4, 0.35, Z), c1 = PL(sz - 0.4, 0.35, Z + 30), c2 = PL(sz + 0.55, 0.35, Z + 27);   /* the crane: a mast, a boom over the water and a hanging rope */
      ctx.strokeStyle = '#4a2f18'; ctx.lineWidth = 2.4; ctx.beginPath(); ctx.moveTo(c0[0], c0[1]); ctx.lineTo(c1[0], c1[1]); ctx.lineTo(c2[0], c2[1]); ctx.stroke();
      ctx.strokeStyle = '#d9c7a0'; ctx.lineWidth = 0.9; ctx.beginPath(); ctx.moveTo(c2[0], c2[1]); ctx.lineTo(c2[0], c2[1] + 13); ctx.stroke();
      if (b.done && !ghost) { var fl = PL(sz / 2 + 0.6, sz / 2, Z + hh + 14); try { drawBanner(b, fl[0], fl[1]); } catch (_) {} }
    }
    ctx.restore();
    if (!b.done && !ghost) { var bp = PL(sz / 2, sz / 2, Z + 30); drawBar(bp[0], bp[1] - 6, 30, p); }
    if (!ghost && (selection.indexOf(b) >= 0 || b.hp < b.maxhp)) { var hp = PL(sz / 2, sz / 2, Z + 52); drawBar(hp[0], hp[1], 34, b.hp / b.maxhp); }
    return true;
  };

  /* ---------------------------------------------------------------- the command card, taps ---------------------------------------------------------------- */
  var pickBoard = false;
  X.picking = function () { return pickBoard; };
  X.acts = function (selection, counts, enemy, first) {
    if (!E() || enemy || !selection.length) return [];
    var out = [], mine = selection.filter(function (s) { return s.team === 0; });
    if (!mine.length) return out;
    if (counts.vill && hasWater() && !(typeof CAMP !== 'undefined' && CAMP)) out.push({ l: 'Harbor', s: 'Harbor', c: '150w', t: 'dock' });
    if (counts.dock && first.kind === 'bld' && first.done && mine.every(function (s) { return s.type === 'dock'; })) {
      Object.keys(SHIPS).forEach(function (k) { out.push({ l: SHIPS[k].name, s: SHIPS[k].name, c: costStr(SHIPS[k].cost), t: k, q: 1 }); });
    }
    var ships = mine.filter(function (s) { return s.kind === 'unit' && s.ship; });
    if (ships.length === 1 && ships[0].garrison.length) {
      out.push({ l: 'Unload all', s: 'Unload all', c: '', t: 'ungarrison', fn: function () { var u = X.unload(ships[0], true); if (u.length) selection = u; refreshPanel(true); } },
        { l: 'Unload', s: 'Unload', c: '', t: 'unloadone', ic: ICON.ungarrison, fn: function () { var u = X.unload(ships[0], false, 1); if (u.length) selection = u; refreshPanel(true); } });
    }
    var land = mine.filter(X.canBoard);
    if (land.length && units.some(function (u) { return u.ship && u.team === 0 && !u.dead; })) {
      out.push({ l: 'Board', s: 'Board', c: '', t: 'boardship', ic: ICON.cog, fn: function () { pickBoard = !pickBoard; if (pickBoard) { placing = null; toast(T('Tap the ship to board')); } refreshPanel(true); } });
    }
    return out;
  };
  function costStr(c) { var s = []; for (var k in c) s.push(c[k] + k); return s.join(' '); }
  /* a tap or right-click (mode 'cmd'); e = the entity under it. Returns true when it was a ship order. mode 'sel' (a mouse left click) only selects. */
  X.tap = function (px, py, wx, wy, mode, e) {
    if (!E()) return false;
    var sel = selUnits(0), ships = sel.filter(function (u) { return u.ship; }), land = sel.filter(X.canBoard);
    if (pickBoard) {
      pickBoard = false;
      if (e && e.kind === 'unit' && e.ship && e.team === 0) { X.board(land, e); ping(e.x, e.y, '#7fd4ff'); } else { toast(T('Board cancelled')); sfx('no'); }
      refreshPanel(true); return true;
    }
    if (mode === 'sel') return false;
    if (e && e.kind === 'unit' && e.ship && e.team === 0 && mode === 'cmd' && land.length && ships.indexOf(e) < 0) { X.board(land, e); ping(e.x, e.y, '#7fd4ff'); refreshPanel(true); return true; }
    if (!ships.length) return false;
    if (e && ((e.kind === 'unit' && e.team === 1) || (e.kind === 'bld' && e.team === 1) || (e.kind === 'unit' && e.team === 0))) return false;   /* an enemy or one of your own: the normal tap (attack, select) */
    if (e && e.kind === 'bld') return false;
    var toWater = isW(Math.floor(wx), Math.floor(wy)), n = X.move(ships, wx, wy, land.length > 0);
    if (land.length && !toWater) orderMove(land, wx, wy);   /* a mixed selection: the men walk, the ships sail to the shore beside the spot */
    if (n || (land.length && !toWater)) { ping(wx, wy, toWater ? '#7fd4ff' : '#9fe08a'); sfx('ok'); }
    refreshPanel(true); return true;
  };
  X.stats = function (u) {
    var D = SHIPS[u.type], n = usedBy(u);
    return '<span class="pst" title="' + T('Deck') + '">' + n + '/' + u.gcap + '</span>' + (D && D.atk ? '<span class="pst">' + D.atk + '</span>' : '') + '<span class="pst">' + (Math.round(D.spd * 10) / 10) + '</span>';
  };

  if (E()) { install(); } else if (root.addEventListener) { root.addEventListener('DOMContentLoaded', install); }
})(typeof window !== 'undefined' ? window : this);
