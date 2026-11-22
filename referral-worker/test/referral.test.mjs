// Worker tests: node --no-warnings test/referral.test.mjs   (Node 22.13+; no dependencies, no network, no Cloudflare account)
import assert from 'node:assert/strict';
import { makeDB } from './d1shim.mjs';
import { handle } from '../src/index.js';
import { CODE_ALPHABET, netPrefix, DEFAULTS } from '../src/util.js';

let pass = 0;
const tests = [];
const test = (name, fn) => tests.push([name, fn]);
const DAY = 86400, T0 = 1_800_000_000;

function world({ enabled = true, rewardOn = true } = {}) {
  const db = makeDB();
  const env = { DB: db, ADMIN_KEY: 'k'.repeat(24), NET_PEPPER: 'test-pepper' };
  if (enabled) db.exec("UPDATE config SET v = '1' WHERE k = 'referral_enabled'");
  if (rewardOn) db.exec("UPDATE rewards SET enabled = 1 WHERE reward_id = 'civ_dlc_placeholder'");
  const call = async (method, path, body, o = {}) => {
    const headers = { 'content-type': 'application/json' };
    if (o.auth) headers.authorization = `Bearer ${o.auth.iid}.${o.auth.token}`;
    if (o.ip) headers['cf-connecting-ip'] = o.ip;
    if (o.key) headers['x-key'] = o.key;
    const res = await handle(new Request('https://x' + path, { method, headers, body: body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body) }), env, { now: o.now ?? T0 });
    let j = null; try { j = await res.clone().json(); } catch { /* 204 */ }
    return { s: res.status, j, res };
  };
  const reg = async (plat, ip, now = T0, extra = {}) => { const r = await call('POST', '/v1/install/register', { plat, ver: '1.3', ...extra }, { ip, now }); assert.equal(r.s, 201, JSON.stringify(r.j)); return r.j; };
  const me = (a, ip, now = T0) => call('GET', '/v1/referral/me', undefined, { auth: a, ip, now });
  const rows = (q, ...a) => db.raw.prepare(q).all(...a);
  // a whole recruit journey: register on its own network, redeem a code, play one full match, complete it
  const recruit = async (code, i, now, o = {}) => {
    const ip = o.ip || `20.${i}.0.${i}`; const a = await reg(o.plat || 'ios', ip, now);
    const r = await call('POST', '/v1/referral/redeem', { code }, { auth: a, ip, now: now + 5 }); if (r.s >= 400) return { a, r };
    const m = await call('POST', '/v1/match/start', { mode: 'campaign' }, { auth: a, ip, now: now + 20 });
    const c = await call('POST', '/v1/match/complete', { nonce: m.j.nonce, result: o.result || 'win', secs: o.secs ?? 260 }, { auth: a, ip, now: now + 20 + 260 });
    return { a, r, m, c };
  };
  return { db, env, call, reg, me, rows, recruit };
}

test('flag off: every game endpoint answers disabled and writes nothing', async () => {
  const w = world({ enabled: false });
  for (const [m, p] of [['POST', '/v1/install/register'], ['GET', '/v1/referral/me'], ['POST', '/v1/referral/redeem'], ['POST', '/v1/match/start'], ['POST', '/v1/match/complete'], ['GET', '/v1/entitlements'], ['POST', '/v1/entitlements/claim']]) {
    const r = await w.call(m, p, m === 'POST' ? { plat: 'ios' } : undefined);
    assert.equal(r.s, 403, p); assert.equal(r.j.error, 'disabled', p);
  }
  assert.equal(w.rows('SELECT * FROM installs').length, 0);
  const cfg = await w.call('GET', '/v1/referral/config'); assert.equal(cfg.j.enabled, false); assert.deepEqual(cfg.j.rewards, []);
  assert.equal(DEFAULTS.referral_enabled, 0);
});

test('migration ships a disabled placeholder reward and the flag off', async () => {
  const w = world({ enabled: false, rewardOn: false });
  const rw = w.rows('SELECT * FROM rewards'); assert.equal(rw.length, 1); assert.equal(rw[0].reward_id, 'civ_dlc_placeholder'); assert.equal(rw[0].enabled, 0);
  assert.equal(w.rows("SELECT v FROM config WHERE k = 'referral_enabled'")[0].v, '0');
  const on = world({ enabled: true, rewardOn: false }); assert.deepEqual((await on.call('GET', '/v1/referral/config')).j.rewards, [], 'a disabled reward is not shown');
});

