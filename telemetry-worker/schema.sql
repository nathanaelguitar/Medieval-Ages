CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at INTEGER NOT NULL DEFAULT (unixepoch()),
  iid TEXT NOT NULL, sid TEXT, plat TEXT, ver TEXT, day INTEGER,
  e TEXT NOT NULL, ms INTEGER, st TEXT, x TEXT, lv INTEGER, gt INTEGER, dwell INTEGER,
  w INTEGER, h INTEGER, dpr REAL
);
CREATE INDEX IF NOT EXISTS ev_iid ON events(iid);
CREATE INDEX IF NOT EXISTS ev_e ON events(e, st);

CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at INTEGER NOT NULL DEFAULT (unixepoch()),
  iid TEXT NOT NULL, plat TEXT, ver TEXT, day INTEGER,
  rating INTEGER, tags TEXT, msg TEXT, src TEXT, lv INTEGER, started INTEGER, tut INTEGER
);
CREATE INDEX IF NOT EXISTS fb_at ON feedback(at);

CREATE TABLE IF NOT EXISTS subscribers (
  email TEXT PRIMARY KEY,
  at INTEGER NOT NULL DEFAULT (unixepoch()),
  plat TEXT, lang TEXT,
  consent_v TEXT, consent_at INTEGER, src TEXT   -- phase 1: which consent wording, when, from where
);

-- Phase 1 (fresh databases get the final shape; the live one takes migrations/0002_phase1.sql)
CREATE TABLE IF NOT EXISTS config (k TEXT PRIMARY KEY, v TEXT, updated_at INTEGER NOT NULL DEFAULT (unixepoch()));
