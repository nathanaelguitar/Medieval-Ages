/* ship_sails.js: per-ship, per-civ sail cloth and per-ship capacity for the baked ship sets (docs/SHIPS.md, "Realistic ships").
 *
 *   PE_SHIPS.sailFor(civ, shipType)  ->  { layout, field, emblem, emblemCol, band, bandCol, teamStripes, mask }
 *   PE_SHIPS.capacity(type)          ->  deck slots a hull carries (the manifest header `capacity` wins when the set is loaded)
 *   PE_SHIPS.paintSail(ctx, sailFor(...), w, h)  draws the flat cloth (field + band + emblem) onto a canvas (used for the
 *                                                 per-civ sail overlay and for previews)
 *
 * Mechanism (cheapest that works): the baked sprites carry the sail in neutral undyed cloth; the bake also writes ONE extra
 * mask strip per set (`<set>_sail` layer of manifest_masks.js: sail cloth alpha = 1, emblem area = 2 levels) in the same packed
 * format as the team masks. At runtime the cloth box is tinted like the team cloth (tintPatch): the field takes `field`, the emblem
 * pixels take `emblemCol`, and the heraldic shape family (cross / saltire / fleur / arms) selects which emblem mask strip is read
 * (4 families baked, so a civ is a recolour of one family, never an extra sprite set). Until the sail masks are installed
 * sailFor() still returns the data and the engine keeps drawing the baked cloth (nothing breaks).
 * No gameplay code lives here. Engine hook: one tagged line in index.html (SHIPS-SAILS) loads this file.
 */
