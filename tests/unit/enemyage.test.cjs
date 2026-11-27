/* enemy armies scale with the player's age (docs/ENEMY_REALMS.md "Age scaling"; ios/WebGame/enemyage.js): the pure roster composition by age x tier x civ, the lag (0), the geography row,
   the stat layer numbers, the garrison / raid budgets, the remote-config kill switch (enemy_age_scale 0 = the old Feudal tables, enemy_strength_mul), and the hooks that wrap
   PE_ENC.banditForce / PE_REALM.garrisonSize. The live spawns and the balance are covered in the browser (tests/test_enemy_age.py). */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function setup(age, stub) {
  var c = H.makeContext({ map: 56 });
  H.ev(c, H.fromIndex(['DEFS', 'AGE']));
  H.load(c, 'encounters.js'); H.load(c, 'realm.js');
  H.ev(c, 'window.PE_IMP = { on: function () { return true; }, T: { berserker: { 3: { pct: 10, atk: 1 }, 4: { pct: 20, atk: 2 } } }, grant: function () { return 0; }, ungrant: function () { return 0; } }; window.PE_ROAM = { active: true }; window.DIR_UNIT = { ram: 1, mangonel: 1, arquebusier: 1 };');
  H.load(c, 'enemyage.js');
  H.ev(c, 'AGE[0] = ' + (age || 2));
  return c;
}
function F(c, tier, civ) { H.ev(c, 'window.__a = PE_ENC.__enemyAge'); return H.ev(c, 'PE_ENC.banditForce(' + tier + ', ' + JSON.stringify(civ || null) + ')'); }
function base(c, tier, civ) { return H.ev(c, 'PE_ENC.__enemyAge(' + tier + ', ' + JSON.stringify(civ || null) + ')'); }
function men(r) { return Object.keys(r).reduce(function (n, k) { return n + r[k]; }, 0); }

test('Feudal: the wrapper returns exactly the old table for every tier and civ', function (t) {
  var c = setup(2);
  ['default', 'eng', 'sco', 'fra', 'ita', 'spa', 'por', 'hre', null].forEach(function (civ) { for (var tier = 1; tier <= 4; tier++) t.deep(F(c, tier, civ), base(c, tier, civ), civ + ' t' + tier); });
});

test('Castle: tier 3-4 camps gain knights and mounted archers; a tier-1 camp fights at the full age too (lag 0); counts only grow', function (t) {
  var c = setup(3), f3 = F(c, 3, 'fra'), b3 = base(c, 3, 'fra');
  t.gt(f3.knight, b3.knight); t.gt(f3.mxbow, b3.mxbow); t.gt(men(f3), men(b3));
  t.deep(F(c, 1, 'fra'), H.ev(c, 'PE_ENEMY.compose(PE_ENC.__enemyAge(1, "fra"), 1, "fra", 3)'), 'a tier-1 camp uses the full age (lag 0)');
  t.gt(men(F(c, 1, 'fra')), men(base(c, 1, 'fra')));
  var f2 = F(c, 2, 'default'); t.gt(f2.pike, base(c, 2, 'default').pike); t.eq(f2.knight, 1, 'one knight at tier 2 in the Castle Age (default)');
  t.gt(F(c, 3, 'eng').mlong, base(c, 3, 'eng').mlong, 'England: longbow riders');
  t.gt(F(c, 3, 'spa').jn, base(c, 3, 'spa').jn, 'Spain: jinetes');
  for (var tier = 1; tier <= 4; tier++) { var a = F(c, tier, 'default'), b = base(c, tier, 'default'); Object.keys(b).forEach(function (k) { t.ge(a[k] || 0, b[k]); }); }
});

