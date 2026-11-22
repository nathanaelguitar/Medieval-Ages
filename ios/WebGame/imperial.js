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
    tcCap: { 2: 1, 3: Infinity, 4: Infinity },         /* Town Centers by age (owner 2026-11-21): Feudal 1 (the starting one), no limit from the Castle Age on (275 w + 100 s each; the 200 population limit is the practical cap) */
    condottiero: { hp: 130, atk: 14, rng: 1.1, cdr: 1.2, spd: 2.2, cost: { f: 80, g: 60 }, t: 13, vsGun: 2 }   /* Italy only (CIV unique at IV); x2 vs gunpowder (docs/OVERWORLD_DESIGN.md) */
  };
  /* upgrades (owner 2026-11-21): the knight line, then the Gendarme as a separate purchase for the French line (CIV.fra.gendarme) */
  var UPG = {
    cavalier:   { name: 'Cavalier', at: 'stable', cost: { f: 300, g: 200 }, t: 60, eff: { knight: { hp: 40, atk: 2 } }, info: '+40 HP, +2 attack for knights' },
    gendarme:   { name: 'Gendarme', at: 'stable', cost: { f: 1300, g: 700 }, t: 90, req: 'cavalier', civ: 'gendarme', eff: { knight: { hp: 50, atk: 3 } }, info: '+50 HP, +3 attack for knights' },
    halberdier: { name: 'Halberdier', at: 'barracks', cost: { f: 300, g: 200 }, t: 60, eff: { pike: { hp: 15, atk: 2 } }, info: '+15 HP, +2 attack for pikemen' },
    plate:      { name: 'Plate Man-at-Arms', at: 'barracks', cost: { f: 400, g: 300 }, t: 70, eff: { swords: { hp: 25, atk: 2 } }, info: '+25 HP, +2 attack for men-at-arms' },
    arbalester: { name: 'Arbalester', at: 'barracks', cost: { f: 250, g: 250 }, t: 60, noCiv: 'eng', eff: { archer: { hp: 5, atk: 1 } }, info: '+5 HP, +1 attack for crossbowmen' }
  };
  /* seven small stat-only techs (docs/CASTLE_AGE.md names; costs 200-350, 50-80 s) */
  var TECH = {
    imperial_castle: { name: 'Imperial Castle', at: 'castle', cost: { f: 250, g: 250 }, t: 70, castleR2: 26, info: 'Castles reach 1.5 tiles further' },
    yeomen:   { name: 'Yeomen', at: 'castle', cost: { f: 250, g: 200 }, t: 60, civ: 'eng', eff: { archer: { rng: 1 }, mlong: { rng: 1 } }, info: '+1 range for archers (England)' },
    warwolf:  { name: 'Warwolf', at: 'castle', cost: { f: 300, g: 250 }, t: 80, civ: 'eng', eff: { treb: { atk: 12 } }, info: '+12 trebuchet attack (England)' },
    bodkin:   { name: 'Bodkin Point', at: 'barracks', cost: { f: 200, g: 200 }, t: 50, eff: { archer: { atk: 1 }, mxbow: { atk: 1 }, mlong: { atk: 1 } }, info: '+1 attack for archers' },
    tempered: { name: 'Tempered Steel', at: 'barracks', cost: { f: 300, g: 200 }, t: 60, eff: { swords: { atk: 2 }, pike: { atk: 1 } }, info: '+2 attack for men-at-arms, +1 for pikemen' },
    barding:  { name: 'Plate Barding', at: 'stable', cost: { f: 350, g: 250 }, t: 70, eff: { knight: { hp: 25 }, hob: { hp: 20 } }, info: '+25 HP for knights, +20 for hobelars' },
    lances:   { name: 'Couched Lances', at: 'stable', cost: { f: 300, g: 300 }, t: 70, eff: { knight: { atk: 2 }, hob: { atk: 1 } }, info: '+2 attack for knights, +1 for hobelars' }
  };
  var ALL = {}; Object.keys(UPG).forEach(function (k) { ALL[k] = UPG[k]; UPG[k].kind = 'upg'; }); Object.keys(TECH).forEach(function (k) { ALL[k] = TECH[k]; TECH[k].kind = 'tech'; });
  var ORDER = Object.keys(UPG).concat(Object.keys(TECH));
  /* a civ's unique unit at the Imperial Age (the Spanish CIV.unique pattern, third column): Italy does not exist yet, the hook is ready */
  var UNIQUE4 = { ita: 'condottiero' };
  /* the French line buys the Gendarme (Spain and Italy: Italy is France-like, docs/OVERWORLD_DESIGN.md; the owner's rule for now is France only) */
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
    'Cavalier': 'Caballero pesado', 'Gendarme': 'Gendarme', 'Halberdier': 'Alabardero', 'Plate Man-at-Arms': 'Hombre de armas de placas', 'Arbalester': 'Ballestero experto',
    'Imperial Castle': 'Castillo imperial', 'Yeomen': 'Yeomen', 'Warwolf': 'Warwolf', 'Bodkin Point': 'Punta de bodkin', 'Tempered Steel': 'Acero templado',
    'Plate Barding': 'Barda de placas', 'Couched Lances': 'Lanzas en ristre', 'Condottiero': 'Condotiero',
    'btn::Plate Man-at-Arms': 'Placas', 'btn::Imperial Castle': 'Imperial', 'btn::Tempered Steel': 'Templado', 'btn::Plate Barding': 'Barda', 'btn::Couched Lances': 'Lanzas', 'btn::Bodkin Point': 'Bodkin', 'btn::Arbalester': 'Ballestero', 'btn::Halberdier': 'Alabardero', 'btn::Cavalier': 'Caballero',
    '+40 HP, +2 attack for knights': '+40 de vida y +2 de ataque a los caballeros', '+50 HP, +3 attack for knights': '+50 de vida y +3 de ataque a los caballeros',
    '+15 HP, +2 attack for pikemen': '+15 de vida y +2 de ataque a los piqueros', '+25 HP, +2 attack for men-at-arms': '+25 de vida y +2 de ataque a los hombres de armas',
    '+5 HP, +1 attack for crossbowmen': '+5 de vida y +1 de ataque a los ballesteros', 'Castles reach 1.5 tiles further': 'Los castillos alcanzan 1,5 casillas más lejos',
    '+1 range for archers (England)': '+1 de alcance a los arqueros (Inglaterra)', '+12 trebuchet attack (England)': '+12 de ataque al trabuquete (Inglaterra)',
    '+1 attack for archers': '+1 de ataque a los arqueros', '+2 attack for men-at-arms, +1 for pikemen': '+2 de ataque a los hombres de armas y +1 a los piqueros',
    '+25 HP for knights, +20 for hobelars': '+25 de vida a los caballeros y +20 a los hobelars', '+2 attack for knights, +1 for hobelars': '+2 de ataque a los caballeros y +1 a los hobelars',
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
  var up = [{}, {}], eff = [{}, {}], loaded = false;
  function rebuild() {
    eff = [{}, {}];
    for (var t = 0; t < 2; t++) Object.keys(up[t]).forEach(function (id) {
      var d = ALL[id]; if (!d || !d.eff) return;
      Object.keys(d.eff).forEach(function (ty) {
        var e = eff[t][ty] || (eff[t][ty] = { hp: 0, atk: 0, rng: 0 }), s = d.eff[ty];
        e.hp += s.hp || 0; e.atk += s.atk || 0; e.rng += s.rng || 0;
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
  function exportState() { return Object.keys(up[0]).filter(function (k) { return ALL[k]; }); }
  function load(list) {   /* SaveV1 hydrate: replaces the player's researched set (undefined = an old save: none), then the world's sidecar adds to it in an instance */
    up = [toSet(list), {}]; loaded = true; rebuild();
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
  function has(team, id) { ensure(); return !!(up[team] && up[team][id]); }
  var NOE = { hp: 0, atk: 0, rng: 0 };
  function E(team, type) { ensure(); var e = eff[team] && eff[team][type]; return e || NOE; }

  /* ------------------------------------------------------------------ stat hooks (index.html) ------------------------------------------------------------------ */
  function dAtk(u) { if (!on() || u.hero || u.leader) return 0; return E(u.team, u.type).atk; }
  function dHp(team, type) { if (!on()) return 0; return E(team, type).hp; }
  function dRng(u) { if (!on() || u.hero || u.leader) return 0; return E(u.team, u.type).rng; }
  function dRange2(b) { if (!on() || b.type !== 'castle') return 0; return has(b.team, 'imperial_castle') ? TECH.imperial_castle.castleR2 : 0; }
  function uname(type, team) {
    if (!on()) return null;
    ensure();
    var u = up[team];
    if (type === 'knight') return u.gendarme ? tt('Gendarme') : u.cavalier ? tt('Cavalier') : null;
    if (type === 'pike') return u.halberdier ? tt('Halberdier') : null;
    if (type === 'swords') return u.plate ? tt('Plate Man-at-Arms') : null;
    if (type === 'archer') return u.arbalester && civ(team, 'archerName') === tt('Crossbowman') ? tt('Arbalester') : null;
    return null;
  }
  /* the placeholder marker (Phase 1 replaces it with baked sprites): a team-coloured PLUME on the helmet of a Gendarme (full steel harness), a smaller CREST on a Cavalier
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
  function knightTier(team) { var k = up[team]; return k.gendarme ? 2 : k.cavalier ? 1 : 0; }
  function knightSet(u) {   /* the baked set for an upgraded knight, chosen by upgrade state; none until art/pipeline lands 'cavalier' / 'gendarme' (then the plume overlay stops) */
    if (!on() || u.type !== 'knight') return null;
    ensure(); var t = knightTier(u.team), S = root.POCKET_EMPIRES_SPRITES || {}, k = t > 1 ? 'gendarme' : t ? 'cavalier' : null;
    if (k && S[k]) return k; if (t > 1 && S.cavalier) return 'cavalier'; return null;
  }
  function badge(u, sx, sy) {
    if (!u || u.dead || !on()) return;
    ensure();
    var k = up[u.team];
    if (u.type === 'knight') {
      var t = knightTier(u.team); if (!t || knightSet(u)) return;
      var im = plumeImg(t, (TEAMC[u.team] && TEAMC[u.team].m) || '#d33'), hy = sy - HP_KNIGHT + 6;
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
  function aged(team) {   /* the age-up effects hook: window event 'pe:age' + PE_IMP.onAge(fn) */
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
    return on() && AGE[team] >= 4 && !has(team, id) && civOk(d, team) && (!d.req || has(team, d.req));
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
      u.hp += s.hp; u.maxhp += s.hp;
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
  function unitOk(team, type) {   /* the Condottiero trains only for a civ that lists it as its Imperial unique unit (Italy; nothing else shows or trains it) */
    if (type !== 'condottiero') return true;
    return !!(on() && AGE[team] >= 4 && UNIQUE4[typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[team] : ''] === type);
  }
  function isRes(type) { return typeof type === 'string' && type.charAt(0) === 'r' && type.charAt(1) === '_' && !!ALL[type.slice(2)]; }

  /* ------------------------------------------------------------------ the command card ------------------------------------------------------------------ */
  function acts(first) {   /* extra buttons for index.html refreshPanel(): the age-up and the researches of one selected finished building of the player's */
    var out = [];
    if (!on() || (typeof CAMP !== 'undefined' && CAMP) || !first || first.kind !== 'bld' || first.team !== 0 || !first.done || first.scenery || first.use) return out;
    ensure();
    if (AGE[0] === 3 && (first.type === 'tc' || first.type === 'castle')) {
      out.push({ l: 'Advance to Imperial Age', s: 'Imperial Age', c: costStr(T.age.cost), t: 'age4', tip: function () { return status(0).text; }, ic: ICON.age, fn: function () { tryAge(first); } });
    }
    if (AGE[0] >= 4) {
      ORDER.forEach(function (id) {
        var d = ALL[id]; if (d.at !== first.type || !avail(0, id) || queued(0, id)) return;
        out.push({ l: d.name, s: d.name, c: costStr(d.cost), t: 'r_' + id, tip: function () { return tt(d.info); }, ic: ICON['r_' + id], fn: function () { research(first, id); } });
      });
      if (first.type === 'castle') out.push({ l: 'Trebuchet', s: 'Trebuchet', c: costStr(DEFS.treb.cost), t: 'treb', q: 1 });
      var u4 = UNIQUE4[typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[0] : ''];
      if (u4 && first.type === 'castle' && DEFS[u4] && DIR_UNIT[u4]) out.push({ l: DEFS[u4].name, s: DEFS[u4].name, c: costStr(DEFS[u4].cost), t: u4, q: 1 });
    }
    return out;
  }

  /* ------------------------------------------------------------------ content ------------------------------------------------------------------ */
  ORDER.forEach(function (id) {   /* pseudo DEFS rows: queue entries of a research (cost / refund / name / save all follow the unit path) */
    var d = ALL[id];
    DEFS['r_' + id] = { name: tt(d.name), t: d.t, cost: d.cost, research: true, at: d.at, minAge: 4 };
    if (typeof ICON !== 'undefined') ICON['r_' + id] = ICON.age;
  });
  DEFS.treb.at = 'castle'; DEFS.treb.minAge = 4; delete DEFS.treb.campOnly;   /* the existing canvas-drawn trebuchet (drawTreb) is trained at the Imperial Castle; no pack / unpack yet (Phase 3) */
  var BASE = {};
  ['knight', 'pike', 'swords', 'archer'].forEach(function (ty) {   /* UI strings that read DEFS[type].name (roster chips, the Attack sheet's Deploying header, tooltips) show the player's upgraded name */
    var base = DEFS[ty].name; BASE[ty] = base;
    Object.defineProperty(DEFS[ty], 'name', { configurable: true, enumerable: true, get: function () { return uname(ty, 0) || base; }, set: function (v) { base = v; BASE[ty] = v; } });
  });
  var C = T.condottiero;   /* the Italian unit: the stats and the bonus exist now, nothing trains it until a civ lists it in UNIQUE4 (Italy) and its set is loaded */
  DEFS.condottiero = { name: tt('Condottiero'), hp: C.hp, atk: C.atk, rng: C.rng, cdr: C.cdr, spd: C.spd, cost: C.cost, t: C.t, minAge: 4, at: 'castle' };
  BONUS.condottiero = { mhc: C.vsGun, mhcf: C.vsGun, cannon: C.vsGun };
  try { if (root.POCKET_EMPIRES_SPRITES && root.POCKET_EMPIRES_SPRITES.condottiero) DIR_UNIT.condottiero = 'condottiero'; if (typeof ICON !== 'undefined') ICON.condottiero = ICON.swords; } catch (_) {}
  try { var css = document.createElement('style'); css.textContent = '#pla.iv{border-color:rgba(255,225,140,.9);background:rgba(76,52,8,.88);color:#fff0b0;box-shadow:0 0 8px rgba(255,215,110,.45)}'; document.head.appendChild(css); } catch (_) {}

  if (typeof HK !== 'undefined') {   /* hotkeys (desktop command card): T advances, the rest unique per building */
    HK.age4 = 'T'; HK.treb = 'W'; HK.condottiero = 'Q';
    var KEYS = { halberdier: 'A', plate: 'S', arbalester: 'D', bodkin: 'F', tempered: 'X', cavalier: 'A', gendarme: 'S', barding: 'Z', lances: 'X', imperial_castle: 'A', yeomen: 'S', warwolf: 'D' };
    Object.keys(KEYS).forEach(function (k) { HK['r_' + k] = KEYS[k]; });
  }

  root.PE_IMP = {
    T: T, UPG: UPG, TECH: TECH, UNIQUE4: UNIQUE4, up: function () { return up; }, eff: function () { return eff; },
    on: on, has: has, avail: avail, research: research, done: done, isRes: isRes, unitOk: unitOk, status: status, tryAge: tryAge, banner: banner, aged: aged,
    maxAge: maxAge, roman: roman, nm: nm, adv: adv, nextAge: nextAge, needTxt: needTxt, busyTxt: busyTxt,
    tcCap: tcCap, tcCount: tcCount, tcBlock: tcBlock, acts: acts, uname: uname, badge: badge, knightSet: knightSet, plumeImg: plumeImg, dAtk: dAtk, dHp: dHp, dRng: dRng, dRange2: dRange2,
    baseName: function (ty) { return BASE[ty] || DEFS[ty].name; }, exportState: exportState, load: load, merge: merge, reset: reset, persist: persist, onAge: function (f) { if (typeof f === 'function') listeners.push(f); }
  };
})(window);
