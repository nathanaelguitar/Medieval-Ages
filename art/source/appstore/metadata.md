# Medieval Ages: App Store listing metadata

Ready to paste into App Store Connect (ASC). Every fenced block marked `<!-- field: … -->` is the
exact text for that field. `python3 art/source/appstore/validate_metadata.py` checks each one against
Apple's limit and, for keywords, against Apple's keyword rules. Nothing here has been entered in ASC.

App: "Medieval Ages", ASC app ID 6821430069, bundle `com.nathanaelguitar.medievalages`, version 1.0,
iPhone only (`TARGETED_DEVICE_FAMILY: "1"`), landscape only (Info.plist), currently in TestFlight.

Apple sources used (fetched 2026-10-14):
- Creating your product page: https://developer.apple.com/app-store/product-page/
- App information reference: https://developer.apple.com/help/app-store-connect/reference/app-information/app-information
- Platform version information: https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information
- App Review Guidelines 2.3 (Accurate Metadata): https://developer.apple.com/app-store/review/guidelines/#accurate-metadata
- Asset best practices: https://developer.apple.com/app-store/asset-best-practices/

---

## 1. App name and subtitle

Apple indexes the app name, subtitle, keyword field and company name for search
([App information](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information)).
That makes the name and subtitle the two most valuable lines on the page. They should also be words a
player would actually type.

### Recommended

<!-- field: en-US.name -->
```
Medieval Ages: Kingdom RTS
```

<!-- field: en-US.subtitle -->
```
Build a village, raise an army
```

Why this pair:
- **"Medieval Ages"** is the brand and matches the name under the icon on the home screen
  (`CFBundleDisplayName`). "Medieval" is the strongest search word the game owns honestly, and
  "Ages" picks up the "age …" searches people make for this genre, without naming anyone else's game.
- **"Kingdom RTS"** tells a searcher what kind of game this is before they see a single
  screenshot. "RTS" is the term strategy players actually search. "Kingdom" is a high-volume
  genre word that fits the game's tone. Apple warns against generic claims ("world's best"), not
  against genre labels.
- **The subtitle** describes the two halves of the game in seven plain words and adds "build",
  "village", "raise" and "army" to the indexed words. It is the game's own title-screen line
  ("Build a village. Raise an army. Hold the realm."), cut to fit 30 characters.

### Alternatives (pick one pair; the validator checks all of them)

**B. Brand only, the realm line as subtitle.** Cleanest look, fewest indexed words.

<!-- field: alt-b.name -->
```
Medieval Ages
```

<!-- field: alt-b.subtitle -->
```
Raise an army. Hold the realm.
```

**C. Genre-first name.** Indexes "castle" and "strategy". Apple suggests keeping category names out
of the keyword field, but in the name the word does real work: "strategy" is a top genre search.

<!-- field: alt-c.name -->
```
Medieval Ages: Castle Strategy
```

<!-- field: alt-c.subtitle -->
```
Real-time war, built for touch
```

How to choose: A gives the most search surface while still reading as a title. B is the most
"premium" but leaves the most discovery to keywords. C competes head-on for "strategy". Product page
optimization tests can't change the name, so this choice is final for version 1.0 (changing the
name means a new version).

---

## 2. Keywords (en-US)

100 bytes, comma-separated, no spaces after commas. Apple says to leave out words that are already
in the name, subtitle or company name, plurals of words already used, category names, the word
"app", and any competitor's or trademarked name. So there is no "Age of Empires", "AoE" or other
game names here, even though that is the comparison players will make.

<!-- field: en-US.keywords -->
```
castle,empire,war,knight,archer,conquer,siege,battle,offline,feudal,tactics,defense,lord,real time
```

Notes:
- **Single words combine.** "castle" + "siege" also matches "castle siege", and "real time" plus
  "RTS" in the name covers "real time strategy" without spending "strategy" (Apple: avoid category
  names; the game sits in Games > Strategy already).
- **Left out on purpose:** "medieval", "ages", "kingdom", "rts", "build", "village", "army" (already
  in the name or subtitle), "game"/"games"/"strategy"/"free" (category words or wasted), "king" (too
  close to "kingdom" to be worth the bytes), and "tower defense" (the game has towers, but it is not
  a tower-defense game, and Apple disallows irrelevant terms).
- **Watch:** "conquer" shares a stem with the company name "Victors & Conquerors", which Apple
  already indexes. If Apple stems words, those bytes are partly spent twice; `realm` or `crusade` is the
  swap candidate for a later version.
