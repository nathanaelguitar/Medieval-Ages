# Home view fog and ground notes (2026-11-23)

## 2026-11-27, queue 51: ghost ground in the fog (DECIDED AND FIXED)

Owner report, third time: in the roam map the undiscovered ground is not blank; a faint blurry ghost of the real terrain (hills, water, coastlines)
shows under the mist. **This one was the fog overlay itself, not the blurry ghost ground**: the terrain painter was correct, the mist was translucent.

- Root cause: `endless.js` `paintRange` (the fog texture, drawn over everything every frame) built the mist alpha as
  `mist * (1 - dv) * NOISE[...]` with `mist = 1 - K.hint` and `K.hint = 0.03`. Two terms leaked: the 3 percent hint, and a per-cell `NOISE` grain that
  darkened the alpha over land and lightened it over water. The effective alpha over fresh ground read 0.92-0.97, so 3-8 percent of the sharp ghost
  ground showed through, in a pattern that correlates with the terrain (0.73 in the measurement below). `E.fogAt` had the same formula, so the
  tests that sample fog alpha agreed with the leak.
- Decision: **undiscovered ground is fully misted**. `K.hint` defaults to 0 and the `NOISE` factor is gone; `aM = mist * (1 - dv)` reads 1.0 where
  nothing is discovered. The mist is still the same soft blue-grey (never black, per F05/F06 and the "never black" design), still feathered at the
  discovered edge, and discovered-but-out-of-sight keeps `K.dim`. `K.hint` stays as a tuning knob for measuring the raw ground.
- Measurements (`tests/test_roam_fog_ghost.py`, 280 x 160 px of undiscovered coast 346 tiles from home, paused board): mist alpha 0.92-0.97 -> 1.000;
  high-pass luma sd 0.74 -> 0.33 (screenshot minus a 25 px blur, so the sun gradient is out); worst pixel deviation +4.2 / -3.1 -> +0.8 / -0.8;
  correlation with the exposed ground 0.725 -> -0.019 (zoom 0.6) and 0.406 -> 0.041 (zoom 0.3).
- The start region is unchanged (units pinned, so the shot is repeatable): luma sd 28.89 on both builds, mean rgb [109.0, 109.7, 63.2] on both, mean
  |delta luma| 0.006 over the measured box (largest single pixel 4), discovered 1146 cells on both, minimap fog hash 37440474 on both.
- Cost: unchanged. The mist is still one cached 256 x 256 `drawImage` per frame, and `paintRange` runs only over the cell box that changed; the change
  removes one table lookup per pixel, so it is marginally cheaper (`test_roam_endless` frame cost 4.5 ms at zoom 0.3 with the ghost ring, as before).
- Regression test: `tests/test_roam_fog_ghost.py` (fails 8 checks, including the 0.73 correlation, on the pre-fix file).

## Home view, 2026-11-23

Owner report (build 16, open world as Spain): "I clicked home, saw a conq there but all the place around him was blurry until I clicked him."

## Analysis (by reading, NOT reproduced)
- The fog is not the cause. The sleeping units' sight is lit into visD (endless.js relightSleepers) and shown at once on the first frame (the `fresh` stepFog with dt 1e4); E.lookAt calls E.refresh. tests/test_roam_home_sight.py already covers it. Selection does not touch the fog (fogUpdate/E.update never read the selection).
- The Home window (roam.js homeOrigin) holds the village only; a soldier outside it is a ghost (home.js ghostU) on GHOST ground (endless.js drawGround). Ghost chunk textures are built K.texPerFrame = 2 per frame within K.texBudgetMs = 5 ms, and until a chunk's texture exists the coarse overview ov() is drawn: a smeared blur. A long camera jump (Home, Army, minimap) needs all chunks of the destination at once. Clicking the ghost wakes him: the window shifts onto him and the live engine ground replaces the ghost, hence "blurry until I clicked him". Below zoom 0.7 (K.sharpZoom) the ghost ground is also the soft 4 px/tile texture by design.
- Fix: E.warmGround() (endless.js) gives drawGround and drawSeam a big budget (K.warmPerFrame 12, K.warmBudgetMs 60) for K.warmMs 1500 after E.lookAt (Home, scout, raid view, minimap) and R.snap (Army button). Rendering state only: no sim state, no RNG.
- Not fixed (open): a ghost at zoom < 0.7 still shows the soft ground (design); if the report persists after this, lower K.sharpZoom or give homeOrigin a weight for soldiers near home.

## READY TO TEST (the Spark lane was held: nothing was run)
Run on the Spark under the usual heavy/gpu-lock rules once the lane is free:
    cd ~/ma-telemetry && python3 tests/test_roam_fog_home.py --before    # old per-frame budget: check "3 frames after Home ... painted" is EXPECTED TO FAIL if the diagnosis is right (stats.missing > 0)
    python3 tests/test_roam_fog_home.py                                   # expected: ALL PASS
    python3 tests/test_roam_home_sight.py && python3 tests/test_roam_home.py && python3 tests/test_roam_fog_leaks.py && python3 tests/test_roam_perf.py   # regressions
If --before also PASSES check b, the blur is not the texture queue: print PE_ENDLESS.stats, zoom and E.fogAt over the screen right after homeView and re-diagnose (suspect zoom < 0.7 soft ground).
The test file is untested and may need selector tweaks (PE_HOME.pull signature, PE_ROAM.snap).
