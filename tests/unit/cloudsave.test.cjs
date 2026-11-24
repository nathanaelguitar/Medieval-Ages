/* Unit tests for ios/WebGame/cloudsave.js (docs/CLOUD_SAVE.md): the key whitelist, the progress score, the envelope (build / open, corruption, size caps), the conflict
 * detection table (compare), the backup ring, and the sync engine driven by TWO fake devices that share one fake cloud: restore on a new device, offline edits on both
 * sides = fork, the three ways out of a conflict, regression hold, corrupt cloud blobs, safety copy before every overwrite, ordering without wall clocks. Pure node, no
 * browser. The page integration (two real pages, the chooser UI, the flag) is tests/test_cloudsave.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, zlib = require('zlib');
var CS = H.umd('cloudsave.js');

/* ---------------------------------------------------------------------------------------------------- fakes */
function Store(opts) {
  opts = opts || {}; var m = new Map(), self = this;
  this.m = m; this.failPrefix = opts.failPrefix || null; this.quota = opts.quota || 0;
  Object.defineProperty(this, 'length', { get: function () { return m.size; } });
  this.key = function (i) { return Array.from(m.keys())[i] === undefined ? null : Array.from(m.keys())[i]; };
  this.getItem = function (k) { return m.has(k) ? m.get(k) : null; };
  this.setItem = function (k, v) {
    if (self.failPrefix && k.indexOf(self.failPrefix) === 0) throw new Error('QuotaExceededError');
    if (self.quota) { var n = 0; m.forEach(function (x, kk) { if (kk !== k) n += x.length; }); if (n + String(v).length > self.quota) throw new Error('QuotaExceededError'); }
    m.set(k, String(v));
  };
  this.removeItem = function (k) { m.delete(k); };
}
var codec = {
  pack: function (o) { return Promise.resolve('z:' + zlib.gzipSync(Buffer.from(JSON.stringify(o))).toString('base64')); },
  unpack: function (s) { try { if (s.slice(0, 2) !== 'z:') return Promise.reject(new Error('x')); return Promise.resolve(JSON.parse(zlib.gunzipSync(Buffer.from(s.slice(2), 'base64')).toString())); } catch (e) { return Promise.reject(e); } }
};
/* Cloud(): one shared store (the Android file, or a cloud that is always reachable); online=false makes every call fail (offline read).
   Cloud({replicas:true}): iCloud key-value storage as it really behaves: every device has its OWN local replica, reads and writes never fail (also offline), and merge()
   later reconciles per key, last writer wins (a global write counter stands in for the device clocks). */
function Cloud(o) {
  o = o || {}; var self = this; this.kv = {}; this.online = true; this.writes = []; this.quota = 1024 * 1024; this.signedIn = true; this.available = true; this.seq = 0;
  this.reps = {};   /* name -> { kv, at: key -> seq } */
  function rep(name) { return self.reps[name] || (self.reps[name] = { kv: {}, at: {} }); }
  this.merge = function (order) {   /* order: replica names; the last writer per key wins, the winner overwrites every replica */
    var keys = {}; Object.keys(self.reps).forEach(function (n) { Object.keys(self.reps[n].kv).forEach(function (k) { keys[k] = 1; }); });
    Object.keys(keys).forEach(function (k) {
      var best = null; Object.keys(self.reps).forEach(function (n) { var a = self.reps[n].at[k] || 0; if (k in self.reps[n].kv && (!best || a > best.at)) best = { at: a, v: self.reps[n].kv[k] }; });
      Object.keys(self.reps).forEach(function (n) { if (best) { self.reps[n].kv[k] = best.v; self.reps[n].at[k] = best.at; } });
    });
  };
  this.adapter = function (name) {
    if (o.replicas) {
      var r = rep(name);
      return {
        info: function () { return Promise.resolve({ available: true, signedIn: self.signedIn }); },
        get: function (k) { return Promise.resolve(k in r.kv ? r.kv[k] : null); },
        set: function (k, v) { r.kv[k] = v; r.at[k] = ++self.seq; self.writes.push(k); return Promise.resolve({ ok: true }); },
        remove: function (k) { delete r.kv[k]; r.at[k] = ++self.seq; return Promise.resolve({ ok: true }); }
      };
    }
    return {
      info: function () { return Promise.resolve({ available: self.available, signedIn: self.signedIn, reason: self.available ? '' : 'unavailable' }); },
      get: function (k) { return self.online ? Promise.resolve(k in self.kv ? self.kv[k] : null) : Promise.reject(new Error('offline')); },
      set: function (k, v) {
        if (!self.online) return Promise.reject(new Error('offline'));
        var tot = v.length; Object.keys(self.kv).forEach(function (x) { if (x !== k) tot += self.kv[x].length; });
        if (tot > self.quota) return Promise.resolve({ ok: false, reason: 'quota' });
        self.kv[k] = v; self.writes.push(k); return Promise.resolve({ ok: true });
      },
      remove: function (k) { if (!self.online) return Promise.reject(new Error('offline')); delete self.kv[k]; return Promise.resolve({ ok: true }); }
    };
  };
}
var uid = 0;
function rand(n) { var s = ''; while (s.length < n) s += (++uid).toString(16) + 'abcdef'; return s.slice(0, n); }
function Device(cloud, o) {
  o = o || {}; if (!o.name) o.name = 'dev' + (++uid); var d = this; this.store = o.store || new Store(); this.t = o.t || 1e12; this.safe = o.safe !== false; this.reloads = 0;
  this.mk = function () {
    return CS.createEngine({ store: d.store, adapter: cloud ? cloud.adapter(o.name) : null, codec: codec, now: function () { return d.t; }, rand: rand, app: 'test',
      validateSave: o.validateSave, safeToReload: function () { return d.safe; }, reload: function () { d.reloads++; } });
  };
  this.e = this.mk();
}
/* a game state as localStorage holds it */
function world(o) {
  o = o || {}; var b = {};
  b['pe_save_v1:roam'] = 'ROAM' + (o.tag || 'x') + new Array((o.size || 200)).join('z');
  b['pe_save_v1:roam:sum'] = JSON.stringify({ civ: 'sco', age: o.age || 2, mins: o.mins || 5, savedAt: o.at || 1e12 });
  b.pe_roam_v1 = JSON.stringify({ v: 1, ag: o.age || 2, enc: { relics: new Array(o.relics || 0).fill('r') }, rl: { sub: new Array(o.subs || 0).fill(1).reduce(function (m, x, i) { m['r' + i] = 1; return m; }, {}) }, savedAt: o.at || 1e12 });
  for (var i = 0; i < (o.villages || 0); i++) { b['pe_save_v1:s' + i] = 'V' + i + new Array(o.vsize || 100).join('v'); b['pe_save_v1:s' + i + ':sum'] = '{}'; }
  if (o.camp) b.pe_camp_sco = String(o.camp);
  return b;
}
function put(store, b) { Object.keys(b).forEach(function (k) { store.setItem(k, b[k]); }); }
function dump(store) { return CS.collect(store); }

