import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer, startMatch, bytes, eq, sleep, Client, SECRET } from "./helpers.mjs";

let srv;
before(async () => { srv = await startServer({ GRACE_MS: 60000, STALL_MS: 60000, STALL_FORFEIT_MS: 120000, CHECKPOINT_MS: 1000, MAX_MSG_BYTES: 2048, SNAPSHOT_TIMEOUT_MS: 20000, ALLOWED_ORIGINS: "https://medieval-ages.pages.dev" }); });
after(async () => { await srv?.stop(); });

async function playTurns(m, from, to, mk = (n) => bytes(n)) {
  for (let n = from; n < to; n++) {
    m.h.sendTurn(n, n % 2 ? mk(n) : undefined, { cmdSeq: n % 2 ? n : 0 });
    m.g.sendTurn(n, bytes(9, n), { cmdSeq: n });
  }
  await m.h.waitTurn(to - 1); await m.g.waitTurn(to - 1);
}

test("create/join/ws/start: two clients exchange turns in order", async () => {
  const m = await startMatch(srv);
  assert.equal(m.start.delay, 2);
  assert.equal(m.start.seed, m.startGuest.seed);
  assert.equal(m.start.info.host.civ, "france");
  await playTurns(m, 2, 8);
  assert.deepEqual(m.h.turns.map((x) => x.n), [2, 3, 4, 5, 6, 7]);
  assert.deepEqual(m.g.turns.map((x) => x.n), [2, 3, 4, 5, 6, 7]);
  const t = m.h.turns[5];
  assert.ok(eq(t.g, bytes(9, 7)) && eq(t.h, bytes(7)));
  assert.equal(m.h.turns[0].h.length, 0);
  m.h.close(); m.g.close();
});

test("authorisation failures and CORS", async () => {
  const c = await srv.post("/v1/mp/create", {});
  assert.equal(c.status, 200);
  assert.match(c.body.room, /^[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}$/);
  assert.equal(c.body.joinSecret.length, 30);
  assert.equal((await srv.post("/v1/mp/join", { room: "bad" })).status, 400);
  assert.equal((await srv.post("/v1/mp/join", { room: c.body.room })).status, 403);
  assert.equal((await srv.post("/v1/mp/join", { room: c.body.room, secret: "x".repeat(30) })).status, 403);
  const other = await srv.post("/v1/mp/create", {});
  assert.equal((await srv.post("/v1/mp/join", { room: c.body.room, secret: other.body.joinSecret })).status, 403, "secret bound to its room");
  const j = await srv.post("/v1/mp/join", { invite: c.body.invite });
  assert.equal(j.status, 200);
  assert.equal((await srv.post("/v1/mp/join", { room: c.body.room, secret: c.body.joinSecret })).status, 409, "second join: room full");
  // ws: bad token, token of another room, tampered token
  await assert.rejects(new Client(srv, c.body.room, "garbage", "host").connect(), (e) => e.status === 401);
  await assert.rejects(new Client(srv, c.body.room, other.body.hostToken, "host").connect(), (e) => e.status === 401);
  const tampered = c.body.hostToken.slice(0, -2) + (c.body.hostToken.endsWith("AA") ? "BB" : "AA");
  await assert.rejects(new Client(srv, c.body.room, tampered, "host").connect(), (e) => e.status === 401);
  // a guest token cannot be used as host: the seat is inside the signed token
  const h = await new Client(srv, c.body.room, c.body.hostToken, "host").connect();
  assert.equal((await h.waitMsg("welcome")).seat, "host");
  h.close();
  // CORS
  const pre = await fetch(srv.base + "/v1/mp/create", { method: "OPTIONS", headers: { origin: "null" } });
  assert.equal(pre.status, 204);
  assert.equal(pre.headers.get("access-control-allow-origin"), "null");
  for (const origin of ["file://", "capacitor://localhost", "http://localhost:5173", "https://medieval-ages.pages.dev"]) {
    const r = await fetch(srv.base + "/v1/mp/create", { method: "POST", headers: { origin, "content-type": "application/json" }, body: "{}" });
    assert.equal(r.status, 200, origin);
  }
  const bad = await fetch(srv.base + "/v1/mp/create", { method: "POST", headers: { origin: "https://evil.example", "content-type": "application/json" }, body: "{}" });
  assert.equal(bad.status, 403);
  assert.equal((await srv.admin("/v1/mp/admin/stats")).status, 200);
  assert.equal((await fetch(srv.base + "/v1/mp/admin/stats")).status, 403);
  assert.equal((await fetch(srv.base + "/v1/mp/admin/stats", { headers: { authorization: "Bearer nope" } })).status, 403);
});

