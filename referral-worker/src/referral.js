// Referral foundation. The Worker + D1 are the only authority: the client displays what these endpoints return and decides nothing.
import { bad, json, randHex, sha256, safeEq, makeCode, cleanCode, netHash, loadConfig, limited, bindingLimited, readJson, COUNTABLE_PLATS, PLATS } from './util.js';

const MODES = ['campaign', 'skirmish'];
const RESULTS = ['win', 'loss', 'resign'];
const LINK = 'https://medieval-ages.pages.dev/invite/';
const hex32 = (s) => /^[0-9a-f]{32}$/.test(s);
const tooMany = () => bad('rate_limited', 429, { retry_after: 60 });

// ---- auth: "Authorization: Bearer <iid>.<token>"; the token is shown once at registration and stored only as a hash ----
export async function auth(req, env) {
  const h = req.headers.get('authorization') || '';
  const m = h.match(/^Bearer ([0-9a-f]{32})\.([0-9a-f]{64})$/);
  if (!m) return { err: bad('unauthorized', 401) };
  const row = await env.DB.prepare('SELECT * FROM installs WHERE iid = ?').bind(m[1]).first();
  const got = await sha256(m[2]);
  if (!row || !safeEq(got, row.token_hash)) return { err: bad('unauthorized', 401) };   // wrong token and unknown install look the same
  if (row.banned) return { err: bad('forbidden', 403) };
  return { inst: row };
}

export async function register(req, env, cfg, now) {
  const { body, err } = await readJson(req); if (err) return bad(err);
  const plat = String(body.plat || ''); if (!PLATS.includes(plat)) return bad('bad_plat');
  const ver = String(body.ver ?? '').slice(0, 16).replace(/[^\w.\-]/g, '');
  const nh = await netHash(req, env, now, cfg.net_window_days);
  if (nh && (await limited(env, `reg:${nh}`, cfg.rl_register_net_hr, now))) return tooMany();
  if (await bindingLimited(env, nh || 'anon')) return tooMany();
  const age = Number.isFinite(+body.age_days) && body.age_days !== null && body.age_days !== '' ? Math.max(0, Math.min(3650, Math.floor(+body.age_days))) : null;
  const iid = randHex(16), token = randHex(32);
  await env.DB.prepare('INSERT INTO installs (iid, token_hash, plat, ver, created_at, age_hint, net_hash, net_seen_at) VALUES (?,?,?,?,?,?,?,?)')
    .bind(iid, await sha256(token), plat, ver, now, age, nh, nh ? now : null).run();
  return json({ iid, token, eligible: COUNTABLE_PLATS.includes(plat) }, 201);
}

async function touchNet(env, inst, req, cfg, now) {            // keep the caller's network hash fresh (it is purged after the window)
  const nh = await netHash(req, env, now, cfg.net_window_days);
  if (nh) { await env.DB.prepare('UPDATE installs SET net_hash = ?, net_seen_at = ? WHERE iid = ?').bind(nh, now, inst.iid).run(); inst.net_hash = nh; }
  return nh;
}

export async function rewardList(env) {
  return (await env.DB.prepare('SELECT reward_id, kind, threshold, item_id FROM rewards WHERE enabled = 1 ORDER BY threshold, reward_id').all()).results || [];
}

// Idempotent: INSERT OR IGNORE on UNIQUE(iid, reward_id). Called after every verification and lazily on reads, so enabling a reward later also catches up.
export async function grantFor(env, iid, now) {
  const { n } = await env.DB.prepare("SELECT COUNT(*) n FROM referrals WHERE referrer_iid = ? AND state = 'verified'").bind(iid).first();
  const own = await env.DB.prepare('SELECT plat, banned FROM installs WHERE iid = ?').bind(iid).first();
  if (!own || own.banned || !COUNTABLE_PLATS.includes(own.plat)) return 0;
  let made = 0;
  for (const r of await rewardList(env)) {
    if (n < r.threshold) continue;
    const res = await env.DB.prepare("INSERT OR IGNORE INTO entitlements (iid, reward_id, source, ref, created_at) VALUES (?, ?, 'referral', ?, ?)").bind(iid, r.reward_id, `recruits:${n}`, now).run();
    made += res.meta?.changes || 0;
  }
  return made;
}

