import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer, startMatch, openLobby, START_SNAP, bytes, eq, sleep, Client, SECRET } from "./helpers.mjs";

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

test("hash match is silent; one mismatch may heal; a second at a later turn ends the room for BOTH seats with no winner", async () => {
  const m = await startMatch(srv);
  const H = (b) => new Uint8Array(8).fill(b);
  m.h.sendTurn(2, undefined, { hashTurn: 1, hash: H(7) }); m.g.sendTurn(2, undefined, { hashTurn: 1, hash: H(7) });
  await playTurns(m, 3, 6);
  assert.equal(m.h.msgs.some((x) => x.t === "desync"), false);
  m.g.sendSnapshot(6, bytes(1, 2, 3)); // no resync is pending: refused (the recovery path is not used any more)
  await m.g.waitMsg("error", 3000, (x) => x.code === "unexpected_snapshot");
  m.h.sendTurn(6, undefined, { hashTurn: 5, hash: H(1) }); m.g.sendTurn(6, undefined, { hashTurn: 5, hash: H(2) });
  const d = await m.g.waitMsg("desync"); await m.h.waitMsg("desync");
  assert.equal(d.turn, 5);
  assert.equal(m.h.msgs.some((x) => x.t === "snapshot_pending" && x.reason === "desync"), false, "no resync is started");
  assert.equal(m.h.msgs.some((x) => x.t === "stall"), false, "a mismatch does not start a forfeit clock");
  // a resend around a reconnect often carries one stale hash: a single mismatch must not end the match
  await sleep(80);
  assert.equal(m.h.msgs.some((x) => x.t === "ended"), false, "the first mismatch is not fatal");
  // the sims are really apart only if a LATER turn also disagrees: then the room ends, for both, with no winner
  await playTurns(m, 6, 7);
  m.h.sendTurn(7, undefined, { hashTurn: 6, hash: H(3) }); m.g.sendTurn(7, undefined, { hashTurn: 6, hash: H(4) });
  const eh = await m.h.waitMsg("ended", 5000), eg = await m.g.waitMsg("ended", 5000);
  assert.deepEqual(eh, eg, "both seats get the same end record");
  assert.equal(eh.reason, "desync"); assert.equal(eh.winner, null);
  assert.equal(eg.reason, "desync"); assert.equal(eg.winner, null);
  assert.equal(m.h.msgs.some((x) => x.t === "stall"), false, "no seat is ever forfeited");
  assert.equal(m.g.msgs.some((x) => x.t === "stall"), false, "no seat is ever forfeited");
  assert.equal(m.h.msgs.some((x) => x.t === "snapshot_req" && x.reason === "desync"), false, "no desync snapshot is requested");
  const room = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
  assert.equal(room.status, "ended"); assert.equal(room.result.winner, null); assert.equal(room.result.reason, "desync");
  assert.equal(room.stats.desyncs, 2); assert.equal(room.stats.snapshots, 0);
  m.h.close(); m.g.close();
});

