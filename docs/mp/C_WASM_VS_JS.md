# C compiled to wasm vs plain JS for the lockstep building blocks (measured)

Owner direction (2026-11-22): keep the existing JS engine, use C for the *missing* multiplayer components (deterministic lockstep, command synchronisation).
This doc measures the generic pieces a lockstep layer needs on every tick/turn, written as freestanding C99 -> wasm32 and as plain JS, in three engines, and says which are worth doing in C.
`mp-core/` (the ARCH agent's C99 core) did not exist in the repo when this was written; the blocks below are generic stand-ins (`docs/mp/bench/c/lockstep_blocks.c`), not a copy of it. When `mp-core/` lands, re-run the same harness against its exports (the harness only needs the exported function names listed in `bench_c.js`).

## Setup
* Toolchain: `zig cc` 0.16 -> wasm32-freestanding, -O3, `-ffp-contract=off`, no libc, no imports: docs/mp/C_WASM_TOOLCHAIN.md. Module: 19,006 bytes, **8,175 bytes gzip** (3.2 KB / 1.7 KB gz at -Os).
* Engines (all on the Spark, aarch64 Linux): **node 22.14 (V8 12.4)**, **Chromium 149 headless (V8)**, **Playwright WebKit 26.4 (JavaScriptCore)**. Every result is the median of 15 samples of >=30 ms each after >=150 ms warm-up. The Spark was loaded (load average 20-30): +-30% noise is normal; ratios under ~1.3x are noise. WebKit's timer is 1 ms granular (batches make that irrelevant). Not an iPhone: see "what is not measured".
* Harness: `docs/mp/bench/c/bench_c.js` (one script for node and browsers), `run_c.cjs`, raw results `c_node.json c_chromium.json c_webkit.json`, tabulator `sum_c.cjs`.
* 25 equivalence checks per engine, all passing (JS result == wasm result, bit for bit): hashes, codec bytes, decoded objects, canonical sort+hash, RNG streams, JS-polynomial math == wasm math.

## Results (median ms per call; node / Chromium / WebKit)
### State hash over a canonical buffer (16 bytes per unit; 5k / 20k / 50k units = 80 KB / 320 KB / 800 KB)
| hash | 5k units | 20k units | 50k units |
| --- | --- | --- | --- |
| JS FNV-1a, byte loop | 0.146 / 0.354 / 0.063 | 0.99 / 1.88 / 0.25 | 1.48 / 4.7 / 0.63 |
| wasm FNV-1a, byte loop | 0.062 / 0.062 / 0.063 | 0.35 / 0.25 / 0.25 | 0.62 / 0.62 / 0.63 |
| JS FNV word-at-a-time | 0.023 / 0.077 / 0.021 | 0.24 / 0.51 / 0.082 | 0.27 / 0.21 / 0.21 |
| wasm FNV word-at-a-time | 0.021 / 0.021 / 0.021 | 0.12 / 0.082 / 0.082 | 0.29 / 0.21 / 0.21 |
| JS xxHash32 (Math.imul) | 0.048 / 0.0075 / 0.0068 | 0.23 / 0.030 / 0.027 | 0.48 / 0.075 / 0.066 |
| wasm xxHash32 | 0.0066 / 0.0064 / 0.0068 | 0.026 / 0.025 / 0.026 | 0.065 / 0.064 / 0.066 |
* Naive byte-at-a-time hashing in JS is 2x to 7x slower than wasm on V8 (JSC ties it); a JS xxHash32 over 32-bit words is within noise of wasm on Chromium and WebKit and 7x slower only on the older node V8. Even the worst case is cheap: **hashing 50k units takes 0.07 ms (word hash) to 0.6 ms (byte loop) per turn.**
* The real cost is **getting the state into the canonical buffer** when the sim keeps units as JS objects (as the game does): serialising 5k / 20k / 50k objects into an Int32Array takes 0.012 / 0.05-0.08 / 0.12-0.23 ms, i.e. 2x to 4x the cost of the xxHash itself, and writing straight into wasm memory costs the same as writing into a JS array (a typed-array view over `memory.buffer`; no extra copy). `serialize + hash` in total: JS 0.014-0.76 ms vs wasm 0.014-0.30 ms. `typedArray.set()` copy into wasm memory: 0.0007 / 0.003 / 0.008 ms (negligible; copies are not the problem).

### Command codec (binary, 16-byte header + 2 bytes per unit id, up to 8 ids)
| commands per turn | JS encode objects->bytes | wasm encode (JS fills struct + call) | wasm encode (call only) | JS decode bytes->objects | wasm decode (+ JS reads objects) |
| --- | --- | --- | --- | --- | --- |
| 10 | 0.00007 / 0.00007 / 0.00005 | 0.00012 / 0.00013 / 0.00007 | 0.00004 / 0.00004 / 0.00002 | 0.00025 / 0.00017 / 0.00015 | 0.00020 / 0.00018 / 0.00016 |
| 50 | 0.00046 / 0.00047 / 0.00022 | 0.00070 / 0.00076 / 0.00038 | 0.00016 / 0.00015 / 0.00010 | 0.0022 / 0.0009 / 0.0009 | 0.0017 / 0.0009 / 0.0010 |
| 200 | 0.0019 / 0.0019 / 0.00085 | 0.0029 / 0.0030 / 0.0015 | 0.00063 / 0.00057 / 0.00038 | 0.0059 / 0.0036 / 0.0047 | 0.0056 / 0.0036 / 0.0043 |
The whole codec for 200 commands is a few microseconds either way. **JS encodes as fast as or faster than "fill the C struct from JS then call C"** (the marshalling dominates); decode is a tie. A pure C call is 3x faster than JS but only if the commands already live in wasm memory, and there is nothing to gain at microsecond scale.

### Turn buffer: canonical order + hash (sort by (player, tick, arrival) then hash)
10 / 50 / 200 commands: JS 0.0006 / 0.0029 / 0.012 ms (node), 0.0003 / 0.0016 / 0.0065 (Chromium), 0.0004 / 0.0017 / 0.0074 (WebKit); wasm 0.00025 / 0.0015 / 0.0082 for all three. Tie to 2x; irrelevant at these sizes (typed-array `.sort()` + a hash loop in JS is enough).

### Deterministic RNG (xoshiro128**, 32-bit integer ops)
| | node | Chromium | WebKit |
| --- | --- | --- | --- |
| JS, state in module variables (ms per 5M numbers) | 46 | 100 | 14 |
| JS, state in local variables | 20 | 3.3 | 3.4 |
| wasm bulk loop | 4.4 | 3.9 | 4.0 |
| JS per call, ms per 1M | 13.8 | 17.2 | 2.8 |
| wasm per call from JS (boundary included), ms per 1M | 4.0 | 4.1 | 2.4 |
Careless JS (shared mutable module state) is 3x to 25x slower than wasm; JS written with local state is on par with wasm on V8 (Chromium) and JSC, and still 5x slower on the old node V8. A JS-to-wasm call costs about **2.4 to 4 ns** (the boundary is cheap on all three engines); a sim that draws a few thousand random numbers per tick (microseconds) does not care.

### Deterministic math (only + - * /, polynomial sin/cos/atan2; ms per 1M calls)
| | node | Chromium | WebKit |
| --- | --- | --- | --- |
| Math.sin / cos / atan2 | 6.6 / 6.6 / 8.3 | 4.7 / 4.7 / 6.9 | 3.9 / 4.0 / 9.8 |
| JS polynomial sin / cos / atan2 | 2.7 / 2.9 / 2.0 | 2.3 / 2.5 / 1.9 | 4.4 / 2.6 / 3.8 |
| wasm polynomial sin / cos / atan2 | 2.5 / 2.7 / 3.9 | 4.1 / 4.2 / 3.9 | 2.5 / 2.6 / 2.4 |
| Math.sqrt vs wasm f64.sqrt | 2.3 vs 0.5 | 0.5 vs 0.5 | 0.5 vs 0.5 |
* The deterministic versions are **as fast as or faster than the built-in `Math.*`** and the **JS and wasm versions of the same polynomial give bit-identical results in all three engines** (sum checksums of 1M calls equal across engines: e.g. sin `40c44f54131337c4`), while the built-in `Math.sin/atan2` checksums differ between engines (atan2: WebKit `...772b` vs V8 `...774a`; see docs/mp/MATH_DETERMINISM.md). So **determinism does not require wasm**: any JS that sticks to + - * / sqrt and the same operation order is bit-identical everywhere. Accuracy of the polynomials: sin max abs error 6.6e-10, atan2 1.7e-6 rad (A&S 4.4.49).
* Per-call boundary: wasm `dsin` from a JS loop 3.9-7.0 ns vs `Math.sin` 4.4-7.2 ns per call.

### Size, load and start-up of the module (19,006 B, 8,175 B gzip)
Cold `WebAssembly.compile` + `instantiate` in a fresh browser (3 launches each): Chromium 0.7 to 1.4 ms, WebKit 1 to 2 ms (1 ms timer); repeated compile+instantiate: 0.25-0.5 ms (Chromium), 0.62-0.65 ms (WebKit); node 0.35 ms cold / 0.06 ms warm. The module needs no imports and no JS glue. WebKit (JavaScriptCore) runs wasm, the SIMD build validates too (`WebAssembly.validate` true in all three).

## What is NOT measured (and must not be assumed)
* iPhone/A-series numbers: all of the above is a server-class aarch64 core. Ratios between JS and wasm on JSC may differ on a phone; absolute numbers will be larger.
* WKWebView itself: the WebKit used is Playwright's Linux build (same JavaScriptCore engine family, different OS/libm/JIT build). It proves wasm is supported by JSC 26.4. **Not verified on a device:** that WKWebView in the shipped app has wasm enabled (it is on by default in WKWebView on iOS 11+; it is turned off in Lockdown Mode, which also disables the JIT, so a JS fallback is wise), nor App Review behaviour for bundled wasm (a wasm binary shipped inside the app bundle is part of the app's code like the JS; downloading new wasm after review is the grey area, same as downloaded JS).
* Gather/scatter of the real game's unit objects was approximated with synthetic objects of similar shape (12 fields); the real 'units' array includes pathing arrays and other fields (same cost class).
* `mp-core/` itself (not present yet).