test('register issues anonymous ids; the code is 8 unambiguous characters and stable', async () => {
  const w = world(); const a = await w.reg('ios', '1.2.3.4');
  assert.match(a.iid, /^[0-9a-f]{32}$/); assert.match(a.token, /^[0-9a-f]{64}$/);
  assert.notEqual(w.rows('SELECT token_hash FROM installs')[0].token_hash, a.token, 'the token is stored only as a hash');
  const m1 = (await w.me(a)).j, m2 = (await w.me(a)).j;
  assert.equal(m1.code.length, 8); for (const ch of m1.code) assert.ok(CODE_ALPHABET.includes(ch)); assert.ok(!/[01OILU]/.test(m1.code));
  assert.equal(m1.code, m2.code); assert.equal(m1.recruited, 0); assert.match(m1.link, /\/invite\/[A-Z0-9]{8}$/);
  assert.equal((await w.call('POST', '/v1/install/register', { plat: 'amiga' })).s, 400);
});

test('web installs get no code and never count', async () => {
  const w = world(); const ref = await w.reg('ios', '5.5.5.5'); const code = (await w.me(ref)).j.code;
  const web = await w.reg('web', '6.6.6.6'); assert.equal((await w.me(web)).j.eligible, false); assert.equal((await w.me(web)).j.code, undefined);
  assert.equal((await w.call('POST', '/v1/referral/redeem', { code }, { auth: web })).s, 403);
  assert.equal(w.rows('SELECT * FROM referral_codes').length, 1);
  const webRef = await w.reg('web', '7.7.7.7'); const wc = await w.call('POST', '/v1/referral/redeem', { code: 'ABCDEFGH' }, { auth: webRef }); assert.equal(wc.s, 403);
});

test('self-referral is blocked', async () => {
  const w = world(); const a = await w.reg('ios', '1.1.1.1'); const code = (await w.me(a)).j.code;
  const r = await w.call('POST', '/v1/referral/redeem', { code }, { auth: a }); assert.equal(r.s, 403); assert.equal(r.j.error, 'self_referral');
  assert.equal(w.rows('SELECT * FROM referrals').length, 0);
  assert.throws(() => w.db.raw.prepare("INSERT INTO referrals (recruit_iid, referrer_iid, code, redeemed_at, state) VALUES ('x','x','AAAAAAAA',1,'pending')").run(), /CHECK|FOREIGN|constraint/i, 'the schema forbids it too');
});

test('duplicate redeem is blocked, a retry of the same code is idempotent', async () => {
  const w = world(); const r1 = await w.reg('ios', '1.1.1.1'), r2 = await w.reg('android', '2.2.2.2'), n = await w.reg('ios', '3.3.3.3');
  const c1 = (await w.me(r1)).j.code, c2 = (await w.me(r2)).j.code;
  assert.equal((await w.call('POST', '/v1/referral/redeem', { code: c1 }, { auth: n, now: T0 + 1 })).s, 201);
  const again = await w.call('POST', '/v1/referral/redeem', { code: c1 }, { auth: n, now: T0 + 2 }); assert.equal(again.s, 200); assert.equal(again.j.already, true);
  const other = await w.call('POST', '/v1/referral/redeem', { code: c2 }, { auth: n, now: T0 + 3 }); assert.equal(other.s, 409); assert.equal(other.j.error, 'already_redeemed');
  assert.equal(w.rows('SELECT * FROM referrals').length, 1); assert.equal(w.rows('SELECT referrer_iid FROM referrals')[0].referrer_iid, r1.iid);
  assert.equal((await w.call('POST', '/v1/referral/redeem', { code: 'bad' }, { auth: n })).j.error, 'bad_code');
  assert.equal((await w.call('POST', '/v1/referral/redeem', { code: 'AAAAAAAA' }, { auth: n })).s, 404);
});

test('codes entered with spaces, dashes and lower case work', async () => {
  const w = world(); const r = await w.reg('ios', '1.1.1.1'), n = await w.reg('ios', '3.3.3.3'); const c = (await w.me(r)).j.code;
  assert.equal((await w.call('POST', '/v1/referral/redeem', { code: (c.slice(0, 4) + ' - ' + c.slice(4)).toLowerCase() }, { auth: n })).s, 201);
});

