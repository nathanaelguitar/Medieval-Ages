# Server cost of async multiplayer for OUR actual player base

Status: research and model only, written 2026-11-22 (data pulled the evening of 22 Nov UTC). Nothing was built, deployed, bought, created or written to any production service. Every query below was a SELECT, every App Store Connect call was a GET.

Owner question (2026-11-22): "you can use api to check but i believe we have 1500 downloads and 400 redownloads rn. estimate if a percentage of players are heavy, what would costs be."

Companion docs read: `docs/MULTIPLAYER_COSTS.md` (price table and per-request figures, section 2 and 3), `docs/mp/CF_FREE_TIER_MODEL.md` (live-match DO numbers), `docs/OPEN_WORLD_MULTIPLAYER.md` (async design, row budget in 3.2), `docs/RATING_SYSTEM.md` (4.2), `docs/STATS_2026-11-22.md` (test-traffic correction), `docs/TELEMETRY_V2.md`.

## ANSWER (one paragraph)

At our current size (about 57 measured daily players on iOS, about 75 estimated real DAU, about 40 to 50 new installs a day) async multiplayer costs **$0 per month** on Cloudflare: the free plan holds the whole async design (Worker requests, D1 writes, snapshots as D1 rows) with the throttled client even if 20% of players are heavy (6 to 8 hours a day), because that load is only about 6% of the free request budget and 2% of the free D1 write budget at 75 DAU. If h = 2% / 5% / 10% / 20% of players are heavy, the free plan still holds until about **3,000 / 2,600 / 2,100 / 1,500 DAU** (requests break first), and at 3,750 DAU (50x today) the bill is **$5.00 to $5.36 per month** (the $5 Workers Paid base plus cents); so with heavy players the monthly cost is still **$0 up to 10x (750 DAU) and about $5.4 at 50x with 20% heavy**. The thing that breaks first is **not the player count but the client**: a naive unthrottled client (about 10x the requests) fills the 100,000 requests per day free limit at only **150 to 300 DAU**, 2x to 4x today's size, so throttling is mandatory before launch. The second thing that can break first is the **10 ms CPU limit per request on the free plan**: the planned raid resolver is estimated at about 40 ms, and if it is not optimised below 10 ms the first raid on the free plan fails and the $5 per month Workers Paid base is needed from day one (still only 2 to 3 paying players per month to cover). Email login codes on the current Gmail sender are the third limit (about 10,000 registered accounts, roughly 3,500 to 5,000 DAU). **Correction to earlier numbers:** the "about 131 downloads per day" in `docs/STATS_2026-11-22.md` is a double-count of Apple's reports; the true Apple first-time figure is about 65 per day (13 to 19 Nov) and about 50 per day lately, which agrees with our telemetry (section 1.3). Confidence: costs medium-high (prices are official, per-request activity numbers are assumptions); player counts medium (Apple reports lag, Sales units were not reachable, telemetry sees about 80% of new installs).

## 1. FACTS: how many players do we really have

### 1.1 App Store Connect (Apple)

How it was pulled: the read-only Reports key `8K525YRFT7` (file `~/.config/asc/`, never printed or copied), an ES256 JWT signed with `openssl` (the Python `jwt` module used by `~/Downloads/CanopyChat-AppStore-Draft/scripts/asc_lib.py` is not installed on this Mac), then `GET /v1/apps/6821430069/analyticsReportRequests` -> reports -> instances (DAILY) -> segments (gzipped TSV). There are two requests on the app: an ONE_TIME_SNAPSHOT (instance date 2026-11-11, covers history before it) and an ONGOING (instances 2026-11-12 to 2026-11-22, data rows up to **2026-11-21**). Reports used: **App Downloads Standard**, **App Store Installation and Deletion Standard**, **App Sessions Standard**. For every data date the rows of the LATEST instance containing it were used (see the data-quality warning below).

**Sales and Trends (the authoritative unit count) could not be used.** `GET /v1/salesReports` requires a `filter[vendorNumber]`; it is not in `~/.config/asc`, not in `~/CanopyChat-release-qa/.env`, not in any repo file searched (grep for vendor), and the ASC API has no endpoint that returns it (it is shown in the ASC web UI under Sales and Trends / Payments and Financial Reports). So Apple's Sales units are unverified here. If the owner sends the vendor number (8 digits, not a secret key) the same script pulls it in one call.

**Window: the app's history only starts on 2026-10-29** in Apple's data (first-time download rows: 2 on 29 Oct). There is no 90-day history because the app is 24 days old.

**Data-quality warning found while checking (and a correction to `docs/STATS_2026-11-22.md`).** Each ONGOING daily instance contains TWO data dates (for example the file processed on 22 Nov holds rows dated 20 and 21 Nov) and every data date appears in two consecutive instances with identical numbers. Adding all files together double-counts every date from 11 to 20 Nov. This run keeps, for each data date, only the rows from the latest instance. The "7-day average about 131 first-time downloads per day" and the 1,300+ device sessions in the STATS doc came from the doubled sums; the correct 13 to 19 Nov mean is **65 per day**. (Verified per file: for example 12 Nov = 76 in both the 13 Nov and the 14 Nov instance; 11 Nov = 95 in the snapshot and in the 12 and 13 Nov instances.)

First-time downloads per day (all devices and territories) and other unit types, App Downloads Standard, column "Download Type", one count per data date:

