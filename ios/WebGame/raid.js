/* Medieval Ages: RAIDS ON THE HOME VILLAGE (slice D2; docs/RAIDS.md, docs/OVERWORLD_DESIGN.md "Defence", "Pacing"). The village is home and others can raid it, the way a
 * Clash of Clans village can be raided, but gently: no raid during the grace, the first raid is small and telegraphed, losses are capped, nothing is ever lost for good.
 *
 *   WHO     a bandit camp you have SEEN (or that lies within raidReach cells of home) and has not been cleared, or a realm that is at WAR with you (PE_DIPLO.atWar).
 *   WHEN    never during the grace; after it a roll every raidIntervalMin game minutes (seeded jitter, a probability that rises gently with Age and pop), at most one raid
 *           at a time, raidCooldownMin after each. The first raid is always tier 1 and 3-6 weak men. Game time only: nothing is simulated while the app is closed.
 *   WARNING a toast + the existing 'horn' cue + a chip under the minimap + a marker line on the minimap: raidWarnSec (75 s) or more before the raiders arrive.
 *   AT HOME the raiders spawn as live team-1 units at the window edge and attack-move to the village (the normal fog and combat code); walls, towers, garrisons and your men matter.
 *   AWAY    the village is off-screen: PE_HOME.raidResolve (pure, home.js) decides at the arrival time: repelled / partial / breached, capped losses, damage only (never deleted).
 *           Back home ONE toast and a small report card ("Raid on your village: ...") with a View button.
 *   Every knob is PE_OW.econ.tune.raid<Key> (defaults: PE_HOME.RAID_K). Deterministic: hash(world seed, roll index), never Math.random.
 *   Save: the roam sidecar key `rd` (times relative to the game clock). A raid is never in a dormant record: leaving home mid-fight resolves the survivors by the sim.
 * API  PE_RAID: tick() state() export() restore(o) reset() start(o) chipText() mmDraw(c, X, Y, rim) spare(u) floor(b, amt) defence() sources() active() history() */
