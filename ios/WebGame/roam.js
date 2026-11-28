/* Medieval Ages: ROAM, the open world played in the real game view (docs/OVERWORLD_DESIGN.md "Open map, compressed like AoE2 campaign scenarios",
 * "Reference points: AoE gameplay, Clash of Clans meta"; engine: docs/ENGINE_WINDOW_SPIKE.md). Behind the hidden World flag (#world, localStorage
 * pe_world=1, or hold the title 2 s): the World menu card calls PE_ROAM.begin().
 *
 * What it is: an AoE-style Feudal start (Town Center + 5 villagers, 350 wood / 600 food / 250 gold / 100 stone, nothing else) at the civ's home
 * settlement (Stirling / Winchester / Tours / Burgos) on ONE continuous compressed map (window.js: sliding active window over a global tile map,
 * 1 tile = 1 km, 28 tile chunks). Cities are real places made of the existing building art (cities.js) and are neutral scenery. The overview map
 * (overworld.js) is optional chrome behind the small Map button: it shows the roam position as the army marker, and the army it is sent to is
 * where the group walks when the map closes. The village you build is the HOME: it is saved with the rest of the roam state (SaveV1 slot 'roam' +
 * the sidecar localStorage pe_roam_v1: origin, dormant chunks) by the normal autosave triggers and restored on re-entry.
 *
 *   PE_ROAM.begin(opts)   start or restore (the World card); opts { fresh, civ, start, G, F }
 *   PE_ROAM.save()        write the roam slot now (autosaveNow routes here while active)
 *   PE_ROAM.defeat(why)   the defeat / stranded card ("Want to try a different civ?"); PE_ROAM.status() says whether the run is stranded
 *   PE_ROAM.openMap()     the optional overview map; PE_ROAM.go(gx, gy) walk the group to a global tile; PE_ROAM.info() / ff(steps) / snap() for tests
 * Demo / spike: #roam[&win=96&g=2048&f=6&start=fr-reims&margin=8] starts the unsaved spike scene (window centred on the start site, G 1024).
 */
