/* Medieval Ages: OVERWORLD ENCOUNTERS (pure logic, no DOM; docs/OVERWORLD_DESIGN.md, docs/ENCOUNTERS_API.md).
 *
 * A plain classic script (UMD: exposes window.PE_ENC in browsers and module.exports under Node).
 * Deterministic placement of world encounters from a seeded PRNG (mulberry32), defensive-stance bandit bands,
 * monasteries (heal wounded, hire monks, occasional relic gift), collectible relic shrines, wandering merchants,
 * hunting grounds, and treasure ruins.
 *
 *   window.PE_ENC
 *     tuneDefault()
 *     placeAll(world, seed, tune)
 *     banditForce(tier, civ, gentle)
 *     banditLoot(tier)
 *     graceActive(t, gs, tune)     the home grace period (awareness model, docs/OVERWORLD_DESIGN.md "Pacing")
 *     newState()
 *     visibleFrom(places, armyXY, sight, state)
 *     canInteract(place, armyXY, radius)
 *     interact(place, state, roster, treasury, opts)
 *     startSkirmish(place, opts)
 *     resolveSkirmish(place, state, outcome, roster, treasury)
 *     isArmyLost(state) / markArmyLost(state) / clearArmyLost(state) / rebuildAtBase(state, newRoster)
 *     canDisengage(place) / doesChase(place)
 *     RELICS / KINDS / UNIT_IDS
 */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.PE_ENC = api;
})(typeof self !== 'undefined' ? self : (typeof globalThis !== 'undefined' ? globalThis : this), function () {
  'use strict';

  /* ---- constants and tuning table ---- */
  var KINDS = ['bandits', 'monastery', 'relic', 'merchant', 'hunt', 'ruin'];

  /* Unit ids verified against DEFS in ios/WebGame/index.html (monk from docs/MONASTERY_RELICS.md). */
  var UNIT_IDS = ['swords', 'archer', 'pike', 'hob', 'knight', 'mxbow', 'mlong', 'mhc', 'jn'];

  /* Home settlement ids and kingdom region buckets matching overworld.js. */
  var HOME_IDS = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos', hre: 'de-ulm', por: 'pt-evora', ita: 'it-siena' };
  var REGION_CIV = {
    1: 'eng', 2: 'eng', 4: 'eng',
    3: 'sco',
    5: 'fra', 6: 'fra', 7: 'fra', 8: 'fra', 9: 'fra', 10: 'fra', 11: 'fra',
    12: 'spa', 13: 'spa', 14: 'spa', 15: 'por',
    16: 'hre', 20: 'hre'
  };

  /* Relic catalog from docs/MONASTERY_RELICS.md. */
  var RELICS = [
    { id: 'true_cross', name: 'True Cross', civ: null, goldPerMin: 24 },
    { id: 'stone_of_scone', name: 'Stone of Scone', civ: 'sco', goldPerMin: 24 },
    { id: 'st_james', name: "St James's Remains", civ: 'spa', goldPerMin: 24 },
    { id: 'oriflamme', name: 'Oriflamme', civ: 'fra', goldPerMin: 24 },
    { id: 'st_thomas', name: "St Thomas's Shrine", civ: 'eng', goldPerMin: 24 },
    { id: 'crown_of_thorns', name: 'Crown of Thorns', civ: null, goldPerMin: 24 }
  ];

  /* Master tuning table: densities per 1000 walkable land cells, min spacing in cells, distance-from-home scaling. */
  var TUNE_DEFAULT = {
    sight: 14,                  // default sight radius (cells, matches overworld.js TUNE.sight)
    interactRadius: 2.5,        // default interaction radius (cells, matches overworld.js TUNE.enterR)
    graceRadius: 8,             // cells around home settlement where ordinary bandit camps never spawn (the first-contact camp sits just outside it)
    firstContact: 1,            // 1 = guarantee ONE gentle tier-1 bandit camp near home (data.firstContact), so the first explore finds something
    firstContactMin: 10,        // cells from home (1 cell = 4 km): 10..12 cells = 40..48 km: outside the 36 km home region revealed at the start (endless.js homeR),
    firstContactMax: 12,        // inside the starting Hobelar's 80 km scout radius, so his first explore finds it
    firstContactForce: { swords: 2, archer: 1 },   // the gentle first camp: three men (a tier-1 camp has five)
    maxTierDist: 260,           // distance (cells) at which tier reaches 4 on large maps (clamped to map maxDist on small maps)
    settlementClearance: 2,     // minimum cell distance from any settlement node
    minAnyDist: 2,              // minimum cell distance between any two encounters of different kinds
    roadLinkNeighbors: 3,       // nearest settlements linked per node to approximate roads
    roadMaxLinkDist: 75,        // maximum cell length for an approximated settlement link
    monasteryRelicChance: 0.45, // probability a placed monastery holds a relic to grant on first visit
    monkCost: 100,              // gold to hire a monk at a monastery (docs/MONASTERY_RELICS.md)
    teutonicPrice: 185,         // gold to hire one Teutonic Knight at a monastery (queue item 48; PE_TEUTONIC.K.price when loaded)
    withStations: false,        // true (the roam world, roamenc.js) adds the abbey-site and extra open-country monasteries (placeStations)
    stationPer1000: 3.0,        // extra open-country monasteries (healing stations) per 1000 land cells, besides the old ones and the abbey sites
    stationMin: 10,             // cells (4 km each): minimum spacing between two monasteries of the extra set (40 km)
    stationHomeMin: 16,         // cells (64 km): no extra monastery near the home (15 km is the rule; the village site search keeps its start where it was when no monastery stands within about 60 km)
    banditLoot: [0, 120, 240, 420, 680],
    kinds: {
      bandits:   { per1000: 2.5, minDist: 10, distScale: 1.2 },
      monastery: { per1000: 0.8, minDist: 18, distScale: 0.6 },
      relic:     { per1000: 0.6, minDist: 22, distScale: 1.0 },
      merchant:  { per1000: 1.0, minDist: 16, distScale: 0.5 },
      hunt:      { per1000: 1.8, minDist: 12, distScale: 0.4 },
      ruin:      { per1000: 1.4, minDist: 14, distScale: 1.1 }
    }
  };

  /* Fallbacks of the home grace period (the live values are PE_OW.tune, overworld.js; see graceActive). */
  var GRACE_DEFAULT = { graceMin: 25, graceAfterCastleMin: 7, graceFloorMin: 6, graceOnSeen: 1 };

  function cloneDeep(obj) {
    if (obj === null || typeof obj !== 'object') return obj;
    if (Array.isArray(obj)) {
      var arr = new Array(obj.length);
      for (var i = 0; i < obj.length; i++) arr[i] = cloneDeep(obj[i]);
      return arr;
    }
    var out = {};
    for (var k in obj) {
      if (Object.prototype.hasOwnProperty.call(obj, k)) out[k] = cloneDeep(obj[k]);
    }
    return out;
  }

  function mergeTune(override) {
    var base = cloneDeep(TUNE_DEFAULT);
    if (!override || typeof override !== 'object') return base;
    for (var k in override) {
      if (!Object.prototype.hasOwnProperty.call(override, k)) continue;
      if (k === 'kinds' && override.kinds && typeof override.kinds === 'object') {
        for (var kind in override.kinds) {
          if (!Object.prototype.hasOwnProperty.call(override.kinds, kind)) continue;
          if (!base.kinds[kind]) base.kinds[kind] = { per1000: 0, minDist: 8, distScale: 1.0 };
          var src = override.kinds[kind];
          if (src && typeof src === 'object') {
            for (var f in src) {
              if (Object.prototype.hasOwnProperty.call(src, f)) base.kinds[kind][f] = src[f];
            }
          }
        }
      } else {
        base[k] = cloneDeep(override[k]);
      }
    }
    return base;
  }

  function tuneDefault() {
    return cloneDeep(TUNE_DEFAULT);
  }

  /* ---- deterministic seeded PRNG (FNV-1a hash + mulberry32) ---- */
  function hashSeed(seed) {
    if (typeof seed === 'number' && isFinite(seed)) {
      var x = (seed | 0) ^ 0x9E3779B9;
      x = Math.imul(x ^ (x >>> 16), 0x85EBCA6B);
      x = Math.imul(x ^ (x >>> 13), 0xC2B2AE35);
      return (x ^ (x >>> 16)) >>> 0;
    }
    var s = String(seed == null ? 1415 : seed);
    var h = 2166136261;
    for (var i = 0; i < s.length; i++) {
      h = Math.imul(h ^ s.charCodeAt(i), 16777619) >>> 0;
    }
    return h >>> 0;
  }

  function mulberry32(seedInt) {
    var a = seedInt >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function pick(rng, list) {
    return list[(rng() * list.length) | 0];
  }

  function shuffled(rng, list) {
    var out = list.slice();
    for (var i = out.length - 1; i > 0; i--) {
      var j = (rng() * (i + 1)) | 0;
      var tmp = out[i]; out[i] = out[j]; out[j] = tmp;
    }
    return out;
  }

  /* ---- terrain, home, roads, and chokepoint helpers ---- */
  /* the BAKED nav layer: world_decode.js patches the walk bit of 14 pass cells for the map and the armies (docs/OPEN_WORLD_DATA.md), but the places are seeded from
     the layer as baked so their ids and positions (and every saved cleared / visited flag) do not move */
  function navOf(world) { return world.navBake || world.nav; }
  function isWalkableLand(world, x, y) {
    var W = world.W, H = world.H;
    if (x < 0 || y < 0 || x >= W || y >= H) return false;
    var idx = y * W + x;
    var t = world.terrain[idx];
    if (t < 3 || t > 6) return false;   // only plains(3), forest(4), hills(5), mountains(6); never sea/coast/lake/snow/void
    var nv = navOf(world); if (nv && (nv[idx] & 1) === 0) return false;
    return true;
  }

  function resolveHome(world, cfg) {
    var nodes = (world && Array.isArray(world.nodes)) ? world.nodes : [];
    var findNode = function (id) {
      for (var i = 0; i < nodes.length; i++) if (nodes[i].id === id) return nodes[i];
      return null;
    };
    var h = null;
    if (cfg && cfg.home != null) {
      if (typeof cfg.home === 'string') h = findNode(cfg.home);
      else if (typeof cfg.home === 'object' && isFinite(cfg.home.x) && isFinite(cfg.home.y)) h = cfg.home;
    }
    if (!h && world && world.home != null) {
      if (typeof world.home === 'string') h = findNode(world.home);
      else if (typeof world.home === 'object' && isFinite(world.home.x) && isFinite(world.home.y)) h = world.home;
    }
    if (!h && cfg && cfg.civ && HOME_IDS[cfg.civ]) {
      h = findNode(HOME_IDS[cfg.civ]);
    }
    if (!h && nodes.length > 0) h = nodes[0];
    if (!h) return { x: Math.floor(world.W / 2), y: Math.floor(world.H / 2), k: 0 };
    return { x: h.x, y: h.y, k: h.k || 0, id: h.id || null };
  }

  /* Build a cheap road/link mask connecting each settlement to its k nearest neighbours. */
  function buildRoadMask(world, cfg) {
    var W = world.W, H = world.H;
    var mask = new Uint8Array(W * H);
    var nodes = (world && Array.isArray(world.nodes)) ? world.nodes : [];
    var n = nodes.length;
    if (n < 2) return mask;

    var kNear = Math.max(1, cfg.roadLinkNeighbors | 0);
    var maxLink = cfg.roadMaxLinkDist > 0 ? cfg.roadMaxLinkDist : 75;
    var seenEdge = {};

    for (var i = 0; i < n; i++) {
      var a = nodes[i];
      var best = [];
      for (var j = 0; j < n; j++) {
        if (i === j) continue;
        var b = nodes[j];
        var d = Math.hypot(a.x - b.x, a.y - b.y);
        if (d > maxLink) continue;
        if (best.length < kNear) {
          best.push([j, d]);
          best.sort(function (u, v) { return u[1] - v[1]; });
        } else if (d < best[best.length - 1][1]) {
          best[best.length - 1] = [j, d];
          best.sort(function (u, v) { return u[1] - v[1]; });
        }
      }
      for (var m = 0; m < best.length; m++) {
        var jj = best[m][0];
        var lo = i < jj ? i : jj, hi = i < jj ? jj : i;
        var key = lo + ':' + hi;
        if (seenEdge[key]) continue;
        seenEdge[key] = 1;

        var x0 = a.x, y0 = a.y, x1 = nodes[jj].x, y1 = nodes[jj].y;
        var steps = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0)));
        for (var s = 0; s <= steps; s++) {
          var cx = Math.round(x0 + (x1 - x0) * (s / steps));
          var cy = Math.round(y0 + (y1 - y0) * (s / steps));
          if (cx < 0 || cy < 0 || cx >= W || cy >= H) continue;
          var idx = cy * W + cx;
          if (mask[idx] < 2) mask[idx] = 2;
          // 1-cell shoulder around the link
          for (var dy = -1; dy <= 1; dy++) {
            for (var dx = -1; dx <= 1; dx++) {
              var nx = cx + dx, ny = cy + dy;
              if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
              var ni = ny * W + nx;
              if (mask[ni] === 0) mask[ni] = 1;
            }
          }
        }
      }
    }
    return mask;
  }

  /* Local chokepoint score for a walkable land cell (passes, narrow corridors, river fords, rough ground). */
  function chokepointScore(world, x, y, roadMask) {
    var W = world.W, H = world.H, idx = y * W + x;
    var score = 0;

    if (roadMask[idx] === 2) score += 3.5;
    else if (roadMask[idx] === 1) score += 1.8;

    // Carved mountain pass bit (nav & 4)
    if (navOf(world) && (navOf(world)[idx] & 4)) score += 4.5;

    // River crossing (ford/bridge)
    if (world.river && (world.river[idx] & 1)) score += 1.6;

    // Cardinal and diagonal constriction check
    var wN = isWalkableLand(world, x, y - 1);
    var wS = isWalkableLand(world, x, y + 1);
    var wE = isWalkableLand(world, x + 1, y);
    var wW = isWalkableLand(world, x - 1, y);
    var wNE = isWalkableLand(world, x + 1, y - 1);
    var wNW = isWalkableLand(world, x - 1, y - 1);
    var wSE = isWalkableLand(world, x + 1, y + 1);
    var wSW = isWalkableLand(world, x - 1, y + 1);

    // Classic two-sided pinch (corridor / mountain pass / isthmus)
    if ((!wN && !wS && wE && wW) || (!wE && !wW && wN && wS)) {
      score += 4.0;
    } else if ((!wNW && !wSE && wNE && wSW) || (!wNE && !wSW && wNW && wSE)) {
      score += 2.5;
    }

    var blocked = (!wN ? 1 : 0) + (!wS ? 1 : 0) + (!wE ? 1 : 0) + (!wW ? 1 : 0) +
                  (!wNE ? 1 : 0) + (!wNW ? 1 : 0) + (!wSE ? 1 : 0) + (!wSW ? 1 : 0);
    if (blocked >= 2 && blocked <= 6) score += 0.45 * blocked;

    // Terrain cover / elevation
    var t = world.terrain[idx];
    if (t === 5 || t === 6) score += 0.7;      // hills / mountains
    else if (t === 4) score += 0.4;            // forest

    return score;
  }

  function tierForDistance(dist, graceStart, effMax, distScale, tierThresholds, tierFactor) {
    if (Array.isArray(tierThresholds) && tierThresholds.length >= 3) {
      if (dist >= tierThresholds[2]) return 4;
      if (dist >= tierThresholds[1]) return 3;
      if (dist >= tierThresholds[0]) return 2;
      return 1;
    }
    var tf = (typeof tierFactor === 'number' && tierFactor > 0) ? tierFactor : 1;   /* difficulty geography (Hard 0.4): tier 2 / 3 / 4 at 40% of the distance */
    var span = Math.max(1, effMax - graceStart);
    var u = Math.max(0, (dist - graceStart) / span);
    var scaled = Math.min(0.9999, u * (distScale > 0 ? distScale : 1) / tf);
    var tier = 1 + Math.floor(scaled * 4);
    return Math.max(1, Math.min(4, tier));
  }

  /* ---- place flavour & data builders ---- */
  var BANDIT_NAMES = [
    ['Roadside Brigands', 'Footpad Band', 'Waylay Cutthroats'],
    ['Outlaw Company', 'Border Raiders', 'Toll Collectors'],
    ['Freebooter Band', 'Ironclad Marauders', 'Mercenary Deserters'],
    ['Warlord Host', 'Black Banner Raiders', 'Dread Company']
  ];
  var MONASTERY_NAMES = [
    'St. Benedict Priory', 'Cluny Cloister', 'Abbey of St. Denis', 'Iona Chapel',
    'Lindisfarne Cell', 'Fountains Priory', 'Montserrat Hermitage', 'Canterbury Retreat',
    'Citeaux Grange', 'St. Michael Abbey', 'Fulda Cloister', 'Ripoll Priory'
  ];
  var MERCHANT_NAMES = ['Wandering Peddler', 'Wool Merchant', 'Salt Trader', 'Caravan Master'];
  var HUNT_NAMES = ['Deer Glade', 'Boar Thicket', 'Stag Clearing', 'Wilderness Hunt'];
  var RUIN_NAMES = ['Abandoned Camp', 'Collapsed Watchtower', 'Old Keep Ruins', 'Sunken Vault'];

  function merchantOffers(tier, rng) {
    var scale = 1 + (tier - 1) * 0.35;
    var fQty = Math.round(100 * scale);
    var wQty = Math.round(100 * scale);
    var sQty = Math.round(60 * scale);
    var buyFoodGold = Math.round((45 + Math.floor(rng() * 11)) * scale);
    var sellFoodGold = Math.round((32 + Math.floor(rng() * 9)) * scale);
    var buyWoodGold = Math.round((50 + Math.floor(rng() * 11)) * scale);
    var sellWoodGold = Math.round((35 + Math.floor(rng() * 9)) * scale);
    var buyStoneGold = Math.round((60 + Math.floor(rng() * 13)) * scale);
    return [
      { id: 'buy_food',  give: { res: 'g', qty: buyFoodGold },  get: { res: 'f', qty: fQty }, label: 'Buy ' + fQty + ' food for ' + buyFoodGold + ' gold' },
      { id: 'sell_food', give: { res: 'f', qty: fQty },         get: { res: 'g', qty: sellFoodGold }, label: 'Sell ' + fQty + ' food for ' + sellFoodGold + ' gold' },
      { id: 'buy_wood',  give: { res: 'g', qty: buyWoodGold },  get: { res: 'w', qty: wQty }, label: 'Buy ' + wQty + ' wood for ' + buyWoodGold + ' gold' },
      { id: 'sell_wood', give: { res: 'w', qty: wQty },         get: { res: 'g', qty: sellWoodGold }, label: 'Sell ' + wQty + ' wood for ' + sellWoodGold + ' gold' },
      { id: 'buy_stone', give: { res: 'g', qty: buyStoneGold }, get: { res: 's', qty: sQty }, label: 'Buy ' + sQty + ' stone for ' + buyStoneGold + ' gold' }
    ];
  }

  function civAtCell(world, idx, rng) {
    if (world.region && world.region[idx]) {
      var c = REGION_CIV[world.region[idx]];
      if (c) return c;
    }
    return pick(rng, ['sco', 'eng', 'fra', 'spa']);
  }

  /* ---- spatial hash for O(1) spacing checks ---- */
  function makeSpatial(cellSize) {
    var buckets = {};
    var cs = Math.max(4, cellSize | 0);
    return {
      add: function (p) {
        var bx = Math.floor(p.x / cs), by = Math.floor(p.y / cs);
        var key = bx + ',' + by;
        if (!buckets[key]) buckets[key] = [];
        buckets[key].push(p);
      },
      tooClose: function (x, y, kind, kindMinDist, anyMinDist) {
        var r = Math.max(kindMinDist, anyMinDist);
        var span = Math.ceil(r / cs);
        var bx0 = Math.floor(x / cs), by0 = Math.floor(y / cs);
        for (var dy = -span; dy <= span; dy++) {
          for (var dx = -span; dx <= span; dx++) {
            var arr = buckets[(bx0 + dx) + ',' + (by0 + dy)];
            if (!arr) continue;
            for (var i = 0; i < arr.length; i++) {
              var o = arr[i];
              var d = Math.hypot(o.x - x, o.y - y);
              var lim = (o.kind === kind) ? kindMinDist : anyMinDist;
              if (d < lim) return true;
            }
          }
        }
        return false;
      }
    };
  }

  /* The first-contact camp site: the best land cell 10..12 cells from home (widened by up to 3 cells when the coast leaves nothing), reached from the
     home settlement over walkable land in a straight line (never across the sea), away from settlements. Pure function of world, seed and home. */
  function placeFirstContact(world, cfg, seed, home, clearMask, graceR) {
    var W = world.W, H = world.H, rng = mulberry32((hashSeed(seed) ^ 0x1F3D5B79) >>> 0);
    var lo = Math.max(1, cfg.firstContactMin || 10, graceR), hi = Math.max(lo + 1, cfg.firstContactMax || 12, graceR + 3);   // never inside the grace radius
    var km = cfg.firstContactKm > 0 ? cfg.firstContactKm : 0;   // difficulty geography (Hard 25, in km; 1 cell = 4 km): the gentle first camp may move closer than the grace radius
    if (km) { lo = Math.max(1, km / 4 - 1.5); hi = Math.max(lo + 1, km / 4 + 1.5); }
    function lineOpen(x, y) {                       // every cell from 2 cells out of home to the site is walkable land
      var dx = x - home.x, dy = y - home.y, L = Math.hypot(dx, dy), n = Math.ceil(L * 2);
      for (var i = 1; i <= n; i++) {
        var r = (i / n) * L; if (r < 2) continue;
        if (!isWalkableLand(world, Math.round(home.x + dx * i / n), Math.round(home.y + dy * i / n))) return false;
      }
      return true;
    }
    for (var widen = 0; widen <= 3; widen += 3) {
      var best = null, bestScore = -1e9, a0 = rng() * 6.2832;
      for (var k = 0; k < 48; k++) {
        var ang = a0 + k * 6.2832 / 48;
        for (var r = lo; r <= hi + widen + 1e-9; r += 0.5) {
          var x = Math.round(home.x + Math.cos(ang) * r), y = Math.round(home.y + Math.sin(ang) * r);
          if (x < 1 || y < 1 || x >= W - 1 || y >= H - 1) continue;
          var d = Math.hypot(x - home.x, y - home.y);
          if (d < lo || (!km && d <= graceR) || d > hi + widen || !isWalkableLand(world, x, y) || clearMask[y * W + x]) continue;
          if (!lineOpen(x, y)) continue;
          var t = world.terrain[y * W + x], score = rng() * 0.6 - Math.abs(d - (lo + hi) / 2) * 0.1 + (t === 3 ? 0.8 : t === 4 ? 0.2 : t === 5 ? 0.1 : -0.6);   // open ground, middle of the band
          if (score > bestScore) { bestScore = score; best = { x: x, y: y }; }
        }
      }
      if (best) return best;
    }
    return null;
  }

  /* ---- healing-station monasteries of the open world (owner 2026-11-22; docs/MONASTERY_RELICS.md "Open world: healing stations and mercenary monks") ----
     Appended AFTER every other kind with their own PRNG streams, so no other place moves. (a) the ABBEY SITES: a monastery beside each real abbey / shrine town of the
     baked data (matched by node id), named after it (data.abbey); (b) random open-country monasteries: one per stationPer1000 land cells, at least stationMin cells (4 km
     each: 40 km) from any other monastery, off roads and settlements, never within stationHomeMin cells (16 = 64 km, well over the 15 km rule: a monastery within about 60 km of the home would move the village's start site, test_roam_raids pins it) of the home, on a 3x3 patch of clear walkable land.
     Both are kind 'monastery' (relicId null: the relics stay a later feature). */
  var ABBEY_SITES = [
    ['en-canterbury', 'Canterbury'], ['es-santiago-de-compostela', 'Santiago de Compostela'], ['de-cologne', 'Cologne'], ['fr-mont-saint-michel', 'Mont-Saint-Michel'],
    ['de-fulda', 'Fulda'], ['en-durham', 'Durham'], ['fr-tours', 'Tours'], ['de-aachen', 'Aachen'], ['en-york', 'York']
  ];
  function clear3(world, clearMask, x, y) {
    for (var j = -1; j <= 1; j++) for (var i = -1; i <= 1; i++) {
      if (!isWalkableLand(world, x + i, y + j) || clearMask[(y + j) * world.W + x + i]) return false;
    }
    return true;
  }
  function placeStations(world, cfg, seed, home, nodes, clearMask, roadMask, allLand, places, spatial) {
    var W = world.W, H = world.H, homeMin = cfg.stationHomeMin != null ? cfg.stationHomeMin : 16, gap = cfg.stationMin != null ? cfg.stationMin : 10;
    var made = 0, k, i;
    for (i = places.length - 1; i >= 0; i--) if (places[i].kind === 'monastery' && Math.hypot(places[i].x - home.x, places[i].y - home.y) < homeMin) places.splice(i, 1);   // the older random monasteries keep their stream; the ones too near the home are dropped afterwards
    function farFromMon(x, y, g) {
      for (var q = 0; q < places.length; q++) { var p = places[q]; if (p.kind === 'monastery' && Math.hypot(p.x - x, p.y - y) < g) return false; }
      return true;
    }
    function add(x, y, data, tag) {
      var pl = { id: 'monastery-' + tag, kind: 'monastery', x: x, y: y, tier: 1, data: Object.assign({ healCost: 0, monkCost: cfg.monkCost != null ? cfg.monkCost : 100, monksAvailable: 0, relicId: null, relicKind: null, relicName: null, station: true }, data) };
      places.push(pl); spatial.add(pl); made++;
    }
    var byId = {}; for (i = 0; i < nodes.length; i++) byId[nodes[i].id] = nodes[i];
    ABBEY_SITES.forEach(function (s) {      // (a)
      var nd = byId[s[0]]; if (!nd) return;
      var rng = mulberry32((hashSeed(seed) ^ hashSeed(s[0]) ^ 0x51A7E00D) >>> 0), a0 = rng() * 6.2832, best = null;
      for (var r = 3; r <= 8 && !best; r++) for (var n = 0; n < 16 && !best; n++) {
        var an = a0 + n * 6.2832 / 16, x = Math.round(nd.x + Math.cos(an) * r), y = Math.round(nd.y + Math.sin(an) * r);
        if (x < 2 || y < 2 || x >= W - 2 || y >= H - 2 || !clear3(world, clearMask, x, y)) continue;
        if (Math.hypot(x - home.x, y - home.y) < homeMin || !farFromMon(x, y, 6)) continue;
        best = { x: x, y: y };
      }
      if (best) add(best.x, best.y, { name: s[1], abbey: s[1] }, 'abbey-' + s[0]);
    });
    var per = cfg.stationPer1000 != null ? cfg.stationPer1000 : 1.0, target = Math.round(allLand.length * per / 1000);   // (b)
    if (target > 0 && allLand.length) {
      var rng2 = mulberry32((hashSeed(seed) ^ 0x7E3C91B5) >>> 0), placed = 0;
      for (var at = 0; at < target * 24 && placed < target; at++) {
        var best2 = null, bs = -1e9;
        for (k = 0; k < 3; k++) {
          var cand = allLand[(rng2() * allLand.length) | 0], cx = cand % W, cy = (cand - cx) / W;
          if (cx < 3 || cy < 3 || cx >= W - 3 || cy >= H - 3 || roadMask[cand] > 0 || !clear3(world, clearMask, cx, cy)) continue;
          if (Math.hypot(cx - home.x, cy - home.y) < homeMin || !farFromMon(cx, cy, gap)) continue;
          var sc2 = rng2() * 0.5 + (world.terrain[cand] === 3 ? 1 : world.terrain[cand] === 5 ? 0.6 : 0);
          if (sc2 > bs) { bs = sc2; best2 = { x: cx, y: cy }; }
        }
        if (!best2) continue;
        placed++; var nm = pick(rng2, MONASTERY_NAMES);
        add(best2.x, best2.y, { name: nm }, 's' + placed);
      }
    }
    return made;
  }

  /* ---- 1. placeAll(world, seed, tune) ---- */
  function placeAll(world, seed, tune) {
    if (!world || !world.W || !world.H || !world.terrain) {
      throw new Error('placeAll requires world {W, H, terrain}');
    }
    var cfg = mergeTune(tune);
    var W = world.W, H = world.H;
    var rng = mulberry32(hashSeed(seed));
    var home = resolveHome(world, cfg);
    var nodes = Array.isArray(world.nodes) ? world.nodes : [];
    var roadMask = buildRoadMask(world, cfg);

    // Pre-mark settlement clearance mask so encounters do not sit directly on towns.
    var clearMask = new Uint8Array(W * H);
    var sc = Math.max(0, cfg.settlementClearance || 0);
    var scCeil = Math.ceil(sc);
    for (var ni = 0; ni < nodes.length; ni++) {
      var nd = nodes[ni];
      for (var cdy = -scCeil; cdy <= scCeil; cdy++) {
        for (var cdx = -scCeil; cdx <= scCeil; cdx++) {
          if (Math.hypot(cdx, cdy) > sc) continue;
          var nx = nd.x + cdx, ny = nd.y + cdy;
          if (nx >= 0 && ny >= 0 && nx < W && ny < H) clearMask[ny * W + nx] = 1;
        }
      }
    }

    // Collect all walkable land cells and track maximum distance from home.
    var allLand = [];
    var banditLand = [];
    var graceR = Math.max(0, cfg.graceRadius || 0);
    var maxDist = 0;

    for (var y = 0; y < H; y++) {
      var row = y * W;
      for (var x = 0; x < W; x++) {
        var idx = row + x;
        if (!isWalkableLand(world, x, y)) continue;
        var d = Math.hypot(x - home.x, y - home.y);
        if (d > maxDist) maxDist = d;
        if (clearMask[idx]) continue;
        allLand.push(idx);
        if (d > graceR) banditLand.push(idx);
      }
    }

    var totalLandCount = allLand.length;
    if (totalLandCount === 0) return [];

    var effMax = Math.min(cfg.maxTierDist || 260, Math.max(graceR + 1, maxDist));
    var spatial = makeSpatial(24);
    var places = [];
    var relicDeck = shuffled(rng, RELICS);
    var relicCursor = 0;
    function nextRelic() {
      var r = relicDeck[relicCursor % relicDeck.length];
      relicCursor++;
      return r;
    }
    function relicUid(r, placeId) { return r.id + '@' + placeId; }   /* one id per shrine (F7): the 6 relics repeat across ~135 shrines, so taking one must not clear the others; the id stays deterministic (relic type + place id) */

    // FIRST CONTACT: one gentle tier-1 camp 10..12 cells (40..48 km) from home, on land the army can walk to (no sea between). Its own PRNG stream,
    // so the rest of the world does not depend on it. It is placed first, so ordinary camps keep their spacing from it.
    var fcPlace = (cfg.firstContact && graceR > 0) ? placeFirstContact(world, cfg, seed, home, clearMask, graceR) : null;
    if (fcPlace) {
      var fcData = {
        name: pick(mulberry32((hashSeed(seed) ^ 0x2A6C4E11) >>> 0), BANDIT_NAMES[0]),
        stance: 'defensive', defensiveStance: true, chases: false, canDisengage: true,
        civ: civAtCell(world, fcPlace.y * W + fcPlace.x, mulberry32((hashSeed(seed) ^ 0x3B7D5F22) >>> 0)),
        mapSeed: ((mulberry32((hashSeed(seed) ^ 0x4C8E6033) >>> 0)() * 0xFFFFFFFF) >>> 0) || 1,
        onRoad: roadMask[fcPlace.y * W + fcPlace.x] > 0 || !!(navOf(world) && (navOf(world)[fcPlace.y * W + fcPlace.x] & 4)),
        loot: banditLoot(1, cfg), firstContact: true, gentle: true
      };
      var fcp = { id: 'bandits-fc', kind: 'bandits', x: fcPlace.x, y: fcPlace.y, tier: 1, data: fcData };
      places.push(fcp);
      spatial.add(fcp);
    }

    for (var ki = 0; ki < KINDS.length; ki++) {
      var kind = KINDS[ki];
      var kCfg = cfg.kinds[kind];
      if (!kCfg || !(kCfg.per1000 > 0)) continue;

      var pool = (kind === 'bandits') ? banditLand : allLand;
      if (pool.length === 0) continue;

      var targetCount = Math.round((totalLandCount * kCfg.per1000) / 1000);
      if (targetCount <= 0) continue;

      var minDist = Math.max(1, kCfg.minDist || 8);
      var anyMinDist = Math.max(1, cfg.minAnyDist || 2);
      var distScale = kCfg.distScale != null ? kCfg.distScale : 1.0;
      var maxAttempts = Math.max(targetCount * 16, 40);
      var placedKind = 0;

      for (var attempt = 0; attempt < maxAttempts && placedKind < targetCount; attempt++) {
        // Tournament selection: sample K candidates from PRNG and take the highest-scored valid cell.
        var K = (kind === 'bandits') ? 8 : (kind === 'merchant' ? 4 : 3);
        var bestIdx = -1, bestScore = -1e9;

        for (var s = 0; s < K; s++) {
          var cand = pool[(rng() * pool.length) | 0];
          var cx = cand % W, cy = (cand - cx) / W;
          if (spatial.tooClose(cx, cy, kind, minDist, anyMinDist)) continue;

          var dist = Math.hypot(cx - home.x, cy - home.y);
          if (kind === 'bandits' && dist <= graceR) continue;

          var u = maxDist > 0 ? (dist / maxDist) : 0;
          var score = rng() * 0.5;
          var t = world.terrain[cand];

          if (kind === 'bandits') {
            score += chokepointScore(world, cx, cy, roadMask) + u * (distScale - 0.5);
          } else if (kind === 'merchant') {
            score += (roadMask[cand] === 2 ? 3.0 : roadMask[cand] === 1 ? 1.5 : 0) + (t === 3 ? 0.5 : 0);
          } else if (kind === 'hunt') {
            score += (t === 4 ? 2.0 : t === 3 ? 0.8 : 0);
          } else if (kind === 'monastery') {
            score += (t === 5 ? 1.0 : t === 3 ? 0.6 : 0) + (roadMask[cand] > 0 ? 0.7 : 0);
          } else if (kind === 'relic') {
            score += (t === 5 || t === 6 ? 1.2 : 0) + u * distScale;
          } else if (kind === 'ruin') {
            score += (t === 5 ? 0.8 : 0) + u * distScale;
          }

          if (score > bestScore) {
            bestScore = score;
            bestIdx = cand;
          }
        }

        if (bestIdx < 0) continue;

        var px = bestIdx % W, py = (bestIdx - px) / W;
        var pDist = Math.hypot(px - home.x, py - home.y);
        var tier = tierForDistance(
          pDist,
          kind === 'bandits' ? graceR : 0,
          effMax,
          kind === 'bandits' ? 1.0 : distScale,
          cfg.tierThresholds,
          kind === 'bandits' ? cfg.tierFactor : 1
        );

        placedKind++;
        var id = kind + '-' + placedKind;
        var data;

        if (kind === 'bandits') {
          var bCiv = civAtCell(world, bestIdx, rng);
          var mapSeed = ((rng() * 0xFFFFFFFF) >>> 0) || 1;
          var onRoad = roadMask[bestIdx] > 0 || !!(navOf(world) && (navOf(world)[bestIdx] & 4));
          data = {
            name: pick(rng, BANDIT_NAMES[tier - 1]),
            stance: 'defensive',
            defensiveStance: true,
            chases: false,
            canDisengage: true,
            civ: bCiv,
            mapSeed: mapSeed,
            onRoad: onRoad,
            loot: banditLoot(tier, cfg)
          };
        } else if (kind === 'monastery') {
          var hasRelic = rng() < (cfg.monasteryRelicChance != null ? cfg.monasteryRelicChance : 0.45);
          var mRelic = hasRelic ? nextRelic() : null;
          data = {
            name: pick(rng, MONASTERY_NAMES),
            healCost: 0,
            monkCost: cfg.monkCost != null ? cfg.monkCost : 100,
            monksAvailable: 1 + ((rng() * 2) | 0),
            relicId: mRelic ? relicUid(mRelic, id) : null,
            relicKind: mRelic ? mRelic.id : null,
            relicName: mRelic ? mRelic.name : null
          };
        } else if (kind === 'relic') {
          var rel = nextRelic();
          data = {
            name: rel.name + ' Shrine',
            relicId: relicUid(rel, id),
            relicKind: rel.id,
            relicName: rel.name,
            goldPerMin: rel.goldPerMin
          };
        } else if (kind === 'merchant') {
          data = {
            name: MERCHANT_NAMES[Math.min(MERCHANT_NAMES.length - 1, tier - 1)],
            offers: merchantOffers(tier, rng)
          };
        } else if (kind === 'hunt') {
          data = {
            name: pick(rng, HUNT_NAMES),
            food: 110 + tier * 45 + ((rng() * 35) | 0)
          };
        } else { // 'ruin'
          data = {
            name: RUIN_NAMES[Math.min(RUIN_NAMES.length - 1, tier - 1)],
            gold: 80 + tier * 70 + ((rng() * 45) | 0)
          };
        }

        var place = { id: id, kind: kind, x: px, y: py, tier: tier, data: data };
        places.push(place);
        spatial.add(place);
      }
    }

    if (cfg.withStations) placeStations(world, cfg, seed, home, nodes, clearMask, roadMask, allLand, places, spatial);   // the roam world only (roamenc.js): the abbey sites and the extra open-country monasteries
    return places;
  }

  /* ---- 2. banditForce(tier, civ) and banditLoot(tier) ---- */
  function clampTier(tier) {
    var t = Math.round(Number(tier) || 1);
    return Math.max(1, Math.min(4, t));
  }

  function banditForce(tier, civ, gentle) {
    if (gentle) {
      var gf = (gentle && typeof gentle === 'object') ? gentle : TUNE_DEFAULT.firstContactForce;   // the first-contact camp: a small, gentle band
      return cloneDeep(gf);
    }
    var t = clampTier(tier);
    var c = civ || 'default';
    var tables = {
      1: {
        default: { swords: 3, archer: 2 },
        eng:     { swords: 2, archer: 3 },
        sco:     { swords: 3, pike: 1, archer: 1 },
        fra:     { swords: 3, archer: 2 },
        ita:     { swords: 3, archer: 2 },
        spa:     { swords: 3, archer: 2 },
        por:     { swords: 3, archer: 2 }
      },
      2: {
        default: { swords: 4, archer: 3, pike: 2, hob: 1 },
        eng:     { swords: 3, archer: 4, pike: 2, hob: 1 },
        sco:     { swords: 4, pike: 3, archer: 2, hob: 1 },
        fra:     { swords: 4, archer: 3, pike: 1, knight: 1, hob: 1 },
        ita:     { swords: 4, archer: 3, pike: 1, knight: 1, hob: 1 },
        spa:     { swords: 4, archer: 2, pike: 2, jn: 2 },
        por:     { swords: 4, archer: 2, pike: 1, hob: 2 }
      },
      3: {
        default: { swords: 6, archer: 4, pike: 3, hob: 2, knight: 2 },
        eng:     { swords: 5, archer: 5, pike: 3, mlong: 2, knight: 2 },
        sco:     { swords: 6, pike: 5, archer: 3, hob: 2, knight: 1 },
        fra:     { swords: 5, archer: 4, pike: 3, knight: 3, mxbow: 2 },
        ita:     { swords: 5, archer: 4, pike: 3, knight: 3, mxbow: 2 },
        spa:     { swords: 5, archer: 3, pike: 3, jn: 3, mhc: 2, knight: 1 },
        por:     { swords: 5, archer: 3, pike: 2, hob: 3, knight: 2 }
      },
      4: {
        default: { swords: 8, archer: 6, pike: 5, knight: 4, mxbow: 3 },
        eng:     { swords: 6, archer: 7, pike: 5, mlong: 4, knight: 4 },
        sco:     { swords: 8, pike: 8, archer: 4, hob: 3, knight: 3 },
        fra:     { swords: 7, archer: 5, pike: 4, knight: 6, mxbow: 4 },
        ita:     { swords: 7, archer: 5, pike: 4, knight: 6, mxbow: 4 },
        spa:     { swords: 7, archer: 4, pike: 4, jn: 4, mhc: 4, knight: 3 },
        por:     { swords: 6, archer: 5, pike: 3, hob: 4, knight: 4 }
      }
    };
    var row = tables[t][c] || tables[t].default;
    return cloneDeep(row);
  }

  function banditLoot(tier, tune) {
    var t = clampTier(tier);
    var arr = (tune && Array.isArray(tune.banditLoot)) ? tune.banditLoot : TUNE_DEFAULT.banditLoot;
    return arr[t] != null ? arr[t] : (120 * t);
  }

  /* ---- the home grace period (docs/OVERWORLD_DESIGN.md "Pacing"): an AWARENESS model, pure and deterministic ----
     t = game seconds; gs = { ca: second the player reached the Castle Age (0 = not yet), sn: second the first bandit camp was seen (0 = none) };
     tune = { graceMin (hard cap), graceAfterCastleMin, graceFloorMin, graceOnSeen } (missing keys use the defaults).
     The grace ends at the EARLIEST of: the cap; the moment a camp is seen; the Castle Age second + graceAfterCastleMin, but never before graceFloorMin.
     Returns { active, end (second, null if open), why: 'cap' | 'seen' | 'castle' }. */
  function graceActive(t, gs, tune) {
    var tu = tune || {}, g = gs || {};
    function num(k) { var v = tu[k]; return typeof v === 'number' && isFinite(v) ? v : GRACE_DEFAULT[k]; }
    var end = num('graceMin') * 60, why = 'cap';
    if (g.sn > 0 && num('graceOnSeen') && g.sn < end) { end = g.sn; why = 'seen'; }
    if (g.ca > 0) {
      var e = Math.max(g.ca + num('graceAfterCastleMin') * 60, num('graceFloorMin') * 60);
      if (e < end) { end = e; why = 'castle'; }
    }
    return { active: (Number(t) || 0) < end, end: end, why: why };
  }

  /* ---- 3 & 4. State, visibility, interaction, skirmish hooks, and rules ---- */
  function newState() {
    return {
      v: 1,
      seen: {},
      cleared: {},
      relics: [],
      monasteryVisited: {},
      monksHired: {},
      teutonicHired: {},
      armyLost: false,
      gameOver: false,
      skirmishesWon: 0,
      skirmishesLost: 0,
      disengaged: 0
    };
  }

  function normalizeState(st) {
    var base = newState();
    if (!st || typeof st !== 'object') return base;
    var out = cloneDeep(st);
    if (!out.seen) out.seen = {};
    if (!out.cleared) out.cleared = {};
    if (!Array.isArray(out.relics)) out.relics = [];
    if (!out.monasteryVisited) out.monasteryVisited = {};
    if (!out.monksHired) out.monksHired = {};
    if (!out.teutonicHired) out.teutonicHired = {};
    out.armyLost = !!out.armyLost;
    out.gameOver = false;   // design doc: losing an army or encounter is NEVER game over
    out.skirmishesWon = out.skirmishesWon | 0;
    out.skirmishesLost = out.skirmishesLost | 0;
    out.disengaged = out.disengaged | 0;
    return out;
  }

  function xyOf(p) {
    if (!p) return null;
    if (Array.isArray(p) && p.length >= 2) return { x: Number(p[0]), y: Number(p[1]) };
    if (typeof p === 'object' && isFinite(p.x) && isFinite(p.y)) return { x: Number(p.x), y: Number(p.y) };
    return null;
  }

  function visibleFrom(places, armyXY, sight, state) {
    var a = xyOf(armyXY);
    if (!a || !Array.isArray(places)) return [];
    var r = sight != null ? Number(sight) : TUNE_DEFAULT.sight;
    var cleared = state && state.cleared ? state.cleared : null;
    var out = [];
    for (var i = 0; i < places.length; i++) {
      var p = places[i];
      if (!p) continue;
      if (cleared && cleared[p.id]) continue;
      if (Math.hypot(p.x - a.x, p.y - a.y) <= r) out.push(p);
    }
    return out;
  }

  function canInteract(place, armyXY, radius) {
    var a = xyOf(armyXY);
    if (!place || !a) return false;
    var r = radius != null ? Number(radius) : TUNE_DEFAULT.interactRadius;
    return Math.hypot(place.x - a.x, place.y - a.y) <= r;
  }

  /* Resource bag helpers: support both canonical short keys {g,f,w,s} and long aliases {gold,food,wood,stone}. */
  var RES_LONG = { g: 'gold', f: 'food', w: 'wood', s: 'stone' };
  var RES_SHORT = { gold: 'g', food: 'f', wood: 'w', stone: 's', g: 'g', f: 'f', w: 'w', s: 's' };

  function resKey(tr, shortKey) {
    var sk = RES_SHORT[shortKey] || shortKey;
    var lk = RES_LONG[sk];
    if (lk && Object.prototype.hasOwnProperty.call(tr, lk) && !Object.prototype.hasOwnProperty.call(tr, sk)) {
      return lk;
    }
    return sk;
  }

  function getRes(tr, shortKey) {
    var k = resKey(tr, shortKey);
    return Number(tr[k]) || 0;
  }

  function addRes(tr, shortKey, delta) {
    var k = resKey(tr, shortKey);
    tr[k] = (Number(tr[k]) || 0) + delta;
  }

  function relicBase(relicId) { return String(relicId == null ? '' : relicId).split('@')[0]; }   /* 'oriflamme@relic-12' -> 'oriflamme'; an old save's plain id is its own base */
  function findRelic(relicId) {
    var base = relicBase(relicId);
    for (var i = 0; i < RELICS.length; i++) if (RELICS[i].id === base) return RELICS[i];
    return null;
  }

  function interact(place, state, roster, treasury, opts) {
    var st = normalizeState(state);
    var ros = roster && typeof roster === 'object' ? cloneDeep(roster) : {};
    var tr = treasury && typeof treasury === 'object' ? cloneDeep(treasury) : { g: 0, f: 0, w: 0, s: 0 };
    var o = opts && typeof opts === 'object' ? opts : {};

    if (!place || !place.kind) {
      return { ok: false, msg: 'Invalid encounter.', roster: ros, treasury: tr, state: st };
    }

    st.seen[place.id] = 1;
    var data = place.data || {};

    if (place.kind === 'bandits') {
      if (st.cleared[place.id]) {
        return { ok: false, msg: 'These bandits have already been cleared.', roster: ros, treasury: tr, state: st };
      }
      return {
        ok: false,
        combat: true,
        defensiveStance: true,
        canDisengage: true,
        msg: 'Bandits guard this spot in defensive stance. Fight them or walk around.',
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    if (place.kind === 'monastery') {
      if (o.action === 'hireMonk') {
        var avail = data.monksAvailable != null ? data.monksAvailable : 1;
        var hired = st.monksHired[place.id] || 0;
        if (hired >= avail) {
          return { ok: false, msg: 'No more monks available to hire here.', roster: ros, treasury: tr, state: st };
        }
        var cost = data.monkCost != null ? data.monkCost : TUNE_DEFAULT.monkCost;
        if (getRes(tr, 'g') < cost) {
          return { ok: false, msg: 'Need ' + cost + ' gold to hire a monk.', roster: ros, treasury: tr, state: st };
        }
        addRes(tr, 'g', -cost);
        ros.monk = (Number(ros.monk) || 0) + 1;
        st.monksHired[place.id] = hired + 1;
        return { ok: true, msg: 'Hired a monk for ' + cost + ' gold.', roster: ros, treasury: tr, state: st };
      }
      if (o.action === 'hireTeutonic') {
        var tAvail = data.teutonicAvailable != null ? data.teutonicAvailable : 1;
        var tHired = st.teutonicHired[place.id] || 0;
        if (tHired >= tAvail) {
          return { ok: false, msg: 'No more Teutonic Knights available to hire here.', roster: ros, treasury: tr, state: st };
        }
        var tCost = data.teutonicPrice != null ? data.teutonicPrice : TUNE_DEFAULT.teutonicPrice;
        if (getRes(tr, 'g') < tCost) {
          return { ok: false, msg: 'Need ' + tCost + ' gold to hire a Teutonic Knight.', roster: ros, treasury: tr, state: st };
        }
        addRes(tr, 'g', -tCost);
        ros.teutonic = (Number(ros.teutonic) || 0) + 1;
        st.teutonicHired[place.id] = tHired + 1;
        return { ok: true, msg: 'Hired a Teutonic Knight for ' + tCost + ' gold.', roster: ros, treasury: tr, state: st };
      }

      // Default monastery interaction: rest and heal wounded back to 0; may grant a relic on first visit.
      var healed = Number(ros.wounded) || 0;
      ros.wounded = 0;

      var grantedRelic = null;
      if (data.relicId && !st.monasteryVisited[place.id]) {
        if (st.relics.indexOf(data.relicId) < 0) {
          st.relics.push(data.relicId);
          grantedRelic = data.relicId;
        }
      }
      st.monasteryVisited[place.id] = 1;

      var parts = [];
      if (healed > 0) parts.push('Rested at ' + (data.name || 'the monastery') + ' and healed ' + healed + ' wounded.');
      else parts.push('Rested at ' + (data.name || 'the monastery') + '. Your army is hale.');
      if (grantedRelic) {
        var relObj = findRelic(grantedRelic);
        parts.push('The monks entrust you with the ' + (relObj ? relObj.name : grantedRelic) + '.');
      }
      return {
        ok: true,
        healed: healed,
        relicId: grantedRelic,
        msg: parts.join(' '),
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    if (place.kind === 'relic') {
      if (st.cleared[place.id]) {
        return { ok: false, msg: 'This relic shrine has already been claimed.', roster: ros, treasury: tr, state: st };
      }
      st.cleared[place.id] = 1;
      var rid = data.relicId || RELICS[0].id;
      var rinfo = findRelic(rid);
      var rname = data.relicName || (rinfo ? rinfo.name : rid);
      if (st.relics.indexOf(rid) < 0) st.relics.push(rid);
      return {
        ok: true,
        relicId: rid,
        msg: 'Claimed relic: ' + rname + '.',
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    if (place.kind === 'ruin') {
      if (st.cleared[place.id]) {
        return { ok: false, msg: 'These ruins have already been looted.', roster: ros, treasury: tr, state: st };
      }
      st.cleared[place.id] = 1;
      var gold = Number(data.gold) || (80 + clampTier(place.tier) * 70);
      addRes(tr, 'g', gold);
      return {
        ok: true,
        gold: gold,
        msg: 'Found a cache of ' + gold + ' gold in the ruins.',
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    if (place.kind === 'hunt') {
      if (st.cleared[place.id]) {
        return { ok: false, msg: 'This hunting ground has already been hunted.', roster: ros, treasury: tr, state: st };
      }
      st.cleared[place.id] = 1;
      var food = Number(data.food) || (110 + clampTier(place.tier) * 45);
      addRes(tr, 'f', food);
      return {
        ok: true,
        food: food,
        msg: 'Hunted ' + food + ' food for the army.',
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    if (place.kind === 'merchant') {
      var offers = Array.isArray(data.offers) ? cloneDeep(data.offers) : [];
      if (o.offerId == null && o.offerIndex == null) {
        return {
          ok: true,
          offers: offers,
          msg: (data.name || 'Wandering merchant') + ' has ' + offers.length + ' offers.',
          roster: ros,
          treasury: tr,
          state: st
        };
      }
      var chosen = null;
      if (o.offerIndex != null && offers[o.offerIndex]) {
        chosen = offers[o.offerIndex];
      } else {
        for (var i = 0; i < offers.length; i++) {
          if (offers[i].id === o.offerId) { chosen = offers[i]; break; }
        }
      }
      if (!chosen) {
        return { ok: false, offers: offers, msg: 'Unknown trade offer.', roster: ros, treasury: tr, state: st };
      }
      if (getRes(tr, chosen.give.res) < chosen.give.qty) {
        return { ok: false, offers: offers, msg: 'Not enough resources for this trade.', roster: ros, treasury: tr, state: st };
      }
      addRes(tr, chosen.give.res, -chosen.give.qty);
      addRes(tr, chosen.get.res, chosen.get.qty);
      return {
        ok: true,
        offer: chosen,
        offers: offers,
        msg: 'Completed trade: ' + (chosen.label || chosen.id) + '.',
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    return { ok: false, msg: 'Unknown encounter kind: ' + place.kind, roster: ros, treasury: tr, state: st };
  }

  /* Skirmish settings hook for the integrator. */
  function startSkirmish(place, opts) {
    if (!place || place.kind !== 'bandits') {
      throw new Error('startSkirmish requires a bandits encounter place');
    }
    var data = place.data || {};
    var o = opts && typeof opts === 'object' ? opts : {};
    var tier = clampTier(place.tier);
    var civ = o.civ || data.civ || 'default';
    var mapSeed = data.mapSeed != null ? data.mapSeed : hashSeed(place.id + ':' + place.x + ':' + place.y);
    var loot = data.loot != null ? data.loot : banditLoot(tier);
    return {
      placeId: place.id,
      tier: tier,
      civ: civ,
      enemyRoster: banditForce(tier, civ, data.gentle ? TUNE_DEFAULT.firstContactForce : 0),
      mapSeed: mapSeed,
      defensiveStance: true,
      chases: false,
      canDisengage: true,
      loot: loot
    };
  }

  /* Apply the result of a bandit skirmish ('win', 'loss', or 'disengage'). */
  function resolveSkirmish(place, state, outcome, roster, treasury) {
    var st = normalizeState(state);
    var ros = roster && typeof roster === 'object' ? cloneDeep(roster) : {};
    var tr = treasury && typeof treasury === 'object' ? cloneDeep(treasury) : { g: 0, f: 0, w: 0, s: 0 };
    var res = typeof outcome === 'string' ? outcome : (outcome && outcome.result);

    if (!place || place.kind !== 'bandits') {
      return { ok: false, msg: 'Not a bandit encounter.', roster: ros, treasury: tr, state: st };
    }

    st.seen[place.id] = 1;
    st.gameOver = false;

    if (res === 'disengage') {
      st.disengaged++;
      return {
        ok: true,
        result: 'disengage',
        msg: 'Disengaged safely. The bandits hold their position and do not chase.',
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    if (res === 'win') {
      var loot = (place.data && place.data.loot != null) ? place.data.loot : banditLoot(place.tier);
      st.cleared[place.id] = 1;
      st.skirmishesWon++;
      st.armyLost = false;
      addRes(tr, 'g', loot);
      if (outcome && typeof outcome === 'object') {
        if (outcome.survivors && typeof outcome.survivors === 'object') {
          ros = cloneDeep(outcome.survivors);
        }
        if (typeof outcome.wounded === 'number' && outcome.wounded >= 0) {
          ros.wounded = (Number(ros.wounded) || 0) + outcome.wounded;
        }
      }
      return {
        ok: true,
        result: 'win',
        loot: loot,
        msg: 'Bandits defeated! Looted ' + loot + ' gold.',
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    if (res === 'loss') {
      // Design rule: losing your army means walk back to base and rebuild; NEVER game over.
      for (var k in ros) {
        if (Object.prototype.hasOwnProperty.call(ros, k)) ros[k] = 0;
      }
      st.armyLost = true;
      st.gameOver = false;
      st.skirmishesLost++;
      return {
        ok: true,
        result: 'loss',
        armyLost: true,
        gameOver: false,
        msg: 'Your army was lost. Return to your base settlement to raise a new force.',
        roster: ros,
        treasury: tr,
        state: st
      };
    }

    return { ok: false, msg: 'Unknown skirmish outcome: ' + String(res), roster: ros, treasury: tr, state: st };
  }

  /* ---- design-rule helpers (defensive bandits, disengage, armyLost never game over) ---- */
  function isArmyLost(state) {
    return !!(state && state.armyLost);
  }

  function markArmyLost(state) {
    var st = normalizeState(state);
    st.armyLost = true;
    st.gameOver = false;
    return st;
  }

  function clearArmyLost(state) {
    var st = normalizeState(state);
    st.armyLost = false;
    st.gameOver = false;
    return st;
  }

  function rebuildAtBase(state, newRoster) {
    var st = clearArmyLost(state);
    var ros = newRoster && typeof newRoster === 'object' ? cloneDeep(newRoster) : {};
    return { ok: true, msg: 'Army rebuilt at base.', roster: ros, state: st };
  }

  function canDisengage() { return true; }
  function doesChase() { return false; }

  return {
    KINDS: KINDS.slice(),
    UNIT_IDS: UNIT_IDS.slice(),
    RELICS: cloneDeep(RELICS),
    relicBase: relicBase,
    tuneDefault: tuneDefault,
    placeAll: placeAll,
    banditForce: banditForce,
    banditLoot: banditLoot,
    graceActive: graceActive,
    newState: newState,
    visibleFrom: visibleFrom,
    canInteract: canInteract,
    interact: interact,
    startSkirmish: startSkirmish,
    resolveSkirmish: resolveSkirmish,
    isArmyLost: isArmyLost,
    markArmyLost: markArmyLost,
    clearArmyLost: clearArmyLost,
    rebuildAtBase: rebuildAtBase,
    canDisengage: canDisengage,
    doesChase: doesChase
  };
});
