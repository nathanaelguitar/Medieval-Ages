/* Medieval Ages: SHIPS, phase A (docs/SHIPS_GAMEPLAY.md "Phase A done"). Classic script, loaded after the game script (it needs DEFS, units, tiles ...) and after ship_sails.js / ship_sail_render.js.
 *
 *   WHAT   the Harbor (DEFS.dock, 'Puerto'): a coast-only building that trains the three ships; the ships (cog, caravel, carrack) as ordinary units (u.ship = true, u.sh = the ship's own state) that sail on WATER tiles only;
 *          land units board a ship at the shore (right-click it, or the Board button) and step off at a shore (Unload buttons); ranged men aboard and the ship's own bow / guns fire at foes in range;
 *          a ship grapples an enemy hull (right-click it, or tap it, with only ships selected), closes, throws the grapnel and fights the deck melee; the winner takes the prize.
 *   WHERE  one table, SHIPS, below. Everything the engine needs is attached to it at load (install()): DEFS rows, icons, hotkeys, Spanish strings.
 *   HOW    pure functions first (PE_SHIPS.core: slot math, the water A* route, coast test, loading plan; node-testable, tests/unit/ships.test.cjs); the engine glue after them reaches the game's bindings at call time.
 *   HOOKS  index.html: spawnFrom, updUnit (PE_SHIPS.upd, the 'boardship' order), drawUnit (PE_SHIPS.draw), drawBuilding (PE_SHIPS.pier), canPlace (dock on a coast), tap (PE_SHIPS.tap), the command card (PE_SHIPS.acts),
 *          kill (PE_SHIPS.onSink), mkUnit (PE_SHIPS.init), ungarrison (PE_SHIPS.unload). window.js trUnit shifts the ship's goal and exportDormant / importDormant carry cargo by id. save.js saves `sh`.
 *   NOT    galleys / nef / galleon, trade (docs/SHIPS_GAMEPLAY.md phase B); the grapple and boarding fight is item 33 slice 1 (no plank crossing, no deck crowding cap,
 *          no cut-free and no high-deck bonus yet); siege fires from the deck only in phase B; the realistic cog_r / longboat_r sets are NOT used.
 * Repair hook: PE_SHIPS.repairable(u) is the generic test the Repair feature plugs ships into (true for a hurt ship of yours). */
