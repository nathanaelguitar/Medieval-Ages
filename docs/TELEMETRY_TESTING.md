# Telemetry testing: how tests avoid polluting production

Why this exists: on 20-22 Nov 2026, 94% of the "new web players" in the live telemetry were our own Playwright runs (test viewports, pixel ratio 1, ten new install ids a minute, sessions under 30 s, build tag `deploy-check`; see `docs/STATS_2026-11-22.md`, correction). Every headless browser context sent events to the production Worker with a fresh install id. Two layers now prevent that; both are client side, nothing is deployed and no D1 row is touched.

## Layer 1: the game mutes itself (`ios/WebGame/notel.js`)
`notel.js` is the first script in `index.html`. `PE_NOTEL()` returns true (send NOTHING to the production Workers) when ANY of:

| Condition | Why |
|---|---|
| `navigator.webdriver === true` | Playwright, Selenium, Puppeteer, headless or headed; verified `true` in Chromium and WebKit on the Spark |
| `?notel` in the URL (query or hash) | manual opt-out |
| `localStorage.pe_notel === '1'` | persistent opt-out for a browser profile |
| host is `localhost`, `127.0.0.1`, `[::1]`, `*.test`, `*.localhost` AND no native-shell flag | local dev servers |
| `file://` AND no native-shell flag | a developer opening the page from disk |

Native shell flags: `OE_NATIVE_INTRO` (injected at document start by the iOS app `ios/OEWebGame.m`, the Mac app `macos/OEMacWebGame.m`, and the Android bridge script in `MainActivity.kt`), `OE_MAC` (Mac), `OEAndroid` (Android JavaScript interface), or a `webkit.messageHandlers.oelog` handler. The real apps load from `file://` (iOS, Mac) or `https://appassets.androidplatform.net` (Android) and set those flags, so they keep their telemetry; the last two rows never apply to them. The first three rows always win, even in an app (an app is never driven by webdriver, so this only matters for tests that simulate one).

`PE_NOTEL.url(prodDefault, override)` is what every network call asks for its base URL; it returns `''` when nothing may be sent. Calls gated:

1. `PET` batches (`flush`: `sendBeacon` and its `fetch` fallback) to the stats Worker (`index.html`)
2. `PET.post` (feedback card, `/feedback` and other explicit posts)
3. `PET.notify` (`/notify`, the email updates signup)
4. `PE_CFG.refresh` (`GET /v1/config`, `remoteconfig.js`)
5. every referral call (`referral.js` `http()`: `/v1/install/register`, match start/end, claim, redeem ...) to the play Worker
6. every sign-in call (`signin.js` `call()`: `/auth/*`, `/me`) to the play Worker
`retention.js` and `analytics.js` send only through `PET.ev`, so they are covered by 1. Google's GIS script is loaded only by the sign-in gate and is not a Worker.

### Forcing it back on (dev only): `?telforce`
- `?telforce=<endpoint>` or `localStorage.pe_telforce=<endpoint>` re-enables sending ONLY to that endpoint (a local mock server or a test host). An endpoint on `*.workers.dev` or any `medieval-ages*` host, or an unparsable one, is refused: the block stays.
- `?telforce=1` / `pe_telforce=1` lifts the block only for explicit non-production overrides (`PE_REFERRAL_API`, `PE_CFG_URL`, `PE_AUTH_API`): the production defaults are still never used.
- With the block off (a real run) `telforce` is ignored.

## Layer 2: the test suite cannot reach production either (`tests/pw_common.py`)
`import pw_common` (two lines at the top of every script that imports Playwright: all of `tests/`, `tools/neon_qa/run_qa.py`, `art/**/qa_*.py`, `capture*.py` and the other art scripts; the two `.cjs` scripts register the same route by hand) patches `Browser.new_context`, `Browser.new_page` and `launch_persistent_context` (sync and async APIs) so every context starts with an abort route for `*.workers.dev` and `medieval-ages-(stats|play)*` hosts. Playwright runs the last registered route first, so a test that mocks a Worker host itself simply wins; only unmocked requests are aborted. `pw_common.BLOCKED` lists what was aborted and a count is printed at exit. `PW_ALLOW_PROD=1` turns it off for one run (never in CI). `tools/neon_qa/sync_neonqa.sh` copies `pw_common.py` to the Spark; if it is missing a script prints a WARNING and runs unguarded.

## Writing a test that asserts on telemetry
Under Playwright the game is muted, so a test that reads beacons must say where its mock is:
- file:// tests: seed `localStorage.pe_telforce = 'https://tel-mock.test'` in the init script (`tests/_retention_helpers.new_page` does it, `HOST` is the mock host) and route that host to a handler. Never route or force the production host (`PROD_HOST` exists only for tests that play the live origin).
- tests with a real local mock server (`test_referral_ui.py`): set `pe_telforce` to the mock's URL.
- tests that play the live site origin through a route (`test_web_signin.py`): hide `navigator.webdriver` (a real visitor) and route the Worker hosts to mocks; this is safe only because every Worker host is routed.
- Prove silence with the network layer, not the route: `ctx.on('request', ...)` fires for aborted requests too (`tests/test_notel.py`).

Tests: `tests/unit/notel.test.cjs` (every condition, telforce refusal of production hosts), `tests/test_notel.py` (WebKit and Chromium: zero requests in a full session under webdriver, telforce to a mock, simulated native shell does send to a mocked production host).

## How to confirm zero production requests
1. Run `python3 tests/test_notel.py` (Spark, `spark-claim`): it counts requests at the network layer (`context.on('request')`, which also sees aborted ones) in a 60 s world session under webdriver, in WebKit and Chromium, and fails on any request to `*.workers.dev` / `medieval-ages-*`.
2. For any other script or tool: add `ctx.on('request', lambda r: seen.append(r.url))` and assert none matches `pw_common.PROD`; `pw_common.BLOCKED` is non-empty only when something TRIED a production host (the game itself no longer does under webdriver; an old build or a hand-written fetch would).
3. By hand: open the page with DevTools Network filtered on `workers.dev` with `?notel` (or under any automation): the list must stay empty.
4. After a release: the Worker's `/admin` new-install count per day must stop showing viewport 844x390 / 1100x620 / 1280x720 / 1500x900 at pixel ratio 1 with build tag `deploy-check`.
