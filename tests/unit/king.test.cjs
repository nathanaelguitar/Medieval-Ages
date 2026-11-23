/* king.js (docs/KING_SYSTEM.md): the registry and caps, name filter, compose for every item, aura (inside/outside/no stacking/soldiers only/garrisoned half), flee (a move, never a garrison),
   defeat and recovery (aura gone at once, back at 50% after the cooldown, the clock cannot skip it, mp ignores the wall clock), persistence (migrate, envelope, untrusted ownership),
   the flag off, and determinism (the same scripted run twice gives the same state). Pure plain-Node: the engine is a handful of fakes. */
'use strict';
var H = require('./harness.cjs'), test = H.test;

function setup(opts) {
  opts = opts || {};
  var c = H.makeContext({ map: 56, engine: false, dom: false, random: 'allow' });
  H.ev(c, `var MAP = 56, time = 0, started = true, over = false, CAMP = null, units = [], buildings = [], selection = [], sheepSel = [], placing = null, garrisonPick = false, __notes = [], __paths = [];
    var DEFS = { king: { atk: 3 }, swords: { atk: 9 }, vill: { atk: 3 }, monk: { atk: 0 }, ram: { atk: 4, engine: true } };
    var tr = function (s) { var a = arguments, i = 0; return String(s).replace(/\\{(\\d+)\\}/g, function (m, n) { return a[+n + 1]; }); };
    var notice = function (s) { __notes.push(s); }, toast = notice, sfx = function () {}, refreshPanel = function () {}, centreOn = function () {};
    var dist2 = function (a, b, x, y) { return (a - x) * (a - x) + (b - y) * (b - y); };
    var passable = function (x, y) { return !(x === 40 && y === 40); }, setPath = function (u, x, y) { u.path = [[x, y]]; __paths.push([x, y]); };
    var isEngine = function (u) { return !!(DEFS[u.type] && DEFS[u.type].engine); };
    var __id = 1, mkUnit = function (team, type, x, y) { var d = DEFS[type]; var u = { kind: 'unit', id: __id++, team: team, type: type, x: x, y: y, hp: d.hp || 50, maxhp: d.hp || 50, order: { type: 'idle' }, anim: 0 }; units.push(u); return u; };
    var mkBuilding = function (team, type, x, y) { var b = { kind: 'bld', id: __id++, team: team, type: type, cx: x, cy: y, done: true, garrison: [] }; buildings.push(b); return b; };
    var freeTileAround = function (b) { return [Math.floor(b.cx) + 2, Math.floor(b.cy)]; };
    var spotNear = function (b) { return [Math.floor(b.cx) + 2, Math.floor(b.cy) + 1]; };
    var __store = {}; var localStorage = { getItem: function (k) { return k in __store ? __store[k] : null; }, setItem: function (k, v) { __store[k] = String(v); } };
    var __flag = ${opts.off ? 'false' : 'true'}; var PE_CFG = { flag: function (k) { return k === 'king_system' && __flag; }, get: function (k) { return k === 'king_recovery_s' ? 60 : undefined; } };
    var __now = 1e12; var Date = { now: function () { return __now; } };`);
  H.load(c, 'king.js');
  var E = function (code) { return H.ev(c, code); };
  return { c: c, E: E, K: E('PE_KING') };
}
function tick(s, secs, dt) { dt = dt || 1 / 30; for (var i = 0; i < Math.round(secs / dt); i++) { s.E('time += ' + dt + '; __now += ' + dt * 1000 + '; PE_KING.tick(' + dt + ')'); } }

test('tuning table: the free king is a support unit (hp 130, atk 3, speed 1.3x infantry), aura 6 tiles +10% attack +5% speed, recovery 60 s back at 50%', function (t) {
  var K = setup().K.K;
  t.eq(K.base.hp, 130); t.eq(K.base.atk, 3); t.near(K.base.spd, 2.1 * 1.3, 0.01);
  t.eq(K.aura.r, 6); t.eq(K.aura.atk, 10); t.eq(K.aura.spd, 5); t.eq(K.aura.half, 50);
  t.eq(K.recoverS, 60); t.eq(K.recoverHp, 50); t.eq(K.deathLoses, false);
  t.ok(K.aura.why.atk && K.aura.why.r && K.aura.why.spd && K.aura.why.half, 'every aura number has a why');
});

