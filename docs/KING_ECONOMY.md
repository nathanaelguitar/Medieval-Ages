# King economy: silver, relics, ownership ledger (design, 2026-11-22)

Status: DESIGN + local scaffolding only. Nothing here is deployed. No store products exist, no accounts were created, no secrets are in the repo. Everything is behind the flag `silver_economy` (default OFF; `king-worker/src/flags.js`). Shared contract with `docs/KING_SYSTEM.md` (king, aura, equipment; written by the sibling agent, not in HEAD when this was written: reconcile item ids and slots when it lands).

Code in this change: `king-worker/migrations/0001_king_economy.sql` (D1, not applied), `king-worker/src/ledger.js` (pure ledger and ownership logic), `src/verifiers.js` (store verification interfaces + fakes), `src/token.js` (entitlement token), `src/flags.js`, `king-worker/catalog/{relics,items,silver_packs}.json`, `king-worker/test/*` (node:sqlite harness, 17 tests). Relic text: `docs/KING_RELICS.md`.

## 0. Owner rules this design enforces
- GOLD = earned in play, RTS progression. SILVER = real-money purchase only; no gold-to-silver conversion; silver is never earned.
- Silver buys: king customization, premium equipment, historical identities, relics, the flagship, later auctions. Paid civilization DLCs are a separate system.
- No randomized loot boxes anywhere: every price and content is fixed and shown before purchase.
- Relics are DISCOVERED by exploring (free), PURCHASED with silver, permanently owned in the Royal Treasury, equip on the king, persist across matches and devices, never obtainable with gold.
- The king is never permanently dead; defeat, ship loss and recovery are NEVER a silver sink (section 10, 11). Purchases are never lost on defeat.
- Premium ownership is validated by the server, not by local save data.

## 1. Decisions needed from the owner (max 6, defaults proposed)
| # | Question | Default used in this design |
|---|---|---|
| 1 | Relic supply model | Tiered mix: common relics unlimited, prestigious limited (100 copies, serial numbers), 2 legendary UNIQUE (one holder in the world). See section 5. |
| 2 | Do premium items affect ranked/multiplayer outcomes? | Cosmetic only in ranked and multiplayer; small capped effects (<= 5%) apply only in single-player and open-world PvE. Every catalog effect has `rankedEnabled:false`. |
| 3 | Auction fee (later) | 5% of the final price to `system:fees`, charged to the seller; nothing for bidders. Not built. |
| 4 | Minimum account age to trade (later) | 14 days, plus at least one credited purchase or 10 hours played; `account_flags.createdAt` already stores it. |
| 5 | Regions | Sell silver in every storefront the stores allow, except where a legal review says no. Show the real-money price next to every silver price in the EU (CPC principles, section 2). Ask a lawyer before launching in Belgium and the Netherlands only if randomization is ever added (it is not). |
| 6 | Can silver be gifted between players? | NO. Silver is not transferable. Item gifting and auctions come later as ownership transfers with trade rules (age, cooldown, price floor). Gifting silver is the main laundering path and Apple's gifting clause covers items, not currency. |

Also open (not blocking): whether to cap monthly spend per account (proposal in section 6: soft cap with a warning at USD 200/month; no hard cap) and an App Review pre-check on the auction idea (section 2, items marked UNVERIFIED).

## 2. Platform facts, verified from official sources (fetched 2026-11-22)
Method: official pages read through a fetch tool that summarizes pages; quotes are as returned. Anything not confirmed in the page text is marked UNVERIFIED and must be re-read by a person before the store forms are filled.

