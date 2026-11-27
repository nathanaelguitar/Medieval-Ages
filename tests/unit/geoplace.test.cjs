/* Difficulty geography (docs/FORTIFIED_TOWNS.md "Enemy settlement distance by difficulty"; owner 2026-11-27):
   the Hard column now moves the world (one frontier outpost, a closer first camp, sooner tier 2/3/4, a capital-grade
   fortress inside 250 km). Easy and Medium must stay byte for byte the 4d4da766 plan and camp list: the hashes below
   were taken from that commit. Each new read is load-bearing: delete it and one of these assertions fails. */
'use strict';
var H = require('./harness.cjs'), test = H.test, crypto = require('crypto');

var HOMES = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos', hre: 'de-ulm', por: 'pt-evora', ita: 'it-siena' };
var FOLD = { 13: 12, 20: 16 };
function fold(k) { return FOLD[k] || k; }
function sha(s) { return crypto.createHash('sha256').update(s).digest('hex').slice(0, 16); }
function planSig(plan) { return sha(JSON.stringify(plan.map(function (t) { return [t.id, Math.round(t.km * 1e4) / 1e4, t.tier, t.ft, t.gt, t.men, t.own ? 1 : 0]; }))); }
/* the plan and camp signatures of 4d4da766 ("Baseline: copy of the bush tree ..."), the world Easy and Medium must keep */
var BASE_PLAN = {
  'sco/easy': '4905bf2f485de632', 'sco/medium': '4905bf2f485de632',
  'eng/easy': 'c2ed0c25e368b8d9', 'eng/medium': 'ee4c53b92a5fadeb',
  'fra/easy': '0fa0bda7ec289f82', 'fra/medium': '68343687402924d7',
  'spa/easy': 'fbde76825da58cce', 'spa/medium': '556e584e5d29c214',
  'hre/easy': '33d58735370347d4', 'hre/medium': 'd5e6d2c9b80c8953',
  'por/easy': '0fb2a9d4e2f7a38f', 'por/medium': 'b051d834c901b07c',
  'ita/easy': '7210d0f1355b5141', 'ita/medium': '7210d0f1355b5141'
};
var BASE_CAMP = {
  sco: '0e12c5a5b74fb1de', eng: 'dddb925734cce079', fra: '9616feabe8c7470c', spa: '5af55dfd769b6627',
  hre: '1e7d22641b98b5ac', por: 'c1d4d6d6c9e639ec', ita: '6e3f247c942dabb7'
};

async function setup() {
  var c = H.makeContext({ map: 56 });
  H.load(c, 'encounters.js'); H.load(c, 'realm.js'); H.load(c, 'enemyage.js');
  var w = await H.bakedWorld(); c.__w = w;
  c.__home = {}; c.__nodes = {};
  Object.keys(HOMES).forEach(function (civ) {
    var n = w.nodes.filter(function (x) { return x.id === HOMES[civ]; })[0];
    c.__home[civ] = { x: n.x, y: n.y }; c.__nodes[civ] = fold(n.k);
  });
  return c;
}
function camps(c, civ) {
  var h = c.__home[civ], cfg = H.ev(c, 'PE_ENC.tuneDefault()');
  cfg.home = { x: Math.floor(h.x), y: Math.floor(h.y) }; c.__cfg = cfg; c.__hc = h;
  return H.ev(c, 'PE_ENC.placeAll(__w, 1, __cfg)').filter(function (p) { return p.kind === 'bandits'; }).map(function (p) {
    return { id: p.id, x: p.x, y: p.y, tier: p.tier, gentle: !!(p.data && p.data.gentle), km: Math.hypot(p.x - h.x, p.y - h.y) * 4 };
  }).sort(function (a, b) { return a.km - b.km || (a.id < b.id ? -1 : 1); });
}

