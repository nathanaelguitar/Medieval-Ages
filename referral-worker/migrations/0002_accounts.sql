-- Medieval Ages play backend, migration 0002: browser accounts (docs/WEB_SIGNIN_SETUP.md).
-- Sign-in: Google ID token or an emailed 6-digit code. No passwords. Same Worker and same D1 as referral (migration 0001).
-- Clans / friends (docs/CLANS_FRIENDS.md) reference accounts(id) and may add columns or tables in 0003+.

CREATE TABLE accounts (
  id                   TEXT PRIMARY KEY,                       -- 128-bit random hex, server issued
  google_sub           TEXT UNIQUE,                            -- Google's stable subject id; NULL for email-code-only accounts
  email                TEXT NOT NULL UNIQUE CHECK (email = lower(email) AND instr(email, '@') > 1),
  email_verified       INTEGER NOT NULL DEFAULT 0 CHECK (email_verified IN (0,1)),
  created_at           INTEGER NOT NULL,
  age_confirmed_at     INTEGER,                                -- the player was shown "13 or older" and continued
  marketing_consent    INTEGER NOT NULL DEFAULT 0 CHECK (marketing_consent IN (0,1)),   -- separate, optional, unchecked by default
  marketing_consent_at INTEGER,
  consent_text_version TEXT,                                   -- which wording the player saw (docs/PRIVACY_UPDATES_NEEDED.md)
  terms_version        TEXT,
  status               TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','suspended')),
  last_login_at        INTEGER
);

-- Bearer session tokens: 256-bit random, only the SHA-256 is stored. Sliding 30 days.
CREATE TABLE sessions (
  token_hash   TEXT PRIMARY KEY,
  account_id   TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  created_at   INTEGER NOT NULL,
  expires_at   INTEGER NOT NULL,
  last_seen_at INTEGER NOT NULL,
  method       TEXT NOT NULL CHECK (method IN ('google','email'))
);
CREATE INDEX sessions_account ON sessions(account_id);
CREATE INDEX sessions_expiry ON sessions(expires_at);

-- One row per code sent. code_hash = HMAC-SHA256(AUTH_SECRET, email|code): a leaked table cannot be brute-forced without the secret.
CREATE TABLE email_codes (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  email      TEXT NOT NULL,
  code_hash  TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  attempts   INTEGER NOT NULL DEFAULT 0,
  used_at    INTEGER,
  want_marketing INTEGER NOT NULL DEFAULT 0 CHECK (want_marketing IN (0,1)),   -- the checkbox state when the code was requested
  consent_text_version TEXT
);
CREATE INDEX email_codes_email ON email_codes(email, created_at);

-- An anonymous install (migration 0001) can be attached to an account: referrals and rewards follow the account.
-- One install belongs to at most one account; an account may own several installs (phone, browser).
CREATE TABLE account_installs (
  iid        TEXT PRIMARY KEY REFERENCES installs(iid),
  account_id TEXT NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  linked_at  INTEGER NOT NULL
);
CREATE INDEX account_installs_account ON account_installs(account_id);

INSERT OR IGNORE INTO config (k, v) VALUES ('accounts_enabled', '1');
