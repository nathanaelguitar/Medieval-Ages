/* Portugal (civ 'por'; owner 2026-11-22: "add all the new civs to the game too"). Classic script, loaded after imperial.js and hre.js.
 * The civ row itself (voice 'pt', unique unit, Age of Discovery scout sight) is CIV.por in index.html, with its name, arms and picker entries; the open-world side is in the
 * per-civ tables of homepick.js (start region 15), roam.js / overworld.js / encounters.js (HOME pt-evora), realm.js (region 15 is Portugal's own roster, no longer Spain's)
 * and diplomacy.js (Portugal is its own realm row, friendly with England and Spain). The gunpowder accuracy rows (S tier) were already in gunacc.js. This file adds the unit:
 *
 *   ARCABUZEIRO (arc)   Portugal's unique unit, trained at the CASTLE from the Castle Age (CIV.por.unique, like the Conquistador and the Doppelsoldner): the Portuguese foot
 *                       arquebusier, a whole age before every other civ gets the arquebus at the Barracks in the Imperial Age (imperial.js ARQ.civs also lists 'por', so the
 *                       Barracks arquebusier still comes in the Imperial Age). Art = the arquebusier set (manifest_arquebusier.js, loaded lazily the first time a team is
 *                       Portuguese; until it decodes the on-foot hand-cannoneer set mhcf draws him). He shoots with the ARQUEBUS class of gunacc.js (S tier: 0.95), a quicker
 *                       match than the hand cannon (gunLag 0.20 s against 0.26, reload 3.2 s against 3.4) and the ball ignores mail and plate like the hand cannon's (x1.5 vs
 *                       knights and men-at-arms). Frailer than a swordsman and no faster than the other foot gunners: the edge is range and accuracy, not hit points.
 *   AGE OF DISCOVERY    CIV.por.scoutSight: a Portuguese Hobelar sees 2 tiles further (sightOf in index.html; the fog and the scout engine both use it), the one small civ bonus.
 * PE_POR.K holds the numbers. No audio: the Portuguese voice bank (audio/voice_pt_bank.js) loads through civ(0, 'voice'). */
(function (root) {
  'use strict';
  var K = { arc: { hp: 70, atk: 16, rng: 4.5, cdr: 3.2, spd: 2.2, cost: { w: 70, g: 90 }, t: 14, gunLag: 0.20 }, scoutSight: 2 };
  var X = { K: K, ready: false, loading: false };
  function sets() { return root.POCKET_EMPIRES_SPRITES || {}; }
  function register() {   /* the tables loadArt() builds for a directional set, for a manifest that arrived after it ran (the pattern of treb.js); idempotent */
    var M = sets(), n = 0, SET = 'arquebusier';
    for (var k in M) {
      if (k.indexOf(SET + '_') !== 0) continue;
      var v = M[k]; n++;
      if (v.group === 'animation' && Array.isArray(v.files)) {
        if (!ANIM[k] && /_d\d$/.test(k)) ANIM[k] = { fps: v.fps || 6, keys: v.files.map(function (f) { return f.replace(/\.png$/, ''); }), loop: v.loop !== false, impact: v.impact_frame || 0, frames: null, dir: true, ready: false };
      } else if (v.file && !SPRM[k]) { SPRM[k] = [v.file, v.fp_w, v.fp_cx, v.fp_cy, v.w, v.h]; }
    }
    return n;
  }
  function wire() {   /* the set: the arquebusier art when it is decoded, the on-foot hand cannoneer (eager) until then */
    var S = sets();
    try { if (S.arquebusier && !ANIM['arquebusier_blue_idle_d0']) register(); } catch (_) {}
    try { DIR_UNIT.arc = S.arquebusier ? 'arquebusier' : S.mhcf ? 'mhcf' : 'archer'; } catch (_) {}
    try { MS_ON.arc = true; } catch (_) {}
  }
  function need() { try { return typeof TEAM_CIV !== 'undefined' && (TEAM_CIV[0] === 'por' || TEAM_CIV[1] === 'por'); } catch (_) { return false; } }
  X.ensure = function () {   /* the lazy manifest: only once a Portuguese team exists (the player's, the AI's or a realm's) */
    if (!X.ready || !need()) return;
    if (sets().arquebusier) { wire(); return; }
    if (X.loading) return; X.loading = true;
    try { var s = document.createElement('script'); s.src = 'sprites/manifest_arquebusier.js'; s.onload = function () { wire(); try { refreshPanel(true); } catch (_) {} }; document.head.appendChild(s); } catch (_) {}
  };
  function init() {
    if (typeof DEFS === 'undefined' || typeof DIR_UNIT === 'undefined' || typeof CIV === 'undefined') return false;
    var a = K.arc;
    DEFS.arc = { name: 'Arcabuzeiro', hp: a.hp, atk: a.atk, rng: a.rng, cdr: a.cdr, spd: a.spd, ranged: true, gun: true, gunLag: a.gunLag, cost: a.cost, t: a.t, minAge: 3, at: 'castle' };
    BONUS.arc = Object.assign({}, BONUS.mhc);                      /* the ball ignores mail and plate: x1.5 against knights and men-at-arms */
    try { SIGHT.arc = SIGHT.mhc || 7; } catch (_) {}
    try { ICON.arc = ICON.mhc || ICON.swords; } catch (_) {}
    try { HK.arc = 'Q'; } catch (_) {}                              /* the Castle page: Q the unique unit */
    if (CIV.por) { CIV.por.scoutSight = K.scoutSight; CIV.por.arquebus = true; }
    X.ready = true; wire(); X.ensure();
    return true;
  }
  /* a Portuguese team picked later (the civ picker, the roam start, the skirmish picker) calls setCivs: load the art then */
  try {
    var sc = root.setCivs;
    if (typeof sc === 'function' && !sc.__por) { var w = function () { var r = sc.apply(this, arguments); try { X.ensure(); } catch (_) {} return r; }; w.__por = true; root.setCivs = w; }
  } catch (_) {}
  X.init = init;
  root.PE_POR = X;
  init();
})(window);
