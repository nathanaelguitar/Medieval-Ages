# Open world multiplayer: design and plan

Status: DESIGN AND PLAN ONLY, written 2026-11-22 (branch `feature/telemetry-retention`). No game code, no Worker code, nothing deployed, no store form touched. This is the largest item on the roadmap: read section 0 for the honest size.

Owner direction, in order (2026-11-22; the LAST one governs):
1. "Man no privacy, it's a free game. Yes elo should be affected by your local gameplay and I want the open world to open with multiplayer."
2. "Live play in the same world. Maybe written in C. Like Clash of Clans but with the 60 sec ping when someone is sieging you."
3. "If it's super laggy it might not be worth it. And maybe we'd have to do more Clash of Clans style where you can't respond while you're being raided." => the plan is ASYNC (Options A and B); live play is an optional far-future phase (section 4).

What was read: `docs/RATING_SYSTEM.md` (incl. "Phase 0 status"), `docs/CLANS_FRIENDS.md` (Phases A to E; there is no separate CLANS_FRIENDS_* file), `docs/OVERWORLD_DESIGN.md`, `docs/OPEN_WORLD_DATA.md`, `docs/RAIDS.md`, `docs/ENEMY_REALMS.md`, `docs/TELEMETRY_V2.md`, `docs/PRIVACY_UPDATES_NEEDED.md`, `docs/WEB_SIGNIN_SETUP.md`, `docs/STATS_2026-11-22.md`, `telemetry-worker/` (wrangler.toml, file list, config), `referral-worker/` (wrangler.toml, migration list), and in the game `ios/WebGame/` `rating.js`, `ratinglocal.js`, `remoteconfig.js`, `realm.js` (header, `wake`), `raid.js` (header, `defence`), `window.js` (header, dormant export), `roam.js` (header, the sidecar line 191), `roamenc.js` (header), `index.html` (function map, counts). NOT read in depth: `docs/SAVE_V1.md`, `docs/ENGINE_WINDOW_SPIKE.md`, the body of `home.js` `raidResolve` (its contract is taken from `docs/RAIDS.md` and `raid.js`). Counts below come from `grep` on HEAD `022894b6`; they are counts of text matches, not a profile.

## 0. Recommendation and honest size

Owner direction 3 (2026-11-22, last word): "if it's super laggy it might not be worth it. And maybe we'd have to do more Clash of Clans style where you can't respond while you're being raided." This document therefore recommends the **ASYNC model** as the primary path. Live play is demoted to an optional far-future phase (section 4).

1. **Primary path: Options A + B, asynchronous, Clash-of-Clans style.** An attacker commits a raid party against another player's STORED village snapshot (the "card"). The **server resolves it with a pure, deterministic function** of (card, party, ruleset, siege id). The defender cannot respond live. The "siege" notification is informational: "X raided you: lost Y gold, rating -Z, shield until T". There is no join window and no 60 second timer.
2. **Why it is cheap:** `raidResolve` already exists, is pure and has no dice (`docs/RAIDS.md`). No deterministic engine, no sockets, no Durable Objects, no netcode. The server cost is D1 rows and one small Worker. Latency from phones does not matter: the result is computed once, on the server, at declaration time.
3. **Four slices, each shippable (agent-hours, review and store wait excluded):**

| Slice | Scope | Agent-h |
|---|---|---|
| 1 | Play id (account optional) + village snapshot upload + first deploy of the play Worker + flags + privacy/store change set | 22-32 |
| 2 | Raid another player's snapshot: ghost villages in your world, target sheet, party commit, server-resolved result, plunder mail | 40-60 |
| 3 | Rating (local play feeds it) + shield + result mail polish + leaderboard | 28-42 |
| 4 | Push notifications when raided (APNs, FCM, web push) | 18-28 (owner keys needed) |
| **Total async** | | **108-162** |
| Then, optional: shared map presence (Option B, polling, no sockets) | | 40-60 |

   The first shippable cut is Slice 1 + Slice 2 with a minimal result card: about **62-92 h, roughly 2 weeks wall-clock with 3 parallel agents**. Live defend would add roughly 260-410 h on top (section 4; it reuses the resolver, cards, rating, shields and mail), so async is about 2.5x cheaper and carries no lag risk.
4. **Owner-side blockers I cannot do** (section 3.6): the first deploy of `medieval-ages-play` (placeholder ids today), the Apple APNs key and the Firebase project (Slice 4 only), store form edits. Slices 1 to 3 ship without push.
5. **Two facts that change earlier assumptions:** the free D1 write limit is, per a Cloudflare search result I could not fully confirm, enforced **account-wide, not per database** (section 3.2), so a second D1 database does not buy rows and telemetry, accounts and multiplayer share one 100k/day budget; and the in-game open world is still behind the hidden World flag (section 1, open question 1).

### 0.1 Statements in earlier docs that this document supersedes (the other docs are NOT edited)

| Earlier statement | Where | Now |
|---|---|---|
| "Co-op vs AI, single-player open world: NO ladder; the hidden local score exists only to tune difficulty" | RATING 2 table, 0 item 4 and 6 | Superseded by the owner: local play FEEDS the server rating and seeds it by default (section 5). |
| "Phase 0 local only: no change to privacy text, labels, forms" | PRIVACY_UPDATES_NEEDED 9.6 | True only until the first upload. The day the rating or village card is uploaded, section 8 is the change set. |
| "No random human matchmaking in v1", ghosts only by explicit invitation | CLANS 0 item 3, 2.3 | Superseded for the shared world: strangers appear as ghosts, but only inside the protections of section 2.5 (band, shield, new-player protection). |
| "Humans come last ... never placed beside a new player's home" | OVERWORLD Pacing | Kept as a rule: ghost placement bands and `ghostMinGameMin` stay (section 6.2). |
| "Never tribute-paying, never razed, nothing captured, no tribute from humans" | CLANS 2.2, 4.2 | Kept for v1: plunder (capped gold) and rating only. Tribute between humans is a later decision (open question 5). |
| "Accounts = email code only, no Apple/Google" | CLANS 5.1, owner memory | The repo's browser sign-in already also offers Google (`docs/WEB_SIGNIN_SETUP.md`, `referral-worker/src/google.js`). Native apps stay account-free. See open question 2. |
| "One Worker + one D1" | CLANS owner answers | In reality two Workers exist: `telemetry-worker` (`medieval-ages-stats`, live, anonymous) and `referral-worker` (`medieval-ages-play`, accounts + referral, placeholder ids, NOT deployed). Multiplayer goes in the second. Its first deploy is part of Slice 1. |

## 1. What "the open world opens with multiplayer" can mean: three options

Note on "opens": `overworld.js` shows the World card only when the URL hash is `#world` or `localStorage pe_world` is `1` (hidden World flag; `roam.js` header says the same). So "opens with multiplayer" may mean "the World goes public and does so with multiplayer on". That is a schedule decision, not an engine one (open question 1).

### 1.1 The three options (A and B are the plan; C is the far future)

