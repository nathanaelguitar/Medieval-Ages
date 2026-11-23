# Clans and friends: scoping and design (roam world)

Status: SCOPING ONLY, written 2026-11-21. No game code, no backend deployed, nothing outward-facing. Lowest priority relative to the single-player open world.
Owner request (2026-11-21): "let's add the Join a Clan feature / invite your friends. That can be good for alliances. Even you can invite your friends to fight AGAINST them too, can be fun, so they can spawn nearby."

Read for this document: `docs/OVERWORLD_DESIGN.md` (Trade, Diplomacy, Pacing, Reference points, Raiding and defence), `docs/DIPLOMACY.md`, `docs/RAIDS.md`, `docs/ENEMY_REALMS.md`, `docs/SHIPS.md`,
`docs/STORE_ASSET_DELIVERY.md`, `docs/ARCHITECTURE.md`, `docs/OPEN_WORLD_DATA.md`, `ios/WebGame/{save,home,raid,diplomacy}.js` headers, `ios/WebGame/privacy.html`, `telemetry-worker/`.
Not read and not assumed: the CanopyChat repo. Where it could be reused is marked "reuse candidate" and must be checked by the owner of that repo.

## 0. Recommendation in ten lines

1. **Async first.** Every player keeps their own deterministic world (same baked seed 1415). A friend appears as a **ghost village**: a server-held snapshot placed on a free land cell in YOUR world. No shared live world until Phase E.
2. **Placement is per viewer, not a relocation.** Nobody's real home moves. The server (or a pure hash) picks where a friend's ghost shows up in your world: clan mates 5 to 18 cells (20 to 72 km) from your home, rivals 15 to 25 cells (60 to 100 km). This answers "spawn nearby" with no world-sync problem.
3. **No free text anywhere in v1.** Names, clan names and messages are picked from word lists and preset codes. That removes nearly all moderation work and the profanity filter; App Store 1.2 still gets a Report and a Block button.
4. **Invites are links plus an 8-character code.** Universal link / app link to a Cloudflare Pages page, code fallback typed in the game (no clipboard sniffing).
5. **Clan = auto mutual Ally.** It feeds the existing stance code (`PE_DIPLO`) through a new player key `p:<id>`; shared sight and a trade bonus are the perks. Cap 30 members, leader / officer / member.
6. **Fighting friends is opt-in by mutual challenge**, or a no-loot "friendly rematch" with any friend. Loot caps, shield after a raid, band, cooldown, new-player protection; buildings are damaged, never deleted, nothing is captured, no tribute from humans.
7. **Server verifies by re-running `PE_HOME.raidResolve`** (pure, deterministic) on the stored defence snapshot and the attacker's committed party. Visual "replay" is theatre generated from the result.
8. **Backend: one new Cloudflare Worker + D1 + R2** (Durable Objects only for Phase E). About 5 USD/month at 1,000 accounts and about 10 to 20 USD/month at 100,000 (section 6.6), plus email and push, which cost almost nothing at that size.
9. **Offline is untouched**: single player works with no account; multiplayer is an optional layer that disappears gracefully.
10. **Order: A accounts+friends+links, B clans+ghosts+alliances, C async raids, D rival placement+challenge, E live play (note only).** About 150 to 190 agent-hours for A to D; ship A+B as a no-combat "alliance" release first (simplest review and rating).

## 1. Clans

### 1.1 Rules

| Item | Recommendation | Why / trade-off |
|---|---|---|
| Create / join / leave | Create needs an account and a finished tutorial. Join by link or code. Leave any time; leaving ends the mutual Ally ticks at once (matches Diplomacy: "breaking an alliance takes effect at once and tells the other side"). | One clan per player. Switching is allowed with a 24 h wall-clock cooldown to stop raid-hop abuse. |
| Size cap | **30** (tunable `clanMax`) | Section 3.3: about 40 ghost sites fit in an 18-cell radius, so 30 is placeable. Fewer than 20 would feel small; AoE-style alliances are small anyway. |
| Roles | Leader (1), officers (up to 3), members. Leader: rename banner, promote, kick, delete. Officer: create invite codes, kick members. Member: leave, ping. | Minimal; no custom permissions screen. |
| Leader leaves or is inactive 30 days | Oldest officer, else longest member, becomes leader; server does it. | No orphan clans. |
| Name | **Picked, not typed**: `<Adjective> <Noun>` from a localised list (e.g. "Iron Wolves", "Lobos de Hierro"), about 60 x 60 combinations = 3,600, plus a 3-digit number if taken. Tag = 3 letters derived from the picks. | No profanity surface. Cost: less personal; revisit with a typed name + filter only if the owner wants it. |
| Banner / coat of arms | Picker over the six existing heralds in `ios/WebGame/img/` (`herald_scotland`, `herald_france`, `herald_france_lis`, `herald_spain`, `herald_lion`, `herald_england`) x 12 field colours x 4 field patterns (plain, halved, striped, chevron) = 288 banners, drawn as a CSS/canvas tint behind the PNG. No new art needed for v1; more charges are a later art task. | Stored as three small ints in `clans`. |
| Join modes | Invite only (default). "Open to friends of members" is a later toggle. No public clan search or browser in v1. | A public list needs moderation and discovery; friends-only keeps it a friends feature. |

