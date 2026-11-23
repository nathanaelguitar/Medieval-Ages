// Pure ledger / ownership logic for the king economy. Adapter-agnostic and async so the same code runs on
// D1 (prod, later) and node:sqlite (tests). Adapter contract:
//   db.all(sql, params) -> rows[]            db.run(sql, params) -> {changes}
//   db.batch([{sql, params}]) -> atomic (all-or-nothing, like D1 batch)
// Atomicity design (D1 has no interactive transactions): every state change is ONE batch whose first statement
// is guarded (balance, discovery, supply) and whose later statements are conditional on the first one's row.
// UNIQUE constraints are the safety net; a violation aborts the whole batch.
export const SYS = { store: 'system:store', revenue: 'system:revenue', grants: 'system:grants', fees: 'system:fees' };
export const escrowAccount = (auctionId) => 'escrow:' + auctionId;
export const KING_COOLDOWN_MS = 60_000;

const uid = () => crypto.randomUUID();
const isUnique = (e) => /UNIQUE|constraint/i.test(String(e && e.message));
const ACTIVE = "('owned','escrow')";

export function buildCatalog(...files) {
  const items = new Map();
  for (const f of files) for (const it of f.items || f.relics || []) {
    if (items.has(it.id)) throw new Error('duplicate catalog id ' + it.id);
    items.set(it.id, it);
  }
  return { items, get: (id) => items.get(id) };
}
const supplyCap = (it) => (!it.supply || it.supply.model === 'unlimited') ? null : (it.supply.model === 'unique' ? 1 : it.supply.cap);

async function one(db, sql, params) { return (await db.all(sql, params))[0]; }
export async function getBalance(db, accountId) {
  const r = await one(db, 'SELECT silver FROM balances WHERE accountId=?1', [accountId]);
  return r ? r.silver : 0;
}
async function audit(db, now, accountId, event, detail) {
  await db.run('INSERT INTO audit_log(at,accountId,event,detail) VALUES(?1,?2,?3,?4)', [now, accountId, event, detail ? JSON.stringify(detail) : null]);
}
const entry = (txn, acct, kind, delta, item, ref, now, source) => ({
  sql: 'INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source) VALUES(?1,?2,?3,?4,?5,?6,?7,?8)',
  params: [txn, acct, kind, delta, item, ref, now, source] });
// guarded transfer: debit `from` only if its balance covers `amount`; credit `to` only if the debit row exists
const guardedPair = (txn, from, to, kind, amount, item, ref, now, source, extraCond = '1', extraParams = []) => [
  { sql: `INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source)
          SELECT ?1,?2,?3,?4,?5,?6,?7,?8 WHERE COALESCE((SELECT silver FROM balances WHERE accountId=?2),0) >= ?9 AND ${extraCond}`,
    params: [txn, from, kind, -amount, item, ref, now, source, amount, ...extraParams] },
  { sql: `INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source)
          SELECT ?1,?2,?3,?4,?5,?6,?7,?8 WHERE EXISTS (SELECT 1 FROM ledger WHERE refId=?6 AND accountId=?9)`,
    params: [txn, to, kind, amount, item, ref, now, source, from] },
];

// ---- store purchases ------------------------------------------------------------------------------------
export async function creditPurchase(db, { accountId, platform, storeTxnId, productId, silver, orderId = null, now }) {
  if (!(silver > 0)) return { ok: false, error: 'bad_amount' };
  const exist = await one(db, 'SELECT * FROM store_purchases WHERE platform=?1 AND storeTxnId=?2', [platform, storeTxnId]);
  if (exist) return exist.accountId === accountId ? { ok: true, idempotent: true, balance: await getBalance(db, accountId) }
                                                  : { ok: false, error: 'purchase_bound_to_other_account' };
  const ref = `store:${platform}:${storeTxnId}`, txn = uid();
  try {
    await db.batch([
      { sql: "INSERT INTO store_purchases(platform,storeTxnId,accountId,productId,silver,status,orderId,createdAt,updatedAt) VALUES(?1,?2,?3,?4,?5,'credited',?6,?7,?7)",
        params: [platform, storeTxnId, accountId, productId, silver, orderId, now] },
      entry(txn, accountId, 'purchase_credit', silver, productId, ref, now, platform),
      entry(txn, SYS.store, 'purchase_credit', -silver, productId, ref, now, platform),
    ]);
  } catch (e) {
    if (isUnique(e)) return { ok: true, idempotent: true, balance: await getBalance(db, accountId) };
    throw e;
  }
  return { ok: true, idempotent: false, balance: await getBalance(db, accountId) };
}