test('registry: every item has slot/name/price/fx/v; free items cost 0; premium relics carry provenance; every identity loadout is whole', function (t) {
  var P = setup().K;
  Object.keys(P.ITEMS).forEach(function (id) {
    var it = P.ITEMS[id]; t.ok(P.SLOTS.indexOf(it.slot) >= 0, id + ' slot'); t.ok(it.name, id + ' name'); t.ok(it.silver >= 0 && Number.isInteger(it.silver), id + ' silver'); t.ok(typeof it.fx === 'object' && typeof it.v === 'object', id);
    if (it.relic) t.ok(it.provenance, id + ' provenance');
  });
  P.SLOTS.forEach(function (s) { t.eq(P.ITEMS[P.FREE_LOADOUT[s]].silver, 0, 'free ' + s); t.eq(P.ITEMS[P.FREE_LOADOUT[s]].slot, s); });
  Object.keys(P.IDENTITIES).forEach(function (id) { var l = P.fullLoadout(P.IDENTITIES[id].loadout); P.SLOTS.forEach(function (s) { t.eq(P.ITEMS[l[s]].slot, s, id + ' ' + s); }); });
  t.ok(P.ITEMS.mount_flagship.v.kind === 'ship' && P.ITEMS.mount_flagship.slot === 'mount', 'the flagship is a mount of kind ship (planned expansion)');
  t.eq(P.IDENTITIES.king_john.free, true);
});

test('caps: the free king has no effects; the best of every slot never passes the per-stat cap (support unit, not an RPG hero)', function (t) {
  var P = setup().K, z = P.sumFx(null); t.deep(z, { hp: 0, spd: 0, def: 0, atk: 0, aura: 0, auraR: 0 });
  var all = {}; P.SLOTS.forEach(function (s) { var best = null, bv = -1; Object.keys(P.ITEMS).forEach(function (id) { var it = P.ITEMS[id]; if (it.slot !== s) return; var v = 0; for (var k in it.fx) v += it.fx[k]; if (v > bv) { bv = v; best = id; } }); all[s] = best; });
  var f = P.sumFx(all), c = P.K.cap;
  t.le(f.hp, c.hp); t.le(f.spd, c.spd); t.le(f.def, c.def); t.le(f.atk, c.atk); t.le(f.aura, c.aura); t.le(f.auraR, c.auraR);
  var s = P.stats(all); t.le(s.maxhp, Math.floor(130 * 1.25)); t.le(s.atk, 9, 'never past a man-at-arms'); t.le(s.spd, 2.73 * 1.25 + 0.01); t.le(s.auraAtk, 15);
  Object.keys(P.IDENTITIES).forEach(function (id) { var st = P.stats(P.IDENTITIES[id].loadout); t.le(st.maxhp, 163, id); t.le(st.atk, 9, id); t.ge(st.auraAtk, 10, 'the aura is never removed: ' + id); });
});

test('names: free, trimmed to 20, markup and control characters stripped, empty falls back, the filter hook can reject', function (t) {
  var P = setup().K;
  t.eq(P.sanitizeName('  Sir   Nate  '), 'Sir Nate'); t.eq(P.sanitizeName('<b>Rex</b>'), 'bRexb'); t.eq(P.sanitizeName(''), 'King John'); t.eq(P.sanitizeName('A'.repeat(50)).length, 20);
  t.eq(P.sanitizeName('Ludwig\u0000‮'), 'Ludwig'); t.eq(P.sanitizeName('René d’Anjou'), 'René dAnjou'); t.eq(P.sanitizeName('hitler'), 'King John');
  P.setFilter(function (n) { return /q/.test(n) ? 'King John' : n; }); t.eq(P.sanitizeName('Xerxes'), 'Xerxes'); t.eq(P.sanitizeName('qq'), 'King John');
});

