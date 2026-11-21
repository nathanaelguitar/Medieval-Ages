/* overworld.js: the world economy (ECON): gold deposits, purses, mercenary camps and their prices, the discovery purse, the treasury rules.
   The real overworld.js runs its real prepare() on the baked world against a fake DOM (canvases are no-ops); econ.init(civ) builds the places. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

async function world(civ) {
  var c = H.makeContext({ map: 56 });
  c.MAWorld = H.umd('world_decode.js'); c.MA_WORLD = H.inlineWorld();
  H.load(c, 'overworld.js');
  await H.ev(c, 'PE_OW.whenReady()');
  t0ok(H.ev(c, 'PE_OW.econ.init(' + JSON.stringify(civ || 'sco') + ', true)'));
  return { c: c, E: H.ev(c, 'PE_OW.econ'), W: H.ev(c, 'PE_OW.world()') };
}
function t0ok(v) { if (!v) throw new Error('econ.init failed'); }
var CACHE = null, CACHE2 = null;
async function shared() { return CACHE || (CACHE = await world('sco')); }
/* a second page (the "fresh page" of the determinism test), then reused by the tests that move the army and the treasury */
async function second() { if (!CACHE2) CACHE2 = await world('sco'); var E = CACHE2.E; E.tune.touchR = 1.1; E.tune.now = null; return CACHE2; }
function sig(E) { return E.places().map(function (p) { return p.id + ':' + p.amt + ':' + p.kind; }).join('|'); }
function r5(v) { return Math.max(5, Math.round(v / 5) * 5); }

