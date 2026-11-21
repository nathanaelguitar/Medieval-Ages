/* raids on the home village (docs/RAIDS.md): PE_HOME.raidResolve is PURE (no engine state, no randomness): determinism, caps, no negative stock, monotonic in the
   defence, the first two raids are never breached and never delete anything, the Town Center is never touched, input order does not matter. Plus the roster
   power the resolver and the scheduler share. The scheduler and the live raiders are covered in the browser (tests/test_roam_raids.py). */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function setup() {
  var c = H.makeContext({ map: 56 });
  H.load(c, 'cities.js'); H.load(c, 'window.js'); H.load(c, 'home.js');
  H.ev(c, 'var __K = PE_HOME.raidTune(), __B = [];' +
    'for (var i = 0; i < 12; i++) __B.push({ id: 100 + i, type: i % 3 ? "farm" : "house", hp: 120 + i * 10, maxhp: 120 + i * 10, d: 6 + i });' +
    '__B.push({ id: 7, type: "tc", hp: 2400, maxhp: 2400, d: 0 }, { id: 8, type: "stonewall", hp: 480, maxhp: 480, d: 5 }, { id: 9, type: "tower", hp: 700, maxhp: 700, d: 7 });');
  return c;
}
function res(c, def, raid, tune) { c.__d = def; c.__r = raid; c.__t = tune || null; return H.ev(c, 'PE_HOME.raidResolve(__d, __r, __t)'); }
function village(o) { return Object.assign({ tc: 1, walls: 0, gates: 0, stakes: 0, towers: 0, castles: 0, garrison: 0, soldiers: {}, gold: 400, buildings: null }, o || {}); }
function withB(c, o) { var d = village(o); d.buildings = H.ev(c, 'JSON.parse(JSON.stringify(__B))'); return d; }

test('defaults are the documented ones; raidTune merges PE_OW.econ.tune.raid* overrides and ignores wrong types', function (t) {
  var c = setup(), K = H.ev(c, 'PE_HOME.raidTune()');
  t.eq(K.enabled, true); t.eq(K.intervalMin, 6); t.eq(K.warnSec, 75); t.eq(K.cooldownMin, 8); t.eq(K.lootCapPct, 0.15); t.eq(K.breachPct, 0.25); t.eq(K.safeRaids, 2);
  H.ev(c, 'window.PE_OW = { econ: { tune: { raidEnabled: false, raidIntervalMin: 3, raidWarnSec: "x" } } }');
  var k2 = H.ev(c, 'PE_HOME.raidTune()'); t.eq(k2.enabled, false); t.eq(k2.intervalMin, 3); t.eq(k2.warnSec, 75, 'a wrong type is ignored');
  t.eq(H.ev(c, 'PE_HOME.raidTune({ raidLootCapGold: 99 }).lootCapGold'), 99);
});

test('unit power is sqrt(hp x atk / cdr) from the game DEFS: man-at-arms ~29, archer ~14, knight ~46; a villager is a unit too', function (t) {
  var c = setup(), p = function (u) { return H.ev(c, 'PE_HOME.raidUnitPower("' + u + '")'); };
  t.near(p('swords'), Math.sqrt(95 * 9 / 1.0), 1e-9); t.near(p('archer'), Math.sqrt(50 * 6 / 1.5), 1e-9); t.near(p('knight'), Math.sqrt(180 * 14 / 1.2), 1e-9);
  t.gt(p('knight'), p('swords')); t.gt(p('swords'), p('archer'));
});

test('raidResolve is deterministic: the same inputs always give the same answer (50 runs, and a fresh engine)', function (t) {
  var c = setup(), d = withB(c, { walls: 6, soldiers: { swords: 1 } }), r = { n: 4, roster: { swords: 3, archer: 2 } }, a = res(c, d, r);
  for (var i = 0; i < 50; i++) t.deep(res(c, d, r), a);
  t.deep(res(setup(), withB(setup(), { walls: 6, soldiers: { swords: 1 } }), r), a);
});