export async function getConfig(env, cfg) {
  return json({ enabled: !!cfg.referral_enabled, min_match_secs: cfg.min_match_secs, rewards: cfg.referral_enabled ? await rewardList(env) : [] }, 200, { 'cache-control': 'public, max-age=300' });
}

export async function me(req, env, cfg, now) {
  const a = await auth(req, env); if (a.err) return a.err;
  const inst = a.inst;
  if (await limited(env, `me:${inst.iid}`, cfg.rl_me_hr, now)) return tooMany();
  await touchNet(env, inst, req, cfg, now);
  const eligible = COUNTABLE_PLATS.includes(inst.plat);
  if (!eligible) return json({ eligible: false, recruited: 0, required: 5, rewards: [] });
  let c = await env.DB.prepare('SELECT code FROM referral_codes WHERE iid = ?').bind(inst.iid).first();
  for (let i = 0; !c && i < 5; i++) {                           // ~6.5e11 codes: a collision is astronomically rare, retried anyway
    const code = makeCode();
    const r = await env.DB.prepare('INSERT OR IGNORE INTO referral_codes (code, iid) VALUES (?, ?)').bind(code, inst.iid).run();
    c = r.meta?.changes ? { code } : await env.DB.prepare('SELECT code FROM referral_codes WHERE iid = ?').bind(inst.iid).first();
  }
  await grantFor(env, inst.iid, now);
  const cnt = async (s) => (await env.DB.prepare('SELECT COUNT(*) n FROM referrals WHERE referrer_iid = ? AND state = ?').bind(inst.iid, s).first()).n;
  const mine = await env.DB.prepare('SELECT state FROM referrals WHERE recruit_iid = ?').bind(inst.iid).first();
  const ents = (await env.DB.prepare('SELECT reward_id, claimed_at FROM entitlements WHERE iid = ? AND revoked_at IS NULL').bind(inst.iid).all()).results || [];
  const rewards = (await rewardList(env)).map((r) => { const e = ents.find((x) => x.reward_id === r.reward_id); return { ...r, state: e ? (e.claimed_at ? 'claimed' : 'ready') : 'locked' }; });
  return json({ eligible: true, code: c.code, link: LINK + c.code, recruited: await cnt('verified'), required: rewards.length ? Math.min(...rewards.map((r) => r.threshold)) : 5, pending: await cnt('pending'), under_review: await cnt('held'), my_referral_state: mine ? mine.state : null, rewards });
}

export async function redeem(req, env, cfg, now) {
  const a = await auth(req, env); if (a.err) return a.err;
  const inst = a.inst;
  const { body, err } = await readJson(req); if (err) return bad(err);
  const code = cleanCode(body.code); if (!code) return bad('bad_code');
  if (await limited(env, `red:${inst.iid}`, cfg.rl_redeem_hr, now)) return tooMany();
  const nh = await touchNet(env, inst, req, cfg, now);
  if (nh && (await limited(env, `rednet:${nh}`, cfg.rl_redeem_hr * 3, now))) return tooMany();
  if (!COUNTABLE_PLATS.includes(inst.plat)) return bad('not_eligible', 403);                       // web installs never count
  const own = await env.DB.prepare('SELECT code FROM referral_codes WHERE iid = ?').bind(inst.iid).first();
  if (own && own.code === code) return bad('self_referral', 403);
  const owner = await env.DB.prepare('SELECT r.iid, i.plat, i.banned FROM referral_codes r JOIN installs i ON i.iid = r.iid WHERE r.code = ?').bind(code).first();
  if (!owner) return bad('unknown_code', 404);
  if (owner.iid === inst.iid) return bad('self_referral', 403);
  const prev = await env.DB.prepare('SELECT referrer_iid, state FROM referrals WHERE recruit_iid = ?').bind(inst.iid).first();
  if (prev) return prev.referrer_iid === owner.iid ? json({ ok: true, already: true, state: prev.state }) : bad('already_redeemed', 409);   // same code again = idempotent retry
  if (owner.banned || !COUNTABLE_PLATS.includes(owner.plat)) return bad('unknown_code', 404);
  if (now - inst.created_at > cfg.redeem_window_days * 86400 || (inst.age_hint !== null && inst.age_hint > cfg.redeem_window_days)) return bad('too_old', 403);
  const done = await env.DB.prepare('SELECT 1 x FROM matches WHERE iid = ? AND completed_at IS NOT NULL LIMIT 1').bind(inst.iid).first();
  if (done) return bad('already_played', 403);                                                     // the match that proves a recruit must come AFTER the code
  const r = await env.DB.prepare("INSERT OR IGNORE INTO referrals (recruit_iid, referrer_iid, code, redeemed_at, state) VALUES (?,?,?,?, 'pending')").bind(inst.iid, owner.iid, code, now).run();
  if (!r.meta?.changes) return bad('already_redeemed', 409);                                       // lost a race to a parallel redeem
  return json({ ok: true, state: 'pending' }, 201);
}

