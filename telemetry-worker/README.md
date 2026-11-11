# medieval-ages-stats (NOT deployed)

Anonymous first-session funnel collector. The client side is `PET` in `ios/WebGame/index.html`; it is inert while `PET_URL` is empty.

## Before turning it on (outward-facing, needs the owner)
1. `wrangler deploy` (Cloudflare account iamrapidrocket), then put the Worker URL in `PET_URL`.
2. Update `ios/WebGame/privacy.html` and `web/` copy: it currently says "no analytics" and "no network requests".
3. App Store Connect privacy label: Data Not Collected -> Product Interaction + Other Usage Data, not linked to identity, not used for tracking. Google Play Data safety form likewise.
4. Ship through the normal review path (iOS, Android and web builds all carry the same index.html).

## Queries (Analytics Engine SQL API; blob1=event, blob2=platform, blob5=state/step, index1=install id)
Tutorial drop-off, last step reached per install that never finished:
```sql
SELECT blob5 AS step, COUNT(DISTINCT index1) AS installs FROM medieval_ages_events WHERE blob1='tut' GROUP BY step ORDER BY toUInt32OrZero(step)
```
Where people leave (state when the app went to background): `... WHERE blob1='bg' GROUP BY blob5` (title / tutN / play / over).
Seconds of play before the first background: `SELECT quantile(0.5)(double4) ... WHERE blob1='bg'`.
Retention by day: `SELECT double2 AS day, COUNT(DISTINCT index1) FROM medieval_ages_events WHERE blob1='open' GROUP BY day`.
