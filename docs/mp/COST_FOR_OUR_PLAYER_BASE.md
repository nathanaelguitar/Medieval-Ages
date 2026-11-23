# Server cost of async multiplayer for OUR actual player base

Status: research and model only, written 2026-11-22 (data pulled the evening of 22 Nov UTC). Nothing was built, deployed, bought, created or written to any production service. Every query below was a SELECT, every App Store Connect call was a GET.

Owner question (2026-11-22): "you can use api to check but i believe we have 1500 downloads and 400 redownloads rn. estimate if a percentage of players are heavy, what would costs be."

Companion docs read: `docs/MULTIPLAYER_COSTS.md` (price table and per-request figures, section 2 and 3), `docs/mp/CF_FREE_TIER_MODEL.md` (live-match DO numbers), `docs/OPEN_WORLD_MULTIPLAYER.md` (async design, row budget in 3.2), `docs/RATING_SYSTEM.md` (4.2), `docs/STATS_2026-11-22.md` (test-traffic correction), `docs/TELEMETRY_V2.md`.

## ANSWER (one paragraph)

At our current size (about 60 to 150 daily players on iOS, about 45 to 130 new installs a day) async multiplayer costs **$0 per month** on Cloudflare: the free plan holds the whole async design (Worker requests, D1 writes, snapshots in D1 rows) with the throttled client, even if 20% of players are heavy (6 to 8 hours a day), because that load is only about 8% of the free request budget and 3% of the free D1 write budget at 100 DAU. If h = 2% / 5% / 10% / 20% of players are heavy, the free plan still holds for all four until about **3,000 / 2,600 / 2,100 / 1,500 DAU** (requests break first), and at 5,000 DAU (50x today) the bill is **$5.2 to $5.7 per month** (the $5 Workers Paid base plus cents). The thing that breaks first is **not the player count but the client**: a naive unthrottled client (about 10x the requests) fills the 100,000 requests per day free limit at only **150 to 300 DAU**, which is today's size, so the throttling is mandatory before launch. The second thing that can break first is the **10 ms CPU limit per request on the free plan**: the planned raid resolver is estimated at about 40 ms, and if it is not optimised below 10 ms the first raid on the free plan fails and the $5 per month Workers Paid base is needed from day one (still only 2 to 3 paying players per month to cover). Email login codes on the current Gmail sender are the third limit (about 3,500 DAU or about 10,000 registered accounts). Confidence: costs medium-high (the cost doc's prices are official; per-request activity numbers are assumptions); player counts medium-low (Apple reports lag, telemetry only sees about half of the downloads).

## 1. FACTS: how many players do we really have

### 1.1 App Store Connect (Apple)

How it was pulled: the read-only Reports key `8K525YRFT7` (file `~/.config/asc/`, never printed or copied), an ES256 JWT signed with `openssl` (the Python `jwt` module used by `~/Downloads/CanopyChat-AppStore-Draft/scripts/asc_lib.py` is not installed on this Mac), then `GET /v1/apps/6821430069/analyticsReportRequests` -> reports -> instances (DAILY) -> segments (gzipped TSV). There are two requests on the app: an ONE_TIME_SNAPSHOT (instance date 2026-11-11, covers history before it) and an ONGOING (instances 2026-11-12 to 2026-11-22, data rows up to **2026-11-21**). Reports used: **App Downloads Standard**, **App Store Installation and Deletion Standard**, **App Sessions Standard**. For days present in both requests the ONGOING rows were used.

**Sales and Trends (the authoritative unit count) could not be used.** `GET /v1/salesReports` requires a `filter[vendorNumber]`; it is not in `~/.config/asc`, not in `~/CanopyChat-release-qa/.env`, not in any repo file searched (grep for vendor), and the ASC API has no endpoint that returns it (it is shown in the ASC web UI under Sales and Trends / Payments and Financial Reports). So Apple's Sales units are unverified here. If the owner sends the vendor number (8 digits, not a secret key) the same script pulls it in one call.

**Window: the app's history only starts on 2026-10-29** in Apple's data (first-time download rows: 2 on 29 Oct). There is no 90-day history because the app is 24 days old.

First-time downloads per day (all devices and territories) and other unit types, from App Downloads Standard (columns "Download Type"):

