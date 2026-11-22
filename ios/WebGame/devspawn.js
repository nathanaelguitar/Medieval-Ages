/* DEVELOPER SPAWN SWITCH. Never reachable from the app: index.html injects this file only when the URL carries ?spawn= or ?spawnfoe= AND the page
   is on file:// or localhost (the same guard as ?fresh / ?cheat). See docs/DEV_SWITCHES.md.

     index.html?spawn=condottiero,berserker,arquebusier,genoese_cb,monk#world     a few of each next to the Town Center, team 0
     index.html?spawn=all&spawnn=6#world                                           every known unit, 6 each (default 4)
     index.html?spawnfoe=berserker#world                                           hostile ones (team 1), 9 tiles away, to be fought

   Two phases. (1) At parse time (we are document.write-injected, so the parser waits for us): write a <script> tag for each wanted unit's
   sprites/manifest_<set>.js, so the existing loadArt() builds its ANIM tables like any other set. A manifest that is not there yet (the art
   agents are still baking) fails quietly, the unit is skipped with a toast, and the next reload picks it up with no code change.
   (2) After the page has loaded: register the unit types (DIR_UNIT + a DEFS copy of the nearest existing unit, ONLY here, so skirmish and the
   campaign never see them) and, once the roam world is running, spawn them. Nothing is added to a menu, roster, shop or save:
   dev units are left out of the roam save and the dormant export, so a reload without the switch never meets an unknown unit type.
   Keys: G cycles the selected dev unit's animation preview: idle, walk, attack, death, (heal), then back to live. */