/* ---------------------------------------------------------------------------------------------------- whitelist, sum, score */
test('what is synced and what never is (entitlements, session, ids, device settings, :prev copies)', function (t) {
  ['pe_save_v1', 'pe_save_v1:sum', 'pe_save_v1:roam', 'pe_save_v1:roam:sum', 'pe_save_v1:s12', 'pe_roam_v1', 'pe_world_v1', 'pe_banner_v1', 'pe_camp_sco', 'pe_camp_hyw_fra', 'pe_camp_diff', 'pe_level_unlocked', 'pe_diff', 'pe_mmr_local', 'pe_last_camp', 'pe_civ', 'pe_tutorial_done', 'pe_king_prefs']
    .forEach(function (k) { t.ok(CS.isSynced(k), k + ' synced'); });
  ['pe_civ_owned', 'pe_civ_paid', 'pe_cfg', 'pe_sess', 'pe_iid', 'pe_tel', 'pe_telforce', 'pe_ref_cred', 'pe_ref_pending', 'pe_ret_sess', 'pe_v2_m', 'pe_notify_mail', 'pe_push_on', 'pe_lang', 'pe_vol_sfx', 'pe_vol_music', 'pe_muted', 'pe_music',
    'pe_review_ts', 'pe_first', 'pe_first_run', 'pe_world', 'pe_ow_return', 'pe_level_next', 'pe_wins', 'pe_save_v1:prev', 'pe_save_v1:roam:prev', 'pe_save_v1:s3:prev', 'pe_cs_state', 'pe_cs_ring', 'pe_cs_b_ab12', 'pe_king', 'pe_king_treasury', 'pe_silver', 'pe_silver_balance', 'pe_owned_items', 'pe_entitlement', 'pe_ent_token', 'pe_relics_owned', 'pe_king_token', 'x', '', null, 42]
    .forEach(function (k) { t.no(CS.isSynced(k), String(k) + ' NOT synced'); });
});
test('collect() takes only synced keys; the sum ignores insertion order and changes with any byte', function (t) {
  var a = new Store(), b = new Store(), w = world({ villages: 2 });
  put(a, w); a.setItem('pe_civ_owned', 'ita,por'); a.setItem('pe_sess', '{"t":"x"}'); a.setItem('pe_save_v1:roam:prev', 'old');
  Object.keys(w).reverse().forEach(function (k) { b.setItem(k, w[k]); });
  t.deep(Object.keys(dump(a)).sort(), Object.keys(w).sort(), 'only the synced keys');
  t.eq(CS.sumOf(dump(a)), CS.sumOf(dump(b)), 'order independent');
  b.setItem('pe_save_v1:roam', b.getItem('pe_save_v1:roam') + '!'); t.ne(CS.sumOf(dump(a)), CS.sumOf(dump(b)));
});
test('hasProgress: a fresh install with only the banner / settings has none; a world, a campaign mission or an unlocked level is progress', function (t) {
  t.no(CS.hasProgress({})); t.no(CS.hasProgress({ pe_banner_v1: '{}', pe_tutorial_done: '1', pe_civ: 'sco', pe_diff: '{}', pe_camp_diff: '2/2' }));
  t.ok(CS.hasProgress(world())); t.ok(CS.hasProgress({ pe_camp_sco: '3' })); t.ok(CS.hasProgress({ pe_level_unlocked: '4' })); t.no(CS.hasProgress({ pe_level_unlocked: '1' }));
  t.ok(CS.hasProgress({ 'pe_save_v1': '{}' })); t.no(CS.hasProgress({ 'pe_save_v1:sum': '{}' }));
});
test('scoreOf: kingdoms, age, minutes, villages, relics, campaign progress and the saved time come from the existing keys', function (t) {
  var s = CS.scoreOf(world({ subs: 2, age: 3, mins: 125, villages: 3, relics: 4, camp: 6, at: 123456 }));
  t.eq(s.k, 3, 'own realm + 2 subjugated'); t.eq(s.a, 3); t.eq(s.m, 125); t.eq(s.v, 3); t.eq(s.r, 4); t.eq(s.c, 6); t.eq(s.at, 123456); t.ok(s.s > 0);
  var e = CS.scoreOf({}); t.eq(e.k, 0); t.eq(e.a, 0); t.eq(e.v, 0);
  var bad = CS.scoreOf({ pe_roam_v1: '{nope', 'pe_save_v1:roam:sum': 'x' }); t.eq(bad.a, 0, 'corrupt sidecars do not throw');
});
test('regression: any lower age / kingdoms / relics / campaign / villages, or a quarter less time played, is reported', function (t) {
  var hi = CS.scoreOf(world({ subs: 2, age: 3, mins: 120, relics: 3, camp: 5, villages: 2 }));
  t.deep(CS.regression(hi, hi), []);
  t.deep(CS.regression(hi, CS.scoreOf(world({ subs: 1, age: 3, mins: 120, relics: 3, camp: 5, villages: 2 }))), ['kingdoms']);
  var r = CS.regression(hi, CS.scoreOf(world({ age: 2, mins: 20, relics: 0, camp: 0 })));
  ['age', 'kingdoms', 'relics', 'campaign', 'villages', 'time'].forEach(function (x) { t.ok(r.indexOf(x) >= 0, x); });
  t.deep(CS.regression(CS.scoreOf(world({ mins: 3 })), CS.scoreOf(world({ mins: 1 }))), [], 'a few minutes are never a regression');
  t.deep(CS.regression(null, hi), []);
});

test('king economy contract (docs/KING_ECONOMY.md 11-12): loadout / discovery / deadlines travel in pe_king_prefs; a restore merges recoverUntil = max(local, cloud), never shortens a cooldown, discovery only grows; silver, ownership, the treasury cache and tokens never travel', function (t) {
  var m = CS.mergeKingPrefs;
  var out = JSON.parse(m(JSON.stringify({ recoverUntil: 900, recoverUntilWall: 5000, loadout: { crown: 'a' }, disc: { r1: true, r2: true }, seen: ['x'] }), JSON.stringify({ recoverUntil: 100, recoverUntilWall: 9000, loadout: { crown: 'b' }, disc: { r1: true, r3: true }, seen: ['y'] })));
  t.eq(out.recoverUntil, 900, 'the longer local cooldown wins'); t.eq(out.recoverUntilWall, 9000, 'and the longer cloud wall-clock deadline wins'); t.eq(out.loadout.crown, 'b', 'preferences follow the cloud');
  t.deep(out.disc, { r1: true, r2: true, r3: true }, 'discovery flags are the union'); t.deep(out.seen.sort(), ['x', 'y']);
  t.eq(m('garbage', '{"a":1}'), '{"a":1}', 'unknown shapes: the cloud value'); t.eq(m('{"recoverUntil":5}', 'nope'), 'nope');
  var s = new Store(); s.setItem('pe_king_prefs', JSON.stringify({ recoverUntil: 900 })); s.setItem('pe_save_v1:roam', 'local' + 'z'.repeat(50));
  var cloud = new Cloud(), A = new Device(cloud); put(A.store, world({ tag: 'A', mins: 99 })); A.store.setItem('pe_king_prefs', JSON.stringify({ recoverUntil: 100, loadout: { crown: 'cloud' } }));
  var B = new Device(cloud, { store: s });
  return A.e.sync({}).then(function () { return B.e.sync({}); }).then(function () { return B.e.resolve('cloud'); }).then(function (r) {
    t.ok(r.ok); var got = JSON.parse(s.getItem('pe_king_prefs')); t.eq(got.recoverUntil, 900, 'restoring an older cloud save did not shorten the cooldown'); t.eq(got.loadout.crown, 'cloud');
  });
});

