# Native cloud saves for Medieval Ages

Written 2026-11-22. Status: implemented behind the remote-config flag `cloud_save` (default OFF), headless-tested, **not** run on a real device, nothing deployed, no capability enabled in any portal,
no account created. Code: `ios/WebGame/cloudsave.js`, `ios/OECloudKVS.h` (+ hooks in `ios/OEWebGame.m`, `macos/OEMacWebGame.m`), `MainActivity.kt` (`CloudBridge`). Tests:
`tests/unit/cloudsave.test.cjs`, `tests/test_cloudsave.py`.

## 0. The answer in one table

| | iPhone / iPad / Mac | Android | Browser |
|---|---|---|---|
| Service | **iCloud key-value store** (`NSUbiquitousKeyValueStore`), through a Foundation-only Objective-C bridge (`oecloud`) | **Android Auto Backup** of one file under `filesDir` (`OEAndroidCloud`) | none natively: needs the optional account link (section 7, designed, not built) |
| What it gives | live-ish sync between the player's own devices (iCloud delivers in the background, "several times per minute at most") | **restore on reinstall / new phone only**, about once a day, may never run | n/a |
| Cost to us | $0 (counts against nothing we pay for) | $0 | $0 until a server blob exists (section 7) |
| Needs from the owner | iCloud capability on the App ID + 2 entitlement lines + 1 build flag (section 10) | nothing: Auto Backup is already on (`allowBackup="true"`) | later: Worker route |
| Stored by us on a server | nothing | nothing | one R2 object per **linked** player only |

Deviations from the owner brief, stated plainly:

* **Android is restore-only, not sync.** The brief names Google Play Games Saved Games for "automatic backups and restoration". Auto Backup does restore on reinstall and on a new phone for free
  with zero setup, but it never syncs two phones live and Google runs it roughly once a day when the phone is idle, charging and on Wi-Fi ("a device might never back up"). Play Games
  Services Saved Games (3 MB per save, free, live sync, conflict API) is the right upgrade for live sync between two Android devices, but its Play Console chain (Cloud project, OAuth
  client, SHA-1, consent screen, "up to 24 hours" to activate, player needs a PGS profile) is owner work in a console, so it is **designed as the adapter swap but not built**
  (section 3.2). The JS engine is unchanged by that swap: an adapter that implements `info / get / set / remove`.
* **"Keep both" is a backup-list entry, not a second playable slot.** The game has ONE open-world slot; a second playable kingdom would be an engine change. "Keep both" stores the
  cloud side in "Restore from backup" (kept: it is not rotated out like the others), and this device continues. The player can open the other kingdom later from that list.
* **iPad runs the iPhone target** (`TARGETED_DEVICE_FAMILY: "1"`, iPhone app in compatibility mode). Same bundle id, same team, same store as the iPhone build: it shares the iCloud store
  with no extra work. The Mac target is a separate target with the **same bundle id** (Universal Purchase), so it reads the same store.
* **"Synced" on Apple means "handed to iCloud".** iCloud gives no delivery receipt; the status line says Synced when the local write succeeded and the system takes it from there.

## 1. What exists today (audit)

### 1.1 The save system

* **SaveV1** (`ios/WebGame/save.js`, `docs/SAVE_V1.md`, version 1): `PE_SAVE.serialize()` is a checksummed (FNV-1a) JSON snapshot of the running world, validated on load, never throws; `autosave(slot)`
  writes localStorage `pe_save_v1[:slot]` plus a `:sum` summary and keeps the previous good copy as `:prev`. A snapshot from a newer build (version 2) is refused (tested by
  `tests/test_save_migration.py`: the game then starts a fresh world). `pack`/`unpack` already gzip + base64 for upload (`z:` prefix; `j:` plain JSON if `CompressionStream` is missing).
* **Slots:** `pe_save_v1` = the skirmish Continue card; `pe_save_v1:roam` = the open world; `pe_save_v1:s<id>` = one per village you entered (battle instances never save: `PE_VILLAGE.noSave`).
* **Roam sidecar `pe_roam_v1`** (written by `PE_ROAM.save()` right after the slot): home node and seed, window origin and dormant chunks, age (`ag`), encounters (`enc`: seen / visited / **relics** /
  incidents), fog, home army (`hm`), diplomacy (`dip`), scout, raid, enemy difficulty (`df`), **local rating (`mm`)**, vikings, saracens, realm state (`rl`: `sub` = subjugated realms),
  **banner (`bn`)**, `savedAt`. An old save lacking a module key is tolerated by every module ("an old save has none").
* **Legacy overworld** `pe_world_v1` (`overworld.js`): army position, discovered tiles, treasury, roster, places, `enc` with relics. Still written when the old World map is used.
* **Save frequency:** `autosaveNow()` every 20 s while a match is playing and the page is visible, and on `visibilitychange` (hidden) and `pagehide`
  (`index.html`); the roam additionally on its own triggers. Nothing saves a campaign mission, a tutorial or a finished match.
* **Instances / tabs:** one WebView per app. In a browser two tabs share one localStorage and nothing listens for the `storage` event (a pre-existing single-tab assumption; the browser has no cloud save anyway).

### 1.2 Every localStorage key (`pe_*`)

"Sync" = included in the cloud envelope (`cloudsave.js isSynced`). Sizes: see 1.3.

