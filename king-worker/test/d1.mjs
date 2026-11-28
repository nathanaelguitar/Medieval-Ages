// A D1-shaped SQLite stand-in, so the worker can be tested with no Cloudflare account.
//
// It mirrors the D1 client surface the Worker is written against and nothing beyond it:
//   db.prepare(sql) -> { bind(...v) -> { first(col?), all(), run(), raw() } }
//   db.batch([prepared | {sql, params}]) -> one transaction, all or nothing
//   db.exec(sql)                         -> one or more statements separated by ';'
// D1's result shapes are kept: all() returns { results, success, meta }, run() returns
// { success, meta: { changes, last_row_id } }, first() returns one row or null.
//
// Parameters: D1 binds ?1 .. ?N by NUMBER, so the same ?2 used twice is one value.
// node:sqlite binds anonymous '?' by textual occurrence, so every ?N is rewritten to the
// named parameter :pN and passed as an object. A statement that mixes plain '?' with ?N is
// refused rather than bound wrongly.
//
// The one visible difference from real D1: there is no BEGIN/COMMIT inside a batch there,
// because the platform makes the batch atomic itself. Here the transaction is explicit,
// which is the strongest local approximation of that promise.
import { DatabaseSync } from 'node:sqlite';
import { readdirSync, readFileSync } from 'node:fs';

const MIGRATIONS = new URL('../migrations/', import.meta.url);
const tick = () => new Promise((r) => setImmediate(r));

export function bindValues(sql, values) {
  const found = new Set();
  const q = sql.replace(/\?(\d+)/g, (_, n) => { found.add(n); return ':p' + n; });
  if (found.size === 0) return { sql: q, args: values };
  if (/\?/.test(q)) throw new Error('d1 stand-in: a statement may not mix ?N with plain ?');
  const args = {};
  for (const n of found) {
    const v = values[Number(n) - 1];
    args['p' + n] = v === undefined ? null : v;
  }
  return { sql: q, args };
}

const call = (stmt, method, args) => Array.isArray(args) ? stmt[method](...args) : stmt[method](args);

class Stmt {
  constructor(db, sql, values = []) { this.db = db; this.sql = sql; this.values = values; }
  bind(...values) { return new Stmt(this.db, this.sql, values); }
  _do() { const { sql, args } = bindValues(this.sql, this.values); return { stmt: this.db.prepare(sql), args: args === undefined ? [] : args }; }
  async first(col) {
    await tick();
    const { stmt, args } = this._do();
    const row = call(stmt, 'get', args);
    if (!row) return null;
    return col === undefined ? row : row[col];
  }
  async all() {
    await tick();
    const { stmt, args } = this._do();
    const rows = call(stmt, 'all', args);
    return { results: rows, success: true, meta: { changes: 0, duration: 0, rows_read: rows.length } };
  }
  async raw() {
    await tick();
    const { stmt, args } = this._do();
    return call(stmt, 'all', args).map((r) => Object.values(r));
  }
  async run() {
    await tick();
    const { stmt, args } = this._do();
    const r = call(stmt, 'run', args);
    return { success: true, meta: { changes: Number(r.changes), last_row_id: Number(r.lastInsertRowid), duration: 0 } };
  }
}

export function openD1({ file = ':memory:' } = {}) {
  const raw = new DatabaseSync(file);
  const asStmt = (s) => s instanceof Stmt ? s : new Stmt(raw, s.sql, s.params || []);
  return {
    raw,
    prepare(sql) { return new Stmt(raw, sql); },
    async batch(stmts) {
      await tick();
      raw.exec('BEGIN');
      try {
        const out = [];
        for (const s of stmts) {
          const { stmt, args } = asStmt(s)._do();
          const r = call(stmt, 'run', args);
          out.push({ success: true, meta: { changes: Number(r.changes), last_row_id: Number(r.lastInsertRowid), duration: 0 } });
        }
        raw.exec('COMMIT');
        return out;
      } catch (e) { raw.exec('ROLLBACK'); throw e; }
    },
    async exec(sql) {
      await tick();
      raw.exec(sql);
      return { count: 1, duration: 0 };
    },
    close() { raw.close(); },
  };
}

// Apply every migration in order. Safe to call twice: a second pass is a no-op.
export function applyMigrations(d1) {
  const files = readdirSync(MIGRATIONS).filter((f) => f.endsWith('.sql')).sort();
  for (const f of files) d1.raw.exec(readFileSync(new URL(f, MIGRATIONS), 'utf8'));
  return files;
}

// The adapter contract ledger.js is written against: all(sql, params) -> rows,
// run(sql, params) -> { changes }, batch([{sql, params}]) -> atomic.
export function ledgerAdapter(d1) {
  return {
    raw: d1.raw,
    async all(sql, params = []) { return (await d1.prepare(sql).bind(...params).all()).results; },
    async run(sql, params = []) { return (await d1.prepare(sql).bind(...params).run()).meta; },
    async batch(stmts) { return (await d1.batch(stmts)).map((r) => r.meta); },
  };
}
