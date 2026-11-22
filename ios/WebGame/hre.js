/* The Holy Roman Empire (civ 'hre'; owner 2026-11-21: "What about the HRE Doppelsoldner? Why haven't we added the HRE?"). Classic script, loaded after imperial.js.
 * The civ row itself (voice 'de', unique unit, gendarme / gothic / arquebus flags) is CIV.hre in index.html, with its name, arms and picker entries; the open-world side
 * is in the per-civ tables of homepick.js (start region 16), roam.js (HOME_ID de-ulm, FOE_DEF), overworld.js, realm.js and diplomacy.js (region 16 + Bohemia 20 = one realm).
 * This file adds the units:
 *   DOPPELSOLDNER (dop)   the Empire's unique unit, trained at the Castle from the Castle Age (CIV.hre.unique, like the Conquistador): a heavy two-handed Landsknecht
 *                         (c. 1500 double pay for the two-handed Zweihander); x1.5 against pikemen ("breaker of pike squares"). Art = the two_hander set.
 *   HAND CANNONEER (hcn)  the Empire's infantry gunner at the Castle (Castle Age): the dismounted Conquistador's gun on foot (the gun code path is generic: gun:true),
 *                         art = the on-foot hand cannoneer set (mhcf). Accuracy: GUNACC GUN_ACC_CIV.hre.hc 0.68 (Imperial arquebusier 0.90: gunacc.js, imperial.js ARQ.civs).
 *   Gothic Gendarme       imperial.js: CIV.hre.gothic renames the Gendarme and keeps a steel-grey plume until the set 'gendarme_gothic' is baked.
 * PE_HRE.acts() are the extra Castle buttons (index.html refreshPanel); PE_HRE.K the numbers. No audio here: the German voice bank loads through civ(0,'voice'). */
(function (root) {
  'use strict';
  var K = {
    dop: { hp: 85, atk: 14, rng: 1.1, cdr: 1.4, spd: 1.9, cost: { f: 70, g: 70 }, t: 14, vsPike: 1.5 },
    hcn: { hp: 75, atk: 17, rng: 4, cdr: 3.4, spd: 2.2, cost: { w: 70, g: 90 }, t: 14, gunLag: 0.26 }
  };
  var X = { K: K, ready: false };
  function sets() { return root.POCKET_EMPIRES_SPRITES || {}; }
  function init() {
    if (typeof DEFS === 'undefined' || typeof DIR_UNIT === 'undefined' || typeof CIV === 'undefined') return false;
    DEFS.dop = { name: 'Doppelsoldner', hp: K.dop.hp, atk: K.dop.atk, rng: K.dop.rng, cdr: K.dop.cdr, spd: K.dop.spd, cost: K.dop.cost, t: K.dop.t, minAge: 3, at: 'castle' };
    DEFS.hcn = { name: 'Hand Cannoneer', hp: K.hcn.hp, atk: K.hcn.atk, rng: K.hcn.rng, cdr: K.hcn.cdr, spd: K.hcn.spd, ranged: true, gun: true, gunLag: K.hcn.gunLag, cost: K.hcn.cost, t: K.hcn.t, minAge: 3, at: 'castle' };
    var S = sets();
    DIR_UNIT.dop = S.two_hander ? 'two_hander' : 'man_at_arms';   /* the Two-Handed Swordsman's set (manifest_two_hander.js): a Zweihander, sallet, brigandine, team sleeves */
    DIR_UNIT.hcn = S.mhcf ? 'mhcf' : 'archer';                    /* the hand cannoneer on foot (manifest_mhcf.js) */
    try { MS_ON.dop = true; MS_ON.hcn = true; } catch (_) {}
    BONUS.dop = { pike: K.dop.vsPike };
    BONUS.hcn = Object.assign({}, BONUS.mhc);                     /* the ball ignores mail and plate: x1.5 against knights and men-at-arms */
    try { SIGHT.dop = SIGHT.swords || 6; SIGHT.hcn = SIGHT.mhc || 7; } catch (_) {}
    try { ICON.dop = ICON.swords; ICON.hcn = ICON.mhc || ICON.swords; } catch (_) {}
    try { HK.dop = 'Q'; HK.hcn = 'W'; } catch (_) {}              /* the Castle page: Q the unique unit (as the Stable's Q is the mounted shooter), W the Hand Cannoneer */
    if (CIV.hre) { CIV.hre.gendarme = 1; CIV.hre.arquebus = true; }
    return X.ready = true;
  }
  X.acts = function () {   /* the Castle's extra button for an Empire player: the Hand Cannoneer (the Doppelsoldner is the civ's unique, listed by index.html) */
    if (!X.ready || typeof civ !== 'function' || typeof TEAM_CIV === 'undefined' || TEAM_CIV[0] !== 'hre' || !DEFS.hcn) return [];
    var c = K.hcn.cost; return [{ l: DEFS.hcn.name, s: DEFS.hcn.name, c: c.w + 'w ' + c.g + 'g', t: 'hcn', q: 1 }];
  };
  /* The Empire's unit TINT (owner 2026-11-21): red by default (index.html DEF_COL.hre, one line per civ); yellow and black are previews through the runtime mask tint
     (no new bakes): PE_HRE.setTint('gold' | 'black' | 'red', team = 0) sets TEAM_COL[team] to a tint name whose fill is registered in TINT_FILL, and the team's UI colours. */
  var ALT = (typeof TINT_ALT !== 'undefined') ? TINT_ALT : {};
  X.ALT = ALT;
  X.setTint = function (name, team) {
    team = team | 0; var a = ALT[name];
    if (typeof TEAM_COL === 'undefined') return false;
    if (a) { TINT_FILL[name] = a.fill; TEAM_COL[team] = name; TEAMC[team] = a.c; }
    else { TEAM_COL[team] = 'red'; TEAMC[team] = SIDE_C[1]; }
    return true;
  };
  X.init = init;
  root.PE_HRE = X;
  init();
})(window);
