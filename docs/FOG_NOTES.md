# Home view fog and ground notes (2026-11-23)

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