### 1.2 Joining and inviting

| Path | Flow |
|---|---|
| Link | `https://medieval-ages.pages.dev/join/K7M2-9QXA` (host is the current site; a custom domain is better for the long term). Installed app: universal link (iOS, `apple-app-site-association` at `/.well-known/`) and app link (Android, `assetlinks.json` + verified intent filter) open the game and pass the code. Not installed: the page shows the clan banner and name, the 8-character code, and store buttons. The web build also reads `?join=`. |
| Code | 8 characters, Crockford base32 without ambiguous letters (I, L, O, U), 40 bits, formatted `XXXX-XXXX`, typed in "Join with a code". Valid 7 days, up to 10 uses (leader/officer can make a one-use code), revocable, per-IP and per-account attempt limits. |
| Share | Native share sheet (iOS `UIActivityViewController`, Android `ACTION_SEND`) through the existing WKWebView bridge, plus "Copy link". The game never auto-reads the clipboard (iOS shows a paste prompt and it looks like spying). |
| Friends list | "Add friend" by friend code (`ME-7QK2-M9`, 8 chars, shown in the Friends sheet) or by link. A friend request must be accepted. Then "Invite to clan" is one tap. |
| Install gap | There is no reliable deferred deep link on iOS: if the invitee installs from the page, they open the game and type or paste the code from the page (the page makes it large and copyable). Android Play install referrer can pass the code automatically (later). |

### 1.3 Perks that fit the game

| Perk | Mechanic | Cost to build |
|---|---|---|
| Alliance | Clan mates are **mutually Ally automatically**, shown with the existing "mutual" tick. `PE_DIPLO.canTrade` is true, `atWar` is false. | Small: stance key `p:<id>` beside region ids; `FRIENDLY` table stays for AI realms. |
| Shared sight (v1) | Same as today's Ally behaviour: a disc of fog (`REVEAL_R` 10 cells) around each clan ghost village. | Free once ghosts exist. |
| Shared sight (later) | Union of the clan's discovered fog grids (756 x 687 bits, RLE under about 20 KB each), uploaded on change. Real "clan map". | Medium; optional. |
| Trade bonus | Trade carts / cogs between clan mates' towns pay **+25%** (`clanTradeBonus`), because ghost distances are only 20 to 72 km and pay scales with distance. Pay is computed from the pair's stored distance so both sides agree; per-player daily cap on multiplayer-sourced gold (section 4.4). | Small; reads `canTrade` and the pair distance. |
| Pings | 12 preset pings (Help, Attack here, Gather, Defend, Well fought, Thanks, Good game, ...), shown as a map marker or banner chip on the ghost for 24 h, rate limit 1 per 10 s. Codes are stored, never text, so they localise free. | Small. |
| Co-defend | Phase C+: a clan mate can "Send 10 men" to garrison your ghost, adding `garrison x raidGarrisonV` to your defence value for 1 h (pure addition to the snapshot defence). | Optional. |
| War chest | Later: donate gold, the clan buys banner colours and patterns. Cosmetic only. | Skip v1. |
| Chat | **None.** Pings only. | Zero moderation load. |

## 2. Friends as realms: ghost villages (async first)

### 2.1 Options

| | Synchronous shared world | **Asynchronous ghost realms (recommended)** |
|---|---|---|
| Idea | One world, all players present live. | Each player runs their own deterministic world. A friend's home village is a stored snapshot shown at a site in your world. |
| Fits the engine | Poorly. The world is baked per device, chunks stream per player, the sim is single-player, saves are local. Needs authoritative server sim and sync of units, fog, economy. | Very well. `raidResolve` is pure; the window/chunk engine already wakes "other" places; saves stay local. |
| Server | Durable Objects or a game server per shard, always on. | Workers + D1 + R2, request-driven. |
| Offline | Unplayable. | Playable; ghosts go stale and are marked "last seen". |
| Cost | High, grows with concurrency. | Cents per 1,000 accounts. |
| Cheating | Server authoritative = strong. | Client authoritative for the snapshot; contained by caps and recompute (section 6.5). |

### 2.2 What a ghost village is

