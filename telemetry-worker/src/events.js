// Retention and referral event table (phase 1). ONE table: this file is the Worker's allowlist and validator;
// ios/WebGame/retention.js carries the same table for the client (tests/test_telemetry_events.py asserts they are identical)
// and docs/TELEMETRY_EVENTS.md documents it. Payloads are small enums or integers: no email, code, token or free text.
// st / x are enums (an array) or a lowercase id pattern (a RegExp, 1-24 chars [a-z0-9_]); a value outside the set drops the event.
// lv and t are small integers (a count or progress, a number of seconds). live:false means the feature does not exist yet:
// the event is defined and accepted, but nothing fires it until that feature ships.
const ID = /^[a-z0-9_]{1,24}$/;
export const RETENTION_EVENTS = {
  first_launch:           { st: null, x: null, live: true },
  session_return:         { st: ['1', '2-3', '4-7', '8-30', '31+'], x: null, live: true },
  mode_selected:          { st: ['campaign', 'skirmish', 'world'], x: null, live: true },
  first_match_started:    { st: ['campaign', 'skirmish', 'tutorial'], x: null, live: true },
  first_match_completed:  { st: ['win', 'loss', 'resign'], x: ['campaign', 'skirmish'], live: true },
  review_prompt_shown:    { st: ['skirmish', 'campaign'], x: null, live: true },
  newsletter_subscribed:  { st: ['settings', 'menu'], x: null, live: true },
  push_permission:        { st: ['granted', 'declined'], x: null, live: false },
  referral_link_shared:   { st: ['share', 'copy'], x: null, live: false },
  referral_verified:      { st: null, x: null, live: false },
  dlc_reward_earned:      { st: ID, x: null, live: false },
  dlc_reward_redeemed:    { st: ID, x: null, live: false },
  promo_shown:            { st: ID, x: ['a', 'b'], live: false },
  promo_dismissed:        { st: ID, x: ['dismiss', 'invite'], live: false },
  invite_button_tapped:   { st: ['menu', 'settings', 'promo'], x: null, live: false },
};
const ok = (rule, v) => rule === null ? v === undefined || v === '' : Array.isArray(rule) ? rule.includes(v) : rule.test(String(v ?? ''));
// Returns { st, x, lv, t } for an accepted retention event, null for an invalid one, undefined when the name is not a retention event.
export function cleanRetention(name, p) {
  const spec = RETENTION_EVENTS[name];
  if (!spec) return undefined;
  p = p && typeof p === 'object' ? p : {};
  if (!ok(spec.st, p.st) || !ok(spec.x, p.x)) return null;
  const n = (v) => { v = Math.round(+v); return Number.isFinite(v) ? Math.max(0, Math.min(1e6, v)) : 0; };
  return { st: spec.st === null ? '' : String(p.st), x: spec.x === null ? '' : String(p.x), lv: n(p.lv), t: n(p.t) };
}