export async function matchStart(req, env, cfg, now) {
  const a = await auth(req, env); if (a.err) return a.err;
  const inst = a.inst;
  const { body, err } = await readJson(req); if (err) return bad(err);
  const mode = String(body.mode || ''); if (!MODES.includes(mode)) return bad('bad_mode');
  if (await limited(env, `ms:${inst.iid}`, cfg.rl_match_hr, now)) return tooMany();
  await touchNet(env, inst, req, cfg, now);
  const nonce = randHex(16);
  await env.DB.prepare('INSERT INTO matches (nonce, iid, mode, started_at) VALUES (?,?,?,?)').bind(nonce, inst.iid, mode, now).run();
  return json({ nonce, min_secs: cfg.min_match_secs }, 201);
}

// Decide a pending recruit when their first countable match completes. Returns [state, reason].
async function judge(env, cfg, rf, referrer, nh, now) {
  if (nh && referrer.net_hash && nh === referrer.net_hash) return ['held', 'same_network_as_referrer'];
  if (nh) {
    const { n } = await env.DB.prepare("SELECT COUNT(*) n FROM referrals WHERE referrer_iid = ? AND net_hash = ? AND state IN ('verified','held') AND redeemed_at >= ?").bind(rf.referrer_iid, nh, now - cfg.net_window_days * 86400).first();
    if (n >= cfg.max_per_net) return ['held', 'network_cluster'];
  }
  const v = await env.DB.prepare("SELECT COUNT(*) n FROM referrals WHERE referrer_iid = ? AND state = 'verified' AND verified_at >= ?").bind(rf.referrer_iid, now - 86400).first();
  if (v.n >= cfg.velocity_24h) return ['held', 'velocity'];
  if (now - rf.redeemed_at < cfg.one_sitting_secs) return ['held', 'one_sitting'];
  return ['verified', null];
}

export async function matchComplete(req, env, cfg, now) {
  const a = await auth(req, env); if (a.err) return a.err;
  const inst = a.inst;
  const { body, err } = await readJson(req); if (err) return bad(err);
  const nonce = String(body.nonce || ''); const result = String(body.result || ''); const secs = Math.round(+body.secs);
  if (!hex32(nonce) || !RESULTS.includes(result) || !Number.isFinite(secs) || secs < 0 || secs > 86400) return bad('bad_request');
  if (await limited(env, `mc:${inst.iid}`, cfg.rl_match_hr, now)) return tooMany();
  const m = await env.DB.prepare('SELECT * FROM matches WHERE nonce = ? AND iid = ?').bind(nonce, inst.iid).first();
  if (!m) return bad('unknown_nonce', 404);
  if (m.completed_at !== null) return bad('replayed', 409);                                        // a nonce completes once
  const elapsed = now - m.started_at;
  if (elapsed > cfg.match_max_secs) return bad('expired', 410);
  if (elapsed < cfg.min_match_secs) return bad('too_fast', 422, { min_secs: cfg.min_match_secs });  // not consumed: nothing is recorded for it
  if (Math.abs(secs - elapsed) > Math.max(10, cfg.tolerance * elapsed)) return bad('time_mismatch', 422);
  const nh = await touchNet(env, inst, req, cfg, now);
  const upd = await env.DB.prepare('UPDATE matches SET completed_at = ?, secs = ?, result = ? WHERE nonce = ? AND completed_at IS NULL').bind(now, secs, result, nonce).run();
  if (!upd.meta?.changes) return bad('replayed', 409);                                             // atomic: a parallel replay loses here
  let state = null;
  if (result !== 'resign' && COUNTABLE_PLATS.includes(inst.plat)) {                                // a resignation is not a completed match
    const rf = await env.DB.prepare("SELECT * FROM referrals WHERE recruit_iid = ? AND state = 'pending'").bind(inst.iid).first();
    if (rf) {
      const referrer = await env.DB.prepare('SELECT * FROM installs WHERE iid = ?').bind(rf.referrer_iid).first();
      let reason;
      if (!referrer || referrer.banned) [state, reason] = ['rejected', 'referrer_unavailable'];
      else [state, reason] = await judge(env, cfg, rf, referrer, nh, now);
      await env.DB.prepare("UPDATE referrals SET state = ?, reason = ?, net_hash = ?, verified_at = CASE WHEN ? = 'verified' THEN ? END, held_at = CASE WHEN ? = 'held' THEN ? END WHERE recruit_iid = ? AND state = 'pending'")
        .bind(state, reason, nh, state, now, state, now, inst.iid).run();
      if (state === 'verified') await grantFor(env, rf.referrer_iid, now);
    }
  }
  return json({ ok: true, counted: state === 'verified' ? 'verified' : state === 'held' ? 'review' : state ? 'rejected' : 'none' });   // the reason for a hold is never told to the player
}

