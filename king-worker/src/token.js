// Short-lived entitlement token, ES256 (ECDSA P-256), JWT-shaped. The Worker signs with the private key;
// the game and the multiplayer relay verify with the PUBLIC key only (a compromised relay cannot mint tokens).
const enc = new TextEncoder();
const b64u = (buf) => Buffer.from(buf).toString('base64url');
const unb64u = (s) => Buffer.from(s, 'base64url');

export async function generateKeyPair() {
  return crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
}

export async function itemsHash(itemIds) {
  const d = await crypto.subtle.digest('SHA-256', enc.encode([...itemIds].sort().join('|')));
  return b64u(d).slice(0, 22);
}

export async function signEntitlement(privateKey, { accountId, items, silverDebt, recoverUntil, now, ttlMs = 24 * 3600e3 }) {
  const payload = { sub: accountId, iat: now, exp: now + ttlMs, items, ih: await itemsHash(items),
    premiumLocked: !!silverDebt, recoverUntil: recoverUntil || 0, v: 1 };
  const head = b64u(enc.encode(JSON.stringify({ alg: 'ES256', typ: 'KET' })));
  const body = b64u(enc.encode(JSON.stringify(payload)));
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, privateKey, enc.encode(head + '.' + body));
  return head + '.' + body + '.' + b64u(sig);
}

// Returns the payload or null (bad signature, expired, tampered items list).
export async function verifyEntitlement(publicKey, token, now) {
  try {
    const [h, b, s] = token.split('.');
    if (!h || !b || !s) return null;
    const ok = await crypto.subtle.verify({ name: 'ECDSA', hash: 'SHA-256' }, publicKey, unb64u(s), enc.encode(h + '.' + b));
    if (!ok) return null;
    const p = JSON.parse(unb64u(b).toString());
    if (p.exp <= now) return null;
    if (p.ih !== (await itemsHash(p.items))) return null;
    return p;
  } catch { return null; }
}
