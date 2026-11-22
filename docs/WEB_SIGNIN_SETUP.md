# Browser sign-in (owner decision 2026-11-21) and what you must do

Decision: in the BROWSER build only (https://medieval-ages.pages.dev), people sign in (Google, or an emailed code) before the menu is usable. The iPhone, Android and Mac apps stay account-free and are never gated.
Everything is built and tested, NOTHING is deployed or switched on. Until you do the steps below the live site is unchanged (the Worker routes do not exist there, and the gate would show "not available yet" if the page shipped first, so follow the order in section 7).

## 1. What was built
| Piece | Where |
|---|---|
| Worker routes + D1 (same Worker and database as referral: `medieval-ages-play`) | `referral-worker/src/auth.js`, `google.js`, `mail.js`, `migrations/0002_accounts.sql` (rollback: `rollback/0002_accounts.down.sql`, outside migrations/ on purpose), tests `referral-worker/test/auth.test.mjs` |
| Gate, session, Sign out | `ios/WebGame/signin.js` (loaded by one `<script>` line in `index.html`, right after `lang_es.js`), Spanish in `lang_es.js` |
| Terms page (draft, needs your review) | `ios/WebGame/terms.html` (served as `/terms`) |
| Remote switch | flag `web_signin_required` in `telemetry-worker/src/config.js` and `ios/WebGame/remoteconfig.js` (default ON, only acts on the production host) |
| Events | `signin_shown`, `signin_google`, `signin_email_sent`, `signin_completed`, `signout` (docs/TELEMETRY_EVENTS.md) |
| Browser test | `tests/test_web_signin.py` |

### Routes (all JSON; CORS: only the Pages origin, localhost and `AUTH_ORIGINS`; no cookies)
| Call | Purpose |
|---|---|
| `GET /auth/config` | `{enabled, google_client_id, email_enabled, min_age:13}` (the page learns the client id from here) |
| `POST /auth/google {credential, age_confirmed:true, marketing_consent?}` | verifies the Google ID token (RS256 against Google's JWKS, cached by max-age, refetch once a minute on an unknown kid; checks iss, aud = `GOOGLE_CLIENT_ID`, exp (60 s skew), iat, email_verified, sub) then find-or-create by `sub`, merge by verified email, returns `{token, expires_at, account}` |
| `POST /auth/email/start {email, age_confirmed:true, marketing_consent?}` | 6-digit code, 10 minutes, HMAC-hashed in D1, 30 s cooldown, 5 per address per hour, 20 per network per hour. `501 email_unavailable` when no sender is configured |
| `POST /auth/email/verify {email, code}` | single use, 5 wrong tries kill the code, 15 tries per address per hour |
| `GET /me` | `{account, expires_at}`; slides the session by 30 days (at most once a day) |
| `POST /auth/logout` | revokes this session |
| `POST /me/marketing {consent}` | give or withdraw the update-email consent |
| `POST /auth/link-install {iid, token}` | attaches an anonymous install (referral foundation) to the account; needs the install's own token |
| `POST /auth/delete {confirm:true}` | deletes the account, sessions, links, codes |
Server kill switch: config key `accounts_enabled` (default 1; set 0 and every account route answers 403).

### Design choices
- Session = random 256-bit token, only its SHA-256 is stored, 30 days sliding, sent as `Authorization: Bearer` and kept in the page's localStorage. Chosen over cookies because a bearer header cannot be forged cross-site (no CSRF) and works from any domain; the trade-off is that XSS on the game origin could read it (the game loads no third-party script except Google's GIS on the sign-in card).
- Accounts: email lowercased and trimmed (no Gmail dot folding); one account per email; Google and email-code sign-ins to the same address are ONE account; a different Google `sub` claiming an address owned by another `sub` is refused (409).
- Age: both sign-in calls require `age_confirmed:true` (the page shows "You must be 13 or older." next to the buttons and sends it by continuing); stored as `age_confirmed_at`.
- Marketing consent: separate, unchecked checkbox, stored with time and wording version (`web-marketing-2026-11-21`); a later sign-in never switches it on or off; withdrawal is `POST /me/marketing`.
- Schema is shared with referral and ready for clans: `accounts(id, google_sub, email, email_verified, created_at, age_confirmed_at, marketing_consent, ..., status)`, `sessions`, `email_codes`, `account_installs(iid -> installs, account_id)`.

### Client behaviour and flags
The gate is ON only if ALL hold: not a native shell (`OE_NATIVE_INTRO`, `OE_MAC`, `OEAndroid`, `webkit.messageHandlers.oelog`, file://, appassets host), host is `medieval-ages.pages.dev` (list `PROD_HOSTS` in `signin.js`; add a custom domain there AND in `AUTH_ORIGINS`), and `web_signin_required` is on (default on; turn it off remotely with `UPDATE config SET v='0' WHERE k='web_signin_required'` on the stats D1, see docs/RETENTION_PHASE1.md; the game picks it up within 6 hours). Localhost, previews and tests are never gated; tests pretend with `window.__PE_ORIGIN` (honoured only on localhost); `?nosignin` works only on localhost.
Startup: a session validated in the last 7 days opens the game at once (offline play works) and is re-checked in the background (401 closes the game again); older than 7 days the server is asked first. First visit opens on the main menu behind the card; after sign-in the page reloads and the normal first-launch flow (straight into the first battle) runs.
Sign out: Settings (pause menu) -> "Sign out" (asks once more).

## 2. Google (free) - what you do
1. Google Cloud Console (account: your studio/owner Google account), create a project, then **Google Auth Platform** (APIs & Services -> OAuth consent screen): app name "Medieval Ages", user support email (consulting.nathanael@gmail.com is on the public pages), developer contact, **Audience: External**, app logo optional.
2. Branding: app home page `https://medieval-ages.pages.dev/`, privacy policy `https://medieval-ages.pages.dev/privacy`, terms `https://medieval-ages.pages.dev/terms`, authorised domain `medieval-ages.pages.dev` (a `pages.dev` subdomain cannot be verified in Search Console as a domain you own; with a custom domain, verify that instead). Google's brand-verification page says the homepage and policy must be on a domain you own and the policy must be the same on the homepage and the consent screen: with a `pages.dev` host this may be refused; a custom domain removes the problem.
3. Clients -> Create client -> **Web application**. Authorised JavaScript origins: `https://medieval-ages.pages.dev` (and any custom domain). No redirect URIs are needed (GIS button/One Tap return the token to the page). Copy the Client ID (not secret; there is no client secret in this flow).
4. Scopes: only the defaults `openid`, `email`, `profile` (nothing to add).
5. Publishing status: leave **Testing** while you try it (up to 100 listed test users), then **Publish app** (In production) so anybody can sign in. For the basic scopes Google says test users see no warning and authorisations do not expire after 7 days; once published there is no user cap for basic scopes (the 100-user lifetime cap applies to unverified apps requesting sensitive or restricted scopes, which we do not).
6. Button branding: the page uses Google's own rendered button (`renderButton`), which follows their branding guidelines.

## 3. Worker - what you do (all with your Cloudflare login, `referral-worker/`)
```
wrangler d1 migrations apply medieval-ages-play --remote      # 0001 (if not applied yet) then 0002_accounts
wrangler secret put AUTH_SECRET          # 32+ random chars: HMAC key for email codes (rotate = pending codes die, nothing else)
wrangler secret put NET_PEPPER           # if not set yet for referral
wrangler secret put ADMIN_KEY            # if not set yet
# the client id is public, a plain var in wrangler.toml:  [vars] GOOGLE_CLIENT_ID = "....apps.googleusercontent.com"
#   optional: AUTH_ORIGINS = "https://your-custom-domain"
wrangler deploy
```
There is no separate JWT secret: sessions are random tokens looked up in D1 (nothing to sign). Check: `curl https://medieval-ages-play.iamrapidrocket.workers.dev/auth/config`.

## 4. Email-code sender (needed only for the "Email me a code" path)
Sending to arbitrary addresses is NOT free on Cloudflare alone: Email Routing's `send_email` binding only delivers to addresses you verified, so it cannot mail players. Nothing is faked: with no sender the Worker answers `501 email_unavailable` and the page shows the button disabled with "Email sign-in is not available yet", Google stays primary. To enable, give the Worker ONE of:
- an HTTP mail API with a free tier and a domain you control (SPF/DKIM): `wrangler secret put MAIL_API_KEY`, vars `MAIL_API_URL` (a JSON endpoint taking `{from,to:[..],subject,text}` with a Bearer key, Resend's `POST /emails` has this shape; check the provider's current free limits before relying on it) and `MAIL_FROM` (an address on your verified domain). A custom domain is needed here too; there is none today (docs/PRIVACY_UPDATES_NEEDED.md also lists this).
- or tell the next agent which provider you chose and it adds a thin adapter in `src/mail.js` (interface: `send({to, subject, text}) -> boolean`).

## 5. Deploy order (so nobody is locked out)
1. Update `privacy.html` (section 6) and review `terms.html`. 2. Worker steps (section 3), then email sender if wanted. 3. Verify `/auth/config` and a real Google sign-in against the Worker from a localhost page. 4. `web/deploy_pages.sh` (publishes the gate). Remote flag off = open web game again. Rollback: flag off, or `accounts_enabled = 0`, or `rollback/0002_accounts.down.sql` (run with `wrangler d1 execute medieval-ages-play --remote --file=...`).

## 6. Policy notes (read 2026-11-21)
- **Apple 4.8 (Login Services)** applies to iOS apps that use a third-party/social login for the app's primary account: they must also offer an equivalent service (limits data to name+email, can hide the email, no ad tracking). It does not apply to this browser page. If Google sign-in is ever added to the iOS app, Sign in with Apple (or equivalent) must be offered; there is no exemption for apps that also have their own email-code login unless it is the ONLY system (4.8 exempts apps that exclusively use their own account system). Also 5.1.1(v): an app that supports account creation must offer in-app deletion. Source: https://developer.apple.com/app-store/review/guidelines/ (4.8, 5.1.1).
- **Google OAuth**: basic scopes (`openid email profile`) are exempt from the test-user warning/expiry and the unverified-app cap; Google's page does not say in so many words that no verification review is needed for them, so treat "consent-screen branding + brand verification (homepage and privacy policy on a domain you own, linked from the consent screen)" as the requirement and expect possible friction on `pages.dev`. Sources: https://support.google.com/cloud/answer/15549945 (publishing status, basic-scope exception), https://support.google.com/cloud/answer/13464321 (brand verification). ID-token verification rules we implement: https://developers.google.com/identity/gsi/web/guides/verify-google-id-token (signature via JWKS, aud, iss, exp; keys rotate, follow Cache-Control).
- **COPPA** (US): covers children under 13; an email address is "online contact information", and a general-audience service is covered when it has actual knowledge it collects from under-13s. The 13+ line, the age confirmation sent and stored, and no marketing to minors are the mitigation; the game must not be child-directed in its listing. Source: https://www.ftc.gov/business-guidance/resources/childrens-online-privacy-protection-rule-six-step-compliance-plan-your-business. GDPR/UK: marketing email needs its own specific consent (separate unticked box, stored with time and wording: done), and the privacy policy must describe accounts: see docs/PRIVACY_UPDATES_NEEDED.md. Counsel review of terms and policy is advised (EU/UK age of digital consent can be 16 in some states).
- **Privacy policy is wrong for the web once this ships**: `privacy.html` says "no accounts". It is also bundled in the apps, which stay account-free: write a web-specific section, do not claim accounts for the apps.

## 7. Risks to decide on
- **Web game portals**: CrazyGames' account rules say games must not offer external login options (Facebook, Google, email) and guests must be able to play (https://docs.crazygames.com/requirements/account-integration/); Poki's published rules I could read cover chat but I could not read its "User Accounts" page, and secondary sources say Poki disallows email/Google/Facebook login and personal data collection (https://developers.poki.com/guide/content-player-safety lists a User Accounts page: verify before submitting). So a portal submission (you submitted to Poki earlier) must be a SEPARATE build or have the flag off on that host; never submit the gated build. The gate only acts on `medieval-ages.pages.dev`, so a portal copy on another host is already ungated.
- **Conversion**: a login wall before play lowers new-player conversion and day-1 retention (measure `signin_shown` vs `signin_completed` and `first_match_started`). The remote flag allows an A/B or a quick off.
- Google One Tap and the button need third-party scripts/cookies; privacy-focused browsers may block them, hence the email path, which needs the sender (section 4).
- Not built: account deletion UI in the page (the route exists, `POST /auth/delete`), marketing-consent toggle in Settings (route exists), linking the referral install id on sign-in (route exists, client call not wired), sending the update emails.
