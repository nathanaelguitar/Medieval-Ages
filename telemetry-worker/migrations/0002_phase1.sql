-- Phase 1 migration. Run ONCE on the live database, BEFORE or after deploying the Worker (the Worker works either way):
--   wrangler d1 execute medieval-ages-stats --remote --file=migrations/0002_phase1.sql
-- Not idempotent: the ALTERs fail with "duplicate column" if run twice (harmless, nothing changes).
CREATE TABLE IF NOT EXISTS config (k TEXT PRIMARY KEY, v TEXT, updated_at INTEGER NOT NULL DEFAULT (unixepoch()));
ALTER TABLE subscribers ADD COLUMN consent_v TEXT;
ALTER TABLE subscribers ADD COLUMN consent_at INTEGER;
ALTER TABLE subscribers ADD COLUMN src TEXT;