- A **record**, not a live village: `{playerId, name, civ, clan, banner, ruleset, defence (the `PE_RAID.defence()` struct), layout (building positions and types for the visit/replay view), soldiers roster, gold bucket, updatedAt}`.
- It occupies one **ghost site** (a free land cell, section 3) in your world, drawn like a settlement with the person icon and clan banner, on the minimap, the big map and in the Targets list.
- Actions on tap: **Ally / Neutral** (stance), **Trade** (pick it as a cart/cog endpoint; counts once the friend has a Market/Port in the snapshot), **Visit** (a read-only 56 x 56 village built from `layout` with the village generator, no fighting, no loot; this is also how "friendly" look-around works), **Raid** (Phase C), **Challenge** (Phase D).
- Never capturable, never tribute-paying, never razed: `docs/ENEMY_REALMS.md` conquest rules do not apply to humans. A human village is "inert scenery that raids resolve against".
- Stale ghosts: if `updatedAt` is older than 14 days the ghost is greyed and cannot be raided (the owner is gone) but stays in the clan list.

### 2.3 Where this collides with the existing design, and the answer

| Existing rule | Collision | Resolution |
|---|---|---|
| OVERWORLD "humans come last ... never placed beside a new player's home" | Spawn-nearby wants friends close. | The rule protects against **strangers**. Ghosts exist only by explicit invitation (clan or friend), never matchmaking. Add a tuning knob `ghostMinGameMin` (default: grace ended OR 15 game minutes played) before ANY ghost appears in your world, so a new player's first minutes are unchanged. No random human matchmaking in v1. |
| DIPLOMACY "Ally counts only when both sides set Ally" | Clan removes the choice. | Joining a clan is the mutual set. Friends outside a clan still need both sides to tap Ally. |
| RAIDS: first two raids are "safe" and the first is always a bandit raid | Human raids must not be someone's first raid. | Human raids unlock only after the victim's own first two raids are done (`raidSafeRaids`) AND the new-player protection below. |

## 3. "Spawn nearby": placement

### 3.1 Key idea

Nobody is moved. In your world, friend F gets a site `ghostSite(viewer, F)` chosen as

```
cells = free land cells of the baked grid (not water, not already a settlement/camp/ghost), at least 4 cells (16 km) apart
band  = relation band (below)
pick  = cell in band with the lowest hash(seed 1415, viewerId, friendId, attempt)
```
It is stored server-side the first time (so reinstalls and both devices agree) and returned with the roster. The pair also stores a canonical `pair_km` (the smaller of the two views) which is used for trade pay and raid travel time so both players see the same numbers.

### 3.2 Bands

| Relation | Band from the viewer's home | Region rule | Protection at start |
|---|---|---|---|
| Clan mate | 5 to 18 cells (20 to 72 km); fill nearest first, then widen by 2 cells until placed | Prefer the viewer's home region (a civ's home region) first, then neighbouring friendly regions per the `FRIENDLY` table; never placed inside another civ's capital cell. | Same grace rules; ghosts are Allies so there is nothing to raid. |
| Friend, no clan | 12 to 25 cells | same | Neutral until both set Ally. |
| Rival (Phase D, "challenge a friend") | **15 to 25 cells (60 to 100 km)**, i.e. at or beyond the existing `realmMinKm` (60 km) so a rival is never nearer than the nearest enemy town | Prefer a region that is NOT the viewer's home region (it feels like another realm), with the same exclusions. | Peaceful start: no raid for `challengeGraceMin` (default 30 wall-clock minutes after acceptance), strength band and loot caps apply (section 4). |

### 3.3 Capacity check

One cell = 4 km. Land cells in an 18-cell radius: up to about pi x 18^2 = 1,017 cells (less with coast, say 500 to 800). With 16 km spacing (4 cells) one site needs about 16 cells, so 30 to 50 sites fit inland, fewer on a coast. For a coastal or island home (England, Scotland): widen the radius in steps of 2 cells up to 30 cells and allow shore cells (cogs/carts reach them via ports per `docs/SHIPS.md`). Existing settlements are rare near home (3 to 6 per phone screen), so ghosts use free cells rather than replacing AI towns. Open question 1 asks whether to use free cells (recommended) or take over small AI hamlets.

### 3.4 Home sites and civs

The existing start-town table (Stirling, Winchester, Tours, Burgos, later HRE and Italy) is unchanged. Two players with the same civ both keep their real home; because ghosts are placed per viewer, there is no collision. The same-civ rule "a civ's home region" is honoured by the region preference above.

## 4. Fighting friends

### 4.1 Opt-in

| Mode | How it starts | Loot | Notes |
|---|---|---|---|
| Friendly rematch | Any friend or clan mate has "friends may practise on me" on (default ON, one toggle in the Friends sheet). | **None.** | Same sim and replay; builds trust and lets people test defences. No shield, no cooldown beyond 30 min per pair. Never a reason for a push. |
| Challenge (rival) | A sends "Challenge". B sees "A challenges you" and accepts or declines. Accepting sets both stances to Enemy for each other (`atWar` true) and re-places both ghosts into the rival band (Phase D). | Capped (4.2). | Either side can "Make peace" (back to Neutral) any time after the minimum duration of 24 h so nobody is stuck in a feud; no repeat challenge by the same person for 7 days after a decline. |
| Never | Clan mates never raid each other for loot; no random strangers. | | |

