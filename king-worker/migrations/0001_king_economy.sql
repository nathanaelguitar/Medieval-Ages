-- King economy (silver ledger + ownership + discoveries). NOT DEPLOYED. Flag: silver_economy (default OFF).
-- D1 / SQLite. All money is integer silver. The ledger is append-only and double-entry: every txn sums to 0
-- across accounts (system accounts: system:store, system:revenue, system:grants, system:fees, escrow:<auctionId>).

CREATE TABLE IF NOT EXISTS ledger (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  txnId       TEXT    NOT NULL,                 -- groups the entries of one business operation (sum = 0)
  accountId   TEXT    NOT NULL,
  kind        TEXT    NOT NULL CHECK (kind IN ('purchase_credit','spend','refund_debit','refund_reverse','grant',
                                               'auction_escrow','auction_settle','gift')),
  silverDelta INTEGER NOT NULL CHECK (silverDelta <> 0),
  itemId      TEXT,
  refId       TEXT    NOT NULL,                 -- store transactionId / purchaseToken / request id: idempotency key
  createdAt   INTEGER NOT NULL,                 -- unix ms
  source      TEXT    NOT NULL,                 -- apple | google | king | admin | auction | system
  UNIQUE (refId, accountId)
);
CREATE INDEX IF NOT EXISTS ledger_account ON ledger (accountId, id);
CREATE INDEX IF NOT EXISTS ledger_txn ON ledger (txnId);

CREATE TRIGGER IF NOT EXISTS ledger_no_update BEFORE UPDATE ON ledger BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END;
CREATE TRIGGER IF NOT EXISTS ledger_no_delete BEFORE DELETE ON ledger BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END;

-- Cached balance, maintained ONLY by this trigger (derived from the ledger, rebuildable).
CREATE TABLE IF NOT EXISTS balances (
  accountId TEXT PRIMARY KEY,
  silver    INTEGER NOT NULL DEFAULT 0,
  updatedAt INTEGER NOT NULL
);
CREATE TRIGGER IF NOT EXISTS ledger_balance AFTER INSERT ON ledger BEGIN
  INSERT INTO balances (accountId, silver, updatedAt) VALUES (NEW.accountId, NEW.silverDelta, NEW.createdAt)
  ON CONFLICT (accountId) DO UPDATE SET silver = silver + NEW.silverDelta, updatedAt = NEW.createdAt;
END;

-- Owned instances. A relic copy is an INSTANCE (instanceId), with an edition serial for limited/unique supply.
-- Auction / gift = change ownerAccountId (+ ownership_history row + ledger entries). No redesign needed.
CREATE TABLE IF NOT EXISTS ownership (
  instanceId     TEXT PRIMARY KEY,
  itemId         TEXT    NOT NULL,              -- catalog id
  serial         INTEGER,                       -- NULL for unlimited items; 1..N for limited; 1 for unique
  ownerAccountId TEXT    NOT NULL,
  acquiredAt     INTEGER NOT NULL,
  acquiredVia    TEXT    NOT NULL,              -- purchase | auction | gift | grant
  acquiredRef    TEXT,
  pricePaid      INTEGER NOT NULL DEFAULT 0,
  status         TEXT    NOT NULL CHECK (status IN ('owned','escrow','transferred','revoked')),
  ownerKey       TEXT GENERATED ALWAYS AS (ownerAccountId || ':' || itemId) VIRTUAL
);
-- one active copy of a given item per account; one active holder per (item, serial)
CREATE UNIQUE INDEX IF NOT EXISTS ownership_one_per_account ON ownership (ownerAccountId, itemId) WHERE status IN ('owned','escrow');
CREATE UNIQUE INDEX IF NOT EXISTS ownership_serial_active   ON ownership (itemId, serial) WHERE serial IS NOT NULL AND status IN ('owned','escrow');
CREATE INDEX IF NOT EXISTS ownership_owner ON ownership (ownerAccountId, status);
CREATE INDEX IF NOT EXISTS ownership_item  ON ownership (itemId, status);

CREATE TABLE IF NOT EXISTS ownership_history (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  instanceId  TEXT    NOT NULL,
  fromAccount TEXT,
  toAccount   TEXT,
  via         TEXT    NOT NULL,                 -- purchase | auction | gift | revoke | list | unlist
  refId       TEXT    NOT NULL,
  at          INTEGER NOT NULL,
  UNIQUE (instanceId, refId, via)
);

