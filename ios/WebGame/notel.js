/* PE_NOTEL: the ONE guard that keeps automated and developer runs away from the production Workers (medieval-ages-stats, medieval-ages-play).
   Loaded first (index.html), before any module that can reach the network. docs/TELEMETRY_TESTING.md.
   PE_NOTEL() === true means "send NOTHING to the production Workers". It is true when ANY of:
     1. navigator.webdriver === true            (Playwright / Selenium / Puppeteer, headless or not)
     2. the page URL has ?notel                 (also in the hash)
     3. localStorage.pe_notel === '1'
     4. the host is localhost / 127.0.0.1 / [::1] / *.test / *.localhost AND this is not a native shell
     5. the page is file:// AND this is not a native shell
   Native shell = the real iOS / Mac / Android app: it injects OE_NATIVE_INTRO (iOS, Mac, Android), OE_MAC (Mac) or OEAndroid (Android) before the page runs
   (a webkit messageHandlers.oelog, OE_NATIVE or an OEMobile / MedievalAgesApp user agent are taken as the same: the markers signin.js already trusts). Conditions 4 and 5 never block the apps; 1 to 3 always do.
   Dev override: ?telforce=<endpoint> or localStorage.pe_telforce=<endpoint> lifts the block ONLY toward that endpoint (never a production host:
   a workers.dev / medieval-ages host is refused); ?telforce=1 / pe_telforce=1 lifts it only for explicit non-production overrides
   (PE_REFERRAL_API, PE_CFG_URL, PE_AUTH_API); with an endpoint form, such an explicit non-production override still wins for its own Worker. PE_NOTEL.url(prod, override) is what every network call asks for its base URL: '' means "do not send". */
(function (root) {
  'use strict';
  var PROD = /(^|\.)workers\.dev$|(^|[.-])medieval-ages/i;
  function ls(k) { try { return root.localStorage.getItem(k); } catch (_) { return null; } }
  function q(name) {
    try { var m = new RegExp('[?&#]' + name + '(?:=([^&#]*))?(?=[&#]|$)').exec((root.location.search || '') + (root.location.hash || '')); return m ? decodeURIComponent(m[1] || '1') : null; } catch (_) { return null; }
  }
  function hostOf(u) { try { return new URL(String(u)).hostname; } catch (_) { return ''; } }
  function isProd(u) { var h = hostOf(u); return !h || PROD.test(h); }   /* an unparsable endpoint counts as production: refuse it */
  function native() {
    try { return !!(root.OE_NATIVE_INTRO || root.OE_MAC || root.OEAndroid || root.OE_NATIVE || (root.webkit && root.webkit.messageHandlers && root.webkit.messageHandlers.oelog) || /OEMobile|MedievalAgesApp/i.test((root.navigator && root.navigator.userAgent) || '')); } catch (_) { return true; }   /* the same markers as signin.js isNativeShell() */   /* any doubt means native: never mute an app */
  }
  /* why telemetry is blocked ('' = not blocked), ignoring telforce */
  function why() {
    try {
      if (root.navigator && root.navigator.webdriver === true) return 'webdriver';
      if (q('notel') !== null) return 'url';
      if (ls('pe_notel') === '1') return 'storage';
      var L = root.location, h = L.hostname || '';
      if (!native()) {
        if (L.protocol === 'file:') return 'file';
        if (/^(localhost|127\.0\.0\.1|\[::1\]|::1)$/.test(h) || /\.(test|localhost)$/.test(h)) return 'local';
      }
    } catch (_) { return ''; }
    return '';
  }
  /* telforce: '' (off) | '1' | a non-production endpoint (trailing slash cut) */
  function force() {
    var f = q('telforce'); if (f === null) f = ls('pe_telforce');
    if (!f || f === '0') return '';
    if (f === '1') return '1';
    return /^https?:\/\//i.test(f) && !isProd(f) ? f.replace(/\/+$/, '') : '';
  }
  function blocked() { return why() !== '' && force() === ''; }
  var PE_NOTEL = function () { return blocked(); };
  PE_NOTEL.why = why;
  PE_NOTEL.force = force;
  PE_NOTEL.isProd = isProd;
  /* the base URL a call may use: prod = the production default, override = an explicit PE_*_API / PE_CFG_URL. Returns '' when nothing may be sent. */
  PE_NOTEL.url = function (prod, override) {
    var w = why(), f = force(), o = override ? String(override) : '';
    if (w === '') return o || prod || '';                       /* a real run: unchanged behaviour */
    if (f && o && !isProd(o)) return o;                         /* telforce on + an explicit non-production override (a test's mock Worker): that override */
    if (f && f !== '1') return f;                               /* telforce=<endpoint>: only there */
    return '';
  };
  root.PE_NOTEL = PE_NOTEL;
})(typeof window !== 'undefined' ? window : this);