| Topic | What the source says | Source | Status |
|---|---|---|---|
| Apple: IAP required for in-game currency | "If you want to unlock features or functionality within your app, (by way of example: subscriptions, in-game currencies, game levels, access to premium content, or unlocking a full version), you must use in-app purchase." No license keys, QR codes, cryptocurrency. | https://developer.apple.com/app-store/review/guidelines/ (3.1.1) | Verified |
| Apple: currency must not expire, restore | "Any credits or in-game currencies purchased via in-app purchase may not expire, and you should make sure you have a restore mechanism for any restorable in-app purchases." | same | Verified. Design: silver never expires; "restore" = re-fetch ownership from the server. |
| Apple: gifting | "Apps may enable gifting of items that are eligible for in-app purchase to others. Such gifts may only be refunded to the original purchaser and may not be exchanged." | same | Verified. It covers items. How it applies to player-to-player auctions paid in silver is NOT addressed in the text read: UNVERIFIED. Ask App Review (Notes or a question in App Store Connect) before the auction feature ships. |
| Apple: loot boxes | "must disclose the odds of receiving each type of item to customers prior to purchase." | same | Verified; not applicable (no randomization). |
| Apple: cash-out / currency transfer between users | No such rule was found in the first 100,000 of 114,384 characters read; the last 14,384 were not read. | same | UNVERIFIED (re-read the tail). We never allow cash-out in any case. |
| Apple: commission | Small Business Program 15% on paid apps and IAP; eligible if proceeds <= USD 1M in the prior calendar year (and current year). The standard rate is not stated on that page (30% from general knowledge, UNVERIFIED here). | https://developer.apple.com/app-store/small-business-program/ | Verified (15%); 30% UNVERIFIED |
| Apple: signed transactions | JWSTransaction: fields `transactionId`, `originalTransactionId`, `appAccountToken`, `productId`, `type`, `revocationDate`, `revocationReason`, `environment`, `bundleId`; ES256 with an `x5c` certificate chain that must chain to Apple's root. | https://developer.apple.com/documentation/appstoreserverapi/jwstransaction | The doc page body was not retrievable; field list is from the tool's general knowledge: UNVERIFIED against the live page. |
| Apple: refund notifications V2 | `REFUND`, `REFUND_DECLINED`, `REFUND_REVERSED`, `CONSUMPTION_REQUEST` (respond within 12 hours with consumption info). | https://developer.apple.com/documentation/appstoreservernotifications/notificationtype | Same: UNVERIFIED (page body not retrievable). |
| Apple: official library | `apple/app-store-server-library-node`: `SignedDataVerifier(rootCertificates, enableOnlineChecks, environment, bundleId, appAppleId)`; you supply Apple root certs; MIT; Node 22+. No mention of Cloudflare Workers/WebCrypto compatibility. | https://github.com/apple/app-store-server-library-node | Verified; Workers compatibility UNVERIFIED (test under `nodejs_compat` or implement chain + ES256 on WebCrypto). |
| Google: Play Billing required | Apps that charge for in-app features, content or services must use Play's billing system; virtual currencies are an example. "In-app virtual currencies must only be used within the app or game title for which they were purchased." "In-app pricing must match the pricing displayed in the user-facing Play billing interface." Randomized items must "clearly disclose the odds". No steering to other payment methods. | https://support.google.com/googleplay/android-developer/answer/9858738 | Verified. "Game title" across iOS and Android: the same game on two platforms is plausibly one title, but this is UNVERIFIED. |
| Google: where Play Billing must NOT be used | Physical goods or services, peer-to-peer payments, "online auctions", tax-exempt donations, online gambling. | same | Verified text. It describes real-money flows between people. Our auction moves silver (a virtual currency bought with Play Billing); no real money goes player to player. Treat as low risk but UNVERIFIED. |
| Google: real-money gambling | Prohibits wagering or staking real money for prizes outside licensed apps; lists as violations "apps that accept or manage wagers, in-app currencies, winnings, or deposits" and games that take money for a chance to win a physical or monetary prize. The page text read did not mention auctions or loot boxes. | https://support.google.com/googleplay/android-developer/answer/9877032 | Verified text; whether a silver-bid auction of cosmetic relics counts: UNVERIFIED. Design facts that keep us away from the policy: no cash-out, no chance outcome (highest bid wins), no prize of real value, silver cannot be redeemed for money. |
| Google: server verification | Send purchaseToken to backend; "purchaseToken is globally unique, so you can safely use this value as a primary key"; verify with `purchases.products:get`; grant only when state is PURCHASED (never PENDING); consume/acknowledge on the backend (unacknowledged purchases are auto-refunded after 3 days); "Don't use orderId to check for duplicate purchases or as a primary key" (promo purchases have none); `obfuscatedAccountId` links the in-app account. | https://developer.android.com/google/play/billing/security | Verified |
| Google: refunds | Voided Purchases API reports canceled/charged-back/refunded purchases; recommends clawbacks, and for spent currency "consider setting the currency balance to negative and limiting app activity and future purchases until the currency balance is positive"; strikes system; temporary purchase disabling. | same | Verified (this is exactly our refund design). |
| Google: products.get endpoint | `GET https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{packageName}/purchases/products/{productId}/tokens/{token}`; scope `https://www.googleapis.com/auth/androidpublisher`; response has `purchaseState`, `consumptionState`, `orderId`, `obfuscatedExternalAccountId`, `acknowledgementState`, `refundableQuantity`. | https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.products/get | Verified (field meanings not defined on that page: read the reference). |
| Google: fees | Page says 15% on the first USD 1M per year and 30% above, plus 15% subscriptions, for "all remaining markets" outside Australia, the EEA, Japan, the UK and the US; for those regions it lists other rates (20% to 25% for other transactions, 10% to 20% in Play programs, subscriptions 10% + 5% billing). | https://support.google.com/googleplay/android-developer/answer/112622 | Verified as read; the rates changed recently: re-read before budgeting. |
| EU: virtual currencies | CPC Network "Key Principles on In-game Virtual Currencies", 21 March 2025: real-money price must be shown (not only in-game currency), cost visible when spending the currency, avoid multiple currencies and forced purchases. Non-binding guidance of how authorities read EU consumer law. Currencies obtainable only through play are excluded; silver is purchasable so it is in scope. | https://esportslegal.news/wp-content/uploads/2025/03/Key-principles-on-in-game-virtual-currencies.pdf and law-firm summaries (Reed Smith, Bird & Bird, Linklaters) via search | Verified via secondary summaries; read the primary PDF before launch. |
| Belgium / Netherlands loot boxes | Randomized paid items are the issue there. We sell none. | not re-fetched | N/A by design |
| D1 free plan | 5 million rows read/day, 100,000 rows written/day, 5 GB storage, 10 databases; resets 00:00 UTC. | https://developers.cloudflare.com/d1/platform/pricing/ | Verified |

