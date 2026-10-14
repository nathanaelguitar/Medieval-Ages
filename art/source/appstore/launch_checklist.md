# Launch checklist: TestFlight → App Store release

Status on 2026-10-14: build 3 configured (`CURRENT_PROJECT_VERSION: "3"`), build 2 submitted for
external beta review on 2026-10-10, public TestFlight link https://testflight.apple.com/join/X7h3uXfW.
Nothing in this folder has been uploaded or submitted.

Work through the steps in order. **[code]** marks game or app changes; this package describes them
but doesn't implement them.

---

## A. Blockers before the first App Store submission

1. **[code] Privacy manifest: declare UserDefaults.** `ios/main.m` reads and writes
   `NSUserDefaults` (`pe_intro_seen`), which is a required-reason API. Add this to
   `ios/PrivacyInfo.xcprivacy` under `NSPrivacyAccessedAPITypes`:
   `NSPrivacyAccessedAPICategoryUserDefaults` with reason `CA92.1` (data only the app reads and
   writes). Apple: apps that don't describe their required-reason API use "aren't accepted".
   Source: https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api
   (Check whether Apple already emailed an ITMS-91053 warning for builds 2/3.)
2. **[code] Privacy policy reachable inside the app.** Guideline 5.1.1(i) requires the privacy
   policy link "within the app in an easily accessible manner". Add a "Privacy" link to the pause
   menu (`#pmMain` in `ios/WebGame/index.html`). In the iOS build it should open
   https://nathanaelguitar.github.io/Medieval-Ages/privacy.html in Safari through a native message
   handler, because the web view only loads the bundled page.
3. **Publish the privacy and support pages.** Drafts: `site/privacy.html`, `site/support.html`.
   Copy them to the `gh-pages` branch (via `web/deploy_pages.sh` or by hand). Both URLs return 404
   today. The Support URL "must lead to actual contact information".
4. **Strip the GPL code from the repo before publishing, or at least confirm the slim target has none.**
   `release/` builds only `ios/main.m`, `ios/OEWebGame.m` and the web bundle (per
   `release/README.md`). Confirm that nothing GPL-licensed ends up in `open-empire-mobile/` (the web
   bundle).
5. **Xcode / SDK floor.** Apple requires builds made with Xcode 26 / the iOS 26 SDK (since
   28 Apr 2026). Confirm the archive machine's Xcode version.

## B. App Store Connect setup (no upload needed)

6. **App information:** name and subtitle (pick A/B/C in `metadata.md` §1), categories Games →
   Strategy + Simulation, content rights (the game contains no third-party content now that the
   0 A.D. art is gone; answer accordingly), and age rating (`metadata.md` §7: **decide** between
   "Realistic violence: Infrequent" → 13+ and "Frequent" → 18+).
7. **App Privacy:** "No, we do not collect data from this app." Privacy Policy URL (after step 3).
8. **Pricing and availability:** Free. Regions: all. **Check the toggles** for "iPhone and iPad apps
   on Apple silicon Macs" and "Apple Vision Pro". A landscape touch RTS hasn't been tested on either.
   Turn them off unless you've played it there.
9. **Version 1.0 page (en-US):** paste promotional text, description, keywords, support and
   marketing URLs and copyright (**decide**: `metadata.md` §10). Upload the eight screenshots from
   `art/out/appstore/screenshots/2868x1320/` in filename order to the **6.9"** iPhone slot.
   - Apple's screenshot spec page contradicts itself on the required iPhone size (6.9" vs. "iPhone
     with Dynamic Island (medium display)" vs. 6.5"). If ASC still flags a missing size after the
     6.9" upload, use `2778x1284/` (6.5") or `2622x1206/` (medium). All three sets are rendered.
10. **App Preview:** upload `art/out/appstore/preview/medieval_ages_preview_1920x886.mp4` to the
    6.9" slot. **Set the poster frame to 00:02** (Apple defaults to 5 s, which lands on a HUD shot).
    Processing can take up to 24 hours.
11. **Add the English (U.K.) localization** (`metadata.md` §11). Spanish (Mexico) is optional and
    should be reviewed by a Spanish speaker before use.
12. **Accessibility Nutrition Labels** (voluntary for now): only claim what the game fully supports.
    A canvas game without VoiceOver support should leave VoiceOver, Voice Control and Larger Text
    unclaimed. Candidates to verify: Dark Interface (the game is dark by design) and
    "Differentiate Without Color Alone" (teams differ by banner device, lion vs. lions, as well as
    colour; verify before claiming).

## C. Build 1.0 (n) for release

