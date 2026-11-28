// The store receipt path, end to end, on the D1-shaped stand-in rather than a hand-rolled stub.
// Every case here is one that costs real money if it is wrong: a replay that grants twice, an
// unknown product that still credits, a revoked receipt that keeps its silver, and a receipt
// redeemed against the wrong account.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { openD1, applyMigrations, ledgerAdapter } from './d1.mjs';
import * as L from '../src/ledger.js';
import { FakeAppleVerifier, FakeGoogleVerifier, redeemStorePurchase, accountStoreToken } from '../src/verifiers.js';

const packs = JSON.parse(readFileSync(new URL('../catalog/silver_packs.json', import.meta.url), 'utf8')).packs;
const SECRET = 'test-store-token-secret';
const NOW = 1_700_000_000_000;
let clock = 0;
const T = () => NOW + clock++;
const catalog = L.buildCatalog(JSON.parse(readFileSync(new URL('../catalog/items.json', import.meta.url), 'utf8')),
  JSON.parse(readFileSync(new URL('../catalog/relics.json', import.meta.url), 'utf8')));

// A fresh worker environment: D1 stand-in plus both store fakes, wired the way the Worker wires them.
async function env() {
  const d1 = openD1();
  applyMigrations(d1);
  const db = ledgerAdapter(d1);
  const apple = new FakeAppleVerifier(), google = new FakeGoogleVerifier();
  const ctx = { db, creditPurchase: L.creditPurchase, verifiers: { apple, google }, packs, secret: SECRET };
  const tokA = await accountStoreToken('A', SECRET);
  const tokB = await accountStoreToken('B', SECRET);
  return { d1, db, apple, google, ctx, tokA, tokB };
}
const redeem = (ctx, accountId, extra) => redeemStorePurchase({ ...ctx, accountId, now: T(), ...extra });
const balance = (db, a) => L.getBalance(db, a);
async function rows(d1, sql, ...params) {
  if (params.length) return await d1.prepare(sql).bind(...params).all();
  return await d1.prepare(sql).all();
}
async function clean(db) { const r = await L.checkInvariants(db, catalog); assert.deepEqual(r.problems, []); }

test('apple: a good receipt credits the pack total once, and a replay is a no-op', async () => {
  const { d1, db, apple, ctx, tokA } = await env();
  apple.add({ transactionId: 'apl-1', productId: 'silver_520', appAccountToken: tokA });
  const first = await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-1' } });
  assert.equal(first.ok, true);
  assert.equal(first.balance, 520);                       // 500 plus the 20 bonus, never from the client
  const replay = await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-1' } });
  assert.equal(replay.ok, true);
  assert.equal(replay.idempotent, true);
  assert.equal(await balance(db, 'A'), 520);
  assert.equal((await rows(d1, 'SELECT COUNT(*) AS n FROM store_purchases')).results[0].n, 1);
  assert.equal((await rows(d1, "SELECT COUNT(*) AS n FROM ledger WHERE kind='purchase_credit'")).results[0].n, 2); // account and system:store
  await clean(db);
});

test('apple: an unknown product is refused and grants nothing', async () => {
  const { d1, db, apple, ctx, tokA } = await env();
  apple.add({ transactionId: 'apl-2', productId: 'silver_999999', appAccountToken: tokA });
  const r = await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-2' } });
  assert.deepEqual(r, { ok: false, error: 'unknown_product' });
  assert.equal(await balance(db, 'A'), 0);
  assert.equal((await rows(d1, 'SELECT COUNT(*) AS n FROM store_purchases')).results[0].n, 0);
  assert.equal((await rows(d1, 'SELECT COUNT(*) AS n FROM ledger')).results[0].n, 0);
});

