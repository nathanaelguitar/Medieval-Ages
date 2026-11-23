# Where the sim milliseconds go (real game, headless Chromium and WebKit)

Purpose: the lockstep design (input delay, turn length, how many sim ticks fit in one turn) needs the cost of one sim step of the existing JS engine, separated from rendering.
Source: ios/WebGame/index.html at HEAD bf027bf9 (skirmish engine, `update(dt)`; map 56x56). Nothing in the game was modified: all instrumentation is injected from the test driver.

## Method
* Driver `docs/mp/bench/profile_game.cjs` (Playwright 1.59, node on the Spark, aarch64 Linux). The game is opened from `file://` with `#sandbox=fra`, then the driver clears the units and spawns N (100/300/600/1000/3000) with `mkUnit`: half per team on opposite sides of the map, mix 50% man-at-arms, 25% archers, 12.5% pikes, 12.5% knights, hp raised to 1e6 so nobody dies (population stays N), both sides `amove` toward the other side; `Math.random` is replaced by a seeded generator so every engine sees the same battle.
* The game is paused (`setPaused`) and the driver calls `time += 1/30; update(1/30)` itself, 90 warm-up ticks then 240 measured ticks per N. Per-tick time is `performance.now()` around `update()` (Chromium timer granularity 0.1 ms, WebKit 1 ms, so p50/p95 are quantized; the "batch" column averages 20 ticks and is the fine-resolution figure).
* Breakdown: (a) ablation: the same ticks with `separation()` replaced by a no-op; (b) call counters on `acquire/findPath/updArrow/damage`; (c) Chromium only: CDP sampling profiler (100 us) over 200 ticks; (d) `findPath` / `acquire` micro-benchmarks on the live state; (e) render cost = 60 direct `render()` calls; (f) a 5 s free-running rAF phase (real `frame()`), giving FPS and update/render per frame.
* `update()` includes the DOM/HUD work (`refreshPanel`, `updHUD`): measured at 0.02 to 0.12 ms per tick, negligible.
Engines: Chromium 149 headless shell (V8) and Playwright WebKit 26.4 (JavaScriptCore, Linux WPE/GTK build; same JS engine family as iOS Safari/WKWebView, different OS libm and CPU).

## Caveats (read before quoting numbers)
1. The Spark was loaded (load average 20 to 30 on 20 cores, shared with other jobs) and the same sweep run twice gave up to 2x different figures for WebKit at 600 units (5.2 vs 10.3 ms mean tick). Treat every number as +-50%. The shape (what dominates, how it scales) is robust, the absolute values are not.
2. This is a fast server core, not an A-series phone. Expect a phone to be slower by an unknown factor (a planning assumption of 1.5x to 3x, NOT measured; the numbers must be re-taken on a device: the game already logs `perf fps ... update ... render` per 2 s to the native log, `PERF` in index.html, usable for that).
3. Rendering here is software 2D canvas in a headless browser: render/FPS figures are meaningless in absolute terms (a phone has GPU-composited canvas). Only the sim figures matter for lockstep.
4. Fights are artificial (nobody dies, everyone in contact); real battles have lower density on average.

## Sim step per tick (ms, 30 Hz tick = 33.3 ms budget)
| units | Chromium mean (p50 / p95) | Chromium batch | WebKit mean (p50 / p95) | WebKit batch | separation() share (ablation, Chromium / WebKit) |
| --- | --- | --- | --- | --- | --- |
| 100 | 1.0 (1.0 / 1.7) | 0.95 | 0.38 (<1 / 1) | 0.30 | 42% / 33% |
| 300 | 3.6 (3.1 / 7.1) | 2.7 | 1.4 (1 / 2) | 1.2 | 75% / 58% |
| 600 | 11.7 (11.6 / 15.5) | 7.8 | 5.2 (5 / 8) | 4.1 | 80% / 64% |
| 1000 | 34 (33 / 52) | 24.5 | 19.9 (18 / 37) | 11.4 | 77% / 59% |
| 2000 | n/a | n/a | 61 (57 / 122) | 38.7 | n/a / 84% |
| 3000 | 267 (272 / 322) | 206 | crashed the browser (see below) | n/a | 89% / n/a |
Run-to-run noise: see caveat 1; the WebKit "batch" column (20-tick averages, median of 5) is the most stable.
WebKit with 3000 units crashed the browser process in the first sweep (after the 1000-unit step), so no 3000 figure; the second sweep ran 2000 units instead.

