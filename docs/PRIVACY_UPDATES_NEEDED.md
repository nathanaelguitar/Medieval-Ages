# Privacy updates needed once the retention features ship

Written 2026-11-21 (Phase 0). Nothing here has been applied; privacy.html, PrivacyInfo.xcprivacy and the store forms are unchanged. Apply each item in the same release that enables the feature, never before the build that needs it is approved. Policy sources are listed in `docs/RETENTION_PLAN.md` section 2.

## 1. Statements in `ios/WebGame/privacy.html` that become false or incomplete
| Current text | Problem | Change |
|---|---|---|
| "The game has no accounts" | Still true, but referral adds an anonymous server-side invite ID | Say: "no accounts, names or passwords. If you open Recruit Your Army, the game creates an anonymous invite ID." |
| "We do not receive your IP address (our server discards it)" | Referral abuse limits use network information | If a non-persisting rate limiter is used, keep the sentence for stored data and add "temporary rate limiting"; if the daily-rotating salted network hash is stored (plan 6.5), say so and its 30-day retention. Keep this sentence accurate or remove it. |
| "Apart from the anonymous usage statistics above, the iPhone and Android apps load nothing from the web." | Remote config, push registration, referral and store calls are new | Replace with a list: remote settings, optional updates (email/push), optional invite programme, optional store. |
| "Email updates ... kept on Cloudflare until you remove it" | Add double opt-in, mail provider, unsubscribe link, topics | Name the mail provider as a processor, state confirmation by link, one-click unsubscribe in every message, 13+ only. |
| On-device storage list | New local values | Add: invite ID and token (Keychain/Keystore), cached invite progress, notification choices, config cache, A/B arm. |
| Rating prompts paragraph | Add that a "Rate" link opens the store page | One sentence. |
| Children | Unchanged principle | Keep 13+ for email, push marketing and invites; do not target children. |

