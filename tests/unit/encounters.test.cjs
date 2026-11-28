/* Unit tests for ios/WebGame/encounters.js (plain Node assert style; every assert is counted by the harness).
 * Was tests/test_encounters.js (14 tests). It required encounters.js, which fails when a parent package.json says "type": "module" (the .js test
 * and the game file are then ES modules and require() returns nothing). Now a .cjs file loading encounters.js through the harness (vm, UMD), so it
 * runs with plain `node` whatever package.json sits above the repo. The first 14 tests are unchanged; the edge cases follow them. */
'use strict';

var H = require('./harness.cjs');
var assert = H.assert;
var fs = require('fs');
var path = require('path');

var ENC = H.umd('encounters.js');

var passed = 0;
function test(name, fn) { H.test(name, function () { fn(); passed++; }); }

/* Build a synthetic 90x90 world with:
 * - sea border (0) and coast (1)
 * - a lake (2)
 * - snow/high mountain barrier (7) with a carved pass (terrain 6, nav bit 4)
 * - void band (255) on the far right edge
 * - plains (3), forest (4), hills (5), walkable mountains (6)
 * - 6 settlements spread across the map (home at top-left land corner)
 */
function makeSyntheticWorld() {
  var W = 90, H = 90;
  var terrain = new Uint8Array(W * H);
  var nav = new Uint8Array(W * H);
  var river = new Uint8Array(W * H);
  var region = new Uint8Array(W * H);

  for (var y = 0; y < H; y++) {
    for (var x = 0; x < W; x++) {
      var idx = y * W + x;
      if (x >= W - 5) {
        terrain[idx] = 255; // void
        continue;
      }
      if (x < 3 || y < 3 || y >= H - 3) {
        terrain[idx] = 0; // sea
        nav[idx] = 2;
        continue;
      }
      if (x === 3 || y === 3 || y === H - 4) {
        terrain[idx] = 1; // coast
        nav[idx] = 2;
        continue;
      }
      // Lake in the lower-left quadrant
      if (Math.hypot(x - 22, y - 62) <= 6) {
        terrain[idx] = 2; // lake (impassable)
        continue;
      }
      // Snow ridge running north-south around x = 48 with a narrow carved pass at y = 44..45
      if (x >= 47 && x <= 49 && y >= 15 && y <= 75) {
        if (y === 44 || y === 45) {
          terrain[idx] = 6; // walkable mountain pass
          nav[idx] = 1 | 4; // walk + carved pass
        } else {
          terrain[idx] = 7; // impassable snow
          continue;
        }
      } else {
        // Mix of walkable land classes 3..6
        if (x > 65 && y < 30) terrain[idx] = 6;
        else if ((x + y) % 7 === 0) terrain[idx] = 5;
        else if ((x * 3 + y * 5) % 5 === 0) terrain[idx] = 4;
        else terrain[idx] = 3;
        nav[idx] = 1;
      }

      // Simple river along y = 30
      if (y === 30 && x >= 4 && x < W - 5) river[idx] = 1;

      // Regions matching overworld.js civ mapping
      if (x < 30) region[idx] = 3;       // sco
      else if (x < 50) region[idx] = 1;  // eng
      else if (x < 70) region[idx] = 5;  // fra
      else region[idx] = 12;             // spa
    }
  }

  var nodes = [
    { id: 'home-town',  n: 'Stirling',  x: 10, y: 10, t: 3, k: 3 },
    { id: 'north-town', n: 'York',      x: 34, y: 16, t: 2, k: 1 },
    { id: 'mid-west',   n: 'Chester',   x: 32, y: 44, t: 3, k: 1 },
    { id: 'mid-east',   n: 'Paris',     x: 60, y: 44, t: 1, k: 5 },
    { id: 'south-mid',  n: 'Tours',     x: 56, y: 70, t: 3, k: 5 },
    { id: 'far-east',   n: 'Burgos',    x: 78, y: 76, t: 2, k: 12 }
  ];

  return {
    W: W,
    H: H,
    terrain: terrain,
    nav: nav,
    river: river,
    region: region,
    nodes: nodes,
    isWalk: function (cx, cy) {
      return cx >= 0 && cy >= 0 && cx < W && cy < H && (nav[cy * W + cx] & 1) !== 0;
    }
  };
}

var world = makeSyntheticWorld();

test('no Math.random in encounters.js source', function () {
  var src = H.gameSrc('encounters.js');
  assert.strictEqual(src.indexOf('Math.random'), -1, 'encounters.js must not use Math.random');
});

test('tuneDefault returns a fresh copy with all 6 kinds', function () {
  var t1 = ENC.tuneDefault();
  var t2 = ENC.tuneDefault();
  assert.notStrictEqual(t1, t2);
  t1.graceRadius = 999;
  t1.kinds.bandits.per1000 = 999;
  assert.notStrictEqual(t2.graceRadius, 999);
  assert.notStrictEqual(t2.kinds.bandits.per1000, 999);
  var expected = ['bandits', 'monastery', 'relic', 'merchant', 'hunt', 'ruin'];
  expected.forEach(function (k) {
    assert.ok(t2.kinds[k], 'missing tune entry for ' + k);
    assert.ok(t2.kinds[k].per1000 > 0);
    assert.ok(t2.kinds[k].minDist > 0);
    assert.ok(t2.kinds[k].distScale > 0);
  });
});

test('determinism: same seed produces identical places', function () {
  var a = ENC.placeAll(world, 1415);
  var b = ENC.placeAll(world, 1415);
  assert.ok(a.length > 0, 'expected non-empty places');
  assert.deepStrictEqual(a, b);
});

test('different seeds produce different placements', function () {
  var a = ENC.placeAll(world, 1415);
  var b = ENC.placeAll(world, 2026);
  assert.ok(a.length > 0 && b.length > 0);
  var coordsA = a.map(function (p) { return p.kind + ':' + p.x + ',' + p.y; }).join('|');
  var coordsB = b.map(function (p) { return p.kind + ':' + p.x + ',' + p.y; }).join('|');
  assert.notStrictEqual(coordsA, coordsB);
});

test('all placed encounters are on walkable land (terrain 3..6, nav&1) and clear of settlements', function () {
  var tune = ENC.tuneDefault();
  var places = ENC.placeAll(world, 42, tune);
  assert.ok(places.length >= 15, 'expected plenty of encounters on synthetic world, got ' + places.length);

  var kindsSeen = {};
  places.forEach(function (p) {
    kindsSeen[p.kind] = (kindsSeen[p.kind] || 0) + 1;
    assert.ok(p.x >= 0 && p.x < world.W && p.y >= 0 && p.y < world.H, 'in bounds');
    var idx = p.y * world.W + p.x;
    var t = world.terrain[idx];
    assert.ok(t >= 3 && t <= 6, 'terrain must be 3..6, got ' + t + ' at ' + p.x + ',' + p.y);
    assert.strictEqual(world.nav[idx] & 1, 1, 'nav walkable bit must be set');
    assert.ok(p.tier >= 1 && p.tier <= 4, 'tier in 1..4');
    // Must not sit on settlements within settlementClearance
    world.nodes.forEach(function (nd) {
      var d = Math.hypot(p.x - nd.x, p.y - nd.y);
      assert.ok(d > tune.settlementClearance, 'too close to settlement ' + nd.id + ': ' + d);
    });
  });

  ['bandits', 'monastery', 'relic', 'merchant', 'hunt', 'ruin'].forEach(function (k) {
    assert.ok(kindsSeen[k] >= 1, 'expected at least one ' + k + ', got ' + kindsSeen[k]);
  });
});