test('Imperial: halberd / plate men-at-arms / chevalier lines grow, arquebusiers only for spa / por / hre / ita, the tier-1 camp is Imperial', function (t) {
  var c = setup(4), f = F(c, 4, 'spa'), b = base(c, 4, 'spa');
  t.gt(f.arquebusier, 0); t.lt(f.archer, b.archer); t.gt(f.knight, b.knight); t.gt(f.swords, b.swords); t.gt(f.pike, b.pike);
  ['fra', 'eng', 'sco', 'default'].forEach(function (civ) { t.eq(F(c, 4, civ).arquebusier, undefined, civ + ' has no arquebusiers'); });
  ['por', 'hre', 'ita'].forEach(function (civ) { t.gt(F(c, 4, civ).arquebusier, 0, civ); });
  t.deep(F(c, 1, 'eng'), H.ev(c, 'PE_ENEMY.compose(PE_ENC.__enemyAge(1, "eng"), 1, "eng", 4)'), 'tier 1 at the Imperial Age = the Imperial roster');
  t.gt(men(F(c, 4, 'fra')), men(F(setup(3), 4, 'fra')), 'Imperial T4 is bigger than Castle T4');
  t.gt(men(F(setup(3), 4, 'fra')), men(base(c, 4, 'fra')));
});

test('the sets exist: no roster ever names a unit the game does not know (every type is in DEFS)', function (t) {
  [2, 3, 4].forEach(function (age) {
    var c = setup(age);
    ['default', 'eng', 'sco', 'fra', 'ita', 'spa', 'por', 'hre'].forEach(function (civ) { for (var tier = 1; tier <= 4; tier++) Object.keys(F(c, tier, civ)).forEach(function (ty) { if (ty === 'arquebusier') return; t.ok(H.ev(c, '!!DEFS.' + ty), ty); }); });
  });
});

test('without the arquebusier set loaded the guns are crossbowmen (no fallback figure): the count is kept', function (t) {
  var c = setup(4); H.ev(c, 'delete DIR_UNIT.arquebusier');
  var f = F(c, 4, 'spa'); t.eq(f.arquebusier, undefined); t.eq(men(f), men(H.ev(c, 'PE_ENEMY.compose(PE_ENC.__enemyAge(4, "spa"), 4, "spa", 4)')));
});

test('remote config: enemy_age_scale 0 = the old tables, sizes and budgets; enemy_strength_mul scales counts, garrisons and the raid budget', function (t) {
  var c = setup(4); H.ev(c, 'PE_ENEMY.over.scale = 0');
  for (var tier = 1; tier <= 4; tier++) t.deep(F(c, tier, 'fra'), base(c, tier, 'fra'));
  t.eq(H.ev(c, 'PE_ENEMY.age()'), 2); t.eq(H.ev(c, 'PE_ENEMY.hp("knight")'), 0); t.eq(H.ev(c, 'PE_ENEMY.atk("knight")'), 0); t.eq(H.ev(c, 'PE_ENEMY.raidMaxStrength(4, 1.25)'), 1.25);
  t.eq(H.ev(c, 'PE_REALM.garrisonSize("town", 3)'), H.ev(c, 'PE_REALM.__enemyAge("town", 3)'));
  t.eq(H.ev(c, 'PE_ENEMY.powerMul(4)'), 1);
  H.ev(c, 'PE_ENEMY.over.scale = 1; PE_ENEMY.over.mul = 0.5');
  t.lt(men(F(c, 4, 'fra')), men(H.ev(c, 'PE_ENEMY.compose(PE_ENC.__enemyAge(4, "fra"), 4, "fra", 4)')));
  H.ev(c, 'PE_ENEMY.over.mul = 1');
  t.near(H.ev(c, 'PE_ENEMY.raidMaxStrength(3, 1.25)'), 1.375, 1e-9); t.near(H.ev(c, 'PE_ENEMY.raidMaxStrength(4, 1.25)'), 1.5, 1e-9); t.eq(H.ev(c, 'PE_ENEMY.raidMaxStrength(2, 1.25)'), 1.25);
});

test('the gentle first-contact camp is never touched', function (t) {
  var c = setup(4); t.deep(H.ev(c, 'PE_ENC.banditForce(1, null, true)'), { swords: 2, archer: 1 });
});