## Verdict: what is worth doing in C
Measured speed alone does **not** justify C for any of these blocks:
| block | C-wasm speedup vs reasonable JS | absolute cost | worth it for speed? |
| --- | --- | --- | --- |
| state hash 50k units | 1.0x (JSC, Chromium with word hash) to 7x (naive byte loop / old V8) | 0.07 to 0.6 ms per turn | no (hash words in JS) |
| serialise objects to canonical buffer | 1.0x (same work in JS either way) | 0.012 to 0.23 ms | no, it is JS work in any design |
| command codec, 10-200 commands | 0.5x to 1.5x | 0.00007 to 0.006 ms | no |
| turn buffer sort + hash | 1x to 2x | up to 0.01 ms | no |
| RNG bulk | 1x (JS with locals) to 25x (JS with shared state) | 4 ms per 5M | only to avoid the shared-state trap |
| deterministic math | 0.5x to 1.6x vs JS polynomial; 1.4x to 3x vs Math.* | 2-4 ms per 1M | no: JS polynomials are as fast and as deterministic |
The one place with large multiples is a **big-N compute loop** (e.g. the O(N^2) `separation()` that eats 60-85% of the real sim tick, docs/mp/SIM_PROFILE.md), and the owner has ruled out porting the sim.

Reasons to still use C for the multiplayer layer (these are not speed reasons):
1. **One implementation for client and server.** The same C99 compiled to wasm (client) and natively (a future authoritative/validating server, replay verifier, desync checker) removes the "two codecs that must stay byte-identical" problem. That is the strongest argument and it applies to the **command codec, the turn buffer/canonical ordering, the state hash and the RNG** (small, stable, byte-exact, must agree across platforms).
2. **Engine-independent determinism for free:** wasm fixes float semantics (only NaN payload bits are loose) and the module is the same bytes on every device, so no one can accidentally call `Math.sin` or `Math.hypot` from it. Plain JS can reach the same bits only by discipline (safe subset in MATH_DETERMINISM.md); both work.
3. **Stable performance across engine versions:** wasm timings were flat across node 12.4 / Chromium 149 / JSC 26.4 (e.g. RNG 4.0 to 4.4 ms on all three) while naive JS varied 3x to 25x (RNG 3.3 to 100 ms, xxh32 0.065 to 0.48 ms). Useful when one of the engines is an unknown old WebView.

