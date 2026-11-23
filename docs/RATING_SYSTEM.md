# Rating system (Elo-style) for Medieval Ages: design

Status: design written 2026-11-22; **Phase 0 (the hidden local rating) is implemented, see "Phase 0 status" at the end of section 7**. Phase 1 and later are design only: no server, no store form touched.
Owner idea (2026-11-22; owner is about 1000 Elo on AoE2): "maybe we can build an Elo system into the game, that might be better once we get multiplayer going. ML can be used."

Read for this document: `docs/CLANS_FRIENDS.md` (async ghost villages, accounts, server verification, cost model), `docs/OVERWORLD_DESIGN.md`, `ios/WebGame/enemyage.js` (the adaptive difficulty block: `LEVELS`, `ADAPT`, `DF.score`), `docs/TELEMETRY_V2.md`, `docs/PRIVACY_UPDATES_NEEDED.md`, `docs/WEB_SIGNIN_SETUP.md`, `docs/prompts/RETENTION_REFERRAL_BRIEF.md`, `docs/ARCHITECTURE.md`.
Not found in the repo: `docs/DIFFICULTY.md` and `docs/PRODUCTION_READINESS.md` do not exist on this branch. The adaptive score is only partly present: `enemyage.js` has the state (`DF.score` in -1..1, `DF.mul` 0.7..1.35, weights `ADAPT.w` = raid 0.35, eco 0.3, age 0.2, idle 0.15, par curve `vill0 6, villPerMin 1.5`, castle par 14 min, imperial par 30 min) and saves/restores it, but the function that FEEDS the score is being written by another agent. This document treats the score as "a number in -1..1 that rises when the player outperforms par" and does not depend on its internals.
Source note: external URLs below were written from memory of well-known public pages and NOT fetched in this session. Before quoting any number from them in public copy, open the link. Numbers marked (verify) are from memory.

## 0. Recommendation in twelve lines

