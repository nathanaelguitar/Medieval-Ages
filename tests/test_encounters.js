/* Unit tests for ios/WebGame/encounters.js (plain Node assert, no test framework). */
'use strict';

var assert = require('assert');
var fs = require('fs');
var path = require('path');

var ENC = require(path.join(__dirname, '..', 'ios', 'WebGame', 'encounters.js'));

var passed = 0;
function test(name, fn) {
  fn();
  passed++;
  console.log('PASS:', name);
}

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
  var src = fs.readFileSync(path.join(__dirname, '..', 'ios', 'WebGame', 'encounters.js'), 'utf8');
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

console.log('ALL ' + passed + ' TESTS PASSED');
