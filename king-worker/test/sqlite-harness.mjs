// The ledger tests' entry point: a migrated in-memory database in ledger.js's adapter shape.
// Built on test/d1.mjs so there is one SQL binding implementation, not two.
import { openD1, applyMigrations, ledgerAdapter } from './d1.mjs';

export function openDb() {
  const d1 = openD1();
  applyMigrations(d1);
  return ledgerAdapter(d1);
}

export function openRawD1() {
  const d1 = openD1();
  applyMigrations(d1);
  return d1;
}