test('apple: a revoked receipt is refused at redeem time', async () => {
  const { db, apple, ctx, tokA } = await env();
  apple.add({ transactionId: 'apl-3', productId: 'silver_100', appAccountToken: tokA, revoked: true });
  assert.deepEqual(await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-3' } }), { ok: false, error: 'revoked' });
  assert.equal(await balance(db, 'A'), 0);
});

test('apple: a receipt under another account token is refused', async () => {
  const { db, apple, ctx, tokB } = await env();
  apple.add({ transactionId: 'apl-4', productId: 'silver_100', appAccountToken: tokB });
  assert.deepEqual(await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-4' } }), { ok: false, error: 'account_mismatch' });
  assert.equal(await balance(db, 'A'), 0);
  assert.equal(await balance(db, 'B'), 0);
});

test('apple: sandbox receipts and non-consumables are refused in production', async () => {
  const { db, apple, ctx, tokA } = await env();
  apple.add({ transactionId: 'apl-5', productId: 'silver_100', appAccountToken: tokA, environment: 'Sandbox' });
  apple.add({ transactionId: 'apl-6', productId: 'silver_100', appAccountToken: tokA, type: 'Auto-Renewable Subscription' });
  assert.equal((await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-5' } })).error, 'wrong_environment');
  assert.equal((await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-6' } })).error, 'wrong_product_type');
  assert.equal(await balance(db, 'A'), 0);
});

test('refund after credit takes the silver back, once, and records a strike', async () => {
  const { d1, db, apple, ctx, tokA } = await env();
  apple.add({ transactionId: 'apl-7', productId: 'silver_100', appAccountToken: tokA });
  await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-7' } });
  const r1 = await L.refundDebit(db, { platform: 'apple', storeTxnId: 'apl-7', now: T() });
  assert.equal(r1.ok, true);
  assert.equal(r1.balance, 0);
  const r2 = await L.refundDebit(db, { platform: 'apple', storeTxnId: 'apl-7', now: T() });
  assert.equal(r2.idempotent, true);
  assert.equal(await balance(db, 'A'), 0);
  assert.equal((await rows(d1, 'SELECT status FROM store_purchases WHERE storeTxnId=?1', 'apl-7')).results[0].status, 'refunded');
  assert.equal((await rows(d1, 'SELECT strikes FROM account_flags WHERE accountId=?1', 'A')).results[0].strikes, 1);
  await clean(db);
});

test('a refund that arrives before the credit is retried, not lost', async () => {
  const { db } = await env();
  assert.deepEqual(await L.refundDebit(db, { platform: 'apple', storeTxnId: 'apl-early', now: T() }), { ok: false, error: 'unknown_purchase' });
});

test('refund reversal gives the silver back and restores the purchase', async () => {
  const { d1, db, apple, ctx, tokA } = await env();
  apple.add({ transactionId: 'apl-8', productId: 'silver_1100', appAccountToken: tokA });
  await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-8' } });
  await L.refundDebit(db, { platform: 'apple', storeTxnId: 'apl-8', now: T() });
  const back = await L.refundReverse(db, { platform: 'apple', storeTxnId: 'apl-8', now: T() });
  assert.equal(back.balance, 1100);
  assert.equal((await rows(d1, 'SELECT status FROM store_purchases WHERE storeTxnId=?1', 'apl-8')).results[0].status, 'credited');
  assert.equal((await L.refundReverse(db, { platform: 'apple', storeTxnId: 'apl-8', now: T() })).idempotent, true);
  await clean(db);
});

test('a refund after the silver was spent leaves debt, and debt blocks spending', async () => {
  const { db, apple, ctx, tokA } = await env();
  apple.add({ transactionId: 'apl-9', productId: 'silver_100', appAccountToken: tokA });
  await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-9' } });
  // spend it through the game's own path: a 100 silver item that is for sale
  const cheap = L.buildCatalog({ items: [
    { id: 'cloth', kind: 'cosmetic', priceSilver: 100, supply: { model: 'unlimited' }, tradable: false },
    { id: 'cloth2', kind: 'cosmetic', priceSilver: 100, supply: { model: 'unlimited' }, tradable: false },
  ] });
  assert.equal((await L.purchaseItem(db, { catalog: cheap, accountId: 'A', itemId: 'cloth', requestId: 'rq1', now: T() })).ok, true);
  const r = await L.refundDebit(db, { platform: 'apple', storeTxnId: 'apl-9', now: T() });
  assert.equal(r.balance, -100);
  assert.equal(r.inDebt, true);
  assert.equal((await L.purchaseItem(db, { catalog: cheap, accountId: 'A', itemId: 'cloth2', requestId: 'rq2', now: T() })).error, 'account_in_debt');
  await clean(db);
});

test('google: good receipt credits by purchaseToken, replay is a no-op', async () => {
  const { d1, db, google, ctx, tokB } = await env();
  google.add({ productId: 'silver_6000', purchaseToken: 'goog-1', obfuscatedExternalAccountId: tokB, orderId: 'GPA.1' });
  const first = await redeem(ctx, 'B', { platform: 'google', receipt: { productId: 'silver_6000', purchaseToken: 'goog-1' } });
  assert.equal(first.balance, 6000);
  const replay = await redeem(ctx, 'B', { platform: 'google', receipt: { productId: 'silver_6000', purchaseToken: 'goog-1' } });
  assert.equal(replay.idempotent, true);
  assert.equal(await balance(db, 'B'), 6000);
  assert.equal((await rows(d1, 'SELECT orderId FROM store_purchases WHERE storeTxnId=?1', 'goog-1')).results[0].orderId, 'GPA.1');
  await clean(db);
});

test('google: pending, unknown product and a token under another account are refused', async () => {
  const { db, google, ctx, tokA } = await env();
  google.add({ productId: 'silver_100', purchaseToken: 'goog-2', obfuscatedExternalAccountId: tokA, purchaseState: 4 }); // PENDING
  google.add({ productId: 'silver_nope', purchaseToken: 'goog-3', obfuscatedExternalAccountId: tokA });
  assert.equal((await redeem(ctx, 'A', { platform: 'google', receipt: { productId: 'silver_100', purchaseToken: 'goog-2' } })).error, 'not_purchased');
  assert.equal((await redeem(ctx, 'A', { platform: 'google', receipt: { productId: 'silver_nope', purchaseToken: 'goog-3' } })).error, 'unknown_product');
  google.add({ productId: 'silver_100', purchaseToken: 'goog-5', obfuscatedExternalAccountId: 'someone-else' });
  assert.equal((await redeem(ctx, 'A', { platform: 'google', receipt: { productId: 'silver_100', purchaseToken: 'goog-5' } })).error, 'account_mismatch');
  assert.equal(await balance(db, 'A'), 0);
});

test('google: a voided purchase refunds the silver', async () => {
  const { db, google, ctx, tokA } = await env();
  google.add({ productId: 'silver_2300', purchaseToken: 'goog-6', obfuscatedExternalAccountId: tokA });
  await redeem(ctx, 'A', { platform: 'google', receipt: { productId: 'silver_2300', purchaseToken: 'goog-6' } });
  const r = await L.refundDebit(db, { platform: 'google', storeTxnId: 'goog-6', now: T() });
  assert.equal(r.balance, 0);
  await clean(db);
});

test('one receipt cannot be credited to a second account', async () => {
  const { db, apple, ctx, tokA } = await env();
  apple.add({ transactionId: 'apl-10', productId: 'silver_100', appAccountToken: tokA });
  await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'apl-10' } });
  const other = await L.creditPurchase(db, { accountId: 'B', platform: 'apple', storeTxnId: 'apl-10', productId: 'silver_100', silver: 100, now: T() });
  assert.deepEqual(other, { ok: false, error: 'purchase_bound_to_other_account' });
  assert.equal(await balance(db, 'A'), 100);
  assert.equal(await balance(db, 'B'), 0);
});

test('the whole receipt path leaves the ledger balanced and the balance cache exact', async () => {
  const { d1, db, apple, google, ctx, tokA, tokB } = await env();
  apple.add({ transactionId: 'x1', productId: 'silver_100', appAccountToken: tokA });
  apple.add({ transactionId: 'x2', productId: 'silver_520', appAccountToken: tokA });
  google.add({ productId: 'silver_12500', purchaseToken: 'y1', obfuscatedExternalAccountId: tokB });
  await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'x1' } });
  await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'x2' } });
  await redeem(ctx, 'B', { platform: 'google', receipt: { productId: 'silver_12500', purchaseToken: 'y1' } });
  await redeem(ctx, 'A', { platform: 'apple', receipt: { signedTransaction: 'x2' } });      // replay
  await L.refundDebit(db, { platform: 'apple', storeTxnId: 'x1', now: T() });
  assert.equal(await balance(db, 'A'), 520);
  assert.equal(await balance(db, 'B'), 12500);
  assert.equal((await rows(d1, 'SELECT SUM(silverDelta) AS s FROM ledger')).results[0].s, 0);
  assert.equal((await rows(d1, 'SELECT COUNT(*) AS n FROM store_purchases')).results[0].n, 3);
  // Player accounts hold the credited silver; the system:store account holds its exact mirror,
  // so the sum across every account is zero by construction. Check both halves.
  assert.equal((await rows(d1, "SELECT SUM(silver) AS s FROM balances WHERE accountId NOT LIKE 'system:%'")).results[0].s, 13020);
  assert.equal((await rows(d1, "SELECT SUM(silver) AS s FROM balances WHERE accountId LIKE 'system:%'")).results[0].s, -13020);
  await clean(db);
  // The rebuilding rule: the cached balance is exactly the ledger sum for that account.
  const mismatched = (await rows(d1, `SELECT b.accountId FROM balances b
    WHERE b.silver <> COALESCE((SELECT SUM(silverDelta) FROM ledger l WHERE l.accountId=b.accountId),0)`)).results;
  assert.deepEqual(mismatched, []);
});