(function (root) {
  'use strict';
  var X = root.PE_SHIPS = root.PE_SHIPS || {};

  /* ---------------------------------------------------------------- the table (name / cost / time / hp ... in one place) ---------------------------------------------------------------- */
  var SHIPS = {
    /* cap = deck slots (docs/SHIPS_GAMEPLAY.md 3.1: slots = round(4 x sqrt(real fighting men)): cog 34, caravel 24, carrack 60); spd in tiles per second; ring = selection ellipse scale; the guns (docs/SHIPS_GAMEPLAY.md 'Ship guns'): atk = damage of ONE ball, guns = balls per salvo (the carrack's three ports on the side facing the target, 0.22 s apart; the caravel's one swivel / light bombard), rng = gun range in tiles (bombard 11, trebuchet 16: carrack 10, caravel 6), cdr = seconds between salvos, splash = blast radius, bld = x damage on a building */
    cog:     { name: 'Cog',     es: 'Coca',     hp: 200, cost: { w: 120 },          t: 25, minAge: 2, spd: 3.1, turn: 1.9, cap: 34, atk: 0,  rng: 0,   cdr: 0,   ring: 6,   guns: 0, note: 'Transport' },
    caravel: { name: 'Caravel', es: 'Carabela', hp: 260, cost: { w: 150, g: 60 },   t: 30, minAge: 3, spd: 5.0, turn: 2.6, cap: 24, atk: 12, rng: 6,   cdr: 2.5, ring: 5.4, guns: 1, splash: 0.8, bld: 0.5, note: 'Scout' },
    /* the Viking longboat: not yet buildable (hidden: no Harbor button); no guns, so it shoots ARROWS from its own crew (a bow, `bow: true`) like an unarmed-by-guns ship should; the cog has no weapon and invents none */
    longboat:{ name: 'Longboat', es: 'Drakkar', hidden: true, hp: 150, cost: { w: 100 }, t: 25, minAge: 2, spd: 4.2, turn: 2.2, cap: 20, atk: 5, rng: 6, cdr: 1.4, ring: 5.4, guns: 0, bow: true, note: 'Raider' },
    carrack: { name: 'Carrack', es: 'Carraca',  hp: 600, cost: { w: 220, g: 180 },  t: 48, minAge: 4, spd: 3.6, turn: 1.5, cap: 60, atk: 22, rng: 10,  cdr: 6.0, ring: 7.4, guns: 3, splash: 1.2, bld: 1.0, note: 'Gun ports' },
    /* the fishing boat (docs/SHIPS_GAMEPLAY.md 3.11; docs/UNFINISHED.md item 34): a small unarmed skiff, no deck slots. It is the only ship that takes a `fish`
       order: sail to a shoal, work it (rate FISH.rate, the villager gather rate + 10%), carry 20 food back to a Harbor. Drawn with the cog's baked set at hull 3.4
       tiles and bare poles (see DECKART), so it reads as a small open boat among the cogs. A shoal tile holds 250 food (window.js FISH.tile). */
    fish:    { name: 'Fishing boat', es: 'Barco pesquero', hp: 90, cost: { w: 75 }, t: 20, minAge: 2, spd: 2.7, turn: 2.2, cap: 0, atk: 0, rng: 0, cdr: 0, ring: 3.6, guns: 0, fish: true, hull: 3.4, note: 'Fishing' }
  };
  /* the fishing numbers, in one place: rate = the villager GATHER_RATE (1.1 food/s) + 10% (docs 3.11 "same rate as a forager plus 10%"); carry 20 (3.11); seek = how far a
     boat looks for another shoal tile when its own is worked out. A shoal tile's 250 food is FISH.tile in window.js (the generator), read here for the HUD only. */
  var FISH = X.FISH = { carry: 20, rate: 1.21, seek: 26, tile: 250 };
  /* the small bake the fishing boat wears: the cog set, cog-hull scaled to its own 3.4 tiles, no sails and no pennant (an open working boat) */
  var DECKART = { fish: { set: 'cog', sails: false, flags: false } };
  var DOCK = { name: 'Harbor', es: 'Puerto', hp: 700, size: 3, hh: 30, t: 35, cost: { w: 150 }, minAge: 2 };
  /* THE GUN PROFILES (docs/SHIPS_GAMEPLAY.md "Ship guns"): chosen from history, period before 1600. shot 'ball' = one iron / stone ball: long range, one blast, strong against buildings and hulls, scatters with range
     (the cannon-type guns: ATTACK GROUND, T, takes only these); 'grape' = a canister / langrage / hailshot charge: short range, a wide spread that hits every man in it, little against buildings and hulls, auto-fired at men only;
     'chain' (rigging) is in the table for the later galleon. n = balls per salvo (0.22 s apart), atk = damage of one ball (grape: of the charge at its centre), rng tiles (bombard 11, trebuchet 16), cdr seconds between salvos,
     spread = blast radius in tiles, vsBld / vsShip = multipliers on a building / a hull, arcs = where the guns bear ('broadside' = the beam, the ship turns to bring them; 'rail' = any side; 'bow' = ahead only). */
  var GUNS = {
    cog: [],
    caravel: [
      { id: 'falconet', shot: 'ball', n: 1, atk: 10, rng: 6, cdr: 2.0, spread: 0.8, vsBld: 0.4, vsShip: 0.8, arcs: 'rail',
        why: 'A caravel (c.1450-1500) carried a few light breech-loading bombards / lombards and falconets on the rail: small bore, quick to serve, a little ball: fast reload, low damage, short range, little against stone or oak.' },
      { id: 'swivel', shot: 'grape', n: 1, atk: 5, rng: 3.5, cdr: 1.0, spread: 1.4, vsBld: 0.05, vsShip: 0.1, arcs: 'rail',
        why: 'Swivel guns (from the 14th c.) were fired with canister / grapeshot against boarders and boats at short range, with several chambers readied so they rattle off fast; they cannot sink a ship.' }
    ],
    carrack: [
      { id: 'broadside', shot: 'ball', n: 3, atk: 22, rng: 10, cdr: 6.0, spread: 1.2, vsBld: 1.0, vsShip: 1.0, arcs: 'broadside',
        why: 'A carrack (late 15th - 16th c.: the Mary Rose class) mounted a few heavy muzzle-loading cannon / bombards in gunports on the main deck (the Mary Rose had 12 port pieces, 4 cannon and 2 culverins in 1545): heavy, slow to reload, hard hitting ball; inaccurate at range.' },
      { id: 'castles', shot: 'grape', n: 2, atk: 6, rng: 4, cdr: 1.5, spread: 1.6, vsBld: 0.05, vsShip: 0.1, arcs: 'rail',
        why: 'The same ship carried dozens of light breech-loaders on its castles (the Mary Rose: 30 bases and 20 hailshot pieces, canister packed with flints): a short-range shower on the men of anyone coming alongside.' }
    ],
    /* later ships, data only (no table entry in SHIPS yet) */
    galley: [{ id: 'bow chaser', shot: 'ball', n: 1, atk: 30, rng: 9, cdr: 7.0, spread: 1.2, vsBld: 1.0, vsShip: 1.0, arcs: 'bow', why: 'Mediterranean galleys of the 1500s carried one heavy bow-chaser (a bombard or a cannon) firing along the keel, slow to load; the oars made a broadside impossible.' },
             { id: 'swivels', shot: 'grape', n: 2, atk: 4, rng: 3.5, cdr: 1.2, spread: 1.4, vsBld: 0.05, vsShip: 0.1, arcs: 'rail', why: 'Light guns on the rail against boarders, as on every ship of the period.' }],
    nef: [{ id: 'swivels', shot: 'grape', n: 1, atk: 4, rng: 3.5, cdr: 1.2, spread: 1.4, vsBld: 0.05, vsShip: 0.1, arcs: 'rail', why: 'A merchant nef, little more than a few swivels and the crew.' }],
    galleon: [{ id: 'broadside', shot: 'ball', n: 5, atk: 26, rng: 11, cdr: 7.0, spread: 1.3, vsBld: 1.0, vsShip: 1.0, arcs: 'broadside', why: 'The galleon (from the 1540s, mostly after 1600): a long gun deck, a heavy broadside of cast guns.' },
               { id: 'chain', shot: 'chain', n: 2, atk: 8, rng: 5, cdr: 5.0, spread: 1.0, vsBld: 0, vsShip: 0.3, arcs: 'broadside', why: 'Chain / bar shot against sails and rigging (the Mary Rose carried bar and chain shot).' }]
  };
  X.GUNS = GUNS;
  Object.keys(SHIPS).forEach(function (k) {   /* the ship's table entry carries its ball profile (atk, rng, cdr, guns, splash, bld): stats, the panel and the unit tests read these */
    var b = (GUNS[k] || []).filter(function (g) { return g.shot === 'ball'; })[0];
    if (b) { SHIPS[k].atk = b.atk; SHIPS[k].rng = b.rng; SHIPS[k].cdr = b.cdr; SHIPS[k].guns = b.n; SHIPS[k].splash = b.spread; SHIPS[k].bld = b.vsBld; }
  });
  X.SHIPS = SHIPS; X.DOCK = DOCK;
  var SLOT_SIEGE = { ram: 4, mangonel: 3, springald: 3, treb: 5, cannon: 4 };   /* docs 3.1: siege 3 to 5 */
  var BOARD_REACH_K = 0.6;
  var ES = {
    'Harbor': 'Puerto', 'Cog': 'Coca', 'Caravel': 'Carabela', 'Carrack': 'Carraca', 'Board': 'Embarcar', 'Unload all': 'Desembarcar todo', 'Unload': 'Desembarcar', 'Unload {0}': 'Desembarcar {0}',
    'Transport': 'Transporte', 'Scout': 'Explorador', 'Gun ports': 'Troneras', 'Port': 'Puerto', 'Harbor: the coast only': 'Puerto: solo en la costa',
    'The ship is full · {0}/{1}': 'El barco está lleno · {0}/{1}', 'Bring the ship to the shore': 'Lleva el barco a la orilla', 'Bring the ship within 3 tiles of land': 'Lleva el barco a menos de 3 casillas de tierra',
    '{0} boarded · {1}/{2} aboard': '{0} a bordo · {1}/{2} embarcados', '{0} landed · {1}/{2} aboard': '{0} desembarcados · {1}/{2} a bordo', 'No sea route there': 'No hay ruta por mar',
    'Tap the ship to board': 'Toca el barco para embarcar', 'Board cancelled': 'Embarque cancelado', 'Nobody is aboard': 'Nadie está a bordo', '{0} aboard': '{0} a bordo', 'The ship went down · {0} lost': 'El barco se hundió · {0} perdidos',
    'Ships sail on water': 'Los barcos navegan por el agua', 'Out of reach: no water within gun range of that spot': 'Fuera de alcance: no hay agua a tiro de ca\u00f1\u00f3n de ese punto', 'Deck': 'Cubierta', 'Needs water nearby': 'Hace falta agua cerca',
    'Fishing boat': 'Barco pesquero', 'Fishing': 'Pesca', 'Fish': 'Pescar', 'Catch': 'Captura', 'Fish shoal': 'Banco de peces',
    'No shoal in these waters': 'No hay bancos de peces en estas aguas', 'The shoal is fished out': 'El banco se ha agotado',
    'A fishing boat lands its catch at a Harbor': 'El barco pesquero descarga la captura en un Puerto', 'A fishing boat works a shoal': 'Un barco pesquero trabaja el banco'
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
  /* a hull that can ferry men: your ship, alive, with deck slots (the fishing boat's cap is 0, so it never counts) */
  core.carriesMen = function (u, ships) { var d = u && ships && ships[u.type]; return !!(u && u.ship && !u.dead && u.team === 0 && d && d.cap > 0); };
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
  function hullTiles(type) { try { var m = POCKET_EMPIRES_SPRITES[type]; if (m && m.hull_tiles) return m.hull_tiles; } catch (_) {} var d = SHIPS[type]; if (d && d.hull) return d.hull; return { cog: 6.6, caravel: 6.0, carrack: 8.5, fish: 3.4 }[type] || 6; }
  X.canBoard = function (u) { return !!u && u.kind === 'unit' && !u.ship && !u.dead && !u.garrisoned && u.team === 0 && !u.animal; };
  X.repairable = function (u) { return !!(u && u.ship && !u.dead && u.hp < u.maxhp); };   /* the generic hook for the Repair feature */
  /* does the player own a hull that could carry a march, awake or asleep? The water line asks this before it
     tells him to build a boat. A page without the game's unit lists (a node test) simply owns none. */
  X.hasCarrier = function () {
    function scan(list) { if (!list) return false; for (var i = 0; i < list.length; i++) if (core.carriesMen(list[i], SHIPS)) return true; return false; }
    var found = false;
    try { if (typeof units !== 'undefined' && scan(units)) found = true; } catch (_) {}
    if (!found) try { var st = root.PE_WINDOW && root.PE_WINDOW.state ? root.PE_WINDOW.state() : null; if (st && st.dormant && st.dormant.forEach) st.dormant.forEach(function (r) { if (!found && scan(r.units)) found = true; }); } catch (_) {}
    return found;
  };

  function install() {
    if (!E() || install.done) return; install.done = true;
    var k;
    try { window.ES = Object.assign(window.ES || {}, ES); } catch (_) {}   /* the Spanish strings first: the names below go through tr() */
    for (k in SHIPS) { var s = SHIPS[k]; DEFS[k] = { name: T(s.name), hp: s.hp, atk: s.atk, rng: s.rng, cdr: s.cdr || 1, spd: s.spd, cost: s.cost, t: s.t, minAge: s.minAge, at: 'dock', ship: true, gcap: s.cap, ring: s.ring, splash: s.splash, bld: s.bld, guns: s.guns }; }
    DEFS.dock = { name: T(DOCK.name), hp: DOCK.hp, size: DOCK.size, hh: DOCK.hh, t: DOCK.t, cost: DOCK.cost, minAge: DOCK.minAge, dock: true };
    try { BLD.dock = { w1: '#b9915e', w2: '#8e673e', roof: '#6d4326', trim: '#4f301e' }; } catch (_) {}
    try {
      HK.dock = 'V'; HK.cog = 'Q'; HK.caravel = 'W'; HK.carrack = 'E'; HK.boardship = 'B';
      HK.fish = 'R';
      ICON.dock = '<svg viewBox="0 0 20 20"><path d="M2 14.5c2.2 1.4 3.8 1.4 6 0s3.8-1.4 6 0 2.6 1 4 0" fill="none" stroke="#7fb4e6" stroke-width="1.5" stroke-linecap="round"/><path d="M3 11.5h14M5 11.5v4M10 11.5v4M15 11.5v4" stroke="#c89b52" stroke-width="1.6" stroke-linecap="round"/><path d="M6 11.5V6.5L10 4l4 2.5v5" fill="none" stroke="#e8e2d2" stroke-width="1.4" stroke-linejoin="round"/></svg>';
      var hull = function (sail) { return '<svg viewBox="0 0 20 20"><path d="M2.5 12.5h15l-2.2 4H4.7z" fill="#c89b52" stroke="#e8e2d2" stroke-width="1"/><path d="M10 12V3.2" stroke="#e8e2d2" stroke-width="1.4"/>' + sail + '</svg>'; };
      ICON.cog = hull('<path d="M10.4 4.2h5.2v6.6h-5.2z" fill="#e8e2d2"/><path d="M3 12.5V9.5h3v3" fill="none" stroke="#e8e2d2" stroke-width="1"/>');
      ICON.caravel = hull('<path d="M10.4 4 16 10.8h-5.6z" fill="#e8e2d2"/><path d="M9.6 5.5 5.5 10.8h4.1z" fill="#d9cfae"/>');
      ICON.carrack = hull('<path d="M5 6h4.6v5H5zM10.4 4h5.2v7h-5.2z" fill="#e8e2d2"/><path d="M3.2 12.5V8.8h2.4" fill="none" stroke="#e8e2d2" stroke-width="1"/>');
      /* the fishing boat: a low open hull under a net, no sail */
      ICON.fish = '<svg viewBox="0 0 20 20"><path d="M3 12.5h14l-2 3.5H5z" fill="#c89b52" stroke="#e8e2d2" stroke-width="1"/><path d="M6 9.5c2.6-1.6 5.4-1.6 8 0" fill="none" stroke="#8fd6f0" stroke-width="1.4" stroke-dasharray="2 1.2"/><path d="M12 6.2c1.4-.9 2.6-.9 3.6-.2-1 .8-2.2 1-3.6.2z" fill="#8fd6f0"/><path d="M4.6 12.5 3.4 6" stroke="#e8e2d2" stroke-width="1.1" stroke-linecap="round"/></svg>';
    } catch (_) {}
    try { SIGHT.cog = 7; SIGHT.caravel = 10; SIGHT.carrack = 8; SIGHT.fish = 6; } catch (_) {}   /* how far a ship sees (the fog) */
    try { if (root.PE_SAILS) ['cog', 'caravel', 'carrack'].forEach(function (s) { root.PE_SAILS.ready(s); }); } catch (_) {}   /* the manifests load now, the frames when a ship is drawn */
  }
  X.install = install;

  /* mkUnit hook: a ship carries its own state */
  X.init = function (u) { u.ship = true; if (!u.sh) u.sh = { h: 0.8, cd: {}, fc: 0 }; };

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
  /* ------------------------------------------------ long voyages: sail by hops ------------------------------------------------
     docs/UNFINISHED.md item 35 ("Long voyages stay compressed"): the owner rejected real-time sea passages ("no. let's make it
     compressed like on land"). A ship ordered PAST the window therefore sails the way a man walks the land (roam.js hopFor): each
     hop is routed on the window's own water to a point about HOP tiles toward the ship's GLOBAL goal, and the window follows the
     ship (it is the group: window.js tick), so a Channel crossing is minutes of play, never a real-time passage. The hop keeps the
     ship's own speed (SHIPS[type].spd), so a long leg takes no longer than a march of the same length and nothing on land changes.
     The goal is GLOBAL, so trUnit must never shift it (it shifts only S.gx/gy). sh is a saved field, so a ship that sleeps in a
     dormant chunk or comes back from a save keeps its goal and sails on; any other order than 'move' ends the voyage (farOff). */
  var HOP = 24;   /* tiles per hop */
  function winSt() { try { return root.PE_WINDOW && root.PE_WINDOW.state ? root.PE_WINDOW.state() : null; } catch (_) { return null; } }
  function farOn(u) { return !!(u.sh && u.sh.fx !== undefined && u.sh.fy !== undefined); }
  function goalInWin(st, S) { return S.fx >= st.ox && S.fy >= st.oy && S.fx < st.ox + MAP && S.fy < st.oy + MAP; }   /* is the GLOBAL goal inside the window this hop is planned in */
  function landNear4(u) {   /* the nearest non-water tile within four tiles of her, or 0: is she lying against a coast */
    for (var r = 1; r <= 4; r++) for (var j = -r; j <= r; j++) for (var i2 = -r; i2 <= r; i2++) {
      var x = Math.round(u.x) + i2, y = Math.round(u.y) + j; if (x < 0 || y < 0 || x >= MAP || y >= MAP) continue;
      if (!isW(x + 0.5, y + 0.5)) return r; }
    return 0; }
  function farOff(u) { if (u.sh) { u.sh.fx = u.sh.fy = undefined; u.sh.fbt = 0; u.sh.fbn = 0; u.sh.fbw = undefined; } }
  function waterNear(tx, ty, gx, gy, R) {   /* the water tile nearest (gx, gy) on the nearest ring around (tx, ty) that holds any: all in window tiles */
    var best = null, bd = 1e9;
    for (var r = 0; r <= R; r++) {
      for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
        var x = tx + i, y = ty + j; if (x < 2 || y < 2 || x > MAP - 3 || y > MAP - 3) continue;   /* the window's own margin, as the land hop (roam.js hopFor) */
        if (!isW(x + 0.5, y + 0.5)) continue;
        var d = Math.hypot(x + 0.5 - gx, y + 0.5 - gy); if (d < bd) { bd = d; best = [x, y]; }
      }
      if (best) return best;
    }
    return null;
  }
  function farFail(u, m) { try { if (!(u.sh && u.sh.fq)) { toast(T(m)); sfx('no'); } } catch (_) {} }
  /* one hop toward the ship's global goal: writes its own 'move' order and path. Returns false when the voyage cannot go on
     (the ship is at the goal, or no water leads toward it after a few tries). dt paces the retry beat. */
  function farHop(u, dt) {
    var st = winSt(); if (!st) return false;
    var S = u.sh, gx = u.x + st.ox, gy = u.y + st.oy, d = Math.hypot(S.fx - gx, S.fy - gy);
    if (d < 2.5) { S.fend = 'goal'; farOff(u); u.order = { type: 'idle' }; u.path = null; return false; }   /* arrived: the men unload from here */
    S.fbt = Math.max(0, (S.fbt || 0) - (dt || 0));
    if (S.fbt > 0) { if (!u.order || u.order.type !== 'move') u.order = { type: 'move' }; return true; }   /* a hop that failed waits out its beat instead of planning 20 times a second; the order stays a voyage, so an idle frame is never read as a cancel */
    /* The aim must land PAST the follow line: window.js tick shifts when the group's centre passes MAP - margin, so the aim is clamped to
       MAP - lim with lim < margin. lim also keeps it off the window edge. (With margin 12 the aim reaches 40, with margin 8 it reaches 44.) */
    var m = Math.max(6, st.margin || 8), lim = Math.max(4, Math.min(9, m - 4));
    var ang = Math.atan2(S.fy - gy, S.fx - gx), tries = [HOP, HOP / 2, HOP / 4], i;
    for (i = 0; i < tries.length; i++) {
      var want = Math.min(tries[i], d - 1); if (want < 6) break;
      var tx = Math.round(gx + Math.cos(ang) * want - st.ox), ty = Math.round(gy + Math.sin(ang) * want - st.oy);
      tx = Math.max(lim, Math.min(MAP - lim, tx)); ty = Math.max(lim, Math.min(MAP - lim, ty));
      var w = waterNear(tx, ty, S.fx - st.ox, S.fy - st.oy, i === 0 ? 8 : 12);   /* water on the rings around the hop target, the one nearest the GOAL (window coords, like tx/ty) */
      if (!w) continue;
      var wd = Math.hypot(w[0] + 0.5 + st.ox - S.fx, w[1] + 0.5 + st.oy - S.fy);
      if (!(wd < d - 0.75)) continue;   /* this water is no closer to the goal than the ship is */
      if (setRoute(u, w[0], w[1])) { S.fbn = 0; return true; }
    }
    /* The hop aim lies past the sea (a goal inland, or a shore past a headland): the water nearest the GOAL is the sea's nearest approach,
       found from the goal clamped into the window. Aiming that (not the water around the ship) is what puts her against the coast the men land on. */
    var gwx = Math.max(2, Math.min(MAP - 3, Math.round(S.fx - st.ox))), gwy = Math.max(2, Math.min(MAP - 3, Math.round(S.fy - st.oy)));
    /* The radius must reach the coast from a goal well inland (a town fifty tiles up a valley): 16 rings was short, and the voyage then failed with
       "No sea route there" while she lay against the very shore the men would land on. 36 rings is one lookup per hop, not per frame. */
    var cw = null; try { cw = core.nearestWater(water, MAP, MAP, gwx, gwy, goalInWin(st, S) ? 36 : 16, false); } catch (_) { cw = null; }
    if (cw) {
      var cd = Math.hypot(cw[0] + 0.5 + st.ox - S.fx, cw[1] + 0.5 + st.oy - S.fy), cg = Math.hypot(cw[0] + 0.5 - u.x, cw[1] + 0.5 - u.y);
      if (cd < d - 0.75 && cg > 1 && setRoute(u, cw[0], cw[1])) { S.fbn = 0; return true; }
      /* A route that came back false is water she cannot reach, a lake inside the window or a bay cut off from her. That is
         not a landing and it is not the end of the voyage: fall through to the stall beat below, which plans again. */
    }
    /* Land within unloading reach is the ONLY way a voyage ends as a landing, whatever the window is showing. Open water is
       never the shore, however far the goal has been dragged past the edge of a window that is following someone else. */
    if (landNear4(u)) { S.fend = "shore"; farOff(u); u.order = { type: "idle" }; u.path = null; return false; }
    /* Not the shore and no water brings her nearer: wait one beat and plan again. Two states are waits and are not judged,
       because each is progress the player can see: the window MOVED since the last stall (the pull in window.js tick is
       carrying her toward her goal), or she is at the window EDGE with a unit the player picked holding the window back,
       so the voyage is intact and sails on when the window returns. A ship stalled in open water with a still window and
       not at its edge has no sea route, and says so once. */
    var edge = u.x < 2 * m || u.x > MAP - 2 * m || u.y < 2 * m || u.y > MAP - 2 * m;
    var wkey = st.ox * 4096 + st.oy;
    if (edge || S.fbw !== wkey) { S.fbw = wkey; S.fbn = 0; }
    S.fbn = (S.fbn || 0) + 1; S.fbt = 0.6; u.order = { type: 'move' };   /* waiting out the beat keeps the order a voyage (X.upd plans the next hop) */
    if (S.fbn > 6) { S.fend = 'fail'; farOff(u); u.order = { type: 'idle' }; u.path = null; farFail(u, 'No sea route there'); return false; }
    return true;
  }
  /* a long voyage: a GLOBAL water goal (window coords would be shifted under the ship as the window follows). quiet: no toast (a rally or a mixed order). */
  X.far = function (u, gx, gy, quiet) {
    if (!u || !u.ship || u.dead || !winSt()) return false;
    var S = u.sh || (u.sh = { h: 0, cd: {}, fc: 0 });
    S.fx = gx; S.fy = gy; S.fbt = 0; S.fbn = 0; S.fbw = undefined; S.fq = quiet ? 1 : 0; S.fend = null; u.path = null; u.pi = 0;
    farHop(u, 0);
    /* true unless no sea route exists: a ship already at the shore nearest the goal has taken the order, and stays there, which is what X.move does inside the window */
    return S.fend !== 'fail';
  };
  /* list of ships to a point (tile coordinates, float): a land point sails to the nearest water (the ship stops at the shore); several ships take different water tiles around it */
  X.move = function (list, wx, wy, quiet) {
    var taken = {}, n = 0, fail = 0, st = winSt();
    list.forEach(function (u, i) {
      if (!u.ship || u.dead) return;
      farOff(u);   /* a plain order replaces a long voyage */
      if (st && (wx < 0 || wy < 0 || wx > MAP - 1 || wy > MAP - 1)) {   /* a goal past the window (a tap on the far shore): sail to it by hops. A tap ON the rim is an ordinary tap */
        if (X.far(u, wx + st.ox, wy + st.oy, quiet)) n++; else fail++; return;
      }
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
    var S = u.sh || (u.sh = { h: 0, cd: {}, fc: 0 }), D = SHIPS[u.type] || { spd: 2, turn: 2 };
    u.moving = false;
    if (!isW(u.x, u.y)) { var nw = core.nearestWater(water, MAP, MAP, u.x, u.y, 6, false); if (nw) { u.x = nw[0] + 0.5; u.y = nw[1] + 0.5; u.path = null; } }   /* a safety net: a ship that ended up on land goes back to the nearest water */
    var ot = u.order && u.order.type, gunO = ot === 'agnd' || (ot === 'attack' && !u.order.auto && SHIPS[u.type] && SHIPS[u.type].atk > 0),
        fishO = ot === 'fish' && !!u.order.res && !!(SHIPS[u.type] && SHIPS[u.type].fish),   /* a fishing boat's shoal order (below); any other ship drops it like any non-gun order */
        grO = ot === 'grapple' && !!u.order.target;   /* the player's grapple and boarding order (below) */
    /* Any other order ends a long voyage, and a gun or shoal order does too: she is not sailing to that shore any more, so the goal is cleared even though the
       order itself stays (gunStep and fishStep run on it). That is what keeps "a goal in sh means a live voyage" true for the dormant save, the park and the hop. */
    if (u.order && ot !== 'move' && !grO) { farOff(u); if (!gunO && !fishO) u.order = { type: 'idle' }; }   /* a ship takes no other order but a gun order, a shoal or a grapple (a foe's blow sets 'attack' on it: that is dropped) */
    var held = grO ? null : grapplerOf(u);   /* the grapnel has landed on us: both hulls heave to, but gunStep and deck below still run so guns and bows keep firing at point blank */
    if (held) { u.path = null; u.moving = false; }
    if (gunO && !held) gunOrder(u, dt);
    if (fishO && !held) fishStep(u, dt);
    if (grO) grappleStep(u, dt);
    var wp = u.path && u.path[u.pi];
    if (wp && !isW(Math.floor(wp[0]), Math.floor(wp[1])) && u.path.length) {   /* a LAND path put there by a generic move order (setPath): a ship never follows it */
      u.path = null; wp = null;
      /* ...and it never stands still holding the order either: re-plan the sea route to its own goal, or stop (before, the order stayed 'move' with no path and the ship froze
         for good: roam.js's regroup / walk hops could hand a ship among your men a land path). */
      if (!gunO && !fishO && !grO) { if (S.gx === undefined || !setRoute(u, Math.floor(S.gx), Math.floor(S.gy))) u.order = { type: 'idle' }; }
    }
    if (wp) {
      var dx = wp[0] - u.x, dy = wp[1] - u.y, d = Math.hypot(dx, dy);
      if (d < 0.5 + (u.pi === u.path.length - 1 ? 0 : 0.35)) { u.pi++; if (u.pi >= u.path.length) { u.path = null; if (!gunO && !fishO && !grO) u.order = { type: 'idle' }; } }
      else {
        var want = Math.atan2(dy, dx), df = core.angDiff(S.h, want), st = Math.min(Math.abs(df), D.turn * dt);
        S.h += (df < 0 ? -1 : 1) * st;
        var f = Math.abs(df) < Math.PI / 2 ? Math.max(0.3, Math.cos(df)) : 0.2, sp = D.spd * f * (u.hp < u.maxhp * 0.35 ? 0.7 : 1) * dt;
        var nx = u.x + Math.cos(S.h) * sp, ny = u.y + Math.sin(S.h) * sp;
        if (seaOk(u, nx, ny, S.h)) { u.x = nx; u.y = ny; u.moving = true; S.blk = 0; }
        else {   /* a land tile ahead: re-plan from here, or stop at the shore */
          S.blk = (S.blk || 0) + 1;
          if (d < 1.3 && u.pi < u.path.length - 1) { u.pi++; S.blk = 0; }   /* the bow is over a corner just past this waypoint: it counts as reached (else the ship waits for a turn it cannot start) */
          else if (u.pi >= u.path.length - 1 && d < 1.8) { u.path = null; if (!gunO && !fishO && !grO) u.order = { type: 'idle' }; S.blk = 0; }   /* the last leg ends at a shore: the ship has arrived (it stops at the shore) */
          else if (S.blk > 6) { S.blk = 0; var keepO = u.order, ok = S.gx !== undefined && setRoute(u, Math.floor(S.gx), Math.floor(S.gy)); if (!ok) { u.path = null; if (!gunO && !fishO && !grO) u.order = { type: 'idle' }; } else if ((fishO || grO) && keepO) u.order = keepO; }
        }
      }
    }
    /* a long voyage with no hop in hand: plan the next one (or arrive). Only a ship with a GLOBAL goal. */
    if (!u.path && farOn(u) && !gunO && !fishO && !grO) farHop(u, dt);
    if (u.moving) u.anim += dt;
    S.hz = now();
    gunStep(u, dt);
    deck(u, dt);
  };
  X.trUnit = function (u, dx, dy) { if (u.sh && u.sh.gx !== undefined) { u.sh.gx += dx; u.sh.gy += dy; } };

  /* ---------------------------------------------------------------- fishing (docs/SHIPS_GAMEPLAY.md 3.11; docs/UNFINISHED.md item 34) ----------------------------------------------------------------
     A fishing boat sails to a fish shoal (a `fish` resource on water tiles, window.js chunkRes), works it into u.carry at FISH.rate while it stands over the shoal,
     and at 20 food sails back to a finished Harbor and lands it in the food store (the resource bar ticks up, and a +N label rises over the Harbor). A shoal tile
     that runs out is deplete()d like a felled tree, and the boat moves to the next tile of the shoal; with no fish left near it, it stands down. The order is
     {type:'fish', res: <shoal tile>, phase: 'go' | 'work' | 'ret'}: a resource reference the save code already round-trips, and window.js rebinds it across a shift. */
  function fishRate() { try { return (typeof GATHER_RATE === 'number' ? GATHER_RATE : FISH.rate) * 1.1; } catch (_) { return FISH.rate; } }
  X.fishRate = fishRate;
  function shoalNear(x, y, r) {   /* the nearest live shoal tile within r tiles (no openBeside test: a shoal's neighbours are water) */
    if (typeof resources === 'undefined') return null;
    var best = null, bd = (r || FISH.seek) * (r || FISH.seek), i, q, d;
    for (i = 0; i < resources.length; i++) { q = resources[i]; if (q.dead || q.kind !== 'fish' || !(q.amt > 0)) continue; d = (q.gx - x) * (q.gx - x) + (q.gy - y) * (q.gy - y); if (d <= bd) { bd = d; best = q; } }
    return best;
  }
  X.shoalNear = shoalNear;
  function dockFor(u) {   /* where the catch is landed: the Harbor the boat lies against, else the nearest finished Harbor of its team */
    var near = X.dockOf(u); if (near) return near;
    var best = null, bd = 1e9;
    for (var i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead || !b.done || b.type !== 'dock' || b.team !== u.team) continue; var d = (b.cx - u.x) * (b.cx - u.x) + (b.cy - u.y) * (b.cy - u.y); if (d < bd) { bd = d; best = b; } }
    return best;
  }
  function sailTo(u, tx, ty) { var keep = u.order, ok = setRoute(u, tx, ty); if (ok && keep) u.order = keep; return ok; }   /* setRoute writes a 'move' order: the shoal order is kept */
  function fishSay(s) { if (now() < (fishSay.t || 0)) return; fishSay.t = now() + 8; toast(T(s)); sfx('no'); }   /* one word a beat, whatever the fleet size */
  function fishStep(u, dt) {
    var o = u.order; if (!o || o.type !== 'fish') return;
    var S = u.sh = u.sh || {}, r = o.res;
    if (u.carry > FISH.carry) u.carry = FISH.carry;
    if (!r || r.dead || !(r.amt > 0)) {   /* that tile is worked out: land a full hold, else the next one of the shoal, else land what there is, else stand down */
      if (u.carry >= FISH.carry - 1e-3) { o.phase = 'ret'; u.path = null; }
      else {
        r = shoalNear(r ? r.gx : u.x, r ? r.gy : u.y, FISH.seek) || shoalNear(u.x, u.y, FISH.seek);
        if (r) { o.res = r; o.phase = 'go'; u.path = null; }
        else if (u.carry >= 1) { o.phase = 'ret'; u.path = null; }
        else { u.order = { type: 'idle' }; u.path = null; if (u.team === 0) fishSay('The shoal is fished out'); return; }
      }
    }
    if (o.phase === 'ret') {   /* home with the catch */
      var d = dockFor(u);
      if (!d) { u.order = { type: 'idle' }; u.path = null; if (u.carry >= 1 && u.team === 0) fishSay('A fishing boat lands its catch at a Harbor'); return; }
      if (X.dockOf(u)) {   /* alongside the Harbor: the catch goes into the store */
        var amt = Math.floor(u.carry); u.carry = 0;
        if (amt > 0) {
          res[u.team].f += amt;
          if (u.team === 0) { try { texts.push({ x: d.cx, y: d.cy - 1, str: String(amt), ic: CTI.f, t: 0 }); } catch (_) {} sfx('ok'); }
        }
        o.phase = 'go'; u.path = null; S.gt = 0;
        if (!o.res || o.res.dead || !(o.res.amt > 0) || resources.indexOf(o.res) < 0) o.res = shoalNear(u.x, u.y, 200);
        if (!o.res) u.order = { type: 'idle' };
        return;
      }
      if (!u.path && now() >= (S.gt || 0)) {
        S.gt = now() + 1.5;
        var w = X.spawnTile(d);   /* the open water out from the Harbor, where its own ships launch */
        if (!w || !sailTo(u, w[0], w[1])) { u.order = { type: 'idle' }; u.path = null; }
      }
      return;
    }
    var far = Math.hypot(r.gx - u.x, r.gy - u.y);
    if (o.phase === 'work' && far <= 2.4) {   /* over the shoal: the catch grows, the shoal shrinks */
      u.path = null; u.moving = false;
      var take = Math.min(fishRate() * dt, r.amt);
      r.amt -= take; u.carry += take;
      if (r.amt <= 0) deplete(r);
      if (u.carry >= FISH.carry - 1e-3 || r.dead || r.amt <= 0) { o.phase = 'ret'; u.path = null; }
      return;
    }
    if (far <= 1.2) { o.phase = 'work'; u.path = null; S.gt = 0; return; }
    o.phase = 'go';
    if (!u.path && now() >= (S.gt || 0)) {
      S.gt = now() + 1.5;
      if (!sailTo(u, Math.floor(r.gx), Math.floor(r.gy))) { u.order = { type: 'idle' }; u.path = null; }
    }
  }
  X.fishStep = fishStep;
  /* order your fishing boats onto a shoal: the tap on it, the Fish button, a test. Returns how many boats took the order. */
  X.fish = function (list, r) {
    if (!E() || !r || r.kind !== 'fish' || r.dead || !(r.amt > 0)) return 0;
    var boats = (list || []).filter(function (u) { return u && u.ship && !u.dead && u.team === 0 && u.type === 'fish'; });
    boats.forEach(function (u) { u.order = { type: 'fish', res: r, phase: u.carry >= FISH.carry - 1e-3 ? 'ret' : 'go' }; u.path = null; u.sh = u.sh || {}; u.sh.gt = 0; });   /* a full hold goes straight home */
    return boats.length;
  };

  /* ---------------------------------------------------------------- grapple and boarding (docs/SHIPS_GAMEPLAY.md 3.6; docs/UNFINISHED.md item 33) ----------------------------------------------------------------
     The player's order on an enemy ship: {type:'grapple', target:<ship>, phase:'close'|'throw'|'fight', t, nt}. The ship plans a water station
     beside the target every GR.replan seconds (sailTo keeps the order), heaves to once the pair is within reach and throws the grapnel for
     GR.throwT. All of it lives on u.order (the target saves as @u) and nothing is added to the unit itself: save.js's field list is explicit and
     audit() reports any field it does not know. The defender carries no state of its own (see grapplerOf). */
  var GR = { throwT: 2.0, replan: 1.2 };
  function defOf(m) { return m && !m.dead && DEFS[m.type] ? DEFS[m.type] : null; }
  function meleeMan(m) {   /* a man who fights on a deck: foot, not a bow / crossbow / gun / siege engine / horse, and not the villager or the monk */
    var d = defOf(m); if (!d) return false;
    return m.type !== 'vill' && m.type !== 'monk' && !d.ranged && !d.siege && !d.engine && !d.mounted && !d.gun;
  }
  X.meleeMan = meleeMan;
  function meleeAboard(s) { var g = (s && s.garrison) || []; for (var i = 0; i < g.length; i++) if (meleeMan(g[i])) return true; return false; }
  function reachOf(u) { return core.reach(hullTiles(u.type)); }
  X.reach = reachOf;
  function grappledBy(u) {   /* the enemy ship whose grapple order has u as its prize, in any phase */
    for (var i = 0; i < units.length; i++) { var a = units[i]; if (!a.dead && a !== u && a.order && a.order.type === 'grapple' && a.order.target === u) return a; }
    return null;
  }
  X.grappledBy = grappledBy;
  function grapplerOf(u) {   /* the grapnel has landed: the enemy ship holding u in a grapple (throw or fight). The defender carries no state of its own */
    var a = grappledBy(u);
    return a && (a.order.phase === 'throw' || a.order.phase === 'fight') ? a : null;
  }
  X.grapplerOf = grapplerOf;
  function grappleStation(u, t, R) {   /* the water tile nearest this ship whose centre is within R of the target and has a sea route: where the grapnel is thrown from */
    var c = [], r = Math.ceil(R), x, y, i, x0 = Math.floor(t.x), y0 = Math.floor(t.y);
    for (y = y0 - r; y <= y0 + r; y++) for (x = x0 - r; x <= x0 + r; x++) {
      if (!isW(x, y)) continue;
      var d = Math.hypot(x + 0.5 - t.x, y + 0.5 - t.y); if (d > R || d < 1.4) continue;
      c.push([x, y, Math.hypot(x + 0.5 - u.x, y + 0.5 - u.y)]);
    }
    c.sort(function (p, q) { return p[2] - q[2]; });
    for (i = 0; i < Math.min(c.length, 6); i++) if (core.route(water, MAP, MAP, u.x, u.y, c[i][0], c[i][1])) return c[i];
    return null;
  }
  X.grappleStation = grappleStation;
  /* order ships to take an enemy hull: the tap, the test, mp.js's `grapple` handler. Returns how many took the order. */
  X.grapple = function (list, t) {
    if (!t || t.dead || !t.ship || t.garrisoned || !SHIPS[t.type] || SHIPS[t.type].fish) return 0;
    var n = 0;
    (list || []).forEach(function (u) {
      if (!u || u === t || u.dead || !u.ship || u.team === t.team || !SHIPS[u.type] || SHIPS[u.type].fish) return;
      if (!meleeAboard(u) || grappledBy(u) || grappledBy(t)) return;   /* no boarding party, or a grapnel is already in: one grapple a pair */
      farOff(u); u.order = { type: 'grapple', target: t, phase: 'close', t: now(), nt: 0 };
      u.path = null; u.moving = false; u.nT = 0;
      n++;
    });
    return n;
  };
  /* the player's order (X.tap, one branch for touch and right click): multiplayer first, then the local sim */
  X.grappleOrder = function (list, t) {
    var mine = (list || []).filter(function (u) { return u && u.ship && !u.dead && u.team === 0 && !(SHIPS[u.type] && SHIPS[u.type].fish); });
    if (!mine.length || !t || t.dead || !t.ship || t.team !== 1) return false;
    if (!SHIPS[t.type] || SHIPS[t.type].fish) return false;   /* a fishing boat is not worth boarding: the ordinary tap */
    var able = mine.filter(meleeAboard);
    if (!able.length) { toast(T('No men aboard to board with.')); sfx('no'); return false; }   /* today's behaviour: the ordinary attack */
    if (grappledBy(t)) return false;                          /* she is already being taken (or taking): the ordinary attack */
    if (MPC('grapple', { target: t.id, ids: MPI(able) })) { toast(T('Grapple! Board her.')); sfx('ok'); return true; }
    if (!X.grapple(able, t)) return false;
    toast(T('Grapple! Board her.')); sfx('ok');
    return true;
  };
  function grappleStep(u, dt) {   /* the attacker's own tick: plan the station, heave to, throw */
    var o = u.order, t = o.target;
    if (!t || t.dead || t.hp <= 0 || !t.ship || t.team === u.team || units.indexOf(t) < 0) { u.order = { type: 'idle' }; u.path = null; return; }
    if (!meleeAboard(u)) { u.order = { type: 'idle' }; u.path = null; return; }   /* the boarding party is gone */
    var R = reachOf(u) + reachOf(t), d = Math.hypot(t.x - u.x, t.y - u.y);
    if (o.phase !== 'throw' && o.phase !== 'fight') {
      if (d <= R) { o.phase = 'throw'; o.t = now(); o.nt = now() + GR.throwT; u.path = null; u.moving = false; return; }   /* the grapnel is thrown from here */
      if (!u.path || now() >= (o.nt || 0)) {   /* re-plan every GR.replan s: the target moves */
        var st = grappleStation(u, t, R - 0.4);
        if (!st) { toast(T('We cannot reach her to grapple.')); sfx('no'); u.order = { type: 'idle' }; u.path = null; return; }
        o.nt = now() + GR.replan;
        sailTo(u, st[0], st[1]);
      }
      return;
    }
    u.path = null; u.moving = false;   /* a grapnel in the air or in the rail: heave to */
    if (o.phase === 'throw') { if (now() >= (o.nt || 0)) { o.phase = 'fight'; o.t = now(); } return; }
    /* fight: only the attacker's tick resolves the pair, so two upd calls never fight the same melee twice */
    meleePair(u, t); dropDead(u); dropDead(t);
    if (!firstLiving(t.garrison || [])) {   /* her deck is cleared: the prize is ours (docs/SHIPS_GAMEPLAY.md 3.6 "Win") */
      var boarders = (u.garrison || []).slice();
      u.garrison.length = 0;
      t.team = u.team; t.hp = Math.max(t.hp, t.maxhp * 0.25);
      boarders.forEach(function (m) { if (!m.dead) enterGarrison(m, t); });   /* the living boarding party walks aboard the prize */
      u.order = { type: 'idle' }; t.order = { type: 'idle' };
      u.path = null; t.path = null; u.moving = false; t.moving = false;
      toast(T('We took the ship!')); sfx('ok');
      return;
    }
    if (!firstLiving(u.garrison || [])) {   /* our boarding party is gone: the line is cut */
      u.order = { type: 'idle' }; t.order = { type: 'idle' };
      toast(T('Our boarding party was lost.')); sfx('no');
      return;
    }
  }
  X.grappleStep = grappleStep;
  function firstLiving(g) { for (var i = 0; i < g.length; i++) if (g[i] && !g[i].dead && g[i].hp > 0) return g[i]; return null; }
  function strike(a, t) {   /* one beat of one deck: every ready melee man of a hits the first living man of t, at land cadence (his own m.cd through ucdr) */
    var src = a.garrison || [], dst = t.garrison || [], i, m, v;
    for (i = 0; i < src.length; i++) {
      m = src[i]; if (!meleeMan(m) || m.cd > 0) continue;
      v = firstLiving(dst); if (!v) return;
      m.cd = ucdr(m); m.fire = now();
      damage(v, uatk(m), m.team, m);   /* the existing damage(): bonus, armour and height rules, no copies of anything */
      try { playAt('sword_hit', t.x, t.y, 0.7); } catch (_) {}
    }
  }
  function meleePair(a, t) { strike(a, t); strike(t, a); }
  X.meleePair = function (a, t) { meleePair(a, t); dropDead(a); dropDead(t); };
  function dropDead(s) {   /* a man killed on deck leaves the muster: usedBy counts the array, and kill() does not take him out of a unit holder */
    var g = s.garrison; if (!g) return;
    for (var i = g.length - 1; i >= 0; i--) { var m = g[i]; if (m && !m.dead) continue; g.splice(i, 1); if (m && m.garrisoned === s) m.garrisoned = null; }
  }
  X.dropDead = dropDead;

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
    var S = u.sh, D = SHIPS[u.type]; if (!D) return; if (!S.cd || typeof S.cd !== 'object') S.cd = {};
    S.fc = (S.fc || 0) - dt; if (S.fc > 0) return; S.fc = 0.5;
    /* the men aboard: ranged foot (bows and crossbows) shoot at range, -15% on a rolling deck (x0.85 damage, and the game's own arrow scatter applies); guns and siege stay silent until phase B */
    for (var i = 0; i < u.garrison.length; i++) {
      var m = u.garrison[i], md = DEFS[m.type]; if (m.dead || !md || !md.ranged || md.siege || md.engine || md.mounted) continue;
      if (m.cd > 0) continue;
      var t = foeNear(u, urng(m)); if (!t) continue;
      m.cd = ucdr(m); m.fire = now(); var tcp = closestPoint(t, u.x, u.y);
      if (md.gun) {   /* a gunner aboard (arquebusier, hand cannoneer) fires his piece from the deck: the ball, the flash and the report of the hand gun */
        try { var sx = m.x, sy = m.y; m.x = u.x; m.y = u.y; spawnArrow(m, t, uatk(m) * 0.85, 'shot'); gunShot({ x: u.x, y: u.y }, tcp); m.x = sx; m.y = sy; } catch (_) {}
        root.__shipDeckGun = (root.__shipDeckGun | 0) + 1;
      } else {
        /* spawnArrow reads the SHOOTER's x/y, and updUnit snaps a garrisoned man to his holder once a tick: a ship that has
           just moved would loose the arrow from where the man was last tick. The bow leaves the hull, as the hand gun above does. */
        try { var ax = m.x, ay = m.y; m.x = u.x; m.y = u.y; spawnArrow(m, t, uatk(m) * 0.85); playAt('bow_release', u.x, u.y, 0.6); m.x = ax; m.y = ay; } catch (_) {}
        root.__shipDeckArrow = (root.__shipDeckArrow | 0) + 1;
      }
    }
    /* the ship's own guns fire on their own at what is in range (the heavy ones unless an order of the player's holds them, the swivels always: they are for the men who come close) */
    /* a ship WITHOUT guns that has a bow of its own (the longboat) shoots arrows by itself; a gun ship never does: its guns replace the bow, and arrows come only from archers aboard */
    if (D.bow && !(GUNS[u.type] || []).length && D.atk > 0) {
      S.bc = (S.bc || 0) - 0.5;
      if (S.bc <= 0) { var bt = foeMan(u, D.rng); if (bt) { S.bc = D.cdr; u.fire = now(); try { spawnArrow(u, bt, D.atk); playAt('bow_release', u.x, u.y, 0.5); } catch (_) {} root.__shipBow = (root.__shipBow | 0) + 1; } else S.bc = 0; }
    }
    var held = u.order && (u.order.type === 'agnd' || (u.order.type === 'attack' && !u.order.auto)), prof = GUNS[u.type] || [];
    for (var pi = 0; pi < prof.length; pi++) {
      var P = prof[pi]; if ((S.cd[P.id] || 0) > 0 || (held && P.shot !== 'grape')) continue;
      var tg = P.shot === 'grape' ? foeMan(u, P.rng) : foeNear(u, P.rng); if (!tg) continue;
      var tc = closestPoint(tg, u.x, u.y); salvo(u, P, tc[0], tc[1], false);
    }
  }
  function foeMan(u, r) {   /* the nearest enemy man (not a building, not a ship) within r: what grape is for */
    var best = null, bd = r * r + 1;
    for (var i = 0; i < units.length; i++) { var t = units[i]; if (t.dead || t.garrisoned || t.team === u.team || t.animal || t.captured || t.neu || t.ship || (t.peace && !t.rdn)) continue; var d = dist2(u.x, u.y, t.x, t.y); if (d < bd) { bd = d; best = t; } }
    return best;
  }

  /* ---------------------------------------------------------------- the guns: salvo, orders, ball landing ---------------------------------------------------------------- */
  /* A ship's guns work like siege (docs/SHIPS_GAMEPLAY.md "Ship guns"): attack ground ('agnd': T / the Ground button, then a spot; the BALL profile only), a normal attack order on a shore or sea target, or on their own at what is in range.
     The ship sails to a WATER tile within gun range of the spot (the carrack turns her broadside to it), then fires a salvo every reload: `n` balls 0.22 s apart from the ports on the side facing the target; each ball lands
     with a scatter that grows with range (the civ's naval gun accuracy, gunacc.js SHIP_GUN_ACC, x1.5 worse while sailing) and splashes; a ball that lands on water raises a column of spray. */
  function ballOf(u) { var l = GUNS[u.type] || []; for (var i = 0; i < l.length; i++) if (l[i].shot === 'ball') return l[i]; return null; }
  X.ball = ballOf;
  X.station = function (u, tx, ty) { return gunStation(u, tx, ty, ballOf(u).rng); };
  X.canGround = function (u) { return !!(u && u.ship && !u.dead && u.team === 0 && ballOf(u)); };
  function gunAcc(u) { var acc = 0.6; try { var a = root.GUNACC && GUNACC.T && GUNACC.T.SHIP_GUN_ACC && GUNACC.T.SHIP_GUN_ACC[civOf(u.team)]; if (a) acc = a.base; } catch (_) {} return acc; }
  X.sigma = function (u, d, P) { P = P || ballOf(u); var k = P && P.shot === 'grape' ? 0.5 : 1;
    /* Point blank is point blank (owner, 2026-11-23: "at point blank range I should get 100% accuracy"). The land gun model already
       gives full base accuracy at distance 0; the ship's scatter also closes to nothing inside a tile, so a raft touching the hull
       cannot be missed, and only opens up again past 2 tiles. */
    var near = Math.min(1, Math.max(0, d) / 2);
    return k * near * (0.3 + 0.9 * Math.min(1.2, d / (P ? P.rng : 8))) * (1.4 - gunAcc(u)) * (u.moving ? 1.5 : 1); };   /* the scatter of one shot (tiles, one standard deviation) */
  function gauss() { var a = Math.max(1e-9, Math.random()), b = Math.random(); return Math.sqrt(-2 * Math.log(a)) * Math.cos(2 * Math.PI * b); }
  /* the painted gun ports: in world coordinates from the hull's heading (S.h): k along the keel (-1 stern .. +1 bow), side = +1 / -1 (the right / left of the bow) */
  function port(u, k, side) {
    var h = u.sh.h, f = [Math.cos(h), Math.sin(h)], n = [-Math.sin(h) * side, Math.cos(h) * side], L = u.type === 'carrack' ? 1.05 : 0.5, B = u.type === 'carrack' ? 0.55 : 0.35;
    return [u.x + f[0] * k * L + n[0] * B, u.y + f[1] * k * L + n[1] * B];
  }
  function sideOf(u, tx, ty) { var h = u.sh.h; return (-Math.sin(h) * (tx - u.x) + Math.cos(h) * (ty - u.y)) >= 0 ? 1 : -1; }
  X.port = port;
  /* queue one salvo of profile P at (tx, ty): the guns go off one after the other */
  function salvo(u, P, tx, ty, manual) {
    var S = u.sh, side = sideOf(u, tx, ty), n = P.n, castle = P.shot === 'grape';
    S.cd[P.id] = P.cdr; u.fire = now(); S.q = S.q || [];
    for (var i = 0; i < n; i++) S.q.push({ t: now() + i * 0.22, k: castle ? (i ? -0.7 : 0.7) : (n === 1 ? 0.6 : (i - (n - 1) / 2)), side: side, tx: tx, ty: ty, manual: !!manual, pid: P.id });
    root.__shipSalvos = (root.__shipSalvos | 0) + 1;
  }
  function muzzle(u, P, wx, wy, aim) {   /* the flash, the smoke and the report at one port: the heavy battery is bigger and louder than the swivels */
    var heavy = P.shot === 'ball' && P.n > 1, sp = w2s(wx, wy), dx = aim[0] - wx, dy = aim[1] - wy, dl = Math.hypot(dx, dy) || 1, i;
    var s0 = w2s(wx + dx / dl, wy + dy / dl), ux = s0[0] - sp[0], uy = s0[1] - sp[1], ul = Math.hypot(ux, uy) || 1; ux /= ul; uy /= ul;
    var hgt = P.shot === 'grape' ? 24 : heavy ? 15 : 17, n = heavy ? 11 : P.shot === 'grape' ? 4 : 6;
    for (i = 0; i < n; i++) { var a = Math.random() * 6.283, v = 8 + Math.random() * 22; parts.push({ x: sp[0] + ux * 6, y: sp[1] - hgt, vx: Math.cos(a) * v + ux * 20, vy: Math.sin(a) * v * 0.5 - 4 - Math.random() * 10, g: -6, life: 0, max: 0.9 + Math.random() * 0.9, r: (heavy ? 3.6 : 2) + Math.random() * (heavy ? 4 : 2), col: 'rgba(222,218,208,.6)' }); }
    parts.push({ x: sp[0] + ux * 8, y: sp[1] - hgt, vx: 0, vy: 0, g: 0, life: 0, max: 0.12, r: heavy ? 8 : 4.5, col: '#ffd98a' });
    parts.push({ x: sp[0] + ux * 5, y: sp[1] - hgt, vx: 0, vy: 0, g: 0, life: 0, max: 0.08, r: heavy ? 4.5 : 2.6, col: '#fff4cf' });
    root.__shipMuzzle = (root.__shipMuzzle | 0) + 1;
    try {
      if (heavy) { shake = Math.max(shake, 0.5); playAt('cannon_shot', wx, wy, 0.9); }
      else if (P.shot === 'grape') playAt('hand_gonne_shot', wx, wy, 0.45);
      else playAt('cannon_shot', wx, wy, 0.5);
    } catch (_) {}
  }
  function shoot(u, q) {
    var P = (GUNS[u.type] || []).filter(function (g) { return g.id === q.pid; })[0]; if (!P) return;
    var p = port(u, q.k, q.side), d = Math.hypot(q.tx - p[0], q.ty - p[1]), sg = X.sigma(u, d, P), ax = q.tx + gauss() * sg, ay = q.ty + gauss() * sg, d0 = Math.hypot(ax - p[0], ay - p[1]) || 1, grape = P.shot === 'grape';
    muzzle(u, P, p[0], p[1], [ax, ay]);
    arrows.push({ kind: 'stone', iron: !grape, grape: grape, ship: true, gnd: !!q.manual && !grape, x: p[0], y: p[1], px: p[0], py: p[1], tx: ax, ty: ay, target: null, src: u, sp: grape ? 18 : 11, dmg: P.atk, bldm: P.vsBld, shipm: P.vsShip, team: u.team, life: 7, dead: false,
      trav: 0, h0: grape ? 22 : 14, h1: grape ? 8 : 0, arc: grape ? 1 : Math.min(14, 2 + d0 * 0.9), trail: [], R: P.spread });
    root.__shipBalls = (root.__shipBalls | 0) + 1; if (grape) root.__shipGrape = (root.__shipGrape | 0) + 1; else root.__shipIron = (root.__shipIron | 0) + 1; if (q.manual && !grape) root.__shipGnd = (root.__shipGnd | 0) + 1;
  }
  /* index.html stoneLands(): a ship's shot comes down */
  X.land = function (a) {
    var x = a.tx, y = a.ty, R = a.R, hit = 0, i, d, own, amt, t, b, c, wet = isW(x, y), grape = !!a.grape, er;
    var ownf = grape ? 0 : a.gnd ? 1 : 0.5;   /* ordered ground fire hurts your own side at full damage; the guns' own fire at half, as the trebuchet's stone; the swivels never */
    for (i = 0; i < units.length; i++) {
      t = units[i]; if (t.dead || t.garrisoned || t.animal || t === a.src) continue;
      er = R + (t.ship ? 1.6 : 0); d = Math.hypot(t.x - x, t.y - y); if (d > er) continue;
      own = t.team === a.team; amt = a.dmg * (1 - 0.4 * Math.min(1, d / er)) * (own ? ownf : 1) * (t.ship ? (a.shipm === undefined ? 1 : a.shipm) : 1);
      if (amt <= 0) continue;
      try { damage(t, amt, a.team, a.src); hitFx(t.x, t.y); } catch (_) {}
      try { TREB.dmg += amt; if (own) TREB.own++; else TREB.hits++; if (t.dead && !own) TREB.kills++; } catch (_) {}
      hit++; root.__shipDmg = (root.__shipDmg || 0) + amt;
    }
    for (i = 0; i < buildings.length; i++) {
      b = buildings[i]; if (b.dead || b.scenery) continue; c = closestPoint(b, x, y); if (Math.hypot(c[0] - x, c[1] - y) > R) continue;
      own = b.team === a.team; amt = a.dmg * (a.bldm === undefined ? 1 : a.bldm) * (own ? ownf : 1); if (amt <= 0) continue;
      try { damage(b, amt, a.team, a.src); TREB.dmg += amt; } catch (_) {}
      hit++; root.__shipDmg = (root.__shipDmg || 0) + amt;
    }
    try {
      if (wet && !hit) { burst(x, y, '#e6f1f8', grape ? 5 : 14, 46); if (!grape) { burst(x, y, '#9fc8e6', 8, 30); var sp = w2s(x, y); parts.push({ x: sp[0], y: sp[1] - 4, vx: 0, vy: -26, g: 40, life: 0, max: 0.5, r: 3.2, col: 'rgba(235,245,252,.8)' }); } }
      else if (grape) burst(x, y, '#c9b88a', 6, 36);
      else { burst(x, y, '#b9a47a', 12, 60); burst(x, y, '#8a7a5c', 6, 40); playAt('building_collapse', x, y, 0.45); }
      if (!grape) ping(x, y, 'rgba(220,200,150,.8)');
    } catch (_) {}
    root.__shipLands = (root.__shipLands | 0) + 1;
  };
  /* where to sail to bring (tx, ty) within gun range: a sea tile whose centre lies 2 .. rng-0.8 tiles from the spot, the nearest one to the ship that has a sea route; null when there is none */
  function gunStation(u, tx, ty, R) {
    var c = [], r = Math.ceil(R), x, y, d, i, x0 = Math.floor(tx), y0 = Math.floor(ty);
    for (y = y0 - r; y <= y0 + r; y++) for (x = x0 - r; x <= x0 + r; x++) { if (!isW(x, y)) continue; d = Math.hypot(x + 0.5 - tx, y + 0.5 - ty); if (d < 2 || d > R - 0.8) continue; c.push([x, y, Math.hypot(x + 0.5 - u.x, y + 0.5 - u.y)]); }
    c.sort(function (p, q) { return p[2] - q[2]; });
    for (i = 0; i < Math.min(c.length, 6); i++) { if (core.route(water, MAP, MAP, u.x, u.y, c[i][0], c[i][1])) return c[i]; }
    return null;
  }
  function stop(u) { u.path = null; u.order = { type: 'idle' }; }
  /* the player's gun orders: sail into range, turn the broadside, fire the ball profile every reload */
  function gunOrder(u, dt) {
    var o = u.order, S = u.sh, P = ballOf(u), R = P.rng, tx, ty, t = null;
    if (o.type === 'attack') {
      t = o.target; if (!t || t.dead || t.hp <= 0 || t.garrisoned || t.team === u.team) { stop(u); return; }
      var c = closestPoint(t, u.x, u.y); tx = c[0]; ty = c[1];
    } else { tx = o.x; ty = o.y; }
    var d = Math.hypot(tx - u.x, ty - u.y);
    if (d <= R - 0.3) {   /* in range, at any distance: heave to, turn the broadside, fire. A boarding raft touching the hull is point blank, not a blind spot. */
      u.path = null; u.moving = false; o.ok = true;
      if (P.arcs === 'broadside') {   /* the carrack's guns are on her sides: bring a beam to the target */
        var a1 = Math.atan2(ty - u.y, tx - u.x) + Math.PI / 2, a2 = a1 - Math.PI, want = Math.abs(core.angDiff(S.h, a1)) <= Math.abs(core.angDiff(S.h, a2)) ? a1 : a2;
        var df = core.angDiff(S.h, want), st = Math.min(Math.abs(df), SHIPS[u.type].turn * 0.6 * dt); S.h += (df < 0 ? -1 : 1) * st; if (Math.abs(df) > 0.3) return;
      }
      if ((S.cd[P.id] || 0) <= 0) salvo(u, P, tx, ty, true);
      return;
    }
    /* out of range: plan a station (every 1.2 s, or when the target has moved) */
    var moved = o.px === undefined || Math.hypot(tx - o.px, ty - o.py) > 1.5;
    if (!u.path || moved) {
      if (now() < (S.gt || 0) && !moved) return;
      S.gt = now() + 1.2; o.px = tx; o.py = ty;
      var g = gunStation(u, tx, ty, R);
      if (!g) { if (u.team === 0) { toast(T('Out of reach: no water within gun range of that spot')); sfx('no'); } stop(u); return; }
      var keep = o; if (setRoute(u, g[0], g[1])) { u.order = keep; } else { u.order = keep; u.path = null; stop(u); }
    }
  }
  function gunStep(u, dt) {
    var S = u.sh; if (!S.cd || typeof S.cd !== 'object') S.cd = {};
    for (var k in S.cd) S.cd[k] -= dt;
    if (S.q && S.q.length) { var keep = []; for (var i = 0; i < S.q.length; i++) { var q = S.q[i]; if (now() >= q.t) shoot(u, q); else keep.push(q); } S.q = keep; }
  }
  /* damage taken by a ship (index.html damage()): arrows and building volleys do 35% to a hull */
  X.hull = function (t, src, amt) { return src && (src.kind === 'bld' || (src.kind === 'unit' && DEFS[src.type] && DEFS[src.type].ranged && !DEFS[src.type].siege)) ? amt * 0.35 : amt; };

  /* ---------------------------------------------------------------- drawing ---------------------------------------------------------------- */
  X.draw = function (u, sx, sy) {
    var S = u.sh || (u.sh = { h: 0 }), D = SHIPS[u.type], set = u.type, art = DECKART[u.type] || null, bob = Math.sin(now() * 1.7 + u.id) * (u.moving ? 1.6 : 1.1);
    var bake = art ? art.set : set, working = !!u.order && u.order.type === 'fish' && u.order.phase === 'work';
    var hx = Math.cos(S.h), hy = Math.sin(S.h), dir = 0, ok = false;
    try { dir = root.PE_SAILS.dirFor(w2s, u.x, u.y, hx, hy); } catch (_) {}
    /* team ring on the water: whose ship it is, from far off */
    var rz = (D && D.ring) || 5;
    ctx.save(); ctx.globalAlpha = 0.55; ctx.strokeStyle = teamHex(u.team); ctx.lineWidth = 2; ctx.beginPath(); ctx.ellipse(sx, sy + 2, 11 * rz * 0.72, 5.5 * rz * 0.72, 0, 0, 7); ctx.stroke(); ctx.restore();
    wake(u, sx, sy, u.moving);
    try {
      ok = root.PE_SAILS.draw(ctx, bake, sx, sy + bob, dir, now() + u.id * 0.37, { team: teamHex(u.team), civ: civOf(u.team), clip: u.moving || now() < (u.sh.sa || 0) ? 'sail' : 'moored', still: !(u.moving || now() < (u.sh.sa || 0)),
        tiles: art ? D.hull : undefined, sails: art ? art.sails : undefined, flags: art ? art.flags : undefined });
      if (u.moving) u.sh.sa = now() + 0.6;
    } catch (_) { ok = false; }
    if (!ok) {   /* the set's frames are still loading: a plain hull, counted so a test can see it */
      root.__shipFallback = (root.__shipFallback | 0) + 1;
      ctx.save(); ctx.translate(sx, sy + bob); ctx.fillStyle = '#7a5a36'; ctx.strokeStyle = '#2b1d10'; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.ellipse(0, -6, 11 * rz * 0.8, 5.5 * rz * 0.7, 0, 0, 7); ctx.fill(); ctx.stroke(); ctx.restore();
    } else root.__shipDrawn = (root.__shipDrawn | 0) + 1;
    if (u.type === 'fish' && ok) {   /* the working boat: a hoop net over the side and two creels, and a splash where the net breaks the water */
      var net = 0.5 + 0.5 * Math.sin(now() * 1.3 + u.id);
      ctx.save(); ctx.strokeStyle = '#d8cba6'; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.arc(sx + 6, sy - 2 + bob, 4.5, Math.PI * 0.15, Math.PI * 1.1); ctx.stroke();
      ctx.fillStyle = '#6b4a2b'; ctx.fillRect(sx - 9, sy - 4 + bob, 3.4, 2.6); ctx.fillRect(sx - 5, sy - 3 + bob, 3.4, 2.6);
      if (working) {
        ctx.fillStyle = 'rgba(226,244,252,.6)';
        for (var f = 0; f < 3; f++) { var a = now() * 2.4 + f * 2.1; ctx.beginPath(); ctx.arc(sx + 7 + Math.cos(a) * 3.2, sy + Math.sin(a) * 1.6 + bob, 1 + net * 0.7, 0, 7); ctx.fill(); }
      }
      ctx.restore();
    }
    var top = hullTiles(u.type) * 8 + 14;
    if (u.flash > 0) { ctx.globalAlpha = Math.min(0.5, u.flash * 4); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.ellipse(sx, sy - 16, 11 * rz * 0.7, 6 * rz * 0.6, 0, 0, 7); ctx.fill(); ctx.globalAlpha = 1; }
    if (showHP(u)) drawBar(sx, sy - top, 40, u.hp / u.maxhp);
    var n = usedBy(u), lab = null, full = false;
    if (u.type === 'fish') {   /* the fishing boat carries food, not men: its catch over the cap (the HUD's half of the progress, beside the food pill itself) */
      if (u.carry >= 0.5 || (u.team === 0 && selection.indexOf(u) >= 0)) { lab = Math.floor(u.carry) + '/' + FISH.carry; full = u.carry >= FISH.carry - 0.5; }
    } else if (u.team === 0 && (n > 0 || selection.indexOf(u) >= 0)) { lab = n + '/' + u.gcap; full = n >= u.gcap; }
    if (lab !== null) {   /* the cargo count: 12/34; the fishing boat's catch: 13/20 */
      var tx = lab; ctx.save(); ctx.font = 'bold 10px system-ui,sans-serif'; var w = ctx.measureText(tx).width + 8;
      ctx.fillStyle = 'rgba(20,16,10,.72)'; ctx.fillRect(sx - w / 2, sy - top - 14, w, 13); ctx.fillStyle = full ? '#ffb070' : '#f0e6c8'; ctx.textAlign = 'center'; ctx.fillText(tx, sx, sy - top - 4); ctx.restore();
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
      var canFish = !!shoalNear(first.cx, first.cy, 200);   /* a shoal this boat could actually reach: a skirmish map has none, so no dead-end fishing boat there */
      Object.keys(SHIPS).filter(function (k) { return !SHIPS[k].hidden && (k !== 'fish' || canFish); }).forEach(function (k) { out.push({ l: SHIPS[k].name, s: SHIPS[k].name, c: costStr(SHIPS[k].cost), t: k, q: 1 }); });
    }
    var ships = mine.filter(function (s) { return s.kind === 'unit' && s.ship; });
    var boats = ships.filter(function (s) { return s.type === 'fish'; });
    if (boats.length) out.push({ l: 'Fish', s: 'Fish', c: '', t: 'fish', ic: ICON.fish, fn: function () {   /* work the nearest shoal: no fishing ground on this water says so */
      var r = shoalNear(boats[0].x, boats[0].y, 220);
      if (!r) { toast(T('No shoal in these waters')); sfx('no'); return; }
      X.fish(boats, r); ping(r.gx, r.gy, '#8fd6f0'); sfx('ok'); refreshPanel(true);
    } });
    if (ships.length === 1 && ships[0].garrison.length) {
      out.push({ l: 'Unload all', s: 'Unload all', c: '', t: 'ungarrison', fn: function () { var u = X.unload(ships[0], true); if (u.length) selection = u; refreshPanel(true); } },
        { l: 'Unload', s: 'Unload', c: '', t: 'unloadone', ic: ICON.ungarrison, fn: function () { var u = X.unload(ships[0], false, 1); if (u.length) selection = u; refreshPanel(true); } });
    }
    var land = mine.filter(X.canBoard);
    if (land.length && units.some(function (u) { return u.ship && u.team === 0 && !u.dead && !(SHIPS[u.type] && SHIPS[u.type].fish); })) {   /* a fishing boat has no deck: never a boarding target */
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
      if (e && e.kind === 'unit' && e.ship && e.team === 0 && !(SHIPS[e.type] && SHIPS[e.type].fish)) { X.board(land, e); ping(e.x, e.y, '#7fd4ff'); } else { toast(T('Board cancelled')); sfx('no'); }
      refreshPanel(true); return true;
    }
    if (mode === 'sel') return false;
    if (e && e.kind === 'fish') {   /* a shoal: your fishing boats work it (a villager or a cog alone gets the ordinary tap) */
      var boats = sel.filter(function (u) { return u.ship && u.type === 'fish'; });
      if (!boats.length) return false;
      if (X.fish(boats, e)) { ping(e.gx, e.gy, '#8fd6f0'); sfx('ok'); refreshPanel(true); return true; }
      return false;
    }
    if (e && e.kind === 'unit' && e.ship && e.team === 0 && !(SHIPS[e.type] && SHIPS[e.type].fish) && mode === 'cmd' && land.length && ships.indexOf(e) < 0) { X.board(land, e); ping(e.x, e.y, '#7fd4ff'); refreshPanel(true); return true; }
    if (!ships.length) return false;
    if (!land.length && e && e.kind === 'unit' && e.ship && e.team === 1 && !e.dead) {   /* an enemy ship with only ships selected: grapple her. No mode test, so touch and right click both come here */
      if (X.grappleOrder(ships, e)) { ping(e.x, e.y, '#ff8a7a'); refreshPanel(true); return true; }
    }
    if (e && ((e.kind === 'unit' && e.team === 1) || (e.kind === 'bld' && e.team === 1) || (e.kind === 'unit' && e.team === 0))) return false;   /* an enemy or one of your own: the normal tap (attack, select) */
    if (e && e.kind === 'bld') return false;
    var toWater = isW(Math.floor(wx), Math.floor(wy)), n = X.move(ships, wx, wy, land.length > 0);
    if (land.length && !toWater) orderMove(land, wx, wy);   /* a mixed selection: the men walk, the ships sail to the shore beside the spot */
    if (n || (land.length && !toWater)) { ping(wx, wy, toWater ? '#7fd4ff' : '#9fe08a'); sfx('ok'); }
    refreshPanel(true); return true;
  };
  X.stats = function (u) {
    var D = SHIPS[u.type], n = usedBy(u);
    if (u.type === 'fish') return '<span class="pst" title="' + T('Catch') + '">' + Math.floor(u.carry) + '/' + FISH.carry + '</span><span class="pst">' + (Math.round(D.spd * 10) / 10) + '</span>';
    return '<span class="pst" title="' + T('Deck') + '">' + n + '/' + u.gcap + '</span>' + (D && D.atk ? '<span class="pst">' + D.atk + '</span>' : '') + '<span class="pst">' + (Math.round(D.spd * 10) / 10) + '</span>';
  };

  if (E()) { install(); } else if (root.addEventListener) { root.addEventListener('DOMContentLoaded', install); }
})(typeof window !== 'undefined' ? window : this);