| Key | Holds | Sync |
|---|---|---|
| `pe_save_v1:roam`, `:roam:sum` | the open-world snapshot (units, buildings, terrain planes, resources, your home village) and its summary | **yes** |
| `pe_roam_v1` | roam sidecar (above): age, relics, realm / kingdoms, banner copy, rating copy, fog, diplomacy | **yes** |
| `pe_save_v1:s<id>`, `:s<id>:sum` | one saved village / instance each | **yes** (dropped first if the envelope is too big) |
| `pe_save_v1`, `pe_save_v1:sum` | the skirmish Continue slot | **yes** (dropped first if too big) |
| `pe_save_v1:*:prev` | last good copy of a slot (local safety net) | no (derivable) |
| `pe_world_v1` | legacy overworld state incl. collected relics | yes |
| `pe_banner_v1` | **king customisation**: your banner {bg, fg, initials, shape, trim} | **yes** |
| `pe_camp_sco`, `pe_camp_eng`, `pe_camp_hyw_eng`, `pe_camp_hyw_fra`, `pe_camp_diff`, `pe_camp_diff_hyw`, `pe_last_camp` | campaign progress per side / difficulty / last mission | **yes** |
| `pe_level_unlocked` | unlocked skirmish levels | **yes** |
| `pe_diff` | chosen difficulty + adaptive flag | yes |
| `pe_mmr_local` | hidden LOCAL offline rating (`ratinglocal.js`); also mirrored in the sidecar (`mm`) | yes now; **excluded the day server ratings exist** |
| `pe_civ`, `pe_foe`, `pe_side` | the civ you picked (tied to the world) | yes |
| `pe_tutorial_done`, `pe_intro_seen` | tutorial / intro seen | yes |
| `pe_king_prefs` (does not exist yet) | the king system's loadout PREFERENCES, relic DISCOVERY flags and recovery deadlines (`docs/KING_ECONOMY.md` section 12); merged on restore (section 6) | **yes, when it lands** |
| `pe_king` (does not exist yet) | the king economy's treasury cache of `GET /king/me` (balance, owned items, token) | **NEVER** (server-authoritative; always re-fetched) |
| `pe_civ_owned`, `pe_civ_paid` | **civ unlock flags (entitlements)** (`civ_unlock.js`) | **NEVER** |
| `pe_cfg` | remote-config cache | no |
| `pe_sess` | browser sign-in session token | **NEVER** |
| `pe_iid`, `pe_first`, `pe_first_run`, `pe_tel`, `pe_telforce`, `pe_notel`, `pe_v2_day`, `pe_v2_m`, `pe_v2_perf`, `pe_ret_*`, `pe_review_ts`, `pe_wins`, `pe_ref_*`, `pe_notify`, `pe_notify_mail`, `pe_push_on`, `pe_fb_*` | install / telemetry / referral / retention / review / consent identifiers and counters | **NEVER** (per-install, and some are consent records) |
| `pe_lang`, `pe_vol_sfx`, `pe_vol_music`, `pe_music`, `pe_muted`, `pe_keys_seen2`, `pe_hint_homehold` | device settings and one-shot hints | no |
| `pe_world`, `pe_ow_return`, `pe_level_next`, `pe_sk_open`, `pe_tut_voice`, `pe_tut_full`, `pe_tut_go` | transient navigation flags | no |
| `pe_cs_state`, `pe_cs_ring`, `pe_cs_b_<id>` | this feature's own state and backup ring | no |

**Does it exist? answers.** *King customisation:* yes, the banner (`banner.js`; initials, shape, colours, trim); there is no player name or avatar. *Achievements:* **none exist** in the repo
(no key, no code): nothing to sync, and the envelope has no field for them. *Relics:* two different things. (1) The single-player world's **collected / discovered** relic ids live in the roam sidecar `enc.relics` (and `pe_world_v1`) and travel inside the save: that is
progress, and the free "discovery" the king economy reports to the server. (2) **Owned relics** (bought with silver, serials, Royal Treasury; `docs/KING_ECONOMY.md`, `king-worker`) are **server-authoritative** (D1 `ownership`
rows) and are deliberately **not** in the cloud save: they are re-fetched with `GET /king/me` after sign-in on any device. The king-economy design (its section 12) and this design agree on that split. *Kingdoms / villages:* the world slot, the village slots and `rl.sub`. *Purchases:* civ unlocks are device flags fed by StoreKit / Play Billing restore (`civ_unlock.js`): excluded.

### 1.3 Sizes (measured 2026-11-22, headless WebKit on the Spark, `scripts` in this repo's history)

| State | Raw | gzip | envelope (gzip + base64 + header) |
|---|---|---|---|
| Open world, fresh (t = 0): `pe_save_v1:roam` + sidecar + summaries + legacy state | 52 KB (slot 42.2 KB) | 9.4 KB | about 12.5 KB |
| Open world after 12,000 sim steps (750 s game time) | 52 KB (slot 43.0 KB) | about 9.5 KB | about 12.7 KB |
| Skirmish mid-game (`docs/SAVE_V1.md`: 65 units, 35 buildings, t = 60 s) | 84 KB | 16.7 KB | about 23 KB |
| Late game, 20 saved villages | **not measured**: modelled as 8 KB + 20 x about 15 KB (a village is the same SaveV1 shape as the skirmish figure) | about 310 KB | about 410 KB, still under the 900 KB cap |

The earlier measure also counted the local `:prev` copies; the cloud envelope excludes them. The cap (900 KB) is enforced in code: over it, the skirmish slot is dropped first, then
villages (biggest first), never the world or the sidecar; if the world alone does not fit, nothing is uploaded and the status says "too large to sync".

### 1.4 The native shells

