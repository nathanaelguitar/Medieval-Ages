/* home.js: the catch-up of the sleeping village (pure arithmetic over the dormant records), the offline share, the caps, the conversion to gold.
   The window is a real PE_WINDOW instance over a synthetic all-plains world; the sleeping village is built by hand in chunk (6, 6) in GLOBAL tiles. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

var KEY = '6,6';
/* in-context builders of dormant objects (global tile coordinates) */
var BUILD = [
  'function zB(type, tx, ty, o){ var d = DEFS[type], b = { kind: "bld", id: uid++, team: 0, type: type, tx: tx, ty: ty, size: d.size, cx: tx + d.size / 2, cy: ty + d.size / 2, gx: tx + d.size / 2, gy: ty + d.size / 2,',
  '  hp: d.hp, maxhp: d.hp, done: true, progress: 1, queue: [], garrison: [], dead: false }; for (var k in (o || {})) b[k] = o[k]; return b; }',
  'function zU(type, x, y, o){ var u = { kind: "unit", id: uid++, team: 0, type: type, x: x, y: y, lx: x, ly: y, dx: x, dy: y, order: { type: "idle" }, dead: false }; for (var k in (o || {})) u[k] = o[k]; return u; }',
  'function zR(kind, tx, ty, amt){ return { kind: kind, tx: tx, ty: ty, gx: tx + 0.5, gy: ty + 0.5, amt: amt, dead: false }; }',
  'function gatherOn(u, r){ u.order = { type: "gather", res: r, kind: r.kind === "bld" ? "farm" : r.kind, ctype: KCT[r.kind] || "f", phase: "go" }; return u; }',
  'function sleep(key, t){ var r = PE_WINDOW.recOf(key); r.t = t; r.resGen = true; r.res = r.res || []; return r; }'
].join('\n');
function setup() {
  var c = H.makeContext({ map: 56 });
  H.load(c, 'cities.js'); H.load(c, 'window.js'); H.load(c, 'home.js');
  c.__w = H.synthWorld(80, 80); c.__o = { G: 224, F: 4, win: 56, cx: 40, cy: 40, ox: 0, oy: 0 };
  H.ev(c, 'PE_WINDOW.open(__w, __o);' + BUILD);
  return c;
}
/* a woodcutter beside a Town Center: TC at 174,175 (centre 175.5,176.5), tree at 180,176 (centre 180.5,176.5): 5 tiles, walk 3.5 */
function woodcutter(c, amt) {
  return H.ev(c, 'var rec = sleep("' + KEY + '", 0), tc = zB("tc", 174, 175), tree = zR("tree", 180, 176, ' + (amt || 1000) + '), u = gatherOn(zU("vill", 179.5, 176.5), tree);' +
    'rec.buildings.push(tc); rec.res.push(tree); rec.units.push(u); ({ tc: tc, tree: tree, u: u, rec: rec })');
}
function rate(c, dist) { var GR = H.ev(c, 'GATHER_RATE'), GC = H.ev(c, 'GATHER_CARRY'), spd = H.ev(c, 'DEFS.vill.spd'), dd = Math.max(0, dist - 1.5); return GC / (GC / GR + 2 * dd / spd); }

test('the engine constants the catch-up uses come from index.html (GATHER_RATE 1.1, GATHER_CARRY 10, villager speed 2.4, market sell 85 / 85 / 111)', function (t) {
  var c = setup();
  t.eq(H.ev(c, 'GATHER_RATE'), 1.1); t.eq(H.ev(c, 'GATHER_CARRY'), 10); t.eq(H.ev(c, 'DEFS.vill.spd'), 2.4);
  t.eq(H.ev(c, 'mktSell("w")'), 85); t.eq(H.ev(c, 'mktSell("f")'), 85); t.eq(H.ev(c, 'mktSell("s")'), 111);
  t.deep(H.ev(c, 'PE_HOME.K'), { ghost: true, ghostZoom: 0.3, capGameS: 1800, offlineScale: 0.2, offlineCapS: 21600, march: 1, toastMin: 6, minAwayS: 2, nodeR: 14, homeR: 70 });
});