(function (root) {
  'use strict';
  var PW = root.PE_WINDOW, doc = root.document; if (!PW) return;
  var DEMO = /^#roam/.test((root.location && root.location.hash) || '');
  var SIDE = 'pe_roam_v1', SLOT = 'roam';
  var R = { ready: false, active: false, demo: DEMO, goal: null, home: null, pf: { n: 0, ms: 0, nulls: 0, max: 0 }, steerT: 0, need: false, err: null, mapOpen: false, restored: false, saves: 0, saveErr: null };
  root.PE_ROAM = R;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function num(k, d) { var v = parseFloat(PW.hp(k, d)); return isFinite(v) ? v : d; }
  function loadScript(src) { return new Promise(function (ok, bad) { var s = doc.createElement('script'); s.src = src; s.onload = ok; s.onerror = function () { bad(new Error('load ' + src)); }; doc.head.appendChild(s); }); }
  var HOME_ID = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos', hre: 'de-ulm', por: 'pt-evora', ita: 'it-siena' }, FOE_DEF = { sco: 'eng', eng: 'sco', fra: 'eng', spa: 'fra', hre: 'fra', por: 'spa', ita: 'fra' };
  /* the global map is square: G tiles covers the whole baked world at F tiles per cell plus a margin of wilderness / sea on every side (7 bytes a tile: about 55 MB) */
  function worldG(world, F) { return Math.ceil((Math.max(world.W, world.H) * F + 80) / 28) * 28; }

  function fits(tx, ty, sz, pad) {
    for (var j = ty - pad; j < ty + sz + pad; j++) for (var i = tx - pad; i < tx + sz + pad; i++) {
      if (i < 2 || j < 2 || i > MAP - 3 || j > MAP - 3) return false;
      var k = j * MAP + i; if (tiles[k] >= 2 || grid[k] !== 1 || elev[k] !== 0 || resMap.has(k)) return false;
    }
    return true;
  }
  function findSpot(sz, pad, pref) {
    var best = null, bc = 1e9;
    for (var ty = 4; ty < MAP - 4 - sz; ty++) for (var tx = 4; tx < MAP - 4 - sz; tx++) {
      if (!fits(tx, ty, sz, pad)) continue; var c = Math.hypot(tx + sz / 2 - pref[0], ty + sz / 2 - pref[1]); if (c < bc) { bc = c; best = [tx, ty]; }
    }
    return best;
  }

  /* the A* is capped at 4000 steps (docs/ENGINE_WINDOW_SPIKE.md): every walk is planned in short hops (steer below), never one long search */
  var wrapped = false;
  function wrapPathfinding() {
    if (wrapped) return; wrapped = true;
    var orig = findPath;
    findPath = function (a, b, c, d, e) { var t0 = performance.now(), r = orig(a, b, c, d, e), ms = performance.now() - t0, p = R.pf; p.n++; p.ms += ms; if (ms > p.max) p.max = ms; if (r === null) p.nulls++; return r; };   // eslint-disable-line no-global-assign
  }
  var worldP = null;
  R.getWorld = function () {   // the baked world, decoded once (the picker, pickHome and begin share it)
    if (!worldP) worldP = (async function () {
      if (!root.MAWorld) await loadScript('world_decode.js');
      if (!root.MA_WORLD) await loadScript('world_inline.js');
      var w = await root.MAWorld.fromInline(root.MA_WORLD); R.lastWorld = w; return w;
    })().catch(function (e) { worldP = null; throw e; });
    return worldP;
  };
  function rand32() { try { var a = new Uint32Array(1); root.crypto.getRandomValues(a); return a[0] >>> 0; } catch (_) { return (Math.random() * 4294967296) >>> 0; } }
  /* PE_ROAM.pickHome(civ, seed, avoid, world, opts): the start settlement the engine would choose (homepick.js; pure). World defaults to the decoded one (null before the first
     getWorld()). avoid = [{x, y}] cells of other players; opts.near = {x, y, maxKm} keeps a clan mate close to a leader. */
  R.pickHome = function (civ, seed, avoid, world, opts) {
    world = world || R.lastWorld; if (!world || !root.PE_HOMEPICK) return null;
    return root.PE_HOMEPICK.pick(world, civ, seed, avoid, opts);
  };
  function readSide() { try { var o = JSON.parse(root.localStorage.getItem(SIDE)); return o && o.v === 1 ? o : null; } catch (_) { return null; } }
  function civNow() { var c = null; try { c = root.localStorage.getItem('pe_civ'); } catch (_) {} return HOME_ID[c] ? c : 'sco'; }
  function homeCell() { var st = PW.state(); return { x: st.c0x + (R.home.x + 0.5) / st.F, y: st.c0y + (R.home.y + 0.5) / st.F }; }

  /* ---------------------------------------------------------------- begin ---------------------------------------------------------------- */
  async function begin(o) {
    o = o || {}; if (R.active || R.starting) return R.ready; R.starting = true;
    /* developer flags (URL only, file:// or localhost, never reachable from the app UI): ?fresh clears every saved world key once, ?cheat tops the stock up to 99999 */
    try {
      var devOk = /^(file:|http:\/\/localhost|http:\/\/127\.0\.0\.1)/.test(root.location.href) && !(root.OE_NATIVE_INTRO || root.OE_MAC || root.OEAndroid), q = root.location.search + root.location.hash;
      if (devOk && /[?&#]fresh\b/.test(q)) {
        var ks = []; for (var ki = 0; ki < root.localStorage.length; ki++) { var kk = root.localStorage.key(ki); if (/^(pe_save_v1|pe_roam_v1|pe_world_v1)/.test(kk)) ks.push(kk); }
        ks.forEach(function (k) { root.localStorage.removeItem(k); });
        try { root.history.replaceState(null, '', root.location.pathname + root.location.search.replace(/([?&])fresh\b&?/, '$1').replace(/[?&]$/, '') + root.location.hash.replace(/[&#]?fresh\b/, '')); } catch (_) {}
      }
      if (devOk && /[?&#]cheat\b/.test(q) && !R.cheatT) R.cheatT = setInterval(function () { try { if (R.active && typeof res !== 'undefined') for (var c in { w: 1, f: 1, g: 1, s: 1 }) if (res[0][c] < 99999) res[0][c] = 99999; } catch (_) {} }, 400);
    } catch (_) {}
    try {
      var world = await R.getWorld();
      var civ = o.civ || civNow(), id = o.start || (DEMO ? PW.hp('start', 'en-leicester') : HOME_ID[civ]), homeSeed = null;
      /* a world started from the kingdom picker (randomHome): the engine chooses the start settlement per player, deterministically from a random 32-bit seed that the sidecar keeps (homepick.js) */
      if (o.randomHome && !o.start && !DEMO && root.PE_HOMEPICK) { homeSeed = o.homeSeed != null ? o.homeSeed >>> 0 : rand32(); var pk = root.PE_HOMEPICK.pick(world, civ, homeSeed, o.avoid, { near: o.near, exclude: o.tried }); if (pk) id = pk.id; else homeSeed = null; }
      var node = world.nodes.filter(function (n) { return n.id === id; })[0] || world.nodes[0];
      var F = o.F || (DEMO ? num('f', 4) : 4), G = o.G || (DEMO ? num('g', 1024) : worldG(world, F)), CH = MAP / 2, margin = DEMO ? num('margin', 8) : 12;   /* world: 12 (< CH/2 = 14), so the edge of the window is rarely on screen */
      var side = !DEMO && !o.fresh ? readSide() : null, snap = null;
      if (side && !(side.mode === 'world' && side.civ === civ && side.G === G && side.F === F && root.PE_SAVE && PE_SAVE.has(SLOT) && (snap = PE_SAVE.load(SLOT)))) { side = null; snap = null; }
      if (side && side.hid && !o.start && !DEMO) { var sn = world.nodes.filter(function (n) { return n.id === side.hid; })[0]; if (sn) node = sn; }   // a saved world keeps its own start settlement (an old save has none: the civ's classic home)
      /* the difficulty's geography is read ONCE, by the two init calls below, so a Hard world needs its level in place before them: the picker's remembered level is otherwise
         applied after the world is built (PE_ENEMY.fresh(), further down). Only Hard is touched here: Easy and Medium worlds keep the level the init saw before this change. */
      if (!DEMO && root.PE_ENEMY) { try { var dl = side ? (side.df && side.df.level) : PE_ENEMY.remembered().level; if (dl === 'hard') PE_ENEMY.DF.level = 'hard'; } catch (_) {} }
      /* the encounters of the world: the economy's places (mercenary camps) need the overview data prepared for this civ, then PE_RENC places every
         camp, monastery, shrine, ruin, merchant and herd from the seed (state = what was looted, cleared and used, from the sidecar) */
      if (!DEMO && root.PE_RENC && root.PE_OW && root.PE_OW.econ) {
        try { await PE_OW.whenReady(); PE_OW.econ.init(civ, !side, node.id); PE_OW.econ.roamWorld(true); } catch (_) {}
        PE_RENC.init({ world: world, civ: civ, home: { x: node.x, y: node.y }, state: side && side.enc });
        if (root.PE_REALM && PE_REALM.init) { try { PE_REALM.init({ world: world, civ: civ, home: { x: node.x, y: node.y }, state: side && side.rl }); } catch (_) {} }   // the garrisons of the other realms' towns (realm.js)
      }
      function openAt(ox, oy) {
        var cx = DEMO ? node.x + 0.5 : world.W / 2, cy = DEMO ? node.y + 0.5 : world.H / 2;
        var ex = root.PE_REALM && PE_REALM.extraNodes ? PE_REALM.extraNodes() : null;   // the difficulty's frontier outposts (realm.js): rendered as sites, never added to the baked world
        PW.open(world, { G: G, F: F, win: MAP, cx: cx, cy: cy, ox: ox, oy: oy, margin: margin, nodes: ex && ex.length ? ex : null });
      }
      function originFor() {   // a window origin (a multiple of the chunk) with the start site near the middle (the same projection as PE_WINDOW.create)
        var gx = Math.floor((node.x + 0.5 - (world.W / 2 - G / (2 * F))) * F), gy = Math.floor((node.y + 0.5 - (world.H / 2 - G / (2 * F))) * F), lim = Math.floor((G - MAP) / CH) * CH;
        return [clampTo(Math.round((gx - MAP / 2) / CH) * CH, 0, lim), clampTo(Math.round((gy - MAP / 2) / CH) * CH, 0, lim)];
      }
      var restored = false; if (root.PE_SCOUT) PE_SCOUT.pend = false;
      setCivs(civ, FOE_DEF[civ] || 'eng');
      if (side) {
        openAt(side.ox, side.oy);
        var hr = PE_SAVE.hydrate(snap, { paused: false, gate: false, audio: false });
        if (hr && hr.ok) {
          PW.importDormant(side.dormant); PW.state().shifts = side.shifts || 0;
          PW.spawnScenery(); PW.rebuildIndex(); recalcPop();
          R.home = side.home; restored = true;
          if (root.PE_IMP) { try { PE_IMP.merge(side.imp); } catch (_) {} }   // the Imperial upgrades / techs researched (the slot snapshot has them too; an instance may have added more)
          AGE[0] = Math.max(AGE[0] | 0, side.ag | 0, 2);   // the player's age is the world's (sidecar 'ag'; an old save has none: the age the slot snapshot holds, at least Feudal); a village / battle instance may have taken it further
          if (root.PE_SCOUT) { try { PE_SCOUT.restore(side.sc); } catch (_) {} }   // the Hobelar's mission (exploring, returning, walking) is on the unit; the sidecar repeats it. An old save without a Hobelar gets none.
          if (root.PE_HOME) { try { PE_HOME.restore(side.hm); } catch (_) {} }   // the party that was away, and the wall-clock time the village earned while the app was closed
          if (root.PE_REALM) { try { PE_REALM.restoreAway(side.savedAt); } catch (_) {} }   // the tribute of the captured towns while the app was closed
          if (root.PE_VIKING) { try { PE_VIKING.restore(side.vk); } catch (_) {} }   // the Vikings' threat clock, truce and the active demand (an old save has none)
          if (root.PE_SARACEN) { try { PE_SARACEN.restore(side.sx); } catch (_) {} }   // the Saracen raids' count, hint and Enemy clock (an old save has none)
          if (root.PE_ENEMY) { try { PE_ENEMY.restore(side.df); } catch (_) {} }    // the difficulty level, adaptive flag and multiplier (enemyage.js): an old save has none = Medium, adaptive
          if (root.PE_RATING_LOCAL) { try { PE_RATING_LOCAL.restore(side.mm); } catch (_) {} }    // the hidden local rating (ratinglocal.js): the sidecar's copy is taken only when newer than the browser's; an old save has none
          if (root.PE_RAID) { try { PE_RAID.restore(side.rd); } catch (_) {} }    // the raid state (next roll, a raid on its way, the last five): an old save has none
        } else { try { PE_SAVE.clear(SLOT); } catch (_) {} side = null; }
      }
      if (!restored) {
        if (DEMO) { var oo = Math.floor((G / 2 - MAP / 2) / CH) * CH; openAt(oo, oo); }
        else { var og = originFor(); openAt(og[0], og[1]); }
        var st0 = PW.state(), site = st0.sites.filter(function (s) { return s.id === node.id; })[0];
        var city = PW.cityOf(st0, site), off = (city.r || 5) + 9;
        var pref = [site.gx - st0.ox + city.dir[0] * off, site.gy - st0.oy + city.dir[1] * off];
        pref = [clampTo(pref[0], 12, MAP - 12), clampTo(pref[1], 12, MAP - 12)];
        var spot = findSpot(3, 3, pref);
        if (!spot && homeSeed != null) { R.starting = false; return await begin({ civ: civ, fresh: true, randomHome: true, homeSeed: homeSeed, avoid: o.avoid, near: o.near, tried: (o.tried || []).concat(id) }); }   // no flat ground for a Town Center in that window: the next settlement of the pool (the classic home once the pool is spent)
        if (!spot) throw new Error('no ground for a Town Center');
        var tc = mkBuilding(0, 'tc', spot[0], spot[1], true);
        for (var i = 0; i < 5; i++) { var s = freeTileAround(tc); mkUnit(0, 'vill', s[0] + 0.5, s[1] + 0.5); }
        var hs = findSpot(2, 2, [tc.cx + 5, tc.cy + 5]);                         // one House already standing (owner 2026-11-21): 5 villagers + the scout must not start housed
        if (hs) mkBuilding(0, 'house', hs[0], hs[1], true);
        ptc = tc; etc = null; recalcPop();
        res[0] = { w: 350, f: 600, g: 250, s: 100 }; level = 1; LV = LEVELS[0]; AGE[0] = 2; AGE[1] = 2; ai.t = 0; delete ai.siegeOn;
        if (root.PE_IMP) PE_IMP.reset();   // a new world starts with no Imperial research
        R.home = { x: tc.cx + st0.ox, y: tc.cy + st0.oy };
        if (root.PE_SCOUT && !DEMO) PE_SCOUT.pend = true;                  // the start kit: ONE Hobelar beside the Town Center (made as soon as his sprite set is loaded: scout.js)
        var c = w2s(tc.cx, tc.cy); camX = c[0]; camY = c[1]; clampCam();
      }
      if (!restored) { try { themeReset(); } catch (_) {} }                  // a new world: the civ's own theme (CIV.<id>.theme, civtheme.js) is the first calm music again
      if (root.PE_ENEMY && !restored) { try { PE_ENEMY.fresh(); } catch (_) {} }   // a new world: the level the picker remembered
      if (root.PE_RAID && !restored) { try { PE_RAID.reset(); } catch (_) {} }
      if (root.PE_VIKING && !restored) { try { PE_VIKING.reset(); } catch (_) {} }
      if (root.PE_SARACEN && !restored) { try { PE_SARACEN.reset(); } catch (_) {} }
      if (root.PE_SIEGE && !restored) { try { PE_SIEGE.reset(); } catch (_) {} }
      ai.next = time + 1e9;                                                  // no AI: the bandit camps are neutral hostile units on defensive stance (roamenc.js), nobody raids the village yet
      R.defeated = null; R.strT = 0; R.strikes = 0; R.xw = [];
      if (root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.bindRoster) PE_OW.econ.bindRoster(groupRoster);   // the Map's roster chip IS the live count of the group's units
      var st = PW.state(); st.onShift = function () { R.need = true; if (root.PE_HOME) PE_HOME.onShift(); }; if (root.PE_HOME) st.beforeWake = PE_HOME.beforeWake;
      R.site = st.sites.filter(function (s) { return s.id === node.id; })[0]; R.node = node; R.homeSeed = side ? (side.hs == null ? null : side.hs) : homeSeed; R.civ = civ; R.G = G; R.F = F; R.restored = restored; R.active = true;
      started = true; over = false;
      if (root.PE_ENDLESS) PE_ENDLESS.begin({ fog: side && side.fog, fresh: !restored, home: R.home });
      if (root.PE_BANNER) { try { PE_BANNER.restore(side && side.bn); } catch (_) {} }   // your banner: the profile's wins, the sidecar fills it in when the profile has none
      if (root.PE_DIPLO) { try { PE_DIPLO.restore(side && side.dip); } catch (_) {} }   // the stances (an old save has none: all Neutral); an Ally's settlements are revealed again   // the fog of war and the world minimap (endless.js); an old save without fog is fogged but for the start region
      ['startOv', 'introOv', 'endOv'].forEach(function (x) { var e = doc.getElementById(x); if (e) e.style.display = 'none'; });
      selection = units.filter(function (u) { return u.team === 0 && !u.dead; });
      try { $('pmLevel').textContent = T('World'); } catch (_) {}
      try { nativeGameActivity(true); } catch (_) {}
      try { initAudio(); acResume(); initMusic(); loadBank('sfx'); loadBank('voice'); loadBank('voice_sco'); loadBank('voice_teutonic'); var vk = civ_(0, 'voice'); if (vk) loadBank('voice_' + vk); } catch (_) {}
      setPaused(false); try { refreshPanel(true); } catch (e) {}
      try { PELoad.warm(); PELoad.gate(T('World'), function () {}); } catch (e) {}
      wrapPathfinding(); hud(); R.ready = true; if (!R.looping) { R.looping = true; loop(); }
      if (!restored || !(root.PE_HOME && PE_HOME.away)) tcViewSoon();   // a saved world with the party far away keeps the camera where it was
      return true;
    } catch (e) { R.err = String(e && e.stack || e); R.starting = false; return false; }
  }
  function civ_(t, k) { try { return civ(t, k); } catch (_) { return null; } }   // `civ` is shadowed by the local variable in begin()

  /* ------------------------------------------------------------- save / restore ------------------------------------------------------------- */
  R.save = function () {
    if (!R.active || R.demo || !R.ready || !started || over || R.mapOpen || R.defeated || !root.PE_SAVE) return { ok: false, reason: 'idle' };
    if (root.PE_VILLAGE && PE_VILLAGE.active()) { R.carryAge(); return { ok: false, reason: 'instance' }; }   // a village / battle instance is not the world: never saved over the world's slot; only the age it reached goes back
    var keep = buildings, r;
    buildings = buildings.filter(function (b) { return !b.scenery; });       // city scenery is never saved: the generator re-creates it from the world
    try { r = PE_SAVE.autosave(SLOT); } finally { buildings = keep; }
    if (!r || !r.ok) { R.saveErr = r && r.reason; return r || { ok: false }; }
    var st = PW.state();
    try { root.localStorage.setItem(SIDE, JSON.stringify({ v: 1, mode: 'world', civ: R.civ, hid: R.node && R.node.id, hs: R.homeSeed, G: st.G, F: st.F, ox: st.ox, oy: st.oy, shifts: st.shifts, ag: AGE[0], imp: root.PE_IMP ? PE_IMP.exportState() : undefined, home: R.home, dormant: PW.exportDormant(), enc: root.PE_RENC ? PE_RENC.export() : null, fog: root.PE_ENDLESS ? PE_ENDLESS.exportFog() : null, hm: root.PE_HOME ? PE_HOME.exportState() : null, dip: root.PE_DIPLO ? PE_DIPLO.exportState() : null, sc: root.PE_SCOUT ? PE_SCOUT.exportState() : null, rd: root.PE_RAID ? PE_RAID.exportState() : null, df: root.PE_ENEMY ? PE_ENEMY.exportState() : null, mm: root.PE_RATING_LOCAL ? PE_RATING_LOCAL.exportState() : null, vk: root.PE_VIKING ? PE_VIKING.exportState() : null, sx: root.PE_SARACEN ? PE_SARACEN.exportState() : null, rl: root.PE_REALM ? PE_REALM.exportState() : null, bn: root.PE_BANNER ? PE_BANNER.exportState() : null, savedAt: Date.now() })); R.saves++; }
    catch (e) { R.saveErr = 'sidecar: ' + (e && e.name || e); return { ok: false, reason: R.saveErr }; }
    R.saveErr = null; return r;
  };

  /* The player's age is persistent state of the world. carriedAge(): what an instance (village.js) starts at (0 = no world). carryAge(): the age reached in an instance goes back into the sidecar (never lowers it). */
  R.carriedAge = function () {
    if (R.active && !R.demo && !(root.PE_VILLAGE && PE_VILLAGE.active())) return Math.max(2, AGE[0] | 0);
    var o = readSide(); return o ? Math.max(2, o.ag | 0) : 0;
  };
  R.carryAge = function () {
    try { var o = readSide(); if (!o) return false; var a = Math.max(o.ag | 0, AGE[0] | 0); if (a === (o.ag | 0)) return false; o.ag = a; root.localStorage.setItem(SIDE, JSON.stringify(o)); return true; } catch (_) { return false; }
  };

  /* ------------------------------------------------- walking: the group has a GLOBAL goal -------------------------------------------------- */
  /* ---- WALKS: a long walk belongs to the units that were sent (owner, 2026-11-21), never to the builders. The main walk is R.goal / R.walkers / R.gw / R.need; a walk
     that is replaced while it still has walkers of its own goes on in R.xw, so a second order never drags the first group along. A Hobelar scout (u.sc) walks through
     the scout engine (scout.js): the same order, but he can ride on as his own marching party while the window stays with the village. */
  R.xw = [];
  var mainW = {}; Object.defineProperties(mainW, { goal: { get: function () { return R.goal; }, set: function (v) { R.goal = v; } }, walkers: { get: function () { return R.walkers; }, set: function (v) { R.walkers = v; } },
    gw: { get: function () { return R.gw; }, set: function (v) { R.gw = v; } }, need: { get: function () { return R.need; }, set: function (v) { R.need = v; } } });
  function liveOwn(u) { return u && u.team === 0 && !u.dead && !u.garrisoned && units.indexOf(u) >= 0; }
  function busyWorker(u) { var o = u.order; return !!(o && (o.type === 'gather' || o.type === 'build')); }
  /* who a long order applies to: the selected units; with nothing selected, the units that are free (not building / gathering, not a scout out on his own mission) */
  function sendSet() {
    var sel = selection.filter(function (e) { return e.kind === 'unit' && liveOwn(e); });
    if (sel.length) return sel.filter(function (u) { return !u.ship; });   /* the selection binds; a ship among it is no walker (it sails on its own route, PE_SHIPS.move), and an all-ship selection walks nobody on foot */
    var all = units.filter(liveOwn).filter(function (u) { return !u.ship; }), free = all.filter(function (u) { return !busyWorker(u) && !(u.sc && u.sc.m); });
    return free.length ? free : all.filter(function (u) { return !(u.sc && u.sc.m); }).length ? all.filter(function (u) { return !(u.sc && u.sc.m); }) : all;
  }
  var HOLD_S = 0.9;              // the readable beat before a march that has something to say about water
  function startWalk(goal, walkers, opts) {
    var set = walkers.slice();
    if (R.goal && R.walkers) { var left = R.walkers.filter(function (u) { return liveOwn(u) && set.indexOf(u) < 0; }); if (left.length && set.length && (Math.abs(R.goal.x - goal.x) > 1 || Math.abs(R.goal.y - goal.y) > 1)) R.xw.push({ goal: R.goal, walkers: left, gw: null, need: true }); }
    R.xw.forEach(function (w) { w.walkers = w.walkers.filter(function (u) { return set.indexOf(u) < 0; }); }); R.xw = R.xw.filter(function (w) { return w.walkers.length; });
    R.goal = goal; R.walkers = set; R.gw = null; R.camFree = false; R.need = true;
    if (!goal.wp) goal.wp = routeFor(goal, set);
    var spoke = !(opts && opts.quiet) && noteWater(goal, set);   /* one short comment before the march, once per order */
    /* The comment comes BEFORE the march, as the owner asked: a walk that spoke for water holds still a
       beat so the words are read while the men are still standing. A new order replaces R.goal and with
       it the hold, so an abandoned comment can never delay a later march. */
    if (spoke && typeof time === 'number') goal.holdUntil = time + HOLD_S;
    return spoke;
  }
  function sendScouts(list, gx, gy) { list.forEach(function (u) { if (root.PE_SCOUT) PE_SCOUT.walk(u, gx, gy); }); }
  R.go = function (gx, gy, quiet) { var st = PW.state(), pt = orderPoint(clampTo(gx, 6, st.G - 6), clampTo(gy, 6, st.G - 6));
    /* An order given to men you can SEE binds those men. The away party takes the order only when nothing of yours
       is selected, which is the case the party exists for: the men out of view, with the chip and the minimap to
       find them. Before this, any away party swallowed every order, so a tap in front of the ten knights sent the
       three stranded men instead and the knights stood still (measured 2026-11-24: the attack on Perth moved the
       stranded three, they stopped 4.5 tiles short, the town never woke and its garrison never spawned). The Map is
       unaffected: openMap() brings the window back to the party first, so no party is away while it is open. */
    var selLive = selection.some(function (e) { return e.kind === 'unit' && liveOwn(e); });
    if (root.PE_HOME && PE_HOME.away && !selLive) { PE_HOME.sendTo(pt.x, pt.y); return PE_HOME.away && PE_HOME.away.goal; }
    var set = sendSet(), sc = set.filter(function (u) { return u.sc; }), others = set.filter(function (u) { return !u.sc; }), cx = pt.x, cy = pt.y, noted = false;
    sendScouts(sc, cx, cy);
    if (others.length || !sc.length) { noted = startWalk({ x: cx, y: cy, water: pt.water, wk: pt.wk }, others, { quiet: quiet }); steer(); }
    var gl = R.goal || { x: cx, y: cy };
    try { if (quiet || noted) throw 0; var g0 = R.info().group; if (typeof toast === 'function') toast(T('Walking {0} km. Give any order to stop, or tap \u00d7.', Math.round(Math.hypot(gl.x - g0.gx, gl.y - g0.gy)))); } catch (_) {}
    return others.length || !sc.length ? R.goal : { x: cx, y: cy }; };
  /* Raiding (owner, 2026-11-20): for every enemy building you raze you collect a little gold (a fraction of what it cost; scenery cities are not razable). */
  /* A gatherer far from his Town Center must not go idle (owner, 2026-11-20): when no drop-off is awake in the window but the home Town Center (or a matching camp)
     sleeps in a chunk, he makes the trip abstractly: he waits with his load for the round-trip time, the load is credited, then he goes back to gathering. Once a
     camp stands near him the normal live drop-off search finds it and the trip is never needed. */
  R.tripHome = function (u, o) {
    if (!R.active || !u || !o) return false;
    var st = PW.state(); if (!st) return false;
    if (o.trip) {
      if (time < o.trip.t) { u.path = null; return true; }
      var amt = Math.floor(u.carry || 0); u.carry = 0; o.trip = null;
      if (amt > 0) { res[0][o.ctype] = (res[0][o.ctype] || 0) + amt; try { texts.push({ x: u.x, y: u.y - 1, str: String(amt), t: 0, col: '#ffe08a' }); } catch (_) {} }
      o.phase = 'go'; u.path = null; return true;
    }
    var ox = st.ox, oy = st.oy, best = null, bd = 1e9, kind = o.ctype;
    st.dormant.forEach(function (rec) {
      rec.buildings.forEach(function (b) {
        if (b.dead || !b.done || b.team !== 0 || b.scenery) return;
        var acc = b.type === 'tc' || (kind === 'w' && b.type === 'woodyard') || (kind === 'f' && b.type === 'mill') || ((kind === 'g' || kind === 's') && b.type === 'mine');
        if (!acc) return; var d = Math.hypot(b.cx - (u.x + ox), b.cy - (u.y + oy)); if (d < bd) { bd = d; best = b; }
      });
    });
    if (!best) return false;
    var spd = (typeof uspd === 'function' ? uspd(u) : 2) || 2, dur = Math.min(900, 2 * bd / spd + 2);
    o.trip = { t: time + dur, d: bd }; u.path = null; return true;
  };
  var RAZE_FRAC = 0.2;
  R.onRaze = function (b) {
    if (!R.active || !b || b.scenery || b.team !== 1) return 0;
    var d = (typeof DEFS !== 'undefined' && DEFS[b.type]) || {}, c = d.cost || {};
    var v = (c.w || 0) * 0.5 + (c.f || 0) * 0.5 + (c.g || 0) + (c.s || 0) * 0.75, kf = (root.PE_OW && PE_OW.econ && PE_OW.econ.tune && PE_OW.econ.tune.razeFrac) || RAZE_FRAC;
    var gold = Math.max(5, Math.round(v * kf / 5) * 5); if (typeof res !== 'undefined') res[0].g += gold;
    try { texts.push({ x: b.cx, y: b.cy - 1, str: '+' + gold + ' ' + T('gold'), t: 0, col: '#ffd27a' }); } catch (_) {}
    if (b.realm > 0 && root.PE_DIPLO) PE_DIPLO.noteRaze(b.realm);              // a razed realm building: that realm will not ally with you (docs/DIPLOMACY.md)
    R.razed = (R.razed || 0) + 1; R.razeGold = (R.razeGold || 0) + gold; return gold;
  };
  function haltWalkers(wk) { wk.forEach(function (u) { if (u.order && (u.order.type === 'move' || u.order.type === 'amove') && u.order.rg && !u.order.sc) { u.order = { type: 'idle' }; u.path = null; } }); }
  function cancelMain() { if (!R.goal) return; R.goal = null; R.gw = null; var wk = walkGroup(); R.walkers = null; haltWalkers(wk); }
  R.cancelGoal = function (why) {                                           // the Stop button / a failed walk: every long walk of the group stops (a scout's own walk is stopped with PE_SCOUT.stop)
    var had = !!R.goal || R.xw.length; cancelMain(); R.xw.forEach(function (w) { haltWalkers(w.walkers); }); R.xw = [];
    if (!had) return; try { if (why && typeof toast === 'function') toast(T(why)); } catch (_) {}
  };
  /* A target past the window (a click on the ghost ground, a far attack-move, the Map's Send army, the Home button): index.html setPath calls this for every own
     unit it is asked to send outside the window; the whole ordered group then walks to that GLOBAL tile by hops and the window follows (R.go). One call per order. */
  R.far = function (u, tx, ty) {
    if (!R.active || !R.ready || u.team !== 0) return false;
    if (tx >= 1 && ty >= 1 && tx < MAP - 1 && ty < MAP - 1) return false;
    var st = PW.state(), pt = orderPoint(clampTo(tx + st.ox, 6, st.G - 6), clampTo(ty + st.oy, 6, st.G - 6)), gx = pt.x, gy = pt.y, am = !!(u.order && u.order.type === 'amove');
    if (u.sc && root.PE_SCOUT) { PE_SCOUT.walk(u, gx, gy); return true; }                       // the Hobelar scout: his own walk (scout.js)
    if (u.ship) {   // a ship never joins a land walk. A goal past the window is a long voyage, sailed by hops with the window following (PE_SHIPS.far, docs/UNFINISHED.md item 35: compressed like land); inside the window, the nearest water is the goal
      if (root.PE_SHIPS && root.PE_SHIPS.far) { root.PE_SHIPS.far(u, clampTo(tx + st.ox, 2, st.G - 3), clampTo(ty + st.oy, 2, st.G - 3)); return true; }   /* the order is the voyage either way: a refused one must not fall through to a clamped window goal */
      if (root.PE_SHIPS && root.PE_SHIPS.move) root.PE_SHIPS.move([u], clampTo(tx, 2, MAP - 3), clampTo(ty, 2, MAP - 3), true); return true; }
    if (!(R.farAt && R.farAt.t === time && Math.hypot(R.farAt.x - gx, R.farAt.y - gy) < 8)) {   // the first unit of an order sets the goal of the units that were sent; the others share it
      var set = sendSet().filter(function (e) { return !e.sc; }); if (set.indexOf(u) < 0) set.push(u);
      startWalk({ x: gx, y: gy, am: am, water: pt.water, wk: pt.wk }, set); R.farAt = { t: time, x: gx, y: gy }; R.fars = (R.fars || 0) + 1;
    }
    var g = walkGroup(), idx = Math.max(0, g.indexOf(u));
    u.order = R.goal.am && u.type !== 'monk' ? { type: 'amove', rg: 1, x: u.x, y: u.y, tgt: null } : { type: 'move', rg: 1 }; u.path = null; u.nT = 0;
    hopFor(u, idx, g.length, st, mainW); return true;
  };
  /* the units of the long walk (the group that was ordered; a party that woke up goes on walking with its own units) */
  function walkGroup(w0) { var wl = w0 ? w0.walkers : R.walkers; if (wl) { var w = wl.filter(function (u) { return !u.dead && !u.ship && units.indexOf(u) >= 0; }); if (w.length) return w; } return w0 ? [] : PW.group().filter(function (u) { return !u.sc && !u.ship; }); }
  R.resumeWalk = function (goal, list) { var sc = list.filter(function (u) { return u.sc; }), rest = list.filter(function (u) { return !u.sc; }); sendScouts(sc, goal.x, goal.y); if (!rest.length && sc.length) return; startWalk({ x: goal.x, y: goal.y }, rest, { quiet: true }); steer(); };
  function clampTo(v, a, b) { return v < a ? a : v > b ? b : v; }
  function passTile(x, y) { for (var r = 0; r <= 3; r++) for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) if (passable(x + i, y + j, 0)) return [x + i, y + j]; return null; }
  var ANG = [0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.3, -1.3, 1.8, -1.8, 2.4, -2.4, 3.14];

  /* ---- what the ground is: water in the window is a tile (2); past the window the baked world says
     whether a cell is sea, lake, river or walkable land. The two agree at the window's edge (window.js
     generates the same tiles from this world), so an order can be judged before the window gets there. */
  function worldCell(st, gx, gy) {
    var w = st && st.world; if (!w) return null;
    var x = Math.floor(st.c0x + (Math.floor(gx) + 0.5) / st.F), y = Math.floor(st.c0y + (Math.floor(gy) + 0.5) / st.F);
    if (x < 0 || y < 0 || x >= w.W || y >= w.H) return null;
    return { w: w, x: x, y: y, i: y * w.W + x, t: w.terrain[y * w.W + x] };
  }
  function inWin(st, gx, gy) { return gx >= st.ox && gy >= st.oy && gx < st.ox + MAP && gy < st.oy + MAP; }
  function waterKindAt(gx, gy) {
    var st = PW.state(); if (!st) return null;
    var x = Math.floor(gx), y = Math.floor(gy);
    if (inWin(st, x, y)) {
      var k = (y - st.oy) * MAP + x - st.ox;
      if (tiles[k] !== 2) return null;
      var gi = y * st.G + x;
      if (st.FL && (st.FL[gi] & 1)) return 'river';
      var c = worldCell(st, x, y);
      if (c && c.t === 2) return 'lake';
      return 'sea';
    }
    var wc = worldCell(st, gx, gy); if (!wc) return null;
    if (wc.w.river && (wc.w.river[wc.i] & 1)) return 'river';
    if (wc.t === 2) return 'lake';
    if (wc.t <= 1) return 'sea';
    return null;
  }
  function landAt(gx, gy) {
    var st = PW.state(); if (!st) return false;
    var x = Math.floor(gx), y = Math.floor(gy);
    if (inWin(st, x, y)) { var k = (y - st.oy) * MAP + x - st.ox; return tiles[k] !== 2 && passable(x - st.ox, y - st.oy, 0); }
    var c = worldCell(st, gx, gy); return !!(c && c.t > 2 && c.w.isWalk(c.x, c.y) && !(c.w.river && (c.w.river[c.i] & 1)));
  }
  function worldToGlobal(st, x, y) { return [clampTo(Math.round((x + 0.5 - st.c0x) * st.F - 0.5), 6, st.G - 6), clampTo(Math.round((y + 0.5 - st.c0y) * st.F - 0.5), 6, st.G - 6)]; }
  /* the nearest walkable landing tile to a water goal, the shore that faces the army when two are as near */
  function shoreNear(gx, gy, ax, ay) {
    var st = PW.state(); if (!st) return null;
    var gxi = Math.floor(gx), gyi = Math.floor(gy), best = null, bd = 1e9, ba = 1e9, r, i, j;
    if (inWin(st, gxi, gyi)) {
      for (r = 1; r <= 14; r++) {
        best = null;
        for (j = -r; j <= r; j++) for (i = -r; i <= r; i++) {
          if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
          var gx2 = gxi + i, gy2 = gyi + j; if (!landAt(gx2, gy2)) continue;
          var dg = Math.hypot(gx2 - gx, gy2 - gy), da = Math.hypot(gx2 - ax, gy2 - ay);
          if (!best || dg < bd - 1e-6 || (Math.abs(dg - bd) <= 1e-6 && da < ba)) { best = [gx2, gy2]; bd = dg; ba = da; }
        }
        if (best) return best;
      }
    }
    var c = worldCell(st, gx, gy); if (!c) return null;
    for (r = 1; r <= 24; r++) {
      best = null;
      for (j = -r; j <= r; j++) for (i = -r; i <= r; i++) {
        if (Math.max(Math.abs(i), Math.abs(j)) !== r) continue;
        var wx = c.x + i, wy = c.y + j; if (wx < 0 || wy < 0 || wx >= c.w.W || wy >= c.w.H) continue;
        var ci = wy * c.w.W + wx;
        if (c.w.terrain[ci] <= 2 || !c.w.isWalk(wx, wy) || (c.w.river && (c.w.river[ci] & 1))) continue;
        var gg = worldToGlobal(st, wx, wy), dg2 = Math.hypot(gg[0] - gx, gg[1] - gy), da2 = Math.hypot(gg[0] - ax, gg[1] - ay);
        if (!best || dg2 < bd - 1e-6 || (Math.abs(dg2 - bd) <= 1e-6 && da2 < ba)) { best = gg; bd = dg2; ba = da2; }
      }
      if (best) return best;
    }
    return null;
  }
  /* a water goal is never a marching goal: snap it to the shore facing the group before the walk starts */
  function orderPoint(gx, gy) {
    var wk = waterKindAt(gx, gy);
    if (!wk) return { x: gx, y: gy, water: false, wk: null };
    var g0 = R.info().group, sh = shoreNear(gx, gy, g0.gx, g0.gy);
    return sh ? { x: sh[0], y: sh[1], water: true, wk: wk } : { x: gx, y: gy, water: true, wk: wk };
  }
  function waterLine(kind) {
    return kind === 'sea' ? T('The sea lies between us and that ground.') : kind === 'lake' ? T('A lake lies between us and that ground.') :
      kind === 'river' ? T('A river lies between us and that ground.') : T('Water lies between us and that ground.');
  }
  /* How to get round it: a boat only helps on the open sea. A lake takes no ship and a river is crossed
     at a ford or a bridge, so those two must never say "build a boat". */
  function waterWay(kind) {
    return !kind || kind === 'sea' ? T('Build a boat, or march round the coast.') :
      kind === 'lake' ? T('March round the lake.') : T('Find a ford or a bridge.');
  }
  /* The sea line when the player already owns hulls that can carry a march: name the shore missing its
     harbour rather than telling him to build a boat. The harbour counts come from the map's own list
     (PE_OW.portCounts), so this world and overworld.js say the same thing. */
  function seaWay(nearP, farP) {
    return !nearP ? T('The boats cannot take us from this shore: there is no harbour here.') :
      !farP ? T('The boats cannot land us on the far shore: there is no harbour there.') :
      T('No way through to that ground from here.');
  }
  function hasCarrier() { var S = root.PE_SHIPS; return !!(S && S.hasCarrier && S.hasCarrier()); }   /* ships.js: a live or sleeping hull with deck slots */
  function shorePorts(goal, set) {
    var st = PW.state(), P = root.PE_OW, n = set.length;
    if (!st || !P || !P.portCounts || !n) return null;
    var cx = 0, cy = 0; set.forEach(function (u) { cx += u.x + st.ox; cy += u.y + st.oy; });
    var a = worldCell(st, cx / n, cy / n), b = worldCell(st, goal.x, goal.y);
    if (!a || !b) return null;
    var docks = [], add = function (gx, gy) { var c = worldCell(st, gx, gy); if (c) docks.push([c.x + 0.5, c.y + 0.5]); };
    buildings.forEach(function (b) { if (b.team === 0 && b.type === 'dock' && b.done && !b.dead) add(b.cx + st.ox, b.cy + st.oy); });
    st.dormant.forEach(function (r) { r.buildings.forEach(function (b) { if (b.team === 0 && b.type === 'dock' && b.done && !b.dead) add(b.cx, b.cy); }); });
    var pc = P.portCounts(a.x + 0.5, a.y + 0.5, b.x + 0.5, b.y + 0.5, docks);
    return pc && pc.nearComp && pc.farComp && pc.nearComp !== pc.farComp ? pc : null;   /* one shore, not a bay on the same land */
  }
  /* The widest run of water the straight line crosses, in tiles. A river that a ford or a bridge
     crosses is one or two tiles of water (window.js stamps the fords and bridges dry); a lake, a sea
     crossing or an estuary is wider. That width, not "did the line touch water", decides whether the
     march gets a comment: a dry march over a ford must stay silent. */
  function waterOnLine(ax, ay, bx, by) {
    var n = Math.max(2, Math.ceil(Math.hypot(bx - ax, by - ay))), run = 0, best = 0, kind = null;
    for (var i = 1; i <= n; i++) {
      var k = waterKindAt(ax + (bx - ax) * i / n, ay + (by - ay) * i / n);
      if (k) { run++; if (run > best) { best = run; kind = k; } } else run = 0;
    }
    return { kind: kind, tiles: best };
  }
  /* The comment before the march. It speaks when the tapped ground is water (the order was snapped to
     the shore), and when the straight line crosses a body of water too wide for a ford. Otherwise the
     march is dry and the ordinary walk line is the whole message. */
  function noteWater(goal, set) {
    var st = PW.state(), kind = goal.wk || null, cx = 0, cy = 0, n = 0;
    if (!kind) {
      set.forEach(function (u) { cx += u.x + st.ox; cy += u.y + st.oy; n++; });
      if (!n) return false;
      var w = waterOnLine(cx / n, cy / n, goal.x, goal.y);
      if (w.tiles < 2) return false;                            /* a ford or a bridge: a dry march */
      kind = w.kind;
    }
    if (!kind) return false;
    goal.wk = kind;
    var way = waterWay(kind);
    if (kind === 'sea' && hasCarrier()) { var pc = shorePorts(goal, set); if (pc) way = seaWay(pc.near, pc.far); }
    try { if (typeof toast === 'function') toast(waterLine(kind) + ' ' + way); } catch (_) {}
    return true;
  }
  /* A hop may not be a straight line: rivers, lakes, coasts and rock cut it. When the fixed-length fan
     finds no target (every ray lands beyond the water), flood the walkable component and take the path
     to its tile nearest the goal. That follows a ford or bridge where one exists, and stops at the
     shore where none does, instead of giving up a whole hop short of the obstacle. */
  var NB8 = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]], nbVis = null, nbPar = null, nbQ = null, nbStamp = 0;
  function nearPath(u, tx, ty) {
    var sx = Math.floor(u.x), sy = Math.floor(u.y), N = MAP * MAP;
    if (sx < 0 || sy < 0 || sx >= MAP || sy >= MAP) return null;
    if (!passable(sx, sy, 0)) { var alt = passTile(sx, sy); if (!alt) return null; sx = alt[0]; sy = alt[1]; }
    if (!nbVis) { nbVis = new Int32Array(N); nbPar = new Int32Array(N); nbQ = new Int32Array(N); }
    var stamp = nbStamp = (nbStamp + 1) | 0; if (!stamp) { nbVis.fill(0); stamp = nbStamp = 1; }
    var start = sy * MAP + sx, head = 0, tail = 0, best = start, bd = Math.pow(sx + 0.5 - tx, 2) + Math.pow(sy + 0.5 - ty, 2);
    var startD = Math.sqrt(bd);
    nbVis[start] = stamp; nbPar[start] = -1; nbQ[tail++] = start;
    while (head < tail) {
      var k = nbQ[head++], x = k % MAP, y = (k - x) / MAP;
      for (var d = 0; d < 8; d++) {
        var dx = NB8[d][0], dy = NB8[d][1], nx = x + dx, ny = y + dy;
        if (nx < 0 || ny < 0 || nx >= MAP || ny >= MAP || !passable(nx, ny, 0)) continue;
        if (dx && dy && (!passable(x + dx, y, 0) || !passable(x, y + dy, 0))) continue;
        var nk = ny * MAP + nx; if (nbVis[nk] === stamp) continue;
        nbVis[nk] = stamp; nbPar[nk] = k; nbQ[tail++] = nk;
        var dd = Math.pow(nx + 0.5 - tx, 2) + Math.pow(ny + 0.5 - ty, 2); if (dd < bd) { bd = dd; best = nk; }
      }
    }
    if (best === start || Math.sqrt(bd) > startD - 1) return null;
    var path = []; for (var q = best; q !== start && q >= 0; q = nbPar[q]) path.push([q % MAP + 0.5, Math.floor(q / MAP) + 0.5]);
    return path.reverse();
  }
  /* A far march follows the baked world's own land route (the same A* the Map draws), not a
     straight greedy line. From a window beside a bay the straight line to the goal runs across
     the water; the first ray that finds any path then points sideways or back, so the group
     shuffles in a pocket until the 14 s no-progress rule cancels the whole order. The route is
     global, so it survives every window shift (window.js trUnit translates unit paths, never a
     goal). */
  function routeFor(goal, set) {
    var st = PW.state(), P = root.PE_OW;
    if (!st || !st.world || !P || typeof P.walkPath !== 'function' || !set.length) return null;
    var sx = 0, sy = 0; set.forEach(function (u) { sx += u.x + st.ox; sy += u.y + st.oy; });
    var cx = sx / set.length, cy = sy / set.length;
    if (Math.hypot(goal.x - cx, goal.y - cy) < MAP) return null;            /* a walk inside the window is findPath's work */
    var a = worldCell(st, cx, cy), b = worldCell(st, goal.x, goal.y);
    if (!a || !b) return null;
    var cells;
    try { cells = P.walkPath(a.x + 0.5, a.y + 0.5, b.x, b.y); } catch (_) { return null; }
    if (!cells || !cells.length) return null;
    var out = [], last = null;
    for (var i = 0; i < cells.length; i++) {
      var gx = (cells[i].x - st.c0x) * st.F - 0.5, gy = (cells[i].y - st.c0y) * st.F - 0.5;
      if (last && Math.hypot(gx - last.x, gy - last.y) < 3) continue;
      out.push({ x: gx, y: gy }); last = out[out.length - 1];
    }
    if (!out.length) return null;
    out.push({ x: goal.x, y: goal.y });
    return out;
  }
  /* the point `ahead` tiles along the route from where u stands now: the aim of this hop */
  function routeAim(u, st, wp, ahead) {
    var n = wp.length; if (!n) return null; if (n < 2) return wp[0];
    var gx = u.x + st.ox, gy = u.y + st.oy, cum = [0], i;
    for (i = 0; i < n - 1; i++) cum.push(cum[i] + Math.hypot(wp[i + 1].x - wp[i].x, wp[i + 1].y - wp[i].y));
    var bd = Infinity, bi = 0, bt = 0;
    for (i = 0; i < n - 1; i++) {
      var dx = wp[i + 1].x - wp[i].x, dy = wp[i + 1].y - wp[i].y, l2 = dx * dx + dy * dy;
      var t = l2 > 0 ? ((gx - wp[i].x) * dx + (gy - wp[i].y) * dy) / l2 : 0;
      t = t < 0 ? 0 : t > 1 ? 1 : t;
      var qx = wp[i].x + dx * t - gx, qy = wp[i].y + dy * t - gy, d2 = qx * qx + qy * qy;
      if (d2 < bd) { bd = d2; bi = i; bt = t; }
    }
    var at = cum[bi] + (cum[bi + 1] - cum[bi]) * bt + Math.max(0, ahead);
    if (at >= cum[n - 1]) return wp[n - 1];
    for (i = 0; i < n - 1; i++) if (cum[i + 1] >= at) {
      var f = (at - cum[i]) / Math.max(1e-9, cum[i + 1] - cum[i]);
      return { x: wp[i].x + (wp[i + 1].x - wp[i].x) * f, y: wp[i].y + (wp[i + 1].y - wp[i].y) * f };
    }
    return wp[n - 1];
  }
  /* plan one hop (20 tiles) of u toward the group's global goal; 'done' when it has arrived */
  function hopFor(u, idx, n, st, w) {
    w = w || mainW; var G = w.goal, hop = MAP >= 90 ? 30 : 20, gl = { x: G.x - st.ox, y: G.y - st.oy }, vx = gl.x - u.x, vy = gl.y - u.y, L = Math.hypot(vx, vy);
    if (L < 2.5 && gl.x > 2 && gl.y > 2 && gl.x < MAP - 2 && gl.y < MAP - 2) return 'done';
    if (!w.need && u.path && u.path.length) return false;
    var monk = u.type === 'monk', D = Math.min(L, hop), ux = vx / L, uy = vy / L, off = monk ? 0 : (idx - (n - 1) / 2) * 0.9;
    /* the aim of this hop: the next stretch of the world route if there is one, else the goal itself */
    var aim = G.wp ? routeAim(u, st, G.wp, hop) : null, ax = gl.x, ay = gl.y;
    if (aim) {
      ax = aim.x - st.ox; ay = aim.y - st.oy;
      var lx = ax - u.x, ly = ay - u.y, l2 = Math.hypot(lx, ly);
      if (l2 > 0.5) { ux = lx / l2; uy = ly / l2; D = Math.min(l2, hop); }
    }
    if (monk) D = Math.max(1, D - 2.5);   /* monks tag along at the back of the army: each hop ends a few tiles short of the others' (monk.js heals as he walks) */
    for (var a = 0; a < ANG.length; a++) {
      var c = Math.cos(ANG[a]), s = Math.sin(ANG[a]), tx = u.x + (ux * c - uy * s) * D - uy * off, ty = u.y + (ux * s + uy * c) * D + ux * off;
      if (c <= 0) continue;   /* a hop that points sideways or back is no progress: let nearPath find the way round */
      tx = clampTo(tx, 2, MAP - 3); ty = clampTo(ty, 2, MAP - 3);
      var t = passTile(Math.floor(tx), Math.floor(ty)); if (!t) continue;
      var p = findPath(Math.floor(u.x), Math.floor(u.y), t[0], t[1], 0);
      if (p && p.length) { u.order = G.am && !monk ? { type: 'amove', rg: 1, x: t[0] + 0.5, y: t[1] + 0.5, tgt: null } : { type: 'move', rg: 1 }; u.path = p; u.pi = 0; u.dx = t[0] + 0.5; u.dy = t[1] + 0.5; u.nT = 0; return false; }
    }
    /* every fixed length ray lands across the water or the rock: walk the reachable ground toward
       the aim instead (a ford or bridge on that ground is found by the flood itself) */
    var p2 = aim ? nearPath(u, clampTo(ax, 2, MAP - 3), clampTo(ay, 2, MAP - 3)) : null;
    if (!p2) p2 = nearPath(u, gl.x, gl.y);   /* the route's next corner is across this window's water: the reachable ground nearest the goal still makes progress */
    if (p2 && p2.length) {
      var end = p2[p2.length - 1];
      u.order = G.am && !monk ? { type: 'amove', rg: 1, x: end[0], y: end[1], tgt: null } : { type: 'move', rg: 1 };
      u.path = p2; u.pi = 0; u.dx = end[0]; u.dy = end[1]; u.nT = 0; return false;
    }
    return 'blocked';
  }
  /* one step of a walk: its walkers (and only they) hop toward the goal; a command a walker was given (build, gather, attack, a move of his own) cancels THIS walk, an order
     given to anyone else never does */
  /* Why a march stopped short. A march stopped by water is not "no way through": the men did what men on
     foot can do, holding the shore, and the words should say that rather than blame the ground. */
  function stallWhy(w) {
    var k = w && w.goal && w.goal.wk;
    return k === 'sea' || k === 'lake' || k === 'river' ? waterLine(k) + ' ' + waterWay(k) : 'No way through to that ground from here.';
  }
  function steerWalk(w, main) {
    var st = PW.state(), g = walkGroup(main ? null : w), done = 0, blocked = 0;
    /* The comment comes before the march (owner, 2026-11-28): a walk that spoke for water stands still for
       a beat, so the words are read before anyone moves. The hold lives on the goal, so replacing the goal
       replaces the hold too, and an abandoned order can never leave a later march waiting. */
    if (w.goal && w.goal.holdUntil && typeof time === 'number' && time < w.goal.holdUntil) return;
    function cancel(why) { if (main) { cancelMain(); try { if (why) toast(T(why)); } catch (_) {} } else { haltWalkers(w.walkers); w.walkers = []; try { if (why) toast(T(why)); } catch (_) {} } }
    /* Arriving ends the WALK, not the order: a plain march is idled at the point, but an attack-move keeps its
       last hop's amove so the party engages what stands there (before, the walk left the amove alone; idling it
       made a party sent to a town or a camp arrive and stand still). */
    function finish() { haltWalkers(g.filter(function (u) { return !(u.order && u.order.type === 'amove'); })); if (main) { R.goal = null; R.walkers = null; R.need = false; } else w.walkers = []; }
    for (var k = 0; k < g.length; k++) { var o = g[k].order; if (o && o.type !== 'idle' && !o.rg && !(o.auto && g[k].type === 'monk')) {   /* (a monk's own walk to a wounded man is not a new order) */ cancel('Walk cancelled: new orders'); return; } }
    /* arrival is the group's, not one straggler's: a man held up a tile short of the goal used to keep
       the walk (and its Stop button) alive for ever */
    if (g.length) {
      var cx0 = 0, cy0 = 0; g.forEach(function (u) { cx0 += u.x; cy0 += u.y; }); cx0 /= g.length; cy0 /= g.length;
      var cxg = cx0 + st.ox, cyg = cy0 + st.oy, dd = Math.hypot(w.goal.x - cxg, w.goal.y - cyg);
      if (dd < 2.5) { finish(); return; }
      /* no way through: 14 s without the group actually moving (a detour along a bank is movement, a
         shuffle in front of a wall is not) */
      if (!w.gw || w.gw.goal !== w.goal) w.gw = { goal: w.goal, t: time, x: cxg, y: cyg };
      else if (time - w.gw.t > 14) {
        if (Math.hypot(cxg - w.gw.x, cyg - w.gw.y) < 3) { cancel(stallWhy(w)); return; }
        w.gw.t = time; w.gw.x = cxg; w.gw.y = cyg;
      }
    }
    g.forEach(function (u, idx) { var r = hopFor(u, idx, g.length, st, w); if (r === 'done') done++; else if (r === 'blocked') blocked++; });
    w.need = false;
    /* every man blocked is still not a verdict: a camp, a gate or a crowd can hold them for a moment.
       The same 14 s as the no-progress rule, or the walk would give up on ground the old code crossed. */
    if (g.length && blocked === g.length) { if (!w.blkT) w.blkT = time; else if (time - w.blkT > 14) { cancel(stallWhy(w)); return; } } else w.blkT = 0;
    if (g.length && done === g.length) finish();
  }
  function steer() {
    if (R.goal) steerWalk(mainW, true);
    if (R.xw.length) { R.xw.forEach(function (w) { if (w.walkers.length && w.walkers.some(liveOwn)) steerWalk(w, false); else w.walkers = []; }); R.xw = R.xw.filter(function (w) { return w.walkers.length; }); }
  }
  /* stragglers: a unit that falls far behind the group (blocked at a wall, a failed path) would be left asleep in its chunk at the next shift, so it is called back */
  function regroup() {
    var g = PW.group(); if (g.length < 2) return; var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= g.length; cy /= g.length;
    g.forEach(function (u) {
      if (u.ship || (u.sc && u.sc.m) || Math.hypot(u.x - cx, u.y - cy) < 12 || (u.order && u.order.type !== 'idle' && u.order.type !== 'move') || (u.path && u.path.length && R.goal)) return;   /* a ship is no straggler either: findPath would hand it a land path */
      var t = passTile(Math.floor(cx), Math.floor(cy)); if (!t) return; var p = findPath(Math.floor(u.x), Math.floor(u.y), t[0], t[1], 0);
      if (p && p.length) { u.order = { type: 'move', rg: 1 }; u.path = p; u.pi = 0; u.dx = t[0] + 0.5; u.dy = t[1] + 0.5; u.nT = 0; }
    });
  }
  /* one quiet toast when your army (3 or more soldiers, live) that was far out (40+ km) is home again (the walk, the party's wake, a Back to group: all the same), never more than once per trip */
  function armyHome() {
    var hm = R.home; if (!hm || R.demo) return; var st = PW.state(), sx = 0, sy = 0, n = 0;
    units.forEach(function (u) { if (u.team === 0 && !u.dead && !u.garrisoned && u.type !== 'vill' && !u.sc) { sx += u.x; sy += u.y; n++; } });
    if (n < 3) return; var d = Math.hypot(sx / n + st.ox - hm.x, sy / n + st.oy - hm.y);
    if (d > 40) R.armyOut = true; else if (d < 14 && R.armyOut) { R.armyOut = false; try { toast(T('Your army is home')); } catch (_) {} }
  }
  var regT = 0;
  R.tick = function () {
    var r = PW.tick(); if (root.PE_HOME) PE_HOME.tick(); if (root.PE_SCOUT) PE_SCOUT.tick(); if (root.PE_RAID) PE_RAID.tick(); if (root.PE_SIEGE) { try { PE_SIEGE.tick(); } catch (_) {} } if ((R.goal || R.xw.length) && time >= R.steerT) { R.steerT = time + 0.4; steer(); } if (time >= regT) { regT = time + 2; regroup(); armyHome(); try { recalcPop(); } catch (_) {} }   /* the pop cap counts sleeping buildings too: keep it fresh (a restored game briefly showed 14/0) */
    if (root.PE_RENC && PE_RENC.active()) PE_RENC.tick();
    if (root.PE_REALM) PE_REALM.tick();
    if (root.PE_ATTACK) PE_ATTACK.tick();
    if (root.PE_ENDLESS && R.ready) PE_ENDLESS.update();                   // the fog of war: sight of your units, the discovered grid, the world minimap
    if (!R.demo && R.ready && !R.defeated && time >= R.strT) { R.strT = time + 1; strandedCheck(); }
    return r;
  };
  R.ff = function (steps, dt) { dt = dt || 0.05; for (var i = 0; i < steps; i++) { time += dt; update(dt); R.tick(); } return PW.state().shifts; };
  R.stallWhy = stallWhy;   /* test hook: the words a march stopped short by water gives, without waiting out the 14 s rule */
  /* jump the group to a global tile (test hook; the Map's "Go" could use it too): the group is moved first, then the window is re-centred on it, so
     it stays awake; everything else of yours (the Town Center, the buildings) sleeps in its chunk */
  R.teleport = function (gx, gy) {
    try { return teleportTo(gx, gy); } finally { if (R.hudNow) R.hudNow(); }
  };
  function teleportTo(gx, gy) {
    var st = PW.state(), CH = st.CH, lim = Math.floor((st.G - MAP) / CH) * CH, g = PW.group(); if (!g.length) return false;
    var nox = clampTo(Math.round((gx - MAP / 2) / CH) * CH, 0, lim), noy = clampTo(Math.round((gy - MAP / 2) / CH) * CH, 0, lim), cx = 0, cy = 0;
    g.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= g.length; cy /= g.length;
    var dx = (gx - st.ox) - cx, dy = (gy - st.oy) - cy;
    g.forEach(function (u) { u.x += dx; u.y += dy; u.lx += dx; u.ly += dy; u.dx += dx; u.dy += dy; u.path = null; u.order = { type: 'idle' }; u.nT = 0; });
    R.goal = null; PW.shiftTo(nox, noy); R.snap(); return true;
  };
  /* ---------------------------------------- the HOME VIEW: look at (and command) the village while the group is away ---------------------------------------- */
  function originAround(gx, gy) { var st = PW.state(), CH = st.CH, lim = Math.floor((st.G - MAP) / CH) * CH; return [clampTo(Math.round((gx - MAP / 2) / CH) * CH, 0, lim), clampTo(Math.round((gy - MAP / 2) / CH) * CH, 0, lim)]; }
  /* the window of the Home view: of the chunk-aligned windows that hold the Town Center well inside, the one that holds the most of the village (every own unit counts
     1, every building 2, awake or asleep), so as many workers as possible are real units; the rest wake when tapped (PE_HOME.pickGhost). */
  function homeOrigin() {
    var st = PW.state(), CH = st.CH, lim = Math.floor((st.G - MAP) / CH) * CH, hx = R.home.x, hy = R.home.y, pts = [];
    units.forEach(function (u) { if (u.team === 0 && !u.dead && !u.garrisoned) pts.push([u.x + st.ox, u.y + st.oy, 1]); });
    buildings.forEach(function (b) { if (b.team === 0 && !b.dead && !b.scenery) pts.push([b.cx + st.ox, b.cy + st.oy, 2]); });
    st.dormant.forEach(function (r) { r.units.forEach(function (u) { if (u.team === 0 && !u.dead && !u.garrisoned) pts.push([u.x, u.y, 1]); }); r.buildings.forEach(function (b) { if (b.team === 0 && !b.dead && !b.scenery) pts.push([b.cx, b.cy, 2]); }); });
    var best = originAround(hx, hy), bs = -1, cx0 = Math.floor(hx / CH), cy0 = Math.floor(hy / CH);
    [-1, 0].forEach(function (i) { [-1, 0].forEach(function (j) {
      var ox = clampTo((cx0 + i) * CH, 0, lim), oy = clampTo((cy0 + j) * CH, 0, lim);
      if (hx < ox + 6 || hx >= ox + MAP - 6 || hy < oy + 6 || hy >= oy + MAP - 6) return;
      var sc = 0; pts.forEach(function (q) { if (q[0] >= ox + 1.5 && q[1] >= oy + 1.5 && q[0] < ox + MAP - 1.5 && q[1] < oy + MAP - 1.5) sc += q[2]; });
      sc -= Math.hypot(hx - (ox + MAP / 2), hy - (oy + MAP / 2)) * 0.01;   /* a tie keeps the village centred */
      if (sc > bs) { bs = sc; best = [ox, oy]; }
    }); });
    return best;
  }
  function lookAtGlobal(gx, gy) { var st = PW.state(); if (root.PE_ENDLESS) PE_ENDLESS.lookAt(gx, gy); else { var c = w2s(gx - st.ox, gy - st.oy); camX = c[0]; camY = c[1]; clampCam(); } }
  /* Home: the CAMERA goes home at once (the window shifts to the village; it wakes and is commandable). The group is not frozen: when the window leaves it, it
     becomes a marching party that carries on with its long walk (PE_HOME). 'Back to group' returns. */
  R.homeView = function () {
    if (!R.active || !R.ready || !R.home || R.defeated) return false;
    var st = PW.state(), g = PW.group().slice(), goal = R.goal ? { x: R.goal.x, y: R.goal.y } : null, o = homeOrigin();
    var hadAway = !!(root.PE_HOME && PE_HOME.away);
    R.goal = null; R.gw = null; R.walkers = null;
    if (st.ox !== o[0] || st.oy !== o[1]) {
      if (root.PE_HOME) PE_HOME.homing = true; try { PW.shiftTo(o[0], o[1]); } finally { if (root.PE_HOME) PE_HOME.homing = false; }
      if (g.length && root.PE_HOME && !hadAway) PE_HOME.leave(g, goal);
      else if (goal && !hadAway) { R.go(goal.x, goal.y, true); }           // the group was not parked: its walk simply goes on
    } else if (goal) { R.goal = goal; R.walkers = g; R.need = true; }
    selection = selection.filter(function (e) { return units.indexOf(e) >= 0 || buildings.indexOf(e) >= 0; });
    R.viewHome = true; lookAtGlobal(R.home.x, R.home.y);
    try { if (typeof toast === 'function') toast(T('Home view')); } catch (_) {}
    if (R.hudNow) R.hudNow();                                                // the caption and the Back chip follow the jump at once
    return true;
  };
  R.backToGroup = function () {
    var a = root.PE_HOME && PE_HOME.away, st = PW.state();
    if (a) {
      var o = originAround(a.x, a.y), party = a.units.slice(); if (st.ox !== o[0] || st.oy !== o[1]) PW.shiftTo(o[0], o[1]);
      if (PE_HOME.away) PE_HOME.wake(true); else selection = party.filter(function (u) { return !u.dead && units.indexOf(u) >= 0; });   // the shift already woke the party: select it
      /* One of your soldiers can already stand in the window: a shift keeps every man inside the ground that both windows share, so a knight
         who walked that far never joined the marching party (home.js autoParty). The button says Back to group and the men in front of you
         march with it, or the next tap sends 11 of 12 and leaves him standing (owner bug 2026-11-21, the disappearing knights). */
      var extra = units.filter(function (u) { return u.kind === 'unit' && u.team === LT && !u.dead && !u.garrisoned && u.type !== 'vill' && selection.indexOf(u) < 0; });
      if (extra.length) { selection = selection.concat(extra); try { refreshPanel(true); } catch (_) {} }
    }
    R.viewHome = false; R.snap(); if (R.hudNow) R.hudNow(); return true;
  };
  /* the long walk home (the old Home button): the group walks to the village, a Stop button cancels */
  R.sendHome = function () {
    if (!R.home) return false;
    if (root.PE_HOME && PE_HOME.away) { PE_HOME.sendTo(R.home.x + 0.5, R.home.y + 3.5); try { toast(T('Walking {0} km. Give any order to stop, or tap \u00d7.', Math.round(Math.hypot(PE_HOME.away.x - R.home.x, PE_HOME.away.y - R.home.y)))); } catch (_) {} return true; }
    R.go(R.home.x + 0.5, R.home.y + 3.5); return true;
  };
  R.snap = function () { R.camFree = false; var g = PW.group(); if (!g.length) return; var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); var c = w2s(cx / g.length, cy / g.length); camX = c[0]; camY = c[1]; clampCam(); if (root.PE_ENDLESS && PE_ENDLESS.warmGround) PE_ENDLESS.warmGround(); };   // test hook: camera onto the group at once (the Army button): the ground at the destination is painted at once
  R.info = function () {
    var st = PW.state(), g = PW.group(), cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); if (g.length) { cx /= g.length; cy /= g.length; }
    return { win: MAP, G: st.G, ox: st.ox, oy: st.oy, shifts: st.shifts, group: { n: g.length, gx: cx + st.ox, gy: cy + st.oy }, home: R.home, goal: R.goal, units: units.filter(function (u) { return u.team === 0; }).length,
      roster: groupRoster(), army: armyCount(), defeated: R.defeated, buildings: buildings.filter(function (b) { return b.team === 0; }).length, scenery: buildings.filter(function (b) { return b.scenery; }).length, resources: resources.length, dormant: PW.dormantCounts(), built: st.nBuilt, pf: R.pf, err: R.err, restored: R.restored, active: R.active };
  };


  /* ------------------------------------- defeat and stranded (docs/OVERWORLD_DESIGN.md "Defeat rule", "Stranded rule") ------------------------------------- */
  /* You are defeated only if you resign, or every villager AND every production building is gone, or you are STRANDED: nothing you could still do brings you
     back. Losing soldiers or an army is never a game over; a razed Town Center with a villager and the wood for a lumber camp is not either. Everything is
     read from the live entities and the sleepers in dormant chunks, and the numbers (the lumber camp's wood, a villager's food) from DEFS. */
  var PROD = { tc: 1, barracks: 1, stable: 1, siege: 1, castle: 1 }, CAMPS = { woodyard: 1, mill: 1, mine: 1 };
  R.status = function () {
    var vill = 0, prod = 0, camp = 0, tcTrains = false, queued = false;
    function b(x) { if (x.dead || x.team !== 0 || x.scenery) return; if (PROD[x.type]) prod++; if (CAMPS[x.type]) camp++; if (x.type === 'tc' && x.done) tcTrains = true; if (x.queue && x.queue.some(function (q) { return q.type === 'vill'; })) queued = true; }
    function u(x) { if (!x.dead && x.team === 0 && x.type === 'vill') vill++; }
    buildings.forEach(b); units.forEach(u);
    PW.state().dormant.forEach(function (rec) { rec.buildings.forEach(b); rec.units.forEach(u); });
    var lumber = (DEFS.woodyard && DEFS.woodyard.cost && DEFS.woodyard.cost.w) || 50, vf = (DEFS.vill && DEFS.vill.cost && DEFS.vill.cost.f) || 50, wood = Math.floor(res[0].w);
    var out = { vill: vill, prod: prod, camp: camp, wood: wood, lumber: lumber, stranded: false, why: null };
    if (!vill) {
      if (!prod) { out.stranded = true; out.why = 'destroyed'; }                                   // every villager AND every production building is gone
      else if (!(tcTrains && (queued || res[0].f >= vf))) { out.stranded = true; out.why = 'stranded'; }   // a Town Center that cannot afford a villager is no way back
    } else if (!prod && !camp && wood < lumber) { out.stranded = true; out.why = 'stranded'; }     // a villager, but nothing to drop wood at and no wood for a lumber camp
    return out;
  };
  function strandedCheck() {
    if (!started || over || R.mapOpen || (typeof paused !== 'undefined' && paused)) return;
    var st = R.status(); if (!st.stranded) { R.strikes = 0; return; }
    if (++R.strikes >= 3) R.defeat(st.why);                                                         // three seconds in a row: a villager walking out of a building does not count
  }
  var civEl = null;
  R.defeat = function (why) {
    if (R.defeated || !R.active) return; R.defeated = why || 'lost'; R.goal = null;
    try { PE_SAVE.clear(SLOT); } catch (_) {} try { root.localStorage.removeItem(SIDE); } catch (_) {}
    try { setPaused(true, true); } catch (_) {}
    showDefeat();
  };
  var CIVS = ['sco', 'eng', 'fra', 'spa', 'hre', 'por', 'ita'];
  function civName(c) { try { return CIV_NAME[c] || c; } catch (_) { return c; } }
  function showDefeat() {
    if (!civEl) {
      var css = doc.createElement('style');
      css.textContent = '#roamDefeat{position:fixed;inset:0;z-index:90;display:flex;align-items:center;justify-content:center;background:rgba(6,8,5,.72);font-family:Palatino,Georgia,serif}' +
        '#roamDefeat .rdCard{width:min(380px,90vw);background:rgba(16,20,12,.96);border:1px solid #c9a253;border-radius:14px;padding:18px 20px;text-align:center;color:#efe8d6;box-shadow:0 10px 30px rgba(0,0,0,.6)}' +
        '#roamDefeat h2{margin:0 0 4px;color:#ecd29a;font-size:22px}#roamDefeat p{margin:6px 0;color:#d9d1bd;font-size:14px}#roamDefeat .rdAsk{font-size:16px;color:#f3e6c0;margin-top:10px}' +
        '#roamDefeat button{display:block;width:100%;margin:8px 0 0;font:700 14px Palatino,Georgia,serif;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:10px;padding:10px;cursor:pointer;touch-action:manipulation}' +
        '#roamDefeat button.ghost{background:rgba(10,14,9,.8);color:#ecd29a}#roamDefeat .rdCivs{display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:8px}#roamDefeat .rdCivs[hidden]{display:none}#roamDefeat .rdCivs button{margin:0;width:calc(50% - 4px)}';
      doc.head.appendChild(css);
      civEl = doc.createElement('div'); civEl.id = 'roamDefeat'; civEl.style.display = 'none';
      civEl.innerHTML = '<div class="rdCard"><h2 id="rdT"></h2><p id="rdW"></p><p class="rdAsk" id="rdQ"></p><button id="rdAgain"></button><button class="ghost" id="rdPick"></button><div class="rdCivs" id="rdCivs" hidden></div></div>';
      doc.body.appendChild(civEl);
      civEl.addEventListener('pointerdown', function (ev) { ev.stopPropagation(); });
      civEl.addEventListener('click', function (ev) {
        var id = ev.target.id, c = ev.target.getAttribute && ev.target.getAttribute('data-civ');
        var rh = { randomHome: !!(root.PE_HOMEPICK && !root.PE_SKIP_CIVPICK) }; if (id === 'rdAgain') R.restart(R.civ, rh); else if (id === 'rdPick') { if (root.PE_CIVPICK && !root.PE_SKIP_CIVPICK) { civEl.style.display = 'none'; root.PE_CIVPICK.open({ restart: true, back: function () { if (R.defeated) showDefeat(); } }); } else doc.getElementById('rdCivs').hidden = false; } else if (c) R.restart(c, rh);
      });
    }
    var why = R.defeated, msg = why === 'resigned' ? 'You laid down your arms.' : why === 'destroyed' ? 'Every villager and every building of yours has fallen.' : why === 'stranded' ? 'Nothing is left to rebuild with.' : 'Your village has fallen.';
    doc.getElementById('rdT').textContent = T('Defeat'); doc.getElementById('rdW').textContent = T(msg); doc.getElementById('rdQ').textContent = T('Want to try a different civ?');
    doc.getElementById('rdAgain').textContent = T('Start again as {0}', civName(R.civ)); doc.getElementById('rdPick').textContent = T('Choose a civ');
    var cc = doc.getElementById('rdCivs'); cc.hidden = true; cc.innerHTML = CIVS.filter(function (c) { return c !== R.civ; }).map(function (c) { return '<button class="ghost" data-civ="' + c + '">' + civName(c) + '</button>'; }).join('');
    civEl.style.display = 'flex';
  }
  /* start again: the same civ by default, or the one picked; a new run (the old save is gone), never a game over of the app */
  /* ---------------------------------------------------------------- the Town Center is always in view at a start ---------------------------------------------------------------- */
  /* Owner rule (2026-11-20): whenever a game starts (first start, restart, demo, a village, a restored world with the party at home) the starting Town Center
     must be fully on screen, inside an 8% margin and clear of the HUD (resource bar, minimap, command bar, buttons). The camera is recentred on it (and
     zoomed out only if the screen is too small); it then stays there until the player pans or a long walk starts (R.camFree makes follow() stand down). */
  function uiRects() {
    var out = [];
    ['resbar', 'mmWrap', 'panel', 'selBtn', 'sword', 'joyZone', 'objBox'].forEach(function (id) {
      var e = doc.getElementById(id); if (!e) return;
      var cs = root.getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return;
      var r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return;
      out.push({ l: r.left, t: r.top, r: r.right, b: r.bottom });
    });
    return out;
  }
  function tcBox(tc) {   // the Town Center's footprint (and its roof) in camera space (before zoom)
    var n = tc.size || 3, pts = [w2s(tc.tx, tc.ty), w2s(tc.tx + n, tc.ty), w2s(tc.tx, tc.ty + n), w2s(tc.tx + n, tc.ty + n)], x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    pts.forEach(function (q) { x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]); y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]); });
    return { x0: x0, x1: x1, y0: y0 - (tc.hh || 60), y1: y1 };
  }
  function tcRectOnScreen(tc) {
    var b = tcBox(tc); return { l: cw / 2 + (b.x0 - camX) * zoom, r: cw / 2 + (b.x1 - camX) * zoom, t: ch / 2 + (b.y0 - camY) * zoom, b: ch / 2 + (b.y1 - camY) * zoom };
  }
  function hitsAny(r, list) { return list.some(function (u) { return r.l < u.r && r.r > u.l && r.t < u.b && r.b > u.t; }); }
  R.tcView = function () {   // test hook: the Town Center's screen rectangle, the canvas, the HUD rectangles and whether it is clear
    var tc = buildings.filter(function (b) { return b.team === 0 && b.type === 'tc' && !b.dead; })[0]; if (!tc) return null;
    var r = tcRectOnScreen(tc), ui = uiRects(), mx = cw * 0.08, my = ch * 0.08;
    return { rect: r, cw: cw, ch: ch, ui: ui, zoom: zoom, inside: r.l >= 0 && r.t >= 0 && r.r <= cw && r.b <= ch, margin: r.l >= mx - 1 && r.t >= my - 1 && r.r <= cw - mx + 1 && r.b <= ch - my + 1, clear: !hitsAny(r, ui) };
  };
  R.ensureTcInView = function (force) {
    try {
      var tc = buildings.filter(function (b) { return b.team === 0 && b.type === 'tc' && !b.dead; })[0]; if (!tc || !cw || !ch) return false;
      var ui = uiRects(), mx = cw * 0.08, my = ch * 0.08, safe = { l: mx, t: my, r: cw - mx, b: ch - my };
      var cur = tcRectOnScreen(tc);
      if (cur.l >= safe.l && cur.t >= safe.t && cur.r <= safe.r && cur.b <= safe.b && !hitsAny(cur, ui)) { R.camFree = true; return true; }
      var bx = tcBox(tc), bcx = (bx.x0 + bx.x1) / 2, bcy = (bx.y0 + bx.y1) / 2, zmin = typeof zMin === 'function' ? zMin() : 0.5, z = zoom, done = false;
      for (var guard = 0; guard < 30 && !done; guard++) {
        var w = (bx.x1 - bx.x0) * z, h = (bx.y1 - bx.y0) * z, cands = [];
        for (var fy = 0; fy <= 1.0001; fy += 0.05) for (var fx = 0; fx <= 1.0001; fx += 0.05) {
          var sx = safe.l + w / 2 + fx * Math.max(0, safe.r - safe.l - w), sy = safe.t + h / 2 + fy * Math.max(0, safe.b - safe.t - h);
          cands.push([sx, sy, Math.hypot(sx - cw / 2, sy - ch / 2)]);
        }
        cands.sort(function (a, b) { return a[2] - b[2]; });
        for (var i = 0; i < cands.length; i++) {
          var c = cands[i], r = { l: c[0] - w / 2, r: c[0] + w / 2, t: c[1] - h / 2, b: c[1] + h / 2 };
          if (w <= safe.r - safe.l + 0.5 && h <= safe.b - safe.t + 0.5 && !hitsAny(r, ui)) { zoom = z; camX = bcx - (c[0] - cw / 2) / z; camY = bcy - (c[1] - ch / 2) / z; done = true; break; }
        }
        if (!done) { if (z <= zmin + 1e-6) break; z = Math.max(zmin, z * 0.9); }
      }
      if (!done) { zoom = zmin; camX = bcx; camY = bcy; }   // nothing fits (a tiny canvas): centre it at the widest view
      clampCam(); R.camFree = true; return true;
    } catch (_) { return false; }
  };
  function tcViewSoon() {   // at the end of a start: now, and once more when the HUD has laid out (only if nobody touched the camera meanwhile)
    R.ensureTcInView(); var k = [camX, camY, zoom];
    root.setTimeout(function () { if (R.active && camX === k[0] && camY === k[1] && zoom === k[2]) R.ensureTcInView(); }, 700);
  }

  R.restart = async function (civ, o) {   // o.randomHome: the engine picks the start settlement (the kingdom picker, the defeat card); without it the civ's classic home
    civ = HOME_ID[civ] ? civ : R.civ || 'sco';
    if (civEl) civEl.style.display = 'none';
    try { root.localStorage.setItem('pe_civ', civ); root.localStorage.setItem('pe_foe', FOE_DEF[civ] || 'eng'); root.localStorage.setItem('pe_side', civ === 'eng' ? '1' : '0'); } catch (_) {}
    R.active = false; R.starting = false; R.ready = false; R.goal = null; R.defeated = null; R.restored = false;
    if (root.PE_RENC) PE_RENC.stop();
    if (root.PE_REALM) PE_REALM.stop();
    if (root.PE_ATTACK) PE_ATTACK.close();
    try { setPaused(false); } catch (_) {}
    return begin({ fresh: true, civ: civ, randomHome: !!(o && o.randomHome) });
  };

  /* --------------------------------------------------------- the optional overview map --------------------------------------------------------- */
  /* the roster is ONE thing: the live units of the group (and the whole army, live plus asleep, is PE_RENC-free arithmetic below) */
  function groupRoster() { var r = {}; PW.group().forEach(function (u) { r[u.type] = (r[u.type] || 0) + 1; }); return r; }
  function armyCount() {     // every unit of yours: the live ones and the ones asleep in dormant chunks
    var n = 0; units.forEach(function (u) { if (u.team === 0 && !u.dead) n++; });
    PW.state().dormant.forEach(function (rec) { rec.units.forEach(function (u) { if (u.team === 0 && !u.dead) n++; }); }); return n;
  }
  R.openMap = async function () {
    var OW = root.PE_OW; if (!OW || !R.ready || R.mapOpen) return false;
    if (root.PE_HOME && PE_HOME.away) R.backToGroup();                       // the Map shows the army: the window goes back to it first
    try { R.save(); } catch (_) {}
    R.mapOpen = true; setPaused(true, false, true);
    OW.econ.roamMode(true);
    try { await OW.open(); } catch (e) { R.mapOpen = false; setPaused(false); return false; }
    var E = OW.econ, st = PW.state(), g = R.info().group;
    E.bindGold(function () { return res[0].g; }, function (v) { res[0].g = v; });   // ONE economy: the map's treasury chip is the home stock
    var cx = st.c0x + (g.gx + 0.5) / st.F, cy = st.c0y + (g.gy + 0.5) / st.F, ok = E.warp(cx, cy);
    for (var r = 1; !ok && r < 6; r++) for (var d = 0; d < 8 && !ok; d++) ok = E.warp(cx + Math.cos(d * 0.785) * r, cy + Math.sin(d * 0.785) * r);
    E.setGate(function (x, y) { var s2 = PW.state(); return !s2 || !root.PE_ENDLESS || PE_ENDLESS.discovered((x - s2.c0x) * s2.F, (y - s2.c0y) * s2.F); });   // F06: the Map shows only the discovered ground
    R.mapStart = E.army(); OW.setFollow(true);
    if (root.PE_RENC) PE_RENC.mapOpened();                                  // the Targets list
    return true;
  };
  function mapClosed() {
    if (!R.mapOpen) return; R.mapOpen = false;
    var OW = root.PE_OW, E = OW.econ, st = PW.state(), a = E.armyGoal ? E.armyGoal() : E.army();
    OW.econ.roamMode(false); try { OW.econ.setGate(null); } catch (_) {} setPaused(false);
    /* a tap or Send army set a destination on the Map: the group walks to that ground, not to the
       marker's momentary position (a far order had moved its marker a fraction of a cell by the time
       the Map closed, so the group stayed put or walked a couple of tiles) */
    if (a && R.mapStart && Math.hypot(a.x - R.mapStart.x, a.y - R.mapStart.y) > 1.5) {
      var gx = (a.x - st.c0x) * st.F - 0.5, gy = (a.y - st.c0y) * st.F - 0.5;
      /* a march already bound for that ground (a pan during it, or the same order twice) is not a new
         order: quiet, so the men get no second comment for it */
      var gl = root.PE_HOME && PE_HOME.away ? PE_HOME.away.goal : R.goal;
      var same = !!(gl && Math.hypot(gl.x - gx, gl.y - gy) < 3);
      R.go(gx, gy, same);
    }
    R.need = true;
  }
  if (root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.onClose) root.PE_OW.econ.onClose(mapClosed);

  /* ------------------------------------------------------ smooth camera, HUD, place labels ------------------------------------------------------ */
  function follow() {
    if (typeof followMute !== 'undefined' && followMute > 0) { R.camFree = true; return; }   // you moved the camera yourself: it is yours until the next walk starts
    if (R.camFree) return;
    /* the camera follows ONLY a long walk (owner: the constant centring was annoying): while you build, gather, fight or just look around it stays where you put it; it also stays put while you are placing a building or have an order of your own pending */
    if (!R.goal || (typeof placing !== 'undefined' && placing)) return;
    var g = PW.group(); if (!g.length) return; var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= g.length; cy /= g.length;
    var c = w2s(cx, cy); camX += (c[0] - camX) * 0.06; camY += (c[1] - camY) * 0.06; clampCam();
  }
  var hudEl = null, ov = null, ovc = null, DIRS = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east'];
  function hud() {
    if (hudEl) return;
    var css = doc.createElement('style');
    css.textContent = '#roamMm{position:fixed;z-index:40;display:flex;flex-direction:column;align-items:center;gap:3px;pointer-events:none;font:11px/1.25 Palatino,Georgia,serif;color:#efe8d6;text-align:center;box-sizing:border-box}' +
      '#roamCap{max-width:100%;box-sizing:border-box;padding:2px 9px 3px;border-radius:10px;background:rgba(10,14,9,.55);text-shadow:0 1px 2px #000;overflow:hidden}' +
      '#roamCap b,#roamCap span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#roamCap b{font-size:12px;color:#ecd29a;letter-spacing:.02em}#roamCap span{color:#d9d1bd;font-size:10px}#roamCap span#roamRel{color:#f2c230;display:none}' +
      '#roamChip #roamRaid{color:#ff9a8a;font-weight:700;padding:0 4px}#roamChip{display:none;max-width:100%;box-sizing:border-box;align-items:center;gap:2px;padding:1px 2px 1px 8px;border-radius:12px;background:rgba(10,14,9,.78);border:1px solid #c9a253;color:#9fe08a;font-size:10.5px;pointer-events:auto;white-space:nowrap}' +
      '#roamChip button{font:700 11px/1 Palatino,Georgia,serif;color:#fff3d0;background:none;border:0;border-radius:9px;padding:5px 7px;margin:0;cursor:pointer;touch-action:manipulation}#roamChip #roamBack{background:#7a5a1c;padding:4px 8px;margin:1px 0}#roamChip #roamStop{font-size:13px}' +
      '#roamScout{display:none;max-width:100%;box-sizing:border-box;align-items:center;gap:2px;padding:1px 2px 1px 2px;border-radius:12px;background:rgba(10,14,9,.78);border:1px solid #c9a253;pointer-events:auto;white-space:nowrap}#roamScout button{font:700 10.5px/1 Palatino,Georgia,serif;color:#fff3d0;background:none;border:0;border-radius:9px;padding:5px 7px;margin:0;cursor:pointer;touch-action:manipulation}#roamScout #roamScoutGo{color:#9fe08a}#roamScout #roamScoutX{font-size:13px}' +
      '#roamDbg{position:fixed;left:6px;bottom:2px;z-index:40;font:10px monospace;color:#cbd;pointer-events:none}#roamOv{position:fixed;inset:0;z-index:4;pointer-events:none}';
    doc.head.appendChild(css);
    hudEl = doc.createElement('div'); hudEl.id = 'roamMm';                   // the place caption and one chip, attached under the minimap (there is no left panel any more)
    hudEl.innerHTML = '<div id="roamCap"><b id="roamPlace"></b><span id="roamPos"></span><span id="roamRel"></span></div>' +
      '<div id="roamChip"><span id="roamRaid" style="display:none"></span><button data-d="back" id="roamBack" type="button" style="display:none">' + T('Back to group') + '</button><span id="roamGoal" style="display:none"></span><button data-d="stop" id="roamStop" type="button" style="display:none" aria-label="' + T('Stop') + '" title="' + T('Stop') + '">&#215;</button></div>' +
      '<div id="roamScout"><button data-d="scout" id="roamScoutGo" type="button"></button><button data-d="scoutx" id="roamScoutX" type="button" style="display:none" aria-label="' + T('Scout: ride home') + '" title="' + T('Scout: ride home') + '">&#215;</button></div>';
    doc.body.appendChild(hudEl);
    if (R.demo) { var dbg = doc.createElement('div'); dbg.id = 'roamDbg'; doc.body.appendChild(dbg); }
    hudEl.addEventListener('click', function (ev) {
      var t = ev.target.closest ? ev.target.closest('[data-d]') : null, d = t && t.getAttribute('data-d'); if (!d) return; ev.stopPropagation();
      if (d === 'stop') { if (!(root.PE_HOME && PE_HOME.stop())) R.cancelGoal('Walk stopped'); else try { toast(T('Walk stopped')); } catch (_) {} }
      else if (d === 'back') R.backToGroup();
      else if (d === 'scout') { if (root.PE_SCOUT) PE_SCOUT.locate(); }
      else if (d === 'scoutx') { if (root.PE_SCOUT) PE_SCOUT.recall(); }
    });
    hudEl.addEventListener('pointerdown', function (ev) { ev.stopPropagation(); });
    R.hudNow = function () { try { hudRefresh(); } catch (_) {} if (R.placeMm) R.placeMm(); };
    var relayout = function () { if (R.placeMm) R.placeMm(); };            // a resize / rotation moves the minimap: the caption follows it at once (it only moved on the next 0.25 s tick)
    root.addEventListener('resize', relayout); root.addEventListener('orientationchange', function () { relayout(); setTimeout(relayout, 250); });
    R.placeMm = function () {                                                // sit under the minimap circle, as wide as it (at most 140 px)
      var mw = doc.getElementById('mmWrap'); if (!mw || !hudEl) return; var r = mw.getBoundingClientRect(); if (r.width < 2) { hudEl.style.display = 'none'; return; }
      var w = Math.min(140, Math.round(r.width * 1.25)); hudEl.style.display = 'flex'; hudEl.style.width = w + 'px';
      hudEl.style.left = Math.round(Math.max(2, Math.min(root.innerWidth - w - 2, r.left + r.width / 2 - w / 2))) + 'px'; hudEl.style.top = Math.round(r.bottom + 3) + 'px';
    };
    ov = doc.createElement('canvas'); ov.id = 'roamOv'; doc.body.appendChild(ov); ovc = ov.getContext('2d');
  }
  function placeText(g) {                       // "Near Reims" / "In Reims" and the way back home ("12 km north-east of home")
    var st = PW.state(), n = PW.siteNear(g.gx, g.gy, 60), name = '';
    if (n && root.PE_ENDLESS && !PE_ENDLESS.discovered(n.site.gx, n.site.gy)) n = null;      // an undiscovered city is not named
    if (n) { var c = PW.cityOf(st, n.site), inside = Math.max(Math.abs(n.site.gx - g.gx), Math.abs(n.site.gy - g.gy)) <= Math.max(5, c.r || 5);   /* F22: within the WALLS (the square of the wall's half size), not the suburbs' reach */ name = inside ? T('In {0}', n.site.name) : (n.d <= 34 ? T('Near {0}', n.site.name) : ''); }
    var dx = g.gx - R.home.x, dy = g.gy - R.home.y, d = Math.hypot(dx, dy), pos = '';
    if (d < 4) pos = T('At home');
    else { var a = Math.atan2(dy, dx), k = ((Math.round(a / (Math.PI / 4)) % 8) + 8) % 8; pos = T('{0} km {1} of home', Math.round(d), T(DIRS[k])); }
    var wh = name || !root.PE_ENDLESS ? '' : PE_ENDLESS.where(g.gx, g.gy);            // over open sea, or in the wilderness of the frontier
    return [name || (wh === 'sea' ? T('At sea') : wh === 'wilds' ? T('The Wilds') : T('Open country')), pos];
  }
  R.placeText = placeText;   // test hook: the caption's two lines for a global tile {gx, gy}
  function drawOv() {
    var W = root.innerWidth, Hh = root.innerHeight, d = root.devicePixelRatio || 1;
    if (ov.width !== Math.round(W * d) || ov.height !== Math.round(Hh * d)) { ov.width = Math.round(W * d); ov.height = Math.round(Hh * d); ov.style.width = W + 'px'; ov.style.height = Hh + 'px'; }
    ovc.setTransform(d, 0, 0, d, 0, 0); ovc.clearRect(0, 0, W, Hh);
    var st = PW.state(); if (root.PE_RENC && R.ready && !R.defeated) PE_RENC.draw(ovc, W, Hh); if (root.PE_REALM && R.ready && !R.defeated) PE_REALM.draw(ovc, W, Hh); ovc.textAlign = 'center';
    st.sites.forEach(function (s) {
      var lx = s.gx - st.ox + 0.5, ly = s.gy - st.oy + 0.5;                  // any city in view, past the window too; only the ones you have discovered are named
      var p = w2s(lx, ly), sx = cw / 2 + (p[0] - camX) * zoom, sy = ch / 2 + (p[1] - camY) * zoom;
      if (sx < -60 || sy < -60 || sx > W + 60 || sy > Hh + 60) return;
      if (root.PE_ENDLESS && !PE_ENDLESS.discovered(s.gx, s.gy)) return; if ((zoom < 0.55 && s.t > 2) || (zoom < 0.4 && s.t > 1)) return;
      var big = s.t <= 2, ce = PW.cityOf(st, s), lift = (big ? 34 : 24) + Math.min(46, (ce.r || 4) * 2.2 * zoom);
      ovc.font = '700 ' + (big ? 15 : 12) + 'px Palatino,Georgia,serif';
      ovc.fillStyle = '#fff3d0'; ovc.strokeStyle = 'rgba(0,0,0,.75)'; ovc.lineWidth = 3.5; ovc.strokeText(s.name, sx, sy - lift); ovc.fillText(s.name, sx, sy - lift);
      if (ce.rank) { ovc.font = 'italic 10px Palatino,Georgia,serif'; ovc.fillStyle = '#ecd29a'; ovc.lineWidth = 3; ovc.strokeText(T(ce.rank), sx, sy - lift + 12); ovc.fillText(T(ce.rank), sx, sy - lift + 12); }
    });
  }
  var hudT = 0;
  function loop() {
    root.requestAnimationFrame(loop);
    if (!started) return; if (!R.mapOpen) { R.tick(); follow(); } drawOv();
    if (time - hudT > 0.25 || hudT > time) hudRefresh();
  }
  /* the caption, chip and send-home button: every 0.25 s of game time, and at once when the view jumps (Home view, Back to group, teleport) so the caption never lags a jump */
  function hudRefresh() {
    if (!hudEl) return;
    {
      hudT = time; var i = R.info(), cg = i.group; if (R.camFree && root.PE_ENDLESS) { var ctl = PE_ENDLESS.camTile(); cg = { gx: ctl.x, gy: ctl.y }; }   // looking elsewhere: the HUD names the place under the camera
      var pt = placeText(cg);
      doc.getElementById('roamPlace').textContent = pt[0]; doc.getElementById('roamPos').textContent = pt[1]; if (R.placeMm) R.placeMm();
      { var ge = doc.getElementById('roamGoal'), gs = doc.getElementById('roamStop'), chip = doc.getElementById('roamChip'), pa = root.PE_HOME ? PE_HOME.position() : null, gi = R.goal ? R.info().group : null;
        var gx0 = R.goal ? R.goal : pa && pa.goal ? pa.goal : null, gp = R.goal ? gi : pa && pa.goal ? { gx: pa.x, gy: pa.y } : null, on = !!(gx0 && gp);
        var be = doc.getElementById('roamBack'), se = doc.getElementById('roamHomeSend');
        /* ONE chip at a time: away from the group -> 'Back to group' (with a small x while that group is on a long walk); else a long walk -> 'Walking: N km' + x */
        if (chip && ge && gs && be) {
          var rds = doc.getElementById('roamRaid'), rdt = root.PE_RAID ? PE_RAID.chipText() : ''; if (rds) { rds.style.display = rdt ? '' : 'none'; if (rds.textContent !== rdt) rds.textContent = rdt; rds.classList.toggle('sx', !!(rdt && root.PE_SARACEN && PE_SARACEN.chipOn())); }   // a raid on its way: its countdown shares the chip
          be.style.display = pa ? '' : 'none'; ge.style.display = !pa && on ? '' : 'none'; gs.style.display = on ? '' : 'none'; chip.style.display = pa || on || rdt ? 'flex' : 'none';
          if (!pa && on) ge.textContent = T('Walking: {0} km', Math.round(Math.hypot(gx0.x - gp.gx, gx0.y - gp.gy)));
        }
        { var sce = doc.getElementById('roamScout'), scg = doc.getElementById('roamScoutGo'), scx = doc.getElementById('roamScoutX'), ms = root.PE_SCOUT && PE_SCOUT.mission ? PE_SCOUT.mission() : null;   // the scout on a mission has his own small chip
          if (sce && scg && scx) { sce.style.display = ms ? 'flex' : 'none'; if (ms) { if (scg.textContent !== ms.text) scg.textContent = ms.text; scx.style.display = ms.canRecall ? '' : 'none'; } } }
        var far = pa ? Math.hypot(pa.x - R.home.x, pa.y - R.home.y) : Math.hypot(i.group.gx - R.home.x, i.group.gy - R.home.y);
        R.canSendHome = far > 12 && !(gx0 && Math.hypot(gx0.x - R.home.x, gx0.y - R.home.y) < 8);
        if (se) se.style.display = R.canSendHome && root.PE_ENDLESS && PE_ENDLESS.on() ? 'block' : 'none'; }
      var rl = root.PE_RENC && PE_RENC.active() ? PE_RENC.relics().length : 0, re = doc.getElementById('roamRel'); re.style.display = rl ? 'block' : 'none'; re.textContent = rl ? T('Relics') + ' ' + rl : '';
      if (R.demo) { var st = PW.state(), l = st.log[st.log.length - 1]; (doc.getElementById('roamDbg') || {}).textContent = 'ROAM window ' + MAP + ' | origin ' + st.ox + ',' + st.oy + ' | shifts ' + st.shifts + (l ? ' (last ' + l.ms.toFixed(1) + ' ms)' : '') + ' | dormant chunks ' + i.dormant.chunks + ' units ' + i.dormant.units + ' bld ' + i.dormant.buildings; }
    }
  }
  R.begin = begin;
  R.homeId = function (c) { return HOME_ID[c] || null; };   // the home settlement id of a civ (civpicker.js lists the civs that have one)
  if (DEMO) root.addEventListener('load', function () { setTimeout(function () { begin({}); }, 250); });
})(typeof self !== 'undefined' ? self : this);