| Date | First-time | Redownload | Restore | Updates (auto + manual) |
|---|---|---|---|---|
| 29 Oct | 2 | 0 | 0 | 0 |
| 30 Oct | 2 | 1 | 0 | 1 |
| 31 Oct | 10 | 0 | 0 | 0 |
| 1 Nov | 12 | 1 | 0 | 0 |
| 2 Nov | 12 | 1 | 0 | 0 |
| 3 Nov | 6 | 0 | 0 | 0 |
| 4 Nov | 7 | 0 | 0 | 0 |
| 5 Nov | 109 | 5 | 1 | 0 |
| 6 Nov | 195 | 4 | 1 | 0 |
| 7 Nov | 235 | 1 | 1 | 0 |
| 8 Nov | 210 | 0 | 1 | 0 |
| 9 Nov | 158 | 2 | 1 | 0 |
| 10 Nov | 141 | 5 | 4 | 0 |
| 11 Nov | 190 | 2 | 4 | 0 |
| 12 Nov | 152 | 0 | 2 | 0 |
| 13 Nov | 104 | 0 | 8 | 0 |
| 14 Nov | 222 | 4 | 0 | 96 |
| 15 Nov | 170 | 6 | 0 | 564 |
| 16 Nov | 126 | 4 | 8 | 132 |
| 17 Nov | 112 | 8 | 0 | 536 |
| 18 Nov | 104 | 6 | 0 | 90 |
| 19 Nov | 78 | 0 | 2 | 86 |
| 20 Nov | 100 | 2 | 4 | 602 |
| 21 Nov (partial) | 47 | 2 | 1 | 45 |
| **Total 29 Oct to 21 Nov** | **2,504** | **54** | **38** | **2,152** |

Devices (first-time): iPhone 2,098, iPad 345, Desktop (Mac) 61. Average first-time per day 13 to 19 Nov: **131** (the figure in STATS_2026-11-22); latest settled days 78 (19 Nov) and 100 (20 Nov); 21 Nov is incomplete (Apple processes late).

Installation and Deletion Standard, 5 to 21 Nov: Install first-time 2,029, Delete 1,627 (deletes include every earlier install of any kind), Redownload 24, Restore 2, Auto-download 25.