(function () {
  'use strict';
  var root = window, L = root.location;
  var GUARD = /^(file:|https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?([\/?#]|$))/;
  function guardOk(href) { return GUARD.test(String(href || '')); }
  var Q = L.search + L.hash;
  function param(name, q) { var m = new RegExp('[?&#]' + name + '=([^&#]*)').exec(q === undefined ? Q : q); return m ? decodeURIComponent(m[1]) : null; }

  /* name in the URL -> set key, the unit type it plays as, and the existing unit whose stats it borrows (placeholders until the real ones) */
  var KNOWN = {
    condottiero: { set: 'condottiero', base: 'swords', name: 'Condottiero' },
    berserker: { set: 'berserker', base: 'swords', name: 'Berserker' },
    highlander: { set: 'highlander', base: 'swords', name: 'Highlander' },
    arquebusier: { set: 'arquebusier', base: 'mhc', name: 'Arquebusier', gun: true },   /* the hand cannoneer's gun code path, on foot */
    genoese_cb: { set: 'genoese_cb', base: 'archer', name: 'Genoese Crossbowman' },
    monk: { set: 'monk', base: 'monk', name: 'Monk' },                                   /* DEFS.monk already exists (monk.js); no attack */
    treb: { set: 'trebuchet', base: 'treb', name: 'Trebuchet' }                          /* the real DEFS.treb (siege); drawn by treb.js (idle / fire / wind / move / death) */
  };
  var ALIAS = { trebuchet: 'treb', trebuchets: 'treb', genoese: 'genoese_cb', crossbow: 'genoese_cb', arquebus: 'arquebusier', arcabuzeiro: 'arquebusier', condottieri: 'condottiero', berserkers: 'berserker', monks: 'monk' };
  var ANIMS = ['idle', 'walk', 'attack', 'death', 'heal'];

  function names(raw) {
    var out = [], bad = [];
    if (raw == null) return { ok: out, bad: bad };
    raw.split(/[,+;]/).forEach(function (s) {
      s = s.trim().toLowerCase(); if (!s) return;
      if (s === 'all') { Object.keys(KNOWN).forEach(function (k) { if (out.indexOf(k) < 0) out.push(k); }); return; }
      s = ALIAS[s] || s;
      if (KNOWN[s]) { if (out.indexOf(s) < 0) out.push(s); } else bad.push(s);
    });
    return { ok: out, bad: bad };
  }

  var D = root.PE_DEVSPAWN = { guardOk: guardOk, names: names, KNOWN: KNOWN, on: false, missing: {}, spawned: 0, log: [] };
  D.miss = function (set) { D.missing[set] = true; try { console.warn('spawn: ' + set + ' sprites not found yet (sprites/manifest_' + set + '.js)'); } catch (_) {} };
  if (!guardOk(L.href)) return;
  var friends = names(param('spawn')), foes = names(param('spawnfoe'));
  if (!friends.ok.length && !foes.ok.length) { friends.bad.concat(foes.bad).forEach(function (b) { try { console.warn('spawn: unknown unit "' + b + '" ignored'); } catch (_) {} }); return; }
  D.on = true;
  var n = parseInt(param('spawnn'), 10); D.n = n > 0 ? Math.min(n, 12) : 4;
  friends.bad.concat(foes.bad).forEach(function (b) { try { console.warn('spawn: unknown unit "' + b + '" ignored'); } catch (_) {} });
  var want = friends.ok.slice(); foes.ok.forEach(function (k) { if (want.indexOf(k) < 0) want.push(k); });
  D.want = want;

  /* ---- phase 1: the manifests, written while the parser waits ---- */
  if (document.readyState === 'loading') {
    want.forEach(function (k) {
      document.write('<script src="sprites/manifest_' + KNOWN[k].set + '.js" onerror="PE_DEVSPAWN.miss(\'' + KNOWN[k].set + '\')"><\/script>');
    });
  }

  /* ---- phase 2: types, spawn, key ---- */
  var have = {};
  function register() {
    var S = root.POCKET_EMPIRES_SPRITES || {};
    try { if (root.PE_VIKING && PE_VIKING.ensureDefs) PE_VIKING.ensureDefs(); } catch (_) {}   /* the real berserker (viking.js) and condottiero (imperial.js) win over a dev copy */
    want.forEach(function (k) {
      var K = KNOWN[k];
      if (!S[K.set]) { D.missing[K.set] = true; return; }
      have[k] = true;
      var type = k;
      if (!DEFS[type]) {
        var b = DEFS[K.base];
        if (!b) { delete have[k]; return; }
        var d = Object.assign({}, b);
        d.name = tr(K.name); d.dev = true;
        if (K.gun) {   /* foot gunner: the hand cannoneer without the horse, the arquebus's slow ignite-then-fire (about 0.65 s) */
          delete d.mounted; delete d.dismount; delete d.remount; delete d.minAge; delete d.at; d.gunLag = 0.65; d.ranged = true; d.gun = true;
        }
        DEFS[type] = d;
      }
      DIR_UNIT[type] = K.set;
      try { if (typeof ICON !== 'undefined' && !ICON[type] && ICON[K.base]) ICON[type] = ICON[K.base]; if (typeof SIGHT !== 'undefined' && !SIGHT[type] && SIGHT[K.base]) SIGHT[type] = SIGHT[K.base]; } catch (_) {}
    });
  }
  /* the arquebusier's own clips on the existing gunner path (only for that type; every other gun keeps the hand cannon's) */
  function wireArquebus() {
    var oIgnite = root.gunIgnite, oShot = root.gunShot, oPlay = root.playS;
    function swapped(fn, from, to) {   /* run the hand cannon's effect with one of its clips swapped for the arquebus's */
      return function (src) {
        if (!src || src.type !== 'arquebusier') return fn.apply(this, arguments);
        var keep = root.playS;
        root.playS = function (k, v, sm) { return keep.call(this, k === from ? to : k, v, sm); };
        try { return fn.apply(this, arguments); } finally { root.playS = keep; }
      };
    }
    if (typeof oIgnite === 'function' && typeof oPlay === 'function') root.gunIgnite = swapped(oIgnite, 'hand_gonne_ignite', 'arquebus_ignite');
    if (typeof oShot === 'function' && typeof oPlay === 'function') root.gunShot = swapped(oShot, 'hand_gonne_shot', 'arquebus_shot');
  }

  /* ---- saves never see a dev unit ---- */
  function guardSaves() {
    var R = root.PE_ROAM, W = root.PE_WINDOW;
    if (R && typeof R.save === 'function') {
      var oSave = R.save;
      R.save = function () {
        var keep = units.filter(function (u) { return u._dev; });
        if (!keep.length) return oSave.apply(this, arguments);
        var all = units; units = units.filter(function (u) { return !u._dev; });
        try { return oSave.apply(this, arguments); } finally { units = all; }
      };
    }
    if (W && typeof W.exportDormant === 'function') {
      var oExp = W.exportDormant;
      W.exportDormant = function (asObject) {
        var o = oExp.call(this, true);
        o.chunks.forEach(function (c) { c.units = c.units.filter(function (u) { return !u._dev; }); });
        o.chunks = o.chunks.filter(function (c) { return c.units.length || c.buildings.length || (c.res && c.res.length) || c.resGen; });
        return asObject ? o : JSON.stringify(o);
      };
    }
  }

  /* ---- placement ---- */
  function place(tc, list, team, fronts, taken) {
    var cx = tc.tx + tc.size / 2, cy = tc.ty + tc.size / 2, T = list.length, made = [], ref = freeTileAround(tc);
    list.forEach(function (k, ti) {
      /* one column per type along the screen's horizontal ((+1,-1) in tiles), in front of the Town Center ((+1,+1) is screen-down); the first
         front that has ground the Town Center can walk to wins (a river or a wall must not strand a foe nobody can reach) */
      var off = (ti - (T - 1) / 2) * 2.4, picked = [];
      for (var fi = 0; fi < fronts.length && picked.length < D.n; fi++) {
        var fr = fronts[fi], ax = cx + fr[0] + off, ay = cy + fr[1] - off, cand = [];
        for (var j = Math.floor(ay) - 6; j <= Math.floor(ay) + 6; j++) for (var i = Math.floor(ax) - 6; i <= Math.floor(ax) + 6; i++) {
          if (!passable(i, j, team) || taken[i + ',' + j]) continue;
          cand.push([i, j, Math.hypot(i + 0.5 - ax, j + 0.5 - ay)]);
        }
        cand.sort(function (p, q) { return p[2] - q[2]; });
        for (var m = 0; m < cand.length && picked.length < D.n; m++) {
          if (!findPath(ref[0], ref[1], cand[m][0], cand[m][1], 0)) continue;
          picked.push(cand[m]); taken[cand[m][0] + ',' + cand[m][1]] = 1;
        }
      }
      picked.forEach(function (c) {
        var u = mkUnit(team, k, c[0] + 0.5, c[1] + 0.5);
        u._dev = true; u.hd = team === 0 ? Math.PI * 0.25 : Math.PI * 1.25; made.push(u);
      });
    });
    return made;
  }
  var done = false, toasted = false;
  function trySpawn() {
    var R = root.PE_ROAM;
    if (!R || !R.active || !R.ready || typeof started === 'undefined' || !started || over) { if (R && !R.active) done = false; return; }
    if (done) return;
    var tc = buildings.find(function (b) { return b.type === 'tc' && b.team === 0 && !b.dead && !b.scenery; });
    if (!tc) return;   /* the Town Center is asleep (the group is away from home): wait until it is in the window */
    done = true;
    var miss = want.filter(function (k) { return !have[k]; });
    if (miss.length && !toasted) { toasted = true; miss.forEach(function (k) { try { toast('spawn: ' + k + ' sprites not found yet'); } catch (_) {} }); }
    var taken = {}, mine = place(tc, friends.ok.filter(function (k) { return have[k]; }), 0, [[tc.size / 2 + 4, tc.size / 2 + 4], [tc.size / 2 + 4, tc.size / 2 - 2], [tc.size / 2 + 8, tc.size / 2 + 8]], taken);
    var foe = place(tc, foes.ok.filter(function (k) { return have[k]; }), 1, [[tc.size / 2 + 13, tc.size / 2 + 4], [tc.size / 2 + 4, tc.size / 2 + 13], [tc.size / 2 + 13, tc.size / 2 - 3], [tc.size / 2 + 9, tc.size / 2 + 12]], taken);
    D.spawned += mine.length + foe.length; D.mine = mine; D.foe = foe;
    D.log.push('spawned ' + mine.length + ' friends, ' + foe.length + ' foes');
    try { console.log('spawn: ' + D.log[D.log.length - 1]); } catch (_) {}
  }

  /* ---- G: animation preview ---- */
  function wireDirSprite() {
    var o = root.dirSprite;
    if (typeof o !== 'function') return;
    root.dirSprite = function (u) {
      var clip = u && u._devAnim;
      if (!clip) return o.apply(this, arguments);
      var set = dirSet(rideSet(u)); if (!set) return o.apply(this, arguments);
      var d = dirIndex(u.hd || 0), t = teamAnim(set, u.team, clip, d);
      if (!t || !t.a) return o.apply(this, arguments);
      u._dir = true; u._hold = false;
      var ph = Math.floor((time - (u._devT0 || 0)) * t.a.fps), n = t.a.keys.length;
      var f = dirFrame(set, u.team, clip, d, clip === 'death' ? Math.min(n - 1, ph) : ph);   /* a death plays once and holds its last frame */
      if (f) u._lastF = f; else if (u._lastF) f = u._lastF;
      return f || o.apply(this, arguments);
    };
  }
  function animsOf(u) {
    var set = dirSet(rideSet(u)), d = dirIndex(u.hd || 0);
    return ANIMS.filter(function (c) { var t = set && teamAnim(set, u.team, c, d); return t && t.a; });
  }
  function cycle() {
    var sel = selection.filter(function (u) { return u._dev && !u.dead; });
    if (!sel.length) return false;
    var u0 = sel[0], list = animsOf(u0).concat([null]), cur = u0._devAnim || null, nx = list[(list.indexOf(cur) + 1) % list.length];
    if (list.indexOf(cur) < 0) nx = list[0];
    sel.forEach(function (u) { u._devAnim = nx; u._devT0 = time; if (nx) { u.order = { type: 'idle' }; u.path = null; u.moving = false; u.engaged = -9; } });
    D.lastAnim = nx; try { console.log('spawn: preview ' + (nx || 'live') + ' (' + u0.type + ')'); } catch (_) {}
    return true;
  }
  addEventListener('keydown', function (e) {
    if (e.key !== 'g' && e.key !== 'G' || e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target, tg = t && t.tagName; if (t && (t.isContentEditable || tg === 'TEXTAREA' || tg === 'INPUT' || tg === 'SELECT')) return;
    if (typeof selection !== 'undefined' && cycle()) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
  D.cycle = cycle;

  function boot() {
    try { register(); wireArquebus(); wireDirSprite(); if (root.PE_ROAM && root.PE_WINDOW) { D._guarded = true; guardSaves(); } } catch (e) { try { console.warn('spawn: setup failed ' + e); } catch (_) {} return; }
    /* roam objects may arrive after load: guardSaves is retried until PE_ROAM / PE_WINDOW exist */
    var tries = 0, t = setInterval(function () {
      try {
        if (root.PE_ROAM && root.PE_WINDOW && !D._guarded) { D._guarded = true; guardSaves(); }
        trySpawn();
      } catch (e) { if (++tries < 3) try { console.warn('spawn: ' + e); } catch (_) {} }
    }, 400);
    D.stop = function () { clearInterval(t); };
  }
  if (document.readyState === 'complete') boot(); else addEventListener('load', boot);
})();