- **Room left:** the validator prints the spare bytes. Candidates if a later version frees space:
  `crusade`, `knights` (no: plural), `realm`, `warfare`, `base builder`.

If alternative B or C is chosen, use the matching keyword set below so nothing is repeated:

<!-- field: alt-b.keywords -->
```
kingdom,castle,empire,war,knight,archer,village,conquer,siege,battle,rts,offline,builder,tactics
```

<!-- field: alt-c.keywords -->
```
kingdom,empire,knight,archer,village,army,conquer,siege,battle,rts,offline,feudal,builder,lord
```

---

## 3. Promotional text (170; can change any time without a new version, not indexed for search)

Apple: promotional text "appears at the top of the description" and "doesn't affect your app's search
ranking". Use it for the launch message now and swap it for event or update news later.

<!-- field: en-US.promo -->
```
Hold the gate. Raise companies of men-at-arms and archers under your banner, and burn the enemy's Town Center across ten levels of rising difficulty. Fully offline.
```

---

## 4. Description (4,000; changes only with a new version)

Apple: "The first sentence of your description is the most important — this is what users can read
without having to tap to read more." The first three lines below are the pitch, the controls, and
the promise (offline, no account, no ads). There are no prices, no other platforms, and no other
games' names.

<!-- field: en-US.description -->
```
A real-time strategy game built for touch. Grow a medieval village, raise companies of men-at-arms and archers under your lion banner, and march them across the map to burn the enemy's Town Center.
Steer your army with a thumb stick, box-select with one tap, and place buildings with two.
Ten levels. A narrated tutorial. No account, no ads, no in-app purchases, and no connection needed.

BUILD A VILLAGE
• Send villagers to chop wood, mine gold and stone, work the fields and gather berries.
• Raise houses, farms, a turning post mill, a wood yard, a mining camp, a market and a barracks.
• Hunt boar that fight back, or lead a flock of sheep home to feed the village.
• Trade surplus at the market when one resource runs short.

RAISE AN ARMY
• Train men-at-arms and archers. Every company marches under its own lion standard, with its strength shown on the banner.
• Garrison archers in guard towers: each archer inside adds arrows to the volley.
• Shelter villagers inside the Town Center when raiders come.
• Drag out stone walls and wooden palisades, and set gates into them.

COMMAND WITH YOUR THUMB
• A thumb stick steers your selected troops, or pans the camera when nothing is selected.
• Tap Select and drag to draw a box round your units; double-tap a soldier to take the whole army.
• Tap a glowing build button, then tap the map. Your villagers start work at once.

TEN LEVELS, RISING DIFFICULTY
From The Quiet Border to No Mercy, every level sharpens the enemy: when it attacks, how many come, how many of them are archers, and how hard its economy works behind them.

A NARRATED TUTORIAL
In your first minutes, a narrator walks you through the controls over the live game, one step at a time. Replay it any time from the menu.

ART AND MUSIC
Photoreal pre-rendered 3D units in eight facings, heraldic banners, a cinematic intro and an original orchestral score that turns into a battle march when the fighting starts.

YOURS, OFFLINE
No account. No ads. No in-app purchases. No data collected. The whole game runs on your iPhone, with or without a connection.

Medieval Ages is made by one developer at Victors & Conquerors. Feedback shapes what comes next.
```

---

## 5. What's New

Apple: What's New isn't shown for version 1.0 and is required from the next version on (Guideline
2.3.12: "clearly describe new features and product changes"). Draft for 1.0.1/1.1, to edit when it
ships:

<!-- field: en-US.whats_new -->
```
• A privacy policy link in the Settings menu.
• After a won level, the game may ask once for a rating (never mid-battle).
• Fixes and performance improvements.
```

---

## 6. Categories