* **iOS / Mac:** `WKWebView` loads the bundled `index.html` from `file://`; localStorage lives in the app's WebKit data store and survives relaunch, is removed with the app, and is not in any
  iCloud backup guarantee we control. Existing native bridge: `window.webkit.messageHandlers` `oelog`, `openURL`, `requestReview`, `audioMute` (+ Mac `gameActivity`, `pointerRegion`,
  DEBUG-only `oefile`, which writes only the multiplayer probe report). There is **no general file bridge**; this feature adds one narrow handler, `oecloud`, that can only touch two keys.
* **Android:** `WebView` with DOM storage enabled, origin `https://appassets.androidplatform.net`, a `window.webkit.messageHandlers` shim over the `OEAndroid` `@JavascriptInterface`.
  This feature adds a second interface, `OEAndroidCloud`.
* **Targets:** `release/project.yml`: iPhone target (device family 1 only), Mac target; both `com.nathanaelguitar.medievalages`, team `YPHP5T7N84`, so Universal Purchase and one shared KVS id.

## 2. Platform facts (official documentation, read 2026-11-22)

Quotations are from the pages named. Apple's `developer.apple.com/documentation` pages are JavaScript-rendered; they were read through Apple's own backing JSON on the same host.
Anything not confirmed on an official page is marked **UNVERIFIED**.

### 2.1 Apple

