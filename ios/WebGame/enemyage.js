/* Medieval Ages: ENEMY ARMIES SCALE WITH THE PLAYER'S AGE in the roam world (docs/ENEMY_REALMS.md "Age scaling", docs/RAIDS.md "Age scaling").
 *
 * The owner (2026-11-22): "All my enemies are too weak. Just Feudal armies and I'm in Castle Age." Every enemy force of the open world is built from ONE table,
 * PE_ENC.banditForce(tier, civ) (bandit camps, realm garrisons, D2 raids, the Attack sheet's difficulty chips), and it was always the Feudal table. This file
 *   1. wraps PE_ENC.banditForce: the force of the ENEMY AGE (age() = the player's age; tier-1 HAMLETS and tier-1 bandit camps are a backwater and lag one age: towns, villages and raids use the full age);
 *      Castle adds pikemen, knights, mounted archers and crossbowmen, Imperial adds more of them, men-at-arms (plate / two-handers) and arquebusiers for the continental civs;
 *   2. gives team 1 a per-age stat layer: Castle +10% HP +1 attack, Imperial +20% +2 (the Berserker's numbers, PE_IMP.T.berserker). In the Imperial Age the layer is replaced,
 *      for the knight / pike / swords / archer lines, by the REAL upgrades team 1 now owns (Chevalier, Halberdier, Plate Man-at-Arms, Arbalester: PE_IMP.grant): they
 *      also give the units their names and baked sets;
 *   3. scales the realm garrisons' size by age (x1.25 Castle, x1.5 Imperial: PE_REALM.garrisonSize) and the raids' strength budget (raidMaxStrength: x1.1 / x1.2), and
 *      adds a siege piece to the big raids of a realm at war (a ram from the Castle Age, a mangonel from the Imperial one).
 * Vikings and Saracens keep their themes (their rosters are their own, viking.js / saracen.js; the Berserker has its own per-age buff); they only get the stat layer.
 * Skirmish, campaign and the tutorial are untouched (PE_IMP.on() is false there: age() is 2 and every hook returns the old value).
 *
 * KILL SWITCH / TUNING (remoteconfig.js): enemy_age_scale (1 = on, 0 = off: every number below is the old behaviour) and enemy_strength_mul (1.0; scales the counts of
 * a force, the garrison size and the raid budget). X.over holds test overrides; X.K holds the small tunables.
 * API  PE_ENEMY: K over scale() mul() active() age() effAge(tier) compose(base,tier,civ,ea,o) roster(base,tier,civ) garrison(n,tier) raidMaxStrength(age,base)
 *      powerMul(age) addSiege(roster,src,tier,age) hp(type) hpAt(type,age) atk(type) sync() tick() ups()
 *      geo(level) campMul(power,age) playerPower() */
