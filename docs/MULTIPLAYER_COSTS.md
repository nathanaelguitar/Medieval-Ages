# Multiplayer running costs: what each feature costs at 1,000 / 10,000 / 100,000 daily players

Status: research only, written 2026-11-22. Nothing built, deployed, bought or signed up for.
Owner question (2026-11-22): "will that cost me money? ... I gotta monetize first." Budget rule: free tiers only, no recurring cost without asking.

Read in the repo: `docs/RATING_SYSTEM.md` (4.2), `docs/CLANS_FRIENDS.md` (6.6 cost model, push, accounts), `docs/TELEMETRY_V2.md` (limits used, cost model), `docs/TELEMETRY_TESTING.md`. `docs/OPEN_WORLD_MULTIPLAYER.md` did not exist at the commit read (another agent is writing it); this file does not depend on it.

## Headline: SERVER / HOSTING cost (owner clarified 2026-11-22: "I mean server costs")

| Slice | Server | Free until (est.) | First paid step | Monthly server cost at 1k / 10k / 100k DAU |
|---|---|---|---|---|
| 1 async (ghost villages, raids, ratings, friends/clans) | Cloudflare Worker + D1 (+ second D1 for ratings) + R2 | **~3,000 DAU** (Workers requests and D1 rows written, 100,000/day each, break together) | Workers Paid **$5/month** | **$0 / ~$5.5 / ~$115** ($60 to 80 with snapshot-in-D1 and no board index) |
| 2 live (2-player real-time match) on Cloudflare Durable Objects | one DO per match, WebSockets | **~115 matches/day (~1,150 DAU at 10% live rate)** (13,000 GB-s/day) | Workers Paid $5 (shared) | **$0 / ~$18 / ~$225** (matches ~$0.0015 each) |
| 2 live on **Oracle Always Free** (existing account) | one ARM VM, 2 OCPU / 12 GB per today's page | **~200 concurrent matches (est.), i.e. past 100,000 DAU** at a 10% live rate (190 peak) | none needed; fallback Hetzner ~EUR 5.5/month | **$0 / $0 / $0** (bandwidth ~2.7 TB/month at 100k of 10 TB free) |
| Bandwidth / egress | Workers and R2 egress: no charge; DO outgoing messages: free; Oracle 10 TB/month free; Hetzner 20 TB EU included (unverified); Fly $0.02/GB | n/a | n/a | live traffic ~18 MB per 15-min match (est.) = ~0.2 TB at 10k DAU, ~2.7 TB at 100k |

**Cheapest way to run live play (recommendation):** (1) prototype and launch live play on **Cloudflare Durable Objects free plan** (zero setup, scales to zero, no ops; free to ~115 matches/day); (2) when the DO free quota is ~70% used, **move the match loop to an Oracle Always Free ARM box** (keep DOs or the Worker only for matchmaking and lobbies), which carries ~200 concurrent matches for $0 with 10 TB/month egress; add a **Hetzner box at ~EUR 5.5/month** as a second region or fallback; Fly.io is the most expensive per GB. Caveats: Oracle reclaims instances idle for 7 days (95th-percentile CPU, network and memory all under 20%), A1 capacity errors, no SLA, the free allowance may now be 2 OCPU / 12 GB (not 4 / 24); the owner's OpenClaw VM is pinned, so a separate new A1 instance is the clean way. **Live play stops being free at ~1,150 DAU on DOs, and at roughly 100,000+ DAU (or one box's 200-match ceiling) on Oracle.** Push and email costs are in section 5 (short).

## 0. Method and honesty rules

- **Prices and limits** come from the official pages listed in section 9, each read on **2026-11-22**. Where a page was unreachable or silent, the line says so; nothing here is a remembered number presented as fact.
- **Activity per player** (rows, requests, CPU, match length, bandwidth) are **our estimates**, labelled "est.". They come from the repo's own models (RATING 4.2, CLANS 6.6, TELEMETRY_V2) where those exist, and from the assumptions in section 1 otherwise. They must be re-measured on the first real week of traffic (Workers and D1 metrics).
- "Daily players" = daily active players (DAU) who use the server features. Single-player and offline play cost nothing.
- Currency USD unless marked EUR.

## 1. Assumptions (all est.)

