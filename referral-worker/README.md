# medieval-ages-play (referral now, clans later)

One Cloudflare Worker + one D1 database for the Medieval Ages play backend. Referral ("Recruit Your Army") is built and **dark**:
every game endpoint answers `403 {"error":"disabled"}` until `config.referral_enabled = 1`. Clans and friends (docs/CLANS_FRIENDS.md)
add route modules next to `src/referral.js` and migrations `0002+`, and reuse `installs`, `entitlements`, `config` and the rate limiter.
The anonymous telemetry Worker (`../telemetry-worker`) stays separate: it never reads an IP; this one reads it only to derive a salted network hash.

Nothing here is deployed. Owner steps: `docs/REFERRAL_SETUP.md`.

## Migrations
```
cd referral-worker
wrangler d1 create medieval-ages-play                      # copy the database_id into wrangler.toml (placeholder today)
wrangler d1 migrations apply medieval-ages-play --local    # try it locally first
wrangler d1 migrations apply medieval-ages-play --remote   # production (owner)
```
`migrations/0001_referral.sql` is the up script; `rollback/0001_referral.down.sql` (outside migrations/ on purpose) removes everything (wrangler does not run it by itself).
If `migrations apply` ever rejects the trigger blocks, run the file with `wrangler d1 execute medieval-ages-play --remote --file=migrations/0001_referral.sql` instead
(it is the same SQL; use one method, not both).

## Endpoints
All JSON. Game calls carry `Authorization: Bearer <iid>.<token>` (issued by register, stored only as a SHA-256 hash).
| Call | Purpose |
|---|---|
| `GET /v1/referral/config` | public: `{enabled, min_match_secs, rewards[]}` (only enabled rewards) |
| `POST /v1/install/register {plat, ver, age_days}` | new anonymous install: `{iid, token, eligible}` |
| `GET /v1/referral/me` | code, link, `recruited`, `required`, `pending`, `under_review`, rewards with state locked / ready / claimed |
| `POST /v1/referral/redeem {code}` | link this install to a referrer (one referrer per install) |
| `POST /v1/match/start {mode}` | server-clocked start, returns a single-use `nonce` |
| `POST /v1/match/complete {nonce, result, secs}` | verifies a recruit's first countable match |
| `GET /v1/entitlements` | the install's rewards; `POST /v1/entitlements/claim {reward_id}` records the claim |
| `/admin/...` (`x-key: ADMIN_KEY`) | `GET referral/held`, `POST referral/review`, `entitlement/revoke`, `config`, `reward`, `sweep` |

## Rules and numbers (defaults, all in `config` or `DEFAULTS` in `src/util.js`)
Minimum match 180 s of server time (client `secs` within 25% or 10 s); nonce single use, expires after 6 h; redeem only within 7 days of install and before any completed match;
web installs never count; network clustering: more than 2 recruits of one referrer from one /24 (/48) in 7 days are held; same network as the referrer is held; more than 3 verified
in 24 h: the rest are held; redeem-to-completion under 240 s is held; held recruits release by themselves after 72 h unless an admin rejected them;
rate limits per install and per network (D1 counters, plus the Cloudflare Rate Limiting binding when configured).

## Tests
`npm test` (or `node --no-warnings test/referral.test.mjs`): Node 22.13+, no dependencies; the real migration runs in an in-memory SQLite behind a D1 shim, so the CHECKs and triggers are exercised.

## Accounts (browser build)
`src/auth.js`, `google.js`, `mail.js`, migration `0002_accounts.sql`, tests `test/auth.test.mjs` (`npm test` runs both suites). Routes, schema and owner steps: `docs/WEB_SIGNIN_SETUP.md`.