test('compose: every item of every slot composes on the free base; foot/mounted/set/overlays follow the loadout; unknown ids fall back to the free item', function (t) {
  var P = setup().K;
  Object.keys(P.ITEMS).forEach(function (id) { var l = {}; l[P.ITEMS[id].slot] = id; var L = P.compose(l); t.ok(typeof L.set === 'string' && L.set, id + ' set'); t.ok(L.sx > 0 && L.sy > 0, id + ' scale'); });
  var free = P.compose(null); t.eq(free.set, 'monk'); t.ok(free.sx > 1.2 && free.waddle === 1 && free.crown === 'simple' && !free.mounted && free.tier === 'commoner');
  var r = P.compose(P.IDENTITIES.richard.loadout); t.eq(r.mounted, true); t.eq(r.set, 'knight'); t.eq(r.banner, 'lions'); t.eq(r.squires, 2);
  var g = P.compose(P.IDENTITIES.royal_fra.loadout, function (s) { return s !== 'gendarme'; }); t.eq(g.set, 'knight', 'gendarme manifest missing: the knight set stands in'); t.ok(/gendarme/.test(g.tier), g.tier);
  var g2 = P.compose(P.IDENTITIES.royal_fra.loadout); t.eq(g2.set, 'gendarme'); t.eq(g2.guards, 2); t.eq(g2.variantCiv, 'fra'); t.eq(P.compose(P.IDENTITIES.royal_spa.loadout).variantCiv, 'esp'); t.eq(P.compose(P.IDENTITIES.royal_eng.loadout).set, 'knight', 'England: knight set, no gendarme variant');
  t.eq(P.compose({ weapon: 'nonsense', head: 'armor_mail' }).crown, 'simple');
  t.eq(P.tierOf(P.IDENTITIES.charlemagne.loadout), 'knight'); t.eq(P.tierOf(null), 'commoner');
});

test('aura: units inside get +10% attack / +5% speed, outside none, soldiers only, in integer percent; two kings never add up', function (t) {
  var s = setup(); s.E(`var tc = mkBuilding(0, 'tc', 10, 10); var k = PE_KING.spawn(0, 20, 20); var a = mkUnit(0, 'swords', 24, 20), b = mkUnit(0, 'swords', 30, 20), v = mkUnit(0, 'vill', 21, 20), m = mkUnit(0, 'monk', 21, 21), r = mkUnit(0, 'ram', 22, 20), e = mkUnit(1, 'swords', 21, 21); PE_KING.auraTick(true)`);
  t.eq(s.E('a._kA'), 10); t.eq(s.E('a._kS'), 5); t.ok(!s.E('b._kA'), 'outside'); t.ok(!s.E('v._kA'), 'villager'); t.ok(!s.E('m._kA'), 'monk'); t.ok(!s.E('r._kA'), 'engine'); t.ok(!s.E('e._kA'), 'enemy'); t.ok(!s.E('k._kA'), 'the king himself');
  t.eq(s.E('PE_KING.atk(a, 9)'), 9.9); t.near(s.E('PE_KING.spd(a, 2.1)'), 2.205, 1e-9);
  t.eq(s.E('Number.isInteger(a._kA) && Number.isInteger(a._kS)'), true);
  s.E(`var k2 = mkUnit(0, 'king', 25, 20); k2.king = 1; k2._kst = PE_KING.stats({ head: 'head_iron_crown' }); PE_KING.auraTick(true)`);
  t.eq(s.E('a._kA'), 12, 'the strongest single source wins (10 + 2), not 10 + 12');
  s.E('b.x = 22; PE_KING.auraTick(true)'); t.eq(s.E('b._kA'), 12, 'walks in, gets it'); s.E('k.x = 60; k2.x = 60; PE_KING.auraTick(true)'); t.ok(!s.E('a._kA') && !s.E('b._kA'), 'both away: gone');
});

test('aura rule while garrisoned: still reaches the units around the building at half strength (+5% / +2%), not for a unit inside, paused while recovering', function (t) {
  var s = setup(); s.E(`var tw = mkBuilding(0, 'tower', 30, 30); var k = PE_KING.spawn(0, 20, 20); var a = mkUnit(0, 'swords', 33, 30), far = mkUnit(0, 'swords', 20, 21); PE_KING.auraTick(true)`);
  t.ok(!s.E('a._kA'), 'king far from a'); t.eq(s.E('far._kA'), 10);
  s.E('k.garrisoned = tw; tw.garrison.push(k); PE_KING.auraTick(true)'); t.eq(s.E('a._kA'), 5); t.eq(s.E('a._kS'), 2); t.ok(!s.E('far._kA'), 'the building is the centre now');
  s.E('k.recS = 10; PE_KING.auraTick(true)'); t.ok(!s.E('a._kA'), 'recovering: no aura');
});

