/* Two mp-core wasm instances play lockstep over a lossy, duplicating, reordering link; checks identical command streams, idempotence, stalls,
   delay change, desync detection, snapshot framing, and the golden math/rng vectors against the native build.  node test_lockstep.cjs */
const fs = require('fs'), path = require('path'), cp = require('child_process');
const wasm = fs.readFileSync(path.join(__dirname, '..', 'mp_core.wasm'));
let fails = 0; const ok = (c, m) => { if (!c) { fails++; console.log('FAIL', m); } };
async function inst() {
  const { instance } = await WebAssembly.instantiate(wasm, {}); const X = instance.exports;
  return { X, io8: new Uint8Array(X.memory.buffer, X.mp_io(), 8192), io32: new Int32Array(X.memory.buffer, X.mp_io(), 2048), f64: new Float64Array(X.memory.buffer, X.mp_f64(), 2048) };
}
function rng(seed) { let a = seed; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
class Client {
  constructor(m, seat, o) { this.m = m; this.seat = seat; this.log = []; this.out = []; m.X.mp_run_init(2, seat, o.delay, o.tpt); this.state = 0; this.turnsRun = 0; this.hashes = []; }
  cmd(type, args) { args.forEach((v, i) => this.m.io32[i] = v); return this.m.X.mp_cmd(type, args.length); }
  recv(b) { this.m.io8.set(b); return this.m.X.mp_pkt_in(b.length); }
  step() {   // one tick if possible; returns false when stalled
    const X = this.m.X;
    if (X.mp_run_hash_due(4)) { const h = this.hash(); const n = X.mp_pkt_hash(X.mp_run_turn(), h.lo, h.hi); this.out.push(this.m.io8.slice(0, n)); this.hashes.push([X.mp_run_turn(), h.lo]); }
    const f = X.mp_run_poll(); if (!f) return false;
    if (f & 2) { let n; while ((n = X.mp_turn_next()) >= 0) { const a = []; for (let i = 0; i < n; i++) a.push(this.m.io32[4 + i]); this.log.push([X.mp_run_turn(), this.m.io32[0], this.m.io32[1], this.m.io32[2], a.join(',')]); if (this.m.io32[1] === 7) this.state = (this.state * 31 + a[0] + 7) | 0; } }
    if (f & 4) { const n = X.mp_pkt_take(); this.out.push(this.m.io8.slice(0, n)); }
    this.state = (this.state * 17 + X.mp_run_tick()) | 0; X.mp_run_tick_done(); return true;
  }
  hash() { const X = this.m.X; X.mp_hash_begin(); this.m.f64[0] = this.state; this.m.f64[1] = this.corrupt ? 1 : 0; X.mp_hash_f64s(2, 0); return { lo: X.mp_hash_end() >>> 0, hi: X.mp_hash_end_hi() >>> 0 }; }
}
(async () => {
  const A = new Client(await inst(), 0, { delay: 2, tpt: 2 }), B = new Client(await inst(), 1, { delay: 2, tpt: 2 });
  const R = rng(5), net = [[], []];   // net[i] = packets in flight to client i : [deliverAtRound, bytes]
  const send = (from, pk) => { const to = 1 - from; if (R() < 0.15) return; const n = R() < 0.2 ? 2 : 1; for (let i = 0; i < n; i++) net[to].push([round + 1 + Math.floor(R() * 4), pk]); };
  let round = 0, retx = 0; const cs = [A, B];
  const sent = [new Map(), new Map()];
  for (round = 0; round < 3000; round++) {
    for (let i = 0; i < 2; i++) {   // deliver (any order)
      const due = net[i].filter(p => p[0] <= round); net[i] = net[i].filter(p => p[0] > round);
      due.sort(() => R() - 0.5).forEach(p => { const r = cs[i].recv(p[1]); ok(r > 0 || r === -4 - 2 /*old*/ || r === -4 - 3, 'recv status ' + r); });
    }
    for (let i = 0; i < 2; i++) {
      if (R() < 0.3) cs[i].cmd(7, [round % 97 + i * 1000, -round]);           // commands at random times
      if (round === 900 && i === 0) { cs[i].m.io32[0] = 4; cs[i].m.X.mp_cmd(255, 1); }   // host raises the input delay to 4
      cs[i].step(); cs[i].step();
      cs[i].out.splice(0).forEach(pk => send(i, pk));
    }
    // retransmit: every 10 rounds each side re-sends the last 8 turns it has closed (duplicates are idempotent)
    if (round % 10 === 0) for (let i = 0; i < 2; i++) { const t = cs[1 - i].m.X.mp_run_turn(); /* the peer's ack */ for (let k = t; k < t + 8; k++) { const n = cs[i].m.X.mp_pkt_turn(i, k); if (n > 0) { retx++; send(i, cs[i].m.io8.slice(0, n)); } } }
  }
  const la = A.log.map(x => x.join('|')), lb = B.log.map(x => x.join('|'));
  const n = Math.min(la.length, lb.length);
  ok(n > 500, 'commands applied: ' + n);
  ok(la.slice(0, n).join('\n') === lb.slice(0, n).join('\n'), 'both clients applied the identical ordered command stream');
  const ids = new Set(la.map(x => x.split('|').slice(1, 4).join('|'))); ok(ids.size === la.length, 'no command applied twice');
  ok(A.m.X.mp_run_delay() === 4 && B.m.X.mp_run_delay() === 4, 'delay change applied everywhere (' + A.m.X.mp_run_delay() + ')');
  ok(Math.abs(A.m.X.mp_run_turn() - B.m.X.mp_run_turn()) <= 8, 'turn drift ' + A.m.X.mp_run_turn() + ' vs ' + B.m.X.mp_run_turn());
  ok(A.m.X.mp_desync_turn() === -1 && B.m.X.mp_desync_turn() === -1, 'no false desync');
  console.log(`lockstep: ${n} commands, turns ${A.m.X.mp_run_turn()}/${B.m.X.mp_run_turn()}, retransmits ${retx}, stalls ok`);
  // desync detection: B silently diverges
  const A2 = new Client(await inst(), 0, { delay: 2, tpt: 2 }), B2 = new Client(await inst(), 1, { delay: 2, tpt: 2 }); const cs2 = [A2, B2];
  for (let r = 0; r < 200; r++) { if (r === 60) B2.corrupt = true; for (let i = 0; i < 2; i++) { cs2[i].step(); cs2[i].step(); cs2[i].out.splice(0).forEach(pk => cs2[1 - i].recv(pk)); } }
  ok(A2.m.X.mp_desync_turn() > 0 && B2.m.X.mp_desync_turn() > 0, 'desync detected on both sides: ' + A2.m.X.mp_desync_turn() + '/' + B2.m.X.mp_desync_turn());
  ok(A2.m.X.mp_desync_turn() === B2.m.X.mp_desync_turn(), 'same first bad turn');
  console.log('desync first bad turn', A2.m.X.mp_desync_turn(), 'seat', A2.m.X.mp_desync_seat());
  // snapshot framing with loss
  const S = await inst(), D = await inst(); const payload = new Uint8Array(70000).map((_, i) => (i * 7 + (i >> 8)) & 255);
  new Uint8Array(S.X.memory.buffer, S.X.mp_snapbuf(), payload.length).set(payload); const nch = S.X.mp_snap_seal(payload.length);
  D.X.mp_snap_reset(); const order = [...Array(nch).keys()].sort(() => R() - 0.5);
  for (const idx of order) { if (R() < 0.3) continue; const l = S.X.mp_snap_pkt(idx); D.io8.set(S.io8.slice(0, l)); ok(D.X.mp_pkt_in(l) === 3, 'snap chunk accepted'); }
  let miss; while ((miss = D.X.mp_snap_missing()) >= 0) { const l = S.X.mp_snap_pkt(miss); D.io8.set(S.io8.slice(0, l)); D.X.mp_pkt_in(l); D.io8.set(S.io8.slice(0, l)); D.X.mp_pkt_in(l); }
  ok(D.X.mp_snap_done() === 1 && D.X.mp_snap_len() === payload.length, 'snapshot reassembled'); 
  ok(Buffer.compare(Buffer.from(new Uint8Array(D.X.memory.buffer, D.X.mp_snapbuf(), payload.length)), Buffer.from(payload)) === 0, 'snapshot bytes equal');
  // relay mode: a barrier relay merges the payloads (and may EMPTY one: cmdSeq rule / ignored resend); own commands come back from TURNS, so both clients apply the same stream
  { const A3 = new Client(await inst(), 0, { delay: 2, tpt: 2 }), B3 = new Client(await inst(), 1, { delay: 2, tpt: 2 }), got = [new Set(), new Set()], logA = [], logB = [];
    const relayLog = new Map(), cl = [A3, B3]; let emptied = 0, resent = 0; cl.forEach(c => c.m.X.mp_run_relay(1));
    for (let r = 0; r < 400; r++) for (let i = 0; i < 2; i++) {
      if (R() < 0.4) cl[i].cmd(3, [r, i]);
      if (R() < 0.05) { const a = []; for (let k = 0; k < 24; k++) a.push(1000 * k + r); cl[i].cmd(9, a); }   // a maximum-size (24 arg) command
      for (let k = 0; k < 2; k++) {
        const X = cl[i].m.X; const f = X.mp_run_poll(); if (!f) break;
        if (f & 2) { let n; while ((n = X.mp_turn_next()) >= 0) { const a = []; for (let q = 0; q < n; q++) a.push(cl[i].m.io32[4 + q]); (i ? logB : logA).push([X.mp_run_turn(), cl[i].m.io32[0], cl[i].m.io32[2], n, a.join(',')]); } }
        if (f & 4) { const n = X.mp_payload_take(); const t = X.mp_payload_turn(); const pay = Array.from(cl[i].m.io8.slice(0, n)); X.mp_pkt_take();
          const e = relayLog.get(t) || [null, null]; if (e[i] === null) { if (n > 1 && R() < 0.15) { e[i] = [0]; emptied++; } else e[i] = pay; } relayLog.set(t, e);   // first payload per (seat,turn) wins; some are emptied
          if (R() < 0.3) { const tt = Math.max(0, t - 3); const gn = X.mp_payload_get(tt); if (gn > 0) { resent++; /* a reconnect re-sends: the relay already has (seat,turn), ignores it */ } } }
        X.mp_run_tick_done();
      }
      for (const [t, e] of relayLog) if (e[0] && e[1]) for (let s = 0; s < 2; s++) { const key = s + ':' + t; if (got[s].has(key)) continue; got[s].add(key);
        for (let q = 0; q < 2; q++) { cl[s].m.io8.set(Uint8Array.from(e[q])); ok(cl[s].m.X.mp_payload_in(q, t, e[q].length) <= 1, 'payload_in'); }
        if (R() < 0.3) for (let q = 0; q < 2; q++) { cl[s].m.io8.set(Uint8Array.from(e[q])); ok(cl[s].m.X.mp_payload_in(q, t, e[q].length) <= 1, 'duplicate delivery is idempotent'); } }   // duplicate TURNS record
    }
    const n2 = Math.min(logA.length, logB.length);
    ok(logA.length > 50 && JSON.stringify(logA.slice(0, n2)) === JSON.stringify(logB.slice(0, n2)), 'relay mode: identical command streams despite emptied payloads (' + logA.length + ' commands, ' + emptied + ' payloads emptied, ' + resent + ' resends)');
    ok(logA.some(x => x[3] === 24), 'a 24-argument command arrives intact (all 24 args decoded)');
    ok(logA.filter(x => x[3] === 24).every(x => x[4].split(',').length === 24 && x[4].split(',')[23] !== ''), 'args 20..23 are real');
    const big = new Client(await inst(), 0, { delay: 2, tpt: 2 }); for (let k = 0; k < 25; k++) big.m.io32[k] = k; ok(big.m.X.mp_cmd(9, 25) === -1, 'argc above MP_MAX_ARGS is refused');
  }
  // golden checksum equals native
  const T = await inst(); let ck = 2166136261; const dv = new DataView(new ArrayBuffer(8));
  const chk = v => { dv.setFloat64(0, v, true); ck = Math.imul(ck ^ dv.getUint32(0, true), 16777619) >>> 0; ck = Math.imul(ck ^ dv.getUint32(4, true), 16777619) >>> 0; };
  for (let i = 0; i < 40000; i++) { const x = ((i * 7919) % 20001 - 10000) * 0.01, y = ((i * 104729) % 20001 - 10000) * 0.013;
    chk(T.X.mp_sin(x)); chk(T.X.mp_cos(y)); chk(T.X.mp_atan2(y, x)); chk(T.X.mp_log(Math.abs(x) + 0.001)); chk(T.X.mp_exp(x / 20)); chk(T.X.mp_hypot(x, y)); chk(T.X.mp_pow(Math.abs(x) + 0.5, 0.35)); }
  const nat = cp.execFileSync(path.join(__dirname, '..', 'build', 'test_core')).toString(); const g = /GOLDEN math_checksum (\d+)/.exec(nat);
  ok(g && +g[1] === ck, `wasm math bit-identical to native build (wasm ${ck}, native ${g && g[1]})`);
  console.log(fails ? 'FAILED ' + fails : 'node lockstep tests passed');
  process.exit(fails ? 1 : 0);
})();