test('ordering independence: shuffled buildings, roster keys and soldier keys give the identical result', function (t) {
  var c = setup(), d = withB(c, { soldiers: { swords: 1, archer: 2 } }), r = { n: 5, roster: { swords: 4, archer: 3, pike: 2 } }, a = res(c, d, r);
  var d2 = JSON.parse(JSON.stringify(d)); d2.buildings.reverse(); d2.soldiers = { archer: 2, swords: 1 };
  var r2 = { n: 5, roster: { pike: 2, archer: 3, swords: 4 } };
  t.deep(res(c, d2, r2), a);
  var d3 = JSON.parse(JSON.stringify(d)); d3.buildings.sort(function (x, y) { return (x.id * 7919) % 13 - (y.id * 7919) % 13; }); t.deep(res(c, d3, r), a);
});

test('monotonic in the defence: more walls / towers / soldiers never worsen the outcome (ratio, gold stolen, buildings hit)', function (t) {
  var c = setup(), r = { n: 6, roster: { swords: 5, archer: 4, pike: 2 } }, last = null, rank = { repelled: 0, partial: 1, breached: 2 };
  for (var w = 0; w <= 40; w += 2) for (var tw = 0; tw <= 3; tw++) {
    var o = res(c, withB(c, { walls: w, towers: tw, soldiers: { swords: Math.floor(w / 4) } }), r);
    if (last && last.w <= w && last.tw <= tw) { t.le(o.ratio, last.o.ratio + 1e-12, 'ratio'); t.le(rank[o.outcome], rank[last.o.outcome], 'outcome'); t.le(o.gold, last.o.gold, 'gold'); t.le(o.dmg.length, last.o.dmg.length, 'dmg'); }
    last = { w: w, tw: tw, o: o };
  }
  var prev = 1e9; for (var s = 0; s <= 12; s++) { var q = res(c, withB(c, { soldiers: { swords: s } }), r); t.le(q.gold, prev); prev = q.gold; }
  var prevR = -1; for (var n = 0; n <= 12; n++) { var q2 = res(c, withB(c, {}), { n: 6, roster: { swords: n } }); t.ge(q2.ratio, prevR); prevR = q2.ratio; }   /* and a bigger raid never does better */
});

test('outcomes by ratio: repelled below 0.9 (raiders destroyed, small bounty, nothing lost), partial below 1.6, breached above', function (t) {
  var c = setup(), def = withB(c, { gold: 1000 });
  var rep = res(c, def, { n: 5, roster: { archer: 1 } });      /* 14 vs 30 */
  t.eq(rep.outcome, 'repelled'); t.eq(rep.gold, 0); t.eq(rep.dmg.length, 0); t.gt(rep.bounty, 0); t.le(rep.bounty, 120);
  var part = res(c, def, { n: 5, roster: { swords: 1, archer: 1 } });  /* 43 vs 30 = 1.4 */
  t.eq(part.outcome, 'partial'); t.gt(part.gold, 0); t.le(part.gold, 150); t.eq(part.bounty, 0); t.ge(part.dmg.length, 1); t.le(part.dmg.length, 2);
  var br = res(c, def, { n: 5, roster: { swords: 3 } });      /* 87 vs 30 = 2.9 */
  t.eq(br.outcome, 'breached'); t.gt(br.gold, part.gold); t.le(br.gold, 250); t.ge(br.dmg.length, 2); t.le(br.dmg.length, 5);
});

test('loot caps: partial at most 15% of the stock and raidLootCapGold, breached at most 25% and raidLootCapGold(breach); never negative, never more than the stock', function (t) {
  var c = setup(), K = H.ev(c, 'PE_HOME.raidTune()');
  [0, 1, 7, 40, 100, 500, 1000, 3000, 20000, 1e6].forEach(function (gold) {
    [{ swords: 1, archer: 1 }, { swords: 2 }, { swords: 3 }, { swords: 6, knight: 2 }, { swords: 30, knight: 20 }].forEach(function (roster) {
      [3, 9].forEach(function (n) {
        var o = res(c, withB(c, { gold: gold }), { n: n, roster: roster });
        t.ge(o.gold, 0); t.le(o.gold, gold, 'never more than the stock');
        if (o.outcome === 'partial') { t.le(o.gold, Math.floor(gold * K.lootCapPct) + 0, 'partial pct cap'); t.le(o.gold, K.lootCapGold); }
        if (o.outcome === 'breached') { t.le(o.gold, Math.floor(gold * K.breachPct), 'breach pct cap'); t.le(o.gold, K.breachGold); }
        t.ok(Number.isInteger(o.gold));
      });
    });
  });
  t.eq(res(c, withB(c, { gold: 0 }), { n: 9, roster: { swords: 9 } }).gold, 0, 'an empty stockpile loses nothing');
});