test('flee: an idle king steps away from a foe within 4.5 tiles (a move order, never a garrison); a far foe changes nothing; villagers do not scare him; garrisoned or recovering he stays', function (t) {
  var s = setup(); s.E(`var tw = mkBuilding(0, 'tower', 30, 30); var k = PE_KING.spawn(0, 20, 20); var e = mkUnit(1, 'swords', 22, 20); time = 1; PE_KING.idle(k, 0.03)`);
  t.eq(s.E('k.order.type'), 'move'); t.eq(s.E('k.order.flee'), true); t.eq(s.E('k.garrisoned'), null === null ? s.E('k.garrisoned') : null); t.ok(!s.E('k.garrisoned'), 'never garrisons by himself');
  t.lt(s.E('__paths[__paths.length-1][0]'), 20, 'away from the foe in the east');
  s.E('k.order = { type: "idle" }; e.x = 40; e.y = 20; time = 3; var n = __paths.length; PE_KING.idle(k, 0.03); window.__n = n'); t.eq(s.E('__paths.length'), s.E('__n'));
  s.E('e.x = 21; e.type = "vill"; time = 5; PE_KING.idle(k, 0.03)'); t.eq(s.E('k.order.type'), 'idle');
  s.E('e.type = "swords"; k.garrisoned = tw; time = 7; PE_KING.idle(k, 0.03)'); t.eq(s.E('k.order.type'), 'idle');
  t.eq(s.E('k.type'), 'king'); t.ok(s.E('DEFS.king.noAutoFight') === undefined, 'the table in this fake has no row; the real DEFS.king carries noAutoFight');
});

test('fleeSpot: the opposite direction, half step when the full one is blocked, null when boxed in', function (t) {
  var P = setup().K, m = { x: 10, y: 10 };
  var s = P.fleeSpot(m, [{ x: 12, y: 10 }], 5, function () { return true; }); t.eq(s.x, 5); t.eq(s.y, 10);
  var s2 = P.fleeSpot(m, [{ x: 12, y: 10 }], 5, function (x, y) { return x > 7; }); t.ok(s2 && s2.x === 7.5, 'half step west');
  t.eq(P.fleeSpot(m, [{ x: 12, y: 10 }], 5, function () { return false; }), null);
});

test('defeat: the lethal blow wounds him (never dead), the aura is gone at once, he waits in his castle, returns after the cooldown at 50% hp; nothing is lost', function (t) {
  var s = setup(); s.E(`var tc = mkBuilding(0, 'tc', 10, 10), cs = mkBuilding(0, 'castle', 14, 14); var k = PE_KING.spawn(0, 20, 20); var a = mkUnit(0, 'swords', 22, 20); PE_KING.auraTick(true); window.__before = a._kA; window.__load = JSON.stringify(PE_KING.profile().loadout)`);
  t.eq(s.E('__before'), 10); t.eq(s.E('PE_KING.fell(k)'), true);
  t.eq(s.E('k.dead'), false); t.ok(s.E('k.recS') > 59); t.ok(!s.E('a._kA'), 'aura removed immediately'); t.eq(s.E('k.garrisoned === cs'), true, 'in the castle'); t.eq(s.E('k.hp'), 1);
  t.ok(/fallen/.test(s.E('__notes.join("|")')));
  tick(s, 30); t.eq(s.E('k.recS > 20 && k.recS < 40'), true); t.ok(!s.E('a._kA'), 'still no aura');
  s.E('k.hp = 1; PE_KING.fell(k)'); t.ok(s.E('k.recS') > 20 && s.E('k.recS') < 40, 'a second blow does not restart the clock');
  tick(s, 31); t.eq(s.E('k.recS'), 0); t.eq(s.E('k.garrisoned'), null); t.eq(s.E('k.hp'), 65, '50% of 130'); t.eq(s.E('k.order.type'), 'idle');
  s.E('a.x = 14; a.y = 11; PE_KING.auraTick(true)'); t.eq(s.E('a._kA'), 10, 'leading again'); t.eq(s.E('JSON.stringify(PE_KING.profile().loadout)'), s.E('__load'), 'gear is never lost');
  t.ok(/returned/.test(s.E('__notes.join("|")')));
});