| | **A: Async shared world** (Slices 1-3) | **B: Shared map presence** (after Slice 4) | C: Live realm (optional, far future) |
|---|---|---|---|
| Idea | Some places in YOUR world are real players' villages (ghosts of stored cards). Raids on them are resolved on the server by the pure `raidResolve`. Result = rating + plunder + mail. | Other players' villages AND last-known army positions are visible as neighbours on the map; still no live interaction; presets only (pings, emotes). | Real-time fights; possibly with a defender-join window. See section 4. |
| Server | Worker + D1 (+ cron) | + polling reads (cached); sockets only if measured to be cheap | Durable Object rooms, deterministic engine |
| Defender can respond | No (informational notification only) | No | Yes |
| Offline | World works alone; ghosts go stale | same | same; needs network |
| Cheating | Card client-trusted but bounded; every result server-recomputed | same | server-authoritative battle |
| Agent-hours | 108-162 | +40-60 | 260-410 on top (estimate) |
| Players needed to feel alive | 50+ active; labelled bot "veteran" ghosts fill the gap | 200+ per region | not before the async game has players |

### 1.2 Where the other players live (placement decision)

CLANS_FRIENDS (owner accepted 2026-11-21) says ghost villages sit on FREE land cells and AI towns are left alone. The request says enemy towns/hamlets/camps become "partly" real players. Decision: **keep free cells; do not replace AI towns.** Reasons: (1) the save keys `rl.rec[townId]` (realm.js `exportState`) and `enc.rec[id]` (roamenc.js) are keyed by baked-town ids, so replacing towns would corrupt old saves; (2) AI towns/camps/garrisons are a pure function of (world, seed 1415, home site) and must stay identical offline; (3) ghosts are per-viewer records returned by the server, so there is no world-sync problem. A ghost looks and lists like an enemy town (banner, tier pips, Targets row) but is never fought in your window: a raid on it is a server call. Placement bands follow CLANS 3.2 (strangers: 15 to 25 cells, 60 to 100 km, never nearer than `realmMinKm`; `ghostMinGameMin` keeps a new player's first minutes unchanged).

### 1.3 Path and dependencies

| Phase | Depends on |
|---|---|
| Slice 1 | CLANS Phase A reduced to a play id (no friends/clans UI); the existing account code (`referral-worker/src/auth.js`) only for the optional account |
| Slice 2 | Slice 1; the shared `raid_core` module (CLANS C verification part: the pure resolver extracted from `home.js` with parity vectors) |
| Slice 3 | Slice 2; RATING Phase 1 server part (`rating.js` already shared) |
| Slice 4 | Slice 2 (something to notify about); owner's Apple/Firebase setup |

The total 108-162 overlaps CLANS A (30-40), CLANS C (55-75) and RATING Phase 1 (30-45) = 115-160 done separately; friends, clans, invite links and pings are NOT in this path (they stay CLANS A/B and can come later on the same Worker).

## 2. The async raid: resolver, flow, shields, mail, notifications

### 2.1 The resolver (pure, server-side, deterministic)

`result = resolve(card, party, ruleset, tune, seed)` where:
- `card` = the defender's stored village card at version `v` (`PE_RAID.defence()` struct: tc, walls, gates, stakes, towers, castles, garrison, soldiers `{type: n}`, gold, buildings `[{id,type,hp,maxhp,d}]`) plus layout for the visit view;
- `party` = the attacker's committed roster, validated to be a sub-multiset of the soldiers in the attacker's latest uploaded card, at most `friendMaxMen` 40, at least `ratedMinMen`;
- `ruleset` = the version of `DEFS` and `RAID_K` both sides' cards were made under (unknown or too old = rejected);
- `tune` = the human overlay of `PE_HOME.RAID_K` (breach disabled: `raidBreachRatio` infinite; loot cap 10% / 200 gold; damage floor 20%);
- `seed` = `hash(siege id)`, used ONLY to break ties among equally distant buildings; `raidResolve` itself has no dice and sorts its inputs by id/key so list order never matters (`docs/RAIDS.md`).

It reuses the existing outcome table (repelled below ratio 0.9, otherwise partial), the monotone property (more defence never worsens the result for the defender; a bigger raid never does better) and the same code the client uses for away raids, shared as `raid_core` with parity vectors (`tests/unit/raid.test.cjs`). The server stores `{card version, party hash, ruleset, seed, result}` on the siege row, so anyone can recompute and audit a result. Nothing is rolled; nothing depends on server time except which card version was current.

Weakness to state: the card is client-authored. Mitigations (CLANS 6.5): the card must fit the population cap, gold may not jump by more than offline-earning caps since the last upload, upload at most once per 5 minutes, loot is computed from the DEFENDER's card and capped, and the attacker's party must fit the attacker's card.

### 2.2 Flow (no join window)

```
DECLARED  (server validates and RESOLVES at once; result hidden)
   -> MARCHING  (cosmetic travel time = pair_km / party speed, clamped 3..30 min; the attacker may cancel before ARRIVED: nothing is applied)
   -> ARRIVED   (reveal_at: the result becomes visible; mail rows are readable; push is sent; shield starts)
   -> SETTLED   (the defender's client applies gold/damage at its next sync, BEFORE its next card upload; the attacker's client applies loot and party losses)
   -> DONE
REJECTED (a validation failed)    VOID (kill switch or a legal-state failure: nothing applied, no rating change)
```

| State | What happens | Server writes (D1) |
|---|---|---|
| DECLARED | `POST /sieges` with an idempotency key. Checks: flags, both play ids, band, shield, `Rest`, attacker daily limit, pair cooldown, new-player protection, card age (5 min to 14 days), blocks. In ONE `db.batch()`: conditional `UPDATE villages SET v = v + 1, shield_until = ? WHERE pid = ? AND v = ? AND shield_until <= now`, then the `siege` row, `rated_match`, both `player_rating` upserts, two `mail` rows. If the conditional update touches 0 rows another raid got there first: re-read once; the target is now shielded, so the attacker gets "target is shielded". | about 10 rows |
| MARCHING | Attacker sees an army marker and an ETA. The defender sees nothing (no spam). If the defender is online in the game, the existing telegraph (`raid.js`: toast, horn, chip) may show as flavour only: it cannot change the outcome (the result is already fixed from the card). | 0 |
| ARRIVED | A cron every minute (`crons = ["* * * * *"]` on the play Worker; one of 5 free triggers) selects `siege` rows with `reveal_at <= now AND notified = 0`, sends push (Slice 4) and marks `notified`. In-app, `GET /mail` shows it with or without push. | 1 row per siege (notified flag) |
| SETTLED | Clients apply and acknowledge (`POST /mail/:id/read`). A defender who never opens the app simply has it applied later; gold never goes below 0. | 1 row |

The notification and mail copy is informational and calm: "Aldric raided your village: 143 gold lost, 2 buildings damaged, rating -9, shield until 18:20" and for the attacker "Raid on <Village>: partial, +143 gold, rating +14". No red, no loss counters (RATING 5). A raid that was repelled tells the defender "You held. <Name>'s raid was repelled (+bounty)".

### 2.3 Shields, limits, cooldowns (all in one tunable table `MP_K`, like `PE_HOME.RAID_K`)

| Rule | Default | Note |
|---|---|---|
| Shield after a partial result | 6 h; 12 h more after 3 raids in 24 h (CLANS 4.2) | wall-clock, set in the same batch |
| Shield after a repelled raid | none | the defender did well |
| Attack limit per attacker | 8 declared raids per day | farm brake |
| Inbound limit per defender | 3 loot raids per 24 h | grief brake |
| Same pair | 12 h cooldown; rating weight 1, 1/2, 1/4, 0 over 7 days (RATING 2.2) | |
| New-player protection | none before grace ended, the first two bandit/realm raids done, and 72 h since the first upload | CLANS 4.2 |
| Rest | defender may press "Rest" for 24 h, once per 7 days | no permanent hiding otherwise |
| Strength band | party power within 0.5x to 2.0x of defender `D`; loot scales by `min(1, D / party power)` above 1x | |
| Loot caps | 10% of the card's gold, at most 200 per raid; `mpDailyGoldCap` 600 per player per day across all human sources | gold between players is bounded |
| Offline defender | same caps as online; no bonus for hitting the sleeping | prevents "wait until they sleep" |
| Preview farming | band pips only, never the exact result; 5 target re-rolls per hour (RATING decision 7) | the attacker cannot test-resolve |
| Clan mates | never raid each other (when clans exist) | |

### 2.4 Simultaneous attackers

Concurrency is handled by the version check in the conditional `UPDATE` (2.2), not by locks: two attackers who read the same card version both try to bump `v`; the loser sees 0 rows changed, re-reads, finds the shield, and is told the village is shielded. No dog-piling: the first result is final (and its partial result shields). A queue is not needed. (A Durable Object per village would also serialise, but adds a quota and complexity for no benefit in the async model.)

### 2.5 Anti-farm and anti-grief (beyond the table)

Anti-farm: the rating of a win over a much weaker defender is worth under 1 point (RATING 2.1), per-pair diminishing returns, daily attack and inbound limits, loot caps from the defender's card, no preview. Anti-grief: Block and Report (section 7), `Rest`, no tribute and no capture from humans (nothing is deleted, nobody dies, buildings never go below 20%), at most 5 raid pushes per defender per day (the 6th is mail only), per-play-id and per-network-hash rate limits on `POST /sieges`, a kill switch (section 8.1) that voids every pending siege with NO rating, gold or party change.

### 2.6 Notification channels (what the owner must set up; nothing was created or requested here)

| Channel | Mechanism | Free-tier cost | Owner must |
|---|---|---|---|
| iOS | APNs token-based provider auth (ES256 JWT from a .p8 key) sent by the Worker over HTTP/2; the app (`OEWebGame.m` bridge) registers for remote notifications and passes the token to the page | APNs: no per-message fee (not verified against Apple docs here) | In the Apple developer account create an APNs Auth Key (distinct from the ASC Reports key used for analytics), note Key ID and Team ID, add the Push Notifications capability to the App ID |
| Android | FCM HTTP v1 from the Worker (OAuth token signed with a service-account key via WebCrypto); app needs the Firebase messaging client and the Android 13+ notification permission | FCM: free (not verified here) | Firebase project, the Android app registered, a service-account JSON (Worker secret), `google-services.json` in the app; a Firebase SDK is third-party and must be declared in Play Data safety |
| Web | Web Push (VAPID keys, service worker) | free | VAPID key pair (Worker secret); Safari on iPhone delivers web push only for a site added to the Home Screen (not verified): best-effort |
| In-game / mail | `GET /mail` on world open and every few minutes while open | D1 reads | nothing |
| Email | not used | | |

Workers Free gives 10 ms CPU per invocation (3.3): signing an ES256 JWT or an FCM OAuth token must be measured against it; if it does not fit, only the push sender moves to a Durable Object (its default CPU limit is 30 s) or the plan goes Paid. Push is Slice 4 so Slices 1 to 3 do not depend on it.

## 3. Data model, endpoints and the free-tier budget

### 3.1 Identity (separate from telemetry)

The owner removed the opt-in, so the rating upload needs a key. Rules already in force: telemetry (`pe_iid`) is anonymous and must never be joined to identity (TELEMETRY_V2, RATING 4.3). So:

- **Play id** (`pe_play_id`): a second random id made at first multiplayer use, plus a server-issued 256-bit bearer token (stored hashed in D1). Held in `localStorage` (and mirrored in the roam sidecar `mp`). It is unrelated to `pe_iid`. Registration is rate-limited by the network-hash `RL` binding already in `referral-worker/wrangler.toml`.
- **Email-code account** (optional, lazy): needed only for friends, clans, "save my rating across reinstalls/devices" and notification recovery. Reuses `referral-worker/src/auth.js` and `mail.js`. Reinstall without an account = a new play id = a fresh rating (a conscious, documented trade-off, not a bug).
- Native apps stay account-free (owner); the browser keeps its existing sign-in gate (`signin.js`).

### 3.2 D1 budget (verified, with one limit I could not settle)

Cloudflare docs fetched 2026-11-22:
- D1 Free plan: 5 million rows read per day, **100,000 rows written per day**, 5 GB storage; paid plan 25 billion read and 50 million written per month included, then 0.001 USD per million read and 1.00 USD per million written; "indexes will add an additional written row when writes include the indexed column": https://developers.cloudflare.com/d1/platform/pricing/
- D1 limits: 10 databases per account on Free, 500 MB per database on Free, 50 queries per Worker invocation on Free (a `db.batch()` counts as one query), 100 bound parameters per query, 2 MB row: https://developers.cloudflare.com/d1/platform/limits/
- **Per database or per account?** The two pages above do not say. A web search of Cloudflare's own pages (results: the D1 pricing page and a changelog entry on free tier enforcement, https://developers.cloudflare.com/changelog/post/2026-09-01-d1-free-tier-limit-enforcement/) indicates the limit is **enforced across the account** while usage is reported per database. I could not open that changelog entry's full text; treat as "probably account-wide" and measure. This contradicts RATING 4.2's suggestion that a second D1 database buys rows. **Consequence: telemetry, referral/accounts and multiplayer share ONE 100k/day write budget, and so do staging tests that run against a remote D1.** The 2026-11-22 incident (test traffic hit the limit; `docs/STATS_2026-11-22.md`) is exactly this. Rule: all multiplayer tests run on local SQLite (`wrangler dev --local`, Miniflare), never against the production account.

Row budget per ACTIVE player-day (assumptions marked; verify `meta.rows_written` after the first deploy):

| Write | Rows | Frequency | Rows/day |
|---|---|---|---|
| village card upload (PK table, no secondary index), skipped when unchanged | 1 | up to 4 | 4 |
| rating batch (PvE digest + seed): upsert `player_rating` (PK) + board index | 2 | 1 (on session end) | 2 |
| a raid (attacker and defender share it): `siege` (+1 index) + `rated_match` + 2 `player_rating` upserts (+2 index) + 2 mail + village shield bump + notified flag | about 10 | 0.5 | 5 |
| `siege` row + `notified` flag update are inside the raid batch rows above | | | |
| push token, profile changes | 1 | 0.1 | 0.1 |
| **Total** | | | **about 11 to 15** |

Telemetry V2 at 1,000 daily players is about 41k rows/day (TELEMETRY_V2 table), leaving about 59k for everything else. At 12 rows per player-day that is about **4,900 daily multiplayer players before the free plan is full**, minus accounts and referral writes: plan for about 2,500. Real traffic today is about 45 new iOS players a day (`STATS_2026-11-22.md`), so free tier is fine for the first slice; the first lever is `telemetry_sample`/`telemetry_legacy_pct` (already remote-tunable), the second is Workers Paid (5 USD/month, D1 then 50M rows/month included). Spending the 5 USD needs the owner's OK (budget rule).

Reads: 5M/day; a ghost list is one query of about 20 rows, cached 60 s in the Worker; negligible.

### 3.3 KV, R2, Durable Objects, Workers (verified)

- **Workers Free** (https://developers.cloudflare.com/workers/platform/limits/): 100,000 requests/day, 10 ms CPU per invocation (HTTP and Cron), 50 subrequests, 5 cron triggers per account (the stats Worker uses one, the play Worker one per minute-cron). A cron every minute is 1,440 invocations/day.
- **KV, Free** (https://developers.cloudflare.com/kv/platform/pricing/): 100,000 reads/day, **1,000 writes/day**, 1,000 deletes/day, 1 GB. Too few writes for anything per-player; usable only for slow config/cache reads. Not used.
- **R2, Free** (https://developers.cloudflare.com/r2/pricing/): 10 GB-month, 1 million Class A and 10 million Class B ops per month, free egress. Only for big blobs (ruleset files, later replays); cards are small enough for D1 rows (2 MB row limit, cards are 10 to 30 KB raw, CLANS 6.4).
- **Durable Objects, Free** (https://developers.cloudflare.com/durable-objects/platform/pricing/ and `/limits/`): SQLite-backed only, 100,000 requests/day, 13,000 GB-s/day, its own 100,000 SQLite rows written/day (a separate quota from D1), incoming WebSocket messages billed 20:1, hibernating objects not billed duration (https://developers.cloudflare.com/durable-objects/best-practices/websockets/). **Not used in the async plan.** They matter only for the far-future live phase (section 4) and for Option B sockets if polling proves too slow.

### 3.4 Tables (D1, `medieval-ages-play`; only what is new; accounts/sessions already exist in `referral-worker/migrations/0002_accounts.sql`)

```sql
CREATE TABLE play_ids   (pid TEXT PRIMARY KEY, token_hash TEXT NOT NULL, account_id TEXT, civ TEXT, name_a INT, name_b INT, num INT,
                         banner INT, created_at INT, last_seen INT, rest_until INT DEFAULT 0, deleted_at INT);
CREATE TABLE villages   (pid TEXT PRIMARY KEY, v INT NOT NULL DEFAULT 0, ruleset TEXT, card_json TEXT, power REAL, gold INT, updated_at INT,
                         shield_until INT DEFAULT 0, bot INT DEFAULT 0);
CREATE TABLE player_rating (pid TEXT, track INT, season INT, r REAL, rd REAL, vol REAL, games INT, pvp_games INT, pve_credit REAL DEFAULT 0,
                         last_game INT, seed_src INT, flags INT DEFAULT 0, PRIMARY KEY (pid, track, season)) WITHOUT ROWID;
CREATE TABLE siege      (id TEXT PRIMARY KEY, attacker TEXT, defender TEXT, card_v INT, party_json TEXT, ruleset TEXT, result_json TEXT,
                         state INT, declared_at INT, reveal_at INT, notified INT DEFAULT 0, idem TEXT);
CREATE INDEX siege_due ON siege (notified, reveal_at);
CREATE TABLE rated_match (id TEXT PRIMARY KEY, track INT, season INT, a TEXT, b TEXT, result INT, s_a REAL, ruleset TEXT, weight REAL,
                         r_a REAL, rd_a REAL, r_b REAL, rd_b REAL, d_a REAL, d_b REAL, created_at INT, flags INT DEFAULT 0);
CREATE TABLE pve_batch  (pid TEXT, seq INT, events INT, applied_delta REAL, created_at INT, PRIMARY KEY (pid, seq)) WITHOUT ROWID;   -- idempotency
CREATE TABLE mail       (id TEXT PRIMARY KEY, pid TEXT, kind INT, body_json TEXT, created_at INT, read_at INT);
CREATE TABLE reports    (id TEXT PRIMARY KEY, reporter TEXT, target TEXT, reason INT, status INT, created_at INT);
CREATE TABLE blocks     (a TEXT, b TEXT, PRIMARY KEY (a, b)) WITHOUT ROWID;
CREATE TABLE push_tokens(pid TEXT, platform INT, token TEXT, enabled INT, PRIMARY KEY (pid, platform)) WITHOUT ROWID;
```

Rating history is the `rated_match` rows (before and delta for both sides), not a per-update table (RATING 4.1). The leaderboard is a cached JSON (60 s in the Worker) built from `player_rating` ordered by `r - 2 rd` with `pvp_games >= 5`.

### 3.5 Endpoints (sketch; all under `medieval-ages-play`, bearer token, JSON)

| Area | Calls |
|---|---|
| Identity | `POST /play/register`, `PUT /play/profile` (name picks, banner, civ), `DELETE /play` (delete all online data), optional `/auth/*` and `/me` from the existing account code |
| Rating | `POST /rating/pve` (batch of local events, idempotent by `seq`), `GET /rating/me`, `GET /leaderboard` |
| Village | `PUT /village` (card upload, at most 1 per 5 min, skipped if unchanged), `GET /world/ghosts` (my ghost list with sites, strength pips, shield state), `GET /villages/:pid` (card for the visit view) |
| Raid | `POST /sieges` (target + party + idempotency key), `GET /sieges` (mine, inbound and outbound), `POST /sieges/:id/cancel` (only before ARRIVED) |
| Mail | `GET /mail`, `POST /mail/:id/read` |
| Safety | `POST /reports`, `PUT /blocks/:pid`, `POST /rest` |
| Push | `PUT /push` (Slice 4) |
| Ops | `GET /v1/config` stays on the stats Worker; the play Worker reads the same flags from its own `config` table (kill switch) |

### 3.6 Owner must do (nothing of this was done here)

1. First deploy of `medieval-ages-play`: `wrangler d1 create`, put the real ids in `wrangler.toml`, run migrations, set secrets (`ADMIN_KEY`, `NET_PEPPER`; account `iamrapidrocket`).
2. Apple: APNs Auth Key and capability; update App Store Connect privacy answers (section 8) before the build.
3. Google: Firebase project and service account; update Play Data safety; Play notification permission wording.
4. Confirm or change the accounts policy (open question 2).

## 4. Far future (optional): live play, the deterministic engine, the join window

Status: demoted by the owner ("if it's super laggy it might not be worth it"). This happens only if the async version succeeds (players, retention) AND revenue pays for servers. It is kept short on purpose; the earlier full evaluation is summarised, not designed.

**What it would take (estimates, agent-hours):**
- Make the JS sim headless and deterministic and carve a **battle core** out of `index.html` (`update(dt)` mixes simulation with presentation: dust particles via `w2s`, camera, shake): 60-100.
- A server-authoritative battle room (one Durable Object per battle; server runs the sim at 20 Hz, sends 10 Hz snapshots, clients interpolate): 90-150. Total 150-250, plus the siege state machine with a 60 s join window and a fast battle-only entry route: about 260-410 h all in. These numbers are estimates from a code scan, not a measurement.
- A C or Rust (wasm) rewrite of the battle core instead of JS: 250-450 h (Rust preferred; the owner's other projects use it) and a permanent parity burden against the JS game. Not before measuring a real need. Rewriting the whole sim in C is 800-1,400 h and unrealistic.

**Size of the code today (HEAD, counts of text, not a profile):** `index.html` 7,675 lines (671 KB) plus 54 JS files, 17,307 lines; about 1,500 to 2,200 lines of simulation core and about 1,900 lines of rendering inside `index.html`; the roam layer (`window.js`, `roam.js`, `realm.js`, `raid.js`, `roamenc.js`, `home.js`, `encounters.js`, `enemyage.js`) is about 4,800 lines. Determinism hazards counted: `Math.random` 39 in `index.html` and 54 elsewhere, `Date.now` 4 and 36, `performance.now` 51 and 26, `Math.hypot` 55 and 163, `Math.sin` 68 and 95, `Math.cos` 33 and 58. The step is 15 ms with bounded catch-up (`docs/ARCHITECTURE.md`): fixed but wall-clock driven and not replayable.

**Honest lag, jitter and cost risks:**
- Phones: mobile round trips of 80 to 300 ms with jitter and radio wake-ups; an RTS order UI tolerates 100 to 250 ms with interpolation, but spikes of seconds on weak connections are normal. If the game feels laggy the owner's judgement is that it is not worth it, and I agree this is the right test: prototype one battle on a real phone on cellular before building more.
- Lockstep (every device simulates) needs bit-exact results between JSC (iPhone) and V8 (Android); the ECMAScript spec lets engines approximate `Math.sin/cos/hypot/pow` (from the spec, not tested here), so lockstep means replacing all of them in sim paths. Server-authoritative snapshots avoid cross-device determinism but cost server duration.
- The join window: push latency plus app cold start must fit in 60 s; join rates are likely low (single digit percent, a guess), so the auto-resolve path is what most players would see anyway: which is exactly the async game.
- Cost on Cloudflare Free (verified, section 3.3): 13,000 GB-s/day of Durable Object duration at 128 MB is about 578 three-minute battles a day; outgoing WebSocket billing is not stated on the pages I read; free plan allows SQLite-backed objects only. A Spark/box is for tests, not production. Beyond that is Workers Paid (5 USD/month, owner OK).

**Stepping stones the async plan already provides:** the pure resolver (the same one a 60 s auto-defence would use), the card format, rating, shields, mail and push. Nothing in Slices 1 to 4 is thrown away if live play ever comes.

## 5. How local play affects the rating (owner: yes, by default, no opt-in)

### 5.1 The model

- Local rating (`pe_mmr_local`, mirror `mm` in the roam sidecar) stays as it is: it is the source for single-player difficulty (offline, deterministic, unchanged). It is a Glicko-2 triple (r, RD, vol) plus an event count `n` and an epoch `ep`.
- The **server rating** is a separate number per play id, one-way fed by the local rating; the server never writes back into the local one. Online the UI shows the server value, offline the local one. They diverge on purpose.
- **Seed (once per play id).** `PE_RATING.seed(localScore)` takes a score in -1..1 but `mmr_local` is now an r. Mapping: `score = clamp((r_local - 1000) / 200, -1, 1)`, so the seed r equals `clamp(r_local, 800, 1200)` with RD 250 (RATING 3.4: bounded +-200, large RD so real games overrule it in about 5 to 8 matches). No seed unless the local rating is confident (`n >= 8` events and `RD <= 180`, the existing `PE_RATING_LOCAL.confident()`); otherwise 1000 / RD 350.
- **Ongoing feed (PvE credit).** The client batches the local rated events since the last upload and sends them at session end (`POST /rating/pve`, one request, idempotent by `seq`). One event is `{k: raid|camp|town|lost, t: tier, a: enemy age, lv: level, mu: multiplier, s: score, id: opaque id hash, gt: game-clock seconds}`.

| Event (existing hooks) | Score s (already computed by the client) | Server opponent | Weight on the server rating |
|---|---|---|---|
| Raid on your village survived (`raid.js` finish) | defender score 1 repelled, 0.5-0.3m partial, 0 breached | `PE_RATING.oppRating({tier, age, level, mul, kind:'raid'})` recomputed from the inputs, RD 80 | 0.35 |
| Camp cleared / town captured (`roamenc.js`, `realm.js`) | 0.7 + 0.3m | same, kind camp/town | 0.35 |
| Camp/town fight lost (`ratinglocal.js tick`) | 0.3m | same | 0.35 |
| PvP raid (Slice 2): server-resolved | from `PE_RATING.raidScore/defenceScore`, computed ON THE SERVER | the other player's rating and RD | 1.0 (the only fully trusted input) |

- Server applies `PE_RATING.step(player, [{r, rd, s, w}])` (the same file `rating.js`, shared with the Worker as RATING Phase 0 status describes: a one-line ES module re-export).
- Per-opponent diminishing returns reuse the 1, 1/2, 1/4, 0 rule keyed on (pid, `id`) over 7 days on the server too.

### 5.2 Anti-cheat: the client is trusted for single-player, so bound it

| Bound | Rule |
|---|---|
| Schema sanity | tier 1-4, age 2-4, level in {easy, medium, hard}, mu 0.5-1.5, s in the legal set for the kind, `gt` monotone across batches; whole event dropped otherwise |
| Rate | at most 1 camp or town event per 90 game seconds and at most 60 events per batch (a physical limit from walking and fighting times; tune from real data) |
| Daily PvE movement | the PvE inputs move the server rating by at most +60 and -60 per UTC day |
| PvE ceiling | PvE inputs can never raise `r` above 1300 (PvP results can); this bounds a forger with no PvP games to the top of Knight I |
| PvE RD floor | PvE inputs never push RD below 150, so an account with no PvP results never leaves "provisional" (RD > 110) and never appears on a board |
| Seed bound | +-200 at RD 250 as above |
| Recompute | opponent strength is recomputed server-side from the inputs, not accepted; PvP is 100% server-computed |
| Flags, not bans | win rate far above the Glicko expectation over 30 events, impossible `gt` sequences, dev-switch sessions (the client already latches `?cheat`, `?spawn*`, `#sandbox` as unrated and sends nothing for them): set a flag bit, PvE weight becomes 0 for that account until reviewed; never an automatic ban |
| Idempotency | a batch repeated or reordered changes nothing (`pve_batch (pid, seq)`) |
| Test traffic | the client sends nothing under `PE_NOTEL()` (webdriver, `?notel`, localhost, `file://` outside the apps); the Worker cannot tell test clients apart (no viewport is sent), so the rule is client-side guard plus tests on local SQLite only |

Worst case honestly: a forger can reach 1300 shown rating and seed a village card with fake soldiers. The strength band (0.5x-2.0x of `D`, hard) and the gold caps mean they can annoy, not ruin, anyone; the card caps (soldiers vs population cap, gold jump bounded by offline earning caps, CLANS 6.5) apply on upload.

### 5.3 Tracks

Slice 3 keeps ONE track "World" (renown) fed by PvE credit and PvP; Attack/Defence/Duel split of RATING 2 comes in Phase 2 when there are enough PvP games to tell them apart. Leaderboard rank key stays `r - 2 RD`, requires `pvp_games >= 5` and is friends/region first (RATING 5).

## 6. Client and save changes; what already exists

### 6.1 Reuse (verified in the code)

| Exists | Where | Use |
|---|---|---|
| Pure `raidResolve(defence, raid, tune)` and defence struct builder | `home.js`, `raid.js` `X.defence` (tc, walls, gates, stakes, towers, castles, garrison, soldiers, gold, buildings) | the village card IS this struct plus layout; server auto-resolve |
| Glicko-2, scores, seed, divisions, opponent table | `rating.js` | shared with the Worker |
| Local event hooks | `raid.js`, `roamenc.js`, `realm.js`, `ratinglocal.js` | the PvE batch source |
| Deterministic place generation from seed 1415 | `encounters.js`, `window.js` hash helpers, `realm.js` sites | ghost placement hash; offline world unchanged |
| Sidecar storage with epochs | `roam.js` `pe_roam_v1` keys (`rd`, `rl`, `mm`, `dip`, `enc`...) | new `mp` key |
| 56 x 56 village instance generator | `village.js` (seeded `Math.random` swap, id-seeded) | visit view and the battle map from a card |
| Remote flags with cache and kill semantics | `remoteconfig.js`, `telemetry-worker/src/config.js` | `mp_*` flags |
| Per-install notel guard | `notel.js` | gates all new network calls |

### 6.2 What must change

| Change | Detail |
|---|---|
| `PE_MP` client module (new `mp.js`, one script tag) | play id, token, upload queue, ghost cache, mail, flags, a 2 s timeout on everything, `PE_MP.on()` false when the flag is off, `PE_NOTEL` active, offline, or the server errors |
| Ghosts in the roam world | a `PE_GHOST` module beside `realm.js`: records `{pid, site cell, civ, banner, card}` placed by `hash(1415, my pid, their pid)` on free land cells (CLANS 3.1), woken by the same chunk-wake hook `window.js spawnRes` already calls for camps and towns (`PE_REALM.wake`); drawn as scenery with the banner; NO entities: a ghost is not fought in your world, the siege runs on the server. Targets list row, big map marker, tap card (Visit / Siege / Report / Block) |
| Dormancy/window | ghosts are records, not units: they are inert while their chunk sleeps; an army marching to a ghost uses `PE_HOME.sendTo` and the existing away-party mechanism; the party that is committed leaves the window as today and is reported back (survivors/loss) by the result mail; nothing new enters `exportDormant` |
| Save | roam sidecar gets `mp: {v, pid, seq, pend: [siege ids], cur: mail cursor, ghosts: cache, lastCard}`; an old save has none (clean state, like `rd`/`rl`); `pe_play_id` in localStorage; applying a result (gold lost, buildings damaged, party loss) happens at next load/sync BEFORE the next upload (CLANS 6.7) |
| Village card export | `PE_RAID.defence()` plus layout x/y; the tick that uploads it is idle-time and delta-skipped |
| Mail and result card | reuse the raid report card UI (`raid.js` card), one card per settled siege; neutral gold/slate chips, no red (RATING 5) |
| Offline | with the flag off, offline, or server down the world is exactly today's: acceptance test "world state hash after N game minutes identical with `mp_world` off vs on-but-unreachable" |
| Names and avatars | picked from lists, banners from the existing heralds (CLANS 1.1), no free text |

### 6.3 Option B (shared presence) needs, in addition (after Slice 4)

See 9.5: presence records (position, civ, army size band) uploaded at most every 10 minutes, read by polling with a 60 s cache, drawn as map markers only (never as entities in your window, so dormancy and determinism stay local). No sockets are planned.

## 7. Abuse, moderation, names, reports

| Topic | Position |
|---|---|
| Names/clan text | picked from localised lists (`<Given> <Epithet>` + number); no free text anywhere in this plan (no chat; presets only), so no profanity filter is needed in v1 |
| Report / Block | on every ghost, mail and siege card; `POST /reports`, `PUT /blocks`; blocked players cannot siege you and do not appear in your ghost list; reports go to a review table, a 24 h review promise (App Store 1.2 expects a way to report objectionable content and to block abusive users; confirm wording at submission) |
| Moderation actions | admin endpoints on the play Worker (existing `ADMIN_KEY` pattern): hide a name, void a match, reset a rating, set a flag; rating flags set weight 0, never auto-ban |
| Griefing | shields, caps, band, Rest, one siege at a time (2.3, 2.4) |
| Bots/alts | free play ids are cheap: per-network-hash registration limit, new-player protection (72 h), per-pair diminishing rating and a daily gold cap, shared-network heuristics flag only; bot "veteran" ghosts are labelled honestly |
| Data deletion | `DELETE /play` removes `play_ids`, `villages`, `player_rating`, `push_tokens`, mail; `rated_match` rows keep numbers with names replaced by "a former player"; accounts delete via existing `DELETE /me` |
| Age | 13+ for accounts/online features (CLANS answer 5; counsel review before launch); the 13+ line is in the policy patch below |
| Copy rules | no mention of AI in public text, "mobile game", Spanish first, Colombian voice (owner rules) |

## 8. Rollout, flags, store and privacy changes

### 8.1 Flags and kill switches

Add to BOTH `telemetry-worker/src/config.js` and `ios/WebGame/remoteconfig.js` `DEFAULTS` (they must stay equal; `tests/test_remote_config.py`), all default OFF except where noted:

| Flag | Default | Meaning |
|---|---|---|
| `rating_local` | true (exists) | local rating, difficulty |
| `rating_enabled` | false | upload the seed and PvE batches, show the server rating |
| `mp_world` | false | ghosts, raids, mail, village card upload |
| `mp_push` | false | push registration and prompts (Slice 4) |

Kill switch semantics: flag false on the client = no calls, the world is the offline world. The play Worker has its own `config` table (the same keys): `mp_world` false = new sieges rejected, active sieges VOID with no rating, gold or party change; `rating_enabled` false = uploads ignored. The phone picks a flag up within 6 hours of launch (existing cache TTL), so the Worker-side switch is the immediate one.

### 8.2 Order of rollout

1. Local SQLite tests, then a private staging Worker on a separate Cloudflare account or `--local` only (the D1 limit is account-wide, 3.2).
2. Internal build with `mp_world` forced on by a debug switch; TestFlight and Play internal testing with the owner and a few testers; flags on for them via a remote allow-list key.
3. Staged public: `rating_enabled` first (feed + seed, no social), then `mp_world`, then `mp_push` (Slice 4). Live play has no flag: it is not planned.
4. The privacy page, `PrivacyInfo.xcprivacy`, App Store Connect and Play forms must be live BEFORE the build that turns anything on reaches review (PRIVACY_UPDATES_NEEDED 9 rule).

### 8.3 Privacy and store-form deltas: exactly what changes (owner chose no opt-in, so it is declared as collected by default; this is still a legal and store requirement)

**What starts being collected (when `rating_enabled`/`mp_world` are on):** a random play id and token; the rating and PvE batches; the village card (buildings, soldiers, gold, layout); village/army position on the shared map; siege and raid results; a picked display name and banner; optionally an email (only if the player signs in); optionally a push token.

**Apple, `ios/PrivacyInfo.xcprivacy` and App Store Connect** (category names confirmed against https://developer.apple.com/app-store/app-privacy-details/ on 2026-11-22):

| Data type (Apple's list) | Collected | Linked to the user | Tracking | Purpose | Note |
|---|---|---|---|---|---|
| Identifiers > User ID | NEW: the play id | **Yes** | No | App Functionality | linked by definition |
| User Content > Gameplay Content | NEW: village card, rating, siege results | **Yes** | No | App Functionality | Apple: "saved games, multiplayer matching or gameplay logic ... Declare Gameplay Content" |
| Usage Data > Product Interaction | existing (anonymous, Analytics) | existing: No | No | Analytics | stays; the NEW gameplay data is under Gameplay Content/User ID, keep the telemetry id and play id never joined |
| Identifiers > Device ID | only if a push token is stored (Slice 4) | Yes | No | App Functionality | Apple's page does not mention push tokens; declare conservatively (verify with Apple) |
| Contact Info > Email Address | only if the optional account exists in the native app | Yes | No | App Functionality / Account | account-free apps: not collected |
| Diagnostics > Performance Data | from the pending telemetry V2 patch | No | No | Analytics | separate change |

`NSPrivacyTracking` stays false, `NSPrivacyTrackingDomains` empty. In the manifest add `NSPrivacyCollectedDataTypeUserID` and `NSPrivacyCollectedDataTypeGameplayContent` with `Linked` true and purpose `NSPrivacyCollectedDataTypePurposeAppFunctionality` (key names from Apple's manifest schema; confirm with Xcode's privacy report on the archive; not verified here). Age rating: re-answer for user interaction / multiplayer; expect a higher tier than today (check at submission).

**Google Play Data safety** (categories confirmed against https://support.google.com/googleplay/android-developer/answer/10787469 on 2026-11-22; the page uses "App interactions", not "In-app actions"):

| Section | Answer |
|---|---|
| Personal info > User IDs | NEW: collected; linked to a play id; purpose App functionality (and Fraud prevention, security, and compliance for the rate limits); **required, not optional**, because there is no opt-out: Google allows "optional" only if all users can choose |
| App activity > Other actions / App interactions | NEW: siege, raid and rating events; App functionality; required |
| App activity > Other user-generated content | NEW if the village card is judged user content: village layout and picked name; required |
| Device or other IDs | push token when `mp_push` is on; App functionality; optional (the user can refuse the notification permission) |
| Personal info > Email address | only if accounts exist in the Play app (they are browser-only today) |
| Data shared | No (Cloudflare as a service provider; APNs/FCM are the push channel: if Firebase's SDK is added, declare the SDK's own collection) |
| Data deletion | Yes: in-app "Delete my online data" plus the email path; web deletion URL needed for Play if accounts exist |
| Data encrypted in transit | Yes |

**Privacy page patch:** `docs/patches/mp_world_privacy.patch` (this change set). It **applies on top of `docs/patches/privacy_telemetry_v2.patch`** (it edits text that patch introduces; `git apply --check` passes with v2 applied first and fails on the bare HEAD file, as designed). It: changes the "no accounts" sentence to say the apps need no account but the open world and rating send gameplay information tied to a random play code; adds the section "Open world, rating and online play" (what is sent, that fights against the computer feed the rating, what other players can see, the 12-month retention, deletion, offline behaviour); adds the 13+ sentence to Children; leaves the date as `[RELEASE DATE]` to be set on release. The in-app "Delete my online data" button must exist before the build ships.

## 9. Slices with acceptance tests

Tests run without the production account: local SQLite (`wrangler dev --local`, Miniflare), never remote D1 (the limit is account-wide, 3.2).

### 9.1 Slice 1: account + village snapshot upload (22-32 h)

Scope: first deploy of the play Worker (staging local first), `POST /play/register`, play id and token, optional account link via the existing code, `PUT /village` with the card export (`PE_RAID.defence()` + layout) and its sanity bounds, `PE_MP` client module with 2 s timeouts, flags (`rating_enabled`, `mp_world`) in both config files, the notel gate, `DELETE /play` and the in-app "Delete my online data", the privacy patch and store-form change set, kill switch.
Acceptance:
1. Flag off, or on with the server unreachable, gives an identical world: the world-state hash after a scripted 20 game minutes equals a build without `mp.js`; the only new storage is an empty `mp`.
2. Card bounds: a card over the population cap, a gold jump beyond offline-earning caps, an unknown ruleset, or a second upload inside 5 minutes is rejected.
3. Test traffic never reaches production: with `navigator.webdriver`, `?notel`, localhost and `file://`, `PE_MP` makes zero fetches.
4. Delete removes `play_ids`, `villages`, `player_rating`, `push_tokens`, mail; `rated_match` rows keep numbers with names replaced.
5. Release-script gate: `privacy.html` contains the new section and the manifest lists User ID and Gameplay Content, else `mp_world`/`rating_enabled` defaults must be false.
6. Rows written per upload day asserted with `meta.rows_written` (at most 4 for card uploads).

### 9.2 Slice 2: raid another player's snapshot, server-resolved (40-60 h)

Scope: extract `raid_core` (pure resolver, parity vectors), `GET /world/ghosts` with deterministic placement on free cells (hash of seed 1415, my pid, their pid), the `PE_GHOST` client module (records woken by the existing chunk-wake hook, drawn as scenery with banner, Targets row, big-map marker, tap card with Visit/Raid/Report/Block), the party commit UI on the Attack sheet (`attack.js` pattern), `POST /sieges` with the batch of 2.2, cosmetic march, result card (reuse the raid report card), labelled bot "veteran" ghosts built from stored real cards and from tier tables so one tester always has a target.
Acceptance:
1. **Resolver parity:** the Worker's `raid_core` and the client's `PE_HOME.raidResolve` agree on every vector of `tests/unit/raid.test.cjs` plus 1,000 random cards.
2. **Determinism:** the same (card version, party, ruleset, seed) always yields the same result; shuffling list order never changes it; a stored siege row is re-verified by recompute.
3. **Validation:** a party that is not a sub-multiset of the attacker's card, outside the band, stale cards, blocked or shielded targets, and a replayed idempotency key are all rejected or no-ops.
4. **Concurrency:** two simultaneous raids on one village: exactly one result, the other gets "shielded", no double settle (run 100 interleavings against local SQLite).
5. **Shields and limits:** every row of the 2.3 table has a test (9th declare rejected, 4th inbound rejected, pair cooldown, new-player protection, Rest, caps).
6. **Placement:** deterministic for the same pair, never inside `realmMinKm`, never on water or an AI settlement, works for all four civs including coastal homes.
7. **Offline:** with a stale ghost cache the world shows "last seen", no call queue grows without bound, raids are disabled with a calm message.
8. Nothing is deleted: buildings never below 20% hp, no unit dies on the defender side, gold never negative.

### 9.3 Slice 3: rating + shield + result mail + leaderboard (28-42 h)

Scope: `rating.js` shared with the Worker (one-line ES re-export), seed and PvE batch endpoint (section 5), PvP updates inside the raid batch, divisions and the "Worthy foe / Easy pickings" labels, mail screen, `GET /leaderboard` (cached), Settings "Show my rating".
Acceptance: Glickman vectors agree between Worker and client; the section 5.2 bounds (a forged batch moves the rating at most +60 a day, never above 1300, RD never below 150, replayed batch no change, seed clamps to 800..1200); a 10,000-match simulation keeps ratings stable (RATING phase 1 gate); `meta.rows_written` per scripted active player-day (card x4, batch x1, 0.5 raid) at most 14; leaderboard excludes accounts with fewer than 5 PvP games.

### 9.4 Slice 4: push notifications when raided (18-28 h, owner keys needed)

Scope: native token registration (`OEWebGame.m`, Android), `PUT /push`, the cron dispatcher of 2.2 (APNs ES256, FCM v1, web push), the daily cap of 5, token cleanup on delivery errors, EN/ES copy ("Aldric raided your village: 143 gold lost, shield until 18:20").
Acceptance: token lifecycle; cap; copy contains only the picked display name and numbers; CPU per send measured under the 10 ms Free limit (else moved to a Durable Object or Paid with owner OK); no push when the flag is off; notification permission asked only after the player first sees their own result card (never at launch).

### 9.5 After Slice 4 (optional): Option B shared presence (40-60 h)

Neighbours' villages and last-known army positions as map markers, fed by the uploaded sidecar position and polled every few minutes with a 60 s cache (no sockets), presets only (pings, emotes), region lists of 50 to 100 players. A socket per player is not planned: on Workers Free a ticking shard object does not hibernate, so polling is cheaper until measured otherwise.

## 10. Risks (short)

| Risk | Level | Mitigation |
|---|---|---|
| Too few players: ghosts and raids feel empty | High for a long time | labelled bot veteran ghosts, friends/clan later, auto-everything so nobody waits for a human |
| Card is client-authored (fake soldiers/gold) | Medium | upload bounds, the strength band, loot computed from capped values, flags not bans |
| Forged local data inflates rating | Medium | section 5.2 bounds; rating is status, the band protects strength |
| Defender cannot respond: feels unfair | Medium | shields, caps, `Rest`, calm copy, nothing deleted, the card is only what they last uploaded: show "your village as the raiders saw it" in the result mail |
| Free-tier D1 writes (account-wide) | Medium | per-player row budget (3.2), telemetry sampling is the first lever, local-only tests, Paid 5 USD with owner OK |
| Privacy/store review | Medium | forms and page live before the build; in-app delete; Report/Block |
| Push provider setup (owner side) | Medium | Slices 1 to 3 ship without it |
| Balance patches change rated outcomes | Medium | `ruleset` on every card, match and siege; unknown rulesets refused |
| Scope creep into live play | Medium | section 4 is a gate: only after async success and revenue |

## 11. Open questions for the owner (max 5; each with my recommended default)

| # | Question | Recommended default |
|---|---|---|
| 1 | "Opens with multiplayer": does the World leave the hidden flag (public launch) together with Slice 2, or does it open solo first and multiplayer follow behind `mp_world`? | World goes public WITH Slice 2, `mp_world` off for a week then on; flags make it a no-release switch. |
| 2 | Identity: anonymous play id for the rating (no privacy gate, as you said), with an optional email-code account only to keep a rating across devices, friends and clans; keep Google sign-in in the browser build only? | Yes to both; native apps stay account-free. A reinstall without an account starts a new rating. |
| 3 | May I spend the Workers Paid 5 USD/month once free limits bite (the D1 write limit is account-wide and shared with telemetry)? | Not yet; revisit when daily multiplayer players pass about 2,000 or the first limit error appears. |
| 4 | Plunder only (capped gold + rating) between humans, no tribute or capture? | Yes, plunder only. |
| 5 | Should the defender get a heads-up when a raid starts (informational, in-app only), or only the one push when it lands? | One push when the raid lands; the in-app telegraph flavour only if the defender is already playing. |

## 12. References

Cloudflare (fetched 2026-11-22): https://developers.cloudflare.com/d1/platform/pricing/ ; https://developers.cloudflare.com/d1/platform/limits/ ; https://developers.cloudflare.com/durable-objects/platform/pricing/ ; https://developers.cloudflare.com/durable-objects/platform/limits/ ; https://developers.cloudflare.com/durable-objects/best-practices/websockets/ ; https://developers.cloudflare.com/kv/platform/pricing/ ; https://developers.cloudflare.com/r2/pricing/ ; https://developers.cloudflare.com/workers/platform/limits/ . Seen only as a search result, not opened: https://developers.cloudflare.com/changelog/post/2026-09-01-d1-free-tier-limit-enforcement/ (basis for "limit is enforced across the account": confirm).
Apple (fetched): https://developer.apple.com/app-store/app-privacy-details/ . Google (fetched): https://support.google.com/googleplay/android-developer/answer/10787469 .
Not fetched, stated as unverified in the text: APNs and FCM pricing and setup, Time Sensitive entitlement, Safari web push on iPhone, the ECMAScript statement about `Math` function precision, App Store guideline 1.2 wording.
In-repo: `docs/RATING_SYSTEM.md`, `docs/CLANS_FRIENDS.md`, `docs/RAIDS.md`, `docs/ENEMY_REALMS.md`, `docs/OVERWORLD_DESIGN.md`, `docs/TELEMETRY_V2.md`, `docs/PRIVACY_UPDATES_NEEDED.md`, `docs/WEB_SIGNIN_SETUP.md`, `docs/STATS_2026-11-22.md`, `docs/ARCHITECTURE.md`, `docs/patches/mp_world_privacy.patch`.
