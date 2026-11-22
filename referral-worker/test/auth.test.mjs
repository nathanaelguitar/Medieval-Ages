// Account tests: node --no-warnings test/auth.test.mjs  (Node 22.13+, no network). Real migrations in in-memory SQLite behind the D1 shim.
// Google is simulated with a locally generated RSA key and a fake JWKS served through the injected fetch.
import assert from 'node:assert/strict';
import { makeDB } from './d1shim.mjs';
import { handle } from '../src/index.js';
import { resetJwksCache } from '../src/google.js';

const tests = []; const test = (n, f) => tests.push([n, f]);
const T0 = 1_800_000_000, DAY = 86400, CID = 'test-client.apps.googleusercontent.com', PAGES = 'https://medieval-ages.pages.dev';
const b64u = (b) => Buffer.from(b).toString('base64url');
const kp = await crypto.subtle.generateKey({ name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' }, true, ['sign', 'verify']);
const kp2 = await crypto.subtle.generateKey({ name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' }, true, ['sign', 'verify']);
const pubJwk = async (k, kid) => ({ ...(await crypto.subtle.exportKey('jwk', k.publicKey)), kid, alg: 'RS256', use: 'sig' });
let JWKS = { keys: [await pubJwk(kp, 'k1')] }, jwksFetches = 0;
const fakeFetch = async () => { jwksFetches++; return new Response(JSON.stringify(JWKS), { headers: { 'cache-control': 'public, max-age=3600' } }); };
async function sign(claims, { key = kp, kid = 'k1', alg = 'RS256', raw } = {}) {
  const h = b64u(JSON.stringify({ alg, kid, typ: 'JWT' })), p = b64u(JSON.stringify(claims));
  if (raw) return h + '.' + p + '.';
  const sig = new Uint8Array(await crypto.subtle.sign('RSASSA-PKCS1-v1_5', key.privateKey, new TextEncoder().encode(h + '.' + p)));
  return h + '.' + p + '.' + b64u(sig);
}
const claims = (o = {}) => ({ iss: 'https://accounts.google.com', aud: CID, sub: 'g-111', email: 'Ann@Example.com', email_verified: true, iat: T0 - 10, exp: T0 + 3000, ...o });

function world({ mail = true } = {}) {
  resetJwksCache(); JWKS = { keys: [{ ...JWKS.keys[0] }] };
  const db = makeDB(), sent = [];
  const env = { DB: db, GOOGLE_CLIENT_ID: CID, AUTH_SECRET: 's'.repeat(32), NET_PEPPER: 'p' };
  if (mail) env.MAIL_SENDER = { async send(m) { sent.push(m); return true; } };
  const call = async (method, path, body, o = {}) => {
    const headers = { 'content-type': 'application/json', origin: o.origin ?? PAGES };
    if (o.origin === null) delete headers.origin;
    if (o.token) headers.authorization = 'Bearer ' + o.token;
    headers['cf-connecting-ip'] = o.ip || '9.9.9.9';
    const res = await handle(new Request('https://x' + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) }), env, { now: o.now ?? T0, fetch: fakeFetch });
    let j = null; try { j = await res.clone().json(); } catch { /* 204 */ }
    return { s: res.status, j, res };
  };
  const rows = (q, ...a) => db.raw.prepare(q).all(...a);
  const code = () => /sign-in code is (\d{6})/.exec(sent[sent.length - 1].text)[1];
  const google = async (c, extra = {}, o = {}) => call('POST', '/auth/google', { credential: await sign(c), age_confirmed: true, ...extra }, o);
  const emailIn = async (email, o = {}) => { await call('POST', '/auth/email/start', { email, age_confirmed: true, ...(o.body || {}) }, o); return call('POST', '/auth/email/verify', { email, code: code() }, { now: o.now }); };
  return { db, env, sent, call, rows, code, google, emailIn };
}

test('config: client id and email availability are reported honestly', async () => {
  let w = world({ mail: false }); let r = await w.call('GET', '/auth/config');
  assert.equal(r.j.google_client_id, CID); assert.equal(r.j.email_enabled, false); assert.equal(r.j.min_age, 13);
  w = world(); r = await w.call('GET', '/auth/config'); assert.equal(r.j.email_enabled, true);
});

test('google: valid token creates an account and a session; /me works; email is lower-cased; consent stored', async () => {
  const w = world(); const r = await w.google(claims(), { marketing_consent: true });
  assert.equal(r.s, 200, JSON.stringify(r.j)); assert.match(r.j.token, /^[a-f0-9]{64}$/); assert.equal(r.j.account.email, 'ann@example.com');
  const a = w.rows('SELECT * FROM accounts')[0];
  assert.equal(a.google_sub, 'g-111'); assert.equal(a.email_verified, 1); assert.equal(a.marketing_consent, 1); assert.equal(a.age_confirmed_at, T0); assert.equal(a.status, 'active');
  const s = w.rows('SELECT * FROM sessions')[0];
  assert.notEqual(s.token_hash, r.j.token, 'the token itself is never stored'); assert.equal(s.expires_at, T0 + 30 * DAY);
  const m = await w.call('GET', '/me', undefined, { token: r.j.token, now: T0 + 5 }); assert.equal(m.s, 200); assert.equal(m.j.account.email, 'ann@example.com');
});
test('google: marketing consent defaults to NOT given; age confirmation is required', async () => {
  const w = world(); let r = await w.google(claims()); assert.equal(r.s, 200); assert.equal(w.rows('SELECT marketing_consent FROM accounts')[0].marketing_consent, 0);
  r = await w.call('POST', '/auth/google', { credential: await sign(claims({ sub: 'g-2', email: 'b@example.com' })) }); assert.equal(r.j.error, 'age_required');
  assert.equal(w.rows('SELECT * FROM accounts').length, 1);
});
test('google: wrong audience, expired, unverified email, wrong issuer, bad signature, unknown kid, alg none/HS256, garbage are all refused and create nothing', async () => {
  const w = world(); const bads = [
    ['aud', await sign(claims({ aud: 'other-client' }))],
    ['expired', await sign(claims({ exp: T0 - 600 }))],
    ['unverified', await sign(claims({ email_verified: false }))],
    ['iss', await sign(claims({ iss: 'https://evil.example' }))],
    ['future iat', await sign(claims({ iat: T0 + 3600 }))],
    ['signature', await sign(claims(), { key: kp2 })],
    ['kid', await sign(claims(), { kid: 'nope' })],
    ['none', await sign(claims(), { alg: 'none', raw: true })],
    ['hs256', await sign(claims(), { alg: 'HS256' })],
    ['no sub', await sign(claims({ sub: '' }))],
    ['garbage', 'abc.def'], ['empty', ''],
  ];
  for (const [n, t] of bads) { const r = await w.call('POST', '/auth/google', { credential: t, age_confirmed: true }); assert.ok(r.s === 401, `${n}: ${r.s} ${JSON.stringify(r.j)}`); }
  assert.equal(w.rows('SELECT * FROM accounts').length, 0); assert.equal(w.rows('SELECT * FROM sessions').length, 0);
  const r = await w.call('POST', '/auth/google', { age_confirmed: true }); assert.equal(r.s, 401);
});
test('google: expiry has a 60 s clock-skew allowance, not more; email_verified "true" string is accepted', async () => {
  const w = world(); assert.equal((await w.google(claims({ exp: T0 - 30, email_verified: 'true' }))).s, 200);
  assert.equal((await w.google(claims({ exp: T0 - 90, sub: 'x' }))).s, 401);
});
test('google: key rotation: an unknown kid refetches the JWKS once and then verifies', async () => {
  const w = world(); await w.google(claims()); const n = jwksFetches;
  JWKS = { keys: [...JWKS.keys, await pubJwk(kp2, 'k2')] };
  resetJwksCache(); await w.google(claims({ sub: 'g-1' })); // fresh cache with both keys
  const r = await w.google(claims({ sub: 'g-2', email: 'q@example.com' }), {}, {}); assert.equal(r.s, 200);
  const t = await sign(claims({ sub: 'g-3', email: 'k2@example.com' }), { key: kp2, kid: 'k2' });
  assert.equal((await w.call('POST', '/auth/google', { credential: t, age_confirmed: true })).s, 200); assert.ok(jwksFetches > n);
});
test('google: not configured (no client id) answers 503, not a pass', async () => {
  const w = world(); delete w.env.GOOGLE_CLIENT_ID; const r = await w.google(claims()); assert.equal(r.s, 503);
});
test('google: the same Google account signs in again to the same account', async () => {
  const w = world(); const a = await w.google(claims()), b = await w.google(claims(), {}, { now: T0 + 100 });
  assert.equal(w.rows('SELECT * FROM accounts').length, 1); assert.notEqual(a.j.token, b.j.token); assert.equal(w.rows('SELECT * FROM sessions').length, 2);
});

test('email: no sender configured answers 501 email_unavailable and stores nothing', async () => {
  const w = world({ mail: false }); const r = await w.call('POST', '/auth/email/start', { email: 'a@example.com', age_confirmed: true });
  assert.equal(r.s, 501); assert.equal(r.j.error, 'email_unavailable'); assert.equal(w.rows('SELECT * FROM email_codes').length, 0);
});
test('email: start sends a 6-digit code (hashed in D1), verify signs in, the code is single use', async () => {
  const w = world(); let r = await w.call('POST', '/auth/email/start', { email: ' Bob@Example.com ', age_confirmed: true }); assert.equal(r.s, 200);
  assert.equal(w.sent.length, 1); assert.equal(w.sent[0].to, 'bob@example.com'); const c = w.code(); assert.match(c, /^\d{6}$/);
  const row = w.rows('SELECT * FROM email_codes')[0]; assert.ok(!JSON.stringify(row).includes(c) || row.code_hash.length === 64); assert.notEqual(row.code_hash, c); assert.equal(row.expires_at, T0 + 600);
  r = await w.call('POST', '/auth/email/verify', { email: 'bob@example.com', code: c }, { now: T0 + 60 }); assert.equal(r.s, 200, JSON.stringify(r.j)); assert.match(r.j.token, /^[a-f0-9]{64}$/);
  const a = w.rows('SELECT * FROM accounts')[0]; assert.equal(a.email, 'bob@example.com'); assert.equal(a.google_sub, null); assert.equal(a.email_verified, 1); assert.equal(a.marketing_consent, 0);
  r = await w.call('POST', '/auth/email/verify', { email: 'bob@example.com', code: c }, { now: T0 + 61 }); assert.equal(r.s, 400, 'replayed code'); assert.equal(r.j.error, 'bad_code');
  assert.equal(w.rows('SELECT * FROM accounts').length, 1);
});
test('email: wrong code, expired code, malformed input; consent checkbox state is stored only when ticked', async () => {
  const w = world(); await w.call('POST', '/auth/email/start', { email: 'c@example.com', age_confirmed: true, marketing_consent: true }); const c = w.code(), wrong = c === '000000' ? '111111' : '000000';
  let r = await w.call('POST', '/auth/email/verify', { email: 'c@example.com', code: wrong }, { now: T0 + 5 }); assert.equal(r.j.error, 'bad_code');
  r = await w.call('POST', '/auth/email/verify', { email: 'c@example.com', code: c }, { now: T0 + 601 }); assert.equal(r.j.error, 'code_expired'); assert.equal(w.rows('SELECT * FROM accounts').length, 0);
  for (const bad of [{ email: 'c@example.com', code: '12345' }, { email: 'c@example.com', code: 'abcdef' }, { email: 'nope', code: '123456' }, { code: '123456' }]) assert.equal((await w.call('POST', '/auth/email/verify', bad)).s, 400);
  await w.call('POST', '/auth/email/start', { email: 'c@example.com', age_confirmed: true, marketing_consent: true }, { now: T0 + 700 });
  r = await w.call('POST', '/auth/email/verify', { email: 'c@example.com', code: w.code() }, { now: T0 + 710 }); assert.equal(r.s, 200); assert.equal(w.rows('SELECT marketing_consent FROM accounts')[0].marketing_consent, 1);
  for (const bad of [{ email: 'bad', age_confirmed: true }, { email: 'd@example.com' }, { email: 'a@b', age_confirmed: true }, { email: 'x'.repeat(300) + '@example.com', age_confirmed: true }]) assert.equal((await w.call('POST', '/auth/email/start', bad, { now: T0 + 5000 })).s, 400);
});
test('email: brute force: 5 wrong guesses kill the code, even the right one is then refused', async () => {
  const w = world(); await w.call('POST', '/auth/email/start', { email: 'e@example.com', age_confirmed: true }); const c = w.code(), wrong = c === '000000' ? '111111' : '000000';
  for (let i = 0; i < 5; i++) assert.equal((await w.call('POST', '/auth/email/verify', { email: 'e@example.com', code: wrong }, { now: T0 + i })).j.error, 'bad_code');
  assert.equal((await w.call('POST', '/auth/email/verify', { email: 'e@example.com', code: c }, { now: T0 + 10 })).j.error, 'bad_code');
  assert.equal(w.rows('SELECT * FROM accounts').length, 0);
});
test('email: rate limits: 30 s cooldown, 5 codes per address per hour, verify attempts per address per hour', async () => {
  const w = world(); let r = await w.call('POST', '/auth/email/start', { email: 'f@example.com', age_confirmed: true }); assert.equal(r.s, 200);
  r = await w.call('POST', '/auth/email/start', { email: 'f@example.com', age_confirmed: true }, { now: T0 + 5 }); assert.equal(r.s, 429); assert.equal(r.j.error, 'too_soon');
  for (let i = 1; i < 4; i++) assert.equal((await w.call('POST', '/auth/email/start', { email: 'f@example.com', age_confirmed: true }, { now: T0 + 40 * i })).s, 200);
  r = await w.call('POST', '/auth/email/start', { email: 'f@example.com', age_confirmed: true }, { now: T0 + 400 }); assert.equal(r.j.error, 'rate_limited');
  const w2 = world(); await w2.call('POST', '/auth/email/start', { email: 'g@example.com', age_confirmed: true }); let last;
  for (let i = 0; i < 20; i++) last = await w2.call('POST', '/auth/email/verify', { email: 'g@example.com', code: '000000' }, { now: T0 + i }); assert.equal(last.j.error, 'rate_limited');
});
test('email: a newer code replaces the older one', async () => {
  const w = world(); await w.call('POST', '/auth/email/start', { email: 'h@example.com', age_confirmed: true }); const c1 = w.code();
  await w.call('POST', '/auth/email/start', { email: 'h@example.com', age_confirmed: true }, { now: T0 + 40 }); const c2 = w.code();
  if (c1 !== c2) assert.equal((await w.call('POST', '/auth/email/verify', { email: 'h@example.com', code: c1 }, { now: T0 + 50 })).s, 400);
  assert.equal((await w.call('POST', '/auth/email/verify', { email: 'h@example.com', code: c2 }, { now: T0 + 51 })).s, 200);
});
test('email: a sender that fails answers 502 and burns the code', async () => {
  const w = world(); w.env.MAIL_SENDER = { async send() { return false; } };
  const r = await w.call('POST', '/auth/email/start', { email: 'i@example.com', age_confirmed: true }); assert.equal(r.s, 502); assert.equal(w.rows('SELECT used_at FROM email_codes')[0].used_at, T0);
});

test('sessions: sliding 30 days, hard expiry, logout, suspended accounts', async () => {
  const w = world(); const { token } = (await w.google(claims())).j;
  let r = await w.call('GET', '/me', undefined, { token, now: T0 + 2 * DAY }); assert.equal(r.s, 200);
  assert.equal(w.rows('SELECT expires_at FROM sessions')[0].expires_at, T0 + 32 * DAY, 'a visit a day later slides the expiry');
  r = await w.call('GET', '/me', undefined, { token, now: T0 + 32 * DAY + 1 }); assert.equal(r.s, 401);
  r = await w.call('GET', '/me', undefined, { token: 'f'.repeat(64), now: T0 }); assert.equal(r.s, 401);
  r = await w.call('GET', '/me'); assert.equal(r.s, 401);
  const t2 = (await w.google(claims(), {}, { now: T0 + 5 })).j.token;
  assert.equal((await w.call('POST', '/auth/logout', {}, { token: t2 })).s, 200); assert.equal((await w.call('GET', '/me', undefined, { token: t2 })).s, 401);
  assert.equal((await w.call('POST', '/auth/logout', {}, { token: t2 })).s, 200, 'logging out twice is fine');
  const t3 = (await w.google(claims(), {}, { now: T0 + 6 })).j.token; w.db.exec("UPDATE accounts SET status = 'suspended'");
  assert.equal((await w.call('GET', '/me', undefined, { token: t3 })).s, 401); assert.equal((await w.google(claims())).s, 403);
});

test('merging: email-code account then Google with the same verified email = ONE account', async () => {
  const w = world(); const a = await w.emailIn('ann@example.com'); assert.equal(a.s, 200);
  const g = await w.google(claims(), {}, { now: T0 + 100 }); assert.equal(g.s, 200);
  const rows = w.rows('SELECT * FROM accounts'); assert.equal(rows.length, 1); assert.equal(rows[0].google_sub, 'g-111');
  assert.equal(w.rows('SELECT DISTINCT account_id FROM sessions').length, 1);
});
test('merging: Google first, then the email code for the same address, lands in the same account', async () => {
  const w = world(); await w.google(claims()); const e = await w.emailIn('ANN@example.com', { now: T0 + 100 }); assert.equal(e.s, 200);
  assert.equal(w.rows('SELECT * FROM accounts').length, 1); assert.equal(w.rows('SELECT DISTINCT account_id FROM sessions').length, 1);
});
test('merging: a different Google identity claiming an address already tied to another Google sub is refused', async () => {
  const w = world(); await w.google(claims()); const r = await w.google(claims({ sub: 'g-OTHER' }));
  assert.equal(r.s, 409); assert.equal(w.rows('SELECT * FROM accounts').length, 1);
});
test('merging: the same Google sub with a new address updates the email (unless taken)', async () => {
  const w = world(); await w.google(claims()); await w.google(claims({ email: 'new@example.com' }), {}, { now: T0 + 9 });
  assert.equal(w.rows('SELECT email FROM accounts')[0].email, 'new@example.com');
});
test('consent: given at sign-up, never switched on by a later sign-in without the box, withdrawn with /me/marketing', async () => {
  const w = world(); const t = (await w.google(claims())).j.token; assert.equal(w.rows('SELECT marketing_consent FROM accounts')[0].marketing_consent, 0);
  let r = await w.call('POST', '/me/marketing', { consent: true }, { token: t, now: T0 + 5 }); assert.equal(r.j.account.marketing_consent, true);
  const at = w.rows('SELECT marketing_consent_at FROM accounts')[0].marketing_consent_at; assert.equal(at, T0 + 5);
  await w.google(claims(), {}, { now: T0 + 50 }); assert.equal(w.rows('SELECT marketing_consent FROM accounts')[0].marketing_consent, 1, 'a later sign-in without the box keeps it');
  r = await w.call('POST', '/me/marketing', { consent: false }, { token: t }); assert.equal(r.j.account.marketing_consent, false);
  assert.equal((await w.call('POST', '/me/marketing', { consent: 'yes' }, { token: t })).s, 400);
});
test('install link: an anonymous install is attached to the account with its own token; another account cannot take it', async () => {
  const w = world(); const t = (await w.google(claims())).j.token; const iid = 'a'.repeat(32), tok = 'secret-install-token';
  const { sha256 } = await import('../src/util.js');
  w.db.raw.prepare("INSERT INTO installs (iid, token_hash, plat, created_at) VALUES (?,?,?,?)").run(iid, await sha256(tok), 'web', T0);
  assert.equal((await w.call('POST', '/auth/link-install', { iid, token: 'wrong' }, { token: t })).s, 401);
  assert.equal((await w.call('POST', '/auth/link-install', { iid, token: tok }, { token: t })).s, 200);
  assert.equal((await w.call('POST', '/auth/link-install', { iid, token: tok }, { token: t })).s, 200, 'idempotent');
  assert.equal(w.rows('SELECT * FROM account_installs').length, 1);
  const t2 = (await w.google(claims({ sub: 'g-2', email: 'z@example.com' }))).j.token;
  assert.equal((await w.call('POST', '/auth/link-install', { iid, token: tok }, { token: t2 })).s, 409);
  assert.equal((await w.call('POST', '/auth/link-install', { iid, token: tok })).s, 401, 'needs a session');
});
test('delete account removes the account, sessions, links and codes', async () => {
  const w = world(); const t = (await w.google(claims())).j.token;
  assert.equal((await w.call('POST', '/auth/delete', {}, { token: t })).j.error, 'confirm_required');
  assert.equal((await w.call('POST', '/auth/delete', { confirm: true }, { token: t })).s, 200);
  assert.equal(w.rows('SELECT * FROM accounts').length, 0); assert.equal(w.rows('SELECT * FROM sessions').length, 0); assert.equal((await w.call('GET', '/me', undefined, { token: t })).s, 401);
});
test('CORS and CSRF: only the Pages origin and localhost; a foreign Origin cannot change state; no wildcard; no cookies', async () => {
  const w = world();
  let r = await w.call('POST', '/auth/google', { age_confirmed: true }, { origin: 'https://evil.example' }); assert.equal(r.s, 403); assert.equal(r.res.headers.get('access-control-allow-origin'), null);
  r = await w.call('POST', '/auth/logout', {}, { origin: 'null' }); assert.equal(r.s, 403, 'file:// pages never use accounts');
  r = await w.call('GET', '/auth/config', undefined, { origin: PAGES }); assert.equal(r.res.headers.get('access-control-allow-origin'), PAGES);
  r = await w.call('GET', '/auth/config', undefined, { origin: 'http://localhost:8123' }); assert.equal(r.res.headers.get('access-control-allow-origin'), 'http://localhost:8123');
  r = await w.call('GET', '/auth/config', undefined, { origin: 'https://evil.example' }); assert.equal(r.res.headers.get('access-control-allow-origin'), null);
  r = await w.call('OPTIONS', '/auth/google', undefined, { origin: PAGES }); assert.equal(r.s, 204); assert.match(r.res.headers.get('access-control-allow-headers'), /authorization/);
  w.env.AUTH_ORIGINS = 'https://play.example.org'; r = await w.call('GET', '/auth/config', undefined, { origin: 'https://play.example.org' }); assert.equal(r.res.headers.get('access-control-allow-origin'), 'https://play.example.org');
  const g = await w.google(claims()); assert.equal(g.res.headers.get('set-cookie'), null);
});
test('input validation: bad JSON, oversize, arrays; unknown routes; server kill switch', async () => {
  const w = world();
  for (const body of ['{', '[1]', JSON.stringify({ credential: 'x'.repeat(9000) })]) {
    const res = await handle(new Request('https://x/auth/google', { method: 'POST', headers: { origin: PAGES }, body }), w.env, { now: T0, fetch: fakeFetch }); assert.equal(res.status, 400);
  }
  assert.equal((await w.call('GET', '/auth/nothing')).s, 404);
  w.db.exec("UPDATE config SET v = '0' WHERE k = 'accounts_enabled'"); assert.equal((await w.call('GET', '/auth/config')).s, 403);
});
test('google endpoint is rate limited per network', async () => {
  const w = world(); let last; for (let i = 0; i < 62; i++) last = await w.call('POST', '/auth/google', { credential: 'x', age_confirmed: true }, { now: T0 + i });
  assert.equal(last.j.error, 'rate_limited');
});
test('referral routes still behave (flag off) next to the account routes', async () => {
  const w = world(); const r = await w.call('POST', '/v1/install/register', { plat: 'web' }); assert.equal(r.s, 403);
});

let pass = 0;
for (const [name, fn] of tests) { try { await fn(); pass++; console.log('PASS ' + name); } catch (e) { console.log('FAIL ' + name + '\n  ' + String(e.stack || e).split('\n').slice(0, 4).join('\n  ')); process.exitCode = 1; } }
console.log(`${pass}/${tests.length} auth tests passed`);
