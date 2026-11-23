/* C-wasm vs JS lockstep building blocks. Plain script: runs in node (require) and in browsers (page.addScriptTag).
 * Usage: BENCH_C.run({wasmBytes: Uint8Array, quick: false}) -> Promise<{rows, checks, env}> */
(function (g) {
  const now = () => performance.now();
  let quick_ = false;
  function stats(a) { const s = a.slice().sort((x, y) => x - y); return { median: s[s.length >> 1], p95: s[Math.min(s.length - 1, Math.floor(s.length * 0.95))], min: s[0] }; }
  /* time fn(): choose reps so one sample >= minMs, take `samples` samples, report ms per call */
  function time(fn, o) {
    o = o || {}; const minMs = o.minMs || 30, samples = o.samples || 15;
    let reps = 1; for (;;) { const t = now(); for (let i = 0; i < reps; i++) fn(); const d = now() - t; if (d >= minMs / 3 || reps > 1 << 24) { reps = Math.max(1, Math.ceil(reps * minMs / Math.max(d, 0.05))); break; } reps *= 4; }
    { const w0 = now(), wl = o.warmMs || (quick_ ? 20 : 150); do { fn(); } while (now() - w0 < wl); } // warm until tiered up
    const out = []; for (let s = 0; s < samples; s++) { const t = now(); for (let i = 0; i < reps; i++) fn(); out.push((now() - t) / reps); }
    return stats(out);
  }
  const hex = (v) => (v >>> 0).toString(16).padStart(8, "0");
  const f64bits = (v) => { const f = new Float64Array([v]); const u = new Uint32Array(f.buffer); return hex(u[1]) + hex(u[0]); };

  // ---------------------------------------------------------------- JS reference implementations
  const rotl = (x, r) => (x << r) | (x >>> (32 - r));
  function js_fnv_bytes(u8, n) { let h = 2166136261 | 0; for (let i = 0; i < n; i++) { h ^= u8[i]; h = Math.imul(h, 16777619); } return h >>> 0; }
  function js_fnv_words(u32, n) { let h = 2166136261 | 0; for (let i = 0; i < n; i++) { h ^= u32[i]; h = Math.imul(h, 16777619); h ^= h >>> 15; } return h >>> 0; }
  const P1 = 2654435761 | 0, P2 = 2246822519 | 0, P3 = 3266489917 | 0;
  function js_xxh32(u32, len) {
    let v1 = (P1 + P2) | 0, v2 = P2, v3 = 0, v4 = (0 - P1) | 0;
    for (let i = 0, n = len >> 2; i < n; i += 4) {
      v1 = Math.imul(rotl((v1 + Math.imul(u32[i], P2)) | 0, 13), P1); v2 = Math.imul(rotl((v2 + Math.imul(u32[i + 1], P2)) | 0, 13), P1);
      v3 = Math.imul(rotl((v3 + Math.imul(u32[i + 2], P2)) | 0, 13), P1); v4 = Math.imul(rotl((v4 + Math.imul(u32[i + 3], P2)) | 0, 13), P1);
    }
    let h = (rotl(v1, 1) + rotl(v2, 7) + rotl(v3, 12) + rotl(v4, 18) + len) | 0;
    h ^= h >>> 15; h = Math.imul(h, P2); h ^= h >>> 13; h = Math.imul(h, P3); h ^= h >>> 16; return h >>> 0;
  }
  let s0, s1, s2, s3;
  function js_rng_seed(a) { s0 = (a ^ 0x9e3779b9) | 0; s1 = (Math.imul(a, 2654435761) + 1) | 0; s2 = (a ^ 0xb7e15162) | 0; s3 = (Math.imul(a, 40503) + 7) | 0; }
  function js_rng_next() { const r = Math.imul(rotl(Math.imul(s1, 5), 7), 9) >>> 0, t = s1 << 9; s2 ^= s0; s3 ^= s1; s1 ^= s2; s0 ^= s3; s2 ^= t; s3 = rotl(s3, 11); return r; }
  function js_rng_bulk(n) { let acc = 0; for (let i = 0; i < n; i++) acc = (acc + js_rng_next()) >>> 0; return acc; }
  function js_rng_bulk_local(n) { let a = s0, b = s1, c = s2, d = s3, acc = 0; for (let i = 0; i < n; i++) { const r = Math.imul(rotl(Math.imul(b, 5), 7), 9), t = b << 9; c ^= a; d ^= b; b ^= c; a ^= d; c ^= t; d = rotl(d, 11); acc = (acc + r) | 0; } s0 = a; s1 = b; s2 = c; s3 = d; return acc >>> 0; }
  function js_rng_range_bulk(n, range) { let acc = 0; for (let i = 0; i < n; i++) acc = (acc + Math.floor(js_rng_next() * range / 4294967296)) >>> 0; return acc; }
  const TWO_PI = 6.283185307179586, PI = 3.141592653589793, HALF_PI = 1.5707963267948966;
  function js_dsin(x) {
    const k = Math.floor(x * (1.0 / TWO_PI) + 0.5); let r = x - k * TWO_PI;
    if (r > HALF_PI) r = PI - r; else if (r < -HALF_PI) r = -PI - r;
    const r2 = r * r;
    return r * (1.0 + r2 * (-1.0 / 6 + r2 * (1.0 / 120 + r2 * (-1.0 / 5040 + r2 * (1.0 / 362880 + r2 * (-1.0 / 39916800 + r2 * (1.0 / 6227020800.0)))))));
  }
  const js_dcos = (x) => js_dsin(x + HALF_PI);
  function js_datan2(y, x) {
    const ax = x < 0 ? -x : x, ay = y < 0 ? -y : y;
    if (ax === 0 && ay === 0) return 0;
    const swap = ay > ax, t = swap ? ax / ay : ay / ax, t2 = t * t;
    let a = t * (0.99997726 + t2 * (-0.33262347 + t2 * (0.19354346 + t2 * (-0.11643287 + t2 * (0.05265332 + t2 * (-0.0117212))))));
    if (swap) a = HALF_PI - a; if (x < 0) a = PI - a; return y < 0 ? -a : a;
  }
  const ang = (i) => ((i & 65535) - 32768) * (1.0 / 5215.189);
  const bulks = {
    sin: { math: (n) => { let s = 0; for (let i = 0; i < n; i++) s += Math.sin(ang(i)); return s; }, js: (n) => { let s = 0; for (let i = 0; i < n; i++) s += js_dsin(ang(i)); return s; } },
    cos: { math: (n) => { let s = 0; for (let i = 0; i < n; i++) s += Math.cos(ang(i)); return s; }, js: (n) => { let s = 0; for (let i = 0; i < n; i++) s += js_dcos(ang(i)); return s; } },
    atan2: { math: (n) => { let s = 0; for (let i = 0; i < n; i++) s += Math.atan2(((i * 7) & 1023) - 512, ((i * 13) & 1023) - 512); return s; }, js: (n) => { let s = 0; for (let i = 0; i < n; i++) s += js_datan2(((i * 7) & 1023) - 512, ((i * 13) & 1023) - 512); return s; } },
    sqrt: { math: (n) => { let s = 0; for (let i = 0; i < n; i++) s += Math.sqrt((i & 65535) + 1); return s; }, js: null },
  };

  // ---------------------------------------------------------------- synthetic game state
  function makeObjects(n) { // units as the game keeps them: JS objects with extra fields (hidden-class realistic)
    let s = 12345; const r = () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s; };
    const a = []; for (let i = 0; i < n; i++) a.push({ id: i, x: (r() % (56 * 65536)) | 0, y: (r() % (56 * 65536)) | 0, hp: r() % 200, team: r() & 1, type: r() % 9, order: r() % 12, target: r() % 60000, cd: 0.5, path: null, anim: 1.5, face: 1 });
    return a;
  }
  function serialize(objs, w32) { for (let i = 0, k = 0; i < objs.length; i++, k += 4) { const u = objs[i]; w32[k] = u.x; w32[k + 1] = u.y; w32[k + 2] = (u.hp & 0xffff) | (u.team << 16) | (u.type << 24); w32[k + 3] = (u.order & 0xffff) | (u.target << 16); } }
  function makeCmds(n) {
    let s = 777; const r = () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s; };
    const a = []; for (let i = 0; i < n; i++) { const k = 1 + (r() % 8); const ids = []; for (let j = 0; j < k; j++) ids.push(r() & 0xffff); a.push({ kind: 1 + (r() % 6), player: r() % 4, n: k, tick: 1000 + (r() % 300), tx: (r() % 3000000) | 0, ty: (r() % 3000000) | 0, ids }); }
    return a;
  }
  function js_encode(cmds, out) { // objects -> wire bytes (Uint8Array)
    let o = 0; for (let i = 0; i < cmds.length; i++) { const c = cmds[i]; out[o] = c.kind; out[o + 1] = c.player; out[o + 2] = c.n; out[o + 3] = c.n >> 8; const t = c.tick, x = c.tx, y = c.ty;
      out[o + 4] = t; out[o + 5] = t >> 8; out[o + 6] = t >> 16; out[o + 7] = t >> 24; out[o + 8] = x; out[o + 9] = x >> 8; out[o + 10] = x >> 16; out[o + 11] = x >> 24;
      out[o + 12] = y; out[o + 13] = y >> 8; out[o + 14] = y >> 16; out[o + 15] = y >> 24; o += 16; for (let k = 0; k < c.n; k++, o += 2) { const id = c.ids[k]; out[o] = id; out[o + 1] = id >> 8; } }
    return o;
  }
  function js_decode(wire, bytes) { // wire bytes -> array of objects
    const res = []; let p = 0; while (p + 16 <= bytes) { const n = wire[p + 2] | (wire[p + 3] << 8); const ids = new Array(n);
      const c = { kind: wire[p], player: wire[p + 1], n, tick: (wire[p + 4] | (wire[p + 5] << 8) | (wire[p + 6] << 16) | (wire[p + 7] << 24)) >>> 0, tx: wire[p + 8] | (wire[p + 9] << 8) | (wire[p + 10] << 16) | (wire[p + 11] << 24), ty: wire[p + 12] | (wire[p + 13] << 8) | (wire[p + 14] << 16) | (wire[p + 15] << 24), ids };
      p += 16; for (let k = 0; k < n; k++, p += 2) ids[k] = wire[p] | (wire[p + 1] << 8); res.push(c); } return res;
  }
  function js_turn_sort_hash(cmds, key) {
    const n = cmds.length; for (let i = 0; i < n; i++) key[i] = (((cmds[i].player << 24) | ((cmds[i].tick & 0xff) << 16) | i) >>> 0);
    const k = key.subarray(0, n); k.sort(); // typed-array numeric sort
    let h = 2166136261 | 0;
    for (let i = 0; i < n; i++) { const c = cmds[k[i] & 0xffff]; const b = [c.kind, c.player, c.n & 255, c.n >> 8, c.tick & 255, (c.tick >> 8) & 255, (c.tick >> 16) & 255, c.tick >>> 24, c.tx & 255, (c.tx >> 8) & 255, (c.tx >> 16) & 255, c.tx >>> 24, c.ty & 255, (c.ty >> 8) & 255, (c.ty >> 16) & 255, c.ty >>> 24];
      for (let q = 0; q < 16; q++) { h ^= b[q]; h = Math.imul(h, 16777619); }
      for (let q = 0; q < 8; q++) { const id = q < c.n ? c.ids[q] : 0; h ^= id & 255; h = Math.imul(h, 16777619); h ^= id >> 8; h = Math.imul(h, 16777619); } }
    return h >>> 0;
  }

  async function run(opt) {
    const rows = [], checks = [], env = { hasWasm: typeof WebAssembly !== "undefined" };
    const add = (group, name, n, st, extra) => rows.push(Object.assign({ group, name, n, median_ms: st.median, p95_ms: st.p95 }, extra || {}));
    const chk = (name, a, b) => checks.push({ name, a, b, equal: a === b });
    const quick = !!opt.quick; quick_ = quick; const T = (o) => Object.assign({ minMs: quick ? 8 : 30, samples: quick ? 5 : 15 }, o);
    if (!env.hasWasm) return { rows, checks, env };
    // ---- instantiate / compile cost (first = cold)
    const bytes = opt.wasmBytes;
    env.wasmBytes = bytes.length;
    { const t0 = now(); const mod = await WebAssembly.compile(bytes); const t1 = now(); const inst = await WebAssembly.instantiate(mod, {}); const t2 = now();
      env.coldCompileMs = t1 - t0; env.coldInstantiateMs = t2 - t1; }
    { const c = [], i2 = [], tot = []; for (let k = 0; k < 30; k++) { const t0 = now(); const mod = await WebAssembly.compile(bytes); const t1 = now(); await WebAssembly.instantiate(mod, {}); const t2 = now(); c.push(t1 - t0); i2.push(t2 - t1); tot.push(t2 - t0); }
      env.warmCompileMs = stats(c).median; env.warmInstantiateMs = stats(i2).median; env.warmTotalMs = stats(tot).median; }
    { const t0 = now(); for (let k = 0; k < 100; k++) { const mod = await WebAssembly.compile(bytes); await WebAssembly.instantiate(mod, {}); } env.batchCompileInstantiateMs = (now() - t0) / 100; }
    if (opt.simdBytes) { try { env.simdValid = WebAssembly.validate(opt.simdBytes); } catch (e) { env.simdValid = "error " + e.message; } }
    const { instance } = await WebAssembly.instantiate(bytes, {});
    const X = instance.exports; const mem = () => X.memory.buffer;
    const U8 = () => new Uint8Array(mem()), buf0 = X.buf_ptr();

    // ---- H: state hash
    for (const n of [5000, 20000, 50000]) {
      const bytesN = n * 16, objs = makeObjects(n);
      const jsBuf = new ArrayBuffer(bytesN), jw = new Uint32Array(jsBuf), jb = new Uint8Array(jsBuf);
      serialize(objs, jw); const wv32 = new Uint32Array(mem(), buf0, n * 4); serialize(objs, wv32);
      chk(`buf equal n=${n}`, hex(js_fnv_bytes(jb, bytesN)), hex(X.fnv1a_bytes(bytesN)));
      chk(`fnv1a_words n=${n}`, hex(js_fnv_words(jw, n * 4)), hex(X.fnv1a_words(n * 4)));
      chk(`xxh32 n=${n}`, hex(js_xxh32(jw, bytesN)), hex(X.xxh32(bytesN)));
      add("hash", "js fnv1a bytes", n, time(() => js_fnv_bytes(jb, bytesN), T()), { bytes: bytesN });
      add("hash", "wasm fnv1a bytes", n, time(() => X.fnv1a_bytes(bytesN), T()), { bytes: bytesN });
      add("hash", "js fnv words", n, time(() => js_fnv_words(jw, n * 4), T()), { bytes: bytesN });
      add("hash", "wasm fnv words", n, time(() => X.fnv1a_words(n * 4), T()), { bytes: bytesN });
      add("hash", "js xxh32", n, time(() => js_xxh32(jw, bytesN), T()), { bytes: bytesN });
      add("hash", "wasm xxh32", n, time(() => X.xxh32(bytesN), T()), { bytes: bytesN });
      add("sync", "serialize objects -> JS buffer", n, time(() => serialize(objs, jw), T()));
      add("sync", "serialize objects -> wasm memory", n, time(() => serialize(objs, wv32), T()));
      add("sync", "serialize + js xxh32", n, time(() => { serialize(objs, jw); return js_xxh32(jw, bytesN); }, T()));
      add("sync", "serialize + wasm xxh32", n, time(() => { serialize(objs, wv32); return X.xxh32(bytesN); }, T()));
      add("sync", "memcpy JS typed array -> wasm memory (set)", n, time(() => wv32.set(jw), T()));
    }
    // ---- C: command codec
    for (const n of [10, 50, 200]) {
      const cmds = makeCmds(n), wire = new Uint8Array(n * 32);
      const cm = new DataView(mem(), X.cmd_ptr(), 512 * 32), wireW = new Uint8Array(mem(), X.wire_ptr(), 512 * 32);
      const fill = () => { for (let i = 0; i < n; i++) { const c = cmds[i], o = i * 32; cm.setUint8(o, c.kind); cm.setUint8(o + 1, c.player); cm.setUint16(o + 2, c.n, true); cm.setUint32(o + 4, c.tick, true); cm.setInt32(o + 8, c.tx, true); cm.setInt32(o + 12, c.ty, true); for (let k = 0; k < c.n; k++) cm.setUint16(o + 16 + k * 2, c.ids[k], true); } };
      fill(); const jl = js_encode(cmds, wire); const wl = X.encode_batch(n); chk(`encode bytes n=${n}`, jl + ":" + hex(js_fnv_bytes(wire, jl)), wl + ":" + hex(js_fnv_bytes(wireW, wl)));
      add("codec", "js encode (objects->bytes)", n, time(() => js_encode(cmds, wire), T()), { wire: jl });
      add("codec", "wasm encode (fill struct from JS + call)", n, time(() => { fill(); return X.encode_batch(n); }, T()), { wire: jl });
      add("codec", "wasm encode (call only, struct prefilled)", n, time(() => X.encode_batch(n), T()), { wire: jl });
      wireW.set(wire.subarray(0, jl));
      add("codec", "js decode (bytes->objects)", n, time(() => js_decode(wire, jl), T()));
      const rd = new DataView(mem(), X.cmd2_ptr(), 512 * 32);
      const decObj = () => { const c2 = X.decode_batch(jl); const res = new Array(c2); for (let i = 0; i < c2; i++) { const o = i * 32, k = rd.getUint16(o + 2, true), ids = new Array(k); for (let q = 0; q < k; q++) ids[q] = rd.getUint16(o + 16 + q * 2, true); res[i] = { kind: rd.getUint8(o), player: rd.getUint8(o + 1), n: k, tick: rd.getUint32(o + 4, true), tx: rd.getInt32(o + 8, true), ty: rd.getInt32(o + 12, true), ids }; } return res; };
      add("codec", "wasm decode (call + JS reads fields into objects)", n, time(decObj, T()));
      add("codec", "wasm decode (call only)", n, time(() => X.decode_batch(jl), T()));
      const dj = js_decode(wire, jl), dw = decObj(); chk(`decode objects n=${n}`, JSON.stringify(dj), JSON.stringify(dw));
      // turn buffer: canonical order + hash
      const key = new Uint32Array(512);
      chk(`turn_sort_hash n=${n}`, hex(js_turn_sort_hash(cmds, key)), hex(X.turn_sort_hash(n)));
      add("turn", "js canonical sort + hash", n, time(() => js_turn_sort_hash(cmds, key), T()));
      add("turn", "wasm canonical sort + hash (call only)", n, time(() => X.turn_sort_hash(n), T()));
    }
    // ---- R: RNG
    { const N = 5e6;
      js_rng_seed(42); X.rng_seed(42); chk("rng bulk 1e6", js_rng_bulk(1e6), X.rng_bulk(1e6) >>> 0);
      js_rng_seed(42); X.rng_seed(42); chk("rng range bulk", js_rng_range_bulk(1e6, 1000), X.rng_range_bulk(1e6, 1000) >>> 0);
      const per = (st, n) => ({ median: st.median / n * 1e6, p95: st.p95 / n * 1e6 }); // ns per call -> we store ms per 1e6 calls
      add("rng", "js xoshiro128** bulk (ms per 5M)", N, time(() => js_rng_bulk(N), T()));
      js_rng_seed(42); X.rng_seed(42); chk("rng bulk local-state js", js_rng_bulk_local(1e6), X.rng_bulk(1e6) >>> 0);
      add("rng", "js xoshiro128** bulk, state in locals (ms per 5M)", N, time(() => js_rng_bulk_local(N), T()));
      add("rng", "wasm xoshiro128** bulk (ms per 5M)", N, time(() => X.rng_bulk(N), T()));
      add("rng", "js range(1000) bulk (ms per 5M)", N, time(() => js_rng_range_bulk(N, 1000), T()));
      add("rng", "wasm range(1000) bulk (ms per 5M)", N, time(() => X.rng_range_bulk(N, 1000), T()));
      const M = 1e6, nx = X.rng_next;
      add("rng", "js per-call next (ms per 1M)", M, time(() => { let a = 0; for (let i = 0; i < M; i++) a = (a + js_rng_next()) >>> 0; return a; }, T()));
      add("rng", "wasm per-call next across boundary (ms per 1M)", M, time(() => { let a = 0; for (let i = 0; i < M; i++) a = (a + nx()) >>> 0; return a; }, T()));
    }
    // ---- M: math
    { const N = 1e6; const sums = {};
      for (const k of ["sin", "cos", "atan2", "sqrt"]) {
        const wb = X[k + "_bulk"]; const b = bulks[k];
        sums[k] = { math: f64bits(b.math(N)), js: b.js ? f64bits(b.js(N)) : null, wasm: f64bits(wb(N)) };
        add("math", `Math.${k} bulk (ms per 1M)`, N, time(() => b.math(N), T()));
        if (b.js) add("math", `js deterministic ${k} bulk (ms per 1M)`, N, time(() => b.js(N), T()));
        add("math", `wasm deterministic ${k} bulk (ms per 1M)`, N, time(() => wb(N), T()));
        if (b.js) chk(`math ${k} js-poly == wasm-poly (sum bits)`, sums[k].js, sums[k].wasm);
        if (k === "sqrt") chk("math sqrt Math == wasm", sums[k].math, sums[k].wasm);
      }
      env.mathSums = sums;
      const ds = X.dsin; add("math", "wasm dsin per-call across boundary (ms per 1M)", N, time(() => { let s = 0; for (let i = 0; i < N; i++) s += ds(ang(i)); return s; }, T()));
      add("math", "Math.sin per-call (ms per 1M)", N, time(() => { let s = 0; for (let i = 0; i < N; i++) s += Math.sin(ang(i)); return s; }, T()));
      // accuracy of deterministic versions vs Math (informational)
      let ms = 0, ma = 0; for (let i = 0; i < 65536; i += 7) { const a = ang(i); ms = Math.max(ms, Math.abs(js_dsin(a) - Math.sin(a))); }
      for (let i = 0; i < 100000; i++) { const y = ((i * 7) & 1023) - 512, x = ((i * 13) & 1023) - 512; ma = Math.max(ma, Math.abs(js_datan2(y, x) - Math.atan2(y, x))); }
      env.maxAbsErrSin = ms; env.maxAbsErrAtan2 = ma;
    }
    return { rows, checks, env };
  }
  g.BENCH_C = { run };
})(typeof globalThis !== "undefined" ? globalThis : window);