test('one gatherer: gain = rate x seconds with rate = carry / (carry / GATHER_RATE + 2 x walk / speed); all of it becomes gold at the market sell price', function (t) {
  var c = setup(); woodcutter(c); var g0 = H.ev(c, 'res[0].g'), rep = H.ev(c, 'PE_HOME.catchUp(100)');
  var exp = rate(c, 5) * 100;
  t.near(rep.raw.w, exp, 1e-9, 'wood'); t.eq(rep.raw.f, 0); t.eq(rep.raw.g, 0); t.eq(rep.raw.s, 0);
  t.eq(rep.gold, Math.floor(exp * 85 / 100 + 1e-9), 'gold = floor(wood x 0.85)'); t.deep(rep.gain, { w: 0, f: 0, g: rep.gold, s: 0 });
  t.eq(H.ev(c, 'res[0].g') - g0, rep.gold, 'credited to the home stock'); t.deep(H.ev(c, '[res[0].w, res[0].f, res[0].s]'), [0, 0, 0], 'no raw wood, food or stone');
  t.near(H.ev(c, 'tree.amt'), 1000 - exp, 1e-9, 'the tree lost exactly the wood'); t.eq(rep.secs, 100); t.eq(rep.built, 0); t.eq(rep.trained, 0);
});

test('elapsed time is linear: 2 x 50 s = 100 s; a drop-off right beside the node walks nothing (walk clamps at 0)', function (t) {
  var a = setup(); woodcutter(a); var r1 = H.ev(a, 'PE_HOME.catchUp(50)').raw.w; H.ev(a, 'PE_WINDOW.recOf("' + KEY + '").t = 0'); var r2 = H.ev(a, 'PE_HOME.catchUp(50)').raw.w;
  var b = setup(); woodcutter(b); var r3 = H.ev(b, 'PE_HOME.catchUp(100)').raw.w;
  t.near(r1 + r2, r3, 1e-9);
  var c = setup(); H.ev(c, 'var rec = sleep("' + KEY + '", 0), tc = zB("tc", 174, 175), tree = zR("tree", 176, 176, 1e6); rec.buildings.push(tc); rec.res.push(tree); rec.units.push(gatherOn(zU("vill", 176, 176), tree));');
  t.near(H.ev(c, 'PE_HOME.catchUp(10)').raw.w, 11, 1e-9, '1 tile away: the pure GATHER_RATE (1.1/s)');
});

test('caps: a sleeping chunk is caught up by at most capGameS (1800) game seconds; under minAwayS (2 s) nothing happens', function (t) {
  function run(tm) { var c = setup(); woodcutter(c); H.ev(c, 'time = ' + tm); return H.ev(c, 'PE_HOME.beforeWake(["' + KEY + '"])'); }
  var a = run(1800), b = run(50000), z = run(1.5), d = run(600);
  t.ok(a && b, 'reports'); t.eq(a.secs, 1800); t.eq(b.secs, 1800, 'capped'); t.deep(a.raw, b.raw, 'same gain past the cap');
  t.eq(z, null, 'under 2 s: no catch-up'); t.eq(d.secs, 600);
  var c = setup(); woodcutter(c); H.ev(c, 'time = 300'); H.ev(c, 'PE_HOME.beforeWake(["' + KEY + '"])');
  t.eq(H.ev(c, 'PE_WINDOW.recOf("' + KEY + '").t'), undefined, 'the entering chunk is awake now (no stamp)');
  var e = setup(); woodcutter(e); H.ev(e, 'time = 300'); H.ev(e, 'PE_HOME.beforeWake(["0,0"])');
  t.eq(H.ev(e, 'PE_HOME.last'), null, 'a chunk without the player waking does not trigger the catch-up');
});

