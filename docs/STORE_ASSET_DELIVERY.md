# Store asset delivery: Google Play Asset Delivery and Apple Background Assets

Research and plan only. No game code, build or store changes were made. Limits below were read from official pages on **2026-11-21**.
Repo measurements are from this worktree (`feature/telemetry-retention`).

## 0. Answer in short

| Question | Android (Play) | iOS (App Store) |
|---|---|---|
| Does today's 233 MB web root fit without any asset delivery? | **Yes.** Base module limit is 500 MB compressed. The Android project already copies `ios/WebGame` into `assets/game/`. | **Yes.** Limit is 4 GB uncompressed app, 500 MB executable. |
| Does it fit under 200 MB? | No, but 200 MB is only a non-blocking "large app" dialog on mobile data (Play), and a default prompt on cellular (App Store, user setting). Not a rejection. | Same. |
| Is asset delivery needed now? | No. | No. |
| When does it become useful? | When the web root heads toward ~350-400 MB (many civs, languages, Imperial), or to shrink the first install. | Same trigger, but it is **iOS 26+ only** (see section 7), and the app targets iOS 15 today. |
| Cost | Free, hosting included. | 200 GB hosting included with the Developer Program. |

The owner's premise ("Play allows you to store game assets in their cloud") is correct. The practical finding is that the first Android release does not need it. PAD is a growth and install-size tool, not a blocker.

## 1. Verified limits

### Google Play (Android App Bundle)

Source: https://support.google.com/googleplay/android-developer/answer/9859372 (read 2026-11-21), https://developer.android.com/guide/playcore/asset-delivery (read 2026-11-21), https://developer.android.com/guide/playcore/asset-delivery/integrate-java (read 2026-11-21), https://developer.android.com/guide/playcore/asset-delivery/test (read 2026-11-21). Limits are on **compressed download size**.

| Item | Limit |
|---|---|
| Base module | 500 MB |
| Individual feature module | 500 MB |
| Individual asset pack (any delivery type) | 1.5 GB |
| Cumulative: all modules + install-time asset packs | 4 GB |
| Cumulative: on-demand + fast-follow asset packs | 30 GB |
| Asset packs per app bundle | 100 |
| Largest app overall on Google Play | 34 GB |
| Apps over 1 GB | must target minSdk 21 or higher |
| Over 200 MB | users on mobile data see a non-blocking dialog on install |
| Legacy APK publishing | 100 MB per APK (AAB is the way) |

Other verified rules:
- Delivery modes: `install-time` (split APKs at install, counts toward the Play listing size, read through `AssetManager`), `fast-follow` (starts automatically after install without opening the app, does not count toward listed size), `on-demand` (requested by the app while running).
- Fast-follow and on-demand packs are expanded into the app's internal storage; their path is read with `AssetPackManager.getPackLocation(name).assetsPath()` and must be re-checked on every launch (updates or cleared data invalidate it). Treat files as read-only.
- Install-time needs free space of two times the pack size; fast-follow/on-demand need "a few hundred extra MB".
- Downloads over 200 MB on non-Wi-Fi do not start until the user consents; the pack sits in `WAITING_FOR_WIFI` and the app calls `showConfirmationDialog()`. If the app never calls it, the download resumes only on Wi-Fi. `REQUIRES_USER_CONFIRMATION` can occur for sideloaded apps and the dialog then updates the app.
- Asset pack names: start with a letter, letters/digits/underscores only. Asset packs hold assets, not executable code.
- Gradle: Android Gradle Plugin 4.0.0 or later, `com.android.asset-pack` plugin per pack, packs listed in `android.assetPacks` and `settings.gradle`. Library for fast-follow/on-demand: `com.google.android.play:asset-delivery:2.3.0` (or `-ktx`). PAD requires an app bundle (AAB), not an APK.
- Cost: PAD is free and Google Play hosts the packs.
- Not stated by the docs I read: a PAD-specific minSdk. The only minSdk statement found is the 1 GB rule above. This repo already has minSdk 26.

### Apple (App Store)

