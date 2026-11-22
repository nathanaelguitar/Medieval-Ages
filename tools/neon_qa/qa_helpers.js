/* In-page helpers for tools/neon_qa/run_qa.py. Injected with page.evaluate AFTER the roam world is running. Everything lives on window.__qa and only
   reads the game's own globals (units, mkUnit, DEFS, PE_*). Nothing here edits game code; a missing global makes the helper return a note, never throw. */
(function () {
  'use strict';
  var Q = window.__qa = {};
  var has = function (n) { try { return typeof (0, eval)(n) !== 'undefined'; } catch (_) { return false; } };

  /* ---- discovery: what exists right now ---- */
  Q.discover = function () {
    var out = { civs: [], units: [], buildings: [], devKnown: [], defsOnly: [], hasImp: has('PE_IMP'), hasHre: has('PE_HRE') };
    try { out.civs = Object.keys(CIV).filter(function (k) { return k !== '_all'; }); } catch (_) {}
    try {
      Object.keys(DEFS).forEach(function (t) {
        var d = DEFS[t];
        if (d.research || d.dev) return;
        if (d.spd !== undefined && !d.size) out.units.push({ t: t, name: d.name, dir: (typeof DIR_UNIT !== 'undefined' && DIR_UNIT[t]) || null, ranged: !!d.ranged, mounted: !!d.mounted, siege: !!(d.minRng) });
        else if (d.size) out.buildings.push(t);
      });
    } catch (_) {}
    try { out.devKnown = Object.keys(PE_DEVSPAWN.KNOWN || {}); } catch (_) {}
    try { out.sets = Object.keys(window.POCKET_EMPIRES_SPRITES || {}); } catch (_) {}
    return out;
  };

  /* ---- geometry ---- */
  function S() { return PE_WINDOW.state(); }
  function walkable(lx, ly) {
    var s = S(), gx = Math.floor(lx + s.ox), gy = Math.floor(ly + s.oy), gi = gy * s.G + gx;
    return s.T[gi] < 2 && !(s.FL[gi] & 4) && canPlace(Math.floor(lx), Math.floor(ly), 1);
  }
  function tc0() { return buildings.filter(function (b) { return b.type === 'tc' && b.team === 0 && !b.scenery; })[0]; }
  /* n free ground spots (spacing sp) spiralling out from (cx, cy), never reusing a spot already in `taken` */
  Q.freeSpots = function (cx, cy, n, sp, taken) {
    var out = [], all = taken || [];
    for (var r = 0; r < 26 && out.length < n; r += sp * 0.8) {
      var k = r === 0 ? 1 : Math.max(6, Math.round(6.283 * r / sp));
      for (var a = 0; a < k && out.length < n; a++) {
        var x = cx + Math.cos(a / k * 6.283) * r, y = cy + Math.sin(a / k * 6.283) * r * 0.85;
        if (walkable(x, y) && all.every(function (q) { return Math.hypot(q[0] - x, q[1] - y) > sp * 0.9; })) { out.push([x, y]); all.push([x, y]); }
      }
    }
    return out;
  };
  /* a clear stage a few tiles from the Town Center: returns the centre */
  Q.stage = function (dx, dy) {
    var t = tc0(); if (!t) return null;
    var cands = [[10, 0], [-10, 0], [0, 10], [0, -10], [10, 10], [-10, -10], [12, -6], [-12, 6]];
    for (var i = 0; i < cands.length; i++) {
      var c = [t.cx + cands[i][0] + (dx || 0), t.cy + cands[i][1] + (dy || 0)];
      if (Q.freeSpots(c[0], c[1], 14, 1.5, []).length >= 14) return c;
    }
    return [t.cx + 10, t.cy];
  };
  /* camera onto a set of units (ids), zoom chosen so they all fit; returns the number on screen */
  Q.frame = function (ids, maxZoom) {
    var us = units.filter(function (u) { return ids.indexOf(u.id) >= 0 && !u.dead; });
    if (!us.length) return 0;
    zoom = 1; try { PE_ROAM.snap(); } catch (_) {}
    var pts = us.map(function (u) { return w2s(u.x, u.y); });
    var xs = pts.map(function (q) { return q[0]; }), ys = pts.map(function (q) { return q[1]; });
    var ex = Math.max(1, Math.max.apply(null, xs) - Math.min.apply(null, xs)), ey = Math.max(1, Math.max.apply(null, ys) - Math.min.apply(null, ys));
    zoom = Math.max(0.3, Math.min(maxZoom || 1.4, (cw - 120) / ex, (ch - 150) / ey));
    camX = (Math.max.apply(null, xs) + Math.min.apply(null, xs)) / 2; camY = (Math.max.apply(null, ys) + Math.min.apply(null, ys)) / 2 - 10;
    return us.filter(function (u) { var q = w2s(u.x, u.y), sx = (q[0] - camX) * zoom + cw / 2, sy = (q[1] - camY) * zoom + ch / 2; return sx > 10 && sy > 40 && sx < cw - 10 && sy < ch - 10; }).length;
  };

  /* ---- time ---- */
  Q.step = function (sec, dt) {
    dt = dt || 0.05; var n = Math.max(1, Math.round(sec / dt));
    for (var i = 0; i < n; i++) { time += dt; update(dt); try { PE_ROAM.tick(); } catch (_) {} }
    return time;
  };

  /* ---- ages and research ---- */
  Q.age = function (to) {
    var g = 0; while (AGE[0] < to && g++ < 6) { advanceAge(0); }
    g = 0; while (AGE[1] < to && g++ < 6) { advanceAge(1); }
    return [AGE[0], AGE[1]];
  };
  Q.research = function (ids, team) {
    var done = [], miss = [];
    (ids || []).forEach(function (id) { try { PE_IMP.done({ team: team }, { type: 'r_' + id }); done.push(id); } catch (e) { miss.push(id); } });
    return { done: done, miss: miss };
  };

  /* ---- spawning ---- */
  /* the Genoese Crossbowman's manifest is loaded lazily by the game (imperial.js loadGcb, when Italy has a Castle): a dev spawn of him alone would draw the vector figure.
     Ask unitOk the way the game does (as Italy in the Castle Age) and wait for the set to be wired. */
  Q.preload = function () {
    return new Promise(function (res) {
      try { var a0 = AGE[0], c0 = TEAM_CIV[0]; AGE[0] = Math.max(a0, 3); TEAM_CIV[0] = 'ita'; try { PE_IMP.unitOk(0, 'gcb'); } finally { AGE[0] = a0; TEAM_CIV[0] = c0; } } catch (e) {}
      var n = 0; (function w() { if ((window.DIR_UNIT || DIR_UNIT).gcb || n++ > 50) return res(!!DIR_UNIT.gcb); setTimeout(w, 100); })();
    });
  };
  Q.ids = [];
  Q.clear = function () {
    units.forEach(function (u) { if (Q.ids.indexOf(u.id) >= 0 || u._dev) { u.hp = 0; u.dead = true; } });
    Q.ids = []; try { selection = []; refreshPanel(true); Q.step(1.5); } catch (_) {}
  };
  /* arg {types: [..], teams: [0,1], immortal: bool, n: per type, cx, cy}: rows of the types, team 0 on one side, team 1 facing */
  Q.spawn = function (arg) {
    var made = [], miss = [], n = arg.n || 1, st = (arg.cx !== undefined) ? [arg.cx, arg.cy] : Q.stage();
    var taken = [];
    (arg.teams || [0, 1]).forEach(function (team, ti) {
      var spots = Q.freeSpots(st[0] + (ti ? 5.5 : -5.5), st[1], arg.types.length * n, 1.5, taken);
      var i = 0;
      arg.types.forEach(function (t) {
        if (!DEFS[t]) { if (miss.indexOf(t) < 0) miss.push(t); return; }
        for (var k = 0; k < n; k++) {
          var q = spots[i++]; if (!q) break;
          var u = mkUnit(team, t, q[0], q[1]); u._keep = true; u._qa = true;
          if (arg.immortal) { u.hp = u.maxhp = 1e6; }
          u.order = { type: 'idle' }; u.face = ti ? -1 : 1; made.push(u.id);
        }
      });
    });
    Q.ids = Q.ids.concat(made);
    return { ids: made, missing: miss };
  };
  /* two armies facing each other for a fight: a = {type, n, team 0}, b = {type, n, team 1}; gap tiles apart */
  Q.army = function (a, b, gap) {
    var st = Q.stage(), made = [], miss = [], taken = [];
    var sides = [[a, 0, -gap / 2], [b, 1, gap / 2]];
    sides.forEach(function (sd) {
      var spec = sd[0], team = sd[1];
      if (!DEFS[spec.type]) { miss.push(spec.type); return; }
      var spots = Q.freeSpots(st[0] + sd[2], st[1], spec.n, 1.4, taken);
      spots.forEach(function (q) { var u = mkUnit(team, spec.type, q[0], q[1]); u._keep = true; u._qa = true; u.face = team ? -1 : 1; made.push(u.id); });
    });
    Q.ids = Q.ids.concat(made);
    return { ids: made, missing: miss, stage: st };
  };
  /* a hostile building for siege tests; returns its id or null */
  Q.foeBuilding = function (type, dx) {
    if (!DEFS[type]) return null;
    var st = Q.stage(), sz = DEFS[type].size || 2;
    for (var r = 0; r < 12; r++) for (var a = 0; a < 12; a++) {
      var tx = Math.floor(st[0] + dx + Math.cos(a / 12 * 6.283) * r), ty = Math.floor(st[1] + Math.sin(a / 12 * 6.283) * r);
      try { if (canPlace(tx, ty, sz)) { var b = mkBuilding(1, type, tx, ty, true); b._qa = true; Q.bld = (Q.bld || []).concat([b.id]); return { id: b.id, x: b.cx, y: b.cy }; } } catch (_) {}
    }
    return null;
  };
  Q.fightState = function () {
    var us = units.filter(function (u) { return u._qa; });
    var s = { n0: 0, n1: 0, dead0: 0, dead1: 0, hp0: 0, hp1: 0, idleNear: 0, anims: {} };
    us.forEach(function (u) {
      var k = u.team ? 1 : 0;
      if (u.dead || u.hp <= 0) { s['dead' + k]++; return; }
      s['n' + k]++; s['hp' + k] += Math.max(0, u.hp);
      if (u.order && u.order.type === 'idle' && !u.moving) {
        var near = us.some(function (v) { return v.team !== u.team && !v.dead && v.hp > 0 && Math.hypot(v.x - u.x, v.y - u.y) < (DEFS[u.type].rng || 1) + 1; });
        if (near) s.idleNear++;
      }
    });
    s.bld = (Q.bld || []).map(function (id) { var b = buildings.filter(function (x) { return x.id === id; })[0]; return b ? Math.round(b.hp) : 0; });
    s.time = Math.round(time * 10) / 10;
    return s;
  };

  /* ---- sprite probe: which spawned units are not on a baked frame (the vector figure) ---- */
  Q.probe = function (ids) {
    var f0 = window.__figFallback | 0, l0 = window.__figLoading | 0, t0 = window.__teamFallback | 0;
    try { render(); render(); } catch (e) { return { err: String(e) }; }
    var us = units.filter(function (u) { return ids.indexOf(u.id) >= 0; });
    var noart = [], nodir = [];
    try {
      us.forEach(function (u) {
        var ok = typeof setKnown === 'function' && typeof dirSet === 'function' && typeof rideSet === 'function' ? setKnown(dirSet(rideSet(u))) : null;
        if (ok === false) noart.push(u.type + '/' + u.team);
        else if (ok && !u._dir) nodir.push(u.type + '/' + u.team);
      });
    } catch (e) { return { err: String(e) }; }
    return { fb: (window.__figFallback | 0) - f0, ld: (window.__figLoading | 0) - l0, tfb: (window.__teamFallback | 0) - t0, retries: window.__imgRetries | 0, noart: noart, nodir: nodir, n: us.length };
  };
  Q.counters = function () {
    return { figFallback: window.__figFallback | 0, figLoading: window.__figLoading | 0, imgRetries: window.__imgRetries | 0, teamFallback: window.__teamFallback | 0 };
  };

  /* ---- generic HUD audit: things drawn partly off screen, text cut off ---- */
  Q.uiAudit = function () {
    var vw = window.innerWidth, vh = window.innerHeight, out = [];
    var els = document.querySelectorAll('body *');
    for (var i = 0; i < els.length && out.length < 40; i++) {
      var e = els[i], cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0 || e.tagName === 'CANVAS' || e.tagName === 'SCRIPT') continue;
      var r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4) continue;
      var id = (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
      var fixed = cs.position === 'fixed' || cs.position === 'absolute';
      if (fixed && (r.right > vw + 2 || r.left < -2 || r.bottom > vh + 2 || r.top < -2) && (e.textContent || '').trim()) out.push({ kind: 'offscreen', el: e.tagName.toLowerCase() + id, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)], text: (e.textContent || '').trim().slice(0, 40) });
      else if ((cs.overflow === 'hidden' || cs.textOverflow === 'ellipsis') && e.scrollWidth > e.clientWidth + 2 && (e.textContent || '').trim() && e.children.length === 0) out.push({ kind: 'cutoff', el: e.tagName.toLowerCase() + id, text: (e.textContent || '').trim().slice(0, 40), w: [e.clientWidth, e.scrollWidth] });
    }
    return { vw: vw, vh: vh, issues: out };
  };

  /* ---- world state summary for save/reload checks ---- */
  Q.summary = function () {
    var ct = {}; units.forEach(function (u) { if (u.team === 0 && !u.dead && !u.scenery) ct[u.type] = (ct[u.type] || 0) + 1; });
    var bt = {}; buildings.forEach(function (b) { if (b.team === 0 && !b.scenery) bt[b.type] = (bt[b.type] || 0) + 1; });
    var im = []; try { im = PE_IMP.exportState(); } catch (_) {}
    return { civ: myCiv, age: AGE[0], res: Object.assign({}, res[0]), units: ct, buildings: bt, imp: im.slice().sort(), t: Math.round(time) };
  };

  /* ---- frame rate: rAF for `ms` real milliseconds ---- */
  Q.fps = function (ms) {
    return new Promise(function (ok) {
      var n = 0, t0 = performance.now(), worst = 0, last = t0;
      (function f(t) { n++; worst = Math.max(worst, t - last); last = t; if (t - t0 < ms) requestAnimationFrame(f); else ok({ fps: Math.round(n / ((t - t0) / 1000) * 10) / 10, worstMs: Math.round(worst), frames: n }); })(t0);
    });
  };
  return true;
})();
