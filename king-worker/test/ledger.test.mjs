import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { openDb } from './sqlite-harness.mjs';
import * as L from '../src/ledger.js';
import { FakeAppleVerifier, FakeGoogleVerifier, redeemStorePurchase, accountStoreToken } from '../src/verifiers.js';
import { generateKeyPair, signEntitlement, verifyEntitlement } from '../src/token.js';
import { silverEconomyEnabled } from '../src/flags.js';

const json = (f) => JSON.parse(readFileSync(new URL('../catalog/' + f, import.meta.url), 'utf8'));
const real = L.buildCatalog(json('items.json'), json('relics.json'));
const cat = L.buildCatalog({ items: [
  { id: 'cloak', kind: 'cosmetic', priceSilver: 150, supply: { model: 'unlimited' }, tradable: false },
  { id: 'r_common', kind: 'relic', priceSilver: 1000, supply: { model: 'unlimited' }, tradable: false },
  { id: 'r_ltd', kind: 'relic', priceSilver: 500, supply: { model: 'limited', cap: 2 }, tradable: true },
  { id: 'r_uniq', kind: 'relic', priceSilver: 800, supply: { model: 'unique' }, tradable: true },
  { id: 'ship', kind: 'mount', priceSilver: 100, supply: { model: 'unlimited' }, tradable: false, artStatus: 'needs_art_bake' },
] });
let n = 0; const T = () => 1_700_000_000_000 + (n++);
async function fund(db, acct, silver, id = acct + silver + Math.random()) { return L.grant(db, { accountId: acct, silver, refId: id, now: T() }); }
async function inv(db) { const r = await L.checkInvariants(db, cat); assert.deepEqual(r.problems, []); }

test('catalog v1 is well formed and attributed with care', () => {
  const rel = [...real.items.values()].filter((i) => i.kind === 'relic');
  assert.ok(rel.length >= 12);
  for (const r of rel) {
    assert.ok(r.priceSilver > 0 && r.history.attribution && r.history.source && r.discovery.siteType && r.appearance.baseAsset, r.id);
    assert.match(r.history.attribution, /in the game's fiction|In the game's fiction/i, r.id);
    assert.notEqual(r.effect.rankedEnabled, true);
    if (r.effect.cap) assert.ok(r.effect.value <= r.effect.cap && r.effect.cap <= 5);
  }
  const f = real.get('ship_flagship_great_carrack');
  assert.equal(f.kind, 'mount'); assert.equal(f.artStatus, 'needs_art_bake'); assert.equal(f.tradable, false);
  assert.equal(f.gameState.repairCurrency, 'gold');
  assert.ok(real.get('cos_legendary_armor_gendarme'));
});

test('flag silver_economy defaults OFF', () => {
  assert.equal(silverEconomyEnabled({}), false);
  assert.equal(silverEconomyEnabled(undefined), false);
  assert.equal(silverEconomyEnabled({ SILVER_ECONOMY: '1' }), true);
});

test('store credit is idempotent by store transaction id; bound to one account', async () => {
  const db = openDb();
  const a = { accountId: 'A', platform: 'apple', storeTxnId: 't1', productId: 'silver_100', silver: 100, now: T() };
  assert.equal((await L.creditPurchase(db, a)).balance, 100);
  const again = await L.creditPurchase(db, a);
  assert.equal(again.idempotent, true); assert.equal(again.balance, 100);
  assert.equal((await L.creditPurchase(db, { ...a, accountId: 'B' })).error, 'purchase_bound_to_other_account');
  // concurrent replay
  const rs = await Promise.all([1, 2, 3].map(() => L.creditPurchase(db, { ...a, storeTxnId: 't2' })));
  assert.equal(await L.getBalance(db, 'A'), 200);
  assert.equal(rs.filter((r) => !r.idempotent).length, 1);
  await inv(db);
});

test('spend: no double spend, idempotent by requestId, never negative', async () => {
  const db = openDb(); await fund(db, 'A', 150);
  const rs = await Promise.all([1, 2, 3, 4].map((i) => L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'cloak', requestId: 'req' + i, now: T() })));
  assert.equal(rs.filter((r) => r.ok && !r.idempotent).length, 1);        // one cloak per account; silver 150 exactly once
  assert.equal(await L.getBalance(db, 'A'), 0);
  const same = await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'cloak', requestId: 'req1', now: T() });
  assert.ok(same.ok); assert.equal(await L.getBalance(db, 'A'), 0);
  assert.equal((await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'cloak', requestId: 'req1', now: T() })).idempotent, true);
  assert.equal((await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'r_common', requestId: 'req1', now: T() })).error, 'request_id_reused');
  assert.equal((await L.spend(db, { accountId: 'A', amount: 1, requestId: 's1', now: T() })).error, 'insufficient_silver');
  await fund(db, 'A', 100);
  const sp = await Promise.all([1, 2].map((i) => L.spend(db, { accountId: 'A', amount: 60, requestId: 'x' + i, now: T() })));
  assert.equal(sp.filter((r) => r.ok).length, 1); assert.equal(await L.getBalance(db, 'A'), 40);
  await inv(db);
});