### 4.2 Raid rules (all tunables in one table, like `PE_HOME.RAID_K`)

Human raids reuse `PE_HOME.raidResolve(defence, raid, tune)` with a `friend` tune overlay. The attacker commits a **raiding party** (a roster from their own latest snapshot, up to `friendMaxMen` 40).

| Rule | Default | Source / reason |
|---|---|---|
| Loot per raid | min(stock, 10% of defender gold, **200 gold**) scaled by `f` as in RAIDS.md | lower than the AI caps (15%, 250) so friends cannot bleed each other |
| Breach | **disabled** (`raidBreachRatio` = infinity in friend tune): outcome is repelled or partial only | no "breached" 40% damage between friends |
| Damage | 1 to 2 economy buildings by 25%, never below 20% HP (`raidHpFloor`); never the Town Center, walls, gates, stakes, towers, castles | RAIDS.md; **nothing is deleted, no villager or soldier dies** |
| Defence value | same `D` formula (walls, gates, towers, garrison, soldiers at home) | defence needs no new system |
| Attacker losses | repelled: 35% of the party is lost (`friendPartyLoss`); partial: none | "losing a raid costs troops, never the village" |
| Strength band | attacker party power must be within 0.5x to 2.0x of defender `D` (loot scales by `min(1, D / party power)` above 1x) | no bullying a weak base; ignored for friendly rematch |
| Shield after being raided | partial: **6 h**, repelled: 0, plus 12 h shield after 3 raids in 24 h (wall-clock, tunable) | CoC-style; humane |
| Cooldown on the same target | 12 h per attacker-target pair for loot raids | anti-grief |
| Max inbound per day | 3 loot raids per victim per 24 h | anti-grief |
| New-player protection | No human raid on a player before their grace has ended, their first two bandit/realm raids are done, and 72 h of wall-clock since account creation have passed | RAIDS.md "never a wave they cannot answer" |
| Travel | `pair_km` / party speed, minimum 5 minutes, max 30 (a telegraph, not a chore) | OVERWORLD "choosing a target sends your army automatically" |
| Away shield | none (a player cannot hide permanently) but a player can switch **"Rest" 24 h**, once per 7 days | trust over punishment |

### 4.3 Warning flow

The existing flow stays: warning phase of at least 75 s, toast with direction and ETA, horn cue, chip under the minimap, dashed line on the minimap (`raid.js`). A human raid adds a **source type `friend`** to `raid.js`:
- Defender online and in the village window: the raid arrives as a **live raid at home** with real team-1 raiders built from the attacker's committed roster (the live code path already exists), result applied as today, and the server is told the outcome. The attacker's result is the server's recomputation, not the live fight, so a live fight cannot be gamed from either side: if the live result differs from the recomputed one, the **more favourable to the defender** is used.
- Defender offline or elsewhere: resolved by the server at the arrival time with the stored snapshot; the defender gets a push (if enabled) and the usual one-card report on return.

### 4.4 Gold integrity

The local save is client-authoritative and cannot be made tamper-proof. The design protects **other people**, not the economy: all gold that crosses between accounts (raid loot, trade bonus) is capped per player per day (`mpDailyGoldCap` default 600) and counted by the server; losses applied to the defender are a deduction the client applies at next sync; raiding yourself via a second account earns nothing beyond the cap.

## 5. Accounts, identity, safety, store rules

### 5.1 Accounts

