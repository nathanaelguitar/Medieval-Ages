# mp-worker: Medieval Ages private 1v1 relay (Cloudflare Worker + Durable Objects)

Status: built and tested LOCALLY only. **Nothing has been deployed, no Cloudflare account or token is used or needed, no secret is in this repo.** Multiplayer stays behind a client-side feature flag and a server-side kill switch.

* What it is: a game-agnostic **barrier lockstep relay**. Clients send one binary TURN frame per seat per turn; the Room Durable Object (one per match, SQLite-backed) merges both seats and broadcasts a TURNS frame. It handles join secrets, seat tokens, reconnect/resume with exactly-once replay, command-id dedupe, hash comparison with host snapshot forwarding on desync, pause and forfeit on disconnect, expiry, result reporting (ONE D1 row per match) and usage counters.
* Protocol: `docs/mp/PROTOCOL.md`. Free-tier numbers: `docs/mp/CF_FREE_TIER_MODEL.md` (first limit: DO duration, ~69 matches of 25 min per day).

## Layout
```
src/index.js     Worker: routes, CORS, stateless HMAC checks, per-IP rate limits, admin endpoints
src/room.js      Room Durable Object (relay, reconnect, desync, forfeit, alarms, D1 result)
src/registry.js  Registry Durable Object (daily counters, usage guard, kill switch)
src/frames.js    binary frame codec (JS reference; mirrors PROTOCOL.md section 4)
src/lib.js       config defaults, tokens, codes, usage estimate
migrations/0001_matches.sql   D1 schema (<= 3 row writes per match)
test/            node:test suites driving a real `wrangler dev --local`
tools/           model.mjs / costmodel.mjs (capacity tables), loadsim.mjs (measured run)
```

## Local development (never touches Cloudflare)
```sh
npm install                              # on the Spark: via ~/bin/spark-claim, npm cache inside the project dir
export WRANGLER_SEND_METRICS=false       # no telemetry; keep any Cloudflare token OUT of the environment
printf 'MP_SECRET=%s\nADMIN_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" > .dev.vars   # gitignored
npx wrangler d1 migrations apply DB --local
npx wrangler dev --local --ip 127.0.0.1 --port 8787
npm test                                 # spawns its own servers on random local ports (see test/helpers.mjs)
node tools/loadsim.mjs --minutes 25 --speed 25     # measured message/byte counts for a 25 minute match
node tools/costmodel.mjs                           # capacity tables
```
Tests: `basic` (create/join/auth/CORS, ordering, dedupe, size cap, reconnect+replay, desync+snapshot, end+D1 rows, eviction), `timers` (expiry, disconnect forfeit, grace reconnect, stall, stall with nobody submitting, snapshot timeout); `basic` also covers lobby/pause surviving an eviction that loses unflushed memory and desync with acking clients, `limits` (admin kill switch, daily cap, IP rate limit, usage guard, `MP_DISABLED`).

## Configuration
Secrets (never committed): `MP_SECRET` (>= 16 chars, HMAC key for join secrets and seat tokens), `ADMIN_SECRET` (>= 16 chars, Bearer token for `/v1/mp/admin/*`).
Vars (wrangler.toml `[vars]`, all optional, defaults in `src/lib.js`): `MP_DISABLED` ("1" = kill switch), `ALLOWED_ORIGINS`, `D1_PLAYERS` (1 = also write two anonymous player rows), `TURN_MS`, `INPUT_DELAY`, `MAX_BATCH`, `MAX_MSG_BYTES`, `MAX_SNAPSHOT_BYTES`, `GRACE_MS`, `STALL_MS`, `STALL_FORFEIT_MS`, `UNJOINED_TTL_MS`, `HARD_TTL_MS`, `MAX_ROOMS_PER_DAY` (60), `ROOMS_PER_IP_DAY`, `CREATE_PER_MIN_IP`, `JOIN_PER_MIN_IP`, `WS_PER_MIN_IP`, `GUARD_FRACTION` (0.6), `ACCOUNT_REQ_BASELINE`. `TEST_HOOKS` must stay "0" in production (it enables an eviction endpoint).
Admin: `GET /v1/mp/admin/stats[?room=CODE]` (counters, p50/p95 turn wait, rows written), `POST /v1/mp/admin/kill {"on":true|false}`; both need `Authorization: Bearer $ADMIN_SECRET`.

## Deploy checklist (OWNER APPROVAL REQUIRED; none of these commands has been run)
1. Decide it is worth it: free plan, no card. Review `docs/mp/CF_FREE_TIER_MODEL.md` (about 69 live 25-minute matches/day).
2. Use the owner's existing Cloudflare account and create nothing paid; stay on the Free plan.
3. `wrangler login` as the owner (a token is not stored anywhere in the repo). Put the real account id in `wrangler.toml` (it is a placeholder).
4. `npx wrangler d1 create medieval-mp`; copy the printed `database_id` into `wrangler.toml`. Then `npx wrangler d1 migrations apply DB --remote`.
5. `npx wrangler secret put MP_SECRET` and `npx wrangler secret put ADMIN_SECRET` (random, >= 32 chars; store them in the owner's password manager).
6. Set `ALLOWED_ORIGINS` for the real game origins and `ACCOUNT_REQ_BASELINE` to the daily requests the other Workers on the account use (telemetry etc.).
7. `wrangler.toml` is committed with `MP_DISABLED = "1"` (inert): `npx wrangler deploy`, verify `/v1/mp/health`, then set it to "0" and redeploy only when the client flag is ready.
8. First live test: one TestFlight pair, watch `GET /v1/mp/admin/stats` and the Cloudflare dashboard (requests, DO duration GB-s) for one match and compare with the model; re-run `tools/costmodel.mjs` with the measured numbers.
9. Rollback / kill: `POST /v1/mp/admin/kill {"on":true}` (stops new rooms), or set `MP_DISABLED=1` and redeploy (refuses everything), or delete the Worker.

## Known risks
* Duration is the binding free limit and cannot be reduced while a match is active (see the model doc).
* Friend-test trust model: the first `end` report is final; a loser could report a win. Harden later by requiring both seats to agree.
* The pooled-request assumption (Workers and DO requests share 100k) is conservative; verify on the dashboard.
* Local `workerd` hibernation timing is not Cloudflare's; the eviction test uses a test hook that reloads state from storage, not a real hibernation.
* Per-IP rate limits are per-isolate and best effort; the Registry's rooms/IP/day counter is in memory.
