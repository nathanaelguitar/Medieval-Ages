import w, { toRows, toFeedback, toNotify } from './src/index.js';
import assert from 'node:assert/strict';
const good = { iid: 'a1b2c3d4e5f60718', sid: 'xyz', plat: 'ios', day: 1, w: 844, h: 390, dpr: 3,
  ev: [{ e: 'tut', t: 5000, p: { i: 3, d: 14 } }, { e: 'bg', t: 9000, p: { st: 'tut3', lv: 1, t: 61 } }, { e: 'evil', t: 1, p: {} }] };
const pts = toRows(good);
assert.equal(pts.length, 2); assert.equal(pts[0][5], 'tut'); assert.equal(pts[0][11], 14); assert.equal(pts[1][7], 'tut3');
assert.equal(toRows({ iid: 'nope', ev: good.ev }).length, 0);
const written = [];
const r = await w.fetch(new Request('https://x/', { method: 'POST', body: JSON.stringify(good) }), { DB: { prepare: () => ({ bind: (...a) => a }), batch: async rs => written.push(...rs) } });
assert.equal(r.status, 204); assert.equal(written.length, 2);
assert.equal((await w.fetch(new Request('https://x/', { method: 'POST', body: 'x'.repeat(9000) }), {})).status, 413);
const fb = toFeedback({ iid: 'a1b2c3d4e5f60718', plat: 'ios', rating: 2, tags: ['Intro too long', 'evil'], msg: 'x'.repeat(900), src: 'pause', lv: 1, started: true });
assert.equal(fb[4], 2); assert.equal(fb[5], 'Intro too long'); assert.equal(fb[6].length, 500); assert.equal(fb[9], 1);
assert.equal(toFeedback({ iid: 'a1b2c3d4e5f60718' }), null); assert.equal(toFeedback({ iid: 'bad', rating: 5 }), null);
const stmts = [];
const db = { prepare: (q) => ({ bind: (...a) => ({ first: async () => ({ n: 0 }), run: async () => stmts.push([q, a]) }) }) };
const rf = await w.fetch(new Request('https://x/feedback', { method: 'POST', body: JSON.stringify({ iid: 'a1b2c3d4e5f60718', rating: 3, msg: 'hi' }) }), { DB: db });
assert.equal(rf.status, 204); assert.equal(stmts.length, 1); assert.match(stmts[0][0], /INSERT INTO feedback/);
const full = { prepare: () => ({ bind: () => ({ first: async () => ({ n: 5 }), run: async () => assert.fail('over limit') }) }) };
assert.equal((await w.fetch(new Request('https://x/feedback', { method: 'POST', body: JSON.stringify({ iid: 'a1b2c3d4e5f60718', rating: 3 }) }), { DB: full })).status, 204);
console.log('worker ok');
{ const n = toNotify({ email: ' A@B.com ', on: 1, plat: 'web', lang: 'es-MX' });
  assert.deepEqual(n, { email: 'a@b.com', on: 1, plat: 'web', lang: 'es-MX', consent: 'legacy-v1', src: '' });
  assert.equal(toNotify({ email: 'nope' }), null); assert.equal(toNotify({}), null); }
console.log('notify ok');
// ---- phase 1: retention events, remote config, consent record ----
import { RETENTION_EVENTS, cleanRetention } from './src/events.js';
import { CONFIG_DEFAULTS, buildConfig } from './src/config.js';
import { admin } from './src/admin.js';
const IID = 'a1b2c3d4e5f60718';
const ev = (e, p) => toRows({ iid: IID, sid: 's', plat: 'ios', v: '1.3', day: 2, ev: [{ e, t: 5, p }] });
// every defined event is accepted with a valid payload and rejected (dropped) with an invalid one
const valid = { first_launch: {}, session_return: { st: '2-3' }, mode_selected: { st: 'world' }, first_match_started: { st: 'tutorial' },
  first_match_completed: { st: 'win', x: 'campaign', t: 312 }, review_prompt_shown: { st: 'campaign' }, newsletter_subscribed: { st: 'settings' },
  push_permission: { st: 'declined' }, referral_link_shared: { st: 'copy' }, referral_verified: { lv: 3 }, dlc_reward_earned: { st: 'civ_spain' },
  dlc_reward_redeemed: { st: 'civ_spain' }, promo_shown: { st: 'referral', x: 'b' }, promo_dismissed: { st: 'referral', x: 'invite' }, invite_button_tapped: { st: 'promo' } };
