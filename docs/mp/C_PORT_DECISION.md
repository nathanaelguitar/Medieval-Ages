# Port more game systems to C? Decision from a cross-engine per-turn hash run

Measured 2026-11-26 on the guest VM. No game file changed; this is a measurement, not a port.

## Setup

`tools/mp/hash_cross_engine.py` starts two fresh pages, Chromium seat 0 and WebKit seat 1, through the real
path: `PE_MP.load()`, `PE_MP.init({seats:2, seed:20261126, tpt:2})`, then one 8298-byte `snapshotPack()`
applied to both pages with `snapshotApply(0, 1)`. Both pages run the same script inside `PE_MP.sim()` and
call `update(0.05)` 720 times: 6 swordsmen and 3 archers ordered 55% of the way to the enemy Town Center
through the real `PE_MP.encode('move')`/`PE_MP.apply()` handler, then at turn 223 a squad of 6 swordsmen and
3 archers created beside them with attack orders on both sides. Villagers gather throughout.

The run was not trivial: the squad travelled 24.97 tiles on a 5-waypoint A* route, up to 3 arrows were in
flight, the defenders fell from 720 to 121.2 HP with 6 of 9 dead, and each page made 25342 mp-core draws.

The start world is pinned as base64 inside the tool, because the load-time world is built from native
`Math.random` and otherwise differs per run. `--live-world` packs a fresh world; `--capture` prints one.

## Result

361 turns compared, 0 differing, first divergent turn: none. No page errors. Three consecutive runs
reproduced these hashes exactly, so the result is repeatable, not a one-off.

| turn | Chromium lo/hi | WebKit lo/hi | same | units/arrows |
| --- | --- | --- | --- | --- |
| 0 | 5c6404d5 d2ac71b5 | 5c6404d5 d2ac71b5 | yes | 15/0 |
| 60 | 4ff9fea8 674368f9 | 4ff9fea8 674368f9 | yes | 15/0 |
| 180 | 04001479 664205ad | 04001479 664205ad | yes | 17/0 |
| 223 | 765a1c06 2b56c429 | 765a1c06 2b56c429 | yes | 26/1 |
| 360 | af7ba12e f0af8e7f | af7ba12e f0af8e7f | yes | 14/3 |

## Open anomaly, not reproduced

Before the world was pinned, five runs on varying worlds gave four identical runs and one divergent at turn
89 (start hash `07d12934 cab536a8`, equal on both pages), ending with 6 more mp-core draws on WebKit
(25406 vs 25400). That world cannot be replayed, so this is unexplained, not a repro. To chase it: run
`--live-world` repeatedly, `--capture` the bytes of any world that diverges, pin them, and re-run.

## Decision

No gameplay port. Testing did not demonstrate a need: the JS simulation with mp.js's deterministic Math gave
byte-identical per-turn hashes across Chromium and WebKit on a reproducible world, and one anomalous unpinned
run does not identify a system to port. Keep the standing rule and do not port. Re-run this harness when a
new system is suspected; its first divergent turn plus entity diff is the smallest repro.

Exact command (sync both new files, run on the guest under the lock):

    flock /tmp/vmwork.lock bash -c 'rsync -a /home/nathanaelguitar/work/tools/mp/ colab-vm:work/tools/mp/ && rsync -a /home/nathanaelguitar/work/docs/mp/ colab-vm:work/docs/mp/ && ssh colab-vm "cd ~/work && nice -n 19 timeout 600 ~/venv/bin/python tools/mp/hash_cross_engine.py"'

## What this harness does NOT cover

* The AI: `aiThink` is stubbed because both lockstep seats are human, so AI decisions and waves are unmeasured.
* Turn transport: no TURN packets, relay ordering, reconnect, packet loss or mid-match resync. Only the start snapshot is used.
* Production, placement, age and tech upgrades, market and trade, garrison, ships, siege engines, walls and gates.
* Gunpowder accuracy (`GUN_RNG`): covered separately by `tests/test_gun_lockstep_hash.py`.
* Long matches: 36 s only, so slow drift, rare numeric paths and long-run RNG divergence are unmeasured.
* Other engines and hardware: Linux Playwright Chromium and WebKit, not iOS WebKit on device, not Safari, not Firefox.
* Rendering, UI, audio and particles, none of which enter the hash.
* Any claim about systems not listed here as exercised. Those are unmeasured, not proven portable.