test("dedupe: resent turns and resent command ids are applied once; gaps rejected", async () => {
  const m = await startMatch(srv);
  m.h.sendTurn(2, bytes(1), { cmdSeq: 1 });
  m.h.sendTurn(2, bytes(1), { cmdSeq: 1 }); // network resend
  m.g.sendTurn(2, bytes(2), { cmdSeq: 1 });
  await m.h.waitTurn(2);
  m.h.sendTurn(3, bytes(1), { cmdSeq: 1 }); // same command id resent inside a later turn: commands dropped, turn kept
  m.g.sendTurn(3, bytes(3), { cmdSeq: 2 });
  const t3 = await m.h.waitTurn(3);
  assert.equal(m.h.turns.filter((x) => x.n === 2).length, 1);
  assert.equal(t3.h.length, 0, "duplicate cmd id dropped");
  assert.ok(eq(t3.g, bytes(3)));
  m.h.sendTurn(9, bytes(5), { cmdSeq: 9 }); // gap
  const e = await m.h.waitMsg("error", 3000, (x) => x.code === "gap");
  assert.equal(e.expect, 4);
  const info = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
  assert.equal(info.stats.dupTurns, 1);
  assert.equal(info.stats.dupCmds, 1);
  m.h.close(); m.g.close();
});

test("message size cap closes the socket (1009); snapshot cap is separate", async () => {
  const m = await startMatch(srv);
  m.h.sendTurn(2, new Uint8Array(3000));
  const cl = await m.h.waitClosed();
  assert.equal(cl.code, 1009);
  m.g.close();
});

test("reconnect with resume: missed turns replayed exactly once, pause then resume", async () => {
  const m = await startMatch(srv);
  await playTurns(m, 2, 6); // relay finalised 2..5
  m.h.applied = 3; // pretend the host only applied up to 3 before the connection died
  m.h.hard();
  await m.g.waitMsg("peer", 3000, (x) => x.online === false && x.seat === "host");
  // guest keeps submitting while the host is away: barrier holds, nothing is finalised
  m.g.sendTurn(6, bytes(9, 6), { cmdSeq: 6 }); m.g.sendTurn(7, bytes(9, 7), { cmdSeq: 7 });
  await sleep(300);
  assert.equal(m.g.turns.some((x) => x.n === 6), false);
  const h2 = new Client(srv, m.room, m.hostToken, "host");
  await h2.connect(3);
  const w = await h2.waitMsg("welcome");
  assert.equal(w.expect, 6);
  await h2.waitTurn(5);
  assert.deepEqual(h2.turns.map((x) => x.n), [4, 5], "replay starts after the acked turn");
  h2.applied = 5;
  h2.sendTurn(6, bytes(6), { cmdSeq: 6 }); h2.sendTurn(7, undefined);
  await h2.waitTurn(7); await m.g.waitTurn(7);
  assert.deepEqual(h2.turns.map((x) => x.n), [4, 5, 6, 7]);
  assert.deepEqual(m.g.turns.map((x) => x.n), [2, 3, 4, 5, 6, 7]);
  await m.g.waitMsg("peer", 3000, (x) => x.online === true && x.seat === "host");
  h2.close(); m.g.close();
});