| Fact | Source |
|---|---|
| iCloud key-value store: "no more than 1024 keys"; "total amount of available storage space for all values is 1 megabyte"; "maximum size for a single value is 1 megabyte" (one 1 MB value leaves no room for another key); key strings max 128 UTF-16 characters. The older archived guide says 64 bytes UTF-8: the current page wins. Not deprecated. | https://developer.apple.com/documentation/foundation/nsubiquitouskeyvaluestore , https://developer.apple.com/library/archive/documentation/General/Conceptual/iCloudDesignGuide/Chapters/DesigningForKey-ValueDataIniCloud.html |
| Sync timing has no guarantee: "Don't rely on keys and values being available on the person's other devices immediately... Typically, iCloud limits updates to several times per minute." | https://developer.apple.com/documentation/foundation/nsubiquitouskeyvaluestore/synchronize() |
| A write over quota is dropped and `NSUbiquitousKeyValueStoreDidChangeExternallyNotification` fires with reason `NSUbiquitousKeyValueStoreQuotaViolationChange`. | same |
| Signed out: "If the device doesn't have an active Apple account, the changes remain only on the current device"; after sign-in the system forwards and reconciles. Conflicts resolve by latest value using device timestamps (archive guide). | the two pages above |
| Entitlement: only `com.apple.developer.ubiquity-kvstore-identifier`; no container needed. Xcode derives it from the bundle id when the iCloud capability is on. The current page says the app must be distributed through the App Store / Mac App Store. | https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.ubiquity-kvstore-identifier , https://developer.apple.com/documentation/xcode/configuring-icloud-services |
| A second app can share the store by setting the same `ubiquity-kvstore-identifier` explicitly ("change the iCloud container ID manually in the app's `.entitlements` file... to the ID of your primary app"). Here the iPhone and Mac targets share a bundle id and team, so the default value is already identical. | archive guide above |
| iCloud Documents / ubiquity container: "Limited only by the space available in the user's iCloud account" (counts against the **user's** quota, not ours); file coordination "mandatory"; conflicts through `NSFileVersion`, out-of-date versions must be deleted or they consume the user's quota. | https://developer.apple.com/library/archive/documentation/General/Conceptual/iCloudDesignGuide/Chapters/iCloudFundametals.html , .../DesigningForDocumentsIniCloud.html |
| GameKit Saved Games: `saveGameData`, `fetchSavedGames`, conflict API `resolveConflictingSavedGames`, `GKSavedGameListener player(_:hasConflictingSavedGames:)`; macOS 10.10+ and Mac Catalyst 13.1+; needs the iCloud capability with iCloud Documents, and "the player must have an iCloud account and enable iCloud Drive". No documented maximum size ("minimize the amount of data you save"). | https://developer.apple.com/documentation/gamekit/saving-the-player-s-game-data-to-an-icloud-account , https://developer.apple.com/documentation/gamekit/gksavedgame |
| Advanced Data Protection: iCloud Drive and CloudKit assets / fields marked encrypted are end-to-end encrypted. | https://support.apple.com/en-us/102651 , https://support.apple.com/guide/security/advanced-data-protection-for-icloud-sec973254c5f/web |
| Privacy label: "collect" means transmitting data off the device "in a way that allows you and/or your third-party partners to access it"; "You are not responsible for disclosing data collected by Apple." | https://developer.apple.com/app-store/app-privacy-details/ |
| Enabling a capability: Certificates, Identifiers & Profiles > Identifiers > Edit (Account Holder or Admin); provisioning profiles must be regenerated afterwards. | https://developer.apple.com/help/account/identifiers/enable-app-capabilities/ |
| Universal Purchase: the Mac build uses the same Apple ID, SKU and bundle id as the iOS app. | https://developer.apple.com/support/universal-purchase/ |

**UNVERIFIED (could not confirm on an official page):** whether KVS is affected by "iCloud Drive off" (the docs only talk about an Apple account); how Advanced Data Protection treats KVS and Game
Center saves; whether a team ID must match for a shared KVS id (assumed, and true here); whether TestFlight / development builds can use KVS (the page says App Store distribution); the
Developer ID / non-App-Store Mac story; CloudKit private-database quota text and the exact public-database free allowance (forum posts only); whether KVS or `ubiquityIdentityToken` is
reported non-nil with a KVS-only entitlement (this is why the bridge never gates on it: section 3.1); App Review specifics for KVS (none documented).

### 2.2 Google

| Fact | Source |
|---|---|
| Play Games Services Saved Games is in the current v2 SDK (`com.google.android.gms:play-services-games-v2`, `PlayGames.getSnapshotsClient`). Limits: "each saved game file has a maximum size of 3 MB" (cover image 800 KB). "You are not charged for saved game data in Google Cloud." Conflicts: `open()` returns `DataOrConflict`, `resolveConflict(...)`, or `RESOLUTION_POLICY_MOST_RECENTLY_MODIFIED`. Reads and writes work offline and sync on reconnect. v2 signs in automatically at launch; no PGS profile gives `SIGN_IN_REQUIRED`. | https://developer.android.com/games/pgs/android/saved-games , https://developer.android.com/games/pgs/savedgames , https://developer.android.com/games/pgs/android/android-signin |
| PGS setup: Google Cloud project with `games.googleapis.com`, add the game under Play Console > Play Games Services > Configuration, OAuth consent screen (scopes `games`, `games_lite`, `drive.appdata`), Android OAuth client with package name and the Play app-signing SHA-1, turn Saved Games ON ("may take up to 24 hours"), publish. | https://developer.android.com/games/pgs/console/setup , https://developer.android.com/games/pgs/console/enable-features |
| Auto Backup: "up to 25 MB of backup data per app user"; "does not count toward the user's personal Google Drive quota"; "Only the most recent backup is stored"; `android:allowBackup` defaults to true; end-to-end encrypted on Android 9+ with the lock-screen credential; included by default: shared prefs, `getFilesDir()`, databases, external files; excluded: cache, code_cache, no_backup. Rules: `fullBackupContent` (Android 11-), `dataExtractionRules` (12+, `cloud-backup` and `device-transfer`); an `<include>` excludes everything else. | https://developer.android.com/identity/data/autobackup |
| Backup triggers (all needed): enabled, at least 24 h since the last, device idle, on Wi-Fi unless the user allowed mobile data; "A device might never back up". No API forces a cloud backup (`bmgr` is for testing). Restore runs on any install, **before first launch**. | same |
| Key/Value Backup: 5 MB per user, no charge, still documented, "Most apps should use Auto Backup". | https://developer.android.com/identity/data/keyvaluebackup |

**UNVERIFIED:** whether WebView data (`app_webview/.../Local Storage`) is inside the default Auto Backup set: the page lists the default locations and WebView's directory is not named there,
and nothing says it is excluded. **We do not depend on it**: the bridge keeps its own file under `filesDir`, which is documented as included. (If WebView data is also backed up, the two simply agree.) Also
unverified: the minimum Android version for PGS v2 sign-in; the Play developer fee text; a conflicting remark on the testing page ("2 GB for device-to-device, 2 MB for cloud backup") versus 25 MB on the Auto Backup page: our envelope is
10 to 400 KB, far below either.

## 3. Recommended stack and honest trade-offs

### 3.1 Apple: iCloud key-value store

| Option | For | Against |
|---|---|---|
| **KVS** (chosen) | One entitlement, no container, no file coordination, no files, no `NSFileVersion`, works signed out, quota is Apple's, same code on iPhone, iPad and Mac | 1 MB total and per value (our envelope is capped at 900 KB; mid-game is about 13 KB), sync timing is best effort, **conflicts are "latest value wins" at the key level**: the engine therefore carries its own versioning and never trusts the key's last-writer-wins (section 5) |
| iCloud Documents | room for big saves, multiple files, per-file versions | file coordination, `NSFileVersion` clean-up, counts against the user's quota, heavier entitlements and container; overkill for 13 KB |
| GameKit Saved Games | named saves with a conflict callback; works on macOS | needs the iCloud Documents capability and iCloud Drive on, Game Center identity; no documented size limit; we do not use Game Center |
| CloudKit private DB | structured records | a container + schema + more code for a single blob; no gain here |

The bridge reports `available: true` always and passes `signedIn` along as information (KVS works locally without an account and forwards after sign-in; `ubiquityIdentityToken` is
documented for iCloud Drive and may be nil with a KVS-only entitlement, so it must not gate the feature). If a player has iCloud off, the card says "Saved on this device. Sign in to iCloud to sync."

### 3.2 Android: Auto Backup first, Play Games Saved Games as the upgrade

* **Now:** the bridge writes the envelope to `filesDir/oe_cloud/env.env` (+ `env_prev.env`), atomically. Auto Backup (already on) restores it on reinstall or on a new phone before first
  launch; the page then offers "A saved kingdom was found" because localStorage is empty (or, if WebView data was restored too, finds both in agreement).
* **Honest limits:** no live sync between two phones; Google decides when to back up; the player must have Google backup on (an app cannot read that switch).
* **Upgrade:** implement the same four functions with `SnapshotsClient` (3 MB cap is well above our 900 KB; the engine's conflict logic is the same and PGS's own conflict policy would be set to
  "ask" so the engine decides). Owner steps in 10.2. No engine change.

### 3.3 Browser

No native cloud: only through the optional account link (section 7). The feature is invisible in a browser (no adapter): no button, no card.

## 4. The save envelope

Built by `cloudsave.js build()`, verified by `open()`. One envelope = the whole synced bundle (every synced `pe_*` key as one string map), packed with the game's own `PE_SAVE.pack`
(gzip + base64, or plain JSON if the browser lacks `CompressionStream`).

```
{ fmt:"oecs", v:1,                         format and schema version (a newer v is left alone: "Update the game")
  saveId:"<16 hex>",                       one id per kingdom lineage (created on the first upload)
  deviceId:"<12 hex>",                     the device that wrote this revision (per install, never shared)
  rev:N, parentRev:N-1, parentSum,         monotonic revision counter within the lineage
  anc:[[rev,sum] x 32],                    the (rev, content sum) of the last 32 ancestors, newest first
  updatedAt:ms,                            DISPLAY ONLY ("last saved 20:41"); never used to order anything
  app:"<OE_VERSION>",
  score:{k,a,m,v,r,c,at,s},                progress: kingdoms, age, minutes, villages, relics, campaign, saved-at; used ONLY to describe and to warn about regressions
  sum:"<fnv>.<len>",                       sum of the canonical bundle
  enc:"z:"|"j:", n:<payload length>, ck:<fnv of payload>,   corruption checks
  dropped:[keys]                           present only when the 900 KB cap forced low-priority keys out
  payload:"<z:base64(gzip(bundle JSON))>" }
```

* **Cap:** the envelope string is at most 900 KB (KVS limit is 1 MB per value and 1 MB total). The previous cloud version is kept as `env_prev` only when `env + env_prev` fit in 960 KB; the
  data is never dropped to make room for the previous version.
* **Ordering without wall clocks.** `rev` plus the **ancestry list** decide. Reason: KVS writes succeed locally even offline and iCloud merges per key later, last writer wins. Two offline
  devices can both write "rev 5", or one can end at rev 7 on a branch the other never saw; a counter alone cannot tell that from a fast-forward. The rules (`compare()`, pure, unit-tested):
  a cloud version is **ahead** of this device only if its ancestry contains this device's last-synced `(rev, sum)`; it is merely **older (lag)** only if this device's own ancestry contains it;
  same revision with different content, a higher revision on another branch, a lower revision that is not our ancestor, a different `saveId`, or an ancestry that no longer reaches back 32
  revisions are all a **fork** and go to the chooser. A false "conflict" after a very long absence is the accepted cost; a silent overwrite never is.
* **Checks on every read:** JSON parses; `fmt`/`v`; fields present; `payload.length == n`; `fnv(payload) == ck`; payload unpacks to a map of **only synced keys** (an entitlement key inside a payload is refused
  whoever wrote it); `sum` of the unpacked map matches; every slot also passes the game's own `PE_SAVE.validate` before anything is written.
* **Progress score:** `s = minutes + 60*age + 30*villages + 40*kingdoms + 20*relics + 30*campaign`. Regression = lower age, kingdoms, relics, villages or campaign progress, or a quarter less
  time played (once past 10 minutes). It only warns ("Careful: the other side has fewer relics") and holds automatic uploads; it never decides which save wins.
* **Backup ring** (local, `pe_cs_ring` + `pe_cs_b_<id>`, each an envelope): last **5** uploaded versions (a version is added when the last one is 30 minutes old or a milestone changed: age, kingdoms,
  relics, villages, campaign), last **2** "before a restore" safety copies, last **2** "kept from the cloud" copies, total at most 1.6 MB, oldest uploaded versions evicted first, never the entry just
  added. Plus the previous cloud version in the cloud (`env_prev`). If a safety copy cannot be written, **the restore is aborted and nothing is changed**.

## 5. How it behaves

**Local first.** Nothing about the game's own saving changes. `PE_SAVE.autosave` is wrapped (flag on only) to schedule a sync 45 s after a successful save, at least 3 minutes apart (so at most
a few uploads per hour); also on page hidden / `pagehide`, `online`, a 10-minute timer, and when iCloud reports an external change. Every call is async, has an 8 s timeout, and
failure is a status line ("Waiting for network"); gameplay never waits on it. The local copy is always written first.