/* ---------------------------------------------------------------------------------------------------- envelope */
function meta(o) { return Object.assign({ saveId: 'S1', deviceId: 'D1', rev: 1, parentRev: 0, parentSum: '', now: 5, app: 't' }, o || {}); }
test('envelope: build then open round-trips the bundle; the checksum and the sum cover it', async function (t) {
  var b = world({ villages: 2, relics: 2 }), r = await CS.build(b, meta(), codec, CS.C.CAP);
  t.ok(r.ok); t.eq(r.env.fmt, 'oecs'); t.eq(r.env.v, 1); t.eq(r.env.rev, 1); t.eq(r.env.score.v, 2); t.eq(r.env.enc, 'z:'); t.eq(r.env.n, r.env.payload.length); t.eq(r.str.length <= CS.C.CAP, true);
  var o = await CS.open(r.str, codec); t.ok(o.ok); t.deep(o.bundle, b); t.eq(o.env.saveId, 'S1');
  t.eq(r.env.updatedAt, 5, 'updatedAt is carried for display');
});
test('envelope: every kind of damage is rejected without throwing (truncated, flipped byte, wrong fields, wrong sum, foreign key, newer format, empty)', async function (t) {
  var r = await CS.build(world(), meta(), codec, CS.C.CAP), s = r.str, env = JSON.parse(s);
  async function bad(x, why) { var o = await CS.open(x, codec); t.eq(o.ok, false, why); return o.reason; }
  t.eq(await bad(s.slice(0, s.length - 40), 'truncated string'), 'corrupt:json');
  t.eq(await bad('', 'empty'), 'empty'); t.eq(await bad(null, 'null'), 'empty'); t.eq(await bad('{"a":1}', 'foreign json'), 'corrupt:format');
  var e2 = JSON.parse(s); e2.payload = e2.payload.slice(0, -4) + 'AAAA'; t.eq(await bad(JSON.stringify(e2), 'flipped payload'), 'corrupt:checksum');
  var e3 = JSON.parse(s); e3.payload = e3.payload.slice(0, 20); t.eq(await bad(JSON.stringify(e3), 'cut payload'), 'corrupt:checksum');
  var e4 = JSON.parse(s); delete e4.saveId; t.eq(await bad(JSON.stringify(e4), 'missing field'), 'corrupt:fields');
  var e5 = JSON.parse(s); e5.sum = 'deadbeef.1'; t.eq(await bad(JSON.stringify(e5), 'wrong sum'), 'corrupt:sum');
  var e6 = JSON.parse(s); e6.v = 2; t.eq(await bad(JSON.stringify(e6), 'newer format'), 'newer-format');
  var e7 = JSON.parse(s); e7.rev = 0; t.eq(await bad(JSON.stringify(e7), 'rev 0'), 'corrupt:fields');
  var evil = await CS.build({ pe_civ_owned: 'ita', 'pe_save_v1:roam': 'x' }, meta(), codec, CS.C.CAP);   /* an entitlement key inside a payload is refused, whoever wrote it */
  t.eq(await bad(evil.str, 'entitlement key in payload'), 'corrupt:keys');
  var nz = JSON.parse(s); nz.payload = 'j:{"a":'; nz.n = nz.payload.length; nz.ck = CS.fnv(nz.payload); t.eq(await bad(JSON.stringify(nz), 'valid checksum, broken payload'), 'corrupt:unpack');
});
test('size caps: over the cap the Continue skirmish slot is dropped first, then village slots (biggest first); the world and sidecar never; a world that alone is too big refuses', async function (t) {
  var rnd = 1; function noise(n) { var s = ''; while (s.length < n) { rnd = (rnd * 1103515245 + 12345) & 0x7fffffff; s += rnd.toString(36); } return s.slice(0, n); }
  var b = world({ villages: 0 }); b['pe_save_v1'] = noise(3000); b['pe_save_v1:sum'] = '{}';
  b['pe_save_v1:s1'] = noise(3000); b['pe_save_v1:s1:sum'] = '{}'; b['pe_save_v1:s2'] = noise(9000); b['pe_save_v1:s2:sum'] = '{}';
  var full = await CS.build(b, meta(), codec, 1e9), cap = full.str.length;
  var r1 = await CS.build(b, meta(), codec, cap - 500); t.ok(r1.ok); t.deep(r1.env.dropped.sort(), ['pe_save_v1', 'pe_save_v1:sum']); t.ok(r1.str.length <= cap - 500);
  var r2 = await CS.build(b, meta(), codec, cap - 4500); t.ok(r2.ok); t.ok(r2.env.dropped.indexOf('pe_save_v1:s2') >= 0, 'biggest village dropped first'); t.ok(r2.env.dropped.indexOf('pe_save_v1:roam') < 0);
  var o = await CS.open(r2.str, codec); t.ok(o.ok, 'a partial envelope still verifies'); t.ok(!('pe_save_v1:s2' in o.bundle));
  var r3 = await CS.build(b, meta(), codec, 200); t.eq(r3.ok, false); t.eq(r3.reason, 'too-big');
  var huge = world({ size: 3000000 }); var r4 = await CS.build(huge, meta(), { pack: function (o) { return Promise.resolve('j:' + JSON.stringify(o)); }, unpack: codec.unpack }, CS.C.CAP);
  t.eq(r4.ok, false, 'a huge save over the 900 KB cap refuses instead of uploading a broken blob'); t.eq(r4.reason, 'too-big');
});
test('the cap keeps every envelope under the 1 MB iCloud key-value value limit', function (t) { t.lt(CS.C.CAP, 1024 * 1024); t.lt(CS.C.CAP_BOTH, 1024 * 1024); t.ge(CS.C.CAP, 900 * 1024); });

