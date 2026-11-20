/* Medieval Ages: ROAM, the open world played in the real game view (docs/OVERWORLD_DESIGN.md "Open map, compressed like AoE2 campaign scenarios",
 * "Reference points: AoE gameplay, Clash of Clans meta"; engine: docs/ENGINE_WINDOW_SPIKE.md). Behind the hidden World flag (#world, localStorage
 * pe_world=1, or hold the title 2 s): the World menu card calls PE_ROAM.begin().
 *
 * What it is: an AoE-style Feudal start (Town Center + 3 villagers, 350 wood / 600 food / 250 gold / 100 stone, nothing else) at the civ's home
 * settlement (Stirling / Winchester / Tours / Burgos) on ONE continuous compressed map (window.js: sliding active window over a global tile map,
 * 1 tile = 1 km, 28 tile chunks). Cities are real places made of the existing building art (cities.js) and are neutral scenery. The overview map
 * (overworld.js) is optional chrome behind the small Map button: it shows the roam position as the army marker, and the army it is sent to is
 * where the group walks when the map closes. The village you build is the HOME: it is saved with the rest of the roam state (SaveV1 slot 'roam' +
 * the sidecar localStorage pe_roam_v1: origin, dormant chunks) by the normal autosave triggers and restored on re-entry.
 *
 *   PE_ROAM.begin(opts)   start or restore (the World card); opts { fresh, civ, start, G, F }
 *   PE_ROAM.save()        write the roam slot now (autosaveNow routes here while active)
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
  var HOME_ID = { sco: 'sc-stirling', eng: 'en-winchester', fra: 'fr-tours', spa: 'es-burgos' }, FOE_DEF = { sco: 'eng', eng: 'sco', fra: 'eng', spa: 'fra' };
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
  function readSide() { try { var o = JSON.parse(root.localStorage.getItem(SIDE)); return o && o.v === 1 ? o : null; } catch (_) { return null; } }
  function civNow() { var c = null; try { c = root.localStorage.getItem('pe_civ'); } catch (_) {} return HOME_ID[c] ? c : 'sco'; }
  function homeCell() { var st = PW.state(); return { x: st.c0x + (R.home.x + 0.5) / st.F, y: st.c0y + (R.home.y + 0.5) / st.F }; }

  /* ---------------------------------------------------------------- begin ---------------------------------------------------------------- */
  async function begin(o) {
    o = o || {}; if (R.active || R.starting) return R.ready; R.starting = true;
    try {
      if (!root.MAWorld) await loadScript('world_decode.js');
      if (!root.MA_WORLD) await loadScript('world_inline.js');
      var world = await root.MAWorld.fromInline(root.MA_WORLD);
      var civ = o.civ || civNow(), id = o.start || (DEMO ? PW.hp('start', 'en-leicester') : HOME_ID[civ]);
      var node = world.nodes.filter(function (n) { return n.id === id; })[0] || world.nodes[0];
      var F = o.F || (DEMO ? num('f', 4) : 4), G = o.G || (DEMO ? num('g', 1024) : worldG(world, F)), CH = MAP / 2, margin = DEMO ? num('margin', 8) : 12;   /* world: 12 (< CH/2 = 14), so the edge of the window is rarely on screen */
      var side = !DEMO && !o.fresh ? readSide() : null, snap = null;
      if (side && !(side.mode === 'world' && side.civ === civ && side.G === G && side.F === F && root.PE_SAVE && PE_SAVE.has(SLOT) && (snap = PE_SAVE.load(SLOT)))) { side = null; snap = null; }
      function openAt(ox, oy) {
        var cx = DEMO ? node.x + 0.5 : world.W / 2, cy = DEMO ? node.y + 0.5 : world.H / 2;
        PW.open(world, { G: G, F: F, win: MAP, cx: cx, cy: cy, ox: ox, oy: oy, margin: margin });
      }
      function originFor() {   // a window origin (a multiple of the chunk) with the start site near the middle (the same projection as PE_WINDOW.create)
        var gx = Math.floor((node.x + 0.5 - (world.W / 2 - G / (2 * F))) * F), gy = Math.floor((node.y + 0.5 - (world.H / 2 - G / (2 * F))) * F), lim = Math.floor((G - MAP) / CH) * CH;
        return [clampTo(Math.round((gx - MAP / 2) / CH) * CH, 0, lim), clampTo(Math.round((gy - MAP / 2) / CH) * CH, 0, lim)];
      }
      var restored = false;
      setCivs(civ, FOE_DEF[civ] || 'eng');
      if (side) {
        openAt(side.ox, side.oy);
        var hr = PE_SAVE.hydrate(snap, { paused: false, gate: false, audio: false });
        if (hr && hr.ok) {
          PW.importDormant(side.dormant); PW.state().shifts = side.shifts || 0;
          PW.spawnScenery(); PW.rebuildIndex(); recalcPop();
          R.home = side.home; restored = true;
        } else { try { PE_SAVE.clear(SLOT); } catch (_) {} side = null; }
      }
      if (!restored) {
        if (DEMO) { var oo = Math.floor((G / 2 - MAP / 2) / CH) * CH; openAt(oo, oo); }
        else { var og = originFor(); openAt(og[0], og[1]); }
        var st0 = PW.state(), site = st0.sites.filter(function (s) { return s.id === node.id; })[0];
        var city = PW.cityOf(st0, site), off = (city.r || 5) + 9;
        var pref = [site.gx - st0.ox + city.dir[0] * off, site.gy - st0.oy + city.dir[1] * off];
        pref = [clampTo(pref[0], 12, MAP - 12), clampTo(pref[1], 12, MAP - 12)];
        var spot = findSpot(3, 3, pref); if (!spot) throw new Error('no ground for a Town Center');
        var tc = mkBuilding(0, 'tc', spot[0], spot[1], true);
        for (var i = 0; i < 3; i++) { var s = freeTileAround(tc); mkUnit(0, 'vill', s[0] + 0.5, s[1] + 0.5); }
        ptc = tc; etc = null; recalcPop();
        res[0] = { w: 350, f: 600, g: 250, s: 100 }; level = 1; LV = LEVELS[0]; AGE[0] = 2; AGE[1] = 2; ai.t = 0; delete ai.siegeOn;
        R.home = { x: tc.cx + st0.ox, y: tc.cy + st0.oy };
        var c = w2s(tc.cx, tc.cy); camX = c[0]; camY = c[1]; clampCam();
      }
      ai.next = time + 1e9;                                                  // no AI in the open world yet (raids are the next slice)
      var st = PW.state(); st.onShift = function () { R.need = true; };
      R.site = st.sites.filter(function (s) { return s.id === node.id; })[0]; R.node = node; R.civ = civ; R.G = G; R.F = F; R.restored = restored; R.active = true;
      started = true; over = false;
      ['startOv', 'introOv', 'endOv'].forEach(function (x) { var e = doc.getElementById(x); if (e) e.style.display = 'none'; });
      selection = units.filter(function (u) { return u.team === 0 && !u.dead; });
      try { $('pmLevel').textContent = T('World'); } catch (_) {}
      try { nativeGameActivity(true); } catch (_) {}
      try { initAudio(); acResume(); initMusic(); loadBank('sfx'); loadBank('voice'); loadBank('voice_sco'); var vk = civ_(0, 'voice'); if (vk) loadBank('voice_' + vk); } catch (_) {}
      setPaused(false); try { refreshPanel(true); } catch (e) {}
      try { PELoad.warm(); PELoad.gate(T('World'), function () {}); } catch (e) {}
      wrapPathfinding(); hud(); R.ready = true; loop();
      return true;
    } catch (e) { R.err = String(e && e.stack || e); R.starting = false; return false; }
  }
  function civ_(t, k) { try { return civ(t, k); } catch (_) { return null; } }   // `civ` is shadowed by the local variable in begin()

  /* ------------------------------------------------------------- save / restore ------------------------------------------------------------- */
  R.save = function () {
    if (!R.active || R.demo || !R.ready || !started || over || R.mapOpen || !root.PE_SAVE) return { ok: false, reason: 'idle' };
    var keep = buildings, r;
    buildings = buildings.filter(function (b) { return !b.scenery; });       // city scenery is never saved: the generator re-creates it from the world
    try { r = PE_SAVE.autosave(SLOT); } finally { buildings = keep; }
    if (!r || !r.ok) { R.saveErr = r && r.reason; return r || { ok: false }; }
    var st = PW.state();
    try { root.localStorage.setItem(SIDE, JSON.stringify({ v: 1, mode: 'world', civ: R.civ, G: st.G, F: st.F, ox: st.ox, oy: st.oy, shifts: st.shifts, home: R.home, dormant: PW.exportDormant(), savedAt: Date.now() })); R.saves++; }
    catch (e) { R.saveErr = 'sidecar: ' + (e && e.name || e); return { ok: false, reason: R.saveErr }; }
    R.saveErr = null; return r;
  };

  /* ------------------------------------------------- walking: the group has a GLOBAL goal -------------------------------------------------- */
  R.go = function (gx, gy) { var st = PW.state(); R.goal = { x: clampTo(gx, 6, st.G - 6), y: clampTo(gy, 6, st.G - 6) }; R.need = true; steer(); return R.goal; };
  function clampTo(v, a, b) { return v < a ? a : v > b ? b : v; }
  function passTile(x, y) { for (var r = 0; r <= 3; r++) for (var j = -r; j <= r; j++) for (var i = -r; i <= r; i++) if (passable(x + i, y + j, 0)) return [x + i, y + j]; return null; }
  var ANG = [0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.3, -1.3, 1.8, -1.8, 2.4, -2.4, 3.14];
  function steer() {
    if (!R.goal) return; var st = PW.state(), g = PW.group(), gl = { x: R.goal.x - st.ox, y: R.goal.y - st.oy }, done = 0, hop = MAP >= 90 ? 30 : 20;
    g.forEach(function (u, idx) {
      var vx = gl.x - u.x, vy = gl.y - u.y, L = Math.hypot(vx, vy);
      if (L < 2.5 && gl.x > 2 && gl.y > 2 && gl.x < MAP - 2 && gl.y < MAP - 2) { done++; return; }
      if (!R.need && u.path && u.path.length) return;
      var D = Math.min(L, hop), ux = vx / L, uy = vy / L, off = (idx - (g.length - 1) / 2) * 0.9;
      for (var a = 0; a < ANG.length; a++) {
        var c = Math.cos(ANG[a]), s = Math.sin(ANG[a]), tx = u.x + (ux * c - uy * s) * D - uy * off, ty = u.y + (ux * s + uy * c) * D + ux * off;
        tx = clampTo(tx, 2, MAP - 3); ty = clampTo(ty, 2, MAP - 3);
        var t = passTile(Math.floor(tx), Math.floor(ty)); if (!t) continue;
        var p = findPath(Math.floor(u.x), Math.floor(u.y), t[0], t[1], 0);
        if (p && p.length) { u.order = { type: 'move' }; u.path = p; u.pi = 0; u.dx = t[0] + 0.5; u.dy = t[1] + 0.5; u.nT = 0; return; }
      }
    });
    R.need = false; if (g.length && done === g.length) R.goal = null;
  }
  /* stragglers: a unit that falls far behind the group (blocked at a wall, a failed path) would be left asleep in its chunk at the next shift, so it is called back */
  function regroup() {
    var g = PW.group(); if (g.length < 2) return; var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= g.length; cy /= g.length;
    g.forEach(function (u) {
      if (Math.hypot(u.x - cx, u.y - cy) < 12 || (u.order && u.order.type !== 'idle' && u.order.type !== 'move') || (u.path && u.path.length && R.goal)) return;
      var t = passTile(Math.floor(cx), Math.floor(cy)); if (!t) return; var p = findPath(Math.floor(u.x), Math.floor(u.y), t[0], t[1], 0);
      if (p && p.length) { u.order = { type: 'move' }; u.path = p; u.pi = 0; u.dx = t[0] + 0.5; u.dy = t[1] + 0.5; u.nT = 0; }
    });
  }
  var regT = 0;
  R.tick = function () { var r = PW.tick(); if (R.goal && time >= R.steerT) { R.steerT = time + 0.4; steer(); } if (time >= regT) { regT = time + 2; regroup(); } return r; };
  R.ff = function (steps, dt) { dt = dt || 0.05; for (var i = 0; i < steps; i++) { time += dt; update(dt); R.tick(); } return PW.state().shifts; };
  /* jump the group to a global tile (test hook; the Map's "Go" could use it too): the group is moved first, then the window is re-centred on it, so
     it stays awake; everything else of yours (the Town Center, the buildings) sleeps in its chunk */
  R.teleport = function (gx, gy) {
    var st = PW.state(), CH = st.CH, lim = Math.floor((st.G - MAP) / CH) * CH, g = PW.group(); if (!g.length) return false;
    var nox = clampTo(Math.round((gx - MAP / 2) / CH) * CH, 0, lim), noy = clampTo(Math.round((gy - MAP / 2) / CH) * CH, 0, lim), cx = 0, cy = 0;
    g.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= g.length; cy /= g.length;
    var dx = (gx - st.ox) - cx, dy = (gy - st.oy) - cy;
    g.forEach(function (u) { u.x += dx; u.y += dy; u.lx += dx; u.ly += dy; u.dx += dx; u.dy += dy; u.path = null; u.order = { type: 'idle' }; u.nT = 0; });
    R.goal = null; PW.shiftTo(nox, noy); R.snap(); return true;
  };
  R.snap = function () { var g = PW.group(); if (!g.length) return; var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); var c = w2s(cx / g.length, cy / g.length); camX = c[0]; camY = c[1]; clampCam(); };   // test hook: camera onto the group at once
  R.info = function () {
    var st = PW.state(), g = PW.group(), cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); if (g.length) { cx /= g.length; cy /= g.length; }
    return { win: MAP, G: st.G, ox: st.ox, oy: st.oy, shifts: st.shifts, group: { n: g.length, gx: cx + st.ox, gy: cy + st.oy }, home: R.home, goal: R.goal, units: units.filter(function (u) { return u.team === 0; }).length,
      buildings: buildings.filter(function (b) { return b.team === 0; }).length, scenery: buildings.filter(function (b) { return b.scenery; }).length, resources: resources.length, dormant: PW.dormantCounts(), built: st.nBuilt, pf: R.pf, err: R.err, restored: R.restored, active: R.active };
  };

  /* --------------------------------------------------------- the optional overview map --------------------------------------------------------- */
  function actualRoster() {                  // the real units of the player, live and sleeping in dormant chunks
    var r = {}; units.forEach(function (u) { if (u.team === 0 && !u.dead) r[u.type] = (r[u.type] || 0) + 1; });
    PW.state().dormant.forEach(function (rec) { rec.units.forEach(function (u) { if (u.team === 0 && !u.dead) r[u.type] = (r[u.type] || 0) + 1; }); });
    return r;
  }
  R.openMap = async function () {
    var OW = root.PE_OW; if (!OW || !R.ready || R.mapOpen) return false;
    try { R.save(); } catch (_) {}
    R.mapOpen = true; setPaused(true);
    OW.econ.roamMode(true);
    try { await OW.open(); } catch (e) { R.mapOpen = false; setPaused(false); return false; }
    var E = OW.econ, st = PW.state(), g = R.info().group;
    E.bindGold(function () { return res[0].g; }, function (v) { res[0].g = v; });   // ONE economy: the map's treasury chip is the home stock
    E.setRoster(actualRoster()); R.mapRoster = actualRoster();
    var cx = st.c0x + (g.gx + 0.5) / st.F, cy = st.c0y + (g.gy + 0.5) / st.F, ok = E.warp(cx, cy);
    for (var r = 1; !ok && r < 6; r++) for (var d = 0; d < 8 && !ok; d++) ok = E.warp(cx + Math.cos(d * 0.785) * r, cy + Math.sin(d * 0.785) * r);
    R.mapStart = E.army(); OW.setFollow(true);
    return true;
  };
  function mapClosed() {
    if (!R.mapOpen) return; R.mapOpen = false;
    var OW = root.PE_OW, E = OW.econ, st = PW.state(), a = E.army();
    /* troops hired on the map walk in beside the group */
    var now = E.roster(), had = R.mapRoster || {}, g = R.info().group, lx = g.gx - st.ox, ly = g.gy - st.oy;
    Object.keys(now).forEach(function (t) {
      var extra = (now[t] || 0) - (had[t] || 0);
      for (var i = 0; i < extra; i++) { var s = freeTileAround({ cx: lx, cy: ly, tx: Math.floor(lx), ty: Math.floor(ly), size: 1 }) || [Math.floor(lx), Math.floor(ly)]; try { mkUnit(0, t, s[0] + 0.5, s[1] + 0.5); } catch (_) {} }
    });
    OW.econ.roamMode(false); setPaused(false);
    /* the army marker moved (tap + Send army): the group walks there */
    if (a && R.mapStart && Math.hypot(a.x - R.mapStart.x, a.y - R.mapStart.y) > 1.5) R.go((a.x - st.c0x) * st.F - 0.5, (a.y - st.c0y) * st.F - 0.5);
    R.need = true;
  }
  if (root.PE_OW && root.PE_OW.econ && root.PE_OW.econ.onClose) root.PE_OW.econ.onClose(mapClosed);

  /* ------------------------------------------------------ smooth camera, HUD, place labels ------------------------------------------------------ */
  function follow() {
    if (typeof followMute !== 'undefined' && followMute > 0) return;
    var g = PW.group(); if (!g.length) return; var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= g.length; cy /= g.length;
    var c = w2s(cx, cy); camX += (c[0] - camX) * 0.06; camY += (c[1] - camY) * 0.06; clampCam();
  }
  var hudEl = null, ov = null, ovc = null, DIRS = ['east', 'south-east', 'south', 'south-west', 'west', 'north-west', 'north', 'north-east'];
  function hud() {
    if (hudEl) return;
    var css = doc.createElement('style');
    css.textContent = '#roamHud{position:fixed;left:calc(8px + env(safe-area-inset-left));top:calc(46px + env(safe-area-inset-top));z-index:40;font:12px/1.35 Palatino,Georgia,serif;color:#efe8d6;background:rgba(10,14,9,.8);border:1px solid #c9a253;border-radius:10px;padding:6px 10px;max-width:46vw}' +
      '#roamHud b{display:block;font-size:14px;color:#ecd29a;letter-spacing:.03em}#roamHud span{display:block;color:#d9d1bd;font-size:11px}' +
      '#roamHud button{font:700 12px Palatino,Georgia,serif;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:8px;padding:5px 11px;margin:5px 5px 0 0;cursor:pointer;touch-action:manipulation}#roamOv{position:fixed;inset:0;z-index:4;pointer-events:none}';
    doc.head.appendChild(css);
    hudEl = doc.createElement('div'); hudEl.id = 'roamHud';
    hudEl.innerHTML = '<b id="roamPlace"></b><span id="roamPos"></span><button data-d="map">' + T('Map') + '</button><button data-d="h">' + T('Home') + '</button>' +
      (R.demo ? '<button data-d="w">West</button><button data-d="e">East</button><button data-d="n">North</button><button data-d="s">South</button><div id="roamDbg"></div>' : '');
    doc.body.appendChild(hudEl);
    hudEl.addEventListener('click', function (ev) {
      var d = ev.target.getAttribute && ev.target.getAttribute('data-d'); if (!d) return; ev.stopPropagation();
      var i = R.info(), g = i.group, s = 500;
      if (d === 'map') R.openMap();
      else if (d === 'h') R.go(R.home.x, R.home.y); else R.go(g.gx + (d === 'e' ? s : d === 'w' ? -s : 0), g.gy + (d === 's' ? s : d === 'n' ? -s : 0));
    });
    hudEl.addEventListener('pointerdown', function (ev) { ev.stopPropagation(); });
    ov = doc.createElement('canvas'); ov.id = 'roamOv'; doc.body.appendChild(ov); ovc = ov.getContext('2d');
  }
  function placeText(g) {                       // "Near Reims" / "In Reims" and the way back home ("12 km north-east of home")
    var st = PW.state(), n = PW.siteNear(g.gx, g.gy, 60), name = '';
    if (n) { var c = PW.cityOf(st, n.site), inside = n.d <= Math.max(5, c.ext || 5); name = inside ? T('In {0}', n.site.name) : (n.d <= 34 ? T('Near {0}', n.site.name) : ''); }
    var dx = g.gx - R.home.x, dy = g.gy - R.home.y, d = Math.hypot(dx, dy), pos = '';
    if (d < 4) pos = T('At home');
    else { var a = Math.atan2(dy, dx), k = ((Math.round(a / (Math.PI / 4)) % 8) + 8) % 8; pos = T('{0} km {1} of home', Math.round(d), T(DIRS[k])); }
    return [name || T('Open country'), pos];
  }
  function drawOv() {
    var W = root.innerWidth, Hh = root.innerHeight, d = root.devicePixelRatio || 1;
    if (ov.width !== Math.round(W * d) || ov.height !== Math.round(Hh * d)) { ov.width = Math.round(W * d); ov.height = Math.round(Hh * d); ov.style.width = W + 'px'; ov.style.height = Hh + 'px'; }
    ovc.setTransform(d, 0, 0, d, 0, 0); ovc.clearRect(0, 0, W, Hh);
    var st = PW.state(); ovc.textAlign = 'center';
    st.sites.forEach(function (s) {
      var lx = s.gx - st.ox + 0.5, ly = s.gy - st.oy + 0.5; if (lx < 0 || ly < 0 || lx >= MAP || ly >= MAP) return;
      var p = w2s(lx, ly), sx = cw / 2 + (p[0] - camX) * zoom, sy = ch / 2 + (p[1] - camY) * zoom;
      if (sx < -60 || sy < -60 || sx > W + 60 || sy > Hh + 60) return;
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
    if (time - hudT > 0.25 || hudT > time) {
      hudT = time; var i = R.info(), pt = placeText(i.group);
      doc.getElementById('roamPlace').textContent = pt[0]; doc.getElementById('roamPos').textContent = pt[1];
      if (R.demo) { var st = PW.state(), l = st.log[st.log.length - 1]; doc.getElementById('roamDbg').textContent = 'ROAM window ' + MAP + ' | origin ' + st.ox + ',' + st.oy + ' | shifts ' + st.shifts + (l ? ' (last ' + l.ms.toFixed(1) + ' ms)' : '') + ' | dormant chunks ' + i.dormant.chunks + ' units ' + i.dormant.units + ' bld ' + i.dormant.buildings; }
    }
  }
  R.begin = begin;
  if (DEMO) root.addEventListener('load', function () { setTimeout(function () { begin({}); }, 250); });
})(typeof self !== 'undefined' ? self : this);