test('replayed nonce is blocked, and only one completion is recorded', async () => {
  const w = world(); const r = await w.reg('ios', '1.1.1.1'); const code = (await w.me(r)).j.code;
  const n = await w.reg('ios', '9.9.9.9'); await w.call('POST', '/v1/referral/redeem', { code }, { auth: n, now: T0 + 1 });
  const m = await w.call('POST', '/v1/match/start', { mode: 'skirmish' }, { auth: n, now: T0 + 10 });
  const body = { nonce: m.j.nonce, result: 'win', secs: 260 };
  const c1 = await w.call('POST', '/v1/match/complete', body, { auth: n, now: T0 + 270 }); assert.equal(c1.s, 200);
  const c2 = await w.call('POST', '/v1/match/complete', body, { auth: n, now: T0 + 300 }); assert.equal(c2.s, 409); assert.equal(c2.j.error, 'replayed');
  assert.equal(w.rows('SELECT * FROM matches WHERE completed_at IS NOT NULL').length, 1);
  const other = await w.reg('ios', '8.8.8.8');   // a nonce is also bound to its install
  assert.equal((await w.call('POST', '/v1/match/complete', { ...body }, { auth: other, now: T0 + 400 })).s, 404);
});

test('a match completed too fast is rejected (server clock), and the client clock is not trusted', async () => {
  const w = world(); const r = await w.reg('ios', '1.1.1.1'); const code = (await w.me(r)).j.code;
  const n = await w.reg('ios', '9.9.9.9'); await w.call('POST', '/v1/referral/redeem', { code }, { auth: n, now: T0 + 1 });
  const m = await w.call('POST', '/v1/match/start', { mode: 'campaign' }, { auth: n, now: T0 + 10 });
  const fast = await w.call('POST', '/v1/match/complete', { nonce: m.j.nonce, result: 'win', secs: 600 }, { auth: n, now: T0 + 10 + 179 });
  assert.equal(fast.s, 422); assert.equal(fast.j.error, 'too_fast');
  assert.equal(w.rows("SELECT state FROM referrals")[0].state, 'pending');
  const lie = await w.call('POST', '/v1/match/complete', { nonce: m.j.nonce, result: 'win', secs: 600 }, { auth: n, now: T0 + 10 + 200 }); assert.equal(lie.j.error, 'time_mismatch');
  const ok = await w.call('POST', '/v1/match/complete', { nonce: m.j.nonce, result: 'win', secs: 250 }, { auth: n, now: T0 + 10 + 250 }); assert.equal(ok.s, 200);
  assert.equal((await w.call('POST', '/v1/match/start', { mode: 'chess' }, { auth: n })).s, 400);
});

test('a resignation does not verify a recruit; a nonce expires', async () => {
  const w = world(); const r = await w.reg('ios', '1.1.1.1'); const code = (await w.me(r)).j.code;
  const x = await w.recruit(code, 1, T0, { result: 'resign' }); assert.equal(x.c.j.counted, 'none');
  assert.equal(w.rows("SELECT state FROM referrals")[0].state, 'pending');
  const n = await w.reg('ios', '2.9.9.9'); const m = await w.call('POST', '/v1/match/start', { mode: 'campaign' }, { auth: n, now: T0 });
  assert.equal((await w.call('POST', '/v1/match/complete', { nonce: m.j.nonce, result: 'win', secs: 30000 }, { auth: n, now: T0 + 30000 })).j.error, 'expired');
});

test('redeem needs a young install and no earlier completed match', async () => {
  const w = world(); const r = await w.reg('ios', '1.1.1.1'); const code = (await w.me(r)).j.code;
  const old = await w.reg('ios', '2.2.2.2', T0); assert.equal((await w.call('POST', '/v1/referral/redeem', { code }, { auth: old, now: T0 + 8 * DAY })).j.error, 'too_old');
  const claimed = await w.reg('ios', '2.3.3.3', T0, { age_days: 30 }); assert.equal((await w.call('POST', '/v1/referral/redeem', { code }, { auth: claimed, now: T0 + 5 })).j.error, 'too_old');
  const p = await w.reg('ios', '3.3.3.3', T0); const m = await w.call('POST', '/v1/match/start', { mode: 'campaign' }, { auth: p, now: T0 });
  await w.call('POST', '/v1/match/complete', { nonce: m.j.nonce, result: 'win', secs: 300 }, { auth: p, now: T0 + 300 });
  assert.equal((await w.call('POST', '/v1/referral/redeem', { code }, { auth: p, now: T0 + 400 })).j.error, 'already_played');
  assert.equal((await w.call('POST', '/v1/referral/redeem', { code: 'ZZZZZZZZ' }, { auth: await w.reg('ios', '4.4.4.4') })).j.error, 'unknown_code');
});