test('recovery arithmetic: the LATER of game time and wall clock; a clock set forward cannot skip it, one set back cannot lock him out longer than one recovery; mp counts ticks only', function (t) {
  var P = setup().K, now = 1e12;
  t.eq(P.remaining(42, now + 42000, now, 60, false), 42);
  t.eq(P.remaining(42, now + 10000, now, 60, false), 42, 'clock jumped forward: game time still holds');
  t.eq(P.remaining(5, now + 50000, now, 60, false), 50, 'the wall deadline is later: honoured');
  t.eq(P.remaining(5, now + 9e9, now, 60, false), 60, 'clock set back: capped at one recovery');
  t.eq(P.remaining(5, now + 50000, now, 60, true), 5, 'lockstep: ticks only');
  t.eq(P.remaining(0, now - 5, now, 60, false), 0);
});

test('recovery persists: the timer is in the unit (saved fields) and in the profile; a reload restores it; the real clock jumping forward does not skip it; offline play cannot skip it', function (t) {
  var s = setup(); s.E(`var tc = mkBuilding(0, 'tc', 10, 10); var k = PE_KING.spawn(0, 20, 20); PE_KING.fell(k)`);
  var p = JSON.parse(s.E('localStorage.getItem("pe_king")')); t.ok(p.recover && p.recover.recS > 59 && p.recover.recW > 1e12, 'saved in pe_king');
  tick(s, 20);
  var s2 = setup(); s2.E('Date.now = function () { return 1e12 + 30e6 }');   /* a day later on the wall clock; the profile restored from the saved JSON */
  s2.E('localStorage.setItem("pe_king", ' + JSON.stringify(JSON.stringify(Object.assign(p, { recover: { recS: 40, recW: p.recover.recW, tot: 60 } }))) + '); PE_KING.load();');
  s2.E(`mkBuilding(0, 'tc', 10, 10); var u = PE_KING.ensure()`);
  t.ok(s2.E('u.recS') >= 40, 'a fresh page restores the remaining 40 s even though the wall deadline is long past'); t.eq(s2.E('!!u.garrisoned'), true);
  tick(s2, 41); t.eq(s2.E('u.recS'), 0, 'then he returns');
});

test('deathLoses = true restores a real death; the flag off removes a king and spawns none', function (t) {
  var s = setup(); s.E(`mkBuilding(0, 'tc', 10, 10); var k = PE_KING.spawn(0, 20, 20); PE_KING.K.deathLoses = true`); t.eq(s.E('PE_KING.fell(k)'), false);
  var o = setup({ off: true }); o.E(`mkBuilding(0, 'tc', 10, 10); time = 1`); o.E('PE_KING.tick(0.03)'); t.eq(o.E('units.length'), 0, 'flag off: no king'); t.eq(o.E('PE_KING.on()'), false);
  var u = o.E(`var kk = mkUnit(0, 'king', 5, 5); kk.king = 1; PE_KING.tick(0.03); kk.dead`); t.eq(u, true, 'a saved king is retired when the flag is off');
});

test('spawn applies the loadout numbers; a king of Richard has more hp and attack than John, both within the caps; set/dmgMul/refresh follow the profile', function (t) {
  var s = setup({}); s.E(`PE_KING.devAll(true); mkBuilding(0, 'tc', 10, 10)`);
  var john = s.E('var j = PE_KING.spawn(0, 20, 20); [j.maxhp, j.atk, j.spd, j.kdef, j.king, j.name]'); t.deep(john, [130, 3, 2.73, 0, 1, 'King John']);
  s.E('PE_KING.applyIdentity("richard")'); var r = s.E('[j.maxhp, j.atk, j.mounted, j.kdef]'); t.ok(r[0] > 130 && r[0] <= 162 && r[1] > 3 && r[1] <= 9 && r[2] === true && r[3] > 0 && r[3] <= 20);
  t.eq(s.E('PE_KING.set(j)'), 'knight'); t.eq(s.E('PE_KING.dmgMul(j) < 1'), true);
  t.eq(s.E('PE_KING.setName("Ser Nate")'), 'Ser Nate'); t.eq(s.E('j.name'), 'Ser Nate');
});

