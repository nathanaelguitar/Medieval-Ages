/* Medieval Ages: multiplayer metrics collector (PE_MPSTAT). LOCAL ONLY while a match runs: nothing is sent until the match ends, then ONE small event `mp_match_end`
 * goes through the existing PET telemetry (anonymous: no room code, no token, no ids, no civ names beyond the civ key, bucketed numbers; PE_NOTEL still blocks tests).
 * Simulation cost is measured apart from rendering cost: `tickMs` is the time of one lockstep tick (PE_MP.onTick, the turn apply + update()), `frame`/`render` are the rAF frame
 * interval and the draw call. Everything lives in fixed-size ring buffers (bounded memory for a 3 hour match). `?mpdebug` shows the overlay (#mpDbg).
 *   PE_MPSTAT.begin()/start()/end(result)   match lifecycle (mpui.js)      PE_MPSTAT.frame(ts, simMs, renderMs)   from the game's frame()
 *   PE_MPSTAT.rtt(ms) / ev(name) / turnOut(n)                              PE_MPSTAT.snapshot()  -> the live numbers (tests, overlay)
 */
(function (root) {
  'use strict';
  var R = 512;   /* samples kept per series */
  function Ring() { this.a = new Float32Array(R); this.n = 0; this.i = 0; this.sum = 0; this.max = 0; this.cnt = 0; }
  Ring.prototype.add = function (v) { this.a[this.i] = v; this.i = (this.i + 1) % R; if (this.n < R) this.n++; this.sum += v; this.cnt++; if (v > this.max) this.max = v; };
  Ring.prototype.pct = function (p) { if (!this.n) return 0; var c = Array.prototype.slice.call(this.a, 0, this.n).sort(function (x, y) { return x - y; }); return c[Math.min(c.length - 1, Math.floor(p * c.length))]; };
  var S = root.PE_MPSTAT = { on: false, ev: function () { } };
  var frames, ticks, rends, rtts, cur, ev, dbg = null, dbgT = 0, t0 = 0, lastTs = 0, turnsOut = 0, cmdsOut = 0, mem0 = 0, memMax = 0, lastSent = false, slow = 0, hist = [];
  function reset() { frames = new Ring(); ticks = new Ring(); rends = new Ring(); rtts = new Ring(); ev = { connect: 0, drop: 0, desync: 0, bg: 0, fg: 0, err: 0 }; t0 = Date.now(); lastTs = 0; turnsOut = 0; memMax = 0; lastSent = false; slow = 0; hist = []; }
  reset();
  S.begin = function () { reset(); S.on = true; if (root.PE_MP) PE_MP.onTick = function (ms) { ticks.add(ms); }; };
  S.start = function () { t0 = Date.now(); mem0 = mem(); try { if (/[?&#]mpdebug/.test(root.location.search + root.location.hash)) debug(true); } catch (_) { } };
  S.ev = function (name, v) { if (!S.on && !/^connect|drop|bg|fg/.test(name)) return; var k = /^err_/.test(name) ? 'err' : name; ev[k] = (ev[k] || 0) + 1; };
  S.rtt = function (ms) { if (ms >= 0 && ms < 60000) rtts.add(ms); };
  S.turnOut = function () { turnsOut++; };
  S.frame = function (ts, simMs, renderMs) {
    if (!S.on) return; if (lastTs) { var d = ts - lastTs; if (d < 2000) frames.add(d); } lastTs = ts; rends.add(renderMs);
  };
  function mem() { try { var m = root.performance && root.performance.memory; return m ? m.usedJSHeapSize / 1048576 : 0; } catch (_) { return 0; } }
  S.tick = function () {   /* every 250 ms from mpui's poll: cheap sampling of things that are not events */
    if (!S.on) return; var m = mem(); if (m > memMax) memMax = m;
    if (dbg) { dbgT++; if (dbgT % 2 === 0) draw(); }
    var el = (Date.now() - t0) / 1000; if (el - (hist.length ? hist[hist.length - 1].t : -1e9) >= 300 && hist.length < 40) hist.push({ t: Math.round(el), heap: Math.round(m), tick95: +ticks.pct(0.95).toFixed(2), units: root.units ? root.units.length : 0 });
  };
  S.snapshot = function () {
    var N = root.PE_MPNET, T = N ? N.T : {}, st = N ? N.S : {}, dly = 0, stall = 0, turn = 0;
    try { dly = PE_MP.delay(); stall = PE_MP.stallMs(); turn = PE_MP.turn(); } catch (_) { }
    return { frame_p50: +frames.pct(0.5).toFixed(1), frame_p95: +frames.pct(0.95).toFixed(1), frame_p99: +frames.pct(0.99).toFixed(1), frame_max: +frames.max.toFixed(0), tick_p50: +ticks.pct(0.5).toFixed(2), tick_p95: +ticks.pct(0.95).toFixed(2), tick_max: +ticks.max.toFixed(1), render_p50: +rends.pct(0.5).toFixed(2), render_p95: +rends.pct(0.95).toFixed(2),
      rtt_p50: Math.round(rtts.pct(0.5)), rtt_p95: Math.round(rtts.pct(0.95)), rtt_now: st.rtt, delay_turns: dly, delay_ms: dly * (st.turnMs || 100), stall_ms: stall, turn: turn,
      ws_msgs_in: T.msgsIn | 0, ws_msgs_out: T.msgsOut | 0, ws_bytes_in: T.bytesIn | 0, ws_bytes_out: T.bytesOut | 0, resent: T.resent | 0, snaps_in: T.snapsIn | 0, snaps_out: T.snapsOut | 0, snap_bytes: T.snapBytes | 0,
      desyncs: ev.desync, reconnects: st.reconnects | 0, drops: ev.drop, bg: ev.bg, dur_s: Math.round((Date.now() - t0) / 1000), heap_mb: Math.round(mem()), heap_max_mb: Math.round(memMax), heap_start_mb: Math.round(mem0), fast_steps: root.PE_MP ? PE_MP.stats.fast : 0, ticks: root.PE_MP ? PE_MP.stats.ticks : 0, stalls: root.PE_MP ? PE_MP.stats.stalls : 0, hist: hist.slice() };
  };
  function b(v, edges) { for (var i = 0; i < edges.length; i++) if (v <= edges[i]) return i; return edges.length; }
  S.end = function (r) {
    if (lastSent || !S.on) return; lastSent = true; S.on = false;
    var s = S.snapshot();
    /* bucketed integers only (index into an edge list: the edges are documented in docs/mp/CLIENT.md): nothing here identifies a person, a room or a device */
    var p = { win: r && root.PE_MPNET && r.winner === PE_MPNET.S.seat ? 1 : 0, why: r && r.why === 'resign' ? 1 : r && r.why === 'forfeit' ? 2 : 0,
      dur: b(s.dur_s / 60, [2, 5, 10, 20, 30, 60, 120]), f95: b(s.frame_p95, [20, 34, 50, 80, 120]), t95: b(s.tick_p95, [1, 2, 4, 8, 16, 33]), r50: b(s.rtt_p50, [30, 60, 100, 150, 250, 400]), r95: b(s.rtt_p95, [60, 120, 200, 300, 500, 1000]),
      dl: Math.min(8, s.delay_turns | 0), kb: b((s.ws_bytes_in + s.ws_bytes_out) / 1024, [50, 200, 500, 1000, 2000, 5000]), ds: Math.min(5, s.desyncs), rc: Math.min(9, s.reconnects), bg: Math.min(9, s.bg), mem: b(s.heap_max_mb, [50, 100, 150, 250, 400]) };
    try { if (root.PET && PET.ev) PET.ev('mp_match_end', p); } catch (_) { }
    S.last = p;
  };
  function debug(on) { if (on && !dbg) { dbg = root.document.createElement('div'); dbg.id = 'mpDbg'; dbg.style.display = 'block'; root.document.body.appendChild(dbg); } }
  function draw() {
    var s = S.snapshot(), N = root.PE_MPNET ? PE_MPNET.S : {};
    dbg.textContent = 'turn ' + s.turn + ' delay ' + s.delay_turns + 't (' + s.delay_ms + 'ms) stall ' + s.stall_ms + 'ms\nframe p50/p95/p99 ' + s.frame_p50 + '/' + s.frame_p95 + '/' + s.frame_p99 + ' ms  render p95 ' + s.render_p95 + '\nsim tick p50/p95/max ' + s.tick_p50 + '/' + s.tick_p95 + '/' + s.tick_max + ' ms  fast ' + s.fast_steps +
      '\nrtt now/p50/p95 ' + N.rtt + '/' + s.rtt_p50 + '/' + s.rtt_p95 + ' ms  ws in/out ' + s.ws_msgs_in + '/' + s.ws_msgs_out + ' (' + Math.round(s.ws_bytes_in / 1024) + '/' + Math.round(s.ws_bytes_out / 1024) + ' KB)\ndesyncs ' + s.desyncs + ' reconnects ' + s.reconnects + ' resent ' + s.resent + ' snaps ' + s.snaps_in + '/' + s.snaps_out + '\nheap ' + s.heap_mb + ' MB (max ' + s.heap_max_mb + ')  dur ' + s.dur_s + ' s  seat ' + N.seat;
  }
})(window);
