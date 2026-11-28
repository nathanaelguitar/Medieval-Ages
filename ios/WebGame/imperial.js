/* Medieval Ages: THE IMPERIAL AGE (IV), PHASE 0 = the engine only, no new art (docs/IMPERIAL_AGE.md).
   A plain classic script loaded AFTER the main script of index.html (it patches DEFS / BONUS / ICON and defines window.PE_IMP). index.html carries only
   one-line hooks into it, each guarded with `window.PE_IMP&&`: the age ladder (advanceAge / ageBanner / HUD pill), the Town Center cap, the research
   queue entries, the per-team stat layer (uatk / urng / mkUnit hp / shootR2) and the unit names + badge.

   THE FLAG. PE_IMP.on() is false in a skirmish, a campaign mission and the tutorial (nothing here runs: every hook returns the old value) and true in the roam
   world and in its village / battle instances (the open world; docs/OVERWORLD_DESIGN.md). window.IMPERIAL_ON = true | false overrides it (tests, dev); a campaign
   mission is never Imperial.

   THE AGE. AGE[team] = 2, 3 or 4. Castle -> Imperial is a queue entry {type:'age', total:120, to:4} at a finished Town Center or Castle (the Feudal -> Castle
   pattern: ageBusy / HUD progress / villagers wait). Needs a finished Castle, or a finished Stable AND Siege Workshop (counted live and in the roam world's dormant
   chunks). Costs 1000 food + 800 gold. The civ rows (CIV._all swords*) already have a third value (Two-Handed Swordsman) and urng() adds +1 range per age, so the
   age itself already toughens the men-at-arms and archers.

   RESEARCH. Upgrades and techs are b.queue entries {type:'r_<id>'} at EXISTING buildings (no Blacksmith): each has a pseudo DEFS row (research:true, so the
   queue / cancel / refund / save code treats it like any queued thing). Researched ids live per team in PE_IMP.up[team]; the effects are a PER-TEAM stat layer
   (eff[team][type] = {hp, atk, rng}) read by the hooks, so the AI's and the foe's units keep their stats. Existing units upgrade in place (hp / maxhp now, atk and
   range by the hooks), new units are made with the hp (mkUnit). The unit TYPE never changes (knight stays 'knight': sprites, AI, bonuses), only its name and badge.
   Saved: SaveV1 meta `imp`, the roam sidecar `imp`; an old save has none (backward compatible).

   Tuning: PE_IMP.T (age cost/time, TC cap by age, Condottiero), PE_IMP.UPG (the five upgrades), PE_IMP.TECH (the seven techs).
   Not here (docs/IMPERIAL_AGE.md): sprites for the new looks (Phase 1), stone buildings (Phase 2), a trained trebuchet (Phase 3), AI ageing. */