-- Relic discovery is free, client-reported, plausibility-checked; it only unlocks the PURCHASE option.
CREATE TABLE IF NOT EXISTS discoveries (
  accountId    TEXT    NOT NULL,
  relicId      TEXT    NOT NULL,
  discoveredAt INTEGER NOT NULL,
  PRIMARY KEY (accountId, relicId)
);

-- Store transaction register (refund mapping, store-side idempotency, audit).
CREATE TABLE IF NOT EXISTS store_purchases (
  platform   TEXT NOT NULL CHECK (platform IN ('apple','google')),
  storeTxnId TEXT NOT NULL,                     -- Apple transactionId | Google purchaseToken (NOT orderId)
  accountId  TEXT NOT NULL,
  productId  TEXT NOT NULL,
  silver     INTEGER NOT NULL,
  status     TEXT NOT NULL CHECK (status IN ('credited','refunded')),
  orderId    TEXT,
  createdAt  INTEGER NOT NULL,
  updatedAt  INTEGER NOT NULL,
  PRIMARY KEY (platform, storeTxnId)
);
CREATE INDEX IF NOT EXISTS store_purchases_account ON store_purchases (accountId);

CREATE TABLE IF NOT EXISTS account_flags (
  accountId   TEXT PRIMARY KEY,
  createdAt   INTEGER NOT NULL,                 -- account creation time (trade minimum age)
  tradeLocked INTEGER NOT NULL DEFAULT 0,
  strikes     INTEGER NOT NULL DEFAULT 0        -- refund/chargeback strikes
);

CREATE TABLE IF NOT EXISTS audit_log (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  at        INTEGER NOT NULL,
  accountId TEXT,
  event     TEXT NOT NULL,
  detail    TEXT
);
CREATE INDEX IF NOT EXISTS audit_account ON audit_log (accountId, id);

-- King defeat/recovery integrity: server-stamped deadline. Never sold, never skippable. Clients can only RAISE it.
CREATE TABLE IF NOT EXISTS king_status (
  accountId    TEXT PRIMARY KEY,
  recoverUntil INTEGER NOT NULL DEFAULT 0,      -- server unix ms; king is wounded until then
  defeatCount  INTEGER NOT NULL DEFAULT 0,
  lastDefeatAt INTEGER NOT NULL DEFAULT 0
);
-- recoverUntil only ever increases through normal code paths (an operator correction is a manual migration).
CREATE TRIGGER IF NOT EXISTS king_recover_monotonic BEFORE UPDATE OF recoverUntil ON king_status
WHEN NEW.recoverUntil < OLD.recoverUntil
BEGIN SELECT RAISE(ABORT, 'recoverUntil is monotonic'); END;

CREATE TABLE IF NOT EXISTS king_defeats (
  accountId TEXT NOT NULL,
  refId     TEXT NOT NULL,                      -- resolver event id: a defeat is stamped once
  at        INTEGER NOT NULL,
  PRIMARY KEY (accountId, refId)
);

-- Game state of an owned premium vehicle (flagship). Ownership row stays 'owned' forever; destruction only makes it
-- TEMPORARILY UNAVAILABLE. Repair is paid in earned GOLD (game side), never silver. Same integrity rules as king_status.
CREATE TABLE IF NOT EXISTS item_state (
  instanceId     TEXT PRIMARY KEY,
  availableAfter INTEGER NOT NULL DEFAULT 0,    -- server unix ms; monotonic
  repairCostGold INTEGER NOT NULL DEFAULT 0,    -- informational, game-side gold sink; set by resolver from catalog
  destroyCount   INTEGER NOT NULL DEFAULT 0,
  lastDestroyedAt INTEGER NOT NULL DEFAULT 0
);
CREATE TRIGGER IF NOT EXISTS item_available_monotonic BEFORE UPDATE OF availableAfter ON item_state
WHEN NEW.availableAfter < OLD.availableAfter BEGIN SELECT RAISE(ABORT, 'availableAfter is monotonic'); END;
CREATE TABLE IF NOT EXISTS item_destroys (
  instanceId TEXT NOT NULL, refId TEXT NOT NULL, at INTEGER NOT NULL, PRIMARY KEY (instanceId, refId)
);