1. Use **Glicko-2** (rating, rating deviation RD, volatility) on a displayed scale where a new player starts at **1000**. It handles unknown skill (RD), long gaps (RD grows when idle) and needs no big data. Elo is too crude for a sparse population; TrueSkill 2 is better for teams but is a Microsoft-research system with many game-specific features we cannot fit yet.
2. Rate **three separate tracks**: **Duel** (live 1v1, later), **Attack** and **Defence** (async raids against a ghost village). Never mix them: skill at building a base and skill at commanding a fight are different things.
3. The first rated thing that can exist is the **async raid**, because it is already server-resolvable by the pure `raidResolve` (CLANS_FRIENDS 6.5). A live duel needs a deterministic engine the game does not have yet (section 4.4).
4. **Phase 0 costs no server**: persist the single-player adaptive score as a **hidden local rating** (`mmr_local`). It becomes the **seed** for a new player's server rating, so nobody starts as a blank.
5. Display a **division** (Peasant to King) and hide the raw number by default; keep a **hidden MMR** that matchmaking uses. Show an **uncertainty bar** while RD is high ("new player" marker for the first ~10 rated games).
6. Rated play requires an **account**; single player never does (matches the owner's accounts rule: email code only, native apps account-free). Rating tables hold a pseudonymous id and a picked display name only.
7. Server authority = **the Worker recomputes** every async result from snapshots (no client-reported results). For live duels: signed reports from both clients + anomaly detection first, replay verification only after the engine is made deterministic.
8. Anti-abuse is built into the maths (RD, per-pair diminishing returns, margin caps) plus cooldowns, not into moderation.
9. **ML waits.** Until there are roughly 10,000 to 50,000 rated matches, Glicko-2 beats any model we could train. ML has two earlier, cheaper jobs: a skill estimator for single-player difficulty (section 6b) and cheat/anomaly flags (6d).
10. No pay-to-win: rating never depends on silver, DLC or cosmetics, and nothing purchasable changes strength (owner rule, RETENTION brief section 5).
11. Everything ships behind remote flags (`rating_enabled`, `rated_play`), default off, like `mpEnabled`.
12. Server cost is not the constraint until about 1,500 rated players per day on the free D1 plan; after that about 5 USD/month covers it (section 4.2).

## 1. Goals: what a rating is for here

| Goal | What the rating does | Not a goal |
|---|---|---|
| Fair fights between async ghost armies/cities | Pick raid targets whose defence rating is near the attacker's attack rating, so a raid is neither a slaughter nor impossible. Complements the existing strength band (0.5x to 2.0x party power, CLANS_FRIENDS 4.2); the band stays as a hard safety rail. | Replacing the band: the band is about power, the rating is about skill. |
| Matchmaking | Live duels (later) and "Challenge a stranger" (if ever) pair by rating with a window that widens with queue time. Friends and clan mates are never matched by rating (they pick each other). | Matching strangers in v1: CLANS_FRIENDS rules out random human matchmaking in the first release. |
| Leaderboards | Per region (the game's world regions), per clan (sum of the top N members), per season. Rank = conservative rating (mu - 2 RD) so a lucky newcomer does not top the board. | A global top-100 shown to new players on day one (shame). |
| Seasons | A soft reset every ~90 days gives returning and new players a reachable target and a reward (banner colour, title; cosmetic only). | Seasonal power rewards. |
| Anti-smurf | New accounts with high skill converge in ~10 games because RD starts large; accounts seeded from the single-player skill score start closer to truth. | Banning on a hunch: the system corrects rating, it does not accuse. |
| Tying difficulty suggestions | The same hidden rating suggests Easy/Medium/Hard and the adaptive multiplier start for the single-player open world ("you may be ready for Hard"). One number feeds both. | Auto-switching difficulty without telling the player (the existing adaptive multiplier is already hidden; do not add a second hidden layer). |
| Retention | A visible, forgiving progress ladder is one of the few retention levers that scale with players for free. Current Day 1 retention is about 5% (RETENTION brief), so the first ladder rung must be reachable in the first session. | Daily-streak pressure. |

## 2. What is rated in this game

The game is not only 1v1 skirmish. The rated events, in the order they can ship:

| Event | Participants | Resolved by | Rated? | Track |
|---|---|---|---|---|
| **Async attack** on another player's ghost village (Phase C of CLANS_FRIENDS) | attacker (party from their latest snapshot) vs defender (stored village card) | Worker runs `raidResolve(defence, raid, tune)` (pure, no dice) | YES, both sides | Attack rating for the attacker, Defence rating for the defender |
| **Defence result** | the same event seen from the defender | same | YES (same row, second update) | Defence |
| **1v1 duel** (live, Phase E) | two players, same ruleset, same map | signed reports + spot-check | YES when it exists | Duel |
| **Team event** (several players on one side of a city; clan war) | N vs N | the same per-pair resolution, or team result | YES via team rating (section 3.3) | Team (later), starts as the average of members' Duel/Attack |
| **Friendly rematch / practice** (CLANS_FRIENDS 4.1) | friends | same | NO (never rated: it is for testing defences) | none |
| **Co-op vs AI**, single-player open world, campaigns | players vs the game | local | NO ladder. The hidden local score exists only to tune difficulty (section 6b). A separate PvE rating is rejected: AI strength is hand-tuned so the number would mean nothing across patches. | local only |
| **Clan mate raids** | clan mates | n/a | clan mates never raid each other (CLANS_FRIENDS 4.1) | none |

### 2.1 Why the async raid needs special care

`raidResolve` is deterministic and a pure function of two snapshots. Two consequences:

1. The result measures **quality of base and army choice**, not micro. That is fine and even good for a phone game, but name the tracks Attack and Defence so nobody expects it to measure "RTS skill".
2. An attacker can **preview** the result offline if the defender snapshot is visible, and only commit to wins. Mitigation: the preview shows a strength band (pips) and never the exact result; the number of target re-rolls per hour is limited (as in CoC "next"); and the expected score used for the rating update is computed against the defender's rating, so a rational "only attack weaker bases" strategy earns almost nothing (a win against a much weaker defender moves the rating by less than 1 point).

### 2.2 Scoring an outcome: win/draw/loss plus a capped margin

Glicko-2 accepts a score `s` in [0,1] per game (1 win, 0.5 draw, 0 loss); fractional scores are a standard approximation used for margin-of-victory in several sports ratings.

For an async raid (attacker view):

| Raid outcome (existing result classes) | Base score s |
|---|---|
| Repelled | 0 |
| Partial (some loot or damage) | 0.5 to 0.8, from the margin below |
| Breached (AI/realm raids only; disabled between friends) | 1 |

Margin `m` = (party power left or loot share of the cap) as a fraction in [0,1]. Use `s = 0.5 + 0.3 * m` for a partial result (so 0.5 to 0.8) and cap everything at that value. Rules to resist farming:

- **Cap**: a single result can never move a rating by more than `maxStep` points (default 40 at RD 350, scaling down with RD; a settled rating moves at most about 20).
- **Diminishing returns per pair**: the K-like weight is multiplied by `0.5^(n-1)` for the n-th rated result between the same two accounts in 7 days (n = 1 full, 2 half, 3 quarter, then 0).
- **Minimum content**: a raid needs a party of at least `ratedMinMen` (say 10 men) and a defender snapshot older than 10 minutes but fresher than 14 days (stale ghosts are not rated, matching CLANS_FRIENDS 2.2).
- **Disconnects**: async raids have no disconnect (the server resolves at arrival time). For live duels: leaving before the minimum length (3 game minutes) = void, no rating change; leaving after = loss for the leaver with a small penalty (RD stays, no extra points lost); three voids in a day from one account = rated queue pause for 1 hour.
- **Draws**: a live duel that hits the time cap (60 game minutes) is scored by the existing victory conditions or as 0.5 each; in async raids there is no draw except margin 0 partials (s = 0.5).

## 3. The maths

### 3.1 Comparison

| | Elo | Glicko-2 | TrueSkill 2 |
|---|---|---|---|
| State per player | 1 number | rating mu, deviation RD (phi), volatility sigma | per-skill Gaussian (mean, sd) plus game-mode and behaviour features |
| Uncertainty | none (fixed K) | explicit RD, grows when idle | explicit sd |
| New players | slow to converge (needs a high K hack) | converge fast (RD large at start) | fast |
| Inactivity | none | RD grows each rating period | sd grows with a dynamics term |
| Draws | yes | yes (s = 0.5) | yes, explicit draw margin |
| Teams / free-for-all | no (average hack) | no (average hack) | yes: designed for team and multi-player games, individual contribution via performance features (kills, objectives) |
| Data needed | none | none | needs a large corpus to fit the extra features (the paper trains on Halo matches) |
| Implementation | 10 lines | ~60 lines (iterative volatility step), public domain algorithm | a research system: factor-graph message passing; the TrueSkill 2 paper is a technical report, not a library recipe |
| Fit here | Too crude for 1,500+ city-states and 100k players with very uneven activity | Best fit | Overkill now; revisit for team events |

Recommendation: **Glicko-2** for all three tracks. Team events use a simple rule first (side rating = mean of members' mu, RD = sqrt of mean of RD^2, each member is updated against the opposing side's aggregate with their own RD), exactly the "average" hack above; keep TrueSkill 2 as the Phase 3 candidate if team play grows and enough matches exist.

### 3.2 Glicko-2 in brief (the part we must get right)

Internal scale: `mu = (r - 1000) / 173.7178`, `phi = RD / 173.7178`. Defaults (Glickman's paper uses 1500; we shift the centre to 1000 so the displayed number looks like the owner's AoE2 scale): start `r = 1000`, `RD = 350`, `sigma = 0.06`, system constant `tau = 0.5` (range 0.3 to 1.2; lower = steadier). For each rating period (we use "after each match" or one batch per day per player):

- `g(phi) = 1 / sqrt(1 + 3 phi^2 / pi^2)`, `E = 1 / (1 + exp(-g(phi_j) (mu - mu_j)))`
- `v = 1 / sum(g(phi_j)^2 E (1 - E))`, `Delta = v * sum(g(phi_j) (s_j - E))`
- new volatility by the iterative root-finding step of the paper (Illinois algorithm), then `phi* = sqrt(phi^2 + sigma'^2)`, `phi' = 1 / sqrt(1/phi*^2 + 1/v)`, `mu' = mu + phi'^2 * sum(g(phi_j)(s_j - E))`
- **Inactivity**: with no games in a period, `phi' = sqrt(phi^2 + sigma^2)`. At sigma 0.06, RD 50 grows to about 110 after 90 one-day periods but only to about 63 after 13 one-week periods (computed from the formula); we choose the period = 7 days so a break of a season does not make a settled player look new. We run the inactive-period update lazily when the player next appears (compute the number of missed periods), so it costs no cron writes.

Provisional rule: a player is **provisional** while `RD > 110` (about the first 10 rated games, fewer if their results are consistent); badge "new" and no leaderboard entry. Cap: `RD` never below 45 (so a settled player can still move) and never above 350.

Leaderboard rank key: `r - 2 * RD` (a 95% lower bound).

### 3.3 Teams and several players per city

CLANS_FRIENDS has "several players per city fighting for control" and clans. Rules for v1:

- A rated team result is shared: each member gets an individual update against the opposing side's mean, with margin scaled by the member's share of contribution (damage dealt plus defence held, capped to [0.5, 1.5] of an equal share) so a passenger cannot farm and a contributor is not punished for a teammate's weakness.
- Clan rating is not a Glicko rating; it is the **sum of the top 10 member ratings** per season (display only, no matchmaking).
- Out of scope until the multiplayer city design is final.

### 3.4 Cold start from the single-player skill score

A new rated account has no results but may have a local adaptive score (Phase 0). Seed:

```
mu0  = 1000 + 200 * clamp(localScore, -1, 1)      // -1 -> 800, +1 -> 1200
RD0  = 250                                        // lower than 350 because we know a bit, higher than 110
```
The local score is client-reported and forgeable, so the seed is bounded to +/-200 and the RD stays large, which means the first real games overrule it within about 5 to 8 matches. Players with no local score (browser, fresh install): 1000 / 350.
Fairness guard: a seeded account above 1100 is not placed against a provisional-RD account below 900 in its first 5 games.

### 3.5 Anti-abuse summary

| Abuse | Defence |
|---|---|
| Win-trading / alt feeding | Per-pair diminishing returns (2.2); per-pair rating cooldown 12 h (reuses `pair` cooldown from CLANS_FRIENDS 4.2); daily cap on rating gained from the same opponent; shared-device or shared-IP heuristics flag only (the Worker does not store IPs, so use account-linking signals: same push token, same invite-code origin) |
| Smurfs | High RD at start: a 1500-skill player on a new account reaches their level in ~10 games; leaderboard excludes provisional accounts; seeded start (3.4) when the device has a local score; bonus RD growth (volatility start 0.09) for accounts whose first 5 results are all wins with margin >0.6 |
| Rating floors | A division floor: dropping below a division boundary within one season does not demote you after the first time you cross it (see 3.6); a hard floor at 600 so the ladder does not feel bottomless |
| Decay of idle top ratings | The leaderboard rank key already decays (RD grows), so an idle top player slides down the board by 2 RD points per RD without touching the real rating; no visible "decay" punishment |
| Boosting by quitting | Minimum game length (3 game minutes) and void rules (2.2) |
| Griefing weak players | No-shame rule: lowest division displays no loss streaks; strength band stays |
| Fake results | Section 4.4 |

### 3.6 Seasons, soft reset, divisions, displayed vs hidden

Seasons: 90 days. Soft reset at season end: `r' = 1000 + 0.6 * (r - 1000)` and `RD' = max(RD, 120)` (so rank must be re-earned, but a Duke does not fall to Peasant). Season rows are stored (4.1) so past results are kept.

Divisions (medieval theme, three tiers each except the top, shown as I/II/III, internal number is the hidden MMR):

| Division | Rating band (default) | Share of active players (expected shape) |
|---|---|---|
| Peasant | < 800 | ~15% |
| Yeoman | 800 to 999 | ~25% |
| Squire | 1000 to 1199 | ~25% |
| Knight | 1200 to 1399 | ~17% |
| Baron | 1400 to 1599 | ~10% |
| Earl | 1600 to 1799 | ~5% |
| Duke | 1800 to 1999 | ~2.5% |
| King | 2000+ (top 500 only, i.e. the 500 highest by lower bound) | ~0.5% |

Shares are guesses; recalibrate after Phase 2 from the real distribution (move band edges, not the maths).

Displayed vs hidden: the **hidden MMR** is `mu` with its RD and is used for matchmaking. The **displayed rating** is the division plus a progress bar within the division; the raw number is shown only after the provisional period and only in the profile (an option "show my number"). Reason: the owner's AoE2 intuition (1000 = beginner/intermediate) is a number people compare; hiding it by default reduces anxiety, while showing it later serves the competitive players.

## 4. Data model, identity, authority

### 4.1 D1 tables (sketch; one Worker `medieval-ages-play`, same D1 as accounts/referral/clans: the owner's rule is ONE backend)

```sql
-- pseudonymous identity: account_id is the existing accounts.id; no email in these tables
CREATE TABLE player_rating (
  account_id  TEXT NOT NULL,
  track       INTEGER NOT NULL,          -- 0 duel, 1 attack, 2 defence, 3 team
  season      INTEGER NOT NULL,
  r           REAL NOT NULL,             -- displayed scale, 1000 centre
  rd          REAL NOT NULL,
  vol         REAL NOT NULL,
  games       INTEGER NOT NULL DEFAULT 0,
  wins        INTEGER NOT NULL DEFAULT 0,
  last_game   INTEGER NOT NULL,          -- unix s, for lazy inactivity
  seed_src    INTEGER NOT NULL DEFAULT 0,-- 0 none, 1 local score
  PRIMARY KEY (account_id, track, season)
) WITHOUT ROWID;
CREATE INDEX pr_board ON player_rating (track, season, r);   -- leaderboard; 1 index = 1 extra row written per update

CREATE TABLE rated_match (
  id          TEXT PRIMARY KEY,          -- ulid
  track       INTEGER NOT NULL,
  season      INTEGER NOT NULL,
  a           TEXT NOT NULL,             -- attacker / player A
  b           TEXT NOT NULL,             -- defender / player B
  result      INTEGER NOT NULL,          -- 0 repelled,1 partial,2 win ... per track
  s_a         REAL NOT NULL,             -- score used, 0..1
  ruleset     TEXT NOT NULL,             -- the ruleset version the sim ran under
  weight      REAL NOT NULL,             -- pair diminishing factor applied
  r_a_before  REAL, rd_a_before REAL, r_b_before REAL, rd_b_before REAL,
  d_a REAL, d_b REAL,                    -- rating change applied
  created_at  INTEGER NOT NULL,
  flags       INTEGER NOT NULL DEFAULT 0 -- bit0 anomaly, bit1 void, bit2 reviewed
);
CREATE INDEX rm_pair ON rated_match (a, b, created_at);

CREATE TABLE season (id INTEGER PRIMARY KEY, starts INTEGER, ends INTEGER, params TEXT);  -- tau, bands, soft-reset factor
CREATE TABLE season_result (account_id TEXT, season INTEGER, track INTEGER, r REAL, rd REAL, rank INTEGER, division INTEGER, PRIMARY KEY (account_id, season, track)) WITHOUT ROWID;
-- rating history: NOT one row per update. A rated_match row already holds before/delta for both sides, so history = a query on rated_match by (a) or (b).
CREATE TABLE report_anomaly (match_id TEXT, kind INTEGER, detail TEXT, created_at INTEGER);  -- review queue
```

Storing the history inside `rated_match` (before and delta for both sides) halves the writes: one match = 1 match row + 1 index row + 2 `player_rating` upserts + their `pr_board` index rows = about 6 to 8 rows. Rating-history charts in the profile read `rated_match` by `a` or `b` (add an index on `b` if used: `rm_b`, one more row per match).

### 4.2 Row and cost estimates (free tier limits: 100,000 D1 rows written/day, 5,000,000 read/day, from TELEMETRY_V2 "Cloudflare limits used")

Assumptions: 8 writes per rated match (above, with indexes); 2 rated matches per active player-day at the start, 3 later; 12 reads per match for leaderboard, profile and matchmaking; leaderboard queries cached 60 s in the Worker.

| Daily rated players | Rated matches/day | D1 writes/day | vs free 100k | Reads/day |
|---|---|---|---|---|
| 1,000 | 2,000 to 3,000 | 16k to 24k | OK (but shares the budget with accounts, clans, telemetry) | 40k |
| 10,000 | 20,000 to 30,000 | 160k to 240k | OVER the free plan: needs Workers Paid (5 USD/month; D1 then includes 50M rows written/month, i.e. about 1.6M/day) | 400k |
| 100,000 | 200,000 to 300,000 | 1.6M to 2.4M | needs paid; 48M to 72M/month vs 50M included: 0 to about 22 USD extra at 1 USD per million over the allowance | 4M |

Note the telemetry Worker already uses most of the free write budget at about 2,000 daily players (TELEMETRY_V2). So rating on the free tier is realistic only if it is **its own D1 database/Worker** or the telemetry sampling is lowered; the owner's "one Worker" rule is about code and accounts, and D1 free limits are per database, so a second D1 database under the same Worker is the cheap fix. Mitigations if writes bite: (a) drop `pr_board` and rebuild the leaderboard by a nightly cron into one cached JSON row in R2, (b) batch the two player upserts and the match insert in one `batch()` call (still the same row count), (c) write the match row only for matches that are not repeats (void and cooldown-capped results store nothing), (d) skip rating writes for results capped at weight 0. At 1k to 3k daily players the cost is zero.

### 4.3 Identity and privacy

| Option | Description | Verdict |
|---|---|---|
| A. Anonymous install id only | rating tied to a random id stored on the device | Rejected for rated play: a reinstall or second device means a fresh smurf identity; leaderboards would be meaningless. Fine for the LOCAL hidden rating. |
| B. Account required for rated play (recommended) | email-code account (native) or the existing browser sign-in; lazy: single player and unrated play never ask | Matches the owner's accounts rule, the existing "Friends and clan" gate, and the App Store requirement for in-app deletion. |
| C. Account required for the whole game | | Rejected: the apps are account-free by design and the 13+ gate would block casual players. |

Recommendation: **B**. The rating tables hold `account_id` (pseudonymous), the picked display name by reference (names are picked from lists in v1, so moderation is trivial; if typed names ever arrive: server-side filter in EN/ES(+DE/IT/PT) before storing, plus Report), `civ`, and numbers. No email, no IP, no location in the rating tables. Deleting an account deletes its `player_rating` and `season_result` rows and anonymises `rated_match` rows to "a former player" (the same approach as raid history in CLANS_FRIENDS 5.1). Rating data retention: rows older than 12 months inactive are purged with the account purge cron.

Aggregate telemetry (TELEMETRY_V2) stays account-free and unlinked; do NOT join it to `account_id`. The only bridge is the opt-in described in 6f.

### 4.4 Server authority: who is the referee

The Worker cannot run the game (no WebGL, and a 15 ms tick sim with `Math.random` in 36 places across `save.js`, `village.js`, `ships.js`, `window.js`, `raid.js` and others is not a lockstep-safe deterministic engine; ARCHITECTURE: the simulation keeps a 15 ms tick with bounded catch-up and drops missed time, which is a fixed step but not a seeded, replayable one). What the repo does have is a **pure, dice-free `raidResolve`** and a shared "raid_core" module plan (CLANS_FRIENDS 6.5).

| Track | Option | Cost | Trust | Verdict |
|---|---|---|---|---|
| Async attack/defence | Server recomputes from snapshots (no client result) | exists in the CLANS_FRIENDS plan | High for the result; the snapshot itself is client-authoritative (bounded by caps) | **Use. This is the first rated event.** |
| Live duel | Both clients sign the result; Worker accepts only if both agree; disagreement = void + flag | small | Medium: collusion works, a single cheater cannot lie | Use first for duels. |
| Live duel | Server replays an input log | needs a deterministic engine: seeded RNG everywhere, fixed step, no wall-clock reads | High | Phase E engine work (CLANS_FRIENDS puts the cost at 120 to 200 agent-hours); not now. |
| Live duel | Spot-check replays on the Spark/cloud: randomly verify 1-5% of rated matches by headless replay | needs the same determinism as above | Strong deterrent | After determinism. |
| Both | Anomaly detection on the result stream (section 6d): too-fast wins, win rate vs RD, impossible economy values in snapshots | cheap | Flags, does not prove | Use from Phase 1. |

What works with today's offline-first architecture: the rating is a **server value**; the client only caches it, shows it and sends a party or a result report. If the server is down, rated play pauses and the rest of the game is untouched (the same degrade rules as CLANS_FRIENDS 6.7). The hidden local rating (Phase 0) works fully offline.

## 5. UI sketches (words)

| Where | What |
|---|---|
| Profile card | A round division badge in the medieval style (a heraldic shield with a rank charge: Peasant a wheat sheaf, Yeoman a longbow, Squire a spur, Knight a helm, Baron a coronet, Earl a coronet with pearls, Duke a crown, King a great crown), the division name with I/II/III, a thin progress bar to the next tier. The raw number is behind "Show my rating". |
| Provisional marker | "New player" label with a dotted ring and a wide uncertainty band while RD > 110. Tooltip: "A few more battles and we will know where you stand." No leaderboard entry yet. |
| Post-match card (after an async raid or duel) | One line: "Repelled the raid" or "Raid succeeded". Beneath: change as a small chip "+14" or "-9" (neutral colours: warm gold for gain, slate for loss; no red), and an uncertainty bar that visibly narrows ("Your rank is getting clearer"). A voided result says "Not rated: match too short". |
| No shame for losses | No loss-streak counter, no "you lost X rating" red banner, losses show what to improve (one tip chosen from the outcome: "More archers behind walls would have held the gate") and a one-tap "Try a nearer target". Demotion between divisions is cushioned (a floor of 3.6). The lowest division is a welcoming "Peasant" with a ladder of small first wins. |
| Raid target list | Each ghost village has strength pips and a division badge; a target slightly above you is marked "Worthy foe", a much weaker one "Easy pickings (less renown)". |
| Leaderboard | Tabs Region / Clan / Friends / Season; your row is always pinned; rank only after the provisional period; friends-only is the default tab. |
| Season end | A single card: your division, a cosmetic banner colour or title reward, a soft-reset explanation in one sentence. |
| Settings | "Rated play" on/off (off = no rating changes, only friendly), "Show my rating number" toggle. |

All copy follows the project rules: no mention of AI in public text, "mobile game" not "iPhone game", Spanish first, Colombian voice (never textbook).

## 6. Where ML helps, and when

Rule of thumb: Glicko-2 is the baseline; an ML component must beat it on held-out matches by a margin that matters to players, else it is not shipped.

### 6a. Win-probability model from early-game features

Predict P(win) from the first N minutes: economy pace (villagers at 5/10 min versus the par curve), army composition vector, scouting actions, age timing. Uses: (1) faster rating convergence (update by a mix of prior prediction and outcome), (2) match quality (predict a 50/50 fight), (3) "you are ahead/behind" hints. Needs per-match feature records with labels linked to both players: this does NOT exist today (telemetry is anonymous aggregate buckets). **Threshold: at least 10,000 to 50,000 rated matches** with features before this beats plain Glicko-2; below that the model overfits. Ship as logistic regression or a small GBDT (section 6g).

### 6b. Skill estimation for single-player adaptive difficulty (earliest, most useful)

Today: a hand-tuned weighted score (raid 0.35, eco 0.3, age 0.2, idle 0.15). Replace later with a small learned model: target = "was the player's hold/win rate against level L's AI above 50%". What data exists: TELEMETRY_V2 has anonymous aggregate counters (`m_age`: age timing in minute buckets; `m_army`: army-size buckets at 10/20/40 minutes; 5-minute snapshots in ranges; match end events) but not per-session feature vectors linked to an outcome and a difficulty level. What is needed: one `skill_sample` event per completed world session with the bucketed features the hand-tuned score already uses, the level, and the result (a few dozen bytes, anonymous, covered by the existing "Share anonymous stats" toggle and the existing label "Product Interaction"). Threshold: about 2,000 to 5,000 sessions across the three levels. Until then: keep the hand-tuned score (cheap, explainable) and just persist it (Phase 0).

### 6c. Matchmaking

A quality score `q = 1 - |P(win_a) - 0.5| * 2` from the Glicko expected score (or the 6a model later), with a window that starts at +/- 100 and widens by 50 every 15 seconds in the live queue (for async targets: fetch the 8 nearest ghosts by rating among those within the placement bands). At low population (the expected case for a long time): prefer a bot or an async ghost over a long wait, always label it honestly ("a veteran ghost"), and never exceed a +/- 300 window for provisional accounts.

### 6d. Cheat, smurf and bot detection

Cheap first: rule-based flags in the `report_anomaly` queue (win rate far above the Glicko expectation over 20 games, impossible snapshot deltas, repeated pair results, actions at inhuman rates). Add an unsupervised model (isolation forest on per-account features) only when there are enough labelled reviewed cases; reviewed flags are the training labels. Never auto-ban on a model score: the output is a review queue and a weight on rating changes (weight 0 for flagged matches until reviewed).

### 6e. AI opponents that imitate skill levels

| Approach | Cost | Benefit | Risk |
|---|---|---|---|
| Parameter scaling (today: `LEVELS` and the adaptive multiplier, plus a handful of AI behaviour knobs) | none | already shipped, explainable, no data, deterministic | feels samey; the AI does not "play like" a Squire |
| Behaviour cloning from consented replays | large: a replay format, a pipeline, training, shipping a policy; at least tens of thousands of replays for decent coverage; needs the deterministic engine (4.4) | an AI that mimics a 1000 vs a 1500 player | high; also the privacy cost in 6f; recommended **not before Phase 3 and not before the engine is deterministic** |
| Hybrid: scale parameters by the player's hidden rating, add a small "style" table (rush/boom/turtle) learned from aggregates | small | most of the feel for little data | none |

Recommend the hybrid. Behaviour cloning is a research bet, not a launch dependency.

### 6f. Consent, privacy and store-form implications

- ML needs **anonymised match records**: per-match feature vectors plus the outcome. Keep two pools: (1) **anonymous aggregate pool** (today's TELEMETRY_V2 style: buckets, no account id) used for 6b and 6d priors; (2) **consented replay pool** (opt-in toggle "Help improve opponents", default OFF) for 6a/6e, with a random per-record pseudonym, not the `account_id`, stored in a separate D1 database or R2 prefix with a 12-month retention.
- Apple privacy label: rated play makes the game collect **Gameplay Content** and **Usage Data (Product Interaction)** **linked to the user** (the account) for App Functionality; the current declaration is "Data Not Collected / not linked" for the native app, so the label changes when accounts ship (already planned in CLANS_FRIENDS 5.2). The anonymous pool stays "not linked". Training data from the consented pool is "Analytics / Product Personalization"; verify the exact wording in the form (Apple "App Privacy Details": https://developer.apple.com/app-store/app-privacy-details/).
- Google Play Data safety: declare App activity (in-app actions, game content) as collected, linked to the account, for App functionality and Analytics; third-party SDKs counted (https://support.google.com/googleplay/android-developer/answer/10787469).
- Update in one change set: `privacy.html`, `PrivacyInfo.xcprivacy`, the ASC labels and the Play form (PRIVACY_UPDATES_NEEDED rule 5). 13+ stays the age floor; GDPR review before launch (CLANS_FRIENDS risk table).

### 6g. Training and shipping

- Train: offline notebooks on exports of the anonymous pool; cloud GPU/CPU (the owner moved ML research to the cloud; the Spark is free but not the default), models here are tiny (logistic regression, GBDT with 50 to 200 trees) and train in seconds on a laptop CPU. No GPU needed.
- Ship: export to **JSON coefficients** (logistic) or a flat array of trees (GBDT), evaluated in about 30 lines of JS in the client or the Worker (no ONNX runtime needed; ONNX only if a neural net ever appears). Model files go to R2 versioned like rulesets and are fetched through the remote config.
- Evaluation: **calibration curve** (a predicted 70% must win about 70%), **Brier score** and log loss versus the Glicko-2 expected score as the baseline, and a **matched-pair test** (same player pairs predicted by both, paired bootstrap on the Brier difference) so one lucky split does not decide. Accept only if the Brier improvement is significant and calibration error under about 2 points. Re-check after every ruleset change (balance patches invalidate models).
- Pre-launch gate for any ML: needs a recorded baseline from at least a month of Phase 2 data, otherwise there is nothing to beat.

## 7. Phased plan with effort (agent-hours, review and store wait not included)

| Phase | Scope | Effort | Done when |
|---|---|---|---|
| 0 (now, no server) | Turn the adaptive skill score into a **persisted hidden local rating**: `mmr_local` (a rating-like number, mapped from `DF.score` and `DF.hist`) stored in the save and `localStorage` next to `pe_diff`; per-level win/loss history; used to suggest a difficulty ("ready for Hard?"); kept even after a new world; exported only as the seed value when the player later opts into rated play. No UI beyond one profile line. Adds one anonymous `skill_sample` event (6b) behind the existing telemetry toggle | 6 to 10 | Rating persists across worlds and reinstall of the same save; unit tests for the mapping; telemetry event validated server-side |
| 1 | **Server rating tables and async raid results**: tables of 4.1, the Glicko-2 module (shared by Worker and tests, test vectors from Glickman's worked example), `POST /rated/result` internal path inside the raid resolve (no client result), pair diminishing returns, void rules, anomaly flags, profile endpoint, cold-start seed, post-match card, privacy text. Behind `rating_enabled`, off by default. Requires CLANS_FRIENDS Phase A+C to exist | 30 to 45 | Server and client agree on the same vectors; a simulated 10,000-match run keeps ratings stable (no drift above 1 point per 1,000 games between populations) |
| 2 | **Matchmaking and leaderboards**: target lists by rating, Region/Clan/Friends boards (cached), divisions and seasons with soft reset, provisional logic, live duel signed reports (if duels ship), moderation of names, season rewards (cosmetic) | 25 to 40 | A season can be run from start to finish in a staging D1; boards read from cache; queue windows widen as specified |
| 3 | **ML pieces**: win-probability model (6a), skill estimator (6b), anomaly model (6d); consent toggle, pools, evaluation harness (6g); behaviour-cloning AI only as a separate research track | 40 to 80, only if the thresholds are met | Each model beats Glicko-2 by the 6g gate on held-out data; labels updated |

### Phase 0 status (implemented 2026-11-22, branch feature/telemetry-retention; owner: "get started on the rating system, highest priority")

What exists. Offline only: no server, no D1, no endpoint, no telemetry (the `skill_sample` event of the Phase 0 row above is NOT sent in this phase: the owner's brief for the phase was "nothing is sent anywhere"; add it with the Phase 1 telemetry work if wanted).

| Piece | File | What it does |
|---|---|---|
| The maths | `ios/WebGame/rating.js` (`window.PE_RATING`, or `module.exports`) | Pure, dependency-free, no clock, no randomness. Literal Glicko-2 (`glicko2`, Illinois volatility step, multi-result period, `inactive`), the house rules `step` (cap, RD range, floor, weights), outcome scores, cold-start `seed`, the opponent table `oppRating`, the divisions `tierOf`, the suggestion `suggestFor`. |
| The glue | `ios/WebGame/ratinglocal.js` (`window.PE_RATING_LOCAL`) | Events, storage, the engagement tracker, the Settings rank line, the suggestion state. |
| Hooks (one guarded line each) | `raid.js` finish, `roamenc.js` cleared, `realm.js` subjugate, `roam.js` save / restore (`mm`) | Report a raid result, a camp cleared, a town captured; persist in the roam sidecar. |
| Difficulty | `enemyage.js` (`mmrSignal`, `fresh`, `signals`, `ADAPT.w.mmr`, `ADAPT.seedMax`), `difficulty.js` (the suggestion line) | The Easy / Medium / Hard tables are NOT changed. |
| Config | `remoteconfig.js` + `telemetry-worker/src/config.js`: `rating_local` (default true) | Kill switch: off = no updates, no rank line, no suggestion, no adaptive seed. The Worker change is only the key in the config map. |
| Tests | `tests/unit/rating.test.cjs`, `tests/test_rating_local.py` | Glickman's vectors, 10,000-game simulations, the live game. |

**Rated events** (roam world only): a raid on your village (defender's view: repelled 1, partial 0.5 - 0.3 m, breached 0; m = gold lost / (200 x tier)), a camp cleared and a town captured (a win: 0.7 + 0.3 m, m = share of the men you sent still standing, 0.5 when the fight was not watched), a camp or town fight lost (every man sent is dead while the enemy stands, tracked by `ratinglocal.js` `tick()`: 0.3 x m, m = share of the enemy killed). Not rated: sessions with `?cheat`, `?spawn=`, `?spawnfoe=`, `?spawnn=`, `#sandbox` (latched once at load: `PE_RATING_LOCAL.blocked()`), skirmish / campaign / tutorial / village instances, and any session while `rating_local` is false. The showcase and QA pages under `art/` do not load the game. Known gaps: a camp fight the player walks away from, and a town garrison killed without capturing the town, give no result (no result is better than a wrong one).

**Constants** (all in `rating.js` as data: change the table, not the code):

| Constant | Value | Source |
|---|---|---|
| Display centre / start | 1000, RD 350, sigma 0.06, tau 0.5 | 3.2 (the Glickman test runs the same code at centre 1500) |
| RD range, floor | 45 to 350, floor 600 | 3.2, 3.5 |
| Provisional while | RD > 110 | 3.2 (a new rating leaves it in about 11 events: unit test says at most 16) |
| One event moves at most | 40 at RD 350 down to 20 at RD <= 80 (the cap is applied after the Glicko-2 update, then the weight) | 2.2 |
| Same camp / town again within 7 days | weight 1, 1/2, 1/4, then 0 | 2.2 |
| Inactivity | the RD grows by one volatility step per missed week, applied when the game starts | 3.2 |
| Cold start | 1000 + 200 x local score, RD 250 | 3.4 (the first mmr_local of a player with adaptive history; the Phase 1 server seed reads the same function `PE_RATING.seed`) |
| Divisions | Peasant < 800, Yeoman 800, Squire 1000, Knight 1200, Baron 1400, Earl 1600, Duke 1800, King 2000+, each in thirds (I, II, III) | 3.6; shown as words (default of decision 4); the number only through "Show my rating", and only after the provisional period |

**Opponent strength table** (`PE_RATING.OPP`): strength = base[tier] + age[enemy age] + level[level] + kind[kind] + 300 x log2(multiplier), the multiplier being the remote x adaptive one the game actually spawned with (the level's own strength factor is not in it, the level row below covers it); RD of an AI opponent 80.

| Term | Values |
|---|---|
| base by tier | tier 1 = 600, tier 2 = 800, tier 3 = 1000, tier 4 = 1200 |
| add by enemy age | Feudal 0, Castle +150, Imperial +300 |
| add by level | Easy -150, Medium 0, Hard +200 |
| add by kind | camp 0, town +50, raid 0 |
| adaptive / remote multiplier | 300 x log2(multiplier), at most +-400 (0.7 gives -155, 1.35 gives +130) |

Examples: tier-2 camp, Castle, Medium = 950 (about even for an average 1000 player); tier-4 Imperial Hard town with a 1.35 multiplier = 1200 + 300 + 200 + 50 + 130 = 1880. The enemy age is the one the game uses for that place (`PE_ENEMY.effAge`: Easy is an age behind, Hard is an age ahead for tier 3+, tier-1 camps and hamlets lag one age), so the level shows up twice: in the age and in the level row (about 300 points between levels at tier 3+).

**Difficulty suggestion**: the home rating of a level (a 50 / 50 fight) is Easy 700, Medium 1000, Hard 1300. A level is left only when the rating is 100 points beyond the midpoint to its neighbour (Medium to Hard above 1250, Medium to Easy below 750, Easy to Medium above 950, Hard to Medium below 1050), for 5 events in a row, with at least 8 rated events and RD <= 180. ONE line on the kingdom picker and the Settings card ("You have been winning easily: try Hard?" / "This is looking tough: try Easy?", with Switch and Not now). Not now is remembered in storage and the line returns only when the rating moved 150 points further in the same direction. A level change resets the streak.

**Adaptive**: a NEW world starts at multiplier 1 + 0.35 x clamp(skill signal, -0.6, 0.6) (0.79 to 1.21), where the signal = (rating - home rating of the chosen level) / 300 clamped to -1..1 and the rating must be confident (8 events, RD <= 180); during a world the same signal is a fifth input of `adaptNext` with weight 0.2. Without a confident rating (or with `rating_local` off) the behaviour is exactly the old one. Raid results already feed the adaptive score; the rating adds a slow, cross-world memory on top, it does not replace it.

**Storage**: `localStorage pe_mmr_local` (survives a new world, like `pe_diff`), mirrored in the roam sidecar key `mm`. "Reset rating" (Settings, two taps) starts a new epoch, so an older sidecar can never bring the old rating back; the sidecar is taken only when its epoch, then its stamp, is newer than the browser copy. Values are validated and clamped on read.

**How Phase 1 reuses `rating.js`**: the Worker imports the same file (it is plain JS with a `module.exports` branch; a Worker ES module wraps it with a one-line re-export, because a plain `import` of a UMD file has no named exports), calls `PE_RATING.step(player, [{r, rd, s, w}])` per result with `PE_RATING.raidScore` / `defenceScore` for the s, `seed(localScore)` for a new account, `inactive(player, weeks)` lazily, `tierOf` for the division, and the divisions / constants come from the same data. The client keeps only the display. The test vectors (`tests/unit/rating.test.cjs`) are the shared contract: the Worker's own test imports the same file and the same vectors. What Phase 1 still needs: the server tables (4.1), the per-pair table `rated_match` (the local weight of repeated opponents is the client-side version of the same rule), the account, `raidResolve` in the Worker (CLANS_FRIENDS Phase A + C), the leaderboard and the privacy change set.

Total A to D of CLANS_FRIENDS plus Phases 1 and 2 here: about 195 to 275 agent-hours. The rating work should NOT start before CLANS_FRIENDS Phase C is stable: it has nothing to rate until then (Phase 0 is independent and can start immediately).

## 8. Owner decisions (max 8), each with a recommended default

| # | Question | Recommended default |
|---|---|---|
| 1 | Rating algorithm | Glicko-2 (tau 0.5), start 1000 with RD 350, three tracks (Duel, Attack, Defence); revisit TrueSkill 2 for teams only. |
| 2 | Is Phase 0 (a hidden local rating from the adaptive score) approved to start now, with no UI beyond a profile line and a difficulty suggestion? | Yes: it is local, free, and it is the seed for everything else. |
| 3 | Rated play requires an email-code account (never for single player); the browser keeps its sign-in gate; the native apps stay account-free until the player opens rated play | Yes. |
| 4 | Show the raw rating number or only divisions | Divisions by default (Peasant to King), raw number only via "Show my rating". |
| 5 | Season length and reward | 90 days, soft reset 0.6, cosmetic reward only (banner colour/title), never strength. |
| 6 | Opt-in data for ML (consented replays) | Not in v1; revisit when there are 10,000 rated matches; anonymous aggregate pool only until then (needs the store-form updates of 6f). |
| 7 | Rated async raids: attackers get a limited number of target re-rolls per hour (anti-preview) and the exact result is never previewed | Yes, 5 re-rolls per hour, band pips only. |
| 8 | Behaviour-cloning AI from replays | Defer: hybrid parameter scaling by the player's rating (6e) until a deterministic engine exists. |

## 9. Risks

| Risk | Level | Mitigation |
|---|---|---|
| Too few players: a ladder with 50 active players feels empty | High for a long time | Phase 0 value is local; boards are friends/clan first; ghost opponents; honest labels |
| Rating measures base quality, not skill (async deterministic resolve) | Medium | Name the tracks Attack/Defence; keep a Duel track for real skill |
| Preview/farming of weak bases | Medium | Section 2.1 and decision 7 |
| Free D1 write budget | Medium at 2,000+ daily players | Separate D1 database, drop board index, nightly board rebuild (4.2) |
| Client-forged snapshot or local score | Medium | Bounded seed, caps, flags, server recompute |
| Privacy labels change when accounts ship | Known | One change set (6f), counsel review |
| Season resets annoying top players | Low | Soft reset 0.6 and keeping the best-of-season badge |
| Balance patches change rated outcomes | Medium | Rulesets are versioned; rated matches carry `ruleset`; a patch bumps the season or applies RD growth |

## 10. References (URLs from memory; open before quoting)

- Glickman, "Example of the Glicko-2 system" (the algorithm, tau, scale 173.7178): http://www.glicko.net/glicko/glicko2.pdf ; original Glicko: http://www.glicko.net/glicko/glicko.pdf ; Glickman's ratings page: http://www.glicko.net/glicko.html
- Minka, Cleven, Zaykov, "TrueSkill 2: An improved Bayesian skill rating system" (Microsoft Research, 2018): https://www.microsoft.com/en-us/research/publication/trueskill-2-improved-bayesian-skill-rating-system/ ; TrueSkill overview: https://www.microsoft.com/en-us/research/project/trueskill-ranking-system/
- Herbrich, Minka, Graepel, "TrueSkill: a Bayesian skill rating system" (NIPS 2006): https://papers.nips.cc/paper/2006/hash/f44ee263952e65b3610b8ba51229d1f9-Abstract.html
- Lichess rating systems (Glicko-2 parameters, provisional marker, RD 110 rule): https://lichess.org/page/rating-systems ; FAQ on ratings: https://lichess.org/faq#ratings
- Chess.com on ratings (Glicko-based system, rating deviation): https://support.chess.com/en/articles/8566476-how-do-ratings-work-on-chess-com (exact path to verify)
- Age of Empires II DE ranked / Elo notes (ladder rating, Elo-style with a provisional phase): AoE2 official site news and the community ladder pages at https://www.ageofempires.com/ and https://aoe2.net/ (find the current "ranked" explainer; specifics not verified)
- Riot Games, ranked and matchmaking writeups (MMR hidden vs displayed rank, placement games): https://www.leagueoflegends.com/en-us/news/ and Riot tech blog https://technology.riotgames.com/ (search "ranked" and "matchmaking"; specifics not verified)
- Valve, Counter-Strike Premier rating and Dota 2 MMR notes (hidden MMR, calibration): https://www.counter-strike.net/ and https://www.dota2.com/ (specifics not verified)
- Cloudflare D1 pricing and limits: https://developers.cloudflare.com/d1/platform/pricing/ and https://developers.cloudflare.com/d1/platform/limits/ ; Workers limits: https://developers.cloudflare.com/workers/platform/limits/ (read 2026-11-21 per TELEMETRY_V2)
- Apple App Privacy Details: https://developer.apple.com/app-store/app-privacy-details/ ; Google Play Data safety: https://support.google.com/googleplay/android-developer/answer/10787469
- In-repo: `docs/CLANS_FRIENDS.md` (6.5 verification, 4.2 raid rules, 5 accounts), `docs/TELEMETRY_V2.md`, `docs/PRIVACY_UPDATES_NEEDED.md`, `docs/WEB_SIGNIN_SETUP.md`, `ios/WebGame/enemyage.js` (`DF`, `ADAPT`, `LEVELS`).