test("hash match is silent; hash mismatch -> desync broadcast, host snapshot forwarded, guest replay", async () => {
  const m = await startMatch(srv);
  const H = (b) => new Uint8Array(8).fill(b);
  m.h.sendTurn(2, undefined, { hashTurn: 1, hash: H(7) }); m.g.sendTurn(2, undefined, { hashTurn: 1, hash: H(7) });
  await playTurns(m, 3, 6);
  assert.equal(m.h.msgs.some((x) => x.t === "desync"), false);
  m.h.sendTurn(6, undefined, { hashTurn: 5, hash: H(1) }); m.g.sendTurn(6, undefined, { hashTurn: 5, hash: H(2) });
  const d = await m.g.waitMsg("desync"); await m.h.waitMsg("desync");
  assert.equal(d.turn, 5);
  const rq = await m.h.waitMsg("snapshot_req");
  assert.equal(rq.to, "guest");
  await m.g.waitMsg("snapshot_pending");
  await m.h.waitTurn(6);
  const snap = new Uint8Array(100000).map((_, i) => i % 251);
  m.h.sendSnapshot(6, snap);
  await m.g.waitFor(() => m.g.snapshots[0], 5000, "snapshot");
  assert.equal(m.g.snapshots[0].turn, 6);
  assert.ok(eq(m.g.snapshots[0].data, snap));
  const st = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room.stats;
  assert.equal(st.desyncs, 1); assert.equal(st.snapshots, 1);
  // after the resync the match keeps going
  m.h.sendTurn(7, undefined); m.g.sendTurn(7, undefined);
  await m.g.waitTurn(7);
  // unexpected snapshot (no request pending) is refused
  m.g.sendSnapshot(7, bytes(1, 2, 3));
  await m.g.waitMsg("error", 3000, (x) => x.code === "unexpected_snapshot");
  m.h.close(); m.g.close();
});

test("match end: accepted once, ONE D1 row (<= 3 rows written), counters exposed", async () => {
  const m = await startMatch(srv);
  await playTurns(m, 2, 20);
  m.h.sendJson({ t: "end", winner: "host" });
  const e1 = await m.g.waitMsg("ended");
  assert.equal(e1.winner, "host"); assert.equal(e1.reason, "reported"); assert.equal(e1.by, "host");
  m.g.sendJson({ t: "end", winner: "guest" }); // second report ignored (socket already closed by relay)
  await m.g.waitClosed();
  const info = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
  assert.equal(info.status, "ended");
  assert.equal(info.result.winner, "host");
  assert.equal(info.d1.done, true);
  assert.ok(info.stats.d1Rows >= 1 && info.stats.d1Rows <= 3, "d1 rows written " + info.stats.d1Rows);
  assert.equal(info.stats.d1Rows, 1);
  assert.ok(info.stats.msgIn > 30 && info.stats.msgOut > 30 && info.stats.turns === 18);
  assert.ok(info.stats.turnWaitMsP95 !== null);
  const reg = (await srv.admin("/v1/mp/admin/stats")).body.registry;
  assert.ok(reg.day.created >= 1 && reg.day.ended >= 1 && reg.day.d1Rows >= 1);
  // a new ws to an ended room is refused
  await assert.rejects(new Client(srv, m.room, m.hostToken, "host").connect(), (er) => er.status === 410);
});