test('geoPlace is Hard only; density is gone; the fort rows stay on every level', async function (t) {
  var c = await setup(), g = function (l) { c.__l = l; return H.ev(c, 'PE_ENEMY.geo(__l)'); };
  t.eq(H.ev(c, 'PE_ENEMY.geoPlace()'), null, 'Medium by default: no placement row');
  H.ev(c, 'PE_ENEMY.setLevel("easy")'); t.eq(H.ev(c, 'PE_ENEMY.geoPlace()'), null, 'Easy: no placement row');
  H.ev(c, 'PE_ENEMY.setLevel("medium")'); t.eq(H.ev(c, 'PE_ENEMY.geoPlace()'), null, 'Medium: no placement row');
  H.ev(c, 'PE_ENEMY.setLevel("hard")'); var h = H.ev(c, 'PE_ENEMY.geoPlace()');
  t.eq(h.hostileFirstKm, 30); t.eq(h.campFirstKm, 25); t.near(h.tierFactor, 0.4, 1e-9); t.eq(h.capitalKm, 250);
  ['easy', 'medium', 'hard'].forEach(function (lv) { t.eq('density' in g(lv), false, lv + ': density deleted (no settlement generator to honour it)'); });
  t.eq(g('hard').fortFirstKm, 50); t.eq(g('hard').fort3MinKm, 60, 'the two fort rows stay global');
});

test('Easy and Medium: planned towns are the 4d4da766 plan, town for town, for every home', async function (t) {
  var c = await setup();
  Object.keys(HOMES).forEach(function (civ) {
    ['easy', 'medium'].forEach(function (lv) {
      H.ev(c, 'PE_ENEMY.setLevel("' + lv + '")');
      c.__h = c.__home[civ];
      var a = H.ev(c, 'PE_REALM.plan(__w.nodes, __h, ' + c.__nodes[civ] + ')'), b = H.ev(c, 'PE_REALM.plan(__w.nodes, __h, ' + c.__nodes[civ] + ')');
      t.deep(a, b, civ + '/' + lv + ': the same plan twice');
      t.eq(planSig(a), BASE_PLAN[civ + '/' + lv], civ + '/' + lv + ': the baseline plan');
      t.eq(a.filter(function (x) { return x.id.indexOf('op-') === 0; }).length, 0, civ + '/' + lv + ': no frontier outpost');
    });
  });
});

test('Easy and Medium: bandit camps are the 4d4da766 list (positions and tiers), for every home', async function (t) {
  var c = await setup();
  Object.keys(HOMES).forEach(function (civ) {
    var p = camps(c, civ), sig = sha(JSON.stringify(p.map(function (q) { return [q.id, q.x, q.y, q.tier]; })));
    t.eq(sig, BASE_CAMP[civ], civ + ': the baseline camp list');
    t.eq(p[0].id, 'bandits-fc'); t.ge(p[0].km, 40, civ + ': the gentle first camp stays 40-48 km out');
    t.le(p[0].km, 49);
  });
});