test('offline: wall seconds x 0.2, at most 6 h counted (4320 game s); too short = nothing; sleeping chunks carry the offline seconds into their next catch-up', function (t) {
  var c = setup(); woodcutter(c);
  t.eq(H.ev(c, 'PE_HOME.offline(5)'), null, '5 s x 0.2 = 1 s < minAwayS');
  t.eq(H.ev(c, 'PE_HOME.offline(3600)').secs, 720); t.eq(H.ev(c, 'PE_WINDOW.recOf("' + KEY + '").off'), 720);
  var big = H.ev(c, 'PE_HOME.offline(1e9)'); t.eq(big.secs, 4320, 'capped at 6 h x 0.2'); t.eq(big.offline, true);
  t.eq(H.ev(c, 'PE_HOME.offline(-50)'), null, 'negative clock skew: nothing');
  H.ev(c, 'time = 100'); var rep = H.ev(c, 'PE_HOME.beforeWake(["' + KEY + '"])');
  t.eq(rep.secs, 100 + 720 + 4320, 'game sleep + the offline share');
  t.eq(H.ev(c, 'PE_WINDOW.recOf("' + KEY + '").off'), 0, 'offline share consumed');
});

test('depletion: a node gives at most what it holds, then dies and leaves the record; the gatherer moves to the next node in reach, or idles', function (t) {
  var c = setup(); woodcutter(c, 30);
  var rep = H.ev(c, 'PE_HOME.catchUp(500)');
  t.eq(rep.raw.w, 30, 'exactly the 30 wood'); t.eq(H.ev(c, 'tree.amt'), 0); t.eq(H.ev(c, 'tree.dead'), true);
  t.eq(H.ev(c, 'PE_WINDOW.recOf("' + KEY + '").res.length'), 0, 'the dead tree left the record'); t.eq(H.ev(c, 'u.job'), null, 'no other tree: no job'); t.eq(H.ev(c, 'u.order.type'), 'idle');
  var d = setup(); woodcutter(d, 30); H.ev(d, 'var t2 = zR("tree", 182, 178, 1000); PE_WINDOW.recOf("' + KEY + '").res.push(t2)');
  var r2 = H.ev(d, 'PE_HOME.catchUp(500)'); t.gt(r2.raw.w, 30, 'moved on to the second tree'); t.lt(H.ev(d, 't2.amt'), 1000); t.ge(H.ev(d, 't2.amt'), 0);
  var e = setup(); woodcutter(e, 30); H.ev(e, 'var t3 = zR("tree", 179, 196, 1000); PE_WINDOW.recOf("' + KEY + '").res.push(t3)');
  t.eq(H.ev(e, 'PE_HOME.catchUp(500)').raw.w, 30, 'a tree 20 tiles away is beyond the search radius (nodeR x 0.85)');
});

test('never negative: every node and stock stays >= 0 under huge times, many gatherers, empty nodes', function (t) {
  var c = setup();
  H.ev(c, 'var rec = sleep("' + KEY + '", 0); rec.buildings.push(zB("tc", 174, 175)); var nodes = [zR("tree", 180, 176, 7), zR("gold", 178, 172, 3), zR("stone", 171, 178, 0.5), zR("berry", 172, 172, 0)];' +
    'nodes.forEach(function (r) { rec.res.push(r); }); for (var i = 0; i < 12; i++) rec.units.push(gatherOn(zU("vill", 176 + i % 3, 176), nodes[i % 4]));');
  var rep = H.ev(c, 'PE_HOME.catchUp(1e7)');
  ['w', 'f', 'g', 's'].forEach(function (k) { t.ge(rep.raw[k], 0, 'raw ' + k); });
  t.ge(rep.gold, 0); t.eq(rep.raw.w, 7); t.eq(rep.raw.g, 3); t.eq(rep.raw.s, 0.5); t.eq(rep.raw.f, 0);
  t.eq(rep.gold, Math.floor(3 + 7 * 0.85 + 0.5 * 1.11 + 1e-9)); t.eq(H.ev(c, 'nodes.filter(function (r) { return r.amt < 0; }).length'), 0);
  t.ge(H.ev(c, 'res[0].g'), 0);
});