// Refund / chargeback: ALWAYS applied, even if the silver was already spent -> balance may go negative (debt).
export async function refundDebit(db, { platform, storeTxnId, now }) {
  const p = await one(db, 'SELECT * FROM store_purchases WHERE platform=?1 AND storeTxnId=?2', [platform, storeTxnId]);
  if (!p) return { ok: false, error: 'unknown_purchase' };           // notification before credit: caller retries later
  if (p.status === 'refunded') return { ok: true, idempotent: true, balance: await getBalance(db, p.accountId) };
  const ref = `refund:${platform}:${storeTxnId}`, txn = uid();
  try {
    await db.batch([
      { sql: "UPDATE store_purchases SET status='refunded', updatedAt=?3 WHERE platform=?1 AND storeTxnId=?2 AND status='credited'", params: [platform, storeTxnId, now] },
      entry(txn, p.accountId, 'refund_debit', -p.silver, p.productId, ref, now, platform),
      entry(txn, SYS.store, 'refund_debit', p.silver, p.productId, ref, now, platform),
      { sql: 'INSERT INTO account_flags(accountId,createdAt,strikes) VALUES(?1,?2,1) ON CONFLICT(accountId) DO UPDATE SET strikes=strikes+1', params: [p.accountId, now] },
    ]);
  } catch (e) { if (!isUnique(e)) throw e; return { ok: true, idempotent: true, balance: await getBalance(db, p.accountId) }; }
  await audit(db, now, p.accountId, 'refund_debit', { platform, storeTxnId, silver: p.silver });
  const balance = await getBalance(db, p.accountId);
  return { ok: true, idempotent: false, balance, inDebt: balance < 0 };
}

// Apple REFUND_REVERSED: give the silver back.
export async function refundReverse(db, { platform, storeTxnId, now }) {
  const p = await one(db, 'SELECT * FROM store_purchases WHERE platform=?1 AND storeTxnId=?2', [platform, storeTxnId]);
  if (!p) return { ok: false, error: 'unknown_purchase' };
  if (p.status !== 'refunded') return { ok: true, idempotent: true, balance: await getBalance(db, p.accountId) };
  const ref = `refund_reverse:${platform}:${storeTxnId}`, txn = uid();
  try {
    await db.batch([
      { sql: "UPDATE store_purchases SET status='credited', updatedAt=?3 WHERE platform=?1 AND storeTxnId=?2 AND status='refunded'", params: [platform, storeTxnId, now] },
      entry(txn, p.accountId, 'refund_reverse', p.silver, p.productId, ref, now, platform),
      entry(txn, SYS.store, 'refund_reverse', -p.silver, p.productId, ref, now, platform),
    ]);
  } catch (e) { if (!isUnique(e)) throw e; }
  return { ok: true, balance: await getBalance(db, p.accountId) };
}

export async function grant(db, { accountId, silver, refId, now, reason = 'admin' }) {
  const txn = uid(), ref = 'grant:' + refId;
  try {
    await db.batch([entry(txn, accountId, 'grant', silver, null, ref, now, 'admin'), entry(txn, SYS.grants, 'grant', -silver, null, ref, now, 'admin')]);
  } catch (e) { if (!isUnique(e)) throw e; return { ok: true, idempotent: true }; }
  await audit(db, now, accountId, 'grant', { silver, reason });
  return { ok: true, balance: await getBalance(db, accountId) };
}

// ---- discovery (free, plausibility-limited; unlocks only the PURCHASE option) ----------------------------
export async function discoverRelic(db, { catalog, accountId, relicId, now, maxPerDay = 20 }) {
  const it = catalog.get(relicId);
  if (!it || it.kind !== 'relic') return { ok: false, error: 'unknown_relic' };
  const known = await one(db, 'SELECT 1 AS x FROM discoveries WHERE accountId=?1 AND relicId=?2', [accountId, relicId]);
  if (known) return { ok: true, idempotent: true };
  const n = await one(db, 'SELECT COUNT(*) AS n FROM discoveries WHERE accountId=?1 AND discoveredAt>?2', [accountId, now - 86400e3]);
  if (n.n >= maxPerDay) return { ok: false, error: 'rate_limited' };
  await db.run('INSERT OR IGNORE INTO discoveries(accountId,relicId,discoveredAt) VALUES(?1,?2,?3)', [accountId, relicId, now]);
  return { ok: true, relic: { id: it.id, name: it.name, priceSilver: it.priceSilver, supply: it.supply } };
}