assert.deepEqual(Object.keys(valid).sort(), Object.keys(RETENTION_EVENTS).sort(), 'test covers every defined event');
for (const [e, p] of Object.entries(valid)) { const r = ev(e, p); assert.equal(r.length, 1, e); assert.equal(r[0][5], e); }
assert.equal(ev('first_match_completed', { st: 'win', x: 'campaign', t: 312 })[0][7], 'win');
assert.equal(ev('first_match_completed', { st: 'win', x: 'campaign', t: 312 })[0][10], 312);   // seconds land in the gt column
assert.equal(ev('referral_verified', { lv: 3 })[0][9], 3);
const bad = { session_return: { st: 'tomorrow' }, mode_selected: { st: 'campaign; DROP TABLE events' }, first_match_completed: { st: 'win' }, push_permission: { st: 'yes' },
  dlc_reward_earned: { st: 'Civ Spain!' }, first_launch: { st: 'x' }, invite_button_tapped: {}, promo_shown: { st: 'referral', x: 'c' } };
for (const [e, p] of Object.entries(bad)) assert.equal(ev(e, p).length, 0, 'rejects ' + e);
assert.equal(ev('not_an_event', {}).length, 0);
assert.equal(cleanRetention('start', {}), undefined);   // legacy events keep their old path
assert.equal(ev('first_launch', { st: '', evil: 'pii@x.com' })[0][7], '');   // unknown payload keys never reach a column
assert.equal(ev('mode_selected', { st: 'skirmish', email: 'pii@x.com' })[0].some((v) => String(v).includes('@')), false);
// config: defaults, D1 overrides with type checks, the new features are OFF
assert.equal(CONFIG_DEFAULTS.referral_ui, false); assert.equal(CONFIG_DEFAULTS.referral_promo_card, false); assert.equal(CONFIG_DEFAULTS.notify_prompt, false);
assert.equal(CONFIG_DEFAULTS.push_ui, false); assert.equal(CONFIG_DEFAULTS.store_ui, false);
assert.deepEqual(buildConfig([]), CONFIG_DEFAULTS);
{ const c = buildConfig([{ k: 'referral_ui', v: '1' }, { k: 'review_min_gap_days', v: '45' }, { k: 'push_ui', v: 'maybe' }, { k: 'review_prompt', v: 0 }, { k: 'evil', v: 1 }, { k: 'review_max_per_year', v: -3 }]);
  assert.equal(c.referral_ui, true); assert.equal(c.review_min_gap_days, 45); assert.equal(c.push_ui, false); assert.equal(c.review_prompt, false); assert.equal('evil' in c, false); assert.equal(c.review_max_per_year, 3); }
{ const rr = await w.fetch(new Request('https://x/v1/config'), { DB: { prepare: () => ({ all: async () => ({ results: [{ k: 'store_ui', v: 'true' }] }) }) } });
  assert.equal(rr.status, 200); assert.match(rr.headers.get('cache-control'), /max-age=300/); assert.equal(rr.headers.get('access-control-allow-origin'), '*');
  const j = await rr.json(); assert.equal(j.store_ui, true); assert.equal(j.referral_ui, false); }
{ const rr = await w.fetch(new Request('https://x/v1/config'), { DB: { prepare: () => { throw new Error('no such table: config'); } } });   // not migrated: defaults, never an error
  assert.equal(rr.status, 200); assert.deepEqual(await rr.json(), CONFIG_DEFAULTS); }
