// @ts-check
// Shared helpers: config, ids, stateless HMAC tokens, CORS, usage estimate.

/** Defaults. Every key can be overridden by a wrangler [vars] entry (strings are parsed to numbers). */
export const DEFAULTS = {
  MP_DISABLED: "0",
  MP_CODE_ONLY: "0", // 1 = allow joining with {room, pin}; the long invite secret still works
  D1_PLAYERS: "0", // 1 = also upsert two anonymous player rows (3 D1 row writes/match instead of 1)
  TEST_HOOKS: "0", // 1 = enables /v1/mp/admin/evict (local tests only)
  ALLOWED_ORIGINS: "https://medieval-ages.pages.dev",
  // --- lockstep knobs (advisory values are sent to clients in `welcome`/`start`) ---
  TURN_MS: 100, // advisory turn length (ARCH: 50 ms tick x 2 ticks per turn)
  INPUT_DELAY: 2, // turns; turns [0, INPUT_DELAY) are implicitly empty
  MAX_BATCH: 16, // max turn records per `turns` message
  MAX_MSG_BYTES: 4096, // any non-snapshot client message
  MAX_SNAPSHOT_BYTES: 131077, // resync SNAPSHOT frame cap: mp-core MP_SNAP_MAX (128 KiB) + 5 header bytes
  MAX_START_SNAPSHOT_BYTES: 65541, // start-of-match snapshot cap: 64 KiB compressed + 5 header bytes
  SYNC_TIMEOUT_MS: 30 * 1000, // whole sync phase (snapshot out, snapshot_ack back)
  MAX_AHEAD: 32, // how many turns a seat may run ahead of the barrier
  LOG_MAX_TURNS: 6000, // hard cap (turn records)
  LOG_MAX_BYTES: 262144, // hard cap (payload bytes + 12 per record); the log is a ring above the last checkpoint
  SNAP_EVERY_TURNS: 3000, // host checkpoint snapshot every N turns (5 min at 100 ms turns) ...
  SNAP_EVERY_MS: 300000, // ... or every 5 minutes, or when the log reaches half its byte cap
  CP_LEAD_TURNS: 20, // the checkpoint turn is this many turns ahead of the request
  CP_RETRY_MS: 30000,
  MATCH_CAP_MS: 3 * 60 * 60 * 1000, // hard match cap (counted from start)
  CAP_WARN_MS: 15 * 60 * 1000, // warn clients this long before the cap
  END_WAIT_MS: 60 * 1000, // wait for the second end report; then the single report counts, flagged unconfirmed
  // --- lifecycle ---
  UNJOINED_TTL_MS: 30 * 60 * 1000,
  HARD_TTL_MS: 4 * 60 * 60 * 1000,
  GRACE_MS: 60 * 1000, // pause window after a seat drops, then forfeit
  STALL_MS: 20 * 1000, // connected seat not submitting: notify
  STALL_FORFEIT_MS: 90 * 1000, // ...and forfeit
  SNAPSHOT_TIMEOUT_MS: 15 * 1000,
  MAX_DESYNC: 3,
  CHECKPOINT_MS: 8000, // < the 10 s hibernation idle threshold, see docs/mp/CF_FREE_TIER_MODEL.md
  REPORT_MS: 30000, // room -> registry usage report cadence
  ENDED_RETENTION_MS: 10 * 60 * 1000,
  // --- abuse / usage guard ---
  MAX_ROOMS_PER_DAY: 60,
  ROOMS_PER_IP_DAY: 20,
  CREATE_PER_MIN_IP: 6,
  JOIN_PER_MIN_IP: 20,
  WS_PER_MIN_IP: 40,
  PIN_MAX_ATTEMPTS: 10, // wrong PIN guesses per room before that room's PIN path locks
  GUARD_FRACTION: 0.6,
  FREE_DO_REQ_DAY: 100000,
  FREE_GBS_DAY: 13000,
  ACCOUNT_REQ_BASELINE: 0, // requests/day other Workers on this account already use (telemetry...)
  DO_MEMORY_GB: 0.125, // billed memory per DO: 128 MB
  FIXED_REQS_PER_ROOM: 4, // create + join + registry reserve + final report (estimate)
};

