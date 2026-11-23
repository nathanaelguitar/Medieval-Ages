# Medieval Ages (Roam World) — QA Findings

**Test Date:** 2026-11-21
**Branch:** `feature/neon-qa`
**Scope:** 36 distinct headless browser runs on Spark (`webkit` and `chromium`) across phone landscape (`844×390`), phone portrait (`390×844`), and desktop (`1280×720`), covering all 4 civilizations (`fra`, `sco`, `eng`, `spa`), English and Spanish (`pe_lang=es`), save/reload, combat, encounters, fog of war, cities, long walks, Home view, defeat/restart, edge cases, and dense-city performance.
**Page errors across all 36 runs:** `0` uncaught JS exceptions.

---

## Executive Summary by Severity

| Severity | Count | Summary |
|---|---:|---|
| **Blocker** | 0 | No hard crashes, soft-locks, or uncaught exceptions observed. |
| **Major** | 13 | Over-cap `6/5` start blocking villager training; broken portrait command panel & squished oval minimap; unstyled static `»` send-home button warping minimap; enemy bandit banners/labels leaking through undiscovered fog; Overview Map maphack revealing undiscovered camps & Targets on frame 1; unreadable Merchant buy/sell buttons; minimap opening Overview Map while paused; Overview Map label/zoom overlaps; viewport resize stranding minimap caption & clipping Hotkeys card; Mercenary hiring ignoring pop cap & omitting squad counts; fog-of-war popping on small pans; rivers splitting walled cities without bridges. |
| **Minor** | 8 | Harsh active-window / ghost-ground diagonal seam; `"Mercenary camp"` untranslated in Spanish + attribution typo; off-window Hobelar hard to locate/cancel & `IDLE` grouping scout with villagers; single-unit panels missing unit names & misaligned `✕`; mixed selection icon badges & hidden invalid placement ghost; stale minimap caption after Home jump & `"Stop"` vs `×` toast mismatch; 28 ms frame spike at zoom `0.3` in Paris; mercenary toast singular/plural grammar & `"Wood"` vs `"Wood Yard"` naming. |
| **Cosmetic** | 1 | Intermittent black-only encounter label rendering in WebKit, `"In Burgos"` when outside walls, unbalanced 3-civ Defeat grid, blocky dirt/grass ground patches. |

### Quick Index (Grouped by Severity)