assert.equal((await w.fetch(new Request('https://x/v1/config', { method: 'POST', body: '{}' }), { DB: db })).status, 204);   // only GET serves the config
// notify: consent version + source recorded; an unmigrated database falls back to the old insert
{ const sql = [];
  const d = { prepare: (q) => ({ bind: (...a) => ({ run: async () => { sql.push([q, a]); } }) }) };
  const rn = await w.fetch(new Request('https://x/notify', { method: 'POST', body: JSON.stringify({ email: 'P@Q.com', on: 1, plat: 'ios', lang: 'es', consent: 'updates-v1', src: 'settings' }) }), { DB: d });
  assert.equal(rn.status, 204); assert.match(sql[0][0], /consent_v/); assert.deepEqual(sql[0][1], ['p@q.com', 'ios', 'es', 'updates-v1', 'settings']);
  const old = []; let first = true;
  const d2 = { prepare: (q) => ({ bind: (...a) => ({ run: async () => { if (first) { first = false; throw new Error('no such column: consent_v'); } old.push([q, a]); } }) }) };
  assert.equal((await w.fetch(new Request('https://x/notify', { method: 'POST', body: JSON.stringify({ email: 'p@q.com', on: 1 }) }), { DB: d2 })).status, 204);
  assert.doesNotMatch(old[0][0], /consent_v/);
  assert.equal(toNotify({ email: 'a@b.com', on: 1, consent: 'DROP TABLE;' }).consent, 'legacy-v1'); }
// admin: the page lists every defined event and the data query covers them
{ const pg = await (await admin(new Request('https://x/admin'), {}, '/admin')).text();
  for (const e of Object.keys(RETENTION_EVENTS)) assert.ok(pg.includes(e), 'dashboard names ' + e);
  const qs = []; const dd = { prepare: (q) => { qs.push(q); return q; }, batch: async (a) => a.map(() => ({ results: [] })) };
  const rd = await admin(new Request('https://x/admin/data', { method: 'POST', headers: { 'x-key': 'k' } }), { ADMIN_KEY: 'k', DB: dd }, '/admin/data');
  assert.equal(rd.status, 200); assert.ok(qs.some((q) => q.includes("first_match_completed") && q.includes('GROUP BY e, st, x'))); }
