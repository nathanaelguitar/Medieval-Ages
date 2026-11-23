-- Medieval Ages multiplayer: results only. NEVER written per turn or per command.
--
-- D1 Free plan (developers.cloudflare.com/d1/platform/pricing, read 2026-11-22):
--   5,000,000 rows read / day, 100,000 rows written / day, 5 GB total, 500 MB per database.
--   "Indexes will add an additional written row when writes include the indexed column."
--
-- Row-write budget per match: 1 row (matches) + optionally 2 rows (players upserts, only when
-- D1_PLAYERS=1) = at most 3. Both tables are WITHOUT ROWID with a TEXT primary key, so there is NO
-- separate index b-tree: one INSERT is exactly one written row. No secondary indexes on purpose.
-- The Room Durable Object records meta.rows_written of its write and the tests assert <= 3.
CREATE TABLE IF NOT EXISTS matches (
  room_uid    TEXT PRIMARY KEY,   -- random 12 hex chars; the idempotency key (INSERT OR IGNORE)
  room_code   TEXT NOT NULL,      -- the 6-char human code (informational; codes can be reused later)
  created_at  INTEGER NOT NULL,   -- unix ms
  started_at  INTEGER NOT NULL,
  ended_at    INTEGER NOT NULL,
  winner      TEXT,               -- 'host' | 'guest' | 'draw' | NULL (aborted)
  reason      TEXT NOT NULL,      -- reported | forfeit_disconnect | forfeit_stall | abandoned | desync | snapshot_timeout | hard_expiry | relay_state_lost | log_gap
  duration_s  INTEGER NOT NULL,
  turns       INTEGER NOT NULL,
  desyncs     INTEGER NOT NULL DEFAULT 0,
  host_play   TEXT,               -- anonymous play id supplied by the client (nullable)
  guest_play  TEXT
) WITHOUT ROWID;

-- Optional anonymous play ids (no registration). Written only when D1_PLAYERS=1.
CREATE TABLE IF NOT EXISTS players (
  play_id    TEXT PRIMARY KEY,
  first_seen INTEGER NOT NULL,
  matches    INTEGER NOT NULL DEFAULT 0,
  wins       INTEGER NOT NULL DEFAULT 0
) WITHOUT ROWID;
