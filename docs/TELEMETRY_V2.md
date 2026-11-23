# Telemetry V2: deeper anonymous analytics on the free tier

Written 2026-11-21 (branch `feature/telemetry-retention`). **Nothing here is deployed.** The owner approved deploying phase 1 only; the commands that ship V2 are in "Deploy (owner)" at the end. Everything stays behind the existing pause-menu toggle "Share anonymous stats" and the rules of `docs/PRIVACY_UPDATES_NEEDED.md`.

Files: `telemetry-worker/src/v2.js` (event table, validation, counters), `src/index.js` (routing, sampling, cron purge), `src/admin.js` (dashboard cards), `migrations/0003_v2.sql`, `ios/WebGame/analytics.js` (`window.PE_V2`, the client), `tests/test_telemetry_v2.py`, `telemetry-worker/test.mjs`.

## Privacy statement (for `privacy.html` and the store forms)
Telemetry V2 adds more anonymous usage statistics to what the game already sends when "Share anonymous stats" is on (default on, off in the pause menu: nothing is sent and nothing is queued).
- **What**: how long a play session lasted (in ranges), how smoothly the game ran (frame-time ranges, a count range of long frames, load time range, whether an asset failed to load), a coarse device class (low/mid/high core count), the operating system major version range, a screen-size range, the language (English/Spanish), which game steps were reached and roughly when (age-ups, first raid, first enemy town, in minute ranges), a 5-minute snapshot (population, buildings and resources in ranges; which controls were used: yes/no), sound/music on or off, and which feature flags the game had on.
- **What never**: no name, email, free text, contact data, advertising or device identifier, precise location, IP address (the Worker does not read it), file or photo. Every value is an integer index into a short list of ranges or a fixed word from a list; the Worker drops anything else.
- **Identifiers**: only the random install id `pe_iid` that v1 already uses (a random number the game makes, not tied to the device or a person). Most V2 data is stored only as **daily counters with no install id at all**; the install id is kept only on a short list of one-time milestones ("reached Castle Age") for 365 days (as v1 raw rows), then deleted.
- **Purpose**: fix performance problems, find where new players leave, balance the game. Not used for advertising, not sold or shared, no tracking (App Store sense: no data is linked to other companies' data).
- **Control**: the toggle in the pause menu. The owner can also switch V2 off, or cut the share of installs that send anything, from the server without an app update (`telemetry_v2`, `telemetry_sample`).
- **Retention**: raw milestone and event rows 365 days (`telemetry_raw_days`, the same as v1), daily counters 400 days.

## Cloudflare limits used (read 2026-11-21)
| Limit (Free plan) | Value | Source |
|---|---|---|
| D1 rows written per day | 100,000 (each affected row of INSERT/UPDATE/DELETE counts; a write to an indexed column adds at least one more row for the index) | https://developers.cloudflare.com/d1/platform/pricing/ (the page does not say how an upsert counts: **verify `meta.rows_written` after deploy**) |
| D1 rows read per day | 5,000,000 (queries fail after the limit until 00:00 UTC) | same |
| D1 storage | 5 GB | same |
| Worker requests per day | 100,000; 10 ms CPU per request; 50 subrequests per invocation | https://developers.cloudflare.com/workers/platform/limits/ |
| Analytics Engine (not used) | 100,000 data points written/day and 10,000 read queries/day on Free, "Cloudflare isn't billing for usage yet"; 250 data points per invocation, 3 months retention | https://developers.cloudflare.com/analytics/analytics-engine/pricing/ and `/limits/` |
| Workers Logs (not enabled) | 200,000 log events/day on Free, 3 days retention; moves to Observability pricing on 2026-12-01 | https://developers.cloudflare.com/workers/observability/logs/workers-logs/ |

**Finding about today's database:** `events` has two indexes (`ev_iid`, `ev_e`), so every v1 event row costs 3 rows written. The ~15k rows from today are ~45k of the 100k daily writes. **Owner decision 2026-11-21: nothing is dropped or deleted.** `ev_e` stays (the cost model below uses 3 writes per v1 row), v1 raw retention stays 365 days, and sampling (`telemetry_sample`, `telemetry_legacy_pct`) is the lever for the write limit. Deleting rows in the cron also counts as writes, but with 365-day retention nothing is purged before the first year.

## Design in one paragraph
Raw rows are the expensive thing, so V2 stores **counters**: `agg(d, k, b, g, n)` is a `WITHOUT ROWID` table, so one upsert (`INSERT ... ON CONFLICT DO UPDATE SET n = n + ...`) writes ONE row whether the key is new or not. `k` is the metric, `b` the dot-packed bucket indexes (`"2.3.0"`), `g` the group (platform and device class, mode, or flag arm), `d` the day (counters) or the install cohort day (milestones and returns). A beacon's V2 events are summed per key before writing. One event carries a whole checkpoint (`d_snap` = 2 keys, `d_perf` = 2 keys), never one event per field. **Milestones** (`m_*`) also keep one raw row per install in `ms(iid, e)` (primary key = the once-per-install guard, `WITHOUT ROWID`, purged after `telemetry_raw_days`); their cohort counter is incremented only when the install has no row yet, so retries and replays do not double count. Sampling is by install id (the same 16-bit slice on client and Worker), so a sampled install is complete.

## Event table
`st/x` are not used: V2 payloads are fields. Int fields are bucket indexes (labels in `BUCKETS`, `v2.js`, shown on the dashboard). All events also carry `a` = the flag arm (one 0/1 per flag in `referral_ui, referral_promo_card, notify_prompt, push_ui, store_ui, updates_ui`), validated `^[01]{1,8}$`. Rows/player-day = D1 rows written per **active player-day at 100% sampling** (counters: 1 per distinct key; milestones: 2).
| Event | Fields (all enums or bucket indexes) | Fires when | Rows / player-day | Sampling |
|---|---|---|---|---|
| `d_day` | `lang` en/es/other | First launch of the calendar day (once per install and day). Worker adds `dau` and, on day 0,1,2,3,4,5,6,7,10,14,21,30, a `ret` counter keyed by the install cohort day: retention cohorts D1/D3/D7/D14/D30 | 1 (+0.25 return days) | install sample |
| `d_sess` | `dur` (<30s, 30-120s, 2-5m, 5-15m, 15-30m, 30m+), `bm` 0/1 (a match was running when the app went to the background) | Each time the app goes to the background after at least 2 s in the foreground | ~2.5 | install sample |
| `d_perf` | `p50`, `p95` frame time (<17, 17-25, 25-40, 40ms+), `lf` long-frame count (0, 1-5, 6-30, 31+), `mem` 0/1 memory warning or lost GL context, `ld` load time (<1s, 1-3s, 3-8s, 8s+), `af` asset load failures (0, 1-2, 3+), `dc` core class (low/mid/high), `os` OS major bucket, `sc` shorter screen side (<360, 360-430, 430-700, 700+) | Once per day, at the next background after 120 frames of play | 2 x 0.8 = 1.6 | install sample |
| `d_snap` | `mode` camp/skirm/world, `pop`, `bld`, `rs` (total resources), `q` queue used, `rep` Repeat toggled, `atk` Attack sheet opened, `map` map opened, `dip` diplomacy opened, `inp` ptr/key/both, `snd` on/off | Once per match, when the game clock crosses 5 minutes while the player is watching (a saved world resumed later does not count) | 2 x 0.8 = 1.6 | install sample |
| `d_tutq` | `step` 0-40 | Backgrounded during the tutorial: the step it was on (drop-off) | 0.05 | install sample |
| `d_set` | `s` sound/music/stats, `v` on/off | The setting changed (`stats` only when turned ON: turning it off sends nothing) | 0.1 | install sample |
| `d_end` | `mode`, `why` win/loss/resign/destroyed/stranded | A skirmish, campaign battle or world ended | ~1 | install sample |
| `m_act` | `tt` time to first tap or key (<5s ... 3m+) | First tap/key, only on day 0 | milestone | once per install |
| `m_match` | `mode` camp/skirm/tut, `dur` | First match finished | milestone | once per install |
| `m_wtap`, `m_wciv`, `m_wstart` | `civ` (3-4 lowercase letters) | World card tapped; civ chosen (`PE_ROAM.begin`); world ready | 3 milestones | once per install |
| `m_5min` | `acts` taps in the first 5 world minutes (0, 1-5, 6-20, 21+) | World game clock crosses 5 minutes | milestone | once per install |
| `m_age` | `age` castle/imperial, `mins` game-minute bucket (0-5 ... 60+) | `pe:age` for the player's team in the world | 2 milestones | once per install and age |
| `m_raidw`, `m_raido` | `mins`; `out` repelled/partial/breached | First raid warning (`PE_RAID.act`); first outcome (`PE_RAID.history`) | 2 milestones | once per install |
| `m_town` | `st` found/attacked/plundered/subjugated, `mins` | Enemy town in `PE_REALM.targets`; `PE_ATTACK.go`; `PE_REALM.choose` | up to 4 milestones | once per install and kind |
| `m_monk` | `st` monastery/monk, `mins` | First finished Monastery / first Monk | up to 2 milestones | once per install and kind |
| `m_army` | `at` 10/20/40, `army` size bucket | Game clock crosses 10/20/40 min in the world | up to 3 milestones | once per install and mark |
| `m_defeat` | `why`, `ses` sessions so far (1, 2, 3-4, 5+) | First world defeat (`PE_ROAM.defeat`) | milestone | once per install |
Average new install: ~8 milestones = 16 rows (+8 at purge); new installs are ~15% of player-days in growth, so ~2.4 rows/player-day. Existing v1 events (`open`, `bg`, `start`, `end`, `menu`, `err`, sign-in funnel, retention events) are unchanged. Order of statements: `agg` guard first, then the `ms` insert.

## Cost model (D1 rows written per day)
Per active player-day at 100% sample: **V2 ~10.5** (1.25 + 2.5 + 1.6 + 1.6 + 0.15 + 1.0 + 2.4). v1 raw rows (unchanged behaviour, `ev_e` kept so 3 rows each): high-volume events (open, bg, menu, start/end, camp, tut, intro, fb_open, order, contact ... ~8.5/day) **25.5**; always-kept events (err, sign-in, retention events ~1.6/day) **4.8**. From day 366 the purge adds the delete cost (raw rows x3, milestones x1): +~31.
| Daily players | `telemetry_sample` | `telemetry_legacy_pct` | Rows written / day, first year | After the first year (purge running) | Worker requests / day (est. 4 per active install) |
|---|---|---|---|---|---|
| 1,000 | 100 | 100 | 41k | 72k | 4k |
| 1,000 | 100 | 25 | 22k | 34k | 4k |
| 10,000 | 25 | 0 | 38k | 53k | 10k |
| 100,000 | 2 | 0 | 31k | 43k | 8k |
Today's v1-only volume at 100% is ~30 rows per player-day, so the first row (41k at 1,000 players) is V2 adding ~10 on top. Keep an eye on the Cloudflare D1 metrics; if rows written pass ~60k a day, lower `telemetry_legacy_pct` first, then `telemetry_sample`. Only if that is not enough would dropping `ev_e` (-33% per v1 row) be considered, and it needs the owner's OK.
Without sampling, 100,000 players would be ~4M rows and ~400k requests a day: far over the free limits, so above ~2,000 daily players lower `telemetry_sample`/`telemetry_legacy_pct`; the dashboard numbers are shares, multiply counts by 100 / `telemetry_sample`. The request estimate (4 beacons per active install: flush at 12 events, every 20 s, on background) is an assumption: check Workers metrics after the first week. **Reads**: the V2 dashboard cards read at most ~3,000 `agg` rows per query (tiny); the v1 cards scan `events` (several full scans per load): with legacy rows at 1,000 daily players x 100% the table reaches ~1M rows in 90 days (4M in a year, as retention is 365 days) and one dashboard load would approach the 5M-read daily limit, which is the other reason to keep `telemetry_legacy_pct` at 25 or less beyond ~1,000 players. New installs on a build that has no cached config use the default sample (100) for their first launch (the config is never asked on first launch): at 100k players ship the build with a lower default.
Test evidence: `node telemetry-worker/test.mjs` prints the V2 statements one returning player-day produces (8, with 3 sessions) and a new install reaching every milestone (35).

## Cost controls without a release (D1 `config` table, `GET /v1/config`, cached 6 h on the phone, 1 min in the Worker)
| Key | Default | Effect |
|---|---|---|
| `telemetry_v2` | true | false: V2 events are neither sent nor stored (v1 unaffected). The kill switch for this feature |
| `telemetry_sample` | 100 | Percent of installs (by `pe_iid`) that send ANY telemetry. The others send nothing (PET.flush asks `PE_V2.drop()`), and the Worker drops what an old build still sends. 0 = global kill switch |
| `telemetry_legacy_pct` | 100 | Percent of installs whose high-volume v1 raw rows are stored. `err`, sign-in and retention events are always kept (for sampled installs) |
| `telemetry_legacy_ms` | false | OFF = v1 behaviour exactly (a raw row per session for `order` and `contact`). true (opt-in, never set by this release): record them once per install in `ms` instead |
| `telemetry_raw_days` | 365 | The 03:17 UTC cron deletes `events` and `ms` rows older than this (365 = exactly the v1 purge); `agg` rows older than 400 days |
Examples: `INSERT OR REPLACE INTO config (k, v, updated_at) VALUES ('telemetry_sample', '25', unixepoch());` Phones pick it up within 6 hours of their next launch (never on a first launch).

## Dashboard (`/admin`, owner key)
New cards, all from `agg` (the v1 cards are unchanged; without the migration a notice says to run it): **Onboarding funnel** (first tap, first match, World tapped, civ, started, 5 minutes; time to first tap; first match duration by mode; tutorial step where the app was left) - **Retention by install day** (D1/D3/D7/D14/D30: returned, cohort size, rate; cohorts of the last 60 days that have a day-0 row, i.e. installs seen by V2 at launch) - **Sessions** (sessions per active player-day, share ended during a match, span distribution, players per day) - **Performance by platform and device class** (median frame and p95, long-frame share, memory warnings; load time, asset failures, top OS, top screen) - **Open world funnel and age-up times** (every milestone, civ mix, minutes to Castle/Imperial distributions, how worlds ended) - **5-minute economy snapshot** (median population, buildings, resources per mode) - **Feature usage** (queue, Repeat, Attack sheet, map, diplomacy, keys, sound per mode) - **Flag arms** (player-days, D1, D7, worlds started and Castle Age per arm). The v1 first-session funnel also counts the `ms` rows if `telemetry_legacy_ms` is turned on. Caveat: the arm on a return is the arm on that return's day; the comparison is valid while flags are stable across the window.

## Deploy (approved by the owner 2026-11-21 with the no-deletion rule; the status of the run is in the deploy report)
```
cd telemetry-worker
node test.mjs                                                     # all blocks must print ok
wrangler d1 execute medieval-ages-stats --remote --file=migrations/0003_v2.sql   # agg + ms tables only; idempotent; changes and deletes nothing that exists
wrangler deploy
# optional, now or later:
wrangler d1 execute medieval-ages-stats --remote --command "INSERT OR REPLACE INTO config (k,v,updated_at) VALUES ('telemetry_legacy_pct','25',unixepoch())"
```
The Worker works before the migration (V2 statements fail quietly, v1 rows still land) and the migration works before the Worker. Then ship the game build (it contains `analytics.js`, one script tag, and a one-line gate in `PET.flush`); old builds keep working. After a day: the Cloudflare dashboard (Workers & Pages > D1 > medieval-ages-stats > Metrics) shows rows written; compare it with the table above and lower `telemetry_sample` / `telemetry_legacy_pct` if it passes ~60k. Rollback: `telemetry_v2` = 0 (instant for the Worker, up to 6 h for phones), or `wrangler rollback`.
Before the build ships: update `privacy.html` and the store forms (`docs/PRIVACY_UPDATES_NEEDED.md` section 8).

## Tests
`node telemetry-worker/test.mjs` (validation of every event, sampling, kill switch, once-per-install guard and idempotent upserts against a real SQLite, purge, dashboard SQL, the v1.1 contract block) and `python3 tests/test_telemetry_v2.py` (WebKit, mock Worker). Run on the Spark through `~/bin/spark-claim`.

## Test and automation traffic is muted client side (2026-11-22)
`docs/STATS_2026-11-22.md` (correction): 94% of the "new web players" on 20-22 Nov were our own Playwright runs. From the next release the client sends nothing to the production Workers under `navigator.webdriver`, `?notel`, `localStorage.pe_notel=1`, on localhost / `*.test` / `file://` outside the native apps (`ios/WebGame/notel.js`, `PE_NOTEL()`); the iOS, Mac and Android apps are unaffected. Every Worker call is gated (batches, feedback, notify, `/v1/config`, referral, sign-in). Already-written rows are untouched; until the release ships, old test rows stay in D1 and can be told apart by build tag `deploy-check` and the test viewports. See `docs/TELEMETRY_TESTING.md`.
