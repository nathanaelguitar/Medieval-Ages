# Production readiness audit (2026-11-22)

Owner goal, 2026-11-22: "get this game production ready." This is the audit: prioritised, with the evidence behind every line, and the fixes that were safe to make. **Nothing was published, submitted, uploaded, deployed or changed in a store listing; nothing touched the owner's phone; no asset or data was deleted.** Everything that needs the owner is in the TODO table (section 0) and the open questions (section 8).

Audited: branch `feature/telemetry-retention`, HEAD `04544ec8` (read from an exported copy of HEAD, not the stale working tree) plus the commits listed in "What this audit changed" at the end. Tests ran on the Spark through `spark-claim` while its load average was 40 to 77 (other jobs), so every timing below is a loose upper bound, and Linux WebKit numbers are a **proxy** for the iPhone, not a measurement of it.

## 0. Verdict and TODO table

The game is feature-rich and well covered by tests (about 80 Python browser tests, 24 Node unit files, a Worker suite), but it is **not ready to ship the next build until the P0 rows are closed**. None of the P0 rows is a code crash: they are policy, licence and release-process gaps that the code now outruns.

| # | Pri | Item | Evidence (section) | Owner | Effort |
|---|---|---|---|---|---|
| 1 | **P0** | Privacy page, `PrivacyInfo.xcprivacy`, App Store and Play forms do not describe what the build already does (Telemetry V2 events, remote-config fetch, web sign-in). Patches are ready, nothing applied | 3.1; `docs/PRIVACY_UPDATES_NEEDED.md` section 9; `docs/patches/` | Owner applies | 1 h |
| 2 | **P0** | Decide how the four new civs ship (Spain, HRE, Italy, Portugal are in HEAD, `civ_paid` locks cards with an "unlock" button but there is **no purchase flow**, and the production config does not even have the `civ_paid` key) | 3.6, 8 Q1 | Owner decides | decision, then 0.5 d (hide locked cards) or 3 to 5 d (StoreKit / Play Billing) |
| 3 | **P0** | Provenance and licence ledger for generated art and voices: the repo documents the 0 A.D. CC BY-SA art (now apparently not in the bundle), but not the licences of TRELLIS.2, the Hunyuan3D cut-outs, Codex/Gemini images, Chatterbox/Kokoro/Gemini voices, Suno takes; no credits screen exists; `sprites/ATTRIBUTION.txt` that `docs/DEPENDENCIES.md` promises is not in the repo | 3.5 | Owner + agent | 1 d |
| 4 | **P0** | Release gate: about ten commits in the last day repaired hunks spliced into the wrong place in `index.html` ("no game script ran since 00:19", SyntaxError, ReferenceError on every picker card). Run `scripts/prerelease_check.sh` and the whole suite (`tests/run_ci.sh`) on the exact commit before any archive | 5, evidence in `git log` | Agent per build | 0 (built) |
| 5 | ~~P0~~ done 2026-11-22 | The 11 failing game-behaviour tests and 5 legacy tests were re-run alone 3 times, classified and fixed: 3 real game bugs (invalid placement footprint never drawn, window-edge feather never drawn, ground origin one frame late), 1 regression of a test fix, the rest stale assertions or load timeouts (now polled) | 5.5 | Agent | done |
| 6 | P1 | On-device memory evidence: 5.2 GB of sprites would decode if everything were resident, the frame cache cap is a fixed 800 MB for every phone, a fight with 600 units holds 560 MB of it. No iPhone measurement exists | 1.4 | Owner (device) + agent | 0.5 d |
| 7 | P1 | Crash visibility: an iOS web-process kill reloads the page silently (log line only); no event, no counter. `pe:memwarn` is read by telemetry but nothing dispatches it | 1.1, 6.4 | Agent (+ Worker deploy approval) | 0.5 d |
| 8 | P1 | Saves that fail validation (future version, corrupt) are discarded and overwritten at the next autosave; keep one quarantined copy | 1.3 | Agent | 0.5 d |
| 9 | P1 | Production Worker is behind the repo: `GET /v1/config` has no `civ_paid` key. The kill switch for locked civs needs a Worker deploy | 6.3 | Owner approves deploy | 15 min |
| 10 | P1 | No credits / licences screen; the font licence text did not ship with the font (fixed: file added) | 3.5 | Agent | 0.5 d |
| 11 | P1 | Store version drift: iOS and Mac 1.2.1 (13), Android 1.2 (10200) | 6.6 | Owner | 10 min |
| 12 | P1 | Tutorial teaches none of the newer mechanics (monk healing, Archer Stakes, ships, Repeat, Attack sheet, diplomacy, raids, mercenaries) | 4.3 | Agent + owner voice | 2 d |
| 13 | P1 | App size: 420 MB uncompressed web root; 5,821 RGBA sprite PNGs (229 MB) could be palette-quantized like the other 8,176 (105 MB); audio is base64 JS (69 MB, +33 %) | 2 | Agent, owner approves visuals | 2 d |
| 14 | P1 | Web sign-in gate is ON in production config (`web_signin_required: true`): its privacy section must be live first | 3.1 | Owner | with row 1 |
| 15 | P1 | Spark runs of the suite are load-sensitive: `run_ci.py` retries failures alone; timing tests run serially; `FLAKY` is reported separately | 5.3 | Agent | 0 (built) |
| 16 | P2 | Palette/asset pruning is not possible from references alone: all 13,997 sprite PNGs are named by a manifest | 2.3 | - | - |
| 17 | P2 | 404 Spanish strings nothing asks for (dead keys); Spanish is otherwise complete | 4.2 | Agent | 1 h |
| 18 | P2 | Per-set lazy loading of the whole trebuchet set (1.25 GB decoded if resident; one clip direction is about 60 MB) already goes through the LRU; add a per-set decode cap on phones | 1.4 | Agent | 1 d |
| 19 | P2 | Soak of the open world (not only a skirmish) and a real-device 60 minute run | 1.6 | Owner (device) | 1 h |

## 1. Stability

### 1.1 Error handling and crash visibility
- `window` `error` and `unhandledrejection` handlers exist (`ios/WebGame/index.html` near line 690, inside the PET analytics block). A message is sent once per page load (deduplicated on its first 160 characters, truncated at 400, at most 5 per page load), with file, line, and a `[load3d]` tag for opaque "Script error." from `file://`. They ride the existing anonymous beacon as the `err` event; `err` is always kept for sampled installs (`telemetry_legacy_pct` does not drop it). Tests: `tests/test_errors.py`, `tests/test_telemetry_events.py`.
- Every native shell survives a web-process death: iOS `webViewWebContentProcessDidTerminate` reloads to the title screen (`ios/OEWebGame.m`), the Mac shell does the same, Android handles `onRenderProcessGone`. **Gap:** the iOS handler only logs; no event is recorded, so an out-of-memory kill is invisible in the dashboard. `analytics.js` (V2) reads a `pe:memwarn` event and `webglcontextlost` into the `mem` flag of `d_perf`, but no native shell dispatches `pe:memwarn` (grep over `ios/`, `macos/`, `android/`, 2026-11-22). See 6.4 for a design that needs no new native code.
- Autosave: a skirmish or the open world is saved every 20 s while not paused, on `visibilitychange` (hidden) and `pagehide` (`index.html` near line 7349). Campaign missions are **not** saved (SaveV1 scope), so a kill mid-mission restarts it. This is by design but should be in the release notes' known limits if the owner prefers.
- Fixed in this audit: a corrupt `pe_vol_sfx` / `pe_vol_music` (any non-numeric string) produced NaN, and the audio gain setter threw "The provided value is non-finite" on every page load in WebKit (found by the new corrupt-storage test, below). Now read finite and clamped to 0 to 100 (commit `5487aaa9`).

