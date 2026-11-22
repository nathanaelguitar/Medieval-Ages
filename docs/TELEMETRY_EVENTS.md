# Retention and referral telemetry events (phase 1)

One table, three copies kept identical by `tests/test_telemetry_events.py`: `telemetry-worker/src/events.js` (the Worker's allowlist and validator), `ios/WebGame/retention.js` (`PE_RET.EVENTS`, the only way new code sends these) and this page.

All events travel through the existing `PET` pipeline: a random install id (`pe_iid`), the day since first launch, platform and app version, batched with `sendBeacon`. They obey the pause-menu toggle "Share anonymous stats" (off = nothing sent, and the once-only flags below are not used up). Payloads are enums or small integers: no email, invite code, token, store id or free text ever goes into an event. The Worker drops any event whose `st`/`x` is outside the set below. Storage: the existing `events` table (`st`, `x`, `lv`, `gt` columns); no schema change.

`live = no` means the feature does not exist yet. The event is defined and accepted by the Worker, but nothing in the game fires it until that feature ships.

| Event | `st` | `x` | other | Fires when | live |
|---|---|---|---|---|---|
| `first_launch` | - | - | - | The first launch of a brand new install (day 0), once. An upgrade from a build without this flag never reports it | yes |
| `session_return` | day bucket `1`, `2-3`, `4-7`, `8-30`, `31+` (days since first launch) | - | - | A launch on day 1 or later, at most once per calendar day | yes |
| `mode_selected` | `campaign`, `skirmish`, `world` | - | - | Main menu Campaign or Skirmish tapped; the open world started (`PE_ROAM.begin`) | yes |
| `first_match_started` | `campaign`, `skirmish`, `tutorial` | - | - | The first match ever started on this install (from the existing `camp_start` / `start` events), once | yes |
| `first_match_completed` | `win`, `loss`, `resign` | `campaign`, `skirmish` | `t` seconds | The first match ever finished (existing `camp_end` / `end`), once. Campaign cannot tell a resignation from a loss | yes |
| `review_prompt_shown` | `skirmish`, `campaign` | - | - | The native rating request was made, after all guards. Neither Apple nor Google says whether the card was displayed, so this means "requested" | yes |
| `newsletter_subscribed` | `settings`, `menu` | - | - | The email signup call succeeded (Updates card = `settings` when opened from the pause menu, `menu` from the main menu or the older "Coming soon" card) | yes |
| `push_permission` | `granted`, `declined` | - | - | The native push bridge reports the player's answer (`PE_RET.pushResult`). No push exists yet | no |
| `referral_link_shared` | `share`, `copy` | - | - | The player shared or copied their invite link | no |
| `referral_verified` | - | - | `lv` verified recruits so far | The referrer's device sees a recruit get verified by the server | no |
| `dlc_reward_earned` | reward id (`[a-z0-9_]{1,24}`) | - | - | The server granted the reward | no |
| `dlc_reward_redeemed` | reward id | - | - | The player redeemed it | no |
| `promo_shown` | promo id | `a`, `b` (A/B arm) | - | The one-time invite card was shown | no |
| `promo_dismissed` | promo id | `dismiss`, `invite` | - | The card was closed or used | no |
| `invite_button_tapped` | `menu`, `settings`, `promo` | - | - | The Recruit Your Army button was tapped | no |

Existing events are unchanged (`open`, `start`, `end`, `camp_start`, `camp_end`, `menu`, `fb_open`, `bg`, `err`, `tut`, ...); the new first-match events are derived from them, not duplicated.

## Dashboard and queries
`/admin` (owner key) has a card "Retention events" listing every defined event with players and counts per value, from the query `retEv` in `telemetry-worker/src/admin.js`. Ad-hoc SQL on D1:
```sql
-- players per retention event
SELECT e, COUNT(DISTINCT iid) players, COUNT(*) n FROM events WHERE e IN ('first_launch','session_return','mode_selected','first_match_started','first_match_completed','review_prompt_shown','newsletter_subscribed') GROUP BY e;
-- return buckets
SELECT st, COUNT(DISTINCT iid) FROM events WHERE e='session_return' GROUP BY st;
-- first match funnel
SELECT (SELECT COUNT(DISTINCT iid) FROM events WHERE e='first_launch') launched, (SELECT COUNT(DISTINCT iid) FROM events WHERE e='first_match_started') started, (SELECT COUNT(DISTINCT iid) FROM events WHERE e='first_match_completed') completed;
```

## Browser sign-in funnel (web build only; Worker allowlist `NAMES` in `telemetry-worker/src/index.js`, fired by `ios/WebGame/signin.js`)
Not part of the 15-event retention table (no validation table): payload is only an enum in `st`; never an email, token, code or credential.
| Event | `st` | Fires when |
|---|---|---|
| `signin_shown` | `gate`, `expired` | The sign-in card was drawn (`expired` = a stored session was too old or refused) |
| `signin_google` | - | A Google credential came back from the button |
| `signin_email_sent` | - | A login code was requested and the Worker accepted it |
| `signin_completed` | `google`, `email` | The Worker issued a session |
| `signout` | - | Sign out in Settings |