// ---- buying a catalog item with silver (price ALWAYS from the server catalog) ---------------------------
export async function purchaseItem(db, { catalog, accountId, itemId, requestId, now }) {
  const it = catalog.get(itemId);
  if (!it) return { ok: false, error: 'unknown_item' };
  if (it.forSale === false || it.artStatus === 'needs_art_bake') return { ok: false, error: 'not_for_sale' };
  const ref = 'buy:' + requestId;
  const prior = await one(db, 'SELECT itemId FROM ledger WHERE refId=?1 AND accountId=?2', [ref, accountId]);
  if (prior) return prior.itemId === itemId ? { ok: true, idempotent: true, ...(await ownedView(db, accountId, itemId)), balance: await getBalance(db, accountId) }
                                            : { ok: false, error: 'request_id_reused' };
  const price = it.priceSilver, cap = supplyCap(it), serialed = cap != null ? 1 : 0, rel = it.kind === 'relic' ? 1 : 0;
  const txn = uid(), instanceId = uid();
  const exists = '(SELECT 1 FROM ledger WHERE refId=?5 AND accountId=?2)';
  const guard = `COALESCE((SELECT silver FROM balances WHERE accountId=?2),0) >= ?3
    AND (?7=0 OR EXISTS(SELECT 1 FROM discoveries WHERE accountId=?2 AND relicId=?4))
    AND NOT EXISTS(SELECT 1 FROM ownership WHERE ownerAccountId=?2 AND itemId=?4 AND status IN ${ACTIVE})
    AND (?8 IS NULL OR (SELECT COUNT(*) FROM ownership WHERE itemId=?4 AND status IN ${ACTIVE}) < ?8)`;
  try {
    await db.batch([
      { sql: `INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source)
              SELECT ?1,?2,'spend',-?3,?4,?5,?6,'king' WHERE ${guard}`, params: [txn, accountId, price, itemId, ref, now, rel, cap] },
      { sql: `INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source)
              SELECT ?1,'system:revenue','spend',?3,?4,?5,?6,'king' WHERE EXISTS ${exists}`, params: [txn, accountId, price, itemId, ref, now] },
      { sql: `INSERT INTO ownership(instanceId,itemId,serial,ownerAccountId,acquiredAt,acquiredVia,acquiredRef,pricePaid,status)
              SELECT ?9, ?4, CASE WHEN ?10=1 THEN (SELECT MIN(n) FROM (SELECT 1 AS n UNION ALL SELECT serial+1 FROM ownership
                     WHERE itemId=?4 AND serial IS NOT NULL AND status IN ${ACTIVE})
                     WHERE n NOT IN (SELECT serial FROM ownership WHERE itemId=?4 AND serial IS NOT NULL AND status IN ${ACTIVE})) ELSE NULL END,
                     ?2, ?6, 'purchase', ?5, ?3, 'owned' WHERE EXISTS ${exists}`, params: [txn, accountId, price, itemId, ref, now, rel, cap, instanceId, serialed] },
      { sql: `INSERT INTO ownership_history(instanceId,fromAccount,toAccount,via,refId,at)
              SELECT ?9,NULL,?2,'purchase',?5,?6 WHERE EXISTS (SELECT 1 FROM ownership WHERE instanceId=?9)`, params: [txn, accountId, price, itemId, ref, now, rel, cap, instanceId] },
    ]);
  } catch (e) {
    if (!isUnique(e)) throw e;                         // racing duplicate / unique relic taken: rolled back whole
    const again = await one(db, 'SELECT itemId FROM ledger WHERE refId=?1 AND accountId=?2', [ref, accountId]);
    if (again) return { ok: true, idempotent: true, ...(await ownedView(db, accountId, itemId)), balance: await getBalance(db, accountId) };
    return diagnose(db, it, accountId, cap, rel);
  }
  const done = await one(db, 'SELECT 1 AS x FROM ledger WHERE refId=?1 AND accountId=?2', [ref, accountId]);
  if (!done) return diagnose(db, it, accountId, cap, rel);
  await audit(db, now, accountId, 'purchase_item', { itemId, price });
  return { ok: true, idempotent: false, ...(await ownedView(db, accountId, itemId)), balance: await getBalance(db, accountId) };
}
async function ownedView(db, accountId, itemId) {
  const r = await one(db, `SELECT instanceId,serial FROM ownership WHERE ownerAccountId=?1 AND itemId=?2 AND status IN ${ACTIVE}`, [accountId, itemId]);
  return r ? { instanceId: r.instanceId, serial: r.serial } : {};
}
async function diagnose(db, it, accountId, cap, rel) {
  const bal = await getBalance(db, accountId);
  if (rel && !(await one(db, 'SELECT 1 AS x FROM discoveries WHERE accountId=?1 AND relicId=?2', [accountId, it.id]))) return { ok: false, error: 'not_discovered' };
  if (await one(db, `SELECT 1 AS x FROM ownership WHERE ownerAccountId=?1 AND itemId=?2 AND status IN ${ACTIVE}`, [accountId, it.id])) return { ok: false, error: 'already_owned' };
  if (cap != null && (await one(db, `SELECT COUNT(*) AS n FROM ownership WHERE itemId=?1 AND status IN ${ACTIVE}`, [it.id])).n >= cap) return { ok: false, error: it.supply.model === 'unique' ? 'unique_taken' : 'sold_out' };
  if (bal < 0) return { ok: false, error: 'account_in_debt', balance: bal };
  if (bal < it.priceSilver) return { ok: false, error: 'insufficient_silver', balance: bal };
  return { ok: false, error: 'conflict_retry' };
}