console.log('phase 1 ok');
// ---- no regressions: the v1.1 API contract (baseline 22215d8e^) is unchanged ----
{ const OLD = ['open', 'start', 'tut', 'tut_end', 'end', 'camp_end', 'bg', 'err', 'intro', 'fb_open', 'first', 'camp_start', 'menu', 'contact', 'order'];
  const pl = { open: {}, start: { lv: 1, tut: false, civ: 'spa', foe: 'fra' }, tut: { i: 3, d: 14 }, tut_end: { skip: 1, t: 90 }, end: { win: 1, lv: 2, t: 300, r: false },
    camp_end: { win: 0, c: 'scot', m: 1, s: 'sco', t: 99 }, bg: { st: 'tut3', lv: 1, t: 61 }, err: { m: 'TypeError: x is undefined '.repeat(5), l: '1:2' }, intro: { st: 'skip' },
    fb_open: { s: 'pause' }, first: { st: 'hit' }, camp_start: { c: 'scot', m: 1, s: 'sco' }, menu: { st: 'camp' }, contact: { st: 'x' }, order: { t: 12, m: 1, c: 'sk' } };
  assert.deepEqual(Object.keys(pl).sort(), [...OLD].sort());
  for (const e of OLD) { const r = ev(e, pl[e]); assert.equal(r.length, 1, 'legacy event still accepted: ' + e); assert.equal(r[0][5], e); }
  // golden columns: [iid,sid,plat,ver,day,e,ms,st,x,lv,gt,dwell,w,h,dpr]
  assert.deepEqual(ev('start', pl.start)[0].slice(5), ['start', 5, 'spa', 'fra', 1, 0, 0, 0, 0, 0]);
  assert.deepEqual(ev('tut', pl.tut)[0].slice(5, 12), ['tut', 5, '3', '', 0, 0, 14]);
  assert.deepEqual(ev('camp_end', pl.camp_end)[0].slice(5, 11), ['camp_end', 5, '0', 'scot', 0, 99]);
  assert.deepEqual(ev('bg', pl.bg)[0].slice(5, 11), ['bg', 5, 'tut3', '', 1, 61]);
  const er = ev('err', pl.err)[0]; assert.equal(er[7], pl.err.m.slice(0, 400)); assert.equal(er[8], '1:2');   // error telemetry keeps the whole message and line
  assert.equal(ev('menu', pl.menu)[0][7], 'camp');
  // /feedback: rating 0-5 is stored as before, unknown reasons dropped
  const f = toFeedback({ iid: IID, plat: 'ios', ver: '1.1', day: 1, rating: 5, tags: ['Boring', 'x'], msg: 'm', src: 'end', lv: 2, started: true, tut: false });
  assert.equal(f[4], 5); assert.equal(f[5], 'Boring');
  assert.equal(toFeedback({ iid: IID, rating: 9 })[4], 5); assert.equal(toFeedback({ iid: IID, rating: 0, msg: 'w' })[4], 0);
  // /notify: the v1.1 body {email,on,plat,lang} is accepted (204), an unsubscribe deletes, a bad email is 400
  const calls = []; const d = { prepare: (q) => ({ bind: (...a) => ({ run: async () => { calls.push([q, a]); } }) }) };
  const post = (u, b) => w.fetch(new Request('https://x' + u, { method: 'POST', body: JSON.stringify(b) }), { DB: d });
  assert.equal((await post('/notify', { email: 'o@x.com', on: 1, plat: 'ios', lang: 'en' })).status, 204);
  assert.match(calls[0][0], /INSERT OR IGNORE INTO subscribers/); assert.deepEqual(calls[0][1].slice(0, 3), ['o@x.com', 'ios', 'en']);
  assert.equal((await post('/notify', { email: 'o@x.com', on: 0 })).status, 204); assert.match(calls[1][0], /DELETE FROM subscribers WHERE email/);
  assert.equal((await post('/notify', { email: 'nope', on: 1 })).status, 400);
  // GET / and the preflight still work; POST needs valid JSON, oversize is 413
  assert.equal((await w.fetch(new Request('https://x/'), {})).status, 200);
  const pre = await w.fetch(new Request('https://x/', { method: 'OPTIONS' }), {}); assert.equal(pre.status, 204); assert.match(pre.headers.get('access-control-allow-methods'), /POST/);
}
console.log('v1.1 contract ok');
// ---- Telemetry V2 (docs/TELEMETRY_V2.md): validation, sampling, kill switch, once-per-install guard, idempotent upserts, cost, purge, dashboard SQL ----
import { V2, BUCKETS, ARM_FLAGS, cleanV2, toV2, inSample, cohortOf, legacyMs } from './src/v2.js';
import { getCfg } from './src/index.js';
import fs from 'node:fs';
const NOW = Date.parse('2026-11-21T12:00:00Z');
const CFG = { ...CONFIG_DEFAULTS };
const v2b = (evs, o = {}) => ({ iid: IID, plat: 'ios', v: '1.4', day: 3, ev: evs.map(([e, p]) => ({ e, t: 1, p })), ...o });
const V2OK = { d_day: { lang: 'en' }, d_sess: { dur: 3, bm: 1 }, d_perf: { p50: 0, p95: 2, lf: 1, mem: 0, ld: 1, af: 0, dc: 1, os: 3, sc: 1 },
  d_snap: { mode: 'world', pop: 2, bld: 1, rs: 3, q: 1, rep: 0, atk: 1, map: 1, dip: 0, inp: 'ptr', snd: 'on' }, d_tutq: { step: 7 }, d_set: { s: 'sound', v: 'off' }, d_end: { mode: 'world', why: 'resign' },
  m_act: { tt: 1 }, m_match: { mode: 'skirm', dur: 2 }, m_wtap: {}, m_wciv: { civ: 'spa' }, m_wstart: { civ: 'spa' }, m_5min: { acts: 2 }, m_age: { age: 'castle', mins: 2 },
  m_raidw: { mins: 2 }, m_raido: { out: 'repelled', mins: 3 }, m_town: { st: 'plundered', mins: 3 }, m_monk: { st: 'monastery', mins: 3 }, m_army: { at: '10', army: 2 }, m_defeat: { why: 'stranded', ses: 1 } };