**Decision table (per sync):**

| Situation | Action |
|---|---|
| cloud empty, this device has progress | upload rev 1 |
| nothing changed anywhere | nothing |
| this device changed, cloud is exactly what we last synced | upload rev+1 (unless a regression: then **hold**: "Not uploaded: this device has less progress", choose in the card) |
| cloud ahead (grew from our base), this device unchanged | at the title screen: take it (our old state goes to the ring); during a match: a status + toast, never a modal; with a regression warning: ask |
| both changed / any fork | **conflict card**: *This device: 3 kingdoms, Age III, played 4 h 10 m, last saved 20:41* versus *iCloud: 2 kingdoms, Age IV, 6 h 02 m, 18:12* with **Use this device / Use cloud / Keep both / Decide later**. Nothing is uploaded or applied until the player chooses. |
| this device is empty, cloud has a kingdom (reinstall, new device) | card: "Restore from cloud" (asked once per cloud version; "Decide later" is remembered) |
| the player cleared the world on purpose (resign) | not uploaded; the cloud copy is not silently brought back either ("hold") |
| cloud head corrupt (partial write) | falls back to `env_prev`; a device that has progress repairs the head; a device with nothing applies nothing |
| both cloud copies corrupt | treated as empty; nothing applied; a device with progress re-uploads |
| envelope from a newer app | untouched, status "Update the game" |
| over the 900 KB cap | status "too large to sync", local untouched |
| cloud save the running game cannot load (`PE_SAVE.validate`, e.g. a newer slot version) | refused before any write: "This save cannot be loaded by this version of the game" |