Implications used below: (a) IAP only for silver packs, no external purchase links in the app; (b) silver never expires; (c) show real-money price beside silver prices in the EU; (d) refunds can arrive weeks later: negative balance is the intended handling; (e) key store purchases by Apple `transactionId` and Google `purchaseToken`.

## 3. Store receipt validation (server only)
Silver packs are CONSUMABLE products (a few fixed packs, listed in section 6). Items bought with silver are rows in our database, not store products, so there are no non-consumable store products to restore; "Restore purchases" in the UI re-fetches `GET /king/me` (Apple expects a restore path for restorable items; for us all ownership is server-side and automatic after sign-in).

Account binding: purchases are bound to our account, not to the device. `accountStoreToken(accountId, secret)` (in `verifiers.js`) gives a stable UUID-shaped token: the client passes it as Apple `appAccountToken` and Google `obfuscatedAccountId` when starting the purchase; the Worker rejects a receipt whose token does not match the signed-in account (`account_mismatch`). Guest play: purchases require an account (email-code or Google); an anonymous play id is upgraded first.

Apple (StoreKit 2): client sends the signed transaction JWS. The Worker: (1) reads `x5c`, (2) verifies the chain to the Apple root certificate pinned in the Worker bundle (and the leaf's required extension OIDs), (3) verifies the ES256 signature with the leaf key (WebCrypto), (4) checks `bundleId`, `environment == Production` (Sandbox only on a test Worker), `type == Consumable`, no `revocationDate`, `productId` is in our pack list, `appAccountToken` matches, (5) credits silver keyed by `transactionId`, (6) client calls `transaction.finish()` after a 200. Refunds: App Store Server Notifications V2 sent to a Worker route; verify the `signedPayload` the same way; `REFUND` -> `refundDebit`; `REFUND_REVERSED` -> `refundReverse`; `CONSUMPTION_REQUEST` -> answer within 12 hours with consumption info (UNVERIFIED window). Notifications can arrive before the credit: the handler returns a retryable error (`unknown_purchase`) and Apple retries.

Google Play Billing: client sends `productId` + `purchaseToken`. The Worker gets an OAuth2 access token from a Google service account (JWT bearer flow, scope `androidpublisher`; the service account is invited in Play Console API access), calls `purchases.products:get`, requires `purchaseState == 0` (PURCHASED, never PENDING), checks `obfuscatedExternalAccountId`, credits keyed by `purchaseToken`, then calls `purchases.products:consume` on the server. Refunds: poll the Voided Purchases API (cron trigger every 15 to 60 minutes) and/or RTDN via Pub/Sub push to a Worker route.

Secrets (never in the repo): `APPLE_IAP_KEY` (App Store Connect API key .p8 + key id + issuer id, only if calling the App Store Server API), `GOOGLE_SA_JSON` (service account), `ENTITLEMENT_PRIVATE_KEY` (ES256 JWK), `STORE_TOKEN_SECRET`; all Worker secrets (`wrangler secret put`), public key only is shipped to the game and relay. Cost: Worker free plan plus D1 free plan; the store APIs are free (Apple and Google API quotas are far above our volume). Not built here: the real verifiers (the interfaces and fakes are in `verifiers.js`).

## 4. Ledger and ownership schema (migration `0001_king_economy.sql`)
Storage choice: D1. Writes are rare and tiny (a purchase writes about 5 to 20 rows including index writes), and a single global database lets one `batch` be atomic. A Durable Object per account would serialize writes without batches, but then global invariants (unique relic, escrow across two accounts) need a coordinator. D1 it is; each state change is one `db.batch` (atomic), with guard statements instead of interactive transactions.

Tables:
- `ledger` (append-only; triggers forbid UPDATE and DELETE): `id, txnId, accountId, kind, silverDelta, itemId, refId, createdAt, source`, `UNIQUE(refId, accountId)`. Double entry: each operation writes entries in one `txnId` that sum to 0 across accounts, the counterpart being a system account (`system:store` for purchases and refunds, `system:revenue` for spends, `system:grants`, `system:fees`, `escrow:<auctionId>`). Kinds: `purchase_credit | spend | refund_debit | refund_reverse | grant | auction_escrow | auction_settle | gift` (gift reserved, unused).
- `balances`: cache maintained by a trigger on `ledger` insert; rebuildable from the ledger; the invariant check compares both.
- `ownership`: `instanceId, itemId, serial, ownerAccountId, acquiredAt, acquiredVia (purchase|auction|gift|grant), acquiredRef, pricePaid, status (owned|escrow|transferred|revoked)`. Partial unique indexes: one active copy of an item per account; one active holder per `(itemId, serial)`. `transferred` is reserved for a pending gift; completed transfers change `ownerAccountId` on the same instance.
- `ownership_history`: every purchase, list, unlist, auction transfer, revoke (audit trail, supports provenance display "owned by ... since ...").
- `discoveries(accountId, relicId, discoveredAt)`: free, client-reported. The server only unlocks the PURCHASE option and the price display.
- `store_purchases(platform, storeTxnId, ...)`: register of store transactions with `credited | refunded`.
- `account_flags` (created time for trade age, `tradeLocked`, refund strikes), `audit_log`.
- `king_status`, `king_defeats`, `item_state`, `item_destroys`: server-stamped recovery state (sections 10 and 11).

Purchase of a catalog item (`purchaseItem`, `POST /king/purchase`), one atomic batch: (1) insert the `spend` ledger row only if balance >= catalog price, the relic was discovered, the account does not already own it, and supply is not exhausted; (2) insert the `system:revenue` counter entry if (1) happened; (3) insert the `ownership` row with the lowest free serial for limited/unique items; (4) history row. The price is read from the server catalog, never from the client. Idempotent by `requestId` (`refId = buy:<requestId>`). A racing duplicate or a unique-relic race violates a UNIQUE constraint, the batch rolls back whole, and the loser is diagnosed (`unique_taken | sold_out | insufficient_silver | not_discovered | already_owned | account_in_debt`). Tests cover double spend, 4 concurrent requests, 12 accounts racing for 2 limited copies, and a 2-buyer unique race.

Invariants (`checkInvariants`, run in every test): global ledger sum is 0; every txn sums to 0; cached balance equals the sum of entries; no negative escrow account; no item has more active holders than its supply cap. The refund path is the only place a normal account's balance goes negative.

## 5. Relic scarcity: recommendation
Options: (a) one copy per player (everyone can own Caesar's Sword, shown with an edition number); (b) limited editions of N copies, first come first served, serial numbers; (c) UNIQUE (one holder at a time; trading is natural).
Recommendation: a tiered mix, because the owner wants prestigious auctions and also wants the base game and the shop to feel fair.
- NOTABLE relics: unlimited (one per account). About USD 15 to 25 of silver. No auctions needed.
- PRESTIGIOUS relics: limited to 100 copies worldwide with serial numbers `#17/100`; the serial lives on the ownership row. A copy is the resale item.
- LEGENDARY relics (2 in v1: Charlemagne's Crown, the Sword of the Lake): UNIQUE, one holder worldwide. If the holder is refunded or revoked the copy goes back on sale.
Auctions later need NO redesign: an auction is `listForAuction` (status owned to escrow), `escrowBid` (bidder to `escrow:<auctionId>`), `releaseBid` (losers), `settleAuction` (escrow to seller minus fee to `system:fees`, owner change on the same `instanceId`, history row). These primitives exist as pure functions with tests (sum of entries 0, no silver created or destroyed, settle refuses when the buyer did not escrow the amount, when escrow is short or the item is not listed). The auction house itself (listings, bidding rules, timers, UI) is NOT designed or built here.

Trade anti-abuse (applies when auctions ship): minimum account age (default 14 days) and not `tradeLocked`; price floor at 50% and ceiling at 20x of the last sale per item; cooldown of 7 days between a purchase and listing the same copy; each side limited to N trades per week; no silver transfer between accounts except through settle; shared-device/payment fingerprint check by Apple/Google obfuscated ids (Google lets us send `obfuscatedAccountId` for this); full audit trail in `ledger` and `ownership_history`; flagged accounts get `tradeLocked`.

## 6. Silver products and price ladder (PROPOSALS, not product setup)
Silver packs (consumable, no randomization, fixed contents, silver never expires), `king-worker/catalog/silver_packs.json`:
| productId | USD | Silver | Bonus | Silver per USD |
|---|---|---|---|---|
| silver_100 | 0.99 | 100 | 0 | 101 |
| silver_520 | 4.99 | 500 | 20 | 104 |
| silver_1100 | 9.99 | 1000 | 100 | 110 |
| silver_2300 | 19.99 | 2000 | 300 | 115 |
| silver_6000 | 49.99 | 5000 | 1000 | 120 |
| silver_12500 | 99.99 | 10000 | 2500 | 125 |
Price transparency: every price shows silver and an approximate real-money equivalent at the base rate (about USD 1 per 100 silver; EU CPC principle); the pack screen shows the exact local price from the store. Cap: a warning above USD 200 a month per account; no hard cap (the owner wants big spenders supported).

Item ladder (silver):
| Tier | Range | Examples |
|---|---|---|
| Cosmetic common | 150 to 300 | Crimson Cloak 150, Plumed Helm 250 |
| Cosmetic rare | 500 to 900 | Gilded Plate 700 |
| Cosmetic epic | 1,500 to 2,500 | Tourney Harness 2,000; historical identity (El Cid) 2,500 |
| Cosmetic legendary | 4,000 to 6,000 | to be defined with the king doc |
| Legendary Gendarme (top cosmetic appearance) | 6,500 | late-15th-century French gendarme in full plate, barded charger, lance and pennon (compagnies d'ordonnance of 1445 are the historical anchor). Cosmetic. `needs_art_bake` until art exists |
| Relic notable (unlimited) | 1,700 to 2,500 | Alexander's Robe 1,800; Richard's Crown 2,500 |
| Relic prestigious (limited 100) | 7,500 to 9,000 | Caesar's Sword 7,500; Saint George's Spear 9,000 |
| Relic legendary (unique) | 30,000 | Charlemagne's Crown; Sword of the Lake |
| Flagship ship | 12,000 | Great Carrack, one per player, later expansion |

## 7. API (Worker routes; not deployed; all 404 while `silver_economy` is OFF)
Auth: `Authorization: Bearer <session token>` from the account service (email code or Google). Every state-changing request carries a client-generated `requestId` (UUID); the same `requestId` returns the original result. Errors: `{ok:false, error:<code>}` with HTTP 400 (bad input), 401 (auth), 402 (insufficient_silver), 403 (account_in_debt, not_discovered, not_for_sale), 404 (feature off, unknown item), 409 (already_owned, sold_out, unique_taken, request_id_reused, conflict_retry), 429 (rate_limited).
| Route | Body | Response |
|---|---|---|
| `GET /king/me` | | `{balance, inDebt, items:[{instanceId,itemId,serial,status}], king:{recoverUntil,defeatCount,lastDefeatAt}, ships:{<instanceId>:{availableAfter,repairCostGold}}, token}` |
| `POST /king/discover` | `{relicId}` | `{ok, relic:{id,name,priceSilver,supply}}` (rate limited, 20 a day) |
| `POST /king/purchase` | `{itemId, requestId}` | `{ok, instanceId, serial, balance}` |
| `POST /store/redeem` | `{platform, receipt, requestId}` | `{ok, balance}` after verification |
| `POST /store/apple-notify`, `POST /store/google-rtdn` | store payloads | refund/reversal handlers (verified signatures only) |
| `GET /king/catalog` | | versioned catalog JSON with prices (no secrets) |
| `POST /internal/defeat`, `POST /internal/ship-destroyed` | resolver only (service binding, not public) | stamps `recoverUntil` / `availableAfter` |
| later | `/auction/*` | out of scope |
Entitlement token: ES256 JWT-shaped, 24 h TTL, claims `sub, iat, exp, items[], ih (hash of items), premiumLocked (debt), recoverUntil, v`. Signed by the Worker private key; the game and the multiplayer relay verify with the PUBLIC key only, offline, without a round trip per match; lobbies send the token in `ready.info`. Sim effects are normalised per the king doc; ranked ignores any effect that is not `rankedEnabled`.

## 8. Fraud and abuse
| Threat | Defence |
|---|---|
| Edit local save to add items or silver | Save stores only loadout preferences and discovery flags; ownership comes from the server and the token; unknown items are ignored |
| Restore an old cloud save to get silver back or duplicate an item | The server is the truth; the save holds no balance; spends are ledger rows with unique `requestId` |
| Replay a receipt | `UNIQUE(refId, accountId)` and `store_purchases` primary key on `(platform, txnId)`; replay returns `idempotent` |
| Use someone else's receipt | `appAccountToken` / `obfuscatedAccountId` must match the signed-in account; `purchase_bound_to_other_account` |
| Forged receipt | Chain-verified JWS (Apple), Google API lookup over HTTPS with our service account |
| Sandbox receipts in production | `environment` must be Production |
| Pending / cancelled Google purchases | Grant only on `purchaseState == 0` |
| Refund after spending (chargeback fraud) | Debit always applies, balance goes negative, spending and new purchases blocked (`account_in_debt`), token marks `premiumLocked`, strike counter; policy for repeat strikes: temporary purchase block, then trade lock (owner decision); fully reversed on `REFUND_REVERSED` |
| Double spend by concurrency | Guarded single-statement spend + UNIQUE constraints; tests with parallel requests |
| Unique relic race | Partial unique index; one winner, the loser keeps its silver |
| Fake discovery to see prices | Discovery only unlocks the purchase option (price shown anyway in the shop for already known relics); rate limited |
| Account farming for trades | account age, tradeLocked, caps, cooldown (section 5) |
| Wash trading / laundering through gifts | no silver gifting; item transfer only through audited settle; price floors; per-pair limits |
| Compromised relay | verifies with a public key only |
| Insider or bug that corrupts balances | append-only ledger (triggers), double entry, invariant check job (run daily by cron, alert on any problem) |
| Selling silver or items for cash outside the game | terms of use; no cash-out path in the game; trade lock on detection |

## 9. Refund flow
1. Apple `REFUND` or Google voided purchase arrives (verified).
2. `refundDebit(platform, storeTxnId)`: marks the purchase `refunded`, writes `-silver` to the player and `+silver` to `system:store`, adds a strike, logs it. Idempotent.
3. If the player already spent it, the balance is negative (`inDebt:true`): purchases and spends are blocked, `GET /king/me` and the token say `premiumLocked`; the UI explains it in one sentence. Owned items are NOT silently revoked (cosmetic use may continue offline from the cache); the debt is cleared by buying a pack. Owner decision (not blocking): after 30 days of unresolved debt, a manual or scripted `revoke` of the most recent premium instances to settle the debt.
4. `REFUND_REVERSED`: `refundReverse` restores the silver.
5. Consumable refunds respect Apple's rule "gifts may only be refunded to the original purchaser".

## 10. Defeat and recovery integrity
Owner rule: the king is never permanently dead. At 0 HP he is wounded and recovers at his castle/capital after a cooldown (default 60 s, configurable `KING_COOLDOWN_MS`). Never sold: no silver sink for revive or timer skips; repeated defeat is never a recurring payment; purchased armor, mounts, weapons, identities and relics are never lost on defeat.
Authoritative part:
- Server-stamped events: a defeat resolved by the server-side raid resolver or any shared-world/multiplayer interaction calls `reportDefeat(accountId, refId, now)` (internal route). The Worker stamps `king_status.recoverUntil = max(old, serverNow + cooldown)`, `defeatCount + 1`, `lastDefeatAt`. Idempotent per resolver event id (`king_defeats`).
- `GET /king/me` returns `recoverUntil`, `defeatCount`, `lastDefeatAt`; the client cannot clear them; the database trigger rejects any decrease.
- Merge rule everywhere (save restore, device switch, offline return): `recoverUntil = max(local, server)` (`mergeRecoverUntil`). Remaining time is computed against server time when online (`recoveryRemainingMs(recoverUntil, serverNow)`), so rewinding the device clock gains nothing online.
- Single-player/offline contract for the king agent: the king system keeps TWO deadlines, a game-time deadline and a wall-clock deadline, and the king is available only when BOTH have passed; the wall-clock deadline is guarded with a monotonic clock (if the wall clock moves backwards, use the larger of wall time and the last seen time plus elapsed monotonic time). The cloud-save envelope stores both deadlines; on restore the later of each wins; an older save can never reduce the remaining cooldown. On going online the client sends nothing authoritative; it merges `max(local, server)` from the token/me response.
- Offline limitation, stated honestly: a purely offline single-player player who edits the system clock and the save can skip a local cooldown; that only affects their own single-player game and costs the economy nothing (no silver is involved). Shared-world effects are only ever resolved by the server.
- Tests: `defeat and recovery: server stamps, idempotent, an old save can never shorten the cooldown` and `defeat and ship destruction never lose purchases and never cost silver`.

## 11. Flagship (silver-only, later expansion)
Catalog `ship_flagship_great_carrack` (kind `mount`, shipKind `ship`): a large period warship modelled on Henry Grace a Dieu ("Great Harry"): launched 13 June 1514 at Woolwich, about 1,000 tons burthen (some accounts 1,500), 43 heavy and 141 light guns at first, 700 crew (verified 2026-11-22, https://en.wikipedia.org/wiki/Henry_Grace_%C3%A0_Dieu, a secondary source: re-check against a primary or museum source before public copy). Alternative: Grace Dieu of 1418 (Henry V), not verified here. 1514 is before the game's 1600 cutoff.
Rules identical to other premium items: one per player, bought once with silver, permanent, shown in the Royal Treasury, not tradable at first, never lost on defeat or sinking. `forSale:false` and `artStatus:'needs_art_bake'` until the art exists; the shop shows "Coming soon" (`purchaseItem` returns `not_for_sale`; a test covers this).
If the flagship is destroyed (owner clarification): the king is wounded and recovers under the normal rules (section 10); the ownership row STAYS `owned`; only game state changes: `item_state.availableAfter` (server-stamped in shared contexts, same integrity rules, monotonic, merged with `max`) and `repairCostGold` (earned GOLD, paid after the cooldown). Silver is never charged for repair or revive and the same flagship is never re-bought (`already_owned`). Catalog proposal values: cooldown 10 minutes, repair 2,500 gold. API: `ships:{instanceId:{availableAfter,repairCostGold}}` in `/king/me`; function `reportShipDestroyed`.
Later silver proposals (not built, not priced beyond the two sample skins): royal sail designs, decorative hulls and figureheads, royal cabins, historical ship appearances, royal naval banners, flagship armor and decorations. All cosmetic, bought with silver, requiring ownership of the flagship.

## 12. Client cache, save and cloud save
- The save (and the cloud-save envelope, `docs/CLOUD_SAVE.md` in progress) stores only: loadout PREFERENCES (which item ids to wear), relic discovery flags, and the two recovery deadlines. `pe_king.treasury` is a cache of the last `GET /king/me`, marked "verifying" until refreshed.
- Offline: last known ownership shown read-only; cosmetic use from the cache is allowed; purchases require online; effects not honoured in multiplayer without a valid token.
- Cloud save restore never touches silver or ownership; those are always re-fetched. Cross-device: sign in, `GET /king/me`. Cross-platform: silver is account-bound; allowed while bought through each store's IAP (cross-title question for Google: UNVERIFIED, section 2).
- Taxes and VAT: handled by the stores as merchants of record (UNVERIFIED for every market; the stores publish this in their agreements).

## 13. Free-tier cost estimate (D1 and Workers free plans)
Per silver pack purchase: requests about 2 (redeem, me); subrequests 1 to 2 (store API); rows written about 4 (store_purchases, 2 ledger, balances upserts via trigger x2) which is about 10 with index writes if indexes are counted. Per item purchase: requests 1 to 2; rows written about 7 (2 ledger, 2 balances, ownership, history, audit) about 18 with indexes. Assume per payer per month: 3 packs and 6 items: 30 + 108 = about 140 written rows; reads: 30 launches x about 12 rows = about 360 rows. Per 1,000 payers per month: about 140,000 rows written (about 4,700 a day against the 100,000 a day free limit) and about 360,000 rows read (against 5 million a day). The free write limit therefore holds up to roughly 20,000 paying players, long after revenue pays for the paid plan (USD 5 a month Workers paid plan; D1 paid limits are far larger). Estimates, not measurements: confirm with `wrangler d1` metrics on a staging database.

## 14. Privacy and store-form deltas
See `docs/PRIVACY_UPDATES_NEEDED.md` section 5 (added with this change): purchase history and account ids, Apple "Purchases > Purchase History" and "Identifiers > User ID", Google Data safety "Purchase history" and "User IDs". Retention: ledger kept as long as the account exists plus 7 years for tax and refund disputes (to confirm with an accountant); delete-account removes account links but keeps anonymized ledger rows. Payment details are never received.

## 15. Not done and risks
Tests run on node:sqlite (SQLite 3.4x semantics); the SQL uses D1-compatible `?N` parameters, triggers and a single `batch` per operation, but it has NOT been run against D1 or `wrangler dev` yet: do that (local D1, `wrangler d1 migrations apply --local`) before any deploy. D1 binds each statement's parameters separately and may reject extra unused parameters; the statements were written so every statement receives exactly its max index, but verify.
Real Apple/Google verification code, the account service integration, Worker routes (`index.js`), the auction house, cron jobs, KING_SYSTEM.md reconciliation (not in HEAD), store product creation, terms of use text, a legal review of auctions (Apple and Google), and the primary-source re-read of the items marked UNVERIFIED.
