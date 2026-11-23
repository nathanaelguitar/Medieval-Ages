// Test harness: spawns `wrangler dev --local` on 127.0.0.1 (never touches Cloudflare) and gives
// scripted fake clients. Wrangler runs in its own process group; we kill the GROUP (never by name).
import { spawn, spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import WebSocket from "ws";
import { encodeTurn, decodeTurns, decodeSnapshot, encodeSnapshot, F_TURNS, F_SNAPSHOT } from "../src/frames.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
export const ADMIN = "test-admin-secret-0123456789";
export const SECRET = "test-mp-secret-0123456789abcdef";
let portCounter = 18700 + Math.floor(Math.random() * 200);
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function startServer(vars = {}) {
  const port = portCounter++;
  const persist = mkdtempSync(join(tmpdir(), "mpw-"));
  const env = { ...process.env, WRANGLER_SEND_METRICS: "false", CLOUDFLARE_API_TOKEN: "", CLOUDFLARE_ACCOUNT_ID: "", NO_COLOR: "1" };
  const mig = spawnSync("npx", ["wrangler", "d1", "migrations", "apply", "DB", "--local", "--persist-to", persist], { cwd: ROOT, env, encoding: "utf8" });
  if (mig.status !== 0) throw new Error("migrate failed: " + mig.stdout + mig.stderr);
  const all = { MP_SECRET: SECRET, ADMIN_SECRET: ADMIN, TEST_HOOKS: "1", MP_DISABLED: "0", CREATE_PER_MIN_IP: 1000, JOIN_PER_MIN_IP: 1000, WS_PER_MIN_IP: 1000, MAX_ROOMS_PER_DAY: 1000, ROOMS_PER_IP_DAY: 1000, ...vars };
  const args = ["wrangler", "dev", "--local", "--ip", "127.0.0.1", "--port", String(port), "--persist-to", persist, "--inspector-port", String(port + 1000)];
  for (const [k, v] of Object.entries(all)) args.push("--var", `${k}:${v}`);
  const child = spawn("npx", args, { cwd: ROOT, env, detached: true, stdio: ["ignore", "pipe", "pipe"] });
  let log = "";
  const ready = new Promise((res, rej) => {
    const on = (d) => {
      log += d;
      if (/Ready on/.test(log)) res();
    };
    child.stdout.on("data", on);
    child.stderr.on("data", on);
    child.on("exit", (c) => rej(new Error("wrangler exited " + c + "\n" + log)));
    setTimeout(() => rej(new Error("wrangler start timeout\n" + log)), 90000);
  });
  await ready;
  const base = `http://127.0.0.1:${port}`;
  const srv = {
    base, persist, log: () => log,
    /** CPU seconds (user+system) used so far by the workerd process(es) of this server (Linux /proc). */
    /** resident memory (MB) of the workerd process(es) of this server (Linux /proc) */
    rssMB() {
      const g = spawnSync("pgrep", ["-g", String(child.pid)], { encoding: "utf8" });
      let kb = 0;
      for (const pid of g.stdout.split(/\s+/).filter(Boolean)) {
        try {
          const st = readFileSync(`/proc/${pid}/status`, "utf8");
          if (!/Name:\s+workerd/.test(st)) continue;
          kb += Number(/VmRSS:\s+(\d+)/.exec(st)[1]);
        } catch {}
      }
      return kb / 1024;
    },
    cpuSeconds() {
      const g = spawnSync("pgrep", ["-g", String(child.pid)], { encoding: "utf8" });
      let ticks = 0;
      for (const pid of g.stdout.split(/\s+/).filter(Boolean)) {
        try {
          const st = readFileSync(`/proc/${pid}/stat`, "utf8");
          const comm = st.slice(st.indexOf("(") + 1, st.lastIndexOf(")"));
          if (!/workerd/.test(comm)) continue;
          const f = st.slice(st.lastIndexOf(")") + 2).split(" ");
          ticks += Number(f[11]) + Number(f[12]); // utime, stime
        } catch {}
      }
      return ticks / 100;
    },
    async stop() {
      try { process.kill(-child.pid, "SIGTERM"); } catch {}
      await sleep(300);
      try { process.kill(-child.pid, "SIGKILL"); } catch {}
      rmSync(persist, { recursive: true, force: true });
    },
    async post(path, body, headers = {}) {
      const r = await fetch(base + path, { method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body ?? {}) });
      return { status: r.status, body: await r.json().catch(() => null) };
    },
    async get(path, headers = {}) {
      const r = await fetch(base + path, { headers });
      return { status: r.status, body: await r.json().catch(() => null) };
    },
    admin: (path, method = "GET", body) =>
      fetch(base + path, { method, headers: { authorization: "Bearer " + ADMIN, "content-type": "application/json" }, body: method === "POST" ? JSON.stringify(body ?? {}) : undefined }).then(async (r) => ({ status: r.status, body: await r.json().catch(() => null) })),
    /** create + join, returns {room, host token, guest token} */
    async makeRoom(createBody = {}) {
      const c = await srv.post("/v1/mp/create", createBody);
      if (c.status !== 200) throw new Error("create failed " + JSON.stringify(c));
      const j = await srv.post("/v1/mp/join", { room: c.body.room, secret: c.body.joinSecret });
      if (j.status !== 200) throw new Error("join failed " + JSON.stringify(j));
      return { room: c.body.room, hostToken: c.body.hostToken, guestToken: j.body.guestToken, create: c.body };
    },
  };
  return srv;
}

