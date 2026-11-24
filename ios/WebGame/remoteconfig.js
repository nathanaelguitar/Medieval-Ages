/* Remote config (retention plan phase 1). window.PE_CFG: feature flags and a few numbers that the owner can change without a release.
   - Flags are read synchronously from DEFAULTS, overridden by the last good answer cached in localStorage (pe_cfg). Nothing waits on the
     network: the game never blocks on this file, and offline or on any error the cached/default values are used.
   - The answer comes from GET <stats Worker>/v1/config (telemetry-worker/src/config.js; same defaults, tests/test_remote_config.py keeps them equal).
     No install id and no body are sent. It is asked at most every 6 hours, never on the very first launch (that stays free of new network
     calls), with a 2 second timeout, and never if the page has no stats URL (PET.has false).
   - Every NEW feature defaults to OFF. Two flags are ON because they are existing behaviour and this is their kill switch: updates_ui and review_prompt.
   Values of the wrong type or unknown keys in an answer are ignored. PE_CFG.get(k) / PE_CFG.flag(k) / PE_CFG.onChange(fn) / PE_CFG.refresh(). */
(function (root) {
  'use strict';
  var DEFAULTS = {
    updates_ui: true, review_prompt: true, web_signin_required: true,
    referral_ui: false, referral_promo_card: false, notify_prompt: false, push_ui: false, store_ui: false,
    review_min_sessions: 0, review_min_days: 0, review_min_gap_days: 0, review_crash_days: 0, review_max_per_year: 3,
    telemetry_v2: true, telemetry_sample: 100, telemetry_legacy_pct: 100, telemetry_legacy_ms: false, telemetry_raw_days: 365,   /* telemetry V2 cost control (analytics.js reads the first two) */
    enemy_age_scale: 1, enemy_strength_mul: 1, difficulty_ui: true, rating_local: true,   /* enemyage.js: roam enemies scale with the player's age (1 = on, 0 = the old Feudal armies); strength multiplier on forces, garrisons and the raid budget */
    geo_fortFirstKm: 0, geo_hostileFirstKm: 0, geo_campFirstKm: 0, geo_tierFactor: 0, geo_capitalKm: 0, geo_fort3MinKm: 0, geo_density: 0,   /* enemyage.js geo overrides: 0 = the difficulty row's distance (docs/FORTIFIED_TOWNS.md "Enemy settlement distance") */
    mp_realtime: false,   /* private real-time multiplayer (mp.js, docs/MULTIPLAYER_REALTIME_ARCH.md): OFF until the owner turns it on */
    cloud_save: false,   /* native cloud saves (cloudsave.js, docs/CLOUD_SAVE.md): iCloud key-value store on iPhone / iPad / Mac, Android Auto Backup file; OFF until the owner turns it on */
    king_system: false, king_recovery_s: 60,   /* the persistent customizable king (king.js, docs/KING_SYSTEM.md): OFF until the owner turns it on; seconds a fallen king needs to return to his castle */
    mp_base: '',   /* relay base URL for private multiplayer (mpnet.js; '' = not configured, the Multiplayer button stays hidden): set only when the owner deploys the relay */
    civ_paid: ''   /* comma-separated civ keys whose picker card is locked ('ita,por'); '' = all selectable (civ_unlock.js) */
  };
  var KEY = 'pe_cfg', TTL = 6 * 3600e3, TIMEOUT = 2000;
  var cache = {}, subs = [], ready = null;
  function ls(f) { try { return f(root.localStorage); } catch (_) { return null; } }
  function sane(o) {   // keep only known keys whose type matches the default
    var out = {}; if (!o || typeof o !== 'object') return out;
    Object.keys(DEFAULTS).forEach(function (k) {
      var v = o[k]; if (typeof v !== typeof DEFAULTS[k]) return;
      if (typeof v === 'number' && !(isFinite(v) && v >= 0 && v <= 3650)) return;
      out[k] = v;
    });
    return out;
  }
  var stored = ls(function (L) { return JSON.parse(L.getItem(KEY) || 'null'); });
  var fetchedAt = stored && +stored.t || 0;
  cache = sane(stored && stored.c);
  function get(k) { return Object.prototype.hasOwnProperty.call(cache, k) ? cache[k] : DEFAULTS[k]; }
  function url() { var b = root.PE_CFG_URL || (typeof PET !== 'undefined' && PET.has && PET.url);
    if (root.PE_NOTEL) b = root.PE_NOTEL.url(b, root.PE_CFG_URL);   /* PE_NOTEL (notel.js): webdriver / ?notel / file:// outside the apps never fetch the production config */ return b ? String(b).replace(/\/$/, '') + '/v1/config' : ''; }
  function apply(o) {
    cache = sane(o); fetchedAt = Date.now();
    ls(function (L) { L.setItem(KEY, JSON.stringify({ t: fetchedAt, c: cache })); });
    subs.slice().forEach(function (f) { try { f(); } catch (_) { } });
  }
  /* force: ignore the 6 hour spacing (tests, the Settings screen). Resolves true when a fresh answer was applied, false otherwise; never rejects. */
  function refresh(force) {
    var u = url();
    if (!u || typeof fetch !== 'function') return Promise.resolve(false);
    if (!force && (Date.now() - fetchedAt < TTL)) return Promise.resolve(false);
    var ctl = typeof AbortController === 'function' ? new AbortController() : null, tm = ctl && setTimeout(function () { try { ctl.abort(); } catch (_) { } }, TIMEOUT);
    return fetch(u, { cache: 'no-store', signal: ctl ? ctl.signal : undefined }).then(function (r) { if (!r.ok) throw 0; return r.json(); })
      .then(function (j) { clearTimeout(tm); apply(j); return true; }, function () { clearTimeout(tm); return false; });
  }
  root.PE_CFG = {
    DEFAULTS: DEFAULTS, get: get, flag: function (k) { return get(k) === true; },
    onChange: function (f) { subs.push(f); }, refresh: refresh, ready: function () { return ready; },
    clear: function () { cache = {}; fetchedAt = 0; ls(function (L) { L.removeItem(KEY); }); }
  };
  /* First launch makes no new request (PE_DIRECT.first, set by the page when nothing was ever stored); later launches ask once the page has settled. */
  var first = !!(root.PE_DIRECT && root.PE_DIRECT.first);
  ready = first ? Promise.resolve(false) : new Promise(function (res) { setTimeout(function () { refresh(false).then(res); }, 1500); });
})(window);