Cost of using wasm for these: ~19 KB (8 KB gzip) loader-free module, 0.5 to 2 ms cold start, a build step (one `zig cc` command, no node tooling), a typed-array view discipline (re-create views if memory grows) and a JS fallback path if wasm is unavailable (Lockdown Mode). Per-call boundary overhead is only 2.4 to 4 ns, so API granularity is not a performance concern.

## Recommendation
1. Write the lockstep **layer** (command codec, turn buffer, canonical ordering, state hash, RNG, fixed-point/deterministic math helpers) as C99 in `mp-core`, compiled to wasm for the client and to a native library/binary for server-side verification and tests, because of code sharing and bit-exactness, not because it is faster. Do not expect a measurable frame-time gain from it.
2. Keep the existing sim in JS. For its determinism, replace `Math.random`/`Math.hypot`/trig in sim code with the safe subset (JS polynomials or calls into mp-core), fix `dt`, and drop hit-stop from the sim clock; none of that needs C.
3. If the C layer is skipped, an all-JS lockstep layer is also viable at these sizes: hash with 32-bit words (xxh32 above), encode with typed arrays, RNG with local state; every number above is microseconds per turn.
4. The performance risk to lockstep is not the layer, it is the existing O(N^2) `separation()` (SIM_PROFILE.md): decide that separately.