test('Hard: one frontier outpost of the nearest hostile realm at hostileFirstKm (PE_REALM.init adds it before the plan and the window)', async function (t) {
  var c = await setup();
  Object.keys(HOMES).forEach(function (civ) {
    H.ev(c, 'PE_ENEMY.setLevel("hard")');
    c.__h = c.__home[civ]; c.__r = c.__nodes[civ];
    var a = H.ev(c, 'PE_REALM.frontierNode(__w, __w.nodes, __h, __r, PE_REALM.tune())'), b = H.ev(c, 'PE_REALM.frontierNode(__w, __w.nodes, __h, __r, PE_REALM.tune())');
    t.ok(a, civ + ': an outpost is found'); t.deep(a, b, civ + ': deterministic');
    t.ok(a.km >= 24 && a.km <= 32, civ + ': at ' + a.km.toFixed(1) + ' km (Hard 30, realmMinKm 18 floor)');
    t.eq(a.id.indexOf('op-'), 0); t.eq(a.km <= 32, true);
    c.__w2 = Object.assign({}, c.__w, { nodes: c.__w.nodes.slice() }); c.__o = { world: c.__w2, civ: civ, home: { x: c.__home[civ].x, y: c.__home[civ].y } };
    H.ev(c, 'PE_REALM.init(__o)'); var towns = H.ev(c, 'PE_REALM.towns()'), op = towns.filter(function (x) { return x.id === a.id; })[0];
    t.ok(op, civ + ': the plan holds the outpost'); t.eq(op.own, false, 'of a hostile realm'); t.eq(op.tier, 1); t.eq(op.name, 'Outpost');
    t.eq(c.__w2.nodes.length, c.__w.nodes.length, 'the shared world.nodes is not mutated');
    t.eq(H.ev(c, 'PE_REALM.extraNodes().length'), 1, 'one outpost stored beside the world for the window');
    t.eq(H.ev(c, 'PE_REALM.extraNodes()[0].id'), a.id); t.eq(op.k, a.k);
    t.eq(towns.filter(function (x) { return !x.own; })[0].id, a.id, civ + ': it is the nearest hostile town');
    t.le(op.km, 32, civ + ': nearer than the baked ' + (civ === 'fra' ? '92' : civ === 'spa' ? '177' : '92-264') + ' km');
    H.ev(c, 'PE_REALM.stop()');
  });
});

test('Hard: the outpost is a window site and the first camp still finds ground beside it, for every home', async function (t) {
  var c = H.makeContext({ map: 56 });
  H.load(c, 'cities.js'); H.load(c, 'encounters.js'); H.load(c, 'realm.js'); H.load(c, 'enemyage.js'); H.load(c, 'window.js');
  var w = await H.bakedWorld(); c.__w = w;
  H.ev(c, 'window.PE_OW = { econ: { tune: { seed: 1, enc: PE_ENC.tuneDefault() }, places: function () { return []; } } };');
  H.load(c, 'roamenc.js');
  var G = Math.ceil((Math.max(w.W, w.H) * 4 + 80) / 28) * 28, F = 4;
  var c0x = w.W / 2 - G / (2 * F), c0y = w.H / 2 - G / (2 * F);
  Object.keys(HOMES).forEach(function (civ) {
    var h = w.nodes.filter(function (n) { return n.id === HOMES[civ]; })[0];
    H.ev(c, 'PE_ENEMY.setLevel("hard")');
    c.__o = { world: w, civ: civ, home: { x: h.x, y: h.y } };
    H.ev(c, 'PE_RENC.init(__o)');                                /* the roam order: the encounters first, then the realm plan */
    H.ev(c, 'PE_REALM.init(__o)');
    var fc = H.ev(c, 'PE_RENC.list("bandits")').filter(function (p) { return p.id === 'bandits-fc'; })[0];
    var op = H.ev(c, 'PE_REALM.extraNodes()[0]');
    t.ok(op, civ + ': the world has its outpost');
    t.ge(Math.max(Math.abs(fc.cx - op.x), Math.abs(fc.cy - op.y)) * F, 10, civ + ': the first camp keeps a camp width of ground from the outpost');
    c.__o2 = { G: G, F: F, win: 56, cx: w.W / 2, cy: w.H / 2, ox: 0, oy: 0, nodes: H.ev(c, 'PE_REALM.extraNodes()') };
    var st = H.ev(c, 'PE_WINDOW.create(__w, __o2)'); c.__st = st;
    var site = st.sites.filter(function (s) { return s.id === op.id; })[0];
    t.ok(site, civ + ': the outpost is a rendered site (window.js o.nodes)');
    t.eq(site.name, 'Outpost', civ + ': the rendered name is translated'); t.eq(site.k, op.k, civ + ': the site keeps the realm');
    var gx = Math.floor((fc.cx - c0x) * F), gy = Math.floor((fc.cy - c0y) * F);
    var spot = H.ev(c, 'PE_WINDOW.encSpot(__st, ' + gx + ', ' + gy + ', 4, 16)');
    t.ok(spot, civ + ': the first camp at ' + (Math.hypot(fc.cx - h.x, fc.cy - h.y) * 4).toFixed(1) + ' km still gets a camp spot (r=4, the roam fallback)');
    t.ok(site.gx >= 0 && site.gy >= 0, civ + ': the outpost site lies inside the global map');
    H.ev(c, 'PE_RENC.stop()'); H.ev(c, 'PE_REALM.stop()');
  });
});