test('tunable: the caps follow the raid* keys (lootCapGold 10 clamps a partial; a raised defence repels)', function (t) {
  var c = setup(), r = { n: 4, roster: { swords: 1, archer: 1 } };
  var a = res(c, withB(c, { gold: 5000 }), r), b = res(c, withB(c, { gold: 5000 }), r, { lootCapGold: 10 });
  t.gt(a.gold, 10); t.le(b.gold, 10);
  t.eq(res(c, withB(c, { gold: 5000 }), r, { tcBase: 500 }).outcome, 'repelled');
});

test('the first two raids can never be breached; no raid ever deletes a building or touches the Town Center; damage stops at the hp floor', function (t) {
  var c = setup(), K = H.ev(c, 'PE_HOME.raidTune()');
  [1, 2, 3, 8].forEach(function (n) {
    [{ swords: 20, knight: 10 }, { swords: 3 }, { archer: 4 }, { swords: 1, archer: 1 }].forEach(function (roster) {
      var d = withB(c, { gold: 900 }), o = res(c, d, { n: n, roster: roster });
      if (n <= 2) t.ne(o.outcome, 'breached', 'raid ' + n);
      t.deep(o.destroyed, [], 'nothing is deleted');
      o.dmg.forEach(function (x) {
        var b = d.buildings.filter(function (q) { return q.id === x.id; })[0];
        t.ok(b && b.type !== 'tc' && b.type !== 'stonewall' && b.type !== 'tower', 'only economy buildings are hit, never the Town Center or the defences');
        t.lt(x.hp, b.hp); t.ge(x.hp, b.maxhp * K.hpFloor - 1e-9, 'never below the floor');
      });
    });
  });
  var worst = res(c, withB(c, { gold: 900 }), { n: 9, roster: { swords: 40, knight: 20 } }); t.eq(worst.outcome, 'breached'); t.le(worst.dmg.length, 5);
});

test('damage goes to the OUTLYING buildings first (farthest from the Town Center), buildings already at the floor are skipped', function (t) {
  var c = setup(), d = withB(c, { gold: 500 }), o = res(c, d, { n: 5, roster: { swords: 3 } });
  t.eq(o.dmg[0].id, 111, 'the farthest one (d = 17)'); t.eq(o.dmg[1].id, 110);
  d.buildings.forEach(function (b) { if (b.id >= 108) b.hp = b.maxhp * 0.2; });
  var o2 = res(c, d, { n: 5, roster: { swords: 3 } }); o2.dmg.forEach(function (x) { t.lt(x.id, 108); });
});

test('a village without defences still gets a SMALL raid answer: the baseline is the Town Center, half of it when none stands; defence value adds up', function (t) {
  var c = setup(), v = function (d) { c.__d = d; return H.ev(c, 'PE_HOME.raidDefenceValue(__d)'); }, K = H.ev(c, 'PE_HOME.raidTune()');
  t.eq(v(village()), K.tcBase); t.eq(v(village({ tc: 0 })), K.tcBase / 2);
  t.near(v(village({ walls: 10, gates: 2, towers: 1, garrison: 3, soldiers: { swords: 2 } })), K.tcBase + Math.min(K.wallCap, 10 * K.wallV + 2 * K.gateV) + K.towerV + 3 * K.garrisonV + 2 * Math.sqrt(95 * 9), 1e-9);
  t.eq(v(village({ walls: 1000 })), K.tcBase + K.wallCap, 'walls are capped');
});
H.run();