Apple: "If your app is a game, you can choose up to two Games subcategories" and the primary category
"determines placement on the Apps tab or Games tab"
([Categories](https://developer.apple.com/app-store/categories/)).

- **Primary category: Games.** Subcategories: **Strategy** (first) and **Simulation** (second).
- Why Simulation: half the game is village building and economy (farms, mill, market, wood yard),
  which is what people browsing Simulation want. The other option is **Action**, which
  fits the battles but brings in players looking for twitch combat who will bounce.
- **Secondary category (optional): none** at first. A non-Games secondary such as Education would be
  off-base (Guideline 2.3.5: "If you're way off base, we may change the category for you").
- **User decision:** Strategy + Simulation (recommended) or Strategy + Action.

---

## 7. Age rating questionnaire (2025 system: 4+, 9+, 13+, 16+, 18+)

Source: https://developer.apple.com/help/app-store-connect/reference/app-information/age-ratings-values-and-definitions

| Section | Question | Answer | Why |
|---|---|---|---|
| In-app controls | Parental controls / Age assurance | No / No | none in the app |
| Capabilities | Unrestricted web access | No | the app loads only its bundled page; no browser |
| | User-generated content | No | |
| | Social media | No | |
| | Messaging and chat | No | |
| | Advertising | No | no ads, no SDKs |
| Mature themes | Profanity or crude humor | None | |
| | Horror/fear themes | None | |
| | Alcohol, tobacco or drug use | None | |
| Medical/wellness | all | None | |
| Sexuality/nudity | Mature or suggestive themes (includes "war or political strife") | **Infrequent** | war is the setting, but nothing political or suggestive; Frequent here forces 16+ |
| | all others | None | |
| Violence | Cartoon or fantasy violence | None | the setting is historical, not fantasy |
| | **Realistic violence** | **Infrequent** (recommended) | small-scale sprite combat seen from a high strategy camera, with a small blood-and-dust effect. No close-ups, no gore. **Frequent → 18+** (blocked in some regions without age checks) |
| | Prolonged graphic or sadistic violence | None | (any Yes = cannot publish) |
| | Guns or other weapons | **Frequent** | swords and bows in every battle |
| Chance-based | Gambling / simulated gambling / contests / loot boxes | No / None / No / No | |

**Likely result: 13+.** "Frequent" weapons alone gives 13+, and "Infrequent" realistic violence is
also 13+.

**User decision.** Apple asks for honest answers (Guideline 2.3.6). Combat is the core of an RTS, so
an App Review reviewer could read "Realistic violence: Frequent" as the accurate answer, which means
**18+**. The case for Infrequent is that violence is small, distant and not graphic. If App Review
disagrees, it will change the rating instead of rejecting the app. To keep the store assets 4+-safe
as Guideline 2.3.8 requires, the screenshots and preview avoid frames with visible blood
(see screenshots.md).

---

## 8. App Privacy (nutrition label)

**Answer: "No, we do not collect data from this app."** The label will read **Data Not Collected**.

Checked in the code (2026-10-14, branch `feature/zeroad-artwork`):
- `ios/WebGame/index.html`: no `fetch`, `XMLHttpRequest`, `WebSocket`, `sendBeacon` or external URL
  calls. The two `fetch(` hits are in comments explaining *why* fetch isn't used. Data comes in through
  bundled `<script>` files and goes out nowhere.
- Storage is on-device only: `localStorage` keys `pe_level_unlocked`, `pe_level_next`, `pe_music`,
  `pe_vol_music`, `pe_vol_sfx`, `pe_tut_voice`, `pe_intro_seen`, `pe_keys_seen2` and the tutorial
  flag. In `ios/main.m`, `NSUserDefaults` holds `pe_intro_seen`.
- `ios/OEWebGame.m` loads only the bundled `index.html` with `loadFileURL:`. It has no analytics,
  crash-reporting, ads or third-party SDK.
- Apple: "Data that is processed only on device is not 'collected'"
  ([App privacy details](https://developer.apple.com/app-store/app-privacy-details/)).

Two items to fix before submission (see launch_checklist.md):
1. **Privacy manifest gap:** `ios/main.m` reads and writes `NSUserDefaults`, which is a
   required-reason API. `ios/PrivacyInfo.xcprivacy` declares FileTimestamp and SystemBootTime but not
   `NSPrivacyAccessedAPICategoryUserDefaults` (reason `CA92.1`, "app-only data").
2. **Privacy policy URL** is required for every app, and Guideline 5.1.1(i) also wants it reachable
   inside the app. Draft page: `site/privacy.html`.

---

## 9. URLs

| Field | Required | Suggested value | Status |
|---|---|---|---|
| Privacy Policy URL | yes | https://medieval-ages.pages.dev/privacy | **404 today**: publish `site/privacy.html` to the `gh-pages` branch |
| Support URL | yes | https://medieval-ages.pages.dev/support | **404 today**: publish `site/support.html`. Apple: it "must lead to actual contact information" |
| Marketing URL | no | https://medieval-ages.pages.dev/ | live (it is the playable web build) |

> **Site move (2026-10-18):** the site moved to https://medieval-ages.pages.dev (Cloudflare Pages). Version 1.0 was submitted with the old github.io URLs, which now redirect to the new ones. Switch the Privacy, Support and Marketing URLs in App Store Connect to pages.dev after approval; Support is version-level and locked while in review.

Note: the Pages root is the game itself, so the Marketing URL drops people straight into play. That's
a strong demo, but there is no "Download on the App Store" badge there yet (see launch_checklist.md).
If the Poki deal is exclusive, the web build may have to come down, and the Marketing URL should then
point to a small landing page instead.

---

## 10. Copyright (user decision)

ASC: "The name of the person or entity that owns the exclusive rights to the app, preceded by the
year the rights were obtained (for example, 2014 Example, Inc.). The copyright symbol is added
automatically."

| Option | Text | Notes |
|---|---|---|
| A | `2026 Canopy AI LLC` | Legally precise if Canopy AI LLC owns the rights. The seller name on the store already shows the legal entity if the developer account is the LLC's. |
| B | `2026 Victors & Conquerors` | Matches the public studio brand. It's fine as a trade name only if Victors & Conquerors is a registered DBA of the rights holder, or the rights holder is you personally. |
| C | `2026 Nathanael Guitar` | If the account is an individual account and the rights are personal. |

**Not decided here.** Check which entity the Apple Developer account is enrolled as (the seller name
shown on the product page comes from that, not from this field), and match the copyright to whoever
actually owns the code and art.

---

## 11. Second localization: English (U.K.)

The UK storefront's primary language is expected to be English (U.K.) (the UK row of Apple's table
was not checked), and Apple lists English (U.K.) as an additional language in many other storefronts, for example Mexico and Colombia
([App Store localizations](https://developer.apple.com/help/app-store-connect/reference/app-information/app-store-localizations)).
Apple says keywords are searchable "in all countries or regions where the App Store supports" that
language. So a UK localization with *different* keywords widens search reach outside the US. It
also allows British spelling ("defence", "armour"). Apple's US storefront does **not** list English
(U.K.), so it adds nothing in the US.

<!-- field: en-GB.name -->
```
Medieval Ages: Kingdom RTS
```

<!-- field: en-GB.subtitle -->
```
Raise an army. Hold the realm.
```

<!-- field: en-GB.keywords -->
```
castle,empire,knight,archer,village,conquest,siege,battle,offline,feudal,defence,warfare,builder
```

<!-- field: en-GB.promo -->
```
Hold the gate. Raise companies of men-at-arms and archers under your banner, and burn the enemy's Town Centre across ten levels of rising difficulty. Fully offline.
```

en-GB description: use the en-US text with British spellings ("Town Centre", "defence"). The game
itself says "Town Center", so if strict consistency with the in-game text matters, keep "Center" in
the description and change only the keywords.

### Optional third localization: Spanish (Mexico)

Apple's localization table lists **Spanish (Mexico)** as an additional supported language on the
**US** storefront (along with Mexico and most of Latin America). That is the localization that adds
search reach in the US. Apple doesn't explicitly say "indexed", only "supported", so treat this as
likely, not certain. The text must be real Spanish for Spanish-speaking players, not English keywords
stuffed into a Spanish field (Guideline 2.3.7). Draft in neutral Latin American Spanish, **to be
reviewed by the user before use**:

<!-- field: es-MX.name -->
```
Medieval Ages: Estrategia RTS
```

<!-- field: es-MX.subtitle -->
```
Construye, recluta y conquista
```

<!-- field: es-MX.keywords -->
```
castillo,imperio,caballero,arquero,aldea,ejército,asedio,batalla,reino,guerra,defensa,feudal
```

<!-- field: es-MX.promo -->
```
Defiende la puerta. Levanta compañías de soldados y arqueros bajo tu estandarte y arrasa el Centro Urbano enemigo en diez niveles. Sin conexión.
```

Only the store page would be in Spanish; the game's UI is English. Apple shows the localized page
to Spanish-language users, so the description should say that the game is in English.

---

## 12. Fields at a glance (en-US, recommended)

| Field | Value |
|---|---|
| Name | Medieval Ages: Kingdom RTS |
| Subtitle | Build a village, raise an army |
| Keywords | castle,empire,war,knight,archer,conquer,siege,battle,offline,feudal,tactics,defense,lord,real time |
| Primary / sub | Games / Strategy + Simulation |
| Price | Free (no in-app purchases) |
| Age rating | 13+ (see section 7 for the decision) |
| Privacy | Data Not Collected |
| Copyright | user decision (section 10) |
| Devices | iPhone only, landscape. Check the "Apple silicon Mac" and "Apple Vision Pro" availability toggles in ASC Pricing and Availability (iPhone apps can be offered there by default) |
