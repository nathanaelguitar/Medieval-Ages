// @ts-check
// Room Durable Object: one per active match. A dumb, game-agnostic LOCKSTEP RELAY.
//
// Turn model (message-driven barrier, NO per-turn alarm and NO setTimeout/setInterval):
//   each seat sends one TURN frame per turn (empty payload = no commands). When both seats have
//   submitted turn n the relay appends {n, host payload, guest payload} to its log and broadcasts a
//   TURNS frame. Alarms are used only for deadlines (expiry, disconnect grace, stall, snapshot
//   timeout) and for an 8 s checkpoint tick while a match is being played, because hibernation
//   discards memory after 10 s idle and pending timers would block hibernation.
//
// Why no per-turn alarm: Cloudflare bills each alarm invocation as a request and each setAlarm() as a
// row written (developers.cloudflare.com/durable-objects/platform/pricing/), whereas incoming
// WebSocket messages are billed 20:1 and outgoing messages are free.
import { DurableObject } from "cloudflare:workers";
import { cfg, histAdd, histQuantile, newHist, hex, ctEqual } from "./lib.js";
import { F_TURN, F_SNAPSHOT, decodeTurn, decodeSnapshot, encodeTurns, encodeSnapshot, NO_HASH, NO_RTT } from "./frames.js";

const SEATS = ["host", "guest"];
const other = (/** @type {string} */ s) => (s === "host" ? "guest" : "host");

function newStats() {
  return {
    connects: 0, msgIn: 0, msgOut: 0, bytesIn: 0, bytesOut: 0, alarms: 0, turns: 0, cmdPackets: 0,
    dupTurns: 0, dupCmds: 0, errors: 0, desyncs: 0, snapshots: 0, snapBytes: 0, checkpoints: 0,
    d1Rows: 0, waitHist: newHist(), rttHist: newHist(), strikes: 0,
  };
}

