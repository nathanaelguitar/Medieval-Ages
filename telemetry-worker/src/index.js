// Anonymous gameplay-funnel collector. Stores nothing about the sender's network: the request IP and
// headers are never read or logged. Body is text/plain JSON from navigator.sendBeacon (no CORS preflight).
import { admin } from './admin.js';
const MAX_BODY = 8192, MAX_EVENTS = 40;
const NAMES = new Set(['open', 'start', 'tut', 'tut_end', 'end', 'camp_end', 'bg', 'err', 'intro', 'fb_open', 'first', 'camp_start', 'menu', 'contact', 'order']);
const TAGS = new Set(['Intro too long', 'Too slow to start', 'Confusing', 'Too hard', 'Too easy', 'Boring', 'Bugs or crashes', 'Looks off']);
const str = (v, n) => String(v ?? '').slice(0, n);
const num = (v) => (Number.isFinite(+v) ? +v : 0);

export function toRows(b) {
  const iid = str(b.iid, 32), sid = str(b.sid, 16);
  if (!/^[0-9a-f]{16}$/.test(iid)) return [];
  const out = [];
  for (const x of (Array.isArray(b.ev) ? b.ev : []).slice(0, MAX_EVENTS)) {
    if (!x || !NAMES.has(x.e)) continue;
    const p = x.p && typeof x.p === 'object' ? x.p : {};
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
  return { email, on: b.on ? 1 : 0, plat: str(b.plat, 8), lang: str(b.lang, 5) };
}
const SQL = 'INSERT INTO events (iid,sid,plat,ver,day,e,ms,st,x,lv,gt,dwell,w,h,dpr) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)';

export default {
  async fetch(req, env) {
    const cors = { 'access-control-allow-origin': '*' };
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { ...cors, 'access-control-allow-methods': 'POST', 'access-control-allow-headers': 'content-type' } });
    const pth = new URL(req.url).pathname;
    if (pth.startsWith('/admin')) { const a = await admin(req, env, pth); if (a) return a; }
    if (req.method !== 'POST') return new Response('ok', { status: 200, headers: cors });
    const text = await req.text();
    if (text.length > MAX_BODY) return new Response('too large', { status: 413, headers: cors });
    let body;
    try { body = JSON.parse(text); } catch { return new Response('bad', { status: 400, headers: cors }); }
    if (new URL(req.url).pathname === '/notify') {
      const r = toNotify(body);
      if (!r) return new Response('bad', { status: 400, headers: cors });
      if (r.on) await env.DB.prepare('INSERT OR IGNORE INTO subscribers (email,plat,lang) VALUES (?,?,?)').bind(r.email, r.plat, r.lang).run();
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
    const rows = toRows(body);
    if (rows.length) await env.DB.batch(rows.map((r) => env.DB.prepare(SQL).bind(...r)));
    return new Response(null, { status: 204, headers: cors });
  },
  async scheduled(_e, env) {
    await env.DB.prepare('DELETE FROM events WHERE at < unixepoch() - 31536000').run();
    await env.DB.prepare('DELETE FROM feedback WHERE at < unixepoch() - 31536000').run();
  },
};