test('relic needs discovery first; discovery is rate limited; price comes from catalog', async () => {
  const db = openDb(); await fund(db, 'A', 5000);
  assert.equal((await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'r_common', requestId: 'q', now: T() })).error, 'not_discovered');
  assert.equal((await L.discoverRelic(db, { catalog: cat, accountId: 'A', relicId: 'cloak', now: T() })).error, 'unknown_relic');
  const d = await L.discoverRelic(db, { catalog: cat, accountId: 'A', relicId: 'r_common', now: T() });
  assert.equal(d.relic.priceSilver, 1000);
  const p = await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'r_common', requestId: 'q2', now: T() });
  assert.ok(p.ok); assert.equal(await L.getBalance(db, 'A'), 4000);
  const rl = await L.discoverRelic(db, { catalog: L.buildCatalog({ items: [1, 2, 3].map((i) => ({ id: 'z' + i, kind: 'relic', priceSilver: 1, supply: { model: 'unlimited' } })) }), accountId: 'B', relicId: 'z1', now: T(), maxPerDay: 2 });
  assert.ok(rl.ok);
  await inv(db);
});

test('flagship with needs_art_bake is not for sale yet', async () => {
  const db = openDb(); await fund(db, 'A', 5000);
  assert.equal((await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'ship', requestId: 'q', now: T() })).error, 'not_for_sale');
});

test('unique relic race: two buyers, exactly one wins, loser keeps silver', async () => {
  const db = openDb(); await fund(db, 'A', 800); await fund(db, 'B', 800);
  for (const a of ['A', 'B']) await L.discoverRelic(db, { catalog: cat, accountId: a, relicId: 'r_uniq', now: T() });
  const [x, y] = await Promise.all(['A', 'B'].map((a) => L.purchaseItem(db, { catalog: cat, accountId: a, itemId: 'r_uniq', requestId: 'r-' + a, now: T() })));
  assert.equal([x, y].filter((r) => r.ok).length, 1);
  const loser = [x, y].find((r) => !r.ok); assert.equal(loser.error, 'unique_taken');
  const bals = [await L.getBalance(db, 'A'), await L.getBalance(db, 'B')].sort(); assert.deepEqual(bals, [0, 800]);
  await inv(db);
});

test('limited editions: serials 1..N, then sold out; serial reused only if revoked', async () => {
  const db = openDb(); const serials = [];
  for (const a of ['A', 'B', 'C']) {
    await fund(db, a, 500); await L.discoverRelic(db, { catalog: cat, accountId: a, relicId: 'r_ltd', now: T() });
    const r = await L.purchaseItem(db, { catalog: cat, accountId: a, itemId: 'r_ltd', requestId: 'p' + a, now: T() });
    serials.push(r.ok ? r.serial : r.error);
  }
  assert.deepEqual(serials, [1, 2, 'sold_out']);
  assert.equal(await L.getBalance(db, 'C'), 500);
  await inv(db);
});

test('refund after spend: negative balance, lock on spending, reversal restores', async () => {
  const db = openDb();
  await L.creditPurchase(db, { accountId: 'A', platform: 'google', storeTxnId: 'tok1', productId: 'silver_100', silver: 100, now: T() });
  await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'cloak', requestId: 'c', now: T() }).then((r) => assert.equal(r.error, 'insufficient_silver'));
  await L.creditPurchase(db, { accountId: 'A', platform: 'apple', storeTxnId: 'tx', productId: 'silver_520', silver: 520, now: T() });
  assert.ok((await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'cloak', requestId: 'c2', now: T() })).ok);   // balance 470
  assert.ok((await L.spend(db, { accountId: 'A', amount: 400, requestId: 'big', now: T() })).ok);                          // balance 70
  const r = await L.refundDebit(db, { platform: 'apple', storeTxnId: 'tx', now: T() });
  assert.equal(r.balance, -450); assert.equal(r.inDebt, true);
  assert.equal((await L.refundDebit(db, { platform: 'apple', storeTxnId: 'tx', now: T() })).idempotent, true);
  assert.equal(await L.getBalance(db, 'A'), -450);
  const e = await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'r_common', requestId: 'z', now: T() });
  assert.equal(e.error, 'not_discovered');
  await L.discoverRelic(db, { catalog: cat, accountId: 'A', relicId: 'r_common', now: T() });
  assert.equal((await L.purchaseItem(db, { catalog: cat, accountId: 'A', itemId: 'r_common', requestId: 'z2', now: T() })).error, 'account_in_debt');
  assert.equal((await L.spend(db, { accountId: 'A', amount: 1, requestId: 'z3', now: T() })).error, 'account_in_debt');
  assert.equal((await L.getMe(db, 'A')).inDebt, true);
  assert.equal((await L.refundReverse(db, { platform: 'apple', storeTxnId: 'tx', now: T() })).balance, 70);
  assert.equal((await L.refundDebit(db, { platform: 'apple', storeTxnId: 'nope', now: T() })).error, 'unknown_purchase');
  await inv(db);
});