### 1.2 Corrupt localStorage must not brick the game
`tests/test_corrupt_storage.py` (new) fills **every `pe_*` key the code names** (73 keys, discovered from the source so a new key is covered) plus the `:sum`, `:prev`, `:ck` companions of the three save slots with five kinds of garbage (broken JSON, the string `null`, an array, a wrong-shaped object, a 2 MB string), before the first script runs, and then requires the title screen, a skirmish Begin with 5 s of play, and the open world start, with no page error. Result on HEAD before the fix: 8 of 10 combinations raised the volume error above; after the fix: **10 of 10 pass**. The readers all use `try/catch` plus shape checks (`save.js` `load()` falls back to `:prev`, `roam.js` `readSide`, `remoteconfig.js` `sane()`), which is why nothing else broke.
Safe-reset path: because the garbage test passes, no "reset" is needed for a damaged value. For the case no test can predict (a future bug), the cheap, safe recovery is the one that already exists for developers (`?fresh`, now dead in the apps by design, see 5.7) plus the OS route (delete and reinstall). **Recommendation (P1, row 8):** a "Reset saved games" button in the pause menu behind the existing two-step confirm pattern, which moves `pe_save_v1*`, `pe_roam_v1`, `pe_world_v1` to `pe_quarantine_*` keys instead of deleting them. It was not added here because `index.html` is being edited by several agents and a UI string needs the Spanish and owner copy review.