| Date | First-time | Cumulative first-time | Redownload | Restore | Updates (auto + manual) |
|---|---|---|---|---|---|
| 29 Oct | 2 | 2 | 0 | 0 | 0 |
| 30 Oct | 2 | 4 | 1 | 0 | 1 |
| 31 Oct | 10 | 14 | 0 | 0 | 0 |
| 1 Nov | 12 | 26 | 1 | 0 | 0 |
| 2 Nov | 12 | 38 | 1 | 0 | 0 |
| 3 Nov | 6 | 44 | 0 | 0 | 0 |
| 4 Nov | 7 | 51 | 0 | 0 | 0 |
| 5 Nov | 109 | 160 | 5 | 1 | 0 |
| 6 Nov | 195 | 355 | 4 | 1 | 0 |
| 7 Nov | 235 | 590 | 1 | 1 | 0 |
| 8 Nov | 210 | 800 | 0 | 1 | 0 |
| 9 Nov | 158 | 958 | 2 | 1 | 0 |
| 10 Nov | 141 | 1,099 | 5 | 4 | 0 |
| 11 Nov | 95 | 1,194 | 1 | 2 | 0 |
| 12 Nov | 76 | 1,270 | 0 | 1 | 0 |
| 13 Nov | 52 | 1,322 | 0 | 4 | 0 |
| 14 Nov (v1.1) | 111 | 1,433 | 2 | 0 | 48 |
| 15 Nov | 85 | 1,518 | 3 | 0 | 282 |
| 16 Nov | 63 | 1,581 | 2 | 4 | 66 |
| 17 Nov | 56 | 1,637 | 4 | 0 | 268 |
| 18 Nov | 52 | 1,689 | 3 | 0 | 45 |
| 19 Nov | 39 | 1,728 | 0 | 1 | 43 |
| 20 Nov | 50 | 1,778 | 1 | 2 | 301 |
| 21 Nov | 47 | 1,825 | 2 | 1 | 45 |
| **Total 29 Oct to 21 Nov** | **1,825** | | **38** | **24** | **1,099** (auto 1,006, manual 93) |

