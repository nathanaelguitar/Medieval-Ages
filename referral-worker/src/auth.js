// Browser accounts (docs/WEB_SIGNIN_SETUP.md). Same Worker and D1 as referral. No passwords, no cookies.
//
// Session design (CSRF): the session token travels ONLY in the `Authorization: Bearer <token>` header, kept in the page's localStorage.
// A cross-site form or image cannot add that header, and the Worker sets no cookie, so classic CSRF has nothing to ride on.
// On top of that CORS answers only the Pages origin, localhost and ALLOWED_ORIGINS, and a state-changing call whose Origin is
// something else is refused (403 'origin'). The price of localStorage is that an XSS bug on the game origin could read the token:
// the game loads no third-party scripts except Google's GIS on the sign-in card, and sessions last 30 days and can be revoked (logout).
import { json, bad, readJson, randHex, sha256, safeEq, limited, bindingLimited, netHash } from './util.js';
import { verifyGoogleIdToken } from './google.js';
import { getSender } from './mail.js';

export const SESSION_DAYS = 30, CODE_TTL = 600, CODE_MAX_ATTEMPTS = 5, CODE_COOLDOWN = 30;
const DAY = 86400;
export const TERMS_VERSION = '2026-11-21', CONSENT_TEXT_VERSION = 'web-marketing-2026-11-21';
export const normEmail = (e) => { e = String(e ?? '').trim().toLowerCase(); return e.length <= 254 && /^[a-z0-9._%+'-]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(e) ? e : null; };

// ---- CORS and origin policy (auth routes only: stricter than the game routes) ----
const PROD_ORIGIN = 'https://medieval-ages.pages.dev';
export function originAllowed(origin, env) {
  if (!origin) return true;                                           // not a browser (curl, tests): still needs real credentials
  if (origin === PROD_ORIGIN) return true;
  if (/^http:\/\/(localhost|127\.0\.0\.1)(:\d{1,5})?$/.test(origin)) return true;
  return String(env.AUTH_ORIGINS || '').split(',').map((s) => s.trim()).filter(Boolean).includes(origin);   // custom domain
}
export function authCors(req, env) {
  const o = req.headers.get('origin') || '';
  const h = { 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-allow-headers': 'content-type, authorization', 'access-control-max-age': '600', vary: 'origin' };
  if (o && originAllowed(o, env)) h['access-control-allow-origin'] = o;   // never '*', never 'null': file:// apps do not use accounts
  return h;
}
export const isAuthPath = (p) => p.startsWith('/auth/') || p === '/me' || p.startsWith('/me/');

// ---- helpers ----
const pub = (a) => ({ email: a.email, marketing_consent: !!a.marketing_consent, has_google: !!a.google_sub });
async function netKey(req, env, now) { return (await netHash(req, env, now, 1)) || 'noip'; }
async function hmac(env, s) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(env.AUTH_SECRET || 'dev-secret'), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return [...new Uint8Array(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(s)))].map((b) => b.toString(16).padStart(2, '0')).join('');
}
function sixDigits() { for (;;) { const n = crypto.getRandomValues(new Uint32Array(1))[0]; if (n < 4294000000) return String(n % 1000000).padStart(6, '0'); } }

async function newSession(env, accountId, method, now) {
  const token = randHex(32);                                          // 256 bits
  await env.DB.prepare('INSERT INTO sessions (token_hash, account_id, created_at, expires_at, last_seen_at, method) VALUES (?,?,?,?,?,?)')
    .bind(await sha256(token), accountId, now, now + SESSION_DAYS * DAY, now, method).run();
  await env.DB.prepare('UPDATE accounts SET last_login_at = ? WHERE id = ?').bind(now, accountId).run();
  return { token, expires_at: now + SESSION_DAYS * DAY };
}
// -> { account, th } or null. Slides the expiry forward at most once a day.
export async function sessionOf(req, env, now) {
  const m = /^Bearer ([a-f0-9]{64})$/.exec(req.headers.get('authorization') || ''); if (!m) return null;
  const th = await sha256(m[1]);
  const s = await env.DB.prepare('SELECT s.expires_at, s.last_seen_at, a.* FROM sessions s JOIN accounts a ON a.id = s.account_id WHERE s.token_hash = ?').bind(th).first();
  if (!s || s.expires_at <= now || s.status !== 'active') return null;
  if (now - s.last_seen_at >= DAY) await env.DB.prepare('UPDATE sessions SET expires_at = ?, last_seen_at = ? WHERE token_hash = ?').bind(now + SESSION_DAYS * DAY, now, th).run();
  return { account: s, th };
}

async function consentUpdate(db, id, wantMarketing, now) {         // consent can be GIVEN here, never silently withdrawn (that is POST /me/marketing)
  if (wantMarketing) await db.prepare('UPDATE accounts SET marketing_consent = 1, marketing_consent_at = COALESCE(CASE WHEN marketing_consent = 1 THEN marketing_consent_at END, ?), consent_text_version = ? WHERE id = ?').bind(now, CONSENT_TEXT_VERSION, id).run();
}
async function createAccount(db, { email, sub, verified, marketing, now }) {
  const id = randHex(16);
  await db.prepare('INSERT OR IGNORE INTO accounts (id, google_sub, email, email_verified, created_at, age_confirmed_at, marketing_consent, marketing_consent_at, consent_text_version, terms_version) VALUES (?,?,?,?,?,?,?,?,?,?)')
    .bind(id, sub || null, email, verified ? 1 : 0, now, now, marketing ? 1 : 0, marketing ? now : null, marketing ? CONSENT_TEXT_VERSION : null, TERMS_VERSION).run();
  return db.prepare('SELECT * FROM accounts WHERE email = ?').bind(email).first();   // INSERT OR IGNORE lost a race: we get the winner's row
}

// ---- routes ----
export async function authConfig(req, env) {
  return json({ enabled: true, google_client_id: env.GOOGLE_CLIENT_ID || null, email_enabled: !!getSender(env), min_age: 13, terms_version: TERMS_VERSION });
}

export async function google(req, env, cfg, now, opts = {}) {
  const { body, err } = await readJson(req, 8192); if (err) return bad(err);
  if (body.age_confirmed !== true) return bad('age_required');
  const net = await netKey(req, env, now);
  if (await bindingLimited(env, 'au:' + net) || await limited(env, 'ag:' + net, 60, now)) return bad('rate_limited', 429);
  let g;
  try { g = await verifyGoogleIdToken(body.credential, { clientId: env.GOOGLE_CLIENT_ID, now, fetchFn: opts.fetch || fetch }); }
  catch (e) { return e.code === 'not_configured' || e.code === 'keys_unavailable' ? bad(e.code, 503) : bad('invalid_token', 401); }
  const db = env.DB;
  let a = await db.prepare('SELECT * FROM accounts WHERE google_sub = ?').bind(g.sub).first();
  if (a) {
    if (a.email !== g.email && !(await db.prepare('SELECT 1 AS x FROM accounts WHERE email = ?').bind(g.email).first()))
      await db.prepare('UPDATE accounts SET email = ? WHERE id = ?').bind(g.email, a.id).run();   // the player changed their Google address
  } else {
    const byMail = await db.prepare('SELECT * FROM accounts WHERE email = ?').bind(g.email).first();
    if (byMail) {                                                     // duplicate account merging: same verified email = same person, one account
      if (byMail.google_sub && byMail.google_sub !== g.sub) return bad('email_conflict', 409);
      await db.prepare('UPDATE accounts SET google_sub = ?, email_verified = 1 WHERE id = ?').bind(g.sub, byMail.id).run();
      a = byMail;
    } else a = await createAccount(db, { email: g.email, sub: g.sub, verified: true, marketing: body.marketing_consent === true, now });
  }
  a = await db.prepare('SELECT * FROM accounts WHERE id = ?').bind(a.id).first();
  if (a.status !== 'active') return bad('suspended', 403);
  await consentUpdate(db, a.id, body.marketing_consent === true, now);
  a = await db.prepare('SELECT * FROM accounts WHERE id = ?').bind(a.id).first();
  return json({ ...(await newSession(env, a.id, 'google', now)), account: pub(a) });
}

export async function emailStart(req, env, cfg, now) {
  const sender = getSender(env);
  if (!sender) return bad('email_unavailable', 501);                   // honest: no sender configured, nothing is stored or counted
  const { body, err } = await readJson(req); if (err) return bad(err);
  const email = normEmail(body.email); if (!email) return bad('bad_email');
  if (body.age_confirmed !== true) return bad('age_required');
  const net = await netKey(req, env, now), eh = (await sha256(email)).slice(0, 24), db = env.DB;
  if (await bindingLimited(env, 'au:' + net) || await limited(env, 'es:' + net, 20, now) || await limited(env, 'ee:' + eh, 5, now)) return bad('rate_limited', 429);
  const last = await db.prepare('SELECT created_at FROM email_codes WHERE email = ? ORDER BY id DESC LIMIT 1').bind(email).first();
  if (last && now - last.created_at < CODE_COOLDOWN) return bad('too_soon', 429, { retry_after: CODE_COOLDOWN - (now - last.created_at) });
  await db.prepare('UPDATE email_codes SET used_at = ? WHERE email = ? AND used_at IS NULL').bind(now, email).run();   // only the newest code works
  const code = sixDigits();
  const ins = await db.prepare('INSERT INTO email_codes (email, code_hash, created_at, expires_at, want_marketing, consent_text_version) VALUES (?,?,?,?,?,?)')
    .bind(email, await hmac(env, email + '|' + code), now, now + CODE_TTL, body.marketing_consent === true ? 1 : 0, body.marketing_consent === true ? CONSENT_TEXT_VERSION : null).run();
  let sent = false;
  try { sent = await sender.send({ to: email, subject: 'Your Medieval Ages code: ' + code, text: `Your Medieval Ages sign-in code is ${code}.\nIt works once and expires in 10 minutes.\nIf you did not ask for it, ignore this email.` }); } catch { sent = false; }
  if (!sent) { await db.prepare('UPDATE email_codes SET used_at = ? WHERE id = ?').bind(now, ins.meta.last_row_id).run(); return bad('email_failed', 502); }
  return json({ ok: true, expires_in: CODE_TTL });
}

export async function emailVerify(req, env, cfg, now) {
  const { body, err } = await readJson(req); if (err) return bad(err);
  const email = normEmail(body.email), code = String(body.code ?? '').trim();
  if (!email || !/^\d{6}$/.test(code)) return bad('bad_code');
  const net = await netKey(req, env, now), eh = (await sha256(email)).slice(0, 24), db = env.DB;
  if (await bindingLimited(env, 'au:' + net) || await limited(env, 'vn:' + net, 60, now) || await limited(env, 've:' + eh, 15, now)) return bad('rate_limited', 429);
  const row = await db.prepare('SELECT * FROM email_codes WHERE email = ? AND used_at IS NULL ORDER BY id DESC LIMIT 1').bind(email).first();
  if (!row) return bad('bad_code');                                   // none, or already used (a replay lands here)
  if (row.expires_at <= now) return bad('code_expired');
  if (row.attempts >= CODE_MAX_ATTEMPTS) return bad('bad_code');
  const upd = await db.prepare('UPDATE email_codes SET attempts = attempts + 1 WHERE id = ? AND attempts < ?').bind(row.id, CODE_MAX_ATTEMPTS).run();
  if (!upd.meta.changes) return bad('bad_code');
  if (!safeEq(row.code_hash, await hmac(env, email + '|' + code))) return bad('bad_code');
  const use = await db.prepare('UPDATE email_codes SET used_at = ? WHERE id = ? AND used_at IS NULL').bind(now, row.id).run();
  if (!use.meta.changes) return bad('bad_code');                      // two verifies raced: only one wins, the code is single use
  let a = await db.prepare('SELECT * FROM accounts WHERE email = ?').bind(email).first();
  if (!a) a = await createAccount(db, { email, sub: null, verified: true, marketing: !!row.want_marketing, now });
  else await db.prepare('UPDATE accounts SET email_verified = 1 WHERE id = ?').bind(a.id).run();
  if (a.status !== 'active') return bad('suspended', 403);
  await consentUpdate(db, a.id, !!row.want_marketing, now);
  a = await db.prepare('SELECT * FROM accounts WHERE id = ?').bind(a.id).first();
  return json({ ...(await newSession(env, a.id, 'email', now)), account: pub(a) });
}

export async function me(req, env, cfg, now) {
  const s = await sessionOf(req, env, now); if (!s) return bad('unauthorized', 401);
  return json({ account: pub(s.account), expires_at: Math.max(s.account.expires_at, now + SESSION_DAYS * DAY - DAY) });
}
export async function logout(req, env, cfg, now) {
  const m = /^Bearer ([a-f0-9]{64})$/.exec(req.headers.get('authorization') || '');
  if (m) await env.DB.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(await sha256(m[1])).run();
  return json({ ok: true });                                          // always ok: logging out twice is fine
}
export async function setMarketing(req, env, cfg, now) {
  const s = await sessionOf(req, env, now); if (!s) return bad('unauthorized', 401);
  const { body, err } = await readJson(req); if (err) return bad(err);
  if (typeof body.consent !== 'boolean') return bad('bad_request');
  if (body.consent) await consentUpdate(env.DB, s.account.id, true, now);
  else await env.DB.prepare('UPDATE accounts SET marketing_consent = 0 WHERE id = ?').bind(s.account.id).run();   // withdrawal is immediate; the row keeps when it was given
  const a = await env.DB.prepare('SELECT * FROM accounts WHERE id = ?').bind(s.account.id).first();
  return json({ account: pub(a) });
}
// Attach an anonymous install (migration 0001) to the signed-in account. Proof of the install: its own id + token.
export async function linkInstall(req, env, cfg, now) {
  const s = await sessionOf(req, env, now); if (!s) return bad('unauthorized', 401);
  const { body, err } = await readJson(req); if (err) return bad(err);
  const iid = String(body.iid || ''), token = String(body.token || '');
  if (!/^[a-f0-9]{32}$/.test(iid) || !token) return bad('bad_request');
  const inst = await env.DB.prepare('SELECT token_hash, banned FROM installs WHERE iid = ?').bind(iid).first();
  if (!inst || inst.banned || !safeEq(inst.token_hash, await sha256(token))) return bad('unauthorized', 401);
  const cur = await env.DB.prepare('SELECT account_id FROM account_installs WHERE iid = ?').bind(iid).first();
  if (cur && cur.account_id !== s.account.id) return bad('install_taken', 409);
  if (!cur) await env.DB.prepare('INSERT INTO account_installs (iid, account_id, linked_at) VALUES (?,?,?)').bind(iid, s.account.id, now).run();
  return json({ ok: true });
}
export async function deleteAccount(req, env, cfg, now) {
  const s = await sessionOf(req, env, now); if (!s) return bad('unauthorized', 401);
  const { body, err } = await readJson(req); if (err) return bad(err);
  if (body.confirm !== true) return bad('confirm_required');
  const db = env.DB, id = s.account.id;
  await db.prepare('DELETE FROM sessions WHERE account_id = ?').bind(id).run();
  await db.prepare('DELETE FROM account_installs WHERE account_id = ?').bind(id).run();
  await db.prepare('DELETE FROM email_codes WHERE email = ?').bind(s.account.email).run();
  await db.prepare('DELETE FROM accounts WHERE id = ?').bind(id).run();
  return json({ ok: true });
}
export async function sweepAuth(env, now) {
  const a = await env.DB.prepare('DELETE FROM sessions WHERE expires_at < ?').bind(now).run();
  const b = await env.DB.prepare('DELETE FROM email_codes WHERE expires_at < ?').bind(now - DAY).run();
  return { sessions: a.meta?.changes || 0, codes: b.meta?.changes || 0 };
}

export const AUTH_ROUTES = {
  'GET /auth/config': authConfig, 'POST /auth/google': google, 'POST /auth/email/start': emailStart, 'POST /auth/email/verify': emailVerify,
  'GET /me': me, 'POST /auth/logout': logout, 'POST /me/marketing': setMarketing, 'POST /auth/link-install': linkInstall, 'POST /auth/delete': deleteAccount,
};