// Generic silver spend (customization sinks that are not a catalog ownership row). No negative balance.
export async function spend(db, { accountId, amount, requestId, itemId = null, now }) {
  const ref = 'spend:' + requestId;
  if (!(amount > 0)) return { ok: false, error: 'bad_amount' };
  if (await one(db, 'SELECT 1 AS x FROM ledger WHERE refId=?1 AND accountId=?2', [ref, accountId])) return { ok: true, idempotent: true, balance: await getBalance(db, accountId) };
  const txn = uid();
  try {
    await db.batch(guardedPair(txn, accountId, SYS.revenue, 'spend', amount, itemId, ref, now, 'king'));
  } catch (e) { if (!isUnique(e)) throw e; return { ok: true, idempotent: true, balance: await getBalance(db, accountId) }; }
  if (!(await one(db, 'SELECT 1 AS x FROM ledger WHERE refId=?1 AND accountId=?2', [ref, accountId]))) {
    const b = await getBalance(db, accountId);
    return { ok: false, error: b < 0 ? 'account_in_debt' : 'insufficient_silver', balance: b };
  }
  return { ok: true, idempotent: false, balance: await getBalance(db, accountId) };
}

// ---- auction primitives (escrow / settle ONLY; no auction house yet) --------------------------------------
export async function tradeEligible(db, accountId, now, { minAgeMs = 14 * 86400e3 } = {}) {
  const f = await one(db, 'SELECT * FROM account_flags WHERE accountId=?1', [accountId]);
  return !!f && !f.tradeLocked && now - f.createdAt >= minAgeMs;
}
export async function listForAuction(db, { catalog, instanceId, sellerId, auctionId, now }) {
  const row = await one(db, 'SELECT * FROM ownership WHERE instanceId=?1', [instanceId]);
  if (!row || row.ownerAccountId !== sellerId || row.status !== 'owned') return { ok: false, error: 'not_owner' };
  const it = catalog.get(row.itemId);
  if (!it || !it.tradable) return { ok: false, error: 'not_tradable' };
  await db.batch([
    { sql: "UPDATE ownership SET status='escrow' WHERE instanceId=?1 AND status='owned' AND ownerAccountId=?2", params: [instanceId, sellerId] },
    { sql: "INSERT INTO ownership_history(instanceId,fromAccount,toAccount,via,refId,at) VALUES(?1,?2,?2,'list',?3,?4)", params: [instanceId, sellerId, auctionId, now] },
  ]);
  return { ok: true };
}
export async function unlistFromAuction(db, { instanceId, sellerId, auctionId, now }) {
  const r = await db.run("UPDATE ownership SET status='owned' WHERE instanceId=?1 AND status='escrow' AND ownerAccountId=?2", [instanceId, sellerId]);
  if (!r.changes) return { ok: false, error: 'not_in_escrow' };
  await db.run("INSERT OR IGNORE INTO ownership_history(instanceId,fromAccount,toAccount,via,refId,at) VALUES(?1,?2,?2,'unlist',?3,?4)", [instanceId, sellerId, auctionId, now]);
  return { ok: true };
}
async function move(db, { kind, from, to, amount, ref, itemId, now, source }) {
  if (!(amount > 0)) return { ok: false, error: 'bad_amount' };
  if (await one(db, 'SELECT 1 AS x FROM ledger WHERE refId=?1 AND accountId=?2', [ref, from])) return { ok: true, idempotent: true };
  try { await db.batch(guardedPair(uid(), from, to, kind, amount, itemId, ref, now, source)); }
  catch (e) { if (!isUnique(e)) throw e; return { ok: true, idempotent: true }; }
  const done = await one(db, 'SELECT 1 AS x FROM ledger WHERE refId=?1 AND accountId=?2', [ref, from]);
  return done ? { ok: true } : { ok: false, error: 'insufficient_silver' };
}
export const escrowBid = (db, { auctionId, bidderId, amount, requestId, now }) =>
  move(db, { kind: 'auction_escrow', from: bidderId, to: escrowAccount(auctionId), amount, ref: 'bid:' + requestId, itemId: auctionId, now, source: 'auction' });
