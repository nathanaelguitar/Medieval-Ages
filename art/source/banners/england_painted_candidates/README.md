# England painted banner (candidates)

England's herald in game is a short 104x128 shield (img/herald_lions3.png); the other six realms use 163x256 painted swallow-tail banners. This folder holds the painted replacement, NOT yet wired into the game (waiting for owner's pick).

- herald_england_painted.png  winner (cand 4), 163x256 RGBA, produced with art/source/banners/make_herald.py (white backdrop flood-filled to alpha, Lanczos to 163x256)
- herald_england_standin.png  Pillow stand-in (also in ma-showcase/img/herald_england.png)
- candidates/  4 Codex imagegen runs (+1 extra) raw and processed. cand2 has black cut-outs (alpha failed), cand5 has a pole/crossbar the other heralds lack, cand3 has a white fleck on the top lion tail, cand1 lions touch the border; cand4 is cleanest with margin like France/Scotland and reads at 40 px.
- p_england.txt  prompt; refs were herald_scotland/france/spain/hre/italy/portugal.png via `codex exec -i ... - < p_england.txt` on the Spark.
- england_banner_compare.png  old shield vs stand-in vs painted vs Scotland, plus 40/80 px picker sizes.

Wiring (when approved): copy herald_england_painted.png to ios/WebGame/img/herald_england.png and replace img/herald_lions3.png with img/herald_england.png in
ios/WebGame/index.html lines ~808 (picker button), ~4868 (CIV_ARMS eng), ~6083-6086 (CAMP_ARMS scot.eng, hyw.eng, NAT_ARMS eng), ~7206 (PICK_ARMS eng);
ios/WebGame/civpicker.js:22 (ARMS_FALLBACK), ios/WebGame/banner.js:145 (ARMS_SRC), ios/WebGame/signin.js:133 ('lions3' in the arms list; the 4-banner strip);
web/index.html:247 (+ web/img copy). Check CSS for .sideBtn img / .banner.eng sizing since the shield was 104x128 and the banner is 163x256. Keep herald_lions3.png if anything still uses it.