**Cross-check of the owner's belief (1,500 downloads + 400 redownloads):**
- 1,500 downloads: Apple's cumulative first-time count passed 1,441 on 12 Nov and 1,545 on 13 Nov; so 1,500 is right for about 13 Nov, but by 21 Nov the cumulative is **2,504 first-time downloads** (and still rising: 20 and 21 Nov are incomplete, 22 Nov (feature day) is not in Apple's data yet). Total installs of any kind are higher.
- 400 redownloads: **not supported by Apple's analytics reports**: Redownload 54 + Restore 38 = 92 (Downloads report), or 24 + 2 (Installation report). Possible sources of the 400: the 1,976 "Auto-update" plus 176 "Manual update" rows are update downloads, not redownloads; or the ASC web UI "Redownloads" tile or Sales units (not checkable without the vendor number). Apple also drops low-count rows from the analytics reports (privacy threshold), so small categories such as redownloads are probably undercounted here. Treat redownloads as "about 100 (reports) to 400 (owner's UI), unverified".
- Apple analytics numbers are documented by Apple as coming from users who agree to share analytics with developers; Sales units count everyone, so true downloads are **at least** the numbers above. (I did not find Apple text in this run that quantifies the gap; the claim is from Apple's general documentation, unverified here.)

Sessions (App Sessions Standard, opted-in devices only): unique devices per day 100 to 240 on 8 to 17 Nov, falling to 100 (18 Nov), 46 (19 Nov, incomplete); sessions per device per day 1.2 to 2.2 (mean about 1.7); **average foreground minutes per device per day about 12 (weighted, 7 to 18 Nov, range 4.5 to 22)**; average session 3 to 12 minutes. This says today's average player plays about 12 minutes a day, well under the 20 to 40 minutes assumed for a "normal" player below.

### 1.2 Our own telemetry (Worker `medieval-ages-stats`, D1 `medieval-ages-stats`, remote, SELECT only)

How: the owner's existing `wrangler` login (OAuth, already on this Mac), `wrangler d1 execute medieval-ages-stats --remote --json --command "SELECT ..."`, run from a scratch dir with a copy of the D1 binding only (id `17a1a612-...` from `telemetry-worker/wrangler.toml`). The `/admin/data` endpoint was NOT used (it needs the `ADMIN_KEY` secret, which is not stored anywhere readable). All days UTC.

Important structural facts found:
1. **`events` (v1) only starts on 2026-11-14** (the iOS 1.1 build). `SELECT plat, COUNT(*), COUNT(DISTINCT iid), min/max(date) FROM events GROUP BY plat` -> ios: 7,548 rows, **416 distinct installs**, 14 to 23 Nov; web: 24,208 rows, 2,629 installs (94% of recent web is our own test rig, STATS correction).
2. **The v2 counters (`agg`, `ms`, with the m_age / m_army / session-bucket data) are web-only today**: `SELECT plat, COUNT(*) FROM ms GROUP BY plat` -> web 4,825 rows (1,105 installs), ios 9 rows (1 install). So **there is no iOS data for Castle/Imperial share, army size or session-length buckets**. The v2 numbers that do exist (Castle 215, Imperial 123 milestone rows, `agg k LIKE 'ms.age.%'`) are from the web build, which is dominated by test traffic, so they were NOT used.
3. Retention is not in `agg` for iOS: `agg k='ret'` is v2/web-only (1,353 rows). iOS retention below is computed from the raw v1 rows (`iid`, `at`).
4. `config` table is empty: sampling is at the defaults (100%).
5. I filtered iOS rows by `plat='ios'` (real phones: devicePixelRatio 2 to 3, phone viewports; 12 installs have a desktop-size viewport such as 1280x800 which are probably simulator or Mac runs, 3% of installs, left in; effect on any number below under 3%).

Queries (summarised): per-day distinct `iid` from `events` WHERE plat='ios' = DAU; first `at` per `iid` = new; count of `e='open'` per day = sessions; `e='bg'` rows (`ms` = foreground milliseconds of that session, `st` = screen state) = session length; D-n = share of installs whose first-day + n calendar day has any event. All computed in Python from a plain dump of the 7,548 rows.

iOS daily actives and new players (events table):

| Day (UTC) | DAU | New | Returning | Sessions (opens) | Sessions per DAU |
|---|---|---|---|---|---|
| 14 Nov (rollout) | 12 | 12 | 0 | 42 | 3.5 |
| 15 | 75 | 73 | 2 | 184 | 2.5 |
| 16 | 56 | 54 | 2 | 173 | 3.1 |
| 17 | 70 | 62 | 8 | 183 | 2.6 |
| 18 | 60 | 50 | 10 | 215 | 3.6 |
| 19 | 43 | 35 | 8 | 149 | 3.5 |
| 20 | 46 | 37 | 9 | 124 | 2.7 |
| 21 | 55 | 44 | 11 | 121 | 2.2 |
| 22 | 57 | 46 | 11 | 177 | 3.1 |

- **DAU about 55 (mean 15 to 22 Nov, excluding the partial 14 Nov); range 43 to 75.** About 80% of each day's players are new that day.
- **WAU (16 to 22 Nov): 336 distinct installs. 9-day uniques (14 to 22 Nov): 413. MAU cannot be measured** (only 9 days of data); 413 is a lower bound.
- Sessions per player-day: **about 2.2 to 3.6 opens (mean about 3)**.
- **Retention (iOS installs, cohorts 14 to 21 Nov): D1 = 33 of 367 = 9.0%; D2 2.5%; D3 2.1%; D7 = 2 of 85 = 2.4% (only the 14 and 15 Nov cohorts are old enough); D30 not measurable yet.** Returned on any later day: 46 of 367 = 12.5% (matches STATS 13.5%).
- Session length (v1 `bg` events, 1,450 rows; `ms` includes time the app sat open on the title screen): median 1.2 min, p75 2.5, p90 10.2, p95 23, p99 298 (idle foreground). The long tail is mostly an app left open.
- Minutes per player-day (sum of `bg` `ms`, each session capped at 120 min, 428 player-days): median 2.3 min, p75 6.8, p90 38, p95 86. **Heavy-use share: 14.7% of player-days over 20 min; 9.6% over 40; 6.8% over 60; 3.3% over 120; 1.6% over 240 min.** Only play-screen sessions (`st='play'`, 288 player-days): over 60 min 4.9%, over 120 min 2.8%. Players with any day over 60 min: 12 of 249. These are mostly first-day sessions; nobody has shown a sustained 6 to 8 h per day habit (the over-240 rows look like an app left running).
- So the measured data is consistent with **h of about 2% to 5% of player-days playing 1 h or more**; "6 to 8 hours a day" heavy players are not observable yet. The model keeps h up to 20% as a stress case.
- **Castle / Imperial share and army size on iOS: not available** (items 2 above). The only direct proxy is `camp_end` (campaign matches finished): 264 of 416 iOS installs (63%) finished at least one campaign battle.

### 1.3 Why Apple says ~131 per day and our telemetry says ~45 per day

Both are right; they count different things. Same-day comparison (new iOS installs by telemetry vs Apple first-time downloads): 15 Nov 73 vs 170; 16 Nov 54 vs 126; 17 Nov 62 vs 112; 18 Nov 50 vs 104; 19 Nov 35 vs 78; 20 Nov 37 vs 100. **Telemetry sees 43% to 55% of Apple's first-time downloads (mean 47%, about 2.1x lower).** The pieces we can pin down:
1. **About half of downloads never open on the same day.** Apple's own App Sessions report (opted-in devices) counts devices that opened on their download day: 109, 69, 53, 56 on 15 to 18 Nov, i.e. 64%, 55%, 47%, 54% of that day's first-time downloads (data for 19 to 21 Nov is still incomplete). So even before any opt-out, roughly half of downloads are not "players" that day (browse downloads, never opened, opened later, opened on a different device).
2. Our telemetry new-install count (73, 54, 62, 50) is about the same as or higher than Apple's opted-in same-day openers (109, 69, 53, 56), which is the expected order: ours is a default-on opt-out, Apple's analytics is opt-in.
3. Telemetry misses: players who switched "Share anonymous stats" off (default on; not measured), players on builds before 1.1 (only matters for old installs; new downloads get the latest build), and installs that open offline and never flush; also a reinstall or a new device gets a new anonymous id, which would push the telemetry number UP, not down.
4. Apple counts first-time downloads per Apple ID and device; iPad (14%) and Mac (2%) are in it. Apple report dates are not stated in the file's time zone (probably Pacific), telemetry is UTC: a few hours of offset.
5. Apple's last two days are incomplete, which makes the "45 vs 131" comparison look bigger when mixing a settled 7-day mean with a fresh telemetry day.
What I could not split: how much of the 2x is "never opened" vs opt-out vs different counting. The ratio is stable at 0.43 to 0.55, so **for planning, DAU is about 0.5 x (Apple first-time downloads per day) + a returning tail of about 10 per day** today.

### 1.4 Player base used in the model (assumption, derived from the above)

- Telemetry floor (iOS, opt-in as measured): **57 DAU** (mean of the last 8 days: 57.8; 22 Nov = 57).
- **Planning value: 100 DAU.** It equals telemetry/0.5 (telemetry sees about half of players) and sits inside Apple's 100 to 240 opted-in devices per day. It is an assumption.
- Installs per month for revenue: Apple's first-time downloads, about **100 per day** (3,000 a month) now; 131 a day was the post-launch week. In the model new installs per day = DAU (1 install per DAU-day, i.e. the planning ratio 100 installs/day for 100 DAU), scaled together in each growth case.
- Growth cases: 2x = 200, 5x = 500, 10x = 1,000, 50x = 5,000 DAU.
- Not counted: 22 Nov (Apple feature day) is not in any Apple report yet; telemetry for it exists (57 DAU, 46 new) but Apple's side does not. If the feature lifts traffic, treat it as the 2x to 5x case for a few days.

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

Reading: with the throttled client the free plan holds the async game to roughly **1,500 to 3,000 DAU** (1,400 to 1,800 if telemetry stays at 100% sampling; the TELEMETRY_V2 lever is `telemetry_sample` / `telemetry_legacy_pct`). With the naive client it breaks at **150 to 300 DAU**: that is today's DAU. The break is "requests per day" first, D1 writes second. Each limit fails closed (error 1027 / D1 errors until 00:00 UTC): nothing is billed on the free plan, features stop (as on 22 Nov).

### 2.3 Scenario tables, throttled client (what we plan to ship)

"Free plan holds?" tests the two daily limits above (requests incl. 1,440 cron, and D1 rows written). The $ columns are what Workers Paid would charge if the free plan broke: $5 base + overage at the prices above ($0 when the free plan holds). Cost per DAU is the multiplayer-only figure.

| Scenario | DAU | h | requests/day | D1 rows written/day | % of free requests | % of free D1 writes | Free plan holds? | Workers Paid $/month (multiplayer only) | $/month incl. telemetry at 100% | $ per DAU per month (mp only) |
|---|---|---|---|---|---|---|---|---|---|---|
| today, telemetry floor | 57 | 2% | 3,344 | 786 | 3% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 5% | 3,634 | 932 | 4% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 10% | 4,119 | 1,174 | 4% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 20% | 5,088 | 1,658 | 5% | 2% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 100 | 2% | 4,780 | 1,380 | 5% | 1% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 100 | 5% | 5,290 | 1,634 | 5% | 2% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 100 | 10% | 6,140 | 2,059 | 6% | 2% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 100 | 20% | 7,840 | 2,908 | 8% | 3% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 200 | 2% | 8,120 | 2,760 | 8% | 3% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 200 | 5% | 9,140 | 3,269 | 9% | 3% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 200 | 10% | 10,840 | 4,118 | 11% | 4% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 200 | 20% | 14,240 | 5,816 | 14% | 6% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 500 | 2% | 18,140 | 6,899 | 18% | 7% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 500 | 5% | 20,690 | 8,172 | 21% | 8% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 500 | 10% | 24,940 | 10,295 | 25% | 10% | yes | $0 (free) | $0 (free) | $0.0000 |
| 5x | 500 | 20% | 33,440 | 14,540 | 33% | 15% | yes | $0 (free) | $0 (free) | $0.0000 |
| 10x | 1,000 | 2% | 34,840 | 13,798 | 35% | 14% | yes | $0 (free) | $0 (free) | $0.0000 |
| 10x | 1,000 | 5% | 39,940 | 16,345 | 40% | 16% | yes | $0 (free) | $0 (free) | $0.0000 |
| 10x | 1,000 | 10% | 48,440 | 20,590 | 48% | 21% | yes | $0 (free) | $0 (free) | $0.0000 |
| 10x | 1,000 | 20% | 65,440 | 29,080 | 65% | 29% | yes | $0 (free) | $0 (free) | $0.0000 |
| 50x | 5,000 | 2% | 168,440 | 68,990 | 168% | 69% | **NO** | $5.06 | $5.14 | $0.0010 |
| 50x | 5,000 | 5% | 193,940 | 81,725 | 194% | 82% | **NO** | $5.17 | $5.24 | $0.0010 |
| 50x | 5,000 | 10% | 236,440 | 102,950 | 236% | 103% | **NO** | $5.34 | $5.41 | $0.0011 |
| 50x | 5,000 | 20% | 321,440 | 145,400 | 321% | 145% | **NO** | $5.68 | $5.82 | $0.0011 |

### 2.4 Scenario tables, naive unthrottled client (10x requests) for contrast

| Scenario | DAU | h | requests/day | D1 rows written/day | % of free requests | % of free D1 writes | Free plan holds? | Workers Paid $/month (multiplayer only) | $/month incl. telemetry at 100% | $ per DAU per month (mp only) |
|---|---|---|---|---|---|---|---|---|---|---|
| today, telemetry floor | 57 | 2% | 20,478 | 2,787 | 20% | 3% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 5% | 23,385 | 3,625 | 23% | 4% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 10% | 28,230 | 5,021 | 28% | 5% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, telemetry floor | 57 | 20% | 37,920 | 7,814 | 38% | 8% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 100 | 2% | 34,840 | 4,890 | 35% | 5% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 100 | 5% | 39,940 | 6,360 | 40% | 6% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 100 | 10% | 48,440 | 8,809 | 48% | 9% | yes | $0 (free) | $0 (free) | $0.0000 |
| today, planning value | 100 | 20% | 65,440 | 13,708 | 65% | 14% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 200 | 2% | 68,240 | 9,780 | 68% | 10% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 200 | 5% | 78,440 | 12,719 | 78% | 13% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 200 | 10% | 95,440 | 17,618 | 95% | 18% | yes | $0 (free) | $0 (free) | $0.0000 |
| 2x | 200 | 20% | 129,440 | 27,416 | 129% | 27% | **NO** | $5.00 | $5.00 | $0.0250 |
| 5x | 500 | 2% | 168,440 | 24,449 | 168% | 24% | **NO** | $5.01 | $5.02 | $0.0100 |
| 5x | 500 | 5% | 193,940 | 31,798 | 194% | 32% | **NO** | $5.11 | $5.11 | $0.0102 |
| 5x | 500 | 10% | 236,440 | 44,045 | 236% | 44% | **NO** | $5.26 | $5.27 | $0.0105 |
| 5x | 500 | 20% | 321,440 | 68,540 | 321% | 69% | **NO** | $5.57 | $5.58 | $0.0111 |
| 10x | 1,000 | 2% | 335,440 | 48,898 | 335% | 49% | **NO** | $5.64 | $5.69 | $0.0056 |
| 10x | 1,000 | 5% | 386,440 | 63,595 | 386% | 64% | **NO** | $6.28 | $6.33 | $0.0063 |
| 10x | 1,000 | 10% | 471,440 | 88,090 | 471% | 88% | **NO** | $7.36 | $7.41 | $0.0074 |
| 10x | 1,000 | 20% | 641,440 | 137,080 | 641% | 137% | **NO** | $9.51 | $9.56 | $0.0095 |
| 50x | 5,000 | 2% | 1,671,440 | 244,490 | 1671% | 244% | **NO** | $22.52 | $22.77 | $0.0045 |
| 50x | 5,000 | 5% | 1,926,440 | 317,975 | 1926% | 318% | **NO** | $25.74 | $25.99 | $0.0051 |
| 50x | 5,000 | 10% | 2,351,440 | 440,450 | 2351% | 440% | **NO** | $31.11 | $31.37 | $0.0062 |
| 50x | 5,000 | 20% | 3,201,440 | 685,400 | 3201% | 685% | **NO** | $41.86 | $42.11 | $0.0084 |

The contrast: the same 50x game costs $5.2 to $5.7 per month throttled and $22 to $42 per month naive (and the naive client breaks the free plan already at 2x for h=20%). The naive client costs about **$0.005 to $0.011 per DAU per month** versus about **$0.001** throttled: money is not the issue at these sizes, the free limits are.

### 2.5 CPU: the break that does not depend on DAU

The free plan allows 10 ms of CPU per request. Raid resolution is estimated at about 40 ms (A14, from CLANS_FRIENDS 6.6; not measured here). If `raidResolve` stays above 10 ms the first raid on the free plan fails with a CPU-exceeded error whatever the DAU, so the **first thing to break at any size would be the CPU limit**, and the answer would be "Workers Paid $5 per month from the first raid". Cost of that: 2 buyers a month at a 15% store cut, 3 at 30% (section 3). Options: optimise the resolver below 10 ms (measure it first, on the Spark, as part of the `raid_core` work), or accept $5. Paid CPU overage itself is negligible (30 M CPU-ms included; at 5,000 DAU h=20% the model uses about 64 M CPU-ms, about $0.68).

## 3. Revenue comparison ($2.99 civ, one-time)

Assumptions: price $2.99; store takes 15% (Apple Small Business Program or Google first $1M) or 30% (standard), both shown; new installs per day equal the scenario DAU (assumption 1.4); conversion of installs to buyers 1%, 2%, 5%; revenue per month of new installs only (not lifetime; no refunds or tax). Server cost columns come from section 2.3 and 2.4 (throttled h=5%, throttled h=20%, naive h=20%). Break-even buyers = server cost / net price per sale ($2.54 at 15%, $2.09 at 30%).

| Scenario | DAU = new installs/day (assumption) | installs/month | paying buyers/month at 1% / 2% / 5% | net revenue/month at 1% / 2% / 5%, store takes 15% | same, store takes 30% | server cost/month: throttled h=5% / throttled h=20% / naive h=20% | break-even buyers/month (15% / 30% cut) for the h=20% throttled cost | for the naive h=20% cost |
|---|---|---|---|---|---|---|---|---|
| today, telemetry floor | 57 | 1,710 | 17 / 34 / 86 | $43 / $87 / $217 | $36 / $72 / $179 | $0.00 / $0.00 / $0.00 | 0 / 0 | 0 / 0 |
| today, planning value | 100 | 3,000 | 30 / 60 / 150 | $76 / $152 / $381 | $63 / $126 / $314 | $0.00 / $0.00 / $0.00 | 0 / 0 | 0 / 0 |
| 2x | 200 | 6,000 | 60 / 120 / 300 | $152 / $305 / $762 | $126 / $251 / $628 | $0.00 / $0.00 / $5.00 | 0 / 0 | 2 / 3 |
| 5x | 500 | 15,000 | 150 / 300 / 750 | $381 / $762 / $1,906 | $314 / $628 / $1,570 | $0.00 / $0.00 / $5.57 | 0 / 0 | 3 / 3 |
| 10x | 1,000 | 30,000 | 300 / 600 / 1500 | $762 / $1,525 / $3,812 | $628 / $1,256 / $3,140 | $0.00 / $0.00 / $9.51 | 0 / 0 | 4 / 5 |
| 50x | 5,000 | 150,000 | 1500 / 3000 / 7500 | $3,812 / $7,624 / $19,061 | $3,140 / $6,279 / $15,697 | $5.17 / $5.68 / $41.86 | 3 / 3 | 17 / 21 |

Fixed floor: the $5 Workers Paid base alone is covered by **2 buyers a month at a 15% cut or 3 at 30%**. At every scenario up to 50x, with a throttled client, the server cost is under 0.2% of revenue at 1% conversion ($5.7 against $3,140 to $3,812 net at 50x). Even at today's 100 DAU with 1% conversion (30 buyers, $63 to $76 net a month) the cost is $0 (or $5 if the CPU limit forces Paid).

## 4. Other cost lines

### 4.1 Optional live play (Durable Objects), not part of the async plan

One 30-minute live match = 225 GB-s of DO duration (0.125 GB x 1,800 s, not hibernating while playing) and about 1,215 billed requests (CF_FREE_TIER_MODEL: 1,012 requests per 25-minute match at 200 ms turns, scaled by 30/25). Matches per day = f x DAU / 2. Free limit: 13,000 GB-s/day = about 58 matches/day, which is **about 1,150 DAU at f=10%, 2,300 DAU at f=5%, 11,500 DAU at f=1%**. Requests (100,000/day) are second at about 82 matches/day.

| DAU | f (share of DAU in one 30-min live match/day) | matches/day | billed DO requests/day | DO GB-s/day | free plan (13,000 GB-s/day, 100k req/day) | DO overage $/month IF on Workers Paid (400k GB-s and 1M requests included; on the free plan this row fits or the matches simply fail) |
|---|---|---|---|---|---|---|
| 57 | 1% | 0.3 | 346 | 64 | fits (0% of GB-s) | $0.00 |
| 57 | 5% | 1.4 | 1,731 | 321 | fits (2% of GB-s) | $0.00 |
| 57 | 10% | 2.9 | 3,463 | 641 | fits (5% of GB-s) | $0.00 |
| 100 | 1% | 0.5 | 608 | 112 | fits (1% of GB-s) | $0.00 |
| 100 | 5% | 2.5 | 3,038 | 562 | fits (4% of GB-s) | $0.00 |
| 100 | 10% | 5.0 | 6,075 | 1,125 | fits (9% of GB-s) | $0.00 |
| 200 | 1% | 1.0 | 1,215 | 225 | fits (2% of GB-s) | $0.00 |
| 200 | 5% | 5.0 | 6,075 | 1,125 | fits (9% of GB-s) | $0.00 |
| 200 | 10% | 10.0 | 12,150 | 2,250 | fits (17% of GB-s) | $0.00 |
| 500 | 1% | 2.5 | 3,038 | 562 | fits (4% of GB-s) | $0.00 |
| 500 | 5% | 12.5 | 15,188 | 2,812 | fits (22% of GB-s) | $0.00 |
| 500 | 10% | 25.0 | 30,375 | 5,625 | fits (43% of GB-s) | $0.00 |
| 1,000 | 1% | 5.0 | 6,075 | 1,125 | fits (9% of GB-s) | $0.00 |
| 1,000 | 5% | 25.0 | 30,375 | 5,625 | fits (43% of GB-s) | $0.00 |
| 1,000 | 10% | 50.0 | 60,750 | 11,250 | fits (87% of GB-s) | $0.12 |
| 5,000 | 1% | 25.0 | 30,375 | 5,625 | fits (43% of GB-s) | $0.00 |
| 5,000 | 5% | 125.0 | 151,875 | 28,125 | **breaks** (216% of GB-s) | $6.08 |
| 5,000 | 10% | 250.0 | 303,750 | 56,250 | **breaks** (433% of GB-s) | $17.31 |

### 4.2 Storage growth (per registered player; KV and R2 are not used for player state)

| Store | What | Per registered player | Notes |
|---|---|---|---|
| D1 | village card (one row, overwritten, 10 to 30 KB raw, use 20 KB) + profile and rating (1 KB) | **21 KB** | overwritten in place, does not grow with uploads |
| D1 | raid history (`siege`, `rated_match`, mail), about 0.2 KB + 0.15 KB per raid, kept 12 months | normal (0.5 raids/day): about 64 KB per year; heavy (4/day): about 510 KB per year | so **about 85 KB per year normal, 530 KB heavy** |
| KV | leaderboard cache only: free write limit is 1,000 per day, so refresh at most every 2 minutes (a per-minute refresh is 1,440 writes/day and would exceed the free limit) | negligible | do not store player state in KV |
| R2 | not used (cards fit in D1 rows); optional for replays later | 0 | Class A ops free to 1 M/month |

Registered accounts are assumed to be about 7.5 x DAU (cumulative first-time downloads 2,504 x 30% account rate = about 750 at 100 DAU). Storage after one year: h=5% mix about 107 KB per account, h=20% mix about 174 KB per account: **100 DAU = 750 accounts = 0.08 to 0.13 GB; 1,000 DAU = 7,500 accounts = 0.8 to 1.3 GB; 5,000 DAU = 37,500 accounts = 4.0 to 6.5 GB**. The free D1 limit is 5 GB: it breaks only past about 4,000 to 5,000 DAU, then $0.75 per extra GB-month (at most about $1.1 a month at 5,000 DAU). Storage is the last thing to break.

### 4.3 Push notifications

APNs and FCM have no per-message fee in the sources read for `docs/MULTIPLAYER_COSTS.md` section 5 (FCM stated free; APNs "no fee found, not stated"; Apple Developer membership $99/year already paid). Cost on our side = the cron or Worker invocation that sends it: a send is a subrequest (not billed). At most 5 raid pushes per defender per day (design). Even at 5,000 DAU x 40% opted in x 0.8 pushes = 1,600 pushes/day: about **$0**.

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

**Gmail supports about 170 to 260 new accounts a day while we have under 3,000 accounts, and runs out (no room for new accounts) at about 10,000 registered accounts with a margin, 15,000 without it**. Today's need is about 14 to 40 new accounts a day (new installs 45 to 130 x an assumed 30% account rate). By the DAU rule of 0.1 codes per DAU-day in the cost doc: **about 3,500 to 5,000 DAU**. Fix when near: Resend Pro $20 per month (50,000/month) as in the cost doc, or 90-day sessions.

## 5. First thing to break, by size (throttled client, multiplayer alone, h = 2% to 20%)

| Size | Binding limit | Cost |
|---|---|---|
| 60 to 150 DAU (today) | nothing, except the 10 ms CPU limit if the raid resolver is over 10 ms | $0 (or $5) |
| 200 to 1,000 DAU (2x to 10x) | nothing on throttled; naive client breaks the free requests limit | $0 (or $5) |
| about 1,500 to 3,000 DAU | Worker requests 100,000/day, then D1 writes (about 3,400 to 7,200 DAU); 1,400 to 1,800 DAU if telemetry is still 100% | $5 to $6 a month |
| about 3,500 to 5,000 DAU | Gmail 500/day cap | + $20 for Resend |
| about 5,000 DAU (50x) | D1 storage 5 GB (only at h=20%), live play on DOs if f is 5% or more | $5.2 to $5.7 + about $1 storage; DO live $6 to $17 |

## 6. What to do with this (not done here)

1. Ship the throttled client (rules in the brief: snapshot only if changed and at most 1 per 5 min, raid poll or push at most 1 per 10 min, rating batch on session end) and write a test that counts requests per simulated player-hour; the naive client breaks the free plan at today's DAU.
2. Measure `raidResolve` CPU time on the Spark; if over 10 ms either optimise or budget the $5.
3. Keep telemetry sampling low enough that telemetry plus multiplayer stay under 100,000 D1 rows/day account-wide; stop test traffic reaching the live Worker (already in TELEMETRY_V2).
4. Ask the owner for the App Store Connect vendor number to get true Sales units (and the redownload figure); until then all download numbers here are Apple analytics-report numbers (opted-in, thresholded, 1 to 2 days late).
5. Add iOS v2 telemetry (session buckets, `m_age`) so the heavy-player share can be measured on iOS; today those counters exist for the web build only.

## 7. Method and limits (honest)

- Apple data: Analytics Reports API, report names above, last data date 2026-11-21 (incomplete for 20 and 21 Nov), history from 2026-10-29. Sales and Trends not reachable (no vendor number).
- Telemetry: D1 `medieval-ages-stats` tables `events` (iOS rows), `ms`, `agg`, `config`; 9 days of iOS history; telemetry counts only players with "Share anonymous stats" on.
- All server-activity numbers (requests, rows, CPU, raids per player) are assumptions; the cost doc's per-request prices are Cloudflare's published prices as read on 2026-11-22 (not re-verified today).
- Model run: plain Python arithmetic on the Mac (milliseconds; no Spark needed); script lived in the session scratch directory and is not committed. Tables are reproducible from the assumptions in 2.1.
- The 22 Nov feature day is not in Apple's data yet; re-run the Apple pull on 24 Nov to see it.