test('same-network recruit (same /24 as the referrer) is held, not counted', async () => {
  const w = world(); const r = await w.reg('ios', '77.1.2.10'); const code = (await w.me(r, '77.1.2.10')).j.code;
  const x = await w.recruit(code, 1, T0, { ip: '77.1.2.99' });                     // same /24
  assert.equal(x.c.j.counted, 'review'); const row = w.rows('SELECT state, reason FROM referrals')[0];
  assert.equal(row.state, 'held'); assert.equal(row.reason, 'same_network_as_referrer');
  assert.equal((await w.me(r, '77.1.2.10', T0 + 1000)).j.recruited, 0); assert.equal((await w.me(r, '77.1.2.10', T0 + 1000)).j.under_review, 1);
  assert.equal(JSON.stringify(x.c.j).includes('network'), false, 'the player is not told why');
  assert.equal(w.rows('SELECT net_hash FROM installs').every((n) => !n.net_hash || /^[0-9a-f]{24}$/.test(n.net_hash)), true, 'only a hash is stored');
  assert.equal(JSON.stringify(w.rows('SELECT * FROM installs')).includes('77.1.2'), false, 'the address itself is never stored');
});

test('network clustering: a 3rd recruit from one network is held', async () => {
  const w = world(); const r = await w.reg('ios', '11.1.1.1'); const code = (await w.me(r)).j.code;
  const states = [];
  for (let i = 0; i < 3; i++) { const x = await w.recruit(code, 50 + i, T0 + i * 2 * DAY, { ip: '60.60.60.' + (i + 1) }); states.push(x.c.j.counted); }
  assert.deepEqual(states, ['verified', 'verified', 'review']); assert.equal(w.rows("SELECT reason FROM referrals WHERE state = 'held'")[0].reason, 'network_cluster');
});

test('velocity: more than 3 verified in 24 h, the rest are held', async () => {
  const w = world(); const r = await w.reg('ios', '11.1.1.1'); const code = (await w.me(r)).j.code; const s = [];
  for (let i = 0; i < 5; i++) s.push((await w.recruit(code, i + 1, T0 + i * 1000)).c.j.counted);
  assert.deepEqual(s, ['verified', 'verified', 'verified', 'review', 'review']); assert.equal(w.rows("SELECT reason FROM referrals WHERE state = 'held'")[0].reason, 'velocity');
});

test('one-sitting recruit (redeem to completion faster than the floor) is held', async () => {
  const w = world(); const r = await w.reg('ios', '11.1.1.1'); const code = (await w.me(r)).j.code; const n = await w.reg('ios', '31.1.1.1');
  await w.call('POST', '/v1/referral/redeem', { code }, { auth: n, now: T0 });
  const m = await w.call('POST', '/v1/match/start', { mode: 'campaign' }, { auth: n, now: T0 });
  const c = await w.call('POST', '/v1/match/complete', { nonce: m.j.nonce, result: 'win', secs: 181 }, { auth: n, now: T0 + 181 });
  assert.equal(c.j.counted, 'review'); assert.equal(w.rows('SELECT reason FROM referrals')[0].reason, 'one_sitting');
});

test('five verified recruits create exactly ONE entitlement; more recruits and repeat reads add none', async () => {
  const w = world(); const r = await w.reg('ios', '11.1.1.1'); const code = (await w.me(r)).j.code;
  for (let i = 0; i < 4; i++) { await w.recruit(code, i + 1, T0 + i * 2 * DAY); assert.equal(w.rows('SELECT * FROM entitlements').length, 0, 'not before the 5th'); }
  assert.equal((await w.me(r, undefined, T0 + 9 * DAY)).j.rewards[0].state, 'locked');
  const fifth = await w.recruit(code, 5, T0 + 10 * DAY); assert.equal(fifth.c.j.counted, 'verified');
  assert.equal(w.rows('SELECT * FROM entitlements').length, 1);
  for (let i = 6; i < 9; i++) await w.recruit(code, i, T0 + (10 + i) * DAY);       // 8 recruits in all
  for (let i = 0; i < 3; i++) { await w.me(r, undefined, T0 + 30 * DAY); await w.call('GET', '/v1/entitlements', undefined, { auth: r, now: T0 + 30 * DAY }); }
  const e = w.rows('SELECT * FROM entitlements'); assert.equal(e.length, 1); assert.equal(e[0].iid, r.iid); assert.equal(e[0].reward_id, 'civ_dlc_placeholder'); assert.equal(e[0].source, 'referral');
  assert.throws(() => w.db.raw.prepare("INSERT INTO entitlements (iid, reward_id, source, created_at) VALUES (?, 'civ_dlc_placeholder', 'referral', 1)").run(r.iid), /UNIQUE/);
  const ent = (await w.call('GET', '/v1/entitlements', undefined, { auth: r })).j.entitlements; assert.equal(ent.length, 1); assert.equal(ent[0].state, 'ready');
  const mine = (await w.me(r, undefined, T0 + 30 * DAY)).j; assert.equal(mine.recruited, 8); assert.equal(mine.rewards[0].state, 'ready');
});

