# Unfinished work, one ordered queue (2026-11-24, evening)

Read `HANDOFF_2026-11-24.md` first, especially section 7 (his rulings) and section 8
(what is unverified). The order below is the order I would work in: run the full suite,
prove the multiplayer path, finish the world, fix the first session, then identity,
economy, naval, store, and art. Each item says what it is, why it matters to him, where
the work lives, and what would prove it done.

Items marked DONE were landed on 2026-11-24 and name the commit. Read them before you
redo anything in their area.

## 0. Full suite first

0. **DONE: a far attack order stops about four tiles short (`92ae2664`).**  
   What was wrong: `PE_ROAM.go()` gave every order to the stranded away party, so a few
   tail-enders took the attack meant for the visible army and the town never woke. The
   order now goes to the party only when nothing of yours is selected with it.  
   Green in WebKit: `test_roam_realms.py` ALL PASSED, `test_roam_army_home.py` 0
   failures, `test_map_far_march.py` ALL PASS, `test_roam_fog_leaks.py` 0 failed.  
   Still open: his phone, Chromium, and six suites that had not run against the commit.
   Details in `HANDOFF_2026-11-24.md` section 3.19. The first full CI on a quiet tree
   later failed `test_roam_realms` on seven raze checks; `69a4776a` fixes them. No
   full-suite run includes that commit yet.

0c. **DONE in `3209990c`. The king economy speaks a different slot vocabulary than the client.**  
   What: `king.js` `SLOTS` is `body, head, armor, cloak, weapon, shield, mount, banner,
   squires, guards`. The server catalogs use a different set. `catalog/items.json` has
   `armor` 2, `ship_skin` 2, `garment` 1, `helm` 1, `appearance` 1, `identity` 1, `ship`
   1. `catalog/relics.json` has `weapon` 7, `crown` 3, `garment` 1, `trinket` 1, `crest`
   1. So four client slots (`body`, `armor`, `shield`, `mount`) exist server-side, three
   relic slots (`weapon`, `armor`) match, and nine catalog values (`garment`, `helm`,
   `crown`, `trinket`, `crest`, `ship`, `ship_skin`, `appearance`, `identity`) do not map
   to anything the client can wear. Nothing joins the two today because the economy is
   scaffolding with no D1 and no client wiring, so nothing is broken yet. It breaks the
   day a purchased item has to land in a slot.  
   Why: whoever wires the store should not discover it at that moment.  
   Where: `king-worker/catalog/*.json`, `docs/KING_RELICS.md`, `ios/WebGame/king.js`.  
   Done when: one table maps catalog slot to client slot, with a test that every item in
   both catalogs maps.
   Landed: `PE_KING.CATALOG_SLOT_MAP` and `PE_KING.CATALOG_SLOT_NONE_WHY` in
   `ios/WebGame/king.js`, mirrored in `docs/KING_RELICS.md`. Of the 11 catalog slots, 5
   map to a wearable client slot (`armor`, `garment` to `cloak`, `helm` and `crown` to
   `head`, `weapon`) and 6 are an explicit documented `none` (`appearance`, `crest`,
   `identity`, `ship`, `ship_skin`, `trinket`). `tests/unit/king_slots.test.cjs` reads
   both catalogs and the real table, so a new catalog slot with no row fails by name.

0b. **`tests/run_ci.sh`, not yet green on this branch.**\
   What: the full functional phase, every Playwright suite, one at a time on the Spark.
   One quiet-tree run exists (`HANDOFF_2026-11-24.md` 9.5: 176 PASS, 4 FLAKY, 1 FAIL).\
   Why: there is still no single green number for the branch, only one recorded run and
   individually quoted suites.\
   Done when: a run that includes `69a4776a` and `926de65a` completes, and every failure
   is either fixed or named with its cause.

## A. Prove the multiplayer path