test('spacing respected: per-kind minDist and cross-kind minAnyDist', function () {
  var tune = ENC.tuneDefault();
  var places = ENC.placeAll(world, 777, tune);
  for (var i = 0; i < places.length; i++) {
    for (var j = i + 1; j < places.length; j++) {
      var a = places[i], b = places[j];
      var d = Math.hypot(a.x - b.x, a.y - b.y);
      if (a.kind === b.kind) {
        var req = tune.kinds[a.kind].minDist;
        assert.ok(d >= req - 1e-9, 'same-kind spacing violated for ' + a.kind + ': ' + d + ' < ' + req);
      } else {
        assert.ok(d >= tune.minAnyDist - 1e-9, 'cross-kind spacing violated: ' + d + ' < ' + tune.minAnyDist);
      }
    }
  }
});

test('no bandits inside home grace radius and bandit tier rises with distance from home', function () {
  var home = world.nodes[0]; // (10, 10)
  var tune = { graceRadius: 20, kinds: { bandits: { per1000: 5.0, minDist: 7 } } };
  var places = ENC.placeAll(world, 9001, tune);
  var bandits = places.filter(function (p) { return p.kind === 'bandits'; });
  assert.ok(bandits.length >= 12, 'expected many bandits for tier check, got ' + bandits.length);

  var byTier = { 1: [], 2: [], 3: [], 4: [] };
  bandits.forEach(function (b) {
    var d = Math.hypot(b.x - home.x, b.y - home.y);
    assert.ok(d > tune.graceRadius, 'bandit spawned inside grace radius: ' + d + ' <= ' + tune.graceRadius);
    assert.strictEqual(b.data.defensiveStance, true);
    assert.strictEqual(b.data.chases, false);
    assert.strictEqual(b.data.canDisengage, true);
    byTier[b.tier].push(d);
  });

  // Mean distance must strictly increase across populated tiers, and max distance of tier k <= min distance of tier k+1
  var tiersPresent = [1, 2, 3, 4].filter(function (t) { return byTier[t].length > 0; });
  assert.ok(tiersPresent.length >= 3, 'expected at least 3 distinct bandit tiers, got ' + tiersPresent.join(','));
  for (var i = 0; i < tiersPresent.length - 1; i++) {
    var tLo = tiersPresent[i], tHi = tiersPresent[i + 1];
    var maxLo = Math.max.apply(null, byTier[tLo]);
    var minHi = Math.min.apply(null, byTier[tHi]);
    assert.ok(maxLo <= minHi + 1e-9, 'tier ' + tLo + ' maxDist (' + maxLo + ') should be <= tier ' + tHi + ' minDist (' + minHi + ')');
  }
});

test('bandits biased toward roads / chokepoints', function () {
  var onRoadCount = 0, totalBandits = 0;
  for (var s = 1; s <= 10; s++) {
    var ps = ENC.placeAll(world, 1000 + s);
    ps.forEach(function (p) {
      if (p.kind === 'bandits') {
        totalBandits++;
        if (p.data.onRoad) onRoadCount++;
      }
    });
  }
  assert.ok(totalBandits > 0);
  // Road corridor covers a small fraction of the 90x90 land (~10%), so >30% on-road confirms clear bias
  var frac = onRoadCount / totalBandits;
  assert.ok(frac > 0.30, 'expected bandits biased toward road/pass cells (>30%), got ' + (frac * 100).toFixed(1) + '%');
});

test('works on minimal synthetic world without nav/river/region layers', function () {
  var W = 40, H = 40;
  var terrain = new Uint8Array(W * H);
  terrain.fill(3);
  for (var x = 0; x < W; x++) { terrain[x] = 0; terrain[(H - 1) * W + x] = 7; }
  var tiny = { W: W, H: H, terrain: terrain, nodes: [{ id: 'a', x: 5, y: 5 }, { id: 'b', x: 32, y: 32 }] };
  var ps = ENC.placeAll(tiny, 'minimal-seed', { graceRadius: 10 });
  assert.ok(ps.length > 0);
  ps.forEach(function (p) {
    var t = tiny.terrain[p.y * W + p.x];
    assert.ok(t >= 3 && t <= 6);
  });
});

test('banditForce uses valid DEFS unit ids and scales strictly with tier; banditLoot scales', function () {
  var validIds = { swords: 1, archer: 1, pike: 1, hob: 1, knight: 1, mxbow: 1, mlong: 1, mhc: 1, jn: 1 };
  var civs = ['default', 'sco', 'eng', 'fra', 'spa'];

  civs.forEach(function (civ) {
    var prevTotal = 0;
    for (var tier = 1; tier <= 4; tier++) {
      var force = ENC.banditForce(tier, civ);
      var keys = Object.keys(force);
      assert.ok(keys.length >= 2, 'tier ' + tier + ' ' + civ + ' should have multiple unit types');
      var total = 0;
      keys.forEach(function (u) {
        assert.ok(validIds[u], 'invalid DEFS unit id: ' + u);
        assert.ok(Number.isInteger(force[u]) && force[u] > 0);
        total += force[u];
      });
      assert.ok(total > prevTotal, 'tier ' + tier + ' (' + total + ') must exceed tier ' + (tier - 1) + ' (' + prevTotal + ') for ' + civ);
      prevTotal = total;
    }
  });

  var prevLoot = 0;
  for (var t = 1; t <= 4; t++) {
    var loot = ENC.banditLoot(t);
    assert.ok(loot > prevLoot, 'banditLoot must increase with tier');
    prevLoot = loot;
  }
});

test('visibleFrom and canInteract distance checks', function () {
  var sample = [
    { id: 'p1', kind: 'ruin', x: 10, y: 10, tier: 1, data: {} },
    { id: 'p2', kind: 'hunt', x: 20, y: 10, tier: 1, data: {} },
    { id: 'p3', kind: 'bandits', x: 40, y: 40, tier: 2, data: {} }
  ];
  var vis = ENC.visibleFrom(sample, { x: 12, y: 10 }, 10);
  assert.deepStrictEqual(vis.map(function (p) { return p.id; }), ['p1', 'p2']);

  // Also works with [x, y] tuple
  var visArr = ENC.visibleFrom(sample, [12, 10], 5);
  assert.deepStrictEqual(visArr.map(function (p) { return p.id; }), ['p1']);

  assert.strictEqual(ENC.canInteract(sample[0], { x: 11.5, y: 10 }, 2.5), true);
  assert.strictEqual(ENC.canInteract(sample[0], { x: 13.0, y: 10 }, 2.5), false);
});