**Applying a cloud save:** safety copy to the ring (abort if impossible) -> validate every slot -> write the keys (roll back to the exact previous values on any failure) -> delete the `:prev` copies of
restored slots (so the game cannot fall back to a mixed state) -> the page reloads to the menu. Until the reload the wrapped autosave refuses to write, so the old in-memory world can never be
written over what was just restored (this flag is in memory only; it cannot survive the reload).

**Restore from backup:** Settings > Cloud save lists the ring; one tap + confirm ("Replace this device?"); the current state first becomes a "before a restore" copy. After restoring an older
backup the next upload is allowed to go backwards once (the player asked for it).

## 6. What is synced, what is not, and cheating

* **Synced:** kingdoms (open-world slot), villages, banner, progression (ages, campaign progress, unlocked levels, difficulty, local rating), relics (inside the sidecar), settings that are
  progress-like. **Not:** entitlements (`pe_civ_owned`, `pe_civ_paid`), sessions, install / telemetry / referral / retention ids, consent records, language / volume / graphics.
* **Entitlements stay authoritative where they are.** A restored save never grants a paid civ: the unlock flags come from StoreKit / Play Billing restore (`civ_unlock.js`), per device and per store account; a
  cloud save that names a locked civ is just a save the picker gates as it already does. Editing a cloud blob gains nothing that editing localStorage did not already allow (the game is offline-first).
* **Owned relics, silver and items are server-authoritative** (`docs/KING_ECONOMY.md`: ledger, `ownership` table with one active holder per `(itemId, serial)`, `purchaseItem` atomic batch, `requestId`
  idempotency). The cloud save carries **no balance, no ownership, no entitlement token, no treasury cache**: `isSynced` is an allow-list, so a key a future feature adds is excluded until someone adds it on purpose (a
  test asserts `pe_king`, `pe_silver*`, `pe_owned_items`, `pe_ent_token` and friends are not synced). Restoring an old cloud save therefore cannot bring silver back, re-grant a sold relic, or duplicate an item: the server is
  the truth and the client just re-reads it.
* **What the save does carry for the king system:** loadout preferences (which item ids to wear; unknown or unowned ids are ignored by the client), relic discovery flags (free, client-reported to `/king/discover`),
  and the recovery deadlines. **Merge rule on restore** (`docs/KING_ECONOMY.md` section 11, "`recoverUntil = max(local, server)`"): `cloudsave.js` has a per-key merge hook; for `pe_king_prefs` any numeric field named
  `recover*` / `*until` / `*after` becomes the **maximum** of this device and the cloud copy, arrays are unioned and discovery-flag objects only grow, so restoring an older cloud save never shortens a defeat cooldown
  (unit-tested). The shape is the contract written in that doc; the king agent must keep the field names matching those patterns or register its own merger in `MERGE`.
* **Single-player today:** relics, treasury and armies of the single-player world are local with no server, so restoring an older save simply replays that single-player progress. Rolling back one's own offline
  single-player game harms nobody (same as editing localStorage today).
* **Before any multiplayer / ranked / trading feature relies on a save:** it must read ownership and ratings from the server (`GET /king/me`, the entitlement token), never from the save; multiplayer
  matches are decided by the match server / lockstep, never by a client-uploaded save; ranked results and ratings are server-side (`pe_mmr_local` is the hidden offline rating and is dropped from the allow-list
  the day server ratings exist).
* **Envelope fields are not a security feature** (a player controls their own device); `rev` / ancestry only protect honest players from honest accidents.
* An entitlement key placed inside a cloud payload by anyone is refused when the envelope is opened (`corrupt:keys`), so the cloud cannot be used to inject `pe_civ_owned`.

## 7. Optional account link (iOS <-> Android <-> browser), designed, not built

Existing pieces: email-code and Google sign-in accounts in `referral-worker/src/auth.js` (`POST /auth/email/start`, `/auth/email/verify`, `/auth/google`, `GET /me`, `POST /auth/link-install`); the
web build already requires an account (`signin.js`, bearer session token in `pe_sess`); native apps never show it. Cost model: `docs/MULTIPLAYER_COSTS.md`.

* **Principle:** the native cloud stays primary for single-platform players, so **the server stores nothing for them**. A server copy exists only for a player who chose "Link account" in Settings > Cloud save.
* **Storage:** one R2 object per linked account, key `save/<accountId>`, the same envelope (so the same `open()` / `compare()` run unchanged), plus the previous one `save/<accountId>.prev`.
  Footprint per linked player: **13 to 25 KB** typical, about 410 KB in the modelled late game, 900 KB hard cap, x2 for `.prev`. R2 free tier: 10 GB-month, 1 M Class A, 10 M Class B per month, free
  egress (`MULTIPLAYER_COSTS.md` section 2): about 100,000 linked players at the typical size before storage is the limit.
* **Requests:** the adapter is the same four-function interface (`get` / `set` over `GET`/`PUT /v1/save`, bearer session). Budget per linked player per day: **1 GET at launch + at most 3 PUTs** (a
  PUT only when dirty, at least 30 minutes apart, plus one on leaving the app), i.e. about 4 Worker requests and at most 3 Class A operations; free Workers allow 100,000 requests/day per account
  (shared with the other features at roughly 29 per player-day in `MULTIPLAYER_COSTS.md`), so linked saves add under 15% to that model. No D1 rows needed (R2 only).
* **Conflict:** server `PUT` is a compare-and-set on `(rev, sum)` (`If-Match`-style): a stale writer gets 409 and runs the same chooser. The Worker validates size (<= 900 KB), `fmt`, that the
  payload only contains synced keys (the same allow-list), and rate-limits per account.