| Item | Value | Source (read 2026-11-21) |
|---|---|---|
| Max uncompressed app size, iOS 9+ | 4 GB | https://developer.apple.com/help/app-store-connect/reference/app-uploads/maximum-build-file-sizes |
| Max executable (`__TEXT` total), iOS 9+ | 500 MB | same |
| Apple-hosted asset pack total per app record | 200 GB | https://developer.apple.com/help/app-store-connect/reference/apple-hosted-asset-pack-size-limits/ |
| Apple-hosted asset pack count per app record | 200 (the page says 200; a search snippet of the same page said 100, so recheck in App Store Connect) | same |
| Per-pack size limit | **Not documented** on the limits page or the "Creating managed asset packs" page | https://developer.apple.com/documentation/backgroundassets/creating-managed-asset-packs |
| Total counting rule | maximum size of each pack over all eligible versions, summed; 80% warning email; the same file in two packs counts twice | limits page |
| Product page "Up to" size | includes non-localized essential packs plus the largest localized essential pack | limits page |
| Background Assets (`AssetPackManager`) availability | iOS, iPadOS, macOS, Mac Catalyst, tvOS, visionOS **26.0 and later**; not watchOS | https://developer.apple.com/documentation/backgroundassets/assetpackmanager |
| Download policies | `essential` (downloads as part of installation, counted in the App Store progress), `prefetch` (during install, continues after), `onDemand` (only when the code requests it) | creating-managed-asset-packs |
| Manifest | `assetPackID`, `downloadPolicy` (`installationEventTypes`: `firstInstallation`, `subsequentUpdate`), `fileSelectors` (file or directory, relative to the dir where the tool runs), `platforms` | same |
| Tooling | `xcrun ba-package template -o Manifest.json`, then `xcrun ba-package Manifest.json -o Pack.aar`. Upload with Transporter, `altool`, iTMSTransporter or the App Store Connect API. Local test server `xcrun ba-serve` plus Development Overrides on the device (HTTPS, a test CA) | creating-managed-asset-packs and https://developer.apple.com/videos/play/wwdc2025/325/ |
| Info.plist keys | `BAAppGroupID`, `BAHasManagedAssetPacks` = YES, `BAUsesAppleHosting` = YES; needs a "Background Download" app extension target (Apple-Hosted, Managed) and an App Groups capability | https://developer.apple.com/documentation/backgroundassets/downloading-apple-hosted-asset-packs |
| Pack versions | independent of app builds; submitting a version for the App Store replaces the live version for **all** installs including older app versions | WWDC25 session 325 |
| On-Demand Resources (ODR) | **Deprecated as of iOS 27.** From early 2027 App Store Connect no longer accepts ODR uploads from new apps or apps that never used it. Not an option for us. (Limits for reference: iOS 18+ pack 8 GB, 1000 packs, 70 GB hosted) | https://developer.apple.com/help/app-store-connect/reference/app-uploads/on-demand-resources-size-limits/ |
| Download-over-cellular rule | Not on an official Apple page I could reach. Press coverage (9to5Mac, MacRumors, June 2019) says iOS 13 replaced the hard 200 MB cap with a user setting whose default asks before apps over 200 MB; it does not block. Treat as unverified | news only |