| Item | Recommendation |
|---|---|
| Sign-in | **Email + one-time code only. No passwords, no Apple/Google sign-in** (owner decision for the studio's accounts, recorded in memory notes for CanopyChat; this repo has no account docs, so it is stated here as the assumption to confirm, question 2). Since the account is the app's own and no third-party login is offered, App Store 4.8 (Sign in with Apple) is not triggered. |
| When | Lazy: nothing until the player opens Friends/Clan. Single player never asks. |
| Age | Neutral age check (year of birth) before account creation; under 13: no account, single player only (the existing privacy policy already uses 13+ for email). 13 to 17: allowed (no chat, no free text, no purchases of ours). Check the exact threshold with counsel for EU (16 for consent in some states). |
| Session | 30-day opaque token (D1-backed, revocable per device), stored in the app keychain/keystore through the bridge. |
| Display name | Picked: `<Given name> <Epithet>` from lists (e.g. "Aldric the Bold") + 3-digit suffix for uniqueness. Free text name = later, behind a filter + report. |
| Friend code | 8 characters, reusable, rotatable. |
| Account deletion | **In-app Delete account is mandatory** (App Store 5.1.1(v) since accounts are created in the app): deletes email, memberships, snapshot, friend edges; raid history is anonymised to "a former player". Google Play also needs a web deletion URL. |
| Reuse candidate (CanopyChat) | Email-code flow, session design, email sender, R2/Worker deploy scripts. Not shared: the **user database**. A separate Worker + D1 for Medieval Ages keeps the two privacy policies and data controllers independent. A later "link accounts" is possible; do not couple now. |

### 5.2 UGC and App Store / Play

| Topic | Position |
|---|---|
| Guideline 1.2 (UGC) | Surface is only picked names and preset pings. Still ship: **Report** (on any friend/clan/ghost: reason list), **Block** (hides the person, blocks their raids/invites/pings), published contact (support page), a moderation queue table and a 24 h review promise. Names come from lists, so the filter is trivial. If free-text names/clan names are added later: server-side profanity filter in the 6 languages the game ships (EN/ES + planned DE/IT/PT) before storing. |
| Age rating | Apple: answer the questionnaire for "user interaction" without messaging or UGC; expected rating bump from today's (check at submission, Apple changed its questionnaire and tiers in 2025: verify the wording when filling it). Google Play (IARC): "Users can interact" = Yes, "shares location" = No. Do not claim "Made for Kids" (the YouTube channel already uses "not made for kids"). |
| Privacy labels | Apple "Data Not Collected" becomes: Contact Info (email), Identifiers (user ID), Gameplay Content (village snapshot), Device ID/push token; linked to identity, **not** used for tracking. Google Data safety likewise. Current policy says "no accounts"; `ios/WebGame/privacy.html` and `web/` must be rewritten: new sections for account, snapshot, clan, push, retention (suggest 12 months inactive, matching telemetry), deletion, sub-processors (Cloudflare, email sender, Apple/Google push). |
| Player-facing copy | **No mention of AI anywhere** (owner rule), "mobile game" not "iPhone game" in marketing. |
| Push | Opt-in prompt only after the first clan join or first challenge, never at launch. Types: invite accepted, you are being raided (with ETA), raid result, challenge. APNs token via the native layer (`OEWebGame.m` bridge) and FCM on Android; free to send. The Worker signs an APNs ES256 JWT with WebCrypto and sends HTTP/2; spike this early (Phase C). |

## 6. Backend

### 6.1 Architecture

```
Game client (WKWebView / Android WebView / web)
   | HTTPS, bearer session
Cloudflare Worker "medieval-ages-play"  (new; the stats Worker stays separate and anonymous)
   |-- D1  : accounts, sessions, friends, clans, invites, pairs, raids, reports
   |-- R2  : village snapshots (JSON gzip), ruleset files (versioned), replay inputs
   |-- Queues/cron: shield expiry sweep, stale ghost sweep, inactive account purge
   |-- (Phase E only) Durable Objects: a room per live match
Email sender (login codes)         APNs / FCM (push)
```
`telemetry-worker/` already shows the pattern (Worker + D1 + cron, account `iamrapidrocket`, deploy by `wrangler deploy`).

### 6.2 Data model (D1)

| Table | Key columns |
|---|---|
| `accounts` | id, email_hash, email_enc, name_a, name_b, num, civ, created_at, last_seen, age_ok, rest_until, deleted_at |
| `sessions` | token_hash, account_id, device, created_at, expires_at |
| `login_codes` | email_hash, code_hash, expires_at (10 min), attempts |
| `friends` | a, b, state (pending/accepted/blocked), created_at |
| `clans` | id, name_a, name_b, tag, banner (charge, field, pattern), leader_id, created_at, member_count |
| `clan_members` | clan_id, account_id, role, joined_at |
| `invites` | code_hash, clan_id or friend account_id, created_by, expires_at, uses_left |
| `pairs` | a, b, site_a_in_b (cell), site_b_in_a (cell), km, relation (friend/clan/rival), created_at |
| `villages` | account_id, ruleset, defence_json, power, gold_bucket, r2_key, updated_at, shield_until |
| `raids` | id, attacker, defender, party_json, resolved_json, ruleset, mode (loot/friendly), arrive_at, state, created_at |
| `pings` | clan_id, from, code, target, expires_at |
| `reports` | id, reporter, target, reason, status, created_at |
| `push_tokens` | account_id, platform, token, enabled |

Rows are small; total about 3 KB per account.

### 6.3 API (JSON)

| Area | Calls |
|---|---|
| Auth | `POST /auth/code`, `POST /auth/verify`, `POST /auth/logout`, `DELETE /me` |
| Me | `GET /me`, `PUT /me/profile` (name picks, civ), `PUT /me/settings` (friendly rematch, rest) |
| Friends | `GET /friends`, `POST /friends/request`, `POST /friends/accept`, `POST /friends/block`, `DELETE /friends/:id` |
| Invites | `POST /invites` (clan or friend), `POST /invites/redeem`, `DELETE /invites/:code` |
| Clans | `POST /clans`, `GET /clans/:id`, `POST /clans/:id/leave`, `POST /clans/:id/kick`, `PUT /clans/:id/role`, `PUT /clans/:id/banner`, `POST /clans/:id/ping` |
| World | `GET /world/ghosts` (all ghost villages with sites for me), `GET /villages/:id` (snapshot for visit) |
| Sync | `PUT /villages/me` (snapshot upload, at most 1 per 5 min, delta-skipped when unchanged) |
| Raids | `POST /raids` (target + party), `GET /raids` (mine, inbound and outbound), `POST /raids/:id/ack` |
| Safety | `POST /reports` |
| Push | `PUT /push` |

### 6.4 Snapshot

Not the whole SaveV1 (it is the full engine state, tens to hundreds of KB). A purpose-built **village card** from `PE_RAID.defence()` plus layout: tc, walls/gates/stakes/towers/castles counts, soldier roster, garrison, gold, buildings `[{id,type,hp,maxhp,d}]`, plus layout x/y for the visit view. Estimate 10 to 30 KB raw, 3 to 8 KB gzip. Carries `ruleset` (the version of `DEFS` and `RAID_K` it was made under).

### 6.5 Server verification and cheating

| Threat | Defence |
|---|---|
| Fake raid result | The client never reports a result. It sends the party; the Worker loads the defender's snapshot and the attacker's latest snapshot, checks the party is a sub-multiset of the attacker's soldiers, runs `raidResolve(defence, raid, friendTune)` and stores the outcome. Pure and deterministic, so anyone can recompute it. |
| Tuning drift | The sim ships as a small shared module built from `home.js` (`raid_core`), unit vectors reused from `tests/unit/raid.test.cjs`; CI asserts game and Worker agree on the same vectors. Each snapshot carries `ruleset`; the Worker keeps old rulesets in R2 and refuses unknown ones. |
| Inflated own stats (fake gold, army) | Not prevented (the save is local). Contained by: per-day gold caps, party must fit the snapshot, loot capped by `min(stock, caps)` of the **defender's** snapshot, snapshot changes bounded (gold may not jump by more than offline earnings caps `offlineCapS` x scale since last upload, soldiers by population cap). |
| Alt-account feeding | Daily cap, `pair` cooldowns, shared-IP and shared-device heuristics flag only. |
| Replay of requests / spam | Idempotency keys, per-account rate limits (Workers rate limiting), Turnstile on code requests. |
| Snapshot spoof of someone else | All writes bound to the session account. |

### 6.6 Cost estimate (Cloudflare pricing pages read 2026-11-21)

Rates read from the official pages today:

| Item | Rate |
|---|---|
| Workers Paid | 5 USD/month minimum; 10 million requests included then 0.30 USD per extra million; 30 million CPU ms included then 0.02 USD per extra million ms |
| Workers Free | 100,000 requests/day, 10 ms CPU per invocation |
| D1 (paid plan) | 25 billion rows read and 50 million rows written included; then 0.001 USD per million read, 1.00 USD per million written; 5 GB included then 0.75 USD/GB-month |
| R2 Standard | 0.015 USD/GB-month (10 GB free); Class A 4.50 USD/million (1 million free); Class B 0.36 USD/million (10 million free); egress free |
| Not read, assumed small | Durable Objects (Phase E only), email sender, APNs/FCM (free to send as far as known), D1 free-plan limits |

Assumptions (state before trusting): 25% of accounts active per day; per active player per day 25 requests (3 snapshot uploads, 6 ghost refreshes, 16 other); about 15 D1 rows read and 0.3 written per request; 6 ms CPU per request; 0.5 raids per active player per day at about 40 ms CPU each; 30 KB gzip snapshots in R2 are NOT used (about 6 KB).

| | 1,000 accounts | 100,000 accounts |
|---|---|---|
| Active per day | 250 | 25,000 |
| Requests per month | about 190,000 | about 18.8 million |
| Worker CPU per month | about 1.1 M ms | about 127 M ms |
| D1 rows read / written per month | about 2.8 M / 56 K | about 280 M / 5.6 M |
| R2 class A (snapshot PUT) per month | about 22,000 | about 2.25 million |
| R2 storage | about 6 MB | about 0.6 GB (inside free 10 GB) |
| Workers | 5.00 (paid, safe) or 0 on free (6,000 requests/day) | 5.00 + 2.63 (requests) + 1.95 (CPU) = 9.58 |
| D1 | 0 | 0 |
| R2 | 0 | (2.25 - 1) x 4.50 = 5.63 |
| **Total** | **about 5 USD/month** (0 on free) | **about 15 USD/month** |

Per 1,000 accounts at 100,000 scale: about 0.15 USD/month. Email codes (about 2 per account per month) and push are extra; a transactional email sender at 200,000 messages/month is typically tens of USD (not verified, check the sender's page). Even at 10x my activity assumptions the total stays under about 150 USD/month: server cost is not the risk. Phase E (Durable Objects) changes this and must be priced on its own.

### 6.7 Offline and degradation

| State | Behaviour |
|---|---|
| No account | Everything single-player works exactly as today. Friends/Clan shows a quiet "Play with friends" entry. |
| Signed in, offline | Cached ghosts shown with a small "last seen" label; no raids, no invites; trade carts keep running on cached pair data and pay into the capped idle earnings. |
| Server down | Same as offline; the client retries with backoff; nothing blocks the game loop. |
| Sync conflict | The server keeps the newest snapshot per account; raid results pending for you are applied when you next sync, before the next upload. |

## 7. UX

| Where | What |
|---|---|
| Diplomacy panel (the crossed-banners button, panel max 280 px) | Header row gets one **Clan** chip (banner icon). Below the realm rows, a "Friends" section with the person icon: each row = banner, name, stance toggle (Enemy / Neutral / Ally, same control), shield/rest icon. Clan mates are fixed to Ally with the "mutual" tick. Nothing else added to the HUD. |
| Pause card / settings | "Friends and clan" entry opens a full sheet: my friend code and Add friend; clan page (crest, 30-slot member list with role and last seen, Invite button -> share sheet, Join with a code); settings (friendly rematch, Rest, push, Block list, Delete account). |
| Attack / Targets sheet | Friend ghosts listed with the person icon and banner under the AI and bandit targets: strength pips, shield, "Raid" or "Friendly rematch" or "Visit". |
| Big map | Ghost villages drawn with the clan banner (clan mates green, rivals red, neutral friends grey), person icon, tap card with Visit / Trade / Raid / Challenge / Report. |
| First-time experience | After the grace ends and the first victory, ONE dismissible card: "Play with friends? Invite someone." Shown once, never again unless the player opens the menu. No account until they accept. |
| Clan raid warning | Same chip strip as today: "Aldric is raided in 2:10" with a **Ping Help** button; tapping the chip focuses their ghost. The player's own raid warning is unchanged ("Raid in 1:39" with the dashed minimap line from the attacker's side). |
| Invite acceptance | Toast "Aldric joined your clan"; the new ghost appears on the map with a short fog-lift animation (reuse the reveal disc). |
| Reports | Long-press / tap menu on any person row: Report, Block. |

## 8. Phases (agent-hours; wall-clock review and store review not included)

| Phase | Scope | Agent-hours | Definition of done |
|---|---|---|---|
| **A: Accounts, friends, invite links** | Play Worker + D1 + email code + sessions + delete account; age check; friends list + friend codes + block + report; invite links, codes, Pages landing page, AASA/assetlinks, native link handlers and share sheet bridge (iOS, Android, web); privacy policy and store labels text; offline-degrade; tests | 30 to 40 | Two real devices add each other by link and by code on iOS and Android; deletion removes every row; policy and labels updated; works with the server off. |
| **B: Clans, ghosts, alliances, shared sight, trade** | clans tables and roles, name/banner pickers, ghost placement engine (3.1 to 3.4), village card upload, stance `p:<id>` in `PE_DIPLO`, mutual tick, shared sight disc, trade bonus with `pair_km` and caps, preset pings, clan sheet and map markers | 40 to 55 | A 5-member clan on 5 devices: all see each other's ghosts 20 to 72 km away, Allies with a tick, a cart route between two pays +25%, pings show; placement test: 30 members all placed, deterministic, no overlap; no raid or combat exists yet. **Release 1 candidate.** |
| **C: Async friend raids with protection** | Snapshot verification (`raid_core` shared module, parity vectors), raid API, friend source in `raid.js`, telegraph, live-at-home and server-resolved paths, report card, shields, cooldowns, band, caps, friendly rematch, visit view, push (APNs/FCM spike), replay theatre, daily gold caps | 55 to 75 | Server recompute equals the client for the full test-vector set; all 4.2 rules covered by tests; a raid on an offline friend gives a push and a card; no building ever below 20% HP; friendly rematch pays nothing. |
| **D: Rival placement and challenge a friend** | Challenge/accept/peace flow, rival band placement (60 to 100 km), re-placement on accept, challenge grace, peaceful start interplay, rematch history, cooldown on declines | 16 to 22 | Two accounts challenge, both ghosts re-place in the rival band, no raid before the protected start ends, peace works, no leftover Ally tick. |
| **E: Live co-op / PvP** (note only) | Durable Object room per match, authoritative lockstep or server sim of the 56 x 56 map, reconnect, spectators; needs a deterministic engine (the game loop is currently not lockstep-safe) | 120 to 200 (not scoped further) | Not planned until A to D prove demand. |

Total A to D: about 140 to 190 agent-hours. **Recommended order: A, B (ship Release 1), C, D (Release 2).** Challenge (D) comes after raids (C) on purpose: it is only a placement and consent layer on top of them. Everything is behind a remote kill switch `mpEnabled`, defaulting off in the shipped build until Phase A passes QA.

## 9. Risks

| Risk | Level | Mitigation |
|---|---|---|
| Moderation | Low in v1 (no free text) | Picked names, preset pings, Report + Block, review queue, email for contact; revisit before adding any typed text. |
| App Review | Medium | Ship A+B (no combat) first; in-app deletion; Report/Block; accurate labels; reviewer account with a pre-made clan and a code in the notes; privacy policy URL updated before submission. Review is the longest single delay. |
| Abuse / griefing | Medium in C, D | Opt-in only, band, cooldown, daily cap, shield, new-player protection, no deletion, kill switch. |
| Alt-account gold farming | Low-medium | Daily cap, pair cooldown, caps on trade bonus; gold between players is bounded. |
| Server cost | Low | Under about 20 USD/month at 100,000 accounts on these assumptions; only Phase E changes it. |
| Fairness / pay-to-win | Owner confirm | No notes in this repo on monetisation of Medieval Ages. The studio's rule for the other app ("only cloud inference is paid") suggests multiplayer is NOT a paywall; assumed here: multiplayer free, only cosmetic banners could ever be sold, nothing that changes strength. Question 3. |
| Data protection (GDPR basics) | Needs a real review | Data: email, picked name, clan, village card, raid history, push token. Basis: performing the service (consent for push). Minimise (no IP stored, hash emails for lookup), retention 12 months inactive then purge, export and delete on request, sub-processors listed, Cloudflare region choice for D1/R2 (EU jurisdiction option), breach contact. Not legal advice; have it reviewed before launch. |
| Rating change | Medium | Questionnaire answers may raise the Apple/Google rating one step; check before shipping, not after. |
| Engine coupling | Medium | The shared sim module must not read engine globals except a versioned `DEFS` JSON; guard with CI parity tests. |
| Placement quality | Low | Coastal homes use the widening rule and port access; test all four civs. |
| Sustained interest | Unknown | A and B are small and demonstrate demand before C and D. |

## 10. Questions for the owner (only where it matters), with recommended defaults

| # | Question | Recommended default |
|---|---|---|
| 1 | Ghost sites: use free land cells (recommended) or take over small AI hamlets near home? | Free cells; AI towns untouched. |
| 2 | Accounts: confirm email-code only for this game too (no Apple/Google/password), as for the studio's other app? Separate user database from the other app (recommended) or share it? | Email code only; separate database; link accounts later if wanted. |
| 3 | Monetisation: is multiplayer free for everyone, with at most cosmetic banners ever sold? | Yes, free, no strength advantage ever. |
| 4 | Names: picked from lists only in v1 (recommended, no moderation), or typed names with a filter from day one? | Picked only. |
| 5 | Minimum age for an account: 13+ (as in the current email policy), or 16+ to avoid regional consent differences? | 13+, review with counsel before launch. |
| 6 | Release plan: ship A+B alone first (alliances, no fighting) and C+D later? | Yes. |
| 7 | OK to put the invite pages on `medieval-ages.pages.dev` for now, and register a custom domain before launch (universal links are easier to keep stable on your own domain)? | Yes, register the domain before Release 1. |

## Owner answers (2026-11-21)
The owner accepted ALL recommended defaults: (1) ghost villages sit on free land cells, leaving AI towns alone; (2) accounts are email-code only, in a separate database from the other app; (3) multiplayer is FREE for everyone, at most cosmetic banners sold; (4) names picked from lists only for now (no typed names); (5) minimum age 13, reviewed with counsel before launch; (6) release plan: accounts + friends + clans first (Phases A+B), fighting later (C+D); (7) invite pages may live on medieval-ages.pages.dev until a custom domain is registered before Release 1.
BUDGET RULE (owner): spend the MINIMUM money for now; the studio is not earning yet; in-app purchases may later fund better infrastructure. So: Cloudflare free/low tiers (Workers, D1, R2, Pages), no paid email or push services at first (use the existing free email sender; APNs and FCM are free), no custom domain yet, no paid third-party SDKs; revisit when revenue exists.
Shared backend: the retention/referral backend foundation (docs/RETENTION_PLAN.md, written by a parallel audit) and the clans/friends backend should be ONE Worker + D1 (anonymous install ID first, email-code accounts when needed), not two.
