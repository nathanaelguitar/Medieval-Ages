# Unfinished work, one ordered queue (reconciled at `d24ae964`, 2026-11-28)

This replaces the 2026-11-24 queue with the same items checked against the tree as it
stands. Read `HANDOFF_2026-11-28.md` first, sections 13 to 17: they carry the machine
layout, the commit method and the first trustworthy full-suite result.

Every claim below was read out of git, not out of an older handoff. Three earlier
sessions trusted queue items that named commits which never existed, so the rule for the
next session is the same one that produced this file: `git cat-file -t <sha>` before
believing a line, and `git show HEAD:<path>` rather than the worktree, which drifts.

## What is real code, and what is only a design

Checked at `d24ae964`. This matters because the older queue mixed the two.

| Area | State | Where |
|---|---|---|
| Multiplayer client | real, behind flags, never on a phone | `ios/WebGame/mp.js`, `mpnet.js`, `mpui.js` |
| C netcode core | real C99 to wasm32, engine not ported | `mp-core/mp_core.c`, `docs/mp/C_PORT_DECISION.md` |
| Relay PIN join | landed `a5386e3f` | `mp-worker/` |
| King system | real, `king_system:false` | `ios/WebGame/king.js` |
| Silver | scaffolding, never run against D1 | `king-worker/` |
| Relic catalog and slot map | catalog real, auctions design only, legal open | `king-worker/catalog/`, `docs/KING_RELICS.md` |
| Cloud saves | real, headless-tested, never on a device | `ios/WebGame/cloudsave.js` |
| World challenge | real | `ios/WebGame/fortify.js` |
| Raids and siege | real | `raid.js`, `siege.js` |
| Point-blank gun accuracy | 2 tiles since `ff1d4545`, never measured on a device | `gunacc.js` |
| Fog | decided and fixed | `docs/FOG_NOTES.md` |
| Shared open world | **design doc only** | `docs/OPEN_WORLD_MULTIPLAYER.md` |
| Auctions | **design doc only** | `docs/KING_RELICS.md` |

## Closed, stale, or decided: do not redo these

- Items 0 and 0c are DONE (`92ae2664`, `3209990c`).
- Item 0b and item 53 are the same thing and have never both been true at once. The
  functional phase of `tests/run_ci.sh` now has a first complete result, below.
- `eb5e5013` closed three MP items and added `tests/test_mp_resync.py`.
- `1cb74f38` fixed item 52, the `test_roam_world` flake.
- Item 58 (two untriaged flaky suites) is resolved: they were test bugs.
- Item 61 (off-Mac copy) is true at `d24ae964`.
- Items 17, 33, 35 and 5 were done on 2026-11-28.
- Item 59 ran 180 minutes at Feudal only. It does not answer the two-phone question and
  should not be counted as a soak.
- Item 62 (zero-padded tree modes) is harmless on this branch and is not worth a rewrite;
  the manifest commit path writes canonical `40000` trees.

## The first complete full-suite result (2026-11-28)

`TOTAL 197 PASS 193 FLAKY 3 FAIL 1`, wall 2993 s, logs in `/tmp/ci-final` on the VM.

- The FAIL was `test_stakes_facing`: a drag test measured the planted face from the
  archer while the stakes stand a tile away, so a good aim missed by 0.0015 rad against a
  1e-6 tolerance. Fixed in `d24ae964` to allow 0.01 rad and print the residual.
- The three FLAKY all passed on retry: `test_far_tap` (raced a `+330 gold` toast under
  load), `test_save` (212 s), `test_roam_endless` (84 s).

## A. What only the owner can do

Nothing here is a code problem. Do not attempt any of it.

1. Two-phone TestFlight 1v1, and every phone pass: items 2, 13a, 13b, 14, 51.
2. TestFlight and store signing, iCloud and Play Console entitlements (items 22 to 26,
   41 to 45).
3. Cloudflare deploy approval for the MP worker and relay.
4. The five king decisions (item 27), the relic and auction policy plus legal (item 31),
   the civ price (item 41), the first-launch layout (item 19), the breath cut letter
   (item 49), an ear on the gun sounds and the chants (item 50).