assert.deepEqual(Object.keys(V2OK).sort(), Object.keys(V2).sort(), 'test covers every v2 event');
for (const [e, p] of Object.entries(V2OK)) { assert.ok(cleanV2(e, p), 'valid ' + e); assert.ok(toV2(v2b([[e, p]]), CFG, NOW).length >= 1, 'statements for ' + e); }
// invalid payloads drop the event; unknown fields and strings that look like personal data never get through
for (const [e, p] of [['d_sess', { dur: 9, bm: 0 }], ['d_sess', { dur: 1.5, bm: 0 }], ['d_sess', { dur: '1', bm: 0 }], ['d_sess', { dur: 1 }], ['d_snap', { ...V2OK.d_snap, mode: 'x' }], ['m_wciv', { civ: 'a@b.com' }],
  ['m_wciv', { civ: 'Spa' }], ['d_tutq', { step: 41 }], ['d_tutq', { step: -1 }], ['d_set', { s: 'lang', v: 'on' }], ['m_age', { age: 'dark', mins: 1 }], ['d_day', { lang: 'fr' }], ['m_army', { at: '15', army: 1 }]])
  assert.equal(toV2(v2b([[e, p]]), CFG, NOW).length, 0, 'rejects ' + e + JSON.stringify(p));
assert.equal(cleanV2('d_day', { lang: 'en', a: 'x@y' }), null); assert.equal(cleanV2('d_day', { lang: 'en', a: '101' }).a, '101'); assert.equal(cleanV2('nope', {}), undefined);
{ const s = toV2(v2b([['d_day', { lang: 'en', email: 'pii@x.com', note: 'hello' }]]), CFG, NOW); assert.equal(JSON.stringify(s).includes('@'), false); assert.equal(JSON.stringify(s).includes('hello'), false); }
assert.equal(toV2({ ...v2b([['d_day', { lang: 'en' }]]), iid: 'nope' }, CFG, NOW).length, 0);
assert.equal(ev('d_day', { lang: 'en' }).length, 0, 'v2 names never take the v1 raw-row path');
// kill switch and sampling (the same install-id slice on both sides)
assert.equal(toV2(v2b([['d_day', { lang: 'en' }]]), { ...CFG, telemetry_v2: false }, NOW).length, 0);
assert.equal(toV2(v2b([['d_day', { lang: 'en' }]]), { ...CFG, telemetry_sample: 0 }, NOW).length, 0);
{ let n = 0; const N = 2000; for (let i = 0; i < N; i++) if (inSample(((i * 2654435761) >>> 0).toString(16).padStart(8, '0') + '00000000', 10)) n++; assert.ok(n > N * 0.07 && n < N * 0.13, 'sample 10% ~ ' + n); }
assert.equal(inSample('ffff000000000000', 100), true); assert.equal(inSample('0000000000000000', 0), false);
// shape: milestones = counter guard + raw row (two statements), counters coalesce inside one request
{ const s = toV2(v2b([['m_age', V2OK.m_age], ['m_age', V2OK.m_age], ['d_sess', V2OK.d_sess], ['d_sess', V2OK.d_sess], ['d_day', { lang: 'es' }]]), CFG, NOW);
  assert.equal(s.length, 2 + 1 + 1 + 1 /* ms pair, sess coalesced, dau, ret(day 3) */); assert.equal(s.filter((x) => /ON CONFLICT/.test(x[0])).length, 4);
  const sess = s.find((x) => x[1][1] === 'sess'); assert.deepEqual(sess[1], ['2026-11-21', 'sess', '3.1', 'ios', 2]);
  assert.equal(s.find((x) => x[1][1] === 'ret')[1][0], '2026-11-18', 'returns and milestones are keyed by the install cohort day'); assert.equal(cohortOf(NOW, 3), '2026-11-18'); }
