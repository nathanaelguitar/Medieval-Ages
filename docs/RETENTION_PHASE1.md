# Retention plan: what phases 1 and 4 built (2026-11-21)

Scope: `docs/RETENTION_PLAN.md` sections 4.0 (remote config), 4.1 (email Settings slice), 4.2 (review hardening) and 4.4 (events). No push, referral endpoints, store or email sending. Nothing is deployed or submitted.

## New and changed files
| File | What |
|---|---|
| `ios/WebGame/remoteconfig.js` (new) | `PE_CFG`: flags + numbers, cached in `pe_cfg`, defaults offline, never blocks start |
| `ios/WebGame/retention.js` (new) | `PE_RET`: event table, first_launch / session_return / mode / first-match hooks, Settings "Updates" card, guarded review request, push bridge contract |
| `ios/WebGame/index.html` | 2 script tags after the PET block; `PET.notify` takes `{consent,src}` and `PET.url` is exposed; the two review call sites now call `PE_RET.reviewAsk` (original triggers kept); the feedback card keeps its star control |
| `ios/WebGame/lang_es.js` | Spanish strings for the Updates card and the feedback card text |
| `ios/OEWebGame.m`, `macos/OEMacWebGame.m`, `android/.../MainActivity.kt` | `openURL` allowlist also accepts this game's own App Store / Play page (needed for "Rate Medieval Ages"); nothing else about the bridges changed |
| `telemetry-worker/src/events.js`, `config.js` (new), `index.js`, `admin.js` | event table + validation, `GET /v1/config`, consent record on `/notify`, dashboard card |
| `telemetry-worker/migrations/0002_phase1.sql`, `schema.sql` | `config` table, consent columns on `subscribers` |
| `docs/TELEMETRY_EVENTS.md` | the event table |
| `tests/test_remote_config.py`, `test_telemetry_events.py`, `test_settings_updates.py`, `test_review_prompt.py`, `_retention_helpers.py`; `telemetry-worker/test.mjs` | tests |

## Remote config flags (defaults when offline, and the Worker's defaults)
| Flag | Default | Meaning |
|---|---|---|
| `updates_ui` | **ON** | Settings "Updates" card entries. Existing behaviour (the email signup already shipped), so this is a kill switch |
| `review_prompt` | **ON** | native rating request. Existing behaviour, so this is a kill switch. **Deviation from "flags default OFF"**: OFF would silently remove a prompt that already ships when the player is offline |
| `referral_ui`, `referral_promo_card` | OFF | Recruit Your Army button/screen, one-time card (phase 5, nothing consumes them yet) |
| `notify_prompt` | OFF | proactive "get announcements" card (not built; reserved) |
| `push_ui` | OFF | notifications toggle; also needs the native `pushRegister` bridge (phase 3) |
| `store_ui` | OFF | store (phase 7, reserved) |
| `review_min_sessions` 0, `review_min_days` 0, `review_min_gap_days` 0, `review_crash_days` 0, `review_max_per_year` 3 | numbers | optional review guards: 0 = off, so the original v1.1 triggers fire unchanged; the owner can tighten them remotely |

Mechanics: `GET <Worker>/v1/config` returns the flat JSON above (cache-control 5 min). The game reads defaults, then the cached copy, then asks the Worker at most every 6 hours, 2 s timeout, never on the very first launch, with no id and no body. Wrong types, unknown keys and out-of-range numbers are ignored on both ends. The owner changes a value in D1 (no deploy):
```
wrangler d1 execute medieval-ages-stats --remote --command "INSERT OR REPLACE INTO config (k,v) VALUES ('referral_ui','1')"
```
Kill switch: set it back to `'0'`; devices pick it up within 6 hours of their next launch.

## Updates card (Settings)
Entry points: a link in the main-menu links row and a button in the pause menu (shown only when stats are available, like the feedback button). Contents: Game announcements (email, 13+ consent tick, Subscribe; Unsubscribe), notifications toggle (HIDDEN until `push_ui` AND a native push bridge exist), "Rate Medieval Ages" (store page via `openURL`; hidden on web), Privacy Policy link. No account; nothing opens by itself; first launch is unchanged.

Consent text, version `updates-v1` (stored in D1 `subscribers.consent_v` with a timestamp and `src` = `menu`|`settings`; the v1.1 "Coming soon" card keeps its own wording and is recorded as `legacy-v1`):
> Optional. We email you when something big arrives: a new civilization, a new campaign or multiplayer. No account needed.
> [ ] I am 13 or older and agree to get these emails. I can unsubscribe here at any time.

Server behaviour is the existing `/notify` (insert, or delete when `on:0`), plus the consent record. A database that has not run the migration still works (the Worker falls back to the old insert).

### Deferred to phase 2 (needs a mail provider and sender domain)
Double opt-in confirmation mail and one-click unsubscribe link in every message; `confirmed_at` and tokens; replacing "unsubscribe by typing the address" with a removal link (today anyone who knows an address can subscribe or remove it: unchanged weakness, documented in plan 1.1); postal address footer (CAN-SPAM); the actual sending. Until then the list must not be mailed.