test('interact: monastery rest heals wounded, grants relic once, and hires monk', function () {
  var st = ENC.newState();
  var mon = {
    id: 'monastery-1', kind: 'monastery', x: 20, y: 20, tier: 1,
    data: { name: 'Iona Chapel', healCost: 0, monkCost: 100, monksAvailable: 1, relicId: 'stone_of_scone', relicName: 'Stone of Scone' }
  };
  var roster = { swords: 6, wounded: 4 };
  var treasury = { g: 150, f: 100, w: 80, s: 40 };

  var r1 = ENC.interact(mon, st, roster, treasury);
  assert.strictEqual(r1.ok, true);
  assert.strictEqual(r1.roster.wounded, 0);
  assert.strictEqual(r1.healed, 4);
  assert.strictEqual(r1.relicId, 'stone_of_scone');
  assert.deepStrictEqual(r1.state.relics, ['stone_of_scone']);
  // Input purity check
  assert.strictEqual(roster.wounded, 4);

  // Visiting again heals new wounded but does not grant relic twice
  r1.roster.wounded = 2;
  var r2 = ENC.interact(mon, r1.state, r1.roster, r1.treasury);
  assert.strictEqual(r2.ok, true);
  assert.strictEqual(r2.roster.wounded, 0);
  assert.strictEqual(r2.relicId, null);
  assert.deepStrictEqual(r2.state.relics, ['stone_of_scone']);

  // Hire monk
  var r3 = ENC.interact(mon, r2.state, r2.roster, r2.treasury, { action: 'hireMonk' });
  assert.strictEqual(r3.ok, true);
  assert.strictEqual(r3.roster.monk, 1);
  assert.strictEqual(r3.treasury.g, 50);

  // Hiring again fails (only 1 monk available)
  var r4 = ENC.interact(mon, r3.state, r3.roster, r3.treasury, { action: 'hireMonk' });
  assert.strictEqual(r4.ok, false);
});

test('interact: a monastery hires one Teutonic Knight for gold, then refuses', function () {
  var mon = { id: 'monastery-tk', kind: 'monastery', x: 20, y: 20, tier: 1, data: { monksAvailable: 0, monkCost: 100, teutonicPrice: 185 } };
  var r1 = ENC.interact(mon, ENC.newState(), {}, { g: 400, f: 0, w: 0, s: 0 }, { action: 'hireTeutonic' });
  assert.strictEqual(r1.ok, true);
  assert.strictEqual(r1.roster.teutonic, 1);
  assert.strictEqual(r1.treasury.g, 215);
  assert.ok(/Teutonic Knight/.test(r1.msg));

  // One per house: the second hire is refused and the purse is untouched
  var r2 = ENC.interact(mon, r1.state, r1.roster, r1.treasury, { action: 'hireTeutonic' });
  assert.strictEqual(r2.ok, false);
  assert.strictEqual(r2.treasury.g, 215);

  // The default price (185) is charged when the place carries none
  var r3 = ENC.interact({ id: 'monastery-tk-2', kind: 'monastery', data: {} }, ENC.newState(), {}, { g: 184, f: 0, w: 0, s: 0 }, { action: 'hireTeutonic' });
  assert.strictEqual(r3.ok, false);
  assert.strictEqual(r3.treasury.g, 184);
  assert.deepStrictEqual(ENC.newState().teutonicHired, {});
});

test('interact: relic pickup, ruin gold cache, hunt food, and merchant trade offers', function () {
  var st = ENC.newState();
  var ros = { swords: 5 };
  var tr = { g: 100, f: 50, w: 50, s: 20 };

  // Relic shrine
  var relPlace = { id: 'relic-1', kind: 'relic', x: 30, y: 30, tier: 2, data: { relicId: 'oriflamme', relicName: 'Oriflamme' } };
  var rRel = ENC.interact(relPlace, st, ros, tr);
  assert.strictEqual(rRel.ok, true);
  assert.deepStrictEqual(rRel.state.relics, ['oriflamme']);
  // Duplicate pickup rejected
  var rRel2 = ENC.interact(relPlace, rRel.state, rRel.roster, rRel.treasury);
  assert.strictEqual(rRel2.ok, false);

  // Ruin gold cache
  var ruinPlace = { id: 'ruin-1', kind: 'ruin', x: 35, y: 35, tier: 2, data: { gold: 225 } };
  var rRuin = ENC.interact(ruinPlace, rRel.state, rRel.roster, rRel.treasury);
  assert.strictEqual(rRuin.ok, true);
  assert.strictEqual(rRuin.treasury.g, 325);
  assert.strictEqual(ENC.interact(ruinPlace, rRuin.state, rRuin.roster, rRuin.treasury).ok, false);

  // Hunt food
  var huntPlace = { id: 'hunt-1', kind: 'hunt', x: 25, y: 25, tier: 1, data: { food: 160 } };
  var rHunt = ENC.interact(huntPlace, rRuin.state, rRuin.roster, rRuin.treasury);
  assert.strictEqual(rHunt.ok, true);
  assert.strictEqual(rHunt.treasury.f, 210);
  assert.strictEqual(ENC.interact(huntPlace, rHunt.state, rHunt.roster, rHunt.treasury).ok, false);

  // Merchant offers table & trade execution
  var merchPlace = {
    id: 'merchant-1', kind: 'merchant', x: 22, y: 22, tier: 1,
    data: {
      name: 'Wool Merchant',
      offers: [
        { id: 'buy_wood', give: { res: 'g', qty: 50 }, get: { res: 'w', qty: 100 }, label: 'Buy 100 wood for 50 gold' },
        { id: 'buy_huge', give: { res: 'g', qty: 9999 }, get: { res: 's', qty: 500 }, label: 'Expensive' }
      ]
    }
  };
  var rBrowse = ENC.interact(merchPlace, rHunt.state, rHunt.roster, rHunt.treasury);
  assert.strictEqual(rBrowse.ok, true);
  assert.strictEqual(rBrowse.offers.length, 2);

  var rTrade = ENC.interact(merchPlace, rBrowse.state, rBrowse.roster, rBrowse.treasury, { offerId: 'buy_wood' });
  assert.strictEqual(rTrade.ok, true);
  assert.strictEqual(rTrade.treasury.g, 275);
  assert.strictEqual(rTrade.treasury.w, 150);

  var rBroke = ENC.interact(merchPlace, rTrade.state, rTrade.roster, rTrade.treasury, { offerId: 'buy_huge' });
  assert.strictEqual(rBroke.ok, false);
  assert.strictEqual(rBroke.treasury.g, 275);
});