* **Migration flow:** Link account -> sign in -> compare this device with the server blob exactly like the cloud adapter (empty server: upload; empty device: restore; both: chooser "Use this device /
  Use account / Keep both"). The native adapter keeps running in parallel; the account copy is just a second adapter, so a player can move iPhone -> Android by signing in on the new phone and choosing "Use account".
* **Privacy:** adds "game progress stored on our server for players who link an account"; to be added to `privacy.html` only in the release that builds it (docs/PRIVACY_UPDATES_NEEDED.md section 8).
* **Not built because:** it needs a Worker route (a deploy), a R2 bucket and an owner decision; nothing in the native-cloud work depends on it.

## 8. Implementation map

| File | What |
|---|---|
| `ios/WebGame/cloudsave.js` | core (pure: whitelist, bundle, score, envelope, `compare`, ring, `createEngine`) + runtime (adapters, hooks, Settings > Cloud save card). Flag off = it does nothing: no timer, no listener, no wrapper, no UI, no key. |
| `ios/WebGame/remoteconfig.js`, `telemetry-worker/src/config.js` | flag `cloud_save: false` in the page defaults and in the Worker config map (like `mp_realtime`); `tests/test_remote_config.py` keeps them equal |
| `ios/WebGame/index.html` | one `<script src="cloudsave.js">` line |
| `ios/WebGame/lang_es.js` | Spanish strings (only keys not already defined) |
| `ios/OECloudKVS.h`, `ios/OEWebGame.m`, `macos/OEMacWebGame.m` | `oecloud` handler (WKScriptMessageHandlerWithReply) over `NSUbiquitousKeyValueStore`, two whitelisted keys (`oe.cs1.env`, `oe.cs1.env_prev`), 900 KB per value, external-change observer -> `OE_CLOUD_NATIVE.changed()`. Compiled only with `OE_CLOUD_KVS=1`; without it the handler is not registered and the page sees no adapter. |
| `release/cloudsave/*.entitlements` | DRAFT entitlement files (not referenced by any target) |
| `android/.../MainActivity.kt` | `CloudBridge` (`OEAndroidCloud`): `info/get/set/remove` on files in `filesDir/oe_cloud/`, atomic writes, 900 KB cap |
| `tests/unit/cloudsave.test.cjs`, `tests/test_cloudsave.py` | unit (pure + two-device engine incl. the real iCloud replica-and-merge behaviour) and real-page tests (two contexts + a fake cloud) |

The save format, the engine and the other storage keys are untouched. The only existing-code hook is a wrapper on `PE_SAVE.autosave`, installed only when the flag is on and a native adapter exists.

## 9. Testing

**Ran headless (WebKit, Spark):** see section 11 for results. Unit: whitelist, sum, score, regression, envelope damage (truncated, flipped bytes, wrong fields / sum / keys, newer format), size caps and
drop order, the decision table, ring rotation, two devices through a fake cloud (restore on a new device, reinstall, offline edits on both sides -> conflict, all three resolutions, "decide later", regression
hold, resign, corrupt head / both corrupt, newer format, safety copy mandatory, rollback on a failed write, game-invalid save refused, skewed clocks, auto-pull rules, `env_prev` rotation, quota, signed out,
single flight) and the **iCloud replica model** (each device writes only its own replica, a later merge lets the last writer win): equal and unequal revision counts in both orders, lag, ancestry depth.
Page: flag off changes nothing; a real open world is saved, uploaded, restored on a second context and loaded by the game; the next save uploads; conflict card; Keep both / Use cloud / safety copy; corrupt blob;
over-cap save; Spanish.

**Needs real devices (not done):**

1. iPhone -> iPad -> Mac with one Apple ID: play 5 minutes on the iPhone, background the app; open the iPad (same bundle id): expect "Newer progress" / the restore card within about a minute; load; keep
   playing; open the Mac app: expect the same.
2. Airplane mode on iPhone, play, then on iPad play (offline too), reconnect both: expect the conflict card on the second device, nothing overwritten.
3. Delete and reinstall the app (iPhone): expect "A saved kingdom was found in the cloud". Also: iCloud signed out -> "Saved on this device. Sign in to iCloud to sync."; iCloud Drive off; Advanced Data Protection on.
4. Android: play, force a backup (`adb shell bmgr backupnow com.nathanaelguitar.medievalages`), uninstall, `adb install`, expect the restore card. Check whether WebView data was restored too (`adb shell bmgr` + look
   for the localStorage db) and record it here.
5. TestFlight vs App Store build: confirm KVS works in a TestFlight build (the docs say App Store distribution; UNVERIFIED for TestFlight).
6. Quota-violation path: not reproducible without a very large save; covered by the unit tests only.

## 9b. READY TO TEST (Spark lane was busy with the owner's ML run; nothing below has been executed)

Status of verification: `node --check` on every JS file, `clang -fsyntax-only` on both Apple hosts (iOS sim + macOS, with and without `OE_CLOUD_KVS=1`), and a hand trace of every unit test against the code. **No test has been run.**
On the Spark (one lane, `~/bin/spark-claim -n 'medieval cloudsave' -d '<what>' -m 6 -- nice -n 19 ...`, after `spark-status`), in a fresh `git archive` of HEAD copied to `~/ma-cloudsave`:

1. `node tests/unit/cloudsave.test.cjs` — expect all tests pass (about 40), then `node tests/unit/run_all.cjs` — expect no regressions.
2. `python3 tests/test_cloudsave.py --out ~/cs_out` — expect `ALL PASSED` (flag-off checks, A uploads rev 1, B restores and the game loads the same world, B uploads rev 2, conflict card, Keep both / Use cloud / safety copy, corrupt blob, over-cap, Spanish). Screenshots in `~/cs_out`.
3. `python3 tests/test_remote_config.py`, `test_errors.py`, `test_continue.py`, `test_save.py`, `test_save_migration.py`, `test_roam_civ_picker.py` — expect unchanged results (flag off).
4. Android compile: `cd android && echo sdk.dir=$HOME/android-sdk > local.properties && ./gradlew --offline --no-daemon :app:compileDebugKotlin`, then delete `local.properties`, `app/build`, `.gradle` — expect BUILD SUCCESSFUL (not yet compiled; static review only).

## 10. Owner steps (nothing below has been done)

### 10.1 Apple (iPhone, iPad, Mac)
1. developer.apple.com > Certificates, Identifiers & Profiles > Identifiers > `com.nathanaelguitar.medievalages` > enable **iCloud** (Account Holder or Admin). For key-value storage only, no CloudKit container is needed
   (if the portal asks, choose "Include CloudKit support" off / "Compatible with Xcode 5").
2. Regenerate the **App Store provisioning profiles** for the iPhone target ("Medieval Ages App Store ...") and the Mac target ("Medieval Ages Mac App Store ...") so they carry the iCloud key-value entitlement.
3. In `release/project.yml`: iPhone target `CODE_SIGN_ENTITLEMENTS: cloudsave/MedievalAges-iCloud.entitlements`; Mac target change to `cloudsave/MedievalAgesMac-iCloud.entitlements`; both targets add
   `OE_CLOUD_KVS=1` to `GCC_PREPROCESSOR_DEFINITIONS` (Release as well as Debug), then `xcodegen`. (These are drafts: do not apply before step 1 and 2 or the archive will fail to sign.)
4. Build, test on devices (section 9), submit as usual. Turn the flag on only after the build is live: the Worker config table, `cloud_save` = `true` (SQL one-liner as for other flags).
5. App Store Connect: the privacy label needs no new category by Apple's definition (`docs/PRIVACY_UPDATES_NEEDED.md` section 8); no new review-notes beyond one line saying progress can sync through the player's own iCloud.

### 10.2 Android
1. Nothing is needed for Auto Backup (`allowBackup` is already true; the bridge file is in `filesDir`). Ship the app update; turn the flag on.
2. Optional later, for live sync between two Android devices (Play Games Saved Games): Google Cloud project with `games.googleapis.com`; Play Console > Play Games Services > Setup and management >
   Configuration: add the game, create the OAuth client (package `com.nathanaelguitar.medievalages`, the **Play app-signing** SHA-1, plus the upload / debug SHA-1), consent screen with scopes
   `games`, `games_lite`, `drive.appdata`, enable **Saved Games** (up to 24 h), publish; add `play-services-games-v2`; then ask for the adapter.
3. Data Safety form: `docs/PRIVACY_UPDATES_NEEDED.md` section 8.

### 10.3 Later (account link)
Approve the Worker route + R2 bucket; owner decides the sign-in wording for native apps.

## 11. Cost

| Item | Apple | Android | Account link (later) |
|---|---|---|---|
| Storage | the player's iCloud (KVS: Apple's quota, 1 MB per app) | the player's Google Drive backup (25 MB per app, not counted against their Drive quota) | our R2: free to ~100,000 linked players at typical size |
| Requests | none to us | none to us | about 4 Worker requests / linked player / day |
| Developer fees | none beyond the existing Apple Developer Program | none beyond the existing Play account; PGS is free | none |
| Total new recurring cost | **$0** | **$0** | **$0** inside the free tiers (`MULTIPLAYER_COSTS.md`) |