test('stat layer: +10% HP +1 attack in the Castle Age, +20% +2 in the Imperial (the Berserker numbers) for the lines without an age row; knights / pikes take the real upgrades at IV; swords / archers / light cavalry get theirs from the age rows (AGE[1]); villagers / monks / berserkers are left alone', function (t) {
  var c = setup(3), hp = function (ty) { return H.ev(c, 'PE_ENEMY.hp("' + ty + '")'); }, at = function (ty) { return H.ev(c, 'PE_ENEMY.atk("' + ty + '")'); };
  t.eq(hp('knight'), 18); t.eq(at('knight'), 1); t.eq(hp('pike'), 8); t.eq(hp('mhc'), 8); t.eq(hp('vaxe') >= 0, true);
  ['swords', 'archer', 'hob', 'mxbow', 'mlong', 'jn'].forEach(function (ty) { t.eq(hp(ty), 0, ty + ' = the age rows'); t.eq(at(ty), 0); });
  t.eq(hp('vill'), 0); t.eq(hp('monk'), 0); t.eq(at('berserker'), 0); t.eq(hp('berserker'), 0);
  H.ev(c, 'AGE[0] = 4');
  t.eq(hp('mhc'), 15); t.eq(at('mhc'), 2);
  ['knight', 'pike'].forEach(function (ty) { t.eq(hp(ty), 0, ty + ' = the real upgrade'); t.eq(at(ty), 0); });
  t.eq(H.ev(c, 'PE_ENEMY.ups().join()'), 'cavalier,halberdier,plate,arbalester');
  t.eq(H.ev(c, 'PE_ENEMY.hpAt("knight", 3) - PE_ENEMY.hpAt("knight", 4)'), 18);
});

test('towns, raids and camps use the full age (PE_ENEMY.K.lag 0); a tier-1 hamlet keeps its one-age lag (K.hamletLag 1)', function (t) {
  var c = setup(3), ro = function (rank, tier, civ) { return H.ev(c, 'PE_REALM.garrisonRoster("' + rank + '", ' + tier + ', "' + civ + '")'); };
  t.eq(H.ev(c, 'PE_ENEMY.K.lag'), 0, 'the owner rule: no backwater lag');
  t.eq(H.ev(c, 'PE_ENEMY.K.hamletLag'), 1, 'a hamlet stays a backwater');
  t.eq(ro('hamlet', 1, 'fra').knight, undefined, 'hamlet'); t.eq(ro('village', 1, 'fra').knight > 0, true, 'village'); t.eq(ro('town', 1, 'fra').knight > 0, true, 'town');
  t.eq(F(c, 1, 'fra').knight > 0, true, 'a tier-1 camp');
  t.gt(men(H.ev(c, 'PE_ENC.banditForce(1, "fra")')), men(base(c, 1, 'fra')), 'the wrapper is the aged roster (lag 0)');
  var r = H.ev(c, 'PE_ENEMY.forRaid(1, "fra")'); t.eq(r.knight > 0, true, 'a raid is the full age, even from a tier-1 camp'); t.gt(men(r), men(base(c, 1, 'fra')));
  t.eq(H.ev(c, 'PE_ENEMY.raidTier(1, 3, 3)'), 2); t.eq(H.ev(c, 'PE_ENEMY.raidTier(1, 3, 2)'), 1, 'the first two raids keep their size'); t.eq(H.ev(c, 'PE_ENEMY.raidTier(1, 4, 5)'), 3); t.eq(H.ev(c, 'PE_ENEMY.raidTier(3, 3, 5)'), 3); t.eq(H.ev(c, 'PE_ENEMY.raidTier(1, 2, 5)'), 1);
  H.ev(c, 'AGE[0] = 2'); t.eq(ro('town', 1, 'fra').knight, undefined, 'Feudal: unchanged'); t.eq(H.ev(c, 'PE_ENEMY.raidTier(1, 2, 5)'), 1);
  H.ev(c, 'PE_ENEMY.over.scale = 0; AGE[0] = 4'); t.eq(H.ev(c, 'PE_ENEMY.raidTier(1, 4, 5)'), 1, 'kill switch'); t.eq(ro('town', 1, 'fra').knight, undefined);
});

