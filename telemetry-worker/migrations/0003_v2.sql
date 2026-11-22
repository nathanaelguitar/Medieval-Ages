-- Telemetry V2 migration (docs/TELEMETRY_V2.md). Run ONCE on the live database, before or after deploying the Worker (the Worker ignores a missing table):
--   wrangler d1 execute medieval-ages-stats --remote --file=migrations/0003_v2.sql
-- Every statement is idempotent (IF NOT EXISTS), except the DROP INDEX which is also IF EXISTS: running it twice changes nothing.

-- daily / cohort counters: WITHOUT ROWID so one upsert writes ONE row (no hidden rowid index)
CREATE TABLE IF NOT EXISTS agg (
  d TEXT NOT NULL,          -- YYYY-MM-DD: the day (counters) or the install cohort day (milestones 'ms.*', 'ret')
  k TEXT NOT NULL,          -- metric
  b TEXT NOT NULL DEFAULT '', -- packed bucket indexes, e.g. '2.3.0'
  g TEXT NOT NULL DEFAULT '', -- group: platform, mode or flag arm
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (d, k, b, g)
) WITHOUT ROWID;

-- one raw row per install and milestone; the primary key is the once-per-install guard
CREATE TABLE IF NOT EXISTS ms (
  iid TEXT NOT NULL, e TEXT NOT NULL,
  at INTEGER NOT NULL DEFAULT (unixepoch()),
  day INTEGER, plat TEXT, ver TEXT, b TEXT, a TEXT,
  PRIMARY KEY (iid, e)
) WITHOUT ROWID;

-- Every row written to a table with N indexes costs 1+N rows written. The v1 index ev_e (e, st) tripled the cost of each event row; the dashboard
-- never needs it at this size (the queries scan a few tens of thousands of rows, well inside the 5M reads a day). ev_iid stays.
DROP INDEX IF EXISTS ev_e;