/* ---------------------------------------------------------------------------------------------------- compare */
function L(has, sum, o) { return { has: has, sum: sum, score: CS.scoreOf(world(o)) }; }
function Cl(rev, sum, o, id, anc) { return { saveId: id || 'S', rev: rev, sum: sum, score: CS.scoreOf(world(o)), anc: anc || [] }; }
function B(rev, csum, lsum, id, anc) { return { saveId: id || 'S', rev: rev, csum: csum, lsum: lsum, anc: anc || [] }; }
test('compare: the decision table (ancestry decides, not the counter)', function (t) {
  var a = function (l, c, b, f) { return CS.compare(l, c, b, f).action; };
  t.eq(a(L(true, 'x'), null, null), 'push', 'cloud empty, we have progress'); t.eq(a(L(false, ''), null, null), 'none');
  t.eq(a(L(true, 'x'), Cl(3, 'x'), null), 'adopt', 'identical content: just remember it');
  t.eq(a(L(true, 'x'), Cl(5, 'x'), B(5, 'x', 'stale')), 'same', 'identical content already at this version: in sync, not adopted again even with a stale base sum');
  t.eq(a(L(true, 'x'), Cl(3, 'c'), null), 'fork', 'two devices that never met: never merge silently');
  t.eq(a(L(true, 'x'), Cl(3, 'c', 0, 'OTHER'), B(2, 'c0', 'x0')), 'fork', 'different lineage');
  t.eq(a(L(true, 'l1'), Cl(5, 'c5'), B(5, 'c5', 'l0')), 'push', 'cloud unchanged, local changed');
  t.eq(a(L(true, 'l0'), Cl(5, 'c5'), B(5, 'c5', 'l0')), 'same', 'nothing changed anywhere');
  t.eq(a(L(true, 'l0'), Cl(6, 'c6', 0, 'S', [[5, 'c5']]), B(5, 'c5', 'l0')), 'pull', 'cloud grew out of our base, local untouched');
  t.eq(a(L(true, 'l0'), Cl(9, 'c9', 0, 'S', [[8, 'c8'], [7, 'c7'], [6, 'c6'], [5, 'c5']]), B(5, 'c5', 'l0')), 'pull', 'several revisions ahead, ancestry still reaches our base');
  t.eq(a(L(true, 'l1'), Cl(6, 'c6', 0, 'S', [[5, 'c5']]), B(5, 'c5', 'l0')), 'fork', 'both advanced from rev 5');
  t.eq(a(L(true, 'l1'), Cl(5, 'cX'), B(5, 'c5', 'l0')), 'fork', 'same rev, different content (two devices wrote rev 5)');
  t.eq(a(L(true, 'l0'), Cl(5, 'cX'), B(5, 'c5', 'l0')), 'fork', 'same rev, different content, even when we changed nothing (our own write was merged away): ask, do not overwrite');
  t.eq(a(L(true, 'l0'), Cl(7, 'c7', 0, 'S', [[6, "c6'"], [5, 'c5']]), B(6, 'c6', 'l0', 'S', [[5, 'c5']])), 'fork', 'a HIGHER revision on a branch that does not contain our base is a fork, not a pull');
  t.eq(a(L(true, 'l0'), Cl(3, 'c3x', 0, 'S', [[2, 'c2']]), B(5, 'c5', 'l0', 'S', [[4, 'c4'], [3, 'c3'], [2, 'c2']])), 'fork', 'a LOWER revision that is not one of our ancestors is a fork, not lag');
  t.eq(a(L(true, 'l0'), Cl(4, 'c4', 0, 'S', [[3, 'c3']]), B(5, 'c5', 'l0', 'S', [[4, 'c4'], [3, 'c3']])), 'wait', 'cloud shows our own ancestor: iCloud lag, do nothing');
  t.eq(a(L(true, 'l1'), Cl(4, 'c4', 0, 'S', [[3, 'c3']]), B(5, 'c5', 'l0', 'S', [[4, 'c4'], [3, 'c3']])), 'push', 'cloud is our own ancestor and we changed: ours is the newest');
  t.eq(a(L(false, ''), Cl(5, 'c5'), null), 'restore', 'empty device, cloud has a kingdom (reinstall / new device)');
  t.eq(a(L(false, ''), Cl(6, 'c6'), B(5, 'c5', 'l0')), 'restore');
  t.eq(a(L(false, ''), Cl(5, 'c5'), B(5, 'c5', 'l0')), 'hold', 'the player cleared the world: do not upload the emptiness, do not resurrect it');
  var rg = CS.compare(L(true, 'l1', { age: 2, mins: 5 }), Cl(5, 'c5', { age: 3, subs: 2, mins: 90 }), B(5, 'c5', 'l0'));
  t.eq(rg.action, 'hold'); t.eq(rg.why, 'regression'); t.ok(rg.regress.indexOf('age') >= 0 && rg.regress.indexOf('kingdoms') >= 0);
  t.eq(a(L(true, 'l1', { age: 2 }), Cl(5, 'c5', { age: 3 }), B(5, 'c5', 'l0'), true), 'push', 'forced after the player asked for it');
  var pl = CS.compare(L(true, 'l0', { age: 3, subs: 2 }), Cl(6, 'c6', { age: 2 }, 'S', [[5, 'c5']]), B(5, 'c5', 'l0')); t.eq(pl.action, 'pull'); t.ok(pl.regress.length > 0, 'a pull that goes backwards carries the warning');
});
test('compare: ordering uses the revision counter only; the wall clock never appears (updatedAt is not an input)', function (t) {
  t.eq(CS.compare.length, 4); var s = String(CS.compare); t.no(/updatedAt|Date\.now|\.at\b/.test(s), 'compare() reads no time');
  var c1 = Cl(6, 'c6', 0, 'S', [[5, 'c5']]); c1.at = 1; var c2 = Cl(6, 'c6', 0, 'S', [[5, 'c5']]); c2.at = 9e15;
  t.deep(CS.compare(L(true, 'l0'), c1, B(5, 'c5', 'l0')), CS.compare(L(true, 'l0'), c2, B(5, 'c5', 'l0')));
});

/* ---------------------------------------------------------------------------------------------------- ring */
test('ring: at most 5 versions + 2 safety copies + 2 kept; the oldest of a kind goes first; size aware; the new entry survives', function (t) {
  var l = [], ev = [], i;
  for (i = 1; i <= 8; i++) { var r = CS.ringAdd(l, { id: 'v' + i, kind: 'v', rev: i, at: i, size: 100 }); l = r.list; ev = ev.concat(r.evicted.map(function (e) { return e.id; })); }
  t.eq(l.length, 5); t.deep(l.map(function (e) { return e.id; }), ['v4', 'v5', 'v6', 'v7', 'v8']); t.deep(ev, ['v1', 'v2', 'v3']);
  for (i = 1; i <= 3; i++) l = CS.ringAdd(l, { id: 'p' + i, kind: 'pre', rev: i, at: i, size: 100 }).list;
  t.eq(l.filter(function (e) { return e.kind === 'pre'; }).length, 2); t.eq(l.filter(function (e) { return e.kind === 'v'; }).length, 5, 'safety copies do not evict versions');
  var big = CS.ringAdd(l, { id: 'v9', kind: 'v', rev: 9, at: 9, size: 1700 * 1024 }); t.ok(big.list.some(function (e) { return e.id === 'v9'; }), 'the newest survives'); t.ok(big.evicted.length >= 3, 'older versions made room');
  t.ok(big.list.some(function (e) { return e.kind === 'pre'; }), 'a safety copy is kept');
  var dup = CS.ringAdd([{ id: 'a', kind: 'v', size: 1 }], { id: 'a', kind: 'v', size: 2 }); t.eq(dup.list.length, 1, 'same id replaces');
});
test('ring thinning: a version is kept when the last is 30 minutes old or a milestone (age, kingdoms, relics, villages, campaign) changed', function (t) {
  var s = CS.scoreOf(world({ age: 2 })), last = { at: 1000, score: s };
  t.ok(CS.shouldRing(null, s, 5)); t.no(CS.shouldRing(last, s, 1000 + 60e3)); t.ok(CS.shouldRing(last, s, 1000 + 31 * 60e3));
  t.ok(CS.shouldRing(last, CS.scoreOf(world({ age: 3 })), 1001)); t.ok(CS.shouldRing(last, CS.scoreOf(world({ relics: 1 })), 1001)); t.ok(CS.shouldRing(last, CS.scoreOf(world({ subs: 1 })), 1001));
  t.no(CS.shouldRing(last, CS.scoreOf(world({ age: 2, mins: 40 })), 1001), 'minutes alone do not');
});