test('init for every civ: the start treasury and roster come from the tuning table; home is the civ\'s start town', async function (t) {
  var s = await shared(), E = s.E;
  t.eq(E.gold(), E.tune.startGold); t.deep(E.roster(), { vill: 5 }); t.eq(E.homeId('sco'), 'sc-stirling'); t.eq(E.homeId('xx'), null);
  var h = E.home(), n = s.W.nodes.filter(function (q) { return q.id === 'sc-stirling'; })[0]; t.deep(h, { x: n.x + 0.5, y: n.y + 0.5 });
  t.eq(E.init('nope', true), false, 'unknown civ refused');
  ['eng', 'fra', 'spa'].forEach(function (cv) { t.eq(E.init(cv, true), true); t.eq(E.civ(), cv); t.eq(E.homeId(cv), E.tune && { eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos' }[cv]); });
  E.init('sco', true);
});

test('placement is deterministic: identical after a rebuild and in a fresh page', async function (t) {
  var s = await shared(), a = sig(s.E); s.E.rebuild(); t.eq(sig(s.E), a); t.gt(a.length, 1000);
  var s2 = await second(); t.eq(sig(s2.E), a, 'fresh instance');
  s.E.init('fra', true); t.ne(sig(s.E), a, 'another home changes purses (distance)'); s.E.init('sco', true); t.eq(sig(s.E), a, 'and back');
});

test('gold deposits: on walkable cells, one per cell, total within 6% of the tuning table\'s expectation, every block gets floor(e) or ceil(e)', async function (t) {
  var s = await shared(), E = s.E, w = s.W, T = E.tune, g = E.places('gold'), cells = new Set(), bad = [];
  g.forEach(function (p) { if (cells.has(p.i)) bad.push('dup ' + p.id); cells.add(p.i); if (!(w.nav[p.i] & 1)) bad.push('not walkable ' + p.id); if (p.x !== (p.i % w.W) + 0.5) bad.push('centre ' + p.id); });
  t.none(bad, 'deposit cells'); var exp = E.expected(); t.lt(Math.abs(g.length - exp) / exp, 0.06, 'count ' + g.length + ' vs expected ' + exp.toFixed(0));
  /* per block: recompute e from the table (walkable cells x goldPer100 x region multiplier x density by distance of the block centre) */
  var B = T.block, nbx = Math.ceil(w.W / B), nby = Math.ceil(w.H / B), byBlock = {}, blockBad = [];
  g.forEach(function (p) { var k = Math.floor((p.x - 0.5) / B) + ',' + Math.floor((p.y - 0.5) / B); byBlock[k] = (byBlock[k] || 0) + 1; });
  for (var by = 0; by < nby; by++) for (var bx = 0; bx < nbx; bx++) {
    var e = 0, nc = 0;
    for (var y = by * B; y < Math.min(w.H, by * B + B); y++) for (var x = bx * B; x < Math.min(w.W, bx * B + B); x++) { var i = y * w.W + x; if (!(w.nav[i] & 1)) continue; nc++; var r = T.goldPer100[w.terrain[i]]; if (r) e += r / 100 * (T.regionMul[w.region[i]] || 1); }
    e *= E.densMul(E.distHome(bx * B + B / 2, by * B + B / 2));
    var n = byBlock[bx + ',' + by] || 0, lo = Math.floor(e), hi = Math.min(nc, Math.floor(e) + 1);
    if (n < Math.min(lo, nc) || n > hi) blockBad.push(bx + ',' + by + ' n=' + n + ' e=' + e.toFixed(2));
  }
  t.none(blockBad, 'blocks off their expectation');
});

test('purses: multiples of 5 (at least 5), within the jitter of purse[terrain] x richMul(distance)', async function (t) {
  var s = await shared(), E = s.E, T = E.tune, bad = [];
  E.places('gold').forEach(function (p) {
    var base = (T.purse[p.t] || 60) * E.richMul(p.d), lo = r5(base * (1 - T.jitter)) - 5, hi = r5(base * (1 + T.jitter)) + 5;
    if (p.amt % 5 || p.amt < 5 || p.amt < lo || p.amt > hi) bad.push(p.id + ' ' + p.amt + ' [' + lo + ',' + hi + ']');
    if (Math.abs(p.d - E.distHome(p.x, p.y)) > 1e-9) bad.push('distance ' + p.id);
  });
  t.none(bad, 'purses');
});

test('richer further out: richMul and densMul never decrease with distance, flat past farD, remote multiplier past remoteD', async function (t) {
  var s = await shared(), E = s.E, T = E.tune, pr = 0, pd = 0, bad = [];
  for (var d = 0; d <= 900; d += 2.5) { var r = E.richMul(d), m = E.densMul(d); if (r < pr - 1e-12 || m < pd - 1e-12) bad.push(d); pr = r; pd = m; }
  t.none(bad, 'decreasing multipliers');
  t.eq(E.richMul(0), 1); t.eq(E.densMul(0), 1); t.eq(E.densMul(T.farD), T.farMul); t.eq(E.densMul(T.farD * 3), T.farMul, 'flat past farD');
  t.eq(E.richMul(T.farD), T.purseFar); t.eq(E.richMul(T.remoteD), T.purseFar, 'remote multiplier only PAST remoteD'); t.near(E.richMul(T.remoteD + 0.01), T.purseFar * T.remoteMul, 1e-9);
  /* the measured rings agree: mean purse per terrain class rises ring by ring */
  var rings = [0, 0, 0, 0, 0], n = [0, 0, 0, 0, 0];
  E.places('gold').forEach(function (p) { var k = p.d < 60 ? 0 : p.d < 140 ? 1 : p.d < 230 ? 2 : p.d < 320 ? 3 : 4; rings[k] += p.amt / (T.purse[p.t] || 60); n[k]++; });
  var avg = rings.map(function (v, i) { return v / Math.max(1, n[i]); });
  t.gt(avg[1], avg[0]); t.gt(avg[2], avg[1]); t.ge(avg[3], avg[2] * 0.95); t.gt(avg[4], avg[3] * 1.3, 'the remote ring is richest');
});

test('mercenary camps: on walkable land, never two within 3 cells, in every region with settlements, plus one near home', async function (t) {
  var s = await shared(), E = s.E, w = s.W, m = E.places('merc'), bad = [], regs = new Set();
  m.forEach(function (p) { regs.add(p.k); if (!(w.nav[p.i] & 1)) bad.push(p.id); });
  for (var i = 0; i < m.length; i++) for (var j = i + 1; j < m.length; j++) if (Math.hypot(m[i].x - m[j].x, m[i].y - m[j].y) < 3) bad.push(m[i].id + '/' + m[j].id);
  t.none(bad, 'camp placement'); t.ge(regs.size, 10); t.ge(m.length, regs.size * 2);
  var h = E.home(); t.le(Math.min.apply(null, m.map(function (p) { return Math.hypot(p.x - h.x, p.y - h.y); })), E.tune.campMax + 1.5, 'a camp within reach of home');
});

test('merc prices: squad x DEFS cost in gold terms x markup, rounded to 5 (swords 320, archer 320, pike 225, hob 255, knight 735)', async function (t) {
  var s = await shared(), E = s.E;
  t.eq(E.unitCost('swords'), (60 * 0.5 + 20) * 1.6); t.eq(E.squadOf('swords').price, 320); t.eq(E.squadOf('archer').price, 320);
  t.eq(E.squadOf('pike').price, 225, '224 rounds to 225'); t.eq(E.squadOf('hob').price, 255, '256 rounds to 255'); t.eq(E.squadOf('knight').price, 735, '736 rounds to 735');
  t.eq(E.squadOf('nosuchunit').price, r5(50 * 1.6 * 4), 'unknown unit: the 50 gold fallback');
  var bad = [];
  E.places('merc').forEach(function (p) {
    var o = E.offersFor(p), tier = p.d >= E.tune.tierD[1] ? 2 : p.d >= E.tune.tierD[0] ? 1 : 0, pool = E.tune.pool[tier];
    if (o.length !== E.tune.offers) bad.push(p.id + ' offers ' + o.length);
    if (new Set(o.map(function (q) { return q.type; })).size !== o.length) bad.push(p.id + ' duplicate offer');
    o.forEach(function (q) { if (pool.indexOf(q.type) < 0 || q.n !== 4 || q.price % 5 || q.price !== r5(E.unitCost(q.type) * 4)) bad.push(p.id + ' ' + q.type + ' ' + q.price); });
    if (JSON.stringify(E.offersFor(p)) !== JSON.stringify(o)) bad.push(p.id + ' not deterministic');
  });
  t.none(bad, 'offers');
});

test('the discovery purse is paid once: walking onto a new region pays r5(purse[rank] x richMul) per settlement found, never again', async function (t) {
  var s = await second(), E = s.E, w = s.W, c = s.c;
  E.tune.touchR = -1;                                                                 /* no deposit pickups: only the purses move the gold */
  var a = E.army(), disc0 = new Set(H.ev(c, 'PE_OW.state().discovered'));
  var tgt = w.nodes.filter(function (n) { return !disc0.has(n.id) && w.isWalk(n.x, n.y) && Math.hypot(n.x - a.x, n.y - a.y) > 40 && Math.hypot(n.x - a.x, n.y - a.y) < 120; })[0];
  t.ok(tgt, 'an undiscovered town to walk to');
  var g0 = E.gold(); t.eq(E.warp(tgt.x + 0.5, tgt.y + 0.5), true);
  var found = H.ev(c, 'PE_OW.state().discovered').filter(function (id) { return !disc0.has(id); }), exp = 0;
  found.forEach(function (id) { var n = w.nodes.filter(function (q) { return q.id === id; })[0]; exp += r5(E.tune.discoverPurse[n.t] * E.richMul(E.distHome(n.x + 0.5, n.y + 0.5))); });
  t.gt(found.length, 0); t.eq(E.gold() - g0, exp, 'purses of the towns found');
  var g1 = E.gold(); E.warp(tgt.x + 0.5, tgt.y + 0.5); E.warp(tgt.x + 0.7, tgt.y + 0.4); t.eq(E.gold(), g1, 'standing there again pays nothing');
  t.eq(E.warp(-5, -5), false, 'off the map: refused'); t.eq(E.gold(), g1);
});

test('a gold deposit pays its amount once, then regrows after regrowMin minutes of clock', async function (t) {
  var s = await second(), E = s.E, w = s.W, now = 1e12;
  E.tune.now = function () { return now; };
  var h = E.home(), p = E.places('gold').filter(function (q) { return Math.hypot(q.x - h.x, q.y - h.y) < 40 && w.isWalk(Math.floor(q.x), Math.floor(q.y)); })[0];
  t.ok(p, 'a deposit near home'); t.eq(E.avail(p), true);
  E.warp(p.x + 2.5 < w.W ? p.x : p.x, p.y);                          /* first visit may also find towns: measure the deposit alone afterwards */
  t.eq(E.avail(p), false, 'collected');
  var g1 = E.gold(); E.warp(p.x, p.y); t.eq(E.gold(), g1, 'empty: nothing more');
  now += (E.tune.regrowMin - 1) * 60000; t.eq(E.avail(p), false, 'not before regrowMin');
  now += 2 * 60000; t.eq(E.avail(p), true, 'regrown');
  var g2 = E.gold(); E.warp(p.x, p.y); t.eq(E.gold() - g2, p.amt, 'pays exactly its amount again');
  E.tune.now = null;
});

test('treasury and roster rules: never negative, integer gold, roster cleaned of junk, hiring refuses what you cannot pay', async function (t) {
  var s = await second(), E = s.E;
  E.setGold(-50); t.eq(E.gold(), 0); E.setGold(12.9); t.eq(E.gold(), 12);
  E.setRoster({ vill: 5.7, swords: -2, archer: 'x', pike: Infinity, knight: 0, hob: 2 }); t.deep(E.roster(), { vill: 5, hob: 2 });
  var h = E.home(), camp = E.places('merc').map(function (p) { return [Math.hypot(p.x - h.x, p.y - h.y), p]; }).sort(function (a, b) { return a[0] - b[0]; })[0][1];
  E.tune.touchR = -1; E.warp(camp.x, camp.y);
  var off = E.offersFor(camp)[0]; E.setGold(off.price - 1);
  var r = E.hire(0, camp.id); t.eq(r.ok, false); t.eq(r.reason, 'gold'); t.eq(E.gold(), off.price - 1, 'unchanged');
  E.setGold(off.price); var r2 = E.hire(0, camp.id); t.eq(r2.ok, true); t.eq(E.gold(), 0, 'exactly spent'); t.eq(E.roster()[off.type], (off.type === 'hob' ? 2 : 0) + 4);
  t.eq(E.hire(9, camp.id).reason, 'nooffer'); t.eq(E.hire(0, 'nope').reason, 'nocamp');
  var far = E.places('merc').filter(function (p) { return Math.hypot(p.x - camp.x, p.y - camp.y) > 20; })[0]; E.setGold(99999); t.eq(E.hire(0, far.id).reason, 'far');
});

H.run();