test('ledger is append-only', async () => {
  const db = openDb(); await fund(db, 'A', 10);
  assert.throws(() => db.raw.exec('UPDATE ledger SET silverDelta=999'), /append-only/);
  assert.throws(() => db.raw.exec('DELETE FROM ledger'), /append-only/);
});

test('auction escrow and settle: sum of entries stays 0, no silver created or destroyed, item moves', async () => {
  const db = openDb();
  await db.run('INSERT INTO account_flags(accountId,createdAt) VALUES(?1,?2),(?3,?2)', ['S', 0, 'B']);
  await fund(db, 'B', 1500); await fund(db, 'C', 1500); await fund(db, 'S', 800);
  await L.discoverRelic(db, { catalog: cat, accountId: 'S', relicId: 'r_uniq', now: T() });
  const buy = await L.purchaseItem(db, { catalog: cat, accountId: 'S', itemId: 'r_uniq', requestId: 'own', now: T() });
  assert.ok(await L.tradeEligible(db, 'S', T()));
  assert.equal(await L.tradeEligible(db, 'S', 5, {}), false);             // too young
  assert.equal((await L.listForAuction(db, { catalog: cat, instanceId: buy.instanceId, sellerId: 'S', auctionId: 'au1', now: T() })).ok, true);
  assert.equal((await L.listForAuction(db, { catalog: cat, instanceId: buy.instanceId, sellerId: 'S', auctionId: 'au1', now: T() })).error, 'not_owner');
  assert.ok((await L.escrowBid(db, { auctionId: 'au1', bidderId: 'B', amount: 1000, requestId: 'b1', now: T() })).ok);
  assert.ok((await L.escrowBid(db, { auctionId: 'au1', bidderId: 'C', amount: 1200, requestId: 'b2', now: T() })).ok);
  assert.equal((await L.escrowBid(db, { auctionId: 'au1', bidderId: 'B', amount: 9999, requestId: 'b3', now: T() })).error, 'insufficient_silver');
  assert.ok((await L.releaseBid(db, { auctionId: 'au1', bidderId: 'B', amount: 1000, requestId: 'rel1', now: T() })).ok);
  assert.equal((await L.settleAuction(db, { auctionId: 'au1', instanceId: buy.instanceId, sellerId: 'S', buyerId: 'B', amount: 1200, requestId: 'bad', now: T() })).ok, false); // B did not escrow 1200
  const s = await L.settleAuction(db, { auctionId: 'au1', instanceId: buy.instanceId, sellerId: 'S', buyerId: 'C', amount: 1200, feeBps: 500, requestId: 'set1', now: T() });
  assert.deepEqual([s.ok, s.fee], [true, 60]);
  assert.equal((await L.settleAuction(db, { auctionId: 'au1', instanceId: buy.instanceId, sellerId: 'S', buyerId: 'C', amount: 1200, requestId: 'set1', now: T() })).idempotent, true);
  assert.equal(await L.getBalance(db, 'S'), 1140); assert.equal(await L.getBalance(db, 'C'), 300);
  assert.equal(await L.getBalance(db, 'B'), 1500); assert.equal(await L.getBalance(db, L.escrowAccount('au1')), 0);
  assert.equal(await L.getBalance(db, L.SYS.fees), 60);
  const me = await L.getMe(db, 'C'); assert.equal(me.items[0].itemId, 'r_uniq'); assert.equal(me.items[0].serial, 1);
  assert.equal((await L.getMe(db, 'S')).items.length, 0);
  const hist = await db.all("SELECT via FROM ownership_history WHERE instanceId=?1 ORDER BY id", [buy.instanceId]);
  assert.deepEqual(hist.map((h) => h.via), ['purchase', 'list', 'auction']);
  await inv(db);
});

