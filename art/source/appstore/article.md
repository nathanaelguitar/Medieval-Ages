# How we're launching Medieval Ages on the App Store, using Apple's own playbook

*No growth hacks and no keyword stuffing. One solo developer, one medieval strategy game, and every
decision on the product page traced back to a page Apple wrote.*

By Nathanael, Victors & Conquerors

---

**TL;DR**

- Medieval Ages is a real-time strategy game built for touch. It's in TestFlight now and goes to the
  App Store soon. Nothing below is a result yet. It's the plan, and the reasons for it.
- I used only Apple's own guidance: *Creating your product page*, the screenshot and app preview
  specifications, the App Review Guidelines, and the pages on custom product pages, product page
  optimization, In-App Events, ratings and featuring.
- The decisions that came out of it: a name and subtitle that carry the search load
  (**"Medieval Ages: Kingdom RTS"** / **"Build a village, raise an army"**), a 98-character keyword
  field with no competitor names, eight screenshots captured from the real game, a 27-second
  preview with no cinematic footage, and a privacy label that reads "Data Not Collected" because the
  code really collects nothing.
- Reading the rules closely also turned up three problems in my own build before Apple's reviewers
  could: a missing privacy-manifest entry, a missing in-app privacy link, and screenshots that
  showed the wrong control layout.

---

## Why Apple's playbook and not "ASO tips"

Search "App Store optimization" and you'll find a lot of confident advice with no sources. Apple, on
the other hand, publishes what it indexes, what it rejects, and what its editors look for. For a solo
developer with no marketing budget, the cheapest edge is to do exactly what the platform asks, and
do it well.