export class Room extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.c = cfg(env);
    /** @type {any} */ this.s = null;
    /** @type {number|null} */ this.alarmAt = null;
    /** @type {Uint8Array|null} */ this.cpData = null;
    this.dirty = false;
    /** @type {Map<number, number>} */ this.firstAt = new Map();
    // Keepalive that never wakes the object or bills duration (incoming ones are still counted 20:1).
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong"));
    ctx.blockConcurrencyWhile(() => this.load());
  }

  async load() {
    this.s = (await this.ctx.storage.get("s")) || null;
    this.cpData = (await this.ctx.storage.get("cpd")) ?? null; // latest checkpoint snapshot bytes (separate key: written only when it changes)
    this.alarmAt = (await this.ctx.storage.getAlarm()) ?? null;
    this.dirty = false;
    this.firstAt.clear();
  }

  // ---------------------------------------------------------------- RPC (called by the Worker)
  /** @param {{uid:string, code:string, pin:string, hostPlayId?:string|null}} a */
  async init(a) {
    if (this.s) return { ok: false, error: "exists" };
    const t = Date.now();
    this.s = {
      v: 1, uid: a.uid, code: a.code, pin: a.pin, pinFails: 0, status: "open", createdAt: t,
      expireAt: t + this.c.UNJOINED_TTL_MS, hardExpiresAt: t + this.c.HARD_TTL_MS,
      play: { host: a.hostPlayId || null, guest: null }, guestJoined: false,
      ready: { host: null, guest: null }, seed: 0, delay: this.c.INPUT_DELAY, cur: 0, logBase: 0, log: [], logBytes: 0, cp: null, cpReq: null, cpFailAt: 0, capAt: null, capWarned: false, endRep: { host: null, guest: null }, endAt: null,
      sub: { host: { next: 0, pend: {} }, guest: { next: 0, pend: {} } },
      lastSeq: { host: 0, guest: 0 }, ack: { host: -1, guest: -1 }, hashes: { host: {}, guest: {} },
      drop: { host: null, guest: null }, snap: null, sync: null, hashFloor: 0, stallNotified: false, bad: null,
      startedAt: null, endedAt: null, lastProgressAt: 0, result: null, d1: null,
      rep: { at: t, reqs: 0, gbs: 0 }, st: newStats(),
    };
    await this.checkpoint();
    await this.arm();
    return { ok: true, expiresAt: this.s.expireAt, hardExpiresAt: this.s.hardExpiresAt };
  }

  /** @param {{uid:string, guestPlayId?:string|null}} a */
  async join(a) {
    const s = this.s;
    if (!s || s.uid !== a.uid) return { ok: false, error: "not_found" };
    if (s.status === "ended") return { ok: false, error: "ended" };
    if (s.guestJoined) return { ok: false, error: "room_full" };
    if (Date.now() >= s.expireAt) return { ok: false, error: "expired" };
    s.guestJoined = true;
    s.play.guest = a.guestPlayId || null;
    s.status = "lobby";
    await this.checkpoint();
    this.broadcastJson({ t: "peer", seat: "guest", joined: true, online: false });
    return { ok: true, uid: s.uid, hardExpiresAt: s.hardExpiresAt };
  }

  /**
   * Join with the short code's PIN. The counter lives in this room's persisted state, so a hibernated
   * or evicted Room keeps its lock. The 10th wrong guess returns bad_pin with attemptsLeft 0; the next
   * call returns room_locked. The long invite secret is unaffected by this lock.
   * @param {{pin:string|null, guestPlayId?:string|null}} a
   */
  async joinWithPin(a) {
    const s = this.s;
    if (!s) return { ok: false, error: "not_found" };
    if (s.status === "ended") return { ok: false, error: "ended" };
    if (s.guestJoined) return { ok: false, error: "room_full" };
    if (Date.now() >= s.expireAt) return { ok: false, error: "expired" };
    if ((s.pinFails || 0) >= this.c.PIN_MAX_ATTEMPTS) return { ok: false, error: "room_locked" };
    if (typeof s.pin !== "string" || typeof a.pin !== "string" || !ctEqual(s.pin, a.pin)) {
      s.pinFails = (s.pinFails || 0) + 1;
      this.dirty = true;
      await this.checkpoint();
      return { ok: false, error: "bad_pin", attemptsLeft: Math.max(0, this.c.PIN_MAX_ATTEMPTS - s.pinFails) };
    }
    return this.join({ uid: s.uid, guestPlayId: a.guestPlayId ?? null });
  }

  async adminInfo() {
    const s = this.s;
    if (!s) return null;
    const st = s.st;
    return {
      code: s.code, uid: s.uid, status: s.status, cur: s.cur, logLen: s.log.length, logBytes: s.logBytes, cp: s.cp, cpBytes: this.cpData ? this.cpData.length : 0, capAt: s.capAt, desyncs: st.desyncs,
      result: s.result, d1: s.d1, stats: {
        ...st, waitHist: undefined, rttHist: undefined,
        turnWaitMsP50: histQuantile(st.waitHist, 0.5), turnWaitMsP95: histQuantile(st.waitHist, 0.95),
        rttMsP50: histQuantile(st.rttHist, 0.5), rttMsP95: histQuantile(st.rttHist, 0.95),
        waitHist: st.waitHist, rttHist: st.rttHist,
      },
    };
  }

  /** TEST HOOK (env TEST_HOOKS=1): simulate hibernation eviction. lose=true skips the checkpoint. */
  async evict(lose) {
    if (this.c.TEST_HOOKS !== "1") return { ok: false };
    if (!lose) await this.checkpoint();
    await this.load();
    return { ok: true };
  }

  // ---------------------------------------------------------------- WebSocket entry
  async fetch(/** @type {Request} */ request) {
    const s = this.s;
    const seat = request.headers.get("x-mp-seat");
    const uid = request.headers.get("x-mp-uid");
    const jerr = (st, error) => new Response(JSON.stringify({ error }), { status: st, headers: { "content-type": "application/json" } });
    if (!s || s.uid !== uid || (seat !== "host" && seat !== "guest")) return jerr(404, "not_found");
    if (s.status === "ended") return jerr(410, "ended");
    if (seat === "guest" && !s.guestJoined) return jerr(403, "not_joined");
    if (request.headers.get("upgrade") !== "websocket") return jerr(426, "upgrade_required");
    const url = new URL(request.url);
    const ackQ = parseInt(url.searchParams.get("ack") ?? "-1", 10);
    const ack = Number.isInteger(ackQ) && ackQ >= -2 ? ackQ : -1; // -2 = "I lost my state: send the checkpoint"

    const pair = new WebSocketPair();
    const [client, server] = [pair[0], pair[1]];
    for (const old of this.sockets(seat)) {
      try { old.close(4001, "replaced"); } catch {}
    }
    this.ctx.acceptWebSocket(server, [seat]);
    server.serializeAttachment({ seat });
    await this.onConnect(server, seat, ack);
    return new Response(null, { status: 101, webSocket: client });
  }

  sockets(/** @type {string} */ seat) {
    return this.ctx.getWebSockets(seat).filter((w) => w.readyState === 1);
  }

  // ---------------------------------------------------------------- send helpers
  sendRaw(ws, data) {
    try {
      ws.send(data);
      this.s.st.msgOut++;
      this.s.st.bytesOut += typeof data === "string" ? data.length : data.byteLength;
    } catch {}
  }
  sendJson(seat, obj) {
    const str = JSON.stringify(obj);
    for (const w of this.sockets(seat)) this.sendRaw(w, str);
  }
  broadcastJson(obj) {
    for (const seat of SEATS) this.sendJson(seat, obj);
  }
  err(seat, code, extra = {}) {
    this.s.st.errors++;
    this.sendJson(seat, { t: "error", code, ...extra });
  }

  // ---------------------------------------------------------------- connect / disconnect
  async onConnect(ws, seat, ack) {
    const s = this.s;
    const st = s.st;
    st.connects++;
    s.drop[seat] = null;
    const peerOnline = this.sockets(other(seat)).length > 0;
    this.sendRaw(ws, JSON.stringify({
      t: "welcome", v: 1, room: s.code, seat, status: s.status, now: Date.now(),
      turnMs: this.c.TURN_MS, delay: s.delay, maxBatch: this.c.MAX_BATCH,
      limits: { maxMsgBytes: this.c.MAX_MSG_BYTES, maxSnapshotBytes: this.c.MAX_SNAPSHOT_BYTES, maxAhead: this.c.MAX_AHEAD },
      peer: { joined: s.guestJoined || seat === "guest", online: peerOnline },
      ready: { host: !!s.ready.host, guest: !!s.ready.guest },
      cur: s.cur, expect: s.status === "playing" ? s.sub[seat].next : null, seed: s.seed || null,
      info: s.status === "lobby" || s.status === "sync" || s.status === "playing" ? { host: s.ready.host?.info ?? null, guest: s.ready.guest?.info ?? null } : null,
    }));
    this.sendJson(other(seat), { t: "peer", seat, joined: true, online: true });
    if (s.status === "sync") this.syncResume(seat);
    if (s.status === "playing") {
      if (ack >= s.cur) {
        await this.finish(null, "relay_state_lost");
        return;
      }
      const from = Math.max(ack + 1, s.delay);
      if (ack === -2 || from < s.logBase) {
        // the seat is behind the bounded log (or says it lost its state with ack=-2): checkpoint snapshot + the log above it
        if (this.cpData && s.cp) {
          for (const w of this.sockets(seat)) this.sendRaw(w, encodeSnapshot(s.cp.turn, this.cpData));
          this.replay(seat, Math.max(s.cp.turn, s.delay));
        } else this.startSnapshot(other(seat), seat, "log_gap", true);
      } else this.replay(seat, from);
    }
    this.dirty = true;
    await this.arm();
  }

  replay(seat, from) {
    const s = this.s;
    const recs = s.log.filter((r) => r.n >= from);
    for (let i = 0; i < recs.length; i += this.c.MAX_BATCH) {
      const frame = encodeTurns(recs.slice(i, i + this.c.MAX_BATCH));
      for (const w of this.sockets(seat)) this.sendRaw(w, frame);
    }
  }

  async webSocketClose(ws, code, reason, wasClean) {
    /* the hibernation API leaves the closing handshake to us: without this the client sits in CLOSING forever and never fires onclose
       (measured 2026-11-23 under `wrangler dev`: readyState 2 for 5+ s with no close event, so a dropped socket went unnoticed and the
       guest stopped sending while the match kept running) */
    try { if (ws.readyState !== 3) ws.close(code === 1005 || code === 1006 ? 1000 : code, reason); } catch (_) { }
    await this.onDrop(ws);
  }
  async webSocketError(ws, error) {
    await this.onDrop(ws);
  }
  async onDrop(ws) {
    const s = this.s;
    if (!s || s.status === "ended") return;
    const att = ws.deserializeAttachment();
    const seat = att?.seat;
    if (!seat) return;
    if (this.sockets(seat).some((w) => w !== ws)) return; // replaced by a newer socket
    const t = Date.now();
    s.drop[seat] = t;
    if (seat === "host") s.cpReq = null;
    if (s.status === "lobby") {
      s.ready[seat] = null;
      this.sendJson(other(seat), { t: "peer", seat, joined: true, online: false });
      this.sendJson(other(seat), { t: "lobby", ready: { host: !!s.ready.host, guest: !!s.ready.guest } });
    } else if (s.status === "playing" || s.status === "sync") {
      this.sendJson(other(seat), { t: "peer", seat, joined: true, online: false, forfeitAt: t + this.c.GRACE_MS });
    }
    await this.checkpoint(); // we may hibernate now: persist before the other seat goes quiet
    await this.arm();
  }

  // ---------------------------------------------------------------- incoming messages
  async webSocketMessage(ws, msg) {
    try {
      await this.handleMessage(ws, msg);
    } finally {
      if (this.s) await this.arm(); // every path: a dirty object must always have a checkpoint alarm pending
    }
  }

  async handleMessage(ws, msg) {
    const s = this.s;
    if (!s || s.status === "ended") return;
    const seat = ws.deserializeAttachment()?.seat;
    if (!seat) return;
    const st = s.st;
    const size = typeof msg === "string" ? msg.length : msg.byteLength;
    st.msgIn++;
    st.bytesIn += size;
    this.dirty = true;

    if (typeof msg !== "string") {
      const b = new Uint8Array(msg);
      if (b[0] === F_SNAPSHOT) {
        const cap = s.status === "sync" ? this.c.MAX_START_SNAPSHOT_BYTES : this.c.MAX_SNAPSHOT_BYTES;
        if (size > cap) return this.tooBig(ws);
        await this.onSnapshot(seat, b);
        return;
      }
      if (size > this.c.MAX_MSG_BYTES) return this.tooBig(ws);
      if (b[0] === F_TURN) {
        this.onTurn(seat, b);
        return;
      }
      return this.strike(ws, seat, "bad_frame");
    }
    if (size > this.c.MAX_MSG_BYTES) return this.tooBig(ws);
    let m;
    try { m = JSON.parse(msg); } catch { return this.strike(ws, seat, "bad_json"); }
    if (!m || typeof m !== "object") return this.strike(ws, seat, "bad_json");
    switch (m.t) {
      case "ready": return this.onReady(seat, m);
      case "snapshot_ack": return this.onSnapshotAck(seat, m);
      case "end": return this.onEnd(seat, m);
      default: return this.strike(ws, seat, "unknown_type");
    }
  }

  tooBig(ws) {
    this.s.st.errors++;
    try { ws.close(1009, "message too big"); } catch {}
  }
  strike(ws, seat, code) {
    const st = this.s.st;
    st.strikes++;
    this.err(seat, code);
    if (st.strikes > 8) try { ws.close(1008, "too many protocol errors"); } catch {}
  }

  async onReady(seat, m) {
    const s = this.s;
    if (s.status !== "lobby") return this.err(seat, "not_lobby");
    s.ready[seat] = m.on === false ? null : { info: m.info ?? null };
    this.broadcastJson({ t: "lobby", ready: { host: !!s.ready.host, guest: !!s.ready.guest }, info: { host: s.ready.host?.info ?? null, guest: s.ready.guest?.info ?? null } });
    if (s.ready.host && s.ready.guest && this.sockets("host").length && this.sockets("guest").length) {
      // STEP 0: both worlds must be identical, so the host sends a start snapshot before any turn.
      const t = Date.now();
      s.status = "sync";
      s.sync = { at: t, deadline: t + this.c.SYNC_TIMEOUT_MS, snap: null, forwarded: false };
      this.broadcastJson({ t: "sync", deadline: s.sync.deadline });
      this.sendJson("host", { t: "snapshot_req", reason: "start", turn: 0, to: "guest" });
      this.sendJson("guest", { t: "snapshot_pending", reason: "start" });
      await this.checkpoint();
    }
    await this.arm();
  }

  /** A seat (re)connected during the sync phase: re-send whatever it is waiting for. */
  syncResume(seat) {
    const sy = this.s.sync;
    if (!sy) return;
    if (seat === "host" && !sy.snap) this.sendJson("host", { t: "snapshot_req", reason: "start", turn: 0, to: "guest" });
    if (seat === "guest") {
      this.sendJson("guest", { t: "snapshot_pending", reason: "start" });
      if (sy.snap) for (const w of this.sockets("guest")) this.sendRaw(w, encodeSnapshot(0, sy.snap));
    }
  }

  onStartSnapshot(seat, f) {
    const s = this.s;
    const sy = s.sync;
    if (seat !== "host") return this.err(seat, "unexpected_snapshot");
    if (f.turn !== 0) return this.err(seat, "bad_snapshot_turn", { expect: 0 });
    if (sy.snap) {
      s.st.dupSnapshots = (s.st.dupSnapshots || 0) + 1; // idempotent resend: accepted once
      return;
    }
    sy.snap = f.data;
    s.st.startSnapshots = (s.st.startSnapshots || 0) + 1;
    s.st.snapBytes += f.data.length;
    const frame = encodeSnapshot(0, f.data);
    for (const w of this.sockets("guest")) this.sendRaw(w, frame);
    this.dirty = true;
  }

  async onSnapshotAck(seat, m) {
    const s = this.s;
    if (s.status === "playing") return; // duplicate ack after start: idempotent
    if (s.status !== "sync") return this.err(seat, "not_sync");
    if (seat !== "guest") return; // the host applies its own snapshot; only the guest gates the start
    if (m.turn !== 0) return this.err(seat, "bad_snapshot_turn", { expect: 0 });
    if (!s.sync.snap) return this.err(seat, "unexpected_snapshot_ack");
    await this.beginPlay();
  }

  async beginPlay() {
    const s = this.s;
    const t = Date.now();
    s.status = "playing";
    s.pinFails = 0; // the match starts: the PIN path is closed (room is full) and its counter resets
    s.sync0 = s.sync.snap;
    s.sync = null;
    s.startedAt = t;
    s.lastProgressAt = t;
    s.seed = crypto.getRandomValues(new Uint32Array(1))[0] >>> 0;
    s.cur = s.delay;
    s.sub.host.next = s.delay;
    s.sub.guest.next = s.delay;
    s.logBase = s.delay;
    s.rep.at = t;
    s.cp = { turn: 0, at: t }; // the start snapshot is checkpoint 0: the log only ever holds turns above the newest checkpoint
    this.cpData = s.sync0;
    s.capAt = t + this.c.MATCH_CAP_MS;
    await this.ctx.storage.put("cpd", this.cpData);
    this.broadcastJson({
      t: "start", capAt: s.capAt, seed: s.seed, delay: s.delay, firstTurn: s.delay, turnMs: this.c.TURN_MS, startedAt: t,
      info: { host: s.ready.host.info, guest: s.ready.guest.info },
    });
    delete s.sync0;
    await this.checkpoint();
  }

  onTurn(seat, b) {
    const s = this.s;
    if (s.status !== "playing") return this.err(seat, "not_playing");
    const f = decodeTurn(b);
    if (!f) return this.err(seat, "bad_turn");
    const st = s.st;
    if (f.ack1 > 0) s.ack[seat] = Math.max(s.ack[seat], Math.min(f.ack1 - 1, s.cur - 1));
    if (f.rtt !== NO_RTT) histAdd(st.rttHist, f.rtt);
    if (f.hashTurn !== NO_HASH && f.hash) this.onHash(seat, f.hashTurn, hex(f.hash));
    const sub = s.sub[seat];
    if (f.n < sub.next) {
      st.dupTurns++; // resend after reconnect: already have it, exactly-once
      return;
    }
    if (f.n > sub.next) return this.err(seat, "gap", { expect: sub.next });
    if (sub.next - s.cur >= this.c.MAX_AHEAD) return this.err(seat, "too_far_ahead", { expect: sub.next, cur: s.cur });
    let payload = f.payload;
    if (payload.length) {
      st.cmdPackets++;
      if (f.cmdSeq !== 0 && f.cmdSeq <= s.lastSeq[seat]) {
        st.dupCmds++; // same command ids already relayed in an earlier turn: drop the commands, keep the turn
        payload = new Uint8Array(0);
      } else if (f.cmdSeq !== 0) s.lastSeq[seat] = f.cmdSeq;
    }
    sub.pend[f.n] = payload;
    sub.next = f.n + 1;
    if (!this.firstAt.has(f.n)) this.firstAt.set(f.n, Date.now());
    this.tryFinalize();
  }

  tryFinalize() {
    const s = this.s;
    const batch = [];
    while (s.sub.host.pend[s.cur] !== undefined && s.sub.guest.pend[s.cur] !== undefined) {
      const n = s.cur;
      batch.push({ n, h: s.sub.host.pend[n], g: s.sub.guest.pend[n] });
      delete s.sub.host.pend[n];
      delete s.sub.guest.pend[n];
      const fa = this.firstAt.get(n);
      if (fa !== undefined) {
        histAdd(s.st.waitHist, Date.now() - fa);
        this.firstAt.delete(n);
      }
      s.cur++;
      s.st.turns++;
    }
    if (!batch.length) return;
    s.log.push(...batch);
    for (const r of batch) s.logBytes += 12 + r.h.length + r.g.length;
    s.lastProgressAt = Date.now();
    s.stallNotified = false;
    this.trimLog();
    this.maybeCheckpointReq();
    for (let i = 0; i < batch.length; i += this.c.MAX_BATCH) {
      const frame = encodeTurns(batch.slice(i, i + this.c.MAX_BATCH));
      for (const seat of SEATS) for (const w of this.sockets(seat)) this.sendRaw(w, frame);
    }
  }

  /**
   * The log is a ring above the last checkpoint snapshot (the start snapshot is checkpoint 0): it holds only
   * turns >= cp.turn, so its size is bounded by SNAP_EVERY_TURNS / SNAP_EVERY_MS / LOG_MAX_BYTES, never by match length.
   * A seat that is behind the log gets the checkpoint snapshot instead of the history.
   */
  trimLog() {
    const s = this.s;
    if (s.snap) return; // a resync snapshot is pending: keep the log so the host's turn S stays replayable
    const base = Math.max(s.cp ? s.cp.turn : 0, s.delay);
    let i = 0;
    while (i < s.log.length && (s.log[i].n < base || s.log.length - i > this.c.LOG_MAX_TURNS || s.logBytes > this.c.LOG_MAX_BYTES)) {
      s.logBytes -= 12 + s.log[i].h.length + s.log[i].g.length; // hard caps drop the oldest even above the checkpoint
      i++;
    }
    if (i) s.log.splice(0, i);
    s.logBase = s.log.length ? s.log[0].n : s.cur;
  }

  /** Ask the host for a checkpoint snapshot at a turn a little in the future (it must be a turn boundary). */
  maybeCheckpointReq() {
    const s = this.s;
    const c = this.c;
    if (s.status !== "playing" || s.snap || s.cpReq || !this.sockets("host").length) return;
    const t = Date.now();
    if (t - s.cpFailAt < c.CP_RETRY_MS) return;
    const due = s.cur - (s.cp ? s.cp.turn : 0) >= c.SNAP_EVERY_TURNS || t - (s.cp ? s.cp.at : s.startedAt) >= c.SNAP_EVERY_MS || s.logBytes >= c.LOG_MAX_BYTES / 2;
    if (!due) return;
    const turn = s.cur + c.CP_LEAD_TURNS;
    s.cpReq = { turn, deadline: t + c.SNAPSHOT_TIMEOUT_MS + c.CP_LEAD_TURNS * c.TURN_MS };
    this.sendJson("host", { t: "snapshot_req", reason: "checkpoint", turn, to: "relay" });
    this.dirty = true;
  }

  onHash(seat, n, hash) {
    const s = this.s;
    if (n < s.hashFloor) return; // before the last snapshot: stale
    const o = s.hashes[other(seat)][n];
    if (o === undefined) {
      s.hashes[seat][n] = hash;
      const keys = Object.keys(s.hashes[seat]);
      if (keys.length > 64) for (const k of keys.slice(0, keys.length - 64)) delete s.hashes[seat][k];
      return;
    }
    delete s.hashes[other(seat)][n];
    if (o === hash) { if (s.bad && n > s.bad.turn) { s.bad = null; this.dirty = true; } return; } // agreed again: a stale hash healed
    const st = s.st;
    if (s.bad && n <= s.bad.turn) return; // the same divergence, already counted
    st.desyncs++;
    this.broadcastJson({ t: "desync", turn: n, host: seat === "host" ? hash : o, guest: seat === "guest" ? hash : o });
    /* ONE mismatch is not proof: a hash sent around a reconnect resend is often stale and the next one agrees
       again (measured: a single differing turn at the drop boundary, then 45 turns in agreement). A second
       mismatch at a LATER turn means the sims are really apart. Do not resync (the shipped recovery replays
       the log to the recipient only and the resume clears the slot table, so both seats freeze and the stall
       forfeit hands one seat a win neither simulation produced). End the room for BOTH seats with no winner. */
    if (!s.bad) {
      s.bad = { turn: n, at: Date.now() };
      this.dirty = true;
      return;
    }
    this.finishLater(null, "desync");
  }

  /** Ask `from` for a snapshot to forward to `to`. */
  startSnapshot(from, to, reason, atConnect, turn) {
    const s = this.s;
    if (s.snap) return;
    if (!this.sockets(from).length) {
      this.finishLater(null, reason === "log_gap" ? "log_gap" : "desync");
      return;
    }
    s.cpReq = null;
    s.snap = { from, to, reason, deadline: Date.now() + this.c.SNAPSHOT_TIMEOUT_MS };
    this.sendJson(from, { t: "snapshot_req", reason, turn: turn ?? null, to });
    this.sendJson(to, { t: "snapshot_pending", reason });
    this.dirty = true;
  }

  async onSnapshot(seat, b) {
    const s = this.s;
    const f = decodeSnapshot(b);
    if (f && s.status === "sync") return this.onStartSnapshot(seat, f);
    if (f && s.cpReq && seat === "host" && f.turn === s.cpReq.turn) {
      if (f.turn > s.cur) return this.err(seat, "bad_snapshot_turn", { cur: s.cur }); // sent before the barrier reached it
      s.cp = { turn: f.turn, at: Date.now() };
      this.cpData = f.data;
      s.cpReq = null;
      s.st.cpSnaps = (s.st.cpSnaps || 0) + 1;
      s.st.snapBytes += f.data.length;
      await this.ctx.storage.put("cpd", f.data);
      this.trimLog();
      this.dirty = true;
      return;
    }
    if (!f || !s.snap || s.snap.from !== seat) return this.err(seat, "unexpected_snapshot");
    if (f.turn < s.logBase || f.turn > s.cur) return this.err(seat, "bad_snapshot_turn", { logBase: s.logBase, cur: s.cur });
    const to = s.snap.to;
    s.snap = null;
    s.hashFloor = f.turn;
    s.hashes = { host: {}, guest: {} };
    s.bad = null; // the state was re-based from a snapshot: earlier mismatch evidence no longer describes these sims
    s.st.snapshots++;
    s.st.snapBytes += f.data.length;
    const frame = encodeSnapshot(f.turn, f.data);
    for (const w of this.sockets(to)) this.sendRaw(w, frame);
    s.ack[to] = Math.max(s.ack[to], f.turn - 1);
    this.replay(to, f.turn);
  }

  /**
   * Result reporting needs BOTH seats to agree (winner, last turn, 8-byte state hash after that turn).
   * Disagreement = 'disputed' (winner null, no result effect). If the other seat never reports, the
   * single report counts after END_WAIT_MS, flagged `unconfirmed`.
   */
  async onEnd(seat, m) {
    const s = this.s;
    if (s.status !== "playing") return this.err(seat, "not_playing");
    if (m.winner !== "host" && m.winner !== "guest" && m.winner !== "draw") return this.err(seat, "bad_winner");
    if (!Number.isInteger(m.turn) || m.turn < 0 || typeof m.hash !== "string" || !/^[0-9a-f]{16}$/i.test(m.hash)) return this.err(seat, "bad_end");
    if (s.endRep[seat]) return; // idempotent: the first report of a seat stands
    s.endRep[seat] = { winner: m.winner, turn: m.turn, hash: m.hash.toLowerCase() };
    if (!s.endAt) s.endAt = Date.now() + this.c.END_WAIT_MS;
    const o = s.endRep[other(seat)];
    if (!o) {
      this.sendJson(other(seat), { t: "end_pending", by: seat }); // the peer should send its own report now
      this.dirty = true;
      return;
    }
    const a = s.endRep[seat];
    const claims = { host: s.endRep.host, guest: s.endRep.guest };
    if (a.winner === o.winner && a.turn === o.turn && a.hash === o.hash) await this.finish(a.winner, "reported", { claims });
    else await this.finish(null, "disputed", { disputed: true, claims });
  }

  // ---------------------------------------------------------------- end of match
  /** schedule finish() from sync code paths without losing the rejection */
  finishLater(winner, reason) {
    this.ctx.waitUntil(this.finish(winner, reason));
  }

  async finish(winner, reason, extra = {}) {
    const s = this.s;
    if (!s || s.status === "ended") return;
    const t = Date.now();
    const played = s.startedAt !== null;
    if (!played) s.pinFails = 0; // an unplayed room can never accept a PIN join again; reset per spec
    s.status = "ended";
    s.endedAt = t;
    s.result = {
      winner, reason, turns: s.cur, durationS: played ? Math.round((t - s.startedAt) / 1000) : 0,
      desyncs: s.st.desyncs, ...extra,
    };
    this.broadcastJson({ t: "ended", ...s.result });
    for (const seat of SEATS) for (const w of this.sockets(seat)) try { w.close(1000, "ended"); } catch {}
    s.snap = null;
    s.sync = null;
    if (played) {
      s.d1 = { done: false, tries: 0, retryAt: t };
      await this.writeD1();
    }
    await this.reportUsage(true);
    await this.checkpoint();
    await this.arm();
  }

  async writeD1() {
    const s = this.s;
    const d = s.d1;
    if (!d || d.done) return;
    const DB = this.env.DB;
    if (!DB) {
      d.done = true;
      d.skipped = true;
      return;
    }
    d.tries++;
    try {
      const r = s.result;
      const stmts = [
        DB.prepare(
          "INSERT OR IGNORE INTO matches (room_uid,room_code,created_at,started_at,ended_at,winner,reason,duration_s,turns,desyncs,host_play,guest_play) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        ).bind(s.uid, s.code, s.createdAt, s.startedAt, s.endedAt, r.winner, r.reason, r.durationS, r.turns, r.desyncs, s.play.host, s.play.guest),
      ];
      if (this.c.D1_PLAYERS === "1") {
        const up = "INSERT INTO players (play_id,first_seen,matches,wins) VALUES (?,?,1,?) ON CONFLICT(play_id) DO UPDATE SET matches=matches+1, wins=wins+excluded.wins";
        for (const seat of SEATS) if (s.play[seat]) stmts.push(DB.prepare(up).bind(s.play[seat], s.endedAt, r.winner === seat ? 1 : 0));
      }
      const res = await DB.batch(stmts);
      s.st.d1Rows = res.reduce((a, x) => a + (x.meta?.rows_written ?? 0), 0);
      d.done = true;
    } catch (e) {
      d.error = String(e && e.message || e).slice(0, 200);
      d.retryAt = Date.now() + 30000 * d.tries;
      if (d.tries >= 5) {
        d.done = true;
        d.failed = true;
      }
    }
  }

  async reportUsage(final = false) {
    const s = this.s;
    const t = Date.now();
    if (!final && t - s.rep.at < this.c.REPORT_MS) return;
    const st = s.st;
    const reqs = st.connects + st.msgIn / 20 + st.alarms;
    const playMs = s.startedAt ? (s.endedAt ?? t) - s.startedAt : 0;
    const gbs = (playMs / 1000) * this.c.DO_MEMORY_GB; // pessimistic: awake for the whole match
    const delta = { reqs: reqs - s.rep.reqs, gbs: gbs - s.rep.gbs };
    s.rep = { at: t, reqs, gbs };
    try {
      const reg = this.env.REGISTRY.get(this.env.REGISTRY.idFromName("global"));
      await reg.report({
        ...delta, code: s.code, final,
        ...(final ? { msgIn: st.msgIn, msgOut: st.msgOut, bytesIn: st.bytesIn, bytesOut: st.bytesOut, turns: st.turns, desyncs: st.desyncs, d1Rows: st.d1Rows, forfeit: /forfeit|abandoned/.test(s.result?.reason || "") } : {}),
      });
    } catch {}
  }

  // ---------------------------------------------------------------- persistence + alarms
  async checkpoint() {
    if (!this.s) return;
    this.s.st.checkpoints++;
    await this.ctx.storage.put("s", this.s);
    this.dirty = false;
  }

  /** The earliest time anything needs attention, or null. */
  nextDeadline() {
    const s = this.s;
    if (!s) return null;
    const c = this.c;
    const ds = [];
    if (s.status === "ended") {
      if (s.d1 && !s.d1.done) ds.push(s.d1.retryAt);
      ds.push(s.endedAt + c.ENDED_RETENTION_MS);
    } else if (s.status === "open" || s.status === "lobby") {
      ds.push(s.expireAt);
      if (this.dirty) ds.push(Date.now() + c.CHECKPOINT_MS);
    } else if (s.status === "sync") {
      ds.push(s.hardExpiresAt, s.sync.deadline);
      for (const seat of SEATS) if (s.drop[seat]) ds.push(s.drop[seat] + c.GRACE_MS);
      if (this.dirty) ds.push(Date.now() + c.CHECKPOINT_MS);
    } else {
      ds.push(s.hardExpiresAt);
      if (s.capAt) ds.push(s.capAt);
      if (s.capAt && !s.capWarned) ds.push(s.capAt - c.CAP_WARN_MS);
      if (s.endAt) ds.push(s.endAt);
      if (s.cpReq) ds.push(s.cpReq.deadline);
      for (const seat of SEATS) if (s.drop[seat]) ds.push(s.drop[seat] + c.GRACE_MS);
      if (s.snap) ds.push(s.snap.deadline);
      // checkpoint whenever dirty, even with a seat offline: hibernation (10 s idle) discards memory
      if (this.dirty) ds.push(Date.now() + c.CHECKPOINT_MS);
      const both = this.sockets("host").length && this.sockets("guest").length;
      if (both) ds.push(s.lastProgressAt + (s.stallNotified ? c.STALL_FORFEIT_MS : c.STALL_MS));
    }
    return ds.length ? Math.min(...ds) : null;
  }

  /** Only moves the alarm earlier (or sets it when none): the handler recomputes, so late is free. */
  async arm() {
    const t = this.nextDeadline();
    if (t === null) return;
    if (this.alarmAt === null || t < this.alarmAt) {
      this.alarmAt = Math.max(t, Date.now() + 1);
      await this.ctx.storage.setAlarm(this.alarmAt);
    }
  }

  async alarm() {
    this.alarmAt = null;
    const s = this.s;
    if (!s) return;
    const c = this.c;
    const t = Date.now();
    s.st.alarms++;
    if (s.status === "ended") {
      if (s.d1 && !s.d1.done && t >= s.d1.retryAt) await this.writeD1();
      if (t >= s.endedAt + c.ENDED_RETENTION_MS && (!s.d1 || s.d1.done)) {
        await this.ctx.storage.deleteAll();
        this.s = null;
        return;
      }
    } else if (s.status === "open" || s.status === "lobby") {
      if (t >= s.expireAt) await this.finish(null, "expired");
    } else if (s.status === "sync") {
      if (t >= s.hardExpiresAt) await this.finish(null, "hard_expiry");
      else if (t >= s.sync.deadline) await this.finish(null, "sync_timeout");
      else if (SEATS.some((x) => s.drop[x] && t >= s.drop[x] + c.GRACE_MS)) await this.finish(null, "sync_abandoned");
    } else {
      if (s.cpReq && t >= s.cpReq.deadline) {
        s.cpReq = null; // the host did not deliver: not fatal, retry later
        s.cpFailAt = t;
        this.dirty = true;
      }
      if (t >= s.hardExpiresAt) await this.finish(null, "hard_expiry");
      else if (s.capAt && t >= s.capAt) await this.finish(null, "time_cap", { timeCap: true });
      else if (s.endAt && t >= s.endAt) {
        /* exactly one report (two would have been resolved). It is ONE seat's word, so it cannot name a winner:
           the other sim never agreed, and awarding it is how a seat that disagreed with the state still gets a
           Victory card. End with no winner and keep both claims for review. */
        const claims = { host: s.endRep.host, guest: s.endRep.guest };
        await this.finish(null, "reported_unconfirmed", { unconfirmed: true, claims });
      } else {
        if (s.capAt && !s.capWarned && t >= s.capAt - c.CAP_WARN_MS) {
          s.capWarned = true;
          this.broadcastJson({ t: "time_cap_warning", endsAt: s.capAt, inMs: Math.max(0, s.capAt - t) });
          this.dirty = true;
        }
        if (s.endAt) {
          // a result report is pending: no disconnect/stall forfeits compete with it
          if (this.dirty) await this.checkpoint();
          await this.arm();
          return;
        }
        const gone = SEATS.filter((x) => s.drop[x] && t >= s.drop[x] + c.GRACE_MS);
        if (gone.length === 2) await this.finish(null, "abandoned");
        else if (gone.length === 1) await this.finish(other(gone[0]), "forfeit_disconnect");
        else if (s.snap && t >= s.snap.deadline) await this.finish(null, "snapshot_timeout");
        else if (this.sockets("host").length && this.sockets("guest").length) {
          const idle = t - s.lastProgressAt;
          const missing = SEATS.filter((x) => s.sub[x].pend[s.cur] === undefined);
          if (idle >= c.STALL_FORFEIT_MS && s.stallNotified) {
            /* a mismatch is on record: the stop may be its doing, so nobody forfeited and nobody gets a win */
            if (s.bad) await this.finish(null, "desync");
            // nobody submitted the current turn: cannot blame either seat, end without a winner
            else if (missing.length === 2) await this.finish(null, "stall_both");
            else await this.finish(other(missing[0]), "forfeit_stall");
          } else if (idle >= c.STALL_MS && !s.stallNotified) {
            s.stallNotified = true;
            this.broadcastJson({ t: "stall", seat: missing.length === 1 ? missing[0] : "both", forfeitAt: s.lastProgressAt + c.STALL_FORFEIT_MS });
            this.dirty = true;
          }
        }
      }
    }
    if (this.s && this.s.status !== "ended") {
      await this.reportUsage();
      if (this.dirty) await this.checkpoint();
    }
    if (this.s) await this.arm();
  }
}
