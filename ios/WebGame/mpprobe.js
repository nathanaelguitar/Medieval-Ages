/* Medieval Ages: multiplayer determinism / performance PROBE (docs/MULTIPLAYER_REALTIME_ARCH.md, tools/mp/ios_probe.sh).
 * Hidden diagnostic: runs ONLY when the page is opened with #mpprobe (or the native DEBUG launch argument -mpprobe sets window.OE_MPPROBE);
 * index.html's loader and the first line below both check, a normal launch never loads or runs it (tests/test_mp_probe_flag.py).
 * It runs by itself, no taps: (a) Math.* tables for the engine and for the mp-core wasm replacements (checksum + first raw bit patterns),
 * (b) wasm size / load / feature support, (c) the scripted skirmish battle (same seed, same command log, fixed 50 ms step) at 100/300/600 units with
 * state hashes every 20 ticks and sim step timings, in both modes (native Math, and mp-core Math); then stops. Output: one line per message to
 * webkit.messageHandlers.oelog ("MPPROBE <json>"), the whole report to webkit.messageHandlers.oefile (Documents/mpprobe.json, native DEBUG), and last
 * a single line "MPPROBE_DONE <json>". It never touches saved games or telemetry (autosave and PE_NOTEL are stubbed for the run). */
(function (root) {
  'use strict';
  var q = (root.location.search || '') + (root.location.hash || ''), L = root.location.href;
  var on = root.OE_MPPROBE === true || (/[?&#]mpprobe\b/.test(q) && /^(file:|http:\/\/localhost|http:\/\/127\.0\.0\.1)/.test(L));   /* the hash only works from a file or localhost, never on the public site */
  var QUICK = /[?&#]quick\b/.test(q);
  if (!on || root.PE_MPPROBE) return;
  var P = root.PE_MPPROBE = { version: 1, report: { v: 1, lines: 0 }, done: false };
  var T0 = Date.now();
  function emit(kind, obj) {
    var s = JSON.stringify({ k: kind, t: Date.now() - T0, d: obj }); P.report.lines++;
    try { root.webkit.messageHandlers.oelog.postMessage('MPPROBE ' + s); } catch (_) {}
    try { console.log('MPPROBE ' + s); } catch (_) {}
    (P.log = P.log || []).push(s);
  }
  /* never reach the production Workers or the owner's saved games */
  (function () { var f = root.PE_NOTEL; var g = function () { return true; }; if (f) { for (var k in f) g[k] = f[k]; g.url = function () { return ''; }; } root.PE_NOTEL = g; })();
  /* seeded Math.random while the world is built at load and while a run steps; the engine's own otherwise (same as tests/mp/mp_harness.py) */
  function mulberry(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; var t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  var gen = mulberry(12345), real = Math.random.bind(Math); root.__sim = true;
  Math.random = function () { return root.__sim ? gen() : real(); };
  root.addEventListener('DOMContentLoaded', function () { root.__sim = false; });

  /* ---------------- (a) Math tables ---------------- */
  var dv = new DataView(new ArrayBuffer(8));
  function bits(x) { dv.setFloat64(0, x); return (dv.getUint32(0) >>> 0).toString(16).padStart(8, '0') + (dv.getUint32(4) >>> 0).toString(16).padStart(8, '0'); }
  function mathTables() {
    var N = QUICK ? 20000 : 200000, r = mulberry(99), xs = new Float64Array(N), ys = new Float64Array(N), i, X = PE_MP.X;
    for (i = 0; i < N; i++) { xs[i] = (r() - 0.5) * 100; ys[i] = (r() - 0.5) * 100; }
    var F = {
      sqrt: function (x) { return Math.sqrt(Math.abs(x)); }, hypot: function (x, y) { return Math.hypot(x, y); }, sin: function (x) { return Math.sin(x); }, cos: function (x) { return Math.cos(x); },
      atan2: function (x, y) { return Math.atan2(y, x); }, pow: function (x, y) { return Math.pow(Math.abs(x) + 0.01, y / 20); }, exp: function (x) { return Math.exp(x / 10); }, log: function (x) { return Math.log(Math.abs(x) + 0.01); },
      mp_hypot: function (x, y) { return Math.sqrt(x * x + y * y); }, mp_sin: X.mp_sin, mp_cos: X.mp_cos, mp_atan2: function (x, y) { return X.mp_atan2(y, x); },
      mp_pow: function (x, y) { return X.mp_pow(Math.abs(x) + 0.01, y / 20); }, mp_exp: function (x) { return X.mp_exp(x / 10); }, mp_log: function (x) { return X.mp_log(Math.abs(x) + 0.01); }
    }, out = {}, k;
    for (k in F) {
      var h = 2166136261, first = [], f = F[k], j, v, hi, lo;
      for (j = 0; j < N; j++) { v = f(xs[j], ys[j]); dv.setFloat64(0, v); hi = dv.getUint32(0); lo = dv.getUint32(4); h = Math.imul(h ^ hi, 16777619); h = Math.imul(h ^ lo, 16777619); if (j < 24) first.push(bits(v)); }
      out[k] = { sum: (h >>> 0).toString(16), first: first };
    }
    return out;
  }

  /* ---------------- (c) the scripted battle (same as tests/mp/mp_harness.py) ---------------- */
  var STEP = 0.05, MPMODE = false, LV0 = null;
  function mix(h, v) { return Math.imul(h ^ v, 16777619) >>> 0; }
  function hashAll(exact) {
    var h = 2166136261 >>> 0, i, f = exact ? function (x) { dv.setFloat64(0, x); h = mix(h, dv.getInt32(0)); h = mix(h, dv.getInt32(4)); } : function (x) { h = mix(h, Math.round(x * 256) | 0); };
    function s(str) { for (var q = 0; q < str.length; q++) h = mix(h, str.charCodeAt(q)); }
    for (i = 0; i < units.length; i++) { var u = units[i]; h = mix(h, u.id); h = mix(h, u.team); s(u.type); f(u.x); f(u.y); f(u.hp); f(u.cd); s(u.order.type); h = mix(h, u.dead ? 1 : 0); f(u.carry || 0); h = mix(h, u.garrisoned ? 1 : 0); }
    h = mix(h, 0xB1D);
    for (i = 0; i < buildings.length; i++) { var b = buildings[i]; h = mix(h, b.id); h = mix(h, b.team); s(b.type); f(b.hp); f(b.progress || 0); h = mix(h, b.done ? 1 : 0); h = mix(h, b.queue.length); if (b.queue[0]) f(b.queue[0].t); f(b.cd || 0); }
    h = mix(h, 0x4E5);
    for (i = 0; i < resources.length; i++) { f(resources[i].amt || 0); h = mix(h, resources[i].dead ? 1 : 0); }
    for (var t = 0; t < 2; t++) { f(res[t].w); f(res[t].f); f(res[t].g); f(res[t].s); h = mix(h, popCap[t]); h = mix(h, AGE[t]); }
    f(time); h = mix(h, uid); h = mix(h, arrows.length); for (i = 0; i < arrows.length; i++) { f(arrows[i].x); f(arrows[i].y); f(arrows[i].dmg || 0); }
    return h >>> 0;
  }
  function spawn(N) {
    var types = ['swords', 'archer', 'pike', 'swords', 'archer', 'knight'], per = Math.floor(N / 2), team, i;
    for (team = 0; team < 2; team++) {
      var bx = team ? 34 : 20, by = team ? 20 : 34;
      for (i = 0; i < per; i++) {
        var col = i % 12, row = Math.floor(i / 12), x = bx + (col - 6) * 0.8 + (team ? 0 : 0.4), y = by + row * 0.8 * (team ? 1 : -1), type = (i % 7 === 0) ? 'vill' : types[i % types.length];
        mkUnit(team, type, x, y);
      }
    }
    popCap[0] = popCap[1] = 1000;
  }
  function mine(t) { return units.filter(function (u) { return u.team === t && !u.dead && u.type !== 'vill'; }); }
  function cmds(tick) {
    var t, u, foe, tc, ms, v, bb, i;
    if (tick === 1) {
      for (t = 0; t < 2; t++) { foe = buildings.find(function (b) { return b.team === 1 - t && b.type === 'tc'; }); mine(t).forEach(function (u) { u.order = { type: 'amove', x: foe.cx, y: foe.cy, tgt: null }; u.path = null; u.nT = 0; setPath(u, foe.cx, foe.cy); }); }
      units.filter(function (u) { return u.type === 'vill' && !u.dead; }).forEach(function (u) { var tc = buildings.find(function (b) { return b.team === u.team && b.type === 'tc'; }); var r = findResByKind(['tree', 'berry'], tc.cx, tc.cy, 20); if (r) setGather(u, r); });
    }
    if (tick === 120) { ms = mine(0).slice(0, Math.floor(mine(0).length / 3)); orderMove(ms, 14, 38); }
    if (tick === 200) { tc = buildings.find(function (b) { return b.team === 0 && b.type === 'tc'; }); res[0].f += 500; res[0].w += 500; for (i = 0; i < 3; i++) tryQueue(tc, 'vill'); }
    if (tick === 260) { tc = buildings.find(function (b) { return b.team === 0 && b.type === 'tc'; }); v = units.find(function (u) { return u.team === 0 && u.type === 'vill' && !u.dead; }); if (v) { res[0].w += 300; bb = mkBuilding(0, 'house', tc.tx + 4, tc.ty - 5, false, DEFS.house.cost); assignBuild(v, bb); } }
    if (tick === 330) { mine(0).forEach(function (u) { u.order = { type: 'amove', x: 40, y: 14, tgt: null }; u.path = null; u.nT = 0; setPath(u, 40, 14); }); }
  }
  function step(tick) {
    if (MPMODE) { PE_MP.sim(function () { cmds(tick); time += STEP; update(STEP); }); return; }
    root.__sim = true; try { cmds(tick); time += STEP; update(STEP); } finally { root.__sim = false; }
  }
  function pct(a, p) { a = a.slice().sort(function (x, y) { return x - y; }); return a.length ? a[Math.min(a.length - 1, Math.floor(a.length * p))] : null; }
  function battle(N, ticks, mp, snap0, seed) {
    LV = LV0; var r = PE_SAVE.hydrate(snap0, { paused: true }); if (!r.ok) throw new Error('hydrate ' + r.reason);
    paused = true; advanceAge(0); advanceAge(1); res[0] = { w: 300, f: 300, g: 300, s: 300 }; res[1] = { w: 300, f: 300, g: 300, s: 300 };
    root.__sim = true; gen = mulberry(seed); try { spawn(N); } finally { root.__sim = false; }
    MPMODE = !!mp;
    if (mp) { PE_MP.X.mp_rng_seed(seed >>> 0, 0); LV = Object.assign({}, LV, { gather: 1, econ: 0 }); }
    var recs = [], ms = [], batch = [], t, t0, t1, b0 = performance.now();
    var start = [hashAll(false), hashAll(true), units.length];
    for (t = 0; t < ticks; t++) {
      t0 = performance.now(); step(t); t1 = performance.now(); ms.push(t1 - t0);
      if ((t + 1) % 20 === 0) { recs.push([t + 1, hashAll(false), hashAll(true), mp ? PE_MP.X.mp_rng_calls() : 0, units.length]); batch.push((t1 - b0) / 20); b0 = performance.now(); }
    }
    var tot = 0; ms.forEach(function (v) { tot += v; });
    return { N: N, mp: !!mp, ticks: ticks, start: start, mean: tot / ms.length, p50: pct(ms, 0.5), p95: pct(ms, 0.95), p99: pct(ms, 0.99), max: Math.max.apply(null, ms),
      batchMean: { p50: pct(batch, 0.5), p95: pct(batch, 0.95) }, hz: { frames_per_sec_possible: Math.round(1000 / (tot / ms.length)) }, final: { units: units.length, t: time }, hashes: recs };
  }

  /* ---------------- run ---------------- */
  function feature(bytes) { try { return WebAssembly.validate(new Uint8Array(bytes)); } catch (_) { return false; } }
  function env() {
    var e = { ua: navigator.userAgent, platform: navigator.platform, cores: navigator.hardwareConcurrency || null, mem: navigator.deviceMemory || null, dpr: root.devicePixelRatio, native: !!(root.OE_NATIVE_INTRO), hasWasm: typeof WebAssembly === 'object',
      sab: typeof SharedArrayBuffer === 'function', compression: typeof CompressionStream === 'function', crossOriginIsolated: !!root.crossOriginIsolated };
    if (e.hasWasm) {   // tiny probes: SIMD v128.const, bulk memory (memory.fill), sign-ext, mutable globals via the validator
      e.simd = feature([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 22, 1, 20, 0, 253, 12, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 11]);
      e.bulkMemory = feature([0, 97, 115, 109, 1, 0, 0, 0, 1, 4, 1, 96, 0, 0, 3, 2, 1, 0, 5, 3, 1, 0, 1, 10, 14, 1, 12, 0, 65, 0, 65, 0, 65, 0, 252, 11, 0, 11]);
      e.signExt = feature([0, 97, 115, 109, 1, 0, 0, 0, 1, 6, 1, 96, 1, 127, 1, 127, 3, 2, 1, 0, 10, 8, 1, 6, 0, 32, 0, 192, 11]);
    }
    var t = performance.now(), s = 0, i; for (i = 0; i < 3e6; i++) s += Math.sqrt(i); e.loop3M_ms = +(performance.now() - t).toFixed(2);   /* a crude speed/JIT indicator (a no-JIT interpreter is 10-50x slower) */
    e.perfResolution_ms = (function () { var a = performance.now(), b = a, n = 0; while (b === a && n < 1e6) { b = performance.now(); n++; } return +(b - a).toFixed(4); })();
    return e;
  }
  function run() {
    if (P.started) return; P.started = true;
    var wd = setTimeout(function () { finish('timeout'); }, 9 * 60 * 1000);
    function finish(err) { if (P.done) return; P.done = true; clearTimeout(wd); try { paused = true; } catch (_) {} P.report.error = err || null; P.report.totalMs = Date.now() - T0;
      var sum = { v: 1, error: err || null, ua: P.report.env && P.report.env.ua, math: {}, battles: [], wasm: P.report.wasm, totalMs: P.report.totalMs };
      var m = P.report.math || {}; Object.keys(m).forEach(function (k) { sum.math[k] = m[k].sum; });
      (P.report.battles || []).forEach(function (b) { sum.battles.push({ N: b.N, mp: b.mp, mean: +b.mean.toFixed(3), p50: b.p50, p95: b.p95, last: b.hashes.length ? b.hashes[b.hashes.length - 1].slice(1, 3) : null }); });
      try { root.webkit.messageHandlers.oefile.postMessage(JSON.stringify(P.report)); } catch (_) {}
      P.summary = sum; emit('full', P.report); try { root.webkit.messageHandlers.oelog.postMessage('MPPROBE_DONE ' + JSON.stringify(sum)); } catch (_) {} console.log('MPPROBE_DONE ' + JSON.stringify(sum)); }
    try {
      /* the probe never writes the owner's saves */
      try { root.autosaveNow = function () {}; if (root.PE_SAVE) root.PE_SAVE.autosave = function () { return { ok: false, reason: 'probe' }; }; } catch (_) {}
      P.report.env = env(); emit('env', P.report.env);
      var t0 = performance.now();
      PE_MP.load().then(function () {
        P.report.wasm = { bytes: PE_MP.info.bytes, loadMs: +(performance.now() - t0).toFixed(2), memoryBytes: PE_MP.X.memory.buffer.byteLength }; emit('wasm', P.report.wasm);
        P.report.math = mathTables(); emit('math', P.report.math);
        try { setCivs('spa', 'fra'); } catch (_) {}
        document.getElementById('startBtn').click(); paused = true;
        var tw = Date.now(); (function wait() {
          if (typeof started !== 'undefined' && started) return go();
          if (Date.now() - tw > 120000) return finish('start timeout');
          setTimeout(wait, 100);
        })();
      }).catch(function (e) { finish('wasm: ' + (e && e.message || e)); });
    } catch (e) { finish('probe: ' + (e && e.message || e)); }
    function go() {
      try {
        paused = true; LV0 = LV; var snap0 = PE_SAVE.serialize(); if (!snap0) throw new Error('serialize: ' + PE_SAVE.lastReason);
        P.report.snapshotBytes = JSON.stringify(snap0).length; P.report.battles = [];
        var plan = QUICK ? [[100, 60, true], [100, 60, false]] : [[100, 400, true], [300, 400, true], [600, 300, true], [100, 400, false], [300, 400, false], [600, 300, false]], i = 0;
        (function next() {
          if (i >= plan.length) return finish(null);
          var p = plan[i++], b; try { b = battle(p[0], p[1], p[2], snap0, 7); } catch (e) { return finish('battle: ' + (e && e.message || e)); }
          P.report.battles.push(b); emit('battle', b); setTimeout(next, 50);
        })();
      } catch (e) { finish('probe: ' + (e && e.message || e)); }
    }
  }
  P.run = run;
  if (root.document.readyState === 'complete') setTimeout(run, 1500); else root.addEventListener('load', function () { setTimeout(run, 1500); });
})(window);