Some context first. [Medieval Ages](https://nathanaelguitar.github.io/Medieval-Ages/) is a compact,
classic-style RTS. You start with a Town Center and three villagers. You gather wood, food, gold and
stone, wall your village in with gates and garrisoned towers, and march companies of men-at-arms and
archers, each under its own lion standard, to burn the enemy's Town Center. There are ten levels, a
narrated tutorial, photoreal pre-rendered 3D units and an original orchestral score. It's a mobile
game first, and the same build also plays in the browser. On the App Store it's an iPhone app in
landscape, and it's free, with no ads, no account and no in-app purchases.

## 1. Thirty characters that carry the search load

Apple's [*Creating your product page*](https://developer.apple.com/app-store/product-page/) gives the
app name 30 characters and the subtitle another 30. The App Store Connect
[App information](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information)
reference says what gets searched: "Your app is searchable on the App Store by app name, app subtitle,
keywords, and your company name."

So the name and subtitle are search fields as well as the first words a player reads. Here is what
we chose:

> **Medieval Ages: Kingdom RTS**
> *Build a village, raise an army*

"Medieval Ages" is the brand and the name under the icon. "Kingdom RTS" tells a searcher the genre
before they've seen a screenshot. The subtitle is the game's own title-screen line, cut to exactly
30 characters, and it covers both halves of the game: the village and the army.

The obvious shortcut is off the table. Every medieval RTS gets compared to the same big-name series,
and it's tempting to borrow that name. Guideline 2.3.7 of the
[App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) says not to "pack any
of your metadata with trademarked terms, popular app names, pricing information, or other irrelevant
phrases just to game the system". *Creating your product page* lists "competing app names" among the
keywords to avoid. A page that wins on its own words doesn't depend on someone else's trademark.

## 2. One hundred characters of keywords, spent carefully

The keyword field is 100 characters (App Store Connect Help says 100 *bytes*, so I check both),
comma-separated, with no spaces needed after the commas. Apple's guidance mostly lists what *not* to
spend those characters on: words already in your name, subtitle or company name, plurals of words
you already have, category names, the word "app", duplicates, and special characters.

Our field:

```
castle,empire,war,knight,archer,conquer,siege,battle,offline,feudal,tactics,defense,lord,real time
```

That's 98 characters. "Medieval", "kingdom", "RTS", "village" and "army" aren't there, because the
name and subtitle already cover them. "Strategy" isn't there either, because the game sits in Games →
Strategy. "Tower defense" isn't there: the game has towers, but it isn't a tower-defense game, and
Apple disallows irrelevant terms.

To keep myself honest I wrote a small validator. It checks every field against its limit and the
keyword field against each of Apple's rules, including plurals and words repeated from the name or
subtitle. It's dull, and it has already caught two mistakes of mine.

## 3. Screenshots: real gameplay, and the first three carry the page

Three lines from Apple shaped the screenshot set:

- *Creating your product page*: "the first one to three images will appear in search results when
  no app preview is available."
- The current [screenshot specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications):
  up to 10 per size, JPEG or PNG, no alpha channel. For the large iPhone with Dynamic Island, a
  landscape screenshot is **2868 × 1320**. (The page is ambiguous about which iPhone size is
  strictly required, so I rendered the 6.5-inch and medium sizes as well. If App Store Connect asks
  for them, they're ready.)
- App Review's guidance on Guideline 2.3.3: screenshots "should show the app in use, and not merely
  the title art", and Apple "will approve only those submissions where more than half of screenshots
  show the app in use." Apple also asks: "Don't let overlays or marketing visuals crowd out your app."

So every frame is the real game rendering the real simulation. I don't stage anything the game can't
do itself. A capture script drives the actual game page in WebKit with a fixed clock, so every
frame is reproducible, at the 956 × 440-point viewport of a large iPhone, giving exactly 2868 × 1320
pixels. The caption sits in its own band above the screen and never covers the interface. Eight
frames:

1. **COMMAND A MEDIEVAL ARMY:** two armies under their banners, a breath before contact
2. **STEER IT WITH YOUR THUMB:** the touch interface, with a selected army and the thumb stick
3. **BUILD A LIVING VILLAGE:** the economy at full stretch
4. **HOLD THE GATE:** stone walls, a gate, archers on the inside
5. **TAP, PLACE, BUILD:** a house being placed from the build bar
6. **MARCH UNDER YOUR BANNER:** companies in column
7. **TAKE THEIR TOWN CENTER:** the army arriving at the enemy town
8. **TEN LEVELS. NO ACCOUNT.:** the level picker on the title screen

Two problems showed up only because I checked the frames against the rules.

First, the **control layout was wrong**. The headless browser reported a mouse, so the game switched
to its desktop layout, complete with a keyboard-shortcut card, and the "touch" screenshots showed
controls no iPhone player would ever see. The fix was to tell the capture the truth (touch points,
phone layout) and look at every frame before trusting it.

Second, **blood**. Guideline 2.3.8 says screenshots and previews should "adhere to a 4+ age rating
even if your app is rated higher". Apple's
[asset best practices](https://developer.apple.com/app-store/asset-best-practices/) put it more
plainly: games "may use action imagery, but must avoid depictions of gore". The game's melee has a
small blood-and-dust hit effect, which is fine in the game and wrong for the store page. My first
"hook" frame was a pitched battle at full fury. The frame I kept shows the moment just before the
lines meet: both banners up, arrows in the air, nobody hit yet. It's honestly the better shot
anyway.

## 4. The App Preview: in-app footage only

This is where marketing instinct and Apple's rules collide most. Our promo shorts for YouTube and
TikTok use cinematic, AI-rendered shots of knights and burning villages. None of that can appear in
an App Preview. Guideline 2.3.4 says previews "may only use video screen captures of the app
itself", with "narration and video or textual overlays" allowed on top. Apple's
[app previews page](https://developer.apple.com/app-store/app-previews/) adds: don't film people
interacting with the device, "show more gameplay than cutscenes", and keep it suitable for everyone.

The [app preview specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/app-preview-specifications)
settle the format: 15 to 30 seconds, at most 30 fps, H.264 up to High Profile Level 4.0 at 10–12
Mbps, stereo AAC at 256 kbps, and for every current iPhone, **1920 × 886** in landscape.

Our cut runs about 27 seconds:

- two armies closing (the hook)
- the thumb stick steering an army
- box-select and placing a house, using the game's own on-screen prompts
- the village
- the gate
- banners on the march
- the army reaching the enemy Town Center, ending on the game's own Victory screen

The cuts are plain dissolves, which is what Apple suggests. The music is the game's own battle march.
Previews autoplay muted, so a few short gold captions carry the message without sound. Apple sets the
poster frame at five seconds by default, which lands on an interface shot, so we'll set it to the
two-banners frame at two seconds.

## 5. Promotional text and the description

These two fields do different jobs. Promotional text is 170 characters at the top of the
description, and you can change it at any time without a new build. Apple also says it "doesn't
affect your app's search ranking". So it's for news: the launch line now, events later. The
description is 4,000 characters and changes only with a new version. Apple says "the first sentence
of your description is the most important", because that's all most people see before "more".

Our first three lines are the pitch, the controls, and the promise:

> A real-time strategy game built for touch. Grow a medieval village, raise companies of men-at-arms
> and archers under your lion banner, and march them across the map to burn the enemy's Town Center.
> Steer your army with a thumb stick, box-select with one tap, and place buildings with two.
> Ten levels. A narrated tutorial. No account, no ads, no in-app purchases, and no connection needed.

## 6. Localization, read carefully

Apple's [localization reference](https://developer.apple.com/help/app-store-connect/reference/app-information/app-store-localizations)
lists, for each storefront, the languages it supports beyond its main one. The help page says users
can search with localized keywords "in all countries or regions where the App Store supports" that
language. An English (U.K.) localization therefore gets its own keyword field, with British spellings
("defence") and a different set of words, for the UK and the many storefronts that list it.

One surprise: the US storefront doesn't list English (U.K.). It lists Spanish (Mexico). I've drafted
a Spanish page, in real Spanish for Spanish-speaking players rather than English keywords hidden in a
Spanish field, but Apple's table says "supported", not "indexed", so I'm treating the search benefit
as likely, not promised.

## 7. Beyond the product page

- **Custom product pages.** Apple now allows [70 of them](https://developer.apple.com/app-store/custom-product-pages/),
  each with its own screenshots, previews, promotional text and, since late 2025, keywords. We've
  planned three: one for strategy players arriving from gameplay Shorts, one for medieval-history
  viewers from the chess short, and one for viewers of our revenge short. That last one can only
  borrow the short's theme in its promo text, because the game has no story campaign and the page
  must not suggest one. Every page uses the same real screenshots in a different order.
- **Product page optimization.** One [A/B test](https://developer.apple.com/app-store/product-page-optimization/)
  at a time, up to three treatments, for up to 90 days. We'll test the first screenshot first, since
  that needs no new build. An icon test (the crowned king against a helmet) comes later, because Apple
  requires every icon variant to be in the shipped binary already.
- **In-App Events.** [Events](https://developer.apple.com/app-store/in-app-events/) have strict
  fields: 30-character name, 50-character short description, 120-character long description. Apple
  also asks you to avoid text, logos, borders and gradients in event images. Our event cards are clean
  in-game captures. The first event, *The No Mercy Challenge*, uses content already in the game.
  Apple asks for timely things, not "daily tasks", so each event needs a dated goal.
- **Featuring.** The [nomination form](https://developer.apple.com/help/app-store-connect/manage-featuring-nominations/nominate-your-app-for-featuring)
  lives in App Store Connect. Apple's own pages disagree on lead time: two weeks, three weeks, or up
  to three months for wider consideration. We'll aim for at least three weeks. Apple lists what its
  editors weigh for games: gameplay design, art, controls, replayability, sound, technical
  performance and value. Our nomination makes no claim the build can't back up.
- **Ratings.** Apple's [Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/ratings-and-reviews)
  say to ask "only after people have demonstrated engagement", for example "when they complete a game
  level", and never mid-game. The system shows the prompt at most three times a year. So the
  native wrapper will ask once per version, on the Victory screen after level 2, through StoreKit,
  and never from a button.
- **Pre-orders.** [Pre-orders](https://developer.apple.com/app-store/pre-orders/) let a new app open
  2 to 180 days before release, and they auto-download on launch day. We're weighing a short pre-order
  so the promo videos have a live page to point at.

## 8. The privacy label, verified in code

Apple's [App privacy details](https://developer.apple.com/app-store/app-privacy-details/) page says
data "processed only on device is not 'collected'". Medieval Ages is about as simple as it gets: the
game page makes no network requests, the app loads only its bundled files, and progress lives in local
storage. The label will read **Data Not Collected**.

Reading the rules closely still turned up two fixes. First, the native wrapper uses `UserDefaults` to
remember whether you've seen the intro film. That is a "required reason" API, and our privacy
manifest doesn't declare it yet. Second, Guideline 5.1.1 wants the privacy policy reachable *inside*
the app, not only in App Store Connect. Both are small fixes, and both are much better found now than
in a rejection email.

## 9. The age rating question

Apple's 2025 age-rating system (4+, 9+, 13+, 16+, 18+) asks how often violence appears, and whether
it's realistic or cartoon. A medieval RTS is realistic, and fighting is the point. "Infrequent"
realistic violence gives 13+, "Frequent" gives 18+. Our combat is small, seen from a high strategy
camera, and not graphic, which argues for 13+. But Apple asks for honest answers, and a fair reviewer
could see it the other way. I haven't decided yet, and I won't pick the answer just for the better
number.

## What we'll measure

Nothing here is proven until real players see the page. App Store Connect defines conversion rate as
total downloads divided by unique impressions, broken down by source: search, browse, web and app
referrers. That's the number the screenshots, name and preview will be judged on. Campaign tokens on
each Short's link will show which videos earn installs rather than just views. Day-7 retention will
show whether the tutorial does its job.

If you'd like to follow along, the game is in [TestFlight](https://testflight.apple.com/join/X7h3uXfW)
now and playable in your browser at [nathanaelguitar.github.io/Medieval-Ages](https://nathanaelguitar.github.io/Medieval-Ages/).
When it's live on the App Store, I'll report the real numbers, whatever they turn out to be.

---

### Apple pages referenced

- Creating your product page: https://developer.apple.com/app-store/product-page/
- App information (App Store Connect Help): https://developer.apple.com/help/app-store-connect/reference/app-information/app-information
- Screenshot specifications: https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications
- App preview specifications: https://developer.apple.com/help/app-store-connect/reference/app-information/app-preview-specifications
- App previews: https://developer.apple.com/app-store/app-previews/
- App Review Guidelines (2.3 Accurate Metadata, 5.1.1): https://developer.apple.com/app-store/review/guidelines/
- Asset best practices: https://developer.apple.com/app-store/asset-best-practices/
- App Store localizations: https://developer.apple.com/help/app-store-connect/reference/app-information/app-store-localizations
- Custom product pages: https://developer.apple.com/app-store/custom-product-pages/
- Product page optimization: https://developer.apple.com/app-store/product-page-optimization/
- In-App Events: https://developer.apple.com/app-store/in-app-events/
- Nominate your app for featuring: https://developer.apple.com/help/app-store-connect/manage-featuring-nominations/nominate-your-app-for-featuring
- Getting featured: https://developer.apple.com/app-store/getting-featured/
- Ratings and reviews (HIG): https://developer.apple.com/design/human-interface-guidelines/ratings-and-reviews
- Pre-orders: https://developer.apple.com/app-store/pre-orders/
- App privacy details: https://developer.apple.com/app-store/app-privacy-details/
- Age ratings values and definitions: https://developer.apple.com/help/app-store-connect/reference/app-information/age-ratings-values-and-definitions
- Marketing guidelines: https://developer.apple.com/app-store/marketing/guidelines/
