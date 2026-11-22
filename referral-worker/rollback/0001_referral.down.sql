-- Rollback for 0001 (wrangler does not run this automatically; use `wrangler d1 execute medieval-ages-play --remote --file=migrations/0001_referral.down.sql`).
-- Destroys all referral data. The ledger delete trigger must go first.
DROP TRIGGER IF EXISTS ledger_no_delete; DROP TRIGGER IF EXISTS ledger_no_update; DROP TRIGGER IF EXISTS ledger_no_overdraft;
DROP TRIGGER IF EXISTS ledger_premium_iap_ref; DROP TRIGGER IF EXISTS ledger_premium_spend;
DROP TABLE IF EXISTS ledger; DROP TABLE IF EXISTS catalog_items; DROP TABLE IF EXISTS rate_limits; DROP TABLE IF EXISTS config;
DROP TABLE IF EXISTS entitlements; DROP TABLE IF EXISTS rewards; DROP TABLE IF EXISTS matches; DROP TABLE IF EXISTS referrals;
DROP TABLE IF EXISTS referral_codes; DROP TABLE IF EXISTS installs;
