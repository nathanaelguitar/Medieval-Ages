// Medieval Ages play Worker. Routes: /v1/... (game) and /admin/... (owner). Referral is dark until config referral_enabled = 1.
// Clans and friends (docs/CLANS_FRIENDS.md) will add route modules beside referral.js and share installs / entitlements / config.
import { bad, json, cors, loadConfig } from './util.js';
import * as R from './referral.js';
import { admin } from './admin.js';
import { AUTH_ROUTES, isAuthPath, authCors, originAllowed, sweepAuth } from './auth.js';

const GAME = {
  'POST /v1/install/register': R.register, 'GET /v1/referral/me': R.me, 'POST /v1/referral/redeem': R.redeem,
  'POST /v1/match/start': R.matchStart, 'POST /v1/match/complete': R.matchComplete,
  'GET /v1/entitlements': R.entitlements, 'POST /v1/entitlements/claim': R.claim,
};

export async function handle(req, env, opts = {}) {
  const now = opts.now ?? Math.floor(Date.now() / 1000);
  const path0 = new URL(req.url).pathname.replace(/\/+$/, '') || '/';
  const authRoute = isAuthPath(path0);
  const c = authRoute ? authCors(req, env) : cors(req, env);   // accounts: Pages origin + localhost only; game routes keep the install-token model
  const done = (res) => { for (const [k, v] of Object.entries(c)) res.headers.set(k, v); return res; };
  if (req.method === 'OPTIONS') return done(new Response(null, { status: 204 }));
  const path = path0;
  try {
    const cfg = await loadConfig(env);
    if (authRoute) {
      const h = AUTH_ROUTES[`${req.method} ${path}`];
      if (!h) return done(bad('not_found', 404));
      if (req.method !== 'GET' && !originAllowed(req.headers.get('origin') || '', env)) return done(bad('origin', 403));
      if (!cfg.accounts_enabled) return done(bad('disabled', 403));
      return done(await h(req, env, cfg, now, opts));
    }
    if (path.startsWith('/admin')) return done(await admin(req, env, path, cfg, now));
    if (path === '/v1/referral/config' && req.method === 'GET') return done(await R.getConfig(env, cfg));
    const h = GAME[`${req.method} ${path}`];
    if (!h) return done(bad('not_found', 404));
    if (!cfg.referral_enabled) return done(bad('disabled', 403));       // flag OFF: nothing is created, nothing is read
    return done(await h(req, env, cfg, now));
  } catch (e) {
    return done(json({ error: 'server_error' }, 500));                 // no internals in the answer
  }
}

export default {
  fetch: (req, env) => handle(req, env),
  async scheduled(_ev, env) { const cfg = await loadConfig(env); const now = Math.floor(Date.now() / 1000); await R.sweep(env, cfg, now); await sweepAuth(env, now); },
};
