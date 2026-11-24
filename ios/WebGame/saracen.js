/* Medieval Ages: SARACEN RAIDERS (docs/RAIDS.md "Spain: Saracen raiders", docs/OVERWORLD_DESIGN.md "Spain: Saracen raiders"). In Spain the raids can come from Saracen riders: Almoravid light horse riding up from
 * al-Andalus (south, or south-east, of the home in Castile). A raid SOURCE for raid.js, the way viking.js is a source for longboats; raid.js keeps the clock, the live raiders and the pure resolver.
 *
 *   WHO     a Spanish player only (civ 'spa', or a home in Castile / Aragon / Navarre). Never sco / eng / fra.
 *   WHEN    after the grace, from the Feudal to the Castle Age (saracenMinAge..saracenMaxAge). raid.js rolls as always; for a Spanish village each raid is Saracen with probability saracenShare (0.6),
 *           else the generic bandit-camp raid; the FIRST raid is always a Saracen one. One raid at a time (the single active raid of raid.js). Set to Enemy by hand (the pseudo-realm 'Saracens', below),
 *           the raids come on their own clock (saracenEnemyFirstMin, saracenEnemyIntervalMin).
 *   ROSTER  Saracen riders (javelin light cavalry, 'jn', kiting) + a few archers / swordsmen, by tier (force()). Tier 1 is 4 men; later raids are bigger, still capped by raidMaxStrength in raid.js.
 *   TIME    fast riders: warned saracenWarnSec (75 s) + up to saracenWarnJitterSec, never under raidWarnSec. HIT AND RUN: they stay saracenLiveSec (90 s, the generic raid 150 s) then ride away for
 *           saracenFleeSec before they are gone; the gold they carry off is the resolver's, capped as every raid.
 *   BANNER  the Almoravid herald (img/herald_almoravid.png) in the warning toast, on the raid chip, on the minimap marker, on the standard the live raiders carry (index.html drawStandards via armsFor())
 *           and on the report card.
 *   REALM   no Andalusian region is baked, so the Saracens are a region-less pseudo-realm (id 90) with the herald: listed in the diplomacy panel once the first raid has come. Enemy by hand = the raids start.
 * Every knob is PE_OW.econ.tune.saracen<Key>. Deterministic: hash(world seed, raid index), never Math.random. Save: the roam sidecar key `sx` (an old save has none).
 * API  PE_SARACEN: tune() eligibleFor(civ, region) eligible() pick(n, i, first) force(tier) tierFor(r, age) dir(r) tick() launch(o) raidDone(a, o, mode) flee(a, tc, rs) armsFor(group) heraldHtml() chipOn() mmDraw(...)
 *      realmRow(list) revealed() state() exportState() restore(o) reset() */