Devices (first-time): iPhone 1,527, iPad 260 (14%), Desktop (Mac) 38. **Average first-time per day 13 to 19 Nov: 65; 18 to 21 Nov: 47** (the 21 Nov row is the latest instance, processed 22 Nov, so it is complete; 22 Nov, the feature day, is not in Apple's data yet). Source types 13 to 19 Nov: App Store browse 370, search 80, app referrer 7, web referrer 1.

Installation and Deletion Standard (5 to 21 Nov): Install first-time 524, Delete 408, Redownload 5, Restore 1, Manual update 252, Auto-download 10. This report is a **subset** (524 first-time installs against 1,774 first-time downloads in the same dates = about 30%), consistent with Apple limiting engagement reports to users who opt in to share analytics with developers (my reading of Apple's documentation; the 30% coverage supports it).

**Cross-check of the owner's belief (1,500 downloads + 400 redownloads):**
- **1,500 downloads: correct.** Cumulative first-time downloads crossed 1,500 on 15 Nov and are **1,825 as of 21 Nov** (22 Nov will add the feature-day units).
- **400 redownloads: not in Apple's analytics reports.** Redownload 38 + Restore 24 = 62 (Downloads report; Apple drops low-count rows, so small categories are probably undercounted). The closest figures are **408 deletions** (Installation and Deletion report, a ~30% opted-in subset) and 1,099 update downloads. Redownloads in the Sales and Trends units (which count every user) cannot be checked here. Treat as "about 60 in reports, up to 400 in the ASC web UI, unverified".

Sessions (App Sessions Standard, opted-in devices only, deduplicated): unique devices per day 29 to 66 on 5 to 8 Nov falling to 18 to 38 on 13 to 21 Nov; sessions per device per day 1.2 to 2.2 (mean about 1.7); **average foreground minutes per device per day about 12 (weighted, 7 to 20 Nov, range 4.5 to 22)**; average session 3 to 11 minutes. Today's average player plays about 12 minutes a day, below the 20 to 40 minutes assumed for a "normal" player in the model.

### 1.2 Our own telemetry (Worker `medieval-ages-stats`, D1 `medieval-ages-stats`, remote, SELECT only)

How: the owner's existing `wrangler` login (OAuth, already on this Mac), `wrangler d1 execute medieval-ages-stats --remote --json --command "SELECT ..."`, run from a scratch dir with a copy of the D1 binding only (id `17a1a612-...` from `telemetry-worker/wrangler.toml`). The `/admin/data` endpoint was NOT used (it needs the `ADMIN_KEY` secret, which is not stored anywhere readable). All days UTC.

Important structural facts found:
1. **`events` (v1) only starts on 2026-11-14** (the iOS 1.1 build). `SELECT plat, COUNT(*), COUNT(DISTINCT iid), min/max(date) FROM events GROUP BY plat` -> ios: 7,548 rows, **416 distinct installs**, 14 to 23 Nov; web: 24,208 rows, 2,629 installs (94% of recent web is our own test rig, STATS correction).
2. **The v2 counters (`agg`, `ms`, with the m_age / m_army / session-bucket data) are web-only today**: `SELECT plat, COUNT(*) FROM ms GROUP BY plat` -> web 4,825 rows (1,105 installs), ios 9 rows (1 install). So **there is no iOS data for Castle/Imperial share, army size or session-length buckets**. The v2 numbers that do exist (Castle 215, Imperial 123 milestone rows, `agg k LIKE 'ms.age.%'`) are from the web build, which is dominated by test traffic, so they were NOT used.
3. Retention is not in `agg` for iOS: `agg k='ret'` is v2/web-only (1,353 rows). iOS retention below is computed from the raw v1 rows (`iid`, `at`).
4. `config` table is empty: sampling is at the defaults (100%).
5. I filtered iOS rows by `plat='ios'` (real phones: devicePixelRatio 2 to 3, phone viewports; 12 installs have a desktop-size viewport such as 1280x800 which are probably simulator or Mac runs, 3% of installs, left in; effect on any number below under 3%).

Queries (summarised): per-day distinct `iid` from `events` WHERE plat='ios' = DAU; first `at` per `iid` = new; count of `e='open'` per day = sessions; `e='bg'` rows (`ms` = foreground milliseconds of that session, `st` = screen state) = session length; D-n = share of installs whose first-day + n calendar day has any event. All computed in Python from a plain dump of the 7,548 rows.

iOS daily actives and new players (events table). "New" = installs with a `first` event (the client's first-launch marker, 361 of 416 iOS installs; the other 55 are existing players who updated to 1.1 and are NOT new: counting each install's first-seen day as "new", as the STATS doc did, overstates new players by about 15 to 25% on 14 to 17 Nov):

| Day (UTC) | DAU | New installs (`first`) | Returning or updater | Apple first-time downloads (same date) | Telemetry new / Apple |
|---|---|---|---|---|---|
| 14 Nov (rollout) | 12 | 12 | 0 | 111 | n/a (rollout day) |
| 15 | 75 | 67 | 8 | 85 | 0.79 |
| 16 | 56 | 48 | 8 | 63 | 0.76 |
| 17 | 70 | 51 | 19 | 56 | 0.91 |
| 18 | 60 | 42 | 18 | 52 | 0.81 |
| 19 | 43 | 31 | 12 | 39 | 0.79 |
| 20 | 46 | 32 | 14 | 50 | 0.64 |
| 21 | 55 | 37 | 18 | 47 | 0.79 |
| 22 | 57 | 39 | 18 | not yet in Apple data | n/a |

- **DAU about 55 (mean of 15 to 22 Nov = 57.8); range 43 to 75.** Opens per DAU: 2.2 to 3.6 (mean about 3): `SELECT count(*) FROM events WHERE plat='ios' AND e='open'` per day / DAU.
- **WAU (16 to 22 Nov): 336 distinct installs. 9-day uniques (14 to 22 Nov): 413. MAU cannot be measured** (only 9 days of data); 413 is a lower bound.
- **Retention, measured on the 320 fresh installs (`first` event) that are old enough: D1 = 20 of 320 = 6.2%; D2 0.7%; D3 1.2% (3 of 251); D7 = 1 of 79 = 1.3%; D30 not measurable yet; returned on any later day 29 of 320 = 9.1%.** (Counting every first-seen install, including updaters, gives D1 9.0% and D7 2.4%: the updaters are the returning players.) This is very low retention, and it is why DAU is mostly new players.
- Session length (v1 `bg` events, 1,450 rows; `ms` includes time the app sat open on the title screen): median 1.2 min, p75 2.5, p90 10.2, p95 23, p99 298 (idle foreground). The long tail is mostly an app left open.
- Minutes per player-day (sum of `bg` `ms`, each session capped at 120 min, 428 player-days): median 2.3 min, p75 6.8, p90 38, p95 86. **Heavy-use share: 14.7% of player-days over 20 min; 9.6% over 40; 6.8% over 60; 3.3% over 120; 1.6% over 240 min.** Only play-screen sessions (`st='play'`, 288 player-days): over 60 min 4.9%, over 120 min 2.8%. Players with any day over 60 min: 12 of 249. These are mostly first-day sessions; nobody has shown a sustained 6 to 8 h per day habit (the over-240 rows look like an app left running).
- So the measured data is consistent with **h of about 2% to 5% of player-days playing 1 h or more**; "6 to 8 hours a day" heavy players are not observable yet. The model keeps h up to 20% as a stress case.
- **Castle / Imperial share and army size on iOS: not available** (items 2 above). The only direct proxy is `camp_end` (campaign matches finished): 264 of 416 iOS installs (63%) finished at least one campaign battle.

### 1.3 Why Apple said ~131 per day and our telemetry ~45 per day (explained)

**Most of the gap was an arithmetic error, not a real difference.** Apple's ONGOING report files repeat each data date in two consecutive instances; summing all files double-counts 11 to 20 Nov (section 1.1 warning). With one count per date, Apple's first-time downloads are **65 per day for 13 to 19 Nov and about 47 per day on 18 to 21 Nov**, not 131. The STATS doc's 131 and the "about half of downloads never open" idea built on it are withdrawn.

What remains: telemetry new installs (`first` events) divided by Apple first-time downloads for the same date is **0.64 to 0.91, mean 0.78** (table in 1.2). The telemetry "about 45 per day" in the STATS doc also counted updaters as new; the clean figure is **about 32 to 39 per day for 19 to 22 Nov**. Reasons for the remaining 20%: players who set "Share anonymous stats" off (default on), downloads never opened, one person on two devices or a re-install under another install id, Apple's date convention (time zone not stated in the file) versus our UTC days. Not split further.

Corollary: **real new players are about 40 to 50 per day** (Apple 47 to 52, telemetry 32 to 39 scaled by 1/0.78), flat for the week, and `STATS_2026-11-22.md` section 1 "about 131" should be read as about 65 (launch week 13 to 19 Nov) and about 50 (latest).

### 1.4 Player base used in the model (assumption, derived from the above)

- Telemetry floor (iOS, default-on opt-out): **57 DAU** (mean of 15 to 22 Nov).
- **Planning value: 75 DAU** = 57 / 0.78 (telemetry sees about 78% of new installs). Assumption.
- New installs per day: Apple, about **50 per day** now (47 to 52 on 18 to 21 Nov); in the revenue model new installs per day = 2/3 of DAU (50 / 75), scaled together in each growth case. The launch week ran at 100 to 235 per day (5 to 12 Nov) so a feature or promo spike is roughly a 2x to 4x case for a few days.
- Growth cases: 2x = 150, 5x = 375, 10x = 750, 50x = 3,750 DAU.
- Not counted: 22 Nov (Apple feature day) is not in any Apple report yet; telemetry for it exists (57 DAU, 39 new) but Apple's side does not.


## 2. MODEL: async multiplayer on Cloudflare (Clash-of-Clans style)

Design costed: `docs/OPEN_WORLD_MULTIPLAYER.md` (Worker + D1, snapshot ("card") stored as a D1 row, server-resolved raids, rating upsert on session end, push when raided). Prices and free limits: `docs/MULTIPLAYER_COSTS.md` section 2 (read there on 2026-11-22 from developers.cloudflare.com; not re-read today): Workers Free 100,000 requests/day and 10 ms CPU per request; Workers Paid $5/month, 10 M requests included then $0.30 per M, 30 M CPU-ms included then $0.02 per M; D1 Free 100,000 rows written/day and 5 M read/day, Paid 50 M rows written/month included then $1.00 per M, 25 billion read included, storage 5 GB then $0.75/GB-month; KV Free 1,000 writes/day; DO Free 13,000 GB-s/day, 100,000 requests/day; Paid DO 1 M requests then $0.15 per M, 400,000 GB-s then $12.50 per M GB-s.

### 2.1 Assumptions (ALL are assumptions unless a source is given; re-measure on the first real week of traffic)

| # | Assumption | Value | Source or basis |
|---|---|---|---|
| A1 | Throttled client requests per player-day, normal player (20 to 40 min/day) | **30** | owner brief 25 to 40; MULTIPLAYER_COSTS 1 uses 25 |
| A2 | Throttled client requests per player-day, heavy player (6 to 8 h/day) | **200** | owner brief 150 to 250 |
| A3 | Naive unthrottled client | **10x A1/A2** (300 and 2,000 requests/day), with snapshot uploads also 10x | owner brief |
| A4 | Request mix, normal (30) | snapshot upload 3 (only if changed, at most 1 per 5 min), raid poll or push check 8 (at most 1 per 10 min), rating batch 2, raid flow 1.5 (0.5 raids x 3 calls), ghost list, mail, config, other 15 | derived to total A1 |
| A5 | Request mix, heavy (200) | snapshot 48, poll 48, rating 4, raid flow 12, ghost list, mail, other 88 | derived to total A2 |
| A6 | D1 rows written per snapshot upload | 1 (primary-key table, no secondary index) | OPEN_WORLD_MULTIPLAYER 3.2 |
| A7 | Snapshot uploads per day | normal 3, heavy 48 (8 h x 12 per hour, half of the 5-minute windows changed); naive 10x | A4/A5 |
| A8 | Rating batch rows | 2 rows per batch (upsert + board index); normal 2 batches (4 rows), heavy 4 batches (8 rows) | OPEN_WORLD_MULTIPLAYER 3.2, RATING 4.2 |
| A9 | Raids per player-day (attacker side; each raid counts once) | normal 0.5, heavy 4 (attack cap is 8/day) | OPEN_WORLD_MULTIPLAYER 3.2 (0.5), heavy is mine |
| A10 | D1 rows written per raid | 10 (siege, index, rated_match, 2 rating upserts + indexes, 2 mail, shield bump, notified flag) | OPEN_WORLD_MULTIPLAYER 2.2 and 3.2 |
| A11 | Other rows (profile, push token) | normal 0.1, heavy 1 | OPEN_WORLD_MULTIPLAYER 3.2 |
| A12 | **Result: D1 rows written per player-day** | **normal 12.1, heavy 97 (throttled); normal 39, heavy 529 (naive)** | A7 to A11 (the cost doc's 0.3 rows per request gives 9 and 60: same order) |
| A13 | D1 rows read per request | about 15 (not binding: at 5,000 DAU x 64 req x 15 = 4.8 M reads/day, under the 5 M free and the 25 billion/month paid) | MULTIPLAYER_COSTS 1 |
| A14 | Worker CPU | 6 ms per request; raid resolve about 40 ms | CLANS_FRIENDS 6.6 via MULTIPLAYER_COSTS 1 |
| A15 | Fixed overhead | per-minute cron on the play Worker = 1,440 invocations/day (counted as requests) | OPEN_WORLD_MULTIPLAYER 2.2 |
| A16 | Telemetry on the same account (shown separately) | 4 requests and 41 D1 rows written per DAU-day at 100% sampling (v1 30 + v2 10.5; the D1 write budget is probably account-wide, OPEN_WORLD_MULTIPLAYER 3.2) | TELEMETRY_V2 |
| A17 | Share of DAU that touches the server features (p) | 100% (conservative; if only players past the tutorial use it, scale every DAU in the tables by p, e.g. 30%) | assumption |
| A18 | Heavy share h | 2%, 5%, 10%, 20% of DAU | owner brief; measured iOS share of player-days over 60 min: 4.9% to 6.8% (1.2) |
| A19 | Month = 30 days; no spike factor | | spikes (feature days, 22 Nov) can be 2 to 5x for a few days; the free limits reset at 00:00 UTC |

Average requests per DAU-day (throttled): h=2% 33.4, 5% 38.5, 10% 47, 20% 64; naive: 334, 385, 470, 640.

### 2.2 Where the free plan breaks (DAU), by heavy share and client

| Client | h (heavy share) | avg requests / DAU-day | avg D1 rows written / DAU-day | DAU where Worker requests hit 100k/day | DAU where D1 writes hit 100k/day | FIRST limit to break (multiplayer alone) | First break if telemetry stays at 100% sampling (4 req + 41 rows per DAU-day, same account) |
|---|---|---|---|---|---|---|---|
| throttled | 2% | 33.4 | 13.8 | 2,951 | 7,247 | **requests at ~2,951 DAU** | D1 writes at ~1,825 DAU |
| throttled | 5% | 38.5 | 16.3 | 2,560 | 6,118 | **requests at ~2,560 DAU** | D1 writes at ~1,744 DAU |
| throttled | 10% | 47.0 | 20.6 | 2,097 | 4,857 | **requests at ~2,097 DAU** | D1 writes at ~1,624 DAU |
| throttled | 20% | 64.0 | 29.1 | 1,540 | 3,439 | **requests at ~1,540 DAU** | D1 writes at ~1,427 DAU |
| naive (10x requests) | 2% | 334.0 | 48.9 | 295 | 2,045 | **requests at ~295 DAU** | requests at ~292 DAU |
| naive (10x requests) | 5% | 385.0 | 63.6 | 256 | 1,572 | **requests at ~256 DAU** | requests at ~253 DAU |
| naive (10x requests) | 10% | 470.0 | 88.1 | 210 | 1,135 | **requests at ~210 DAU** | requests at ~208 DAU |
| naive (10x requests) | 20% | 640.0 | 137.1 | 154 | 730 | **requests at ~154 DAU** | requests at ~153 DAU |

Reading: with the throttled client the free plan holds the async game to roughly **1,500 to 3,000 DAU** (1,400 to 1,800 if telemetry stays at 100% sampling; the TELEMETRY_V2 lever is `telemetry_sample` / `telemetry_legacy_pct`). With the naive client it breaks at **150 to 300 DAU**: 2x to 4x today's estimated 75. The break is "requests per day" first, D1 writes second. Each limit fails closed (error 1027 / D1 errors until 00:00 UTC): nothing is billed on the free plan, features stop (as on 22 Nov).

### 2.3 Scenario tables, throttled client (what we plan to ship)

"Free plan holds?" tests the two daily limits above (requests incl. 1,440 cron, and D1 rows written). The $ columns are what Workers Paid would charge if the free plan broke: $5 base + overage at the prices above ($0 when the free plan holds). Cost per DAU is the multiplayer-only figure.

| Scenario | DAU | h | requests/day | D1 rows written/day | % of free requests | % of free D1 writes | Free plan holds? | Workers Paid $/month (multiplayer only) | $/month incl. telemetry at 100% | $ per DAU per month (mp only) |
|---|---|---|---|---|---|---|---|---|---|---|
| today, telemetry floor | 57 | 2% | 3,344 | 786 | 3% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 5% | 3,634 | 932 | 4% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 10% | 4,119 | 1,174 | 4% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 20% | 5,088 | 1,658 | 5% | 2% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 75 | 2% | 3,945 | 1,035 | 4% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 75 | 5% | 4,328 | 1,226 | 4% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 75 | 10% | 4,965 | 1,544 | 5% | 2% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 75 | 20% | 6,240 | 2,181 | 6% | 2% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 150 | 2% | 6,450 | 2,070 | 6% | 2% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 150 | 5% | 7,215 | 2,452 | 7% | 2% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 150 | 10% | 8,490 | 3,089 | 8% | 3% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 150 | 20% | 11,040 | 4,362 | 11% | 4% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 375 | 2% | 13,965 | 5,174 | 14% | 5% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 375 | 5% | 15,878 | 6,129 | 16% | 6% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 375 | 10% | 19,065 | 7,721 | 19% | 8% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 375 | 20% | 25,440 | 10,905 | 25% | 11% | yes | $0 (free) | $0 (free) | $0.0000 |
| 10x | 750 | 2% | 26,490 | 10,348 | 26% | 10% | yes | $0 (free) | $0 (free) | $0.0000 |
| 10x | 750 | 5% | 30,315 | 12,259 | 30% | 12% | yes | $0 (free) | $0 (free) | $0.0000 |
| 10x | 750 | 10% | 36,690 | 15,443 | 37% | 15% | yes | $0 (free) | $0 (free) | $0.0000 |
| 10x | 750 | 20% | 49,440 | 21,810 | 49% | 22% | yes | $0 (free) | $0 (free) | $0.0000 |
| 50x | 3,750 | 2% | 126,690 | 51,742 | 127% | 52% | **NO** | $5.00 | $5.00 | $0.0013 |
| 50x | 3,750 | 5% | 145,815 | 61,294 | 146% | 61% | **NO** | $5.00 | $5.03 | $0.0013 |
| 50x | 3,750 | 10% | 177,690 | 77,213 | 178% | 77% | **NO** | $5.10 | $5.16 | $0.0014 |
| 50x | 3,750 | 20% | 241,440 | 109,050 | 241% | 109% | **NO** | $5.36 | $5.41 | $0.0014 |

### 2.4 Scenario tables, naive unthrottled client (10x requests) for contrast

| Scenario | DAU | h | requests/day | D1 rows written/day | % of free requests | % of free D1 writes | Free plan holds? | Workers Paid $/month (multiplayer only) | $/month incl. telemetry at 100% | $ per DAU per month (mp only) |
|---|---|---|---|---|---|---|---|---|---|---|
| today, telemetry floor | 57 | 2% | 20,478 | 2,787 | 20% | 3% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 5% | 23,385 | 3,625 | 23% | 4% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 10% | 28,230 | 5,021 | 28% | 5% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 20% | 37,920 | 7,814 | 38% | 8% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 75 | 2% | 26,490 | 3,667 | 26% | 4% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 75 | 5% | 30,315 | 4,770 | 30% | 5% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 75 | 10% | 36,690 | 6,607 | 37% | 7% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 75 | 20% | 49,440 | 10,281 | 49% | 10% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 150 | 2% | 51,540 | 7,335 | 52% | 7% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 150 | 5% | 59,190 | 9,539 | 59% | 10% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 150 | 10% | 71,940 | 13,214 | 72% | 13% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 150 | 20% | 97,440 | 20,562 | 97% | 21% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 375 | 2% | 126,690 | 18,337 | 127% | 18% | **NO** | $5.00 | $5.00 | $0.0133 |
| 5x | 375 | 5% | 145,815 | 23,848 | 146% | 24% | **NO** | $5.00 | $5.00 | $0.0133 |
| 5x | 375 | 10% | 177,690 | 33,034 | 178% | 33% | **NO** | $5.05 | $5.05 | $0.0135 |
| 5x | 375 | 20% | 241,440 | 51,405 | 241% | 51% | **NO** | $5.28 | $5.28 | $0.0141 |
| 10x | 750 | 2% | 251,940 | 36,674 | 252% | 37% | **NO** | $5.32 | $5.33 | $0.0071 |
| 10x | 750 | 5% | 290,190 | 47,696 | 290% | 48% | **NO** | $5.46 | $5.47 | $0.0073 |
| 10x | 750 | 10% | 353,940 | 66,068 | 354% | 66% | **NO** | $5.87 | $5.91 | $0.0078 |
| 10x | 750 | 20% | 481,440 | 102,810 | 481% | 103% | **NO** | $7.48 | $7.52 | $0.0100 |
| 50x | 3,750 | 2% | 1,253,940 | 183,368 | 1254% | 183% | **NO** | $17.24 | $17.43 | $0.0046 |
| 50x | 3,750 | 5% | 1,445,190 | 238,481 | 1445% | 238% | **NO** | $19.66 | $19.85 | $0.0052 |
| 50x | 3,750 | 10% | 1,763,940 | 330,338 | 1764% | 330% | **NO** | $23.69 | $23.88 | $0.0063 |
| 50x | 3,750 | 20% | 2,401,440 | 514,050 | 2401% | 514% | **NO** | $31.75 | $31.94 | $0.0085 |

The contrast: the same 50x game (3,750 DAU) costs $5.00 to $5.36 per month throttled and $17 to $32 per month naive; at 2x (150 DAU) the naive client already uses 52% to 97% of the free request budget. The naive client costs about **$0.005 to $0.011 per DAU per month** versus about **$0.001** throttled: money is not the issue at these sizes, the free limits are.

### 2.5 CPU: the break that does not depend on DAU

The free plan allows 10 ms of CPU per request. Raid resolution is estimated at about 40 ms (A14, from CLANS_FRIENDS 6.6; not measured here). If `raidResolve` stays above 10 ms the first raid on the free plan fails with a CPU-exceeded error whatever the DAU, so the **first thing to break at any size would be the CPU limit**, and the answer would be "Workers Paid $5 per month from the first raid". Cost of that: 2 buyers a month at a 15% store cut, 3 at 30% (section 3). Options: optimise the resolver below 10 ms (measure it first, on the Spark, as part of the `raid_core` work), or accept $5. Paid CPU overage itself is negligible (30 M CPU-ms included; at 3,750 DAU h=20% the model uses about 48 M CPU-ms, about $0.36).

## 3. Revenue comparison ($2.99 civ, one-time)

Assumptions: price $2.99; store takes 15% (Apple Small Business Program or Google first $1M) or 30% (standard), both shown; new installs per day = 2/3 of the scenario DAU (50 installs a day at 75 DAU; assumption 1.4); conversion of installs to buyers 1%, 2%, 5%; revenue per month of new installs only (not lifetime; no refunds or tax). Server cost columns come from section 2.3 and 2.4 (throttled h=5%, throttled h=20%, naive h=20%). Break-even buyers = server cost / net price per sale ($2.54 at 15%, $2.09 at 30%).

| Scenario | DAU (new installs/day = 2/3 of DAU, assumption) | installs/month | paying buyers/month at 1% / 2% / 5% | net revenue/month at 1% / 2% / 5%, store takes 15% | same, store takes 30% | server cost/month: throttled h=5% / throttled h=20% / naive h=20% | break-even buyers/month (15% / 30% cut) for the h=20% throttled cost | for the naive h=20% cost |
|---|---|---|---|---|---|---|---|---|
| today, telemetry floor | 57 | 1,140 | 11 / 23 / 57 | $29 / $58 / $145 | $24 / $48 / $119 | $0.00 / $0.00 / $0.00 | 0 / 0 | 0 / 0 |
| today, planning value | 75 | 1,500 | 15 / 30 / 75 | $38 / $76 / $191 | $31 / $63 / $157 | $0.00 / $0.00 / $0.00 | 0 / 0 | 0 / 0 |
| 2x | 150 | 3,000 | 30 / 60 / 150 | $76 / $152 / $381 | $63 / $126 / $314 | $0.00 / $0.00 / $0.00 | 0 / 0 | 0 / 0 |
| 5x | 375 | 7,500 | 75 / 150 / 375 | $191 / $381 / $953 | $157 / $314 / $785 | $0.00 / $0.00 / $5.28 | 0 / 0 | 3 / 3 |
| 10x | 750 | 15,000 | 150 / 300 / 750 | $381 / $762 / $1,906 | $314 / $628 / $1,570 | $0.00 / $0.00 / $7.48 | 0 / 0 | 3 / 4 |
| 50x | 3,750 | 75,000 | 750 / 1500 / 3750 | $1,906 / $3,812 / $9,531 | $1,570 / $3,140 / $7,849 | $5.00 / $5.36 / $31.75 | 3 / 3 | 13 / 16 |

Fixed floor: the $5 Workers Paid base alone is covered by **2 buyers a month at a 15% cut or 3 at 30%**. At every scenario up to 50x, with a throttled client, the server cost is under 0.35% of revenue at 1% conversion ($5.36 against $1,570 to $1,906 net per month at 50x). Even at today's 75 DAU with 1% conversion (15 buyers, $31 to $38 net a month) the cost is $0 (or $5 if the CPU limit forces Paid, which would be 13% to 16% of that revenue: the one place where server cost is not negligible).

## 4. Other cost lines

### 4.1 Optional live play (Durable Objects), not part of the async plan

One 30-minute live match = 225 GB-s of DO duration (0.125 GB x 1,800 s, not hibernating while playing) and about 1,215 billed requests (CF_FREE_TIER_MODEL: 1,012 requests per 25-minute match at 200 ms turns, scaled by 30/25). Matches per day = f x DAU / 2. Free limit: 13,000 GB-s/day = about 58 matches/day, which is **about 1,150 DAU at f=10%, 2,300 DAU at f=5%, 11,500 DAU at f=1%**. Requests (100,000/day) are second at about 82 matches/day.

| DAU | f (share of DAU in one 30-min live match/day) | matches/day | billed DO requests/day | DO GB-s/day | free plan (13,000 GB-s/day, 100k req/day) | DO overage $/month IF on Workers Paid (400k GB-s and 1M requests included; on the free plan this row fits or the matches simply fail) |
|---|---|---|---|---|---|---|
| 57 | 1% | 0.3 | 346 | 64 | fits (0% of GB-s) | $0.00 |
| 57 | 5% | 1.4 | 1,731 | 321 | fits (2% of GB-s) | $0.00 |
| 57 | 10% | 2.9 | 3,463 | 641 | fits (5% of GB-s) | $0.00 |
| 75 | 1% | 0.4 | 456 | 84 | fits (1% of GB-s) | $0.00 |
| 75 | 5% | 1.9 | 2,278 | 422 | fits (3% of GB-s) | $0.00 |
| 75 | 10% | 3.8 | 4,556 | 844 | fits (6% of GB-s) | $0.00 |
| 150 | 1% | 0.8 | 911 | 169 | fits (1% of GB-s) | $0.00 |
| 150 | 5% | 3.8 | 4,556 | 844 | fits (6% of GB-s) | $0.00 |
| 150 | 10% | 7.5 | 9,112 | 1,688 | fits (13% of GB-s) | $0.00 |
| 375 | 1% | 1.9 | 2,278 | 422 | fits (3% of GB-s) | $0.00 |
| 375 | 5% | 9.4 | 11,391 | 2,109 | fits (16% of GB-s) | $0.00 |
| 375 | 10% | 18.8 | 22,781 | 4,219 | fits (32% of GB-s) | $0.00 |
| 750 | 1% | 3.8 | 4,556 | 844 | fits (6% of GB-s) | $0.00 |
| 750 | 5% | 18.8 | 22,781 | 4,219 | fits (32% of GB-s) | $0.00 |
| 750 | 10% | 37.5 | 45,562 | 8,438 | fits (65% of GB-s) | $0.06 |
| 3,750 | 1% | 18.8 | 22,781 | 4,219 | fits (32% of GB-s) | $0.00 |
| 3,750 | 5% | 93.8 | 113,906 | 21,094 | **breaks** (162% of GB-s) | $3.27 |
| 3,750 | 10% | 187.5 | 227,812 | 42,188 | **breaks** (325% of GB-s) | $11.70 |

### 4.2 Storage growth (per registered player; KV and R2 are not used for player state)

| Store | What | Per registered player | Notes |
|---|---|---|---|
| D1 | village card (one row, overwritten, 10 to 30 KB raw, use 20 KB) + profile and rating (1 KB) | **21 KB** | overwritten in place, does not grow with uploads |
| D1 | raid history (`siege`, `rated_match`, mail), about 0.2 KB + 0.15 KB per raid, kept 12 months | normal (0.5 raids/day): about 64 KB per year; heavy (4/day): about 510 KB per year | so **about 85 KB per year normal, 530 KB heavy** |
| KV | leaderboard cache only: free write limit is 1,000 per day, so refresh at most every 2 minutes (a per-minute refresh is 1,440 writes/day and would exceed the free limit) | negligible | do not store player state in KV |
| R2 | not used (cards fit in D1 rows); optional for replays later | 0 | Class A ops free to 1 M/month |

Registered accounts are assumed to be about 7.3 x DAU (cumulative first-time downloads 1,825 x 30% account rate = about 550 at 75 DAU). Storage after one year: h=5% mix about 107 KB per account, h=20% mix about 174 KB per account: **75 DAU = 550 accounts = 0.06 to 0.10 GB; 750 DAU = 5,500 accounts = 0.6 to 1.0 GB; 3,750 DAU = 27,400 accounts = 2.9 to 4.8 GB**. The free D1 limit is 5 GB: it breaks only past about 3,900 to 6,000 DAU (h=20% to h=5%), then $0.75 per extra GB-month (cents to about $1 a month). Storage is the last thing to break.

### 4.3 Push notifications

APNs and FCM have no per-message fee in the sources read for `docs/MULTIPLAYER_COSTS.md` section 5 (FCM stated free; APNs "no fee found, not stated"; Apple Developer membership $99/year already paid). Cost on our side = the cron or Worker invocation that sends it: a send is a subrequest (not billed). At most 5 raid pushes per defender per day (design). Even at 3,750 DAU x 40% opted in x 0.8 pushes = 1,200 pushes/day: about **$0**.

### 4.4 Email login codes (Gmail 500/day cap)

Sign-ins need a code on new accounts and when a session expires (assumed 30 days). Codes per day = new accounts + registered accounts / 30, x 1.3 for resends (assumption). Gmail personal account blocks sending after 500/day (MULTIPLAYER_COSTS 5.1, Gmail help); with a 30% safety margin 350/day.

| Registered accounts A | login codes/day for existing accounts (A/30) | new accounts/day Gmail can carry (cap 500, keep 30% margin = 350/day, retries x1.3) | same with the raw 500 cap, no margin |
|---|---|---|---|
| 300 | 13 | 259 | 490 |
| 1,000 | 43 | 236 | 467 |
| 3,000 | 130 | 169 | 400 |
| 10,000 | 433 | 0 | 167 |
| 15,000 | 650 | 0 | 0 |
| 30,000 | 1300 | 0 | 0 |

**Gmail supports about 170 to 260 new accounts a day while we have under 3,000 accounts, and runs out (no room for new accounts) at about 10,000 registered accounts with a margin, 15,000 without it**. Today's need is about 11 to 15 new accounts a day (35 to 50 new installs a day x an assumed 30% account rate). By the DAU rule of 0.1 codes per DAU-day in the cost doc: **about 3,500 to 5,000 DAU**. Fix when near: Resend Pro $20 per month (50,000/month) as in the cost doc, or 90-day sessions.

## 5. First thing to break, by size (throttled client, multiplayer alone, h = 2% to 20%)

| Size | Binding limit | Cost |
|---|---|---|
| 57 to 75 DAU (today) | nothing, except the 10 ms CPU limit if the raid resolver is over 10 ms | $0 (or $5) |
| 150 to 750 DAU (2x to 10x) | nothing on throttled; naive client breaks the free requests limit | $0 (or $5) |
| about 1,500 to 3,000 DAU | Worker requests 100,000/day, then D1 writes (about 3,400 to 7,200 DAU); 1,400 to 1,800 DAU if telemetry is still 100% | $5 to $6 a month |
| about 3,500 to 5,000 DAU | Gmail 500/day cap | + $20 for Resend |
| about 3,750 DAU (50x) | already past the free requests limit (paid from about 1,500 to 3,000 DAU); D1 storage 5 GB is next (about 3,900 to 6,000 DAU); live play on DOs breaks at f of 5% or more | $5.00 to $5.36 + cents of storage; DO live $3 to $12 if f is 5% to 10% |

## 6. What to do with this (not done here)

1. Ship the throttled client (rules in the brief: snapshot only if changed and at most 1 per 5 min, raid poll or push at most 1 per 10 min, rating batch on session end) and write a test that counts requests per simulated player-hour; the naive client breaks the free plan at today's DAU.
2. Measure `raidResolve` CPU time on the Spark; if over 10 ms either optimise or budget the $5.
3. Keep telemetry sampling low enough that telemetry plus multiplayer stay under 100,000 D1 rows/day account-wide; stop test traffic reaching the live Worker (already in TELEMETRY_V2).
4. Ask the owner for the App Store Connect vendor number to get true Sales units (and the redownload figure); until then all download numbers here are Apple analytics-report numbers (1 to 2 days late; the Installation and Sessions reports are an opted-in subset of about 30%). Also fix the STATS doc: its 131 per day was a double count.
5. Add iOS v2 telemetry (session buckets, `m_age`) so the heavy-player share can be measured on iOS; today those counters exist for the web build only.

## 7. Method and limits (honest)

- Apple data: Analytics Reports API, report names above, last data date 2026-11-21, history from 2026-10-29, deduplicated to the latest instance per data date. Sales and Trends not reachable (no vendor number): Sales units unverified.
- Telemetry: D1 `medieval-ages-stats` tables `events` (iOS rows), `ms`, `agg`, `config`; 9 days of iOS history, so MAU and D30 are not measurable and iOS has no v2 buckets (m_age, m_army, session minutes); telemetry counts only players with "Share anonymous stats" on.
- All server-activity numbers (requests, rows, CPU, raids per player) are assumptions; the cost doc's per-request prices are Cloudflare's published prices as read on 2026-11-22 (not re-verified today).
- Model run: plain Python arithmetic on the Mac (milliseconds; no Spark needed); script lived in the session scratch directory and is not committed. Tables are reproducible from the assumptions in 2.1.
- The 22 Nov feature day is not in Apple's data yet; re-run the Apple pull on 24 Nov to see it.