test('Hard: realm towns become tier 2 / 3 / 4 sooner (tierFactor 0.4), and are not changed at Medium', async function (t) {
  var c = await setup();
  H.ev(c, 'PE_ENEMY.setLevel("medium")'); c.__h = c.__home.fra; c.__nodes2 = c.__w.nodes;
  var med = H.ev(c, 'PE_REALM.plan(__nodes2, __h, 5)');
  H.ev(c, 'PE_ENEMY.setLevel("hard")'); var op = H.ev(c, 'PE_REALM.frontierNode(__w, __w.nodes, __h, 5, PE_REALM.tune())');
  c.__nodes2 = c.__w.nodes.concat([Object.assign({}, op, { n: 'Outpost' })]);
  var hard = H.ev(c, 'PE_REALM.plan(__nodes2, __h, 5)');
  var pick = function (p, id) { return p.filter(function (x) { return x.id === id; })[0]; };
  t.eq(pick(med, 'fr-poitiers').tier, 1, 'Poitiers at 92 km is tier 1 on Medium');
  t.eq(pick(hard, 'fr-poitiers').tier, 2, 'Poitiers at 92 km is tier 2 on Hard');
  t.eq(pick(med, 'fr-nantes').tier, 2, 'Nantes at 172 km is tier 2 on Medium');
  t.eq(pick(hard, 'fr-nantes').tier, 3, 'Nantes at 172 km is tier 3 on Hard');
  t.eq(H.ev(c, 'PE_REALM.tierFor(100, "town", PE_REALM.tune({ realmTierKm: 60 }))'), 2, 'the scaled threshold: tier 2 from 78 km');
});

test('Hard: the first camp moves to campFirstKm (25) and camps are tier 2 sooner; Medium keeps 40-48 km and 280+ km', async function (t) {
  var c = await setup();
  Object.keys(HOMES).forEach(function (civ) {
    var med = camps(c, civ), h = c.__home[civ], cfg = H.ev(c, 'PE_ENC.tuneDefault()');
    cfg.home = { x: Math.floor(h.x), y: Math.floor(h.y) }; cfg.firstContactKm = 25; cfg.tierFactor = 0.4; c.__cfg = cfg;
    var hard = H.ev(c, 'PE_ENC.placeAll(__w, 1, __cfg)').filter(function (p) { return p.kind === 'bandits'; }).map(function (p) {
      return { id: p.id, x: p.x, y: p.y, tier: p.tier, gentle: !!(p.data && p.data.gentle), km: Math.hypot(p.x - h.x, p.y - h.y) * 4 };
    }).sort(function (a, b) { return a.km - b.km || (a.id < b.id ? -1 : 1); });
    t.eq(hard[0].id, 'bandits-fc'); t.ok(hard[0].gentle, civ + ': still the gentle first camp');
    t.ge(hard[0].km, 23); t.le(hard[0].km, 27, civ + ': Hard first camp at ' + hard[0].km.toFixed(1) + ' km');
    t.gt(med[0].km - hard[0].km, 10, civ + ': measurably nearer than Medium (' + med[0].km.toFixed(1) + ' km)');
    var m2 = med.filter(function (q) { return q.tier >= 2; })[0], h2 = hard.filter(function (q) { return q.tier >= 2; })[0];
    t.gt(m2.km, 250, civ + ': Medium tier 2 from ' + m2.km.toFixed(0) + ' km'); t.lt(h2.km, 200, civ + ': Hard tier 2 from ' + h2.km.toFixed(0) + ' km');
    t.gt(m2.km - h2.km, 80, civ + ': tiers 2-4 arrive much sooner');
  });
});

