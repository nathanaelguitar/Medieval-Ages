# Neon QA harness

Plays the roam world headlessly (WebKit and Chromium, Playwright) on the Spark, takes screenshots and frame sequences, and has Gemini Neon (through the
`agy` CLI, never the Gemini API key) review them. Results are merged into `docs/QA_NEON_FINDINGS_R2.md` in the format of `docs/QA_NEON_FINDINGS.md`.

## Run

    tools/neon_qa/run_all.sh [--only scenario[,scenario]] [--browsers webkit,chromium] [--tag dry|smoke|full|experimental] [--no-neon] [--max-calls N]
    tools/neon_qa/run_all.sh --review-only RUN_ID        # review + aggregate a run already pulled to /tmp/neon_qa_runs/RUN_ID (after an agy quota stop)

`run_all.sh` does: `sync_neonqa.sh` (rsync of `ios/WebGame` + this dir into the Spark's own `~/ma_neonqa`, nothing else touched) ->
`~/bin/spark-claim -n 'medieval neon qa' -d 'neon qa' -m 4 -- python3 run_qa.py ...` -> pull `~/ma_neonqa/out/RUN_ID` to `/tmp/neon_qa_runs/RUN_ID` ->
`neon_review.py` on the Mac (agy lives there) -> `aggregate.py`. `--only` takes id substrings or globs (`--only fight_,units_fra`). Tags: `dry` (3 quick
scenarios), `smoke` + `full` (default), `experimental` (mercenaries, Viking raid, Attack sheet, Diplomacy, Monastery, Imperial buttons: written against the
APIs but less proven, expect to tune them). Nothing is run at all until spark-claim gets a heavy slot; the Spark is shared and that wait can be long.

## Files

- `scenarios.json` — the data. A scenario = id, desc, expect, tags, optional `requires` ({civs, units}), `foreach` (`"@civs"`, `"@units"` or lists, product) and `steps`.
  Steps (ops): `start` (civ, foe, viewport, lang, cheat, dev, calm), `age` (to, research), `spawn` (types `"@units"`, teams, batch), `fight` (a, b, gap, secs, extra, wound),
  `frames`, `shot`, `ff`, `wait`, `js` (code, assert, note), `click`, `key`, `resize`, `reload` (save + reload + compare), `fps`, `counters`, `ui_audit`, `skip_unless`.
- `run_qa.py` — driver. A first pass discovers what this build has (civs from `CIV`, unit types from `DEFS`, dev-registered ones via `?spawn=all`); scenarios for a
  civ / unit / age that does not exist are SKIPPED with a reason, so new units and civs are covered automatically once they land (the `units_<civ>_age<N>` scenarios
  spawn EVERY discovered unit type for both teams). Output: `out/<run>/<browser>/<scenario>/{result.json,shots/,frames/,sheet_*.png}`.
- `qa_helpers.js` — in-page helpers (`window.__qa`), reads only the game's own globals. No game code is edited.
- `neon_review.py`, `aggregate.py` — see below. `sync_neonqa.sh` — the uniquely named sync into `~/ma_neonqa`.

## What is checked by the driver (hard)

Page errors, console errors, failed requests, `__figFallback` / `__figLoading` / `__imgRetries` / `__teamFallback` counters, per-unit-type "draws a baked frame on both
teams" (no vector figure), fights engage by themselves (`auto_engage`) and nobody idles in reach, monks heal, save/reload keeps civ/age/buildings/research, HUD overflow
audit at phone landscape / portrait / desktop, FPS samples (headless software GL: relative only).

## Neon review

Images go to agy as absolute file paths inside the prompt (agy opens them with its own file-view tool; no image flag exists). One call per scenario with up to 6 images
(frame sequences are one labelled contact sheet of 12 frames), a second call only for scenarios with more images. Each call runs in the background with its log in
`/tmp/agy_qa/<run>/`. Answers are parsed from a final ```json block into findings (severity, area, image, what, expected, repro). Results are cached per scenario+browser in
`<run>/neon_cache/`; a rerun skips finished scenarios. On a quota / rate reply it waits 2, 5, 15 minutes, then stops with exit code 3 and a `BLOCKED.json`; it never falls back to
the API key. Rerun later with `--review-only`. `--max-calls` caps calls per invocation.

## Cost

See the dry-run numbers in the commit / report: roughly 1 Neon call per executed scenario-browser. The full set is about 170 scenarios x 2 browsers; run webkit only
(`--browsers webkit`) and `--tag smoke` first, or `--only` a family, to stay inside the agy quota.