## 12. Risks

* **iCloud last-writer-wins at the key** can drop one device's write; the engine detects the resulting fork from ancestry and the losing device still holds its own copy (ring + local). It cannot prevent
  the cloud head from being the other branch. Real-device test 2 should confirm.
* **Long absence** (more than 32 uploads by another device) shows a conflict card although nothing was lost; chosen over silent loss.
* **Android Auto Backup timing** (about daily, may never) means a recent kingdom may be missing after a reinstall; PGS is the fix for players who care.
* **`pe_save_v1` slots are written by existing code that this feature does not own** (village / overworld write directly); a restore replaces them as a set and reloads, so nothing writes over them
  in between, but a future module writing a new `pe_*` progress key must be added to `isSynced` (a test lists the whitelist).
* **iOS 15 and 16.0-16.3 WebViews have no `CompressionStream`:** the game's own `PE_SAVE.pack` then falls back to plain JSON (`j:`), so the envelope is 4 to 6 times larger there; it still fits (the 900 KB cap drops
  the skirmish slot and then villages first, and the status line says so when nothing fits).
* **Newer-build saves on an older build:** refused by `validate`; the player is told to update; nothing is changed.
* **The restore reloads the page** to the menu; a player in a match is only asked, never reloaded without a tap.
* **Not verified on hardware:** everything in section 9 "needs real devices". The Objective-C and Kotlin bridge code is compile-checked (section 13) but has not run.
* **UNVERIFIED platform facts** are listed in 2.1 and 2.2.

## 13. Compile checks done

* iOS and Mac bridge: `xcrun clang -fsyntax-only -fobjc-arc` against the iPhone Simulator SDK (arm64, iOS 15) and the macOS SDK (arm64, macOS 13), each **with and without** `-DOE_CLOUD_KVS=1`: clean.
  A full `xcodebuild` / link / signing was not run (it needs the capability).
* Kotlin: see section 14.
