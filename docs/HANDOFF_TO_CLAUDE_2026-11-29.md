# Handoff to Claude, 2026-11-29

You are picking up Medieval Ages after a session that closed the open items from the previous
handoff and proved the GPU bake path. This file tells you where the code is, how to run it, what is
finished, what is not, and which traps cost time last session.

Companion file: `docs/WORK_LOG_2026-11-29.md`, the record of what was changed and what proved it.
The older `docs/HANDOFF_2026-11-28.md` section 32 is still accurate for the four gaps it describes.

## 1. Where the code lives

| What | Where |
|---|---|
| The branch you work on | `mac:~/ma-work`, branch `feature/flame`, cut from `feature/far-tap-and-point-blank` |
| Object store | outside the worktree, in `Documents/.../Python/Medieval-Ages/.git`. `~/ma-work` is a git worktree, not a clone |
| Off-Mac copy | `~/ma-backup.git` on the Spark, refreshed with `~/bin/ma-backup-refresh.sh` |
| GitHub | `nathanaelguitar/Medieval-Ages` and `Medieval-Ages-src`, branch `feature/flame` |
| Phone-served mirror | `~/ma-serve/ios/WebGame` on the Spark, served at `http://100.80.87.25:8080` |
| Test machine | `ssh ma-vm`, the QEMU Ubuntu 24.04 guest on the Spark, 6 vCPU, 23 GB disk |
| GPU | Colab L4, session name `ma-gpu`, `~/bin/colab-gpu` on the Spark, `ssh ma-gpu` |

The Mac cannot receive `rsync` pushes (protocol mismatch). Push files with
`tar cf - -C <src> <file> | ssh mac 'cd <dir> && tar xf -'`.

## 2. How to run tests

Playwright runs on the VM, never on the Spark (headless, ML-reserved) and never on the Mac.

    ssh ma-vm
    cd ~/wt-sweep && git fetch origin && git checkout -q <commit>
    export PATH=$HOME/node22/bin:$PATH NODE_PATH=/usr/share/nodejs
    ~/venv/bin/python tests/test_<name>.py

One Playwright suite at a time. Hold the lock:

    flock /tmp/ma-suite.lock ~/venv/bin/python tests/run_ci.py -j 3 --logdir /tmp/sweep-<sha>

`tests/run_ci.py` discovers everything matching `tests/test_*.py` plus the node unit suite, the
i18n audits and the static checks. It prints a `TOTAL ... PASS ... FLAKY ... FAIL ...` line at the
end. The last full run at `69b0b293` was `204 / 200 / 4 / 0`, the first with no failures.

Give each agent its own worktree (`~/wt-<task>`) and keep the checkout sparse. `art/source` is 792 MB
and the VM has little room, but `art/source/world_out` (1.2 MB) and `art/source/chant` (36 MB) must
be present or 37 tests fail on import with a FileNotFoundError that looks like mass breakage.

## 3. What is done

- **A far tap on the Map works.** A water tap is an order to the nearest shore with a spoken line,
  not a refusal. `4c87e61c`, `deab8e88`, `tests/test_map_water_tap.py`.
- **King team colours.** The `"king"` manifest entry exists, derived from the repo's own generator
  against the recovered bake. `543b68fa`, `tests/test_king_team_mask.py`.
- **The wardrobe is Spanish.** 316 pairs and a test that enumerates them. `d7ef83d9`,
  `tests/i18n/king_es.cjs`.
- **The build id exists.** `version.js` assigns `window.OE_VERSION` and the release check enforces
  it. `c71cc67b`, `tests/unit/mp_fingerprint.test.cjs`.
- **The berserker axe head is silver on all 365 visible frames.** `28ede8da`,
  `tests/test_berserker_axe.py`.
- **Cycles bakes run on a Colab L4 under OptiX, resumable through a Drive mount.** `1b878d5b`,
  `docs/BAKE_COLAB.md`.

## 4. What is not done, in the order I would take it

1. **Run the full sweep at the current tip.** The queued run at `28ede8da` never started because
   another agent held the lock. Four commits after `69b0b293` have individual evidence only.
2. **The art queue.** None of it has been baked. In order: Italian Gendarme cloth layers, the
   flagship hull (Great Carrack, Henry Grace a Dieu 1514), realistic nef, galley and galleon,
   England banner surfaces, and a king `attack` clip. The recipe is `docs/BAKE_COLAB.md`; the L4 is
   idle and had 730 CU left. Each job is a few CU. Move big inputs through Drive, keep frames
   resumable, and stop the session afterwards.
