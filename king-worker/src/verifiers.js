// Store receipt verification: INTERFACES + FAKES only. No real store is ever called from this repo's tests.
//
// REAL IMPLEMENTATION NOTES (not built; see docs/KING_ECONOMY.md section 3):
//  Apple (StoreKit 2 / App Store Server API): client sends the signed transaction JWS. Worker must
//   1) read header x5c (leaf, intermediate, root), 2) verify the chain to Apple's Root CA G3 (pin the DER cert in the
//   Worker bundle; check leaf has the Mac App Store receipt-signing OID extension), 3) verify the ES256 signature with the
//   leaf key via WebCrypto, 4) check bundleId, environment (Production only in prod), productId in our pack list,
//   type == Consumable, revocationDate absent, appAccountToken == accountStoreToken(accountId), 5) credit keyed by
//   transactionId. Library: apple/app-store-server-library-node SignedDataVerifier (MIT) is Node-oriented: verify it
//   runs under Workers' nodejs_compat or implement the ~100 lines on WebCrypto + a small X.509 parser.
//   Refunds: App Store Server Notifications V2 (REFUND, REFUND_REVERSED, CONSUMPTION_REQUEST) - verify signedPayload
//   the same way, then refundDebit / refundReverse.
//  Google (Play Billing): client sends productId + purchaseToken. Worker gets an OAuth2 access token with a service
//   account (JWT bearer, scope androidpublisher; secret in Worker secret store), calls
//   GET androidpublisher/v3/applications/{pkg}/purchases/products/{productId}/tokens/{token}, requires purchaseState==0
//   (PURCHASED; never PENDING), checks obfuscatedExternalAccountId == accountStoreToken(accountId), credits keyed by
//   purchaseToken (NOT orderId), then purchases.products:consume (server side, within 3 days or Google auto-refunds).
//   Refunds: Voided Purchases API poll and/or RTDN (Pub/Sub push to the Worker).

// Deterministic per-account token, UUID-shaped (Apple appAccountToken must be a UUID; Google obfuscated ids are opaque).
export async function accountStoreToken(accountId, secret) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const h = Buffer.from(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode('store-token:' + accountId))).toString('hex');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`;
}

// Interfaces (JSDoc): verifyApple(signedTransaction) -> {ok, transactionId, productId, appAccountToken, environment, bundleId, revoked, type}
//                     verifyGoogle({productId, purchaseToken}) -> {ok, purchaseState, orderId, obfuscatedExternalAccountId, productId}
export class FakeAppleVerifier {
  constructor() { this.txns = new Map(); }
  add(t) { this.txns.set(t.transactionId, { bundleId: 'app.fake', environment: 'Production', type: 'Consumable', revoked: false, ...t }); return t.transactionId; }
  async verifyApple(signed) { const t = this.txns.get(signed); return t ? { ok: true, ...t } : { ok: false, error: 'bad_signature' }; }
}
export class FakeGoogleVerifier {
  constructor() { this.tokens = new Map(); }
  add(t) { this.tokens.set(t.purchaseToken, { purchaseState: 0, orderId: 'GPA.fake', ...t }); return t.purchaseToken; }
  async verifyGoogle({ productId, purchaseToken }) {
    const t = this.tokens.get(purchaseToken);
    return t && t.productId === productId ? { ok: true, ...t } : { ok: false, error: 'not_found' };
  }
}

// Verify a store receipt and credit silver. Product -> silver ALWAYS from our pack list, never from the client.
export async function redeemStorePurchase({ db, creditPurchase, verifiers, packs, secret, accountId, platform, receipt, now, expectEnvironment = 'Production' }) {
  const expected = await accountStoreToken(accountId, secret);
  if (platform === 'apple') {
    const v = await verifiers.apple.verifyApple(receipt.signedTransaction);
    if (!v.ok) return { ok: false, error: 'invalid_receipt' };
    if (v.environment !== expectEnvironment) return { ok: false, error: 'wrong_environment' };
    if (v.revoked) return { ok: false, error: 'revoked' };
    if (v.type !== 'Consumable') return { ok: false, error: 'wrong_product_type' };
    if (v.appAccountToken !== expected) return { ok: false, error: 'account_mismatch' };
    const pack = packs.find((p) => p.productId === v.productId);
    if (!pack) return { ok: false, error: 'unknown_product' };
    return creditPurchase(db, { accountId, platform, storeTxnId: v.transactionId, productId: pack.productId, silver: pack.silver + (pack.bonusSilver || 0), now });
  }
  if (platform === 'google') {
    const v = await verifiers.google.verifyGoogle({ productId: receipt.productId, purchaseToken: receipt.purchaseToken });
    if (!v.ok) return { ok: false, error: 'invalid_receipt' };
    if (v.purchaseState !== 0) return { ok: false, error: 'not_purchased' };            // PENDING / CANCELED: no grant
    if (v.obfuscatedExternalAccountId !== expected) return { ok: false, error: 'account_mismatch' };
    const pack = packs.find((p) => p.productId === receipt.productId);
    if (!pack) return { ok: false, error: 'unknown_product' };
    return creditPurchase(db, { accountId, platform, storeTxnId: receipt.purchaseToken, productId: pack.productId, silver: pack.silver + (pack.bonusSilver || 0), orderId: v.orderId, now });
  }
  return { ok: false, error: 'bad_platform' };
}
