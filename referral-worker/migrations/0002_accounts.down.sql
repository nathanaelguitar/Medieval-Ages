-- Removes the account tables (wrangler does not run *.down.sql by itself).
DROP TABLE IF EXISTS account_installs;
DROP TABLE IF EXISTS email_codes;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS accounts;
DELETE FROM config WHERE k = 'accounts_enabled';