const entView = (e) => ({ reward_id: e.reward_id, kind: e.kind, item_id: e.item_id, state: e.claimed_at ? 'claimed' : 'ready', created_at: e.created_at });
async function myEntitlements(env, iid) {
  return (await env.DB.prepare('SELECT e.reward_id, e.created_at, e.claimed_at, r.kind, r.item_id FROM entitlements e JOIN rewards r ON r.reward_id = e.reward_id WHERE e.iid = ? AND e.revoked_at IS NULL ORDER BY e.id').bind(iid).all()).results || [];
}
export async function entitlements(req, env, cfg, now) {
  const a = await auth(req, env); if (a.err) return a.err;
  await grantFor(env, a.inst.iid, now);
  return json({ entitlements: (await myEntitlements(env, a.inst.iid)).map(entView) });
}
// "Claim" only records that the player took the reward in the app (the unlock itself is local content keyed by item_id). Idempotent.
export async function claim(req, env, cfg, now) {
  const a = await auth(req, env); if (a.err) return a.err;
  const { body, err } = await readJson(req); if (err) return bad(err);
  const id = String(body.reward_id || ''); if (!/^[a-z0-9_]{1,40}$/.test(id)) return bad('bad_request');
  await env.DB.prepare('UPDATE entitlements SET claimed_at = COALESCE(claimed_at, ?) WHERE iid = ? AND reward_id = ? AND revoked_at IS NULL').bind(now, a.inst.iid, id).run();
  const e = (await myEntitlements(env, a.inst.iid)).find((x) => x.reward_id === id);
  return e ? json(entView(e)) : bad('no_entitlement', 404);
}

// Cron + admin: held recruits release after hold_hours (unless rejected), stale matches / limiter rows / network hashes are purged.
export async function sweep(env, cfg, now) {
  let released = 0;
  if (cfg.hold_hours > 0) {
    const rows = (await env.DB.prepare("SELECT recruit_iid, referrer_iid FROM referrals WHERE state = 'held' AND held_at <= ?").bind(now - cfg.hold_hours * 3600).all()).results || [];
    for (const r of rows) {
      await env.DB.prepare("UPDATE referrals SET state = 'verified', verified_at = ?, reason = COALESCE(reason,'') || '+auto_release' WHERE recruit_iid = ? AND state = 'held'").bind(now, r.recruit_iid).run();
      await grantFor(env, r.referrer_iid, now); released++;
    }
  }
  await env.DB.prepare('DELETE FROM matches WHERE completed_at IS NULL AND started_at < ?').bind(now - cfg.match_max_secs).run();
  await env.DB.prepare('DELETE FROM rate_limits WHERE win < ?').bind(Math.floor(now / 3600) - 48).run();
  const cut = now - cfg.net_window_days * 86400;
  await env.DB.prepare('UPDATE installs SET net_hash = NULL WHERE net_seen_at < ?').bind(cut).run();
  await env.DB.prepare('UPDATE referrals SET net_hash = NULL WHERE redeemed_at < ?').bind(cut).run();
  return { released };
}
export { loadConfig };