test('market price: the conversion follows mktSell (a dearer market doubles the wood value); stone sells at 111', function (t) {
  var a = setup(); woodcutter(a); var g1 = H.ev(a, 'PE_HOME.catchUp(100)');
  var b = setup(); woodcutter(b); H.ev(b, 'MKT.w = 200'); var g2 = H.ev(b, 'PE_HOME.catchUp(100)');
  t.deep(g1.raw, g2.raw); t.eq(g2.gold, Math.floor(g1.raw.w * 1.7 + 1e-9));
  var c = setup(); H.ev(c, 'var rec = sleep("' + KEY + '", 0); rec.buildings.push(zB("tc", 174, 175)); var st = zR("stone", 176, 176, 100); rec.res.push(st); rec.units.push(gatherOn(zU("vill", 176, 177), st));');
  var r = H.ev(c, 'PE_HOME.catchUp(1000)'); t.eq(r.raw.s, 100); t.eq(r.gold, 111);
});

test('determinism: the same village twice gives the same report; unit order, record insertion order and chunk keys do not matter', function (t) {
  function village(c, rev) {
    H.ev(c, 'var A = sleep("6,6", 0), B = sleep("6,5", 0); A.buildings.push(zB("tc", 174, 175)); B.buildings.push(zB("mill", 172, 150));' +
      'var t1 = zR("tree", 180, 176, 400), t2 = zR("tree", 181, 177, 400), b1 = zR("berry", 175, 152, 300); A.res.push(t1, t2); B.res.push(b1);' +
      'var us = [gatherOn(zU("vill", 179, 176), t1), gatherOn(zU("vill", 180, 177), t1), gatherOn(zU("vill", 181, 178), t2), gatherOn(zU("vill", 175, 151), b1)];' +
      (rev ? 'us.slice().reverse().forEach(function (u) { (u.y < 168 ? B : A).units.push(u); });' : 'us.forEach(function (u) { (u.y < 168 ? B : A).units.push(u); });'));
  }
  var a = setup(); village(a, false); var ra = H.ev(a, 'PE_HOME.catchUp(240)');
  var b = setup(); village(b, false); var rb = H.ev(b, 'PE_HOME.catchUp(240)');
  var c = setup(); village(c, true); var rc = H.ev(c, 'PE_HOME.catchUp(240)');
  t.deep(ra, rb, 'same village, same report'); t.deep(ra, rc, 'reversed unit order, same report');
  t.gt(ra.raw.w, 0); t.gt(ra.raw.f, 0);
  t.eq(H.ev(a, 't1.amt'), H.ev(c, 't1.amt'), 'same depletion');
});

test('builders: progress += dt x builders / build time; hp follows 30% + 70% of progress; finishing counts once', function (t) {
  var c = setup();
  H.ev(c, 'var rec = sleep("' + KEY + '", 0), hs = zB("house", 176, 176, { done: false, progress: 0, hp: 75 }); rec.buildings.push(hs); rec.units.push(zU("vill", 175, 176, { order: { type: "build", b: hs } }));');
  var r1 = H.ev(c, 'PE_HOME.catchUp(4)'); t.near(H.ev(c, 'hs.progress'), 4 / H.ev(c, 'DEFS.house.t'), 1e-12, '1 builder, 4 s'); t.near(H.ev(c, 'hs.hp'), 250 * (0.3 + 0.7 * 0.4), 1e-9); t.eq(r1.built, 0);
  H.ev(c, 'rec.units.push(zU("vill", 175, 177, { order: { type: "build", b: hs } }))');
  H.ev(c, 'PE_HOME.catchUp(2)'); t.near(H.ev(c, 'hs.progress'), 0.8, 1e-12, '2 builders, 2 s, +0.4');
  var r3 = H.ev(c, 'PE_HOME.catchUp(100)'); t.eq(r3.built, 1); t.eq(H.ev(c, 'hs.done'), true); t.eq(H.ev(c, 'hs.progress'), 1); t.eq(H.ev(c, 'hs.hp'), 250);
  var r4 = H.ev(c, 'PE_HOME.catchUp(100)'); t.eq(r4.built, 0, 'nothing left to build: not counted again'); t.eq(r4.gold, 0, 'and nothing earned');
});

