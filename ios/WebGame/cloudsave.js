/* Medieval Ages: native CLOUD SAVE (docs/CLOUD_SAVE.md). Behind the remote-config flag `cloud_save` (default OFF): with the flag off this file does nothing at all
 * (no timer, no listener, no wrapper, no UI, no storage key). With it on, the game's EXISTING localStorage save (SaveV1 slots + sidecars, see docs/CLOUD_SAVE.md
 * section 1) is mirrored into ONE versioned envelope held by the platform's own free cloud: iPhone / iPad / Mac = iCloud key-value store (native bridge
 * `oecloud`), Android = a file under filesDir that Android Auto Backup restores on reinstall (bridge `OEAndroidCloud`). The browser has no native cloud (later: the
 * optional account link). The save format itself is untouched: this module only collects / restores the whitelisted localStorage keys.
 *
 * Layout of this file:
 *   core      pure functions (key whitelist, bundle, score, envelope build / open, compare = conflict detection, backup ring) and createEngine(deps), the sync engine.
 *             No DOM, no globals: runs unchanged under node (tests/unit/cloudsave.test.cjs) and in the page.
 *   runtime   (page only, only when the flag is on) the adapters (native bridge or the test adapter window.OE_CLOUD_ADAPTER), hooks on the existing save points, the
 *             Settings card "Cloud save" (status, Sync now, the conflict / restore chooser, backup list).
 *
 * Rules the engine keeps: save locally first, the cloud is a copy; never block gameplay (every call is async, every failure is a status line); never overwrite
 * newer progress (a fork or a regression is shown to the player, nothing is uploaded or applied until they choose); never apply a cloud save without first putting the
 * local one in the backup ring (and aborting if that fails); order revisions by a counter, never by wall clocks (updatedAt is display only). */