App Review wording (https://developer.apple.com/app-store/review/guidelines/):
- 2.5.2: "Apps should be self-contained in their bundles, and may not read or write data outside the designated container area, nor may they download, install, or execute code which introduces or changes features or functionality of the app, including other apps."
- 4.2.3(ii): "If your app needs to download additional resources in order to function on initial launch, disclose the size of the download and prompt users before doing so."
- 4.7 allows HTML5/JavaScript mini games "not embedded in the binary", with extra rules (index of software, age rating, filtering, no native API exposure). That clause is for catalog apps hosting third-party mini games; we are not one, and we should not rely on it.
- Apple-hosted packs through Background Assets are Apple's own mechanism, so media in them is fine. The safe reading for us: **all HTML and JS ship in the app bundle; only images, audio and data go in packs.** See the audio-banks pitfall in section 6.

## 2. What the repo contains today

Web root `ios/WebGame` = 233 MB by `du` (the `du` figure includes 4 KB block slack on about 10,400 small PNGs; summed byte sizes are lower, roughly 138 MB for sprite sets plus 5 MB masks and 66 MB audio; the README says 212 MB, an older figure). Same files feed iOS (`release/open-empire-mobile` is a symlink to `../ios/WebGame`) and Android (`android/app/build.gradle.kts` task `syncGameAssets` copies it into `assets/game/`).

Android project: **it exists in this repo** at `android/` (applicationId `com.nathanaelguitar.medievalages`, minSdk 26, targetSdk 36, versionName 1.2). `MainActivity.kt` already uses `WebViewAssetLoader` with `AssetsPathHandler` at `https://appassets.androidplatform.net/game/index.html`. The CanopyChat repo's android modules are a different app and are not involved.

iOS: `release/project.yml` (xcodegen) deployment target iOS 15.0, bundle `com.nathanaelguitar.medievalages`, resources = the whole `open-empire-mobile` folder. `ios/OEWebGame.m` loads `index.html` with `loadFileURL:allowingReadAccessToURL:`. No iOS `.app` of the current build exists on this Mac, so the iOS size is **not measured**; the macOS target `~/Applications/MedievalAgesMac.app` is 220 MB, and the iOS `.app` will be about the same (web root plus a small binary); the compressed download will be somewhat smaller because only the JS and some PNGs compress.

### File groups (bytes summed, MB)

| Group | MB | Notes |
|---|---|---|
| Entry: `index.html` + 24 game `.js` files (`world_inline.js` 0.65, `lang_es.js` 0.1, etc.) | about 3.5 | `index.html` is 0.6 MB and holds the game |
| `vendor/` + `img/` | 0.7 + 2.6 | grounds, heralds |
| Sprite manifests (`sprites/manifest_*.js`) | 2.7 | 28 files, loaded by script tags in `index.html` |
| Building / resource sprites (`med_*`, `res_*`) | 5.7 + 0.3 | |
| Masks (`sprites/masks/`) | 4.9 | team-colour strips |
| Villagers m + f (2048 frames) | 22.2 | frames are lazy-loaded images, the manifests are eager |
| Infantry sets: man_at_arms, two_hander, longsword, archer, crossbow, longbow, pike | 2.1, 2.1, 2.1, 4.9, 4.9, 2.0, 5.4 | |
| Cavalry/mounted: knight 4.9, hobelar 3.8, mxbow 4.1, mhc 4.1, mhcf 2.3, mlong 2.9, pony 0.5, jn (Jinete) 9.7 | 32.3 | |
| Siege: ram 5.9, mangonel 7.0, springald 5.3, bombard 25.4 | 43.6 | bombard is the single biggest set |
| Condottiero 2.0, berserker 2.3, animals 3.3 | 7.6 | Condottiero set is installed, tag deliberately absent |
| Audio: voice banks (en `voice_bank` 4.0, de 4.3, es 5.7, fr 4.5, it 6.0, pt 5.5, sco 3.9) | about 34 | `audio/voice_*_bank.js` |
| Audio: music (dusk_a 4.3, dusk_b 4.3, noble 4.0, march 2.1) | 14.7 | |
| Audio: narration (`narr_bank` 9.9, `es_narr_bank` 1.4), campaign banks (12 files) | 11.3 + about 4.8 | |
| Audio: `sfx_bank` 2.9, `ui_bank` 0.9 | 3.8 | |

Key fact for the design: **the audio "banks" are `.js` files that hold base64 WAV/audio** (`window.PE_AUDIO[...] = {"clips":["UklGR..."]}`), loaded by script tags. Base64 inflates the data by a third, and these files are code to a store reviewer's scanner. `docs/ARCHITECTURE.md` also records that `fetch` against `file://` is blocked, so sprites load as `<img>` and tinting avoids `getImageData` (file:// taints every canvas; `docs/CASTLE_AGE.md`).

Growth (`docs/IMPERIAL_AGE.md`, `docs/OVERWORLD_DESIGN.md`): minimal Imperial about +10 MB (+4%), full Imperial 36-46 MB, a civ with its own roster about +30 to +60 MB plus about 5-6 MB per voice language, Holy Roman Empire, Italy and Portugal are planned, then Vikings (Old Norse voices). Projected web root with three more civs and full Imperial: roughly 350-450 MB. That still fits the Android base module (500 MB compressed, PNG and base64 compress poorly, so treat 1:1) only barely, which is the real trigger for PAD. Lazy loading does not shrink the download.

## 3. Recommended asset-pack layout (when we need it)

Nothing here is forced by the 1.5 GB per-pack limit; it is organised for install size, updates and download UX.

### Android

| Pack | Delivery | Contents | Size (today) |
|---|---|---|---|
| base module | n/a | `index.html`, all `.js` except sprite manifests, `vendor/`, `img/`, sprite manifests, `lang_*.js`, `world_inline.js`, the intro film, UI/SFX banks, building and resource sprites, masks | about 22 MB |
| `core_units` | install-time | villagers, the default roster (man_at_arms, archer, crossbow, longbow, pike, knight, siege kit actually used in campaign 1) | about 45 MB |
| `core_audio` | install-time | `sfx_bank`, `ui_bank`, one music track, default-language voice bank, campaign 1 | about 25 MB |
| `civ_<name>` (spain, hre, italy, ...) | fast-follow | the civ's unique units + its voice bank | 10-40 MB each |
| `voices_<lang>` | fast-follow or on-demand | `voice_<lang>_bank`, `<lang>_narr_bank`, `<lang>_camp_*` | 4-8 MB each |
| `siege_heavy` | on-demand | bombard 25.4 and other late siege | about 26 MB |
| `imperial` | on-demand | Imperial Age units and buildings | 10-46 MB |
| `music_extra` | fast-follow | the other three music tracks | about 12 MB |

Today's total fits in the base module alone, so the first step is to change nothing. Everything above is the target if the total passes ~350 MB or if we want a smaller first install.

### iOS (Background Assets, iOS 26+ only)

Same grouping, using `essential` (installed with the app, shown in the App Store progress) for `core_units` and `core_audio`, `prefetch` for `civ_*` and `music_extra`, `onDemand` for `voices_<lang>`, `siege_heavy`, `imperial`. The base app keeps all HTML and JS. Packs contain only PNG, audio files and JSON. Per-pack size is undocumented, so keep packs at or below about 500 MB and do not depend on more.

## 4. WebView loading design

### Android (design is small because the loader already exists)

Today `WebViewAssetLoader` maps `https://appassets.androidplatform.net/game/x` to `assets/game/x`. The page URL is same-origin, so canvases are not tainted and `fetch` works.

Plan:
1. Keep `index.html`'s relative URLs unchanged (`sprites/x.png`, `audio/x.js`).
2. Install-time packs: their files are merged into the app's `AssetManager`, so `AssetsPathHandler` serves them as long as the pack's `src/main/assets/` mirrors the `game/` prefix (`core_units/src/main/assets/game/sprites/...`). No loader change.
3. Fast-follow and on-demand packs live in internal storage (`getPackLocation(...).assetsPath()`), not in the `AssetManager`. Add one custom `WebViewAssetLoader.PathHandler` that, for a request path, checks a small manifest (`path -> pack`), asks `AssetPackManager` for the pack location, and opens a `FileInputStream` with the MIME type from the extension. Return a 404 `WebResourceResponse` with a null stream when the pack is missing, so the game's image `onerror` path runs. `InternalStoragePathHandler` cannot be reused: it only serves directories inside `getDataDir()` or `getCacheDir()` and refuses some subdirectories (`app_webview`, `databases`, `lib`, `shared_prefs`, `code_cache`); pack folders are Play-managed, so write a custom handler. Verified that handlers are called on a worker thread (`@WorkerThread`).
4. Pitfalls: do not cache the pack path across launches; do not use `file://` (no cross-origin access from the same-origin page); serve `.js` banks as `application/javascript`; audio is base64 inside JS and decoded with `decodeAudioData`, so no Range support is needed. If banks are ever converted to raw `.m4a`/`.ogg`, the handler must answer `Range` requests (206 with `Content-Range`) for `<audio>` and media streaming. The existing code stores `mp4` and `m4a` uncompressed (`noCompress`), which also matters for `AssetManager.openFd` on the intro film.
5. Game code: lazy sprite manifests already exist. Add a tiny `OE_PACKS` readiness gate in the loader (for example `await window.OEAndroid.packReady('civ_spain')` before a civ's sprites are requested), and a "missing pack" state for sprites. That is the only game-side change and it is not needed for install-time-only releases.

### iOS (only if Background Assets is adopted)

Today `loadFileURL:allowingReadAccessToURL:` gives `file://` and a read boundary of the `open-empire-mobile/` directory only. Pack files live in a system-managed location outside that directory, so file:// cannot read them. `AssetPackManager.url(for:)` and `contents(at:searchingInAssetPackWithID:)` give access.

Plan (API shape from the `WKURLSchemeHandler` and `WKWebViewConfiguration` APIs; not fetched this session, confirm in Xcode 26 docs when implementing):
1. Register a custom scheme, for example `app://game/`, with `setURLSchemeHandler:forURLScheme:` (WKWebView cannot take over `http`/`https`). Load `app://game/index.html`.
2. In `startURLSchemeTask:`, resolve the request path: first the main bundle (`open-empire-mobile/...`), then, if absent, the Background Assets pack (`AssetPackManager.shared.url(for: FilePath(path))`). Answer with an `NSHTTPURLResponse` (status 200, `Content-Type`, `Content-Length`, `Access-Control-Allow-Origin: *` is not needed for same origin).
3. Same-origin: every request is `app://game/...`, so canvases are not tainted and `getImageData`, `fetch` and `XMLHttpRequest` start working. That is a bonus, but nothing depends on it; the existing tint path stays.
4. Range: only needed for raw `<audio>`/`<video>` (answer 206 with `Content-Range`); not needed for base64 audio in JS.
5. Relative URLs in `index.html` resolve against `app://game/index.html`, so no HTML change.
6. Risks: the `WKURLSchemeHandler` change affects the shipped iOS app's every request; it needs the full regression run (`feedback_no_regressions`, on-device QA by the owner, no automation of his phone). Request cancellation (`stopURLSchemeTask:`) must be handled, and a task must not be completed twice. Background Assets in packs may be absent (still downloading); the handler returns a 404 and the game shows its "downloading" card.

## 5. Download UX

- Single shared card in the game UI ("Downloading extra content: 42 MB of 118 MB"), the existing loading-card style, shown only when a needed pack is not ready.
- Android: `getPackStates()` first to show the size before fetching (the docs require disclosing the download size), `registerListener` for progress, handle `WAITING_FOR_WIFI` by showing "Wi-Fi needed, or use mobile data" with a button that calls `showConfirmationDialog()`, and `REQUIRES_USER_CONFIRMATION`, `FAILED` (retry), `CANCELED`. Check status at every launch; resume paused fast-follow packs with `fetch()`. Over 200 MB without Wi-Fi the system will ask by itself.
- iOS: `statusUpdates(forAssetPackWithID:)` for progress; essential packs are in the App Store install progress; for on-demand call `ensureLocalAvailability(of:requireLatestVersion:)`. Guideline 4.2.3(ii): if the game needs a download at first launch, show the size and ask first. Keep the first-launch path playable with only `essential` content.
- Offline: the first session must be fully playable from the base plus install-time content (campaign 1, default civ, default voice language). A civ or language not downloaded is greyed out with "Needs a download (X MB)" and falls back to the default voice language. After an app update, fast-follow and on-demand packs may be re-downloaded, so show an "Update in progress" state.

## 6. Build and test workflow

### Android
1. Add `:core_units` and the other packs as `com.android.asset-pack` modules (`packName`, one `deliveryType` each), list them in `android.assetPacks`, include them in `settings.gradle.kts`; add `com.google.android.play:asset-delivery-ktx:2.3.0` for fast-follow/on-demand.
2. `syncGameAssets` now copies everything into the base module. Replace it with a per-pack sync (a `fs.sync` per pack from a path allow-list).
3. `./gradlew :app:bundleRelease`, then `java -jar bundletool-all.jar build-apks --bundle=app.aab --output=out.apks --local-testing` and `bundletool install-apks --apks=out.apks`. Local testing: install-time packs install with the app; fast-follow behaves like on-demand (request manually); no network errors, no Wi-Fi-wait case, uninstall before reinstalling.
4. Then Play internal app sharing for real behaviour, and the internal testing track. Check the Play Console "app size" and "install size" before promoting.
5. Convert the base64 `.js` audio banks to raw audio files in the pack (about 25% smaller) only if size matters; it needs a loader change and the `Range` handler.

### iOS
1. Add a Background Download extension target (Apple-Hosted, Managed), an App Group on both targets, and the three Info.plist keys; deployment target must be iOS 26 for the code path, or wrap the use in `if #available(iOS 26.0, *)` (see decisions).
2. Write one manifest per pack (`xcrun ba-package template`), build `.aar` files with `xcrun ba-package`, upload with Transporter or `altool`/iTMSTransporter.
3. Test locally with `xcrun ba-serve` and Development Overrides on a test device, then TestFlight, then submit the packs together with the build.
4. Release rule from WWDC25: a new live pack version affects every installed app build, so keep pack file names and paths backward compatible.

## 7. Effort (agent-hours) and the smallest first step

| Work | Estimate |
|---|---|
| Android first release as is (233 MB in base) | 0 h of PAD work (already built) |
| Android: install-time packs only (Gradle modules, per-pack sync, verify `AssetsPathHandler` serves them, bundletool local test) | 4-6 h |
| Android: fast-follow/on-demand, custom PathHandler, progress/Wi-Fi card, offline fallbacks, tests | 10-14 h |
| iOS: Background Assets (extension target, manifests, upload, `WKURLSchemeHandler`, loader gate, regression run) | 16-24 h, plus owner's on-device QA |
| Optional: convert base64 audio banks to raw audio | 4-6 h |

Minimal first step: **measure, do not build.** Build the Android AAB as is (`bundleRelease`), read the compressed download size in Play Console or with `bundletool get-size total`, and confirm it is under 500 MB. If so, ship Android without PAD. Do the install-time pack split only when the web root passes about 350 MB.

## 8. Risks and open questions

Risks:
- Android base module is 500 MB compressed, install-time packs share a 4 GB cumulative limit; the Play "over 200 MB" dialog will appear for the current build (non-blocking).
- Background Assets requires iOS 26.0, but the release project targets iOS 15.0. Users on iOS 15-25 cannot use it, so the iOS app would need either (a) a larger bundle for them (keep today's all-in-bundle build as the fallback), which gives no size benefit for those users, or (b) raise the deployment target to iOS 26. ODR is deprecated (iOS 27) and closes to new apps in early 2027, so it is not an alternative.
- Apple's per-pack size limit is undocumented on the pages I could read; Apple lists "installation of large asset packs may fail" as a known issue in the June 2026 release notes (search snippet, not opened). Pack versions are global, so a bad pack version affects all installs.
- App Review: shipping JS or HTML in a pack would risk guideline 2.5.2; keep code in the bundle and convert the base64 `.js` audio banks to raw audio or JSON before moving them to a pack.
- Changing the iOS load path from `file://` to a custom scheme touches every request in the shipped app; it needs the regression suite and the owner's on-device check.

Needs the owner (only these):
1. **Play Console access** for the Android listing, and confirmation that the first Android release can be the all-in-base AAB (about 233 MB, a non-blocking dialog on mobile data) without PAD.
2. **minSdk 26 and iOS deployment target**: is it acceptable to keep minSdk 26, and for iOS, is it acceptable that Background Assets only helps iOS 26+ users (or should iOS stay all-in-bundle until we decide to raise the target)?
3. Whether install-time only is acceptable for the first release of any future split (no on-demand download UX).
4. Whether a "download extra civs and languages" screen in the game is the product direction, because it drives the UX work in section 5.
