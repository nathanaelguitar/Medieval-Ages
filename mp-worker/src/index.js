// @ts-check
// Worker entry. Stateless validation happens HERE (format checks, HMAC verification, CORS, per-isolate
// rate limits) so that unauthenticated traffic never wakes a Durable Object.
import { cfg, corsHeaders, ctEqual, json, makeJoinSecret, checkJoinSecret, mintToken, newCode, newPin, normalizeCode, normalizePin, originAllowed, randomBytes, hex, verifyToken } from "./lib.js";

export { Room } from "./room.js";
export { Registry } from "./registry.js";

const PLAY_ID_RE = /^[A-Za-z0-9_-]{8,64}$/;

/** @type {Map<string, {t0:number, n:number}>} best-effort, per isolate */
const buckets = new Map();
function rateLimited(key, max, windowMs = 60000) {
  const t = Date.now();
  if (buckets.size > 5000) for (const [k, b] of buckets) if (t - b.t0 > windowMs) buckets.delete(k);
  let b = buckets.get(key);
  if (!b || t - b.t0 > windowMs) {
    b = { t0: t, n: 0 };
    buckets.set(key, b);
  }
  b.n++;
  return b.n > max;
}

async function readJson(request, max = 2048) {
  const text = await request.text();
  if (text.length > max) throw new Error("too_big");
  if (!text) return {};
  const v = JSON.parse(text);
  if (!v || typeof v !== "object") throw new Error("bad_json");
  return v;
}

