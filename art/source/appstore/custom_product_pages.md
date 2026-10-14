# Custom product pages and product page optimization

Two Apple tools, two different jobs:

- **Custom product pages (CPPs)** are extra versions of the product page, each with its own URL. Send
  each traffic source to the page that matches the ad or video people just watched. Up to **70**
  per app (Apple doubled the limit from 35 on 29 Oct 2025). Each one can differ in **screenshots,
  app previews, promotional text and keywords**.
- **Product page optimization (PPO)** is A/B testing of the *default* page: icon, screenshots and
  previews, against up to three treatments.

Apple sources (fetched 2026-10-14):
- https://developer.apple.com/app-store/custom-product-pages/
- https://developer.apple.com/help/app-store-connect/create-custom-product-pages/configure-multiple-product-page-versions
- https://developer.apple.com/news/?id=gf6mgrs6 (70 pages, keywords on CPPs, 29 Oct 2025)
- https://developer.apple.com/app-store/product-page-optimization/
- https://developer.apple.com/help/app-store-connect/create-product-page-optimization-tests/overview-of-product-page-optimization
- Campaign links: https://developer.apple.com/help/app-store-connect/view-app-analytics/manage-campaigns/

Rules that matter here:
- A CPP needs the app to be "Ready for Distribution" in at least one region, and each page goes
  through App Review. Review can happen "independent of an app update".
- A CPP can have **keywords** assigned from the latest approved version's keywords. It then becomes
  searchable for those keywords once it is approved and set to visible. Apple asks that "each keyword
  combination is unique to a single product page".
- **The icon can't change on a CPP.** None of Apple's CPP pages list alternate icons as something a
  CPP can vary. Only PPO tests icons, and only icons already compiled into the binary.
- Analytics per CPP appear after 5 first-time downloads.
- Apple's own figure: CPPs average "a 2.5 percentage point increase" in conversion, against a 1.6%
  average on default pages. That is Apple's aggregate, not a promise for this game.

Asset rule for every page: screenshots and previews come from the same real-gameplay captures (see
screenshots.md). Each CPP is a different *order* and *caption set* over real frames, never different
content.

---

## CPP 1: "Strategy players" (RTS fans)

Who: people who already play strategy games and want to know whether this is a real RTS on a phone
or a timer game. Show depth first: economy, defences, an army that takes orders.

Traffic sources: YouTube Shorts gameplay promos (batch 2: `01_gate`, `03_village15`, `07_mills`,
`08_longbow`, `09_food`), the pitch trailer on YouTube, and RTS communities. The link goes in each
Short's description and pinned comment.

<!-- field: cpp1.cpp_ref -->
```
CPP Strategy players (YouTube gameplay Shorts)
```

<!-- field: cpp1.cpp_promo -->
```
A real RTS for your phone: gather four resources, wall your village, garrison towers, and move companies of men-at-arms and archers with a thumb stick. No timers.
```

- **Screenshot order:** 04_gate (HOLD THE GATE), 03_village, 02_thumb, 05_build, 01_command,
  06_banners, 07_conquer, 08_levels