test("match end: accepted once, ONE D1 row (<= 3 rows written), counters exposed", async () => {
  const m = await startMatch(srv);
  await playTurns(m, 2, 20);
  const END = { t: "end", turn: 19, hash: "00112233aabbccdd" };
  m.h.sendJson({ ...END, winner: "host" });
  await m.g.waitMsg("end_pending", 3000, (x) => x.by === "host"); // the peer is told to send its own report
  m.g.sendJson({ ...END, winner: "host" });
  const e1 = await m.g.waitMsg("ended");
  assert.equal(e1.winner, "host"); assert.equal(e1.reason, "reported"); assert.equal(e1.disputed, undefined);
  m.g.sendJson({ ...END, winner: "guest" }); // a late contradicting report changes nothing (match already ended)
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
  const lb = await g.waitMsg("lobby", 4000, (x) => x.ready.host && x.ready.guest);
  assert.equal(lb.info.host.civ, "france"); // the host's ready (and its info) survived the eviction
  await g.waitMsg("sync", 4000);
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

test("repeated bad hashes: one broadcast per differing turn, then the room is over and stays over", async () => {
  const m = await startMatch(srv);
  const H = (b) => new Uint8Array(8).fill(b);
  for (let n = 2; n <= 6; n++) {
    m.h.applied = m.g.applied = n - 1;
    const bad = n === 6;
    m.h.sendTurn(n, undefined, bad ? { hashTurn: n - 1, hash: H(1) } : {});
    m.g.sendTurn(n, undefined, bad ? { hashTurn: n - 1, hash: H(2) } : {});
    await sleep(30);
  }
  await m.h.waitMsg("desync", 5000);
  assert.equal(m.h.msgs.some((x) => x.t === "snapshot_req" && x.reason === "desync"), false, "no resync is started");
  assert.equal(m.h.msgs.some((x) => x.t === "snapshot_pending" && x.reason === "desync"), false, "no resync is started");
  assert.equal(m.h.msgs.some((x) => x.t === "stall"), false, "a mismatch does not start a forfeit clock");
  await sleep(80);
  assert.equal(m.h.msgs.some((x) => x.t === "ended"), false, "the first mismatch alone is not fatal");
  for (let n = 7; n <= 8; n++) {
    m.h.applied = m.g.applied = n - 1;
    m.h.sendTurn(n, undefined, { hashTurn: n - 1, hash: H(1) });
    m.g.sendTurn(n, undefined, { hashTurn: n - 1, hash: H(2) });
    await sleep(30);
  }
  const e = await m.h.waitMsg("ended", 5000), eg = await m.g.waitMsg("ended", 5000);
  assert.deepEqual(e, eg, "both seats get the same end record");
  assert.equal(e.reason, "desync"); assert.equal(e.winner, null);
  assert.equal(m.h.msgs.some((x) => x.t === "stall"), false, "no seat is ever forfeited");
  assert.equal(m.g.msgs.some((x) => x.t === "stall"), false, "no seat is ever forfeited");
  const room = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
  assert.equal(room.status, "ended"); assert.equal(room.result.winner, null); assert.equal(room.result.reason, "desync");
  // a client that keeps sending cannot restart anything: the room is finished
  m.h.sendTurn(9, undefined, { hashTurn: 8, hash: H(3) }); m.g.sendTurn(9, undefined, { hashTurn: 8, hash: H(4) });
  await sleep(300);
  assert.equal(m.h.msgs.filter((x) => x.t === "desync").length, 2, "one broadcast per differing turn");
  const st = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room.stats;
  assert.equal(st.desyncs, 2);
  m.h.close(); m.g.close();
});

test("STEP 0 sync: start snapshot host -> relay -> guest, start only after the guest's snapshot_ack", async () => {
  const m = await openLobby(srv);
  m.h.sendJson({ t: "ready", info: { civ: "france", fp: "abc" } });
  m.g.sendJson({ t: "ready", info: { civ: "scotland", fp: "abc" } });
  await m.h.waitMsg("sync"); await m.g.waitMsg("sync");
  const rq = await m.h.waitMsg("snapshot_req");
  assert.equal(rq.reason, "start"); assert.equal(rq.turn, 0); assert.equal(rq.to, "guest");
  await m.g.waitMsg("snapshot_pending", 3000, (x) => x.reason === "start");
  // no turns accepted during sync
  m.h.sendTurn(2, undefined);
  await m.h.waitMsg("error", 3000, (x) => x.code === "not_playing");
  m.h.sendSnapshot(0, START_SNAP);
  m.h.sendSnapshot(0, START_SNAP); // idempotent resend: forwarded once
  await m.g.waitFor(() => m.g.snapshots[0], 4000, "start snapshot");
  await sleep(300);
  assert.equal(m.g.snapshots.length, 1);
  assert.equal(m.g.snapshots[0].turn, 0);
  assert.ok(eq(m.g.snapshots[0].data, START_SNAP));
  assert.equal(m.g.msgs.some((x) => x.t === "start"), false, "no start before the guest acks");
  m.g.sendJson({ t: "snapshot_ack", turn: 0 });
  m.g.sendJson({ t: "snapshot_ack", turn: 0 }); // duplicate ack: still one start
  const st = await m.g.waitMsg("start"); await m.h.waitMsg("start");
  assert.equal(st.firstTurn, 2); assert.equal(st.delay, 2); assert.equal(st.turnMs, 100);
  await sleep(200);
  assert.equal(m.g.msgs.filter((x) => x.t === "start").length, 1);
  m.h.sendTurn(2, undefined); m.g.sendTurn(2, undefined);
  await m.g.waitTurn(2);
  const info = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room.stats;
  assert.equal(info.startSnapshots, 1); assert.equal(info.dupSnapshots, 1);
  m.h.close(); m.g.close();
});

test("start snapshot: cap enforced (64 KiB), wrong turn / wrong seat refused", async () => {
  const m = await openLobby(srv);
  m.h.sendJson({ t: "ready" }); m.g.sendJson({ t: "ready" });
  await m.h.waitMsg("snapshot_req");
  m.g.sendSnapshot(0, bytes(1, 2, 3)); // the guest is not the snapshot authority
  await m.g.waitMsg("error", 3000, (x) => x.code === "unexpected_snapshot");
  m.h.sendSnapshot(5, bytes(1, 2, 3));
  await m.h.waitMsg("error", 3000, (x) => x.code === "bad_snapshot_turn");
  m.h.sendSnapshot(0, new Uint8Array(70000)); // over 64 KiB
  assert.equal((await m.h.waitClosed()).code, 1009);
  m.g.close();
});

test("sync: guest drops after receiving the snapshot, reconnects, gets it again and the match starts", async () => {
  const m = await openLobby(srv);
  m.h.sendJson({ t: "ready", info: 1 }); m.g.sendJson({ t: "ready", info: 2 });
  await m.h.waitMsg("snapshot_req");
  m.h.sendSnapshot(0, START_SNAP);
  await m.g.waitFor(() => m.g.snapshots[0], 4000, "start snapshot");
  m.g.hard();
  await m.h.waitMsg("peer", 3000, (x) => x.online === false);
  const g2 = await new Client(srv, m.room, m.guestToken, "guest").connect(-1);
  await g2.waitFor(() => g2.snapshots[0], 4000, "snapshot replayed to the reconnected guest");
  assert.ok(eq(g2.snapshots[0].data, START_SNAP));
  g2.sendJson({ t: "snapshot_ack", turn: 0 });
  await g2.waitMsg("start"); await m.h.waitMsg("start");
  m.h.close(); g2.close();
});

test("sync survives eviction that loses unflushed memory (snapshot stored in the checkpoint)", async () => {
  const m = await openLobby(srv);
  m.h.sendJson({ t: "ready" }); m.g.sendJson({ t: "ready" });
  await m.h.waitMsg("snapshot_req");
  m.h.sendSnapshot(0, START_SNAP);
  await m.g.waitFor(() => m.g.snapshots[0], 4000, "start snapshot");
  await sleep(1800);
  await srv.admin(`/v1/mp/admin/evict?room=${m.room}&lose=1`, "POST");
  m.g.sendJson({ t: "snapshot_ack", turn: 0 });
  await m.g.waitMsg("start", 4000);
  m.h.close(); m.g.close();
});
