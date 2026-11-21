// In-memory D1 shim over node:sqlite (Node 22.13+), running the REAL migration SQL so CHECKs and triggers are tested for real.
import { DatabaseSync } from 'node:sqlite';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

export function makeDB() {
  const sql = new DatabaseSync(':memory:');
  const dir = join(dirname(fileURLToPath(import.meta.url)), '..', 'migrations');
  for (const f of readdirSync(dir).filter((x) => /^\d+_.*\.sql$/.test(x) && !x.endsWith('.down.sql')).sort()) sql.exec(readFileSync(join(dir, f), 'utf8'));
  const stmt = (q, args = []) => ({
    bind: (...a) => stmt(q, a),
    first: async () => sql.prepare(q).get(...args) ?? null,
    all: async () => ({ results: sql.prepare(q).all(...args) }),
    run: async () => { const r = sql.prepare(q).run(...args); return { success: true, meta: { changes: Number(r.changes), last_row_id: Number(r.lastInsertRowid) } }; },
  });
  return { prepare: (q) => stmt(q), exec: (q) => sql.exec(q), raw: sql };
}