test('claim is idempotent, per owner, and does not fake a missing entitlement', async () => {
  const w = world(); const r = await w.reg('ios', '11.1.1.1'); const code = (await w.me(r)).j.code;
  assert.equal((await w.call('POST', '/v1/entitlements/claim', { reward_id: 'civ_dlc_placeholder' }, { auth: r })).s, 404);
  for (let i = 0; i < 5; i++) await w.recruit(code, i + 1, T0 + i * 2 * DAY);
  const a = await w.call('POST', '/v1/entitlements/claim', { reward_id: 'civ_dlc_placeholder' }, { auth: r, now: T0 + 20 * DAY });
  const b = await w.call('POST', '/v1/entitlements/claim', { reward_id: 'civ_dlc_placeholder' }, { auth: r, now: T0 + 21 * DAY });
  assert.equal(a.j.state, 'claimed'); assert.equal(b.s, 200); assert.equal(w.rows('SELECT claimed_at FROM entitlements')[0].claimed_at, T0 + 20 * DAY);
  const stranger = await w.reg('ios', '90.1.1.1'); assert.equal((await w.call('POST', '/v1/entitlements/claim', { reward_id: 'civ_dlc_placeholder' }, { auth: stranger })).s, 404);
});

test('a disabled reward is never granted; enabling it later catches up', async () => {
  const w = world({ rewardOn: false }); const r = await w.reg('ios', '11.1.1.1'); const code = (await w.me(r)).j.code;
  for (let i = 0; i < 5; i++) await w.recruit(code, i + 1, T0 + i * 2 * DAY);
  assert.equal(w.rows('SELECT * FROM entitlements').length, 0); assert.equal((await w.me(r, undefined, T0 + 20 * DAY)).j.rewards.length, 0);
  w.db.exec("UPDATE rewards SET enabled = 1"); await w.me(r, undefined, T0 + 21 * DAY); assert.equal(w.rows('SELECT * FROM entitlements').length, 1);
  const bk = world(); const web = await bk.reg('web', '1.9.9.9'); assert.equal((await bk.call('GET', '/v1/entitlements', undefined, { auth: web })).j.entitlements.length, 0);
});

test('a configurable reward table: another threshold and cosmetic reward', async () => {
  const w = world(); w.db.exec("INSERT INTO rewards (reward_id, kind, threshold, item_id, enabled) VALUES ('king_banner', 'cosmetic', 2, 'banner_gold', 1)");
  const r = await w.reg('ios', '11.1.1.1'); const code = (await w.me(r)).j.code;
  await w.recruit(code, 1, T0); await w.recruit(code, 2, T0 + 2 * DAY);
  assert.deepEqual(w.rows('SELECT reward_id FROM entitlements').map((x) => x.reward_id), ['king_banner']);
  assert.throws(() => w.db.raw.prepare("INSERT INTO rewards (reward_id, kind, threshold, item_id) VALUES ('x','silver',1,'y')").run(), /CHECK/, 'a reward cannot be a currency');
});

test('tampered or missing tokens are rejected', async () => {
  const w = world(); const a = await w.reg('ios', '1.1.1.1'); const b = await w.reg('ios', '2.2.2.2');
  const call = (au) => w.call('GET', '/v1/referral/me', undefined, { auth: au });
  assert.equal((await call(a)).s, 200);
  assert.equal((await call({ iid: a.iid, token: b.token })).s, 401, 'another install\'s token');
  assert.equal((await call({ iid: a.iid, token: a.token.slice(0, 63) + (a.token.endsWith('0') ? '1' : '0') })).s, 401, 'one flipped character');
  assert.equal((await call({ iid: '0'.repeat(32), token: a.token })).s, 401, 'unknown install');
  assert.equal((await call(undefined)).s, 401); assert.equal((await call({ iid: 'zz', token: 'yy' })).s, 401);
  const same = await call({ iid: a.iid, token: b.token }); const unk = await call({ iid: '0'.repeat(32), token: a.token }); assert.deepEqual(same.j, unk.j, 'no hint which part was wrong');
  w.db.exec(`UPDATE installs SET banned = 1 WHERE iid = '${a.iid}'`); assert.equal((await call(a)).s, 403);
});

