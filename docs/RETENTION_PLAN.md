# Medieval Ages: Retention, Referral and Store Plan (Phase 0: audit, policy verification, plan)

Status: PLAN ONLY. No game or backend code was changed. Written 2026-11-21 against branch `feature/telemetry-retention` (HEAD 83a5ffea). Source brief: `docs/prompts/RETENTION_REFERRAL_BRIEF.md`. Nothing here may be published, submitted or released without the owner's approval. Companion file: `docs/PRIVACY_UPDATES_NEEDED.md`.

Reading note on evidence. Policy text below was fetched from official pages on **2026-11-21**. Where a fetch returned only a page title (Apple's JS-rendered documentation often does), the point is marked **[not verified from the page]** and must be re-read by a human in a browser before it is relied on. Nothing is answered from memory without that mark.

---

## 1. Audit: what exists today

### 1.1 Telemetry (PET) and backend
| Item | Finding |
|---|---|
| Client | `PET` IIFE in `ios/WebGame/index.html` (~line 663). `PET_URL = https://medieval-ages-stats.iamrapidrocket.workers.dev`. Install id `pe_iid` = 16 random hex chars in **localStorage** (not Keychain/Keystore; lost if web storage is cleared). `pe_first` gives `day`. Events queued, flushed with `sendBeacon` (text/plain, no preflight). Toggle `pe_tel` = on/off ("Share anonymous stats", pause menu). |
| Consent state | Opt-out (default on, toggle in pause menu). Feedback and email signup ignore the toggle (explicit send). No first-run consent screen. |
| Events | Worker allowlist `NAMES`: open, start, tut, tut_end, end, camp_end, bg, err, intro, fb_open, first, camp_start, menu, contact, order. `intro` is stale (film removed). No events yet for review, push, subscription, referral, DLC. |
| Errors | `err` event, max 5 per session, de-duplicated, message up to 400 chars + line. |
| Worker | `telemetry-worker/src/index.js` (79 lines) + `admin.js` (private dashboard, `x-key` = `ADMIN_KEY` secret). Routes: `POST /` (events), `POST /feedback` (max 5/iid/day), `POST /notify` (email on/off), `GET|POST /admin*`. CORS `*`. Request IP/headers are never read. Daily cron deletes events/feedback older than 12 months. |
| Schema (`schema.sql`) | `events`, `feedback`, `subscribers(email PK, at, plat, lang)`. D1 only. |
| Bindings (`wrangler.toml`) | Worker `medieval-ages-stats`, D1 `DB` (id 17a1a612-...), cron `17 3 * * *`. **No KV, R2, Queues, secrets other than `ADMIN_KEY`.** Deployed (README header "NOT deployed" is stale; memory notes say live since 2026-11-11). |
| Tests | `telemetry-worker/test.mjs` (plain node asserts, mock D1). Run: `node telemetry-worker/test.mjs`. |
| README | Query examples refer to Analytics Engine, which is no longer the backend (D1 is). Stale. |

Weaknesses found that matter for this work:
1. `/notify` has **no email verification**: anyone can subscribe someone else's address, and anyone can DELETE any address (`on:0`) by knowing it. No consent timestamp, no confirmation token, no unsubscribe token.
2. No sender, domain, or mail provider exists, so nothing can be sent yet.
3. The privacy policy promises "We do not receive your IP address". IP-based abuse limits (referrals) therefore need either a non-persisting rate limiter or a policy change (see PRIVACY_UPDATES_NEEDED.md).
4. The 64-bit client-chosen install id is unauthenticated: any client can write events for any iid. Fine for analytics; unacceptable for entitlements.
5. "Gold" already exists in the game as an in-match resource (`gold` mines, `plg` HUD pill). The brief's meta-currency "Gold" collides with it. Recommend a distinct name for the earned meta-currency (for example "Crowns") or the UI will confuse the two. Product decision for the owner.

### 1.2 Feedback, contact, settings UI
- Pause menu (`#pauseOv`): Resume, Sound/Music sliders, Replay tutorial, Full screen, **Send feedback** (`pmFb`), **Share anonymous stats** (`pmTel`), Language, Privacy Policy and Support links (opened through the `openURL` bridge, host allowlist medieval-ages.pages.dev), Main menu, Resign. Buttons are `hidden` until `PET.has`.
- Feedback card `#fbOv`: five stars + 8 fixed reason tags + 500-char note, posted to `/feedback` only on Send. Auto-opens after matches (max 3 per install, never again once sent; `fbAuto`).
- Email card `#nfOv` behind the main-menu "Coming soon" card (`mmSoon`): email + 13+ consent checkbox + "Remove my email".
- Main menu (`#mainMenu`): Continue, Campaign, Skirmish, Learn to Play, Coming soon, links row (Feedback, Language, Music). First launch skips the menu and drops straight into Stirling Bridge (`pe_first_run` logic, line ~653).

### 1.3 Push notifications
**Nothing exists.** `grep` for APNs, FCM, Firebase, UNUserNotificationCenter, POST_NOTIFICATIONS across `ios/ android/ macos/ release/ telemetry-worker/` finds no code. iOS target has no entitlements file (only the Mac target has `MedievalAges.entitlements`: sandbox + network.client). Android manifest declares no permissions and one activity (MAIN/LAUNCHER). No Firebase or Google Services plugin in `android/app/build.gradle.kts`. The CanopyChat apps have push but are a different codebase and credentials; nothing is reusable from this repo.

### 1.4 Native review code (already shipped in v1.1+)
- iOS `ios/OEWebGame.m` `requestReviewOncePerVersion`: `SKStoreReviewController requestReviewInScene:`, guarded to once per `CFBundleShortVersionString` (UserDefaults `pe_review_prompted_version`), only when the scene is foreground-active.
- macOS `macos/OEMacWebGame.m`: same, `requestReview`, key window and active app required.
- Android `MainActivity.kt`: Play In-App Review (`com.google.android.play:review-ktx:2.0.2`), once per version (`KEY_REVIEW_VERSION`), only when resumed.
- Page triggers: after a skirmish win at level >= 2 (1.5 s after the Victory card, `end()` ~line 2119) and after a campaign win from the second win on (`reviewAsk`, ~line 6568, 1.2 s after the result card). The feedback card waits its turn (`fbAuto`) when a review is requested.
- Gaps against the brief: no defeat/rage suppression beyond "wins only"; no minimum days/sessions; the feedback card shows **a 5-star control right next to a native review request** (see blockers: 5.6.1 risk); no "Rate the game" link in Settings.

### 1.5 Share sheet
None. No `UIActivityViewController`, `NSSharingServicePicker`, `Intent.ACTION_SEND` or `navigator.share` anywhere. The only outbound bridge is `openURL` (https, host allowlist). A share bridge is NEW work on all three hosts.

### 1.6 Deep links, associated domains, app links
- iOS `release/Info.plist`: no URL types, no associated domains; no entitlements file for the iOS target.
- Android manifest: no VIEW/BROWSABLE intent filters, no `autoVerify`. A `<queries>` entry exists for https VIEW (package visibility only).
- Domains in use: `https://medieval-ages.pages.dev` (Cloudflare Pages, deployed by `web/deploy_pages.sh`, pretty URLs /play /privacy /support; `nathanaelguitar.github.io` only redirects), `medieval-ages-stats.iamrapidrocket.workers.dev` (Worker). No custom domain is documented. `web/deploy_pages.sh` builds from `git archive` of `ios/WebGame` + `scripts/pages_add_landing.sh`; a `.well-known/` folder and `_headers` for AASA/assetlinks would have to be added there.

### 1.7 Accounts and identity
**There is no player identity.** Only the local random `pe_iid` (telemetry). Save data is local (`pe_*` localStorage, `SAVE_V1.md`). The CanopyChat accounts Worker (email-code accounts) is a different product with a different bundle; reuse options, for later only: (a) copy the email-code login pattern into this Worker if real accounts become necessary (needed for cross-device Silver and cross-platform purchases), (b) do **not** share its user table or domain (brand, privacy policy and Apple developer-team separation).

### 1.8 Mac intro regression
- Reference: `macos/main.m` `playIntro` (lines 105-107): `[NSBundle.mainBundle URLForResource:@"intro" withExtension:@"mp4" subdirectory:@"open-empire-mobile"]`. The Mac bundle's `open-empire-mobile` is a symlink to `../ios/WebGame` (`release/open-empire-mobile -> ../ios/WebGame`).
- Missing file: `ios/WebGame/intro.mp4`, deleted in commit 65ff61b2 ("intro film removed"). It still exists in history (`git log --diff-filter=D`).
- Reproduction (static analysis only; no Mac build was run in this phase): **not reproducible at HEAD.** Commit 3dad69fa ("macOS host: open straight on the game ... build 10", 2026-11-14) changed `applicationDidFinishLaunching` to call `[self.webGame introFinished]` directly, so `playIntro` is never called. Even if it were, line 107 falls back to `introFinished` when the URL is nil, so the app would not hang. `OEMacWebGame` injects `OE_NATIVE_INTRO=true; OE_MAC=true` and fires `oe-intro-done` from `didFinishNavigation` because `introDone` is YES, so title music starts. The report that "Mac still expects intro.mp4" (2026-11-14 note) predates 3dad69fa; also `main` has no `macos/` directory at all.
- Residual dead references: `playIntro`, `OEMacIntroView.{h,m}` (still listed in `release/project.yml` Mac sources), the `intro` entry in the Worker's `NAMES`, CSS `#introOv/#introVid/#introSkip` in `index.html`, `introOv` hide calls in `roam.js`, `village.js`, `save.js`, and `IntroFilm` in the Android shell (comment says "kept unused").
- Recommended fix (for the other agent): keep behaviour, delete dead code (`playIntro`, `OEMacIntroView` from `project.yml`, stale CSS), add a Mac smoke check "app reaches title with no intro.mp4 in the bundle". Effort 1 h. Verify on an actual build before closing; if a build from before 3dad69fa is what the owner saw, the fix is already present.

### 1.9 Versions and release state
- `release/project.yml`: MARKETING_VERSION **1.2.1**, build **13**, iOS target `com.nathanaelguitar.medievalages`, Mac target same bundle id (universal purchase), team YPHP5T7N84; deployment targets iOS 15 / macOS 13.
- Android: `versionName 1.2`, `versionCode 10200`, minSdk 26, targetSdk 36, `applicationId com.nathanaelguitar.medievalages`.
- Docs do not state live App Store / Play status. Memory notes: iOS 1.1 (build 9) submitted 2026-11-14 with auto-release; Android 1.1 aab built, Play upload pending as of 2026-11-14; site says the game is out on both stores (commit 968339d6 on main). **Confirm live versions in App Store Connect and Play Console before choosing the next version number** (build numbers are shared between iOS and Mac).
- The working tree has other agents' uncommitted edits (index.html etc.); this Phase 0 commit contains only the two docs.

### 1.10 Privacy documents
- `ios/WebGame/privacy.html` (last updated 2026-11-11): covers anonymous stats, feedback, optional email, on-device storage, Apple/Google rating prompts, Cloudflare hosting, children (13+ for email). Says: "no accounts", "we do not receive your IP", "Apart from the anonymous usage statistics above, the iPhone and Android apps load nothing from the web."
- `ios/PrivacyInfo.xcprivacy`: tracking false; collected: ProductInteraction + OtherDiagnosticData (not linked, analytics); required-reason APIs FileTimestamp C617.1, SystemBootTime 35F9.1, UserDefaults CA92.1. **Does not declare email, feedback text (Other User Content) or any identifier**, although memory says ASC label was updated by hand with Other User Content. Keep the manifest and the ASC label in sync.
- Store-listing docs: none besides `docs/STORE_ASSET_DELIVERY.md` (asset packs) and `docs/CONTENT_HANDOFF.md` (marketing; support email consulting.nathanael@gmail.com).

---

## 2. Verified policies (read 2026-11-21)

| # | Topic | Source URL (date read 2026-11-21) | What it says (quoted/paraphrased) | Notes |
|---|---|---|---|---|
| A1 | Apple: custom review prompts banned, use the API | https://developer.apple.com/app-store/review/guidelines/ , 5.6.1 | "Use the provided API to prompt users to review your app ... and we will disallow custom review prompts." | Fetched in full. |
| A2 | Apple: discovery fraud incl. referrals | same, 5.6.3 | "Manipulating any element of the App Store customer experience such as charts, search, reviews, or referrals to your app erodes customer trust and is not permitted." | Aimed at developer manipulation; a user-invite programme is not named, but this is the sentence a reviewer could cite. Treat as risk R-A. |
| A3 | Apple: incentives for reviews | same, Intro and section 3 text | "If we find that you have attempted to manipulate reviews, inflate your chart rankings with paid, incentivized, filtered, or fake feedback ... we will take steps ... which may include expelling you from the Apple Developer Program." | Never reward reviews or ratings. |
| A4 | Apple: no forced store actions; in-app incentives allowed | same, 3.2.2(x) | "Apps must not force users to rate the app, review the app, download other apps, or other store-related actions in order to access functionality, content, or use of the app. Apps may otherwise incentivize users to take specific actions within apps (such as by completing a level or watching an ad)." | Supports an optional, non-blocking referral bonus. |
| A5 | Apple: unlocking requires IAP; no own mechanisms | same, 3.1.1 | "If you want to unlock features or functionality within your app, (by way of example: subscriptions, in-game currencies, game levels, access to premium content ...), you must use in-app purchase. Apps may not use their own mechanisms to unlock content or functionality, such as license keys, augmented reality markers, QR codes, cryptocurrencies ..." | Core of the referral-DLC question. |
| A6 | Apple: purchased currency | same, 3.1.1 | "Any credits or in-game currencies purchased via in-app purchase may not expire, and you should make sure you have a restore mechanism for any restorable in-app purchases." | Drives "no consumable Silver without identity" (section 7). |
| A7 | Apple: gifting, loot boxes, vouchers | same, 3.1.1 | Gifting of IAP-eligible items allowed; "loot boxes ... must disclose the odds ... prior to purchase"; vouchers/coupons redeemable for digital goods can only be sold via IAP. | Relics must not be random-for-purchase without odds. |
| A8 | Apple: subscriptions must not need social posts | same, 3.1.2 | "...without performing additional tasks, such as posting on social media, uploading contacts, checking in to the app a certain number of times, etc." | Subscription-specific; use as a signal that Apple dislikes social-task gating of paid features. Referral must never be the only way to get a paid thing. |
| A9 | Apple: push | same, 4.5.4 | "Push Notifications must not be required for the app to function ... should not be used for promotions or direct marketing purposes unless customers have explicitly opted in to receive them via consent language displayed in your app's UI, and you provide a method in your app for a user to opt out." | Need in-app consent copy + in-app opt-out for marketing-type pushes (DLC, campaigns). |
| A10 | Apple: do not require push/tracking for rewards | same, 5.1.2(i) | "Your app may not require users to enable system functionalities (such as push notifications, location services, tracking) in order to access functionality, content, use the app, or receive monetary or other compensation ..." | Referral reward must not depend on push permission. |
| A11 | Apple: consent for data collection | same, 5.1.1(ii) | "Apps that collect user or usage data must secure user consent for the collection, even if such data is considered to be anonymous ... easily accessible way to withdraw consent." | Current opt-out analytics toggle is arguably weaker than this; see PRIVACY file. |
| A12 | Apple: tracking definition (ATT) | https://developer.apple.com/app-store/user-privacy-and-data-use/ | Tracking = "linking user or device data collected from your app with user or device data collected from other companies' apps, websites, or offline properties for targeted advertising or advertising measurement purposes" or sharing with data brokers. | Referral codes linked only to our own first-party data are not tracking; no IDFA, no ATT prompt needed. Do not send the install id to third-party ad networks. |
| A13 | Apple: review API limit | https://developer.apple.com/documentation/storekit/requesting-app-store-reviews.md | "the system displays the review prompt to a user a maximum of three times within a 365-day period"; "Avoid requesting a review as the result of a user action"; avoid at launch; people can disable review requests entirely; manual path via `https://apps.apple.com/app/id<ID>?action=write-review`. | The numeric limit comes from the fetched .md page. |
| A14 | Apple: offer codes replace IAP promo codes | https://developer.apple.com/news/?id=gf6mgrs6 and https://developer.apple.com/help/app-store-connect/manage-in-app-purchases/create-offer-codes-for-in-app-purchases/ | Offer codes now cover consumable, non-consumable and non-renewing; "free or discounted"; "starting March 26, 2026, you'll no longer be able to create promo codes for In-App Purchases". Limits: 10 active offers, 1 million codes/app/quarter, one code per customer per offer, one-time batches 500-25,000 with max 6-month validity, custom codes up to 25,000 redemptions; app must be Ready for Distribution and the IAP Approved; in-app redemption needs iOS 16.3 / macOS 15 plus a StoreKit method. | The Apple-sanctioned way to give a paid IAP away free. App deployment target is iOS 15, so gate by OS version. |
| A15 | Apple: universal links / AASA | https://developer.apple.com/documentation/xcode/supporting-associated-domains | Fetch returned title only. **[not verified from the page]**. Working knowledge: AASA at `/.well-known/apple-app-site-association`, HTTPS, no redirects, `applinks:` entitlement; if the app is absent the link opens in Safari. | Re-check before building. |
| A16 | Apple: App Store Server API, APNs registration | https://developer.apple.com/documentation/appstoreserverapi , .../usernotifications/registering-your-app-with-apns | Fetch returned titles only. **[not verified from the pages]**. | Re-check before building. |
| G1 | Google: Payments policy, billing required | https://support.google.com/googleplay/android-developer/answer/10281818 ("Understanding Google Play's Payments policy") | Digital items incl. "virtual currencies, extra lives, additional playtime, add-on items, characters, or avatars" must use Play billing; "Earned or awarded points can be issued in-app without using Google Play's billing system" but if sold in-app, billing is required. | Free awards are not payments; Gold earned in play is fine. |
| G2 | Google: virtual currency scope | https://support.google.com/googleplay/android-developer/answer/9858738 | "In-app virtual currencies must only be used within the app or game title for which they were purchased." | Silver is single-title: OK. |
| G3 | Google: ratings, reviews, installs | https://support.google.com/googleplay/android-developer/answer/9898684 | "We prohibit any manipulation of ratings, reviews, or install counts ... This includes incentivizing feedback, using forced pop-ups, or paying for fake reviews." Full text: "inflating product ratings, reviews, or install counts by illegitimate means, such as fraudulent or incentivized reviews and ratings, or incentivizing users to install other apps as the app's main functionality." "Don't offer rewards or incentives for ratings or reviews." | Referral-for-own-app-installs is **not addressed** (fetch confirms no mention of referral programmes). The phrase "incentivized installs" is **not** on the page; the closest text is the clause above. Risk R-G. |
| G4 | Google: In-App Review API | https://developer.android.com/guide/playcore/in-app-review | "Your app shouldn't ask the user any questions before or while presenting the rating button or card, including ... 'Do you like the app?'"; quota is time-bound, "calling `launchReviewFlow` more than once during a short period of time (for example, less than a month) might not always display a dialog"; "you should not have a call-to-action option (such as a button) to trigger the API ... redirect the user to the Play Store instead"; do not alter or overlay the card; API does not report whether a review was left. | The feedback card's "what would make you play more" and stars must not appear before or with the Play card. |
| G5 | Google: Install Referrer | https://developer.android.com/google/play/installreferrer/library | Library `com.android.installreferrer:installreferrer:2.2`; returns referrer URL string, click time, install-begin time; "available for 90 days and doesn't change unless the app is reinstalled ... invoke the API only once the first time your app runs after install". | The Android deferred-attribution path. |
| G6 | Google: POST_NOTIFICATIONS | https://developer.android.com/develop/ui/views/notifications/notification-permission | Android 13+ runtime permission; "notifications are off by default" on new installs; if targeting 13+ the app controls when to ask; ask in context after the user has used the app (e.g. after an "alert bell" tap or the 3rd/4th launch). | App targets SDK 36, so it must request. |
| G7 | Google: purchase verification | https://developer.android.com/google/play/billing/security | Send `purchaseToken` to backend, store it (globally unique), verify with `Purchases.products:get` / `subscriptionsv2:get`, grant only in PURCHASED state (not PENDING), acknowledge/consume server-side (unacknowledged purchases auto-refund after three days), use `obfuscatedAccountId`, Voided Purchases API for refunds; "purchases made with promo codes don't generate an orderId". | |
| G8 | Google: promo codes | search result https://developer.android.com/google/play/billing/promo and https://support.google.com/googleplay/android-developer/answer/6321495 (page bodies not fetched) | Reported: up to 500 promo codes per quarter for one-time products per app; redeemed in Play Store or in-app; up to one year. **[not verified from the page body]**. | 500/quarter is too small for a referral reward at scale; use server entitlement on Android. |
| G9 | Google: Families policy | https://support.google.com/googleplay/android-developer/answer/9893335 | If children are a target audience: self-certified ad SDKs only, no persistent identifiers from children, must declare target audience; mixed audience needs a neutral age screen. | Keep the declared audience adult/teen (13+) and keep the 13+ email checkbox. Confirm the Play Console target-audience answer (not visible from the repo). |
| G10 | Google: Data safety | https://support.google.com/googleplay/android-developer/answer/10787469 | All developers must complete the form and link a privacy policy; third-party SDK collection counts (FCM, Play libraries); optional collection may be declared "optional" only if all users can opt out/in. | |
| E1 | CAN-SPAM | https://www.ftc.gov/business-guidance/resources/can-spam-act-compliance-guide-business | Eight requirements: no false headers or deceptive subjects; identify as ad; valid physical postal address; tell recipients how to opt out; honour opt-outs within 10 business days; no fee. | Marketing mail needs a postal address in the footer (owner is an individual: decide PO box). |
| E2 | UK PECR email marketing | https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guide-to-pecr/electronic-and-telephone-marketing/electronic-mail-marketing/ | Marketing email needs specific consent (e.g. ticking an opt-in box) or a soft opt-in for existing customers; simple opt-out at collection and "in every message". The page does **not** mention double opt-in. | Double opt-in is therefore a best-practice recommendation (and fixes the unverified-address problem), not a quoted legal requirement. GDPR text not separately fetched. |
| E3 | FCM | https://firebase.google.com/docs/cloud-messaging | "Firebase Cloud Messaging (FCM) is a cross-platform messaging solution that lets you reliably send messages." Page fetched did not mention APNs or cost. | iOS-via-APNs delivery and pricing **[not verified]**. |

Not verified at all and not to be relied on: Apple App Attest and Google Play Integrity availability/limits; Apple custom product pages for referral attribution; whether Cloudflare Workers can speak HTTP/2 to APNs directly. Each needs a 1-2 hour spike.

---

## 3. Store-policy blockers (verdicts)

| Item | Verdict | Reasoning and required changes |
|---|---|---|
| Native review request after a win, once per version (current) | **Allowed** (iOS, Mac, Android) | Uses the system APIs (A1), happens after the result card, not from a button, not at launch (A13, G4). |
| Feedback card with 5 stars shown right beside/after the review request | **Allowed with changes** | Apple 5.6.1 bans "custom review prompts"; Play G4 bans questions "before or while" the Play card. **DECISION (owner, no regressions): the stars STAY** (the original recommendation to remove them was overruled; the Phase 1 commit that removed them is reverted). Residual Apple 5.6.1 / Play G4 risk accepted, with mitigation: the rating is private feedback to our Worker, it never gates or routes to the store prompt, the native prompt is independent (system API, once per version, not opened in the same moment as the feedback card), no reward wording. Invariant kept under test (`tests/test_feedback_card.py`, `tests/test_review_prompt.py`). |
| A "Rate the game" button in Settings | **Allowed with changes** | Must not call `requestReview` / `launchReviewFlow` (A13, G4). Open `apps.apple.com/app/id...?action=write-review` / the Play listing instead. |
| Any reward, DLC, gold or bonus for reviewing, rating, changing a rating | **Not allowed** | A3, G3. |
| Rewarding referrals with free civilization DLC, **server entitlement** ("own mechanism") | **Allowed with changes; ask Apple first** | A5 literally says apps "may not use their own mechanisms to unlock content", and A4 only blesses incentives for in-app actions generally. A free reward is not a payment bypass, but nothing in the guidelines names referral-for-paid-content, so this is a reviewer-judgement area. Changes: (1) the DLC must still be a real IAP product on iOS, (2) on iOS prefer delivering the reward as an **Apple offer code** (A14) redeemed through StoreKit, which leaves a real, restorable, refundable $0 transaction, (3) describe the programme in Notes for Review (2.3.1), (4) never make the reward depend on push, tracking or reviews (A10), (5) ship the plumbing disabled and get a written answer from App Review before enabling. |
| Same, on Google Play via server entitlement | **Allowed with changes** | G1: billing is required to accept payment; a free award is not a payment, and "Earned or awarded points can be issued in-app". Play promo codes cap at ~500/quarter (G8, unverified) so server entitlement is the practical route. Keep it free, never cash, never currency purchase. |
| Referral reward text on the Play listing / in-app that reads as "install to earn" | **Allowed with changes** | G3 prohibits manipulation of installs by "fraudulent or incentivized reviews and ratings, or incentivizing users to install other apps as the app's main functionality". Referral for the same app is not literally covered, but not explicitly allowed either (R-G). Mitigate: reward the **verified completed match** (engagement), not the install; never mention ratings; keep the programme secondary to gameplay; no cash or Play-credit rewards; document the verdict request to Play support/policy before enabling. |
| **Showing the offer to everyone from day one** (permanent invite button, one-time promo card, "Invite 5 friends who download and play Medieval Ages to unlock a premium civilization for free") | **Not allowed until three preconditions are met; then allowed with changes** | (a) The premium civilization must exist and be buyable by IAP/Play Billing, otherwise the claim is false (Apple 5.6 "charge for features or content that are not delivered"; Apple 2.3.1 accuracy). "Coming soon" copy with no reward promise is fine now. (b) The Apple verdict above must be answered (R-A: 5.6.3 "referrals to your app" wording, 3.1.1 "own mechanisms"). (c) The reward must be real, server-verified and claimable, not "coming soon" (Apple 5.6, G-policy "deceptive" generally). With those met, a permanent small button and a one-time dismissible card are allowed. Never show it on first launch before a match (it is also the weakest retention choice, section 5.3). Both surfaces ship behind a remote flag, OFF. |
| Marketing/major-content push notifications | **Allowed with changes** | A9: explicit in-app consent language + an in-app opt-out; A10: not required for anything; G6: ask in context, not at first launch. |
| Email subscription | **Allowed with changes** | Add double opt-in, per-message unsubscribe, postal address (E1), keep 13+ gate, no tie to the install id. |
| IP-based abuse limiting | **Allowed with changes** | Needs a non-persisting limiter or a privacy-policy change; current policy says IP is never received. |
| Silver as a purchasable **consumable** currency without any account | **Not allowed to ship as designed (practically)** | A6: purchased currency may not expire and needs restore; consumables are not restorable by the store, and an install-id-only identity loses the balance on reinstall/new device (Keychain survives reinstall on iOS only sometimes; not on Android uninstall). Sell **non-consumable** cosmetics and DLC first; add Silver only after an account exists. |
| Randomised relics for Silver | **Allowed only with odds disclosure** | A7 (Apple), same practice expected on Google. Prefer deterministic relics. |
| Gold-to-Silver conversion, Silver gameplay rewards, combat advantages | **Not allowed by the owner's own rules**; also avoids "pay-to-win" review risk. Enforce in the data model (section 7). |
| Referral link reading the iOS clipboard for deferred deep linking | **Not recommended** | Triggers the system paste prompt; use a visible code and manual entry. |
| ATT / IDFA | **Not needed** | A12: first-party codes, no cross-company linking, no IDFA. |

---

## 4. Six-area plan

Effort is in agent-hours (one agent working, including tests). Common infrastructure first (section 4.0).

### 4.0 Shared foundation (do first, everything depends on it)
- **Remote config**: `GET /v1/config` (Worker, cached `max-age=300`, ETag) returns flags and numbers: `referral.enabled=false`, `referral.promo.enabled=false`, `referral.promo.arm`, `referral.required=5`, `referral.min_match_secs=180`, `store.enabled=false`, `push.enabled`, `review.min_days`, ... The page fetches it at start (non-blocking, 2 s timeout, cached copy in localStorage; no config means everything new is OFF, so offline play is unchanged). Stored in D1 table `config(k PK, v, updated_at)` edited via the admin page. Effort 4 h.
- **Install identity v2** (only needed from area 3 on, but build it once): see 4.3.
- **Native bridge additions** (one common JS contract, three native implementations): `secureGet/secureSet` (Keychain / Android Keystore-backed EncryptedSharedPreferences, **no new dependency**: use `AndroidKeyStore` + `SharedPreferences` directly), `share(text,url)`, `copy(text)`, `pushRegister()/pushState()`, later `iapPurchase/iapRestore`. iOS/Mac use `WKScriptMessageHandlerWithReply` (iOS 14+, deployment target 15 is fine) for replies; Android returns a string synchronously or via callback.

### 4.1 Notifications and email subscription
**Smallest viable design.** Email first (no native work), push second.
- Email: keep `subscribers` but add `confirmed_at`, `token` (random), `consent_text_version`, `consent_at`, `source`. `/notify` creates a pending row and sends a confirmation mail with a one-time link `GET /v1/email/confirm?t=...`; only confirmed rows get mail. Every mail carries `GET /v1/email/unsub?t=...` (one click) plus postal address. In-game "Remove my email" becomes "Send me a removal link" (stops unauthenticated deletion). Settings entry "Updates" (email + push toggles, one screen). Topics: `dlc`, `campaign`, `multiplayer`, `major` (default all four; the brief allows only major content).
- Push (iOS/Android): one registration endpoint `POST /v1/push/register {iid, plat, token, topics, consent_version}`, stored in `push_tokens`. Sender: Worker cron or admin button "Send announcement" with a typed topic, rate-limited to e.g. 1/week. Ask for permission only from the Settings screen "Notify me about new civilizations and campaigns" or after the player's 3rd session (G6), never at first launch, never needed for anything. iOS: add Push Notifications capability + entitlement `aps-environment`, regenerate the provisioning profile (existing profile "Medieval Ages App Store 2026-10-10" will not carry it), `UNUserNotificationCenter requestAuthorization`, `registerForRemoteNotifications`. Android: `POST_NOTIFICATIONS`, FCM (the only realistic Android push path; **adds the Firebase Messaging SDK and a Google Services config; this is a new third-party dependency, to be disclosed in Data safety**). Sender path options: (a) direct APNs HTTP/2 + FCM HTTP v1 from the Worker, (b) FCM for both (needs Firebase iOS SDK). Spike 2 h to confirm the Worker can call APNs.
- Mac: no push in phase 1 (email only).
**Reuse**: existing `/notify` route, `subscribers` table, `nfOv` card, privacy text, the `PET` post helper, admin dashboard (add subscriber/push counts).
**New**: tables `push_tokens`, extra columns on `subscribers`; endpoints `/v1/email/confirm`, `/v1/email/unsub`, `/v1/push/register`, `/v1/push/unregister`, admin broadcast; native push code; Settings screen; mail provider + sender domain.
**Blockers/risks**: A9, A10, G6, E1, E2; Data safety/App Privacy changes; sender and postal address (owner).
**Tests**: Worker unit tests (confirm token single-use, unsub idempotent, cannot subscribe without confirmation, rate limits, topic filter, malformed tokens); a mock mail sender; Playwright-style page test (`tests/test_*.py` pattern) that the Settings screen toggles state and never asks for permission at first launch; Android instrumented smoke (adb permission revoke/grant commands from G6); iOS: simulator build + manual device check by the owner (no phone automation).
**Effort**: telemetry events + Settings screen 5 h; email double opt-in + unsubscribe + admin 8 h; push iOS 8 h; push Android 8 h; Worker push registry/sender 6 h; spike 2 h; tests 6 h. **Total about 43 h** (email-only slice 13 h can ship first).

### 4.2 Native store reviews
**Smallest viable design.** Keep the shipped native triggers; tighten and instrument.
- Add JS-side guards before posting `requestReview`: a win (never defeat/resign), no feedback card open, at most 3 per year, and a persisted `pe_review_req_ts` for our own spacing (Apple allows at most three displays per 365 days and the system may ignore calls; Play's quota is undisclosed). Native once-per-version guards stay. History (days/sessions), spacing and recent-crash guards are optional remote-config numbers that default to OFF (owner: no regressions; the original triggers must keep firing).
- Keep the stars in the feedback card (owner decision: no regressions; private, never routed to the store; section 3 table). Add "Rate Medieval Ages" in Settings that opens the store review URL (not the API).
- Telemetry: `review_req` when the bridge is called (neither platform reports whether a card was shown or a rating given; so the event name is "requested", never "displayed").
**Reuse**: all three native handlers already exist. **New**: JS guard + Settings link + event. No tables.
**Tests**: extend `tests/` page tests with a stubbed `webkit.messageHandlers.requestReview` counting calls across scenarios (loss, resign, 1st win, 2nd win on day 0, 2nd win day 3, feedback card open); Worker allowlist test for the new event; static check that `requestReview` is never referenced from a click handler.
**Effort**: 5 h.

### 4.3 Referral programme "Recruit Your Army" (disabled)
See section 6 (backend design) and section 5 (UX). **Effort about 62 h plus 16 h hardening** (table in section 8).

### 4.4 Telemetry additions
New allowlisted events (Worker `NAMES`, `toRows`): `first_launch` (replaces inferring from `day=0`), `session_return`, `mode_select` {campaign|skirmish|learn}, `match_start`, `match_complete` {win|loss|resign, secs}, `review_req`, `email_sub`, `email_unsub`, `push_prompt`, `push_granted`, `push_declined`, `invite_button_tapped`, `promo_shown`, `promo_dismissed`, `link_shared`, `referral_redeemed`, `referral_verified`, `reward_earned`, `reward_redeemed`, `store_open`, `store_item_view`. Payloads limited to small enums/ints; no emails, no codes, no tokens in events. All respect the `pe_tel` toggle except referral verification and entitlement calls, which are functional features covered by their own consent text (section 6.6). The existing `start`/`end`/`camp_start`/`camp_end` events already cover first match started/completed; keep them and map in the dashboard rather than duplicating.
**Effort**: 3 h (included in 4.1 totals). **Tests**: extend `test.mjs` with one assertion per new name and one for rejected unknown names.

### 4.5 Monetisation compatibility
Design constraints only (no features in the first release): the data model in section 7 (separate ledgers, CHECK constraints, no conversion path), the entitlement table, the catalog JSON schema, and the rule that cosmetics are render-only data (never read by combat/AI/economy code). Add a code-review checklist item and a unit test that the simulation modules do not import cosmetic data. **Effort**: 6 h for tables/tests, folded into phases 3 and 4.

### 4.6 Implementation requirements, mapped
1 audit: this document. 2 reuse: sections above. 3 offline: all new network calls are optional, time-limited and flag-gated. 4 no friction: nothing new before the first match. 5 policy: section 2/3. 6 code+tests+migrations: each phase. 7 testing: section 9. 8 Mac intro: section 1.8. 9 privacy: PRIVACY_UPDATES_NEEDED.md. 10 no release without approval: respected; no deploy, no submission was done.

---

## 5. UX for the referral offer (owner update, 2026-11-21)

Owner request: Clash-of-Clans-style small invite button, a one-time dismissible promo card, progress "N / 5 recruited", all behind a remote flag that is OFF by default.

### 5.1 Surfaces
1. **Invite button (permanent, small).** Main menu: a compact icon button (banner/horn glyph with a small badge showing `N/5` once the programme has started) in the existing `.mmLinks` row, not a fourth big `mmCard`. Later also in Settings (pause menu: one row "Recruit Your Army 0/5") and in the roam HUD menu, never in the in-match HUD (no clutter during play). Hidden unless `referral.enabled` is true in remote config. Tapping opens the Recruit screen.
2. **Recruit screen** (full-screen card, same style as `#fbOv`/`#nfOv`): headline "Recruit Your Army", subtitle (exact wording to be approved once the DLC exists), progress "2 / 5 recruited" with five shields, the player's code (large, copyable) and link, buttons **Invite Friends** (native share sheet with text + link) and **Copy link**, a small "Have an invite code?" field for the *invited* player (also reachable from the main menu links; never shown as a blocking step), reward line from config (`reward.title`), and a "How it works" line stating that a recruit counts only after the friend installs, starts and finishes a match. Shows the current reward state: locked / pending (held for review) / unlocked / redeemed. Offline: shows the cached progress with "Connect to update".
3. **One-time promo card.** Dismissible banner/card on the title screen: "Invite 5 friends who play Medieval Ages and unlock a premium civilization for free. 0 / 5". Buttons: **Invite Friends** and **Not now**. Shown at most once per install (and re-shown never; the button remains). Never over a match, never before the player can start playing, never on the same screen as the review request or feedback card.
4. **Progress "N / 5 recruited"** appears in the same three places (badge on the button, Recruit screen, Settings row); the source of truth is `GET /v1/referral/me`, cached locally for display only.

### 5.2 Remote-config flags (all default OFF)
`referral.enabled`, `referral.button.enabled`, `referral.promo.enabled`, `referral.promo.when` (`after_first_match` | `first_launch` | `off`), `referral.promo.arm_split` (e.g. 50), `referral.required` (5), `reward.sku`, `reward.title`. Kill switch: setting `referral.enabled=false` hides every surface and makes the Worker reject redemption/verification calls with `disabled`.

### 5.3 When to show the promo: recommendation
Show it **after the first completed match, on the result/next-screen flow, not on first launch.** Reasoning: (1) the first launch deliberately drops straight into a battle with no title or card (retention fix, 5% D1 problem); anything before play is friction against the brief ("no friction at first launch"). (2) A referral only has value from a player who liked the game; the first-match-complete moment is the same moment the verified-recruit rule triggers for *their* invitee, and the promo mentions "play a match" so the player already understands the bar. (3) The review request waits until the second win, so there is no collision with the first-match moment; keep at least one screen between promo and any review/feedback card. (4) Showing a free-premium-civ promise to a player who has not yet played inflates expectation and, if the DLC is not live, it is an inaccurate claim (section 3). The permanent button is visible from the main menu from the second launch on (the first launch has no menu).

### 5.4 A/B test (telemetry-driven)
- Arms by deterministic hash of the install id: **A** = button only, **B** = button + after-first-match promo. (Optional **C** = no button at all, only if the owner wants a clean control; costs sample size.) Assignment is stored locally and reported once as `arm` in the `open` event payload so it is joined to Day-1/Day-7 retention by the existing `day` field.
- Events: `promo_shown {arm}`, `promo_dismissed {arm, act: dismiss|invite}`, `invite_button_tapped {arm, src: menu|settings|promo}`, `link_shared {arm, ch}` (channel is the share-sheet result only if the OS returns it; otherwise omitted), `referral_verified` (fires on the referrer's device when progress increments; server counts are authoritative), plus `referral_redeemed` and `reward_earned`.
- Metrics: D1 and D7 return rate (existing query in `admin.js` `ret`), share rate, verified recruits per sharer.
- **Statistical reality**: about 1,000 iPhone downloads and ~5% D1. To detect 5% -> 7.5% D1 at 80% power needs roughly 1,500 installs **per arm** (rule-of-thumb calculation, not a quoted source). Expect inconclusive results at current volume; judge on direction and share-rate rather than significance, and only run the test once the offer is real. Telemetry opt-out will shrink the sample further. Do not let the test delay the policy work.
- Fairness: both arms see the same rules and the same reward; the test only changes visibility.

### 5.5 UX tests
Page tests in `tests/` (same harness as `test_roam_*.py`): flag off => no button, no card, no network call; flag on => button present on menu but absent in-match HUD; promo shown exactly once, after the first match, dismiss persists, not shown when `fbOv`/review is pending; Recruit screen with mocked `/referral/me` (0/5, 3/5, 5/5 pending, unlocked); share/copy bridges called with the right URL; offline shows cached count; Spanish strings present (`lang_es.js`). Screenshot comparison for layout at 844x390.
**UX effort**: 10 h (included in the referral estimate).

---

## 6. Referral backend design (smallest foundation with authoritative verification, no accounts)

### 6.1 Principles
- Authority lives in the Worker + D1. The client never decides a recruit, a reward or an entitlement; it only displays server state. No client-only storage is used as proof.
- Identity is an anonymous **install**, not a person. This is intentionally weak against someone with many devices; it is hard to abuse cheaply, not impossible. The reward is a single free DLC, so the abuse budget is small, and rewards are held (6.4) and reviewable.
- Only native installs (iOS, Android; Mac later) can be recruits or referrers. **Web is excluded** from counting (trivially scriptable, and the Apple/Google programme rules concern store installs).

### 6.2 Install registration
`POST /v1/install/register {plat, ver, hw:{w,h,dpr,lang}}` -> Worker generates `iid` (128-bit random, hex) and `token` (256-bit random), stores `token_hash = SHA-256(token)`, returns `{iid, token, code}`. The native shell stores `{iid, token}` in **Keychain** (iOS/Mac) or **Keystore-wrapped preferences** (Android) via the new `secureSet`; fallback to localStorage on web (web installs can read config but cannot earn). Each later call carries `Authorization: Bearer <iid>.<token>`. The existing 64-bit telemetry id stays unchanged and is **not** linked server-side to this id, so analytics remain anonymous; the referral id is a separate, consented, functional identifier (declared in privacy docs).
Hardening (before enabling, 16 h): iOS App Attest assertion at registration and at redemption; Android Play Integrity token at registration. **[availability/limits not verified here; spike first]**. Without it, a scripted client can register unlimited installs; the IP/time rules below are the fallback defence.

### 6.3 Codes and links
One code per install, created lazily on first `GET /v1/referral/me`: 8 chars of Crockford base32 (no 0/O/1/I/L), stored in `referral_codes(code PK, iid UNIQUE)`. Link: `https://medieval-ages.pages.dev/r/<CODE>` (static page `r/index.html` via a Pages `_redirects` rewrite; it shows the code with a Copy button and the App Store / Google Play badges; no tracking script, no cookies).
Matching a new install to a code, in order of reliability:
1. **Manual code entry** (works everywhere; the primary iOS path). Field "Have an invite code?" on the menu links row; valid only while the install is young (see 6.5).
2. **Universal link / App Link** when the app is already installed (opens the app at `/r/<CODE>`; the app shows "Invite from a friend: use this code?"; if the install is not young it says so and does nothing). Needs: iOS `applinks:medieval-ages.pages.dev` entitlement + AASA; Android `autoVerify` intent filter + `assetlinks.json` with the Play App Signing SHA-256. Both files go in `web/` and through `deploy_pages.sh` (with `Content-Type: application/json` via `_headers`).
3. **Android Install Referrer** (G5): the landing page's Play button uses `...&referrer=ref%3D<CODE>`; the app reads it once at first run and posts it to `/v1/referral/redeem`. 90-day availability.
4. iOS has no deferred deep link here; do not read the clipboard and do not fingerprint (A12). The landing page shows the code large, so the friend can type it after install.
Free-text codes never gate play; entering none costs nothing.

### 6.4 Verification flow (server-clocked, replay-safe)
1. `POST /v1/referral/redeem {code}`: allowed only if the caller's install is < 7 days old, has no completed match, has no existing referral row, `code.iid != caller.iid`, referrer install is native and not banned. Inserts `referrals(recruit_iid PK, referrer_iid, code, redeemed_at, state='pending')`. **One referrer per install** is the primary key.
2. `POST /v1/match/start {mode}` -> Worker stores `matches(nonce, iid, started_at)` and returns `nonce`. Called by the app at the start of any campaign/skirmish battle (not the tutorial).
3. `POST /v1/match/complete {nonce, result, secs, orders}` -> accepted once per nonce (replay protection), only if `now - started_at >= min_match_secs` (server clock, default 180, configurable), `secs` is within 25% of server elapsed, and a minimum action count (`orders >= 10`, cheap sanity check). Marks the match complete.
4. When a pending recruit's first match completes: apply abuse rules (6.5). If clean, `state='verified'`, `verified_at=now`; if suspicious, `state='held'` (reviewable in `/admin`, auto-releases after `hold_hours` unless rejected). A recruit counts for the referrer only in `verified`.
5. When `count(verified) >= referral.required` for a referrer **and** `referral.enabled` **and** reward config present, insert an `entitlements` row `(iid=referrer, sku=reward.sku, source='referral', rule='recruit5')` (unique per `(iid, sku, source)`: no duplicate reward). The app reads it from `GET /v1/entitlements`.
Telemetry (`referral_verified`, `reward_earned`) fires from the app on seeing the change; server state is the truth.

### 6.5 Abuse controls
- Rate limits per IP via the Workers Rate Limiting binding (does not persist the IP) on register/redeem/match; per-iid limits in D1.
- Same-install / self-referral: code owner iid == redeemer iid; same Keychain token; same `ip_hash` as the referrer within 30 days -> `held`.
- Device-family clustering: store a **daily-rotating salted hash of the /24 (IPv4) or /48 (IPv6) network** plus coarse `(plat, w, h, dpr, lang)` on `installs`, 30-day TTL, disclosed in the privacy policy. Rule: more than `max_per_net` (default 2) verified recruits per referrer from the same network hash in 30 days -> `held`.
- Minimum time: redeem allowed only < 7 days after install; first match must complete >= `min_match_secs` after its own `match/start`; recruits whose first launch to completion is < 5 minutes of wall-clock are `held` for one-sitting farm patterns (configurable).
- Velocity: a referrer with > 3 verified in 24 h -> `held` remainder.
- Reward is permanent but **revocable** by admin (`entitlements.revoked_at`), e.g. after fraud review.
- Kill switch via config. Everything defaults to **disabled**: the endpoints exist but return `disabled` until `referral.enabled=1`.

### 6.6 Consent and privacy
Referral features are optional. First use of the Recruit screen or the invite-code field shows a one-time notice: "This creates an anonymous invite ID on our server and sends your invite code, app version and platform. No name or email." Registration is lazy: **nothing is sent to the referral endpoints until the player opens the Recruit screen or enters a code.** (This keeps first launch free of new network calls and keeps App Privacy answers accurate.) Details in PRIVACY_UPDATES_NEEDED.md.

### 6.7 New D1 schema (migration `migrations/0002_referral.sql`)
```
installs(iid TEXT PK, token_hash TEXT NOT NULL, plat TEXT, ver TEXT, created_at INT,
         net_hash TEXT, hw TEXT, banned INT DEFAULT 0)
referral_codes(code TEXT PK, iid TEXT UNIQUE NOT NULL REFERENCES installs)
referrals(recruit_iid TEXT PK REFERENCES installs, referrer_iid TEXT NOT NULL, code TEXT NOT NULL,
          redeemed_at INT, state TEXT CHECK(state IN ('pending','verified','held','rejected')),
          verified_at INT, reason TEXT)
matches(nonce TEXT PK, iid TEXT, mode TEXT, started_at INT, completed_at INT, secs INT, orders INT, result TEXT)
entitlements(id INTEGER PK, iid TEXT, sku TEXT, source TEXT CHECK(source IN ('referral','iap_apple','iap_google','grant')),
             ref TEXT, created_at INT, revoked_at INT, UNIQUE(iid, sku, source))
config(k TEXT PK, v TEXT, updated_at INT)
```
Endpoints: `POST /v1/install/register`, `GET /v1/config`, `GET /v1/referral/me`, `POST /v1/referral/redeem`, `POST /v1/match/start`, `POST /v1/match/complete`, `GET /v1/entitlements`, admin: list held/verified, reject, grant, revoke, set config. Retention: matches and installs older than 12 months deleted by the existing cron, extended to the new tables.

### 6.8 How a DLC may legitimately be granted, per platform (policy analysis)
There is no DLC yet; the first release can ship **plumbing only** (tables, endpoints behind flag, UI behind flag). Rule: *a referral-unlocked DLC is a separate server entitlement for a DLC the owner chooses to give away; policy review is done before the flag is turned on.*
- **iOS/Mac.** Preferred: DLC is a non-consumable IAP; reward = a one-time **offer code** for that IAP (A14), generated in App Store Connect (batches of 500 to 25,000, 6-month validity, only once the app is Ready for Distribution and the IAP Approved) and loaded into a `reward_codes` pool in D1. When a referrer reaches 5 verified recruits the Worker hands out one code; the app opens the StoreKit redemption sheet (iOS 16.3+; gate by version, deployment target is 15). The result is a real $0 transaction that restores, refunds and Family-shares like any purchase, so 3.1.1 is satisfied in the strict reading. Fallback (server entitlement only, no offer code) is riskier under 3.1.1 "own mechanisms" and needs an App Review answer first. Mention the programme in Notes for Review.
- **Android.** Server entitlement is acceptable: no payment is involved (G1) and the grant is an earned/awarded item. Play promo codes are an option but capped (G8). The Play Billing SKU for the DLC still exists for paying players; the server entitlement and the purchase both resolve to "owns DLC X" in the app.
- **Both.** The DLC must still be purchasable; the free route must not be the only route; never require push, tracking, reviews (A10). Reward ownership check is local cache + `GET /v1/entitlements`; the content is bundled or Apple/Google-hosted (never downloaded code).

---

## 7. Currency model (Gold / Silver) as data-model constraints
Names: the earned currency must not be called "Gold" in the UI (collides with the in-match resource); internal code uses `earned`/`premium` and the display name is an owner decision.
```
ledger(id INTEGER PK, iid TEXT, currency TEXT CHECK(currency IN ('earned','premium')),
       delta INT NOT NULL, reason TEXT NOT NULL, ref TEXT, created_at INT,
       CHECK( (currency='earned'  AND reason IN ('match_reward','campaign_reward','grant','spend_cosmetic')) OR
              (currency='premium' AND reason IN ('iap_purchase','spend_cosmetic','spend_relic','refund_revoke')) ))
```
- No `convert` reason exists in either list and no transaction type touches two currencies: gold-to-silver conversion is **unrepresentable**.
- `premium` rows are created only by a verified `iap_purchase` (ref = store transaction id; unique) or a refund clawback.
- `premium` can only be spent on SKUs of `kind IN ('cosmetic','relic_cosmetic')` in the catalog; a server check rejects other kinds. No gameplay module reads the ledger or catalog (unit-test: simulation files do not reference `cosmetic`/`ledger`).
- Spending is server-side and idempotent (`ref` unique) so retries cannot double-spend.
- **Do not ship consumable premium currency first** (section 3): sell non-consumable packs. A purchased consumable balance needs an identity that survives reinstall (accounts) and a restore story (A6).

---

## 8. Store (design only, DO NOT BUILD NOW)
Reference: `art/source/concepts/store/coc_offers_tab.png` (Offers tab with scenery packs at $6.99 and $9.99, tabs for items, gems, shield, skins, offers).

### 8.1 Minimal storefront
Tabs: **Offers** (curated bundles), **Cosmetics** (king skins, banners, unit tints; render-only), **Civilizations** (DLC). No gems/shield/boost tabs (no pay-to-win, no timers that sell speed). Reached from a small main-menu button (same pattern as the invite button) and Settings. Prices and currency symbols come **only from the store SDK** at runtime (never hardcoded); the Worker catalog supplies ids, names, art, ordering, availability windows. Offline: store tab shows "Connect to browse".
Catalog `GET /v1/catalog` (versioned, cached): `{v, items:[{id, kind:'cosmetic'|'civ_dlc'|'bundle', name{en,es}, art, apple_product_id, google_product_id, requires:[sku...], rank, starts, ends}]}`.
### 8.2 Purchases and entitlements
- iOS/Mac: StoreKit. The shell is Objective-C; StoreKit 2 is Swift-only, so either add one small Swift file (xcodegen supports it) or use StoreKit 1 `SKPaymentQueue`. Restore Purchases button (required by A6 for restorable items). Product types: **non-consumable** only at first.
- Android: Play Billing Library; `queryPurchasesAsync` for restore; set `obfuscatedAccountId` = hash of install id (G7).
- Server validation (both): `POST /v1/iap/apple {signedTransaction}` -> verify the JWS chain to Apple's root, check bundleId, productId, environment, then optionally confirm with the **App Store Server API** (needs an In-App Purchase key id / issuer / .p8 from App Store Connect); subscribe to **App Store Server Notifications V2** for REFUND/REVOKE to revoke entitlements. `POST /v1/iap/google {productId, purchaseToken}` -> Google Play Developer API `purchases.products.get` with a service account, grant only in PURCHASED state, acknowledge server-side, store `purchaseToken` as the unique key (G7), handle refunds via Voided Purchases API or RTDN. Both write `entitlements(source='iap_apple'|'iap_google')`. Apple-specific pages for API details are **[not verified from the pages]** (A16); Google's are verified (G7).
- Cross-device: install-scoped entitlements do not follow the person between iPhone and Android; iPhone and Mac share an Apple ID so Restore re-maps via StoreKit. Real cross-platform needs accounts (later).
- Entitlement cache: signed list with expiry cached locally so offline play of owned cosmetics keeps working.
### 8.3 Policy
Cosmetics/DLC only; loot-box odds not needed (deterministic items); Apple/Google billing mandatory (A5, G1); Silver deferred (section 7); referral-granted DLC enters through section 6.8.
### 8.4 Effort (later): catalog + tables + admin 10 h; StoreKit/Billing bridges 24 h; server verification (Apple+Google) 20 h; UI 14 h; sandbox/TestFlight/Play internal testing 12 h; **about 80 h**, plus store-console product setup by the owner.

---

## 9. Phased order, effort and tests

| Phase | Scope | Effort (agent-h) | Tests | Gate |
|---|---|---|---|---|
| 0 | This audit/plan; Mac intro dead-code cleanup | done / 1 | Mac smoke: reaches title with no intro.mp4 | owner reads plan |
| 1 | Shared remote config + telemetry events + Settings "Updates" screen | 12 | `test.mjs` new asserts; page tests; flag-off no-op | none |
| 2 | Email double opt-in + unsubscribe + admin | 8 (+ owner: sender/domain) | token single-use, no mail to unconfirmed, unsub one-click | mail sender chosen |
| 3 | Push (iOS + Android + Worker) | 24 | Worker registry tests, Android adb permission matrix, iOS simulator + owner device check | APNs key, FCM project, profiles |
| 4 | Review hardening + feedback card change + Rate link | 5 | stubbed-bridge scenarios, no click-triggered `requestReview` | none |
| 5 | Referral foundation, **flag OFF**: install identity, codes, redeem, match start/complete, entitlements, admin, UI (button, promo, Recruit screen), share/copy bridges, Install Referrer, universal/app links, landing page | 62 | Worker: self-referral, duplicate redeem, replay nonce, too-short match, same-net clustering, 5th recruit grants exactly once, disabled returns `disabled`; D1 migration test; page tests (section 5.5); Android Install Referrer on emulator with `adb` referrer broadcast **[not verified]**; link association checks | domain + assetlinks/AASA, owner policy answers |
| 6 | Hardening: App Attest, Play Integrity | 16 | negative tests with bad assertions | spike result |
| 7 | Store (design in section 8) | 80 | sandbox purchases, restore, refund revoke, receipt tampering | DLC exists, products configured |
Total before enabling anything: about 145 h for phases 1-5 plus 16 for 6; store is separate. Phase 5 ships dark; **enabling is a separate owner decision** after the Apple answer, the Play check and a real DLC.
Testing environment limits: browser flows are testable locally and with the existing harness; iOS only on simulator without the owner's phone (no phone automation); Android on an emulator; real purchases, APNs/FCM delivery, universal links and Install Referrer need real store builds and are owner-QA items.

---

## 10. Credentials and services the owner must provide
| Need | For | Where |
|---|---|---|
| Apple Developer: Push Notifications capability on the App ID, **APNs auth key (.p8) + key id + team id**, regenerated provisioning profiles (iOS and Mac) | push | developer.apple.com (account nate.sobe@gmail.com per notes) |
| App Store Connect: In-App Purchase products, offer-code batches (once IAP approved), **In-App Purchase key (.p8, issuer id, key id)** for the App Store Server API, Server Notification V2 URL | store, referral reward | App Store Connect |
| Apple App Attest (capability) | hardening | App ID capability |
| Firebase project + `google-services.json` + **FCM service account JSON** | Android push | Firebase console under the Play developer account |
| Google Play Console: in-app products, **service account with Play Developer API access**, RTDN Pub/Sub topic (optional), Play Integrity API enabled, Data safety update, target-audience confirmation | store, hardening | Play Console (consulting account /u/2 per notes) |
| Cloudflare (iamrapidrocket): new Worker secrets (`TOKEN_PEPPER`, mail API key, APNs/FCM keys, store keys), D1 migration run (`wrangler d1 execute ... --remote`), Rate Limiting binding, Pages `_headers`/`_redirects` deploy | everything | Cloudflare account |
| Mail sender + domain with SPF/DKIM/DMARC, a transactional mail provider choice, a physical postal address for marketing footers | email | none exists today; a custom domain is also best for universal links |
| Universal link / app link domain | referral | `medieval-ages.pages.dev` works technically; a custom domain is more durable **[not verified for AASA on pages.dev]** |
| Play App Signing SHA-256 fingerprint | `assetlinks.json` | Play Console |
| Decisions: name of the earned currency, reward DLC and wording, number of recruits (5), whether to ask Apple/Google before enabling | product | owner |

---

## 11. What is explicitly not in this plan
Auction house, relic store, full multiplayer, accounts, Silver purchases, any change to RTS mechanics, any publish/submit/release action.