(function (root) {
  'use strict';
  var X = {};
  var K = {
    lag: 0, lagTier: 1, hamletLag: 1,                                      /* tier <= lagTier places use age - lag (min Feudal): the backwater. lag 0 (owner 2026-11-23): a camp fights at YOUR age; a hamlet keeps one age behind */
    stat: { 3: { pct: 10, atk: 1 }, 4: { pct: 20, atk: 2 } },              /* the stat layer by enemy age (PE_IMP.T.berserker when present) */
    garMul: { 2: 1, 3: 1.25, 4: 1.5 },                                     /* garrison size by age */
    maxStrength: { 2: 1, 3: 1.1, 4: 1.2 },                                 /* raidMaxStrength multiplier by age */
    garMax: 60,                                                            /* the largest garrison after the age multiplier */
    ups: ['cavalier', 'halberdier', 'plate', 'arbalester'],                /* the Imperial upgrades team 1 owns (the real PE_IMP.UPG ids) */
    siegeMinMen: 6,
    arqCivs: ['spa', 'por', 'hre', 'ita'],
    arqN: { 1: 0, 2: 0, 3: 2, 4: 4 },
    camp: { base: 0.75, perPower: 1 / 90, min: 0.8, max: 2.2, perAge: 0.1 }   /* camp strength by the player's power (docs/RAIDS.md "Camp strength") */
  };
  X.K = K; X.over = {};
  /* DIFFICULTY (docs/DIFFICULTY.md): ONE table. Every row is read at the moment something spawns or rolls (raids, garrisons, rosters, stat layer): changing the level takes effect for the NEXT ones, nothing on the map is reset.
     strength: counts of a force and the raid budget; ageOff: the enemy's age against yours (min Feudal; hamlets / camps keep their one-age backwater lag on top); ahead: towns of tier 3+ field the NEXT age when you are Castle+;
     garMul: garrison size; stat: the per-age stat layer (0 = none, 1.5 = half again); raidFreq: raid probability; firstRaidMin: minutes added before the first raid roll; warnAdd: seconds on every raid warning
     (raids, Vikings, Saracens); siege: multiplier on the siege pieces of the big raids; regrow: garrison regrow time (< 1 = reinforced faster). Remote config enemy_age_scale / enemy_strength_mul stay global multipliers on top. */
  /* geo: WHERE the enemies are (docs/FORTIFIED_TOWNS.md "Enemy settlement distance by difficulty"), in km from home. Read once at world creation, so
     changing the level or a remote override never moves a world that already exists (the plan is static). 0 = "keep the old rule".
     fortFirstKm / fort3MinKm are read by PE_REALM.plan at every level. The other placement keys are read only at Hard (geoPlace): the baked map IS
     the Easy / Medium world, and the owner's rule of 2026-11-27 is that those two levels keep exactly today's towns and camps. */
  var LEVELS = {
    easy:   { strength: 0.6, ageOff: -1, ahead: 0, garMul: 0.7, stat: 0,   raidFreq: 0.6,  firstRaidMin: 6, warnAdd: 30,  siege: 0,   regrow: 1.3,
              geo: { fortFirstKm: 120, hostileFirstKm: 70, campFirstKm: 41, tierFactor: 1,   capitalKm: 0,   fort3MinKm: 120 } },
    medium: { strength: 1,   ageOff: 0,  ahead: 0, garMul: 1,   stat: 1,   raidFreq: 1,    firstRaidMin: 0, warnAdd: 0,   siege: 1,   regrow: 1,
              geo: { fortFirstKm: 80,  hostileFirstKm: 45, campFirstKm: 30, tierFactor: 0.6, capitalKm: 350, fort3MinKm: 100 } },
    hard:   { strength: 1.5, ageOff: 0,  ahead: 1, garMul: 1.3, stat: 1.5, raidFreq: 1.35, firstRaidMin: 0, warnAdd: -20, siege: 1.5, regrow: 0.7,
              geo: { fortFirstKm: 50,  hostileFirstKm: 30, campFirstKm: 25, tierFactor: 0.4, capitalKm: 250, fort3MinKm: 60 } }
  };
  X.LEVELS = LEVELS;
  var ADAPT = { floor: 0.7, cap: 1.35, step: 0.05, everySec: 300, gain: 0.35, smooth: 0.7, decay: 0.02, minWarn: 20,
    par: { vill0: 6, villPerMin: 1.5, villMax: 70, castleMin: 14, imperialMin: 30 }, w: { raid: 0.35, eco: 0.3, age: 0.2, idle: 0.15, mmr: 0.2 },   /* mmr: the hidden local rating (ratinglocal.js), only once it is confident; absent = the four signals as before */
    seedMax: 0.6 };                                                /* a new world starts at most this far along the score from the rating (multiplier 0.79 .. 1.21) */
  X.ADAPT = ADAPT;
  var DF = { level: 'medium', ad: null, mul: 1, score: 0, t: 0, rn: 0, hist: [] }, subs = [];   /* ad: null = the level's default (on for Easy / Medium, off for Hard) */
  X.DF = DF;
  function ls(f) { try { return f(root.localStorage); } catch (_) { return null; } }
  function cfgBool(k, d) { var v; try { if (root.PE_CFG) v = root.PE_CFG.get(k); } catch (_) {} return typeof v === 'boolean' ? v : d; }
  X.uiOn = function () { return cfgBool('difficulty_ui', true); };   /* remote kill switch: off = Medium, no adaptive, no chips */
  X.levelKey = function () { var l = X.over.level || DF.level; return X.uiOn() && LEVELS[l] ? l : 'medium'; };
  X.L = function () { return LEVELS[X.levelKey()]; };
  /* the geography row of a level, remote `geo_<key>` overrides on top (0 = no override). PURE apart from PE_CFG. */
  X.geo = function (lvl) {
    var row = LEVELS[lvl || X.levelKey()] || LEVELS.medium, g = Object.assign({}, row.geo);
    Object.keys(g).forEach(function (k) { var v = cfgNum('geo_' + k, 0); if (v > 0) g[k] = v; });
    return g;
  };
  /* the placement keys in force: Hard only (null elsewhere). PE_REALM.plan and PE_ENC.placeAll/PE_RENC.init keep Easy and Medium on the baked map. */
  X.geoPlace = function () { return X.levelKey() === 'hard' ? X.geo() : null; };
  X.adaptive = function () { if (!X.uiOn()) return false; var a = X.over.adaptive !== undefined ? X.over.adaptive : DF.ad; return a === null || a === undefined ? X.levelKey() !== 'hard' : !!a; };
  X.adaptMul = function () { return X.adaptive() ? (X.over.adaptMul !== undefined ? X.over.adaptMul : DF.mul) : 1; };
  X.onChange = function (f) { if (typeof f === 'function') subs.push(f); };
  function fire() { subs.slice().forEach(function (f) { try { f(); } catch (_) {} }); }
  function remember() { ls(function (L) { L.setItem('pe_diff', JSON.stringify({ level: DF.level, ad: DF.ad })); }); }
  X.setLevel = function (l) { if (!LEVELS[l]) return false; DF.level = l; remember(); fire(); try { if (root.PE_FORT && PE_FORT.restamp) PE_FORT.restamp(); } catch (_) {} return true; };   /* fortify.js: the men on the map keep their roster across the new level (its age must not read as an old one) */
  X.setAdaptive = function (b) { DF.ad = b === null || b === undefined ? null : !!b; remember(); fire(); return true; };
  X.remembered = function () { var o = ls(function (L) { return JSON.parse(L.getItem('pe_diff') || 'null'); }); return o && LEVELS[o.level] ? { level: o.level, ad: o.ad === true || o.ad === false ? o.ad : null } : { level: 'medium', ad: null }; };
  X.mmrSignal = function (lv) { var L = root.PE_RATING_LOCAL; try { return L && L.signal ? L.signal(lv || X.levelKey()) : null; } catch (_) { return null; } };   /* the hidden local rating as a skill signal in [-1, 1] (null: no rating yet / kill switch rating_local off) */
  X.fresh = function () {
    var r = X.remembered(); DF.level = r.level; DF.ad = r.ad; DF.mul = 1; DF.score = 0; DF.t = 0; DF.rn = 0; DF.hist = [];
    var s = X.mmrSignal(r.level); if (typeof s === 'number') { DF.score = clampn(s, -ADAPT.seedMax, ADAPT.seedMax); DF.mul = clampn(1 + ADAPT.gain * DF.score, ADAPT.floor, ADAPT.cap); }   /* a new world starts near the level the rating suggests (Easy / Medium / Hard tables untouched) */
    fire();
  };   /* a new world: the remembered choice, a neutral adaptive state */
  X.exportState = function () { return { v: 1, level: DF.level, ad: DF.ad, mul: Math.round(DF.mul * 1e4) / 1e4, score: Math.round(DF.score * 1e4) / 1e4, t: DF.t ? Math.max(0, Math.round((typeof time === 'number' ? time : 0) - DF.t)) : 0,   /* seconds since the last update (the game clock restarts with the load) */ rn: DF.rn, hist: DF.hist.slice(-12) }; };
  X.restore = function (o) {   /* an old save has none: Medium, adaptive by default */
    if (!o || o.v !== 1) { DF.level = 'medium'; DF.ad = null; DF.mul = 1; DF.score = 0; DF.t = 0; DF.rn = 0; DF.hist = []; fire(); return; }
    DF.level = LEVELS[o.level] ? o.level : 'medium'; DF.ad = o.ad === true || o.ad === false ? o.ad : null;
    DF.mul = clampn(+o.mul || 1, ADAPT.floor, ADAPT.cap); DF.score = clampn(+o.score || 0, -1, 1); DF.t = (+o.t > 0 && typeof time === 'number') ? time - Math.min(+o.t, ADAPT.everySec) : 0; DF.rn = o.rn | 0; DF.hist = Array.isArray(o.hist) ? o.hist.slice(-12) : []; fire();
  };
  /* what each age adds to the civ's Feudal table, by tier (MS = the civ's mounted shooter: England mlong, Spain jn, the rest mxbow) */
  var ADD = {
    3: { 1: { pike: 1, knight: 1, archer: 1 }, 2: { pike: 1, archer: 1, knight: 1 }, 3: { knight: 2, MS: 1, archer: 1 }, 4: { knight: 3, MS: 2, archer: 2, swords: 2 } },
    4: { 1: { pike: 1, knight: 2, archer: 1, swords: 1 }, 2: { pike: 1, archer: 1, swords: 1, knight: 2 }, 3: { knight: 3, MS: 2, archer: 2, swords: 2, pike: 1 }, 4: { knight: 5, MS: 3, archer: 3, swords: 3, pike: 2 } }
  };
  X.ADD = ADD;
  var WL = { swords: 1, archer: 1, pike: 1, hob: 1, knight: 1, mxbow: 1, mlong: 1, jn: 1, mhc: 1, arquebusier: 1, vaxe: 1, varangian: 1, normanknight: 1, condottiero: 1, gcb: 1, ram: 1, mangonel: 1, springald: 1 };
  var COVER = { knight: 'cavalier', pike: 'halberdier' };   /* the lines without an age row whose Imperial stats come from the real upgrade (the swords / archer lines get theirs from the age rows + Plate / Arbalester) */
  var BZ = { berserker: 1, highlander: 1 };
  var ROWS = { swords: 1, archer: 1, hob: 1, mxbow: 1, mlong: 1, jn: 1 };   /* the lines the player's own age already toughens (CIV rows via AGE[1], lcHp): no generic layer on top */
  function clampn(v, a, b) { return v < a ? a : v > b ? b : v; }
  function cfgNum(k, d) { var v; try { if (root.PE_CFG) v = root.PE_CFG.get(k); } catch (_) {} return typeof v === 'number' && isFinite(v) ? v : d; }
  X.scale = function () { return X.over.scale !== undefined ? X.over.scale : cfgNum('enemy_age_scale', 1); };
  X.mulG = function () { var m = X.over.mul !== undefined ? X.over.mul : cfgNum('enemy_strength_mul', 1); return (m > 0 ? m : 1) * X.adaptMul(); };   /* remote multiplier x the hidden adaptive one: garrisons */
  X.mul = function () { return X.mulG() * X.L().strength; };                                                                                      /* ... x the level's strength: counts of a force, the raid budget */
  function imp() { return root.PE_IMP; }
  function rows() { var b = imp() && imp().T && imp().T.berserker; return b && b[3] && b[4] ? { 3: b[3], 4: b[4] } : K.stat; }
  function inWorld() { try { return !!(root.PE_ROAM && root.PE_ROAM.active); } catch (_) { return false; } }
  X.active = function () { try { return X.scale() > 0 && inWorld() && !!(imp() && imp().on()); } catch (_) { return false; } };   /* only the open world itself (a village / battle instance has its own foe: test_imperial): never a skirmish, a campaign mission or the tutorial, whatever IMPERIAL_ON says */
  function playerAge() { try { return clampn(AGE[0] | 0, 2, 4); } catch (_) { return 2; } }
  X.shift = function (a) { return X.active() ? clampn(a + X.L().ageOff, 2, 4) : a; };
  X.age = function () { if (!X.active()) return 2; return X.shift(playerAge()); };   /* the enemy team's age: yours, shifted by the level (Easy: one behind) */
  X.ctx = null;   /* set around a garrison roster ({ rank }) and a raid ({ full }): only a tier-1 HAMLET or a tier-1 bandit camp (no context) is a backwater */
  X.effAge = function (tier, age, rank, full) {
    var a = age === undefined ? X.age() : age, back = tier <= K.lagTier && !full && !(rank && rank !== 'hamlet');
    if (back) return Math.max(2, a - (rank === 'hamlet' ? K.hamletLag : K.lag));
    if (age === undefined && X.active() && X.L().ahead && playerAge() >= 3 && tier >= 3) return Math.min(4, a + 1);   /* Hard: the big realms are a step ahead */
    return a;
  };
  X.raidTier = function (tier, age, n) { if (!X.active() || n <= 2) return tier; age = X.shift(age); return clampn(Math.max(tier, age - 1), 1, Math.min(4, age)); };   /* a raid on you is at least tier 2 in the Castle Age and tier 3 in the Imperial one, whatever the distance of its camp (the first two raids stay as they were) */

  /* ---------------------------------------------------------------- PURE: the roster ---------------------------------------------------------------- */
  function ms(civ) { return civ === 'eng' ? 'mlong' : civ === 'spa' ? 'jn' : 'mxbow'; }
  function scaleCounts(out, m) { if (m === 1) return out; Object.keys(out).forEach(function (k) { out[k] = Math.max(1, Math.round(out[k] * m)); }); return out; }
  /* base = PE_ENC.banditForce(tier, civ) (the Feudal table); ea = the enemy age used for this place (2 = unchanged); o = { mul, arqCivs } */
  X.compose = function (base, tier, civ, ea, o) {
    o = o || {}; var out = Object.assign({}, base), t = clampn(Math.round(tier) || 1, 1, 4), m = o.mul || 1, c = civ || 'default';
    if (ea >= 3) {
      var add = ADD[Math.min(4, ea)][t];
      Object.keys(add).forEach(function (k) { var ty = k === 'MS' ? ms(c) : k; out[ty] = (out[ty] || 0) + add[k]; });
      if (ea >= 4 && (o.arqCivs || K.arqCivs).indexOf(c) >= 0 && K.arqN[t]) {
        var take = Math.min(K.arqN[t], Math.max(0, (out.archer || 0) - 1)); if (take > 0) { out.archer -= take; out.arquebusier = (out.arquebusier || 0) + take; }
      }
    }
    return scaleCounts(out, m);
  };
  /* PURE: the garrison size for the age (the realm's own size x the age multiplier x strength mul) */
  X.garrisonOf = function (n, ea, mul, max) { return Math.max(1, Math.min(max || K.garMax, Math.round(n * (K.garMul[clampn(ea, 2, 4)] || 1) * (mul || 1)))); };
  X.raidMaxStrength = function (age, base) { if (!X.active()) return base; return base * (K.maxStrength[X.shift(clampn(age, 2, 4))] || 1) * X.mul(); };
  /* the player's power, the same number the raid budget is built from (PE_RAID.defenceValue: the Town Center, walls, towers, castles, garrisons and soldiers at home) */
  X.playerPower = function () { try { return root.PE_RAID && root.PE_RAID.defenceValue ? root.PE_RAID.defenceValue() : 0; } catch (_) { return 0; } };
  /* PURE. Camp strength by the player's power and age (owner 2026-11-23). A camp answers an army, not a timetable: an empty village still meets a real
     camp (the floor keeps it honest), a strong one meets a bigger. Returns a multiplier for the counts of the camp's roster. */
  X.campMul = function (power, age, o) {
    o = o || K.camp; var p = Math.max(0, isFinite(power) ? power : 0), a = clampn(age | 0 || 2, 2, 4);
    var m = clampn(o.base + p * o.perPower, o.min, o.max) * (1 + o.perAge * (a - 2));
    return Math.round(clampn(m, o.min, o.max) * 100) / 100;
  };
  /* the average unit is about this much stronger (sqrt of HP x damage) with the layer: used by the away resolver */
  X.powerMul = function (age) { age = X.shift(age); var s = X.active() ? X.L().stat : 0; if (!s || age < 3) return 1; var r = rows()[clampn(age, 3, 4)]; return Math.sqrt((1 + s * r.pct / 100) * (1 + s * r.atk / 8)); };

  /* ---------------------------------------------------------------- the runtime hooks ---------------------------------------------------------------- */
  function haveSet(t) { try { return typeof DIR_UNIT !== 'undefined' && !!DIR_UNIT[t]; } catch (_) { return false; } }
  X.roster = function (base, tier, civ) {
    if (!X.active()) return base;
    var c = X.ctx || {}, ea = X.effAge(tier, undefined, c.rank, c.full), m = X.mul();
    if (c.camp) m *= X.campMul(X.playerPower(), X.age());   /* roamenc.js forceOf: a camp answers the army in front of it, not a fixed Feudal table */
    var out = X.compose(base, tier, civ, ea, { mul: m });
    if (out.arquebusier) {
      if (!haveSet('arquebusier')) { try { imp().loadArq && imp().loadArq(); } catch (_) {} out.archer = (out.archer || 0) + out.arquebusier; delete out.arquebusier; }
    }
    return out;
  };
  X.garrison = function (n, tier, rank) { return X.active() ? X.garrisonOf(n, X.effAge(tier, undefined, rank), X.mulG() * X.L().garMul) : n; };
  X.raidFreq = function () { return X.active() ? X.L().raidFreq * X.adaptMul() : 1; };               /* raid probability multiplier (raid.js raidP) */
  X.firstRaidSec = function () { return X.active() ? X.L().firstRaidMin * 60 : 0; };                  /* the first raid roll is this much later */
  X.warnAdd = function (sec) { return X.active() ? Math.max(ADAPT.minWarn, sec + X.L().warnAdd) : sec; };   /* every raid / Viking / Saracen warning */
  X.forRaid = function (tier, civ) { var o = X.ctx; X.ctx = { full: true }; try { return root.PE_ENC.banditForce(tier, civ); } finally { X.ctx = o; } };
  /* a siege piece for the big raids of a realm at war (src.kind 'realm'); returns a NEW roster */
  X.addSiege = function (roster, src, tier, age) {
    var out = Object.assign({}, roster), men = 0; Object.keys(out).forEach(function (k) { men += out[k]; });
    age = X.shift(age); var sm = X.active() ? X.L().siege : 1;
    if (!X.active() || !sm || !src || src.kind !== 'realm' || age < 3 || tier < 2 || men < K.siegeMinMen) return out;
    if (haveSet('ram')) out.ram = (out.ram || 0) + Math.max(1, Math.round((tier >= 4 ? 2 : 1) * sm));
    if (age >= 4 && tier >= 3 && haveSet('mangonel')) out.mangonel = (out.mangonel || 0) + Math.max(1, Math.round((tier >= 4 ? 2 : 1) * sm));
    return out;
  };

  /* ---------------------------------------------------------------- the stat layer (read by imperial.js dHp / dAtk for team 1) ---------------------------------------------------------------- */
  function covered(type, age) { return age >= 4 && !!COVER[type] && !!(imp() && imp().grant); }
  X.hpAt = function (type, age) {
    if (age < 3 || !WL[type] || BZ[type] || ROWS[type] || covered(type, age) || typeof DEFS === 'undefined' || !DEFS[type]) return 0;
    return Math.round(DEFS[type].hp * rows()[Math.min(4, age)].pct / 100 * (X.active() ? X.L().stat : 1));
  };
  X.hp = function (type) { return X.active() ? X.hpAt(type, X.age()) : 0; };
  X.atk = function (type) { var a = X.age(); if (a < 3 || !X.active() || !WL[type] || BZ[type] || ROWS[type] || covered(type, a)) return 0; return Math.round(rows()[Math.min(4, a)].atk * X.L().stat); };
  X.ups = function () { return K.ups.slice(); };
  /* ---------------------------------------------------------------- ADAPTIVE (hidden multiplier on top of the level) ---------------------------------------------------------------- */
  /* PURE. sig = { raid, eco, age, idle } each in [-1, 1] or null (no data). skill = the weighted mean of what is known; the score follows it smoothly; the target multiplier is 1 + gain x score, clamped to
     [floor, cap]; the multiplier moves at most +-step per update toward it, and drifts back to 1 by `decay` when the skill is about neutral (nothing is happening). */
  X.adaptNext = function (mul, score, sig, A) {
    A = A || ADAPT; var w = 0, s = 0;
    Object.keys(A.w).forEach(function (k) { var v = sig && sig[k]; if (typeof v === 'number' && isFinite(v)) { w += A.w[k]; s += A.w[k] * clampn(v, -1, 1); } });
    var skill = w > 0 ? s / w : 0, sc = clampn(A.smooth * score + (1 - A.smooth) * skill, -1, 1), tgt = clampn(1 + A.gain * sc, A.floor, A.cap), nm;
    if (w === 0 || Math.abs(skill) < 0.05) nm = mul + clampn(1 - mul, -A.decay, A.decay);
    else nm = mul + clampn(tgt - mul, -A.step, A.step);
    return { mul: clampn(nm, A.floor, A.cap), score: sc, skill: skill };
  };
  function countVill() { var n = 0; eachUnit(function (u) { if (u.team === 0 && u.type === 'vill' && !u.dead) n++; }); return n; }
  X.signals = function () {   /* the signals the game has: raid outcomes, villagers against a par for the minute, age against a par, idle villagers */
    var P = ADAPT.par, min = (typeof time === 'number' ? time : 0) / 60, sg = { raid: null, eco: null, age: null, idle: null, mmr: null };
    try { var h = root.PE_RAID && root.PE_RAID.history ? root.PE_RAID.history() : [], fresh = h.filter(function (e) { return e.n > DF.rn; });
      if (fresh.length) { sg.raid = fresh.reduce(function (a, e) { return a + (e.out === 'repelled' ? 1 : e.out === 'breached' ? -1 : 0); }, 0) / fresh.length; DF.rn = Math.max(DF.rn, fresh.reduce(function (m, e) { return Math.max(m, e.n); }, 0)); } } catch (_) {}
    sg.mmr = X.mmrSignal(); var v = countVill(), par = Math.min(P.villMax, P.vill0 + P.villPerMin * min); sg.eco = clampn((v - par) / Math.max(1, par), -1, 1);
    var exp = min < P.castleMin ? 2 : min < P.imperialMin ? 3 : 4; sg.age = clampn((playerAge() - exp) * 0.6, -1, 1);
    try { var idle = root.PE_HOME && root.PE_HOME.idleList ? root.PE_HOME.idleList().length : 0; var live = 0; try { units.forEach(function (u) { if (u.team === 0 && u.type === 'vill' && !u.dead && !u.garrisoned && u.order && u.order.type === 'idle' && !u.job) live++; }); } catch (_) {}
      sg.idle = clampn(0.5 - 2 * (idle + live) / Math.max(1, v), -1, 0.5); } catch (_) {}
    return sg;
  };
  function adaptTick() {
    if (!X.adaptive() || typeof time !== 'number') return;
    if (!DF.t) { DF.t = time; return; }
    if (time - DF.t < ADAPT.everySec) return;
    DF.t = time; var sg = X.signals(), r = X.adaptNext(DF.mul, DF.score, sg);
    DF.mul = r.mul; DF.score = r.score; DF.hist.push([Math.round(time / 60), Math.round(r.skill * 100) / 100, Math.round(r.mul * 1000) / 1000]); if (DF.hist.length > 12) DF.hist.shift();
  }
  var last = null, lastLv = null, driven = false;
  function eachUnit(fn) {
    try { units.forEach(fn); } catch (_) {}
    try { var st = root.PE_WINDOW && root.PE_WINDOW.state && root.PE_WINDOW.state(); if (st && st.dormant) st.dormant.forEach(function (r) { r.units.forEach(fn); }); } catch (_) {}
  }
  var LIGHT = { hob: 1, mxbow: 1, mlong: 1, jn: 1 };
  function rowHp(type, a) {   /* what team 1's AGE[1] = a gives this type through the game's own rows: the civ's archer / sword rows and the light cavalry's HP */
    var s = AGE[1], r = 0;
    try { AGE[1] = a; if (type === 'archer') r += civ(1, 'archerHp', 0); else if (type === 'swords') r += swLine(1, 'swordsHp', 0); var lc = imp() && imp().T && imp().T.lightCav && imp().T.lightCav[Math.min(4, a)]; if (LIGHT[type] && lc) r += lc.hp; } catch (_) {} finally { AGE[1] = s; }
    return r;
  }
  function bump(from, to) {   /* existing team-1 men take the difference in place (the sleeping ones too) */
    eachUnit(function (u) {
      if (u.team !== 1 || u.dead || u.hero || u.leader) return;
      var d = X.hpAt(u.type, to) - X.hpAt(u.type, from) + rowHp(u.type, to) - rowHp(u.type, from); if (!d) return;
      u.hp = Math.max(1, u.hp + d); u.maxhp = Math.max(1, u.maxhp + d);
    });
  }
  function grant(bumpIn) { try { return imp() && imp().grant && X.L().stat > 0 ? imp().grant(1, K.ups, bumpIn) : 0; } catch (_) { return 0; } }
  function menRefresh() {   /* the towns' planned garrison size follows the age (the Attack sheet, forcePower) */
    try { var RL = root.PE_REALM; if (!RL || !RL.towns || !RL.__enemyAge) return; RL.towns().forEach(function (t) { var gt = t.gt || t.tier; if (t.__m0 === undefined) t.__m0 = RL.__enemyAge.call(RL, t.rank, gt); t.men = X.active() ? X.garrisonOf(t.__m0, X.effAge(gt, undefined, t.rank), X.mul()) : t.__m0; }); } catch (_) {}
  }
  /* called by the 0.5 s tick and by tests: team 1's age follows the player's (AGE[1], so the civ's own Crossbowman / Long Swordsman / Two-Handed rows, ranges, names and sprites apply to the enemy like to a player of that age;
     nothing in the open world reads AGE[1] otherwise: aiThink needs a team-1 Town Center); a cheat jump 2 -> 4 too; a loaded game re-owns the Imperial upgrades (not saved: no HP bump, the saved men have it);
     the kill switch (or leaving the world) hands team 1 back to Feudal. */
  X.sync = function () {
    if (!X.active()) {
      if (driven) { driven = false; try { AGE[1] = 2; imp().ungrant(1, K.ups); } catch (_) {} menRefresh(); }
      last = null; lastLv = null; return;
    }
    var a = X.age(), first = last === null, lv = X.levelKey();
    if (first) { last = a; lastLv = lv; driven = true; try { AGE[1] = a; } catch (_) {} menRefresh(); if (a >= 4) { grant(false); try { imp().loadArq && imp().loadArq(); } catch (_) {} } return; }
    if (lv !== lastLv) {   /* the level changed in the Settings: the next spawns follow it; nothing on the map is touched (no HP bump) */
      lastLv = lv; last = a; try { AGE[1] = a; } catch (_) {}
      try { if (root.PE_FORT && PE_FORT.restamp) PE_FORT.restamp(); } catch (_) {}   /* fortify.js: the new level's age must not read as an old roster (the men already on the map keep theirs) */
      try { if (a >= 4) grant(false); else imp().ungrant(1, K.ups); } catch (_) {}
      menRefresh(); return;
    }
    if (a !== last) {
      var old = last; last = a; bump(old, a); try { AGE[1] = a; } catch (_) {}
      if (a >= 4) { grant(true); try { imp().loadArq && imp().loadArq(); } catch (_) {} } else if (old >= 4) { try { imp().ungrant(1, K.ups); } catch (_) {} }
      menRefresh(); return;
    }
    if (a >= 4) grant(false);
    adaptTick();
  };
  X.tick = X.sync;
  X.reset = function () { last = null; };
  if (root.setInterval && root.document) root.setInterval(function () { try { X.sync(); } catch (_) {} }, 500);

  /* ---------------------------------------------------------------- wiring (browser only: the unit tests drive the pure part) ---------------------------------------------------------------- */
  var ENC = root.PE_ENC;
  if (ENC && typeof ENC.banditForce === 'function' && !ENC.__enemyAge) {
    var orig = ENC.banditForce;
    ENC.__enemyAge = orig;
    ENC.banditForce = function (tier, civ, gentle) {
      var base = orig.apply(this, arguments);
      return gentle ? base : X.roster(base, tier, civ);
    };
  }
  var RL = root.PE_REALM;
  if (RL && typeof RL.garrisonSize === 'function' && !RL.__enemyAge) {
    var og = RL.garrisonSize;
    RL.__enemyAge = og;
    RL.garrisonSize = function (rank, tier, k) { return X.garrison(og.call(this, rank, tier, k), Math.max(1, Math.min(4, tier | 0 || 1)), rank); };
    var ogr = RL.regrowDue;
    if (typeof ogr === 'function') RL.regrowDue = function (cl, nowMs, k) { var kk = k || RL.K, m = X.active() ? X.L().regrow : 1; return m === 1 ? ogr.call(this, cl, nowMs, k) : ogr.call(this, cl, nowMs, Object.assign({}, kk, { realmRegrowMin: kk.realmRegrowMin * m })); };   /* the level: Hard reinforces faster, Easy slower */
    var orr = RL.garrisonRoster;
    RL.garrisonRoster = function (rank, tier, civ, k) { var o = X.ctx; X.ctx = { rank: rank }; try { return orr.apply(this, arguments); } finally { X.ctx = o; } };
  }
  root.PE_ENEMY = X;
  if (typeof module !== 'undefined' && module.exports) module.exports = X;
})(typeof window !== 'undefined' ? window : this);