## What dominates
* **`separation()` (crowd push) is the hot spot**: a plain O(N^2) double loop over all unit pairs (index.html ~L1914). It is 33% to 42% of the tick at 100 units and 60% to 89% from 300 up, and it is why the tick grows ~N^2 (300 -> 1000 units: x3.3 units, x9 to x12 time in Chromium). Cost per call: 1.9 ms at 300, 6.5 at 600, 18.7 at 1000, 166 at 3000 (Chromium).
* Everything else together ("tick without separation"): Chromium 0.55 / 0.68 / 1.5 / 5.7 / 23 ms at 100 / 300 / 600 / 1000 / 3000 units; WebKit 0.2 / 0.5 / 1.5 / 4.7 ms at 100 / 300 / 600 / 1000. That remainder contains per-unit `updUnit`, `combat`, target acquisition, arrows, the 1 s AI/campaign tick and the building loop.
* **Target acquisition (`acquire`, an O(N) scan per call)**: 30 / 74 / 183 / 284 / 852 calls per tick at 100 / 300 / 600 / 1000 / 3000 units. The CDP profile puts its self time at 1% to 3% of the tick; the micro-benchmark (every unit scanning every unit, unwrapped function) gives 6 / 10 / 20 / 36 / 102 us per call in Chromium, i.e. an upper bound of ~10 ms per tick at 1000 units if every call were that expensive, but the whole non-separation remainder at 1000 units is only 5.7 ms, so the real cost is at most that. It is the second candidate to become quadratic-ish, but not today's bottleneck.
* **Pathfinding (`findPath`, linear-scan open list, Map-based)**: 0.3 / 0.5 / 2.2 / 4.7 / 16 calls per tick at 100 / 300 / 600 / 1000 / 3000 units; 50 to 170 us per call on this 56x56 grid. At most ~0.4 ms per tick at 1000 units (the CDP sample shows spikes up to 8% of a tick when several paths are requested at once). Not a problem on this map size.
* Arrows/projectiles and damage: 6 to 155 `updArrow` and 2 to 39 `damage` calls per tick; negligible (<1% in CDP).
* Economy: the economy is not in the per-tick hot path in a battle (resource drop-off is per gatherer trip; the AI/economy think runs once per second). Not separately measurable in a battle scenario; no hot spot found in CDP.
* GC: 1% to 2% of ticks (CDP).

## Sim vs rendering (headless software canvas, only for orientation)
Free-running 5 s: Chromium 21.5 / 18.6 / 12.9 / 10.2 / 1.8 FPS at 100 / 300 / 600 / 1000 / 3000 units, WebKit 7.9 / 8.1 / 4.9 / 3.1 FPS. Per frame: update 0.7 / 3.1 / 8.7 / 26.5 / 254 ms vs render 34 / 38 / 53 / 54 / 258 ms (Chromium). Rendering is ~10x larger than the sim up to 300 units in this environment, and the two cross at ~1000 to 3000 units. On a phone GPU the render share will differ; do not draw conclusions.

## What this means for lockstep
* At up to ~300 units the sim step is 1 to 4 ms/tick on a fast core (3% to 11% of a 33 ms tick): even at 3x slower (phone assumption) it is ~3 to 12 ms/tick, so a 100 ms turn (3 ticks) costs ~10 to 36 ms of sim on the phone, leaving time for rendering. 300 units is feasible in lockstep as the engine stands.
* At ~600 units the tick is 4 to 12 ms (x3 on a phone: up to ~35 ms, over a 30 Hz tick budget); at 1000 units it is 11 to 34 ms on the fast core: not feasible with the current `separation()`, regardless of the network design. The fix is algorithmic (a spatial grid for the crowd push; not measured here: our Rust grid kernel experiment was abandoned before measuring), not a language change. Keeping the JS engine intact conflicts with fixing this unless the owner allows that one function to change; flag it for the ARCH decision. With N^2 scaling, "do nothing" caps a lockstep match at roughly 300 to 400 units per client.
* The sim must not depend on the frame: the engine integrates with `dt = min(0.05, frame delta)` and applies **hit-stop** (`world = dt*0.25` while `hitStopT>0`) directly to the sim clock. A lockstep client needs a fixed `dt` (e.g. 1/30) and the hit-stop must become a render-only effect.

## Determinism hazards found in the existing engine (not fixed here)
Counts of the construct in index.html (all 7,675 lines; many are in rendering/audio, so these are upper bounds for the sim): `Math.random` x39 plus `rnd(...)` x120 (a wrapper over `Math.random`), `Math.hypot` x55, `Math.sin` x68, `Math.cos` x33, `Math.atan2` x10, `Math.pow` x4, `performance.now` x51, `Date.now` x4. More `Math.random` in ships.js (14), raid.js (2), realm.js (1), trebacc.js (1).
Sim-relevant examples: unit creation `cd: rnd(0.3)`, `separation()` splits coincident units with `Math.random()` + `Math.cos/sin`, stone/treb scatter `rnd(-0.35, 0.35)`, `acquire` ties resolved by `units` array order (stable), `Math.hypot` for ranges (differs between engines, see docs/mp/MATH_DETERMINISM.md).
Also float accumulation of `time += world` and per-unit float positions: fine if every client runs the identical operations in the identical order with a fixed dt and the safe math subset.

## Files
`docs/mp/bench/profile_game.cjs` (driver), `docs/mp/bench/prof_chromium.json`, `docs/mp/bench/prof_webkit.json`, `docs/mp/bench/prof_webkit2000.json` (raw results incl. CDP top-self tables).