### 1.3 Save migration
`tests/test_save_migration.py` (new) plays a real open world for 30 s, saves it, and loads edited copies in fresh browser contexts (the edited snapshot is re-stamped with the FNV-1a checksum in the page so a migration, not a corrupt save, is what is tested):
| Variant | Result |
|---|---|
| sidecar without `hid`, `hs` (first sidecar version) | loads, `restored=true` |
| sidecar without `dip sx rd vk sc hm imp ag enc rz ow rl` (every "an old save has none" key) | loads, `restored=true` |
| slot without building `face`, `rep`, `imp`, `dustT`, `smk`, `axis`, `axisHint`, `stakeT` | loads, `restored=true` |
| version 2 slot + `v:2` sidecar (a newer build's save) | refused cleanly, fresh world, no throw |
| a unit of a type this build does not know | refused cleanly, fresh world |
| slot cut in half; sidecar only; slot only | fresh world, no throw |
All 9 pass. **Gap (P1):** the refused cases silently start a fresh world and the next autosave overwrites the bad slot: a player who downgrades the app, or a rare corruption, loses the world with no trace. Keep one `pe_quarantine_<n>` copy (never more, localStorage quota is small). Skirmish saves keep the previous good save (`:prev`) already.

### 1.4 Memory (iPhone budget)
Measured from the PNG headers on HEAD (`scripts/asset_audit.py`): 13,997 sprite PNGs, **333 MB on disk, 5,179 MB decoded** (width x height x 4) if every set were resident. Largest sets (decoded / disk): trebuchet 1,255 MB / 27 MB (432 files, 3.7 MB per frame), carrack 282 / 45, bombard 246 / 27, gendarme, knight and cavalier 175 each, springald and mangonel 154 each, the three mounted shooters (`mhc`, `mxbow`, `jn`) about 143 each, villagers 121 each.
The game already has the right mechanism: clips live in an LRU of decoded bytes, `FRAME_CAP = 800e6` (`index.html` near line 4003, added after an iPhone kill on 2026-10-19), the loading gate asks for at most `A_CAP = 480e6`, and a dropped clip reloads when drawn. Measured with the new `tests/test_perf_budget.py` and `tests/soak_session.py` (WebKit on Linux, 1100 x 620):
| Situation | Decoded frame cache |
|---|---|
| 7 units on screen | 127 MB |
| 100 per side (207 units) | 383 MB |
| 200 per side (407 units) | 486 MB |
| 300 per side (607 units) | 560 MB |
| two armies fighting, 3 to 6 game minutes | 410 to 590 MB, never above the cap |
**Findings.** (1) The cap is one fixed number for every device; the tinted-patch memory (`PE_TINT.stats().mb`) and the canvases come on top of it and are not counted. (2) iOS WebKit exposes no `performance.memory` or `navigator.deviceMemory`, so the page cannot size the cap itself: the native shell would have to inject the physical memory (a one-line `WKUserScript`, like `OE_NATIVE_INTRO`). (3) There is no number for what an iPhone web process may use: **it must be measured on a device** (Safari Web Inspector on a development install, owner QA; this audit did not touch the phone). Recommended until measured: lower `FRAME_CAP` to about 500 MB when the injected physical memory is 4 GB or less (P1, row 6). The trebuchet set is the one to watch: a single clip direction is about 60 MB, and the whole set is 1.25 GB.

### 1.5 Performance budgets
Existing: `tests/test_roam_perf.py` (dense city pan under 20 ms median and at most 2.5x a baseline frame + 8 ms; 100 ghost units under 20 ms extra), `tests/test_knight_variants.py` (graded frame build under 90 ms, 52 to 116 ms measured on a shared Spark, 30 to 50 alone), `docs/QA_NEON_FINDINGS.md` F20 (28 ms spike at zoom 0.3). Those compare timings and **only warn when the Linux load average is above 4** (the Spark is almost always above), so in practice they check nothing there.
New: `tests/test_perf_budget.py` fails on **deterministic work per frame**, which does not depend on load: `drawImage` calls, canvases created, frame cache size. Measured on HEAD with N units per side, all in view at zoom 0.5:
| Units on screen | drawImage per frame | median / p95 render (loaded Spark) | canvases created in 30 frames |
|---|---|---|---|
| 7 | 331 | 4.0 / 19 ms | 0 |
| 207 | 799 | 7.0 / 17 ms | 3 |
| 407 | 1,099 | 14.0 / 40 ms | 0 |
| 607 | 1,399 | 11.0 / 36 ms | 0 |
About 1.5 draw calls per unit on top of about 330 for the world; budget: `600 + 3 x units`, canvases created in 30 frames at most 30, frame cache at most its cap. Frame-time budgets (100 / 200 / 300 per side: 12 / 20 / 32 ms) are printed and enforced (4x margin) only on a quiet machine. These are desktop-class numbers: **no iPhone number exists** (see 1.4); a phone is several times slower, and the owner's rule that functionality comes before polish suggests measuring one real large battle on the phone before choosing a population cap above 200 for the open world.
Ships and the knight variants: ship sets are being worked on by other agents (phase A) and `knight_variants.js` caches graded frames per frame (the build cost test is above); neither was re-profiled here beyond the existing tests.

### 1.6 Long sessions (soak)
`tests/soak_session.py` (new): plays two armies that keep re-engaging (30 units per side, topped up every game-10 s) for N game-minutes at accelerated speed (update 30 Hz, render every 4th step), sampling every 3 game-minutes: world arrays (`units buildings arrows parts texts stains corpses standardHits`), decoded frame cache and tint patches, live event listeners (add minus remove, wrapped at page start), live intervals, canvases created, DOM nodes, localStorage bytes, and the JS heap on Chromium (WebKit has no `performance.memory`, so the array and listener counts are the WebKit-side proxy). Budgets that fail the run: arrays above caps, listeners +30, DOM +300, intervals +6, frame cache over cap, Chromium heap +150 MB between the 25 % sample and the end.
Results of the 60 game-minute runs (both browsers PASS, nothing grows) are in section 5.5. `--quick` (6 game-minutes) passed on WebKit: listeners 183 to 185, intervals 5, DOM about 570 to 600, frame cache 375 to 555 MB, particles and floating texts back to about 0 after each fight.
The soak is a skirmish, not the open world (the open world keeps a window and dormant chunks): an open-world soak on a real device is row 19.

### 1.7 Offline behaviour
Nothing waits on the network: `remoteconfig.js` reads defaults and the cached answer synchronously (2 s timeout, 6 h spacing, never on the first launch), telemetry is a fire-and-forget beacon (`sendBeacon`, then `fetch` with `keepalive`, errors swallowed), email and feedback post with swallowed failures, and the web sign-in gate is off in the native apps. All game and audio assets are bundled. `tests/test_remote_config.py`, `test_telemetry_events.py`, `test_web_signin.py` cover this.

## 2. App size

### 2.1 Measured (HEAD)
| Part | Size |
|---|---|
| `ios/WebGame` (the web root every platform bundles; `release/open-empire-mobile` is a symlink to it; Android copies it into `assets/game/`) | **420 MB** (431 MB with a stray `index.html.orig` that exists only in some working trees, not in git) |
| `sprites/` | 345 MB: 13,997 PNG (333 MB) + 45 manifests + 1,228 team-colour mask PNGs in `sprites/masks/` (8.4 MB) |
| `audio/` | 69 MB in 27 `*_bank.js` / `music_*.js` files (base64 inside JS) |
| `img/` 3 MB, `vendor/three.min.js` 0.7 MB, `world_inline.js` 0.7 MB, `index.html` 0.6 MB, `lang_es.js` 0.1 MB, fonts 4 KB | |
The owner's phone dev install logged in `docs/PHONE_BUILDS.md` (commit `39e5f17c`) is 439 MB installed (bundle 431 MB of which `ios/WebGame`).
PNG split: 8,176 files are palette PNGs (105 MB), **5,821 are 32-bit RGBA (229 MB)**. Estimated download (deflate, PNG/JPEG as is) is printed by `scripts/prerelease_check.sh`.
Limits (`docs/STORE_ASSET_DELIVERY.md`, read 2026-11-21): App Store 4 GB uncompressed; Play base module 500 MB compressed; the 200 MB figure is a prompt on cellular for iOS and a warning dialog on Play, **not a rejection**. The doc measured 233 MB of web root on 2026-11-21; it is now 420 MB, so the "no asset delivery needed" conclusion should be re-read when the next heavy set lands (the doc names about 350 to 400 MB as the trigger, which HEAD has passed for the Android base module only if the zip does not compress: PNG does not).

### 2.2 Options (reported, not applied: builds unchanged)
1. **Quantize the 5,821 RGBA sprites to palette PNG** like the other 8,176: roughly 229 MB to 90 to 120 MB (a guess from the palette set's ratio; test before trusting). Risk: the team-colour masks and runtime tint (`make_team_masks.py`, `PE_TINT`) depend on exact pixel colours: it needs the visual QA owners use (`test_mask_alignment`, `test_roam_*` shots) and the owner's eye on edges. Highest value, medium effort.
2. **Audio banks as binary files** (`.m4a` / `.mp3` fetched and `decodeAudioData`) instead of base64 in JS: removes the 33 % base64 inflation (about 17 MB) and the JS parse cost. Works on iOS and Android assets; the web build needs the files hosted. Medium effort, touches the audio loader.
3. **Thin or on-demand delivery**: Play Asset Delivery install-time or fast-follow packs; Apple Background Assets is iOS 26+ only and the app targets iOS 15 (`docs/STORE_ASSET_DELIVERY.md` sections 4 to 7). Natural split: per-civ sprite packs (the four new civs' units) and `voice_*` banks. Not needed to ship.
4. Keep as is: Apple and Google both accept it.

### 2.3 Unused and duplicate assets (rough, proposal only)
`scripts/asset_audit.py` (new, read-only): (a) every file named by a `sprites/manifest_*.js` exists: **0 missing**; (b) every one of the 13,997 sprite PNGs is named by a manifest: **0 orphaned**, so there is no safe prune of sprites from references alone. Whether a manifest set is reachable in play (for example `jn`, `mlong`, the realistic ship sets `cog_r` and `longboat_r`, which no script names directly) needs a game design answer, not a grep. (c) The 1,224 mask files, the audio banks and `img/ground_*.jpg` show up as "unreferenced" by a static grep only because their names are built at run time (`'ground_'+x`, `audio/'+name+'_bank.js'`): **they are used**, do not delete them. (d) Not in the bundle but in git: `art/` (674 MB of sources), `ios/ZeroADArt/` (0 A.D. sources, not part of the slim `release/` project, see 3.5), old v1 sprite sets only in history. Proposed pruning list: **none for the bundle** until option 1 or a reachability decision; `index.html.orig` (624 KB) should never be in a working tree that builds (the prerelease check fails on `*.orig`).

## 3. Store compliance

### 3.1 Privacy page and store forms
Read: `ios/WebGame/privacy.html` (last updated 2026-11-11), `docs/PRIVACY_UPDATES_NEEDED.md`, `docs/TELEMETRY_V2.md`, `docs/WEB_SIGNIN_SETUP.md`, `ios/PrivacyInfo.xcprivacy`, `docs/RETENTION_PLAN.md` policy tables. Findings (all from code on HEAD):
- The page says the apps "load nothing from the web" apart from statistics; `remoteconfig.js` fetches `GET /v1/config` (no id, no body) every 6 h after the first launch.
- The page lists the v1 statistics only; Telemetry V2 (`analytics.js`) adds session ranges, frame-time and load ranges, a memory flag, device class, OS major range, screen range, language, milestones, a 5-minute snapshot, tutorial drop-off, setting toggles and flag arms.
- The page says "no accounts"; the browser build gates play behind sign-in, and production config has `web_signin_required: true` (read from the live Worker 2026-11-22).
- "Deleted after 12 months": raw rows yes; counters 400 days.
- `PrivacyInfo.xcprivacy` does not list Performance Data.
**Prepared (not applied):** `docs/patches/privacy_telemetry_v2.patch` (`privacy.html`), `docs/patches/PrivacyInfo_performance_data.patch`, and `docs/PRIVACY_UPDATES_NEEDED.md` section 9 with the exact App Store Connect and Play Data safety answers, age-rating answers, and the order of work.
- **ATT is not needed:** no IDFA, no `AdSupport`/`AppTrackingTransparency` reference in `ios/ macos/ release/`, no ad network, tracking domains empty.
- Referral: `referral_ui` and `referral_promo_card` are `false` in production; the code ships dark. Its privacy text is already in `PRIVACY_UPDATES_NEEDED.md` section 2 and must be live before the flag is turned on (and before an associated-domains entitlement is added: today the iOS `Info.plist` has no URL types and the Android manifest has no URL intent filter, which is also what makes the dev-switch guard in 5.7 a defence in depth rather than the only line).
- Push and email subscription: push has no native code (RETENTION_PLAN, grep of `ios/ android/`); the optional email card exists (`updates_ui: true`) and is covered by the current page text.

### 3.2 Age rating
Answers the build supports are in `PRIVACY_UPDATES_NEEDED.md` 9.4 (frequent stylised violence, no gore, no gambling, no UGC, no unrestricted web access: `openURL` only opens `medieval-ages.pages.dev`, the old GitHub page and the Play listing). Re-answer both questionnaires at submission; do not reuse the old rating by assumption (Apple changed its questionnaire; `docs/CLANS_FRIENDS.md` makes the same point).

### 3.3 Sign-in gate
Browser only: `signin.js` is a no-op when any of `OE_NATIVE_INTRO`, `OE_MAC`, `OEAndroid`, the `webkit.messageHandlers.oelog` bridge, `file://` or a localhost origin is present (`tests/test_web_signin.py`). The apps are unaffected. `docs/WEB_SIGNIN_SETUP.md` lists the owner's setup steps (Google client id, email provider); a Google sign-in button in a web page is not an App Store 4.8 concern because the apps do not have it.

### 3.4 Credits screen
**None exists** (grep of `index.html`, `support.html`). Needed for: Grenze Gotisch (OFL: the licence text now ships in `ios/WebGame/fonts/OFL-GrenzeGotisch.txt`, commit `012c62a3`), three.js r160 (MIT, header kept inside `vendor/three.min.js`), voice and music sources (3.5). Recommend a Credits card in Settings and on `support.html` (P1, row 10).

### 3.5 Third-party and generated-asset licences: what the docs say, and gaps
| Asset | What the repo says | Gap |
|---|---|---|
| Fonts | `docs/FONT_LICENSES.md`: Grenze Gotisch subset, OFL 1.1, licence text reproduced | licence file now in the bundle (was missing) |
| three.js | `vendor/three.min.js` MIT header | listed nowhere user-visible |
| 0 A.D. art | `docs/DEPENDENCIES.md`: CC BY-SA 3.0, "baked sprites must be CC BY-SA", attribution at `ios/WebGame/sprites/ATTRIBUTION.txt` | that file **does not exist** in HEAD; `ios/ZeroADArt/` is not part of the slim `release/` bundle and the current unit/building manifests are generated from `art/out/*` (image-model reference sheets, TRELLIS bodies), but nobody has written down that **no 0 A.D. derivative remains in `ios/WebGame`**. The animal sets (`animal_boar`, `animal_sheep`) and `manifest_resources` (trees) should be checked first |
| TRELLIS.2 bodies (units, ships, trebuchet) | `docs/SHIPS.md`, `IMPERIAL_AGE.md` describe the pipeline and timings | no licence note for the model or its weights, or for the outputs |
| Hunyuan3D / BiRefNet | `IMPERIAL_AGE.md`: Hunyuan venv only runs BiRefNet cut-outs now; `art/pipeline/hy3d_body.py` is "the older" body path | which shipped sets used Hunyuan bodies is not recorded. As I recall (**not verified here**), Tencent's Hunyuan community licence excludes some territories (EU, UK, South Korea) and has user-count terms: check before an EU/UK release |
| Reference images (Codex, Gemini, museum photos, owner videos) | prompts and brief files under `art/source/*`, `docs/UNIT_HISTORY_REFERENCE.md` | no note on terms of use of generated images, or on reference photos (the Halberd head used a museum photo as reference: derived art, not a copy, but record the source and licence) |
| Voices | `docs/VOICES_DE/IT/PT.md`: Chatterbox Multilingual and Kokoro locally, Gemini TTS with a designed voice for charged cries | no licence lines (Chatterbox and Kokoro licences, Gemini output terms) and no statement on voice likeness |
| SFX | `docs/SOUND_DESIGN.md`: owner-approved only; CC0 Freesound cuts named with ids (418370, 345483); cuts from the owner's reference video; Logic Pro made horn | the cannon report was cut from a Gemini-generated reference video: fine to record as such; list every Freesound id in one place |
| Chant audio | `docs/CHANT_AUDIO.md`: own synthesis, "nothing to license", model and soundfont routes rejected with reasons (MusicGen weights are cc-by-nc), Logic licence assessment committed | none: this one is clean |
| Music | `audio/music_*.js` (dusk, march, noble) | **no provenance note found** (memory notes mention Suno takes for cries; Suno's commercial terms depend on the plan at generation time) |
| Engine | `docs/DEPENDENCIES.md`: OpenEmpire (GPL-3.0) and SDL are **not** part of the slim `release/project.yml` targets, which bundle only the web files and native hosts | confirm the Apple distribution is the web bundle only (the repo is GPL-3.0-or-later per `COPYING`; the game's own code and assets are the owner's) |
Action: one `docs/ASSET_LICENSES.md` ledger, one row per shipped set and bank, with source, tool, licence URL, date checked, and who confirmed it. This is the audit's largest unanswerable-from-the-repo item (P0, row 3).

### 3.6 In-app purchase readiness (none exists)
Today: `civ_unlock.js` (`PE_CIVUNLOCK`) locks cards named in the remote `civ_paid` list and unlocks from `localStorage pe_civ_owned`; a registered purchase flow is optional (`onRequest`), otherwise the card shows "a short note". `store_ui` is `false`. There is **no StoreKit or Billing code**: `release/project.yml` links `StoreKit.framework` only for the rating prompt.
What remains for a real unlock (from `docs/RETENTION_PLAN.md` sections 6 and 7, which already cite Apple 3.1.1 and Google payments policy):
1. Native bridge messages `purchase(productId)`, `restore()`, `entitlements()` on iOS (StoreKit 2, iOS 15 is the deployment target, so it is available), Mac, and Android (Play Billing Library).
2. Products in App Store Connect and Play Console (non-consumable "civilization" unlocks; price tiers; localisations; screenshots for review).
3. **Server-verified entitlements**: `pe_civ_owned` is a client-writable localStorage key today, and the 64-bit install id is unauthenticated (RETENTION_PLAN item 28), so it cannot be proof. Needs: Worker + D1 entitlement table keyed by an authenticated identity (the web sign-in accounts exist for the browser; the apps have none, owner decision "accounts = email code only"), App Store Server API / JWS verification and Google Play Developer API purchase-token verification, refund handling.
4. **Restore Purchases** (Apple 3.1.1): a visible button; needed even for non-consumables.
5. Currency rules from `docs/prompts/RETENTION_REFERRAL_BRIEF.md`: Gold earned in play; Silver bought with money for cosmetics and relics only; **no gold-to-silver conversion, no silver gameplay rewards, no combat advantage**; the auction house and relic store are out of scope. Apple A6: purchased currency may not expire and needs a restore path, which RETENTION_PLAN says makes consumable Silver impractical without an account.
6. Privacy and age answers re-done (Purchase history; "In-App Purchases: yes"), review notes, sandbox test pass, family sharing decision.
7. The free-as-enemy rule: locked civs must stay in the world as enemies (already how `PE_CIVUNLOCK` works).
Until 1 to 4 exist, **a locked card with an "unlock" button that does nothing is an App Review risk**; see Q1.

## 4. Content completeness and quality

### 4.1 Art coverage
`scripts/asset_audit.py` finds 0 missing manifest files. Whether every `DEFS` unit and building has art is covered by the sprite and fallback tests (`test_sprite_fallback.py`: unit sets load; a missing set falls back to blue frames or the loading silhouette, not the vector figure, since the "figure bug" commits) and `test_mask_alignment.py` (37 of 37 sets aligned in the HEAD run). Sets that exist as art and whose civ or unit is gated or in progress (Condottiero, Genoese Crossbowman, Highlander, the ships) are covered in `docs/IMPERIAL_AGE.md` and `docs/SHIPS*.md`.

### 4.2 Spanish
`tests/i18n/es_audit.cjs` (AST walk of `index.html` and `campaign_hyw.js`, every `tr()` shape, mission text, objectives): 994 keys the game can ask for, 1,408 in `lang_es.js`, **1 missing** (`Blue · Castle and Lion`, the Spain card line: fixed, commit `bf2fe00b`) and 404 entries nothing asks for (dead keys, harmless). A second scan over every other script (`roam.js`, `overworld.js`, `raid.js`, `viking.js`, `saracen.js`, `referral.js`, ...) found 32 candidates that are all false positives (escape sequences such as `»`, and `referral.js` which registers its own `window.ES` entries). Spanish coverage is therefore complete; the narration and voice banks have their own tests (`tests/i18n/es_narration_test.py`, `es_test.py`, `es_flow.py`). Strings added in this audit: one, plain Colombian-neutral, no slang (investor/UI rule).

### 4.3 Tutorial coverage of newer mechanics
The tutorial (`index.html` `const TUT=[`, 13 lesson groups) teaches: selecting and walking villagers, the camera and minimap, boxing, hunting, wood, gold and stone, the stores, a House, a Wood Yard, Farms, the hammer, Idle, the TC garrison, group select and charge, stance, the menu. **No lesson** for: Repeat production and the queue, the Attack sheet, healing (monastery, monks: `monk.js` header says AI monks and healing away from home are deliberately absent), Archer Stakes and Repair (both landed on HEAD on 2026-11-22: `docs/REPAIR.md`, `b.face` stakes), hiring mercenaries and the merchant, diplomacy, raids and the Home button, ships, trebuchet and siege, the new civs' unique units. Telemetry V2 already measures first use of the queue, Repeat, the Attack sheet, the map and diplomacy in the 5-minute snapshot (`d_snap`), which is the right instrument for deciding which lesson to write first. Recommendation: contextual one-time hints (the `pe_hint_*` pattern exists) rather than more lessons, since the tutorial is already long. P1, row 12.

### 4.4 Neon QA findings F01 to F13 on HEAD
Verified on HEAD by test (not by commit messages). Test names are the ones that pass in the run in section 5.5.
| Finding | Status | Evidence |
|---|---|---|
| F01 population 6/5 on frame 1 | **FIXED** | new `tests/test_qa_f01_startpop.py`: all 7 civs start at pop 5/10 and a villager queues; `test_roam_start_view` also asserts five villagers |
| F02 portrait panel crushed | FIXED | `test_roam_ui_layout` (geometry at 844x390, 390x844, 1280x720) |
| F03 minimap oval | FIXED | `test_roam_ui_layout`, `test_roam_minimap_hud` |
| F04 send-home button static | FIXED | `test_roam_ui_layout` |
| F05 bandit banners over fog | FIXED | `test_roam_fog_leaks` (render-call log) |
| F06 map reveals undiscovered camps | FIXED | `test_roam_fog_leaks` |
| F07 merchant buttons | FIXED | `test_roam_content_fixes` |
| F08 minimap tap while paused | FIXED | `test_roam_fog_leaks` |
| F09 map labels / Targets over zoom | FIXED | `test_roam_ui_layout` |
| F10 resize strands caption, key card clips | FIXED | `test_roam_ui_layout` |
| F11 mercenary pop cap | **BY DESIGN** (owner 2026-11-21: hiring may exceed the cap); button squad text FIXED | `test_roam_content_fixes` |
| F12 ghost walls pop through fog | FIXED | `test_roam_fog_leaks` |
| F13 rivers cut walled cities | FIXED | `docs/UNIT_TEST_FINDINGS.md` F3, `tests/unit/world_decode.test.cjs` |
`docs/QA_NEON_FINDINGS.md` status lines are updated to match (status block added under each major finding) after the HEAD run in 5.5. Minor findings F14 to F22 were not re-verified here beyond the tests named in their entries; F20 (28 ms dense city) is covered by `test_roam_perf` (warn-only on loaded machines).

## 5. Testing and CI

### 5.1 Inventory (HEAD)
- 84 Python browser/system tests in `tests/` (79 before this audit) (headless WebKit against `file://`; a few use a localhost server on port 0): game rules, roam world, saves, telemetry, referral, sign-in, i18n, voices, art, sprite alignment, performance.
- 24 Node unit files in `tests/unit/` (DOM-free, `run_all.cjs`, about 4 at a time, docs in `docs/UNIT_TESTS.md`), `telemetry-worker/test.mjs` (real SQLite), `tests/i18n/es_audit.cjs` (needs `acorn` and `acorn-walk`), one C test (`test_portable.c`, CMake `scripts/test.sh`).
- New in this audit: `test_corrupt_storage.py`, `test_save_migration.py`, `test_dev_switches_native.py`, `test_perf_budget.py`, `test_qa_f01_startpop.py`, `soak_session.py` (not a pass/fail unit test: a budgeted run), `prerelease_load.py`.
- Dependencies a clean checkout does not have: `art/source/world_out/manifest.json` and `art/pipeline/pack_audio.py` are read by 25 tests (the first run of this audit failed all of them because the sync left `art/` out: `run_ci.sh` now ships them), `acorn` for the i18n audit (the runner finds it on the Spark), Playwright and its WebKit.

### 5.2 One command
`tests/run_ci.sh` (on a Mac it syncs the tree to the Spark and runs there, never on the Mac; on the Spark it runs under `spark-claim`) calls `tests/run_ci.py`: phase 1 static (`node --check` of every game and Worker script, Node unit suite, Worker test, Spanish audit), phase 2 all functional tests in parallel (`-j`, default 4), phase 3 the timing-sensitive tests one at a time (`test_roam_perf`, `test_knight_variants`, `test_roam_world`, `test_roam_home`, `test_world_bake`). A failure in phase 2 is re-run alone once: pass-on-retry is `FLAKY`, fail-on-retry is `FAIL`; summary table, `summary.json` and logs per test, exit code 1 only on `FAIL`. `tests/run_ci.py --list` shows the split; `--only a,b`, `--skip c`, `--no-retry`, `-j N`.

### 5.3 Flaky and load-sensitive tests
From the git history and this audit's runs (a test is only called flaky if it passes alone and fails intermittently):
- Fixed by polling instead of fixed waits in recent commits: `test_roam_diplomacy` (minimap ring), `test_roam_vikings` ("Need N gold" label).
- Timing-based, load-sensitive: `test_knight_variants` (graded-frame build 52 to 116 ms on a shared Spark; budget 90 ms; also a yellow-feather edge sum that lost one frame in 1 of 3 runs), `test_roam_perf` and the frame-cost checks in `test_roam_world` and `test_roam_home` (warn-only above load 4, so they cannot fail on the Spark), `test_telemetry_v2`.
- Memory-sensitive: three parallel WebKit tests plus a soak exceeded an 8 GB `heavy` scope and were OOM-killed (observed twice); `run_ci.sh` defaults to 4 GB, so give it `MA_CI_MEM=12` when running with `-j 4` or more.
The HEAD run's own failures and retries are in 5.5.

### 5.4 Pre-release checklist script
`scripts/prerelease_check.sh` (read-only; builds and uploads nothing): `node --check` of every script **and every inline `<script>` in the html pages** (the game's own 7,000-line script lives in `index.html`), manifest PNG existence, no `.orig/.bak/.DS_Store` in the bundle, telemetry endpoint equals the production Worker (`PET_URL`) and the referral and sign-in APIs equal the production play Worker, no localhost or LAN host in the bundle, developer-switch guards present, no `NSAppTransportSecurity` exception or URL scheme in `release/Info.plist`, no URL intent filter in the Android manifest, version drift between iOS and Android, web bundle size and estimated download size, **Info.plist endpoint diff** against the last good archive (`--plist-old <Info.plist>`: reports added, removed, changed keys, and FAILS if an endpoint value that the old plist had is gone or blank: the xcodegen blanked-sign-in-URL failure), and (on the Spark, where Playwright exists) `tests/prerelease_load.py`: the bundle loads over `file://` **and** `http`, Begin is pressed, three seconds are played, no page error. On HEAD: 0 FAIL, 1 WARN (the version drift).

### 5.5 Results of the HEAD run
Run 2 of `tests/run_ci.py -j 3` on the Spark (`spark-claim -m 12`), HEAD `04544ec8` plus this audit's commits, load average 70 to 100 during the run (shared machine): **138 checks: 119 PASS, 1 FLAKY (failed in the parallel pool, passed alone), 18 FAIL**, wall 4721 s.

| Phase | Test | Result | Seconds |
|---|---|---|---|
| static | `i18n es_audit.cjs` | **FAIL** | 0 |
| parallel | `test_enter_city` | **FAIL** | 135 |
| parallel | `test_overworld` | **FAIL** | 286 |
| parallel | `test_prepare` | **FAIL** | 0 |
| parallel | `test_referral_ui` | **FAIL** | 139 |
| parallel | `test_roam_content_fixes` | **FAIL** | 129 |
| parallel | `test_roam_fog_leaks` | **FAIL** | 153 |
| parallel | `test_roam_home_sight` | **FLAKY** | 128 |
| parallel | `test_roam_minimap_hud` | **FAIL** | 243 |
| parallel | `test_roam_ui_layout` | **FAIL** | 81 |
| parallel | `test_voice_it` | **FAIL** | 0 |
| parallel | `test_voice_pt` | **FAIL** | 0 |
| parallel | `test_window_spike` | **FAIL** | 242 |
| parallel | `test_zeroad_art` | **FAIL** | 0 |
| parallel | `i18n/es_narration_test` | **FAIL** | 0 |
| parallel | `i18n/es_test` | **FAIL** | 0 |
| serial | `test_knight_variants` | **FAIL** | 1193 |
| serial | `test_roam_home` | **FAIL** | 213 |
| serial | `test_roam_world` | **FAIL** | 172 |

Re-triage of the 18 FAILs (2026-11-22 evening). Every test was exported from HEAD with `git archive` to its own Spark dir and run alone, 3 times (`spark-claim -m 8`, one at a time, load 25 to 130 from other agents), before and after the fix. Classes: **BUG** = the game was wrong, **REGRESSION** = a commit undid someone's fix, **STALE** = the game changed on purpose and the assertion did not, **LOAD** = fixed waits that a slow page cannot meet (now polled), **LEGACY** = a dead or outdated test.
| Test | Cause | Class | Fix commit | Result 3x after the fix |
|---|---|---|---|---|
| `test_roam_ui_layout` F18 | The red invalid-placement footprint was spliced into the springald-bolt branch of the projectile loop in `render()` (since f687e3a4), so it only drew while a bolt was in flight: a player placing a house over the Town Center saw no warning | **BUG** (player-visible) | `5d5e076b` | 3/3, 152 assertions in all four views (844x390, 390x844 touch and mouse, 1280x720) |
| `test_roam_ui_layout` rest | The script stopped in landscape at the Targets rows (monastery stations have no tier dots) and at the Hobelar panel (the roam start keeps the Hobelar in the scout mission, not in `units`), so **portrait, mouse and desktop (F02, F03, F04, F09, F10) never ran**; F10 used one 120 ms wait; F18 read one dark-red pixel | STALE + LOAD | `936395e9` | same runs |
| `test_roam_fog_leaks` F14 | `PE_ENDLESS.drawSeam` (the feather at the window edge) was called from inside the rally-flag loop (since 314a2de4), so it never ran unless a building with a rally point was selected; the seam step measured 56.5 with and without it | **BUG** (player-visible) | `806b8e93` | 3/3, 29 PASS; the largest colour step falls 56.5 to 27.2 (zoom 0.7) and 48.9 to 24.5 (0.3) |
| `test_roam_fog_leaks` F06 | Targets now lists enemy towns (Perth) and monastery stations on purpose; the assertion wanted "No camps found" | STALE | `26fbc0d0` | same runs |
| (found by the same read) | `setGroundOrigin` sat after the live tiles of the frame (inside the waypoint-flag block), so the frame after a window shift painted the old origin | **BUG** (one frame) | `4fe18ef6` | `test_ground_stable` 81 PASS |
| `test_roam_content_fixes` | F22: "Choose a civ" opens the civ picker now; the inline grid (6 buttons for 7 civs) is its `PE_SKIP_CIVPICK` fallback and was measured while hidden (zero-size boxes). F15 hire toast passed in all 9 quiet runs (it failed once under load) | STALE | `81b9b3b7` | 3/3, 42 PASS |
| `test_roam_minimap_hud` | The caption, `#roamMm` placement, Walking chip and the 650 ms long-press all wait on the 0.25 s HUD tick and a page timer, which run late on a loaded Spark (3 different checks failed in 3 runs) | LOAD | `9abad453` | 3/3, 69 PASS |
| `test_roam_home` | Mask check: your sleeping units and buildings see too (owner 2026-11-21, `visD`), and the eased mask needs frames to settle: 2 of 134 cells "mismatched" on the same cells every time; frame-cost check ignored the load rule; the far-camp step assumed the camp is still in `units` after a window shift | STALE + LOAD | `e5fa76dc` | 4/4, 54 PASS |
| `test_roam_world` | "HUD names the place" read the caption before the first HUD tick (failed 2 of 3 on unmodified HEAD). Residual: 2 of about 9 runs failed elsewhere (a villager never delivered gold; the walk home did not reach the Town Center), random world events, not load; the test now prints the villagers when the gold check fails | LOAD (+ residual random) | `a6d6d50c` | 4/5 at load 55 to 67 (the 5th: walk home) |
| `test_enter_city` | The village grace is the pacing model's 25 minute cap now (18e17bf1; it was 45), so "more than 1500 s left" cannot hold | STALE | `5a13dade` | 3/3, 33 PASS |
| `test_window_spike` (3 checks) | The roam start has a House beside the Town Center (it houses the 5 villagers and the scout): known identical with fixes off | STALE | `b134bce3` | 3/3, 17 PASS |
| `test_referral_ui` | **fbe0f5d7** (a commit about unit history docs) swallowed the fresh-context-per-scenario fix of 5e8b604c, so section 1's finished matches made the code field show on the first visit, and `#rcYes` never appeared; the Spanish title is upper-cased by CSS | **REGRESSION** (test only) | `7fd4156e` | 3/3, 80 PASS |
| `test_knight_variants` | A Gendarme crop with no difference between the unit shot and the empty shot (frame not drawn yet) counted as a bad crop: failed 2 of 3 at load 36 to 49 | LOAD | `b6c95a56` | 3/3, 62 PASS (6 to 7 minutes each) |
| `test_voice_it`, `test_voice_pt` | "inert: no civ declares the voice": Italy and Portugal are playable. Updated, they still guard the bank | LEGACY | `e6df6c37` | 3/3, 16 PASS |
| `test_prepare` | The banner initials font (SIL OFL, `docs/FONT_LICENSES.md`) ships; any other font or `.drs` still fails | LEGACY | `dfb087d1` | 3/3 |
| `test_zeroad_art` | `manifest_masks_<unit>.js` are mask files, not sprite manifests | LEGACY | `32420f59` | 3/3 |
| `test_overworld` | `world_decode.js` carries the mountain-pass patch (501f4a4c, e13aeffb) that the pipeline copy never got, and the nav comparison must use the as-baked `navBake` layer. Needs only `art/source/world_out` (in HEAD), not `art/source/world` | STALE copy + STALE assertion | `257ba64d`, `641439f6` | 3/3, 87 PASS |
| `i18n/es_audit`, `es_test`, `es_narration_test` | Runner and sync problems (arguments, a stale synced copy), see above | runner | in `run_ci.py` | not tests of the game |
`tests/run_ci.py` now lists every skip (`a08bfaaf`): tests that skip checks inside themselves, the excluded helpers, the by-hand i18n scripts, and a missing acorn fails the es_audit row instead of dropping it. Nothing was deleted: every legacy test still guards something real.
`test_roam_home_sight` was FLAKY (failed in the pool, passed alone). Passing: the new corrupt-storage, save-migration, dev-switch, perf-budget and F01 tests, `test_roam_perf`, `test_roam_start_view`, the unit suite, the Worker suite, all syntax checks.
Soak (60 game-minutes, two armies re-engaging, sample every 3 minutes): **WebKit PASS, Chromium PASS**. Listeners 183 to 183 (WebKit) and 183 to 185 (Chromium), intervals 5 throughout, DOM 597 to 598 and 599 to 612, particles peaked at 188 / 199, floating texts 13 / 16, corpses 26 / 36, frame cache 451 to 561 MB (WebKit) and 413 to 643 MB (Chromium; under the 800 MB cap), Chromium JS heap 40 to 49 MB (flat). Canvases *created* (a monotonic counter, not live canvases) rose from 64 to 573 on WebKit and 342 to 1,186 on Chromium over the hour, about 10 to 14 a minute; with a flat heap they are collected, but they are the thing to look at if an iPhone shows growth.

### 5.6 What was not run
The C engine tests (`scripts/test.sh`, CMake) were not run: the slim release does not use that engine. `test_world_bake` and anything that needs `art/source/world` sources skip themselves without them. Real-device tests: not run (rule).

### 5.7 Developer switches in the shipped apps
Question: `?cheat`, `?spawn=`, `?fresh`, `#sandbox` are allowed on `file://` and localhost by the guard in `index.html` and `roam.js`, and the iOS and Mac apps load `file://` (`loadFileURL` of the bundled `index.html`): could any of them be switched on in a release? Findings: (1) the iOS and Mac shells load one fixed URL with no query and no hash (`ios/OEWebGame.m` `loadFileURL`), have **no URL scheme** (`release/Info.plist` has no `CFBundleURLTypes`) and no associated domains, and the page's own navigations only set `location.hash` to `menu` or `camp=...`/`campmenu=...` (`index.html` lines near 647, 5947, 7022) after the game's own buttons; the Android shell loads `https://appassets.androidplatform.net/game/...` (not `file://` or localhost, so the guard already fails there), allows only that origin in `shouldOverrideUrlLoading`, and has no VIEW intent filter. So **no input path exists today**. (2) That would stop being true the day associated domains or App Links are added for the referral programme (`/r/<CODE>` landing, RETENTION_PLAN section 6), because a link could then open the app at a URL. **Hardening made (commit `8b015bcf`):** the guards now also require that none of `OE_NATIVE_INTRO`, `OE_MAC`, `OEAndroid` (injected by the three shells at document start) is set, so the switches are dead in every shipped app even from `file://`; the test rigs, which set none of those, keep them. `tests/test_dev_switches_native.py` has a control (without the flag `?fresh`, `?cheat`, `?spawn` work, so the test can fail) and, for each of the three flags, asserts `?fresh` wipes nothing, `?spawn` loads no `devspawn.js`, `?cheat` leaves resources alone, `#sandbox` starts nothing. Other URL switches (`?art=proc`, `?tint=0`, `?load3d=0`, `#roam`) change rendering only. A build flag was not needed.

### 5.8 Test traffic never reaches the production Workers (2026-11-22)
Our own Playwright runs were 94% of the live "new web players" on 20-22 Nov (`docs/STATS_2026-11-22.md`). Fixed client side, for the next normal release (nothing deployed, no D1 row deleted): `ios/WebGame/notel.js` (`PE_NOTEL()`: webdriver, `?notel`, `pe_notel`, localhost / `*.test` / `file://` outside the native apps) gates every call to the stats and play Workers, and `tests/pw_common.py` aborts those hosts in every test and tool browser context. Tests that assert on beacons force a mock with `pe_telforce`. Details and rules for new tests: `docs/TELEMETRY_TESTING.md`. Release checklist: confirm the shipped build contains `notel.js` first in `index.html` and that a Playwright run against the build shows zero requests to `*.workers.dev`.

## 6. Operations

### 6.1 Telemetry Worker health
From `docs/TELEMETRY_V2.md` (limits read 2026-11-21 from Cloudflare's pages; not re-read here): D1 free plan 100,000 rows written and 5,000,000 rows read per day, 5 GB; Workers 100,000 requests and 10 ms CPU per request. Today every v1 event row costs 3 rows written (two indexes); V2 uses `WITHOUT ROWID` counters so one upsert is one row. Cost model: about 41k rows/day at 1,000 daily players with default sampling, 72k after the first year when the purge runs; **above about 2,000 daily players lower `telemetry_sample` or `telemetry_legacy_pct`** (no app release needed). Retention: the 03:17 UTC cron deletes raw rows after `telemetry_raw_days` (365) and counters after 400 days. The owner decided on 2026-11-21 that nothing is deleted and `ev_e` stays. Live check on 2026-11-22: `GET /v1/config` answers with the V2 keys, so the V2 Worker is deployed; it does not include `civ_paid` (see 6.3). No POST was sent to production by this audit.
Health gaps: nobody is alerted when D1 rows written approach 60k (the doc says to watch the Cloudflare dashboard by hand); the dashboard (`/admin`, owner key) has no error-rate card for `err`.

### 6.2 Dashboard and crash/ANR visibility
`err` events (JS errors, rejections, with file and line) are the only crash signal. Missing: native crash counts (an iOS OOM web-process kill, an Android ANR or renderer death) and "ended without a clean exit". Design with no new native code: at boot set `localStorage pe_run_open = <session id>`; clear it on `pagehide` and when hidden; at the next boot, if `pe_run_open` is still set and the previous run was in the foreground, count one `d_end why=killed` (a new enum value in `v2.js`, which is a Worker change and needs the owner's deploy approval). App Store Connect and Play Console crash reports cover native crashes only and need no code (iOS web-process kills do not appear there because the app does not crash). P1, rows 7.

### 6.3 Remote kill switches (inventory)
All served by `GET /v1/config` (`telemetry-worker/src/config.js`, mirrored in `ios/WebGame/remoteconfig.js`, equality tested by `tests/test_remote_config.py`), cached 6 h on the phone (never asked on the first launch), 1 minute in the Worker, changed with one SQL line on the `config` table. Production values read 2026-11-22:
| Flag | Production | Turns off |
|---|---|---|
| `updates_ui` | true | the Settings "Updates" card (email list, Rate link) |
| `review_prompt` | true | the native rating request |
| `review_min_sessions / _days / _gap_days / _crash_days / _max_per_year` | 0 / 0 / 0 / 0 / 3 | spacing of the rating prompt (0 = v1 behaviour) |
| `web_signin_required` | **true** | `false` opens the browser game to everyone (apps ignore it) |
| `referral_ui`, `referral_promo_card` | false | Recruit Your Army |
| `notify_prompt`, `push_ui` | false | notification prompts (no native push code yet) |
| `store_ui` | false | the store |
| `telemetry_v2` | true | all V2 events (instant on the Worker, up to 6 h on phones) |
| `telemetry_sample` | 100 | percent of installs that send anything; **0 = global telemetry off** |
| `telemetry_legacy_pct`, `telemetry_legacy_ms`, `telemetry_raw_days` | 100, false, 365 | cost controls |
| `civ_paid` | **absent in the live answer** | comma list of locked civs (client default '' = none). The live Worker predates this key: a Worker deploy is needed before it can be used as a kill switch |
Not remotely switchable: the civ list itself (a build change), the dev-switch guard (a build change), Spanish, tutorials, the open-world content flags (`IMPERIAL_ON` and similar constants inside `index.html`). A bad content bug therefore needs a build; `civ_paid` is the one lever that removes content without one (locks the picker; the civ remains in the world).

### 6.4 Rollback plan
- **Server:** `telemetry_v2 = 0` or `telemetry_sample = 0` (instant on the Worker); `wrangler rollback` for the Worker; D1 migrations are additive (`0003_v2.sql` adds `agg` and `ms` only and changes nothing existing).
- **Store builds:** an App Store build cannot be reverted: the previous version is re-submitted as a new build number (so keep the last good archive, its `Info.plist` and its signing profile: the prerelease script diffs against it), or the new build is pulled from phased release/removed from sale; Play: halt the staged rollout and promote the previous bundle with a higher versionCode. Use **phased release** (iOS) and **staged rollout** (Play, 10 percent first) for the next build.
- **Client data:** saves are versioned and refused cleanly (1.3), so an older build ignores a newer save and starts fresh (see the quarantine recommendation, row 8); do not change a persisted key's meaning without a version bump.
- **Web:** Pages keeps previous deployments; redeploy the last good one (owner).

### 6.5 Release notes
`docs/RELEASE_NOTES_NEXT.md` (draft, player-facing, no mention of how art or audio was made). It describes only what is in HEAD and flags which lines depend on Q1 (civs) and on the owner's feature flags.

### 6.6 Store metadata and screenshots (list only)
Needed for the next submission: updated description and "What's New" (from the release notes), keywords re-check, screenshots per device size for the new civs and the open world (the current sets were not reviewed here), a Spanish listing, privacy policy URL (the patched page), support URL, age-rating questionnaires (3.2), App Privacy and Data safety answers (3.1), App Review notes (describe the optional invite and email features and that features are remotely disabled until announced; no sign-in is needed in the app), export-compliance answer (the plist has `ITSAppUsesNonExemptEncryption = false`), Play content rating (IARC) and Data safety. Versions: iOS/Mac `MARKETING_VERSION 1.2.1` (build 13), Android `versionName 1.2` (`versionCode 10200`).

## 7. Developer experience
`docs/README.md` (new) indexes every document in `docs/` by area with its status. `docs/DEV_SWITCHES.md` now says the switches are off in the native apps. How to run everything: `tests/run_ci.sh`; before a build: `scripts/prerelease_check.sh --plist-old <last archive's Info.plist>`; the soak: `python3 tests/soak_session.py --minutes 60` on the Spark.

## 8. Open questions for the owner (each with a recommended default)
1. **How do Spain, HRE, Italy and Portugal ship in the next build?** They are in HEAD; locked cards have no purchase flow. *Default:* ship the next build with all four playable and free as a launch gift (`civ_paid` empty), and build the unlock later for the next civ, because a dead "unlock" button risks review and the entitlement server does not exist. Alternative: keep them as enemies only by hiding locked cards (0.5 d).
2. **Apply the privacy patches and store form answers before the build goes to review?** *Default:* yes, in this order: patches reviewed, Pages page deployed together with the build, forms updated, then upload.
3. **Phased release / staged rollout for the next build?** *Default:* yes (iOS phased release, Play 10 percent) because there is no iPhone memory number yet.
4. **Who confirms asset licences (3.5)?** *Default:* the owner confirms terms for TRELLIS.2, Hunyuan3D, the voice models and the music source in one sitting using the ledger the agent prepares; unresolved rows block only the territories they restrict.
5. **Lower the decoded frame cap to about 500 MB on phones with 4 GB or less?** *Default:* yes, after one measurement on the owner's phone with Safari Web Inspector (the agent will not touch the phone).
6. **Add a native "was the last run killed" counter (needs a Worker deploy)?** *Default:* yes, it is the only crash signal for iOS memory kills.
7. **Deploy the current Worker so `civ_paid` exists remotely?** *Default:* yes, together with the next build (15 minutes, additive).
8. **Quantize the 5,821 RGBA sprites to palette?** *Default:* not before the next build; do it in a branch with side-by-side screenshots for the owner's approval, expected saving 100 MB or more.
9. **Save quarantine and a "Reset saved games" button in the pause menu?** *Default:* yes, quarantine first (invisible), the button second.
10. **Align Android to 1.2.1 or iOS to 1.2?** *Default:* align Android to the iOS number at the next Android release so the store text matches.

## What this audit changed (all small commits, tests first where code changed)
| Commit | Change |
|---|---|
| `5487aaa9` | `index.html`: corrupt volume settings no longer throw; new `tests/test_corrupt_storage.py` |
| `8b015bcf` | developer switches inert under the native shell flags (`index.html`, `roam.js`); `tests/test_dev_switches_native.py` |
| `59a7ce3d` | `tests/test_save_migration.py` |
| `2ccf4d8b`, `dd4c114a` | `tests/run_ci.py`, `run_ci.sh`, `soak_session.py`, `scripts/asset_audit.py`, `scripts/prerelease_check.sh/.py`, `tests/prerelease_load.py` |
| `b62df036` | `tests/test_perf_budget.py` |
| `10cbdcac` | `tests/test_qa_f01_startpop.py` |
| `bf2fe00b` | one Spanish string |
| `012c62a3` | OFL licence text shipped with the font |
| `a5c6d487` | `docs/PRIVACY_UPDATES_NEEDED.md` section 9, `docs/patches/` (two patches, not applied) |
| the commits of this document | `docs/PRODUCTION_READINESS.md`, `docs/README.md`, `docs/RELEASE_NOTES_NEXT.md`, QA finding statuses |
Not done on purpose: deleting or re-encoding any asset, changing a build setting, touching the store, deploying a Worker, running anything on the Mac or the phone.