(function (root) {
  'use strict';
  var PW = root.PE_WINDOW, H = root.PE_HOME, doc = root.document; if (!PW || !H) return;
  var X = root.PE_SARACEN = {}, S = blank(), tN = 0, css = false, img = null;
  var REALM = 90, HERALD = 'img/herald_almoravid.png', IBERIAN = [12, 13, 14, 15], IBERIAN_CIV = { spa: 1, por: 1 };   /* baked regions of the peninsula: Castile (with Leon), Aragon (with Catalonia), Navarre, Portugal */
  var K_DEF = {
    enabled: true, share: 0.6, lateFeudalMin: 12, maxAge: 3, firstRaidLethal: false, warnSec: 75, warnJitterSec: 15, liveSec: 90, fleeSec: 6, firstMinMen: 3, startKm: 60,
    enemyFirstMin: 3, enemyIntervalMin: 8
  };
  X.K_DEF = K_DEF; X.REALM = REALM; X.HERALD = HERALD;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function OWT() { return (root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.tune) || {}; }
  function R() { return root.PE_ROAM; }
  function RD() { return root.PE_RAID; }
  function now() { return typeof time === 'number' ? time : 0; }
  function clampn(v, a, b) { return v < a ? a : v > b ? b : v; }
  function K(over) {
    var t = OWT(), o = Object.assign({}, K_DEF);
    [t, over].forEach(function (src) {
      if (!src) return;
      Object.keys(K_DEF).forEach(function (k) { var v = src['saracen' + k.charAt(0).toUpperCase() + k.slice(1)]; if (v !== undefined && v !== null && typeof v === typeof K_DEF[k]) o[k] = v; });
      if (typeof src.raidSaracenShare === 'number') o.share = src.raidSaracenShare;   /* the name the owner's note gave it */
    });
    o.share = clampn(o.share, 0, 1); return o;
  }
  X.tune = K;
  function hash(a, b, c) { var h = (Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263) + Math.imul(c | 0, 2246822519)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16; return (h >>> 0) / 4294967296; }
  function rnd(tag, i, j) { return hash(((OWT().seed | 0) ^ (tag * 2654435761 + 31337)) | 0, i, j); }   /* a pure function of (world seed, what, index) */
  X.rnd = rnd;
  function on() { var r = R(); return !!(r && r.active && r.ready && !r.demo && PW.state()); }
  function blank() { return { v: 1, raids: 0, hinted: false, disc: false, enemyNext: null, hist: [] }; }
  var DIRS = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east'];
  function dirWord(a) { return DIRS[((Math.round(a / (Math.PI / 4)) % 8) + 8) % 8]; }

  /* ---------------------------------------------------------------- the rules (pure) ---------------------------------------------------------------- */
  /* is a village of this civ (home region id) a Saracen target? Anywhere on the Iberian peninsula (Spain today, Portugal later: the civ, or a home in a baked Iberian region); never Scotland, England or France */
  X.eligibleFor = function (civ, region) {
    if (civ === 'sco' || civ === 'eng' || civ === 'fra') return false;
    return !!IBERIAN_CIV[civ] || IBERIAN.indexOf(region | 0) >= 0;
  };
  X.IBERIAN = IBERIAN;
  /* late Feudal: lateFeudalMin game minutes or the Castle Age, whichever first (the same rule as the Vikings, viking.js) */
  X.lateFeudal = function (tn, age, k) { k = k || K(); return tn >= k.lateFeudalMin * 60 || age >= 3; };
  /* which source the roll of raid number n (roll index i) takes: 'sx' (Saracens) or 'camp' (the generic bandit-camp raid). The first raid of a Spanish player is Saracen; the rest by the share. */
  X.pick = function (n, i, first, share) {
    if (first) return 'sx';
    share = share === undefined || share === null ? K().share : share;
    return rnd(21, n | 0, i | 0) < share ? 'sx' : 'camp';
  };
  /* the roster by tier: JINETES ONLY (owner 2026-11-23: "it should be berserkers or jinetes depending on region"; docs/FORTIFIED_TOWNS.md "Themed raiders by region").
     No archers, no swords, no siege. raid.js sizes the pool from the power budget (raidMaxStrength x your defence) and the tier only says how big the pool may be. */
  var FORCE = { 1: { jn: 4 }, 2: { jn: 6 }, 3: { jn: 8 }, 4: { jn: 10 } };
  X.force = function (tier) { return Object.assign({}, FORCE[clampn(Math.round(tier) || 1, 1, 4)]); };
  /* the region rule for the GENERIC raid (raid.js sources): an Iberian home meets Jinetes, never the generic bandit camp */
  X.themeOk = function () {
    var k = K(), r = R(); if (!k.enabled || !on() || !r) return false;
    return X.eligibleFor(r.civ, homeRegion());
  };
  /* the tier of Saracen raid number r (1 = the first, small) at Age age */
  X.tierFor = function (r, age) { return r <= 1 ? 1 : clampn(Math.min(age || 2, 1 + Math.floor(r / 2), 4), 1, 4); };
  /* where they ride in from: south or south-east of the home (radians, y grows southward), a little spread; a pure function of (seed, r) */
  X.dir = function (r) { return (rnd(22, r | 0, 0) < 0.5 ? Math.PI / 2 : Math.PI / 4) + (rnd(23, r | 0, 0) - 0.5) * 0.3; };
  X.dirWord = dirWord;

  /* ---------------------------------------------------------------- the village, as numbers ---------------------------------------------------------------- */
  function ageNow() { try { return AGE[0] || 2; } catch (_) { return 2; } }
  function graceOn() { var r = RD(); return r && r.graceOn ? r.graceOn() : false; }
  function villageOn() { var r = RD(); return !!(r && r.hasVillage && r.hasVillage()); }
  function busy() { var r = RD(); return !!(r && r.active && r.active()); }
  function atWar() { var D = root.PE_DIPLO; return !!(D && D.atWar && D.atWar(REALM)); }
  function homeRegion() { var r = R(); return r && r.site ? r.site.k | 0 : 0; }
  X.eligible = function () {   /* a Saracen raid may come now: the right land, late Feudal, not after maxAge (the grace and the village are raid.js's business) */
    var k = K(), r = R(); if (!k.enabled || !on() || !r) return false;
    var age = ageNow(); return X.eligibleFor(r.civ, homeRegion()) && X.lateFeudal(now(), age, k) && age <= k.maxAge;
  };
  /* what raid.js roll() does at roll i: null (not an Iberian village, or too late in the game: the generic raids), 'hold' (an Iberian village before late Feudal with no Saracen raid yet: the first raid
     waits, so that it is the Saracen one), 'sx' or 'camp' */
  X.mode = function (i) {
    var k = K(), r = R(); if (!k.enabled || !on() || !r || !X.eligibleFor(r.civ, homeRegion())) return null;
    var age = ageNow(); if (age > k.maxAge) return null;
    if (!X.lateFeudal(now(), age, k)) return S.raids === 0 ? 'hold' : null;
    return X.pick(S.raids, i, S.raids === 0);
  };
  function jit(tag) { return 0.85 + 0.3 * rnd(tag, S.raids, 0); }

  /* ---------------------------------------------------------------- the clock (only for Enemy by hand: the generic clock is raid.js roll()) ---------------------------------------------------------------- */
  X.tick = function () {
    if (!on() || (typeof paused !== 'undefined' && paused) || (R().defeated)) return;
    var tn = now(); if (tn < tN && tN - tn < 5) return; tN = tn + 0.25;
    var k = K(), rd = RD(); if (!k.enabled || (rd && rd.enabled && !rd.enabled())) return;
    if (!atWar()) { S.enemyNext = null; return; }
    if (graceOn() || !villageOn()) { S.enemyNext = null; return; }
    if (S.enemyNext === null || S.enemyNext === undefined) S.enemyNext = tn + k.enemyFirstMin * 60 * jit(25);
    if (tn >= S.enemyNext && !busy()) { S.enemyNext = null; X.launch({ byHand: true }); }
  };

  /* ---------------------------------------------------------------- the raid ---------------------------------------------------------------- */
  X.launch = function (o) {
    o = o || {}; if (!on()) return null; var rd = RD(); if (!rd || !rd.launchSx || busy()) return null;
    var k = K(), hm = R().home, rN = S.raids + 1, tier = o.tier || X.tierFor(rN, ageNow()), ang = o.dir !== undefined ? o.dir : X.dir(rN), ca = Math.cos(ang), sa = Math.sin(ang);
    var warn = o.warn || Math.max(rd.warnSec ? rd.warnSec() : 75, k.warnSec + Math.floor(rnd(24, rN, 0) * (k.warnJitterSec + 1)));
    var a = rd.launchSx({ src: { id: 'saracens', kind: 'saracen', name: T('Saracens'), gx: hm.x + ca * k.startKm, gy: hm.y + sa * k.startKm }, force: X.force(tier), tier: tier, minMen: rN <= 1 ? k.firstMinMen : 0, first: rN <= 1, warn: warn,
      sx: { r: rN, live: k.liveSec } });
    if (!a) return null;
    S.raids = rN; S.disc = true;
    var eta = Math.max(1, Math.round(warn / 60)), etaT = eta === 1 ? T('1 minute') : T('{0} minutes', eta), dw = T(dirWord(a.dir)), km = rd.armyKm ? rd.armyKm() : 0;
    var hint = !S.hinted; S.hinted = true;   /* the counterplay is said once */
    try { toast(km ? T('Saracen riders come from the {0}, about {1}. Your army is {2} km from home: tap \u00bb to send it home.', dw, etaT, km) : hint ? T('Saracen riders come from the {0}, about {1}. Archers and towers keep them off.', dw, etaT) : T('Saracen riders come from the {0}, about {1}', dw, etaT)); } catch (_) {}
    heraldToast(); try { sfx('horn'); } catch (_) {}
    X.lastRaid = { n: rN, men: a.men, tier: tier, roster: Object.assign({}, a.roster), warn: warn, dir: dirWord(a.dir) };
    save(); return a;
  };
  /* raid.js: a Saracen raid is over (repelled, withdrawn, resolved by the sim, cancelled): the next Enemy-by-hand raid */
  X.raidDone = function (a, o, mode) {
    var tn = now(), k = K(); S.hist.push({ t: Math.round(tn), n: a.sx ? a.sx.r : S.raids, out: o && o.outcome || '', gold: o && o.gold | 0, men: a.men, mode: mode }); if (S.hist.length > 8) S.hist.shift();
    S.enemyNext = tn + k.enemyIntervalMin * 60; save();
  };
  /* HIT AND RUN: raid.js withdraw() asks first; the raiders turn and ride away (away from the village, the way they came) for fleeSec, then raid.js takes them off the map and settles the gold.
     Returns true when it started the ride (raid.js then waits), false when they are already riding (raid.js finishes). */
  X.flee = function (a, tc, rs) {
    if (!a || !a.sx || a.sx.flee) return false;
    a.sx.flee = 1; a.liveEnd = now() + K().fleeSec;
    var ca = Math.cos(a.dir), sa = Math.sin(a.dir), n = 0;
    (rs || []).forEach(function (e) {
      var u = e.u; if (!e.live || u.dead) return; var best = null;
      for (var L = 40; L >= 6 && !best; L -= 4) { var x = u.x + ca * L, y = u.y + sa * L; if (x < 3 || y < 3 || x > MAP - 4 || y > MAP - 4) continue; if (passable(Math.floor(x), Math.floor(y), 1)) best = [x, y]; }
      if (!best) return; u.order = { type: 'move' }; u.path = null; u.nT = 0; try { setPath(u, best[0], best[1]); n++; } catch (_) {}
    });
    try { toast(T('The Saracens ride away')); } catch (_) {}
    return true;
  };

  /* ---------------------------------------------------------------- harassment and counterplay ---------------------------------------------------------------- */
  /* The jinetes harass: the engine's kite (DEFS.jn.kite) rides them away from foot that closes in while they reload, the stakes hurt a horseman who rides through them (updUnit), and the raiders pick the nearest
     villager or outlying economy building at range. The counterplay is teachable: archers outrange them (5.5 against 4), and a tower (or castle) out-ranges them too, so the raiders keep OUT of its fire:
     liveTick() rides a raider that stands inside a tower's reach out of it, and covered() tells raid.js target() not to send them at buildings the tower guards. */
  function covers() {   /* the shooting buildings of yours, done: [{x, y, r}] (r in tiles; DEFS.range is a squared reach) */
    var out = []; try { buildings.forEach(function (b) { var d = DEFS[b.type]; if (!b.dead && b.team === 0 && b.done && !b.scenery && d && d.range && d.atk) out.push({ x: b.cx, y: b.cy, r: Math.sqrt(d.range) + 1.2 }); }); } catch (_) {}
    return out;
  }
  var cvT = -9, cvC = [];
  function cov() { var t = now(); if (t - cvT > 1 || t < cvT) { cvT = t; cvC = covers(); } return cvC; }
  X.covered = function (b) { var c = cov(); for (var i = 0; i < c.length; i++) if (Math.hypot(b.cx - c[i].x, b.cy - c[i].y) < c[i].r + 2) return true; return false; };
  X.busyU = function (u) { return u.avoidT !== undefined && u.avoidT > now(); };
  X.liveTick = function (a, rs) {
    var c = cov(); if (!c.length || a.sx.flee) return; var tn = now();
    rs.forEach(function (e) {
      var u = e.u; if (!e.live || u.dead || (u.avoidT !== undefined && u.avoidT > tn)) return;
      for (var i = 0; i < c.length; i++) {
        var d = Math.hypot(u.x - c[i].x, u.y - c[i].y); if (d >= c[i].r) continue;
        var dx = (u.x - c[i].x) / Math.max(d, 0.01), dy = (u.y - c[i].y) / Math.max(d, 0.01), x = c[i].x + dx * (c[i].r + 2.5), y = c[i].y + dy * (c[i].r + 2.5);
        x = clampn(x, 3, MAP - 4); y = clampn(y, 3, MAP - 4); u.order = { type: 'move' }; u.path = null; u.nT = 0; try { setPath(u, x, y); } catch (_) {} u.avoidT = tn + 5; u.towerAvoid = (u.towerAvoid | 0) + 1; return;
      }
    });
  };
  /* index.html damage(): in the first raid the villagers are wounded, never killed (saracenFirstRaidLethal = false); later raids may kill */
  X.floorU = function (t, amt) {
    var a = actNow(); if (!a || !a.sx || a.mode !== 'live' || t.team !== 0 || t.type !== 'vill' || a.sx.r > 1 || K().firstRaidLethal) return amt;
    return Math.max(0, Math.min(amt, t.hp - 1));
  };
  /* who drove them off, for the report card: 'towers', 'archers', 'both' or '' */
  X.repelNote = function () {
    var tw = false, ar = false; try {
      buildings.forEach(function (b) { if (!b.dead && b.team === 0 && b.done && !b.scenery && (b.type === 'tower' || b.type === 'castle')) tw = true; });
      units.forEach(function (u) { if (!u.dead && u.team === 0 && DEFS[u.type] && DEFS[u.type].ranged && !DEFS[u.type].siege && u.type !== 'vill') ar = true; });
    } catch (_) {}
    return tw && ar ? 'both' : tw ? 'towers' : ar ? 'archers' : '';
  };

  /* ---------------------------------------------------------------- the banner ---------------------------------------------------------------- */
  function arms() { if (!img && root.Image) { img = new root.Image(); img.src = HERALD; } return img; }
  if (root.Image) arms();
  X.arms = arms;
  function actNow() { var r = RD(); return r && r.act ? r.act() : null; }
  X.armsFor = function (group) {   /* index.html drawStandards: the herald for a company that holds raiders of a live Saracen raid, else null (the side's own arms) */
    var a = actNow(); if (!a || !a.sx || a.mode !== 'live' || !group) return null; var im = arms(); if (!im || !im.complete || !im.naturalWidth) return null;
    for (var i = 0; i < group.length; i++) if (group[i].team === 1 && group[i].rdn === a.n) return im;
    return null;
  };
  X.heraldHtml = function (h) { return '<img class="sxH" alt="" src="' + HERALD + '" height="' + (h || 20) + '">'; };
  function addCss() {
    if (css || !doc) return; css = true; var s = doc.createElement('style');
    s.textContent = '.toast img.sxH{height:21px;width:auto;vertical-align:middle;margin:-3px 8px -3px -6px}#raidCard img.sxH{height:24px;width:auto;float:left;margin:0 8px 2px 0}' +
      '#roamChip #roamRaid.sx{padding-left:17px;background:url(' + HERALD + ') no-repeat 3px center/10px 15px}';
    doc.head.appendChild(s);
  }
  addCss();
  function heraldToast() {   /* the herald in the warning toast: the toast() of the engine is text only, so the picture goes in front of its text */
    if (!doc) return; addCss(); var b = doc.getElementById('toasts'), t = b && b.lastElementChild; if (!t || t.querySelector('img.sxH')) return;
    var im = doc.createElement('img'); im.className = 'sxH'; im.alt = ''; im.src = HERALD; t.insertBefore(im, t.firstChild);
  }
  X.chipOn = function () { var a = actNow(); return !!(a && a.sx && K().enabled && on()); };
  /* the minimap: the dashed line from the south and the marker (a green pulse with the herald above it); same signature as PE_RAID.mmDraw's other sources */
  X.mmDraw = function (c, Xf, Yf, rim, a) {
    var r = R(), hm = r && r.home; if (!a || !a.sx || !hm) return;
    var sd = K().startKm * 0.8, ca = Math.cos(a.dir), sa = Math.sin(a.dir), frac = a.mode === 'warn' ? clampn((a.arriveAt - now()) / Math.max(1, a.total), 0, 1) : 0;
    var p0 = rim(Xf(hm.x + ca * sd), Yf(hm.y + sa * sd)), p1 = rim(Xf(hm.x), Yf(hm.y)), pp = rim(Xf(hm.x + ca * sd * frac), Yf(hm.y + sa * sd * frac)), pulse = 0.5 + 0.5 * Math.sin(now() * 6);
    c.save(); c.strokeStyle = 'rgba(63,174,106,.9)'; c.lineWidth = 1.4; c.setLineDash([3, 2.5]); c.beginPath(); c.moveTo(p0.x, p0.y); c.lineTo(p1.x, p1.y); c.stroke(); c.setLineDash([]);
    c.fillStyle = '#2f9a5a'; c.strokeStyle = '#06210f'; c.lineWidth = 1.1; c.beginPath(); c.arc(pp.x, pp.y, 3.4 + pulse * 0.9, 0, 6.2832); c.fill(); c.stroke();
    var im = arms(); if (im && im.complete && im.naturalWidth) { try { c.drawImage(im, pp.x - 5, pp.y - 19, 10, 15.7); } catch (_) {} }
    c.restore();
  };

  /* ---------------------------------------------------------------- diplomacy ---------------------------------------------------------------- */
  X.revealed = function () { return !!S.disc; };
  X.realmRow = function (out) {   /* diplomacy.js: the pseudo-realm of the Saracens (no Andalusian region is baked), once the first raid has come */
    if (!S.disc || !root.PE_ROAM || !X.eligibleFor(R().civ, homeRegion())) return; for (var i = 0; i < out.length; i++) if (out[i].id === REALM) return;
    out.push({ id: REALM, name: T('Saracens'), color: '#2f7d4a', towns: 0, yours: false, saracen: true, arms: HERALD });
  };

  /* ---------------------------------------------------------------- state, save / restore (the roam sidecar, key `sx`) ---------------------------------------------------------------- */
  function save() { try { var r = R(); if (r && r.save) r.save(); } catch (_) {} }
  X.state = function () { return JSON.parse(JSON.stringify(S)); };
  X.exportState = function () { var tn = now(); return { v: 1, raids: S.raids, hinted: S.hinted ? 1 : 0, disc: S.disc ? 1 : 0, hist: S.hist.slice(-8), enemyIn: S.enemyNext === null || S.enemyNext === undefined ? null : S.enemyNext - tn }; };
  X.restore = function (o) {
    S = blank(); tN = 0; if (!o || o.v !== 1) return;
    var tn = now(); S.raids = o.raids | 0; S.hinted = !!o.hinted; S.disc = !!o.disc; S.hist = Array.isArray(o.hist) ? o.hist.slice(-8) : []; S.enemyNext = o.enemyIn === null || o.enemyIn === undefined ? null : tn + o.enemyIn;
  };
  X.reset = function () { S = blank(); tN = 0; };
  X._set = function (o) { Object.keys(o || {}).forEach(function (k) { S[k] = o[k]; }); };   /* test hook */
})(typeof self !== 'undefined' ? self : this);
