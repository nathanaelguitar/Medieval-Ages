/* Medieval Ages: #roam demo for the sliding-window spike (docs/ENGINE_WINDOW_SPIKE.md). Inert unless the hash starts with #roam.
 * Not wired to any menu. Starts a skirmish-like Feudal Age game (Town Center + 3 villagers, standard stock, nothing else) on the global
 * map next to a real settlement site, and lets the player walk the group across the world: PE_WINDOW slides the engine's window.
 *   #roam                      window 56, global map 1024, compression 4 tiles per world cell, start en-leicester
 *   #roam&win=96&g=2048&f=6&start=fr-reims&margin=8
 * Hooks for tests: PE_ROAM.go(gx,gy) walk the group to a global tile, PE_ROAM.ff(steps) fast-forward the simulation, PE_ROAM.info().
 */
(function (root) {
  'use strict';
  if (!/^#roam/.test(root.location.hash)) return;
  var PW = root.PE_WINDOW, doc = root.document, R = { ready: false, goal: null, home: null, pf: { n: 0, ms: 0, nulls: 0, max: 0 }, steerT: 0, need: false, err: null };
  root.PE_ROAM = R;
  function num(k, d) { var v = parseFloat(PW.hp(k, d)); return isFinite(v) ? v : d; }
  function loadScript(src) { return new Promise(function (ok, bad) { var s = doc.createElement('script'); s.src = src; s.onload = ok; s.onerror = function () { bad(new Error('load ' + src)); }; doc.head.appendChild(s); }); }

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

  function wrapPathfinding() {
    var orig = findPath;
    findPath = function (a, b, c, d, e) { var t0 = performance.now(), r = orig(a, b, c, d, e), ms = performance.now() - t0, p = R.pf; p.n++; p.ms += ms; if (ms > p.max) p.max = ms; if (r === null) p.nulls++; return r; };   // eslint-disable-line no-global-assign
  }

  async function start() {
    try {
      if (!root.MAWorld) await loadScript('world_decode.js');
      if (!root.MA_WORLD) await loadScript('world_inline.js');
      var world = await root.MAWorld.fromInline(root.MA_WORLD);
      var id = PW.hp('start', 'en-leicester'), node = world.nodes.filter(function (n) { return n.id === id; })[0] || world.nodes[0];
      var G = num('g', 1024), F = num('f', 4), CH = MAP / 2;
      var gcx = node.x + 0.5, gcy = node.y + 0.5;
      var ox = Math.floor((G / 2 - MAP / 2) / CH) * CH, oy = ox;                       // the start site is at the centre of the global map
      PW.open(world, { G: G, F: F, win: MAP, cx: gcx, cy: gcy, ox: ox, oy: oy, margin: num('margin', 8) });
      var st = PW.state(); st.onShift = function () { R.need = true; };
      var site = st.sites.filter(function (s) { return s.id === node.id; })[0];
      setCivs('eng', 'fra');
      var spot = findSpot(3, 3, [site.gx - ox, site.gy - oy]); if (!spot) throw new Error('no ground for a Town Center');
      var tc = mkBuilding(0, 'tc', spot[0], spot[1], true);
      for (var i = 0; i < 3; i++) { var s = freeTileAround(tc); mkUnit(0, 'vill', s[0] + 0.5, s[1] + 0.5); }
      ptc = tc; etc = null; recalcPop();
      res[0] = { w: 350, f: 600, g: 250, s: 100 }; level = 1; LV = LEVELS[0]; AGE[0] = 2; AGE[1] = 2; ai.t = 0; ai.next = time + 1e9; delete ai.siegeOn;
      R.home = { x: tc.cx + ox, y: tc.cy + oy }; R.site = site; R.node = node;
      if (root.PE_VILLAGE) { var o = PE_VILLAGE.noSave; PE_VILLAGE.noSave = function () { return true; }; R._noSave = o; }   // a roam never overwrites the Continue slot
      started = true; over = false;
      ['startOv', 'introOv', 'endOv'].forEach(function (x) { var e = doc.getElementById(x); if (e) e.style.display = 'none'; });
      selection = units.filter(function (u) { return u.team === 0; });
      var c = w2s(tc.cx, tc.cy); camX = c[0]; camY = c[1]; clampCam();
      setPaused(false); try { refreshPanel(true); } catch (e) {}
      try { PELoad.warm(); PELoad.gate('Roam', function () {}); } catch (e) {}
      wrapPathfinding(); hud(); R.ready = true; loop();
    } catch (e) { R.err = String(e && e.stack || e); }
  }

  /* ---- walking: the group has a GLOBAL goal; every unit steers by short hops inside the window (findPath is a 4000-step A*) ---- */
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
  R.tick = function () { var r = PW.tick(); if (R.goal && time >= R.steerT) { R.steerT = time + 0.4; steer(); } return r; };
  R.ff = function (steps, dt) { dt = dt || 0.05; for (var i = 0; i < steps; i++) { time += dt; update(dt); R.tick(); } return PW.state().shifts; };
  R.snap = function () { var g = PW.group(); if (!g.length) return; var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); var c = w2s(cx / g.length, cy / g.length); camX = c[0]; camY = c[1]; clampCam(); };   // test hook: camera onto the group at once
  R.info = function () {
    var st = PW.state(), g = PW.group(), cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); if (g.length) { cx /= g.length; cy /= g.length; }
    return { win: MAP, G: st.G, ox: st.ox, oy: st.oy, shifts: st.shifts, group: { n: g.length, gx: cx + st.ox, gy: cy + st.oy }, home: R.home, goal: R.goal, units: units.filter(function (u) { return u.team === 0; }).length,
      buildings: buildings.filter(function (b) { return b.team === 0; }).length, resources: resources.length, dormant: PW.dormantCounts(), built: st.nBuilt, pf: R.pf, err: R.err };
  };

  /* ---- smooth camera, HUD, site markers ---- */
  function follow() {
    if (typeof followMute !== 'undefined' && followMute > 0) return;
    var g = PW.group(); if (!g.length) return; var cx = 0, cy = 0; g.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= g.length; cy /= g.length;
    var c = w2s(cx, cy); camX += (c[0] - camX) * 0.06; camY += (c[1] - camY) * 0.06; clampCam();
  }
  var hudEl = null, ov = null, ovc = null;
  function hud() {
    var css = doc.createElement('style');
    css.textContent = '#roamHud{position:fixed;left:8px;bottom:8px;z-index:40;font:11px/1.35 ui-monospace,Menlo,monospace;color:#e8dcc0;background:rgba(10,14,9,.78);border:1px solid #c9a253;border-radius:8px;padding:6px 9px;max-width:60vw}' +
      '#roamHud button{font:700 11px ui-monospace,Menlo,monospace;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:6px;padding:3px 7px;margin:3px 3px 0 0;cursor:pointer}#roamOv{position:fixed;inset:0;z-index:4;pointer-events:none}';
    doc.head.appendChild(css);
    hudEl = doc.createElement('div'); hudEl.id = 'roamHud'; hudEl.innerHTML = '<div id="roamTxt"></div><button data-d="w">West</button><button data-d="e">East</button><button data-d="n">North</button><button data-d="s">South</button><button data-d="h">Town Center</button>';
    doc.body.appendChild(hudEl);
    hudEl.addEventListener('click', function (ev) {
      var d = ev.target.getAttribute && ev.target.getAttribute('data-d'); if (!d) return; ev.stopPropagation();
      var i = R.info(), g = i.group, s = 500;
      if (d === 'h') R.go(R.home.x, R.home.y); else R.go(g.gx + (d === 'e' ? s : d === 'w' ? -s : 0), g.gy + (d === 's' ? s : d === 'n' ? -s : 0));
    });
    hudEl.addEventListener('pointerdown', function (ev) { ev.stopPropagation(); });
    ov = doc.createElement('canvas'); ov.id = 'roamOv'; doc.body.appendChild(ov); ovc = ov.getContext('2d');
  }
  function drawOv() {
    var W = root.innerWidth, Hh = root.innerHeight, d = root.devicePixelRatio || 1;
    if (ov.width !== Math.round(W * d) || ov.height !== Math.round(Hh * d)) { ov.width = Math.round(W * d); ov.height = Math.round(Hh * d); ov.style.width = W + 'px'; ov.style.height = Hh + 'px'; }
    ovc.setTransform(d, 0, 0, d, 0, 0); ovc.clearRect(0, 0, W, Hh);
    var st = PW.state(); ovc.font = '700 12px Palatino,Georgia,serif'; ovc.textAlign = 'center';
    st.sites.forEach(function (s) {
      var lx = s.gx - st.ox + 0.5, ly = s.gy - st.oy + 0.5; if (lx < 0 || ly < 0 || lx >= MAP || ly >= MAP) return;
      var p = w2s(lx, ly), sx = cw / 2 + (p[0] - camX) * zoom, sy = ch / 2 + (p[1] - camY) * zoom;
      if (sx < -40 || sy < -40 || sx > W + 40 || sy > Hh + 40) return;
      ovc.strokeStyle = '#ecd29a'; ovc.lineWidth = 2; ovc.beginPath(); ovc.moveTo(sx, sy); ovc.lineTo(sx, sy - 22); ovc.stroke();
      ovc.fillStyle = '#b3261e'; ovc.beginPath(); ovc.moveTo(sx, sy - 22); ovc.lineTo(sx + 13, sy - 17); ovc.lineTo(sx, sy - 12); ovc.fill();
      ovc.fillStyle = '#fff3d0'; ovc.strokeStyle = 'rgba(0,0,0,.7)'; ovc.lineWidth = 3; ovc.strokeText(s.name, sx, sy - 27); ovc.fillText(s.name, sx, sy - 27);
    });
  }
  var hudT = 0;
  function loop() {
    root.requestAnimationFrame(loop);
    if (!started) return; R.tick(); follow(); drawOv();
    if (time - hudT > 0.25 || hudT > time) {
      hudT = time; var st = PW.state(), l = st.log[st.log.length - 1], i = R.info(), n = PW.siteNear(i.group.gx, i.group.gy, 1e9);
      doc.getElementById('roamTxt').textContent = 'ROAM window ' + MAP + ' | origin ' + st.ox + ',' + st.oy + ' | shifts ' + st.shifts + (l ? ' (last ' + l.ms.toFixed(1) + ' ms)' : '') + ' | dormant chunks ' + i.dormant.chunks + ' units ' + i.dormant.units + ' bld ' + i.dormant.buildings + (n ? ' | nearest site ' + n.site.name + ' ' + Math.round(n.d) + ' tiles' : '');
    }
  }
  root.addEventListener('load', function () { setTimeout(start, 250); });
})(typeof self !== 'undefined' ? self : this);
