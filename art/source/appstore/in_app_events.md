# In-App Events: Medieval Ages

In-App Events are timely things happening *inside* the game. They show on the product page, in
search results and in editorial spots, and players can ask to be notified. They're one of the few
free ways to show up in search again after launch day.

Apple sources (fetched 2026-10-14):
- Overview and best practices: https://developer.apple.com/app-store/in-app-events/
- ASC Help, offer in-app events: https://developer.apple.com/help/app-store-connect/offer-in-app-events/offer-in-app-events
- Media specifications: https://developer.apple.com/help/app-store-connect/reference/in-app-events/in-app-event-media-and-audio-specifications
- Badges: https://developer.apple.com/help/app-store-connect/reference/in-app-events/in-app-event-badges

## Apple's rules that shape these events

| Item | Rule |
|---|---|
| Reference name | up to 64 characters, internal only |
| Event name | up to 30 characters, title case |
| Short description | up to 50 characters, sentence case |
| Long description | up to 120 characters |
| Badge | one of: Challenge, Competition, Live Event, Major Update, New Season, Premiere, Special Event |
| Duration | at least 15 minutes, at most 31 days; can be promoted up to 14 days before it starts |
| Counts | up to 10 published at a time, 15 approved; up to 10 with overlapping start times |
| Event card media | 16:9, 1920x1080 to 3840x2160 (.jpg/.png, or 15–30 s video at 30/60 fps) |
| Event details media | 9:16, 1080x1920 to 2160x3840 |
| Text in media | "When possible, avoid using text or logos in your media, especially if they include your event name or app name." Also: "Don't add borders or gradients to your media." |
| Not good uses | "Repetitive activities such as daily tasks", price promotions without new content, "General promotions" |
| Other fields | purpose (appropriate for all users / new / active / lapsed), priority (High or Normal), whether a purchase is needed, deep link (optional; a universal link is recommended) |
| Prerequisite | the app must be live on the App Store; every event goes through App Review |

The app has no URL scheme or universal link today, so the events below have **no deep link** and
open the app normally. Adding a `medievalages://level/10` scheme in `ios/main.m` would let an event
drop players straight into its level (optional, later).

Media: the event card and details images are clean in-game captures with no text, logo, border or
gradient, as Apple asks. HUD hidden, captured from the real game with `capture.py` on the Spark.
They're in `art/out/appstore/in_app_events/`.

---

## Event 1: "The No Mercy Challenge" (launch window, no code needed)

Uses content that ships in 1.0: level 10, *No Mercy*. It gives launch week a dated reason to open the
game and something to show in search.

<!-- field: iae1.iae_ref -->
```
Launch: No Mercy Challenge (level 10)
```

<!-- field: iae1.iae_name -->
```
The No Mercy Challenge
```

<!-- field: iae1.iae_short -->
```
Fight through ten levels and take No Mercy.
```

<!-- field: iae1.iae_long -->
```
From The Quiet Border to No Mercy, each level sends a harder enemy. Clear all ten before the challenge ends.
```

- **Badge:** Challenge
- **Purpose:** Appropriate for all users
- **Priority:** High
- **In-app purchase required:** No
- **Dates:** starts on release day and runs 14 days (inside the 31-day maximum). Publish it to show up
  to 14 days before the start, which works if the app is on pre-order or already approved.
- **Event card (1920x1080):** `in_app_events/iae1_card_1920x1080.png`, the blue army marching on the
  enemy Town Center (victory scene, before the battle).
- **Details page (1080x1920):** `in_app_events/iae1_details_1080x1920.png`, the same moment, framed
  for portrait.
- **Risk:** App Review could treat a challenge on existing levels as a "general promotion". The
  defence is the dated goal (clear level 10 before the end date). If it's rejected, run Event 2 as the
  first event instead.

## Event 2: "Hold the Gate" (needs a small game change: one new scenario)

A defence scenario: a walled village with one gate and two towers, and five waves of men-at-arms
rising in size. You win by holding the gate until the last wave breaks. The capture scene `gate` is
already staged this way (`art/source/promo/scenes.py`), so the content is close to existing code:
a level entry that starts from that layout with a wave timer.

<!-- field: iae2.iae_ref -->
```
Hold the Gate defence scenario (5 waves)
```

<!-- field: iae2.iae_name -->
```
Hold the Gate
```

<!-- field: iae2.iae_short -->
```
Five waves. One gate. Do not let it fall.
```

<!-- field: iae2.iae_long -->
```
Garrison your towers and line the walls with archers. Hold the gate against five waves of raiders.
```

- **Badge:** Challenge (or **Premiere** if it ships as a new mode in an update)
- **Purpose:** Appropriate for all users. Run it a second time later with "Lapsed users" as the
  purpose to bring players back.
- **Priority:** High
- **Dates:** 7–14 days after the update that adds it is live
- **Event card (1920x1080):** `in_app_events/iae2_card_1920x1080.png`, red men-at-arms at the stone
  gate with blue archers on the inside
- **Details page (1080x1920):** `in_app_events/iae2_details_1080x1920.png`
- **Requires:** the scenario in `ios/WebGame/index.html` plus a new build. Don't publish the event
  before that build is live.

## Event 3: "The Siege Update" (future; for the next real content update)

Template for the first substantial update (siege weapons, a new unit, or multiplayer). Apple's
"Major Update" badge is meant for "significant" new features, so use it only when there is one.

<!-- field: iae3.iae_ref -->
```
Major Update: siege (placeholder, edit when content is real)
```

<!-- field: iae3.iae_name -->
```
The Siege Update
```

<!-- field: iae3.iae_short -->
```
Bring down stone walls with siege engines.
```

<!-- field: iae3.iae_long -->
```
New siege engines batter walls and gates. Build them at the siege workshop and break the enemy's defences.
```

- **Badge:** Major Update
- **Dates:** on the update's release day, 14–31 days
- **Media:** capture from the real update once it exists (no mockups)

---

## Cadence

Aim for one event live at almost all times after launch, but only when there is real content or a
real dated goal behind it. Apple's own examples are tournaments, story chapters, challenges and
premieres, not "play today". Each event is a chance to show up again in search and in Today and Games
tab stories, and it can be attached to a featuring nomination (see featuring_nomination.md).