| Item | Value | Source |
|---|---|---|
| Worker requests per active player-day, async features | 25 (3 snapshot uploads, 6 ghost refreshes, 16 other) | CLANS_FRIENDS 6.6 |
| Telemetry beacons per active install-day | 4 requests | TELEMETRY_V2 cost model |
| D1 rows read per request | ~15 | CLANS 6.6 |
| D1 rows written per request (accounts, friends, snapshots) | ~0.3, so ~7.5 per player-day | CLANS 6.6 |
| Rated matches per player-day | 2 (start) to 3 (later), 8 rows written each incl. indexes, 12 rows read each | RATING 4.2 |
| Worker CPU per request | ~6 ms; raid resolution ~40 ms, 0.5 raids per player-day | CLANS 6.6 |
| Snapshot to R2 | 3 PUT per player-day, ~6 KB | CLANS 6.6 |
| **Total D1 rows written per player-day** (no telemetry) | 16 to 24 (rating) + 7.5 = **~24 to 32** | derived |
| **Total Worker requests per player-day** | 25 + 4 = **~29** | derived |
| Live play (slice 2): share of DAU who play one live match per day | 10% (so DAU x 10% / 2 matches) | assumption |
| Live match | 2 players, 15 minutes, ~100 units, 10 Hz | owner brief |
| Peak concurrency | 60% of the day's matches fall in a 4 h evening window | assumption |

Match counts per day from the live assumption: 1,000 DAU = 50 matches; 10,000 = 500; 100,000 = 5,000. Peak concurrent matches (15 min each): about **2 / 19 / 190**.

## 2. Cloudflare limits and prices (read 2026-11-22)

| Product | Free plan | Paid plan | Source |
|---|---|---|---|
| Workers requests | 100,000 per day (error 1027 after) | $5/month minimum per account; 10 M requests/month included, then $0.30 per extra million | developers.cloudflare.com/workers/platform/pricing/ |
| Workers CPU | 10 ms per invocation | 30 M CPU-ms/month included, then $0.02 per extra million CPU-ms; max 5 min per request | same |
| Subrequests | 50 per request | 10,000 per request; "Cloudflare does not bill for subrequests" | .../workers/platform/limits/ and pricing page |
| Bandwidth/egress | not charged | "no additional charges" | pricing page |
| D1 rows read | 5 M per day | 25 billion/month included, then $0.001 per million | developers.cloudflare.com/d1/platform/pricing/ |
| D1 rows written | **100,000 per day** | 50 M/month included, then **$1.00 per million** | same |
| D1 storage | 5 GB total | 5 GB included, then $0.75 per GB-month | same |
| D1 databases | 10 | 100,000 included | same |
| KV reads | 100,000/day | 10 M/month, then $0.50 per M | developers.cloudflare.com/kv/platform/pricing/ |
| KV writes / deletes / lists | **1,000/day each** | 1 M/month each, then $5.00 per M | same |
| KV storage | 1 GB | 1 GB, then $0.50 per GB-month | same |
| R2 | 10 GB-month, 1 M Class A (writes), 10 M Class B (reads) per month | $0.015 per GB-month; Class A $4.50 per M; Class B $0.36 per M | developers.cloudflare.com/r2/pricing/ |
| R2 egress | free | free | same |
| Durable Objects | **free plan has SQLite-backed DOs only**: 100,000 requests/day, 13,000 GB-s/day, SQLite 5 M rows read and 100,000 rows written per day, 5 GB total | 1 M requests/month then $0.15 per M; 400,000 GB-s/month then $12.50 per M GB-s; rows written 50 M/month then $1.00 per M; storage $0.20 per GB-month beyond 5 GB | developers.cloudflare.com/durable-objects/platform/pricing/ |
| DO WebSocket billing | incoming WebSocket messages billed at a **20:1 ratio** as requests; outgoing messages and pings not charged | same | same |
| DO hibernation | idle hibernation-eligible DOs are **not billed for duration**; but timers, alarms, outbound WebSockets, or constant traffic prevent it | same | developers.cloudflare.com/durable-objects/best-practices/websockets/ |
| DO limits | soft ~1,000 requests/s per object; 32 MiB max received WebSocket message; 1 GB SQLite per DO on free (10 GB paid); no connection-count cap stated | same | .../durable-objects/platform/limits/ |

