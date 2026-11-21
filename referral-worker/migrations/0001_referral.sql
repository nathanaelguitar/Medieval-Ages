-- Medieval Ages play backend, migration 0001: install identity, referral, entitlements, reward table, ledger.
-- Apply (owner, after `wrangler d1 create`):  wrangler d1 migrations apply medieval-ages-play --remote
-- Tables shared with the clans backend later: installs (anonymous identity), entitlements, ledger, catalog_items, config.
-- Clans add their own tables in 0002+ (accounts, friends, clans ...) and may reference installs(iid).

CREATE TABLE installs (
  iid         TEXT PRIMARY KEY,                 -- 128-bit random hex, server issued
  token_hash  TEXT NOT NULL,                    -- SHA-256 of the install token; the token itself is never stored
  plat        TEXT NOT NULL CHECK (plat IN ('ios','android','mac','web')),
  ver         TEXT,
  created_at  INTEGER NOT NULL,
  age_hint    INTEGER,                          -- days since first launch as CLAIMED by the client (soft signal only)
  net_hash    TEXT,                             -- salted hash of the /24 (IPv4) or /48 (IPv6) network, bucketed by week; purged by cron
  net_seen_at INTEGER,
  banned      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE referral_codes (
  code TEXT PRIMARY KEY CHECK (length(code) = 8),
  iid  TEXT NOT NULL UNIQUE REFERENCES installs(iid)
);

-- recruit_iid is the primary key: one referrer per install, ever.
CREATE TABLE referrals (
  recruit_iid  TEXT PRIMARY KEY REFERENCES installs(iid),
  referrer_iid TEXT NOT NULL REFERENCES installs(iid),
  code         TEXT NOT NULL,
  redeemed_at  INTEGER NOT NULL,
  state        TEXT NOT NULL CHECK (state IN ('pending','verified','held','rejected')),
  verified_at  INTEGER,
  held_at      INTEGER,
  net_hash     TEXT,                            -- the recruit's network hash when the first match completed
  reason       TEXT,
  CHECK (recruit_iid <> referrer_iid)
);
CREATE INDEX referrals_referrer ON referrals(referrer_iid, state);

CREATE TABLE matches (
  nonce        TEXT PRIMARY KEY,                -- single use: replay protection
  iid          TEXT NOT NULL REFERENCES installs(iid),
  mode         TEXT NOT NULL,
  started_at   INTEGER NOT NULL,                -- server clock
  completed_at INTEGER,                         -- server clock
  secs         INTEGER,
  result       TEXT CHECK (result IS NULL OR result IN ('win','loss','resign'))
);
CREATE INDEX matches_iid ON matches(iid, completed_at);

-- Configurable reward table. enabled=0 rewards are invisible to players and never granted.
CREATE TABLE rewards (
  reward_id  TEXT PRIMARY KEY CHECK (reward_id GLOB '[a-z0-9_]*'),
  kind       TEXT NOT NULL CHECK (kind IN ('civ_dlc','cosmetic')),
  threshold  INTEGER NOT NULL CHECK (threshold > 0),
  item_id    TEXT NOT NULL,                     -- the DLC / cosmetic id the app unlocks
  enabled    INTEGER NOT NULL DEFAULT 0 CHECK (enabled IN (0,1)),
  created_at INTEGER NOT NULL DEFAULT (unixepoch())
);
INSERT INTO rewards (reward_id, kind, threshold, item_id, enabled) VALUES ('civ_dlc_placeholder', 'civ_dlc', 5, 'civ_dlc_placeholder', 0);

-- One entitlement per (install, reward): five recruits (or fifty) make exactly one row.
CREATE TABLE entitlements (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  iid        TEXT NOT NULL REFERENCES installs(iid),
  reward_id  TEXT NOT NULL REFERENCES rewards(reward_id),
  source     TEXT NOT NULL CHECK (source IN ('referral','iap_apple','iap_google','grant')),
  ref        TEXT,
  created_at INTEGER NOT NULL,
  claimed_at INTEGER,
  revoked_at INTEGER,
  UNIQUE (iid, reward_id)
);

CREATE TABLE config (k TEXT PRIMARY KEY, v TEXT NOT NULL, updated_at INTEGER NOT NULL DEFAULT (unixepoch()));
INSERT INTO config (k, v) VALUES ('referral_enabled', '0');

CREATE TABLE rate_limits (k TEXT PRIMARY KEY, win INTEGER NOT NULL, n INTEGER NOT NULL);

-- ===== Gold / Silver separation as data-model constraints (docs/RETENTION_PLAN.md section 7) =====
-- Plan names: currency 'earned' (gameplay gold; the UI name is the owner's choice) and 'premium' (silver, bought with real money).
-- Two currencies never meet: there is NO 'convert' reason, and every ledger row touches exactly one currency.
CREATE TABLE catalog_items (
  item_id        TEXT PRIMARY KEY,
  kind           TEXT NOT NULL CHECK (kind IN ('cosmetic','relic_cosmetic','civ_dlc')),
  name           TEXT,
  affects_combat INTEGER NOT NULL DEFAULT 0 CHECK (affects_combat = 0)   -- nothing in the catalog may touch combat, ever
);

CREATE TABLE ledger (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  iid        TEXT NOT NULL REFERENCES installs(iid),
  currency   TEXT NOT NULL CHECK (currency IN ('earned','premium')),
  delta      INTEGER NOT NULL CHECK (delta <> 0),
  reason     TEXT NOT NULL,
  ref        TEXT,
  created_at INTEGER NOT NULL DEFAULT (unixepoch()),
  CHECK (
    (currency = 'earned'  AND reason IN ('match_reward','campaign_reward','grant','spend_cosmetic')) OR
    (currency = 'premium' AND reason IN ('iap_purchase','spend_cosmetic','spend_relic','refund_revoke'))
  ),
  CHECK (reason NOT IN ('iap_purchase') OR delta > 0),
  CHECK (reason NOT LIKE 'spend\_%' ESCAPE '\' OR delta < 0),
  CHECK (reason NOT IN ('match_reward','campaign_reward') OR delta > 0)
);
-- a store transaction credits Silver once (retries and replays cannot double-credit); spends are idempotent per (iid, reason, ref)
CREATE UNIQUE INDEX ledger_iap_once ON ledger(ref) WHERE reason = 'iap_purchase';
CREATE UNIQUE INDEX ledger_spend_once ON ledger(iid, currency, reason, ref) WHERE reason LIKE 'spend\_%' ESCAPE '\';

-- Premium is credited only by a verified purchase and spent only on cosmetics, so Silver can never buy a gameplay advantage.
CREATE TRIGGER ledger_premium_spend BEFORE INSERT ON ledger
WHEN NEW.currency = 'premium' AND NEW.reason IN ('spend_cosmetic','spend_relic')
BEGIN
  SELECT RAISE(ABORT, 'premium can only be spent on cosmetic items')
  WHERE NEW.ref IS NULL OR NOT EXISTS (SELECT 1 FROM catalog_items WHERE item_id = NEW.ref AND kind IN ('cosmetic','relic_cosmetic') AND affects_combat = 0);
END;
CREATE TRIGGER ledger_premium_iap_ref BEFORE INSERT ON ledger
WHEN NEW.currency = 'premium' AND NEW.reason = 'iap_purchase' AND NEW.ref IS NULL
BEGIN SELECT RAISE(ABORT, 'a premium credit needs a store transaction id'); END;
CREATE TRIGGER ledger_no_overdraft BEFORE INSERT ON ledger
WHEN NEW.delta < 0 AND (SELECT COALESCE(SUM(delta),0) FROM ledger WHERE iid = NEW.iid AND currency = NEW.currency) + NEW.delta < 0
BEGIN SELECT RAISE(ABORT, 'insufficient balance'); END;
-- append only: history is never edited or deleted (corrections are new rows)
CREATE TRIGGER ledger_no_update BEFORE UPDATE ON ledger BEGIN SELECT RAISE(ABORT, 'ledger is append only'); END;
CREATE TRIGGER ledger_no_delete BEFORE DELETE ON ledger BEGIN SELECT RAISE(ABORT, 'ledger is append only'); END;