/* ---------------------------------------------------------------------------------------------------- engine: two devices, one cloud */
async function pair() { var cloud = new Cloud(), A = new Device(cloud), B = new Device(cloud); return { cloud: cloud, A: A, B: B }; }
test('device A saves, device B (empty) is offered the kingdom and restores it; entitlements and settings did not travel', async function (t) {
  var p = await pair(), w = world({ age: 3, mins: 90, subs: 1, relics: 2, villages: 1, camp: 4 });
  put(p.A.store, w); p.A.store.setItem('pe_civ_owned', 'ita'); p.A.store.setItem('pe_vol_sfx', '30'); p.A.store.setItem('pe_banner_v1', '{"bg":"azure"}');
  var r = await p.A.e.sync({}); t.eq(r.action, 'push'); t.eq(r.rev, 1); t.eq(p.A.e.state().status, 'synced'); t.ok(p.cloud.kv.env);
  var r2 = await p.B.e.sync({ auto: true }); t.eq(r2.action, 'restore'); var st = p.B.e.state(); t.eq(st.status, 'restore-available'); t.eq(st.prompt.kind, 'restore'); t.eq(st.prompt.cloud.score.a, 3);
  t.eq(p.B.store.getItem('pe_save_v1:roam'), null, 'nothing is applied before the player agrees');
  var rr = await p.B.e.resolve('restore'); t.ok(rr.ok); t.ok(rr.reload);
  var got = dump(p.B.store); t.deep(got, dump(p.A.store), 'same synced keys on B'); t.eq(p.B.store.getItem('pe_civ_owned'), null, 'entitlement flag not synced'); t.eq(p.B.store.getItem('pe_vol_sfx'), null, 'device setting not synced');
  t.ok(p.B.e.isPending(), 'a restored state waits for its reload'); t.no(JSON.parse(p.B.store.getItem('pe_cs_state')).pendingReload, 'and the flag is NOT persisted: it cannot survive the reload'); t.eq(p.B.e.state().base.rev, 1);
  p.B.e = p.B.mk(); t.no(p.B.e.isPending(), 'after the reload (a new engine over the same store) saving is allowed again');
  var r3 = await p.B.e.sync({}); t.eq(r3.action, 'same', 'in sync afterwards'); t.eq(p.B.e.state().base.lsum, CS.sumOf(dump(p.B.store)), 'the base sum tracks this device');
});
test('reinstall: empty local with a cloud copy restores; declining is remembered for that version, and a newer cloud version asks again', async function (t) {
  var p = await pair(); put(p.A.store, world({ mins: 30 })); await p.A.e.sync({});
  var fresh = new Device(p.cloud); await fresh.e.sync({ auto: true }); t.eq(fresh.e.state().prompt.kind, 'restore');
  await fresh.e.resolve('later'); t.ok(fresh.e.state().declined); t.eq(dump(fresh.store)['pe_save_v1:roam'], undefined, 'declined: still empty, never uploaded an empty state');
  var before = JSON.parse(p.cloud.kv.env).rev; await fresh.e.sync({}); t.eq(JSON.parse(p.cloud.kv.env).rev, before, 'an empty device never uploads');
  t.eq(fresh.e.state().status, 'restore-available');
  put(p.A.store, world({ mins: 60, tag: 'b' })); await p.A.e.sync({});
  await fresh.e.sync({ auto: true }); t.eq(fresh.e.state().prompt.kind, 'restore'); t.eq(fresh.e.state().prompt.ask, true);
});
test('offline edits on BOTH devices, then reconnect: the first to reach the cloud wins the cloud, the second sees a conflict and nothing is overwritten', async function (t) {
  var p = await pair(); var base = world({ mins: 40, tag: 'base' }); put(p.A.store, base); put(p.B.store, base);
  await p.A.e.sync({}); await p.B.e.sync({}); t.eq(p.B.e.state().status, 'synced', 'B adopted the identical state'); t.eq(p.B.e.state().base.rev, 1);
  p.cloud.online = false; put(p.A.store, world({ mins: 80, age: 3, tag: 'A' })); put(p.B.store, world({ mins: 60, age: 2, subs: 1, tag: 'B' }));
  t.eq((await p.A.e.sync({})).why, 'offline'); t.eq(p.A.e.state().status, 'offline'); t.eq((await p.B.e.sync({})).why, 'offline');
  t.eq(p.A.store.getItem('pe_save_v1:roam').slice(0, 5), 'ROAMA', 'local copies are untouched while offline');
  p.cloud.online = true; var ra = await p.A.e.sync({}); t.eq(ra.action, 'push'); t.eq(ra.rev, 2);
  var cloudAfterA = p.cloud.kv.env;
  var rb = await p.B.e.sync({}); t.eq(rb.action, 'fork'); var s = p.B.e.state(); t.eq(s.status, 'conflict'); t.eq(s.prompt.kind, 'conflict');
  t.eq(s.prompt.local.score.k, 2); t.eq(s.prompt.cloud.score.a, 3, 'both sides are described'); t.eq(p.cloud.kv.env, cloudAfterA, 'B did NOT overwrite the cloud'); t.eq(p.B.store.getItem('pe_save_v1:roam').slice(0, 5), 'ROAMB', 'B did NOT lose its own progress');
  /* a second sync while the conflict is open stays a conflict, still no change */
  await p.B.e.sync({}); t.eq(p.B.e.state().status, 'conflict'); t.eq(p.cloud.kv.env, cloudAfterA);
});
test('conflict -> "Use cloud": the local state goes to the ring first, then the cloud copy is applied; B is in sync; the local copy can be restored from the backup list', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'base' })); put(p.B.store, world({ tag: 'base' })); await p.A.e.sync({}); await p.B.e.sync({});
  put(p.A.store, world({ mins: 80, tag: 'A' })); put(p.B.store, world({ mins: 60, tag: 'B' })); await p.A.e.sync({}); await p.B.e.sync({});
  t.eq(p.B.e.state().status, 'conflict'); var localB = dump(p.B.store);
  var r = await p.B.e.resolve('cloud'); t.ok(r.ok); t.eq(p.B.store.getItem('pe_save_v1:roam').slice(0, 5), 'ROAMA');
  var bs = p.B.e.backups(); var pre = bs.filter(function (e) { return e.kind === 'pre'; }); t.eq(pre.length, 1, 'a pre-overwrite safety copy exists'); t.eq(pre[0].score.m, 60);
  p.B.e.reload(); var rb = await p.B.e.restoreBackup(pre[0].id); t.ok(rb.ok); t.deep(dump(p.B.store), localB, 'restoring the safety copy brings back exactly what B had');
  t.eq(p.B.e.backups().filter(function (e) { return e.kind === 'pre'; }).length, 2, 'and the state it replaced is now a safety copy too');
});
test('conflict -> "Use this device": B uploads on top of the cloud (lineage kept, rev +1), the previous cloud version stays as env_prev, A then pulls B', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'base' })); put(p.B.store, world({ tag: 'base' })); await p.A.e.sync({}); await p.B.e.sync({});
  put(p.A.store, world({ mins: 80, tag: 'A' })); put(p.B.store, world({ mins: 60, tag: 'B' })); await p.A.e.sync({}); await p.B.e.sync({});
  var r = await p.B.e.resolve('local'); t.ok(r.ok); var env = JSON.parse(p.cloud.kv.env); t.eq(env.rev, 3); t.eq(env.parentRev, 2); t.ok(env.parentSum);
  var prev = JSON.parse(p.cloud.kv.env_prev); t.eq(prev.rev, 2, 'previous cloud version kept'); t.eq(p.B.e.state().status, 'synced'); t.eq(p.B.e.state().prompt, null);
  var ra = await p.A.e.sync({ auto: true }); t.eq(ra.action, 'pull'); t.ok(ra.applied, 'A (unchanged, at the title screen) takes it'); t.eq(p.A.store.getItem('pe_save_v1:roam').slice(0, 5), 'ROAMB'); t.eq(p.A.reloads, 1);
  t.eq(p.A.e.backups().filter(function (e) { return e.kind === 'pre'; }).length, 1, "A's replaced state is in A's ring");
});
test('conflict -> "Keep both": the cloud side is kept as a backup entry, this device continues and uploads; nothing is lost on either side', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'base' })); put(p.B.store, world({ tag: 'base' })); await p.A.e.sync({}); await p.B.e.sync({});
  put(p.A.store, world({ mins: 80, tag: 'A' })); put(p.B.store, world({ mins: 60, tag: 'B' })); await p.A.e.sync({}); await p.B.e.sync({});
  var r = await p.B.e.resolve('both'); t.ok(r.ok); var kept = p.B.e.backups().filter(function (e) { return e.kind === 'kept'; }); t.eq(kept.length, 1); t.eq(kept[0].score.m, 80);
  t.eq(p.B.store.getItem('pe_save_v1:roam').slice(0, 5), 'ROAMB'); t.eq(JSON.parse(p.cloud.kv.env).rev, 3);
  var rb = await p.B.e.restoreBackup(kept[0].id); t.ok(rb.ok); t.eq(p.B.store.getItem('pe_save_v1:roam').slice(0, 5), 'ROAMA', "A's kingdom can be opened from the list");
});
test('"Decide later" keeps the conflict open and changes nothing; the prompt comes back', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'base' })); put(p.B.store, world({ tag: 'base' })); await p.A.e.sync({}); await p.B.e.sync({});
  put(p.A.store, world({ tag: 'A', mins: 50 })); put(p.B.store, world({ tag: 'B', mins: 50 })); await p.A.e.sync({}); await p.B.e.sync({});
  var env = p.cloud.kv.env; await p.B.e.resolve('later'); t.eq(p.B.e.state().status, 'conflict'); t.eq(p.cloud.kv.env, env);
  await p.B.e.sync({ auto: true }); t.eq(p.B.e.state().prompt.kind, 'conflict', 'asked again on the next sync');
});
test('regression: a device with LESS progress than the cloud copy is not uploaded; "Upload anyway" is the player\'s explicit choice', async function (t) {
  var p = await pair(); put(p.A.store, world({ age: 3, subs: 2, mins: 200, relics: 3, tag: 'big' })); await p.A.e.sync({}); await p.B.e.sync({ auto: true }); await p.B.e.resolve('restore');
  /* B resigns the world and starts a tiny one */
  put(p.B.store, world({ age: 2, mins: 4, tag: 'new' })); var env = p.cloud.kv.env;
  var r = await p.B.e.sync({}); t.eq(r.action, 'hold'); t.eq(p.B.e.state().status, 'hold'); t.ok(p.B.e.state().prompt.regress.indexOf('age') >= 0); t.eq(p.cloud.kv.env, env, 'the cloud still has the big kingdom');
  var r2 = await p.B.e.resolve('local'); t.ok(r2.ok); t.eq(JSON.parse(p.cloud.kv.env).rev, 2); t.eq(JSON.parse(p.cloud.kv.env_prev).rev, 1, 'and the big one is still one version back');
});
test('clearing the world on purpose (resign) does not upload the emptiness and does not silently resurrect it either', async function (t) {
  var p = await pair(); put(p.A.store, world({ mins: 50 })); await p.A.e.sync({}); var env = p.cloud.kv.env;
  ['pe_save_v1:roam', 'pe_save_v1:roam:sum', 'pe_roam_v1'].forEach(function (k) { p.A.store.removeItem(k); });
  var r = await p.A.e.sync({ auto: true }); t.eq(r.action, 'hold'); t.eq(p.cloud.kv.env, env); t.eq(p.A.store.getItem('pe_save_v1:roam'), null);
});
test('corrupt cloud blobs: a damaged env falls back to env_prev; both damaged = treated as empty, a device with progress repairs it; a damaged blob is never applied', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'one', mins: 10 })); await p.A.e.sync({}); put(p.A.store, world({ tag: 'two', mins: 20 })); await p.A.e.sync({});
  t.eq(JSON.parse(p.cloud.kv.env).rev, 2); t.eq(JSON.parse(p.cloud.kv.env_prev).rev, 1);
  p.cloud.kv.env = p.cloud.kv.env.slice(0, 300);
  var fresh = new Device(p.cloud); var r = await fresh.e.sync({ auto: true }); t.eq(r.action, 'restore'); t.eq(fresh.e.state().prompt.cloud.rev, 1, 'offered the previous good version');
  await fresh.e.resolve('restore'); t.eq(fresh.store.getItem('pe_save_v1:roam').slice(0, 7), 'ROAMone');
  var rp = await p.A.e.sync({}); t.eq(rp.action, 'push', 'the device that has the progress repairs the cloud'); t.ok((await CS.open(p.cloud.kv.env, codec)).ok);
  p.cloud.kv.env = 'garbage'; p.cloud.kv.env_prev = '{"fmt":"oecs"'; var f2 = new Device(p.cloud); var r2 = await f2.e.sync({ auto: true }); t.eq(r2.action, 'none'); t.eq(f2.store.length >= 0 && f2.store.getItem('pe_save_v1:roam'), null, 'nothing applied');
});
test('a newer envelope format (a newer app wrote it) is left alone: no upload, no apply, a status that says update the app', async function (t) {
  var p = await pair(); put(p.A.store, world()); await p.A.e.sync({}); var e = JSON.parse(p.cloud.kv.env); e.v = 9; p.cloud.kv.env = JSON.stringify(e); var env = p.cloud.kv.env;
  put(p.A.store, world({ mins: 99 })); var r = await p.A.e.sync({}); t.eq(r.why, 'newer-format'); t.eq(p.A.e.state().status, 'update-app'); t.eq(p.cloud.kv.env, env);
});
test('a cloud copy is NEVER applied without a safety copy: when the ring cannot be written the restore aborts and the device is untouched', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'A', mins: 90 })); await p.A.e.sync({});
  var B = new Device(p.cloud, { store: new Store({ failPrefix: 'pe_cs_b_' }) }); put(B.store, world({ tag: 'B', mins: 10 }));
  await B.e.sync({}); t.eq(B.e.state().status, 'conflict'); var mine = dump(B.store);
  var r = await B.e.resolve('cloud'); t.eq(r.ok, false); t.eq(r.reason, 'no-safety-copy'); t.deep(dump(B.store), mine, 'untouched'); t.no(B.e.isPending());
});
test('a write that fails halfway rolls the device back to what it had', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'A', mins: 90, villages: 2 })); await p.A.e.sync({});
  var bs = new Store(); var B = new Device(p.cloud, { store: bs }); put(B.store, world({ tag: 'B', mins: 10 })); await B.e.sync({}); var mine = dump(B.store);
  var n = 0, orig = bs.setItem; bs.setItem = function (k, v) { if (/^pe_save_v1:s1$/.test(k)) throw new Error('QuotaExceededError'); return orig.call(bs, k, v); };
  var r = await B.e.resolve('cloud'); t.eq(r.ok, false); t.eq(r.reason, 'write-failed'); bs.setItem = orig; t.deep(dump(bs), mine, 'rolled back');
});
test('a cloud save that the game cannot load (validateSave) is refused before anything is written', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'A', mins: 90 })); await p.A.e.sync({});
  var B = new Device(p.cloud, { validateSave: function (s) { return /ROAMA/.test(s) ? 'checksum' : null; } });
  await B.e.sync({ auto: true }); var r = await B.e.resolve('restore'); t.eq(r.ok, false); t.eq(r.reason, 'invalid-save:checksum'); t.eq(B.store.getItem('pe_save_v1:roam'), null);
});
test('ordering never reads the clock: skewed, equal and backwards device clocks give the same decisions', async function (t) {
  var p = await pair(); p.A.t = 5e12; p.B.t = 1e9; put(p.A.store, world({ tag: 'A', mins: 30 })); await p.A.e.sync({});
  p.A.t = 1; put(p.A.store, world({ tag: 'A2', mins: 40 })); var r = await p.A.e.sync({}); t.eq(r.rev, 2, 'a clock that went backwards still produces the next revision');
  var rb = await p.B.e.sync({ auto: true }); t.eq(rb.action, 'restore'); await p.B.e.resolve('restore');
  p.B.t = 9e15; put(p.B.store, world({ tag: 'B3', mins: 50 })); var rb2 = await p.B.e.sync({}); t.eq(rb2.action, 'push'); t.eq(rb2.rev, 3, 'a far-future clock does not win anything');
  p.A.t = 2; var ra = await p.A.e.sync({ auto: true }); t.eq(ra.action, 'pull');
});
test('automatic pull only at the title screen and only when this device is unchanged and the cloud is not worse; during a match it waits as a prompt', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'A', mins: 30 })); await p.A.e.sync({}); var B = new Device(p.cloud, { safe: false }); put(B.store, world({ tag: 'A', mins: 30 })); await B.e.sync({});
  put(p.A.store, world({ tag: 'A2', mins: 60 })); await p.A.e.sync({});
  var r = await B.e.sync({ auto: true }); t.eq(r.action, 'pull'); t.no(r.applied, 'mid-match: not applied'); t.eq(B.e.state().status, 'pull-available'); t.eq(B.store.getItem('pe_save_v1:roam').slice(0, 5), 'ROAMA');
  B.safe = true; var r2 = await B.e.sync({ auto: true }); t.ok(r2.applied, 'at the title screen: applied'); t.eq(B.reloads, 1);
  /* a worse cloud copy is not applied automatically */
  var C2 = new Device(p.cloud, { safe: true }); await C2.e.sync({ auto: true }); await C2.e.resolve('restore');
  put(p.A.store, world({ tag: 'A3', mins: 5, age: 2 })); p.A.e.state().force = true; await p.A.e.sync({});
  var r3 = await C2.e.sync({ auto: true }); t.eq(r3.action, 'pull'); t.no(r3.applied, 'regressing pull needs the player'); t.ok(C2.e.state().prompt.regress.length > 0);
});
test('the previous cloud version is rotated into env_prev; when both would not fit the 1 MB store, the data is kept and the previous version is not', async function (t) {
  var p = await pair(), rnd = 7; function noise(n) { var s = ''; while (s.length < n) { rnd = (rnd * 1103515245 + 12345) & 0x7fffffff; s += rnd.toString(36); } return s.slice(0, n); }
  var plain = { pack: function (o) { return Promise.resolve('j:' + JSON.stringify(o)); }, unpack: function (s) { return Promise.resolve(JSON.parse(s.slice(2))); } };
  var A = new Device(p.cloud); A.e = CS.createEngine({ store: A.store, adapter: p.cloud.adapter(), codec: plain, now: function () { return 1; }, rand: rand, safeToReload: function () { return true; }, reload: function () { } });
  var w = world(); w['pe_save_v1:roam'] = noise(300 * 1024); put(A.store, w); await A.e.sync({}); t.ok(!p.cloud.kv.env_prev, 'first upload: no previous');
  w['pe_save_v1:roam'] = noise(310 * 1024); put(A.store, w); await A.e.sync({}); t.ok(p.cloud.kv.env_prev, 'small enough: previous kept'); t.lt(p.cloud.kv.env.length + p.cloud.kv.env_prev.length, 1024 * 1024);
  w['pe_save_v1:roam'] = noise(700 * 1024); put(A.store, w); await A.e.sync({}); t.ok(!p.cloud.kv.env_prev, 'too big for both: previous dropped, data kept'); t.eq(JSON.parse(p.cloud.kv.env).rev, 3); t.lt(p.cloud.kv.env.length, 1024 * 1024);
});
test('an over-cap save does not upload (status too-big); a cloud quota refusal is reported, not retried in a loop, and local data is untouched', async function (t) {
  var p = await pair(), A = p.A; var big = world(); var rnd = 3; var s = ''; while (s.length < 2.4 * 1024 * 1024) { rnd = (rnd * 1103515245 + 12345) & 0x7fffffff; s += rnd.toString(36); } big['pe_save_v1:roam'] = s; put(A.store, big);
  var plain = { pack: function (o) { return Promise.resolve('j:' + JSON.stringify(o)); }, unpack: function (x) { return Promise.resolve(JSON.parse(x.slice(2))); } };
  A.e = CS.createEngine({ store: A.store, adapter: p.cloud.adapter(), codec: plain, now: function () { return 1; }, rand: rand, safeToReload: function () { return true; }, reload: function () { } });
  var r = await A.e.sync({}); t.eq(r.reason, 'too-big'); t.eq(A.e.state().status, 'too-big'); t.eq(p.cloud.writes.length, 0);
  var B = new Device(p.cloud); put(B.store, world()); p.cloud.quota = 10; var r2 = await B.e.sync({}); t.eq(r2.ok, false); t.eq(B.e.state().status, 'too-big'); t.eq(B.store.getItem('pe_save_v1:roam').slice(0, 4), 'ROAM');
});
test('signed out of iCloud: key-value writes still work locally, so the engine saves and says "sign in to sync"; a bridge that says unavailable uploads nothing and changes nothing', async function (t) {
  var p = await pair(); p.cloud.signedIn = false; put(p.A.store, world()); var r = await p.A.e.sync({}); t.eq(r.action, 'push'); t.eq(p.A.e.state().signedIn, false); t.eq(p.A.e.state().status, 'synced');
  p.cloud.signedIn = true; await p.A.e.sync({}); t.eq(p.A.e.state().signedIn, true);
  var q = await pair(); q.cloud.available = false; put(q.A.store, world()); var r2 = await q.A.e.sync({}); t.eq(r2.why, 'adapter-unavailable'); t.eq(q.A.e.state().status, 'needs-signin'); t.eq(q.cloud.writes.length, 0);
});
test('state survives a restart (device id, lineage, base) and a reinstall (store wiped) starts a new device id', async function (t) {
  var p = await pair(); put(p.A.store, world()); await p.A.e.sync({}); var id = p.A.e.state().deviceId, base = JSON.stringify(p.A.e.state().base);
  var again = p.A.mk(); t.eq(again.state().deviceId, id); t.eq(JSON.stringify(again.state().base), base);
  var wiped = new Device(p.cloud); t.ne(wiped.e.state().deviceId, id); t.eq(wiped.e.state().base, null);
});
test('single flight: overlapping sync() calls run one after another, never two uploads at once', async function (t) {
  var p = await pair(); put(p.A.store, world()); var rs = await Promise.all([p.A.e.sync({}), p.A.e.sync({}), p.A.e.sync({})]);
  t.eq(p.cloud.writes.filter(function (k) { return k === 'env'; }).length, 1, 'one upload'); t.eq(JSON.parse(p.cloud.kv.env).rev, 1);
});
test('no adapter (the browser) = a status, no throw, no storage writes besides the state key', async function (t) {
  var d = new Device(null); put(d.store, world()); var before = JSON.stringify(dump(d.store)); var r = await d.e.sync({}); t.eq(r.why, 'no-adapter'); t.eq(d.e.state().status, 'unavailable'); t.eq(JSON.stringify(dump(d.store)), before);
});
test('loads without a DOM; with a page but no cloud bridge (a phone without iCloud, or the browser) it starts nothing and writes no key', async function (t) {
  var bare = H.makeContext({ dom: false, engine: false });
  t.doesNotThrow(function () { H.load(bare, 'cloudsave.js'); }, 'no document: the file loads and returns');
  t.eq(H.ev(bare, 'typeof PE_CLOUD'), 'undefined', 'no runtime surface without a document');

  var page = H.makeContext({});   /* a browser-like document, flag on, no oecloud handler and no OEAndroidCloud */
  H.ev(page, 'var PE_CFG={flag:function(n){return n==="cloud_save"},onChange:function(){},ready:function(){return Promise.resolve()}};');
  H.load(page, 'cloudsave.js');
  t.eq(H.ev(page, 'typeof PE_CLOUD'), 'object', 'the page gets its API object');
  t.eq(H.ev(page, 'PE_CLOUD.adapter'), null, 'no bridge: no adapter');
  t.eq(H.ev(page, 'PE_CLOUD.engine'), null, 'no bridge: no engine and no timer');
  var r = await H.ev(page, 'PE_CLOUD.sync({})'); t.eq(r.why, 'off');
  t.eq(H.ev(page, 'localStorage.getItem("pe_cs_state")'), null, 'no state key written when there is no bridge');
  t.eq(H.ev(page, 'document.getElementById("csOv")'), null, 'no card built');
});