export const releaseBid = (db, { auctionId, bidderId, amount, requestId, now }) =>
  move(db, { kind: 'auction_escrow', from: escrowAccount(auctionId), to: bidderId, amount, ref: 'release:' + requestId, itemId: auctionId, now, source: 'auction' });

export async function settleAuction(db, { auctionId, instanceId, sellerId, buyerId, amount, feeBps = 500, requestId, now }) {
  const ref = 'settle:' + requestId, esc = escrowAccount(auctionId), fee = Math.floor(amount * feeBps / 10000), txn = uid();
  if (await one(db, 'SELECT 1 AS x FROM ownership_history WHERE instanceId=?1 AND refId=?2 AND via=\'auction\'', [instanceId, ref])) return { ok: true, idempotent: true };
  const cond = `EXISTS (SELECT 1 FROM ownership_history WHERE instanceId=?3 AND refId=?4 AND via='auction')`;
  const led = (acct, delta) => ({ sql: `INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source)
      SELECT ?1,?2,'auction_settle',?5,?6,?4,?7,'auction' WHERE ${cond}`, params: [txn, acct, instanceId, ref, delta, auctionId, now] });
  try {
    await db.batch([
      { sql: `UPDATE ownership SET ownerAccountId=?2, status='owned', acquiredAt=?6, acquiredVia='auction', acquiredRef=?4, pricePaid=?5
              WHERE instanceId=?1 AND status='escrow' AND ownerAccountId=?3
                AND COALESCE((SELECT silver FROM balances WHERE accountId=?7),0) >= ?5
                AND -COALESCE((SELECT SUM(silverDelta) FROM ledger WHERE accountId=?2 AND kind='auction_escrow' AND itemId=?8),0) >= ?5`,
        params: [instanceId, buyerId, sellerId, ref, amount, now, esc, auctionId] },
      { sql: `INSERT INTO ownership_history(instanceId,fromAccount,toAccount,via,refId,at)
              SELECT ?1,?3,?2,'auction',?4,?5 WHERE EXISTS (SELECT 1 FROM ownership WHERE instanceId=?1 AND ownerAccountId=?2 AND acquiredRef=?4)`,
        params: [instanceId, buyerId, sellerId, ref, now] },
      led(esc, -amount), led(sellerId, amount - fee), ...(fee > 0 ? [led(SYS.fees, fee)] : []),
    ]);
  } catch (e) { if (!isUnique(e)) throw e; return { ok: false, error: 'buyer_already_owns_item' }; }
  const done = await one(db, "SELECT 1 AS x FROM ownership_history WHERE instanceId=?1 AND refId=?2 AND via='auction'", [instanceId, ref]);
  return done ? { ok: true, fee } : { ok: false, error: 'settle_precondition_failed' };
}