/** @param {Record<string, any>} env */
export function cfg(env) {
  /** @type {Record<string, any>} */
  const c = {};
  for (const [k, d] of Object.entries(DEFAULTS)) {
    const v = env && env[k] !== undefined ? env[k] : d;
    c[k] = typeof d === "number" ? Number(v) : String(v);
    if (typeof d === "number" && !Number.isFinite(c[k])) c[k] = d;
  }
  return c;
}

const enc = new TextEncoder();
const dec = new TextDecoder();

export function b64u(/** @type {Uint8Array} */ bytes) {
  let s = "";
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
export function unb64u(/** @type {string} */ str) {
  const s = str.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((str.length + 3) % 4);
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
export function randomBytes(n) {
  return crypto.getRandomValues(new Uint8Array(n));
}
export function hex(/** @type {Uint8Array} */ b) {
  return [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
}

/** 31 symbols: no 0/O/1/I/L. 6 chars ~ 29.7 bits (a *routing* name, never the secret). */
export const CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
export const CODE_RE = /^[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}$/;
export function newCode() {
  let out = "";
  while (out.length < 6) {
    for (const b of randomBytes(12)) {
      if (b < 248 && out.length < 6) out += CODE_ALPHABET[b % 31]; // 248 = 31*8, rejection sampling
    }
  }
  return out;
}
export function normalizeCode(/** @type {any} */ s) {
  if (typeof s !== "string") return null;
  const c = s.trim().toUpperCase();
  return CODE_RE.test(c) ? c : null;
}

/** 4-digit PIN, zero padded. Rejection sampling keeps all 10000 values equally likely. */
export function newPin() {
  for (;;) {
    const b = randomBytes(2);
    const n = (b[0] << 8) | b[1];
    if (n < 60000) return String(n % 10000).padStart(4, "0"); // 60000 = 6 * 10000
  }
}
/** Accept "4821" or the JSON number 4821; return a 4-digit string or null. */
export function normalizePin(/** @type {any} */ v) {
  if (typeof v === "number" && Number.isInteger(v) && v >= 0 && v <= 9999) return String(v).padStart(4, "0");
  if (typeof v === "string") {
    const s = v.trim();
    if (/^\d{4}$/.test(s)) return s;
  }
  return null;
}

/** @param {string} secret */
async function hmacKey(secret) {
  return crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
}
export async function mac16(/** @type {string} */ secret, /** @type {string} */ msg) {
  const sig = await crypto.subtle.sign("HMAC", await hmacKey(secret), enc.encode(msg));
  return new Uint8Array(sig).slice(0, 16);
}
export function ctEqual(/** @type {Uint8Array|string} */ a, /** @type {Uint8Array|string} */ b) {
  const x = typeof a === "string" ? enc.encode(a) : a;
  const y = typeof b === "string" ? enc.encode(b) : b;
  let d = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) d |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return d === 0;
}

/**
 * joinSecret = base64url( uid[6 bytes] || HMAC(MP_SECRET, "join|code|uid")[16 bytes] ) : 30 chars.
 * The Worker can verify it statelessly (no Durable Object wake for a wrong guess) and it binds the
 * secret to one room incarnation (uid), so a recycled code cannot be joined with an old secret.
 */
export async function makeJoinSecret(secret, code, uid) {
  const u = unhex(uid);
  const m = await mac16(secret, `join|${code}|${uid}`);
  const out = new Uint8Array(22);
  out.set(u, 0);
  out.set(m, 6);
  return b64u(out);
}
/** @returns {Promise<string|null>} the uid when valid */
export async function checkJoinSecret(secret, code, joinSecret) {
  if (typeof joinSecret !== "string" || joinSecret.length !== 30 || !/^[A-Za-z0-9_-]+$/.test(joinSecret)) return null;
  const raw = unb64u(joinSecret);
  if (raw.length !== 22) return null;
  const uid = hex(raw.slice(0, 6));
  const m = await mac16(secret, `join|${code}|${uid}`);
  return ctEqual(m, raw.slice(6)) ? uid : null;
}
export function unhex(h) {
  const o = new Uint8Array(h.length / 2);
  for (let i = 0; i < o.length; i++) o[i] = parseInt(h.slice(i * 2, i * 2 + 2), 16);
  return o;
}

/** Seat token (also the resume token): b64url(json{r,s,u,e}) "." b64url(mac16). Stateless. */
export async function mintToken(secret, p) {
  const body = b64u(enc.encode(JSON.stringify(p)));
  const m = await mac16(secret, `tok|${body}`);
  return `${body}.${b64u(m)}`;
}
/** @returns {Promise<{r:string,s:string,u:string,e:number}|null>} */
export async function verifyToken(secret, token, nowMs = Date.now()) {
  if (typeof token !== "string" || token.length > 300) return null;
  const [body, sig] = token.split(".");
  if (!body || !sig) return null;
  try {
    const m = await mac16(secret, `tok|${body}`);
    if (!ctEqual(m, unb64u(sig))) return null;
    const p = JSON.parse(dec.decode(unb64u(body)));
    if (!p || typeof p.r !== "string" || (p.s !== "host" && p.s !== "guest") || typeof p.u !== "string") return null;
    if (typeof p.e !== "number" || p.e < nowMs) return null;
    return p;
  } catch {
    return null;
  }
}

// ---------- CORS ----------
export function originAllowed(/** @type {string|null} */ origin, c) {
  if (!origin) return true; // native clients and curl send no Origin
  if (origin === "null" || origin === "file://") return true; // WebView loading file://
  if (/^(capacitor|ionic):\/\/localhost$/.test(origin)) return true;
  if (/^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin)) return true;
  return String(c.ALLOWED_ORIGINS)
    .split(",")
    .map((x) => x.trim())
    .filter(Boolean)
    .includes(origin);
}
export function corsHeaders(origin) {
  return {
    "Access-Control-Allow-Origin": origin || "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "content-type, authorization",
    "Access-Control-Max-Age": "600",
    Vary: "Origin",
  };
}

export function json(obj, status = 200, extra = {}) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { "content-type": "application/json", "cache-control": "no-store", ...extra },
  });
}