// real SQLite: the migration, the guard and the upserts (node:sqlite; the D1 engine is SQLite)
let sqlite = null; try { sqlite = (await import('node:sqlite')).DatabaseSync; } catch { /* old node: the SQL part is skipped */ }
const mkdb = () => {
  const db = new sqlite(':memory:'); db.exec(fs.readFileSync(new URL('./schema.sql', import.meta.url), 'utf8')); db.exec(fs.readFileSync(new URL('./migrations/0003_v2.sql', import.meta.url), 'utf8')); assert.ok(db.prepare("SELECT 1 FROM sqlite_master WHERE name='ev_e'").get(), 'the v1 index ev_e is kept');
  db.exec(fs.readFileSync(new URL('./migrations/0003_v2.sql', import.meta.url), 'utf8'));   // idempotent: a second run changes nothing and does not fail
  const mk = (q, a = []) => ({ q, a, run: async () => { db.prepare(q).run(...a); }, all: async () => ({ results: db.prepare(q).all(...a).map((r) => ({ ...r })) }), first: async () => { const r = db.prepare(q).all(...a)[0]; return r ? { ...r } : null; } });
  return { raw: db, prepare: (q) => ({ bind: (...a) => mk(q, a), ...mk(q) }), batch: async (ss) => { db.exec('BEGIN'); try { const o = []; for (const s of ss) { if (/^\s*SELECT/i.test(s.q)) o.push({ results: db.prepare(s.q).all(...s.a).map((r) => ({ ...r })) }); else { await s.run(); o.push({ results: [] }); } } db.exec('COMMIT'); return o; } catch (e) { db.exec('ROLLBACK'); throw e; } } };
};
if (sqlite) {
  const post = (d, b) => w.fetch(new Request('https://x/', { method: 'POST', body: JSON.stringify(b) }), { DB: d });
  const D = mkdb(); const agg = () => D.raw.prepare('SELECT * FROM agg ORDER BY d,k,b,g').all(); const msr = () => D.raw.prepare('SELECT * FROM ms').all();
  const body = v2b([['m_age', V2OK.m_age], ['d_sess', V2OK.d_sess], ['d_day', { lang: 'en' }]]);
  assert.equal((await post(D, body)).status, 204);
  const a1 = JSON.stringify(agg()); assert.equal(msr().length, 1); assert.equal(msr()[0].e, 'm_age.castle');
  assert.equal(agg().find((r) => r.k === 'ms.age.castle').n, 1);
  // the same milestone sent again (a retry, a reinstalled-state replay): still ONE raw row and the cohort counter stays 1; counters add up
  await post(D, body);
  assert.equal(msr().length, 1); assert.equal(agg().find((r) => r.k === 'ms.age.castle').n, 1, 'once-per-install guard');
  assert.equal(agg().find((r) => r.k === 'sess').n, 2, 'counter events add up'); assert.equal(agg().find((r) => r.k === 'dau').n, 2);
  assert.equal(agg().length, JSON.parse(a1).length, 'no new keys: upserts, not inserts');
  // another install of the same cohort counts separately; castle and imperial are separate milestones of one install
  await post(D, { ...body, iid: 'b1b2c3d4e5f60718', ev: [...body.ev, { e: 'm_age', p: { age: 'imperial', mins: 4 } }] });
  assert.equal(agg().find((r) => r.k === 'ms.age.castle').n, 2); assert.equal(agg().find((r) => r.k === 'ms.age.imperial').n, 1); assert.equal(msr().length, 3);
  // v1 volume control: order/contact are milestones (once), the legacy sample and the always-kept error row
  const D2 = mkdb(); const ordB = (iid) => ({ iid, plat: 'ios', day: 0, ev: [{ e: 'order', t: 1, p: { t: 5 } }, { e: 'order', t: 9, p: { t: 9 } }, { e: 'open', t: 2, p: {} }, { e: 'err', t: 3, p: { m: 'boom', l: 2 } }] });
  await post(D2, ordB(IID)); await post(D2, ordB(IID));
  assert.equal(D2.raw.prepare("SELECT COUNT(*) n FROM events WHERE e='order'").get().n, 4, 'default: order stays a raw row per event, exactly as v1'); assert.equal(D2.raw.prepare("SELECT COUNT(*) n FROM ms").get().n, 0);
  assert.equal(D2.raw.prepare("SELECT COUNT(*) n FROM events WHERE e='open'").get().n, 2); assert.equal(D2.raw.prepare("SELECT COUNT(*) n FROM events WHERE e='err'").get().n, 2);
  const D2m = mkdb(); D2m.raw.prepare("INSERT INTO config (k,v) VALUES ('telemetry_legacy_ms','1')").run(); await post(D2m, ordB(IID)); await post(D2m, ordB(IID));
  assert.equal(D2m.raw.prepare("SELECT COUNT(*) n FROM events WHERE e='order'").get().n, 0, 'telemetry_legacy_ms=1 (opt-in): order is a once-per-install milestone'); assert.equal(D2m.raw.prepare("SELECT COUNT(*) n FROM ms WHERE e='order'").get().n, 1);
  assert.equal(D2m.raw.prepare("SELECT n FROM agg WHERE k='ms.order'").get().n, 1);
  const D4 = mkdb(); D4.raw.prepare("INSERT INTO config (k,v) VALUES ('telemetry_legacy_pct','0'), ('telemetry_legacy_ms','0')").run();
  await post(D4, ordB('c1b2c3d4e5f60718')); assert.equal(D4.raw.prepare("SELECT COUNT(*) n FROM events WHERE e IN ('order','open')").get().n, 0, 'legacy_pct 0: raw v1 rows stop'); assert.equal(D4.raw.prepare("SELECT COUNT(*) n FROM events WHERE e='err'").get().n, 1, 'errors always kept');
  const D5 = mkdb(); await post(D5, ordB('d1b2c3d4e5f60718')); assert.equal(D5.raw.prepare("SELECT COUNT(*) n FROM events WHERE e='order'").get().n, 2, 'default: v1 behaviour');
  // remote kill switch and sampling from the config table
  const D6 = mkdb(); D6.raw.prepare("INSERT INTO config (k,v) VALUES ('telemetry_v2','0')").run(); await post(D6, body); assert.equal(D6.raw.prepare('SELECT COUNT(*) n FROM agg').get().n, 0, 'telemetry_v2=0 stores nothing');
  const D7 = mkdb(); D7.raw.prepare("INSERT INTO config (k,v) VALUES ('telemetry_sample','0')").run(); await post(D7, { ...body, ev: [...body.ev, { e: 'open', t: 1, p: {} }, { e: 'err', t: 1, p: { m: 'x' } }] }); assert.equal(D7.raw.prepare('SELECT COUNT(*) n FROM agg').get().n + D7.raw.prepare('SELECT COUNT(*) n FROM events').get().n, 0, 'telemetry_sample=0 stores nothing, v1 included');
  // not migrated yet (no agg/ms): v1 rows still land, the request still succeeds
  const old = new sqlite(':memory:'); old.exec(fs.readFileSync(new URL('./schema.sql', import.meta.url), 'utf8').split('-- Telemetry V2')[0]);
  const Do = { prepare: (q) => ({ bind: (...a) => ({ q, a, run: async () => { old.prepare(q).run(...a); } }) }), batch: async (ss) => { for (const s of ss) await s.run(); return []; } };
  assert.equal((await post(Do, { ...body, ev: [...body.ev, { e: 'open', t: 1, p: {} }] })).status, 204); assert.equal(old.prepare("SELECT COUNT(*) n FROM events WHERE e='open'").get().n, 1);
  // cron purge: raw rows older than telemetry_raw_days go (events, ms); counters (agg) older than 400 days; recent rows stay
  const D8 = mkdb(); const old90 = Math.floor(Date.now() / 1000) - 400 * 86400, old100 = Math.floor(Date.now() / 1000) - 100 * 86400;
  D8.raw.prepare("INSERT INTO events (at,iid,e) VALUES (?,?,'open'), (?,?,'open'), (unixepoch(),?, 'open')").run(old90, IID, old100, IID, IID);
  D8.raw.prepare("INSERT INTO ms (iid,e,at) VALUES (?,'m_act',?), (?,'m_wtap',unixepoch())").run(IID, old90, IID);
  D8.raw.prepare("INSERT INTO agg (d,k,b,g,n) VALUES (date('now','-401 day'),'sess','1.0','ios',5), (date('now','-30 day'),'sess','1.0','ios',5)").run();
  await w.scheduled({}, { DB: D8 }); const c = (t) => D8.raw.prepare('SELECT COUNT(*) n FROM ' + t).get().n;
  assert.equal(c('events'), 2, 'v1 retention kept: only rows older than 365 days go (a 100-day-old row stays)'); assert.equal(c('ms'), 1); assert.equal(c('agg'), 1, 'purge: raw after 365 days, counters after 400');
  const D9 = mkdb(); D9.raw.prepare("INSERT INTO config (k,v) VALUES ('telemetry_raw_days','500')").run(); D9.raw.prepare("INSERT INTO events (at,iid,e) VALUES (?,?,'open')").run(old90, IID);
  await w.scheduled({}, { DB: D9 }); assert.equal(D9.raw.prepare('SELECT COUNT(*) n FROM events').get().n, 1, 'telemetry_raw_days from the config table');
  // dashboard: every v2 query is valid SQL against the real schema and returns what the cards read
  const D10 = mkdb(); for (let i = 0; i < 3; i++) await post(D10, { ...v2b(Object.entries(V2OK)), iid: ('e' + i).padEnd(16, '1'), day: 0 });
  await post(D10, { ...v2b([['d_day', { lang: 'en' }]]), iid: 'e0'.padEnd(16, '1'), day: 1 });
  D10.raw.exec("UPDATE agg SET d = date('now','-10 day') WHERE k IN ('ret') OR k LIKE 'ms.%'");
  const rd = await admin(new Request('https://x/admin/data', { method: 'POST', headers: { 'x-key': 'k' } }), { ADMIN_KEY: 'k', DB: D10 }, '/admin/data'); const dd = await rd.json();
  assert.equal(dd.v2ok, 1); assert.ok(dd.v2c.length > 5 && dd.v2m.length > 5); assert.equal(dd.v2r.length, 1); assert.equal(dd.v2r[0].b, '1'); assert.equal(dd.v2b.find((x) => x.b === '7').base, 3);
  assert.equal(dd.v2f.length, 0); assert.ok(dd.v2d.length >= 1);
  const old2 = await admin(new Request('https://x/admin/data', { method: 'POST', headers: { 'x-key': 'k' } }), { ADMIN_KEY: 'k', DB: { prepare: (q) => { if (/agg|FROM ms/.test(q)) throw new Error('no such table'); return q; }, batch: async (a) => { if (a.some((q) => /FROM agg|FROM ms/.test(String(q)))) throw new Error('no such table: agg'); return a.map(() => ({ results: [] })); } } }, '/admin/data');
  assert.equal((await old2.json()).v2ok, 0, 'dashboard without the v2 tables still serves the v1 cards');
  // COST: rows written by one typical active player-day (the figure docs/TELEMETRY_V2.md uses): statements that write a row
  const wr = (stmts) => stmts.length;
  const day = [['d_day', { lang: 'en' }], ['d_sess', V2OK.d_sess], ['d_sess', { dur: 2, bm: 0 }], ['d_sess', { dur: 4, bm: 1 }], ['d_perf', V2OK.d_perf], ['d_snap', V2OK.d_snap]];
  const returning = wr(toV2(v2b(day, { day: 8 }), CFG, NOW));   // a returning player (day 8: no ret key)
  assert.ok(returning <= 8, 'a returning player-day writes at most 8 rows: ' + returning);
  const fresh = wr(toV2(v2b([...day, ...Object.entries(V2OK).filter(([e]) => e.startsWith('m_'))], { day: 0 }), CFG, NOW));
  console.log('v2 cost: returning player-day ' + returning + ' rows, a new install that reaches every milestone ' + fresh + ' rows (v2 only)');
} else console.log('node:sqlite not available: SQL tests skipped');
assert.equal(CONFIG_DEFAULTS.telemetry_raw_days, 365); assert.equal(CONFIG_DEFAULTS.telemetry_legacy_ms, false); assert.equal(CONFIG_DEFAULTS.telemetry_legacy_pct, 100); assert.equal(CONFIG_DEFAULTS.telemetry_sample, 100);
assert.equal(ARM_FLAGS.length, 6); assert.ok(Object.values(BUCKETS).every((a) => a.every((l) => !l.includes('.'))), 'no "." inside a bucket label (b is dot-packed)');
assert.deepEqual(legacyMs(IID, 'order', { day: 0, plat: 'ios' }, NOW).map((x) => x[1][1] ?? x[1][1]), ['ms.order', 'order']);
console.log('telemetry v2 ok');
