# Retention plan: what phases 1 and 4 built (2026-11-21)

Scope: `docs/RETENTION_PLAN.md` sections 4.0 (remote config), 4.1 (email Settings slice), 4.2 (review hardening) and 4.4 (events). No push, referral endpoints, store or email sending. Nothing is deployed or submitted.

## New and changed files
| File | What |
|---|---|
| `ios/WebGame/remoteconfig.js` (new) | `PE_CFG`: flags + numbers, cached in `pe_cfg`, defaults offline, never blocks start |
| `ios/WebGame/retention.js` (new) | `PE_RET`: event table, first_launch / session_return / mode / first-match hooks, Settings "Updates" card, guarded review request, push bridge contract |
| `ios/WebGame/index.html` | 2 script tags after the PET block; `PET.notify` takes `{consent,src}` and `PET.url` is exposed; the two review call sites now call `PE_RET.reviewAsk`; star control removed from the feedback card |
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
| `review_min_sessions` 3, `review_min_days` 2, `review_min_gap_days` 30, `review_max_per_year` 3 | numbers | review guards |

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
- Star control removed from the feedback card; title "Send feedback"; private feedback stays separate. Rating is always 0 now (the Worker still accepts it; old rows keep their stars).
- The native request is made only by `PE_RET.reviewAsk`, called from the two end-of-battle hooks (won skirmish level 2+; campaign win from the second on). Guards: not a defeat/resign; 3 launches or 2 days; no feedback card open; no crash in the last 7 days; at most 3 per year, 30 days apart (timestamps in `pe_review_ts`); result card still up after the delay; `review_prompt` on. The native once-per-version guard stays. No reward wording anywhere; no button calls it.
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