(function (root) {
  'use strict';
  var PW = root.PE_WINDOW, H = root.PE_HOME, ENC = root.PE_ENC, doc = root.document; if (!PW || !H) return;
  var X = root.PE_RAID = {}, S = blank(), tN = 0, chipT = '', css = false, cardEl = null, cardT = 0;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function K() { return H.raidTune(); }
  function R() { return root.PE_ROAM; }
  function OWT() { return (root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.tune) || {}; }
  function clampn(v, a, b) { return v < a ? a : v > b ? b : v; }
  function now() { return typeof time === 'number' ? time : 0; }
  function blank() { return { v: 1, n: 0, rolls: 0, next: null, cd: 0, act: null, hist: [], rep: null }; }
  function hash(a, b, c) { var h = (Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263) + Math.imul(c | 0, 2246822519)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16; return (h >>> 0) / 4294967296; }
  function rnd(tag, i, j) { return hash(((OWT().seed | 0) ^ (tag * 2654435761)) | 0, i, j); }   /* a pure function of (world seed, what, index): no Math.random */
  function on() { var r = R(); return !!(r && r.active && r.ready && !r.demo && PW.state()); }
  var DIRS = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east'];
  function dirWord(a) { return DIRS[((Math.round(a / (Math.PI / 4)) % 8) + 8) % 8]; }

  /* ---------------------------------------------------------------- grace ---------------------------------------------------------------- */
  /* The home grace period belongs to the pacing model (docs/OVERWORLD_DESIGN.md "Pacing"): PE_ROAM.graceActive / PE_OW.graceActive (a shared helper, if one lands) or
     PE_RENC.grace() (roamenc.js: ends at the earliest of the cap, the Castle Age + 7 min, or a camp seen) answers; without any of them the plain clock of the table
     (PE_OW.tune.graceMin minutes of play) is used. ONE place to change. */
  function graceOn() {
    var r = R(), o = root.PE_OW;
    try {
      if (r && typeof r.graceActive === 'function') return !!r.graceActive();
      if (o && typeof o.graceActive === 'function') return !!o.graceActive();
      if (root.PE_RENC && PE_RENC.active() && typeof PE_RENC.grace === 'function') return !!PE_RENC.grace().active;   /* the pacing model (roamenc.js): cap, Castle Age + 7 min, or a camp seen */
    } catch (_) {}
    var t = o && o.tune; return !!t && now() < (t.graceMin || 0) * 60;
  }
  X.graceOn = graceOn;

  /* ---------------------------------------------------------------- the village, as numbers ---------------------------------------------------------------- */
  /* every building and soldier of yours near home, live (window) or off-screen (dormant chunks), in GLOBAL tiles; ref = the object, to apply damage to */
  function eachOwn(fn) {
    var st = PW.state(), ox = st.ox, oy = st.oy, i;
    for (i = 0; i < buildings.length; i++) { var b = buildings[i]; if (!b.dead && b.team === 0 && !b.scenery) fn(b, 'b', b.cx + ox, b.cy + oy, true); }
    for (i = 0; i < units.length; i++) { var u = units[i]; if (!u.dead && u.team === 0) fn(u, 'u', u.x + ox, u.y + oy, true); }
    st.dormant.forEach(function (rec) {
      rec.buildings.forEach(function (b) { if (!b.dead && b.team === 0 && !b.scenery) fn(b, 'b', b.cx !== undefined ? b.cx : b.tx + b.size / 2, b.cy !== undefined ? b.cy : b.ty + b.size / 2, false); });
      rec.units.forEach(function (u) { if (!u.dead && u.team === 0) fn(u, 'u', u.x, u.y, false); });
    });
  }
  /* PE_HOME.raidResolve's `defence`, plus refs {id: building}; only things within defR tiles of the home Town Center belong to the village */
  X.defence = function () {
    var r = R(), hm = r && r.home, k = K(), d = { tc: 0, walls: 0, gates: 0, stakes: 0, towers: 0, castles: 0, garrison: 0, soldiers: {}, gold: Math.floor(res[0].g), buildings: [] }, refs = {}, tcs = [];
    if (!hm) return { def: d, refs: refs };
    eachOwn(function (e, kind, gx, gy) { if (kind === 'b' && e.type === 'tc' && e.done && Math.hypot(gx - hm.x, gy - hm.y) < k.defR) tcs.push([gx, gy]); });
    d.tc = tcs.length ? 1 : 0;
    eachOwn(function (e, kind, gx, gy) {
      if (Math.hypot(gx - hm.x, gy - hm.y) > k.defR) return;
      if (kind === 'u') { if (e.type !== 'vill') d.soldiers[e.type] = (d.soldiers[e.type] || 0) + 1; return; }
      if (!e.done) return;
      if (e.garrison && e.garrison.length) d.garrison += e.garrison.length;
      var t = e.type;
      if (t === 'stonewall') d.walls++; else if (t === 'gate') d.gates++; else if (t === 'palisade') d.stakes++; else if (t === 'tower') d.towers++; else if (t === 'castle') d.castles++;
      else if (t !== 'tc') {
        var dd = 99; tcs.forEach(function (c) { dd = Math.min(dd, Math.hypot(gx - c[0], gy - c[1])); }); if (dd === 99) dd = Math.hypot(gx - hm.x, gy - hm.y);
        d.buildings.push({ id: e.id, type: t, hp: e.hp, maxhp: e.maxhp, d: Math.round(dd * 10) / 10 }); refs[e.id] = e;
      }
    });
    return { def: d, refs: refs };
  };
  X.defenceValue = function () { return H.raidDefenceValue(X.defence().def, K()); };

  /* ---------------------------------------------------------------- who raids ---------------------------------------------------------------- */
  function tierForCells(d) { return clampn(1 + Math.floor(d / 65), 1, 4); }   /* realm towns: tier by distance (maxTierDist 260 cells / 4), as the camps */
  /* the places a raid can come from, nearest first: uncleared camps you have seen or within raidReach cells; the nearest discovered town of every realm at war with you */
  X.sources = function () {
    var r = R(), st = PW.state(), hm = r && r.home, k = K(), out = [];
    if (!hm || !st) return out;
    var theme = raidTheme();   /* the region's raider theme (docs/FORTIFIED_TOWNS.md "Themed raiders by region"): Iberia first, then the Atlantic */
    if (root.PE_RENC && PE_RENC.active()) PE_RENC.list('bandits').forEach(function (p) {
      if (PE_RENC.cleared(p.id) || !(PE_RENC.seen(p.id) || p.d <= k.reach)) return;
      out.push({ id: p.id, kind: 'camp', name: theme === 'vk' ? T('Vikings') : theme === 'sx' ? T('Saracens') : T('Bandits'), theme: theme || null, tier: p.tier, d: p.d, gx: (p.cx - st.c0x) * st.F, gy: (p.cy - st.c0y) * st.F, civ: p.data && p.data.civ || null });
    });
    var D = root.PE_DIPLO; if (D && D.realms) D.realms().forEach(function (rl) {
      if (rl.yours || !D.atWar(rl.id) || (root.PE_REALM && PE_REALM.subdued && PE_REALM.subdued(rl.id))) return; var best = null, bd = 1e9;
      st.sites.forEach(function (s) { if ((D.realmOf ? D.realmOf(s.k) : s.k) !== rl.id || (root.PE_ENDLESS && !PE_ENDLESS.discovered(s.gx, s.gy))) return; var dd = Math.hypot(s.gx - hm.x, s.gy - hm.y); if (dd < bd) { bd = dd; best = s; } });
      if (best) out.push({ id: 'realm:' + rl.id, kind: 'realm', name: rl.name, tier: tierForCells(bd / st.F), d: bd / st.F, gx: best.gx, gy: best.gy, civ: null });
    });
    if (root.PE_VIKING) out = out.filter(function (s) { return s.id !== 'realm:26'; });   /* the Vikings come by longboat only (viking.js) */
    out.sort(function (a, b) { return a.d - b.d || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); });
    return out;
  };
  /* the regional raider theme of THIS home: 'sx' (Iberian: Jinetes), 'vk' (Atlantic: berserkers) or null (the generic camp). No second region system: the two
     raider modules' own eligibility rules answer (docs/FORTIFIED_TOWNS.md). A killed module (vikingEnabled / saracenEnabled false) hands its homes back to bandits. */
  function raidTheme() {
    var r = R(); if (!r || !r.site) return null;
    try { if (root.PE_SARACEN && PE_SARACEN.themeOk && PE_SARACEN.themeOk()) return 'sx'; } catch (_) {}
    try { if (root.PE_VIKING && PE_VIKING.themeOk && PE_VIKING.themeOk()) return 'vk'; } catch (_) {}
    return null;
  }
  function playable(t) {   /* the same substitutions as the camps (roamenc.js): a unit whose sprite set is not loaded fights as its nearest kin */
    try { if (typeof MS_ON !== 'undefined' && (t === 'mxbow' || t === 'mlong' || t === 'jn' || t === 'mhc') && !MS_ON[t]) return 'archer'; if (t === 'hob' && typeof HOB_ON !== 'undefined' && !HOB_ON) return 'knight'; } catch (_) {}
    return t;
  }
  /* the raiders: the camp's roster, the weakest men first, as many as the power budget allows (at least minMen, at most maxMen) */
  function fitRoster(force, budget, minMen, maxMen) {
    var list = []; Object.keys(force).sort().forEach(function (t) { for (var i = 0; i < force[t]; i++) list.push(t); });
    list.sort(function (a, b) { return (H.raidUnitPower(a) - H.raidUnitPower(b)) || (a < b ? -1 : a > b ? 1 : 0); });
    var out = {}, sum = 0, n = 0;
    for (var i = 0; i < list.length && n < maxMen; i++) { var p = H.raidUnitPower(list[i]); if (n >= minMen && sum + p > budget) break; out[list[i]] = (out[list[i]] || 0) + 1; sum += p; n++; }
    return out;
  }
  function popNow() { try { return popOf(0); } catch (_) { return 0; } }
  function ageNow() { try { return AGE[0] || 2; } catch (_) { return 2; } }
  /* build the raid of number n from a source: tier by the source's distance, capped by your Age; the strength by Age and town size, never above raidMaxStrength x your defence */
  function plan(src, n, o) {   /* o (Viking raids, viking.js): { force, tier, minMen, first } */
    o = o || {}; var EA = root.PE_ENEMY, k = K(), age = ageNow(), tier = o.tier || (n <= 1 ? 1 : clampn(Math.min(src.tier, age, n === 2 ? 2 : 4), 1, 4)), force;
    if (EA && !o.force && !o.tier) tier = EA.raidTier(tier, age, n);   /* enemyage.js: from the 3rd raid on, at least tier 2 in the Castle Age and tier 3 in the Imperial one */
    var D = H.raidDefenceValue(X.defence().def, k), cap = (EA && !o.force ? EA.raidMaxStrength(age, k.maxStrength) : k.maxStrength) * Math.max(D, k.minDef);
    var maxMen = (o.force ? o.first : n <= 1) ? k.firstMaxMen : k.maxMen, minMen = Math.max(k.minMen, o.minMen || 0), themed = !o.force && src.theme ? src.theme : null;
    if (themed) {   /* the region's raider: Berserkers (Atlantic) or Jinetes (Iberia), sized by the power budget, never siege (docs/FORTIFIED_TOWNS.md) */
      var ty = themed === 'vk' ? 'berserker' : 'jn', cnt = Math.max(minMen, Math.min(maxMen, Math.round(cap / Math.max(1, H.raidUnitPower(ty)))));
      force = {}; force[ty] = cnt;
    } else force = o.force ? Object.assign({}, o.force) : (EA ? EA.forRaid(tier, src.civ) : ENC.banditForce(tier, src.civ));   /* a raid on you is of the full enemy age, whatever the distance of its camp */
    var full = H.raidRosterPower(force) * (1 + k.ageMul * (age - 2)) * (1 + k.popMul * popNow());
    var roster = fitRoster(force, Math.min(full, cap), minMen, maxMen), men = 0; Object.keys(roster).forEach(function (t) { men += roster[t]; });
    if (EA && !o.force && !themed) { roster = EA.addSiege(roster, src, tier, age); men = 0; Object.keys(roster).forEach(function (t) { men += roster[t]; }); }   /* enemyage.js: a ram / mangonel in a big realm raid from the Castle Age */
    var ang = Math.atan2(src.gy - R().home.y, src.gx - R().home.x);
    return { n: n, src: { id: src.id, kind: src.kind, name: src.name, theme: themed }, tier: tier, roster: roster, men: men, power: Math.round(H.raidRosterPower(roster)), pm: EA ? EA.powerMul(age) : 1, dir: ang, mode: 'warn', ids: [] };
  }

  /* ---------------------------------------------------------------- the clock ---------------------------------------------------------------- */
  function jitter(i) { return 0.85 + 0.3 * rnd(3, S.n, i); }
  function homeTC() {
    var r = R(), hm = r && r.home, st = PW.state(), best = null, bd = 1e9; if (!hm) return null;
    for (var i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.team !== 0 || b.dead || b.scenery || b.type !== 'tc' || !b.done) continue; var d = Math.hypot(b.cx + st.ox - hm.x, b.cy + st.oy - hm.y); if (d < bd) { bd = d; best = b; } }
    return bd < K().defR * 1.5 ? best : null;
  }
  X.atHome = function () { return !!homeTC(); };
  function anyVillage() { var yes = false; eachOwn(function (e, kind) { if (kind === 'b' && e.type === 'tc') yes = true; }); return yes; }
  function raidP(first) {
    var k = K(); if (first) return k.firstP;
    return clampn((k.pBase + k.pAge * (ageNow() - 2) + k.pPop * popNow()) * (root.PE_ENEMY ? root.PE_ENEMY.raidFreq() : 1), 0, k.pMax);   /* enemyage.js: the level's raid frequency */
  }
  X.tick = function () {
    if (!on() || (typeof paused !== 'undefined' && paused) || (R().defeated)) return;
    if (root.PE_VIKING) { try { PE_VIKING.tick(); } catch (_) {} }   /* the Vikings' threat clock (viking.js) */
    if (root.PE_SARACEN) { try { PE_SARACEN.tick(); } catch (_) {} }   /* the Saracens' Enemy-by-hand clock (saracen.js) */
    var tn = now(); if (tn < tN && tN - tn < 5) return; tN = tn + 0.25;
    var k = K();
    if (!k.enabled) { if (S.act) cancel(); return; }
    if (S.rep && !S.rep.shown && homeTC()) showReport();
    var a = S.act;
    if (a) { if (a.mode === 'warn') { if (tn >= a.arriveAt) arrive(); } else liveTick(); return; }
    if (tn < S.cd) return;
    var dl = S.n === 0 && root.PE_ENEMY ? root.PE_ENEMY.firstRaidSec() : 0;   /* the level (Easy): the first raid comes later */
    if (graceOn()) { S.next = tn + k.intervalMin * 60 * jitter(0) + dl; return; }
    if (S.next === null || S.next === undefined || tn - S.next > 30) S.next = tn + k.intervalMin * 60 * jitter(0) + dl;   /* never set, or the clock jumped past it (a test, a long pause): the first roll is a full interval away, not at once */
    if (tn >= S.next) roll();
  };
  function roll() {
    var k = K(), tn = now(), i = S.rolls++, first = S.n === 0;
    S.next = tn + k.intervalMin * 60 * jitter(i + 1);
    if (!anyVillage()) return;
    var srcs = X.sources(), md = null; try { md = root.PE_SARACEN ? PE_SARACEN.mode(i) : null; } catch (_) {}   /* an Iberian village: Saracen riders or the camps (saracen.js); 'hold' = the first raid waits for late Feudal */
    if (md === 'hold') return; if (md === 'camp' && !srcs.length) md = 'sx';
    if (!srcs.length && md !== 'sx') return;
    if (rnd(1, S.n, i) >= raidP(first)) return;
    if (md === 'sx') { var sxa = null; try { sxa = PE_SARACEN.launch(); } catch (_) {} if (sxa || !srcs.length) return; }
    var src = srcs[0];
    if (!first && srcs.length > 1) { var w = srcs.map(function (s) { return 1 / (1 + s.d / 25); }), tot = w.reduce(function (a, b) { return a + b; }, 0), x = rnd(2, S.n, i) * tot, j = 0; while (j < w.length - 1 && x >= w[j]) { x -= w[j]; j++; } src = srcs[j]; }
    launch(src);
  }
  /* how far (km = tiles) the army is from the village: the marching party, else the group the window follows; 0 when it is at home or there is none */
  function armyKm() {
    var r = R(), hm = r && r.home; if (!hm) return 0;
    try { var pa = H.position && H.position(), g = pa ? { gx: pa.x, gy: pa.y, n: pa.n } : r.info().group; if (!g || !g.n) return 0; var d = Math.hypot(g.gx - hm.x, g.gy - hm.y); return d > 12 ? Math.round(d) : 0; } catch (_) { return 0; }
  }
  /* start a raid now from a source (tests and the roll): the warning begins, the raiders arrive raidWarnSec (+ up to 30 s) later */
  function launch(src, warn) {
    var k = K(), a = plan(src, S.n + 1), tn = now(), w = warn !== undefined && warn !== null ? warn : (root.PE_ENEMY ? root.PE_ENEMY.warnAdd(k.warnSec) : k.warnSec) + Math.floor(rnd(4, S.n, S.rolls) * 31);
    S.n++; a.warnAt = tn; a.arriveAt = tn + w; a.total = w; S.act = a;
    var eta = Math.max(1, Math.round(w / 60)), etaT = eta === 1 ? T('1 minute') : T('{0} minutes', eta), dw = T(dirWord(a.dir));
    var km = armyKm();   /* owner 2026-11-21: warned while the army was 90 km out and did not know what to do: say how far it is and that » sends it home */
    var line;
    if (src.kind === 'realm') line = km ? T('Raiders from {0} approach from the {1}, about {2}. Your army is {3} km from home: tap \u00bb to send it home.', src.name, dw, etaT, km) : T('Raiders from {0} approach from the {1}, about {2}', src.name, dw, etaT);
    else if (src.theme) line = km ? T('{0} approach from the {1}, about {2}. Your army is {3} km from home: tap \u00bb to send it home.', T(src.name), dw, etaT, km) : T('{0} approach from the {1}, about {2}', T(src.name), dw, etaT);   /* a regional raider names itself (Vikings, Saracens), not the bandits */
    else line = km ? T('Bandits approach from the {0}, about {1}. Your army is {2} km from home: tap \u00bb to send it home.', dw, etaT, km) : T('Bandits approach from the {0}, about {1}', dw, etaT);
    try { toast(line); } catch (_) {}
    try { sfx('horn'); } catch (_) {}
    X.lastWarn = { n: a.n, sec: w, at: tn, dir: dirWord(a.dir) };
    return a;
  }
  X.start = function (o) {
    o = o || {}; if (!on()) return null;
    var srcs = X.sources(), src = o.src ? srcs.filter(function (s) { return s.id === o.src; })[0] : srcs[0];
    if (!src && o.fake) { var hm = R().home; src = { id: 'test', kind: 'camp', name: T('Bandits'), tier: o.tier || 1, d: 20, gx: hm.x + 60, gy: hm.y, civ: null }; }
    if (!src) return null;
    return launch(src, o.warn);
  };

  /* a Viking raid (viking.js): the roster, the sea route and the warning time come from the caller; the same plan(), arrival, fight and resolver (docs/VIKINGS.md) */
  X.launchVk = function (o) {
    o = o || {}; if (!on() || S.act || !o.src || !o.force) return null;
    var a = plan(o.src, S.n + 1, { force: o.force, tier: o.tier, minMen: o.minMen, first: o.first }), tn = now(), w = root.PE_ENEMY ? root.PE_ENEMY.warnAdd(o.warn || K().warnSec) : (o.warn || K().warnSec);
    S.n++; a.warnAt = tn; a.arriveAt = tn + w; a.total = w; a.vk = o.vk || {}; S.act = a;
    X.lastWarn = { n: a.n, sec: w, at: tn, dir: dirWord(a.dir), vk: 1 };
    return a;
  };
  /* a Saracen raid (saracen.js): fast riders from the south; the same plan(), arrival, fight and resolver, a shorter stay (a.sx.live) and a ride away (docs/RAIDS.md) */
  X.launchSx = function (o) {
    o = o || {}; if (!on() || S.act || !o.src || !o.force) return null;
    var a = plan(o.src, S.n + 1, { force: o.force, tier: o.tier, minMen: o.minMen, first: o.first }), tn = now(), w = root.PE_ENEMY ? root.PE_ENEMY.warnAdd(o.warn || K().warnSec) : (o.warn || K().warnSec);
    S.n++; a.warnAt = tn; a.arriveAt = tn + w; a.total = w; a.sx = o.sx || { r: 1 }; S.act = a;
    X.lastWarn = { n: a.n, sec: w, at: tn, dir: dirWord(a.dir), sx: 1 };
    return a;
  };
  X.warnSec = function () { return K().warnSec; };
  X.act = function () { return S.act; };
  X.hasVillage = function () { return anyVillage(); };
  X.armyKm = function () { return typeof armyKm === 'function' ? armyKm() : 0; };
  /* ---------------------------------------------------------------- arrival ---------------------------------------------------------------- */
  function arrive() {
    var a = S.act, tc = homeTC();
    if (tc && spawnLive(a, tc)) { a.mode = 'live'; a.liveEnd = now() + (a.sx && a.sx.live ? a.sx.live : K().liveMaxS); a.nextRet = now() + 2; try { toast(T('The raiders have arrived!')); } catch (_) {} return; }
    resolveAway(a, a.roster, 'away');
  }
  function freeSpot(cx, cy, taken) {
    for (var r = 0; r < 7; r++) for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) {
      if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue; var x = Math.floor(cx) + i, y = Math.floor(cy) + j, key = x + ',' + y;
      if (x < 2 || y < 2 || x > MAP - 3 || y > MAP - 3 || taken[key] || !passable(x, y, 1)) continue; taken[key] = 1; return [x + 0.5, y + 0.5];
    }
    return null;
  }
  function spawnLive(a, tc) {
    var dx = Math.cos(a.dir), dy = Math.sin(a.dir), sx = null, sy = null, L;
    if (a.vk && root.PE_VIKING) { var lp = PE_VIKING.landing(a, tc); if (lp) { sx = lp[0]; sy = lp[1]; } }   /* a longboat: the raiders step ashore on the shore nearest the village (viking.js) */
    for (L = sx === null ? 80 : 0; L >= 8; L -= 2) { var x = tc.cx + dx * L, y = tc.cy + dy * L; if (x < 3 || y < 3 || x > MAP - 4 || y > MAP - 4) continue; if (passable(Math.floor(x), Math.floor(y), 1) && (L >= 14 || sx === null)) { sx = x; sy = y; if (L >= 14) break; } }
    if (sx === null) { for (L = 12; L < 60 && sx === null; L += 2) for (var q = 0; q < 12 && sx === null; q++) { var an = a.dir + q * 0.5236, x2 = tc.cx + Math.cos(an) * L, y2 = tc.cy + Math.sin(an) * L; if (x2 > 3 && y2 > 3 && x2 < MAP - 4 && y2 < MAP - 4 && passable(Math.floor(x2), Math.floor(y2), 1)) { sx = x2; sy = y2; } } }
    if (sx === null) return false;
    var taken = {}, types = [], made = [];
    Object.keys(a.roster).sort().forEach(function (t) { for (var i = 0; i < a.roster[t]; i++) types.push(t); });
    types.forEach(function (t) {
      var sp = freeSpot(sx, sy, taken); if (!sp) return;
      var u = mkUnit(1, playable(t), sp[0], sp[1]); u.rdn = a.n; applyStance(u, 'agg'); u.sallyT = 0; made.push(u); a.ids.push(u.id);
    });
    if (!made.length) return false;
    made.forEach(function (u) { target(u, tc); });
    return true;
  }
  var ECO = { farm: 1, house: 1, woodyard: 1, mill: 1, mine: 1, market: 1 };
  /* where a raider goes: the nearest of your economy buildings (farms, houses, camps, the market: the outlying ones are the first he meets), else the nearest building that is not a field of stakes */
  function target(u, fallback) {
    var best = null, bd = 1e9, any = null, ad = 1e9, sxm = !!(S.act && S.act.sx && root.PE_SARACEN);
    for (var i = 0; i < buildings.length; i++) {
      var b = buildings[i]; if (b.dead || b.team !== 0 || b.scenery || b.type === 'palisade') continue; var d = Math.hypot(b.cx - u.x, b.cy - u.y);
      if (sxm && PE_SARACEN.covered(b)) continue;   /* the riders keep out of a tower's reach (saracen.js) */
      if (ECO[b.type] && b.done && d < bd) { bd = d; best = b; } if (d < ad) { ad = d; any = b; }
    }
    var t = best || any || fallback; if (!t) return false;
    u.order = { type: 'amove', x: t.cx, y: t.cy, tgt: null }; u.path = null; u.nT = 0; setPath(u, t.cx, t.cy); return true;
  }
  function isR(u, a) { return u.rdn !== undefined || (a && a.ids && a.ids.indexOf(u.id) >= 0); }
  /* every raider of this raid, live or (never meant to be) asleep in a dormant chunk */
  function raiders(a) {
    var out = [], st = PW.state(), i; if (!a) return out;
    for (i = 0; i < units.length; i++) if (units[i].team === 1 && !units[i].dead && isR(units[i], a)) out.push({ u: units[i], live: true });
    st.dormant.forEach(function (rec) { rec.units.forEach(function (u) { if (u.team === 1 && !u.dead && isR(u, a)) out.push({ u: u, live: false, rec: rec }); }); });
    return out;
  }
  function purge(a) {   /* removes the raiders from the world; returns what was left of the roster */
    var left = {}, st = PW.state();
    raiders(a).forEach(function (e) {
      left[e.u.type] = (left[e.u.type] || 0) + 1; e.u.dead = true;
      if (e.live) { var i = units.indexOf(e.u); if (i >= 0) units.splice(i, 1); selection = selection.filter(function (s) { return s !== e.u; }); } else { var j = e.rec.units.indexOf(e.u); if (j >= 0) e.rec.units.splice(j, 1); }
    });
    st.dp = null; return left;
  }
  /* live raiders: tick */
  function liveTick() {
    var a = S.act, tn = now(), tc = homeTC(), rs = raiders(a), k = K();
    if (!tc) { var left = purge(a); resolveAway(a, left, 'away', true); return; }   /* you left the village mid-fight: the rest is settled by the sim */
    if (!rs.length) { repelled(a, tc); return; }
    if (rs.some(function (e) { return !e.live; })) { var dl = purge(a); resolveAway(a, dl, 'away', true); return; }
    if (a.sx && root.PE_SARACEN) { try { PE_SARACEN.liveTick(a, rs, tc); } catch (_) {} }
    if (tn >= a.nextRet && !(a.sx && a.sx.flee)) {
      a.nextRet = tn + 3;
      rs.forEach(function (e) { var u = e.u; if (a.sx && PE_SARACEN.busyU(u)) return; if (u.order && (u.order.type === 'idle' || (u.order.type === 'amove' && !u.path && !u.order.tgt && !u.moving))) target(u, tc); });
    }
    if (tn >= a.liveEnd) withdraw(a, tc, rs);
  }
  function floatAt(tc, str, col) { try { texts.push({ x: tc.cx, y: tc.cy - 2, str: str, t: 0, col: col || '#ffd27a' }); } catch (_) {} }
  function repelled(a, tc) {
    var k = K(), bounty = Math.min(k.bountyMax, Math.round(a.power * k.bountyPerPower));
    res[0].g += bounty; floatAt(tc, '+' + bounty + ' ' + T('gold')); if (a.sx && root.PE_SARACEN) { try { var by = PE_SARACEN.repelNote(); if (by) toast(T(by === 'both' ? 'Repelled by towers and archers' : by === 'towers' ? 'Repelled by towers' : 'Repelled by archers')); } catch (_) {} }
    try { toast(T('Raid repelled: +{0} gold', bounty)); } catch (_) {}
    finish(a, { outcome: 'repelled', gold: 0, bounty: bounty, dmg: [] }, 'home');
  }
  function withdraw(a, tc, rs) {   /* the raiders did not break through in time: they take a capped share of the gold and leave; the damage they did is already on the buildings */
    if (a.sx && root.PE_SARACEN) { var fl = false; try { fl = PE_SARACEN.flee(a, tc, rs); } catch (_) {} if (fl) return; }   /* hit and run: they ride away first (saracen.js) */
    var left = purge(a), d = X.defence(), o = H.raidResolve(d.def, { n: a.n, roster: left, pm: a.pm }, K());
    if (o.outcome === 'repelled') {   /* the defence held: nothing stolen; the raiders it already killed are paid (a defence that killed 2 of 3 used to earn nothing when the last one stayed out of reach at the time limit) */
      var k2 = K(), killed = Math.max(0, a.power - Math.round(H.raidRosterPower(left)));
      o.gold = 0; o.bounty = Math.min(k2.bountyMax, Math.round(killed * k2.bountyPerPower));
    }
    o.dmg = [];
    res[0].g = Math.max(0, res[0].g - o.gold); res[0].g += o.bounty;
    try { toast(o.gold ? T('The raiders withdrew with {0} gold', o.gold) : T('The raiders withdrew')); } catch (_) {}
    finish(a, o, 'home');
  }
  /* the sim: the village is off-screen (or was left mid-fight): one pure answer, applied to the live and the dormant buildings */
  function resolveAway(a, roster, mode, partial) {
    var d = X.defence(), o = H.raidResolve(d.def, { n: a.n, roster: roster, pm: a.pm }, K());
    res[0].g = Math.max(0, res[0].g - o.gold); res[0].g += o.bounty;
    var hit = 0; o.dmg.forEach(function (x) { var b = d.refs[x.id]; if (b && x.hp < b.hp) { b.hp = x.hp; hit++; } });
    o.hit = hit; if (partial) o.partial = 1;
    finish(a, o, mode);
  }
  function finish(a, o, mode) {
    var k = K(), h = { n: a.n, t: Math.round(now()), src: a.src.name, tier: a.tier, men: a.men, out: o.outcome, gold: o.gold | 0, bounty: o.bounty | 0, dmg: o.hit !== undefined ? o.hit : (o.dmg ? o.dmg.length : 0), mode: mode };
    S.hist.push(h); if (S.hist.length > 5) S.hist.shift();
    try { if (root.PE_RATING_LOCAL) root.PE_RATING_LOCAL.raid(h, o); } catch (_) {}   /* the hidden local rating (ratinglocal.js; offline only) */
    S.act = null; S.cd = now() + k.cooldownMin * 60; S.next = S.cd;
    if (mode === 'away') S.rep = { n: a.n, out: o.outcome, gold: h.gold, bounty: h.bounty, dmg: h.dmg, src: a.src.name, shown: false };
    if (a.sx) { h.sx = 1; if (S.rep && S.rep.n === a.n) { S.rep.sx = 1; if (o.outcome === 'repelled' && root.PE_SARACEN) { try { S.rep.by = PE_SARACEN.repelNote(); } catch (_) {} } } }
    X.last = h;
    if (a.vk && root.PE_VIKING) { try { PE_VIKING.raidDone(a, o, mode); } catch (_) {} }
    if (a.sx && root.PE_SARACEN) { try { PE_SARACEN.raidDone(a, o, mode); } catch (_) {} }
  }
  function cancel() { var a = S.act; if (a) { purge(a); if (a.vk && root.PE_VIKING) { try { PE_VIKING.raidDone(a, { outcome: 'cancelled' }, 'cancel'); } catch (_) {} } if (a.sx && root.PE_SARACEN) { try { PE_SARACEN.raidDone(a, { outcome: 'cancelled' }, 'cancel'); } catch (_) {} } } S.act = null; }

  /* ---------------------------------------------------------------- hooks the engine calls ---------------------------------------------------------------- */
  /* index.html acquire(): in the first raids the raiders leave villagers alone */
  X.spare = function (u) { if (S.act && S.act.sx) return false; return u.rdn !== undefined && u.rdn <= K().safeRaids; };
  /* index.html damage(): a raid never destroys the Town Center, and in the first raids nothing at all: the blow is cut so a building stops at its floor */
  X.floor = function (b, amt) {
    var a = S.act; if (!a || a.mode !== 'live' || b.team !== 0) return amt; var k = K(), fl = b.type === 'tc' ? 0.25 : a.n <= k.safeRaids ? k.hpFloor : 0; if (fl <= 0) return amt;
    return Math.max(0, Math.min(amt, b.hp - b.maxhp * fl));
  };
  X.active = function () { return S.act ? { n: S.act.n, mode: S.act.mode, men: S.act.men, tier: S.act.tier, eta: Math.max(0, S.act.arriveAt - now()), dir: dirWord(S.act.dir), src: S.act.src.name, vk: !!S.act.vk, sx: !!S.act.sx } : null; };
  X.history = function () { return S.hist.slice(); };
  X.state = function () { return JSON.parse(JSON.stringify(S, function (k, v) { return k === 'ids' ? undefined : v; })); };
  X.enabled = function () { return !!K().enabled; };

  /* ---------------------------------------------------------------- the chip and the minimap ---------------------------------------------------------------- */
  function mmss(s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }
  X.chipText = function () {
    var a = S.act; if (!a && root.PE_VIKING) return PE_VIKING.chipText();   /* a Viking threat or a refused demand counting down */
    if (!a || !K().enabled || !on()) return '';
    if (a.mode === 'warn' && a.sx) return T('Saracens in {0}', mmss(a.arriveAt - now()));
    if (a.mode === 'warn') return a.vk ? T(a.vk.foot ? 'Vikings in {0}' : 'Longboats in {0}', mmss(a.arriveAt - now())) : T('Raid in {0}', mmss(a.arriveAt - now()));
    var n = raiders(a).length; return T('Raiders: {0}', n);
  };
  /* a marker line from where the raiders set out to the village and a pulsing dot where they are (X, Y: global tile -> minimap pixel; rim: clamp onto the circle) */
  X.mmDraw = function (c, Xf, Yf, rim) {
    var a = S.act, r = R(), hm = r && r.home; if (!a || !hm || !K().enabled) return;
    if (a.sx && root.PE_SARACEN) return PE_SARACEN.mmDraw(c, Xf, Yf, rim, a);
    if (a.vk && root.PE_VIKING) return PE_VIKING.mmDraw(c, Xf, Yf, rim, a);   /* the longboat's sea route and marker */
    var sd = K().startDist, ca = Math.cos(a.dir), sa = Math.sin(a.dir), frac = a.mode === 'warn' ? clampn((a.arriveAt - now()) / Math.max(1, a.total), 0, 1) : 0;
    var p0 = rim(Xf(hm.x + ca * sd), Yf(hm.y + sa * sd)), p1 = rim(Xf(hm.x), Yf(hm.y)), pp = rim(Xf(hm.x + ca * sd * frac), Yf(hm.y + sa * sd * frac)), pulse = 0.5 + 0.5 * Math.sin(now() * 6);
    c.save(); c.strokeStyle = 'rgba(229,83,75,.8)'; c.lineWidth = 1.3; c.setLineDash([3, 2.5]); c.beginPath(); c.moveTo(p0.x, p0.y); c.lineTo(p1.x, p1.y); c.stroke(); c.setLineDash([]);
    c.fillStyle = '#e5534b'; c.strokeStyle = '#2a0a08'; c.lineWidth = 1.1; c.beginPath(); c.arc(pp.x, pp.y, 3.4 + pulse * 0.9, 0, 6.2832); c.fill(); c.stroke(); c.restore();
  };

  /* ---------------------------------------------------------------- the report card ---------------------------------------------------------------- */
  function addCss() {
    if (css || !doc) return; css = true; var s = doc.createElement('style');
    s.textContent = '#raidCard{position:fixed;left:8px;top:52px;z-index:42;box-sizing:border-box;width:min(236px,calc(100vw - 16px));padding:8px 10px 9px;border-radius:12px;background:rgba(14,18,11,.94);border:1px solid #c9a253;color:#efe8d6;font:12px/1.35 Palatino,Georgia,serif;box-shadow:0 6px 18px rgba(0,0,0,.5)}' +
      '#raidCard b{display:block;color:#ecd29a;font-size:13px;letter-spacing:.02em;margin-bottom:2px}#raidCard .rcL{color:#d9d1bd}#raidCard .rcL.bad{color:#ff9a8a}#raidCard .rcL.ok{color:#9fe08a}' +
      '#raidCard .rcB{display:flex;gap:6px;margin-top:6px}#raidCard button{flex:1;font:700 12px Palatino,Georgia,serif;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:9px;padding:6px 8px;cursor:pointer;touch-action:manipulation}#raidCard button.ghost{flex:0 0 auto;background:rgba(10,14,9,.8);color:#ecd29a}';
    doc.head.appendChild(s);
  }
  function hideCard() { if (cardEl) cardEl.style.display = 'none'; }
  function showReport() {
    var rp = S.rep; if (!rp || rp.shown || !doc) return; rp.shown = true; addCss();
    var rep = rp.out === 'repelled', lines = [];
    if (rp.sx && rep && rp.by) lines.push('<div class="rcL">' + T(rp.by === 'both' ? 'Repelled by towers and archers' : rp.by === 'towers' ? 'Repelled by towers' : 'Repelled by archers') + '</div>');
    if (rep) lines.push('<div class="rcL ok">' + T('Repelled') + (rp.bounty ? ' · ' + T('+{0} gold', rp.bounty) : '') + '</div>');
    else { lines.push('<div class="rcL bad">' + T('Gold lost: {0}', rp.gold) + '</div>'); lines.push('<div class="rcL">' + T('Buildings damaged: {0}', rp.dmg) + '</div>'); }
    try { toast(T('Raid on your village: {0}', rep ? T('repelled') : (rp.dmg === 1 ? T('{0} gold lost, 1 building damaged', rp.gold) : T('{0} gold lost, {1} buildings damaged', rp.gold, rp.dmg)))); } catch (_) {}
    if (!cardEl) {
      cardEl = doc.createElement('div'); cardEl.id = 'raidCard'; doc.body.appendChild(cardEl);
      ['pointerdown', 'touchstart', 'mousedown'].forEach(function (n) { cardEl.addEventListener(n, function (ev) { ev.stopPropagation(); }); });
      cardEl.addEventListener('click', function (ev) {
        var b = ev.target.closest ? ev.target.closest('button[data-a]') : null; if (!b) return; ev.stopPropagation();
        if (b.getAttribute('data-a') === 'view') { var r = R(); try { if (root.PE_ENDLESS && r && r.home) PE_ENDLESS.lookAt(r.home.x, r.home.y); } catch (_) {} }
        hideCard();
      });
    }
    cardEl.innerHTML = (rp.sx && root.PE_SARACEN ? PE_SARACEN.heraldHtml(24) : '') + '<b>' + (rp.sx ? T('Saracen riders raid your village') : T('Raid on your village')) + '</b>' + lines.join('') + '<div class="rcB"><button type="button" data-a="view">' + T('View') + '</button><button type="button" class="ghost" data-a="x" aria-label="' + T('Close') + '">&#215;</button></div>';
    cardEl.style.display = 'block'; cardT = now() + 20;
    if (!X._iv) X._iv = setInterval(function () { if (cardEl && cardEl.style.display !== 'none' && now() > cardT) hideCard(); }, 1000);
  }
  X.report = function () { return S.rep ? Object.assign({}, S.rep) : null; };
  X.cardShown = function () { return !!cardEl && cardEl.style.display !== 'none'; };

  /* ---------------------------------------------------------------- save / restore (the roam sidecar, key `rd`) ---------------------------------------------------------------- */
  X.export = X.exportState = function () {
    var tn = now(), a = S.act;
    return { v: 1, n: S.n, rolls: S.rolls, next: S.next === null || S.next === undefined ? null : S.next - tn, cd: Math.max(0, S.cd - tn), hist: S.hist.slice(), rep: S.rep ? Object.assign({}, S.rep) : null,
      act: a ? { n: a.n, src: a.src, tier: a.tier, roster: a.roster, men: a.men, power: a.power, pm: a.pm || 1, dir: a.dir, mode: a.mode, total: a.total, warnIn: a.arriveAt - tn, liveIn: a.liveEnd !== undefined ? a.liveEnd - tn : null, ids: a.ids.slice(), vk: a.vk || null, sx: a.sx || null } : null };
  };
  X.restore = function (o) {
    S = blank(); tN = 0; hideCard(); if (!o || o.v !== 1) return;
    var tn = now(); S.n = o.n | 0; S.rolls = o.rolls | 0; S.next = o.next === null || o.next === undefined ? null : tn + o.next; S.cd = tn + (o.cd || 0); S.hist = Array.isArray(o.hist) ? o.hist.slice(-5) : []; S.rep = o.rep || null;
    var a = o.act; if (a && a.roster) {
      S.act = { n: a.n | 0, src: a.src || { name: '' }, tier: a.tier || 1, roster: a.roster, men: a.men | 0, power: a.power || 0, pm: a.pm || 1, dir: a.dir || 0, mode: a.mode === 'live' ? 'live' : 'warn', total: a.total || 60, ids: a.ids || [], warnAt: tn - (a.total - a.warnIn), arriveAt: tn + a.warnIn, vk: a.vk || undefined, sx: a.sx || undefined };
      if (a.mode === 'live') { S.act.liveEnd = tn + (a.liveIn || 0); S.act.nextRet = tn + 1; units.forEach(function (u) { if (u.team === 1 && S.act.ids.indexOf(u.id) >= 0) u.rdn = S.act.n; }); }
    }
  };
  X.reset = function () { cancelSafe(); S = blank(); tN = 0; hideCard(); };
  function cancelSafe() { try { if (S.act && PW.state()) cancel(); } catch (_) {} }
  X._set = function (o) { Object.keys(o || {}).forEach(function (k) { S[k] = o[k]; }); };   /* test hook */
})(typeof self !== 'undefined' ? self : this);