- **Preview:** the main App Preview (gameplay only, no changes)
- **Keywords to assign** (from the approved version's set): `tactics`, `siege`, `real time`,
  `defense`
- **URL:** `https://apps.apple.com/app/id6821430069?ppid=<CPP1_ID>&pt=<PROVIDER_TOKEN>&ct=yt_shorts_gameplay`

## CPP 2: "Medieval history" (heraldry, castles, knights)

Who: people who come for the period, not the genre. They watch medieval history, armour and castle
content. Lead with banners, the village and the title art. Explain the RTS second.

Traffic sources: the chess short ("Every chess move was a real battle"), the "king" and "reveal"
Shorts, and TikTok history and medieval accounts.

<!-- field: cpp2.cpp_ref -->
```
CPP Medieval history (chess short, TikTok history)
```

<!-- field: cpp2.cpp_promo -->
```
Lion banners, thatched villages, stone gates and a turning post mill. Raise companies of men-at-arms and archers and hold your realm in a grave, realistic Middle Ages.
```

- **Screenshot order:** 06_banners (MARCH UNDER YOUR BANNER), 03_village, 04_gate, 01_command,
  07_conquer, 02_thumb, 05_build, 08_levels
- **Keywords to assign:** `castle`, `knight`, `feudal`, `lord`
- **URL:** `…&ct=chess_short` / `…&ct=tiktok_history`

## CPP 3: "The Vow" (story-led audience from the revenge short)

Who: viewers of "The Survivor's Vow" short (a burned village and a vow to rebuild and avenge), who
respond to emotion more than mechanics.

**Honesty constraint:** the game has no story campaign. This page may only use the theme in its
promotional text and caption order. It must not suggest cutscenes or a narrative mode. The intro
film plays once in the app, and Apple says previews should "show more gameplay than cutscenes".

Traffic sources: the revenge short (YouTube Shorts, TikTok), and the "coldopen" and "pov" Shorts.

<!-- field: cpp3.cpp_ref -->
```
CPP The Vow (revenge short)
```

<!-- field: cpp3.cpp_promo -->
```
A vow kept in stone and steel: raise farms, a mill, walls and a gate, then march your army under its banner and take the enemy's Town Center.
```

- **Screenshot order:** 03_village (BUILD A LIVING VILLAGE), 04_gate, 06_banners, 07_conquer,
  01_command, 02_thumb, 05_build, 08_levels
- **Keywords:** none (this page is for link traffic only)
- **URL:** `…&ct=revenge_short`

## Wiring the links

1. Once the app is "Ready for Distribution", create the three CPPs in ASC (App Store > Product
   Page > Custom Product Pages). Upload the same 2868x1320 screenshot files in the orders above.
   Paste the promotional text. Submit for review.
2. Copy each page's URL. It carries a `ppid=` parameter.
3. Add a **campaign token** (`ct=`, up to 30 characters) and your **provider token** (`pt=`, from
   ASC > Analytics > Acquisition > Campaigns), so App Analytics attributes the downloads. Campaign
   links work only after the app has analytics data, about 24 hours after first downloads.
4. Put the right link in each Short's description and pinned comment, and in the TikTok bio for the
   week a given short runs. Mobile viewers land straight on the matching page.

---

## Product page optimization: what to test first

PPO splits *organic* traffic to the default page. It runs "for 90 days or until you manually stop
it", allows **one test at a time**, and Apple recommends waiting for a result at "at least 90%
confidence". A new indie game gets little traffic, so each test needs **big, single-variable**
differences, and as much traffic as possible (2 treatments, 50–60% of traffic in total).

### Test 1 (from launch week): the first screenshot

No new binary needed. Screenshot-only tests can be reviewed "independent of a new app version". The
first screenshot is the biggest lever on search results (Apple: "the first one to three images will
appear in search results when no app preview is available"; with a preview, the preview leads).

- **Original:** 01_command (two armies under their banners)
- **Treatment A:** 03_village first (builder appeal)
- **Treatment B:** 02_thumb first (the touch controls are the differentiator)
- Measure: conversion rate (Apple: "the ratio of total downloads to unique impressions").

### Test 2 (needs build 1.0.1 or later): the icon

The current icon is the crowned king with a man-at-arms and archer (`art/source/icon/icon_b_king.png`).
The alternative is the helmet (`art/source/icon/icon_a_helmet.png`). Apple: "you'll need to include
all variants of your icon in the binary of your published app."

Change needed (describe, don't implement yet):
- Add `AppIcon-Helmet.appiconset` (1024x1024) next to `AppIcon` in `ios/Assets.xcassets`.
- In `release/project.yml`, set `ASSETCATALOG_COMPILER_ALTERNATE_APPICON_NAMES: AppIcon-Helmet`
  (or `ASSETCATALOG_COMPILER_INCLUDE_ALL_APPICON_ASSETS: YES`).
- Ship that build. Then in ASC, create the PPO test with the helmet icon as a treatment.
- Note: someone who downloads from a treatment keeps that icon on their home screen.

### Test 3: preview vs no preview

When a preview exists it autoplays first and pushes screenshots back. Test the default page with the
App Preview against a treatment without it (or, if ASC does not accept a treatment with no preview,
against a second preview that opens on the village instead of the battle; not verified). That shows whether the video or the 01 screenshot
converts better for this game.

### After each test

Apply the winner to the default page. Re-sort the CPP screenshot orders if the winner suggests the
audience reads the page differently. Log the result (dates, traffic share, confidence) in
`launch_checklist.md` §Metrics.