// ---- reads ---------------------------------------------------------------------------------------------
export async function getKingStatus(db, accountId) {
  return (await one(db, 'SELECT recoverUntil,defeatCount,lastDefeatAt FROM king_status WHERE accountId=?1', [accountId])) || { recoverUntil: 0, defeatCount: 0, lastDefeatAt: 0 };
}
export async function getMe(db, accountId) {
  const balance = await getBalance(db, accountId);
  const items = await db.all(`SELECT instanceId,itemId,serial,status,acquiredAt,acquiredVia FROM ownership WHERE ownerAccountId=?1 AND status IN ${ACTIVE} ORDER BY acquiredAt`, [accountId]);
  return { accountId, balance, inDebt: balance < 0, items, king: await getKingStatus(db, accountId) };
}

// ---- defeat / recovery integrity (never sold, never skippable) ----------------------------------------------
// Only the server-side resolver stamps a defeat. Idempotent per resolver event id. Deadline only increases.
export async function reportDefeat(db, { accountId, refId, now, cooldownMs = KING_COOLDOWN_MS }) {
  try {
    await db.batch([
      { sql: 'INSERT INTO king_defeats(accountId,refId,at) VALUES(?1,?2,?3)', params: [accountId, refId, now] },
      { sql: `INSERT INTO king_status(accountId,recoverUntil,defeatCount,lastDefeatAt) VALUES(?1,?3,1,?2)
              ON CONFLICT(accountId) DO UPDATE SET recoverUntil=MAX(recoverUntil,?3), defeatCount=defeatCount+1, lastDefeatAt=?2`,
        params: [accountId, now, now + cooldownMs] },
    ]);
  } catch (e) { if (!isUnique(e)) throw e; }
  return getKingStatus(db, accountId);
}
// Flagship destroyed: ownership stays 'owned'; only game state changes. NO silver involved (repair = earned gold, game side).
export async function reportShipDestroyed(db, { instanceId, refId, now, cooldownMs = 600_000, repairCostGold = 0 }) {
  try {
    await db.batch([
      { sql: 'INSERT INTO item_destroys(instanceId,refId,at) VALUES(?1,?2,?3)', params: [instanceId, refId, now] },
      { sql: `INSERT INTO item_state(instanceId,availableAfter,repairCostGold,destroyCount,lastDestroyedAt) VALUES(?1,?3,?4,1,?2)
              ON CONFLICT(instanceId) DO UPDATE SET availableAfter=MAX(availableAfter,?3), repairCostGold=?4, destroyCount=destroyCount+1, lastDestroyedAt=?2`,
        params: [instanceId, now, now + cooldownMs, repairCostGold] },
    ]);
  } catch (e) { if (!isUnique(e)) throw e; }
  return one(db, 'SELECT * FROM item_state WHERE instanceId=?1', [instanceId]);
}
// Client/save merge rule: the later deadline wins. An older save can never shorten a server-stamped cooldown.
export const mergeRecoverUntil = (local, server) => Math.max(local || 0, server || 0);
export const recoveryRemainingMs = (recoverUntil, serverNow) => Math.max(0, recoverUntil - serverNow);

// ---- invariants -----------------------------------------------------------------------------------------
export async function checkInvariants(db, catalog) {
  const problems = [];
  const sum = (await one(db, 'SELECT COALESCE(SUM(silverDelta),0) AS s FROM ledger', [])).s;
  if (sum !== 0) problems.push('ledger_sum_nonzero:' + sum);
  const txnBad = await db.all('SELECT txnId, SUM(silverDelta) AS s FROM ledger GROUP BY txnId HAVING s <> 0', []);
  if (txnBad.length) problems.push('txn_unbalanced:' + txnBad.length);
  const cache = await db.all(`SELECT b.accountId, b.silver, COALESCE((SELECT SUM(silverDelta) FROM ledger l WHERE l.accountId=b.accountId),0) AS s FROM balances b WHERE b.silver <> COALESCE((SELECT SUM(silverDelta) FROM ledger l WHERE l.accountId=b.accountId),0)`, []);
  if (cache.length) problems.push('balance_cache_mismatch:' + cache.length);
  const neg = await db.all("SELECT accountId,silver FROM balances WHERE silver<0 AND accountId LIKE 'escrow:%'", []);
  if (neg.length) problems.push('negative_escrow');
  if (catalog) for (const it of catalog.items.values()) {
    const cap = supplyCap(it);
    if (cap == null) continue;
    const n = (await one(db, `SELECT COUNT(*) AS n FROM ownership WHERE itemId=?1 AND status IN ${ACTIVE}`, [it.id])).n;
    if (n > cap) problems.push('over_supply:' + it.id);
  }
  return { ok: problems.length === 0, problems };
}