test('trainers: a queue completes in order with the seconds it has; a full house waits; the trained villager sleeps beside the building', function (t) {
  var c = setup();
  H.ev(c, 'var rec = sleep("' + KEY + '", 0), tc = zB("tc", 174, 175, { queue: [{ type: "vill", t: 0, total: 12 }, { type: "vill", t: 0, total: 12 }] }); rec.buildings.push(tc);');
  var r = H.ev(c, 'PE_HOME.catchUp(20)');
  t.eq(r.trained, 1); t.eq(H.ev(c, 'tc.queue.length'), 1); t.eq(H.ev(c, 'tc.queue[0].t'), 8, 'the second has 8 of its 12 s');
  t.eq(H.ev(c, 'PE_WINDOW.dormantCounts().units'), 1, 'the new villager sleeps in a record');
  var u = H.ev(c, 'var nu = null; PE_WINDOW.state().dormant.forEach(function (r) { r.units.forEach(function (x) { nu = x; }); }); nu');
  t.le(Math.hypot(u.x - 175.5, u.y - 176.5), 6, 'beside the Town Center'); t.eq(H.ev(c, 'PE_WINDOW.state().T[Math.floor(nu.y) * 224 + Math.floor(nu.x)] < 2'), true, 'on land');
  H.ev(c, 'popCap[0] = 1'); var r2 = H.ev(c, 'PE_HOME.catchUp(100)');
  t.eq(r2 ? r2.trained : 0, 0, 'house full: waits'); t.eq(H.ev(c, 'tc.queue.length'), 1); t.eq(H.ev(c, 'tc.queue[0].t'), 12, 'ready, waiting for room');
  var d = setup(); H.ev(d, 'var rec = sleep("' + KEY + '", 0), tc = zB("tc", 174, 175, { queue: [{ type: "age", t: 0, total: 30 }] }); rec.buildings.push(tc);');
  H.ev(d, 'PE_HOME.catchUp(40)'); t.eq(H.ev(d, 'AGE[0]'), 3, 'an age advance completes'); t.eq(H.ev(d, 'tc.queue.length'), 0);
});

/* F5 (fixed; regression note): time was credited twice. A builder who finishes a drop site (mill, wood yard, mine) mid-interval gathers the time LEFT in step 1 and then the
   FULL interval again in step 3 (189.65 food instead of 89.31); a villager trained after 12 s of 100 s gathered 83.28 wood instead of 73.29. Now each unit has a time budget (home.js `budget`). */
test('F5: a builder who finishes a mill after 11 s of a 100 s catch-up gathers for 89 s, not 189 s', function (t) {
  var c = setup();
  H.ev(c, 'var rec = sleep("' + KEY + '", 0), ml = zB("mill", 176, 176, { done: false, progress: 0 }); rec.buildings.push(ml); var b = zR("berry", 179, 177, 1e6); rec.res.push(b);' +
    'rec.units.push(zU("vill", 175, 176, { order: { type: "build", b: ml } }));');
  var need = H.ev(c, 'DEFS.mill.t'), rep = H.ev(c, 'PE_HOME.catchUp(100)'), d = Math.hypot(179.5 - 177, 177.5 - 177);
  t.eq(rep.built, 1); t.near(rep.raw.f, rate(c, d) * (100 - need), 1e-6, 'food for the time left after building');
});
test('F5: a villager trained after 12 s of a 100 s catch-up gathers for 88 s, not 100 s', function (t) {
  var c = setup();
  H.ev(c, 'var rec = sleep("' + KEY + '", 0), tc = zB("tc", 174, 175, { queue: [{ type: "vill", t: 0, total: 12 }] }); rec.buildings.push(tc); rec.res.push(zR("tree", 180, 176, 1e6));');
  var rep = H.ev(c, 'PE_HOME.catchUp(100)');
  t.eq(rep.trained, 1); t.near(rep.raw.w, rate(c, 5) * 88, 1e-6, 'wood for the 88 s after training (tree 5 tiles from the Town Center)');
});

test('a farm: the farmer takes food from the field, the field depletes and dies', function (t) {
  var c = setup();
  H.ev(c, 'var rec = sleep("' + KEY + '", 0); rec.buildings.push(zB("tc", 174, 175)); var fm = zB("farm", 178, 176, { amt: 40 }); rec.buildings.push(fm); rec.units.push(gatherOn(zU("vill", 178, 176), fm));');
  var rep = H.ev(c, 'PE_HOME.catchUp(1000)');
  t.eq(rep.raw.f, 40); t.eq(H.ev(c, 'fm.amt'), 0); t.eq(H.ev(c, 'PE_WINDOW.recOf("' + KEY + '").buildings.indexOf(fm)'), -1, 'the dead field left the record');
});