test('settle fails safely when escrow is short or the item is not escrowed', async () => {
  const db = openDb(); await fund(db, 'S', 800); await fund(db, 'B', 2000);
  await L.discoverRelic(db, { catalog: cat, accountId: 'S', relicId: 'r_uniq', now: T() });
  const buy = await L.purchaseItem(db, { catalog: cat, accountId: 'S', itemId: 'r_uniq', requestId: 'o', now: T() });
  await L.escrowBid(db, { auctionId: 'a', bidderId: 'B', amount: 1000, requestId: 'b', now: T() });
  const r = await L.settleAuction(db, { auctionId: 'a', instanceId: buy.instanceId, sellerId: 'S', buyerId: 'B', amount: 1000, requestId: 's', now: T() });
  assert.equal(r.ok, false);                                              // item not listed (status owned)
  assert.equal(await L.getBalance(db, 'S'), 0); assert.equal(await L.getBalance(db, L.escrowAccount('a')), 1000);
  await inv(db);
});

test('concurrent purchases across many accounts keep invariants', async () => {
  const db = openDb(); const accts = Array.from({ length: 12 }, (_, i) => 'U' + i);
  for (const a of accts) { await fund(db, a, 600); await L.discoverRelic(db, { catalog: cat, accountId: a, relicId: 'r_ltd', now: T() }); }
  const rs = await Promise.all(accts.flatMap((a) => [0, 1].map((k) => L.purchaseItem(db, { catalog: cat, accountId: a, itemId: 'r_ltd', requestId: a + k, now: T() }))));
  assert.equal(rs.filter((r) => r.ok && !r.idempotent).length, 2);
  await inv(db);
});

test('store redeem: Apple and Google with fake verifiers, account binding, environment, pending, unknown product', async () => {
  const db = openDb(); const secret = 'test-secret';
  const apple = new FakeAppleVerifier(), google = new FakeGoogleVerifier();
  const packs = json('silver_packs.json').packs;
  const tokA = await accountStoreToken('A', secret), tokB = await accountStoreToken('B', secret);
  assert.match(tokA, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-8[0-9a-f]{3}-[0-9a-f]{12}$/);
  const ctx = { db, creditPurchase: L.creditPurchase, verifiers: { apple, google }, packs, secret, now: T() };
  apple.add({ transactionId: 'a1', productId: 'silver_520', appAccountToken: tokA });
  assert.equal((await redeemStorePurchase({ ...ctx, accountId: 'A', platform: 'apple', receipt: { signedTransaction: 'a1' } })).balance, 520);
  assert.equal((await redeemStorePurchase({ ...ctx, accountId: 'A', platform: 'apple', receipt: { signedTransaction: 'a1' } })).idempotent, true);
  assert.equal((await redeemStorePurchase({ ...ctx, accountId: 'B', platform: 'apple', receipt: { signedTransaction: 'a1' } })).error, 'account_mismatch');
  apple.add({ transactionId: 'a2', productId: 'silver_100', appAccountToken: tokA, environment: 'Sandbox' });
  assert.equal((await redeemStorePurchase({ ...ctx, accountId: 'A', platform: 'apple', receipt: { signedTransaction: 'a2' } })).error, 'wrong_environment');
  apple.add({ transactionId: 'a3', productId: 'bogus', appAccountToken: tokA });
  assert.equal((await redeemStorePurchase({ ...ctx, accountId: 'A', platform: 'apple', receipt: { signedTransaction: 'a3' } })).error, 'unknown_product');
  assert.equal((await redeemStorePurchase({ ...ctx, accountId: 'A', platform: 'apple', receipt: { signedTransaction: 'forged' } })).error, 'invalid_receipt');
  google.add({ productId: 'silver_1100', purchaseToken: 'g1', obfuscatedExternalAccountId: tokB });
  assert.equal((await redeemStorePurchase({ ...ctx, accountId: 'B', platform: 'google', receipt: { productId: 'silver_1100', purchaseToken: 'g1' } })).balance, 1100);
  google.add({ productId: 'silver_100', purchaseToken: 'g2', obfuscatedExternalAccountId: tokB, purchaseState: 2 });
  assert.equal((await redeemStorePurchase({ ...ctx, accountId: 'B', platform: 'google', receipt: { productId: 'silver_100', purchaseToken: 'g2' } })).error, 'not_purchased');
  await inv(db);
});