test('the engine only counts in the open world: no PE_ROAM = no change (skirmish, campaign, tutorial), whatever IMPERIAL_ON says', function (t) {
  var c = setup(4); H.ev(c, 'window.PE_ROAM = { active: false }');
  t.eq(H.ev(c, 'PE_ENEMY.active()'), false); t.eq(H.ev(c, 'PE_ENEMY.age()'), 2);
  for (var tier = 1; tier <= 4; tier++) t.deep(F(c, tier, 'fra'), base(c, tier, 'fra'));
});

test('garrison size: x1.25 Castle, x1.5 Imperial, tier-1 hamlets one age behind; the rosters follow the size', function (t) {
  var c = setup(2), g = function (rank, tier) { return H.ev(c, 'PE_REALM.garrisonSize("' + rank + '", ' + tier + ')'); }, o = function (rank, tier) { return H.ev(c, 'PE_REALM.__enemyAge("' + rank + '", ' + tier + ')'); };
  t.eq(g('town', 3), o('town', 3));
  H.ev(c, 'AGE[0] = 3'); t.eq(g('town', 3), Math.round(o('town', 3) * 1.25)); t.eq(g('hamlet', 1), o('hamlet', 1), 'a hamlet is a backwater'); t.eq(g('town', 1), Math.round(o('town', 1) * 1.25), 'a tier-1 town is not');
  H.ev(c, 'AGE[0] = 4'); t.eq(g('town', 3), Math.round(o('town', 3) * 1.5)); t.eq(g('hamlet', 1), Math.round(o('hamlet', 1) * 1.25), 'a hamlet is one age behind: x1.25'); t.le(g('capital', 4), 60);
  var ro = H.ev(c, 'PE_REALM.garrisonRoster("town", 3, "fra")'); t.eq(men(ro), g('town', 3)); t.gt(ro.knight, 0);
});

test('siege: a ram from the Castle Age and a mangonel from the Imperial one, only in the big raids of a realm at war', function (t) {
  var c = setup(3), add = function (src, tier, age, ros) { c.__s = src; c.__r = ros; return H.ev(c, 'PE_ENEMY.addSiege(__r, __s, ' + tier + ', ' + age + ')'); };
  var big = { swords: 5, archer: 4 }, realm = { kind: 'realm' };
  t.eq(add(realm, 3, 3, big).ram, 1); t.eq(add(realm, 3, 3, big).mangonel, undefined);
  t.eq(add(realm, 3, 4, big).mangonel, 1); t.eq(add(realm, 4, 4, big).ram, 2);
  t.eq(add({ kind: 'camp' }, 4, 4, big).ram, undefined, 'bandits bring no siege'); t.eq(add(realm, 1, 4, big).ram, undefined); t.eq(add(realm, 3, 4, { swords: 3 }).ram, undefined);
  t.eq(add(realm, 3, 2, big).ram, undefined);
  H.ev(c, 'PE_ENEMY.over.scale = 0'); t.eq(add(realm, 4, 4, big).ram, undefined);
});

test('the remote-config defaults exist (on, 1.0) and the Worker map carries them', function (t) {
  var fs = require('fs'), path = require('path'), root = path.resolve(__dirname, '..', '..');
  var rc = fs.readFileSync(path.join(root, 'ios/WebGame/remoteconfig.js'), 'utf8'), wk = fs.readFileSync(path.join(root, 'telemetry-worker/src/config.js'), 'utf8');
  [rc, wk].forEach(function (s) { t.ok(/enemy_age_scale: 1/.test(s)); t.ok(/enemy_strength_mul: 1/.test(s)); });
});

