# Featuring nomination (App Store Connect > Featuring > Nominations): draft

Apple sources (fetched 2026-10-14):
- Getting featured: https://developer.apple.com/app-store/getting-featured/
- Nominate your app: https://developer.apple.com/help/app-store-connect/manage-featuring-nominations/nominate-your-app-for-featuring
- Nominations template (CSV fields and limits): https://developer.apple.com/help/app-store-connect/reference/nominations/nominations-template

**Timing.** Apple's pages disagree. "Getting featured" asks for "a minimum of two weeks notice" and
recommends nominating "up to three months in advance" for wider consideration. ASC Help and the CSV
template say a "minimum lead time of 3 weeks". Plan on **at least 3 weeks before the release date**,
and earlier if the date is known. A nomination can be sent while the app is still in TestFlight, and
Apple accepts a TestFlight link as a supplemental URL.

**What editors look at** (getting-featured page). For all apps: user experience, UI design,
innovation, uniqueness, accessibility, localization, and the product page itself. For games:
"Gameplay design, Art and animation, Controls, Story and characters, Replayability, Sound design and
music, Technical performance, Overall value." Apple: "there's no checklist of requirements." The text
below answers those points with facts about the game and no claims it can't support.

---

## Form fields

- **Nomination type:** App Launch
- **App:** Medieval Ages (6821430069)
- **Publish date:** the planned release date (or the pre-order release date)
- **Platforms:** iOS (iPhone)
- **Countries or regions:** all where the app is available (at minimum US, UK, Canada, Australia,
  Ireland, New Zealand; add Mexico and Latin America if the Spanish (Mexico) page ships)
- **Localizations:** English (U.S.), English (U.K.) (+ Spanish (Mexico) if used)
- **Related apps:** none
- **In-App Events:** attach "The No Mercy Challenge" once it's created (in_app_events.md)

<!-- field: nom.nom_name -->
```
Medieval Ages: a real-time strategy game built for touch
```

<!-- field: nom.nom_desc -->
```
Medieval Ages is a classic real-time strategy game rebuilt around the thumb. Players grow a medieval village (wood, food, gold and stone; farms, a turning post mill, a market), wall it with drawn stone walls, gates and garrisoned towers, and march companies of men-at-arms and archers, each under its own lion standard, to take the enemy's Town Center. The controls were designed for iPhone first: a thumb stick steers the selected army or pans the camera, a Select button turns a drag into a box selection, double-tap selects a whole army, and every building is two taps away. Ten levels raise the enemy's difficulty step by step, from The Quiet Border to No Mercy, and a narrated tutorial teaches the controls over the live game. Units are photoreal pre-rendered 3D in eight facings, set to an original orchestral score that turns to a battle march when fighting starts. Fully offline, no account, no ads, no in-app purchases, no data collected. Made by a solo developer.
```

<!-- field: nom.nom_details -->
```
Solo developer (Victors & Conquerors). Built for one-handed play in landscape; the thumb stick and Select button replace mouse-only RTS habits. Runs fully offline with no account or tracking (Data Not Collected). Accessibility: separate Music and Sound volume sliders; narrator voice can be switched off. Launch In-App Event: The No Mercy Challenge.
```

- **Supplemental URLs (up to 5):**
  1. TestFlight public link: https://testflight.apple.com/join/X7h3uXfW
  2. Gameplay trailer: the YouTube upload of `art/out/pitch/upload/medieval_ages_trailer.mp4`
     (paste the URL once it's public)
  3. Playable web build: https://nathanaelguitar.github.io/Medieval-Ages/ (leave it out if the Poki deal
     makes the web build exclusive)
  4. Press/marketing page with the App Store badge, once it exists

## Before sending: check every claim against the build

- "Accessibility: separate Music and Sound volume sliders; narrator voice can be switched off". This
  comes from `pe_vol_music`, `pe_vol_sfx` and `pe_tut_voice` in index.html. Confirm both controls are
  reachable on the phone in the release build. Don't claim VoiceOver, Dynamic Type or similar, which
  the canvas game doesn't support.
- If the app goes on pre-order, set the nomination's publish date to the release date, not the
  pre-order date.
- Editors also read the product page, so nominate *after* the screenshots, preview and description
  are in ASC.