5. The VM's tailnet login. `tailscale up` on `ma-vm` returns a login URL that lands on a
   GitHub two-factor prompt, and the admin console on the Mac is signed out for the same
   reason. No auth key exists on any of the three machines. Nothing in the work depends on
   this: the Mac reaches the VM through the Spark forward on `100.80.87.25:2223`, and the
   VM reaches the Mac directly.
6. The overnight iPhone determinism probe (item 2) needs a phone build and taps, which is
   his.

## B. What an agent can do now, in order

### B1. Point-blank gun accuracy, measured (`ff1d4545` set 2 tiles, never checked)

What: `gunacc.js` is supposed to make a gun hit at point-blank range. The change to
2 tiles has never been measured, only read.
Why: it was the one item in the 2026-11-23 handoff where nothing had been done, and the
fix that landed afterwards was never verified.
Where: `ios/WebGame/gunacc.js`, its test suite.
Done when: a headless test fires a gun at 0, 1, 2 and 3 tiles and reports hit rate and
damage at each, with the measured numbers in the handoff.

### B2. The Castle Age multiplayer battle and the command bus: done, one gap left

`04e8e921`, `eee84502` and the soak work close the item. A Castle Age battle now plays to a
result through the command bus on two lockstep clients, and both hash equal at every
checkpoint: `tests/test_mp_castle_battle.py` builds, ages, queues a knight and a ram, and
takes the enemy Town Center down, deterministically on seed 7 and seed 11.

What was actually broken, in the order it was found:

- `MP.apply` did not set `MP.inSim`, so `age`, `queue`, `cancelq` and `repeat` re-batched
  themselves to the network and the sim dropped them. Every one of those was dead in a match.
- market prices were hashed but not in the snapshot, and the hash packed them into one double
  that collides outside the clamp;
- imperial research was saved for team 0 only, not hashed, and wiped on resync;
- the building hash omitted the queue entry's type;
- `trade` indexed a resource table containing gold.

The remaining gap is research. There is no `research` command, so no seat can research in a
match at all, and it is not only the command: `PE_IMP.on()` is false in a skirmish, so the
Imperial Age, the research rows and the age-4 units are unreachable for both seats in
multiplayer. Opening that is a product decision, not a bug fix, because it turns on the
Imperial layer for a match.
Where: `ios/WebGame/mp.js` (command 20 is free in the `C` table), `ios/WebGame/imperial.js`
(`research` hardcodes team 0; `acts` builds every button from `AGE[0]`).
Done when: the owner decides whether multiplayer gets the Imperial layer. If yes, the command,
the team-aware `acts` and the `on()` flag follow together, with a test that team 1's research
lands on team 1 only.

### B3. King art (item 29) and the open art jobs (item 46)

What: the king screen's missing art, then the open art list.
Why: it is the visible part of the one system that is already coded.
Where: `art/source/`, `ios/WebGame/sprites/`.
Done when: the art is in the tree, baked, referenced, and the Spanish strings for any new
label are in `lang_es.js` in the same commit.

### B4. Chant wiring (item 47)

What: the chant audio exists under `art/source/chant` and is not wired to the moments it
was recorded for.
Why: it is the cheapest remaining atmosphere win, and the audio is already paid for.
Done when: the chants fire at their moments on a real device, with a mute that works.

### B5. The D1 and receipt backend, up to the credential line

What: items 30 and 31's mechanical half: schema, migrations, the receipt check, tests
against a local D1. Stop where a real Cloudflare account or an Apple/Google credential
would be needed.
Why: it unblocks the store the day he has the entitlements.
Done when: the schema and the receipt path pass locally, and the remaining work is a
credentials list.

### B6. Keep this file and the handoff honest

What: item 57. Update both after every session that changes the tree.
Done when: a fresh session can start from these two files and not repeat a closed item.

## Rules that still bind

- No deploys, no submissions, no TestFlight or store uploads, no payments, no new
  accounts. No compute on the Mac. Never drive or tap the iPhone.
- Never run tests or builds on the Spark: it is ML-reserved and headless.
- Period cutoff before 1600. Every new player-facing string needs Spanish in
  `ios/WebGame/lang_es.js` in the same commit. Single-player balance unchanged.
- English only, no em dashes. No AI, tool or model names in player-facing copy.
- A tree copy needs `art/source/world_out` and `art/source/chant` or 37 tests fail at
  import.
- One Playwright suite at a time on the 6 vCPU VM. Two in parallel give false failures.