export class Client {
  constructor(srv, room, token, seat) {
    this.srv = srv; this.room = room; this.token = token; this.seat = seat;
    this.msgs = []; this.turns = []; // decoded turn records received, in order
    this.snapshots = []; this.waiters = []; this.closed = null; this.applied = -1; this.nextN = 0; this.seq = 0;
  }
  async connect(ack = -1) {
    const url = this.srv.base.replace("http", "ws") + `/v1/mp/ws?room=${this.room}&token=${encodeURIComponent(this.token)}&ack=${ack}`;
    this.ws = new WebSocket(url);
    this.ws.binaryType = "arraybuffer";
    this.ws.on("message", (data, isBinary) => {
      if (isBinary) {
        const b = new Uint8Array(data);
        if (b[0] === F_TURNS) { const r = decodeTurns(b); for (const x of r) this.turns.push(x); this.msgs.push({ t: "<turns>", recs: r }); }
        else if (b[0] === F_SNAPSHOT) { const s = decodeSnapshot(b); this.snapshots.push(s); this.msgs.push({ t: "<snapshot>", ...s }); }
      } else {
        const t = data.toString();
        if (t === "pong") this.msgs.push({ t: "<pong>" }); else this.msgs.push(JSON.parse(t));
      }
      this.poll();
    });
    this.closePromise = new Promise((res) => this.ws.on("close", (code, reason) => { this.closed = { code, reason: reason.toString() }; this.poll(); res(); }));
    await new Promise((res, rej) => { this.ws.on("open", res); this.ws.on("error", rej); this.ws.on("unexpected-response", (_q, r) => rej(Object.assign(new Error("http " + r.statusCode), { status: r.statusCode }))); });
    return this;
  }
  poll() { this.waiters = this.waiters.filter((w) => { const m = w.pred(); if (m) { w.res(m); return false; } return true; }); }
  /** wait for a JSON control message of type t (searches history unless fresh=true) */
  waitMsg(t, timeout = 5000, pred = () => true) {
    return this.waitFor(() => this.msgs.find((m) => m.t === t && pred(m)), timeout, `msg ${t}`);
  }
  waitFor(fn, timeout = 5000, what = "cond") {
    return new Promise((res, rej) => {
      const w = { pred: fn, res };
      const m = fn(); if (m) return res(m);
      this.waiters.push(w);
      setTimeout(() => { this.waiters = this.waiters.filter((x) => x !== w); rej(new Error(`timeout waiting ${what} (${this.seat}); msgs=${JSON.stringify(this.msgs.slice(-6)).slice(0, 600)}`)); }, timeout);
    });
  }
  waitTurn(n, timeout = 5000) { return this.waitFor(() => this.turns.find((x) => x.n === n), timeout, `turn ${n}`); }
  waitClosed(timeout = 5000) { return this.waitFor(() => this.closed, timeout, "close"); }
  sendJson(o) { this.ws.send(JSON.stringify(o)); }
  sendTurn(n, payload, extra = {}) { this.ws.send(encodeTurn({ n, ack: this.applied, payload, ...extra })); }
  sendSnapshot(turn, data) { this.ws.send(encodeSnapshot(turn, data)); }
  close() { try { this.ws.close(); } catch {} }
  hard() { try { this.ws.terminate(); } catch {} }
}

/** create room, connect both seats (lobby). */
export async function openLobby(srv) {
  const r = await srv.makeRoom();
  const h = await new Client(srv, r.room, r.hostToken, "host").connect();
  const g = await new Client(srv, r.room, r.guestToken, "guest").connect();
  await h.waitMsg("welcome"); await g.waitMsg("welcome");
  return { ...r, h, g };
}
export const START_SNAP = new Uint8Array(9600).map((_, i) => (i * 7) & 255); // ~ the 9.6 KB gzip start snapshot of the ARCH doc

/** ready both, STEP 0 start snapshot host -> relay -> guest, guest snapshot_ack, wait for start. */
export async function startMatch(srv, opts = {}) {
  const m = await openLobby(srv);
  m.h.sendJson({ t: "ready", info: { civ: "france" } });
  m.g.sendJson({ t: "ready", info: { civ: "scotland" } });
  await m.h.waitMsg("snapshot_req", 5000, (x) => x.reason === "start");
  m.h.sendSnapshot(0, START_SNAP);
  await m.g.waitFor(() => m.g.snapshots[0], 5000, "start snapshot");
  m.g.sendJson({ t: "snapshot_ack", turn: 0 });
  const sh = await m.h.waitMsg("start"); const sg = await m.g.waitMsg("start");
  m.h.nextN = m.g.nextN = sh.firstTurn;
  return { ...m, start: sh, startGuest: sg };
}

export const bytes = (...a) => new Uint8Array(a);
export const eq = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);