(function (root) {
  'use strict';
  if (typeof DEFS === 'undefined' || typeof AGE === 'undefined' || typeof BONUS === 'undefined') return;
  var SIDE = 'pe_roam_v1';

  /* ------------------------------------------------------------------ tuning ------------------------------------------------------------------ */
  var T = {
    age: { cost: { f: 1000, g: 800 }, t: 120 },        /* Castle -> Imperial (owner 2026-11-21) */
    lightCav: { 3: { hp: 10 }, 4: { hp: 20 } },        /* the LIGHT CAVALRY line (Hobelar, Mounted Crossbowman / Longbowman, Jinete) gets tougher by age, automatically, cumulative (owner 2026-11-21); no research, per team, existing and new units */
    berserker: { 3: { pct: 10, atk: 1 }, 4: { pct: 20, atk: 2 } },   /* Viking Berserkers (mercenaries and raiders both) grow with the WORLD's age (the player's): +10% HP +1 attack in the Castle Age, +20% +2 in the Imperial; no research, hire price unchanged */
    gcb: { hp: 45, atk: 9, rng: 7.5, cdr: 2.6, spd: 1.8, cost: { f: 60, g: 75 }, t: 13, vsArmour: 1.3, pavise: 0.6 },   /* Genoese Crossbowman (Italy's Castle unique, owner 2026-11-22): bolt x1.3 vs armoured / cavalry classes; braced (still, not moving) he takes x0.6 from arrows and bolts from the FRONT; guns and artillery unaffected. rng gets the usual +1 per age in urng() */
    highlander: { hp: 140, atk: 15, rng: 1.1, cdr: 0.95, spd: 2.8, cost: { f: 70, g: 60 }, t: 12 },   /* Scotland's trained Berserker (the Lochaber-axe shock infantry), Barracks, Castle Age; the same stats and per-age buff as the Viking Berserker (viking.js DEFS.berserker: 140 / 15); the others HIRE Berserkers as mercenaries (unchanged) */
    tcCap: { 2: 1, 3: Infinity, 4: Infinity },         /* Town Centers by age (owner 2026-11-21): Feudal 1 (the starting one), no limit from the Castle Age on (275 w + 100 s each; the 200 population limit is the practical cap) */
    condottiero: { hp: 130, atk: 14, rng: 1.1, cdr: 1.2, spd: 2.2, cost: { f: 80, g: 60 }, t: 13, vsGun: 2 }   /* Italy only (CIV unique at IV); x2 vs gunpowder (docs/OVERWORLD_DESIGN.md) */
  };
  /* upgrades (owner 2026-11-21): the knight line, then the Gendarme as a separate purchase for the French line (CIV.fra.gendarme) */
  var UPG = {
    cavalier:   { name: 'Chevalier', at: 'stable', cost: { f: 300, g: 200 }, t: 60, eff: { knight: { hp: 40, atk: 2 } }, info: '+40 HP, +2 attack for knights' },
    gendarme:   { name: 'Gendarme', at: 'stable', cost: { f: 1300, g: 700 }, t: 90, req: 'cavalier', civ: 'gendarme', eff: { knight: { hp: 50, atk: 3 } }, hpFr: 80, info: '+80 HP, +3 attack for knights (French Gendarmes are tougher)' },
    plate:      { name: 'Plate Man-at-Arms', at: 'barracks', cost: { f: 400, g: 300 }, t: 70, eff: { swords: { hp: 25, atk: 2 } }, info: '+25 HP, +2 attack for men-at-arms' },
    onager:     { name: 'Onager', at: 'siege', cost: { f: 700, g: 500 }, t: 60, eff: { mangonel: { hp: 15, rng: 1 } }, info: 'Mangonels become Onagers: six stones a shot, +15 HP, +1 range' },
    elite_springald: { name: 'Elite Springald', at: 'siege', cost: { f: 500, g: 400 }, t: 50, eff: { springald: { hp: 15, atk: 4, rng: 1, pierce: 0.1 } }, info: 'Springalds: +15 HP, +4 attack, the bolt pierces wider, +1 range' },
    armoured_ram: { name: 'Armoured Ram', at: 'siege', cost: { f: 1000 }, t: 60, eff: { ram: { hp: 160, arrow: 0.4, spd: 0.9 } }, info: 'Rams: +160 HP, arrows and bolts do 60% less, 10% slower' },
    halberdier: { name: 'Halberdier', at: 'barracks', cost: { f: 300, g: 200 }, t: 60, eff: { pike: { hp: 30, atk: 5 } }, info: 'Shock infantry: +30 HP, +5 attack, good against archers and cavalry, weak against men-at-arms' },
    arbalester: { name: 'Arbalester', at: 'barracks', cost: { f: 250, g: 250 }, t: 60, noCiv: 'eng', eff: { archer: { hp: 5, atk: 1 } }, info: '+5 HP, +1 attack for crossbowmen' }
  };
  /* seven small stat-only techs (docs/CASTLE_AGE.md names; costs 200-350, 50-80 s) */
  var TECH = {
    arq:      { name: 'Arquebus', at: 'castle', civ: 'spa', cost: { f: 450, g: 300 }, t: 50, eff: { mhc: { cdr: -0.4 } }, gunLag: 0.20, info: 'Conquistadors carry arquebuses: quicker shot, faster reload, better aim (Spain)' },
    imperial_castle: { name: 'Imperial Castle', at: 'castle', cost: { f: 250, g: 250 }, t: 70, castleR2: 26, info: 'Castles reach 1.5 tiles further' },
    yeomen:   { name: 'Yeomen', at: 'castle', cost: { f: 250, g: 200 }, t: 60, civ: 'eng', eff: { archer: { rng: 1 }, mlong: { rng: 1 } }, info: '+1 range for archers (England)' },
    warwolf:  { name: 'Warwolf', at: 'castle', cost: { f: 300, g: 250 }, t: 80, civ: 'eng', eff: { treb: { atk: 12 } }, info: '+12 trebuchet attack (England)' },
    bodkin:   { name: 'Bodkin Point', at: 'barracks', cost: { f: 200, g: 200 }, t: 50, eff: { archer: { atk: 1 }, mxbow: { atk: 1 }, mlong: { atk: 1 } }, info: '+1 attack for archers' },
    tempered: { name: 'Tempered Steel', at: 'barracks', cost: { f: 300, g: 200 }, t: 60, eff: { swords: { atk: 2 }, pike: { atk: 1 } }, info: '+2 attack for men-at-arms, +1 for pikemen' },
    barding:  { name: 'Plate Barding', at: 'stable', cost: { f: 350, g: 250 }, t: 70, eff: { knight: { hp: 25 }, hob: { hp: 20 } }, info: '+25 HP for knights, +20 for hobelars' },
    ballistics: { name: 'Ballistics', at: 'barracks', cost: { f: 250, g: 150 }, t: 45, minAge: 3, info: 'Ballistics: archers lead moving targets' },   /* from the Castle Age; no stat row: gunacc.js reads PE_IMP.has(team,'ballistics') for ARROW accuracy (never gunpowder) */
    lances:   { name: 'Couched Lances', at: 'stable', cost: { f: 300, g: 300 }, t: 70, eff: { knight: { atk: 2 }, hob: { atk: 1 } }, info: '+2 attack for knights, +1 for hobelars' }
  };
  /* the Arquebusier (owner 2026-11-21): an Imperial foot gunner trained at the Barracks by the continental civs (Spain today; Portugal, the Holy Roman Empire and Italy when they land), NOT France, England or Scotland.
     Stats derive from the hand cannoneer (mhc / mhcf, devspawn.js's dev copy) on foot: a slightly faster reload (cdr 3.0 against the Conquistador's 3.4), a quick ignite (gunLag 0.20). Accuracy comes from gunacc.js's per-civ table. */
  var ARQ = { civs: ['spa', 'por', 'hre', 'ita'], cost: { w: 60, g: 85 }, t: 14, cdr: 3.0, gunLag: 0.20, spd: 2.2 };
  var UNIQUE3 = { ita: 'gcb' };   /* a civ's Castle Age unique unit (Italy: the Genoese Crossbowman; the Condottiero joins it in the Imperial Age) */
  var UNIQUE_BARRACKS = { sco: 'highlander' };   /* a civ's Barracks unique infantry from the Castle Age: the Scots (the infantry civ) train the Highlander */
  var ALL = {}; Object.keys(UPG).forEach(function (k) { ALL[k] = UPG[k]; UPG[k].kind = 'upg'; }); Object.keys(TECH).forEach(function (k) { ALL[k] = TECH[k]; TECH[k].kind = 'tech'; });
  var ORDER = Object.keys(UPG).concat(Object.keys(TECH));
  UPG.onager.stones = 6; UPG.onager.stoneDmg = 0.45; UPG.onager.spread = 1.6; UPG.onager.scale = 1.2;   /* the Onager's volley (owner 2026-11-21): 6 stones within 1.6 tiles of the aim point, 45% of the mangonel's damage each (about 2.7x one stone), the mangonel's splash; drawn 1.2x with steel-rimmed wheels */
  /* a civ's unique unit at the Imperial Age (the Spanish CIV.unique pattern, third column): Italy does not exist yet, the hook is ready */
  var UNIQUE4 = { ita: 'condottiero' };
  /* the Gendarme is bought by France (here), the Holy Roman Empire (hre.js), Spain (CIV.spa.gendarme) and Italy (CIV.ita.gendarme): the flags live in each civ's row (owner 2026-11-22: Spain and Italy too, Milanese plate was the finest); England, Scotland and Portugal do not get it */
  if (typeof CIV !== 'undefined' && CIV.fra) CIV.fra.gendarme = 1;

  /* ------------------------------------------------------------------ Spanish ------------------------------------------------------------------ */
  var ESX = {
    'Imperial Age': 'Edad Imperial', 'Advance to Imperial Age': 'Avanzar a la Edad Imperial', 'btn::Imperial Age': 'Imperial',
    'Advancing to the Imperial Age': 'Avanzando a la Edad Imperial', 'Already advancing to the Imperial Age': 'Ya avanzando a la Edad Imperial',
    'Advancing to Imperial Age ({0}%)': 'Avanzando a la Edad Imperial ({0}%)', 'You have reached the Imperial Age': 'Has alcanzado la Edad Imperial',
    'New upgrades and technologies are available': 'Hay nuevas mejoras y tecnologías disponibles',
    'The Town Center is busy advancing to the Imperial Age': 'El Centro urbano está ocupado avanzando a la Edad Imperial',
    'Needs the Imperial Age': 'Requiere la Edad Imperial', 'Town Center limit: {0}': 'Límite de Centros urbanos: {0}',
    'a Castle, or a Stable and a Siege Workshop': 'un Castillo, o un Establo y un Taller de asedio',
    '{0} researched': '{0} investigado', 'Researching {0}': 'Investigando {0}', 'Already researched': 'Ya investigado', 'Already researching': 'Ya investigando',
    'Chevalier': 'Caballero pesado', 'Gendarme': 'Gendarme', 'Gothic Gendarme': 'Gendarme gótico', 'Halberdier': 'Alabardero', 'Plate Man-at-Arms': 'Hombre de armas de placas', 'Shock infantry: +30 HP, +5 attack, good against archers and cavalry, weak against men-at-arms': 'Infantería de choque: +30 de vida y +5 de ataque, buena contra arqueros y caballería, débil contra los hombres de armas', 'Arbalester': 'Ballestero experto',
    'Imperial Castle': 'Castillo imperial', 'Yeomen': 'Yeomen', 'Warwolf': 'Warwolf', 'Bodkin Point': 'Punta de bodkin', 'Tempered Steel': 'Acero templado',
    'Plate Barding': 'Barda de placas', 'Couched Lances': 'Lanzas en ristre', 'Condottiero': 'Condotiero', 'Arquebusier': 'Arcabucero', 'Highlander': 'Montañés de las Highlands', 'btn::Highlander': 'Highlander', 'Genoese Crossbowman': 'Ballestero genovés', 'btn::Genoese Crossbowman': 'Genovés', 'btn::Arquebusier': 'Arcabucero',
    'btn::Plate Man-at-Arms': 'Placas', 'btn::Imperial Castle': 'Imperial', 'btn::Tempered Steel': 'Templado', 'btn::Plate Barding': 'Barda', 'btn::Couched Lances': 'Lanzas', 'btn::Bodkin Point': 'Bodkin', 'btn::Arbalester': 'Ballestero', 'btn::Halberdier': 'Alabardero', 'btn::Chevalier': 'Caballero',
    '+40 HP, +2 attack for knights': '+40 de vida y +2 de ataque a los caballeros', '+80 HP, +3 attack for knights (French Gendarmes are tougher)': '+80 de vida y +3 de ataque a los caballeros (los gendarmes franceses son más duros)', 'Arquebus': 'Arcabuz', 'Onager': 'Onagro', 'Elite Springald': 'Springald de élite', 'Armoured Ram': 'Ariete blindado', 'btn::Onager': 'Onagro', 'btn::Elite Springald': 'Springald+', 'btn::Armoured Ram': 'Ariete+',
    'Mangonels become Onagers: six stones a shot, +15 HP, +1 range': 'Los mangoneles pasan a onagros: seis piedras por disparo, +15 de vida y +1 de alcance',
    'Springalds: +15 HP, +4 attack, the bolt pierces wider, +1 range': 'Springalds: +15 de vida, +4 de ataque, el virote atraviesa más ancho y +1 de alcance',
    'Rams: +160 HP, arrows and bolts do 60% less, 10% slower': 'Arietes: +160 de vida, flechas y virotes hacen un 60 % menos, un 10 % más lentos', 'btn::Arquebus': 'Arcabuz', 'Conquistadors carry arquebuses: quicker shot, faster reload, better aim (Spain)': 'Los conquistadores portan arcabuces: disparo más rápido, recarga más veloz y mejor puntería (España)',
    '+25 HP, +2 attack for men-at-arms': '+25 de vida y +2 de ataque a los hombres de armas',
    '+5 HP, +1 attack for crossbowmen': '+5 de vida y +1 de ataque a los ballesteros', 'Castles reach 1.5 tiles further': 'Los castillos alcanzan 1,5 casillas más lejos',
    '+1 range for archers (England)': '+1 de alcance a los arqueros (Inglaterra)', '+12 trebuchet attack (England)': '+12 de ataque al trabuquete (Inglaterra)',
    '+1 attack for archers': '+1 de ataque a los arqueros', '+2 attack for men-at-arms, +1 for pikemen': '+2 de ataque a los hombres de armas y +1 a los piqueros',
    '+25 HP for knights, +20 for hobelars': '+25 de vida a los caballeros y +20 a los hobelars', '+2 attack for knights, +1 for hobelars': '+2 de ataque a los caballeros y +1 a los hobelars',
    'Ballistics': 'Balística', 'btn::Ballistics': 'Balística', 'Ballistics: archers lead moving targets': 'Balística: los arqueros se adelantan a los blancos en movimiento',
    'Needs {0}': 'Requiere {0}'
  };
  try { if (root.ES) Object.keys(ESX).forEach(function (k) { if (!root.ES[k]) root.ES[k] = ESX[k]; }); } catch (_) {}
  function tt(s) { return typeof tr === 'function' ? tr(s) : s; }

  /* ------------------------------------------------------------------ the flag ------------------------------------------------------------------ */
  function on() {
    try {
      if (typeof CAMP !== 'undefined' && CAMP) return false;
      if (root.IMPERIAL_ON !== undefined && root.IMPERIAL_ON !== null) return !!root.IMPERIAL_ON;
      if (root.PE_ROAM && root.PE_ROAM.active) return true;
      if (root.PE_VILLAGE && root.PE_VILLAGE.active && root.PE_VILLAGE.active()) return true;
    } catch (_) {}
    return false;
  }
  function inWorld() { try { return !!(root.PE_ROAM && root.PE_ROAM.active) || !!(root.PE_VILLAGE && root.PE_VILLAGE.active && root.PE_VILLAGE.active()); } catch (_) { return false; } }

  /* ------------------------------------------------------------------ state ------------------------------------------------------------------ */
  var LIGHT = { hob: 1, mxbow: 1, mlong: 1, jn: 1 };
  if (typeof CIV !== 'undefined' && CIV.sco) CIV.sco.lightCavAtk = [1, 2, 3];   /* +1 attack in the Feudal Age, +1 more per later age (owner 2026-11-21) */
  var up = [{}, {}], eff = [{}, {}], loaded = false;
  function hpOf(d, ty, team) { var s = d.eff[ty]; return (d.hpFr && s.hp && !(typeof TEAM_CIV !== 'undefined' && TEAM_CIV[team] && TEAM_CIV[team] !== 'fra') ? d.hpFr : (s.hp || 0)); }   /* the French Gendarme is tougher: hpFr; the Empire's Gothic Gendarme and Italy's have the standard HP */
  function rebuild() {
    eff = [{}, {}];
    for (var t = 0; t < 2; t++) Object.keys(up[t]).forEach(function (id) {
      var d = ALL[id]; if (!d || !d.eff) return;
      Object.keys(d.eff).forEach(function (ty) {
        var e = eff[t][ty] || (eff[t][ty] = { hp: 0, atk: 0, rng: 0, cdr: 0, pierce: 0, arrow: 1, spd: 1 }), s = d.eff[ty];
        e.pierce += s.pierce || 0; e.arrow *= s.arrow || 1; e.spd *= s.spd || 1;
        e.hp += hpOf(d, ty, t); e.atk += s.atk || 0; e.rng += s.rng || 0; e.cdr += s.cdr || 0;
      });
    });
  }
  function readSide() { try { var o = JSON.parse(root.localStorage.getItem(SIDE)); return o && o.v === 1 ? o : null; } catch (_) { return null; } }
  function toSet(list) { var o = {}; (Array.isArray(list) ? list : []).forEach(function (id) { if (ALL[id]) o[id] = 1; }); return o; }
  function merge(list) { var s = toSet(list), add = []; Object.keys(s).forEach(function (k) { if (!up[0][k]) { up[0][k] = 1; add.push(k); } }); rebuild(); try { add.forEach(function (k) { bumpHp(0, k); }); } catch (_) {} }
  /* a village / battle instance is its own page: it starts from the world's sidecar (what was researched in the world) */
  function ensure() {
    if (loaded) return;
    loaded = true;
    try { if (!(root.PE_ROAM && root.PE_ROAM.active) && root.PE_VILLAGE && root.PE_VILLAGE.active && root.PE_VILLAGE.active()) { var o = readSide(); if (o) merge(o.imp); } } catch (_) {}
  }
  function exportState(team) { return Object.keys(up[team === 1 ? 1 : 0]).filter(function (k) { return ALL[k]; }); }
  function load(list) {   /* SaveV1 hydrate: [team 0, team 1] (a flat list is an old save: team 0 only, team 1 empty), then the world's sidecar adds to it in an instance */
    var pair = Array.isArray(list) && list.length && Array.isArray(list[0]) ? list : [list, []];
    up = [toSet(pair[0]), toSet(pair[1])]; loaded = true; rebuild();
    try { if (!(root.PE_ROAM && root.PE_ROAM.active) && inWorld()) { var o = readSide(); if (o) merge(o.imp); } } catch (_) {}
  }
  function reset() { up = [{}, {}]; eff = [{}, {}]; loaded = true; }
  function persist() {   /* what an instance researches goes back into the world's sidecar (never lowers it) */
    try {
      if (!inWorld() || (root.PE_ROAM && root.PE_ROAM.active)) return false;   /* the live world is saved by roam.js itself (with the snapshot); only an instance writes the sidecar */
      var o = readSide(); if (!o) return false;
      var m = toSet(o.imp); exportState().forEach(function (k) { m[k] = 1; });
      o.imp = Object.keys(m); root.localStorage.setItem(SIDE, JSON.stringify(o)); return true;
    } catch (_) { return false; }
  }
  function grant(team, ids, bump) {   /* enemyage.js: team 1 owns these upgrades (names, baked sets and stats via the hooks); bump = the existing units take the HP now (false when reloading: the saved men have it) */
    ensure(); var add = []; (ids || []).forEach(function (id) { if (ALL[id] && UPG[id] && up[team] && !up[team][id]) { up[team][id] = 1; add.push(id); } });
    if (add.length) { rebuild(); if (bump) add.forEach(function (id) { try { bumpHp(team, id); } catch (_) {} }); }
    return add.length;
  }
  function ungrant(team, ids) {   /* enemyage.js: the cheat age going back below IV (dev / tests only; the game never ages down): team 1 forgets the upgrades, hp left as it is */
    ensure(); var n = 0; (ids || []).forEach(function (id) { if (up[team] && up[team][id]) { delete up[team][id]; n++; } }); if (n) rebuild(); return n;
  }
  function has(team, id) { ensure(); return !!(up[team] && up[team][id]); }
  var NOE = { hp: 0, atk: 0, rng: 0, cdr: 0, pierce: 0, arrow: 1, spd: 1 };
  function E(team, type) { ensure(); var e = eff[team] && eff[team][type]; return e || NOE; }

  /* ------------------------------------------------------------------ stat hooks (index.html) ------------------------------------------------------------------ */
  function lcAtk(team, type) {   /* Scotland's light cavalry (Border Reivers): CIV.sco.lightCavAtk by age 2 / 3 / 4 */
    if (!LIGHT[type] || typeof TEAM_CIV === 'undefined') return 0;
    var c = CIV[TEAM_CIV[team]], r = c && c.lightCavAtk; return r ? (r[Math.max(0, Math.min(r.length - 1, (AGE[team] | 0) - 2))] || 0) : 0;
  }
  function dAtk(u) { if (!on() || u.hero || u.leader) return 0; return E(u.team, u.type).atk + lcAtk(u.team, u.type) + (BZ[u.type] && bzRow(AGE[0]) ? bzRow(AGE[0]).atk : 0) + (u.team === 1 && root.PE_ENEMY ? root.PE_ENEMY.atk(u.type) : 0); }
  function dPierce(src) { if (!src || !on()) return 0; return E(src.team, src.type).pierce; }
  function arrowMul(t) { if (!on() || !t || t.kind !== 'unit') return 1; return E(t.team, t.type).arrow; }
  function spdMul(u) { if (!on()) return 1; return E(u.team, u.type).spd; }
  function volley(u, x, y) {   /* the Onager throws a bunch of rocks: false = not an Onager (the plain single stone) */
    if (!on() || u.type !== 'mangonel' || !has(u.team, 'onager')) return false;
    var i, O = UPG.onager, a0 = rnd(0, 6.283);
    for (i = 0; i < O.stones; i++) {
      var a = a0 + i * 6.283 / O.stones, r = O.spread * (i ? rnd(0.55, 1) : 0.15);
      spawnStone(u, x + Math.cos(a) * r, y + Math.sin(a) * r); arrows[arrows.length - 1].dmg *= O.stoneDmg;
    }
    return true;
  }
  function siegeSet(u) {   /* the baked Imperial siege sets (art/source/{onager,ram_armoured,springald_elite}): a team that researched the upgrade draws them (a foe without it keeps 'mangonel' / 'ram' / 'springald') */
    if (!on() || !u || (u.type !== 'mangonel' && u.type !== 'ram' && u.type !== 'springald')) return null;
    ensure(); var k = up[u.team], S = root.POCKET_EMPIRES_SPRITES || {}; if (!k) return null;
    if (u.type === 'mangonel') return k.onager && S.onager ? 'onager' : null;
    if (u.type === 'ram') return k.armoured_ram && S.ram_armoured ? 'ram_armoured' : null;
    return k.elite_springald && S.springald_elite ? 'springald_elite' : null;
  }
  function engineScale(u) { if (!on() || u.type !== 'mangonel') return 1; if (siegeSet(u)) return 1; /* the baked Onager is already drawn 1.2x the mangonel (rig length 10.8 vs 9.0, same camera and px/unit) */ ensure(); return up[u.team].onager ? UPG.onager.scale : 1; }
  function engineMark(u, sx, sy) {   /* placeholder until art: a steel-grey plate on the armoured ram, a pile of rocks on the onager */
    if (!on() || u.dead || siegeSet(u)) return;   /* the baked sets carry the marks themselves */
    ensure(); var k = up[u.team];
    if (u.type === 'ram' && k.armoured_ram) { ctx.save(); ctx.fillStyle = '#9aa3ac'; ctx.strokeStyle = '#1b140d'; ctx.lineWidth = 1; ctx.beginPath(); ctx.rect(sx - 9, sy - 15, 18, 5); ctx.fill(); ctx.stroke(); ctx.fillStyle = '#c9d0d6'; ctx.fillRect(sx - 7, sy - 14, 14, 1.5); ctx.restore(); }
    else if (u.type === 'mangonel' && k.onager) { ctx.save(); ctx.fillStyle = '#aab3bb'; ctx.strokeStyle = '#1b140d'; ctx.lineWidth = 1; [-9, 9].forEach(function (dx) { ctx.beginPath(); ctx.ellipse(sx + dx, sy + 1, 4, 5.5, 0, 0, 7); ctx.stroke(); ctx.beginPath(); ctx.ellipse(sx + dx, sy + 1, 2.4, 3.4, 0, 0, 7); ctx.fill(); }); ctx.fillStyle = '#8b8378'; ctx.strokeStyle = '#1b140d'; ctx.lineWidth = 1; [[-5, -3], [0, -4], [5, -3], [-2.5, -7], [2.5, -7]].forEach(function (p) { ctx.beginPath(); ctx.arc(sx + p[0], sy - 14 + p[1], 3, 0, 7); ctx.fill(); ctx.stroke(); }); ctx.restore(); }
    else if (u.type === 'springald' && k.elite_springald) { ctx.save(); ctx.fillStyle = '#f0c45a'; ctx.strokeStyle = '#1b140d'; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(sx + 9, sy - 14, 2.6, 0, 7); ctx.fill(); ctx.stroke(); ctx.restore(); }
  }
  /* The HALBERDIER is SHOCK infantry (owner 2026-11-22): once a team has researched it, its pikemen (the upgrade converts them) lose most of the anti-knight bonus (x3 -> x1.5), gain x1.5 against the other cavalry and the archer classes, and the man-at-arms line deals x1.4 more to them. */
  var CAVLIKE = { hob: 1, jn: 1, mxbow: 1, mlong: 1, mhc: 1 }, ARCHLIKE = { archer: 1, arquebusier: 1, mhcf: 1 };
  function bonusMul(src, t) {
    if (!on() || !src || src.kind !== 'unit' || !t || t.kind !== 'unit') return 1;
    if (src.type === 'pike' && has(src.team, 'halberdier')) return t.type === 'knight' ? 0.5 : (CAVLIKE[t.type] || ARCHLIKE[t.type]) ? 1.5 : 1;
    if (src.type === 'swords' && t.type === 'pike' && has(t.team, 'halberdier')) return 1.4;
    return 1;
  }
  function paviseMul(t, src) {   /* the pavise: braced (not moving) Genoese Crossbowmen take less from arrows and bolts that hit them from the front; guns and artillery do not care */
    if (!t || t.type !== 'gcb' || t.kind !== 'unit' || t.moving || !src || t.hd === undefined) return 1;
    if (src.kind === 'unit') { var D = DEFS[src.type]; if (!D || !D.ranged || D.gun || D.siege) return 1; }
    else if (!(typeof SHOOTS !== 'undefined' && SHOOTS[src.type])) return 1;
    var sx = src.x !== undefined ? src.x : src.cx, sy = src.y !== undefined ? src.y : src.cy, dx = sx - t.x, dy = sy - t.y;
    var X = (dx - dy) * TW2, Y = (dx + dy) * TH2;
    return (X * Math.cos(t.hd) + Y * Math.sin(t.hd)) > 0 ? T.gcb.pavise : 1;
  }
  function dCdr(u) { if (!on() || u.hero || u.leader) return 0; return E(u.team, u.type).cdr; }
  function gunLag(u) { return (on() && u.type === 'mhc' && has(u.team, 'arq')) ? TECH.arq.gunLag : 0; }   /* the Spanish Arquebus research: a quicker ignite-to-shot lag */
  function lcHp(age, type) { if (!LIGHT[type]) return 0; var r = T.lightCav[Math.min(4, age | 0)]; return r ? r.hp : 0; }
  function bzRow(age) { return T.berserker[Math.min(4, age | 0)] || null; }
  var BZ = { berserker: 1, highlander: 1 };
  function bzHp(age, type) { var r = bzRow(age), D = DEFS[type || 'berserker']; return r && D ? Math.round(D.hp * r.pct / 100) : 0; }
  function dHp(team, type) { if (!on()) return 0; return E(team, type).hp + lcHp(AGE[team], type) + (BZ[type] ? bzHp(AGE[0], type) : 0) + (team === 1 && root.PE_ENEMY ? root.PE_ENEMY.hp(type) : 0); }
  function dRng(u) { if (!on() || u.hero || u.leader) return 0; return E(u.team, u.type).rng; }
  function dRange2(b) { if (!on() || b.type !== 'castle') return 0; return has(b.team, 'imperial_castle') ? TECH.imperial_castle.castleR2 : 0; }
  function uname(type, team) {
    if (!on()) return null;
    ensure();
    var u = up[team];
    if (type === 'knight') return u.gendarme ? tt(gothic(team) ? 'Gothic Gendarme' : 'Gendarme') : u.cavalier ? tt('Chevalier') : null;
    if (type === 'mangonel') return u.onager ? tt('Onager') : null;
    if (type === 'springald') return u.elite_springald ? tt('Elite Springald') : null;
    if (type === 'ram') return u.armoured_ram ? tt('Armoured Ram') : null;
    if (type === 'pike') return u.halberdier ? tt('Halberdier') : null;
    if (type === 'swords') return u.plate ? tt('Plate Man-at-Arms') : null;
    if (type === 'archer') return u.arbalester && civ(team, 'archerName') === tt('Crossbowman') ? tt('Arbalester') : null;
    return null;
  }
  /* the placeholder marker (Phase 1 replaces it with baked sprites): a team-coloured PLUME on the helmet of a Gendarme (full steel harness), a smaller CREST on a Chevalier
     (plate limbs), a gold pip beside the bar for the other upgraded lines. The plume is a cached little canvas per team colour and tier, drawn at the rider's head. */
  var plumeCache = {};
  function plumeImg(tier, col) {
    var k = tier + col; if (plumeCache[k]) return plumeCache[k];
    var c = document.createElement('canvas'), x, w = tier > 1 ? 14 : 9, h = tier > 1 ? 18 : 10; c.width = w; c.height = h; x = c.getContext('2d');
    x.fillStyle = col; x.strokeStyle = '#1b140d'; x.lineWidth = 1; x.beginPath();
    if (tier > 1) { x.moveTo(2, h - 1); x.bezierCurveTo(0, 8, 4, 1, 11, 1); x.bezierCurveTo(10, 7, 9, 11, 6, h - 1); }   /* a swept feather */
    else { x.moveTo(1, h - 1); x.lineTo(2, 2); x.lineTo(w / 2, 5); x.lineTo(w - 2, 2); x.lineTo(w - 1, h - 1); }            /* a short crest */
    x.closePath(); x.fill(); x.stroke();
    return plumeCache[k] = c;
  }
  function gothic(team) { var c = typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[team] : ''; return !!(c && CIV[c] && CIV[c].gothic); }   /* the Empire's Gendarme wears Gothic armour (set 'gendarme_gothic' once baked) */
  function knightTier(team) { var k = up[team]; return k.gendarme ? 2 : k.cavalier ? 1 : 0; }
  function pikeSet(u) {   /* pikemen of a team that researched the Halberdier draw the baked 'halberdier' set (a foe without it keeps 'pike') */
    if (!on() || u.type !== 'pike') return null;
    ensure(); return up[u.team] && up[u.team].halberdier && root.POCKET_EMPIRES_SPRITES && root.POCKET_EMPIRES_SPRITES.halberdier ? 'halberdier' : null;
  }
  function knightSet(u) {   /* the baked set for an upgraded knight, chosen by upgrade state; none until art/pipeline lands 'cavalier' / 'gendarme' (then the plume overlay stops) */
    if (!on() || u.type !== 'knight') return null;
    ensure(); var t = knightTier(u.team), S = root.POCKET_EMPIRES_SPRITES || {}, k = t > 1 ? (gothic(u.team) && S.gendarme_gothic ? 'gendarme_gothic' : 'gendarme') : t ? 'cavalier' : null;
    if (k && S[k]) return k; if (t > 1 && S.cavalier) return 'cavalier'; return null;
  }
  function badge(u, sx, sy) {
    if (!u || u.dead || !on()) return;
    ensure();
    var k = up[u.team];
    if (u.type === 'knight') {
      var t = knightTier(u.team), gt = t > 1 && gothic(u.team); if (!t || (root.PE_KNIGHTS && root.PE_KNIGHTS.unit && knightSet(u)) || (knightSet(u) && !(gt && knightSet(u) !== 'gendarme_gothic'))) return;   /* the Gothic Gendarme keeps a steel-grey plume until his own set is baked; with knight_variants.js loaded the baked Gendarme draws the civ's own plume (that file), so no overlay at all */
      var im = plumeImg(t, gt ? '#a9b0ba' : (TEAMC[u.team] && TEAMC[u.team].m) || '#d33'), hy = sy - HP_KNIGHT + 6;
      ctx.drawImage(im, sx - 2, hy - im.height + (t > 1 ? 4 : 2)); return;
    }
    var tier = u.type === 'pike' ? (k.halberdier ? 1 : 0) : u.type === 'swords' ? (k.plate ? 1 : 0) : u.type === 'archer' ? (k.arbalester ? 1 : 0) : 0;
    if (!tier) return;
    var y = sy - 33 * (u.big || 1), x = sx + 8 + 4;
    ctx.save(); ctx.lineWidth = 1; ctx.strokeStyle = '#1b140d'; ctx.fillStyle = '#f0c45a'; ctx.beginPath(); ctx.arc(x, y, 2.6, 0, 7); ctx.fill(); ctx.stroke(); ctx.restore();
  }

  /* ------------------------------------------------------------------ the age ------------------------------------------------------------------ */
  function maxAge() { return on() ? 4 : 3; }
  function roman(a) { return a >= 4 ? 'IV' : a >= 3 ? 'III' : 'II'; }
  function nm(a) { return tt(a >= 4 ? 'Imperial Age' : a >= 3 ? 'Castle Age' : 'Feudal Age'); }
  function adv(a, p) { return a >= 3 ? tt('Advancing to Imperial Age ({0}%)').replace('{0}', p) : tt('Advancing to Castle Age ({0}%)').replace('{0}', p); }
  function nextAge(team) { var a = AGE[team]; return a < 3 ? 3 : (a < 4 && on() ? 4 : a); }
  function needTxt(minAge) { return tt(minAge >= 4 ? 'Needs the Imperial Age' : 'Needs the Castle Age'); }
  function busyTxt(team) { return tt(AGE[team] >= 3 ? 'The Town Center is busy advancing to the Imperial Age' : 'The Town Center is busy advancing to the Castle Age'); }
  /* a finished building of this team: the live ones and, in the roam world, the sleeping chunks' */
  function haveBld(team, type) {
    var i, b;
    for (i = 0; i < buildings.length; i++) { b = buildings[i]; if (!b.dead && b.done && b.team === team && b.type === type && !b.scenery) return true; }
    try { var st = root.PE_WINDOW && PE_WINDOW.state && PE_WINDOW.state(); if (st && st.dormant) { var f = false; st.dormant.forEach(function (r) { r.buildings.forEach(function (x) { if (!x.dead && x.done && x.team === team && x.type === type && !x.scenery) f = true; }); }); if (f) return true; } } catch (_) {}
    return false;
  }
  function status(team) {
    var ok = haveBld(team, 'castle') || (haveBld(team, 'stable') && haveBld(team, 'siege'));
    return { ok: ok, text: ok ? '' : tt('Needs {0}').replace('{0}', tt('a Castle, or a Stable and a Siege Workshop')) };
  }
  function tryAge(b) {   /* called by index.html tryAge() at the Castle Age; true = handled */
    if (!on() || !b || b.kind !== 'bld' || AGE[b.team] !== 3 || b.team !== 0) return false;
    if (!(b.type === 'tc' || b.type === 'castle') || !b.done) return false;
    if (ageBusy(b.team)) { toast(tt('Already advancing to the Imperial Age')); sfx('no'); return true; }
    var st = status(b.team); if (!st.ok) { toast(st.text); sfx('no'); return true; }
    if (b.queue.length >= 5) { toast(tt('Queue is full')); sfx('no'); return true; }
    if (!canAfford(b.team, T.age.cost)) { toast(tt('Not enough resources')); sfx('no'); return true; }
    pay(b.team, T.age.cost); b.queue.push({ type: 'age', t: 0, total: T.age.t, to: 4 });
    toast(tt('Advancing to the Imperial Age')); sfx('ok'); refreshPanel(true);
    return true;
  }
  var bannerT = 0;
  function banner() {
    var e = $('ageBanner'); if (!e) return;
    e.innerHTML = tt('Imperial Age') + '<small>' + tt('You have reached the Imperial Age') + '<br>' + tt('New upgrades and technologies are available') + '</small>';
    e.classList.add('in'); clearTimeout(bannerT); bannerT = setTimeout(function () { e.classList.remove('in'); }, 3800);
    sfx('victory');
  }
  var listeners = [];
  function bzBump(team) {   /* Berserkers of either side gain the player's new age's HP in place */
    if (team !== 0 || !on()) return;
    var bump = function (u) { if (!BZ[u.type] || u.dead || !DEFS[u.type]) return; var d = bzHp(AGE[0], u.type) - bzHp(AGE[0] - 1, u.type); if (d > 0) { u.hp += d; u.maxhp += d; } };
    units.forEach(bump);
    try { var st = root.PE_WINDOW && PE_WINDOW.state && PE_WINDOW.state(); if (st && st.dormant) st.dormant.forEach(function (r) { r.units.forEach(bump); }); } catch (_) {}
  }
  function ageBump(team) {
    bzBump(team);   /* the light cavalry's automatic age scaling: the extra HP of the age just reached, in place (the sleeping ones too) */
    var a = AGE[team], d = lcHp(a, 'hob') - lcHp(a - 1, 'hob'); if (!on() || !(d > 0)) return;
    var bump = function (u) { if (u.team !== team || u.dead || u.hero || u.leader || !LIGHT[u.type]) return; u.hp += d; u.maxhp += d; };
    units.forEach(bump);
    try { var st = root.PE_WINDOW && PE_WINDOW.state && PE_WINDOW.state(); if (st && st.dormant) st.dormant.forEach(function (r) { r.units.forEach(bump); }); } catch (_) {}
  }
  function aged(team) {
    ageBump(team);   /* the age-up effects hook: window event 'pe:age' + PE_IMP.onAge(fn) */
    var d = { team: team, age: AGE[team] };
    try { listeners.forEach(function (f) { try { f(d); } catch (_) {} }); root.dispatchEvent(new CustomEvent('pe:age', { detail: d })); } catch (_) {}
  }

  /* ------------------------------------------------------------------ Town Center cap ------------------------------------------------------------------ */
  function tcCount(team) {
    var n = 0, i, b;
    for (i = 0; i < buildings.length; i++) { b = buildings[i]; if (!b.dead && b.team === team && b.type === 'tc' && !b.scenery) n++; }
    try { var st = root.PE_WINDOW && PE_WINDOW.state && PE_WINDOW.state(); if (st && st.dormant) st.dormant.forEach(function (r) { r.buildings.forEach(function (x) { if (!x.dead && x.team === team && x.type === 'tc' && !x.scenery) n++; }); }); } catch (_) {}
    return n;
  }
  function tcCap(team) { return T.tcCap[Math.max(2, Math.min(4, AGE[team] | 0))] || 1; }
  function tcBlock() {   /* true (and the toast) when the player may not place another Town Center */
    if (!on()) return false;
    var cap = tcCap(0);
    if (tcCount(0) >= cap) { toast(tt('Town Center limit: {0}').replace('{0}', cap)); sfx('no'); return true; }
    return false;
  }

  /* ------------------------------------------------------------------ research ------------------------------------------------------------------ */
  function costStr(c) { return ['w', 'f', 'g', 's'].filter(function (k) { return c[k]; }).map(function (k) { return c[k] + k; }).join(' '); }
  function civOk(d, team) {
    var c = typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[team] : null;
    if (d.civ === 'gendarme') return !!(c && CIV[c] && CIV[c].gendarme);
    if (d.civ) return c === d.civ;
    if (d.noCiv && c === d.noCiv) return false;
    if (d === UPG.arbalester) return civ(team, 'archerName') === tt('Crossbowman');
    return true;
  }
  function queued(team, id) { return buildings.some(function (b) { return !b.dead && b.team === team && b.queue.some(function (q) { return q.type === 'r_' + id; }); }); }
  function avail(team, id, atType) {
    var d = ALL[id]; if (!d || (atType && d.at !== atType)) return false;
    return on() && AGE[team] >= (d.minAge || 4) && !has(team, id) && civOk(d, team) && (!d.req || has(team, d.req));
  }
  function research(b, id) {
    var d = ALL[id];
    if (!d || !b || b.dead || !b.done || b.team !== 0 || b.type !== d.at || !avail(0, id)) return false;
    if (has(0, id)) { toast(tt('Already researched')); sfx('no'); return false; }
    if (queued(0, id)) { toast(tt('Already researching')); sfx('no'); return false; }
    if (b.queue.length >= 5) { toast(tt('Queue is full')); sfx('no'); return false; }
    if (!canAfford(0, d.cost)) { toast(tt('Not enough resources')); sfx('no'); return false; }
    pay(0, d.cost); b.queue.push({ type: 'r_' + id, t: 0, total: d.t });
    toast(tt('Researching {0}').replace('{0}', tt(d.name))); sfx('ok'); refreshPanel(true);
    return true;
  }
  function bumpHp(team, id) {   /* existing units upgrade in place: hp now (atk / range follow the hooks), the sleeping ones in the roam chunks too */
    var d = ALL[id]; if (!d || !d.eff) return;
    var bump = function (u) {
      var s = d.eff[u.type]; if (!s || !s.hp || u.team !== team || u.dead || u.hero || u.leader) return;
      var h = hpOf(d, u.type, u.team); u.hp += h; u.maxhp += h;
    };
    units.forEach(bump);
    try { var st = root.PE_WINDOW && PE_WINDOW.state && PE_WINDOW.state(); if (st && st.dormant) st.dormant.forEach(function (r) { r.units.forEach(bump); }); } catch (_) {}
  }
  function done(b, q) {   /* a research finished (index.html queue loop, home.js away loop); idempotent */
    var id = String(q.type).slice(2), d = ALL[id]; if (!d) return;
    ensure(); if (up[b.team][id]) return;
    up[b.team][id] = 1; rebuild(); bumpHp(b.team, id);
    if (b.team === 0) { toast(tt('{0} researched').replace('{0}', tt(d.name))); sfx('ok'); persist(); refreshPanel(true); }
    try { listeners.forEach(function (f) { try { f({ team: b.team, tech: id }); } catch (_) {} }); root.dispatchEvent(new CustomEvent('pe:tech', { detail: { team: b.team, id: id } })); } catch (_) {}
  }
  function arqCiv(team) { var c = typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[team] : ''; return !!(c && ((CIV[c] && CIV[c].arquebus) || ARQ.civs.indexOf(c) >= 0)); }
  var arqLoading = false;
  function loadArq() {   /* the manifest tag is added lazily, only once a civ that can train him is in the Imperial Age */
    if (arqLoading || (root.POCKET_EMPIRES_SPRITES && root.POCKET_EMPIRES_SPRITES.arquebusier)) { wireArq(); return; }
    arqLoading = true;
    try { var s = document.createElement('script'); s.src = 'sprites/manifest_arquebusier.js'; s.onload = function () { wireArq(); try { refreshPanel(true); } catch (_) {} }; document.head.appendChild(s); } catch (_) {}
  }
  function registerSet(SET) {   /* the tables loadArt() builds for a directional set, for a manifest that arrived after it ran (the pattern of treb.js and portugal.js); idempotent. Without it the lazily loaded gcb / arquebusier sets never get frames and the units draw as vector stand-ins */
    var M = root.POCKET_EMPIRES_SPRITES || {}, n = 0;
    try { for (var k in M) {
      if (k.indexOf(SET + '_') !== 0) continue;
      var v = M[k]; n++;
      if (v.group === 'animation' && Array.isArray(v.files)) {
        if (!ANIM[k] && /_d\d$/.test(k)) ANIM[k] = { fps: v.fps || 6, keys: v.files.map(function (f) { return f.replace(/\.png$/, ''); }), loop: v.loop !== false, impact: v.impact_frame || 0, frames: null, dir: true, ready: false };
      } else if (v.file && !SPRM[k]) { SPRM[k] = [v.file, v.fp_w, v.fp_cx, v.fp_cy, v.w, v.h]; }
    } } catch (_) {}
    return n;
  }
  function wireArq() { try { if (root.POCKET_EMPIRES_SPRITES && root.POCKET_EMPIRES_SPRITES.arquebusier) { registerSet('arquebusier'); DIR_UNIT.arquebusier = 'arquebusier'; } } catch (_) {} }
  var gcbLoading = false;
  function wireGcb() { try { if (root.POCKET_EMPIRES_SPRITES && root.POCKET_EMPIRES_SPRITES.genoese_cb) { registerSet('genoese_cb'); DIR_UNIT.gcb = 'genoese_cb'; } } catch (_) {} }
  function loadGcb() {   /* lazy manifest, only once the Italian civ has a Castle */
    if (gcbLoading || (root.POCKET_EMPIRES_SPRITES && root.POCKET_EMPIRES_SPRITES.genoese_cb)) { wireGcb(); return; }
    gcbLoading = true;
    try { var s = document.createElement('script'); s.src = 'sprites/manifest_genoese_cb.js'; s.onload = function () { wireGcb(); try { refreshPanel(true); } catch (_) {} }; document.head.appendChild(s); } catch (_) {}
  }
  function civOf(team) { return typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[team] : ''; }
  function unitOk(team, type) {   /* the Condottiero trains only for a civ that lists it as its Imperial unique unit (Italy; nothing else shows or trains it) */
    if (type === 'highlander') { wireHighlander(); return !!(AGE[team] >= 3 && UNIQUE_BARRACKS[civOf(team)] === 'highlander' && !(typeof CAMP !== 'undefined' && CAMP)); }
    if (type === 'gcb') { var okg = !!(AGE[team] >= 3 && UNIQUE3[civOf(team)] === 'gcb' && !(typeof CAMP !== 'undefined' && CAMP)); if (okg) loadGcb(); return okg; }
    if (type === 'arquebusier') { var ok = !!(on() && AGE[team] >= 4 && arqCiv(team)); if (ok) loadArq(); return ok; }
    if (type !== 'condottiero') return true;
    return !!(on() && AGE[team] >= 4 && UNIQUE4[typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[team] : ''] === type);
  }
  function isRes(type) { return typeof type === 'string' && type.charAt(0) === 'r' && type.charAt(1) === '_' && !!ALL[type.slice(2)]; }

  /* ------------------------------------------------------------------ the command card ------------------------------------------------------------------ */
  function acts(first) {   /* extra buttons for index.html refreshPanel(): the age-up and the researches of one selected finished building of the player's */
    var out = [];
    if (first && first.kind === 'bld' && first.type === 'castle' && first.team === 0 && first.done && !first.scenery && selection.length === 1 && !(typeof CAMP !== 'undefined' && CAMP) && UNIQUE3[civOf(0)] === 'gcb' && AGE[0] >= 3) {
      loadGcb(); if (DIR_UNIT.gcb) out.push({ l: DEFS.gcb.name, s: DEFS.gcb.name, c: costStr(DEFS.gcb.cost), t: 'gcb', q: 1 });   /* Italy's Castle unique: works the moment the civ lands */
    }
    if (first && first.kind === 'bld' && first.type === 'barracks' && first.team === 0 && first.done && !first.scenery && selection.length === 1 && !(typeof CAMP !== 'undefined' && CAMP) && UNIQUE_BARRACKS[civOf(0)] === 'highlander' && AGE[0] >= 3) {
      wireHighlander(); out.push({ l: DEFS.highlander.name, s: DEFS.highlander.name, c: costStr(DEFS.highlander.cost), t: 'highlander', q: 1 });
    }
    if (!on() || (typeof CAMP !== 'undefined' && CAMP) || !first || first.kind !== 'bld' || first.team !== 0 || !first.done || first.scenery || first.use) return out;
    ensure();
    if (AGE[0] === 3 && (first.type === 'tc' || first.type === 'castle')) {
      out.push({ l: 'Advance to Imperial Age', s: 'Imperial Age', c: costStr(T.age.cost), t: 'age4', tip: function () { return status(0).text; }, ic: ICON.age, fn: function () { tryAge(first); } });
    }
    if (AGE[0] >= 3) {
      ORDER.forEach(function (id) {
        var d = ALL[id]; if (d.at !== first.type || !avail(0, id) || queued(0, id)) return;
        out.push({ l: d.name, s: d.name, c: costStr(d.cost), t: 'r_' + id, tip: function () { return tt(d.info); }, ic: ICON['r_' + id], fn: function () { research(first, id); } });
      });
    }
    if (AGE[0] >= 4) {
      if (first.type === 'castle') out.push({ l: 'Trebuchet', s: 'Trebuchet', c: costStr(DEFS.treb.cost), t: 'treb', q: 1 });
      if (first.type === 'barracks' && arqCiv(0)) { loadArq(); if (DIR_UNIT.arquebusier) out.push({ l: DEFS.arquebusier.name, s: DEFS.arquebusier.name, c: costStr(DEFS.arquebusier.cost), t: 'arquebusier', q: 1 }); }
      var u4 = UNIQUE4[typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[0] : ''];
      if (u4 && first.type === 'castle' && DEFS[u4] && DIR_UNIT[u4]) out.push({ l: DEFS[u4].name, s: DEFS[u4].name, c: costStr(DEFS[u4].cost), t: u4, q: 1 });
    }
    return out;
  }

  /* ------------------------------------------------------------------ content ------------------------------------------------------------------ */
  ORDER.forEach(function (id) {   /* pseudo DEFS rows: queue entries of a research (cost / refund / name / save all follow the unit path) */
    var d = ALL[id];
    DEFS['r_' + id] = { name: tt(d.name), t: d.t, cost: d.cost, research: true, at: d.at, minAge: d.minAge || 4 };
    if (typeof ICON !== 'undefined') ICON['r_' + id] = ICON.age;
  });
  DEFS.treb.at = 'castle'; DEFS.treb.minAge = 4; delete DEFS.treb.campOnly;   /* the existing canvas-drawn trebuchet (drawTreb) is trained at the Imperial Castle; no pack / unpack yet (Phase 3) */
  var BASE = {};
  ['knight', 'pike', 'swords', 'archer', 'mangonel', 'springald', 'ram'].forEach(function (ty) {   /* UI strings that read DEFS[type].name (roster chips, the Attack sheet's Deploying header, tooltips) show the player's upgraded name */
    var base = DEFS[ty].name; BASE[ty] = base;
    Object.defineProperty(DEFS[ty], 'name', { configurable: true, enumerable: true, get: function () { return uname(ty, 0) || base; }, set: function (v) { base = v; BASE[ty] = v; } });
  });
  (function () { var G = T.gcb; DEFS.gcb = { name: tt('Genoese Crossbowman'), hp: G.hp, atk: G.atk, rng: G.rng, cdr: G.cdr, spd: G.spd, ranged: true, cost: G.cost, t: G.t, minAge: 3, at: 'castle' };
    BONUS.gcb = { knight: G.vsArmour, hob: G.vsArmour, jn: G.vsArmour, mxbow: G.vsArmour, mlong: G.vsArmour, mhc: G.vsArmour, swords: G.vsArmour };
    try { if (typeof SIGHT !== 'undefined' && SIGHT.archer) SIGHT.gcb = SIGHT.archer; ICON.gcb = ICON.archer; } catch (_) {} })();
  (function () { var H = T.highlander; DEFS.highlander = { name: tt('Highlander'), hp: H.hp, atk: H.atk, rng: H.rng, cdr: H.cdr, spd: H.spd, cost: H.cost, t: H.t, minAge: 3, at: 'barracks' };
    try { if (typeof SIGHT !== 'undefined') SIGHT.highlander = SIGHT.swords || 5; ICON.highlander = ICON.swords; } catch (_) {} })();
  function wireHighlander() { try { var S = root.POCKET_EMPIRES_SPRITES || {}; DIR_UNIT.highlander = S.highlander ? 'highlander' : S.berserker ? 'berserker' : 'man_at_arms'; } catch (_) {} }
  wireHighlander();
  var C = T.condottiero;   /* the Italian unit: the stats and the bonus exist now, nothing trains it until a civ lists it in UNIQUE4 (Italy) and its set is loaded */
  DEFS.condottiero = { name: tt('Condottiero'), hp: C.hp, atk: C.atk, rng: C.rng, cdr: C.cdr, spd: C.spd, cost: C.cost, t: C.t, minAge: 4, at: 'castle' };
  if (!DEFS.arquebusier || DEFS.arquebusier.dev) {
    var M = DEFS.mhc;
    DEFS.arquebusier = { name: tt('Arquebusier'), hp: M.hp, atk: M.atk, rng: M.rng, cdr: ARQ.cdr, spd: ARQ.spd, ranged: true, gun: true, gunLag: ARQ.gunLag, cost: ARQ.cost, t: ARQ.t, minAge: 4, at: 'barracks' };
  }
  BONUS.arquebusier = Object.assign({}, BONUS.mhc);
  try { if (typeof SIGHT !== 'undefined' && SIGHT.mhc) SIGHT.arquebusier = SIGHT.mhc; ICON.arquebusier = ICON.mhc || ICON.swords; } catch (_) {}
  if (CIV.spa) CIV.spa.arquebus = true;
  BONUS.condottiero = { mhc: C.vsGun, mhcf: C.vsGun, cannon: C.vsGun };
  try { if (root.POCKET_EMPIRES_SPRITES && root.POCKET_EMPIRES_SPRITES.condottiero) DIR_UNIT.condottiero = 'condottiero'; if (typeof ICON !== 'undefined') ICON.condottiero = ICON.swords; } catch (_) {}
  try { var css = document.createElement('style'); css.textContent = '#pla.iv{border-color:rgba(255,225,140,.9);background:rgba(76,52,8,.88);color:#fff0b0;box-shadow:0 0 8px rgba(255,215,110,.45)}'; document.head.appendChild(css); } catch (_) {}

  if (typeof HK !== 'undefined') {   /* hotkeys (desktop command card): T advances, the rest unique per building */
    HK.age4 = 'T'; HK.arquebusier = 'R'; HK.treb = 'W'; HK.condottiero = 'E'; HK.gcb = 'Q'; HK.highlander = 'R';
    var KEYS = { halberdier: 'A', plate: 'S', arbalester: 'D', bodkin: 'F', tempered: 'X', cavalier: 'A', gendarme: 'S', barding: 'Z', lances: 'X', imperial_castle: 'A', yeomen: 'S', warwolf: 'D', ballistics: 'C' };
    Object.keys(KEYS).forEach(function (k) { HK['r_' + k] = KEYS[k]; });
  }

  root.PE_IMP = {
    T: T, UPG: UPG, TECH: TECH, UNIQUE4: UNIQUE4, up: function () { return up; }, eff: function () { return eff; },
    on: on, has: has, grant: grant, ungrant: ungrant, loadArq: loadArq, avail: avail, research: research, done: done, isRes: isRes, unitOk: unitOk, status: status, tryAge: tryAge, banner: banner, aged: aged,
    maxAge: maxAge, roman: roman, nm: nm, adv: adv, nextAge: nextAge, needTxt: needTxt, busyTxt: busyTxt,
    ARQ: ARQ, arqCiv: arqCiv, tcCap: tcCap, tcCount: tcCount, tcBlock: tcBlock, acts: acts, uname: uname, badge: badge, knightSet: knightSet, pikeSet: pikeSet, siegeSet: siegeSet, plumeImg: plumeImg, dAtk: dAtk, paviseMul: paviseMul, UNIQUE3: UNIQUE3, UNIQUE_BARRACKS: UNIQUE_BARRACKS, bonusMul: bonusMul, dPierce: dPierce, arrowMul: arrowMul, spdMul: spdMul, volley: volley, engineScale: engineScale, engineMark: engineMark, dCdr: dCdr, gunLag: gunLag, dHp: dHp, dRng: dRng, dRange2: dRange2,
    baseName: function (ty) { return BASE[ty] || DEFS[ty].name; }, exportState: exportState, load: load, merge: merge, reset: reset, persist: persist, onAge: function (f) { if (typeof f === 'function') listeners.push(f); }
  };
})(window);