test('pack(): a villager\'s job survives a save as plain data (gather: kind, carry type, node position; build: the site)', function (t) {
  var c = setup(); var w = woodcutter(c);
  t.deep(H.ev(c, 'PE_HOME.pack(u)'), { t: 'g', k: 'tree', c: 'w', x: 180.5, y: 176.5 });
  t.deep(H.ev(c, 'PE_HOME.pack(zU("vill", 1, 1, { order: { type: "build", b: zB("house", 9, 9, { done: false, progress: 0 }) } }))'), { t: 'b', x: 9, y: 9 });
  t.eq(H.ev(c, 'PE_HOME.pack(zU("vill", 1, 1))'), undefined, 'idle: no job');
  t.deep(H.ev(c, 'PE_HOME.pack(zU("vill", 1, 1, { job: { t: "g", k: "gold", c: "g", x: 4, y: 5 } }))'), { t: 'g', k: 'gold', c: 'g', x: 4, y: 5 });
});

test('the marching party: leave() takes the long walkers, residents near home stay; originFor() snaps to a chunk inside the map', function (t) {
  var c = setup();
  H.ev(c, 'window.PE_ROAM = { active: true, ready: true, home: { x: 175, y: 176 } }; var rec = sleep("' + KEY + '", 0);' +
    'var far = zU("swords", 100, 100), res = gatherOn(zU("vill", 176, 178), zR("tree", 180, 176, 50)), idle = zU("vill", 177, 177); rec.units.push(far, res, idle);');
  var a = H.ev(c, 'PE_HOME.leave([far, res, idle], { x: 20, y: 20 })');
  t.eq(a.units.length, 2, 'the swordsman and the idle villager march; the woodcutter stays'); t.deep(a.goal, { x: 20, y: 20 });
  t.eq(H.ev(c, 'PE_HOME.leave([res], null)'), null, 'only residents: no party');
  t.deep(H.ev(c, 'PE_HOME.originFor(5, 5)'), [0, 0]); t.deep(H.ev(c, 'PE_HOME.originFor(1e5, 1e5)'), [168, 168]); t.deep(H.ev(c, 'PE_HOME.originFor(100, 100)'), [84, 84]);
});

H.run();

/* Repeat production (owner 2026-11-21): the pure plan and the away catch-up of a repeating trainer (pass 4, after the gatherers) */
test('repeatPlan: whole units by time, stock and pop room; one more banked as progress only when the TIME stopped it; deterministic', function (t) {
  var c = setup(), P = function (o) { return H.ev(c, 'PE_HOME.repeatPlan(' + JSON.stringify(o) + ')'); }, cost = { f: 50 };
  var a = P({ dt: 100, total: 25, cost: cost, have: { f: 1000 }, room: 50 });
  t.eq(a.n, 4); t.eq(a.part, null, 'exact multiple: nothing left over'); t.deep(a.spent, { f: 200 });
  var b = P({ dt: 110, total: 25, cost: cost, have: { f: 1000 }, room: 50 });
  t.eq(b.n, 4); t.near(b.part, 10, 1e-9, '10 s of the fifth is banked'); t.deep(b.spent, { f: 250 }, 'the banked one is paid too (cost at queue time)');
  var f = P({ dt: 500, total: 25, cost: cost, have: { f: 120 }, room: 50 });
  t.eq(f.n, 2, 'food limits it (120 / 50)'); t.eq(f.part, null, 'no food: waits, nothing banked'); t.deep(f.spent, { f: 100 });
  var r = P({ dt: 500, total: 25, cost: cost, have: { f: 9999 }, room: 3 });
  t.eq(r.n, 3, 'pop room limits it'); t.eq(r.part, null); t.deep(r.spent, { f: 150 });
  t.deep(P({ dt: 500, total: 25, cost: cost, have: { f: 9999 }, room: 0 }), { n: 0, part: null, spent: {} }, 'no room: nothing');
  t.eq(P({ dt: 5, total: 25, cost: cost, have: { f: 49 }, room: 9 }).part, null, 'cannot pay for one: nothing');
  t.eq(P({ dt: 5, total: 25, cost: cost, have: { f: 50 }, room: 9 }).part, 5, 'under one unit of time but affordable: it is queued with 5 s done');
  t.eq(P({ dt: 1e9, total: 1, cost: { f: 1 }, have: { f: 1e9 }, room: 1e9 }).n, 100, 'capped at 100 per building');
  t.eq(P({ dt: 1e9, total: 1, cost: { f: 1 }, have: { f: 1e9 }, room: 1e9, max: 7 }).n, 7, 'a lower max is honoured');
  t.deep(P({ dt: 100, total: 25, cost: { w: 10, g: 5 }, have: { w: 25, g: 1000 }, room: 9 }).spent, { w: 20, g: 10 }, 'every cost resource limits it (wood 25 / 10 = 2)');
  t.deep(P({ dt: 110, total: 25, cost: cost, have: { f: 1000 }, room: 50 }), b, 'same input, same plan');
});

