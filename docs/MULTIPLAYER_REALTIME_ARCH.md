# Real-time multiplayer: architecture decision (lockstep) and the mp-core

Status 2026-11-22. Owner direction: private synchronous 1v1 (two iPhones, later browser/Android), Age-of-Empires style deterministic lockstep: synchronise COMMANDS, not state; keep the JavaScript engine;
C (wasm) for the MISSING multiplayer components; Cloudflare Workers + one Durable Object per match, D1 only for ids/results, $0. Gradual migration: port a sim system to C only when a measured divergence demands it.
Everything is behind the feature flag `mp_realtime` (default OFF, `remoteconfig.js` + worker defaults); single-player code paths are unchanged (proof in section 9).

## 1. Decision

**Deterministic lockstep through the relay (barrier: a turn runs when both seats' commands for it are in), fixed-step sim, seeded RNG, periodic state hash, host snapshot resync on desync.** It costs a few small messages per second.

Why this and not host-authoritative state streaming or server authority:

| | Lockstep (chosen) | Host-authoritative state streaming | Server-authoritative |
|---|---|---|---|
| Messages | ~10 turn frames/s per seat, 1 to 3 bytes of payload per empty turn, ~18 bytes per command (measured) | state deltas of 60-600 units at 10-20 Hz: kilobytes per second | same as streaming, plus simulating on the Worker |
| Cloudflare Free | one DO, ~20 inbound msgs/s (billed 20:1 as requests), see docs/mp/CF_FREE_TIER_MODEL.md | far more bytes and CPU per tick in the DO | the DO would run the whole JS sim (CPU-time limits, no DOM-free sim today): not $0 |
| Engine change | none to the sim; commands funnelled through one bus | the guest renders snapshots: a second render path for interpolated state | sim must run headless in a Worker: a rewrite |
| Cheating | each client sees the full state (map hack possible); a client that edits its own sim desyncs and is caught by the hash; no rule enforcement by a third party | the host can cheat freely; guest cannot | server enforces rules |
| Host disconnect | symmetric: the relay holds the turn log, either seat resumes | host loss kills the match (unless migrated) | symmetric |
| Risk | float/libm determinism across JSC and V8: **measured and fixed (section 4)** | none for sync, big for bandwidth and guest feel | cost and rewrite |

The cross-engine test that could have forced the fallback passed: with the mp-core math the same scripted battles are **bit-identical in WebKit (JavaScriptCore) and Chromium (V8)** for 900 ticks at 100, 300 and 600 units, and a live two-browser match (WebKit seat 0, Chromium seat 1) stays in sync. So the fallback (host simulates, guest sends commands and renders snapshots) is **not needed** and is only sketched in section 8 for completeness.
iPhone JSC (Apple libm) has not been measured yet: `#mpprobe` (section 10) is built to do that overnight; every replaced function is exact IEEE or our own polynomial, so it cannot depend on libm.

## 2. Audit of the skirmish engine (HEAD bf027bf9, ios/WebGame/index.html 7,675 lines + 53 other JS files; roam world excluded)

### Main loop and timing
* `frame(ts)` (L6167): `requestAnimationFrame`, `dt = min(0.05, (ts-lastT)/1000)`, **variable dt**; hit-stop dilates the sim clock (`world = dt*0.25` while `hitStopT>0`); then `time += world; update(world)`. `update(dt)` (L6086) mixes the sim (buildings, `updUnit`, `separation`, arrows, production, the 1 s `aiThink`) with camera follow, joystick, DOM panel refresh and HUD. There is no `Date.now`/`performance.now` in the sim region (L1566-3003); `performance.now` appears 51 times in UI/audio/loading code only.
* Existing tests already step it headless with a fixed dt (`time += 1/30; update(1/30)`), which is what the lockstep runner does, at 50 ms (the engine's own cap is 0.05, so 50 ms is within what single-player can already produce on a slow phone).
* Lines by area (index.html): HTML/CSS/lang 911; constants/DEFS/audio 654; **sim core (terrain, units, pathing, combat, economy, AI) 1,438**; input/commands/panel/HUD 1,091; rendering/art/tint 1,880; fog/update/frame 262; campaign 707; menus/tutorial/boot 732. Other files: 53 JS (17,307 lines total with lang_es 1,317), of which rules/units/ships/save about 4,100.

### Randomness (raw table: docs/mp/MATH_CALLS.tsv, 781 call sites with file:line and region)
| region | `Math.random` | `rnd()` |
|---|---|---|
| index.html sim region (L1566-3003, L6086-6166) | 22 | 94 |
| other sim files (gunacc, trebacc, treb, repair, imperial, enemyage, scout, monk, ...) | 2 | 17 |
| rendering / audio / loading | 17+ | 28+ |
Sim-affecting uses: unit creation `cd: rnd(0.3)` and `anim`, `sex` (L1659-1660), animal wander/bleat (L2451, 2475), `separation` coincident split (L1924), damage reactions (L2194), `orderMove` jitter (L3005), AI placement/targets (L2903, 2941, 2955-2983), spawn offsets (L1737, 2778, 2786), melee swing scatter (L2833), gun/trebuchet accuracy (gunacc.js:61, trebacc.js:28 call `root.rnd`: **simulation, not cosmetic**), village/battle generators (village.js seeds its own mulberry32 by swapping Math.random: the precedent for what mp does). Cosmetic ones inside sim functions (blood, dust, smoke, debris) also draw from Math.random.
Design: inside the sim step only, `Math.random` is swapped for the mp-core PCG32 (`PE_MP.enter/leave`), so every call site, sim or cosmetic, consumes ONE shared stream in the same order on both clients. Cosmetic calls are therefore harmless **only if their call count is identical on both clients**: the one client-dependent site found (audio pitch in `playS`, reached from the sim through `playAt`, which exits early when off-screen) now uses `PE_MP.fxRand`. The client-variation test (different zoom/camera/selection/mute) proves no other one is reached.

### Float/trig/Math determinism (measured, tests/mp/mp_math_probe.py, 200k inputs each, WebKit vs Chromium)
`sqrt`, `+ - * /`, `pow` (WebKit vs Chromium): 0 differences. `hypot` 36.5% differ (up to 2 ulp), `atan2` 17.8%, `exp` 9.5%, `log` 4.6%, `tan` 3.7%, `sin`/`cos` 0.08%, `cbrt` 46%. (Another agent's 400k-input run, docs/mp/MATH_DETERMINISM.md, also shows node-vs-Chromium differences for sin/cos/pow.)
Sim call counts: `Math.hypot` 25 in index.html's sim region + 19 in rules files; `Math.sin` 14 + 19; `Math.cos` 16 + 15; `Math.atan2` 1; `Math.log` 1; `Math.pow` 1; `Math.sqrt` 4+5 (exact). `hypot` is used for every distance/step, which is why divergence shows up within 10 to 30 ticks.
Replacement (mp mode only, flag-gated, native Math when off): `hypot(a,b) = sqrt(a*a+b*b)` in JS (+ * sqrt are exact), `sin/cos/atan2/log/exp/pow` from mp-core C (fdlibm kernels for sin/cos, argument-halved Taylor for atan, series for log/exp, binary powering for integer exponents; no libm, `-ffp-contract=off`). Accuracy vs libm: sin/cos 1.1e-16, atan2 4.4e-16, log 8.9e-16, exp 6.9e-16 relative. Wasm results are bit-identical to the native C build (tests/test_core + test_lockstep.cjs).

### Other determinism sources checked
* **Object key order of `DEFS`**: differs between clients over time (measured: the same build produced different `Object.keys(DEFS)` indices in WebKit and Chromium, because DEFS gains entries as art/modules load). A queue command encoded as an index paid the wrong cost and desynced the match. Types now travel as a 32-bit djb2 hash of the name (`nameIx`/`typeOf` in mp.js). Rule: never serialise an index into a runtime-built table.
* **Client-local sim inputs**: `formMode` (formation, read by `orderMove`) is now a command argument; the sprite-readiness wait in the training queue (`PELoad.typeReady`, L6110) is bypassed in mp (it made a unit's spawn time depend on download speed); the AI (`aiThink`) and its `LV.gather/LV.econ` bonuses are off, a human plays team 1.
* Sort stability (`sort((p,q)=>dist2...)` ties) is stable in V8 and JSC (ES2019). Map/Set iteration is insertion order. `units`/`buildings` arrays are in creation order; ids come from one global `uid++` shared by units and buildings (deterministic when the sim is). Resources have no id: referenced by array index, which never reorders (dead ones stay).
* `u.cd`, `anim` and other timers are float accumulations of a fixed step: exact IEEE in both engines.

### Pathfinding, combat, economy, AI
`findPath` (L1835) is a grid A* with a linear open list and Map-based sets; no randomness; 50 to 170 us per call on the 56x56 map (docs/mp/SIM_PROFILE.md). Movement is `stepMove`/`steerMove` + `separation()` (the O(N^2) crowd push, L1914). Combat is `acquire/combat/damage/updArrow` (+ gunacc/trebacc scatter from the RNG). Economy is per-gatherer trips (GATHER_RATE*dt) plus building queues; the AI is a 1 s timer. Skirmish population ceiling is 60 per team (L1746): **a real 1v1 never exceeds ~120 units**, so the 100-unit rows below are the realistic ones and 600 is a stress test.

### Command entry points (every place a player changes the sim; `team 0` is hard-coded in 225 places, see section 7)
| command | functions (file index.html unless noted : line) | mp-core command |
|---|---|---|
| move / formation | `tap` L3306 -> `orderMove` L3004 (+`formSlots` L1219 reads `formMode`), `queueOrders` L3257, joystick L3564 | `move`, `amove` |
| attack unit/building | `tap` L3279-3283 (`u.order={type:'attack'}`) | `attack` |
| gather | `setGather` call sites L3288, 3297; `claimFree` L3242 | `gather` |
| build / place | `tryPlace` L3092 (callers L3214, 3464, 3474), `assignBuild`, wall/gate/stakes: `approveWall` L3077, `rotGate` L3033, `rotStakes` L3045 | `build` (single footprint; walls/gates/stakes: not yet) |
| train / queue | `tryQueue` L2721 (panel L3779), `cancelQueued` L2759 (L3760), `toggleRepeat`/`setRepeat` (L3764, 4004) | `queue`, `cancelq`, `repeat` |
| research / age up | `tryAge` L2698 (L3778), imperial.js `PE_IMP.tryAge` | `age` (research: via `queue` of the tech type) |
| rally | `tap` L3234-3253, L3262-3266 (`b.rally`) | `rally` |
| garrison / ungarrison / ram crew | `garrisonInto` L3171, `boardInto` L3173, `crewRams` L3176, `ungarrison` (L3769) | `garrison`, `ungarrison` (ram boarding: not yet) |
| stance | `setStance` L1259 (panel L3757) | `stance` |
| delete | `delSel` L3944, `requestBuildingRemoval` L3933, `destroyBuilding` L3921 | `del` |
| repair | `repairTap` L3205/3244, `assignRepair` L2574, `callRepairers` L3776 | `repair` |
| ground attack | `attackGround` L3194 (L3203) | `ground` |
| tower/TC focus | `tap` L3281 (`b.focus`) | `focus` |
| market | `tradeMarket` L1793 (L3774) | `trade` |
| sheep lead, hero/knight charge, formation key, control groups, selection | local or niche | selection/groups/camera stay local; sheep lead and knight charge: not yet |
They can all be funnelled through ONE bus: each handler already calls a team-agnostic mutator (`orderMove`, `setGather`, `assignBuild`, `tryQueue`, `tryAge`, `setStance`, `mkBuilding`+`pay`); `PE_MP.apply` calls those by id for the command's seat. The UI change is: when `PE_MP.on`, a handler calls `PE_MP.cmd(...)` instead of mutating, and the sim applies it at its turn (for both seats, including the sender).

### Team-asymmetric rules inside the sim (65 `team===0 / team===1` sites in L1566-3003, listed in docs/mp/MATH_CALLS.tsv's neighbourhood by grep; the ones that change the SIM)
`LV.gather` multiplies team 1's gathering and `aiThink` adds team 1 income (both neutralised: `LV` set to gather 1, econ 0, AI off); `repeatTick` ran only for `b.team===0` (now per building, neutral in single-player where only team 0 can set Repeat); `ageBanner/advanceAge/refreshPanel` run only for team 0 (cosmetic); `tryQueue`/`tryAge`/`cancelQueued` toasts and sfx are team-0-only (cosmetic, local); `checkEnd`/`end` are team-0-centric (replaced by the mp `end()`: winner seat, no unlock/rating/review/save clear); `voice()` only for team 0; the AI repair path (`aiRepair`) is team 1 only (off with the AI). The rest of the 65 are selection/panel/UI feedback.

### State that is NOT in the sim
`selection`, `groups`, camera (`camX/camY/zoom`), `placing`, `bPage`, `repairPick/garrisonPick/groundPick/queueBuild`, panel/DOM, toasts, `stains/parts/texts/corpses`, fog (none in skirmish; `FOG` null), audio, sprite loading state, hit-stop. Sim state that is easy to forget: `MKT` (market prices; in the hash), `ai` timers, `LV`. Each client keeps its own selection/camera; commands carry ids, never selections.

### Save/load
`PE_SAVE.serialize()` (save.js) already emits a full plain-JSON snapshot: meta (civs, ages, resources, popCap, `time`, `uid`, `ai`), terrain planes, resources (by index), buildings, units (with references encoded as ids), arrows. `hydrate` is all-or-nothing and does not consume the random stream. **It is used unchanged for resync**: 15 KB gzip for a 60-unit skirmish (about 15 chunks of 1 KiB), and after hydrate both browsers' hashes agree again (live test). Not covered by it (and not needed for the skirmish today): `MKT` prices when they have moved, `stains`, particles; add `MKT` to the snapshot before enabling the market in multiplayer.

### Hooks usable by a headless harness
`started`, `paused`, `update(dt)`, `time`, global `units/buildings/resources/res/popCap/AGE/uid/arrows`, `mkUnit/mkBuilding/tryQueue/...`, `PE_SAVE`, `#sandbox`, `?spawn=` (devspawn.js), `PERF` log through `webkit.messageHandlers.oelog`, `advanceAge`. The harness drives the real `update()` with a fixed step; nothing in the game was modified for it except the guarded gates below.

## 3. Benchmarks (tests/mp/mp_harness.py bench; raw JSON in docs/mp/bench_*.json)
Sim step = the real `update(0.05)` (includes its DOM/HUD refresh, measured at 0.02 to 0.12 ms) plus the scripted command log, headless, on the Spark (20 cores, loaded: +-50% noise; same caveat as docs/mp/SIM_PROFILE.md). AI on in these runs. 400 ticks (20 s of game) from the same seeded start; "mp math" = with the mp-core replacements swapped in.
| units at start | engine | native Math: mean / p50 / p95 / p99 / max (ms) | mp math: mean / p50 / p95 / p99 / max |
|---|---|---|---|
| 100 | WebKit | 0.78 / 0 / 2 / 6 / 43 | 1.07 / 1 / 3 / 9 / 48 |
| 100 | Chromium | 0.80 / 0.4 / 2.2 / 5.4 / 30 | 0.94 / 0.5 / 2.4 / 5.9 / 42 |
| 300 | WebKit | 2.17 / 1 / 5 / 11 / 105 | 2.07 / 1 / 5 / 12 / 75 |
| 300 | Chromium | 2.99 / 1.8 / 7.4 / 12.1 / 89 | 2.43 / 1.9 / 4.8 / 8.9 / 49 |
| 600 | WebKit | 5.60 / 4 / 10 / 24 / 186 | 4.49 / 4 / 9 / 16 / 109 |
| 600 | Chromium | 12.0 / 10.6 / 23.3 / 42.5 / 198 | 12.3 / 10.0 / 29.7 / 41.8 / 146 |
(WebKit's timer is 1 ms resolution here, so p50/p95 are quantised; means are reliable. Unit counts fall during the battle: ~57, ~155 and ~335 at the end.)
* The mp-core math costs about 0 to +0.3 ms per tick at 100 units (a wasm call per sin/cos/atan2/random is not free) and is within noise at 300/600.
* A 100 ms turn is 2 ticks: at the realistic 60 to 120 units that is 1 to 3 ms of sim per turn on a desktop core; the 50 ms tick budget is exceeded only by the rare max spikes (GC, first-time path work), which the barrier absorbs as a short stall. At 600 units the Chromium mean (12 ms) is already a quarter of the budget, so a phone (assumed 1.5x to 3x slower, NOT measured) would be near it: the crowd push `separation()` is O(N^2) and is 33% to 89% of the tick from 100 to 3000 units (docs/mp/SIM_PROFILE.md): it is the first port candidate if unit counts rise, not before.
* Command rates: the scripted 600-tick replay carries 75 commands (2.5/s, mixed types); a human RTS player is 1 to 5 commands/s in bursts. Hash cost (docs/mp/HASH_COST.txt, noisy): `PE_MP.hash()` takes 0.03 ms at 106 units and 0.11 ms (WebKit) / 0.34 ms (Chromium) at 606 units, once per second.
* **iPhone numbers are pending** (probe in section 10).

## 4. Determinism results (tests/mp/mp_harness.py trace/compare, tests/mp/mp_replay.py)
Same seed, same command log, fixed 50 ms step, AI on, hash of every unit/building/resource/stock/arrow/clock each 10 ticks, exact-bits and quantised (1/256):
| comparison | result |
|---|---|
| WebKit vs WebKit (same engine, two runs, native Math + seeded RNG only inside the step) | identical for 600 ticks, 100 units |
| Chromium vs Chromium | identical |
| WebKit vs Chromium, native Math | first exact-bit divergence at tick 30, first visible divergence (path length / building timer) at tick 220 (100 units, all later state different); at 300 and 600 units the first differing hash is tick 10 |
| WebKit vs Chromium, mp-core math | **identical at every sampled tick: 100 units x 600 ticks, 300 units x 900 ticks, 600 units x 900 ticks** |
| client variation (zoom 2.3, camera moved, 5 enemy units selected, muted) | identical to the baseline: nothing client-local leaks into the sim |
| live: WebKit seat 0 + Chromium seat 1 through a relay, commands from both seats, the game's own rAF loop | no desync; ~40 common hash turns equal |
| same, 10% packet loss + duplication + reordering with retransmission | equal (~50 hash turns) |
| local corruption on one side | detected on both sides within 2 hash turns; host snapshot resync (15 KB, 15 chunks) restores agreement; ~15 more hash turns equal |
| match start from a host snapshot (guest loaded a different world, level and unit set) | hashes equal immediately after the snapshot (9.6 KB gzip, 10 chunks) and for the following turns |
| resync with a repair order in progress and Repeat production on (host also loads its own snapshot) | no desync afterwards, equal hashes |
| relay mode (barrier relay merging per-turn payloads, docs/mp/PROTOCOL.md) | equal |
| the `#mpprobe` page, full plan (6 battles incl. 600 units with hydrate between runs), WebKit and Chromium (docs/mp/probe_*.json) | math tables: native hypot/sin/cos/atan2/exp/log differ, every `mp_*` function bit-identical; battle hashes with mp-core math identical at every sampled tick, 100/300/600 units |
Divergence finder: `python3 tests/mp/mp_replay.py diverge <replay> --a webkit --b chromium --native` reports the first differing tick, the subsystem (positions / hp+cooldowns / buildings / economy / rng+clock) and the entity and field. On the recorded replay with native Math it names **tick 19, subsystem positions, unit 23, field `x`: 16.959052020985286 (WebKit) vs 16.95905202098529 (Chromium)**, a one-ulp difference from `Math.hypot` in `stepMove` that, left alone, grows into the visible divergence at tick ~220.
iPhone JavaScriptCore: pending the probe (it shares an engine family with Playwright WebKit but uses Apple's libm; the replaced functions do not touch libm).

## 5. The mp-core (C99 -> wasm32, `mp-core/`)
`mp_core.c` / `mp_core.h`: portable C99, no libc, no malloc, static memory (720 KB fixed wasm memory, of which the turn ring is 64 turns x 4 seats x 480 B and the snapshot buffer 128 KiB). `mp_core.wasm` is committed (22,108 bytes, 7,954 bytes gzip; `mpcore_wasm.js` 29.5 KB / ~10.5 KB gzip); `ios/WebGame/mpcore_wasm.js` carries it as base64 so it loads without `fetch` (works from `file://` in WKWebView; the probe measures load time). Toolchain: zig 0.15.2 `zig cc -target wasm32-freestanding -O2 -ffp-contract=off -fno-builtin -nostdlib` (a single tarball, no root; `mp-core/build.sh`, `ZIG=/path/to/zig`). Also builds natively for the tests and a future server.
Components:
* **Turn buffer / runner** (`mp_run_init/poll/tick_done`, `mp_turn_next`): ring of per-seat per-turn command bytes, idempotent `put` (duplicate = ignored, different bytes for the same seat+turn = CONFLICT), a command is applied at most once (per-seat applied-id watermark), turns before the input delay are implicitly empty, runner flags WAIT / TICK / TURN_START / PACKET, stall timer.
* **Input-delay scheduler**: `mp_sched_delay(rtt, jitter, turn_ms) = clamp(ceil((rtt/2 + 2*jitter)/turn_ms) + 1, 2, 8)` turns; changed in play by the reserved command `MP_CMD_DELAY (255)` handled inside the core so every seat switches at the same turn (gap turns filled empty).
* **Command codec**: command = u8 type, varint id (per seat, strictly increasing), u8 argc, zigzag-varint int32 args (coordinates as round(v*256)). Turn payload = varint ncmd + commands (<= 480 bytes). Peer packet (P2P/tests): `'M', ver<<4|kind, epoch, seat, varint turn, payload, crc16`; kinds TURN, HASH, SNAP, PING, PONG. Relay mode (`mp_run_relay(1)`): `mp_payload_take/in/get` expose just the opaque payload for docs/mp/PROTOCOL.md's TURN/TURNS frames; **a seat's own commands come back from the relay's TURNS record** (the relay may have emptied a payload: cmdSeq rule, ignored resend; the sender then does not apply it either, tested), the relay owns the delay (`MP_CMD_DELAY` is ignored), `mp_payload_get(turn)` re-sends our payload after a reconnect, and `mp_run_relay_resume(turn, expect, epoch)` continues after a snapshot load (nothing is filled: the relay replays real payloads).
* **State hash**: two 32-bit lanes (FNV-1a style bytes + fmix32), fed from the f64/i32/byte scratch buffers the JS side fills (exact bits or quantised); CRC32.
* **Deterministic RNG**: PCG32 (XSH-RR), 64-bit seed, explicit save/restore (state, inc, call count), exposed to the sim as `Math.random` while stepping (`mpRand`). The call count is in the state hash.
* **Deterministic math**: `mp_sin/cos/atan2/log/exp/pow/hypot` (section 2).
* **Desync detector**: per-turn hash ring per seat, first bad turn and seat.
* **Snapshot framing**: seal/chunk (1 KiB, CRC32 per packet and over the whole), reassembly bitmap with duplicate/out-of-order tolerance, missing-chunk query, epoch + `mp_run_seek(turn, epoch)` to resume.
JS glue (`ios/WebGame/mp.js`, ~330 lines): instantiates the wasm, swaps `Math.*` while stepping, maps the 19 named commands onto the engine's own mutators, fills the hash buffer, runs the turns, snapshot pack/apply (PE_SAVE + gzip), relay-mode helpers. No lockstep logic is duplicated in JS.

### Tests (all green on the Spark)
`mp-core/test/test_core.c` (hash/crc/rng/math vs libm/packet validation), `mp-core/test/test_lockstep.cjs` (two wasm instances over a link with 15% loss, 20% duplication and reordering: 1,795 commands applied identically, none twice, delay change applied by both, desync detected, snapshot reassembled with loss, relay mode with emptied payloads, duplicate TURNS and resends, a 24-argument command (the maximum, `MP_MAX_ARGS`) decoded intact and a 25-argument one refused, **wasm math bit-identical to the native build**), `tests/mp/mp_harness.py`, `tests/mp/mp_math_probe.py`, `tests/mp/mp_replay.py` (record/verify/diverge), `tests/test_mp_lockstep.py` (two real browsers), `tests/test_mp_probe_flag.py` (dormancy), `tests/mp/run_probe.py` (`#mpprobe`), and the recorded replay `tests/mp/replays/skirmish_100u_600t.json` (75 commands, per-tick subsystem hashes) that `test_mp_replay` re-plays in WebKit and Chromium.

## 6. Wire protocol (with the relay of docs/mp/PROTOCOL.md; mp-worker/ implements it)
* **Tick 50 ms (20 Hz), turn = 2 ticks = 100 ms**, default input delay 2 turns (200 ms) plus the one-way trip; `mp_sched_delay` raises it from the measured RTT (relay `welcome.turnMs` is advisory; set it to 100). 10 TURN frames per second per seat, each with a 1-byte payload when idle (+ the frame header of PROTOCOL.md section 4: ~19 bytes), ~18 bytes per command. Inbound to the DO ~20 messages/s for two seats (counts 20:1 toward the free request quota, docs/mp/CF_FREE_TIER_MODEL.md).
* **Step 0, match start**: the two clients load their own worlds (different random terrain/trees, level, civ picks), so the host sends a **start snapshot** (PE_SAVE + gzip, framed by `mp_snap_*`, forwarded by the relay as a SNAPSHOT frame at turn 0, the same frame as the desync snapshot) and the guest `snapshotApply(0, epoch)`; the host applies its own snapshot too. The lobby `ready.info` also carries `PE_MP.fingerprint()` (hash of sorted DEFS keys + build version + mp-core version): the host refuses to start if the two differ (two different builds, or DEFS registered differently). Verified live (guest loaded a different world and level, hashes equal after the snapshot and for the next 5 s of play); size in the test log, ~15 KB gzip. docs/mp/PROTOCOL.md currently sends snapshots only on desync/log gap: the relay needs to accept a SNAPSHOT at `start` (`snapshot_req reason:"start"`).
* **Turn payload** = the mp-core payload (`mp_payload_take` after a `MP_R_PACKET`; `cmdSeq` = `mp_payload_cmdseq`). Both clients feed every TURNS record to `PE_MP.turns([{n,host,guest}])`; the runner applies seat 0 then seat 1 (the relay's order) at the start of turn n and then runs the turn's 2 ticks. Both seats run the same code on the same bytes, including the sender.
* **State hash**: every 10 turns (1 s), 8 bytes (`lo`,`hi` LE) of the state after applying turn `hashTurn = n-1` (computed at the turn boundary before turn n's commands). The relay compares bytes only.
* **Idempotent commands**: (1) per-seat strictly increasing command ids; the core never applies an id twice even if a reconnecting client re-sends an old packet; (2) the relay drops a payload whose `cmdSeq` is not greater than the last accepted one and keeps the turn (empty); (3) `mp_tb_put` of the same seat+turn is a no-op if identical, CONFLICT if different. Reconnect therefore cannot duplicate a command.
* **Reconnect / resume**: the bearer token is the resume token; the client sends `ack` = last applied turn, the relay replays the log after it exactly once (PROTOCOL.md section 6). The sim simply stalls (barrier) while a seat is missing; `PE_MP.stallMs()` feeds the "waiting for opponent" overlay.
* **Disconnect rules**: a seat offline during play: the barrier holds, the other seat may run ahead at most 32 turns; after 60 s the relay ends the match with a forfeit for the absent seat (`forfeit_disconnect`); a connected seat that stops submitting is `forfeit_stall`. Host and guest are symmetric (the relay holds the log); the host is special only as the snapshot authority.
* **Desync recovery**: relay compares hashes -> `desync{turn}` -> asks the host for a snapshot. The host holds at a turn boundary (`PE_MP.hold`, `atBoundary()`), `snapshotPack()` -> frames, guest `snapshotApply(turn, epoch)`, both `seek(turn, epoch)` (epoch+1 drops in-flight packets of the old timeline). Verified in the live test. More than 3 desyncs or no snapshot in 15 s ends the match.
* **Result reporting**: both clients send `end{winner}` on `end()`/resign; first valid report wins (relay writes one D1 row). Resign is the `resign` command (applied in the sim so both see it at the same turn).
* **Pause**: there is no in-match pause in a lockstep 1v1 (no one can freeze the other); the menu is an overlay while the sim keeps taking turns (or a "request pause" command, not implemented).
* Peer packet kinds in `mp_pkt_in` (P2P/tests) and `mp_payload_*` (relay) are two transports of the same payload; only one is used per match.

## 7. Exact list of code changes in the game (all behind `PE_MP.on`, which only `PE_MP.init` sets)
Done (index.html, every edit is a guard that is false in single-player):
1. `<script src="mpcore_wasm.js">` and `<script src="mp.js">` after save.js (dormant files).
2. `frame()` L6178: `if(window.PE_MP&&PE_MP.on)PE_MP.frame(dt);else{time+=world;update(world)}`.
3. `update()` L6155 area: `else if(!(window.PE_MP&&PE_MP.on))aiThink()` (a human plays team 1).
4. L6110: the production sprite-wait gate is skipped in mp.
5. `playS` L1526: audio pitch uses `PE_MP.fxRand` when present.
6. A loader for `#mpprobe` (file:// or localhost, or the native DEBUG launch argument) that writes `<script src="mpprobe.js">`.
7. `remoteconfig.js` + `telemetry-worker/src/config.js`: `mp_realtime: false`.
8. ios/OEWebGame.m: DEBUG-only `-mpprobe` launch argument sets `window.OE_MPPROBE` and enables an `oefile` handler (Documents/mpprobe.json).
Still to do (client/UI agent):
9. **Local team**: introduce `LT` (0 in single-player) for the 225 hard-coded `team===0 / selUnits(0) / res[0] / AGE[0] / pay(0,...)` sites in the UI/render regions (L3004-5975), so seat 1 can play team 1. Mechanical; keep `LT=0` default so single-player and every existing test are unchanged.
10. Route each command site in section 2's table through `PE_MP.cmd(name, payload)` when `PE_MP.on` (ids not objects), keep the immediate local feedback (ping/sfx/toast).
11. Split `update(dt)` so camera follow/joystick/panel refresh run per render frame, not per 50 ms tick, and interpolate drawn positions between the last two sim states (today units move in 20 Hz steps and the camera follows at 20 Hz in mp).
12. Make hit-stop and screen shake render-only (already: `PE_MP.frame` is passed the raw dt).
13. Lobby/connect UI, the relay client (WebSocket) that calls `PE_MP.turns`, `onPayload`, `onHash`, snapshot send/receive, "waiting for opponent" overlay, result screen, `mp_realtime` flag check.
14. Commands not yet bus-ready: walls/gates/stakes placement, ram boarding, sheep lead, knight charge, monastery/monk heal, hero abilities, Imperial research via `PE_IMP` (queue of the tech type works if `tryQueue` accepts it); add as needed. Selection/groups/camera stay local.
15. Snapshot: include `MKT` before enabling the market.

## 8. Cheating, trust, and the migration paths
* Lockstep trusts clients with the full state: **map hack / seeing the enemy is possible** (fog does not exist in skirmish today, so nothing is hidden anyway), a modified client that changes its own sim desyncs and is flagged by the hash, but it cannot be told apart from an honest desync by the relay; a client can send illegal commands (spend resources it does not have, order units it does not own): every honest client rejects them identically in `PE_MP.apply` (ownership and affordability are checked there), so they are ignored consistently, not exploited. Result reporting is trust-based among friends (first valid `end` wins; hardening: require both seats to agree, or compare the final state hashes).
* Rate limits and size limits are on the relay (4 KiB per message, 384 KiB snapshot).
* **Migration to server authority later**: the command log + seeded RNG + fixed step is exactly the input a server needs. Run the same sim headlessly in a Worker/container (needs the sim factored out of `update()`; the replay runner is the prototype) and have clients send commands and render a stream of hashes/snapshots; the C core and the replay format do not change. The Durable Object can also hold the log today for spectators/replays.
* **Fallback if determinism ever breaks** (not needed): the host simulates, the guest sends the same command packets and renders snapshots (`PE_SAVE.serialize` at 5 to 10 Hz, interpolated); the relay and the command bus are reused as they are.

## 9. Proof that single-player is untouched (and that an mp match cannot touch single-player data)
While `PE_MP.on`, `PE_MP.init` replaces `autosaveNow`, `PE_SAVE.autosave` and `end()` (restored by `PE_MP.stop`): an mp match never writes the Continue save, never clears it, never unlocks a level, never updates the rating, never fires the review prompt or the single-player telemetry events; it reports `{winner: seat, why}` through `onResult`.
`tests/test_mp_probe_flag.py` (WebKit and Chromium, normal launch): `PE_MP.on` false, wasm not fetched, `Math.sin/hypot/atan2/random` are native, the AI path is live, `time` advances through `update()`, `mp_realtime` is false, no `mpprobe.js` request, no page errors. The regression suites (tests/unit/run_all.cjs 30 files, test_remote_config, test_errors, test_continue, test_save, test_imperial, test_roam_civ_picker, test_dev_switches_native, test_gun_accuracy, test_repeat_production, test_repair) were run on a fresh archive of HEAD 5c53b601 with these changes applied: docs/mp/REGRESSION_RUN.txt. All pass; **test_save printed `FAILED: 1` twice when run inside the sequential regression script (under load from other jobs) and `ALL PASSED` when run alone, four times (once at nice 19), and on the unmodified baseline; its output was not captured on the failing runs, so the cause is not established** (it compares a live world with a hydrated copy and the AI draws from the unseeded Math.random; see the note at the end of this doc). The sequence is re-run with full logs before the owner relies on this.

## 10. The iPhone probe (`#mpprobe`)
`ios/WebGame/mpprobe.js` runs by itself (no taps) and prints one JSON line per stage plus `MPPROBE_DONE <json>`: (a) the Math tables for the engine and the mp-core functions (200k inputs, checksum + first 24 raw bit patterns), (b) wasm size/load time and SIMD/bulk-memory/sign-ext support, a crude JIT indicator, (c) the scripted battle at 100/300/600 units in both modes with hashes every 20 ticks and per-tick ms (mean/p50/p95/p99/max) and (d) it stops itself. It never touches saved games (autosave stubbed, `PE_NOTEL` forced) and loads only with `#mpprobe` on file:// or localhost or the native DEBUG argument. `tools/mp/ios_probe.sh` builds from a git-archive snapshot of HEAD (release/, xcodegen, Debug, team YPHP5T7N84, next build number), installs, launches with `--console`, waits for `MPPROBE_DONE` (10 min), and pulls Documents/mpprobe.json; `tools/mp/compare_ios.py` writes docs/mp/IOS_VS_SPARK_DETERMINISM.md from the iPhone log and the Spark runs (`tests/mp/run_probe.py`). The overnight run is authorised by the owner; the scripts have NOT been run against the phone.

## 11. Porting ledger (gradual migration to C; port only when a measured divergence demands it)
| system | status | divergence evidence | performance |
|---|---|---|---|
| RNG (`Math.random`/`rnd`) in the sim | JS call sites unchanged, **stream from C** (PCG32) | native `Math.random` is unseeded: two runs diverge at tick 1 | 85 draws per tick at 100 units; included in the 0 to +0.3 ms/tick |
| `Math.hypot` | JS, `sqrt(a*a+b*b)` (exact ops) | WebKit vs Chromium 36.5% of results differ (2 ulp); first state divergence tick 19 unit 23 `x` | faster than native `hypot`; no wasm call |
| `Math.sin/cos/atan2/log/exp/pow` | **C/wasm** | sin/cos 0.08%, atan2 17.8%, exp 9.5%, log 4.6% differ; amplified into path/timer divergence by tick 220 | wasm call per use; sim step 0.8 -> 1.0 ms at 100 units (WebKit), unchanged within noise at 300/600 |
| movement (`stepMove`, `steerMove`, `followPath`) | JS with deterministic math | bit-identical WebKit/Chromium 900 ticks at 600 units | `updUnit` ~1.5 ms/tick at 600 units (SIM_PROFILE) |
| pathfinding (`findPath`) | JS | no divergence found (pure +,-,*,/, integer grid) | 50-170 us/call; port only if profiling at higher unit counts asks for it |
| combat/targeting/projectiles (`acquire`, `combat`, `damage`, `updArrow`, gunacc, trebacc) | JS with deterministic math + seeded RNG | no divergence found | `acquire` 1-3% of tick |
| crowd push `separation()` | JS | none (deterministic) | **the hot spot: 33% to 89% of the tick, O(N^2)**: first C/wasm candidate (spatial hash) when unit counts exceed ~300; not needed for a 60-per-team skirmish |
| economy / production queues | JS | none | negligible |
| AI (`aiThink`) | JS, disabled in mp (a human plays) | n/a | n/a |
| turn buffer, codec, hash, desync, snapshot framing, runner | **C/wasm** (new) | n/a | codec for 200 commands is microseconds; hash 600 units ~0.3 ms (docs/mp/C_WASM_VS_JS.md for JS-vs-wasm of these blocks) |
| rendering, UI, animation, audio | JS, untouched | not part of the sim | |
Candidates for later C/wasm kernels, in order: `separation()` (O(N^2) to O(N) with a grid), then the per-tick `acquire` scans, then `findPath` if maps grow. Each would be validated by the replay suite (hash sequence must be unchanged for the integer-exact parts, or re-recorded once with a documented reason) and the before/after bench above.

## 12. Open issues / blockers
* No iPhone measurement yet (probe built, not run). Phone sim cost and Apple libm behaviour are unverified.
* The seat-to-team UI refactor (item 9) is the biggest remaining piece of client work.
* The sim steps at 20 Hz and the game renders the last stepped state: unit motion looks like 20 fps without render-side interpolation (and camera follow/joystick run at 20 Hz too); item 11 (split `update`) plus a render interpolation pass is needed for a polished feel.
* The snapshot does not yet include market prices; a 100-ms turn at very high unit counts (600+) may not fit a phone's tick budget (algorithmic fix: `separation()`).
* The wasm file is committed as a binary plus base64 JS; rebuild with `mp-core/build.sh` (zig) and re-run the tests when `mp_core.c` changes.