## 2. New sections to write
- **Invite a friend (optional).** What is created (random invite ID, secret token stored in the device's secure storage, an invite code), what is sent (code, platform, app version, match start/complete times and duration, coarse screen size and language, a temporary network-derived value for abuse prevention, all linked to the invite ID, no name/email/contacts), purpose (verify that a new player really played, grant the reward), retention (suggest 12 months; revoke on request), that no reward depends on notifications, tracking or reviews, how to stop (stop using it; email to delete the invite ID). State that the reward is granted by our server.
- **Notifications (optional).** Push token and platform stored with chosen topics (major civilizations, new campaigns, multiplayer, significant content); opt in from Settings; opt out in Settings or in system settings; the token is deleted on opt-out or when the platform reports it invalid. Not required to play or to earn anything.
- **Purchases (when the store ships).** Purchases are processed by Apple/Google; our server stores the store's transaction/purchase identifiers and what you own, linked to the install ID; refunds revoke items; no payment details received.
- **Telemetry list.** Add the new event categories (mode choice, match started/finished, review request made, notification and email choices, invite/promo interaction). Keep: no emails, codes or tokens in analytics events.
- **Consent wording.** In-app consent strings (exact text stored as `consent_text_version` in D1) for email and push; promotion/marketing language required by Apple 4.5.4 for marketing pushes.

## 3. Apple: `ios/PrivacyInfo.xcprivacy` and App Privacy answers (App Store Connect)
Current manifest: Product Interaction and Other Diagnostic Data, not linked, no tracking; required-reason APIs FileTimestamp, SystemBootTime, UserDefaults (CA92.1). Notes say the ASC label also has Other User Content (feedback note) while the manifest does not: bring the manifest in line.
Add when shipping (declare conservatively; Apple's exact category mapping for a random install ID is **[not verified here]**, memory notes suggest User ID for consistency with Play):
| Data type | Feature | Linked to user | Tracking | Purpose |
|---|---|---|---|---|
| Contact Info > Email Address | email updates | Yes (it is the identifier) | No | Developer's Advertising or Marketing (updates), App Functionality |
| Identifiers > User ID | invite ID, entitlement ownership | Yes | No | App Functionality |
| Identifiers > Device ID | push token | Yes | No | App Functionality / Other (notifications) |
| Purchases > Purchase History | store (later) | Yes | No | App Functionality |
| Usage Data > Product Interaction | extended events | Not linked (analytics ID separate) | No | Analytics |
| Other User Content | feedback note | Per existing label | No | App Functionality / Analytics |
Tracking stays "No": no IDFA, no ATT prompt, no sharing with ad networks or data brokers (App Store "tracking" definition, user-privacy-and-data-use page, read 2026-11-21). `NSPrivacyTrackingDomains` stays empty. If StoreKit or notification code requires new required-reason API declarations, add them from the build's privacy report. Also add: an in-app way to withdraw consent for analytics (Apple 5.1.1(ii): consent must be secured and withdrawable; today analytics are on by default with an opt-out toggle; consider an opt-in prompt on first return session, not on first launch).
Other App Store Connect items: age rating questionnaire re-answered (in-app purchases, unrestricted web access = none), App Review Notes describing the invite programme and push, and a Notes entry that features are remotely disabled until announced.
## 4. Google Play: Data safety form
Declare (collected, not sold; shared only with processors that act on our behalf, which Google treats as not "sharing" when it is service-provider processing; verify wording in the form):
| Data | Feature | Required/optional | Purpose |
|---|---|---|---|
| Email address | updates | Optional (user can opt in) | Developer communications |
| User IDs | invite ID | Optional | App functionality |
| Device or other IDs | FCM token; Install Referrer value | Optional (push) / automatic (referrer) | App functionality |
| App interactions | extended events | Optional (toggle) | Analytics |
| Purchase history | store (later) | Required for purchases | App functionality |
| App info and performance (diagnostics) | existing | Optional | Analytics |
Google's form requires counting data collected by third-party SDKs (FCM, Play Core review library, Play Billing): add them. Play In-App Review data is handled by Google (rating and free-text review are collected by Play, not by us). Confirm the **target audience** answer is not children (Families policy applies if children are a target audience). Data deletion: provide the email address for deletion requests and, if account-like IDs exist, a deletion path.

## 5. Web (medieval-ages.pages.dev)
The web build is the same `index.html`. Web installs cannot earn referral credit and do not get push; email signup stays. Update `/privacy` (same file) and the `web/` landing copy before any new copy is deployed. The `/r/<CODE>` landing page must not set cookies or load third-party scripts, and must carry a privacy link.

## 6. Email specifics
- Double opt-in confirmation message; the stored record keeps consent time, consent text version, source.
- Every marketing email: identify as promotional, valid physical postal address, one-click unsubscribe, honoured within 10 business days (FTC CAN-SPAM guide, read 2026-11-21); UK/EU: specific consent and an opt-out in every message (ICO PECR page, read 2026-11-21; it does not itself mention double opt-in, which is a recommended practice here, not a quoted requirement).
- Sender: no domain or provider exists in this repo; the support address in public pages is consulting.nathanael@gmail.com. Choose a sending domain with SPF/DKIM/DMARC before any send.

## 7. Cross-cutting rules to keep true
1. First launch makes no new network calls beyond what v1.1 already does; referral/push/store identifiers are created lazily after an explicit user action.
2. No reward or content depends on granting push, tracking, reviews or ratings.
3. No emails, invite codes, tokens or purchase ids go into analytics events.
4. Data deletion: an admin script deletes an invite ID and everything keyed by it (installs, referral rows as referrer and recruit, matches, entitlements, ledger, push token); entitlements bought via IAP stay restorable from the store.
5. Keep privacy.html, PrivacyInfo.xcprivacy, App Store Connect labels and the Play Data safety form in sync in the same change set.

## Web sign-in (browser build only, owner decision 2026-11-21; see docs/WEB_SIGNIN_SETUP.md)
`privacy.html` (also bundled in the apps) still says "no accounts": before the gate goes live, add a web-only section and keep the app text accurate.
- **What accounts collect (web)**: email address (from Google or typed), Google's stable account id (`sub`), time of sign-up and last sign-in, the 13+ confirmation time, the marketing-consent flag with time and wording version, a hashed session token (30 days), hashed one-time codes (10 minutes). No name, photo or Google profile data is stored. No passwords.
- **Purposes**: sign-in, saving the player's kingdom and friends later, abuse prevention (network hash for rate limits, never stored raw), and, only with the separate unchecked box, occasional emails about major updates.
- **Consent**: "Email me about major updates (optional)" is separate and unticked, stored as `marketing_consent`, `marketing_consent_at`, `consent_text_version = web-marketing-2026-11-21`; withdrawal route `POST /me/marketing`; every marketing mail still needs identification as promotional, a postal address and one-click unsubscribe (CAN-SPAM, PECR/GDPR notes above). No marketing mail is sent by anything built so far.
- **Age**: 13+; no account for under 13; do not market the web game to children.
- **Processors**: Google (sign-in; loads accounts.google.com/gsi/client on the sign-in card only), Cloudflare (Worker, D1, Pages), the email provider once chosen.
- **Retention and deletion**: sessions and codes purge on a daily cron; account deletion route exists (`POST /auth/delete`); promise a deletion contact in the policy until an in-page button exists.
- **Terms**: `ios/WebGame/terms.html` is a short draft written by the build agent; the owner must review it.

## 8. Telemetry V2 (added 2026-11-21, `docs/TELEMETRY_V2.md`)
Apply in the same release that ships `analytics.js`; nothing is applied yet.
- **privacy.html**: replace the list of what the anonymous stats contain with the V2 statement in `docs/TELEMETRY_V2.md` ("Privacy statement"): play-session length ranges, performance ranges (frame time, load time, asset failures), coarse device class, OS major version range, screen-size range, language, game progress milestones with minute ranges, a 5-minute snapshot (ranges and yes/no of controls used), sound/music on or off, which feature flags were on. State: still only the random install id, most data are daily counters without it, raw rows 365 days (as v1), counters 400 days, the pause-menu toggle turns it all off (nothing is queued), no IP, no free text, no precise location.
- **Apple privacy label**: Usage Data > Product Interaction (already declared, not linked, no tracking), Diagnostics > Performance Data (new: frame-time and load-time ranges), Other Diagnostic Data (existing). Purpose: Analytics and App Functionality. Not linked to the user's identity: the install id is random and not tied to an account. Tracking stays No. `PrivacyInfo.xcprivacy`: add Performance Data to `NSPrivacyCollectedDataTypes` (not linked, no tracking). No new required-reason API: `analytics.js` only reads `navigator.hardwareConcurrency`, the user agent and `performance` timing, which are not required-reason APIs; confirm with the build's privacy report.
- **Google Play Data safety**: App activity (App interactions) and App info and performance (Diagnostics: performance) collected, optional (toggle), purposes Analytics, not shared. The coarse device class and OS version range are not identifiers; declare them under App info and performance.
- **Consent**: unchanged model (default on, pause-menu opt-out, withdrawable at any time). Apple 5.1.1(ii) note in section 3 applies to V2 too: consider the opt-in prompt on the first return session before turning `telemetry_sample` up.
- **Cross-cutting rules** (section 7) still hold: no email, code, token or purchase id in an event (V2 has no string field except fixed enums and a 3-4 letter civ id); first launch makes no new network call (V2 events ride in the existing beacon).