export default {
  async fetch(request, env) {
    const c = cfg(env);
    const url = new URL(request.url);
    const origin = request.headers.get("origin");
    const cors = corsHeaders(origin);
    const reply = (obj, status = 200) => json(obj, status, cors);
    try {
      if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
      const path = url.pathname;
      if (!path.startsWith("/v1/mp/")) return reply({ error: "not_found" }, 404);
      if (path === "/v1/mp/health") return reply({ ok: true, disabled: c.MP_DISABLED === "1" });
      if (path.startsWith("/v1/mp/admin/")) return await admin(request, env, c, url, reply);

      if (!originAllowed(origin, c)) return reply({ error: "origin_not_allowed" }, 403);
      if (c.MP_DISABLED === "1") return reply({ error: "mp_disabled" }, 503);
      if (!env.MP_SECRET || String(env.MP_SECRET).length < 16) return reply({ error: "server_misconfigured" }, 500);
      const ip = request.headers.get("cf-connecting-ip") || "local";
      const registry = env.REGISTRY.get(env.REGISTRY.idFromName("global"));

      if (path === "/v1/mp/create" && request.method === "POST") {
        if (rateLimited(`c:${ip}`, c.CREATE_PER_MIN_IP)) return reply({ error: "rate_limited" }, 429);
        let body;
        try { body = await readJson(request); } catch { return reply({ error: "bad_request" }, 400); }
        if (body.playId !== undefined && !PLAY_ID_RE.test(String(body.playId))) return reply({ error: "bad_play_id" }, 400);
        const r = await registry.reserve(ip);
        if (!r.ok) return reply({ error: "unavailable", reason: r.reason }, r.reason === "ip_cap" ? 429 : 503);
        for (let i = 0; i < 5; i++) {
          const code = newCode();
          const pin = newPin();
          const uid = hex(randomBytes(6));
          const room = env.ROOM.get(env.ROOM.idFromName(code));
          const ini = await room.init({ uid, code, pin, hostPlayId: body.playId ?? null });
          if (!ini.ok) continue; // code collision, try another
          const joinSecret = await makeJoinSecret(env.MP_SECRET, code, uid);
          const hostToken = await mintToken(env.MP_SECRET, { r: code, s: "host", u: uid, e: ini.hardExpiresAt });
          return reply({ room: code, pin, shortCode: `${code}-${pin}`, joinSecret, invite: `${code}.${joinSecret}`, hostToken, expiresAt: ini.expiresAt, hardExpiresAt: ini.hardExpiresAt, turnMs: c.TURN_MS });
        }
        return reply({ error: "unavailable", reason: "code_space" }, 503);
      }

      if (path === "/v1/mp/join" && request.method === "POST") {
        if (rateLimited(`j:${ip}`, c.JOIN_PER_MIN_IP)) return reply({ error: "rate_limited" }, 429);
        let body;
        try { body = await readJson(request); } catch { return reply({ error: "bad_request" }, 400); }
        let code = normalizeCode(body.room);
        let secret = body.secret;
        if (!code && typeof body.invite === "string") {
          const [a, b] = body.invite.split(".");
          code = normalizeCode(a);
          secret = b;
        }
        if (!code) return reply({ error: "bad_room" }, 400);
        if (body.playId !== undefined && !PLAY_ID_RE.test(String(body.playId))) return reply({ error: "bad_play_id" }, 400);
        const hasSecret = typeof secret === "string" && secret.length > 0;
        if (c.MP_CODE_ONLY === "1" && !hasSecret && body.pin !== undefined) {
          /* a PIN that is not four digits cannot be right, and asking the room would spend one of its ten tries on a typo: refuse it here */
          const pin = normalizePin(body.pin);
          if (pin === null) return reply({ error: "bad_pin" }, 400);
          const room = env.ROOM.get(env.ROOM.idFromName(code));
          const r = await room.joinWithPin({ pin, guestPlayId: body.playId ?? null });
          if (!r.ok) {
            const status = r.error === "not_found" ? 404 : r.error === "room_full" ? 409 : r.error === "bad_pin" || r.error === "room_locked" ? 403 : 410;
            return reply(r.error === "bad_pin" ? { error: r.error, attemptsLeft: r.attemptsLeft } : { error: r.error }, status);
          }
          const guestToken = await mintToken(env.MP_SECRET, { r: code, s: "guest", u: r.uid, e: r.hardExpiresAt });
          return reply({ room: code, guestToken, turnMs: c.TURN_MS });
        }
        const uid = await checkJoinSecret(env.MP_SECRET, code, secret);
        if (!uid) return reply({ error: "bad_secret" }, 403);
        const room = env.ROOM.get(env.ROOM.idFromName(code));
        const r = await room.join({ uid, guestPlayId: body.playId ?? null });
        if (!r.ok) return reply({ error: r.error }, r.error === "not_found" ? 404 : r.error === "room_full" ? 409 : 410);
        const guestToken = await mintToken(env.MP_SECRET, { r: code, s: "guest", u: uid, e: r.hardExpiresAt });
        return reply({ room: code, guestToken, turnMs: c.TURN_MS });
      }

      if (path === "/v1/mp/ws" && request.method === "GET") {
        if (request.headers.get("upgrade") !== "websocket") return reply({ error: "upgrade_required" }, 426);
        if (rateLimited(`w:${ip}`, c.WS_PER_MIN_IP)) return reply({ error: "rate_limited" }, 429);
        const code = normalizeCode(url.searchParams.get("room"));
        const tok = await verifyToken(env.MP_SECRET, url.searchParams.get("token") || "");
        if (!code || !tok || tok.r !== code) return reply({ error: "bad_token" }, 401);
        // A killed registry also stops reconnects into new work, but live matches may finish.
        const headers = new Headers(request.headers);
        headers.set("x-mp-seat", tok.s);
        headers.set("x-mp-uid", tok.u);
        const room = env.ROOM.get(env.ROOM.idFromName(code));
        return room.fetch(new Request(request.url, { headers, method: "GET" }));
      }
      return reply({ error: "not_found" }, 404);
    } catch (e) {
      return json({ error: "internal", message: String(e && e.message || e).slice(0, 200) }, 500, cors);
    }
  },
};

async function admin(request, env, c, url, reply) {
  const given = (request.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  if (!env.ADMIN_SECRET || String(env.ADMIN_SECRET).length < 16 || !ctEqual(given, String(env.ADMIN_SECRET))) return reply({ error: "forbidden" }, 403);
  const registry = env.REGISTRY.get(env.REGISTRY.idFromName("global"));
  const p = url.pathname;
  if (p === "/v1/mp/admin/stats") {
    const code = normalizeCode(url.searchParams.get("room"));
    const out = { registry: await registry.stats() };
    if (code) out.room = await env.ROOM.get(env.ROOM.idFromName(code)).adminInfo();
    return reply(out);
  }
  if (p === "/v1/mp/admin/kill" && request.method === "POST") {
    const body = await readJson(request).catch(() => ({}));
    return reply(await registry.setKill(body.on !== false));
  }
  if (p === "/v1/mp/admin/evict" && request.method === "POST") {
    const code = normalizeCode(url.searchParams.get("room"));
    if (!code) return reply({ error: "bad_room" }, 400);
    return reply(await env.ROOM.get(env.ROOM.idFromName(code)).evict(url.searchParams.get("lose") === "1"));
  }
  return reply({ error: "not_found" }, 404);
}
