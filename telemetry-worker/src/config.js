// Remote config (phase 1): GET /v1/config. Every new feature is OFF here until the owner turns it on, so a build that ships the
// UI can be switched on (or killed) without a release. The game caches the answer and falls back to the SAME defaults offline
// (ios/WebGame/remoteconfig.js; tests/test_remote_config.py asserts both maps are identical).
// Two flags are ON by default because they are existing behaviour, not new features: updates_ui (the Settings "Updates" card)
// and review_prompt (the guarded native rating request that already shipped); they exist here as kill switches.
export const CONFIG_DEFAULTS = {
  updates_ui: true,            // Settings "Updates" card: email announcements, Rate link
  review_prompt: true,         // kill switch for the native rating request
  web_signin_required: true,   // BROWSER build only: the sign-in gate (ios/WebGame/signin.js). Native apps ignore it; also needs the production host. Set 0 to open the web game to everyone
  referral_ui: false,          // Recruit Your Army button and screen (phase 5)
  referral_promo_card: false,  // one-time dismissible invite card (phase 5)
  notify_prompt: false,        // proactive "get announcements" card (not built yet)
  push_ui: false,              // notifications toggle (phase 3; also needs the native push bridge)
  store_ui: false,             // store (phase 7)
  // Review request spacing. Defaults 0 = off, so the ORIGINAL triggers (campaign win from the 2nd, skirmish win level 2+) fire exactly as in v1.1;
  // the platforms' own limits still apply (Apple: 3 a year; native once-per-version guard). The owner can tighten any of these without a release.
  review_min_sessions: 0,      // review request needs this many launches ...
  review_min_days: 0,          // ... or this many days since the first launch
  review_min_gap_days: 0,      // minimum days between two of our requests
  review_crash_days: 0,        // no request within this many days of a logged error
  review_max_per_year: 3,      // Apple shows at most three a year
  // Telemetry V2 (docs/TELEMETRY_V2.md): cost control without an app release. All read by the Worker AND by the game (analytics.js) to save requests.
  telemetry_v2: true,          // kill switch: false = no v2 event is stored or sent
  telemetry_sample: 100,       // percent of installs (by install id) that send ANY telemetry (v1 and v2); the others send nothing. 0 = global kill switch. Lower it as the player count grows (D1 free tier: 100k rows written a day)
  telemetry_legacy_pct: 100,   // percent of installs whose high-volume v1 raw rows (open, bg, menu, start, end ...) are stored; errors, sign-in and retention events always are (for sampled installs)
  telemetry_legacy_ms: false,  // OFF = v1 behaviour (one raw row per session for 'order' and 'contact'). true: record them once per install (a milestone) instead
  telemetry_raw_days: 365,     // the cron deletes raw rows (events, ms) older than this many days (365 = v1 behaviour); the daily counters (agg) stay 400 days
  // Paid civs (ios/WebGame/civ_unlock.js): a comma-separated list of civ keys ('ita,por') whose picker card is locked ('Play as ...: unlock'); '' = every civ selectable. A locked civ still shows up in the world as an enemy or neighbour.
  enemy_age_scale: 1,          // enemyage.js (roam world): enemy armies scale with the player's age. 1 = on (owner 2026-11-22), 0 = the old Feudal armies; a kill switch, no app update needed
  enemy_strength_mul: 1,       // enemyage.js: strength multiplier on enemy forces, garrison size and the raid budget (1 = as designed; lower it if the owner finds it too hard)
  // WHERE the enemies are, in km from home (enemyage.js PE_ENEMY.geo, docs/FORTIFIED_TOWNS.md "Enemy settlement distance by difficulty"). Each level has
  // its own row (fortFirstKm 120/80/50, hostileFirstKm 70/45/30, campFirstKm 41/30/25, tierFactor 1/0.6/0.4, capitalKm 0/350/250, fort3MinKm 120/100/60).
  // A value above 0 overrides the row for EVERY level, so these are rescue levers, not per-level tuning. 0 = keep the level's row. There is no density
  // lever: the table's density row described outposts per ring and no settlement generator reads it, so it was removed here and in the client together.
  // Without these keys here the Worker dropped them and the difficulty distances could only be changed with a release, which is what the flags exist to avoid.
  geo_fortFirstKm: 0, geo_hostileFirstKm: 0, geo_campFirstKm: 0, geo_tierFactor: 0, geo_capitalKm: 0, geo_fort3MinKm: 0,
  difficulty_ui: true,         // the Easy / Medium / Hard chips + Adaptive toggle (ios/WebGame/difficulty.js); false = hidden, Medium, no adaptive (kill switch)
  rating_local: true,          // ratinglocal.js (docs/RATING_SYSTEM.md Phase 0): the hidden LOCAL rating, offline only; ON by default (owner 2026-11-22, no network); false = no rating updates, no rank line, no difficulty suggestion, no adaptive seed (kill switch)
  mp_realtime: false,          // private real-time multiplayer (ios/WebGame/mp.js): OFF until the owner turns it on
  cloud_save: false,           // native cloud saves (ios/WebGame/cloudsave.js, docs/CLOUD_SAVE.md): iCloud key-value store / Android Auto Backup file; OFF until the owner turns it on
  king_system: false,          // the persistent customizable king (ios/WebGame/king.js): OFF until the owner turns it on
  king_recovery_s: 60,         // seconds a fallen king needs to return to his castle (never skippable for silver)
  mp_base: '',                 // relay base URL for private multiplayer (ios/WebGame/mpnet.js); '' = not configured
  civ_paid: '',
};
// D1 table config(k PRIMARY KEY, v, updated_at): the owner changes a value with one SQL line (see docs/RETENTION_PHASE1.md).
// Only keys in CONFIG_DEFAULTS count, and a value must have the default's type; anything else is ignored.
export function buildConfig(rows) {
  const out = { ...CONFIG_DEFAULTS };
  for (const r of rows || []) {
    if (!r || !(r.k in CONFIG_DEFAULTS)) continue;
    const t = typeof CONFIG_DEFAULTS[r.k];
    let v = r.v;
    if (t === 'boolean') { v = v === 1 || v === '1' || v === 'true' || v === true ? true : v === 0 || v === '0' || v === 'false' || v === false ? false : null; }
    else if (t === 'number') { v = Number(v); v = Number.isFinite(v) && v >= 0 && v <= 3650 ? v : null; }
    if (v !== null) out[r.k] = v;
  }
  return out;
}