// ---------- histogram / percentiles ----------
export const HIST_BOUNDS = [5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000];
export function newHist() {
  return new Array(HIST_BOUNDS.length + 1).fill(0);
}
export function histAdd(/** @type {number[]} */ h, ms) {
  let i = 0;
  while (i < HIST_BOUNDS.length && ms > HIST_BOUNDS[i]) i++;
  h[i]++;
}
/** Upper bound (ms) of the bucket containing the q-quantile; Infinity for the overflow bucket. */
export function histQuantile(h, q) {
  const total = h.reduce((a, b) => a + b, 0);
  if (!total) return null;
  let acc = 0;
  for (let i = 0; i < h.length; i++) {
    acc += h[i];
    if (acc >= q * total) return i < HIST_BOUNDS.length ? HIST_BOUNDS[i] : Infinity;
  }
  return Infinity;
}

// ---------- usage estimate (the formula is documented in docs/mp/CF_FREE_TIER_MODEL.md) ----------
/**
 * estReq = ACCOUNT_REQ_BASELINE + sum(room-reported DO requests) + FIXED_REQS_PER_ROOM * roomsCreated
 *   room-reported requests = ws connects + incoming messages / 20 + alarm invocations
 * estGBs = sum(playing wall seconds, pessimistically assuming never hibernating) * DO_MEMORY_GB
 */
export function guardState(c, day) {
  const estReq = c.ACCOUNT_REQ_BASELINE + day.reqs + c.FIXED_REQS_PER_ROOM * day.created;
  const estGbs = day.gbs;
  const limReq = c.FREE_DO_REQ_DAY * c.GUARD_FRACTION;
  const limGbs = c.FREE_GBS_DAY * c.GUARD_FRACTION;
  return { estReq, estGbs, limReq, limGbs, reqFrac: estReq / c.FREE_DO_REQ_DAY, gbsFrac: estGbs / c.FREE_GBS_DAY, blocked: estReq >= limReq || estGbs >= limGbs };
}
