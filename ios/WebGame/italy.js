/* Italy (civ 'ita'; owner 2026-11-21/22: "add all the new civs to the game"). Classic script, loaded after imperial.js.
 * The civ row (voice 'it', gendarme + arquebus flags, merc 0.85), its name, herald and picker entries are in index.html (CIV.ita, CIV_NAME, CIV_ARMS, DEF_COL.ita blue); the open-world
 * tables are one-word entries in homepick.js (start region 17), roam.js (HOME_ID it-siena, FOE_DEF fra), overworld.js, encounters.js, realm.js and diplomacy.js (region 17 = ONE realm "Italy").
 * The units are not here: the Genoese Crossbowman (Castle Age) and the Condottiero (Imperial) belong to imperial.js (UNIQUE3 / UNIQUE4, keyed on civ 'ita'), the Arquebusier to ARQ.civs.
 *
 * THE BONUS: "Condottieri tradition" (the merchant republics bought their wars): an Italian player pays 15% less for every squad hired at a mercenary camp (CIV.ita.merc 0.85).
 *   PE_ITALY.mercOffer(o) -> the offer with its price scaled (roamenc.js maps every camp offer through it, Viking axemen included); other civs get the offer unchanged.
 *   Why this one: the history check (docs/CIV_HISTORY_CHECK.md) says Italy's real strength was gold and hiring, not a combat edge, and the camp prices are the one hire economy the game has.
 * PE_ITALY.pool(world) = the start pool (homepick.js, region 17). No audio here: voice_it loads through civ(0,'voice'). */
(function (root) {
  'use strict';
  var X = { REGION: 17, HOME: 'it-siena' };
  function row() { try { return CIV.ita; } catch (_) { return null; } }
  function mine() { try { return TEAM_CIV[0] === 'ita'; } catch (_) { return false; } }
  X.merc = function () { var r = row(); return r && r.merc > 0 && r.merc <= 1 ? r.merc : 1; };
  X.mercOffer = function (o) {
    if (!o || !mine() || !(o.price > 0)) return o;
    var c = {}, k; for (k in o) c[k] = o[k];
    c.price = Math.max(5, Math.round(o.price * X.merc() / 5) * 5); return c;   // squads are priced in steps of 5 gold like overworld.js
  };
  X.pool = function (w) { return root.PE_HOMEPICK ? PE_HOMEPICK.pool(w, 'ita') : []; };
  root.PE_ITALY = X;
})(typeof self !== 'undefined' ? self : this);