test('the away resolver counts the layer: pm scales the raid power, absent pm = unchanged', function (t) {
  var c = H.makeContext({ map: 56 }); H.ev(c, H.fromIndex(['DEFS']));
  H.load(c, 'cities.js'); H.load(c, 'window.js'); H.load(c, 'home.js');
  var d = { tc: 1, walls: 0, gates: 0, stakes: 0, towers: 0, castles: 0, garrison: 0, soldiers: {}, gold: 400, buildings: [] };
  c.__d = d;
  var a = H.ev(c, 'PE_HOME.raidResolve(__d, { n: 5, roster: { swords: 5 } })'), b = H.ev(c, 'PE_HOME.raidResolve(__d, { n: 5, roster: { swords: 5 }, pm: 1.25 })');
  t.near(b.str, a.str * 1.25, 1e-9);
});

test('the difficulty geography: first fortified town 120 / 80 / 50 km (Easy / Medium / Hard), the other rows ordered, and the remote geo_* overrides', function (t) {
  var c = setup(2), g = function (l) { c.__l = l; return H.ev(c, 'PE_ENEMY.geo(__l)'); };
  var e = g('easy'), m = g('medium'), h = g('hard');
  t.eq(e.fortFirstKm, 120); t.eq(m.fortFirstKm, 80); t.eq(h.fortFirstKm, 50);
  ['hostileFirstKm', 'campFirstKm', 'fort3MinKm'].forEach(function (k) { t.ok(e[k] >= m[k] && m[k] >= h[k], k + ': Easy >= Medium >= Hard'); });
  t.eq(e.capitalKm, 0, 'Easy has no capital reference point (0 = the old rule)');
  t.ok(m.capitalKm > 0 && h.capitalKm > 0, 'Medium and Hard name a capital distance');
  t.ok(e.tierFactor >= m.tierFactor && m.tierFactor >= h.tierFactor, 'tierFactor: Easy >= Medium >= Hard');
  t.eq('density' in e, false, 'density is gone: no settlement generator could honour it (owner 2026-11-27)');
  t.ok(e.fortFirstKm > e.hostileFirstKm && e.hostileFirstKm > e.campFirstKm, 'the first fort is further than the first hostile village, which is further than the first camp');
  t.eq(g('easy').fortFirstKm, 120, 'a copy: reading it twice does not drift');
  H.ev(c, 'window.PE_CFG = { get: function (k) { return k === "geo_fortFirstKm" ? 95 : undefined; } }');
  t.eq(g('medium').fortFirstKm, 95, 'a remote override > 0 wins'); t.eq(g('medium').hostileFirstKm, 45, 'the rest of the row is unchanged');
  H.ev(c, 'PE_CFG.get = function () { return 0; }'); t.eq(g('medium').fortFirstKm, 80, '0 means no override');
  t.eq(H.ev(c, 'PE_ENEMY.geo("nope").fortFirstKm'), 80, 'an unknown level is Medium');
});

test('camp strength by the player power: PURE, monotone, floored, capped, earlier camps are not touched; lag is 0', function (t) {
  var c = setup(3), mul = function (p, a) { c.__p = p; c.__a = a; return H.ev(c, 'PE_ENEMY.campMul(__p, __a)'); };
  t.eq(H.ev(c, 'PE_ENEMY.K.lag'), 0);
  t.near(mul(0, 2), 0.8, 1e-9, 'an empty village still meets a real camp (the floor)');
  var last = 0;
  for (var p = 0; p <= 400; p += 20) { var m = mul(p, 2); t.ge(m, last); last = m; }
  t.near(mul(90, 2), 1.75, 1e-9, 'base 0.75 + 90 x 1/90');
  t.eq(mul(1e6, 2), 2.2, 'capped');
  t.eq(mul(90, 4), Math.round(1.75 * 1.2 * 100) / 100, 'the Age adds 10% a step');
  t.eq(mul(NaN, 2), mul(0, 2), 'a missing power is 0');
  t.eq(mul(-50, 2), mul(0, 2), 'never negative');
});

H.run();