test('rate limiting (D1 counter) and the optional Rate Limiting binding', async () => {
  const w = world(); const a = await w.reg('ios', '1.1.1.1'); let last;
  for (let i = 0; i < 11; i++) last = await w.call('POST', '/v1/referral/redeem', { code: 'ZZZZZZZZ' }, { auth: a });
  assert.equal(last.s, 429);
  const later = await w.call('POST', '/v1/referral/redeem', { code: 'ZZZZZZZZ' }, { auth: a, now: T0 + 2 * 3600 }); assert.notEqual(later.s, 429, 'the window resets');
  w.env.RL = { limit: async () => ({ success: false }) }; assert.equal((await w.call('POST', '/v1/install/register', { plat: 'ios' }, { ip: '4.4.4.4' })).s, 429);
  w.env.RL = { limit: async () => { throw new Error('binding down'); } }; assert.equal((await w.call('POST', '/v1/install/register', { plat: 'ios' }, { ip: '4.4.4.4' })).s, 201, 'a broken binding never blocks players');
  const w2 = world(); let s; for (let i = 0; i < 31; i++) s = await w2.call('POST', '/v1/install/register', { plat: 'ios' }, { ip: '5.5.5.' + (i % 200) }); assert.equal(s.s, 429, 'per network registration cap');
});

test('CORS, validation and errors', async () => {
  const w = world(); const o = await w.call('OPTIONS', '/v1/referral/me'); assert.equal(o.s, 204); assert.ok(o.res.headers.get('access-control-allow-origin')); assert.match(o.res.headers.get('access-control-allow-headers'), /authorization/);
  const g = await w.call('GET', '/v1/referral/config'); assert.ok(g.res.headers.get('access-control-allow-origin'));
  assert.equal((await w.call('POST', '/v1/install/register', 'not json')).j.error, 'bad_json');
  assert.equal((await w.call('POST', '/v1/install/register', '[1]')).j.error, 'bad_json');
  assert.equal((await w.call('POST', '/v1/install/register', { plat: 'ios', pad: 'x'.repeat(5000) })).j.error, 'too_large');
  assert.equal((await w.call('GET', '/v1/nothing')).s, 404);
  const a = await w.reg('ios', '1.1.1.1');
  for (const body of [{}, { nonce: 'x', result: 'win', secs: 1 }, { nonce: 'a'.repeat(32), result: 'win', secs: 'abc' }, { nonce: 'a'.repeat(32), result: 'cheat', secs: 200 }])
    assert.equal((await w.call('POST', '/v1/match/complete', body, { auth: a })).s, 400);
  const sqli = await w.call('POST', '/v1/referral/redeem', { code: "'; DROP TABLE installs;--" }, { auth: a }); assert.equal(sqli.j.error, 'bad_code'); assert.equal(w.rows('SELECT * FROM installs').length, 1);
  w.db.raw.exec('DROP TABLE rewards'); assert.equal((await w.call('GET', '/v1/referral/me', undefined, { auth: a })).s, 500);   // internals are not leaked
  assert.deepEqual((await w.call('GET', '/v1/referral/me', undefined, { auth: a })).j, { error: 'server_error' });
});

