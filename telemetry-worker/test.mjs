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
