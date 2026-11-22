// Shared helpers: crypto, validation, config, rate limiting, CORS. No third-party dependencies.
export const CODE_ALPHABET = 'ABCDEFGHJKMNPQRSTVWXYZ23456789';   // 30 symbols: no 0 O 1 I L U (unambiguous; U dropped like Crockford)
export const COUNTABLE_PLATS = ['ios', 'android'];               // only native store installs recruit or are recruited; web and mac never count
export const PLATS = ['ios', 'android', 'mac', 'web'];

export const DEFAULTS = {
  accounts_enabled: 1,       // browser accounts (src/auth.js); they only exist once the owner deploys, this is the server-side kill switch
  referral_enabled: 0,       // master switch, OFF: every referral endpoint answers 'disabled'
  min_match_secs: 180,       // server-time minimum between match/start and match/complete
  match_max_secs: 21600,     // a nonce older than this is expired
  tolerance: 0.25,           // client-reported secs must be within 25% (or 10 s) of the server's elapsed time
  redeem_window_days: 7,     // a code can only be entered by an install this young (client-claimed age and server age)
  max_per_net: 2,            // more than this many recruits of one referrer from one network in the window -> held
  net_window_days: 7,        // also the bucket length of the network hash
  velocity_24h: 3,           // a referrer's 4th verified recruit inside 24 h is held
  one_sitting_secs: 240,     // redeem -> verified completion faster than this is a one-sitting farm pattern -> held
  hold_hours: 72,            // held recruits release by themselves after this unless an admin rejected them (0 = manual only)
  rl_register_net_hr: 30, rl_redeem_hr: 10, rl_match_hr: 60, rl_me_hr: 120,
};

export const json = (obj, status = 200, extra = {}) => new Response(JSON.stringify(obj), { status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store', ...extra } });
export const bad = (error, status = 400, more = {}) => json({ error, ...more }, status);

export const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
export const randHex = (bytes) => hex(crypto.getRandomValues(new Uint8Array(bytes)));
export async function sha256(s) { return hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s))); }
export function safeEq(a, b) {                                   // constant-time string compare
  a = String(a); b = String(b); let d = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return d === 0;
}
export function makeCode() {
  const r = crypto.getRandomValues(new Uint8Array(8)); let s = '';
  for (const b of r) s += CODE_ALPHABET[b % CODE_ALPHABET.length];
  return s;
}
export const validCode = (c) => c.length === 8 && [...c].every((ch) => CODE_ALPHABET.includes(ch));
export const cleanCode = (c) => { c = String(c ?? '').toUpperCase().replace(/[\s-]/g, ''); return validCode(c) ? c : null; };

// Network key: the /24 (IPv4) or /48 (IPv6) prefix, never stored. Stored only as a salted, week-bucketed hash.
export function netPrefix(ip) {
  ip = String(ip || '').trim(); if (!ip) return null;
  const m = ip.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.\d{1,3}$/);
  if (m) return `4:${m[1]}.${m[2]}.${m[3]}`;
  if (ip.includes(':')) {
    let [h, t = ''] = ip.split('::'); const a = h ? h.split(':') : [], b = t ? t.split(':') : [];
    const full = ip.includes('::') ? [...a, ...Array(Math.max(0, 8 - a.length - b.length)).fill('0'), ...b] : a;
    if (full.length === 8) return '6:' + full.slice(0, 3).map((x) => x.padStart(4, '0')).join(':');
  }
  return null;
}
export async function netHash(req, env, nowSec, windowDays) {
  const p = netPrefix(req.headers.get('cf-connecting-ip'));
  if (!p) return null;
  const bucket = Math.floor(nowSec / 86400 / windowDays);
  return (await sha256(`${env.NET_PEPPER || 'dev-pepper'}|${bucket}|${p}`)).slice(0, 24);
}

export async function loadConfig(env) {
  const out = { ...DEFAULTS };
  try { for (const r of (await env.DB.prepare('SELECT k, v FROM config').all()).results || []) if (r.k in DEFAULTS) { const n = Number(r.v); if (Number.isFinite(n)) out[r.k] = n; } } catch { /* not migrated: defaults, which are OFF */ }
  return out;
}

// Rate limit: the free Cloudflare Rate Limiting binding when present (coarse, per network), plus an exact D1 counter per key and hour.
export async function limited(env, key, max, nowSec, win = 3600) {
  const w = Math.floor(nowSec / win);
  const r = await env.DB.prepare('INSERT INTO rate_limits (k, win, n) VALUES (?, ?, 1) ON CONFLICT(k) DO UPDATE SET n = CASE WHEN win = excluded.win THEN n + 1 ELSE 1 END, win = excluded.win RETURNING n').bind(key, w).first();
  return (r?.n || 0) > max;
}
export async function bindingLimited(env, key) {
  try { if (env.RL && typeof env.RL.limit === 'function') return !(await env.RL.limit({ key })).success; } catch { /* binding trouble never blocks players */ }
  return false;
}

const ORIGINS = ['https://medieval-ages.pages.dev', 'null'];     // file:// pages (the iOS/Mac shells) send Origin: null
export function cors(req, env) {
  const o = req.headers.get('origin') || '';
  const allow = String(env.ALLOWED_ORIGINS || '').split(',').map((s) => s.trim()).filter(Boolean);
  const ok = allow.length ? allow.includes(o) || o === 'null' : true;   // default: any origin may call; every state-changing call still needs the install token
  return { 'access-control-allow-origin': ok ? (o && o !== 'null' ? o : '*') : (ORIGINS[0]), 'access-control-allow-methods': 'GET, POST, OPTIONS', 'access-control-allow-headers': 'content-type, authorization', 'access-control-max-age': '600', vary: 'origin' };
}
export async function readJson(req, max = 4096) {
  const t = await req.text();
  if (t.length > max) return { err: 'too_large' };
  try { const b = t ? JSON.parse(t) : {}; return b && typeof b === 'object' && !Array.isArray(b) ? { body: b } : { err: 'bad_json' }; } catch { return { err: 'bad_json' }; }
}