test('admin: key required; approve a held recruit; reject; revoke; sweep releases old holds', async () => {
  const w = world(); const K = w.env.ADMIN_KEY; const r = await w.reg('ios', '77.1.2.10'); const code = (await w.me(r, '77.1.2.10')).j.code;
  assert.equal((await w.call('GET', '/admin/referral/held')).s, 401); assert.equal((await w.call('GET', '/admin/referral/held', undefined, { key: 'nope' })).s, 401);
  const x = await w.recruit(code, 1, T0, { ip: '77.1.2.99' }); assert.equal(x.c.j.counted, 'review');
  const held = await w.call('GET', '/admin/referral/held', undefined, { key: K }); assert.equal(held.j.held.length, 1); assert.equal(held.j.held[0].reason, 'same_network_as_referrer');
  assert.equal((await w.call('POST', '/admin/referral/review', { recruit_iid: x.a.iid, action: 'reject' }, { key: K })).s, 200);
  assert.equal((await w.call('POST', '/admin/sweep', {}, { key: K, now: T0 + 100 * DAY })).j.released, 0, 'a rejected recruit is never auto-released');
  await w.me(r, '77.1.2.10', T0 + DAY - 10);   // the sweep above purged the referrer's stale network hash; any call refreshes it
  const y = await w.recruit(code, 2, T0 + DAY, { ip: '77.1.2.98' }); assert.equal(y.c.j.counted, 'review');
  assert.equal((await w.call('POST', '/admin/sweep', {}, { key: K, now: T0 + DAY + 71 * 3600 })).j.released, 0);
  assert.equal((await w.call('POST', '/admin/sweep', {}, { key: K, now: T0 + DAY + 73 * 3600 })).j.released, 1);
  assert.equal(w.rows("SELECT state FROM referrals WHERE recruit_iid = ?", y.a.iid)[0].state, 'verified');
  for (let i = 3; i < 7; i++) { const z = await w.recruit(code, i, T0 + (10 + i) * DAY, { ip: `77.1.${i}.99` }); if (z.c.j.counted === 'review') await w.call('POST', '/admin/referral/review', { recruit_iid: z.a.iid, action: 'approve' }, { key: K }); }
  assert.equal(w.rows('SELECT * FROM entitlements').length, 1);
  const rv = await w.call('POST', '/admin/entitlement/revoke', { iid: r.iid, reward_id: 'civ_dlc_placeholder' }, { key: K }); assert.equal(rv.j.revoked, 1);
  assert.equal((await w.call('GET', '/v1/entitlements', undefined, { auth: r, now: T0 + 40 * DAY })).j.entitlements.length, 0, 'revoked stays revoked (no silent re-grant)');
  assert.equal((await w.call('POST', '/admin/config', { k: 'referral_enabled', v: 0 }, { key: K })).s, 200); assert.equal((await w.call('GET', '/v1/referral/me', undefined, { auth: r })).j.error, 'disabled');
  assert.equal((await w.call('POST', '/admin/config', { k: 'evil', v: 1 }, { key: K })).s, 400);
});

test('admin approve of held recruits verifies them and grants the entitlement at five', async () => {
  const w = world(); const K = w.env.ADMIN_KEY; const r = await w.reg('ios', '77.1.2.10'); const code = (await w.me(r, '77.1.2.10')).j.code; const held = [];
  for (let i = 0; i < 5; i++) {
    const now = T0 + i * 2 * DAY; await w.me(r, '77.1.2.10', now - 10);
    const x = await w.recruit(code, i + 1, now, { ip: `77.1.2.${20 + i}` }); assert.equal(x.c.j.counted, 'review'); held.push(x.a.iid);
  }
  assert.equal(w.rows('SELECT * FROM entitlements').length, 0);
  for (let i = 0; i < 5; i++) {
    const a = await w.call('POST', '/admin/referral/review', { recruit_iid: held[i], action: 'approve' }, { key: K, now: T0 + 12 * DAY });
    assert.equal(a.s, 200, JSON.stringify(a.j)); assert.equal(w.rows('SELECT state FROM referrals WHERE recruit_iid = ?', held[i])[0].state, 'verified');
    assert.equal(w.rows('SELECT * FROM entitlements').length, i === 4 ? 1 : 0);
  }
  assert.equal((await w.call('POST', '/admin/referral/review', { recruit_iid: held[0], action: 'approve' }, { key: K })).s, 404, 'a verified recruit is not reviewed twice');
});

test('IPv4/IPv6 network prefixes', () => {
  assert.equal(netPrefix('1.2.3.4'), netPrefix('1.2.3.250')); assert.notEqual(netPrefix('1.2.3.4'), netPrefix('1.2.4.4'));
  assert.equal(netPrefix('2001:db8:1:2::1'), netPrefix('2001:db8:1:ffff::9')); assert.notEqual(netPrefix('2001:db8:1::1'), netPrefix('2001:db8:2::1'));
  assert.equal(netPrefix(''), null); assert.equal(netPrefix('nonsense'), null);
});