Key facts for the owner:
1. **The free plan cannot bill you.** Over a free limit, calls fail (queries error until 00:00 UTC). That is what happened on 2026-11-22 (section 8). It breaks features, it does not charge.
2. **The paid plan is $5/month and has no spend cap**: overage prices apply automatically. The guards in section 8 matter more once on paid.
3. D1 free write limit is **per database**, so a second D1 database (RATING 4.2) gives a second 100,000/day budget at no cost. The Workers request limit (100,000/day) is **per account**, so a second Worker does not help; the DO daily quota is also separate from the Workers one on the pricing page.
4. KV free writes (1,000/day) are far too low for per-player state; KV is only useful for read-mostly cached JSON (leaderboard, config). Do not put player state in KV.

## 3. Slice 1 (async): ghost villages, raids, ratings, leaderboards, friends/clans

Stack: one Worker + D1 (+ second D1 for rating if needed) + R2 for snapshots, KV (optional) for cached boards.

### 3.1 Where the free plan breaks (est.)

Per player-day: ~29 requests (100,000/day -> **~3,400 DAU**), ~24 to 32 D1 rows written (100,000/day -> **~3,100 to 4,100 DAU**), ~7.5 snapshot PUTs per R2 (free 1 M Class A/month = 33,000/day -> 3 PUT x DAU -> **~11,000 DAU**), reads ~1 per... 15 x 25 + 12 x 2.5 = ~400 rows read per player-day (5 M/day -> **~12,500 DAU**). Telemetry shares the same account: at 100% sampling it adds ~41 rows per player-day (TELEMETRY_V2 table), which alone fills 100,000 rows at ~2,400 players; the telemetry doc already says to lower `telemetry_sample` / `telemetry_legacy_pct` above ~2,000 players.

**Result: the first thing that breaks is Worker requests and D1 rows written, together, at roughly 3,000 DAU** (about 1,500 to 2,000 DAU if telemetry stays at 100%). RATING_SYSTEM section 0 item 12 says "about 1,500 rated players per day"; that figure used 8 rows x 2 to 3 matches only; counting accounts + snapshots, and a second DB for rating, 3,000 is the better planning number but treat it as +/-50%.

### 3.2 Cost after (est.)

| DAU | Requests/month | D1 written/month | CPU-ms/month | R2 Class A/month | Cloudflare bill/month |
|---|---|---|---|---|---|
| 1,000 | 0.87 M (29k/day) | 0.9 M (30k/day) | ~5 M | ~90k | **$0** (free plan; 29% of requests, 30% of writes) |
| 10,000 | 8.7 M | 9 M | ~51 M | 0.9 M | **~$5.5**: $5 base + ~$0.4 CPU overage (21 M ms x $0.02). Within included 10 M requests, 50 M rows, free R2 1 M |
| 100,000 | 87 M | 90 M | ~510 M | 9 M | **~$115**: $5 + requests 77 M x $0.30 = $23 + CPU 480 M x $0.02 = $9.6 + D1 writes 40 M x $1 = $40 + R2 PUT 8 M x $4.50 = $36 |

Notes: reads (1.2 billion rows/month at 100k) stay far under the 25 billion included. At 100,000 DAU the two big levers are the R2 snapshot PUTs (upload only when the village changed, or keep the ~6 KB snapshot in D1: saves up to ~$36) and D1 writes (drop the `pr_board` index, nightly board rebuild into one cached JSON, per RATING 4.2: saves up to ~$15). With both, 100,000 DAU is roughly **$60 to 80/month**. The older estimates in CLANS_FRIENDS 6.6 ("$10 to 20/month at 100,000 accounts") assumed 25% of accounts active, i.e. about 25,000 DAU, and no rating: consistent with this table (25k DAU is about $15 to 25).

**Cost per DAU per month:** 1,000 DAU $0; 10,000 DAU ~$0.0006; 100,000 DAU ~$0.0006 to $0.0011.

## 4. Slice 2: live real-time play

### 4.1 Option A: Cloudflare Durable Objects + WebSockets (one DO per match)

Design assumptions (est.): lockstep input relay or light server-authoritative sim; each client sends a batched input message at 10 Hz (20 incoming messages/s per match); outgoing messages are free; a ticking match does not hibernate (traffic every 100 ms), so duration is billed for the whole 15 minutes; billing at 128 MB (0.125 GB) per DO is **assumed**, the pricing page quote I read does not state the memory figure: verify with a test match and the DO metrics before trusting.

