# Recruit Your Army: owner setup (nothing below has been done)

Phase 5 ships the referral foundation **dark**: Worker + D1 code, client screens, tests. Nothing is deployed, no remote migration was run, no associated domain was enabled, no build was made. This file lists exactly what you do, in order, and what must be true before the flag is turned on. Design and policy: `docs/RETENTION_PLAN.md` sections 3, 5, 6; privacy: `docs/PRIVACY_UPDATES_NEEDED.md`.

## 0. What exists
| Piece | Where |
|---|---|
| Worker + D1 migration + tests | `referral-worker/` (`wrangler.toml` has PLACEHOLDER ids) |
| Client (button, screen, share, promo, match reporting) | `ios/WebGame/referral.js`, one `<script>` line in `index.html` |
| Link templates | `docs/referral-templates/` (AASA, assetlinks, `_redirects`, `_headers`), landing page `web/invite/index.html` |
| Tests | `node --no-warnings referral-worker/test/referral.test.mjs`, `python3 tests/test_referral_ui.py` |

## 1. Deploy the Worker and D1 (Cloudflare account `iamrapidrocket`)
```
cd referral-worker
npx wrangler d1 create medieval-ages-play
#   copy the printed database_id into wrangler.toml (replace 00000000-...)
npx wrangler d1 migrations apply medieval-ages-play --remote
npx wrangler secret put ADMIN_KEY        # long random string; admin endpoints, header x-key
npx wrangler secret put NET_PEPPER       # 32+ random characters; salt of the network hash. Never reuse ADMIN_KEY
npx wrangler deploy
```
Optional free Rate Limiting binding: it is already declared in `wrangler.toml` (`RL`, namespace_id placeholder `1001`); pick any unused number. Without it the D1 counters still limit.
Check: `curl https://medieval-ages-play.<your-subdomain>.workers.dev/v1/referral/config` answers `{"enabled":false,...}` and `.../v1/referral/me` answers `disabled`.
If the Worker URL differs from `https://medieval-ages-play.iamrapidrocket.workers.dev`, change `DEFAULT_API` at the top of `ios/WebGame/referral.js` before building.
Cost: Workers free plan (100,000 requests/day) and D1 free plan are enough for the first thousands of players; no paid service is used.

## 2. Turn it on (only after section 6 is satisfied)
Server switch (kill switch, one line): `npx wrangler d1 execute medieval-ages-play --remote --command "UPDATE config SET v='1' WHERE k='referral_enabled'"` (set `'0'` to stop everything at once).
Reward: `UPDATE rewards SET enabled=1, item_id='<dlc id>' WHERE reward_id='civ_dlc_placeholder'` (or insert a new row via `POST /admin/reward`). A reward with `enabled=0` is invisible and never granted; turning it on later also grants it to everyone who already has 5 verified recruits.
Client switch: the Phase 1 remote config flags `referral_ui` (button, screen) and `referral_promo_card` (one-time card). Both default to `false`. `referral.js` reads them through `PE_CFG.flag()` (Phase 1, `ios/WebGame/remoteconfig.js`) and re-checks on `PE_CFG.onChange`; `window.PE_FLAGS_LOCAL` is only a dev/test override. To flip them, set `referral_ui` (and `referral_promo_card`) to `1` in the stats Worker's `config` table (see docs/RETENTION_PHASE1.md): the app picks it up within 6 hours, never on a first launch.
Add the reward to the client catalog, otherwise the app shows no reward line and no Claim button: `window.PE_REFERRAL_CATALOG = { civ_xxx: { title: { en: 'the Holy Roman Empire', es: 'el Sacro Imperio' } } }` (the catalog ships empty by design).

