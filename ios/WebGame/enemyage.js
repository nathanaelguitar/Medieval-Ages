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
 *      powerMul(age) addSiege(roster,src,tier,age) hp(type) hpAt(type,age) atk(type) sync() tick() ups() */
(function (root) {
  'use strict';
  var X = {};
  var K = {
    lag: 1, lagTier: 1,                                                    /* tier <= lagTier places use age - lag (min Feudal): the backwater */
    stat: { 3: { pct: 10, atk: 1 }, 4: { pct: 20, atk: 2 } },              /* the stat layer by enemy age (PE_IMP.T.berserker when present) */
    garMul: { 2: 1, 3: 1.25, 4: 1.5 },                                     /* garrison size by age */
    maxStrength: { 2: 1, 3: 1.1, 4: 1.2 },                                 /* raidMaxStrength multiplier by age */
    garMax: 60,                                                            /* the largest garrison after the age multiplier */
    ups: ['cavalier', 'halberdier', 'plate', 'arbalester'],                /* the Imperial upgrades team 1 owns (the real PE_IMP.UPG ids) */
    siegeMinMen: 6,
    arqCivs: ['spa', 'por', 'hre', 'ita'],
    arqN: { 1: 0, 2: 0, 3: 2, 4: 4 }
  };
  X.K = K; X.over = {};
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
  X.mul = function () { var m = X.over.mul !== undefined ? X.over.mul : cfgNum('enemy_strength_mul', 1); return m > 0 ? m : 1; };
  function imp() { return root.PE_IMP; }
  function rows() { var b = imp() && imp().T && imp().T.berserker; return b && b[3] && b[4] ? { 3: b[3], 4: b[4] } : K.stat; }
  function inWorld() { try { return !!(root.PE_ROAM && root.PE_ROAM.active); } catch (_) { return false; } }
  X.active = function () { try { return X.scale() > 0 && inWorld() && !!(imp() && imp().on()); } catch (_) { return false; } };   /* only the open world itself (a village / battle instance has its own foe: test_imperial): never a skirmish, a campaign mission or the tutorial, whatever IMPERIAL_ON says */
  X.age = function () { if (!X.active()) return 2; try { return clampn(AGE[0] | 0, 2, 4); } catch (_) { return 2; } };
  X.ctx = null;   /* set around a garrison roster ({ rank }) and a raid ({ full }): only a tier-1 HAMLET or a tier-1 bandit camp (no context) is a backwater */
  X.effAge = function (tier, age, rank, full) { var a = age === undefined ? X.age() : age; return (tier <= K.lagTier && !full && !(rank && rank !== 'hamlet')) ? Math.max(2, a - K.lag) : a; };
  X.raidTier = function (tier, age, n) { return !X.active() || n <= 2 ? tier : clampn(Math.max(tier, age - 1), 1, Math.min(4, age)); };   /* a raid on you is at least tier 2 in the Castle Age and tier 3 in the Imperial one, whatever the distance of its camp (the first two raids stay as they were) */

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
  X.raidMaxStrength = function (age, base) { if (!X.active()) return base; return base * (K.maxStrength[clampn(age, 2, 4)] || 1) * X.mul(); };
  /* the average unit is about this much stronger (sqrt of HP x damage) with the layer: used by the away resolver */
  X.powerMul = function (age) { if (!X.active() || age < 3) return 1; var r = rows()[clampn(age, 3, 4)]; return Math.sqrt((1 + r.pct / 100) * (1 + r.atk / 8)); };

  /* ---------------------------------------------------------------- the runtime hooks ---------------------------------------------------------------- */
  function haveSet(t) { try { return typeof DIR_UNIT !== 'undefined' && !!DIR_UNIT[t]; } catch (_) { return false; } }
  X.roster = function (base, tier, civ) {
    if (!X.active()) return base;
    var c = X.ctx || {}, ea = X.effAge(tier, undefined, c.rank, c.full), out = X.compose(base, tier, civ, ea, { mul: X.mul() });
    if (out.arquebusier) {
      if (!haveSet('arquebusier')) { try { imp().loadArq && imp().loadArq(); } catch (_) {} out.archer = (out.archer || 0) + out.arquebusier; delete out.arquebusier; }
    }
    return out;
  };
  X.garrison = function (n, tier, rank) { return X.active() ? X.garrisonOf(n, X.effAge(tier, undefined, rank), X.mul()) : n; };
  X.forRaid = function (tier, civ) { var o = X.ctx; X.ctx = { full: true }; try { return root.PE_ENC.banditForce(tier, civ); } finally { X.ctx = o; } };
  /* a siege piece for the big raids of a realm at war (src.kind 'realm'); returns a NEW roster */
  X.addSiege = function (roster, src, tier, age) {
    var out = Object.assign({}, roster), men = 0; Object.keys(out).forEach(function (k) { men += out[k]; });
    if (!X.active() || !src || src.kind !== 'realm' || age < 3 || tier < 2 || men < K.siegeMinMen) return out;
    if (haveSet('ram')) out.ram = (out.ram || 0) + (tier >= 4 ? 2 : 1);
    if (age >= 4 && tier >= 3 && haveSet('mangonel')) out.mangonel = (out.mangonel || 0) + (tier >= 4 ? 2 : 1);
    return out;
  };

  /* ---------------------------------------------------------------- the stat layer (read by imperial.js dHp / dAtk for team 1) ---------------------------------------------------------------- */
  function covered(type, age) { return age >= 4 && !!COVER[type] && !!(imp() && imp().grant); }
  X.hpAt = function (type, age) {
    if (age < 3 || !WL[type] || BZ[type] || ROWS[type] || covered(type, age) || typeof DEFS === 'undefined' || !DEFS[type]) return 0;
    return Math.round(DEFS[type].hp * rows()[Math.min(4, age)].pct / 100);
  };
  X.hp = function (type) { return X.active() ? X.hpAt(type, X.age()) : 0; };
  X.atk = function (type) { var a = X.age(); if (a < 3 || !X.active() || !WL[type] || BZ[type] || ROWS[type] || covered(type, a)) return 0; return rows()[Math.min(4, a)].atk; };
  X.ups = function () { return K.ups.slice(); };
  var last = null, driven = false;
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
  function grant(bumpIn) { try { return imp() && imp().grant ? imp().grant(1, K.ups, bumpIn) : 0; } catch (_) { return 0; } }
  function menRefresh() {   /* the towns' planned garrison size follows the age (the Attack sheet, forcePower) */
    try { var RL = root.PE_REALM; if (!RL || !RL.towns || !RL.__enemyAge) return; RL.towns().forEach(function (t) { if (t.__m0 === undefined) t.__m0 = RL.__enemyAge.call(RL, t.rank, t.tier); t.men = X.active() ? X.garrisonOf(t.__m0, X.effAge(t.tier, undefined, t.rank), X.mul()) : t.__m0; }); } catch (_) {}
  }
  /* called by the 0.5 s tick and by tests: team 1's age follows the player's (AGE[1], so the civ's own Crossbowman / Long Swordsman / Two-Handed rows, ranges, names and sprites apply to the enemy like to a player of that age;
     nothing in the open world reads AGE[1] otherwise: aiThink needs a team-1 Town Center); a cheat jump 2 -> 4 too; a loaded game re-owns the Imperial upgrades (not saved: no HP bump, the saved men have it);
     the kill switch (or leaving the world) hands team 1 back to Feudal. */
  X.sync = function () {
    if (!X.active()) {
      if (driven) { driven = false; try { AGE[1] = 2; imp().ungrant(1, K.ups); } catch (_) {} menRefresh(); }
      last = null; return;
    }
    var a = X.age(), first = last === null;
    if (first) { last = a; driven = true; try { AGE[1] = a; } catch (_) {} menRefresh(); if (a >= 4) { grant(false); try { imp().loadArq && imp().loadArq(); } catch (_) {} } return; }
    if (a !== last) {
      var old = last; last = a; bump(old, a); try { AGE[1] = a; } catch (_) {}
      if (a >= 4) { grant(true); try { imp().loadArq && imp().loadArq(); } catch (_) {} } else if (old >= 4) { try { imp().ungrant(1, K.ups); } catch (_) {} }
      menRefresh(); return;
    }
    if (a >= 4) grant(false);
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
    var orr = RL.garrisonRoster;
    RL.garrisonRoster = function (rank, tier, civ, k) { var o = X.ctx; X.ctx = { rank: rank }; try { return orr.apply(this, arguments); } finally { X.ctx = o; } };
  }
  root.PE_ENEMY = X;
  if (typeof module !== 'undefined' && module.exports) module.exports = X;
})(typeof window !== 'undefined' ? window : this);