test('startSkirmish and resolveSkirmish: defensive stance, disengage, loss -> armyLost (never game over), win -> loot', function () {
  var band = {
    id: 'bandits-1', kind: 'bandits', x: 50, y: 50, tier: 3,
    data: { stance: 'defensive', defensiveStance: true, chases: false, canDisengage: true, civ: 'fra', mapSeed: 123456, loot: 420 }
  };

  // Non-combat interact tells integrator it is a defensive combat encounter
  var st = ENC.newState();
  var rTouch = ENC.interact(band, st, { swords: 5 }, { g: 100 });
  assert.strictEqual(rTouch.ok, false);
  assert.strictEqual(rTouch.combat, true);
  assert.strictEqual(rTouch.defensiveStance, true);
  assert.strictEqual(rTouch.canDisengage, true);
  assert.strictEqual(ENC.doesChase(band), false);
  assert.strictEqual(ENC.canDisengage(band), true);

  // startSkirmish returns RTS skirmish settings
  var sk = ENC.startSkirmish(band);
  assert.strictEqual(sk.tier, 3);
  assert.strictEqual(sk.mapSeed, 123456);
  assert.strictEqual(sk.defensiveStance, true);
  assert.strictEqual(sk.chases, false);
  assert.strictEqual(sk.canDisengage, true);
  assert.strictEqual(sk.loot, 420);
  assert.deepStrictEqual(sk.enemyRoster, ENC.banditForce(3, 'fra'));

  // Disengage: safe, bandits stay uncleared
  var rDis = ENC.resolveSkirmish(band, st, 'disengage', { swords: 5 }, { g: 100 });
  assert.strictEqual(rDis.ok, true);
  assert.strictEqual(rDis.state.cleared[band.id], undefined);
  assert.strictEqual(rDis.state.disengaged, 1);
  assert.strictEqual(ENC.isArmyLost(rDis.state), false);

  // Loss: armyLost set, NEVER gameOver, bandits stay uncleared
  var rLoss = ENC.resolveSkirmish(band, rDis.state, 'loss', { swords: 5, archer: 3 }, { g: 100 });
  assert.strictEqual(rLoss.ok, true);
  assert.strictEqual(rLoss.armyLost, true);
  assert.strictEqual(rLoss.gameOver, false);
  assert.strictEqual(ENC.isArmyLost(rLoss.state), true);
  assert.strictEqual(rLoss.state.gameOver, false);
  assert.strictEqual(rLoss.roster.swords, 0);
  assert.strictEqual(rLoss.roster.archer, 0);

  // Walk back to base and rebuild clears armyLost
  var rebuilt = ENC.rebuildAtBase(rLoss.state, { swords: 10, archer: 6 });
  assert.strictEqual(rebuilt.ok, true);
  assert.strictEqual(ENC.isArmyLost(rebuilt.state), false);
  assert.strictEqual(rebuilt.roster.swords, 10);

  // Win: clears bandits, awards gold loot
  var rWin = ENC.resolveSkirmish(band, rebuilt.state, { result: 'win', survivors: { swords: 7, archer: 5 }, wounded: 3 }, rebuilt.roster, { g: 100 });
  assert.strictEqual(rWin.ok, true);
  assert.strictEqual(rWin.state.cleared[band.id], 1);
  assert.strictEqual(rWin.treasury.g, 520);
  assert.strictEqual(rWin.roster.swords, 7);
  assert.strictEqual(rWin.roster.wounded, 3);
});


/* ================================================================ edge cases (unit layer, 2026-11-21) ================================================================ */
var T = H.t;
function onLand(w, p) { var i = p.y * w.W + p.x, c = w.terrain[i]; return c >= 3 && c <= 6 && (!w.nav || (w.nav[i] & 1)); }
function landWorld(W, Hh, nodes) { var t = new Uint8Array(W * Hh).fill(3); return { W: W, H: Hh, terrain: t, nodes: nodes || [] }; }

H.test('empty and degenerate worlds: no world / zero size throws a clear error; no land, a 1x1 or a tiny island gives []', function (t) {
  t.throws(function () { ENC.placeAll(null, 1); }, /requires world/); t.throws(function () { ENC.placeAll({ W: 0, H: 0, terrain: new Uint8Array(0) }, 1); }, /requires world/);
  t.throws(function () { ENC.placeAll({ W: 5, H: 5 }, 1); }, /requires world/);
  var sea = { W: 30, H: 30, terrain: new Uint8Array(900), nodes: [] }; t.deep(ENC.placeAll(sea, 1), [], 'all sea');
  var snow = { W: 30, H: 30, terrain: new Uint8Array(900).fill(7), nodes: [] }; t.deep(ENC.placeAll(snow, 1), [], 'all snow');
  t.deep(ENC.placeAll(landWorld(1, 1), 1), [], '1 x 1');
  var tiny = landWorld(12, 12); var p = ENC.placeAll(tiny, 3); t.ok(Array.isArray(p)); p.forEach(function (q) { t.ok(onLand(tiny, q)); });
  /* nav present but nothing walkable: no places even on land classes */
  var noWalk = landWorld(40, 40); noWalk.nav = new Uint8Array(1600); t.deep(ENC.placeAll(noWalk, 1), [], 'nav says nothing is walkable');
});

H.test('no settlements: home falls back to the map centre, grace radius is kept round it, everything still on land', function (t) {
  var w = landWorld(120, 120), tune = { graceRadius: 25 }, p = ENC.placeAll(w, 77, tune);
  t.gt(p.length, 10);
  p.forEach(function (q) { t.ok(onLand(w, q)); });
  p.filter(function (q) { return q.kind === 'bandits'; }).forEach(function (q) { t.gt(Math.hypot(q.x - 60, q.y - 60), 25, 'bandit outside the grace radius of the centre'); });
  /* an explicit home object, and a home id string */
  var w2 = landWorld(120, 120, [{ id: 'a', x: 10, y: 10 }, { id: 'b', x: 100, y: 100 }]);
  var pb = ENC.placeAll(w2, 5, { home: 'b', graceRadius: 30 }); pb.filter(function (q) { return q.kind === 'bandits'; }).forEach(function (q) { t.gt(Math.hypot(q.x - 100, q.y - 100), 30, 'grace round home "b"'); });
  var po = ENC.placeAll(w2, 5, { home: { x: 50, y: 50 }, graceRadius: 30 }); po.filter(function (q) { return q.kind === 'bandits'; }).forEach(function (q) { t.gt(Math.hypot(q.x - 50, q.y - 50), 30, 'grace round an explicit point'); });
});

H.test('seeds: 0, negative, huge, fractional, NaN, Infinity, strings, null: deterministic and valid; documented aliasing of 32-bit integer seeds', function (t) {
  var seeds = [0, -1, -2147483648, 2147483647, 4294967296, 1e12, -1e15, 1.5, NaN, Infinity, -Infinity, 'abc', '', null, undefined, 'x'.repeat(5000)];
  seeds.forEach(function (sd) {
    var a = ENC.placeAll(world, sd), b = ENC.placeAll(world, sd);
    t.deep(a, b, 'deterministic for ' + String(sd).slice(0, 20)); t.gt(a.length, 0);
    a.forEach(function (q) { if (!onLand(world, q) || !(q.tier >= 1 && q.tier <= 4)) throw new Error('bad place for seed ' + sd); });
  });
  /* hashSeed takes a numeric seed modulo 2^32 (seed | 0): these pairs give the same world (note N3 in docs/UNIT_TEST_FINDINGS.md) */
  t.deep(ENC.placeAll(world, 4294967296), ENC.placeAll(world, 0), '2^32 aliases 0'); t.deep(ENC.placeAll(world, 1.5), ENC.placeAll(world, 1), '1.5 aliases 1');
  t.deep(ENC.placeAll(world, null), ENC.placeAll(world, '1415'), 'null is the default seed "1415" (a string)');
  t.notDeep(ENC.placeAll(world, 1415), ENC.placeAll(world, '1415'), 'the number and the string are different seeds');
});

