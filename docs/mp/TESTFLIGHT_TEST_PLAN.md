# Multiplayer TestFlight test plan (private 1v1)

Status: written 2026-11-22 by the client agent. **Nothing here has been run on a phone.** Everything verified so far is headless (Playwright WebKit and Chromium against a local `wrangler dev --local` relay); see docs/mp/CLIENT.md "What is verified". Physical-device items are marked **[DEVICE]**.

## Build for approval (the owner runs this; nothing is uploaded by an agent)
Pre-flight on the Spark (checklist, all must be green): `node tests/unit/run_all.cjs`, `tests/test_mp_client.py` (WebKit/Chromium), `tests/test_mp_lockstep.py`, single-player set (test_errors, test_continue, test_save (alone), test_imperial, test_roam_civ_picker), `node --check` of every inline script, a WebKit **file://** load (the app loads from file://).
1. Merge the multiplayer branch (the owner's decision), then `cd release && xcodegen`. Bump `CURRENT_PROJECT_VERSION` in `release/project.yml` (it is shared with the Mac build: ask App Store Connect for the highest first).
2. The relay must be deployed and the flags set (separate approval, mp-worker/README.md): `mp_base` = the relay's https URL, `mp_realtime` = true. The build itself contains no hostname and no secret; without the flags the Multiplayer button is hidden and the game is exactly the single-player game.
3. `xcodebuild -project MedievalAges.xcodeproj -scheme MedievalAges -configuration Release -destination 'generic/platform=iOS' -archivePath /tmp/MA-ios.xcarchive archive` (nice -n 15, on the Mac only when idle), export with `ExportOptions.plist`, upload with `altool` (release/README.md).
4. TestFlight: add the build to Internal Testing first (no review). External testers need Apple's beta review: use the existing group "External Testers".
5. **Privacy** (owner decision before external testers): the app now talks to the relay (room code, gameplay commands, an anonymous random play id). Check the App Privacy answers and `ios/PrivacyInfo.xcprivacy` (docs/PRIVACY_UPDATES_NEEDED.md). Nothing personal is collected.
6. Record the build number and the relay version in the test log.

## What every test logs (no tooling needed)
The debug overlay (`#mpdebug` / `?mpdebug` on the page URL) is available in a browser (Test B). **A TestFlight build has no way to show it yet** (no URL bar and no native launch argument wired): on phones rely on the relay counters and the final `mp_match_end` summary, plus the on-screen banners. If a phone-side overlay is needed, add a hidden gesture or a DEBUG launch argument (a follow-up, not built). The overlay shows: turn, input delay, stall, frame p50/p95/p99, simulation tick p50/p95/max (separate from rendering), RTT now/p50/p95, WebSocket messages and KB in/out, desyncs, reconnects, resent frames, snapshots, JS heap, duration.
The relay keeps its own counters (docs/mp/CF_FREE_TIER_MODEL.md): messages, bytes, desyncs, snapshots, forfeits; ask the relay agent's admin endpoint after each test.
At the end of every match one `mp_match_end` event (bucketed) is sent through the existing anonymous stats if sharing is on.

## Test A: iPhone vs iPhone, different networks [DEVICE, 2 people]
Steps: owner on Wi-Fi, friend on cellular (or the other way round). Owner: Multiplayer > Create private match, Copy invitation, send by Messages. Friend: Join, paste, choose civ, Ready; owner Start. Play 10 minutes: both train villagers, build a house and a barracks, send an army at the other base.
Look at: the sync screen duration (target under 5 s), whether both phones show the same buildings and unit counts every minute (count houses together), that your own orders feel responsive (delay about 200 to 400 ms is expected), the "Waiting for the slower device" banner (should be rare), battery and heat at 10 minutes.
Logged: relay counters, `mp_match_end`, overlay screenshots at minute 2 and 10 (RTT, tick p95, desyncs must be 0).
Pass: no desync, no stall longer than 3 s, both phones show the same result, frame p95 under 50 ms, tick p95 under 16 ms, no crash. Fail: any desync (note the minute), a banner stuck longer than 10 s, different results.

## Test B: iPhone vs browser [DEVICE + Mac/PC]
Steps: the browser opens the game from the web build with `?mp` (only possible when the web build has `mp_base`; otherwise use the local test rig: `wrangler dev` on the Spark and `?mp&mpbase=http://<spark>:8787` from the same network). Create on the browser, join from the phone (or the reverse). Same play as Test A for 10 minutes.
Look at: cross-engine agreement (WebKit on the phone, Chromium/Safari/Firefox on the desktop: determinism is the main risk; `docs/mp/MATH_DETERMINISM.md`), the desktop layout vs the phone layout.
Pass: no desync over 10 minutes. This is the strongest determinism test we can do: a desync here that does not appear in the headless suite means iPhone libm/JIT differences (record the turn number shown in the overlay and the build number).

## Test C: Castle Age stress [DEVICE, 2 people]
Steps: both players use the Castle Age quickly (Advance to Castle Age), build a Stable and a Siege Workshop, train knights, archers, pikemen and trebuchets/rams, then fight a big battle with 100+ units each, with the economy running.
Look at: tick p95 and frame p95 during the battle (target tick under 16 ms; the sim runs 20 ticks per second, the budget is 50 ms), the "slower device" banner, phone temperature, whether the two phones keep the same unit counts.
Pass: no desync, no crash, tick p95 under 33 ms and frame p95 under 60 ms on both phones during the battle. Record the numbers: this is the first real iPhone sim-cost measurement for multiplayer (the `#mpprobe` page measures it without a second player, docs/mp/IOS_VS_*.md).

## Test D: 30-minute match [DEVICE, 2 people]
Steps: play 30 minutes without ending it (economy only plus skirmishes), using the Castle Age. Check the overlay at minutes 5, 15, 30.
Look at: JS heap growth (max heap should flatten; growth above 150 MB between minute 5 and 30 is a leak report), frame and tick percentiles drifting, battery use (30 minutes of the screen on is about 8 to 12 percent on an iPhone 15 Pro), thermal throttling (frames stretching late).
Pass: heap flat within 30 percent, no desync, no forced forfeit, result screens agree. The headless 3-hour compressed soak (tests/mp_soak.py) must also be green before this test.

## Test E: network interruption [DEVICE, 2 people]
Run each step once during a match and note the banner text and time:
1. Friend turns Wi-Fi off and cellular on mid-match: expected reconnect within about 10 s, the other player sees "Your opponent is away: N s" then play continues, no lost or duplicated orders (count units trained after).
2. Friend turns Airplane mode on for 20 s, then off: same.
3. Friend presses the side button (lock) for 30 s, unlocks: banner "Reconnecting... you will forfeit in N s" disappears, the game catches up ("Catching up...") and continues.
4. Friend switches to another app for 70 s (longer than the grace period, 60 s): friend forfeits, the owner sees Victory (reason: opponent left).
5. Owner force-quits the app during the match, reopens it: the match is lost for the owner after the grace period (a reopened page cannot rejoin: documented limitation), the friend wins.
Look at: whether the countdown matches wall-clock time, whether the sim stays frozen while the peer is away and whether both phones agree on the state after the return (count buildings).
Pass: 1 to 3 recover without desync; 4 forfeits at about 60 s; the result screens agree.

## Which tests need physical devices
A, C, D (at the end), E need two phones and a network change. B needs one phone and a computer. Everything else (lobby, start snapshot, orders, desync repair, reconnect, background, resign, 3-hour compressed soak) is covered headless by tests/test_mp_client.py and tests/mp_soak.py and must be green first.
