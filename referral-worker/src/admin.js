// Owner-only endpoints (x-key = ADMIN_KEY secret). Review held recruits, revoke an entitlement, change config / rewards.
import { json, bad, safeEq, readJson, DEFAULTS } from './util.js';
import { grantFor, sweep } from './referral.js';

export async function admin(req, env, path, cfg, now) {
  const key = req.headers.get('x-key') || '';
  if (!env.ADMIN_KEY || !safeEq(key, env.ADMIN_KEY)) return bad('unauthorized', 401);
  const db = env.DB;
  if (path === '/admin/referral/held' && req.method === 'GET') {
    return json({ held: (await db.prepare("SELECT recruit_iid, referrer_iid, redeemed_at, held_at, reason FROM referrals WHERE state = 'held' ORDER BY held_at").all()).results });
  }
  if (req.method !== 'POST') return bad('not_found', 404);
  const { body, err } = await readJson(req); if (err) return bad(err);
  if (path === '/admin/referral/review') {            // {recruit_iid, action: approve|reject}
    const st = body.action === 'approve' ? 'verified' : body.action === 'reject' ? 'rejected' : null; if (!st) return bad('bad_action');
    const rf = await db.prepare("SELECT referrer_iid FROM referrals WHERE recruit_iid = ? AND state IN ('held','pending')").bind(String(body.recruit_iid || '')).first();
    if (!rf) return bad('not_found', 404);
    await db.prepare('UPDATE referrals SET state = ?, verified_at = CASE WHEN ? = \'verified\' THEN ? END, reason = COALESCE(reason,\'\') || ? WHERE recruit_iid = ?').bind(st, st, now, '+admin_' + body.action, String(body.recruit_iid)).run();
    if (st === 'verified') await grantFor(env, rf.referrer_iid, now);
    return json({ ok: true });
  }
  if (path === '/admin/entitlement/revoke') {         // {iid, reward_id}
    const r = await db.prepare('UPDATE entitlements SET revoked_at = ? WHERE iid = ? AND reward_id = ? AND revoked_at IS NULL').bind(now, String(body.iid || ''), String(body.reward_id || '')).run();
    return json({ ok: true, revoked: r.meta?.changes || 0 });
  }
  if (path === '/admin/config') {                     // {k, v}: only known keys, numeric
    const k = String(body.k || ''); if (!(k in DEFAULTS) || !Number.isFinite(Number(body.v))) return bad('bad_config');
    await db.prepare('INSERT INTO config (k, v, updated_at) VALUES (?,?,?) ON CONFLICT(k) DO UPDATE SET v = excluded.v, updated_at = excluded.updated_at').bind(k, String(Number(body.v)), now).run();
    return json({ ok: true });
  }
  if (path === '/admin/reward') {                     // {reward_id, kind, threshold, item_id, enabled}
    const id = String(body.reward_id || ''), kind = String(body.kind || '');
    if (!/^[a-z0-9_]{1,40}$/.test(id) || !['civ_dlc', 'cosmetic'].includes(kind) || !(body.threshold > 0) || !/^[a-z0-9_]{1,40}$/.test(String(body.item_id || ''))) return bad('bad_reward');
    await db.prepare('INSERT INTO rewards (reward_id, kind, threshold, item_id, enabled) VALUES (?,?,?,?,?) ON CONFLICT(reward_id) DO UPDATE SET kind = excluded.kind, threshold = excluded.threshold, item_id = excluded.item_id, enabled = excluded.enabled')
      .bind(id, kind, Math.floor(body.threshold), String(body.item_id), body.enabled ? 1 : 0).run();
    return json({ ok: true });
  }
  if (path === '/admin/sweep') return json({ ok: true, ...(await sweep(env, cfg, now)) });
  return bad('not_found', 404);
}
