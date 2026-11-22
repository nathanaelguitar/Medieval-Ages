// Anonymous gameplay-funnel collector. Stores nothing about the sender's network: the request IP and
// headers are never read or logged. Body is text/plain JSON from navigator.sendBeacon (no CORS preflight).
import { admin } from './admin.js';
import { RETENTION_EVENTS, cleanRetention } from './events.js';
import { buildConfig } from './config.js';
import { V2, toV2, legacyMs, inSample } from './v2.js';
const MAX_BODY = 8192, MAX_EVENTS = 40;
const NAMES = new Set(['open', 'start', 'tut', 'tut_end', 'end', 'camp_end', 'bg', 'err', 'intro', 'fb_open', 'first', 'camp_start', 'menu', 'contact', 'order', 'signin_shown', 'signin_google', 'signin_email_sent', 'signin_completed', 'signout', ...Object.keys(RETENTION_EVENTS)]);   // the signin_* / signout names are the browser sign-in funnel (docs/TELEMETRY_EVENTS.md); payload is only an enum in st
const TAGS = new Set(['Intro too long', 'Too slow to start', 'Confusing', 'Too hard', 'Too easy', 'Boring', 'Bugs or crashes', 'Looks off']);
const str = (v, n) => String(v ?? '').slice(0, n);
const num = (v) => (Number.isFinite(+v) ? +v : 0);

export function toRows(b) {
  const iid = str(b.iid, 32), sid = str(b.sid, 16);
  if (!/^[0-9a-f]{16}$/.test(iid)) return [];
  const out = [];
  for (const x of (Array.isArray(b.ev) ? b.ev : []).slice(0, MAX_EVENTS)) {
    if (!x || V2[x.e] || !NAMES.has(x.e)) continue;   // v2 events (v2.js) never take the raw-row path
    const p = x.p && typeof x.p === 'object' ? x.p : {};
    const rc = cleanRetention(x.e, p);   // retention/referral events: validated enums only (events.js); an invalid payload drops the event
    if (rc === null) continue;
    if (rc) { out.push([iid, sid, str(b.plat, 8), str(b.v, 16), num(b.day), x.e, num(x.t), rc.st, rc.x, rc.lv, rc.t, 0, num(b.w), num(b.h), num(b.dpr)]); continue; }
    out.push([iid, sid, str(b.plat, 8), str(b.v, 16), num(b.day), x.e, num(x.t),
      // st: step index / end state / civ / mission; x: second detail (foe, camp, skip flag)
      // an error keeps its whole message (and line): 24 characters could not locate one
      x.e === 'err' ? str(p.m, 400) : str(p.st ?? p.i ?? p.win ?? p.civ ?? p.m ?? '', 24), x.e === 'err' ? str(p.l, 24) : str(p.foe ?? p.c ?? p.s ?? p.skip ?? '', 24),
      num(p.lv), num(p.t), num(p.d), num(b.w), num(b.h), num(b.dpr)]);
  }
  return out;
}
// Player feedback (explicit Send press): rating 0-5, a few fixed reasons, a short note. No IP, no contact details.
export function toFeedback(b) {
  const iid = str(b.iid, 32);
  if (!/^[0-9a-f]{16}$/.test(iid)) return null;
  const rating = Math.max(0, Math.min(5, Math.round(num(b.rating))));
  const tags = (Array.isArray(b.tags) ? b.tags : []).filter((t) => TAGS.has(t)).slice(0, 8).join('|');
  const msg = str(b.msg, 500).trim();
  if (!rating && !tags && !msg) return null;
  return [iid, str(b.plat, 8), str(b.v, 16), num(b.day), rating, tags, msg, str(b.src, 8), num(b.lv), b.started ? 1 : 0, b.tut ? 1 : 0];
}
const FB_SQL = 'INSERT INTO feedback (iid,plat,ver,day,rating,tags,msg,src,lv,started,tut) VALUES (?,?,?,?,?,?,?,?,?,?,?)';
// Optional email list: explicit consent, stored apart from the anonymous events, no install id, no IP.
export function toNotify(b) {
  const email = str(b.email, 120).trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) return null;
  // consent: the wording version the player agreed to ('legacy-v1' = the v1.1 card, which sends none) and where they signed up
  const consent = /^[a-z0-9-]{1,24}$/.test(str(b.consent, 24)) ? str(b.consent, 24) : 'legacy-v1';
  return { email, on: b.on ? 1 : 0, plat: str(b.plat, 8), lang: str(b.lang, 5), consent, src: ['settings', 'menu'].includes(b.src) ? b.src : '' };
}
// v1 events that fire often: stored raw only for the installs inside telemetry_legacy_pct; 'order' / 'contact' become once-per-install milestones (telemetry_legacy_ms)
const LEGACY_HIGH = new Set(['open', 'start', 'tut', 'tut_end', 'end', 'camp_end', 'bg', 'intro', 'fb_open', 'first', 'camp_start', 'menu', 'contact', 'order']);
const LEGACY_MS = new Set(['order', 'contact']);
// The remote config is read at most once a minute per isolate (one small D1 read), and never fails: defaults when the table is missing.
const cfgCache = new WeakMap();
export async function getCfg(env) {
  const hit = cfgCache.get(env.DB); if (hit && Date.now() - hit.t < 60000) return hit.v;
  let rows = []; try { rows = (await env.DB.prepare('SELECT k, v FROM config').all()).results; } catch { /* table not migrated yet */ }
  const v = buildConfig(rows); try { cfgCache.set(env.DB, { t: Date.now(), v }); } catch { /* not an object */ }
  return v;
}
const SQL = 'INSERT INTO events (iid,sid,plat,ver,day,e,ms,st,x,lv,gt,dwell,w,h,dpr) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)';

