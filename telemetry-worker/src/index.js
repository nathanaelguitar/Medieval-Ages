// Anonymous gameplay-funnel collector. Stores nothing about the sender's network: the request IP and
// headers are never read or logged. Body is text/plain JSON from navigator.sendBeacon (no CORS preflight).
const MAX_BODY = 8192, MAX_EVENTS = 40;
const NAMES = new Set(['open', 'start', 'tut', 'tut_end', 'end', 'camp_end', 'bg', 'err']);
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
      str(p.st ?? p.i ?? p.win ?? p.civ ?? p.m ?? '', 24), str(p.foe ?? p.c ?? p.s ?? p.skip ?? '', 24),
      num(p.lv), num(p.t), num(p.d), num(b.w), num(b.h), num(b.dpr)]);
  }
  return out;
}
const SQL = 'INSERT INTO events (iid,sid,plat,ver,day,e,ms,st,x,lv,gt,dwell,w,h,dpr) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)';

export default {
  async fetch(req, env) {
    const cors = { 'access-control-allow-origin': '*' };
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { ...cors, 'access-control-allow-methods': 'POST', 'access-control-allow-headers': 'content-type' } });
    if (req.method !== 'POST') return new Response('ok', { status: 200, headers: cors });
    const text = await req.text();
    if (text.length > MAX_BODY) return new Response('too large', { status: 413, headers: cors });
    let body;
    try { body = JSON.parse(text); } catch { return new Response('bad', { status: 400, headers: cors }); }
    const rows = toRows(body);
    if (rows.length) await env.DB.batch(rows.map((r) => env.DB.prepare(SQL).bind(...r)));
    return new Response(null, { status: 204, headers: cors });
  },
  async scheduled(_e, env) {
    await env.DB.prepare('DELETE FROM events WHERE at < unixepoch() - 31536000').run();
  },
};