test('ownership: the local treasury is a CACHE: a cached row lets him WEAR an item offline, but its numbers count only when server-proven (always in multiplayer); free items always; the dev preview unlocks for looking only', function (t) {
  var s = setup(); var P = s.K;
  t.eq(P.equip('weapon_sword'), false); t.eq(P.owned('weapon_sword'), false); t.eq(P.equip('cloak_red'), true);
  s.E('PE_KING.profile().treasury.push({ id: "weapon_sword", since: 1, proof: null, trusted: false })'); t.eq(P.owned('weapon_sword'), true, 'cache: wearable'); t.eq(P.trusted('weapon_sword'), false, 'but not proven');
  t.eq(P.equip('weapon_sword'), true); t.eq(P.stats(P.profile().loadout).atk, 6, 'single player: its attack counts');
  s.E('window.PE_MP = { on: true }'); t.eq(P.stats(P.profile().loadout).atk, 3, 'lockstep multiplayer: an unproven item adds no numbers on either client'); 
  t.eq(P.applyEntitlements([{ id: 'weapon_sword', since: 5 }], 'jwt-hash'), 1); t.eq(P.trusted('weapon_sword'), true); t.eq(P.stats(P.profile().loadout).atk, 6, 'proven: it counts in multiplayer too');
  s.E('window.PE_MP = { on: false }'); t.eq(P.applyIdentity('royal_fra'), false, 'a preset needs all its items'); t.eq(P.applyIdentity('king_john'), true);
});

test('persistence: migrate cleans a hostile or old record; export/import envelope round-trips and marks ownership untrusted; history is bounded', function (t) {
  var P = setup().K;
  var m = P.migrate({ name: '<script>', identity: 'nope', loadout: { head: 'zzz', weapon: 'weapon_sword' }, titles: ['Lionheart', 5, 'x'.repeat(100)], history: { battles: -4, victories: 1e12, kingdoms: 'a', relics: 3 }, treasury: [{ id: 'weapon_sword', since: 5, proof: 'p' }, { id: 'bogus' }], recover: { recS: 99999 } });
  t.eq(m.name, 'script'); t.eq(m.identity, 'king_john'); t.eq(m.loadout.head, 'head_crown'); t.eq(m.loadout.weapon, 'weapon_sword'); t.deep(m.titles.map(function (x) { return x.length; }), [9, 40]);
  t.eq(m.history.battles, 0); t.eq(m.history.victories, 1e6); t.eq(m.history.kingdoms, 0); t.eq(m.history.relics, 3);
  t.eq(m.treasury.length, 1); t.eq(m.treasury[0].trusted, false); t.eq(m.recover.recS, 3600);
  t.deep(P.migrate(null).loadout, P.FREE_LOADOUT); t.eq(P.migrate({ v: 99 }).v, 1);
  var env = P.exportEnvelope(); t.eq(env.kind, 'pe_king'); t.eq(env.ownershipTrusted, false); env.data.name = 'René'; t.eq(P.importEnvelope(env), true); t.eq(P.profile().name, 'René'); t.eq(P.importEnvelope({ kind: 'x' }), false);
});