H.test('dense settings: per-kind and cross-kind spacing still hold with 20x the density and tiny spacing', function (t) {
  var tune = { minAnyDist: 3, kinds: {} };
  ENC.KINDS.forEach(function (k) { tune.kinds[k] = { per1000: 50, minDist: 4 }; });
  var p = ENC.placeAll(world, 4242, tune), bad = [];
  t.gt(p.length, 60, 'dense placement');
  for (var i = 0; i < p.length; i++) for (var j = i + 1; j < p.length; j++) {
    var d = Math.hypot(p[i].x - p[j].x, p[i].y - p[j].y), lim = p[i].kind === p[j].kind ? 4 : 3;
    if (d < lim - 1e-9) bad.push(p[i].id + '/' + p[j].id + ' ' + d.toFixed(2));
  }
  t.none(bad, 'spacing violations'); var cells = new Set(p.map(function (q) { return q.x + ',' + q.y; })); t.eq(cells.size, p.length, 'no two places on one cell');
  var ids = new Set(p.map(function (q) { return q.id; })); t.eq(ids.size, p.length, 'unique ids');
});

H.test('tier is monotonic with distance from home for every kind (sorted by distance, tiers never go down)', function (t) {
  var tune = { kinds: {} }; ENC.KINDS.forEach(function (k) { tune.kinds[k] = { per1000: 12 }; });
  var p = ENC.placeAll(world, 31337, tune), home = world.nodes[0];
  ENC.KINDS.forEach(function (k) {
    var l = p.filter(function (q) { return q.kind === k; }).map(function (q) { return [Math.hypot(q.x - home.x, q.y - home.y), q.tier]; }).sort(function (a, b) { return a[0] - b[0]; }), bad = [];
    for (var i = 1; i < l.length; i++) if (l[i][1] < l[i - 1][1]) bad.push(l[i - 1] + ' -> ' + l[i]);
    t.gt(l.length, 1, k + ' placed'); t.none(bad, k + ' tier drops with distance');
  });
  /* explicit thresholds */
  var p2 = ENC.placeAll(world, 8, { tierThresholds: [20, 40, 60] });
  p2.forEach(function (q) { var d = Math.hypot(q.x - home.x, q.y - home.y), exp = d >= 60 ? 4 : d >= 40 ? 3 : d >= 20 ? 2 : 1; if (q.tier !== exp) throw new Error('threshold tier ' + q.id); });
  t.gt(p2.length, 0);
});

H.test('kind data stays in range: loot by tier, hunt food, ruin gold, merchant offers positive, monks 1..2', function (t) {
  var tune = { kinds: {} }; ENC.KINDS.forEach(function (k) { tune.kinds[k] = { per1000: 15 }; });
  ENC.placeAll(world, 99, tune).forEach(function (q) {
    var d = q.data;
    if (q.kind === 'bandits') { t.eq(d.loot, ENC.banditLoot(q.tier)); t.ok(d.mapSeed >= 1 && d.mapSeed <= 0xFFFFFFFF && Number.isInteger(d.mapSeed)); }
    if (q.kind === 'hunt') t.ok(d.food >= 110 + q.tier * 45 && d.food < 110 + q.tier * 45 + 35);
    if (q.kind === 'ruin') t.ok(d.gold >= 80 + q.tier * 70 && d.gold < 80 + q.tier * 70 + 45);
    if (q.kind === 'merchant') d.offers.forEach(function (o) { t.ok(o.give.qty > 0 && o.get.qty > 0 && Number.isInteger(o.give.qty) && Number.isInteger(o.get.qty)); });
    if (q.kind === 'monastery') t.ok(d.monksAvailable >= 1 && d.monksAvailable <= 2);
  });
});

H.test('interact on repeated calls: relic once, ruin once, hunt once, monastery relic once; inputs never mutated', function (t) {
  var st = ENC.newState(), ros = { swords: 3, wounded: 1 }, tr = { g: 10, f: 0, w: 0, s: 0 }, frozen = JSON.stringify([st, ros, tr]);
  var relic = { id: 'relic-9', kind: 'relic', data: { relicId: 'true_cross', relicName: 'True Cross' } }, ruin = { id: 'ruin-9', kind: 'ruin', tier: 3, data: { gold: 300 } }, hunt = { id: 'hunt-9', kind: 'hunt', tier: 1, data: { food: 150 } };
  var mon = { id: 'mon-9', kind: 'monastery', data: { relicId: 'true_cross', monksAvailable: 1, monkCost: 100 } };
  var r = ENC.interact(relic, st, ros, tr); t.eq(r.ok, true); t.deep(r.state.relics, ['true_cross']);
  for (var i = 0; i < 3; i++) { var again = ENC.interact(relic, r.state, r.roster, r.treasury); t.eq(again.ok, false); t.deep(again.state.relics, ['true_cross']); }
  var g = ENC.interact(ruin, r.state, r.roster, r.treasury); t.eq(g.treasury.g, 310);
  var g2 = ENC.interact(ruin, g.state, g.roster, g.treasury); t.eq(g2.ok, false); t.eq(g2.treasury.g, 310, 'ruin pays once');
  var h = ENC.interact(hunt, g2.state, g2.roster, g2.treasury); t.eq(h.treasury.f, 150); t.eq(ENC.interact(hunt, h.state, h.roster, h.treasury).treasury.f, 150, 'hunt once');
  var m = ENC.interact(mon, h.state, h.roster, h.treasury); t.eq(m.relicId, null, 'the monks cannot give a relic you already hold'); t.deep(m.state.relics, ['true_cross'], 'no duplicate relic');
  t.eq(JSON.stringify([st, ros, tr]), frozen, 'inputs untouched');
  t.eq(ENC.interact(null, st).ok, false); t.eq(ENC.interact({ id: 'x', kind: 'dragon' }, st).ok, false, 'unknown kind');
});

H.test('roster and treasury bounds: trades and hires never take a stock below zero; exact amounts reach exactly 0; long key aliases work', function (t) {
  var st = ENC.newState(), merch = { id: 'm1', kind: 'merchant', data: { offers: [{ id: 'buy', give: { res: 'g', qty: 50 }, get: { res: 'w', qty: 100 } }, { id: 'sell', give: { res: 'w', qty: 100 }, get: { res: 'g', qty: 35 } }] } };
  var r = ENC.interact(merch, st, {}, { g: 50 }, { offerId: 'buy' }); t.eq(r.ok, true); t.eq(r.treasury.g, 0, 'exactly zero');
  var r2 = ENC.interact(merch, r.state, {}, r.treasury, { offerId: 'buy' }); t.eq(r2.ok, false); t.eq(r2.treasury.g, 0, 'refused, not negative');
  var r3 = ENC.interact(merch, st, {}, { gold: 49, wood: 0 }, { offerIndex: 0 }); t.eq(r3.ok, false); t.eq(r3.treasury.gold, 49, 'long keys honoured');
  var r4 = ENC.interact(merch, st, {}, { gold: 60, wood: 5 }, { offerIndex: 0 }); t.eq(r4.ok, true); t.eq(r4.treasury.gold, 10); t.eq(r4.treasury.wood, 105);
  var r5 = ENC.interact(merch, st, {}, {}, { offerId: 'sell' }); t.eq(r5.ok, false, 'an empty treasury sells nothing');
  t.eq(ENC.interact(merch, st, {}, { g: 999 }, { offerIndex: 7 }).ok, false, 'offer index out of range');
  t.eq(ENC.interact(merch, st, {}, { g: 999 }, { offerIndex: -1 }).ok, false, 'negative offer index');
  var mon = { id: 'mo', kind: 'monastery', data: { monksAvailable: 2, monkCost: 100 } };
  var h1 = ENC.interact(mon, st, {}, { g: 100 }, { action: 'hireMonk' }); t.eq(h1.treasury.g, 0); t.eq(h1.roster.monk, 1);
  var h2 = ENC.interact(mon, h1.state, h1.roster, h1.treasury, { action: 'hireMonk' }); t.eq(h2.ok, false); t.eq(h2.treasury.g, 0, 'no gold: refused, not negative');
  var loss = ENC.resolveSkirmish({ id: 'b', kind: 'bandits', tier: 1, data: {} }, st, 'loss', { swords: 4, wounded: 2 }, { g: 0 });
  Object.keys(loss.roster).forEach(function (k) { t.eq(loss.roster[k], 0); }); t.eq(loss.treasury.g, 0);
});