3. **The king is not in multiplayer.** `grep PE_KING ios/WebGame/mp.js` returns nothing, so a
   skirmish has no king at all. `docs/KING_SYSTEM.md` and `docs/MULTIPLAYER_REALTIME_ARCH.md` are the
   design. Only the simulation effect goes on the bus; ownership stays local.
4. **Multiplayer command-bus gaps.** The table has 19 commands and no `research`, walls, gates,
   stakes, sheep or shift-queue. The Imperial layer is an owner decision first: command 20 is free in
   `mp.js`, `PE_IMP.on()` is false in a skirmish, and `research` is hardcoded to team 0 at
   `imperial.js:362`.
5. **Chant wiring.** `c_muffled_far`, the Teutonic `d` and `e` clips, and the four owner loops are
   not packed. No monastery carries a Teutonic civ flag, so those clips have no trigger. Day and
   night gain variants cannot be added: the game has no time-of-day state, and inventing a clock is
   a new system.
6. **Retention.** The original goal of the long Claude session, "figure out why retention is bad and
   improve it", was never proven. `retention.js` exists; the measurement does not.
7. **Store and privacy readiness.** Paid civ purchases are unregistered, there is no credits screen
   or licence ledger, privacy sections are unapplied, and `prerelease_check.py` has not been run on
   an exact release commit.

## 5. Owners decisions still waiting

The five king questions, relic and auction policy, the five multiplayer questions, TestFlight
signing, the Cloudflare deploy, phone passes, the overnight iPhone probe, and whether the Imperial
layer goes into multiplayer at all. Do not decide these for him.

## 6. Constraint list, absolute

- No deploys, pushes to the site, store uploads, purchases or new accounts.
- No compute, tests or builds on the Spark. It is ML-reserved and headless. Quick Pillow work only.
- Never drive the owner's iPhone.
- No AI, tool or model names in player-facing copy.
- Period cutoff before 1600. Every new player-facing string needs Spanish in `lang_es.js` in the
  same commit.
- English only, no em dashes.
- Single-player balance unchanged.
- `rm -rf` and `rm -f` are blocked by the shell wrapper. Use `find <path> -delete`.
- Do not touch `ma-vm:~/work-grapple`. It is a divergent master line, not this branch.

## 7. Traps that cost time last session

- **Ghost shas.** An audit of all 274 commit ids quoted in the old Claude transcript found every one
  is a real object. Seven are on no ref: `1b46fe50`, `32d0b1b2`, `52cd60c0`, `5f81a713`, `a650b02d`,
  `c931feca`, `e9fc4f9a`. Three ids quoted as commits are Cloudflare Worker versions:
  `63983223`, `20206984`, `700d9881`. `083d460a` and `c931feca` do exist, contrary to what
  `HANDOFF_2026-11-28.md` section 31.5 says.
- **Stale doc claims.** `docs/UNFINISHED.md:128` says there is no `king_*` sprite; the tree has 288.
  `docs/HANDOFF_2026-11-24.md:495-517` says no account or sign-in exists; `signin.js` has existed
  since `fb4d9a84` (browser only, undeployed). Check the tree before believing a doc.
- **No reviewer available.** `codex` is not installed on the Mac or the Spark and `claude -p` reports
  an expired OAuth session, so the architect and reviewer passes in `AGENTS.md` cannot run. Say so
  when reporting rather than claiming sign-off.
- **The gate that cannot pass.** `gate_axe_rebake.py` asks for mean MAE under 0.5 but the shipped
  frames sit 0.63 from their own source bake. Any future art gate should be built on a comparison
  that is achievable; check by feeding the source bake back in as "new" and confirming it passes.
- **The `-j 3` flakes are load, not product.** Timing-sensitive suites flake when the 6 vCPU guest is
  over 20 load. Check `uptime` before believing a failure.

## 8. Machine state at handoff

- Branch `feature/flame` clean at `67c57999`, pushed to both GitHub remotes on 2026-11-29.
- `~/ma-backup.git` holds `feature/far-tap-and-point-blank` at `28ede8da`. Refresh it after this
  branch moves.
- Colab: no session, 0.00/hr, about 730 CU left.
- Dev VM: 1.2 GB free (95% full). Clean up worktrees before adding more.
- Tailnet: the VM is still `NeedsLogin`. `ma-vm` is reachable through the Spark forward at
  `100.80.87.25:2223`. Putting the VM on the tailnet directly needs one interactive GitHub sign-in,
  which no headless browser here can complete.