Per 15-minute match: incoming 20 msg/s / 20 = **1 billed request/s = 900 requests**; duration 0.125 GB x 900 s = **~112 GB-s**; plus the join/leave requests (negligible).

| | 1,000 DAU | 10,000 DAU | 100,000 DAU |
|---|---|---|---|
| Live matches/day (10% of DAU) | 50 | 500 | 5,000 |
| Billed DO requests per day | 45,000 | 450,000 | 4.5 M |
| DO GB-s per day | 5,600 | 56,000 | 560,000 |
| Free plan (100,000 req/day, 13,000 GB-s/day) | **fits** (43% of GB-s) | **breaks** on GB-s (4.3x) and requests (4.5x) | breaks |
| Paid monthly: requests (1 M incl., $0.15/M) | 1.35 M -> $0.05 | 13.5 M -> $1.9 | 135 M -> $20 |
| Paid monthly: GB-s (400k incl., $12.50/M) | 168k, inside | 1.68 M -> $16 | 16.8 M -> $205 |
| **Cloudflare DO bill/month (plus the $5 base, shared with slice 1)** | **$0** | **~$18** | **~$225** |

**Free-plan ceiling for live play: about 115 matches/day (13,000 / 112), i.e. ~1,150 DAU at 10% live rate.** Cost per live match on paid: **~$0.0015** (about $0.0007 per player-match). Per DAU per month: 10,000 DAU ~$0.002; 100,000 DAU ~$0.002. The DO soft limit of ~1,000 requests/s per object is nowhere near one match (~20 msg/s); batching every 50 to 100 ms (the docs' advice) keeps it cheap.

A free-plan quirk to remember: free DO duration is capped at 13,000 GB-s/day; once hit, new matches fail. There is no overage billing on free.

### 4.2 Option B: a small box (VPS / Oracle Always Free)

CPU and bandwidth model (est.): a 2-player RTS server running the sim for ~100 units at 10 Hz is ~0.2 to 1 ms per tick if authoritative (about 0.2 to 1% of one core per match, so ~100 to 400 matches per core before tick latency matters; a pure lockstep input relay is far lighter, thousands per core). Treat **100 matches per core** as a conservative planning number to measure. Bandwidth: delta snapshots ~1 KB x 10 Hz x 2 clients = ~20 KB/s = 0.16 Mbit/s per match, ~18 MB per 15-minute match; lockstep relay ~10x less. 5,000 matches/day x 18 MB = 90 GB/day = ~2.7 TB/month at 100,000 DAU.

| Option | Price (read 2026-11-22) | What it carries | Notes |
|---|---|---|---|
| **Oracle Always Free** (docs.oracle.com Always Free Resources page) | $0. Ampere A1: first 1,500 OCPU-hours + 9,000 GB-hours/month = **2 OCPUs and 12 GB** for Always Free tenancies (the page says this; my memory notes said 4 OCPU / 24 GB: that is older: **check the Console before planning**). Also 2 AMD micro VMs (1/8 OCPU, 1 GB, 50 Mbps), 200 GB storage, **10 TB/month outbound** | 2 OCPU x ~100 matches = **~200 concurrent matches** (est.), >= the 190 peak at 100,000 DAU; bandwidth 2.7 TB/month is inside 10 TB | **Idle reclamation**: Oracle may reclaim an instance idle 7 days (95th percentile CPU, network and memory all under 20%): a quiet game server qualifies, so a heartbeat or keep-alive load is needed. "Out of host capacity" errors are common when creating A1. One box = single point of failure. No SLA. The existing OpenClaw VM is pinned (memory note: leave it until VM space is needed) |
| Hetzner Cloud | Regular Performance from **EUR 5.49/month excl. VAT** (hetzner.com/cloud). Other sources I found disagree (EUR 3.79 to 5.99 for CX22/CPX11-class, prices changed twice in 2026) and the official page I could open did not show vCPU, RAM or traffic: **unverified**. Search results consistently said **20 TB/month included in EU locations (1 TB US)**; overage price not confirmed | ~2 shared vCPU: ~100 to 200 matches | EU only for cheap bandwidth; add a second box in US only if latency demands (costs more) |
| Fly.io | docs.fly.io/about/pricing: **$1 credit with no card, $5/month of usage once a card is added**; shared-cpu-1x 256 MB = **$2.19/month**; egress **$0.02 per GB** in North America/Europe; up to 3 machines on the Free plan | 256 MB machine: tens of matches | Egress at 100,000 DAU: 2.7 TB x $20 = ~$54/month; needs a card; easy region placement near players |
| Cloudflare DO (4.1) | see above | scales to zero, no ops | cheaper than any always-on box until ~30,000 DAU of live play at the 10% rate (a $5 box vs $18 at 10,000 DAU) |

**Per-month cost per concurrent match (est.):** DO ~$0.0015 per match x 30 matches/day/slot... equivalent: a 15-minute match occupies a slot 1/96 of a day; at full occupancy one slot of DO is 96 matches/day x $0.0015 = $0.14/day = **~$4.3/month per fully busy slot**; a box at EUR 5.5 for ~100 slots is **~EUR 0.055 per slot per month**; Oracle free is $0. So a box is ~80x cheaper per busy slot than DOs; DOs win only because slots are mostly idle (the evening peak is 4 h of 24 h) and ops is free.

**Latency and quality:** DOs run near the first connecting client, no region choice; fine for an RTS at 10 Hz. A single Oracle region is far from some players (RTT 100 to 250 ms) which an RTS with lockstep tolerates.

### 4.3 Slice 2 verdict

- Free to start: **yes for a prototype**: DOs free (SQLite-backed) carry ~115 matches/day (~1,000 DAU at 10% live); Oracle Always Free carries more but needs care (reclamation, capacity).
- First paid threshold: DO free quota (13,000 GB-s/day) at ~115 matches/day: paying then costs ~$5 (shared with slice 1) + ~$0.002 per DAU. A cheaper path at that point is to move the match loop to the free Oracle box and keep DO only for matchmaking/lobbies.
- Not a risk: DO soft request limit, WebSocket size.
- Prerequisite not priced here: a deterministic engine for server replay/anti-cheat is engine work (RATING 4.4: "Phase E", 120 to 200 agent-hours): that is labour, not cloud cost.

## 5. Push notifications and email (short, secondary to the server numbers)

| Item | Cost | Needs | Verified how |
|---|---|---|---|
| **FCM (Android)** | **No cost.** Firebase's pricing page lists Cloud Messaging (FCM) among the no-cost products | A Firebase project (free, Google account); server key via service-account JSON | firebase.google.com/pricing, read 2026-11-22 |
| **APNs (iOS)** | **No per-message fee found; not stated on the pages I could read.** Apple's membership page (read 2026-11-22) lists Push Notifications as a membership capability with no usage limits or pricing shown | Apple Developer Program, **$99 per membership year** (developer.apple.com/programs/whats-included/); an APNs auth key (.p8) created in the existing account. Owner already has the account: confirm the renewal date, no extra fee for push | Partly: the $99 is on the page; "APNs is free to send" is the well-known behaviour (and CLANS_FRIENDS says "free to send as far as known") but **no Apple page I read states it**. The Apple docs page for the server setup returned no body text |
| **Web Push** | No charge from the protocol; the push services (Apple/Google/Mozilla) are not billed by us. Our only cost is the Worker request that sends it | HTTPS site, a service worker, a VAPID key pair; on iOS only for a web app added to the Home Screen (iOS 16.4+) | MDN page confirms service worker requirement and that the API is widely available since March 2023; MDN did **not** state cost, VAPID, or the iOS condition: those lines are general knowledge, **unverified** |
| Cost of sending from the Worker | 1 invocation per push (counts in the 100,000/day and the 10 M/month), subrequests are not billed; signing an APNs ES256 JWT is ~ms CPU | | Cloudflare pricing page |

Push volume (est.): 0.5 raid pushes + ~0.3 other per opted-in player-day; at 100,000 DAU with 40% opted in that is ~32,000 sends/day = ~1 M Worker requests/month = **~$0.30**.

### 5.1 Email (login codes)

Need (est.): about 1 login code per 15 days per active player (sessions persist ~30 days) plus new accounts: **~0.1 per DAU per day**, so 1,000 DAU -> ~100/day; 10,000 DAU -> ~1,000/day; 100,000 DAU -> ~10,000/day.

| Sender | Limit (read 2026-11-22) | Cost | Fits |
|---|---|---|---|
| Gmail, current sender (personal account, no Workspace) | Gmail help: exceeding **500 emails per day** (or 500 recipients in one message) triggers a sending block, usually lifted in 1 to 24 hours (support.google.com/mail/answer/22839). Workspace is 2,000 messages/day per user (knowledge.workspace.google.com/admin/gmail/gmail-sending-limits-in-google-workspace), but the owner has no Workspace | $0 | up to ~3,500 DAU (500/day at 0.1 per DAU-day = 5,000 DAU; keep a 30% margin). Also: automating a personal Gmail risks account flags; the cap is a "block", not a bill |
| Resend | Free **100 emails/day, ~3,000/month**, 3 domains; Pro **$20/month = 50,000/month**, no daily limit; $35 = 100,000/month (resend.com/pricing) | $0 / $20 | Free: ~1,000 DAU. Pro: ~16,000 DAU |
| Brevo | Free **300 emails/day** per Brevo's help centre (found via search; the help page itself returned 403 and the pricing page body did not load, so paid prices are **not verified**) | $0 | ~3,000 DAU |

Email cost per month: 1,000 DAU $0; 10,000 DAU (~30,000/month) **~$20** (Resend Pro) once past ~3,500 DAU on Gmail/Brevo free; 100,000 DAU (~300,000/month) needs a higher tier than the two on the Resend page I read: **unknown, tens to ~$100+; check before getting there**. Mitigations: long sessions (90 days), "remember this device", rate-limit codes per email, and avoid email for anything except sign-in (push and in-app for the rest).

## 6. Table: per feature, what breaks first and what it costs

| Feature | Free limit that breaks first | DAU where it breaks (est.) | Cost per month after | Cost per DAU per month |
|---|---|---|---|---|
| Accounts + friends + clans + ghost snapshots (Workers + D1 + R2) | Workers requests 100,000/day and D1 rows written 100,000/day, together | **~3,000 to 3,400** (1,500 to 2,000 if telemetry stays at 100%) | 10k DAU **~$5.5**; 100k DAU **~$115** ($60 to 80 with R2/index mitigations) | ~$0.0006 to $0.0011 |
| Ratings + leaderboards (own D1) | D1 rows written 100,000/day (8 rows x 2 to 3 matches) | **~4,200 to 6,250** rated players if its own DB; ~1,500 if sharing a DB with telemetry | inside the same $5 plan: 10k DAU ~$0; 100k DAU ~$40 (writes) | ~$0.0004 |
| Async raids (resolve on server) | CPU 10 ms/request on free (raid ~40 ms) | need paid CPU as soon as the resolver exceeds 10 ms | 0.5 raid x 40 ms = 20 ms/player-day: 100k DAU ~$12 | ~$0.0001 |
| Push (APNs/FCM/Web) | none (no per-message fee on FCM; APNs not stated); Worker requests only | n/a | ~$0 to $0.30 at 100k | ~$0 |
| Email codes | Gmail 500/day (Brevo free 300/day, Resend free 100/day) | **~3,500** (Gmail), ~3,000 (Brevo), ~1,000 (Resend) | 10k DAU ~$20 (Resend Pro); 100k DAU unknown ($100+?) | ~$0.002 |
| Live defend (DO + WebSocket) | DO duration 13,000 GB-s/day (and 100,000 requests/day) | **~115 matches/day = ~1,150 DAU** at 10% live | 10k DAU **~$18**; 100k DAU **~$225** | ~$0.002 |
| Live defend on Oracle Always Free instead | idle reclamation; capacity; 2 OCPU | ~200 concurrent matches (est.) | $0 up to 100k DAU (bandwidth 2.7 TB of 10 TB) | $0 |
| Hetzner box instead | EUR 5.49+ fixed; 20 TB EU traffic (unverified) | ~200 concurrent matches | ~EUR 5.5 to 6 fixed | ~$0.0001 at 100k |

## 7. Free to start: slice by slice

**Slice 1: siege ping + auto-resolve + rating, no live fight.** Zero spend to launch and to ~3,000 DAU. Cost structure: one Worker, one or two D1 databases, R2 snapshots, FCM and APNs push, Gmail codes (or Brevo free). First paid trigger: ~3,000 DAU (requests and rows written together): then Workers Paid $5/month plus <$1 until ~10,000 DAU. Second trigger: email (Gmail 500/day) at ~3,500 DAU: move to Brevo free (300/day), then Resend Pro $20/month near 10,000 DAU. The $99 Apple fee is already part of publishing the app.

**Slice 2: live defend.** Free to prototype on DO free plan (~115 matches/day) or on the Oracle free box. First paid threshold: ~1,150 DAU at a 10% live rate (DO) or never up to ~100,000 DAU on a well-run Oracle box (but with reclamation, capacity and single-box risk). Expected cost at 10,000 DAU: ~$18 on DO.

## 8. Risks

1. **The D1 write-limit incident (2026-11-22).** The free plan's 100,000 rows/day was hit by test traffic: per `docs/STATS_2026-11-22.md` (correction) and `docs/TELEMETRY_TESTING.md`, 94% of the "new web players" on 20 to 22 Nov were our own Playwright runs (test viewports, ten new install ids a minute, sessions under 30 s, build tag `deploy-check`), every headless context sending to the production Worker with a fresh install id. Each v1 event costs 3 rows written (two indexes, TELEMETRY_V2 finding), so ~15k events in a day consumed ~45k of the 100k; with V2 on top the budget went. Effect on a free plan: writes fail until 00:00 UTC, no bill. On the paid plan the same traffic would have billed ($1 per extra million rows: cheap, but unlimited).
2. **Guards now in the repo** (client side; nothing deployed by this research): `ios/WebGame/notel.js` (`PE_NOTEL()`): the game sends nothing to the production Workers under `navigator.webdriver`, `?notel`, `localStorage.pe_notel=1`, localhost / `*.test`, or `file://` outside the native apps; every Worker call is gated (batches, feedback, notify, `/v1/config`, referral, sign-in); `?telforce` refuses `*.workers.dev` and `medieval-ages*` hosts. `tests/pw_common.py` patches Playwright so every context aborts requests to `*.workers.dev` and `medieval-ages-(stats|play)*`, with `PW_ALLOW_PROD=1` as the only opt-out (never in CI). Older shipped builds and anyone scripting the API directly are not covered: **no server-side guard exists yet**.
3. **Needed before slice 1 goes live (suggested, not built):** server-side per-install and per-account write quotas, a config kill switch (the existing D1 `config` table, e.g. `rating_writes_enabled`) checked first in every handler, a `telemetry_sample` lever already exists, an environment/`staging` Worker and D1 for tests (free, 10 databases per account), a daily check of `meta.rows_written` against a budget, and Cloudflare dashboard usage notifications (not verified on a page: check the dashboard before relying on them).
4. **Paid plan has no cap**: a bug or abuse (login-code spam, snapshot loops, WebSocket flood) bills automatically. Rate limit per IP/email before moving to paid.
5. **Rating spam**: each rated result is ~8 D1 rows; a farmed alt can write thousands. Daily caps per account and per pair (RATING 4.3) are cost controls as well as fairness controls.
6. **Email**: Gmail is a personal account: 500/day block and account flags for automated sending; no DKIM/SPF control on a gmail.com sender. A one-day outage of codes means nobody can sign in to rated play.
7. **Oracle**: reclamation of idle free instances; A1 "out of host capacity"; the free allowance may be 2 OCPU / 12 GB rather than 4 / 24; no SLA. Do not host the only copy of anything there.
8. **APNs**: "free" is not stated on a page I could read; the $99 account must stay current or push, TestFlight and the app all stop.
9. **Estimates**: per-player activity (rows, requests, CPU, match bandwidth, the 128 MB DO billing figure) are not measured. Re-run section 3 and 4 with real Workers/D1/DO metrics after the first week.
10. **Not priced**: custom domain (the plan defers it), Apple/Google store commissions, a deterministic engine for replay verification (labour), moderation/support time, GDPR review.

## 9. Sources (all read 2026-11-22 unless noted)

- https://developers.cloudflare.com/workers/platform/pricing/ and /workers/platform/limits/ : read OK.
- https://developers.cloudflare.com/d1/platform/pricing/ : read OK.
- https://developers.cloudflare.com/durable-objects/platform/pricing/ , /platform/limits/ , /best-practices/websockets/ : read OK (memory-per-DO billing figure not stated).
- https://developers.cloudflare.com/kv/platform/pricing/ ; https://developers.cloudflare.com/r2/pricing/ : read OK.
- https://developer.apple.com/programs/whats-included/ : $99/year read; APNs pricing not stated. https://developer.apple.com/support/compare-memberships/ : price not in extracted text. https://developer.apple.com/documentation/usernotifications/setting-up-a-remote-notification-server : returned title only (nothing to quote).
- https://firebase.google.com/pricing : FCM listed as no-cost.
- https://developer.mozilla.org/en-US/docs/Web/API/Push_API : service worker requirement; no cost/VAPID/iOS text extracted.
- https://support.google.com/mail/answer/22839 : 500 per day. https://knowledge.workspace.google.com/admin/gmail/gmail-sending-limits-in-google-workspace : Workspace 2,000/day (page says personal Gmail is not covered).
- https://resend.com/pricing : free 100/day, 3,000/month; Pro $20 for 50,000.
- https://help.brevo.com/hc/en-us/articles/208580669 : 403 when fetched; the 300/day figure comes from a web search result summary of that page (cited as such). https://www.brevo.com/pricing/ : body did not load; paid prices not verified.
- https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm : 2 OCPU / 12 GB A1, 10 TB outbound, reclamation rules.
- https://www.hetzner.com/cloud/ : EUR 5.49 from; other plan pages: 404 (docs.hetzner.com new-cx-plans) so server specs and overage unverified; 20 TB EU traffic from search results only. 
- https://docs.fly.io/about/pricing (redirect from fly.io/docs/about/pricing/) : $2.19, $0.02/GB, credits.
- Repo: `docs/RATING_SYSTEM.md` 4.2, `docs/CLANS_FRIENDS.md` 6.6 and the budget rule line, `docs/TELEMETRY_V2.md` (limits used, cost model), `docs/TELEMETRY_TESTING.md`.

## 10. Recommended zero-spend plan (and break-even)

**Build first (all $0):**
1. Slice 1 on the free plan: one Worker, D1 for accounts/friends/clans/ghost snapshots, a **separate D1 for ratings** (second 100,000 rows/day), R2 for snapshots (upload only when the village changed), push via FCM + APNs token (key from the existing Apple account), email codes through the existing Gmail sender with a per-email rate limit, a `staging` Worker + D1 for tests, config kill switches and server-side write caps from section 8.
2. Siege ping and auto-resolve with a rating that moves only on resolved results.
3. Slice 2 as a prototype on the DO free plan (SQLite DOs), 2 players, with batched 10 Hz messages, and **measure** a real match's GB-s and billed requests.

**Defer:** live defend at scale, a deterministic engine for server replay, clans search, typed names/moderation, custom domain, paid email, any paid box. Keep telemetry sampled (`telemetry_sample`, `telemetry_legacy_pct`) once past ~2,000 DAU.

**Triggers to pay (each needs the owner's OK):**

| Trigger | Action | Cost |
|---|---|---|
| Workers requests or D1 writes above ~70,000/day (70% of free) | Workers Paid | $5/month |
| Gmail codes above ~350/day | Brevo free, then Resend Pro | $0, then $20/month |
| DO duration above ~9,000 GB-s/day (70%) or ~80 live matches/day | move the match loop to the Oracle free box, or DO paid | $0 to ~$18/month at 10k DAU |
| R2 Class A above 700k/month | stop PUT per upload; snapshot in D1 | saves ~$36/month at 100k DAU |

**Break-even per 1,000 players (all est.; store commission rates NOT verified here, assume 15% to 30%):** a $2.99 civ nets about **$2.09 to $2.54**. At 2% conversion, **1,000 players** (installs, one-time purchase) = 20 buyers = **~$42 to $51 one-time**. Monthly infrastructure cost per **1,000 DAU**: $0 below ~3,000 DAU; **~$0.6 to $1.1** (async) and **~$2** (live on DO at the 10% rate) above that. Assuming DAU is ~15% of installs, 1,000 installs = 150 DAU = **~$0.15 to $0.45 per month**, so $42 to $51 of revenue covers ~9 years of that cost. The fixed $5/month paid plan is covered by **2 purchases a month** (2 x $2.09). Cumulative revenue at the free-plan ceiling (~3,000 DAU, i.e. ~20,000 installs at 15%) is ~$830 to $1,000, against a monthly bill of $5. Revenue does not need to exist before launch; the free plan cannot bill, and the first charge comes from a threshold the owner can see coming.

**Cost per player per month, headline:** $0 at 1,000 DAU; ~$0.0006 at 10,000 (async) + ~$0.002 live; ~$0.001 at 100,000 (async) + ~$0.002 live; email adds ~$0.002 per DAU at 10,000.