## Review hardening (phase 4)
- **Decision (owner, no regressions): the 5-star control STAYS in the feedback card**, with the v1.1 title "Tell us honestly", the wording "Nothing but your words and rating is sent." and the rating posted to `/feedback` as before. It is PRIVATE feedback to our stats Worker: it never gates, routes or conditions the store review request (`PE_RET.reviewAsk` does not read it; code comment in index.html and retention.js; `tests/test_feedback_card.py` asserts it). The earlier Phase 1 change that removed the stars (commit 380b352d) is reverted.
- **Residual risk (Apple 5.6.1 / Play in-app review rules).** Apple disallows custom review prompts; Play says not to ask questions "before or while" its card. A star row inside our own feedback card could be read as a custom rating prompt. Mitigation: the card is labelled as feedback to us, nothing in it points to or away from the store, the rating never decides whether the native prompt is asked (no sentiment gating), the native prompt is requested independently (system API only, once per version, after the result card, never alongside the feedback card), and the Rate link in Settings is a plain store link. This is the same shape that shipped in v1.1; if a reviewer objects, the stars can be hidden remotely only with a build (decision for the owner), so the risk is accepted knowingly.
- The native request is made only by `PE_RET.reviewAsk`, called from the two end-of-battle hooks (won skirmish level 2+; campaign win from the second on): the ORIGINAL v1.1 triggers, unchanged. Always applied: not a defeat/resign; no feedback card open; at most 3 per year (Apple's own limit; timestamps in `pe_review_ts`); result card still up after the delay; `review_prompt` on. Optional guards (history, spacing, recent crash) exist as remote-config numbers and default to OFF, so nothing the game did in v1.1 is suppressed. The native once-per-version guard stays. No reward wording anywhere; no button calls it. If no request is scheduled the feedback card auto-opens as before.
- Settings "Rate Medieval Ages" opens `https://apps.apple.com/app/id6821430069?action=write-review` (iOS/Mac) or the Play listing (Android) through `openURL`, never the review API. The three native allowlists were extended for exactly those pages.
- Event `review_prompt_shown` = request made (platforms do not report display).
- Limit: our spacing counts requests made, not cards shown (Apple/Google may suppress silently).

## Deploy instructions (NOT run; owner approves)
```
cd telemetry-worker
node test.mjs                                   # worker tests
wrangler d1 execute medieval-ages-stats --remote --file=migrations/0002_phase1.sql   # once
wrangler deploy
curl -s https://medieval-ages-stats.iamrapidrocket.workers.dev/v1/config           # check: flags JSON
```
The game side ships only with the next app build (index.html, retention.js, remoteconfig.js, lang_es.js are bundled; iOS/Android/Mac natives pick up the allowlist change). Update `privacy.html`, `PrivacyInfo.xcprivacy`, the App Store label and the Play Data safety form per `docs/PRIVACY_UPDATES_NEEDED.md` in the same build: new local keys `pe_cfg`, `pe_notify_mail`, `pe_ret_*`, `pe_review_ts`; remote settings request; email consent record; new event categories.

## Test results (Spark, Playwright WebKit, file://, 2026-11-21)
`telemetry-worker/test.mjs` ok; `test_remote_config.py` 44 checks, `test_telemetry_events.py` 50, `test_settings_updates.py` 58, `test_review_prompt.py` 39: all pass. Regression: `test_errors.py` 22, `test_continue.py` 15 pass; `node tests/unit/run_all.cjs` 16 files pass; `tests/i18n/es_audit.cjs` 0 missing. `test_roam_world.py` has a flaky check ("dormant home ... villagers came back", 4 vs 5 villagers): it fails about every other run with AND without retention.js/remoteconfig.js loaded (A/B on the same tree: 1 pass + 1 fail each), so it is not caused by this work.

## Tests
`telemetry-worker/test.mjs` (node), `tests/test_remote_config.py`, `test_telemetry_events.py`, `test_settings_updates.py`, `test_review_prompt.py` (Playwright WebKit on the Spark, the stats host is mocked, no data leaves). Regression: `test_errors.py`, `test_continue.py`, `test_roam_world.py`, `node tests/unit/run_all.cjs`.

## No regressions checklist (audit of 22215d8e..ec0fe33a against the v1.1 baseline 22215d8e^)
Compared `git diff 22215d8e^ ec0fe33a` for ios/WebGame/index.html, lang_es.js, telemetry-worker, OEWebGame.m, OEMacWebGame.m, android.
- [x] Feedback card: 5 stars, title "Tell us honestly", "Nothing but your words and rating is sent.", Spanish strings, layout CSS restored; rating posted to `/feedback` (removed by 380b352d, restored). `tests/test_feedback_card.py`.
- [x] Rating private: no star count calls or changes the store review request.
- [x] Review asks: end-of-battle triggers (campaign win 2+, skirmish win level 2+) fire exactly as v1.1 on iOS/Mac/Android bridges; the extra history/spacing/crash suppression (380b352d) is now off by default. `tests/test_review_prompt.py`.
- [x] `PET.notify(email,on)` kept (it was extended, not removed): the old "Coming soon" card sends exactly `{email,on,plat,lang}`; the new card adds `consent,src` only when it passes them.
- [x] Telemetry: all 15 v1.1 event names, payload fields and Worker column mapping unchanged (golden rows checked against the baseline implementation); `err` keeps the whole message and line; `contact`, `order`, `fb_open` untouched; the "Share anonymous stats" opt-out still stops everything (retention events go through `PET.ev`).
- [x] Worker routes: `POST /`, `/feedback` (rating 0-5), `/notify` (old body 204, `on:0` deletes, bad email 400), OPTIONS, GET `/`, `/admin` unchanged. Added only: `GET /v1/config`, GET in the preflight allow list, the optional consent record (falls back to the old insert). `telemetry-worker/test.mjs` "v1.1 contract".
- [x] Native allowlists only gained this game's own store pages; the old site hosts still open.
- [x] Tests rerun: see "Test results" below.
