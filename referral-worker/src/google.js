// Google ID token verification (Sign in with Google / Google Identity Services). No dependencies: Web Crypto only.
// The browser gets a signed JWT ("credential") from Google; this file proves it is genuine before any account is touched:
//   RS256 signature against Google's published keys (JWKS), iss, aud = OUR client id, exp / iat, email_verified, a stable sub.
export const JWKS_URL = 'https://www.googleapis.com/oauth2/v3/certs';
const ISSUERS = ['https://accounts.google.com', 'accounts.google.com'];
const LEEWAY = 60;                        // seconds of clock skew tolerated on exp / iat

const b64u = (s) => { s = s.replace(/-/g, '+').replace(/_/g, '/'); s += '='.repeat((4 - (s.length % 4)) % 4); const bin = atob(s); return Uint8Array.from(bin, (c) => c.charCodeAt(0)); };
const parseJson = (s) => JSON.parse(new TextDecoder().decode(b64u(s)));

// JWKS cache (per isolate). Refetched when the cached copy is older than its max-age (default 1 h, capped at 24 h), or ONCE per
// minute when a token names a kid we do not have (Google rotates keys). A failed fetch with a still-usable cached copy keeps the copy.
const cache = { keys: null, exp: 0, tried: 0 };
export function resetJwksCache() { cache.keys = null; cache.exp = 0; cache.tried = 0; }
async function loadKeys(fetchFn, nowMs, force) {
  if (cache.keys && !force && nowMs < cache.exp) return cache.keys;
  if (force && nowMs - cache.tried < 60_000 && cache.keys) return cache.keys;
  cache.tried = nowMs;
  try {
    const r = await fetchFn(JWKS_URL);
    if (!r.ok) throw new Error('jwks ' + r.status);
    const j = await r.json();
    if (!j || !Array.isArray(j.keys)) throw new Error('jwks shape');
    const m = /max-age=(\d+)/.exec(r.headers.get('cache-control') || '');
    const ttl = Math.min(Math.max(m ? Number(m[1]) : 3600, 60), 86400);
    cache.keys = j.keys; cache.exp = nowMs + ttl * 1000;
  } catch (e) { if (!cache.keys) throw e; }
  return cache.keys;
}

const fail = (code) => { const e = new Error(code); e.code = code; return e; };

// Returns { sub, email, email_verified: true, name?: never stored } or throws an Error whose .code says why.
export async function verifyGoogleIdToken(token, { clientId, now, fetchFn = fetch }) {
  if (!clientId) throw fail('not_configured');
  if (typeof token !== 'string' || token.length > 4096) throw fail('bad_token');
  const parts = token.split('.');
  if (parts.length !== 3 || parts.some((p) => !/^[A-Za-z0-9_-]+$/.test(p))) throw fail('bad_token');
  let header, claims;
  try { header = parseJson(parts[0]); claims = parseJson(parts[1]); } catch { throw fail('bad_token'); }
  if (header.alg !== 'RS256' || typeof header.kid !== 'string') throw fail('bad_alg');     // never "none", never HS256 with a public key
  const nowMs = now * 1000;
  let keys; try { keys = await loadKeys(fetchFn, nowMs, false); } catch { throw fail('keys_unavailable'); }
  let jwk = keys.find((k) => k.kid === header.kid && k.kty === 'RSA');
  if (!jwk) { try { keys = await loadKeys(fetchFn, nowMs, true); } catch { throw fail('keys_unavailable'); } jwk = keys.find((k) => k.kid === header.kid && k.kty === 'RSA'); }
  if (!jwk) throw fail('unknown_key');
  let ok = false;
  try {
    const key = await crypto.subtle.importKey('jwk', { kty: 'RSA', n: jwk.n, e: jwk.e, alg: 'RS256', ext: true }, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
    ok = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64u(parts[2]), new TextEncoder().encode(parts[0] + '.' + parts[1]));
  } catch { ok = false; }
  if (!ok) throw fail('bad_signature');
  if (!ISSUERS.includes(claims.iss)) throw fail('bad_iss');
  const aud = claims.aud;
  if (!(typeof aud === 'string' ? aud === clientId : false)) throw fail('bad_aud');
  if (!Number.isFinite(claims.exp) || claims.exp + LEEWAY < now) throw fail('expired');
  if (Number.isFinite(claims.iat) && claims.iat - LEEWAY > now) throw fail('bad_iat');
  if (!(claims.email_verified === true || claims.email_verified === 'true')) throw fail('email_unverified');
  if (typeof claims.sub !== 'string' || !claims.sub || claims.sub.length > 64) throw fail('bad_sub');
  const email = String(claims.email || '').trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length > 254) throw fail('bad_email');
  return { sub: claims.sub, email, email_verified: true };
}