test("hibernation/eviction: state survives a checkpointed reload; lost state is detected", async () => {
  const m = await startMatch(srv);
  await playTurns(m, 2, 10);
  assert.equal((await srv.admin(`/v1/mp/admin/evict?room=${m.room}`, "POST")).body.ok, true);
  await playTurns(m, 10, 14); // continues seamlessly after the reload
  assert.deepEqual(m.h.turns.map((x) => x.n), [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]);
  // reconnect replays from the restored log
  m.h.applied = 11; m.h.hard();
  await m.g.waitMsg("peer", 3000, (x) => x.online === false);
  const h2 = new Client(srv, m.room, m.hostToken, "host"); await h2.connect(11);
  await h2.waitTurn(13);
  assert.deepEqual(h2.turns.map((x) => x.n), [12, 13]);
  // lose state entirely (no checkpoint): the stale relay is behind the clients -> gap error / state_lost
  await playTurns({ h: h2, g: m.g }, 14, 17);
  await srv.admin(`/v1/mp/admin/evict?room=${m.room}&lose=1`, "POST");
  h2.applied = 16; h2.hard();
  const h3 = new Client(srv, m.room, m.hostToken, "host"); await h3.connect(16);
  const end = await h3.waitMsg("ended", 5000);
  assert.equal(end.reason, "relay_state_lost");
  m.g.close();
});

test("lobby survives eviction with unflushed state (checkpoint alarm while dirty in the lobby)", async () => {
  const r = await srv.makeRoom();
  const h = await new Client(srv, r.room, r.hostToken, "host").connect();
  const g = await new Client(srv, r.room, r.guestToken, "guest").connect();
  await h.waitMsg("welcome"); await g.waitMsg("welcome");
  h.sendJson({ t: "ready", info: { civ: "france" } });
  await g.waitMsg("lobby");
  await sleep(1800); // > CHECKPOINT_MS: the alarm must have persisted the ready flag
  await srv.admin(`/v1/mp/admin/evict?room=${r.room}&lose=1`, "POST");
  g.sendJson({ t: "ready", info: { civ: "scotland" } });
  const st = await g.waitMsg("start", 4000);
  assert.equal(st.info.host.civ, "france");
  h.close(); g.close();
});

test("pause survives eviction: turns submitted by the remaining seat are not lost", async () => {
  const m = await startMatch(srv);
  m.h.hard();
  await m.g.waitMsg("peer", 3000, (x) => x.online === false);
  for (let n = 2; n < 5; n++) m.g.sendTurn(n, bytes(9, n), { cmdSeq: n });
  await sleep(1800);
  await srv.admin(`/v1/mp/admin/evict?room=${m.room}&lose=1`, "POST");
  const h2 = await new Client(srv, m.room, m.hostToken, "host").connect(-1);
  const w = await h2.waitMsg("welcome");
  for (let n = w.expect; n < 5; n++) h2.sendTurn(n, bytes(1, n), { cmdSeq: n });
  await h2.waitTurn(4); await m.g.waitTurn(4);
  assert.ok(eq(m.g.turns.find((x) => x.n === 3).g, bytes(9, 3)), "guest's pending turns survived");
  assert.equal(m.g.msgs.some((x) => x.t === "ended"), false);
  h2.close(); m.g.close();
});

test("desync with acking clients and repeated bad hashes: ONE desync, snapshot still accepted after the log would have trimmed", async () => {
  const m = await startMatch(srv);
  const H = (b) => new Uint8Array(8).fill(b);
  for (let n = 2; n < 12; n++) {
    m.h.applied = m.g.applied = n - 1;
    const bad = n >= 6;
    m.h.sendTurn(n, undefined, bad ? { hashTurn: n - 1, hash: H(1) } : {});
    m.g.sendTurn(n, undefined, bad ? { hashTurn: n - 1, hash: H(2) } : {});
    await sleep(30);
  }
  await m.h.waitTurn(11); await m.g.waitTurn(11);
  await m.h.waitMsg("snapshot_req");
  const st = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room.stats;
  assert.equal(st.desyncs, 1, "later mismatches are the same divergence");
  m.h.sendSnapshot(6, bytes(1, 2, 3));
  await m.g.waitFor(() => m.g.snapshots[0], 4000, "snapshot");
  assert.equal(m.g.snapshots[0].turn, 6);
  assert.equal(m.g.msgs.some((x) => x.t === "ended"), false);
  m.h.close(); m.g.close();
});
