# Math determinism across JS engines (measured)

Question: can a deterministic-lockstep sim call `Math.sin/cos/atan2/pow/exp/...` and expect the same bits on every device?
Answer: **no**. Only `+ - * /`, `Math.sqrt`, `Math.fround`, `Math.floor/ceil/trunc/abs/min/max` and integer ops are bit-identical everywhere.
Everything transcendental differs between engines, and even between two versions of the same engine.

## Method
`docs/mp/bench/mathgen.js` (same script in every engine): 400,000 inputs per function from a fixed xorshift32 stream
(angles mostly in [-2pi, 2pi] with 20% in [-1000, 1000]; atan2/hypot args in [-100, 100]; pow base 0.01..10, exponent -5..5; exp in [-20, 20]).
Every result is written as raw float64 bits and compared with `Object.is` (bit-exact). Driver: `docs/mp/bench/mathdet.cjs`.
Run on the Spark (aarch64 Linux), engines: node 22.14 (V8 12.4), Playwright Chromium headless shell (V8, Chrome 149), Playwright WebKit 26.4 (JavaScriptCore, Linux build),
Playwright Firefox 148 (SpiderMonkey).

## Result: number of inputs (of 400,000) whose result differs in at least one bit
| function | node vs Chromium (V8 12.4 vs Chrome 149 V8) | node vs WebKit (JSC) | Chromium vs WebKit | Chromium vs Firefox | max error between engines |
| --- | --- | --- | --- | --- | --- |
| sin | 12,940 (3.2%) | 12,931 | 287 | 12,559 | 1 ulp |
| cos | 12,924 (3.2%) | 12,905 | 281 | 12,357 | 1 ulp |
| tan | 4,207 | 13,589 | 14,666 | 0 | 1 ulp |
| atan2 | 350 | 71,057 (17.8%) | 71,063 | 0 | 1 ulp |
| pow | 39,265 (9.8%) | 39,265 | 0 | 0 | 1 ulp |
| exp | 216 | 39,072 (9.8%) | 39,082 | 0 | 1 ulp |
| log | 2 | 7,788 (1.9%) | 7,786 | 0 | 1 ulp |
| hypot | 0 | 146,222 (36.6%) | 146,222 | 146,288 | 2 ulp |
| sqrt | 0 | 0 | 0 | 0 | exact (IEEE correctly rounded) |
(Also measured: asin, acos, sinh, cbrt, log2, expm1: all differ somewhere between engines; sqrt is the only exact one. Raw table: `docs/mp/bench/math_compare.json`.)

## What this means
* A desync from one differing ulp is fatal in lockstep: any position that feeds a comparison or a hash will diverge after a few ticks.
* The differences are not only iPhone vs Android: **node and Chromium (both V8) disagree with each other** (different V8 versions), `pow` differs between node's V8 and
  *every* other engine, and `Math.hypot` (used all over the existing game: `Math.hypot(dx,dy)` for distances) differs by up to 2 ulp between V8 and JSC/SpiderMonkey.
  So even "all players on Chromium" is not safe across browser versions.
* Caveat: the WebKit measured here is the Linux/glibc build; iOS JavaScriptCore calls Apple's libm, which we could not run in this environment (no device automation).
  The iPhone can only differ more, never less, from this table. Treat iPhone-vs-Android as "will differ" until measured on a device.
* The existing JS engine already uses `Math.random`, `Math.hypot`, `Math.sin/cos` inside the sim (see docs/mp/SIM_PROFILE.md "determinism hazards"), so it is not lockstep-safe as is.

## Verified: deterministic replacements are bit-identical in all engines
A polynomial `sin`/`cos` (range reduction + degree-13 Taylor, error 6.6e-10) and `atan2` (A&S 4.4.49, error 1.7e-6 rad) written with only `+ - * /`, run 1M times in node, Chromium and WebKit, in plain JS and as C compiled to wasm:
all six combinations give the same checksum bits (e.g. sin sum `40c44f54131337c4`), while built-in `Math.atan2` gives `...774a` in V8 and `...772b` in JSC on the same inputs. They are also faster than `Math.*` (2-4 ms vs 4-10 ms per 1M calls).
Details and code: docs/mp/C_WASM_VS_JS.md, `docs/mp/bench/c/`.

## Safe subset for a lockstep sim
1. Integers (int32 via `|0`, `Math.imul`) and fixed-point arithmetic.
2. Floats only through `+ - * /` and `Math.sqrt` (+ `Math.fround`, floor/ceil/abs/min/max). No FMA exists in JS, wasm (non-relaxed) or default C builds with `-ffp-contract=off`.
3. Replace `Math.hypot(x,y)` with `Math.sqrt(x*x+y*y)`; replace `Math.random` with a seeded integer PRNG (xorshift32 / PCG32); replace sin/cos/atan2/pow/exp with
   table lookups or a deterministic implementation compiled to wasm (see docs/mp/C_WASM_VS_JS.md): wasm has fully specified float semantics (only NaN bit patterns are loose), so the same wasm binary gives the same bits on V8, JSC and SpiderMonkey.
4. Never put floats directly into the state hash unless every producer is in the safe subset; hash quantized integers.

## Reproduce
`node docs/mp/bench/mathdet.cjs run <node|chromium|webkit|firefox>` then `node docs/mp/bench/mathdet.cjs compare` (needs playwright; paths in the script point at the Spark).