#### Major (13)
- **[F01](#f01-starting-population-is-over-cap-65-on-frame-1-blocking-villager-training)** — Starting population is over cap (`6/5`) on frame 1, blocking villager training in all 4 civs.
- **[F02](#f02-portrait-command-panel-crushed-to-168-px-clipping-buttons-titles-and-close-button)** — Portrait (`390×844`) command panel crushed to 168 px, clipping buttons, hiding titles, and pushing stats/`✕` off-panel/off-screen.
- **[F03](#f03-round-minimap-squished-into-a-horizontal-oval-in-phone-portrait)** — Round minimap squished into a `112×63` (`120×71`) horizontal oval on narrow/portrait screens (`<= 480 px`).
- **[F04](#f04-send-group-home-button-roamhomesend-is-unstyled-position-static-distorting-the-round-minimap)** — `»` ("Send group home", `#roamHomeSend`) lacks `position: absolute` and styling, distorting the round minimap into an egg whenever > 12 km from home.
- **[F05](#f05-enemy-bandit-war-banners-camp-flags-and-labels-render-brightly-over-undiscovered-fog-of-war)** — Enemy bandit war banners, camp flags, tier pips, and `"Bandit camp"` labels render brightly over completely undiscovered fog of war.
- **[F06](#f06-opening-the-overview-map-reveals-undiscovered-territory-and-lists-3-undiscovered-bandit-camps-in-targets-on-frame-1)** — Opening Overview Map on frame 1 reveals ~150 km of undiscovered world and populates `Targets` with 3 undiscovered Bandit camps.
- **[F07](#f07-merchant-panel-buttons-omit-what-resource-is-bought-and-how-much-gold-is-earned-on-sale)** — Wandering Merchant panel buttons (`Buy 49g`, `Sell 100`) omit the resource bought and gold payout on sale.
- **[F08](#f08-tapping-the-minimap-while-paused-opens-the-overview-map-over-the-pause-overlay-and-closing-it-unpauses)** — Tapping the minimap while paused opens the Overview Map on top of `#pauseOv`, and closing the Map unpauses the game.
- **[F09](#f09-overview-map-labels-severely-overlap-and-targets-panel-covers-zoom-controls)** — Overview Map encounter/city labels and roster badge overlap heavily, and the `Targets` / `Objetivos` panel covers the `+` / `-` zoom buttons.
- **[F10](#f10-viewport-resize-strands-roammm-away-from-the-minimap-and-hotkeys-card-clips-off-screen-in-portrait)** — Resizing the viewport strands `#roamMm` (caption + Walking chip) far from the minimap, and `#keyCard` clips off the left edge in portrait.
- **[F11](#f11-mercenary-camp-hiring-bypasses-population-cap-185-and-buttons-omit-squad-size)** — Mercenary camp hiring bypasses population cap (`18/5` pop) and hire buttons do not state squad count (`4`).
- **[F12](#f12-undiscovered-ghost-city-walls-and-rivers-pop-through-fog-of-war-during-small-camera-pans)** — Small camera pans near the fog edge cause undiscovered ghost city walls/rivers to abruptly pop in front of the mist and disappear again.
- **[F13 FIXED, see UNIT_TEST_FINDINGS F3](#f13-rivers-cut-directly-through-walled-cities-without-bridges-and-place-city-centres-on-water)** — Rivers bisect walled cities (Tours, Paris) with no bridges, breaking walls at water and placing city labels/centers on water tiles.

#### Minor (8)
- **[F14](#f14-harsh-diagonal-active-window-seam-between-live-tiles-and-blurry-ghost-ground)** — Harsh diagonal active-window seam between live tiles and blurry ghost ground (especially rivers and zoom `0.3`).
- **[F15](#f15-spanish-localization-gaps-untranslated-mercenary-camp-and-attribution-typo)** — Spanish localization: `"Mercenary camp"` left untranslated in English, plus `"dominio publico"` typo (missing accent).
- **[F16](#f16-off-window-exploring-hobelar-cannot-be-easily-selected-or-cancelled-and-idle-selects-hobelar-with-villagers)** — Off-window exploring Hobelar is deselected with no Scout button/chip to find/stop him; `IDLE` selects Hobelar together with idle villagers.
- **[F17](#f17-single-unit-panels-villager-hobelar-omit-unit-names-and-misalign-the-close-button)** — Single-unit selection panels omit unit names (`Villager`, `Hobelar`) and place the red `✕` button mid-panel.
- **[F18](#f18-mixed-selection-shows-incomplete-unit-count-badges-invalid-placement-ghost-hidden-behind-buildings)** — Box-selecting mixed unit types shows count badge only on villagers next to `"8 units"`; invalid building ghost is occluded behind the TC.
- **[F19](#f19-stale-minimap-caption-after-home-view-jump-and-walk-toast-stop-wording-mismatch)** — Minimap caption lags after jumping to Home view; walk toast says `"click/tap Stop"` while the chip only shows `×`.
- **[F20](#f20-dense-city-panning-at-max-zoom-out-03-spikes-frame-time-to-28-ms)** — Dense city (Paris, 116 scenery buildings) panning at max zoom-out (`0.3`) spikes render frame time to `28 ms`.
- **[F21](#f21-mercenary-toast-singularplural-grammar-wood-vs-wood-yard-naming-and-reused-encounter-icons)** — Mercenary toasts use singular nouns (`"Hired 4 Pikeman"`, `"Hired 4 Archer"`), `"Wood"` vs `"Wood Yard"` naming mismatch, and reused Barracks/House icons on encounters.

#### Cosmetic (1)
- **[F22](#f22-intermittent-black-only-encounter-labels-in-webkit-in-burgos-outside-walls-unbalanced-defeat-grid-and-blocky-ground-patches)** — Intermittent black-only encounter label rendering in WebKit, `"In Burgos"` outside walls, orphan button in 3-civ Defeat grid, blocky dirt/grass patches.

---

## Detailed Findings

### Major Findings

#### F01: Starting population is over cap (`6/5`) on frame 1, blocking villager training
- **Status (2026-11-22, checked on HEAD by the run in docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: tests/test_qa_f01_startpop.py, all 7 civs start at pop 5/10 and a villager queues.
- **Severity:** Major
- **Area:** Start / TC Queue / Population Cap
- **Screenshots:** `docs/qa_shots/01_start_land_settled.png`, `docs/qa_shots/05_tc_queue_pop_limit.png`
- **What happened:** Every new Roam game starts with 1 Town Center (5 pop cap), 5 villagers, and 1 Hobelar scout (`PE_SCOUT.spawn()`), putting population at **`6/5`** immediately on start across all 4 civs (`fra`, `sco`, `eng`, `spa`). Selecting the Town Center and queueing villagers deducts food (e.g. 5 villagers = 250 food), trains the first villager to 100% (`12/12`), and then permanently stalls with `"Population limit: build a House"` until a house is built.
- **Expected:** Starting population should be at or below pop cap (e.g., TC grants 10 pop cap, or the starting Hobelar does not exceed initial cap, or players start with a House) so a new player can immediately train villagers as expected in an AoE Feudal start.
- **Actual:** `pop: [6, 5]` on frame 1 in `01_start_land`, `02_start_port`, `03_start_desk`, `04a_civ_sco`, `04b_civ_eng`, `04c_civ_spa`, and `25_chromium_land`.
- **Repro (`actions.json`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "state"},
  {"do": "js", "code": "const tc = buildings.find(b=>b.team===0&&b.type==='tc'); selection=[tc]; refreshPanel(true); document.querySelector('#panel .abtn').click();"},
  {"do": "ff", "steps": 300},
  {"do": "state"},
  {"do": "shot", "name": "pop_limit_hit"}
]
```

#### F02: Portrait command panel crushed to 168 px, clipping buttons, titles, and close button
- **Status (2026-11-22, re-verified on HEAD by tests/test_roam_ui_layout.py, 3 of 3 runs, 152 assertions in 844x390, 390x844 touch and mouse and 1280x720; docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: panel keeps the safe width in portrait, floor height, close button inside the viewport, in all four views.
- **Severity:** Major
- **Area:** Phone Portrait (`390×844`) Layout / HUD
- **Screenshots:** `docs/qa_shots/02_port_settled.png`, `docs/qa_shots/02_port_tc_panel.png`, `docs/qa_shots/02_port_hob_panel.png`, `docs/qa_shots/21b_port_es_start.png`
- **What happened:** At `390×844` portrait, `#panel` measures `left: 70, right: 238` (`width: 168 px`) floating at `top: 595..666`.
  - With 5 villagers selected: `"Garrison"` is truncated to `"Ga"` (`"Gua"` in Spanish) and overlapped by the red `✕` close button.
  - With Town Center selected: the `"Town Center"` / `"Centro urbano"` title vanishes completely, `"Delete"` is clipped to `"D"`, and `1400/1400` plus the red `✕` button overflow completely outside the panel box to the right.
  - With Hobelar selected: the attack/reload/speed stats and all stance icons overflow out of the panel box across the viewport, and the red `✕` close button is pushed off-screen.
- **Root cause observed:** In `ios/WebGame/index.html`, `body.desk #panel { left: calc(70px + ...); right: calc(152px + ...) }` (line 422) has higher selector specificity than `@media (orientation:portrait) { #panel { left: 10px; right: 10px; bottom: 178px } }` (line 211), so narrow/portrait viewports with `body.desk` inherit `bottom: 178px` from portrait but keep `left: 70px; right: 152px` (`390 - 222 = 168 px`).
- **Expected:** In portrait orientation, `#panel` should span full safe width (`left: 10px; right: 10px`) with all titles, stats, action buttons, and `✕` neatly contained inside its border.
- **Actual:** Crushed 168 px panel with severe clipping and overflow.
- **Repro (`--w 390 --h 844`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "shot", "name": "port_vill"},
  {"do": "js", "code": "selection=[buildings.find(b=>b.team===0&&b.type==='tc')]; refreshPanel(true);"},
  {"do": "wait", "ms": 200},
  {"do": "shot", "name": "port_tc"},
  {"do": "js", "code": "selection=[units.find(u=>u.type==='hob')]; refreshPanel(true);"},
  {"do": "wait", "ms": 200},
  {"do": "shot", "name": "port_hob"}
]
```

#### F03: Round minimap squished into a horizontal oval in phone portrait
- **Status (2026-11-22, re-verified on HEAD by tests/test_roam_ui_layout.py, 3 of 3 runs, 152 assertions in 844x390, 390x844 touch and mouse and 1280x720; docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: the minimap stays 1:1 (canvas and wrapper) in all four views.
- **Severity:** Major
- **Area:** Phone Portrait (`390×844`) Minimap
- **Screenshots:** `docs/qa_shots/02_port_settled.png`, `docs/qa_shots/21b_port_es_start.png`, `docs/qa_shots/22b_resized_portrait.png`
- **What happened:** At `390×844` (and any viewport `<= 480 px` wide, including mobile touch emulation), the round roam minimap `#mmWrap.mmRound` renders as a squished horizontal oval (`120×71 px`; canvas `112×63 px`) instead of a circle, distorting the circular mist, map geometry, and camera diamond. Also `#roamMm` (`left: 248`) slightly overlaps `#resbar` (`right: 250`).
- **Root cause observed:** `ios/WebGame/index.html:378` sets `@media (max-width:480px) { #mm { width: 112px; height: 63px } }`, which overrides the square `128×128` canvas dimensions set by `endless.js` without matching `#mmWrap.mmRound`.
- **Expected:** Roam minimap remains circular (`1:1` aspect ratio) at all phone portrait widths.
- **Actual:** `112×63` horizontal ellipse.
- **Repro:** Run `qa/run_qa.sh actions.json port_mm --w 390 --h 844` with `[{"do":"begin"},{"do":"wait","ms":1500},{"do":"shot","name":"mm"}]`.

#### F04: Send-group-home button (`#roamHomeSend`) is unstyled `position: static`, distorting the round minimap
- **Status (2026-11-22, re-verified on HEAD by tests/test_roam_ui_layout.py, 3 of 3 runs, 152 assertions in 844x390, 390x844 touch and mouse and 1280x720; docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: the send-home button sits on the rim, 36 px target, absolute, the minimap stays round.
- **Severity:** Major
- **Area:** Roaming / Minimap Rim Controls
- **Screenshots:** `docs/qa_shots/11_walk_mid.png`, `docs/qa_shots/11_walk_after_shifts.png`, `docs/qa_shots/12_home_view.png`, `docs/qa_shots/22b_resized_portrait.png`, `docs/qa_shots/28_merc_es.png`
- **What happened:** Whenever the player's group is more than 12 km from home (`PE_ROAM.canSendHome === true`), `#roamHomeSend` (`»`) switches to `display: block`. Because it lacks `position: absolute` and theme styles, it renders as a default grey browser button (`background: rgb(192,192,192)`, `position: static`) in normal flow underneath `<canvas id="mm">` inside `#mmWrap.mmRound`. This stretches `#mmWrap` from `136×136` to `136×154` (landscape) and `120×71` to `120×89` (portrait), producing a dark crescent void at the bottom of the gold minimap border, and in portrait (`22b_resized_portrait.png`) the `»` button overlaps the `"Near Tours"` caption.
- **Root cause observed:** `ios/WebGame/endless.js:500` applies shared styles to `#mmHome,#mmRec{position:absolute;...}` and omits `#roamHomeSend` from that selector list, only setting `left:31px;top:2px;width:18px;height:18px;...` on `#roamHomeSend`.
- **Expected:** `#roamHomeSend` should sit cleanly on the top-left rim beside `#mmHome` with `position: absolute` and matching dark/gold styling, leaving `#mmWrap` perfectly circular.
- **Actual:** Grey static button below the minimap canvas warping `#mmWrap` into an egg shape.
- **Repro (`actions.json`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "js", "code": "PE_ROAM.teleport(PE_ROAM.home.x + 80, PE_ROAM.home.y + 40);"},
  {"do": "wait", "ms": 500},
  {"do": "js", "code": "(() => { const s=document.getElementById('roamHomeSend'); return {pos:getComputedStyle(s).position, bg:getComputedStyle(s).backgroundColor, mmWrap:document.getElementById('mmWrap').getBoundingClientRect()}; })()"},
  {"do": "shot", "name": "warped_minimap"}
]
```

#### F05: Enemy bandit war banners, camp flags, and labels render brightly over undiscovered fog of war
- **Status (2026-11-22, checked on HEAD by the run in docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: tests/test_roam_fog_leaks.py F05 checks all pass.
- **Severity:** Major
- **Area:** Fog of War / Bandit Camps
- **Screenshots:** `docs/qa_shots/15_unseen_bandit_fog.png`
- **What happened:** When an active-window chunk holds an undiscovered bandit camp (`PE_ENDLESS.discovered(gx, gy) === false`), the bandit units themselves are hidden, **but** their tall red/gold English lion war banners, the red bandit camp flag, tier pip, and `"Bandit camp"` text label are drawn vividly right on top of solid grey unexplored mist.
- **Root cause observed:** `PE_RENC.draw()` (`ios/WebGame/roamenc.js:344-360`) draws banners, tier dots, and encounter names for every encounter in the active window without checking `PE_ENDLESS.discovered()` or `PE_ENDLESS.sees()`, and the unit banner renderer in `index.html` draws banners for hidden enemy units (note also `fogShows(bandits[0])` returned `true` while `PE_ENDLESS.hides()` hid the sprite).
- **Expected:** Undiscovered bandit camps and out-of-sight enemy units/banners/flags/labels must be completely hidden under fog of war.
- **Actual:** Three war banners, red camp flag, tier pip, and `"Bandit camp"` label float starkly over unexplored fog.
- **Repro (`actions.json`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "js", "code": "const st=PE_WINDOW.state(), hm=PE_ROAM.home; const c=PE_RENC.list('bandits').map(p=>({...p,...PE_RENC.posOf(p.id)})).sort((a,b)=>Math.hypot(a.gx-hm.x,a.gy-hm.y)-Math.hypot(b.gx-hm.x,b.gy-hm.y))[0]; PE_WINDOW.shiftTo(Math.floor((c.gx-MAP/2)/st.CH)*st.CH, Math.floor((c.gy-MAP/2)/st.CH)*st.CH); PE_ENDLESS.lookAt(c.gx, c.gy);"},
  {"do": "wait", "ms": 400},
  {"do": "shot", "name": "unseen_bandit_fog"}
]
```

#### F06: Opening the Overview Map reveals undiscovered territory and lists 3 undiscovered bandit camps in Targets on frame 1
- **Status (2026-11-22, re-verified on HEAD by tests/test_roam_fog_leaks.py, 3 of 3 runs, 29 checks): ** **FIXED**: the Map draws nothing on undiscovered ground and no bandit camp is listed on frame 1 (Targets lists enemy towns and monastery stations on purpose: the old "No camps found" assertion was stale, now asserts no camp or fort).
- **Severity:** Major
- **Area:** Fog of War / Overview Map / Exploration
- **Screenshots:** `docs/qa_shots/14_overview_map.png`, `docs/qa_shots/21a_map_es_land.png`
- **What happened:** Immediately after starting a fresh game (without moving a single unit or scouting), tapping the minimap opens the Overview Map with a large ~150 km bright revealed region around Tours showing undiscovered cities (`Le Mans`, `Angers`, `Blois`, `Châteauroux`, `Chinon`), `Bandits`, `Monastery`, `Relic shrine`, `Merchants`, and `Hunting grounds`. Simultaneously, the `Targets` panel is already populated with 3 undiscovered Bandit camps (`109 km`, `122 km`, `124 km`) with working `"Send group"` buttons.
- **Root cause observed:** `PE_RENC.targets()` (`ios/WebGame/roamenc.js:376`) checks `if (!S.seen[p.id] && !(op && e && e.visible(op))) return;`, falling back to `overworld.js`'s own large visibility radius instead of `PE_ENDLESS.discovered()`.
- **Expected:** The Overview Map and `Targets` list in Roam should respect Roam's discovered fog of war (`No camps found yet. Explore to find them.` until actually scouted).
- **Actual:** Instant maphack revealing ~150 km of encounters and 3 raid targets on frame 1.
- **Repro (`actions.json`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "js", "code": "PE_ROAM.openMap();"},
  {"do": "wait", "ms": 1200},
  {"do": "js", "code": "document.getElementById('rtTargets').innerText"},
  {"do": "shot", "name": "overview_map_frame1"}
]
```

#### F07: Merchant panel buttons omit what resource is bought and how much gold is earned on sale
- **Status (2026-11-22, checked on HEAD by the run in docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: tests/test_roam_content_fixes.py F07 passes (its F15 and F22 checks failed in the loaded run, see those entries).
- **Severity:** Major
- **Area:** Encounters / Merchant Command Panel
- **Screenshots:** `docs/qa_shots/18_merchant_panel.png`
- **What happened:** Selecting a Wandering Merchant (`Wandering Peddler`) shows 5 buttons in `#panel`: `Buy 49 [gold]`, `Sell 100 [food]`, `Buy 53 [gold]`, `Sell 100 [wood]`, `Buy 65 [gold]`.
  - None of the three `Buy` buttons tell the player **which resource** (food/wood/stone) or **what quantity** they are buying.
  - Neither `Sell` button tells the player **how much gold** they will receive for selling 100 food or 100 wood.
  - Players only find out `"49 gold → 100 food"` in a toast *after* spending their resources.
- **Root cause observed:** `roamenc.js:275` sets `s: T(buy ? 'Buy' : 'Sell'), c: o.give.qty + o.give.res`, discarding the detailed `l` string (`Buy 100 food for 49 gold`) on the compact button.
- **Expected:** Each trade button should clearly indicate both sides of the trade (e.g., `+100 Food / 49g` or resource icon + payout).
- **Actual:** Ambiguous `"Buy 49g"`, `"Buy 53g"`, `"Buy 65g"`, `"Sell 100f"`, `"Sell 100w"`.
- **Repro (`actions.json`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "js", "code": "const hm=PE_ROAM.home, m=PE_RENC.list('merchant').map(p=>({...p,...PE_RENC.posOf(p.id)})).sort((a,b)=>Math.hypot(a.gx-hm.x,a.gy-hm.y)-Math.hypot(b.gx-hm.x,b.gy-hm.y))[0]; PE_ROAM.teleport(m.gx+3,m.gy+3); PE_ENDLESS.lookAt(m.gx,m.gy); selection=[buildings.find(b=>b.enc===m.id&&b.use)]; refreshPanel(true);"},
  {"do": "wait", "ms": 300},
  {"do": "shot", "name": "merchant_panel"}
]
```

#### F08: Tapping the minimap while paused opens the Overview Map over the Pause overlay, and closing it unpauses
- **Status (2026-11-22, checked on HEAD by the run in docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: tests/test_roam_fog_leaks.py F08 checks all pass.
- **Severity:** Major
- **Area:** Pause / Minimap / Modal State
- **Screenshots:** `docs/qa_shots/14_minimap_while_paused.png`
- **What happened:** When the game is paused (`setPaused(true)`, `#pauseOv` displayed `display: flex`), tapping the minimap (`#mm`) opens the full Overview Map (`mapOpen: true, owOpen: true`) while `#pauseOv` stays open (`display: flex`) underneath. Closing the Overview Map calls `setPaused(false)` (`roam.js:507`), unexpectedly unpausing the game behind the player's back.
- **Expected:** Tapping the minimap while paused should either be blocked by the pause modal or preserve the paused state on close without stacking two modals.
- **Actual:** Overview Map opens on top of active `#pauseOv` and clears `paused` on close.
- **Repro (`actions.json`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "js", "code": "setPaused(true); const mm=document.getElementById('mm'), r=mm.getBoundingClientRect(); mm.dispatchEvent(new PointerEvent('pointerdown',{clientX:r.left+r.width/2,clientY:r.top+r.height/2,pointerId:1,bubbles:true})); mm.dispatchEvent(new PointerEvent('pointerup',{clientX:r.left+r.width/2,clientY:r.top+r.height/2,pointerId:1,bubbles:true}));"},
  {"do": "wait", "ms": 1000},
  {"do": "js", "code": "({mapOpen:PE_ROAM.mapOpen, paused, pauseOv:getComputedStyle(document.getElementById('pauseOv')).display, owOpen:PE_OW.isOpen()})"},
  {"do": "shot", "name": "minimap_paused"}
]
```

#### F09: Overview Map labels severely overlap and `Targets` panel covers zoom controls
- **Status (2026-11-22, re-verified on HEAD by tests/test_roam_ui_layout.py, 3 of 3 runs, 152 assertions in 844x390, 390x844 touch and mouse and 1280x720; docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: Targets stays clear of the zoom buttons and the Whole map button and inside the viewport, rows keep the tier dots on the name line, labels refuse overlaps, in all four views (the test used to stop before these views ran).
- **Severity:** Major
- **Area:** Overview Map Layout (Phone Landscape & Portrait)
- **Screenshots:** `docs/qa_shots/14_overview_map.png`, `docs/qa_shots/21a_map_es_land.png`, `docs/qa_shots/21b_map_es_port.png`
- **What happened:**
  - In **phone landscape (`844×390`)**: The `#rtTargets` (`Targets` / `Objetivos`) box on the right overlaps the map's `+` and `-` zoom buttons (completely hiding `+` in English and covering both `+` and `-` in Spanish). On the map itself, the army roster pill (`5`) directly covers `"Tours"` (reading `"5urs"`), and `"Hunting ground"`, `"Monastery"`, `"Bandits"`, `"Angers"`, and `"Relic shrine"` labels collide.
  - In **phone portrait (`390×844`)**: All nearby encounter badges and labels stack into an unreadable pile (`"Mercader Mans"`, `"Coto de caza Monasterio"`, `"MercadeBandidos"`), `"Campamento de bandidos"` wraps the red tier dot onto a separate line and `"Botín 120"` wraps `120` onto a third line, and the `"World"` / `"Mundo"` header label disappears.
- **Expected:** `#rtTargets` should clear the zoom buttons, and map labels should declutter/avoid overlapping icons and city names.
- **Actual:** Severe text collision and blocked zoom controls.
- **Repro:** Open Overview Map via `PE_ROAM.openMap()` at `--w 844 --h 390` and `--w 390 --h 844`.

#### F10: Viewport resize strands `#roamMm` away from the minimap, and Hotkeys card clips off-screen in portrait
- **Status (2026-11-22, re-verified on HEAD by tests/test_roam_ui_layout.py, 3 of 3 runs, 152 assertions in 844x390, 390x844 touch and mouse and 1280x720; docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: after a resize (390x844, 1280x720, 844x390 and back) `#roamMm` sits under the minimap and the key card stays inside the viewport, in portrait, landscape and desktop. The test polls up to 4 s for the caption (one run in three on a loaded Spark saw the caption still at its 1280x720 place 120 ms after the resize event); `test_roam_minimap_hud.py` "nothing in the top-left" passes 3 of 3 once it waits for the first HUD tick.
- **Severity:** Major
- **Area:** Responsive Layout / Viewport Resize
- **Screenshots:** `docs/qa_shots/22b_resized_desktop.png`, `docs/qa_shots/22b_resized_portrait.png`
- **What happened:**
  1. Resizing the viewport from `390×844` portrait to `1280×720` desktop moves `#mmWrap` to the top-right (`x=1134`), **but `#roamMm` (`Near Tours / 11 km east of home` + `Walking: 68 km ×`) remains stranded at `left: 248, top: 84`** right over the Town Center (nearly 900 px away from the minimap), even 450 ms after the resize.
  2. In `390×844` portrait, `#keyCard` (`HOTKEYS`) has fixed `width: 404px; right: 12px` (`index.html:438`), causing its left side to clip off the left edge of the viewport (`"OTKEYS"`, `"MERA"`, `"roll"`, `"st alert"`, `"llager"`, `"ildings"`).
- **Expected:** `window.resize` should immediately call `PE_ROAM.placeMm()` to keep `#roamMm` anchored under `#mmWrap`, and `#keyCard` should cap width with `max-width: calc(100vw - 24px)`.
- **Actual:** Detached floating HUD caption/chip after resize and clipped Hotkeys overlay in portrait.
- **Repro:** Start in `844×390`, call `page.set_viewport_size({"width": 390, "height": 844})`, wait 450 ms, then `page.set_viewport_size({"width": 1280, "height": 720})`, wait 450 ms (`qa_custom.py resize_pan`).

#### F11: Mercenary camp hiring bypasses population cap (`18/5`) and buttons omit squad size
- **Status (2026-11-21): the pop-cap part is BY DESIGN.** Owner decision: "if you are pop capped and you buy mercenaries, that's fair game." Mercenary hiring (including the Viking hires, same code path) may exceed the cap (pop 55/50 is fine); only training in buildings waits for room, as before. The squad-size button text (`Hire 4 Pikemen: 225g`) was fixed. See docs/OVERWORLD_DESIGN.md, "Mercenaries and the population cap".
- **Severity:** Major
- **Area:** Encounters / Mercenary Camp / Economy
- **Screenshots:** `docs/qa_shots/17_merc_panel_far.png`, `docs/qa_shots/17b_merc_popcap.png`
- **What happened:**
  1. Starting at `6/5` population with `1500g`, clicking all three offers at a Mercenary Camp hired 4 Man-at-Arms, 4 Pikemen, and 4 Archers, raising population to **`18/5`** (`roamenc.js:218` checks only `res[0].g < o.price` and never checks `popOf(0) + o.n <= popCap[0]`). Players can amass an unlimited army without ever building a single House.
  2. Each button shows only the unit name and gold cost (`Man-at-Arms 320g`, `Pikeman 225g`, `Archer 320g`) — **no squad size (`4`) is shown**, making prices look 4× too high for a single soldier.
  3. Several hired soldiers spawn overlapping/behind the adjacent mercenary tent building (`17b_merc_popcap.png`).
  4. When the group is too far away (`> useR`), hire buttons look enabled/normal rather than indicating distance until clicked (`Walk up to it first`).
- **Expected:** Either enforce pop cap (or clearly document/cap mercenary pop), display squad quantity (`4× Man-at-Arms`), and ensure spawn spots stay clear of camp tents.
- **Actual:** Unlimited hiring past pop cap (`18/5`) with hidden squad size.
- **Repro (`actions.json`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "js", "code": "res[0].g=1500; const hm=PE_ROAM.home, m=PE_RENC.list('merc').map(p=>({...p,...PE_RENC.posOf(p.id)})).sort((a,b)=>Math.hypot(a.gx-hm.x,a.gy-hm.y)-Math.hypot(b.gx-hm.x,b.gy-hm.y))[0]; PE_ROAM.teleport(m.gx+3,m.gy+3); selection=[buildings.find(b=>b.enc===m.id&&b.use)]; refreshPanel(true); document.querySelectorAll('#panel .abtn').forEach(b=>b.click()); ({pop:[popOf(0),popCap[0]], gold:res[0].g})"},
  {"do": "shot", "name": "merc_popcap"}
]
```

#### F12: Undiscovered ghost city walls and rivers pop through fog of war during small camera pans
- **Status (2026-11-22, checked on HEAD by the run in docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: tests/test_roam_fog_leaks.py F12 checks pass, including the sanity check that the test can fail.
- **Severity:** Major
- **Area:** Fog of War / Panning Stability
- **Screenshots:** `docs/qa_shots/15_fog_pan1.png`, `docs/qa_shots/15_fog_pan2.png`, `docs/qa_shots/15_fog_pan3.png`, `docs/qa_shots/08_paris_through_fog.png`
- **What happened:** Panning the camera in small 60 px increments near the fog-of-war edge (`15_fog_zoom`, steps 15–22) causes an undiscovered stone city wall and river on the right side of the viewport to abruptly pop out of the mist in crisp high contrast (`15_fog_pan2.png`) and then suddenly vanish back behind dense white mist 60 px later (`15_fog_pan3.png`). Additionally, undiscovered ghost city houses and walls (e.g., Paris in `08_paris_through_fog.png`) remain noticeably visible as building silhouettes beneath the undiscovered mist.
- **Expected:** Fog mist opacity should remain completely stable across small camera pans with no popping or flickering, and undiscovered city buildings should not telegraph their exact layout through mist.
- **Actual:** Crisp wall and river pop into view on one pan step and fade back under mist on the next.
- **Repro (`actions.json`, `--w 1280 --h 720`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "js", "code": "zoom=0.7; PE_ENDLESS.lookAt(PE_ROAM.home.x+28, PE_ROAM.home.y);"},
  {"do": "wait", "ms": 400}, {"do": "shot", "name": "pan1"},
  {"do": "js", "code": "camX+=60; camY+=20; clampCam();"},
  {"do": "wait", "ms": 300}, {"do": "shot", "name": "pan2"},
  {"do": "js", "code": "camX+=60; camY+=20; clampCam();"},
  {"do": "wait", "ms": 300}, {"do": "shot", "name": "pan3"}
]
```

#### F13: Rivers cut directly through walled cities without bridges and place city centres on water
- **Status (2026-11-22, checked on HEAD by the run in docs/PRODUCTION_READINESS.md 5.5): ** **FIXED**: docs/UNIT_TEST_FINDINGS.md F3; tests/unit/world_decode.test.cjs passes.
- **Severity:** Major
- **Area:** Cities / Map Generation
- **Screenshots:** `docs/qa_shots/08_tours_river.png`, `docs/qa_shots/03_desk_settled.png`, `docs/qa_shots/24_paris_zoom10.png`
- **What happened:** Both Tours (French starting town) and Paris (Great city) have wide rivers running directly through the middle of their walled urban grids with **no bridges**.
  - City walls terminate abruptly into river water, leaving isolated sand strips in mid-river and splitting the town into impassable halves.
  - Both `"Tours / Town"` and `"Paris / Great city"` labels float directly over river water.
  - Because `paris.gx, paris.gy` is a river tile, `PE_ROAM.teleport(paris.gx, paris.gy)` spawns all 5 units standing on deep water (`24_paris_zoom10.png`), and ordering a unit to walk to a city's nominal centre fails/stalls against the river.
- **Expected:** Walled city layouts should either sit on a bank with a quay (as intended in `cities.js`), span rivers with passable bridges, or keep their city centre and label on dry land.
- **Actual:** Flooded city centres with severed walls and labels on water.
- **Repro (`actions.json`):**
```json
[
  {"do": "begin"},
  {"do": "wait", "ms": 1500},
  {"do": "js", "code": "PE_ENDLESS.lookAt(PE_ROAM.site.gx, PE_ROAM.site.gy);"},
  {"do": "wait", "ms": 400},
  {"do": "shot", "name": "tours_river"}
]
```

---

### Minor Findings

#### F14: Harsh diagonal active-window seam between live tiles and blurry ghost ground
- **Severity:** Minor
- **Area:** Endless Map Rendering / Zoom (`0.3` / `0.5` / `0.85`)
- **Screenshots:** `docs/qa_shots/15_zoom_03.png`, `docs/qa_shots/11_walk_mid.png`, `docs/qa_shots/11_walk_after_shifts.png`, `docs/qa_shots/24_paris_zoom03.png`, `docs/qa_shots/24_paris_zoom10.png`
- **What happened:** Although `endless.js` aims to hide the 56×56 active-window boundary, the diamond edge is visually obvious across zooms:
  - At zoom `0.3` (`15_zoom_03.png`, `24_paris_zoom03.png`), the active window appears as a sharp textured isometric diamond island surrounded by blurry low-res ghost ground and flat solid-color squares for outlying city suburbs.
  - At normal zoom (`0.85`–`1.0`), rivers jump sharply from checkerboard tile banks to smooth blurry blue ribbons (`11_walk_after_shifts.png`), grass color/grain shifts abruptly across a razor-straight diagonal line (`11_walk_mid.png`), and crisp city farm sprites float directly on blurry ghost grass (`24_paris_zoom10.png`).
- **Expected:** Smoother color/texture blending at the active-window boundary and less jarring suburb footprints at low zoom.
- **Status (2026-11-22, found while re-triaging tests/test_roam_fog_leaks.py): ** **FIXED**: the feather (`PE_ENDLESS.drawSeam`) was called from inside the rally-flag loop and never ran; moved to right after the live tiles (commit `806b8e93`): the largest colour step across the window edge falls 56.5 to 27.2 (zoom 0.7) and 48.9 to 24.5 (0.3), 3 of 3 runs.
- **Actual:** Clearly visible active-window seam.
- **Repro:** Set `zoom = PE_ENDLESS.zoomMin()` (`0.3`) or walk 1 shift east from Tours (`11_long_walk_shifts`).

#### F15: Spanish localization gaps: untranslated `"Mercenary camp"` and attribution typo
- **Severity:** Minor
- **Area:** Localization (`pe_lang=es`) / Text
- **Screenshots:** `docs/qa_shots/28_merc_es.png`, `docs/qa_shots/21a_map_es_land.png`
- **What happened:**
  1. When `localStorage.pe_lang = 'es'`, Mercenary camps display English **`"Mercenary camp"`** on both the floating world label and the command panel header (while surrounding HUD and buttons are in Spanish: `Edad II`, `INACTIVO 6`, `En Tours`, `H. de armas`, `Piquero`, `Arquero`). Confirmed `"Mercenary camp"` is absent from `ios/WebGame/lang_es.js`.
  2. On the Spanish Overview Map bottom bar (`21a_map_es_land.png`), `"Natural Earth (dominio publico)"` is missing the accent on **`público`**.
- **Expected:** `"Mercenary camp"` translated (e.g., `"Campamento mercenario"`) and `"dominio público"` spelled with accent.
- **Actual:** English string `"Mercenary camp"` shown in Spanish UI; typo `"dominio publico"`.
- **Repro:** Set `localStorage.setItem('pe_lang','es')` before loading `index.html#world`, start Roam, teleport to nearest `merc` encounter, and open Overview Map.

#### F16: Off-window exploring Hobelar cannot be easily selected or cancelled, and `IDLE` selects Hobelar with villagers
- **Severity:** Minor
- **Area:** Hobelar Scout UX / Controls
- **Screenshots:** `docs/qa_shots/09_hob_exploring.png`
- **What happened:**
  1. After ordering the Hobelar to Explore (`Q` or Explore button), as soon as he crosses the window edge (`parks: 1`), he becomes dormant (`live: false`), is cleared from `selection`, and appears only as a tiny `2.6 px` dot on the minimap. There is no Scout chip, button, or hotkey to jump to him or stop his explore mission.
  2. While idle at home, the top-bar `IDLE 6` pill counts all 5 villagers + 1 Hobelar, and clicking `IDLE` selects **all 6 units together** (`["vill:72".."vill:76", "hob:77"]`). A player tapping `IDLE` to assign idle villagers to chop wood accidentally sends their scout along too.
- **Expected:** Provide an easy way to select/recall an exploring Hobelar, and separate idle villagers from the military scout (or cycle them cleanly) when tapping `IDLE`.
- **Actual:** Off-window Hobelar is hard to reach; `IDLE` bundles Hobelar with villagers.
- **Repro:** Select Hobelar, press `q`, `ff 300`, check `PE_SCOUT.list()[0].live` (`false`) and `selection` (`[]`); or click `IDLE` pill at start (`23_mixed_spam`).

#### F17: Single-unit panels (Villager, Hobelar) omit unit names and misalign the close button
- **Severity:** Minor
- **Area:** Command Panel UI
- **Screenshots:** `docs/qa_shots/01_hob_panel.png`, `docs/qa_shots/08b_claimed_farm.png`
- **What happened:** Selecting a single Villager or single Hobelar displays `[icon] [HP bar] [attack/reload/speed stats] [✕]` with **no unit name** (`"Villager"` / `"Hobelar"`). In addition, because there is no `flex: 1` `.pname` element pushing it right, the red `✕` close button sits awkwardly near the middle of the wide translucent command bar instead of anchoring to the right end (unlike the TC or multi-unit panels).
- **Expected:** Show the unit's name in the panel header and right-align the `✕` close button consistently across all selection panels.
- **Actual:** Unnamed unit header and floating mid-panel `✕`.
- **Repro:** Select a single villager or the Hobelar at `844×390` (`01_start_land/05_hob_panel.png`).

#### F18: Mixed selection shows incomplete unit count badges; invalid placement ghost hidden behind buildings
- **Severity:** Minor
- **Area:** Selection / Building Placement Preview
- **Screenshots:** `docs/qa_shots/23_mixed_selection.png`, `docs/qa_shots/06c_ghost_invalid.png`
- **What happened:**
  1. Box-selecting mixed unit types (5 villagers + 1 Hobelar + 1 Swordsman + 1 Archer = `8 units`) displays a yellow `5` count badge only on the villager icon while the other three type icons lack badges and fade into the translucent background next to `"8 units"`.
  2. When placing a building (e.g., House) and hovering directly over an existing building like the Town Center, the invalid red placement preview is depth-sorted completely **behind** the TC sprite (`06c_ghost_invalid.png`), giving the player no visible red-footprint warning until they click and hear an error.
- **Expected:** Show clear badges/contrast for mixed selection icons, and draw invalid placement footprints visibly over obstacles (or with a top outline).
- **Status (2026-11-22, found while re-triaging tests/test_roam_ui_layout.py): ** **FIXED**: the red invalid-placement footprint was spliced into the springald-bolt branch of the projectile loop and only drew while a bolt flew; drawn every frame again above buildings and trees (commit `5d5e076b`); mixed-selection badges unchanged and passing. 3 of 3 runs in four views.
- **Actual:** Only villagers show a count badge; invalid ghost disappears behind the TC.
- **Repro:** Select mixed units (`23_mixed_spam`), or start placing a House and move cursor over TC (`06c_build_finish`).

#### F19: Stale minimap caption after Home view jump and walk toast `"Stop"` wording mismatch
- **Severity:** Minor
- **Area:** Home View / Roaming HUD Feedback
- **Screenshots:** `docs/qa_shots/13_home_stale_caption.png`, `docs/qa_shots/11_walk_mid.png`
- **What happened:**
  1. Immediately after calling `PE_ROAM.homeView()` from 86 km east (and waiting 400 ms), the minimap caption still displayed **`"Open country / 86 km east of home"`** and omitted the `"Back to group"` chip until the next `0.25 s` game-time HUD tick (`roam.js:582`).
  2. When a long walk starts, the toast instructs: `"Walking 84 km. Give any order to stop, or click Stop."` (ES: `"o haz clic en Detener"`), but the Walking chip under the minimap only shows **`Walking: 48 km ×`** — there is no button labeled `"Stop"` / `"Detener"` (only an `×` glyph with `aria-label="Stop"`).
- **Expected:** Update `#roamCap` / `#roamChip` immediately inside `homeView()`, `backToGroup()`, and `teleport()`, and match toast copy to the `×` button (or label the button `Stop`).
- **Actual:** Noticeably stale location caption on view switches and mismatched `"Stop"` wording.
- **Repro:** Walk 85 km east (`13_home_sleepers`), call `PE_ROAM.homeView()`, screenshot within 400 ms.

#### F20: Dense city panning at max zoom-out (`0.3`) spikes frame time to `28 ms`
- **Severity:** Minor
- **Area:** Performance
- **Screenshots:** `docs/qa_shots/24_paris_zoom03.png`
- **What happened:** Panning continuously across Paris (Great city, 116 scenery buildings) while measuring `render()` via `performance.now()` over 30 frames (`1280×720`, WebKit):
  - **Zoom `0.3`** (`22` ghost chunks visible): avg **`10.97 ms`**, p50 `10 ms`, p95 `13 ms`, max **`28 ms`** (`buildMs: 42 ms` over 29 chunks).
  - **Zoom `0.5`** (`11` ghost chunks visible): avg `7.13 ms`, p50 `7 ms`, p95 `8 ms`, max `11 ms`.
  - **Zoom `1.0`** (`3` ghost chunks visible): avg `3.90 ms`, p50 `4 ms`, p95 `7 ms`, max `7 ms`.
- **Expected:** Stay under `16.6 ms` (60 fps) even during max zoom-out panning in dense cities.
- **Actual:** `28 ms` frame spikes at zoom `0.3` (~35 fps drop during panning).
- **Repro:** Run `24_perf_dense_city.json` at `--w 1280 --h 720`.

#### F21: Mercenary toast singular/plural grammar, `"Wood"` vs `"Wood Yard"` naming, and reused encounter icons
- **Severity:** Minor
- **Area:** Copy / Polish / Command Panels
- **Screenshots:** `docs/qa_shots/17b_merc_popcap.png`, `docs/qa_shots/06c_built_50s.png`, `docs/qa_shots/17_monastery_panel.png`
- **What happened:**
  1. Hiring 4 mercenaries displays ungrammatical singular nouns: **`"Hired 4 Pikeman"`** and **`"Hired 4 Archer"`** (`roamenc.js:225` interpolates singular `unitName()` after count `4`).
  2. In the villager Economic build menu, the lumber drop-off button is labeled **`"Wood"`**, whereas the completion toast calls it **`"Wood Yard complete"`** (`06c_built_50s.png`).
  3. Encounter command panels reuse underlying building icons: Monasteries (`Lindisfarne Cell`) show a **Barracks flag icon** (`17_monastery_panel.png`), and Relic Shrines (`Oriflamme Shrine`) show a **House icon**.
- **Expected:** Pluralized unit names (`4 Pikemen`, `4 Archers`), consistent `"Wood Yard"` / `"Lumber"` label, and distinct monastery/shrine icons.
- **Actual:** Grammar and icon inconsistencies across panels and toasts.
- **Repro:** Hire mercenaries (`17b_merc_popcap`), build a Wood Yard (`06c_build_finish`), select a Monastery or Relic Shrine (`17_merc_monastery`, `18_ruin_merch_shrine`).

---

### Cosmetic Findings

#### F22: Intermittent black-only encounter labels in WebKit, `"In Burgos"` outside walls, unbalanced Defeat grid, and blocky ground patches
- **Severity:** Cosmetic
- **Area:** Visual Polish
- **Screenshots:** `docs/qa_shots/27_black_label.png`, `docs/qa_shots/02_port_hob_panel.png`, `docs/qa_shots/04c_spa_start.png`, `docs/qa_shots/20_defeat_civs.png`
- **What happened:**
  1. On two WebKit runs (`27_hold_home_relic/01_relic_chip_after_wait.png` on `"Lindisfarne Cell"` and `02_start_port/05_hob_panel.png` on `"Wandering Peddler"`), encounter canvas labels rendered as solid black text with no cream fill (whereas `"Lindisfarne Cell"` rendered cream with dark outline in `17_merc_monastery/04_monastery_after_relic.png`), making labels hard to read against dark brown roofs.
  2. Starting as Spain (`04c_spa_start.png`), the TC spawns outside Burgos's outer wall while the minimap caption reads **`"In Burgos / At home"`** (and the `"Burgos / Town"` label sits partly under the bottom-right joystick).
  3. Expanding `"Choose a civ"` on the Defeat card (`20_defeat_civs.png`) lays out the 3 remaining civs in a 2-column grid, leaving an unbalanced orphan button (`Spain`) on the bottom-left.
  4. All 4 civ starts show abrupt, unfeathered rectangular dirt bands and dark-green grass squares right next to the Town Center (`01_start_land_settled.png`, `04c_spa_start.png`).
- **Expected:** Consistent cream-filled outlined encounter labels, accurate inside/near city captioning, balanced 3-button row/column layout on Defeat card, and softer terrain transitions.
- **Actual:** Minor visual roughness listed above.

---

## Verified Working / Passing Checks

The following tested areas behaved cleanly across runs with **zero JS page errors**:
- **Start TC framing:** `PE_ROAM.tcView()` confirmed `inside: true, margin: true, clear: true` across landscape (`844×390`), portrait (`390×844`), desktop (`1280×720`), all 4 civs (`fra`, `sco`, `eng`, `spa`), and Chromium (`25_chromium_land`).
- **Building construction:** House, Farm, Wood Yard, and Barracks build cleanly when placed on valid ground, reject placement on water/trees/TC/scenery/out-of-bounds (`canPlace` false), and update pop cap (`6/5` → `6/10`) and idle counts upon completion (`06c_build_finish`).
- **Resource gathering:** Villagers gather and deliver trees, berries, gold, stone, and boar (`07_gathering`: stock rose from `350w/600f/250g/100s` to `380w/630f/260g/110s`, `idleVill: 0`).
- **Neutral city farms & city gates:** Right-clicking a neutral city farm properly claims it (`"Field claimed"`, `team: 0, scenery: false`) and assigns the villager to farm; units pass cleanly through city gates (`gTilePass: true`, `08b_city_farm_click`).
- **Hobelar exploration & camp avoidance:** Pressing `Q` starts Explore, opens fog (`1015` → `2571` discovered cells in 45 s), avoids known bandit camps without taking damage (`10_hobelar_camp_avoid`), returns home first when ordered to Explore from > 80 km (`sc.m: "h", sc.then: "x"` in `26_hob_leash_ghost`), and cancels Explore on manual move (`09_hobelar_explore`).
- **Long walks, camera pan & Stop:** Multi-shift walks (`shifts: 3`, `11_long_walk_shifts`) keep units intact with no stuck stragglers; arrow-key camera panning sets `camFree: true` and stays put without dragging back (`28_extra`); `×` Stop halts the walk cleanly; walking into open sea stops cleanly with `"No way through there: the group stopped"` (`22_edge_water`).
- **Home view, catch-up & sleepers:** Leaving 3 woodcutters at home while walking 2 villagers 85 km away earned `+76 gold` on return (`Your village earned 76 gold while you were away`), woke all 3 workers still actively chopping (`order: "gather"`), and `PE_HOME.pickGhost()` successfully woke a parked sleeping villager (`13_home_sleepers`, `28_extra`). Rapid 5× Home/Back toggling stayed consistent with zero lost units (`12_home_send_home`).
- **Bandit combat, leash & loot:** Bandits hold defensive leash (`maxDistFromCamp: 3.6` tiles on retreat, `26_hob_leash_ghost`), and clearing a camp pays `+120 gold` once (`cleared: true`, `16_bandit_combat`).
- **Monastery, Ruins, Relic Shrine:** Rest heals wounded units to 100% HP, Ruins pay gold once and refuse re-search (`cleared: true`), Relic Shrines/Monasteries grant relics and show `Relics 1` under the minimap (`17_merc_monastery`, `18_ruin_merch_shrine`, `27_hold_home_relic`).
- **Save & reload:** Full page reload restored stock (`330/600/250/100`), pop (`6/10`), buildings (`tc`, `house`), gathering villager, off-window exploring Hobelar (who continued discovering fog `1511` → `1894`), camera, and window origin (`19_save_reload`).
- **Defeat / stranded / civ restart:** Killing villagers with `< 50` food triggers `"Defeat — Nothing is left to rebuild with."` + `"Want to try a different civ?"` after 3 s; choosing England cleanly restarts a fresh world (`civ: "eng"`, `defeated: null`, `paused: false`, TC in view, Hobelar spawned, `20_defeat_stranded`).
- **Hold Home button & toast expiry:** Holding `#mmHome` for 600 ms triggers `sendHome()` long walk (`27_hold_home_relic`), and toasts expire cleanly in real time (`28_extra`).
- **WebKit vs Chromium:** Start layout, HUD metrics, and rendering matched closely across WebKit (`01_start_land`) and Chromium (`25_chromium_land`).

---

## Run Log (36 Runs)

1. `01_start_land` (`844×390`, webkit, `fra`) — Start state, TC/Villager/Hobelar panels, HUD audit.
2. `02_start_port` (`390×844`, webkit, `fra`) — Portrait start, minimap oval & crushed panel checks.
3. `03_start_desk` (`1280×720`, webkit, `fra`) — Desktop start, Tours river & window seam check.
4. `04a_civ_sco` (`844×390`, webkit, `sco`) — Scotland start near Stirling.
5. `04b_civ_eng` (`844×390`, webkit, `eng`) — England start near Winchester.
6. `04c_civ_spa` (`844×390`, webkit, `spa`) — Spain start near Burgos.
7. `05_tc_queue_pop` (`844×390`, webkit, `fra`) — TC selection, 20× spam queue, pop cap stall (`6/5`).
8. `06_build_structures` (`844×390`, webkit, `fra`) — Initial villager build menu discovery.
9. `06b_build_real` (`844×390`, webkit, `fra`) — Economic build submenu, `canPlace` edge/tree/water/TC checks.
10. `06c_build_finish` (`844×390`, webkit, `fra`) — House/Farm/Wood Yard/Barracks ghosts, placement, and 50 s build completion.
11. `07_gathering` (`844×390`, webkit, `fra`) — Gathering trees, berries, gold, stone, boar over 40 s.
12. `08_city_farms` (`844×390`, webkit, `fra`) — Tours & Paris layout, walls, gates, rivers, fog bleed.
13. `08b_city_farm_click` (`844×390`, webkit, `fra`) — Real right-click claiming neutral city farm + walking through gate.
14. `09_hobelar_explore` (`844×390`, webkit, `fra`) — `Q` Explore, 45 s fog growth, window park, manual cancel.
15. `10_hobelar_camp_avoid` (`1280×720`, webkit, `fra`) — Bandit camp detection and avoidance during Explore.
16. `11_long_walk_shifts` (`844×390`, webkit, `fra`) — 85 km walk across 3 window shifts, Walking chip, Stop, `#roamHomeSend`.
17. `12_home_send_home` (`844×390`, webkit, `fra`) — Home view, 5× rapid Home/Back toggling, `»` send home.
18. `13_home_sleepers` (`844×390`, webkit, `fra`) — Catch-up gold (`+76g`) and sleeping gatherers continuing work.
19. `14_minimap_map` (`844×390`, webkit, `fra`) — Minimap pan/recenter, Overview Map, Targets, tapping minimap while paused.
20. `15_fog_zoom` (`1280×720`, webkit, `fra`) — Zoom `0.3/0.5/1/2`, small-pan fog popping, unseen bandit fog leak.
21. `16_bandit_combat` (`844×390`, webkit, `fra`) — Combat against bandit camp, clearing, single `+120g` loot payout.
22. `17_merc_monastery` (`844×390`, webkit, `fra`) — Mercenary far-gate check, Monastery rest/heal & relic pickup.
23. `17b_merc_popcap` (`844×390`, webkit, `fra`) — Hiring 3 mercenary squads over pop cap (`18/5`).
24. `18_ruin_merch_shrine` (`844×390`, webkit, `fra`) — Ruin search (and re-search), Merchant trades, Relic Shrine.
25. `19_save_reload` (`844×390`, webkit, `fra`) — Full reload persistence of units, buildings, stock, fog, Hobelar.
26. `20_defeat_stranded` (`844×390`, webkit, `fra`) — Stranded defeat card, civ picker, clean restart as England.
27. `21a_spanish_land` (`844×390`, webkit, `fra`, `es`) — Spanish HUD, menus, walking, Overview Map, Defeat card (landscape).
28. `21b_spanish_port` (`390×844`, webkit, `fra`, `es`) — Spanish HUD, panels, Overview Map, Defeat card (portrait).
29. `22_edge_water` (`844×390`, webkit, `fra`) — Open sea (`At sea`), walk-into-sea stop, eastern rock wall (`The Wilds`), invalid placements.
30. `22b_resize_pan` (`844×390` ↔ `390×844` ↔ `1280×720`, webkit mobile touch) — Viewport resize HUD stranding & Hotkeys clip.
31. `23_mixed_spam` (`844×390`, webkit, `fra`) — Box-select mixed units, `IDLE` spam, Pause/Resume spam.
32. `24_perf_city` (`1280×720`, webkit, `fra`) — Paris dense-city panning frame times at zoom `0.3`, `0.5`, `1.0`.
33. `25_chromium_land` (`844×390`, chromium, `fra`) — Cross-browser parity check on Chromium.
34. `26_hob_leash_ghost` (`844×390`, webkit, `fra`) — Hobelar > 80 km Explore return-home-first + bandit defensive leash on retreat.
35. `27_hold_home_relic` (`844×390`, webkit, `fra`) — `Relics 1` chip verification + 600 ms hold on `#mmHome` to send group home.
36. `28_extra` (`844×390`, webkit, `fra`, `es`) — Spanish Mercenary camp untranslated check, arrow-key pan `camFree`, `PE_HOME.pickGhost`, real-time toast expiry.