13. **[code] Review prompt.** Native only, at a natural pause, never from a button:
    - JS (`end(win)` in `ios/WebGame/index.html`): when `win && level >= 2`, about 1.5 s after the
      Victory card appears (the card shows at +900 ms), call
      `window.webkit?.messageHandlers?.oereview?.postMessage(level)`. In the browser build this does
      nothing.
    - Native (`ios/OEWebGame.m`): register a second script message handler, `oereview`. On receipt,
      if this version hasn't asked yet (one `NSUserDefaults` key holding the version string), call
      StoreKit: `AppStore.requestReview(in: windowScene)` (iOS 16+, from a small Swift shim) with a
      fallback to `[SKStoreReviewController requestReviewInScene:]` for iOS 15. The deployment
      target is 15.0, and `SKStoreReviewController` is deprecated as of iOS 18.
    - Why level 2: the player has finished the tutorial and won twice, which is the "demonstrated
      engagement" Apple's HIG asks for. A Victory screen is a pause, not mid-task. The system shows
      the prompt at most 3 times in 365 days, and it does nothing in TestFlight builds, so test it
      in a debug build.
    - Optional: a "Rate Medieval Ages" link in the pause menu that opens
      `https://apps.apple.com/app/id6821430069?action=write-review` (Apple's recommended persistent
      link; the system prompt itself must not be tied to a button).
14. **[code] Alternate icon for PPO** (see `custom_product_pages.md`, Test 2): add
    `AppIcon-Helmet` to the asset catalog and include it in the build, so an icon test is possible
    later without another release.
15. **[code] Small fixes the captures exposed:** the "+10" pickup text is drawn as "++10" when the
    string already has a "+". Floating damage numbers overlap in large melees (they're readable in
    the HUD screenshots, but busy).
16. Bump `CURRENT_PROJECT_VERSION`, archive, upload. Run one last **TestFlight smoke test on device**
    with the exact build: Begin, play level 1, win, and check that the review prompt doesn't fire in
    TestFlight (expected), the privacy link opens, and music plays.

## D. Release strategy

17. **Pre-order: decide.** Apple allows a pre-order "2 to 180 days" before release for a new app,
    and free apps qualify. Pre-orders auto-download on release day, and each pre-order counts toward
    the conversion rate. The pre-order build must still be approved and "complete and deliverable
    as submitted" (2.3.11).
    - **For:** two to four weeks of pre-order lets the YouTube Shorts and TikTok promos point at a
      live page and collect demand, and it gives a fixed date for the featuring nomination.
    - **Against:** the game is already playable on the web and in TestFlight, and pre-orders delay
      ratings.
    - **Recommendation:** a 3–4 week pre-order if the release build is approved by early November
      (launch before the holiday slowdown). Otherwise release directly.
18. **Featuring nomination:** send it as soon as the date is fixed, and at least 3 weeks ahead
    (`featuring_nomination.md`).
19. **Release:** manual release (not automatic) so the launch day lines up with the promo posts.
    Publish "The No Mercy Challenge" In-App Event the same day, or up to 14 days earlier if the app
    is on pre-order (`in_app_events.md`).
20. **After approval:** create the three custom product pages and the campaign links
    (`custom_product_pages.md`). Put the right link on every Short, the TikTok bio and the GitHub
    Pages site.
21. **Web/marketing site:** add the official black "Download on the App Store" badge (from
    https://developer.apple.com/app-store/marketing/guidelines/ — don't modify, angle or animate
    it; minimum 40 px on screen; one badge per layout). Get the short link, QR code and embed code
    from Apple's Marketing Tools (toolbox.marketingtools.apple.com). Wording: "Medieval Ages for
    iPhone" and "Download on the App Store", never "iPhone App Store" or "Apple App Store".

## E. Metrics to watch (App Store Connect > Analytics)

Apple's definitions (https://developer.apple.com/help/app-store-connect/view-app-analytics/view-acquisition-sources/):
**conversion rate = total downloads ÷ unique impressions**. Total downloads include redownloads.
The funnel is unique impressions → unique product page views → total downloads.

| Metric | Why | When to act |
|---|---|---|
| Conversion rate by source (Search, Browse, Web referrer, App referrer) | Search conversion measures the icon, name, subtitle and first screenshot; web and app referrer conversion measures the CPPs | after ~1,000 impressions per source |
| Impressions from Search, and search terms (where shown) | tells whether the keyword set is being found | revise keywords with the next version |
| Product page views → downloads | page persuasion apart from search placement | low → run PPO Test 1 |
| Campaign (ct) downloads per Short | which promo earns installs, not just views | weekly |
| Retention: Day 1 / Day 7 | Apple's example: "day 7 retention rate … is 20%" — measure it, don't assume it | after the first 2 weeks |
| Sessions per active device | whether players get past level 1 | — |
| Crashes ("average number of crashes per session") | a WKWebView game can be killed for memory on older iPhones (~140 MB of assets) | any non-zero → investigate |
| Ratings and reviews | respond to every early review in ASC (the reviewer is notified; the response can be edited later) | daily in launch week |

PPO results log (fill in as tests run):

| Test | Dates | Traffic share | Result | Confidence |
|---|---|---|---|---|
| 1. First screenshot | | | | |
| 2. Icon | | | | |
