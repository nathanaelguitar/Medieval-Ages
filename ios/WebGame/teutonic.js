/* teutonic.js: the Teutonic Knight at the open world's monasteries (owner queue item 48; docs/UNFINISHED.md).
 *   - hired for gold at a map monastery, one per house, from the Castle Age (the monk's mercenary offer starts there too);
 *     the map mode (livingroad.js) offers the same knight through encounters.js
 *   - a heavy foot knight with sword and shield: slower than a Long Swordsman, harder to kill, and not above the
 *     Berserker/Highlander tier, so single-player balance does not move
 *   - his war cry is the owner's Sassa take (voice_teutonic_bank.js, packed from soldier_de_attack_8_g11.wav);
 *     voice() in index.html plays it on an attack order and falls back to the civ's line when the bank is missing
 * The module follows viking.js / hre.js: register on PE_CONTENT so the multiplayer fingerprint settles DEFS first.
 */
(function (root) {
  'use strict';
  var K = {
    hp: 120, atk: 12, rng: 1.1, cdr: 1.1, spd: 1.8,   /* Long Swordsman 100/11/1.0/2.1; Doppelsoldner 85/14/1.4/1.9; Berserker 140/15/0.95/2.8 */
    cost: { f: 70, g: 80 },   /* the engine's price table; the open-world economy turns it into gold (185 at its 1.6 markup, rounded to 5) */
    t: 14,
    price: 185,               /* gold, one knight, at a monastery: the economy's own unit price, no camp markup */
    minAge: 3,                /* Castle Age: monasteries are Castle Age ground and the monk hire starts there too */
    perMonastery: 1           /* one knight-brother per house; conservative, and a rich army cannot buy a second army */
  };
  var X = { K: K, ready: false };
  function sets() { return root.POCKET_EMPIRES_SPRITES || {}; }
  function init() {
    if (typeof DEFS === 'undefined' || typeof DIR_UNIT === 'undefined') return false;
    if (!DEFS.teutonic) DEFS.teutonic = {
      name: typeof root.tr === 'function' ? root.tr('Teutonic Knight') : 'Teutonic Knight',
      hp: K.hp, atk: K.atk, rng: K.rng, cdr: K.cdr, spd: K.spd, cost: K.cost, t: K.t, minAge: K.minAge
    };
    var S = sets();
    DIR_UNIT.teutonic = S.longsword ? 'longsword' : 'man_at_arms';   /* the Castle Age man-at-arms set until a Teutonic set is baked */
    try { SIGHT.teutonic = SIGHT.swords || 5; } catch (_) {}
    try { ICON.teutonic = ICON.swords; } catch (_) {}
    /* no BONUS row: like the Berserker, Highlander and Doppelsoldner, a heavy foot soldier is not in the archer x3 table */
    return X.ready = true;
  }
  X.init = init;
  /* one knight's hire offer, shaped like a mercenary camp offer: {type, n, price} */
  X.offer = function () { return { type: 'teutonic', n: 1, price: K.price }; };
  root.PE_TEUTONIC = X;
  (root.PE_CONTENT = root.PE_CONTENT || []).push(init);
  if (root.setTimeout) root.setTimeout(init, 0);
  if (root.addEventListener) { root.addEventListener('DOMContentLoaded', init); root.addEventListener('load', init); }
})(window);