export default {
  async fetch(req, env) {
    const cors = { 'access-control-allow-origin': '*' };
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { ...cors, 'access-control-allow-methods': 'GET, POST', 'access-control-allow-headers': 'content-type' } });
    const pth = new URL(req.url).pathname;
    if (pth.startsWith('/admin')) { const a = await admin(req, env, pth); if (a) return a; }
    if (pth === '/v1/config' && req.method === 'GET') {
      // remote config: static defaults, overridden by the D1 config table when it exists; never fails (offline defaults are the same map)
      let rows = []; try { rows = (await env.DB.prepare('SELECT k, v FROM config').all()).results; } catch { /* table not migrated yet */ }
      return new Response(JSON.stringify(buildConfig(rows)), { headers: { ...cors, 'content-type': 'application/json', 'cache-control': 'public, max-age=300' } });
    }
    if (req.method !== 'POST') return new Response('ok', { status: 200, headers: cors });
    const text = await req.text();
    if (text.length > MAX_BODY) return new Response('too large', { status: 413, headers: cors });
    let body;
    try { body = JSON.parse(text); } catch { return new Response('bad', { status: 400, headers: cors }); }
    if (new URL(req.url).pathname === '/notify') {
      const r = toNotify(body);
      if (!r) return new Response('bad', { status: 400, headers: cors });
      if (r.on) {
        // consent record (version, time, source); a database that has not run migrations/0002_phase1.sql yet takes the old insert
        try { await env.DB.prepare('INSERT OR IGNORE INTO subscribers (email,plat,lang,consent_v,consent_at,src) VALUES (?,?,?,?,unixepoch(),?)').bind(r.email, r.plat, r.lang, r.consent, r.src).run(); }
        catch { await env.DB.prepare('INSERT OR IGNORE INTO subscribers (email,plat,lang) VALUES (?,?,?)').bind(r.email, r.plat, r.lang).run(); }
      }
      else await env.DB.prepare('DELETE FROM subscribers WHERE email = ?').bind(r.email).run();
      return new Response(null, { status: 204, headers: cors });
    }
    if (new URL(req.url).pathname === '/feedback') {
      const r = toFeedback(body);
      if (r) {
        // at most 5 notes per install per day, so one client cannot flood the table
        const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM feedback WHERE iid = ? AND at > unixepoch() - 86400").bind(r[0]).first();
        if ((n?.n ?? 0) < 5) await env.DB.prepare(FB_SQL).bind(...r).run();
      }
      return new Response(null, { status: 204, headers: cors });
    }
    const cfg = await getCfg(env), now = Date.now();
    if (!inSample(body?.iid, cfg.telemetry_sample)) return new Response(null, { status: 204, headers: cors });   // outside the install sample: stored nothing (the game sends nothing either)
    let rows = toRows(body); const extra = [];
    if (rows.length) {   // v1 volume control (config): the legacy sample, and 'order' / 'contact' as milestones
      rows = rows.filter((r) => {
        if (!LEGACY_HIGH.has(r[5])) return true;
        if (!inSample(r[0], cfg.telemetry_legacy_pct)) return false;
        if (cfg.telemetry_legacy_ms && LEGACY_MS.has(r[5])) { extra.push(...legacyMs(r[0], r[5], body, now)); return false; }
        return true;
      });
    }
    if (rows.length) await env.DB.batch(rows.map((r) => env.DB.prepare(SQL).bind(...r)));
    const v2 = [...extra, ...toV2(body, cfg, now)];
    if (v2.length) { try { await env.DB.batch(v2.map(([q, a]) => env.DB.prepare(q).bind(...a))); } catch { /* migrations/0003_v2.sql not run yet: v1 is unaffected */ } }
    return new Response(null, { status: 204, headers: cors });
  },
  async scheduled(_e, env) {
    const days = Math.max(1, (await getCfg(env)).telemetry_raw_days | 0) || 365;
    await env.DB.prepare('DELETE FROM events WHERE at < unixepoch() - ?').bind(days * 86400).run();
    await env.DB.prepare('DELETE FROM feedback WHERE at < unixepoch() - 31536000').run();
    try {   // v2 tables (absent until migrations/0003_v2.sql): raw milestones follow the raw window, the daily counters are kept 400 days
      await env.DB.prepare('DELETE FROM ms WHERE at < unixepoch() - ?').bind(days * 86400).run();
      await env.DB.prepare("DELETE FROM agg WHERE d < date('now','-400 day')").run();
    } catch { /* not migrated */ }
  },
};
