// Local test harness: node:sqlite in memory, loads the real migration. Methods are async and yield so Promise.all
// interleaves like separate Worker requests. batch() = BEGIN..COMMIT, ROLLBACK on error (like a D1 batch).
import { DatabaseSync } from 'node:sqlite';
import { readFileSync } from 'node:fs';
const migration = readFileSync(new URL('../migrations/0001_king_economy.sql', import.meta.url), 'utf8');

export function openDb() {
  const d = new DatabaseSync(':memory:');
  d.exec(migration);
  // D1 accepts ?N; node:sqlite binds anonymous params by position, so rewrite ?N to named params.
  const prep = (sql, params = []) => {
    const used = new Set(); const q = sql.replace(/\?(\d+)/g, (_, n) => { used.add(n); return ':p' + n; });
    const obj = {}; for (const n of used) obj['p' + n] = params[Number(n) - 1] === undefined ? null : params[Number(n) - 1];
    return { stmt: d.prepare(q), obj };
  };
  const run = (sql, params) => { const { stmt, obj } = prep(sql, params); return stmt.run(obj); };
  const all = (sql, params) => { const { stmt, obj } = prep(sql, params); return stmt.all(obj); };
  const tick = () => new Promise((r) => setImmediate(r));
  return {
    raw: d,
    async all(sql, params = []) { await tick(); return all(sql, params); },
    async run(sql, params = []) { await tick(); const r = run(sql, params); return { changes: Number(r.changes) }; },
    async batch(stmts) {
      await tick();
      d.exec('BEGIN');
      try { const out = stmts.map((s) => ({ changes: Number(run(s.sql, s.params || []).changes) })); d.exec('COMMIT'); return out; }
      catch (e) { d.exec('ROLLBACK'); throw e; }
    },
  };
}