test('entitlement token: verifies with public key only, expires, tamper-proof', async () => {
  const { privateKey, publicKey } = await generateKeyPair(); const now = T();
  const tok = await signEntitlement(privateKey, { accountId: 'A', items: ['r_uniq', 'cloak'], silverDebt: false, recoverUntil: now + 5, now });
  const p = await verifyEntitlement(publicKey, tok, now + 1000);
  assert.equal(p.sub, 'A'); assert.deepEqual(p.items, ['r_uniq', 'cloak']); assert.equal(p.recoverUntil, now + 5);
  assert.equal(await verifyEntitlement(publicKey, tok, now + 25 * 3600e3), null);          // expired
  const [h, b, s] = tok.split('.'); const forged = JSON.parse(Buffer.from(b, 'base64url').toString()); forged.items.push('r_extra');
  const bad = [h, Buffer.from(JSON.stringify(forged)).toString('base64url'), s].join('.');
  assert.equal(await verifyEntitlement(publicKey, bad, now + 1), null);
  const other = await generateKeyPair(); assert.equal(await verifyEntitlement(other.publicKey, tok, now + 1), null);
});

test('defeat and recovery: server stamps, idempotent, an old save can never shorten the cooldown', async () => {
  const db = openDb(); const t0 = T();
  const k1 = await L.reportDefeat(db, { accountId: 'A', refId: 'raid1', now: t0 });
  assert.equal(k1.recoverUntil, t0 + 60_000); assert.equal(k1.defeatCount, 1);
  assert.equal((await L.reportDefeat(db, { accountId: 'A', refId: 'raid1', now: t0 + 5 })).defeatCount, 1);   // replay no-op
  // old save (recoverUntil 0, written before the defeat) is restored: merge keeps the server's deadline
  assert.equal(L.mergeRecoverUntil(0, k1.recoverUntil), t0 + 60_000);
  assert.equal(L.mergeRecoverUntil(t0 + 90_000, k1.recoverUntil), t0 + 90_000);             // a later local deadline stays
  // clock rewind / device switch: remaining time is computed against SERVER now
  assert.equal(L.recoveryRemainingMs(k1.recoverUntil, t0 + 10_000), 50_000);
  assert.equal(L.recoveryRemainingMs(k1.recoverUntil, t0 + 70_000), 0);
  // the database refuses to lower the deadline
  assert.throws(() => db.raw.exec("UPDATE king_status SET recoverUntil=0 WHERE accountId='A'"), /monotonic/);
  // a quicker second defeat never shortens, a later one extends
  const k2 = await L.reportDefeat(db, { accountId: 'A', refId: 'raid2', now: t0 + 1000, cooldownMs: 1000 });
  assert.equal(k2.recoverUntil, t0 + 60_000); assert.equal(k2.defeatCount, 2);
  const k3 = await L.reportDefeat(db, { accountId: 'A', refId: 'raid3', now: t0 + 61_000 });
  assert.equal(k3.recoverUntil, t0 + 121_000);
  // defeat never touches silver or ownership
  assert.equal(await L.getBalance(db, 'A'), 0);
});

test('defeat and ship destruction never lose purchases and never cost silver', async () => {
  const db = openDb(); await fund(db, 'A', 700);
  const flag = { id: 'flag', kind: 'mount', priceSilver: 500, supply: { model: 'unlimited' }, tradable: false };
  const c = L.buildCatalog({ items: [flag] });
  const buy = await L.purchaseItem(db, { catalog: c, accountId: 'A', itemId: 'flag', requestId: 'f', now: T() });
  const before = await L.getBalance(db, 'A'); const t0 = T();
  await L.reportDefeat(db, { accountId: 'A', refId: 'd1', now: t0 });
  const s1 = await L.reportShipDestroyed(db, { instanceId: buy.instanceId, refId: 'sink1', now: t0, cooldownMs: 600_000, repairCostGold: 2500 });
  await L.reportShipDestroyed(db, { instanceId: buy.instanceId, refId: 'sink1', now: t0 + 1, cooldownMs: 600_000 });   // replay
  assert.equal(s1.availableAfter, t0 + 600_000);
  assert.equal((await db.all('SELECT destroyCount FROM item_state', []))[0].destroyCount, 1);
  const me = await L.getMe(db, 'A');
  assert.equal(me.items.length, 1); assert.equal(me.items[0].status, 'owned'); assert.equal(me.balance, before);
  assert.equal((await L.purchaseItem(db, { catalog: c, accountId: 'A', itemId: 'flag', requestId: 'f2', now: T() })).error, 'already_owned'); // never re-bought
  assert.throws(() => db.raw.exec('UPDATE item_state SET availableAfter=0'), /monotonic/);
  await inv(db);
});
