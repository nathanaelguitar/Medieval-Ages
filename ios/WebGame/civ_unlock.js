/* Paid civs, one small mechanism for every civ (owner 2026-11-22: "a civ can be free or paid"). Classic script, loaded before civpicker.js and after remoteconfig.js.
 *
 *   The remote-config key `civ_paid` (remoteconfig.js, telemetry-worker/src/config.js) is a comma-separated list of civ keys, e.g. 'ita,por'. Default '' = every civ is selectable
 *   (nothing is paid yet). A civ in the list shows a LOCKED card in the world's kingdom picker ("Play as Italy: unlock") and cannot be started from it; the civ itself is still part of
 *   the world: its realm, towns and soldiers appear as neighbours and enemies for everybody else. An unlock (a purchase later, or a dev switch) is stored on the device.
 *
 *   PE_CIVUNLOCK.paid()          the civ keys currently listed as paid (from PE_CFG, plus the test / dev override localStorage `pe_civ_paid`, a comma list)
 *   PE_CIVUNLOCK.owned(c)        true when this device has unlocked c (localStorage `pe_civ_owned`, a comma list)
 *   PE_CIVUNLOCK.locked(c)       paid(c) and not owned(c)
 *   PE_CIVUNLOCK.unlock(c)       mark c owned on this device (the purchase flow calls this when it lands), then notify onChange listeners
 *   PE_CIVUNLOCK.request(c)      what the locked card's button calls: runs the registered purchase handler(s) (PE_CIVUNLOCK.onRequest(fn)); with none registered it returns false and the
 *                                picker shows "Coming soon" on the card
 *   PE_CIVUNLOCK.onChange(fn)    called after the config changes or an unlock */
(function (root) {
  'use strict';
  var subs = [], reqs = [];
  function ls(f) { try { return f(root.localStorage); } catch (_) { return null; } }
  function list(v) {
    if (Array.isArray(v)) return v.map(String);
    return String(v == null ? '' : v).split(/[\s,;]+/).filter(Boolean);
  }
  function paid() {
    var cfg = []; try { cfg = list(root.PE_CFG && root.PE_CFG.get('civ_paid')); } catch (_) {}
    var dev = list(ls(function (L) { return L.getItem('pe_civ_paid'); }));
    return cfg.concat(dev.filter(function (c) { return cfg.indexOf(c) < 0; }));
  }
  function owned(c) { return list(ls(function (L) { return L.getItem('pe_civ_owned'); })).indexOf(c) >= 0; }
  function locked(c) { return paid().indexOf(c) >= 0 && !owned(c); }
  function fire() { subs.slice().forEach(function (f) { try { f(); } catch (_) {} }); }
  function unlock(c) {
    var o = list(ls(function (L) { return L.getItem('pe_civ_owned'); })); if (o.indexOf(c) < 0) o.push(c);
    ls(function (L) { L.setItem('pe_civ_owned', o.join(',')); }); fire(); return true;
  }
  function request(c) {
    if (!reqs.length) return false;
    reqs.slice().forEach(function (f) { try { f(c); } catch (_) {} });
    return true;
  }
  root.PE_CIVUNLOCK = { paid: paid, owned: owned, locked: locked, unlock: unlock, request: request, onChange: function (f) { subs.push(f); }, onRequest: function (f) { reqs.push(f); } };
  try { if (root.PE_CFG && root.PE_CFG.onChange) root.PE_CFG.onChange(fire); } catch (_) {}
})(typeof self !== 'undefined' ? self : this);