test('the roam world passes the Hard row to PE_ENC.placeAll (PE_RENC.init): first camp closer, tiers sooner, Medium untouched', async function (t) {
  var c = H.makeContext({ map: 56 });
  H.load(c, 'encounters.js'); H.load(c, 'realm.js'); H.load(c, 'enemyage.js');
  H.ev(c, 'window.PE_OW = { econ: { tune: { seed: 1, enc: PE_ENC.tuneDefault() }, places: function () { return []; } } }; window.PE_WINDOW = {};');
  H.load(c, 'roamenc.js');
  var w = await H.bakedWorld(); c.__w = w;
  var h = w.nodes.filter(function (n) { return n.id === 'fr-tours'; })[0], home = { x: h.x, y: h.y };
  c.__o = { world: w, civ: 'fra', home: home };
  function list(lv) {
    H.ev(c, 'PE_ENEMY.setLevel("' + lv + '")'); H.ev(c, 'PE_RENC.init(__o)');
    var out = H.ev(c, 'PE_RENC.list("bandits")').map(function (p) {
      return { id: p.id, tier: p.tier, km: Math.hypot(p.cx - home.x - 0.5, p.cy - home.y - 0.5) * 4 };
    }).sort(function (a, b) { return a.km - b.km || (a.id < b.id ? -1 : 1); });
    H.ev(c, 'PE_RENC.stop()'); return out;
  }
  var med = list('medium'), hard = list('hard');
  t.eq(med[0].id, 'bandits-fc'); t.ge(med[0].km, 40); t.le(med[0].km, 49, 'Medium first camp ' + med[0].km.toFixed(1) + ' km');
  t.eq(hard[0].id, 'bandits-fc'); t.le(hard[0].km, 27, 'Hard first camp ' + hard[0].km.toFixed(1) + ' km');
  t.gt(med[0].km - hard[0].km, 10, 'the roam world places it measurably nearer');
  var m2 = med.filter(function (p) { return p.tier >= 2; })[0], h2 = hard.filter(function (p) { return p.tier >= 2; })[0];
  t.gt(m2.km, 250); t.lt(h2.km, 200, 'Hard tier 2 from ' + h2.km.toFixed(0) + ' km');
  t.eq(med.filter(function (p) { return p.id === 'bandits-fc'; }).length, 1);
  t.eq(hard.filter(function (p) { return p.id === 'bandits-fc'; }).length, 1);
});

test('Hard: a capital-grade fortress inside capitalKm (250), never under the level-3 floor; Medium keeps fort 3', async function (t) {
  var c = await setup();
  var cases = [['eng', 'wl-swansea', 3, 4], ['fra', 'fr-nantes', 3, 4], ['spa', 'es-pamplona', 3, 4]];
  cases.forEach(function (q) {
    c.__h = c.__home[q[0]];
    H.ev(c, 'PE_ENEMY.setLevel("medium")'); var med = H.ev(c, 'PE_REALM.plan(__w.nodes, __h, ' + c.__nodes[q[0]] + ')');
    H.ev(c, 'PE_ENEMY.setLevel("hard")'); var hard = H.ev(c, 'PE_REALM.plan(__w.nodes, __h, ' + c.__nodes[q[0]] + ')');
    var m = med.filter(function (x) { return x.id === q[1]; })[0], h = hard.filter(function (x) { return x.id === q[1]; })[0];
    t.eq(m.rank, 'capital'); t.eq(m.ft, q[2], q[0] + ': ' + q[1] + ' is fort 3 on Medium'); t.eq(h.ft, q[3], q[0] + ': fort 4 on Hard');
    t.ok(med.filter(function (x) { return x.ft === 4 && x.km <= 250; }).length === 0, q[0] + ': no fort 4 inside 250 km on Medium');
    t.ok(hard.filter(function (x) { return x.ft >= 3 && x.km < 60; }).length === 0, q[0] + ': no fort 3 closer than fort3MinKm 60');
  });
});

H.run();