/* ---------------------------------------------------------------------------------------------------- the real iCloud key-value behaviour: local replicas merged later, last writer wins */
test('iCloud merge, equal revisions: both offline devices "sync" rev 2 into their own replica; after the merge one of them holds the other\'s rev 2 and BOTH ask, nobody is overwritten', async function (t) {
  var cloud = new Cloud({ replicas: true }), A = new Device(cloud, { name: 'A' }), B = new Device(cloud, { name: 'B' });
  put(A.store, world({ tag: 'base', mins: 30 })); await A.e.sync({}); cloud.merge(); put(B.store, world({ tag: 'base', mins: 30 })); await B.e.sync({}); t.eq(B.e.state().base.rev, 1);
  put(A.store, world({ tag: 'A', mins: 70 })); put(B.store, world({ tag: 'B', mins: 60 }));
  t.eq((await A.e.sync({})).action, 'push'); t.eq((await B.e.sync({})).action, 'push'); t.eq(A.e.state().status, 'synced', 'each replica accepted its own write'); t.eq(B.e.state().status, 'synced');
  cloud.merge();   /* B wrote last: its rev 2 wins the key everywhere */
  var ra = await A.e.sync({ auto: true }); t.eq(ra.action, 'fork', 'A is not dirty, but its rev 2 is not the cloud rev 2: no silent pull over it'); t.eq(A.e.state().status, 'conflict');
  t.eq(A.store.getItem('pe_save_v1:roam').slice(0, 5), 'ROAMA', "A's kingdom is untouched"); t.eq(A.reloads, 0);
  t.eq((await B.e.sync({})).action, 'same', 'B holds the winning head');
  var r = await A.e.resolve('both'); t.ok(r.ok); t.eq(A.e.backups().filter(function (e) { return e.kind === 'kept'; })[0].score.m, 60, "B's kingdom is kept in A's list");
  t.eq(JSON.parse(cloud.reps.A.kv.env).rev, 3);
});
test('iCloud merge, UNEQUAL revisions, both orders: the device on the shorter branch is never pulled over silently and the device on the longer branch never pushes over the other', async function (t) {
  for (var winner of ['long', 'short']) {
    var cloud = new Cloud({ replicas: true }), A = new Device(cloud, { name: 'A' + winner }), B = new Device(cloud, { name: 'B' + winner });
    put(A.store, world({ tag: 'base', mins: 30 })); await A.e.sync({}); cloud.merge(); put(B.store, world({ tag: 'base', mins: 30 })); await B.e.sync({});
    put(A.store, world({ tag: 'A2', mins: 50 })); await A.e.sync({}); put(A.store, world({ tag: 'A3', mins: 70 })); await A.e.sync({}); t.eq(A.e.state().base.rev, 3);   /* A: rev 2 then 3 */
    put(B.store, world({ tag: 'B2', mins: 60 })); await B.e.sync({}); t.eq(B.e.state().base.rev, 2);                                                                         /* B: rev 2' */
    if (winner === 'long') { cloud.reps['B' + winner].at.env = 0; cloud.reps['B' + winner].at.env_prev = 0; } else { cloud.reps['A' + winner].at.env = 0; cloud.reps['A' + winner].at.env_prev = 0; }
    cloud.merge();
    var head = JSON.parse(cloud.reps['A' + winner].kv.env).rev, ra = await A.e.sync({ auto: true }), rb = await B.e.sync({ auto: true });
    if (winner === 'long') { t.eq(head, 3); t.eq(ra.action, 'same'); t.eq(rb.action, 'fork', 'B (rev 2\', unchanged) must not be pulled to A\'s rev 3 without asking'); t.eq(B.store.getItem('pe_save_v1:roam').slice(0, 6), 'ROAMB2'.slice(0, 6)); t.eq(B.reloads, 0); }
    else { t.eq(head, 2); t.eq(rb.action, 'same'); t.eq(ra.action, 'fork', 'A (rev 3, unchanged) must not be treated as "cloud lag" and pushed over B\'s branch'); t.eq(A.store.getItem('pe_save_v1:roam').slice(0, 6), 'ROAMA3'.slice(0, 6)); t.eq(A.e.state().status, 'conflict'); }
    var loser = winner === 'long' ? B : A, w = winner === 'long' ? A : B; t.eq(w.e.state().status, 'synced');
    t.eq((await loser.e.sync({})).action, 'fork', 'still a conflict on the next try'); t.eq(loser.e.state().status, 'conflict');
  }
});
test('iCloud lag: an older value delivered late (our own ancestor) is waited out, then a real change is pushed on our own line (parent = our base, not the old cloud head)', async function (t) {
  var cloud = new Cloud({ replicas: true }), A = new Device(cloud, { name: 'A' }); put(A.store, world({ tag: 'one', mins: 10 })); await A.e.sync({}); var rev1 = cloud.reps.A.kv.env;
  put(A.store, world({ tag: 'two', mins: 20 })); await A.e.sync({}); t.eq(A.e.state().base.rev, 2);
  cloud.reps.A.kv.env = rev1;   /* the local replica momentarily shows the older head */
  t.eq((await A.e.sync({})).action, 'wait');
  put(A.store, world({ tag: 'three', mins: 30 })); var r = await A.e.sync({}); t.eq(r.action, 'push'); t.eq(r.rev, 3); var env = JSON.parse(cloud.reps.A.kv.env); t.eq(env.parentRev, 2, 'continues OUR line'); t.deep(env.anc[0].map(String), ['2', A.e.state().base.anc[0][1]]);
});
test('ancestry is bounded (32 pairs) and a long absence ends in a question, not in a silent overwrite', async function (t) {
  var p = await pair(); put(p.A.store, world({ tag: 'b', mins: 10 })); await p.A.e.sync({}); var B = new Device(p.cloud); await B.e.sync({ auto: true }); await B.e.resolve('restore'); B.e = B.mk();
  for (var i = 0; i < 40; i++) { put(p.A.store, world({ tag: 'a' + i, mins: 10 + i })); await p.A.e.sync({}); }
  var env = JSON.parse(p.cloud.kv.env); t.eq(env.rev, 41); t.eq(env.anc.length, 32); t.eq(env.anc[0][0], 40);
  var r = await B.e.sync({ auto: true }); t.eq(r.action, 'fork', 'B was away for more revisions than the ancestry holds: it asks (nothing is lost either way)'); t.eq(B.reloads, 0);
});

H.run();