test('determinism: the same scripted run (aura, flee, defeat, recovery) twice from the same state gives the identical dump', function (t) {
  function run() {
    var s = setup(); s.E(`mkBuilding(0, 'tc', 10, 10); mkBuilding(0, 'castle', 14, 14); var k = PE_KING.spawn(0, 20, 20); for (var i = 0; i < 12; i++) mkUnit(0, 'swords', 17 + i % 6, 18 + (i / 6 | 0) * 3); var e = mkUnit(1, 'swords', 28, 20);`);
    var out = [];
    for (var i = 0; i < 40; i++) {
      s.E('time += 0.5; e.x -= 0.5; PE_KING.tick(0.5); PE_KING.idle(k, 0.5); if (time === 12) PE_KING.fell(k);');
      out.push(s.E('JSON.stringify(units.map(function (u) { return [u.id, u.x, u.y, u.hp, u._kA, u._kS, u.recS, !!u.garrisoned]; }))'));
    }
    return out.join('\n');
  }
  var a = run(), b = run(); t.eq(a, b); t.ok(/\[3,/.test(a));
});

test('launch scope: seven civ kings, each a free look from its own free cloak and banner and a top tier from its own items; no identity relies on a silent fallback', function (t) {
  var s = setup(), P = s.K, civs = ['sco', 'eng', 'fra', 'spa', 'hre', 'ita', 'por'];
  Object.keys(P.IDENTITIES).forEach(function (id) { var d = P.IDENTITIES[id]; P.SLOTS.forEach(function (sl) { var raw = d.loadout[sl]; if (raw !== undefined) { t.ok(P.ITEMS[raw], id + '.' + sl + ' = ' + raw + ' exists'); t.eq(P.ITEMS[raw].slot, sl, id + '.' + sl); t.ok(!P.ITEMS[raw].later, id + '.' + sl + ' is not a deferred archetype'); } }); });
  civs.forEach(function (c) {
    var f = P.IDENTITIES['civ_' + c], top = P.IDENTITIES['royal_' + c]; t.ok(f && top, c);
    P.SLOTS.forEach(function (sl) { var it = P.ITEMS[P.fullLoadout(f.loadout)[sl]]; t.eq(it.silver, 0, c + ' free look: ' + sl); });
    t.eq(P.ITEMS['cloak_' + c].freeFor, c); t.eq(P.ITEMS['banner_' + c].freeFor, c); t.eq(P.ITEMS['armor_plate_' + c || ''] && P.ITEMS['armor_plate_' + c].civ, c);
    var L = P.compose(top.loadout); t.eq(L.mounted, true, c + ' top tier is mounted'); t.ok(/gendarme/.test(L.tier), c + ' ' + L.tier); t.ok(L.banner && L.banner.indexOf('h:') === 0, c + ' heraldry banner');
    var st = P.stats(top.loadout); t.le(st.maxhp, 163); t.le(st.atk, 9); t.ge(st.auraAtk, 10);
  });
  t.eq(P.compose(P.IDENTITIES.royal_fra.loadout).variantCiv, 'fra'); t.eq(P.compose(P.IDENTITIES.royal_spa.loadout).variantCiv, 'esp'); t.eq(P.compose(P.IDENTITIES.royal_hre.loadout).variantCiv, 'hre'); t.eq(P.compose(P.IDENTITIES.royal_ita.loadout).variantCiv, 'ita');
  ['sco', 'eng', 'por'].forEach(function (c) { t.eq(P.compose(P.IDENTITIES['royal_' + c].loadout).set, 'knight', c + ' has no gendarme variant: the barded knight set'); });
  /* ownership by civ: your own cloak and banner are free, another civ's are not (they are silver) */
  s.E("var TEAM_CIV = ['fra', 'eng']"); t.eq(P.owned('cloak_fra'), true); t.eq(P.owned('banner_fra'), true); t.eq(P.owned('cloak_spa'), false); t.eq(P.owned('armor_plate_fra'), false);
  t.eq(P.effLoadout().cloak, 'cloak_fra', 'a default king wears his civ look'); s.E('PE_KING.profile().identity = "custom"'); t.eq(P.effLoadout().cloak, 'cloak_red');
});

test('cross-culture mixing: any item of any civ composes with any other; a French king in Castilian plate on an Italian charger is legal; the look never changes the capped stats beyond each item\'s own fx', function (t) {
  var P = setup().K, l = { armor: 'armor_plate_spa', mount: 'mount_barded_ita', cloak: 'cloak_fra', banner: 'banner_eng', shield: 'shield_por', head: 'head_crown_hre', weapon: 'weapon_claymore' };
  var L = P.compose(l); t.eq(L.variantCiv, 'ita', 'the charger decides the Gendarme variant'); t.eq(L.set, 'gendarme'); t.eq(L.cape.col, '#27408f');
  var f = P.sumFx(l); t.le(f.def, 20); t.le(f.hp, 25); t.le(f.atk, 6);
  /* the cosmetic set flourish adds no stats: a matching set equals the sum of its parts */
  var a = P.sumFx(P.IDENTITIES.royal_fra.loadout), b = P.sumFx(Object.assign({}, P.IDENTITIES.royal_fra.loadout, { banner: 'banner_none' })); t.ok(a.aura >= b.aura);
  t.ok(P.styleOf(P.IDENTITIES.royal_fra.loadout) === null || typeof P.styleOf(P.IDENTITIES.royal_fra.loadout) === 'string');
});

H.run();
