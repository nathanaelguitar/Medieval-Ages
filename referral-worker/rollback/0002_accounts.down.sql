-- Removes the account tables. Lives outside migrations/ on purpose so `wrangler d1 migrations apply` never runs it: wrangler d1 execute medieval-ages-play --remote --file=rollback/0002_accounts.down.sql
DROP TABLE IF EXISTS account_installs;
DROP TABLE IF EXISTS email_codes;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS accounts;
DELETE FROM config WHERE k = 'accounts_enabled';