// ---- Silver / Gold separation: enforced by CHECKs and triggers in the schema, not by application code ----
test('ledger: two currencies, no conversion path, premium spends only on cosmetics, append only', async () => {
  const w = world(); const a = await w.reg('ios', '1.1.1.1'); const db = w.db.raw;
  const add = (cur, delta, reason, ref = null) => db.prepare('INSERT INTO ledger (iid, currency, delta, reason, ref) VALUES (?,?,?,?,?)').run(a.iid, cur, delta, reason, ref);
  db.exec("INSERT INTO catalog_items (item_id, kind, name) VALUES ('king_crown','cosmetic','Crown'), ('relic_cup','relic_cosmetic','Cup'), ('civ_hre','civ_dlc','HRE')");
  add('earned', 100, 'match_reward'); add('premium', 500, 'iap_purchase', 'tx-1');   // balances first: the overdraft trigger fires before the CHECKs
  assert.throws(() => add('earned', 100, 'convert'), /CHECK/); assert.throws(() => add('premium', 100, 'convert'), /CHECK/);
  assert.throws(() => add('premium', 100, 'match_reward'), /CHECK/, 'silver is never a gameplay reward');
  assert.throws(() => add('premium', 100, 'campaign_reward'), /CHECK/); assert.throws(() => add('premium', 100, 'grant'), /CHECK/);
  assert.throws(() => add('earned', 100, 'iap_purchase', 'tx1'), /CHECK/, 'gold is never bought'); assert.throws(() => add('earned', 5, 'spend_relic', 'relic_cup'), /CHECK/);
  assert.throws(() => add('gems', 1, 'grant'), /CHECK/); assert.throws(() => add('premium', 0, 'iap_purchase', 'tx'), /CHECK/);
  assert.throws(() => add('premium', -5, 'iap_purchase', 'tx2'), /CHECK/); assert.throws(() => add('earned', -5, 'match_reward'), /CHECK/);
  assert.throws(() => add('premium', 500, 'iap_purchase', 'tx-1'), /UNIQUE/, 'a store transaction credits once');
  assert.throws(() => add('premium', 500, 'iap_purchase'), /transaction id/);
  add('premium', -100, 'spend_cosmetic', 'king_crown'); add('premium', -50, 'spend_relic', 'relic_cup');
  assert.throws(() => add('premium', -100, 'spend_cosmetic', 'king_crown'), /UNIQUE/, 'an idempotent spend cannot double charge');
  assert.throws(() => add('premium', -10, 'spend_cosmetic', 'civ_hre'), /cosmetic/, 'silver cannot buy a civilization or anything off-catalog');
  assert.throws(() => add('premium', -10, 'spend_cosmetic', 'unknown_item'), /cosmetic/); assert.throws(() => add('premium', -10, 'spend_cosmetic'), /cosmetic/);
  assert.throws(() => add('earned', -500, 'spend_cosmetic', 'king_crown'), /insufficient/, 'no overdraft');
  assert.throws(() => add('premium', -9999, 'spend_relic', 'relic_cup'), /insufficient/);
  const bal = db.prepare('SELECT currency, SUM(delta) b FROM ledger WHERE iid = ? GROUP BY currency ORDER BY currency').all(a.iid); assert.deepEqual(bal.map((r) => [r.currency, Number(r.b)]), [['earned', 100], ['premium', 350]]);
  assert.throws(() => db.exec('UPDATE ledger SET delta = 999'), /append only/); assert.throws(() => db.exec('DELETE FROM ledger'), /append only/);
  assert.throws(() => db.exec("INSERT INTO catalog_items (item_id, kind, affects_combat) VALUES ('sword_plus', 'cosmetic', 1)"), /CHECK/, 'no catalog item may affect combat');
  assert.throws(() => db.exec("INSERT INTO catalog_items (item_id, kind) VALUES ('unit_pack', 'unit')"), /CHECK/);
  add('earned', -30, 'spend_cosmetic', 'king_crown');   // earned currency may buy a cosmetic too, but never converts to premium
});

test('ledger: no code path in the Worker converts currencies or reads the ledger', async () => {
  const { readFileSync } = await import('node:fs'); const { join, dirname } = await import('node:path'); const { fileURLToPath } = await import('node:url');
  const dir = join(dirname(fileURLToPath(import.meta.url)), '..', 'src');
  for (const f of ['index.js', 'referral.js', 'admin.js', 'util.js']) assert.ok(!/ledger|premium|silver/i.test(readFileSync(join(dir, f), 'utf8')), f + ' must not touch the ledger');
});

let fail = 0;
for (const [name, fn] of tests) { try { await fn(); pass++; console.log('ok   ' + name); } catch (e) { fail++; console.log('FAIL ' + name + '\n     ' + String(e.stack || e).split('\n').slice(0, 9).join('\n     ')); } }
console.log(`\n${pass}/${tests.length} passed`);
process.exit(fail ? 1 : 0);
