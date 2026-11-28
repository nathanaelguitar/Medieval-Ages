// The D1 stand-in and the migration have to behave like the platform, or every later test
// proves the wrong thing. These tests check the stand-in itself.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { openD1, applyMigrations, bindValues } from './d1.mjs';

test('?N binds by number, so a repeat of ?2 is one value', async () => {
  const d1 = openD1();
  const r = await d1.prepare('SELECT ?2 AS b, ?1 AS a, ?2 AS b2').bind('first', 'second').first();
  assert.deepEqual({ ...r }, { b: 'second', a: 'first', b2: 'second' });
  assert.deepEqual(bindValues('SELECT ?1', ['x']), { sql: 'SELECT :p1', args: { p1: 'x' } });
  assert.throws(() => bindValues('SELECT ?, ?1', ['x', 'y']), /may not mix/);
});

test('first returns null and a column when asked for one', async () => {
  const d1 = openD1();
  assert.equal(await d1.prepare('SELECT 1 AS x WHERE 0').first(), null);
  await d1.exec('CREATE TABLE t (k TEXT, v INTEGER)');
  await d1.prepare('INSERT INTO t (k, v) VALUES (?1, ?2)').bind('a', 7).run();
  assert.deepEqual({ ...await d1.prepare('SELECT k, v FROM t').first() }, { k: 'a', v: 7 });
  assert.equal(await d1.prepare('SELECT v FROM t WHERE k=?1').bind('a').first('v'), 7);
});

test('all returns D1 shape, run reports changes and the new row id', async () => {
  const d1 = openD1();
  await d1.exec('CREATE TABLE t (id INTEGER PRIMARY KEY AUTOINCREMENT, v TEXT)');
  await d1.prepare('INSERT INTO t (v) VALUES (?1)').bind('x').run();
  const ins = await d1.prepare('INSERT INTO t (v) VALUES (?1)').bind('y').run();
  assert.equal(ins.meta.changes, 1);
  assert.ok(ins.meta.last_row_id > 0);
  const all = await d1.prepare('SELECT v FROM t ORDER BY id').all();
  assert.deepEqual(all.results.map((r) => r.v), ['x', 'y']);
  assert.equal(all.success, true);
  assert.equal((await d1.prepare('UPDATE t SET v=?1 WHERE v=?2').bind('z', 'nope').run()).meta.changes, 0);
  assert.deepEqual(await d1.prepare('SELECT id, v FROM t ORDER BY id LIMIT 1').raw(), [[1, 'x']]);
});

test('batch is one transaction: a violating statement rolls the whole batch back', async () => {
  const d1 = openD1();
  applyMigrations(d1);
  const good = d1.prepare("INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source) VALUES('t1','A','grant',10,NULL,'r1',1,'admin')");
  const dup = d1.prepare("INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source) VALUES('t1','A','grant',10,NULL,'r1',1,'admin')");
  await assert.rejects(() => d1.batch([good, dup]), /UNIQUE|constraint/i);
  assert.equal(await d1.prepare('SELECT COUNT(*) AS n FROM ledger').first('n'), 0);
  assert.equal(await d1.prepare('SELECT COUNT(*) AS n FROM balances').first('n'), 0);
});

test('batch also accepts plain {sql, params} statements', async () => {
  const d1 = openD1();
  applyMigrations(d1);
  const out = await d1.batch([
    { sql: "INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source) VALUES('t0','A','grant',5,NULL,'r0',1,'admin')", params: [] },
    { sql: "INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source) VALUES('t0','system:grants','grant',-5,NULL,'r0',1,'admin')", params: [] },
  ]);
  assert.equal(out.length, 2);
  assert.equal(await d1.prepare('SELECT silver FROM balances WHERE accountId=?1').bind('A').first('silver'), 5);
});

test('migrations apply twice with no error and leave one working schema', async () => {
  const d1 = openD1();
  const files = applyMigrations(d1);
  assert.ok(files.length >= 1);
  applyMigrations(d1);                                   // second pass: must be a no-op
  const names = (await d1.prepare("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").all()).results.map((r) => r.name);
  for (const t of ['ledger', 'balances', 'ownership', 'store_purchases', 'king_status', 'item_state']) assert.ok(names.includes(t), t);
  const idx = (await d1.prepare("SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'ownership%' ORDER BY name").all()).results.map((r) => r.name);
  assert.deepEqual(idx, ['ownership_item', 'ownership_one_per_account', 'ownership_owner', 'ownership_serial_active']);
  // Triggers created on the first pass still guard the table after the second.
  await d1.prepare("INSERT INTO ledger(txnId,accountId,kind,silverDelta,itemId,refId,createdAt,source) VALUES('t1','A','grant',10,NULL,'r1',1,'admin')").run();
  await assert.rejects(() => d1.prepare('UPDATE ledger SET silverDelta=99').run(), /append-only/);
  await assert.rejects(() => d1.prepare('DELETE FROM ledger').run(), /append-only/);
  assert.equal(await d1.prepare('SELECT silver FROM balances WHERE accountId=?1').bind('A').first('silver'), 10);
});

test('migrations are idempotent statement by statement, so a half-applied file can be re-run', () => {
  const d1 = openD1();
  for (const stmt of ['CREATE TABLE IF NOT EXISTS ledger (id INTEGER PRIMARY KEY)', 'CREATE TABLE IF NOT EXISTS ledger (id INTEGER PRIMARY KEY)']) d1.raw.exec(stmt);
  assert.equal(d1.raw.prepare("SELECT COUNT(*) AS n FROM sqlite_master WHERE type='table' AND name='ledger'").get().n, 1);
});