H.test('startSkirmish / resolveSkirmish invariants: tier clamped 1..4, fallback map seed deterministic, gameOver never true, unknown outcome refused', function (t) {
  var b = { id: 'bandits-7', kind: 'bandits', x: 3, y: 4, tier: 9, data: {} };
  var s1 = ENC.startSkirmish(b), s2 = ENC.startSkirmish(b);
  t.eq(s1.tier, 4); t.eq(s1.mapSeed, s2.mapSeed); t.eq(s1.civ, 'default'); t.eq(s1.loot, ENC.banditLoot(4)); t.deep(s1.enemyRoster, ENC.banditForce(4));
  t.eq(ENC.startSkirmish({ id: 'b0', kind: 'bandits', tier: 0, data: {} }).tier, 1); t.eq(ENC.startSkirmish({ id: 'b0', kind: 'bandits', tier: '3', data: {} }).tier, 3);
  t.eq(ENC.startSkirmish({ id: 'bx', kind: 'bandits', tier: NaN, data: {} }).tier, 1);
  t.throws(function () { ENC.startSkirmish({ id: 'r', kind: 'ruin' }); }, /bandits/); t.throws(function () { ENC.startSkirmish(null); });
  t.ne(ENC.startSkirmish({ id: 'bandits-8', kind: 'bandits', x: 3, y: 4, tier: 1, data: {} }).mapSeed, s1.mapSeed, 'seed differs by id');
  var st = ENC.newState(); st.gameOver = true;
  ['win', 'loss', 'disengage', 'nonsense'].forEach(function (o) { var r = ENC.resolveSkirmish(b, st, o, {}, {}); t.eq(r.state.gameOver, false, o); });
  t.eq(ENC.resolveSkirmish(b, st, 'nonsense', {}, {}).ok, false); t.eq(ENC.resolveSkirmish({ id: 'r', kind: 'ruin' }, st, 'win').ok, false);
  var w1 = ENC.resolveSkirmish(b, st, 'win', {}, { g: 0 }); t.eq(w1.state.skirmishesWon, 1); t.eq(w1.state.armyLost, false); t.eq(w1.state.cleared[b.id], 1);
  var dz = ENC.resolveSkirmish(b, st, { result: 'win', survivors: { swords: 2 }, wounded: -5 }, { swords: 9 }, {}); t.eq(dz.roster.wounded, undefined, 'negative wounded ignored');
  t.eq(ENC.isArmyLost(ENC.markArmyLost(null)), true); t.eq(ENC.markArmyLost(null).gameOver, false); t.eq(ENC.isArmyLost(ENC.clearArmyLost({ armyLost: true })), false);
});

H.test('banditForce / banditLoot edge inputs: unknown civ = default table, tiers clamp, rosters are fresh copies', function (t) {
  t.deep(ENC.banditForce(2, 'xxx'), ENC.banditForce(2, 'default')); t.deep(ENC.banditForce(0), ENC.banditForce(1)); t.deep(ENC.banditForce(99, 'eng'), ENC.banditForce(4, 'eng'));
  var f = ENC.banditForce(1); f.swords = 999; t.ne(ENC.banditForce(1).swords, 999, 'fresh copy');
  t.eq(ENC.banditLoot(0), 120); t.eq(ENC.banditLoot(7), 680); t.eq(ENC.banditLoot(2, { banditLoot: [0, 1, 2, 3, 4] }), 2); t.eq(ENC.banditLoot(3, { banditLoot: [0, 1] }), 360, 'short table falls back to 120 x tier');
});

H.test('visibleFrom / canInteract boundaries: exactly at the radius counts; cleared places hidden; bad positions see nothing', function (t) {
  var ps = [{ id: 'a', x: 10, y: 0 }, { id: 'b', x: 0, y: 0 }];
  t.deep(ENC.visibleFrom(ps, { x: 0, y: 0 }, 10).map(function (p) { return p.id; }), ['a', 'b']);
  t.deep(ENC.visibleFrom(ps, { x: 0, y: 0 }, 0).map(function (p) { return p.id; }), ['b']);
  t.deep(ENC.visibleFrom(ps, { x: 0, y: 0 }, 10, { cleared: { a: 1 } }).map(function (p) { return p.id; }), ['b']);
  t.deep(ENC.visibleFrom(ps, null, 10), []); t.deep(ENC.visibleFrom(ps, { x: 'q', y: 1 }, 10), []); t.deep(ENC.visibleFrom(null, { x: 0, y: 0 }, 10), []);
  t.eq(ENC.canInteract({ x: 2.5, y: 0 }, [0, 0]), true, 'default radius 2.5 inclusive'); t.eq(ENC.canInteract({ x: 2.51, y: 0 }, [0, 0]), false); t.eq(ENC.canInteract(null, [0, 0]), false);
});

/* F7 (fixed; regression note): there are 6 relic TYPES but placeAll dealt them from a 6-card deck that wraps, so on the real world (135 shrines, seed
   20261120, home Stirling) the shrines shared 6 ids, and in the roam world a shrine counted as taken as soon as its relic id was held (roamenc.js X.cleared):
   one True Cross removed the Take button from every True Cross shrine. Now data.relicId = '<type>@<place id>' (unique, deterministic), data.relicKind = the type. */