(function (root) {
  'use strict';
  var C = {
    FMT: 'oecs', V: 1,
    CAP: 900 * 1024,            /* the whole envelope string: under the 1 MB iCloud key-value value limit (docs/CLOUD_SAVE.md 2.1) */
    CAP_BOTH: 960 * 1024,       /* env + env_prev together must fit the 1 MB store, else the previous cloud version is not kept (the data is never dropped for it) */
    RING_V: 5, RING_PRE: 2, RING_KEPT: 2, RING_BYTES: 1600 * 1024, RING_GAP: 30 * 60e3,
    ANC: 32,                    /* ancestry pairs carried in an envelope (see compare) */
    KEYS: ['env', 'env_prev'],
    SK: 'pe_cs_state', RK: 'pe_cs_ring', BK: 'pe_cs_b_'
  };
  var core = { C: C };

  /* ------------------------------------------------------------------ what is synced */
  /* SYNCED: the kingdom (open-world slot + sidecar, village slots, legacy overworld state), king customisation (banner), progression (campaign progress, unlocked skirmish
   * levels, difficulty, local hidden rating), the Continue skirmish slot. NOT synced, ever: entitlements (pe_civ_owned / pe_civ_paid: civ_unlock.js), the remote config,
   * the sign-in session, install / telemetry / referral / retention / review ids and counters, device settings (language, volume, music, mute), one-shot UI hints.
   * The list is an ALLOW-list: any key a future feature adds (silver balance, owned items, the king economy's `pe_king` treasury cache, an entitlement token) is excluded until it is added
   * here on purpose. docs/KING_ECONOMY.md section 12: the save carries only loadout PREFERENCES, relic DISCOVERY flags and the recovery deadlines, which the king system keeps in
   * `pe_king_prefs`; ownership and silver are always re-fetched from the server (GET /king/me). */
  var SYNC_EXACT = { pe_king_prefs: 1, pe_roam_v1: 1, pe_world_v1: 1, pe_banner_v1: 1, pe_last_camp: 1, pe_level_unlocked: 1, pe_diff: 1, pe_mmr_local: 1, pe_civ: 1, pe_foe: 1, pe_side: 1, pe_tutorial_done: 1, pe_intro_seen: 1 };
  function isSynced(k) {
    if (typeof k !== 'string') return false;
    if (SYNC_EXACT[k] === 1) return true;
    if (/^pe_camp_/.test(k)) return true;
    if (k === 'pe_save_v1' || k === 'pe_save_v1:sum') return true;
    var m = /^pe_save_v1:(.+)$/.exec(k);
    return !!m && !/:prev$/.test(m[1]) && m[1] !== 'prev';       /* the :prev copy of a slot is a local safety net, never synced */
  }
  core.isSynced = isSynced;

  /* Keys whose restored value is MERGED with what this device already holds instead of replacing it. docs/KING_ECONOMY.md section 11: "recoverUntil = max(local, server)" on every save
   * restore and device switch, so restoring an older cloud save can never shorten a defeat cooldown; discovery flags only ever grow. Unknown shapes fall back to the cloud value. */
  function jp0(s) { try { return s ? JSON.parse(s) : null; } catch (e) { return null; } }
  function mergeKingPrefs(localStr, cloudStr) {
    var l = jp0(localStr), c = jp0(cloudStr);
    if (!l || !c || typeof l !== 'object' || typeof c !== 'object' || Array.isArray(l) || Array.isArray(c)) return cloudStr;
    var out = JSON.parse(JSON.stringify(c));
    Object.keys(l).forEach(function (k) {
      var a = l[k], b = c[k];
      if (typeof a === 'number' && /(recover|until|after)/i.test(k)) out[k] = typeof b === 'number' ? Math.max(a, b) : a;
      else if (Array.isArray(a) && Array.isArray(b)) { var seen = {}, u = []; a.concat(b).forEach(function (x) { var j = JSON.stringify(x); if (!seen[j]) { seen[j] = 1; u.push(x); } }); out[k] = u; }
      else if (a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b) && /(disc|flag|seen)/i.test(k)) { var m = JSON.parse(JSON.stringify(b)); Object.keys(a).forEach(function (q) { if (a[q] === true || !(q in m)) m[q] = a[q]; }); out[k] = m; }
      else if (!(k in c)) out[k] = a;
    });
    return JSON.stringify(out);
  }
  core.mergeKingPrefs = mergeKingPrefs;
  var MERGE = { pe_king_prefs: mergeKingPrefs };
  core.MERGE = MERGE;
  function fnv(s) {
    var h = 0x811c9dc5; s = String(s);
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
    return ('0000000' + (h >>> 0).toString(16)).slice(-8);
  }
  core.fnv = fnv;
  function canon(b) { var o = {}; Object.keys(b).sort().forEach(function (k) { o[k] = b[k]; }); return JSON.stringify(o); }
  function sumOf(b) { var c = canon(b); return fnv(c) + '.' + c.length; }
  core.sumOf = sumOf;

  /* store: anything with length / key(i) / getItem / setItem / removeItem (localStorage, or a fake in tests) */
  function collect(store) {
    var b = {};
    try { for (var i = 0; i < store.length; i++) { var k = store.key(i); if (isSynced(k)) { var v = store.getItem(k); if (typeof v === 'string') b[k] = v; } } } catch (e) { }
    return b;
  }
  core.collect = collect;
  function hasProgress(b) {
    return Object.keys(b).some(function (k) {
      if (/^pe_save_v1(:|$)/.test(k)) return !/:sum$/.test(k) && k !== 'pe_save_v1:sum';
      return /^pe_camp_(?!diff)/.test(k) || k === 'pe_roam_v1' || k === 'pe_world_v1' || (k === 'pe_level_unlocked' && (parseInt(b[k], 10) || 0) > 1);
    });
  }
  core.hasProgress = hasProgress;

  /* ------------------------------------------------------------------ progress score (display + regression warning ONLY, never used to order versions) */
  function jp(s) { try { return s ? JSON.parse(s) : null; } catch (e) { return null; } }
  function cnt(x) { return Array.isArray(x) ? x.length : x && typeof x === 'object' ? Object.keys(x).length : 0; }
  function scoreOf(b) {
    var sum = jp(b['pe_save_v1:roam:sum']) || {}, side = jp(b.pe_roam_v1) || {}, sk = jp(b['pe_save_v1:sum']) || {};
    var vill = 0, camp = 0, at = 0;
    Object.keys(b).forEach(function (k) { var m = /^pe_save_v1:(s.+)$/.exec(k); if (m && m[1] !== 'sum' && !/:sum$/.test(m[1])) vill++; });
    ['pe_camp_sco', 'pe_camp_eng', 'pe_camp_hyw_eng', 'pe_camp_hyw_fra', 'pe_level_unlocked'].forEach(function (k) { camp += Math.max(0, parseInt(b[k], 10) || 0); });
    [sum.savedAt, side.savedAt, sk.savedAt].forEach(function (t) { if (+t > at) at = +t; });
    var hasWorld = !!(b['pe_save_v1:roam'] || b.pe_roam_v1 || b.pe_world_v1);
    var s = {
      k: (hasWorld ? 1 : 0) + cnt((side.rl || {}).sub),                        /* kingdoms: your realm + subjugated realms */
      a: Math.max(sum.age | 0, side.ag | 0, sk.age | 0),                      /* highest age reached */
      m: Math.max(0, sum.mins | 0) + (b['pe_save_v1:sum'] ? Math.max(0, sk.mins | 0) : 0),   /* minutes played in the saved worlds */
      v: vill, r: cnt((side.enc || {}).relics), c: camp, at: at
    };
    s.s = s.m + s.a * 60 + s.v * 30 + s.k * 40 + s.r * 20 + s.c * 30;
    return s;
  }
  core.scoreOf = scoreOf;
  /* reasons why `to` has LESS progress than `from` ([] = none): the player is warned, nothing is blocked beyond the automatic action */
  function regression(from, to) {
    var r = []; if (!from || !to) return r;
    if (to.a < from.a) r.push('age'); if (to.k < from.k) r.push('kingdoms'); if (to.r < from.r) r.push('relics'); if (to.c < from.c) r.push('campaign');
    if (to.v < from.v) r.push('villages');
    if (from.m >= 10 && to.m < from.m * 0.75) r.push('time');
    return r;
  }
  core.regression = regression;

  /* ------------------------------------------------------------------ envelope */
  /* codec: { pack(obj) -> Promise<string>, unpack(string) -> Promise<obj> } (the page uses PE_SAVE.pack / unpack: gzip + base64, or plain JSON when CompressionStream is missing) */
  var DROP_ORDER = [function (k) { return k === 'pe_save_v1' || k === 'pe_save_v1:sum'; }];   /* then villages, biggest first */
  function build(bundle, meta, codec, cap) {
    var dropped = [], b = {}; Object.keys(bundle).forEach(function (k) { b[k] = bundle[k]; });
    function make() {
      return codec.pack(b).then(function (payload) {
        var env = { fmt: C.FMT, v: C.V, saveId: meta.saveId, deviceId: meta.deviceId, rev: meta.rev, parentRev: meta.parentRev, parentSum: meta.parentSum || '', anc: (meta.anc || []).slice(0, C.ANC),
          updatedAt: meta.now, app: meta.app || '', score: scoreOf(b), sum: sumOf(b), enc: payload.slice(0, 2), n: payload.length, ck: fnv(payload), payload: payload };
        if (dropped.length) env.dropped = dropped.slice();
        return env;
      });
    }
    function step() {
      return make().then(function (env) {
        var str = JSON.stringify(env);
        if (str.length <= cap) return { ok: true, env: env, str: str };
        var next = null;
        if (DROP_ORDER[0] && Object.keys(b).some(DROP_ORDER[0])) next = Object.keys(b).filter(DROP_ORDER[0]);
        else {
          var vs = Object.keys(b).filter(function (k) { return /^pe_save_v1:s(?!um$)[^:]+$/.test(k); }).sort(function (x, y) { return b[y].length - b[x].length; });
          if (vs.length) next = [vs[0], vs[0] + ':sum'];
        }
        if (!next) return { ok: false, reason: 'too-big', size: str.length };
        next.forEach(function (k) { if (k in b) { delete b[k]; dropped.push(k); } });
        return step();
      });
    }
    return step();
  }
  core.build = build;
  /* parse + verify an envelope string: { ok, env, bundle } or { ok:false, reason } where reason is one of empty / corrupt:* / newer-format */
  function open(str, codec) {
    var env;
    if (typeof str !== 'string' || !str) return Promise.resolve({ ok: false, reason: 'empty' });
    try { env = JSON.parse(str); } catch (e) { return Promise.resolve({ ok: false, reason: 'corrupt:json' }); }
    if (!env || typeof env !== 'object' || env.fmt !== C.FMT) return Promise.resolve({ ok: false, reason: 'corrupt:format' });
    if (!(env.v >= 1) || env.v > C.V) return Promise.resolve({ ok: false, reason: 'newer-format' });
    if (typeof env.payload !== 'string' || typeof env.saveId !== 'string' || !(env.rev >= 1) || typeof env.sum !== 'string' || !env.score || typeof env.score !== 'object') return Promise.resolve({ ok: false, reason: 'corrupt:fields' });
    if (env.payload.length !== env.n || fnv(env.payload) !== env.ck) return Promise.resolve({ ok: false, reason: 'corrupt:checksum' });
    return codec.unpack(env.payload).then(function (b) {
      if (!b || typeof b !== 'object' || Array.isArray(b)) return { ok: false, reason: 'corrupt:payload' };
      var bad = Object.keys(b).filter(function (k) { return !isSynced(k) || typeof b[k] !== 'string'; });
      if (bad.length) return { ok: false, reason: 'corrupt:keys' };
      if (sumOf(b) !== env.sum) return { ok: false, reason: 'corrupt:sum' };
      env.anc = Array.isArray(env.anc) ? env.anc.filter(function (x) { return Array.isArray(x) && typeof x[0] === 'number' && typeof x[1] === 'string'; }).slice(0, C.ANC) : [];
      return { ok: true, env: env, bundle: b };
    }, function () { return { ok: false, reason: 'corrupt:unpack' }; });
  }
  core.open = open;

  /* ------------------------------------------------------------------ conflict detection (pure)
   *  local = { has, sum, score }                          the synced keys of this device right now
   *  cloud = null | { saveId, rev, sum, score, anc }      the cloud envelope (verified); anc = the (rev, sum) pairs of its last 32 ancestors, newest first
   *  base  = null | { saveId, rev, csum, lsum, anc }      the last cloud version this device synchronised with (csum = the envelope's sum, lsum = our own sum then, anc = its ancestry)
   *  Returns { action, why, regress } with action: none | same | adopt | push | pull | restore | hold | fork | wait.
   *  Why ancestry and not just the counter: iCloud key-value storage is written locally even offline and merged LATER per key (last writer wins), so two offline devices
   *  can both write "rev 5" or one can end up at rev 7 on a branch the other never saw. A revision counter alone cannot tell those apart from a plain fast-forward. So a
   *  cloud version counts as AHEAD of this device only when its ancestry contains this device's base (rev AND sum); a cloud version counts as merely OLDER (sync lag) only
   *  when this device's own ancestry contains it. Everything else is a FORK: the player chooses. Wall clocks are not an input anywhere. */
  function hasPair(anc, rev, sum) { if (!Array.isArray(anc)) return false; for (var i = 0; i < anc.length; i++) if (anc[i] && anc[i][0] === rev && anc[i][1] === sum) return true; return false; }
  function compare(local, cloud, base, force) {
    if (!cloud) return { action: local.has ? 'push' : 'none', why: local.has ? 'cloud-empty' : 'nothing' };
    var same = base && base.saveId === cloud.saveId, dirty = !base || local.sum !== base.lsum;
    if (!local.has) {
      if (same && base.rev === cloud.rev && base.csum === cloud.sum) return { action: 'hold', why: 'local-empty' };   /* the player cleared the world on purpose: never upload the emptiness, never resurrect the cloud copy silently */
      return { action: 'restore', why: 'local-empty' };
    }
    if (local.sum === cloud.sum) {
      if (same && base.rev === cloud.rev && base.csum === cloud.sum) return { action: 'same', why: 'in-sync' };   /* already at this exact version: nothing to adopt again */
      return { action: 'adopt', why: 'identical' };
    }
    if (!same) return { action: 'fork', why: base ? 'other-lineage' : 'no-common-base' };
    if (cloud.rev === base.rev && cloud.sum === base.csum) {          /* the cloud is exactly what we last synchronised with */
      if (!dirty) return { action: 'same', why: 'in-sync' };
      var rg = regression(cloud.score, local.score);
      if (rg.length && !force) return { action: 'hold', why: 'regression', regress: rg };
      return { action: 'push', why: 'local-ahead' };
    }
    if (hasPair(cloud.anc, base.rev, base.csum)) {                    /* the cloud grew out of our base: a fast-forward for us */
      if (!dirty) return { action: 'pull', why: 'cloud-ahead', regress: regression(local.score, cloud.score) };
      return { action: 'fork', why: 'both-advanced' };
    }
    if (hasPair(base.anc, cloud.rev, cloud.sum)) {                    /* the cloud shows one of OUR ancestors: it is behind us (iCloud lag, or an old value delivered late) */
      return dirty ? { action: 'push', why: 'cloud-older' } : { action: 'wait', why: 'cloud-older' };
    }
    return { action: 'fork', why: cloud.rev === base.rev ? 'same-rev-different-content' : 'diverged' };
  }
  core.compare = compare;

  /* ------------------------------------------------------------------ backup ring (pure bookkeeping; the engine stores the payloads)
   * entries { id, kind: 'v' (an uploaded version) | 'pre' (the local state just before a cloud / backup restore) | 'kept' (the cloud side of "Keep both") , rev, at, score, size } newest last */
  function ringAdd(list, entry, caps) {
    caps = caps || {}; var cap = { v: caps.v || C.RING_V, pre: caps.pre || C.RING_PRE, kept: caps.kept || C.RING_KEPT }, bytes = caps.bytes || C.RING_BYTES;
    var out = list.filter(function (e) { return e && e.id !== entry.id; }).concat([entry]), evicted = [];
    function oldest(kind) { for (var i = 0; i < out.length; i++) if (out[i].kind === kind) return i; return -1; }
    function count(kind) { return out.filter(function (e) { return e.kind === kind; }).length; }
    function drop(i) { evicted.push(out[i]); out.splice(i, 1); }
    ['v', 'pre', 'kept'].forEach(function (kind) { while (count(kind) > cap[kind]) drop(oldest(kind)); });
    function total() { return out.reduce(function (n, e) { return n + (e.size | 0); }, 0); }
    while (total() > bytes) {          /* size aware: oldest uploaded versions first, then older safety copies; the newest entry of each kind and the entry just added survive */
      var i = oldest('v'); if (i >= 0 && count('v') > 1 && out[i].id !== entry.id) { drop(i); continue; }
      i = oldest('pre'); if (i >= 0 && count('pre') > 1 && out[i].id !== entry.id) { drop(i); continue; }
      i = oldest('kept'); if (i >= 0 && count('kept') > 1 && out[i].id !== entry.id) { drop(i); continue; }
      break;
    }
    return { list: out, evicted: evicted };
  }
  core.ringAdd = ringAdd;
  /* a version goes into the 'v' ring when the last one is 30 minutes old (wall time here only thins the backups, it never orders anything) or the milestone changed */
  function shouldRing(last, score, now) {
    if (!last) return true;
    var s = last.score || {};
    return now - last.at >= C.RING_GAP || score.a !== s.a || score.k !== s.k || score.r !== s.r || score.v !== s.v || score.c !== s.c;
  }
  core.shouldRing = shouldRing;

  /* ------------------------------------------------------------------ the sync engine */
  /* deps: { store, adapter, codec, now(), rand(n), validateSave(str) -> null | reason (optional), safeToReload() -> bool, reload(), onStatus(st) (optional), app }
   * adapter: { info() -> Promise<{available, reason?}>, get(key) -> Promise<string|null>, set(key, str) -> Promise<{ok, reason?}>, remove(key) -> Promise } (a rejection = offline) */
  function createEngine(d) {
    var st, busy = null, rerun = null, pending = false;   /* pending: a restored state waits for its reload (kept out of the stored state: it must not survive the reload) */
    function fresh() { return { v: 1, deviceId: d.rand(12), saveId: null, base: null, status: 'idle', lastOk: 0, err: '', prompt: null, declined: null, force: false, ringAt: 0 }; }
    function load() { try { var o = JSON.parse(d.store.getItem(C.SK) || 'null'); if (o && o.v === 1 && typeof o.deviceId === 'string') return o; } catch (e) { } return fresh(); }
    function persist() { try { d.store.setItem(C.SK, JSON.stringify(st)); } catch (e) { } }
    st = load();
    function set(status, extra) {
      st.status = status; st.err = (extra && extra.err) || ''; if (extra && 'prompt' in extra) st.prompt = extra.prompt;
      persist(); if (d.onStatus) { try { d.onStatus(st); } catch (e) { } }
    }
    function ringList() { try { var l = JSON.parse(d.store.getItem(C.RK) || '[]'); return Array.isArray(l) ? l : []; } catch (e) { return []; } }
    function ringSave(l) { d.store.setItem(C.RK, JSON.stringify(l)); }
    /* put an envelope string in the local ring. Returns true when it is stored (a restore must not go on without it) */
    function ringPut(kind, str, env) {
      var id = d.rand(8), entry = { id: id, kind: kind, rev: env.rev | 0, at: d.now(), score: env.score, size: str.length, sum: env.sum };
      try {
        d.store.setItem(C.BK + id, str);
        var r = ringAdd(ringList(), entry);
        r.evicted.forEach(function (e) { try { d.store.removeItem(C.BK + e.id); } catch (x) { } });
        ringSave(r.list); return true;
      } catch (e) {
        try { d.store.removeItem(C.BK + id); } catch (x) { }
        /* out of space: sacrifice the oldest uploaded version and try once more */
        try {
          var l = ringList(), i = -1; for (var j = 0; j < l.length; j++) if (l[j].kind === 'v') { i = j; break; }
          if (i < 0) return false;
          d.store.removeItem(C.BK + l[i].id); l.splice(i, 1); ringSave(l);
          d.store.setItem(C.BK + id, str); var r2 = ringAdd(l, entry); ringSave(r2.list); return true;
        } catch (e2) { try { d.store.removeItem(C.BK + id); } catch (x) { } return false; }
      }
    }
    function packLocal(kind, bundle, score, rev) {   /* a local state as an envelope for the ring (not meant for the cloud) */
      return build(bundle, { saveId: st.saveId || 'local', deviceId: st.deviceId, rev: rev || 1, parentRev: 0, parentSum: '', now: d.now(), app: d.app }, d.codec, 4 * C.CAP).then(function (r) { return r.ok ? r : null; });
    }
    function readCloud() {
      function one(key) {
        return d.adapter.get(key).then(function (raw) { return raw ? d.codec && open(raw, d.codec).then(function (o) { o.raw = raw; return o; }) : { ok: false, reason: 'empty' }; });
      }
      return one('env').then(function (cur) {
        if (cur.ok || cur.reason === 'newer-format') return { cur: cur };
        return one('env_prev').then(function (prev) {
          if (prev.ok) { prev.usedPrev = true; return { cur: prev, corrupt: cur.reason !== 'empty' }; }
          return { cur: null, corrupt: cur.reason !== 'empty', reason: cur.reason };
        });
      });
    }
    function toCloud(o) { return o && o.ok ? { saveId: o.env.saveId, rev: o.env.rev, sum: o.env.sum, score: o.env.score, at: o.env.updatedAt, deviceId: o.env.deviceId, anc: o.env.anc || [] } : null; }

    /* upload this device's state as the next revision. The new version's parent is the cloud head it replaces, except when the cloud shows an OLDER version of our own line
       (iCloud lag): then it is our own base, so the lineage stays ours. `repair`: the head was unreadable and we re-write it from our own state. */
    function doPush(lb, cloudOpen, why, opt) {
      opt = opt || {}; var cloud = toCloud(cloudOpen), score = scoreOf(lb), base = st.base;
      var own = base && (!cloud || opt.ownLine || opt.repair);
      var parent = own ? { rev: base.rev, sum: base.csum, anc: base.anc || [] } : cloud ? { rev: cloud.rev, sum: cloud.sum, anc: cloud.anc || [] } : null;
      var rev = Math.max(base ? base.rev : 0, cloud ? cloud.rev : 0) + 1;
      var saveId = own ? base.saveId : cloud ? cloud.saveId : (st.saveId || d.rand(16));
      var anc = parent ? [[parent.rev, parent.sum]].concat(parent.anc).slice(0, C.ANC) : [];
      return build(lb, { saveId: saveId, deviceId: st.deviceId, rev: rev, parentRev: parent ? parent.rev : 0, parentSum: parent ? parent.sum : '', anc: anc, now: d.now(), app: d.app }, d.codec, C.CAP).then(function (b) {
        if (!b.ok) { set('too-big', { err: String(b.size || '') }); return { action: 'push', ok: false, reason: 'too-big' }; }
        var prevStr = cloudOpen && cloudOpen.ok && !cloudOpen.usedPrev && !opt.repair ? cloudOpen.raw : null;
        var keepPrev = prevStr && b.str.length + prevStr.length <= C.CAP_BOTH;
        var p = keepPrev ? d.adapter.set('env_prev', prevStr).catch(function () { return { ok: false }; }) : (opt.repair ? Promise.resolve() : d.adapter.remove('env_prev').catch(function () { }));
        return p.then(function () { return d.adapter.set('env', b.str); }).then(function (r) {
          if (!r || !r.ok) { set(r && r.reason === 'quota' ? 'too-big' : 'offline', { err: (r && r.reason) || '' }); return { action: 'push', ok: false, reason: (r && r.reason) || 'set-failed' }; }
          st.saveId = saveId; st.base = { saveId: saveId, rev: rev, csum: b.env.sum, lsum: sumOf(lb), anc: anc }; st.lastOk = d.now(); st.force = false; st.declined = null;
          if (shouldRing(ringList().filter(function (e) { return e.kind === 'v'; }).pop(), score, d.now())) ringPut('v', b.str, b.env);
          set('synced', { prompt: null }); return { action: 'push', ok: true, rev: rev, why: why };
        });
      });
    }

    /* apply a verified cloud bundle to the local store: safety copy first (abort when it cannot be made), then write, then forget the :prev copies; roll back on failure */
    function applyBundle(o, kind) {
      var lb = collect(d.store), ls = scoreOf(lb);
      var rev = (st.base ? st.base.rev : 0);
      return packLocal('pre', lb, ls, rev).then(function (pk) {
        if (hasProgress(lb)) { if (!pk || !ringPut('pre', pk.str, pk.env)) return { ok: false, reason: 'no-safety-copy' }; }
        if (d.validateSave) {
          var bad = null; Object.keys(o.bundle).forEach(function (k) { if (!bad && /^pe_save_v1(:.+)?$/.test(k) && !/:sum$/.test(k) && k !== 'pe_save_v1:sum') bad = d.validateSave(o.bundle[k]); });
          if (bad) return { ok: false, reason: 'invalid-save:' + bad };
        }
        var dropped = o.env.dropped || [], wrote = [];
        try {
          Object.keys(lb).forEach(function (k) { if (!(k in o.bundle) && dropped.indexOf(k) < 0) d.store.removeItem(k); });
          Object.keys(o.bundle).forEach(function (k) { d.store.setItem(k, MERGE[k] && lb[k] != null ? MERGE[k](lb[k], o.bundle[k]) : o.bundle[k]); wrote.push(k); });
          Object.keys(o.bundle).forEach(function (k) { if (/^pe_save_v1(:.+)?$/.test(k) && !/:sum$/.test(k)) { try { d.store.removeItem(k + ':prev'); } catch (e) { } } });
        } catch (e) {
          try { Object.keys(lb).forEach(function (k) { d.store.setItem(k, lb[k]); }); wrote.forEach(function (k) { if (!(k in lb)) d.store.removeItem(k); }); } catch (e2) { }
          return { ok: false, reason: 'write-failed' };
        }
        var now = collect(d.store);
        st.saveId = o.env.saveId; st.base = { saveId: o.env.saveId, rev: o.env.rev, csum: o.env.sum, lsum: sumOf(now), anc: o.env.anc || [] }; st.lastOk = d.now(); st.declined = null; pending = true;
        return { ok: true };
      });
    }

    function run(opts) {
      opts = opts || {};
      if (!d.adapter) { set('unavailable'); return Promise.resolve({ action: 'none', why: 'no-adapter' }); }
      return Promise.resolve().then(function () { return d.adapter.info(); }).then(function (info) {
        if (!info || !info.available) { set('needs-signin', { err: (info && info.reason) || '' }); return { action: 'none', why: 'adapter-unavailable' }; }
        st.signedIn = info.signedIn !== false;   /* informational: iCloud key-value writes are local and forwarded after sign-in, so a signed-out device still saves (and says so) */
        return readCloud().then(function (rc) {
          if (rc.cur && !rc.cur.ok && rc.cur.reason === 'newer-format') { set('update-app'); return { action: 'none', why: 'newer-format' }; }
          var lb = collect(d.store), local = { has: hasProgress(lb), sum: sumOf(lb), score: scoreOf(lb) };
          var cloud = toCloud(rc.cur), dec = compare(local, cloud, st.base, st.force);
          if (rc.corrupt && local.has && /^(wait|same|adopt)$/.test(dec.action)) dec = { action: 'push', why: 'repair', repair: true };   /* the head is damaged (a partial write / sync): rewrite it from this device, the previous good version stays where it is */
          var res = { action: dec.action, why: dec.why };
          function cloudInfo() { return { rev: cloud.rev, score: cloud.score, at: cloud.at, deviceId: cloud.deviceId }; }
          var localInfo = { score: local.score, at: local.score.at };
          switch (dec.action) {
            case 'none': set('idle', { prompt: null }); return res;
            case 'wait': set('synced'); return res;
            case 'same': st.lastOk = d.now(); if (st.base) st.base.lsum = local.sum; set('synced', { prompt: null }); return res;   /* iOS: "synced" = handed to iCloud, which uploads in the background (no delivery receipt exists) */
            case 'adopt': st.saveId = cloud.saveId; st.base = { saveId: cloud.saveId, rev: cloud.rev, csum: cloud.sum, lsum: local.sum, anc: cloud.anc || [] }; st.lastOk = d.now(); set('synced', { prompt: null }); return res;
            case 'push': return doPush(lb, rc.cur, dec.why, { ownLine: dec.why === 'cloud-older', repair: !!dec.repair });
            case 'hold':
              set('hold', { prompt: { kind: 'hold', why: dec.why, regress: dec.regress || [], local: localInfo, cloud: cloudInfo() } }); return res;
            case 'fork':
              set('conflict', { prompt: { kind: 'conflict', why: dec.why, local: localInfo, cloud: cloudInfo() } }); return res;
            case 'restore':
              if (st.declined && st.declined.rev === cloud.rev && st.declined.sum === cloud.sum) { set('restore-available', { prompt: { kind: 'restore', local: localInfo, cloud: cloudInfo() } }); return res; }
              set('restore-available', { prompt: { kind: 'restore', local: localInfo, cloud: cloudInfo(), ask: true } }); return res;
            case 'pull':
              if (opts.auto && d.safeToReload && d.safeToReload() && !(dec.regress && dec.regress.length)) {   /* title screen, this device unchanged since the last sync, cloud has more: take it (the old state goes to the ring) */
                return applyBundle(rc.cur, 'pull').then(function (r) {
                  if (!r.ok) { set('error', { err: r.reason }); return { action: 'pull', ok: false, reason: r.reason }; }
                  set('synced', { prompt: null }); if (d.reload) d.reload(); return { action: 'pull', ok: true, applied: true };
                });
              }
              set('pull-available', { prompt: { kind: 'pull', regress: dec.regress || [], local: localInfo, cloud: cloudInfo(), ask: true } }); return res;
          }
          return res;
        });
      }).catch(function (e) { set('offline', { err: String(e && e.message || e || '') }); return { action: 'none', why: 'offline' }; });
    }
    function sync(opts) {   /* one run at a time; a request that arrives meanwhile re-runs once afterwards */
      if (busy) { rerun = opts || {}; return busy; }
      busy = run(opts).then(function (r) { busy = null; if (rerun) { var o = rerun; rerun = null; return sync(o); } return r; }, function (e) { busy = null; throw e; });
      return busy;
    }

    /* the player's choice for the pending prompt: 'local' | 'cloud' | 'both' | 'restore' | 'later' */
    function resolve(choice) {
      return readCloud().then(function (rc) {
        var lb = collect(d.store), cloud = toCloud(rc.cur);
        if (choice === 'later') { if (cloud) st.declined = { rev: cloud.rev, sum: cloud.sum }; set(st.status === 'conflict' ? 'conflict' : st.status === 'hold' ? 'hold' : 'restore-available'); return { ok: true }; }
        if (!cloud && choice !== 'local') { set('error', { err: 'cloud-empty' }); return { ok: false, reason: 'cloud-empty' }; }
        if (choice === 'local') return doPush(lb, rc.cur, 'chosen-local').then(function (r) { return r.ok ? { ok: true } : { ok: false, reason: r.reason }; });
        if (choice === 'cloud' || choice === 'restore') {
          if (!rc.cur || !rc.cur.ok) { set('error', { err: 'cloud-unreadable' }); return { ok: false, reason: 'cloud-unreadable' }; }
          return applyBundle(rc.cur, choice).then(function (r) { if (!r.ok) { set('error', { err: r.reason }); return r; } set('synced', { prompt: null }); return { ok: true, reload: true }; });
        }
        if (choice === 'both') {   /* the cloud version is kept as a backup entry the player can open later, then this device's progress continues and is uploaded */
          if (!rc.cur || !rc.cur.ok) { set('error', { err: 'cloud-unreadable' }); return { ok: false, reason: 'cloud-unreadable' }; }
          if (!ringPut('kept', rc.cur.raw, rc.cur.env)) { set('error', { err: 'no-safety-copy' }); return { ok: false, reason: 'no-safety-copy' }; }
          return doPush(lb, rc.cur, 'chosen-both').then(function (r) { return r.ok ? { ok: true } : { ok: false, reason: r.reason }; });
        }
        return { ok: false, reason: 'bad-choice' };
      }).catch(function (e) { set('offline', { err: String(e && e.message || e) }); return { ok: false, reason: 'offline' }; });
    }
    /* open one backup-list entry: the current local state goes to the ring first, then the entry is applied; the next upload is allowed to go "backwards" (the player asked for it) */
    function restoreBackup(id) {
      var e = ringList().filter(function (x) { return x.id === id; })[0], raw; if (!e) return Promise.resolve({ ok: false, reason: 'missing' });
      try { raw = d.store.getItem(C.BK + id); } catch (x) { raw = null; }
      return open(raw, d.codec).then(function (o) {
        if (!o.ok) return { ok: false, reason: o.reason };
        var was = st.base;   /* the lineage position BEFORE the restore: an old backup must not rewrite it (a 'before a restore' copy even carries a placeholder id) */
        return applyBundle(o, 'backup').then(function (r) {
          if (r.ok) { st.force = true; st.base = was ? { saveId: was.saveId, rev: was.rev, csum: was.csum, lsum: '', anc: was.anc || [] } : null; set('synced', { prompt: null }); return { ok: true, reload: true }; }
          return r;
        });
      });
    }
    function backups() { return ringList().slice().reverse(); }
    return { sync: sync, resolve: resolve, restoreBackup: restoreBackup, backups: backups, state: function () { return st; }, isPending: function () { return pending; }, reload: function () { st = load(); }, _readCloud: readCloud, _apply: applyBundle };
  }
  core.createEngine = createEngine;

  if (typeof module !== 'undefined' && module.exports) module.exports = core;
  if (!root || !root.document) return;

  /* ====================================================================================================== runtime (page only) */
  var doc = root.document;
  function T(s) { return typeof root.tr === 'function' ? root.tr(s) : String(s); }
  function F(s) { var a = Array.prototype.slice.call(arguments, 1), t = typeof root.tr === 'function' ? root.tr(s) : s; return String(t).replace(/\{(\d+)\}/g, function (m, i) { return a[i] != null ? a[i] : ''; }); }
  function lsGet(k) { try { return root.localStorage.getItem(k); } catch (e) { return null; } }
  function flagOn() { try { return !!(root.PE_CFG && PE_CFG.flag('cloud_save')); } catch (e) { return false; } }
  function randHex(n) {
    var s = '', a;
    try { a = new Uint8Array(Math.ceil(n / 2)); root.crypto.getRandomValues(a); for (var i = 0; i < a.length; i++) s += ('0' + a[i].toString(16)).slice(-2); } catch (e) { s = ''; while (s.length < n) s += Math.floor(Math.random() * 16).toString(16); }
    return s.slice(0, n);
  }
  var codec = {
    pack: function (obj) { return root.PE_SAVE.pack(obj); },
    unpack: function (s) { return root.PE_SAVE.unpack(s); }
  };

  /* ---- adapters: the test adapter, the iOS / Mac bridge, the Android bridge. Each speaks the engine's adapter interface. */
  function appleAdapter() {
    var h = root.webkit && root.webkit.messageHandlers && root.webkit.messageHandlers.oecloud; if (!h) return null;
    var subs = [];
    root.OE_CLOUD_NATIVE = { changed: function (why) { subs.slice().forEach(function (f) { try { f(why); } catch (e) { } }); } };
    function call(o) {
      return new Promise(function (ok, bad) {
        var t = setTimeout(function () { bad(new Error('timeout')); }, 8000);
        try { Promise.resolve(h.postMessage(o)).then(function (r) { clearTimeout(t); ok(r || {}); }, function (e) { clearTimeout(t); bad(e); }); } catch (e) { clearTimeout(t); bad(e); }
      });
    }
    return {
      kind: 'icloud', where: 'iCloud',
      info: function () { return call({ op: 'info' }); },
      get: function (k) { return call({ op: 'get', key: k }).then(function (r) { if (r && r.ok === false) throw new Error(r.reason || 'get'); return r && typeof r.val === 'string' ? r.val : null; }); },
      set: function (k, v) { return call({ op: 'set', key: k, val: v }); },
      remove: function (k) { return call({ op: 'remove', key: k }); },
      onChange: function (f) { subs.push(f); }
    };
  }
  function androidAdapter() {
    var A = root.OEAndroidCloud; if (!A) return null;
    function p(f) { return new Promise(function (ok, bad) { try { ok(f()); } catch (e) { bad(e); } }); }
    return {
      kind: 'android-backup', where: 'Android Auto Backup',
      info: function () { return p(function () { return JSON.parse(A.info()); }); },
      get: function (k) { return p(function () { var s = A.get(k); return s ? String(s) : null; }); },
      set: function (k, v) { return p(function () { return JSON.parse(A.set(k, v)); }); },
      remove: function (k) { return p(function () { return JSON.parse(A.remove(k)); }); },
      onChange: function () { }
    };
  }
  function pickAdapter() { return root.OE_CLOUD_ADAPTER || androidAdapter() || appleAdapter() || null; }

  var E = null, adapter = null, timers = { push: 0 }, lastPushAt = 0, running = false, MIN_GAP = 3 * 60e3, DEBOUNCE = 45e3;
  function safeToReload() {   /* the title screen: no match running (script globals of index.html) */
    try { return !root.eval('started') || !!root.eval('over'); } catch (e) { return false; }
  }
  function inMatch() { try { return !!root.eval('started') && !root.eval('over') && !root.eval('paused'); } catch (e) { return false; } }
  function scheduleSync(delay) {
    if (timers.push) clearTimeout(timers.push);
    var wait = Math.max(delay != null ? delay : DEBOUNCE, lastPushAt ? MIN_GAP - (Date.now() - lastPushAt) : 0);
    timers.push = setTimeout(function () { timers.push = 0; lastPushAt = Date.now(); api.sync({}); }, Math.max(0, wait));
  }

  var api = {
    core: core, flag: flagOn, version: C.V,
    get engine() { return E; }, get adapter() { return adapter; },
    sync: function (o) { if (!E) return Promise.resolve({ action: 'none', why: 'off' }); return E.sync(o); },
    status: function () { return E ? E.state() : null; }
  };
  root.PE_CLOUD = api;

  /* ---- the UI: Settings > Cloud save ---- */
  var CSS = '#csOv{position:fixed;inset:0;z-index:62;display:none;align-items:center;justify-content:center;background:rgba(6,10,5,.6)}' +
    '#csCard{width:min(440px,92vw);max-height:94vh;overflow:auto;padding:14px 16px 12px;border-radius:14px;background:rgba(14,18,11,.97);border:1px solid rgba(255,255,255,.18);box-shadow:0 10px 30px rgba(0,0,0,.6);color:#efe8d6;text-align:center;font-family:inherit}' +
    '#csCard h3{margin:10px 0 2px;font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:#e3c27a}' +
    '#csCard p{margin:4px 0 8px;font-size:13px;color:#d9d1bd;line-height:1.35}' +
    '#csStatus{font-size:15px!important;color:#efe8d6!important}#csStatus.bad{color:#e9a08a!important}#csStatus.ok{color:#b9d9a0!important}' +
    '#csCard .csBox{margin:6px 0;padding:8px 10px;border-radius:10px;background:rgba(255,255,255,.06);text-align:left;font-size:13px}' +
    '#csCard .csBox b{color:#e3c27a}#csCard .csWarn{color:#e9a08a}' +
    '#csCard .pmBtn{margin:4px 0}#csCard [hidden]{display:none}' +
    '#csList .csRow{display:flex;gap:8px;align-items:center;justify-content:space-between;margin:4px 0;padding:6px 8px;border-radius:8px;background:rgba(255,255,255,.05);font-size:12px;text-align:left}' +
    '#csList .csRow button{flex:none;padding:5px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.08);color:#efe8d6;font:inherit;font-size:12px}' +
    '@media (max-height:520px){#csCard{padding:8px 12px}#csCard p{margin:2px 0 4px;font-size:12px}}';
  var AGES = { 2: 'Feudal Age', 3: 'Castle Age', 4: 'Imperial Age' };
  function when(ms) { try { return ms ? new Date(ms).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '-'; } catch (e) { return '-'; } }
  function played(m) { return m >= 60 ? F('{0} h {1} m', Math.floor(m / 60), m % 60) : F('{0} m', m); }
  function line(s, at) {
    if (!s) return '';
    var k = s.k === 1 ? T('1 kingdom') : F('{0} kingdoms', s.k), age = AGES[s.a] ? T(AGES[s.a]) : F('Age {0}', s.a);
    return F('{0}, {1}, played {2}, last saved {3}', k, age, played(s.m), when(at != null ? at : s.at));
  }
  function ago(ms) {
    if (!ms) return '';
    var m = Math.max(0, Math.round((Date.now() - ms) / 60000));
    return m < 1 ? T('just now') : m < 60 ? F('{0} min ago', m) : m < 1440 ? F('{0} h ago', Math.round(m / 60)) : F('{0} d ago', Math.round(m / 1440));
  }
  var REG = { age: 'a lower age', kingdoms: 'fewer kingdoms', relics: 'fewer relics', campaign: 'less campaign progress', villages: 'fewer villages', time: 'much less time played' };
  function $(id) { return doc.getElementById(id); }
  function buildUI() {
    if ($('csOv')) return;
    var st = doc.createElement('style'); st.textContent = CSS; doc.head.appendChild(st);
    var ov = doc.createElement('div'); ov.id = 'csOv';
    ov.innerHTML = '<div id="csCard" role="dialog" aria-label="Cloud save"><div class="pmTitle" data-t="Cloud save"></div>' +
      '<p id="csStatus"></p><p id="csWhere"></p>' +
      '<div id="csChoose" hidden><p id="csAsk"></p><div class="csBox" id="csLocal"></div><div class="csBox" id="csCloud"></div><p class="csWarn" id="csWarn" hidden></p>' +
      '<button class="pmBtn" id="csUseLocal"></button><button class="pmBtn" id="csUseCloud"></button><button class="pmBtn" id="csBoth" data-t="Keep both"></button><button class="pmBtn" id="csLater" data-t="Decide later"></button></div>' +
      '<button class="pmBtn" id="csNow" data-t="Sync now"></button>' +
      '<h3 data-t="Backups"></h3><div id="csList"></div><p id="csNone" data-t="No backups yet."></p>' +
      '<p id="csMsg" hidden></p><button class="pmBtn" id="csDone" data-t="Done"></button></div>';
    ov.querySelectorAll('[data-t]').forEach(function (n) { n.textContent = T(n.getAttribute('data-t')); });
    doc.body.appendChild(ov);
    ov.addEventListener('click', function (e) { if (e.target === ov) close(); });
    $('csDone').addEventListener('click', close);
    $('csNow').addEventListener('click', function () { say(''); api.sync({}).then(render); });
    $('csLater').addEventListener('click', function () { E.resolve('later').then(function () { render(); close(); }); });
    $('csUseLocal').addEventListener('click', function () { choose('local'); });
    $('csUseCloud').addEventListener('click', function () { choose(E.state().prompt && E.state().prompt.kind === 'restore' ? 'restore' : 'cloud'); });
    $('csBoth').addEventListener('click', function () { choose('both'); });
  }
  function say(t, bad) { var m = $('csMsg'); if (!m) return; m.hidden = !t; m.textContent = t || ''; m.style.color = bad ? '#e9a08a' : '#b9d9a0'; }
  function reloadToMenu() { try { root.location.hash = 'menu'; } catch (e) { } root.location.reload(); }
  var CHOICE_ERR = { 'no-safety-copy': 'Could not make a safety copy of this device, nothing was changed.', 'write-failed': 'Could not write the save, nothing was changed.', 'cloud-unreadable': 'The cloud copy could not be read.', 'offline': 'Waiting for network.', 'too-big': 'This save is too large to sync.' };
  function errText(reason) {
    if (CHOICE_ERR[reason]) return T(CHOICE_ERR[reason]);
    if (/^invalid-save/.test(reason || '')) return T('This save cannot be loaded by this version of the game. Update the game first; nothing was changed.');
    return T('Something went wrong.') + ' (' + reason + ')';
  }
  function choose(c) {
    say(''); var b = ['csUseLocal', 'csUseCloud', 'csBoth', 'csLater', 'csNow']; b.forEach(function (i) { $(i).disabled = true; });
    E.resolve(c).then(function (r) {
      b.forEach(function (i) { $(i).disabled = false; });
      if (r.ok && r.reload) { say(T('Loaded. Restarting...'), false); setTimeout(reloadToMenu, 400); return; }
      if (!r.ok) say(errText(r.reason), true);
      render();
    });
  }
  function statusText(s) {
    switch (s.status) {
      case 'synced': return s.signedIn === false ? [T('Saved on this device. Sign in to iCloud to sync.'), ''] : [s.lastOk ? F('Synced {0}', ago(s.lastOk)) : T('Synced'), 'ok'];
      case 'offline': return [T('Waiting for network'), ''];
      case 'conflict': return [T('Conflict: choose'), 'bad'];
      case 'hold': return [T('Not uploaded: this device has less progress'), 'bad'];
      case 'pull-available': return [T('Newer progress found in the cloud'), 'bad'];
      case 'restore-available': return [T('A saved kingdom was found in the cloud'), 'bad'];
      case 'needs-signin': return [T('Cloud save is off: sign in to iCloud / Google on this device'), 'bad'];
      case 'too-big': return [T('This save is too large to sync'), 'bad'];
      case 'update-app': return [T('Update the game to use the cloud save'), 'bad'];
      case 'error': return [T('Something went wrong, nothing was lost'), 'bad'];
      default: return [T('Ready'), ''];
    }
  }
  function render() {
    if (!E || !$('csOv')) return;
    var s = E.state(), t = statusText(s), el = $('csStatus'); el.textContent = t[0]; el.className = t[1];
    $('csWhere').textContent = adapter && adapter.kind === 'icloud' ? T('Saved in your iCloud, free. Continue on your iPhone, iPad and Mac with the same Apple ID.') :
      adapter && adapter.kind === 'android-backup' ? T('Backed up by Android Auto Backup, free. It restores your kingdom when you reinstall or set up a new phone.') : T('Cloud save is not available on this device.');
    var p = s.prompt, box = $('csChoose'); box.hidden = !p;
    if (p) {
      var kind = p.kind;
      $('csAsk').textContent = T(kind === 'conflict' ? 'This device and the cloud both have changes. Nothing was overwritten. Which one do you want to keep?' :
        kind === 'hold' ? (p.why === 'local-empty' ? 'This device has no saved kingdom now, so nothing was uploaded.' : 'This device has less progress than the cloud copy, so it was not uploaded.') :
        kind === 'restore' ? 'This device has no saved kingdom. Restore the one from the cloud?' : 'The cloud has newer progress than this device. Load it?');
      $('csLocal').innerHTML = ''; $('csCloud').innerHTML = '';
      var lb = doc.createElement('b'); lb.textContent = T('This device') + ': '; $('csLocal').appendChild(lb); $('csLocal').appendChild(doc.createTextNode(kind === 'restore' ? T('nothing saved') : line(p.local.score, p.local.at)));
      var cb = doc.createElement('b'); cb.textContent = (adapter && adapter.where || T('Cloud')) + ': '; $('csCloud').appendChild(cb); $('csCloud').appendChild(doc.createTextNode(line(p.cloud.score, p.cloud.at)));
      var w = $('csWarn'), r = (p.regress || []).map(function (x) { return T(REG[x] || x); });
      w.hidden = !r.length; w.textContent = r.length ? F('Careful: the other side has {0}.', r.join(', ')) : '';
      $('csUseLocal').hidden = kind === 'restore' || kind === 'pull'; $('csBoth').hidden = kind !== 'conflict';
      $('csUseLocal').textContent = T(kind === 'hold' ? 'Upload this device anyway' : 'Use this device');
      $('csUseCloud').textContent = T(kind === 'restore' ? 'Restore from cloud' : kind === 'pull' ? 'Load cloud progress' : 'Use cloud');
      $('csLater').textContent = T(kind === 'hold' ? 'Keep as is' : 'Decide later');
    }
    var list = $('csList'); list.innerHTML = ''; var bs = E.backups(); $('csNone').hidden = bs.length > 0;
    var KIND = { v: 'Saved version', pre: 'Before a restore', kept: 'Kept from the cloud' };
    bs.forEach(function (e) {
      var row = doc.createElement('div'); row.className = 'csRow';
      var tx = doc.createElement('span'); tx.textContent = T(KIND[e.kind] || 'Backup') + ' - ' + line(e.score, e.at);
      var bt = doc.createElement('button'); bt.textContent = T('Restore');
      bt.addEventListener('click', function () {
        if (!bt.dataset.ask) { bt.dataset.ask = 1; bt.textContent = T('Replace this device?'); return; }
        say(''); E.restoreBackup(e.id).then(function (r) { if (r.ok && r.reload) { say(T('Loaded. Restarting...')); setTimeout(reloadToMenu, 400); } else say(CHOICE_ERR[r.reason] || /^invalid-save/.test(r.reason || '') ? errText(r.reason) : T('Could not open this backup.'), true); });
      });
      row.appendChild(tx); row.appendChild(bt); list.appendChild(row);
    });
  }
  function open_(why) { buildUI(); say(''); render(); $('csOv').style.display = 'flex'; if (why !== 'noSync') api.sync({}).then(render); }
  function close() { var o = $('csOv'); if (o) o.style.display = 'none'; }
  function syncButtons() {
    var show = flagOn() && !!adapter;
    var pb = $('pmCloud'), mb = $('mmCloud'); if (pb) pb.hidden = !show; if (mb) mb.hidden = !show;
  }
  function mount() {
    var mm = doc.querySelector('#mainMenu .mmLinks'), pm = $('pmBanner');
    if (mm && !$('mmCloud')) { var b = doc.createElement('button'); b.className = 'howLink'; b.id = 'mmCloud'; b.hidden = true; b.textContent = T('Cloud save'); b.addEventListener('click', function () { open_(); }); mm.insertBefore(b, mm.firstChild); }
    if (pm && !$('pmCloud')) { var c = doc.createElement('button'); c.className = 'pmBtn'; c.id = 'pmCloud'; c.hidden = true; c.textContent = T('Cloud save'); c.addEventListener('click', function (e) { e.stopPropagation(); open_(); }); pm.parentNode.insertBefore(c, pm.nextSibling); }
    syncButtons();
  }
  /* an unsolicited prompt (a conflict found on launch) is shown only away from the match; during play it waits as a status line + toast */
  var toasted = false, shownKey = '';
  function onStatus(s) {
    try { if ($('csOv') && $('csOv').style.display === 'flex') render(); } catch (e) { }
    if (s.prompt && s.prompt.kind && /conflict|restore|pull/.test(s.prompt.kind) && s.prompt.ask !== false) {
      var key = s.prompt.kind + ':' + (s.prompt.cloud && s.prompt.cloud.rev);   /* each distinct question opens by itself once per session; "Decide later" is respected until the next launch */
      if (!inMatch()) { if (key !== shownKey && (!$('csOv') || $('csOv').style.display !== 'flex')) { shownKey = key; open_('noSync'); } }
      else if (!toasted) { toasted = true; try { if (typeof root.toast === 'function') root.toast(T('Cloud save: choose in Settings > Cloud save')); } catch (e) { } }
    }
  }

  /* ---- wiring into the existing save points (no change to the save format) ---- */
  function hookAutosave() {
    var S = root.PE_SAVE; if (!S || S._csHooked) return; S._csHooked = true;
    var orig = S.autosave;
    S.autosave = function () {
      if (E && E.isPending()) return { ok: false, reason: 'cloud-restore-pending' };   /* a restored state is waiting for its reload: never write the old in-memory world over it */
      var r = orig.apply(S, arguments);
      try { if (r && r.ok && flagOn() && adapter) scheduleSync(); } catch (e) { }
      return r;
    };
  }
  function start() {
    if (running || !flagOn()) return; adapter = pickAdapter(); if (!adapter) return;
    running = true;
    E = createEngine({
      store: root.localStorage, adapter: adapter, codec: codec, now: function () { return Date.now(); }, rand: randHex, app: String(root.OE_VERSION || ''),
      validateSave: function (str) { try { return root.PE_SAVE.validate(JSON.parse(str)); } catch (e) { return 'unparseable'; } },
      safeToReload: safeToReload, reload: reloadToMenu, onStatus: onStatus
    });
    hookAutosave(); mount();
    doc.addEventListener('visibilitychange', function () { if (doc.hidden) api.sync({}); });
    root.addEventListener('pagehide', function () { api.sync({}); });
    root.addEventListener('online', function () { api.sync({ auto: true }); });
    if (adapter.onChange) adapter.onChange(function () { api.sync({ auto: true }); });
    setTimeout(function () { api.sync({ auto: true }); }, 1500);
    setInterval(function () { if (!doc.hidden) api.sync({}); }, 10 * 60e3);
  }
  function init() {
    try { if (root.PE_CFG) PE_CFG.onChange(function () { if (flagOn()) { start(); mount(); } else syncButtons(); }); } catch (e) { }
    if (flagOn()) start();
    else if (root.PE_CFG && PE_CFG.ready) { try { PE_CFG.ready().then(function () { start(); }); } catch (e) { } }
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', init); else init();
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