(function () {
  'use strict';
  var X = window.PE_SHIPS = window.PE_SHIPS || {};

  /* colours (heraldic, slightly weathered) */
  var C = { cream: '#d9cfae', white: '#e6e0cc', red: '#a8201a', blue: '#1f3f86', royal: '#27408b', gold: '#c9a227', black: '#232323', green: '#2f5d34', stgeorge: '#b3221c', saltireBlue: '#1b3f8f' };

  /* Heraldry per civ for the shipping that carries arms (caravel; cog band; nef pennant). emblem = shape family. */
  var CIV = {
    por: { emblem: 'cross',   emblemCol: C.red,         field: C.white, note: 'Cross of Christ (red cross pattee, white inner cross) on white' },
    spa: { emblem: 'arms',    emblemCol: C.red,         field: C.white, alt: C.gold, note: 'Castile-Leon arms (castle and lion quarters), or a plain red cross on white' },
    fra: { emblem: 'fleur',   emblemCol: C.gold,        field: C.royal, note: 'fleur-de-lis on azure' },
    eng: { emblem: 'cross',   emblemCol: C.stgeorge,    field: C.white, note: 'St George cross, red on white' },
    sco: { emblem: 'saltire', emblemCol: C.white,       field: C.saltireBlue, note: 'St Andrew saltire, white on blue' },
    hre: { emblem: 'cross',   emblemCol: C.black,       field: C.cream, note: 'Hanse: black-on-cream imperial cross; Hanseatic red-and-white band on the cog' },
    ita: { emblem: 'cross',   emblemCol: C.red,         field: C.white, note: 'Genoese red cross on white' },
    gen: { emblem: 'cross',   emblemCol: C.red,         field: C.white, note: 'Genoese red cross on white' },
    vik: { emblem: 'stripes', emblemCol: C.red,         field: C.cream, note: 'red and cream stripes' },
    sar: { emblem: 'none',    emblemCol: C.green,       field: C.cream, note: 'plain cloth' }
  };
  var DEFAULT = { emblem: 'cross', emblemCol: C.red, field: C.white };

  /* which sail layout each hull type wears */
  var SHIP = {
    longboat: { layout: 'stripes', teamStripes: true },                 /* team colour = the stripes, whatever the civ */
    cog:      { layout: 'band',    bandCol: 'team', civBand: true },    /* plain cream cloth, a civ-colour band (arms cloth for the Hanse) */
    caravel:  { layout: 'arms' },                                       /* white with the civ's cross / arms */
    carrack:  { layout: 'arms' },
    nef:      { layout: 'band', bandCol: 'team' },
    galley:   { layout: 'band', bandCol: 'team' }
  };

  /* Deck slots per hull = how many units it carries (owner rule: SIZE decides capacity; the platforms in each manifest are the source).
   * cog = baked slots 20 deck + 6 fore + 6 stern + 2 top = 34. Others are proposals until their sets bake platforms. */
  var CAP = { longboat: 20, cog: 34, caravel: 24, galley: 40, nef: 45, carrack: 60, galleon: 70 };
  /* relative real sizes (metres, for hull_tiles proportions): longboat 25, cog 18 (beamy, deep), caravel 22 (owner 20-25), galley 40, nef 28, carrack 30 (owner 25-35, wide and deep, towering forecastle), galleon 48 (owner 40-55, later) */
  X.lengthM = { longboat: 25, cog: 18, caravel: 22, galley: 40, nef: 28, carrack: 30, galleon: 48 };

  X.capacity = function (type) {
    var t0 = type; type = String(type || '').replace(/_r$/, '');
    try { var m = window.POCKET_EMPIRES_SPRITES && window.POCKET_EMPIRES_SPRITES[t0] || window.POCKET_EMPIRES_SPRITES[type]; if (m && m.capacity > 0) return m.capacity | 0; } catch (_) {}
    return CAP[type] || 0;
  };
  X.cargoHeavy = function (type) { return type === 'cog' || type === 'nef' || type === 'carrack'; };   /* may trade men for goods (engine decides) */

  X.sailFor = function (civ, type) {
    type = String(type || '').replace(/_r$/, '');      /* realistic sets (longboat_r, cog_r) wear the same cloth as the original hull */
    var s = SHIP[type] || { layout: 'arms' }, c = CIV[civ] || DEFAULT, o = { civ: civ, ship: type, layout: s.layout, mask: 'sail', teamStripes: !!s.teamStripes };
    if (s.layout === 'stripes') { o.field = C.cream; o.emblem = 'stripes'; o.emblemCol = 'team'; }
    else if (s.layout === 'band') { o.field = C.cream; o.band = true; o.bandCol = civ === 'hre' ? C.red : 'team'; o.emblem = 'none';      /* the cog: plain cloth with a band (no arms cloth yet) */ o.emblemCol = c.emblemCol; }
    else { o.field = c.field; o.emblem = c.emblem; o.emblemCol = c.emblemCol; }
    o.note = c.note;
    return o;
  };

  /* paint the flat cloth (preview and overlay source). team = team colour string for 'team' slots. */
  X.paintSail = function (g, sf, w, h, team) {
    var tc = function (v) { return v === 'team' ? (team || C.blue) : v; };
    g.save(); g.fillStyle = sf.field; g.fillRect(0, 0, w, h);
    if (sf.layout === 'stripes') { var n = 9; g.fillStyle = tc(sf.emblemCol); for (var i = 0; i < n; i += 2) g.fillRect(i * w / n, 0, w / n, h); }
    if (sf.band) { g.fillStyle = tc(sf.bandCol); g.fillRect(0, h * 0.42, w, h * 0.16); }
    var e = sf.emblem, col = tc(sf.emblemCol), cx = w / 2, cy = h / 2, u = Math.min(w, h);
    g.fillStyle = col; g.strokeStyle = col;
    if (e === 'cross') { g.fillRect(cx - u * 0.07, h * 0.08, u * 0.14, h * 0.84); g.fillRect(w * 0.08, cy - u * 0.07, w * 0.84, u * 0.14); }
    else if (e === 'saltire') { g.lineWidth = u * 0.16; g.beginPath(); g.moveTo(0, 0); g.lineTo(w, h); g.moveTo(w, 0); g.lineTo(0, h); g.stroke(); }
    else if (e === 'fleur') { for (var a = 0; a < 3; a++) for (var b = 0; b < 3; b++) { var x = w * (0.2 + a * 0.3), y = h * (0.2 + b * 0.3); g.beginPath(); g.ellipse(x, y, u * 0.03, u * 0.07, 0, 0, 6.3); g.fill(); g.fillRect(x - u * 0.07, y + u * 0.02, u * 0.14, u * 0.02); } }
    else if (e === 'arms') { g.fillRect(0, 0, w / 2, h / 2); g.fillRect(w / 2, h / 2, w / 2, h / 2); g.fillStyle = C.gold; g.fillRect(w / 2, 0, w / 2, h / 2); g.fillRect(0, h / 2, w / 2, h / 2); }
    g.restore();
  };
})();
