# King economy worker (local scaffolding, NOT deployed)

Silver, relic ownership and the king's recovery clock, behind the flag `silver_economy`
(default OFF, `src/flags.js`). Every route is meant to answer 404 while the flag is off.

What is real here: the ledger and ownership logic (`src/ledger.js`), the store verification
interfaces and their fakes (`src/verifiers.js`), the entitlement token (`src/token.js`), the
catalog under `catalog/`, the D1 schema under `migrations/`, and the tests under `test/`.
What is not here: the Worker entry point (`index.js`) and its routes, the real Apple and
Google verifiers, the auction house, cron jobs, and any deployed database. Design and
open questions are in `docs/KING_ECONOMY.md`.

## Tests

```
PATH=$HOME/node22/bin:$PATH node --test --test-concurrency=1 test/*.test.mjs
```

Node 22 with `node:sqlite` is the only requirement. No network, no Cloudflare account, no
wrangler. The tests run against `test/d1.mjs`, a D1-shaped SQLite stand-in, so the same
`db` surface the Worker will use is exercised locally:

| File | What it proves |
|---|---|
| `test/d1.test.mjs` | the stand-in binds `?N` by number, returns D1's result shapes, and makes `batch` all or nothing; the migrations apply twice with no error |
| `test/ledger.test.mjs` | spending, supply, escrow, auctions, recovery and the invariants |
| `test/receipt.test.mjs` | the receipt path end to end on the stand-in: replay grants once, unknown product refused, revoked refunded, token mismatch refused |

`ledgerAdapter(d1)` in `test/d1.mjs` is the one line between the ledger code and any
database: locally it wraps the stand-in, in production it wraps `env.DB`.

## What the stand-in does and does not model

Mirrors D1: `prepare().bind().first()/all()/run()/raw()`, `batch()` (one transaction),
`exec()`, `?1..?N` binding by number, and the `{ results, success, meta }` result shapes.
Does not model: D1's own latency limits, its 100 bound parameters per statement, the
`d1_migrations` bookkeeping table that `wrangler d1 migrations apply` keeps, or read
replication lag. None of those change the ledger's correctness, but the migration runner
here is not wrangler's and the two have not been compared.

## Credentials and bindings the worker needs

Names only. No value of any of these is in the repository, and none should be.

### Binding

| Name | Kind | Used for | Where it comes from |
|---|---|---|---|
| `DB` | D1 database binding | every table, one database, one global | Cloudflare dashboard, D1, then `[[d1_databases]]` in `wrangler.toml` |

There is no KV binding today: the catalog is a file in this directory, and nothing is
cached across requests. If catalog versioning or the discovery rate limit later moves to
KV, it would need a binding named here before it is written.

### Secrets (`wrangler secret put <NAME>`)

| Name | Used by | Needed for | Where it comes from |
|---|---|---|---|
| `STORE_TOKEN_SECRET` | `accountStoreToken()`, `src/verifiers.js` | the stable per-account store token that binds a receipt to an account; changing it invalidates every outstanding purchase's binding | generated once, stored only as a Worker secret |
| `ENTITLEMENT_PRIVATE_KEY` | `signEntitlement()`, `src/token.js` | signing the ES256 entitlement token the game and the relay verify offline. Only the public half ships | generated once as an ES256 JWK |
| `APPLE_IAP_KEY` | the real Apple verifier (not built) | App Store Server API calls, only needed for refund history and lookup, not for verifying a signed transaction | App Store Connect, Users and Access, Integrations, In-App Purchase key |
| `GOOGLE_SA_JSON` | the real Google verifier (not built) | OAuth2 access token for `androidpublisher`, and the Voided Purchases poll | Google Cloud service account, invited in Play Console API access |

### Variables (`[vars]` in `wrangler.toml`)

| Name | Example shape | Used by |
|---|---|---|
| `SILVER_ECONOMY` | `"0"` in every environment until the owner turns it on | `silverEconomyEnabled()`, `src/flags.js` |
| `APPLE_BUNDLE_ID` | the app's bundle id | the real Apple verifier checks it matches the signed transaction |
| `APPLE_ENVIRONMENT` | `Production` (a test Worker may use `Sandbox`) | `redeemStorePurchase(expectEnvironment)` |
| `APPLE_ROOT_CA_G3_DER` | the pinned Apple Root CA G3 certificate | the real Apple verifier's certificate chain check |
| `GOOGLE_PLAY_PACKAGE` | the app's package name | the real Google verifier and the Voided Purchases poll |
| `RTDN_AUDIENCE` | the Worker route URL that Pub/Sub pushes to | Google real-time developer notifications, verified as a Google OIDC token with this audience |

Apple's refund notifications are signed JWS payloads verified against the pinned Apple
chain, so they need no shared secret. Google's Pub/Sub push is verified with a Google
OIDC token, so it needs an audience rather than a shared secret.

### Routes

| Route | Public? | Needs |
|---|---|---|
| `POST /store/redeem` | yes, authenticated account required | `DB`, `STORE_TOKEN_SECRET`, the store verifier |
| `POST /store/apple-notify` | public endpoint, payload verified | the pinned Apple chain |
| `POST /store/google-rtdn` | public endpoint, OIDC verified | `RTDN_AUDIENCE`, `GOOGLE_SA_JSON` |
| `GET /king/me`, `GET /king/catalog`, `POST /king/discover`, `POST /king/purchase` | yes | `DB`, `ENTITLEMENT_PRIVATE_KEY` for `/king/me` |
| `POST /internal/defeat`, `POST /internal/ship-destroyed` | no: a service binding to the resolver only, never a public route | the resolver Worker |

Everything above needs a Cloudflare account, a zone to attach the route to, and the
owner's approval to deploy. None of it has been created.

## Migrations

`migrations/0001_king_economy.sql` applies cleanly and is safe to run twice: every
statement uses `IF NOT EXISTS`, so a half-applied file can be re-run and a second
`apply` is a no-op. That property is tested in `test/d1.test.mjs`. Wrangler keeps its own
`d1_migrations` table, so a deploy pipeline would run each file once; the idempotency is
there for recovery, not as the normal path.