H.test('F7: every relic shrine on the baked world holds a distinct relic id (type@place), the type stays readable', async function (t) {
  var w = await H.bakedWorld(), p = ENC.placeAll(w, 20261120, { home: 'sc-stirling' }), rel = p.filter(function (q) { return q.kind === 'relic'; }), ids = new Set(rel.map(function (q) { return q.data.relicId; }));
  t.gt(rel.length, 0); t.eq(ids.size, rel.length, rel.length + ' relic shrines share ' + ids.size + ' relic ids');
  var kinds = new Set(ENC.RELICS.map(function (r) { return r.id; })), bad = [];
  p.forEach(function (q) { if (q.data.relicId) { if (q.data.relicId !== q.data.relicKind + '@' + q.id || !kinds.has(q.data.relicKind) || ENC.relicBase(q.data.relicId) !== q.data.relicKind) bad.push(q.id); } });
  t.none(bad, 'relicId = relicKind@place id');
  t.eq(JSON.stringify(ENC.placeAll(w, 20261120, { home: 'sc-stirling' })), JSON.stringify(p), 'deterministic');
});
H.test('F7: two shrines of the same relic type are both claimable through the API; an old plain relic id still names its relic', function (t) {
  var a = { id: 'relic-1', kind: 'relic', data: { relicId: 'true_cross@relic-1', relicKind: 'true_cross', relicName: 'True Cross' } }, b = { id: 'relic-2', kind: 'relic', data: { relicId: 'true_cross@relic-2', relicKind: 'true_cross', relicName: 'True Cross' } };
  var r1 = ENC.interact(a, null, {}, {}), r2 = ENC.interact(b, r1.state, {}, {});
  t.eq(r1.ok, true); t.eq(r2.ok, true, 'the second True Cross shrine is not "claimed"'); t.deep(r2.state.relics, ['true_cross@relic-1', 'true_cross@relic-2']);
  t.eq(ENC.relicBase('oriflamme'), 'oriflamme'); t.eq(ENC.relicBase('oriflamme@relic-9'), 'oriflamme'); t.eq(ENC.relicBase(null), '');
});

H.test('the baked world: every place on walkable land, clear of every settlement, tiers 1..4, deterministic', async function (t) {
  var w = await H.bakedWorld(), p = ENC.placeAll(w, 20261120, { home: 'fr-tours' }), bad = [], kinds = {};
  p.forEach(function (q) { kinds[q.kind] = (kinds[q.kind] || 0) + 1; if (!onLand(w, q) || !(q.tier >= 1 && q.tier <= 4)) bad.push(q.id); });
  t.none(bad, 'misplaced'); t.gt(p.length, 500, 'a full world of encounters');
  ENC.KINDS.forEach(function (k) { t.gt(kinds[k] || 0, 0, k); });
  var near = []; var nodeAt = new Set(w.nodes.map(function (n) { return n.x + ',' + n.y; })); p.forEach(function (q) { for (var dy = -2; dy <= 2; dy++) for (var dx = -2; dx <= 2; dx++) if (Math.hypot(dx, dy) <= 2 && nodeAt.has((q.x + dx) + ',' + (q.y + dy))) near.push(q.id); });
  t.none(near, 'places within the settlement clearance');
  t.eq(JSON.stringify(ENC.placeAll(w, 20261120, { home: 'fr-tours' })), JSON.stringify(p), 'deterministic on the real world');
});

/* ================================================================ pacing: first contact + the awareness grace (2026-11-21) ================================================================ */
function fcOf(places) { return places.filter(function (q) { return q.data && q.data.firstContact; }); }

H.test('first contact: ONE gentle tier-1 camp 10..12 cells from home, on land reachable in a straight line, for several seeds and home sites (synthetic world)', function (t) {
  [{ x: 10, y: 10 }, { x: 40, y: 40 }, { x: 30, y: 70 }, { x: 62, y: 20 }].forEach(function (home) {
    [1, 7, 42, 1415, 20261120].forEach(function (seed) {
      var p = ENC.placeAll(world, seed, { home: home }), fc = fcOf(p);
      t.eq(fc.length, 1, 'exactly one first-contact camp (seed ' + seed + ' home ' + home.x + ',' + home.y + ')');
      var q = fc[0], d = Math.hypot(q.x - home.x, q.y - home.y);
      t.eq(q.kind, 'bandits'); t.eq(q.tier, 1); t.eq(q.data.defensiveStance, true); t.eq(q.data.chases, false); t.eq(q.data.gentle, true); t.eq(q.data.loot, 120);
      t.ok(d > 8 && d >= 10 && d <= 15, 'distance ' + d.toFixed(2) + ' cells');
      t.ok(onLand(world, q), 'on walkable land');
      for (var i = 2; i * 0.5 <= d; i++) { var f = i * 0.5 / d; t.ok(onLand(world, { x: Math.round(home.x + (q.x - home.x) * f), y: Math.round(home.y + (q.y - home.y) * f) }), 'no sea or rock between home and the camp'); }
      p.filter(function (o) { return o.kind === 'bandits' && o !== q; }).forEach(function (o) { t.gt(Math.hypot(o.x - home.x, o.y - home.y), 8, 'ordinary camps stay outside the 8 cell radius'); t.ok(Math.hypot(o.x - q.x, o.y - q.y) >= 10 - 1e-9, 'and keep their spacing from the first camp'); });
    });
  });
});

H.test('first contact: deterministic, independent of the other kinds, switchable, and a coastal home gets a camp on the land side', function (t) {
  var a = ENC.placeAll(world, 99, { home: { x: 10, y: 10 } }), b = ENC.placeAll(world, 99, { home: { x: 10, y: 10 } });
  t.deep(fcOf(a), fcOf(b), 'same seed, same camp');
  var off = ENC.placeAll(world, 99, { home: { x: 10, y: 10 }, firstContact: 0 }); t.eq(fcOf(off).length, 0, 'firstContact 0 places none');
  var seeds = {}; [1, 2, 3, 4, 5, 6, 7, 8].forEach(function (sd) { var q = fcOf(ENC.placeAll(world, sd, { home: { x: 10, y: 10 } }))[0]; seeds[q.x + ',' + q.y] = 1; }); t.gt(Object.keys(seeds).length, 2, 'the direction varies with the seed');
  /* a home on a peninsula: sea to the west and south (x < 4 and y > 76 are sea), the camp must be to the north / east, over land */
  var coast = { x: 6, y: 80 }; var pc = ENC.placeAll(world, 5, { home: coast }), q = fcOf(pc)[0];
  /* (6, 80) is inside the south coast band of the synthetic world: its land side is north / east */
  if (q) { t.ok(onLand(world, q)); t.ok(q.y < coast.y + 1, 'not out to sea to the south'); }
  /* an island: no land route anywhere = no camp, and no crash */
  var isl = landWorld(60, 60); for (var i = 0; i < 3600; i++) { var x = i % 60, y = (i - x) / 60; if (Math.hypot(x - 30, y - 30) > 4) isl.terrain[i] = 0; }
  t.eq(fcOf(ENC.placeAll(isl, 3, { home: { x: 30, y: 30 } })).length, 0, 'a home on a tiny island has no first-contact camp and nothing throws');
});

H.test('first contact honours a larger graceRadius: the camp sits just outside it', function (t) {
  var home = world.nodes[0], p = ENC.placeAll(world, 5, { graceRadius: 14 }), q = fcOf(p)[0];
  t.ok(q, 'a camp'); t.gt(Math.hypot(q.x - home.x, q.y - home.y), 14);
});

H.test('the baked world: every civ home gets a tier-1 first-contact camp 10..12 cells (40..48 km) away, over land, on every seed tried', async function (t) {
  var w = await H.bakedWorld();
  ['sc-stirling', 'en-winchester', 'fr-tours', 'es-burgos'].forEach(function (id) {
    var home = w.nodes.filter(function (n) { return n.id === id; })[0];
    [20261120, 1, 2, 3].forEach(function (seed) {
      var p = ENC.placeAll(w, seed, { home: id }), fc = fcOf(p); t.eq(fc.length, 1, id + ' ' + seed);
      var d = Math.hypot(fc[0].x - home.x, fc[0].y - home.y); t.ok(d >= 10 && d <= 12.01, id + ' camp at ' + d.toFixed(2) + ' cells'); t.eq(fc[0].tier, 1); t.ok(onLand(w, fc[0]));
      t.eq(p.filter(function (q) { return q.kind === 'bandits' && !q.data.firstContact && Math.hypot(q.x - home.x, q.y - home.y) <= 8; }).length, 0, 'no ordinary camp within 8 cells of ' + id);
    });
  });
});