1. **Two-iPhone TestFlight 1v1.**  
   What: build for TestFlight with his approval and play a private match on two iPhones.  
   Why: this is his stated acceptance test ("Prioritize a working 1v1 TestFlight
   multiplayer test between two iPhones") and the reason the C lockstep core exists.  
   Where: `ios/WebGame/mpnet.js`, `mpui.js`, `mp-core/`, `mp-worker/`,
   `docs/mp/CLIENT.md`, `TESTFLIGHT_TEST_PLAN.md`.  
   Done when: two phones on different networks finish a Castle Age match with identical
   final hashes, one mid-match reconnect, and a Victory/Defeat screen on both seats.

2. **Overnight iPhone determinism probe.**  
   What: compile the DEBUG `-mpprobe` build and run the probe overnight.  
   Why: the phone has never been measured, and he authorized overnight use on 2026-11-23.  
   Where: `ios/OEWebGame.m`, `tools/mp/ios_probe.sh`, `tools/mp/compare_ios.py`.  
   Done when: the phone trace is compared with WebKit and Chromium and either matches bit
   for bit or names the first divergent tick and the function that caused it.

3. **Mid-match resync end to end.**  
   What: prove `SNAPSHOT(0)` plus replay recovery in a live client, not only in wasm.  
   Why: without it, a dropped player or a long background pause ends the match.  
   Where: `ios/WebGame/mpnet.js`, `mp.js`, `docs/mp/CLIENT.md`.  
   Done when: a test pauses one seat for more than a minute, resumes it, and both hashes
   match without a restart.

4. **MP client hardening.**  
   What: render interpolation, thermal and time-cap banners, checkpoint resync after a
   long absence, both seats sending `end {winner,turn,hash}`, a 3-hour compressed soak,
   and a full Castle Age battle (movement, combat, economy, siege).  
   Why: he wants a real match, not a demo, and a phone that does not overheat.  
   Where: `mpui.js`, `mpnet.js`, `tests/test_mp_client.py`, `tests/mp_soak.py`.  
   Done when: the soak holds memory flat for 3 hours and the Castle Age battle finishes
   with matching hashes and both end reports.

5. **Relay: client PIN, free-tier model, no deploy.**  
   What: confirm the client sends `pin` on `POST /v1/mp/join`, rerun the full relay suite,
   refresh the CPU and request model, and leave deployment alone.  
   Why: the PIN is committed on the relay but a player cannot use what the client does not
   send; he wants hosting at 0 dollars.  
   Where: `mp-worker/`, `tests/`, `docs/mp/CF_FREE_TIER_MODEL.md`.  
   Status 2026-11-27: `7181c3f4` proves the browser join and reports the relay suite at
   25 of 29 with four failures recorded separately; `195fc0e8` later reports 46 of 46 in
   568 s. No log is committed for either run. The CPU figure is from local workerd, not
   Cloudflare, so the last Done-when clause is still open.\
   Update 2026-11-28: the client was already sending `{room, pin}`; the relay was not
   reading it. `MP_CODE_ONLY` defaults to `"0"` in `src/lib.js` and was absent from
   `wrangler.toml`, so every code and PIN join was refused `403 bad_secret`. Fixed by
   setting `MP_CODE_ONLY = "1"` in `wrangler.toml` (`MP_DISABLED` stays `"1"`, so any
   deploy is still inert) and by refusing a malformed PIN `400 bad_pin` before the room is
   asked, so a typo no longer spends one of the ten tries. `mpui.js` also maps `bad_room`
   and `expired` to their own words. The relay suite passes on the dev VM.
   Still open: the Cloudflare CPU figure. No deploy without his approval.
   Done when: a browser join with a wrong PIN shows `bad_pin` with attempts left, a right
   PIN enters the room, and the model has measured Cloudflare CPU per invocation. No
   deploy without his approval.

6. **C port decision, written down.**  
   What: build the divergence harness first, then decide whether movement, pathfinding,
   combat or targeting need C. Do not port on suspicion.  
   Why: his brief says "Do not rewrite or port them" and the follow-up says "Only port
   additional systems when testing demonstrates it's necessary".  
   Where: `mp-core/`, `docs/mp/`, `tools/mp/`.  
   Done when: either no divergence is found and the decision is recorded with evidence, or
   the first divergent system is ported, cross-engine hashes match, and the single-player
   suite still passes.

## B. Make the world dangerous

7. **DONE in `0c5cb856`. Difficulty distance table.**  
   What: implement `PE_ENEMY.LEVELS.<level>.geo`, with the first fortified town at 120, 80
   and 50 km by difficulty and the other distance and density factors.  
   Why: he is 1k Elo and found the world boring while a new player may find it hostile.  
   Where: `ios/WebGame/enemyage.js`, `docs/ENEMY_REALMS.md`.  
   Done when: a seeded test prints the nearest camp, village and walled town at each
   difficulty and they match the table.

8. **DONE in `0c5cb856`. Regional raiders.**  
   What: Vikings (Berserkers, with some archers, no siege) on northern and Atlantic coasts;
   Moorish Jinetes in Iberia and the Mediterranean; no more men-at-arms and archer raids.  
   Why: he asked twice: "it should be beserkers or jinetes depending on region".  
   Where: `docs/RAIDS.md`, `roamenc.js`, `lang_es.js`.  
   Done when: a test spawns a raid in Scotland, Iberia and Italy and gets the right unit
   set each time, with Spanish strings.

9. **DONE in `0c5cb856`. Siege alert.**  
   What: toast, horn, minimap ping and a Targets entry when an enemy realm besieges you,
   once per 30 s per site, triggered at 14 tiles; keep the 60 s warning horn.  
   Why: "enemy villages can bring siege and you get alerted you're being sieged".  
   Where: `docs/RAIDS.md`, `roamenc.js`, `ui` in `index.html`.  
   Done when: a scripted siege fires exactly one alert per 30 s and the Targets entry
   clears when the siege ends.

10. **DONE in `0c5cb856`. One-tap Sortie.**  
    What: a single button that sends the 40 percent reserve out of the gate at a ram.  
    Why: he named melee sorties as the counter to rams behind walls.  
    Where: `docs/RAIDS.md`, `fortify.js`, UI.  
    Done when: one tap sends the reserve, it fights, and the button disables while the
    reserve is out.

11. **DONE in `0c5cb856`. Camp and enemy scaling.**  
    What: camp strength scaled by player power, `PE_ENEMY.K.lag` at 0, and the enemy age
    re-rolling to the player's age.  
    Why: "All my enemies are too weak. Just feudal armies And I'm in Castle Age."  
    Where: `ios/WebGame/enemyage.js`, `docs/ENEMY_REALMS.md`.  
    Done when: a Castle Age player meets Castle Age defenders in every seeded region and a
    test proves the army composition matches the age.

12. **DONE in `0c5cb856`. Raid pressure test.**  
    What: write `tests/test_raid_pressure.py`.  
    Why: the raid rules are the ones he complained about most and none of them has a test.  
    Where: `tests/`.  
    Done when: the test covers timing, composition, alerting, sortie, ram resistance and
    the tribute and plunder caps, and passes twice.

13. **DONE in `6ceb686c`, answered "yes". Raze radius at higher fort levels.**  
    What: decide whether a town can be burned from outside its wall as the fort level rises.  
    Why: a fort-2 ring sits at 8 tiles and `realmRazeR` is also 8, so today you must breach
    or enter before you can raze. That may not match "keep 8 soldiers at its heart".  
    Where: `fortify.js`, `realm.js`, `tests/test_roam_realms.py`.  
    Done when: he answers, and a test either allows outside razing at fort 3 and 4 or
    documents that it stays prohibited.

13a. **The raid work on a phone and in Chromium.**  
    What: run `test_raid_pressure.py`, `test_roam_vikings` and `test_roam_saracens` in
    Chromium, then bring a raid at a walled village on the phone and use the Sortie.  
    Why: WebKit on the Spark is the only engine anything ran in, and the owner has never
    fought a siege with the alert on.  
    Where: `tests/`, `ios/WebGame/siege.js`.  
    Done when: both engines pass and he says the alert feels right, not noisy.

13b. **The Map order on his phone.**  
    What: tap a far point on the Map, close it at once, and watch the army go. Then do the
    same across water and read the comment.  
    Why: `d074797b` is tested only by synthetic pointer events in WebKit, and his build
    `7b52f00e` predates `f48a4eeb`, so the far tap is still unconfirmed on his phone.
    `028f19b8` now snaps a tap to the nearest walkable cell within 2 cells, which fixes a
    far coastal tap that resolved onto water and was refused; `c0a2c58d` covers both maps'
    water note, including a far shore with no harbour.\
    Where: `ios/WebGame/overworld.js`, `roam.js`, `tests/test_far_tap.py`,
    `tests/test_water_separated_march.py`.\
    Done when: on a build that includes `f48a4eeb`, `028f19b8` and `c0a2c58d`, he taps a
    far point and the army reaches it; a water-separated tap gives one note, and a far
    shore without a harbour gives a partial march to reachable ground, not a refusal.

14. **Hard-mode feel at Castle.**  
    What: playtest the Hard curve and tune if it is brutal.  
    Why: he flagged that Hard at Castle may be too much even for him.  
    Where: `PE_ENEMY`, difficulty code, `docs/`.  
    Done when: he plays it on the phone and says it feels right, with the numbers recorded.

## C. Fix the first session

15. **DONE in `b2eeb94f` and `653f61a4`. Onboarding parity.**\
    What: check whether the intro removal and the three.js loading screen (`b2eeb94f`,
    `bf3a82f3`) are on `feature/far-tap-and-point-blank` or only on
    `feature/telemetry-retention`, and port them if missing.  
    Why: this was the session's original retention goal and he suspects the intro and the
    long tutorial were killing it.  
    Where: `feature/telemetry-retention`, `index.html`, loading code.  
    Done when: a fresh install shows the loading screen, no intro film, and a test covers
    first launch and second launch.

    **Settled 2026-11-27 on this branch.** `b2eeb94f` added the loading screen
    (`loading3d.js`, wired from `index.html`); `653f61a4` added
    `tests/test_intro_missing.py`. The test is not in `b2eeb94f`; it came in `653f61a4`.
    Both commits are in HEAD. The earlier note that no commit could be named came from
    the Spark copy, which has no `.git` because rsync excludes it. No intro film ships: no
    `intro*.mp4/.mov` under `ios/WebGame`, no `#introOv` / `#introVid` element in
    `index.html` (only dead CSS and `if (v)` references), `ios/main.m` keeps `playIntro`
    unused, and `macos/main.m` opens on the game. The loading screen is here: `#loadOv`
    plus `PELoad` in `index.html`, `loading3d.js` and `vendor/three.min.js`, gating every
    match start. `tests/test_intro_missing.py`: ALL PASS, first run and second run across
    five shell flag sets. `tests/test_errors.py` (loading-scene section) is green too.
    Not covered: a check that the card is visible on a cold launch (the gate
    calls straight through once the sprites are warm, by design); first/second launch is
    what `test_intro_missing.py` covers.

16. **Short optional tutorial.**  
    What: cut the tutorial to a short optional path with combat early.  
    Why: "should be a short optional tutorial but game is intuitive".  
    Where: tutorial code and strings.  
    Done when: a new player can skip the tutorial in one tap and the first match starts
    with combat available.

17. **DONE in `925a39a5`. Autosave and Continue card.**  
    What: confirm autosave and the Continue card landed as asked on 2026-11-20.  
    Why: he called it the small change that helps retention immediately.  
    Where: save code, first-launch UI.  
    Done when: kill the app mid-match, reopen it, and Continue restores the same state,
    including age and the town center cap.

    **Also proved 2026-11-28** by `tests/test_save_continue.py` (20 checks, WebKit on the dev
    VM): an empty store shows no card, a skirmish save names the civ, the foe and the men,
    a corrupt main slot falls back to `:prev` and the card still offers it, pure garbage
    shows no card and no error, and pressing Continue closes `#startOv`, unpauses, and
    restores the civ, foe, level, clock, resources and men. No product change.

    **Settled 2026-11-27, WebKit and Chromium.** `tests/test_continue.py` a-d already proved the
    card, the leave-to-menu save, resume, the finished match and the corrupt save. New
    section e proves the kill: a Castle match is played with a second Town Center and a
    stable, the real 20 s autosave (`index.html`) writes while the match runs unpaused, and
    a fresh browser holding only those bytes, reopened with no hash as the iOS shell does,
    shows Continue (`Spain against France · Castle Age`) and restores age 3, two Town
    Centers (cap Infinity at Castle), the stable, the men and the clock. ALL PASS. The
    Chromium run found a real defect first: the interval's plain `requestIdleCallback`
    never ran while the match redrew every frame (measured: none in 4 s), so a Blink host
    lost the periodic save; `index.html` now passes `{timeout:5000}`. Both engines green.

18. **DONE in `707b2c77`. Feedback button and rating prompt.**\
    What: an in-app feedback button, plus an App Store rating prompt after a good moment.  
    Why: "even if my ratings take a hit i'd like to know what is harming retention", and he
    wanted 5-star players nudged to review.  
    Where: UI, telemetry events.  
    Evidence 2026-11-27: `#pmFb` is in `ios/WebGame/index.html` (from `b2085060`),
    `reviewAsk` is in `ios/WebGame/retention.js` (from `380b352d`), the StoreKit bridge
    `requestReview` is in `ios/OEWebGame.m` (`ios/WebGame/OEWebGame.m` does not exist),
    and `tests/test_feedback_card.py` (from `707b2c77`) and `tests/test_review_prompt.py`
    cover both. The card's Spanish strings are checked in `test_feedback_card.py`.\
    Done when: both exist, both are Spanish, and a test covers when each appears.

19. **First-launch menu.**  
    What: decide the Campaign, Skirmish, Learn to Play layout he pasted, or reject it.  
    Why: the current entry flow was never designed for the open world.  
    Where: first-launch UI.  
    Done when: he picks a layout and the chosen one is built and tested.

20. **Reach players between sessions.**  
    What: push notification for a big update, optional email capture, and a share
    incentive (his idea was a free DLC for friends who download).  
    Why: he asked for a push notification when a big update hits and for a multiplayer
    coming soon line in the app.  
    Where: telemetry worker, accounts, store copy.  
    Done when: an update notification reaches a test device and the share offer has a
    written rule that does not break store policy.

21. **Retention readout.**  
    What: measure post-change D1 and D7 and state plainly whether retention moved.  
    Why: this is the question the session was opened to answer.  
    Where: telemetry worker, `docs/STATS_*.md`.  
    Done when: a dated note shows D1, D7, installs and sessions for at least 7 days after
    the last onboarding change.

## D. Identity and saves

22. **Accounts.**  
    What: optional email-code accounts in a separate database, then Sign in with Google.  
    Why: he asked for both ("via google is good cuz its quick", "i love that").  
    Where: account service, browser gate, iOS and Android clients.  
    Done when: a player can play anonymously, later attach an email, and recover the same
    save on a second device.

23. **Clans, friends and invites.**  
    What: join a clan, invite a friend, and let a friend spawn nearby, including as an
    opponent.  
    Why: he asked for a join a clan feature and friend invites, and said friends could be
    invited to fight against you too.  
    Where: design docs, invite pages on `medieval-ages.pages.dev`, account service.  
    Done when: an invite link creates a room or a neighbourhood placement and the page
    works without a custom domain.

24. **Cloud saves on real devices.**  
    What: run the iCloud key-value bridge on iPhone, iPad and Mac, plus conflict and
    reinstall cases.  
    Why: he asked "if i start on my iphone and move to my mac or ipad? do i start over or
    does my account transfer?"  
    Where: `cloudsave.js`, `ios/OECloudKVS.h`, `docs/CLOUD_SAVE.md`,
    `release/cloudsave/` entitlements.  
    Done when: a save moves from phone to iPad and back, an offline conflict keeps the
    newer version, and a reinstall restores it. Requires his iCloud entitlement steps.

25. **Play Games Saved Games on Android.**  
    What: build the Google Play path he asked for, next to the file and Auto Backup bridge.  
    Why: the brief named Google Play Games Saved Games and the current build deviates.  
    Where: `android/` CloudBridge, Play Console.  
    Done when: a Google account restores progress on a second Android device. Needs his
    console setup.

26. **Cross-platform transfer.**  
    What: decide how an iOS save reaches Android or the browser.  
    Why: the cloud-save brief asked to investigate it and he asked directly.  
    Where: design doc, account service.  
    Done when: a written design and one working transfer, or a written decision not to
    support it.

## E. King, silver, relics, rating

27. **The five king decisions.**  
    What: ranked fairness, own-civ cosmetic free, wounded for 60 s in skirmish, registry
    item ids, and escorts as real units.  
    Why: none of the king economy or multiplayer wardrobe can be finished without them.  
    Where: `docs/KING_SYSTEM.md`, this handoff section 3.5.  
    Done when: he answers all five and the answers are written into the doc.

28. **King system follow-through.**  
    What: his review of the wardrobe renders, a save-while-garrisoned round trip, the roam
    window-shift scenario, a WebKit and Chromium hash check, and squires or guards as real
    units.  
    Why: the hooks are in but the system has never survived a real session.  
    Where: `ios/WebGame/king.js`, `tests/test_king.py`, `docs/KING_SYSTEM.md`.  
    Done when: each item has a passing test and he has looked at the wardrobe once.

29. **King art.**  
    What: the stout crowned free king, the Gendarme cloth layers, and the flagship hull.  
    Why: the current free king reads as a monk at phone zoom, and the flagship has no art.  
    Where: `art/source/king/`, Spark bakes.  
    Done when: the three assets are baked, wired, and shown to him in the browser.

30. **Silver and relics against a real backend.**  
    What: run `king-worker/` against D1 and `wrangler dev`, and implement real Apple and
    Google receipt checks instead of interfaces and fakes.  
    Why: the design and 17 SQLite tests exist but nothing has ever run against D1.  
    Where: `king-worker/`, `docs/KING_ECONOMY.md`, `docs/KING_RELICS.md`.  
    Done when: a sandbox purchase credits silver once, a replay is rejected, and a refund
    reverses it.

31. **Auction and relic policy, plus legal review.**  
    What: decide supply tiers, cosmetic-only in ranked, the 5 percent fee, the 14-day trade
    age, region availability and no gifting; then get a legal read on player auctions.  
    Why: auctions cannot ship without the Apple and Google answers, and the transcript has
    no owner decision on any of it.  
    Where: `docs/KING_RELICS.md`, `king-worker/`, legal notes.  
    Done when: a written policy exists and a lawyer or a careful store-policy read clears
    or rejects auctions.

32. **Rating Phase 1 and boards.**  
    What: server-backed rating, Elo affected by local play, and top-player and clan boards.  
    Why: he called the rating system his highest priority on 2026-11-23, and he likes the
    Clash of Clans top-player stats.  
    Where: `docs/RATING_SYSTEM.md`, account service, `king-worker/` or a new worker.  
    Done when: two players' ratings change after a match and a cached board renders.

## F. Naval, units and combat rules

33. **DONE in `e9bfded2` (grapple and boarding). Ships Phase B and guns.**  
    What: boarding and grapple, galley, nef, carrack and galleon art, trade, a hostile
    Viking ship, guns instead of arrows (longboat excepted), capacity by real ship size,
    and firing from inside the boat.  
    Why: he wants naval fights to work like his land fights, and he corrected the arrows
    twice.  
    Where: `docs/SHIPS_GAMEPLAY.md`, ship code, `art/source/`.  
    Landed 2026-11-28: a ship carries troops, the deck shoots from the hull (a garrisoned
    archer's arrow left from the man's last snapped position before, six tiles behind a
    moored ship), and a grapple closes the pair, lands the grapnel, heaves both hulls to,
    and fights the decks man to man on the land cadence. The loser's ship is taken with a
    quarter of her hull and her crew walks aboard. `tests/test_grapple.py` is new (30
    checks) and `tests/test_ships_dock.py` is green at 80.
    Still open in this item: galley, nef and galleon art, trade, a hostile Viking ship,
    capacity by real ship size, and guns on the remaining hulls.
    Done when: a ship carries troops, they shoot from the deck, garrisoned archers add
    arrows, and a grapple starts a melee.

34. **DONE in `73ce15a9`. Fishing boat and fish shoals.**  
    What: new art and a food mechanic for fishing.  
    Why: "we haven't even made a fishing ship or fish yet lol".  
    Where: new asset bake, resource and AI code.  
    Done when: a fishing boat gathers from a shoal and the shoal depletes.  
    Landed: `SHIPS.fish` (75 wood, 20 s, Feudal Age), a `fish` order that works a shoal
    and lands 20 food at the nearest finished Harbour, shoals generated on sea and lake
    water near a shore in `window.js` on their own seeded stream, depleting 250 food a
    tile like a felled tree. A Harbour offers the boat only when a shoal is within 200
    tiles, so a skirmish map never sells a boat that cannot fish (`74f00ebb`).
    `tests/test_fishing.py` is new. Details in `docs/SHIPS_GAMEPLAY.md` 3.11.

35. **DONE in `e9bfded2`. Long voyages stay compressed.**  
    What: keep sea travel fast, like land travel.  
    Why: he rejected long voyages: "no. let's make it compressed like on land".  
    Where: travel code.  
    Landed 2026-11-28: a ship ordered past the window sails by hops of 24 tiles toward a
    GLOBAL goal and the window follows her, as a long march does on land. A tap on the
    window rim stays an ordinary sail; a goal far inland ends against the coast nearest the
    goal; a voyage survives a save and a dormant chunk and an idle order cancels it.
    `tests/test_ships_voyage.py` is new (32 checks: a 155+ tile leg, water only, the window
    following, speed bounds, unload, a save mid-voyage, margin 8).
    Done when: a cross-Channel trip takes minutes of play, not a real-time passage.

36. **DONE in `f6a7148a`. Repair everything.**\
    What: villagers repair every building, siege engine and ship for its cost in wood, gold
    or stone; hammer then tap on phone, right click in browser.  
    Why: "why can't my villagers repair my treb? it should cost gold but i should be able
    to do it."  
    Where: repair code, UI, Spanish strings.  
    Evidence 2026-11-27: `ios/WebGame/repair.js` and `tests/test_repair.py` are in HEAD;
    the test covers the desktop right-click and the phone hammer, the resource costs and
    the next-target follow-up.\
    Done when: each class repairs for the right cost and the tool works on both inputs.

37. **DONE in `294bc2c5`. Ram garrison.**\
    What: infantry can enter a ram to add speed and attack.  
    Why: "why can i not garrison my rams? i should be able to with infantry units".  
    Where: ram code, garrison UI.  
    Evidence 2026-11-27: the ram garrison code is in `ios/WebGame/index.html` (`gcap`,
    `enterGarrison`, `ramCrew`, the Crew button and `boardRam`) and
    `tests/test_ram_garrison.py` covers capacity, bonuses, unload, save and the window
    shift.\
    Done when: garrisoned infantry change ram speed and damage by the intended amounts.

38. **DONE in `7bc2ff9e`. Trebuchet rules.**\
    What: friendly damage on, inaccurate with splash, outranges the bombard by 2 tiles.  
    Why: he called out all three.  
    Where: siege code, `tests/`.  
    Evidence 2026-11-27: `ios/WebGame/trebacc.js` and `tests/test_trebuchet_accuracy.py`
    cover the scatter, the splash and friendly fire; the 2-tile outrange is `1a6a4035`
    (`TREB_OUTRANGE` in `index.html`).\
    Done when: a test proves friendly damage, a miss that still splashes, and the range gap.

39. **DONE in `5a6f84c2`. Ballistics and dodging.**\
    What: buy ballistics at the barracks in Castle for archers; arrows can be dodged, less
    easily with ballistics.  
    Why: he wants the AoE distinction, and gunpowder must stay civ-fixed.  
    Where: barracks tech, projectile code.  
    Evidence 2026-11-27: `ios/WebGame/gunacc.js` makes arrows real projectiles with
    Ballistics leading (`imperial.js` `TECH.ballistics`), and `tests/test_gun_accuracy.py`
    covers the dodging Hobelar with and without the tech.\
    Done when: a dodging hobelar test passes with and without ballistics.

40. **DONE in `0229a7ff`. Imperial upgrades.**\
    What: Cavalier at 300 food and 200 gold, Gendarme at 1300 food and 700 gold, halberdier,
    onager with six rocks and steel wheels, elite springald, armoured ram, and the Imperial
    gunpowder matrix by civ.  
    Why: he scoped Imperial and named the prices and the upgrade chain.  
    Where: unit defs, tech tree, art bakes.  
    Evidence 2026-11-27: `ios/WebGame/imperial.js` carries the upgrades and
    `tests/test_imperial.py` checks the prices and the chain (engine in `f2958dff`); the
    siege art is `51dcd76e`.\
    Done when: each upgrade exists, costs what he said, and its art is distinct.

## G. Store and compliance

41. **Civ gating and the 0.99 purchase.**  
    What: first three civs free, new civs at 0.99 through a real purchase flow.  
    Why: his plan, pending his final yes, and Spain is not even on the App Store yet.  
    Where: store code, `docs/PRODUCTION_READINESS.md`.  
    Done when: a sandbox purchase unlocks a civ and a restore purchases button works.

42. **Privacy sections and store forms.**  
    What: apply the four privacy sections (telemetry v2, multiplayer, cloud save, king
    economy) and update the App Store and Play data forms.  
    Why: required before the next store build, even though he said he does not care about
    privacy as a feature.  
    Where: `docs/PRIVACY_UPDATES_NEEDED.md`, store listings.  
    Done when: both forms match what the build actually collects and the page is published.

43. **Credits and licence ledger.**  
    What: a credits screen and a ledger for every asset and audio licence, including his
    Suno tracks.  
    Why: production readiness, and his audio is commercially licensed.  
    Where: `docs/PRODUCTION_READINESS.md`, UI.  
    Done when: every shipped asset has a row and the screen lists them.

44. **Store metadata and the AI label.**  
    What: turn off the Play AI-content label if it is wrong, update both listings through
    their APIs, and add the "multiplayer coming soon" line when it is true.  
    Why: he asked for API updates and the label change.  
    Where: App Store Connect, Play Console.  
    Done when: both listings show the intended text and label. No submission without his
    approval.

45. **macOS release parity.**  
    What: update the macOS build with the iOS changes and release it.  
    Why: "dont forget to release the updated macos version."  
    Where: `release/`, macOS target.  
    Done when: a signed macOS build runs the same build number and the cloud-save bridge.

## H. Art, audio, tests and cleanup

46. **Open art jobs.**  
    What: Italian Gendarme bake, halberd, onager wheels and size, photoreal harbour,
    realistic ships with different sails, longboat dragon head with a corrected sail,
    silver Berserker axe, jinete javelins, Chevalier plume and smaller shield, historic
    banners, and the England banner surfaces.  
    Why: each was called out by him on sight, and the new civs look wrong without them.  
    Where: `art/source/`, Spark bakes, JS tinting.  
    Done when: each is baked, wired, and checked in his Chrome. Period cutoff before 1600.

47. **Chant wiring.**  
    What: monastery-proximity chant only, distance fade, 3 to 5 s rest, and the alternation
    scheme; wire the four recordings he supplied.  
    Why: he supplied his own licensed tracks and the picker artifact, and none of it plays
    in game yet.  
    Where: `art/source/chant/`, `docs/CHANT_AUDIO.md`, audio code.  
    Done when: walking near a monastery plays the right chant, fades with distance, and
    never triggers from hired units.

48. **DONE (2026-11-27). Teutonic Knights at monasteries.**  
    What: hire Teutonic Knights at monasteries, with their chant line.  
    Why: he asked for the unit and said "Sassa is what teutonic knights say".  
    Where: monastery code, unit defs, audio.  
    Done when: a monastery offers the unit and it fights and speaks.  
    Landed: `ios/WebGame/teutonic.js` defines the unit (120 hp, 12 attack, 1.1 s swing, 1.8 speed, Castle Age), one knight per
    monastery for 185 gold, offered in the roam world (`roamenc.js`) and in the walk view (`livingroad.js` through `encounters.js`).
    The Sassa cry is the owner's own take in `audio/voice_teutonic_bank.js`; `voice()` plays it for Teutonic Knights in every civ
    and falls back to the civ line if the bank is missing. Proof: `tests/test_teutonic.py`, the hire test in
    `tests/unit/encounters.test.cjs`, and the monastery section of `tests/test_living_road.py`. The commit hash is in the log
    under the message that starts "Teutonic Knights at monasteries".  

49. **The breath letter.**  
    What: ask which cut he picked (A to H), then wire it.  
    Why: he said "i picked the breath i like" and never gave the letter; cut E is installed
    on a guess.  
    Where: `art/source/`, villager audio.  
    Done when: he answers and the chosen cut is the only one shipped.

50. **Gun sound and war lines.**  
    What: replace the unsatisfying hand cannon and arquebus sounds, and make the Spanish
    and German war lines more epic.  
    Why: "they just sound like nails on a chalkboard", and he asked for both sets of lines.  
    Where: audio assets, `lang_es.js`.  
    Done when: he listens once and approves.

51. **Fog and ghost-ground sharpness.**  
    What: decide whether the 4 px per tile ghost ground at phone zoom should change.  
    Why: he reported the blur after Home three times; the diagnosis says it is by design,
    not fog. The separate "ghost ground in the fog" (undiscovered land showing landform)
    was fixed on 2026-11-27: the mist was translucent (K.hint 0.03 plus a NOISE grain),
    now fully opaque. See `docs/FOG_NOTES.md` ("2026-11-27, queue 51").  
    Where: `docs/FOG_NOTES.md`, render code.  
    Done when: a design call is recorded and the fog tests still pass.

52. **`test_roam_world` flake.**  
    What: root-cause the failure that happens about 2 in 9 runs.  
    Why: an unstable test hides real world-generation regressions.  
    Where: `tests/test_roam_world.py`.  
    Done when: 20 consecutive runs pass or the flake is explained and bounded.

53. **`tests/run_ci.sh` functional phase.**  
    What: get the full script green on the Spark. One quiet-tree run exists
    (`HANDOFF_2026-11-24.md` 9.5: 176 PASS, 4 FLAKY, 1 FAIL), and it does not include
    `69a4776a` or `926de65a`.\
    Why: the recorded run is not green, and two flaky suites are still untriaged.\
    Where: `tests/run_ci.sh`.  
    Done when: the full script exits 0 on this branch.

54. **Spark cleanup.**  
    What: clear at least 100 GB of junk left by agents.  
    Why: he asked for it, and disk pressure is what caused the earlier problems.  
    Where: Spark home and scratch directories.  
    Done when: `df` shows the space free and no active job was touched.

55. **His unexplained answers.**  
    What: ask what "1" and "3 as well" referred to on 2026-11-23 06:05.  
    Why: the question list is not in either extract, and both answers may be decisions.  
    Where: conversation.  
    Done when: the list is recovered and the answers are written into the handoff.

56. **The five multiplayer questions.**  
    What: reconcile them with the seven-question list he already answered, then ask only
    what is still open.  
    Why: asking twice wastes his time, and world raiding rules depend on the answers.  
    Where: `docs/OPEN_WORLD_MULTIPLAYER.md`, this handoff section 5.  
    Done when: one canonical question list exists with his answers marked.

57. **Keep these two files current.**  
    What: update the handoff and this queue when a commit lands or a decision is made.  
    Why: three handoffs now disagree in places, and the next session will trust whichever
    file it opens.  
    Where: this directory.  
    Done when: every item here has a state, a commit or a date, and section 8 of the
    handoff is refreshed.

58. **Two untriaged flaky suites.**\
    What: root-cause `test_imperial_siege_sprites` and `test_ships_dock`, the two suites
    left FLAKY by the first quiet-tree CI.\
    Why: the branch has no green full-suite result while either can fail without a known
    cause.\
    Where: `tests/test_imperial_siege_sprites.py`, `tests/test_ships_dock.py`.\
    Done when: each passes 20 consecutive runs on a quiet tree or its flake is explained
    and bounded.

59. **The 3-hour multiplayer soak has never run to the end.**\
    What: run `tests/mp_soak.py --sim-minutes 180` through the real relay and record the
    memory, the hashes and both end reports.\
    Why: item 4 lists this as part of the acceptance test and no completed run exists; no
    `docs/mp/soak.json` is committed.\
    Where: `tests/mp_soak.py`, `docs/mp/`.\
    Done when: the run reaches 180 simulated minutes with memory flat, matching hashes and
    both end reports, and the result is written down.

60. **Most of this session's commits are unreviewed.**\
    What: have a different model review the 2026-11-27 commits other than `028f19b8`,
    then record what it found and what was fixed.\
    Why: section 9.6 records one scoped review of `028f19b8`; every other commit from this
    session is unreviewed, and one commit is not a session sign-off.\
    Where: this repo, `docs/HANDOFF_2026-11-24.md` sections 9.4 and 9.6.\
    Done when: a review covers the rest of the range or a written decision says the one
    scoped review is enough.

61. **DONE in `3c68544c`. The branch has no remote, and now has a second copy.**\
    What: push `feature/far-tap-and-point-blank` to `origin`, or write down where the
    only copy is backed up.\
    Why: `git branch -r` does not list the branch and it has no upstream, so this Mac
    clone was its only known copy. Decisions on 2026-11-28: still do not push (no
    remote is configured and nobody has decided where this branch belongs), and keep a
    verified second copy instead.\
    Where: `mac:~/ma-work`, `origin`, `spark:~/ma-backup.git`.\
    Done when: `origin` has the branch or a written decision names the backup.\
    Landed: `spark:~/ma-backup.git` is a bare repository holding the branch. It was built
    from `spark:~/ma-mirror-objects`, a hardlinked copy of this worktree's object store
    (the store lives in `Documents/.../Medieval-Ages/.git`, not in `~/ma-work`, because
    `~/ma-work` is a git worktree, and a plain clone of the worktree stalls). Verified:
    `git fsck --connectivity-only` reports no missing objects, 400 of the 40,119 objects
    reachable from HEAD were sampled present, and a fresh clone of it produces an
    `index.html` with the same md5 as this tree. Refresh with `spark:~/bin/ma-backup-refresh.sh`
    after any commit; it is not automatic.

62. **Four commits on this branch store zero-padded tree modes.**\
    What: `a9f79acc`, `1cb74f38`, `c6844309` and `9643fe27` were hand-written with
    `git hash-object -t tree --literally` against this Mac's evicted object store, and
    their trees carry `040000` where git wants `40000`. Every file and every path is
    correct and git reads them; `git fsck --strict` reports `zeroPaddedFilemode`.
    Why: a strict fsck on the branch should be clean before the branch is pushed anywhere,
    and the flaw is invisible to `git cat-file -p`, which pads modes on output anyway.
    Where: `mac:~/ma-work` object store, `/tmp/commitH.py` (now writes the canonical mode,
    so `e9bfded2` and later are clean).
    Decision 2026-11-28: not rewritten. The branch has no remote (item 61), so nothing is
    pushed through them, and rewriting four commits would invalidate every hash that
    sections 11 and 12 of `docs/HANDOFF_2026-11-28.md` and this file quote. Every commit
    from `e9bfded2` on is canonical, so the branch is clean going forward. Whoever pushes
    the branch should rewrite the four first, with `/tmp/commitH.py` as the model.
    Done when: the four commits are rewritten with canonical trees and every doc that
    names them is updated, or a written decision says padded modes are acceptable.

63. **The tailnet join waits on the owner's two-factor.**\
    What: `ma-vm` is `Logged out` and `NeedsLogin`, and Colab has no tailnet auth key.\
    Why: the owner allowed both nodes onto the tailnet on 2026-11-28. The VM's login URL
    opens the Tailscale sign-in, which lands on the account's SSO and then a GitHub
    two-factor prompt; auth keys are minted only from the admin console behind that same
    sign-in. Nothing was attempted past the sign-in page.\
    Where: `ma-vm` tailscaled, `spark:~/bin/colab-tailnet-up.sh`.\
    Done when: he approves the device once, or mints an auth key where the script reads
    it. Nothing in the current queue depends on it: the VM is reached through the Spark's
    port-2223 forward and Colab through its ADC token.