## 3. Universal links and app links (needs your credentials; not enabled anywhere)
Link format: `https://medieval-ages.pages.dev/invite/<CODE>` (a custom domain is more durable: associated domains are tied to the host).
1. Copy the templates into the site: `docs/referral-templates/apple-app-site-association` -> `.well-known/apple-app-site-association` (no extension, served as JSON); `assetlinks.json` -> `.well-known/assetlinks.json`; `_redirects` and `_headers` merged into the Pages root; `web/invite/` stays as it is. `scripts/pages_add_landing.sh` and `web/deploy_pages.sh` do not copy these yet: add the copy lines when you deploy (deploying the site is your call).
2. **Apple**: in the Apple Developer portal, enable *Associated Domains* on the App ID `com.nathanaelguitar.medievalages` (team `YPHP5T7N84`), regenerate the iOS provisioning profile, add the entitlement `com.apple.developer.associated-domains = applinks:medieval-ages.pages.dev` to a new iOS entitlements file (the iOS target has none today; xcodegen: `release/project.yml`), build, test on a device. The AASA file must be reachable at `https://medieval-ages.pages.dev/.well-known/apple-app-site-association` with no redirect. Whether the `pages.dev` host works for AASA is **not verified** here: test it, otherwise use a custom domain.
3. **Android**: in Play Console open App integrity / App signing and copy the **SHA-256 certificate fingerprint of the app signing key**; replace the placeholder in `assetlinks.json`. Add to `AndroidManifest.xml` an intent filter on `MainActivity`: action VIEW, categories DEFAULT + BROWSABLE, `android:autoVerify="true"`, data scheme https, host `medieval-ages.pages.dev`, pathPrefix `/invite/`. Hand the opened URL to the page (`window.OE_LAUNCH_REF = '<CODE>'` before the page script, or dispatch `oe-launch-ref` with `detail = '<CODE>'`).
4. **Play Install Referrer** (code arrives after a Play install): add `com.android.installreferrer:installreferrer:2.2` to `android/app/build.gradle.kts`, read the referrer once at first run, extract `ref=<CODE>` and hand it over like above. The landing page already appends `&referrer=ref%3D<CODE>` to the Play link. Declare it in the Data safety form.
5. iOS has no deferred deep link by design (no clipboard reading, no fingerprinting): a friend who installs from the App Store types the code shown on the landing page. The page parses `?ref=CODE`, `#ref=CODE` and `/invite/CODE` for the web build too.
The JS side is done (`parseRef`, `window.OE_LAUNCH_REF`, the `oe-launch-ref` event); the native hand-over lines in 3 and 4 are the part that needs your accounts and a build.

## 4. Share sheet on the native shells
The page uses `navigator.share` and falls back to copying the link. Safari and many WebViews support it; if the iOS WKWebView or the Android WebView on a device does not, the player gets "Link copied". A native bridge (`UIActivityViewController`, `Intent.ACTION_SEND`) is the plan's later `share(text,url)` contract: not built here (no native code was touched).

## 5. Reward redemption (today: server entitlement only)
`PE_REFERRAL.redeemReward(id)` records the claim on the server and shows "Reward unlocked", only for ids in the client catalog. The DLC itself does not exist yet, so nothing is unlocked in the game. Apple's route (a free offer code for a real non-consumable IAP, redeemed through StoreKit, iOS 16.3+) needs App Store Connect and is a later step; the call goes inside `redeemReward` before the claim is recorded (see RETENTION_PLAN 6.8).

## 6. Before you turn the flag on (blockers, from the plan)
1. The premium civilization exists and can be bought by IAP / Play Billing, and the reward is real (RETENTION_PLAN section 3: showing the offer before that is not allowed; "coming soon" without a promise is fine).
2. Ask App Review in writing about a referral-unlocked DLC (guidelines 3.1.1 "own mechanisms", 5.6.3 "referrals to your app") and describe the programme in App Review Notes. Google: referral for the same app is not addressed by the policy pages read on 2026-11-21 (risk R-G); consider asking Play support.
3. Update `ios/WebGame/privacy.html`, `ios/PrivacyInfo.xcprivacy`, the App Store Connect labels and the Play Data safety form in the same release (`docs/PRIVACY_UPDATES_NEEDED.md` sections 1-5): anonymous invite ID, invite code, match start/finish times, a salted network hash kept for 7 days, platform and version. The current policy sentence "We do not receive your IP address" is no longer accurate for this Worker (it reads the address to make the hash; it never stores it). Change it in the same release.
4. A rewarded recruit never depends on push, tracking, reviews or ratings: the code has no such path and no review wording.
5. Hardening still open (plan phase 6): App Attest / Play Integrity at registration. Until then one person with many devices or a script can register installs; the network, velocity and one-sitting rules plus the admin review are the defence.
6. Decide the earned-currency name (the in-match "gold" collides with the plan's meta-currency); the ledger uses `earned` / `premium`.

## 7. Operating it
Held recruits: `curl -H "x-key: $ADMIN_KEY" https://<worker>/admin/referral/held`; approve or reject with `POST /admin/referral/review {"recruit_iid":"...","action":"approve"|"reject"}`.
Fraud after the fact: `POST /admin/entitlement/revoke {"iid":"...","reward_id":"..."}` (a revoked entitlement is not granted again).
Tune any number: `POST /admin/config {"k":"max_per_net","v":3}` (keys in `DEFAULTS`, `referral-worker/src/util.js`).
Delete one player's data (privacy request): delete rows keyed by the install id from `ledger`, `entitlements`, `matches`, `referrals` (both columns), `referral_codes`, `installs` (the ledger is append-only by trigger: drop the trigger first inside the same maintenance session, then recreate it from the migration).