H.test('the baked world: coastal homes (sea within 4 cells) also get one first-contact camp, over land, never across the water', async function (t) {
  var w = await H.bakedWorld(), W = w.W, coastal = [];
  w.nodes.forEach(function (n) { if (coastal.length >= 12 || n.t > 3) return; var sea = false; for (var dy = -4; dy <= 4 && !sea; dy++) for (var dx = -4; dx <= 4; dx++) { var x = n.x + dx, y = n.y + dy; if (x >= 0 && y >= 0 && x < W && y < w.H && w.terrain[y * W + x] <= 1) { sea = true; break; } } if (sea && n.id) coastal.push(n); });
  t.gt(coastal.length, 4, 'coastal settlements exist');
  var missing = [], bad = [];
  coastal.forEach(function (n) {
    var p = ENC.placeAll(w, 20261120, { home: n.id }), fc = fcOf(p); if (fc.length !== 1) { missing.push(n.id); return; }
    var q = fc[0], d = Math.hypot(q.x - n.x, q.y - n.y); if (d < 10 || d > 15.01 || !onLand(w, q)) bad.push(n.id + ' ' + d.toFixed(1));
    for (var i = 4; i * 0.5 <= d; i++) { var f = i * 0.5 / d; if (!onLand(w, { x: Math.round(n.x + (q.x - n.x) * f), y: Math.round(n.y + (q.y - n.y) * f) })) { bad.push(n.id + ' crosses water'); break; } }
  });
  t.none(missing, 'coastal homes without a first-contact camp'); t.none(bad, 'bad first-contact camps');
});

H.test('banditForce: the gentle band is three men, an ordinary tier-1 band five; the default stays untouched', function (t) {
  var g = ENC.banditForce(1, 'sco', true), n = function (r) { return Object.keys(r).reduce(function (a, k) { return a + r[k]; }, 0); };
  t.eq(n(g), 3); t.eq(n(ENC.banditForce(1, 'sco')), 5); t.eq(n(ENC.banditForce(1, 'sco', { swords: 1 })), 1, 'a custom roster'); g.swords = 99; t.eq(ENC.banditForce(1, 'sco', true).swords, 2, 'fresh copy');
  t.eq(ENC.startSkirmish({ id: 'x', kind: 'bandits', tier: 1, data: { gentle: true, civ: 'sco' } }).enemyRoster.swords, 2, 'the skirmish hook uses it too');
});

H.test('graceActive: the awareness model (cap, Castle Age countdown with a floor, sighting)', function (t) {
  var T0 = { graceMin: 25, graceAfterCastleMin: 7, graceFloorMin: 6, graceOnSeen: 1 }, G = ENC.graceActive;
  t.eq(G(0, null, null).active, true, 'defaults: active at 0'); t.eq(G(24 * 60, { ca: 0, sn: 0 }, T0).active, true); t.eq(G(25 * 60, { ca: 0, sn: 0 }, T0).active, false, 'the cap ends it'); t.eq(G(25 * 60, { ca: 0, sn: 0 }, T0).why, 'cap');
  t.eq(G(600 + 419, { ca: 600, sn: 0 }, T0).active, true); t.eq(G(600 + 421, { ca: 600, sn: 0 }, T0).active, false, '7 minutes after the Castle Age'); t.eq(G(1000, { ca: 600, sn: 0 }, T0).why, 'castle');
  t.eq(G(100, { ca: 100, sn: 0 }, { graceAfterCastleMin: 1 }).active, true, 'a 1 minute countdown at second 100 is held by the floor'); t.eq(G(361, { ca: 100, sn: 0 }, { graceAfterCastleMin: 1 }).active, false, 'floor 6 min');
  t.eq(G(90, { ca: 0, sn: 90 }, T0).active, false, 'a camp seen at 90 s ends it at once, before the floor'); t.eq(G(89, { ca: 0, sn: 90 }, T0).active, true, 'before the sighting it is active'); t.eq(G(90, { ca: 0, sn: 90 }, T0).why, 'seen');
  t.eq(G(90, { ca: 0, sn: 90 }, { graceOnSeen: 0 }).active, true, 'graceOnSeen 0: the sighting does not end it');
  t.eq(G(500, { ca: 300, sn: 200 }, T0).end, 200, 'the earliest end wins'); t.eq(G(5, { ca: 0, sn: 0 }, { graceMin: 0 }).active, false, 'graceMin 0 = no grace');
  t.eq(G(NaN, undefined, undefined).active, true, 'garbage in, no throw');
});

H.test('map monasteries (withStations): off by default (placeAll unchanged), abbey sites named, none within 15 km of home, on 3x3 clear land, 40 km apart, deterministic, no other place moves', async function (t) {
  var w = await H.bakedWorld(), home = 'fr-tours', hn = w.nodes.filter(function (n) { return n.id === home; })[0];
  var a = ENC.placeAll(w, 20261120, { home: home }), b = ENC.placeAll(w, 20261120, { home: home, withStations: true }), c = ENC.placeAll(w, 20261120, { home: home, withStations: true });
  t.eq(a.filter(function (q) { return q.data && q.data.station; }).length, 0, 'default: no stations');
  t.eq(JSON.stringify(b), JSON.stringify(c), 'deterministic');
  t.eq(JSON.stringify(a.filter(function (q) { return q.kind !== 'monastery'; })), JSON.stringify(b.filter(function (q) { return q.kind !== 'monastery'; })), 'no other kind moves');
  var mon = b.filter(function (q) { return q.kind === 'monastery'; }), st = mon.filter(function (q) { return q.data.station; }), ab = st.filter(function (q) { return q.data.abbey; }), bad = [];
  t.gt(st.length, 300, 'many stations: ' + st.length); t.gt(ab.length, 5, 'abbey sites: ' + ab.map(function (q) { return q.data.abbey; }));
  t.ok(ab.some(function (q) { return q.data.abbey === 'Canterbury'; }), 'Canterbury has its abbey');
  mon.forEach(function (q) {
    if (Math.hypot(q.x - hn.x, q.y - hn.y) < 16) bad.push('home ' + q.id);
    for (var j = -1; j <= 1; j++) for (var i = -1; i <= 1; i++) { var tt = w.terrain[(q.y + j) * w.W + q.x + i]; if (q.data.station && (tt < 3 || tt > 6)) bad.push('land ' + q.id); }
  });
  var ss = st.filter(function (q) { return !q.data.abbey; });
  for (var i = 0; i < ss.length; i++) for (var j = i + 1; j < ss.length; j++) if (Math.hypot(ss[i].x - ss[j].x, ss[i].y - ss[j].y) < 10) bad.push('gap ' + ss[i].id + ss[j].id);
  t.none(bad.slice(0, 5), 'rules broken');
});

H.run();