test('a repeating Town Center trains by elapsed time within food and pop room while off-screen; Repeat off or no food or no room trains nothing', function (t) {
  function tcSetup(rep, food, cap) {
    var c = setup();
    H.ev(c, 'var rec = sleep("' + KEY + '", 0), tc = zB("tc", 174, 175, { rep: ' + JSON.stringify(rep) + ' }), hs = zB("house", 170, 170), tree = zR("tree", 180, 176, 1e6); rec.buildings.push(tc, hs); rec.res.push(tree);' +
      'res[0].f = ' + food + '; recalcPop(); popCap[0] = ' + cap + ';');
    return c;
  }
  var vt = function (c) { return H.ev(c, 'DEFS.vill.t'); }, cost = function (c) { return H.ev(c, 'DEFS.vill.cost.f'); };
  var c = tcSetup({ vill: 1 }, 5000, 200), n = Math.floor(100 / vt(c)), f0 = H.ev(c, 'res[0].f'), rep = H.ev(c, 'PE_HOME.catchUp(100)');
  t.eq(rep.trained, n, 'floor(100 s / villager time) villagers'); t.eq(H.ev(c, 'PE_WINDOW.dormantCounts().units'), n, 'they sleep in the record');
  var left = 100 - n * vt(c), part = left > 1e-9 ? 1 : 0;
  t.eq(f0 - H.ev(c, 'res[0].f'), cost(c) * (n + part), 'food paid per unit at queue time, including the one in progress');
  t.eq(H.ev(c, 'tc.queue.length'), part, 'the next villager is already in the queue with the leftover seconds');
  t.near(H.ev(c, 'rep0 = (tc.queue[0] || { t: 0 }).t'), part ? left : 0, 1e-9);
  var off = tcSetup({}, 5000, 200); t.eq(H.ev(off, 'PE_HOME.catchUp(100)').trained, 0, 'Repeat off: an idle Town Center trains nothing');
  var broke = tcSetup({ vill: 1 }, cost(c) * 2, 200), rb = H.ev(broke, 'PE_HOME.catchUp(1000)'); t.eq(rb.trained, 2, 'food for two villagers only'); t.eq(H.ev(broke, 'res[0].f'), 0);
  var full = tcSetup({ vill: 1 }, 5000, 3), pop0 = H.ev(full, 'popOf(0)'), rf = H.ev(full, 'PE_HOME.catchUp(1000)');
  t.eq(rf.trained, Math.max(0, 3 - pop0), 'stops at the pop cap');
  var a = tcSetup({ vill: 1 }, 5000, 200), b = tcSetup({ vill: 1 }, 5000, 200);
  t.deep(H.ev(a, 'PE_HOME.catchUp(333)').trained, H.ev(b, 'PE_HOME.catchUp(333)').trained, 'deterministic');
  var cap = tcSetup({ vill: 1 }, 1e9, 1000); t.le(H.ev(cap, 'PE_HOME.catchUp(1800)').trained, 100, 'capped at 100 per building');
});
