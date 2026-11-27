import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer, startMatch, openLobby, START_SNAP, bytes, sleep, Client } from "./helpers.mjs";

let srv;
before(async () => { srv = await startServer({ UNJOINED_TTL_MS: 3000, GRACE_MS: 2500, STALL_MS: 1500, STALL_FORFEIT_MS: 3500, SNAPSHOT_TIMEOUT_MS: 2000, SYNC_TIMEOUT_MS: 5000, HARD_TTL_MS: 600000 }); });
after(async () => { await srv?.stop(); });

test("unjoined room expires", async () => {
  const c = await srv.post("/v1/mp/create", {});
  await sleep(4500);
  const j = await srv.post("/v1/mp/join", { room: c.body.room, secret: c.body.joinSecret });
  assert.ok(j.status === 410 || j.status === 404, "join after expiry: " + j.status);
  const info = (await srv.admin(`/v1/mp/admin/stats?room=${c.body.room}`)).body.room;
  assert.equal(info.result.reason, "expired");
  assert.equal(info.d1, null, "never-played rooms write nothing to D1");
});

test("disconnect: pause, then forfeit after the grace window (one D1 row)", async () => {
  const m = await startMatch(srv);
  for (let n = 2; n < 5; n++) { m.h.sendTurn(n); m.g.sendTurn(n); }
  await m.g.waitTurn(4);
  m.h.hard();
  const p = await m.g.waitMsg("peer", 3000, (x) => x.online === false);
  assert.ok(p.forfeitAt > Date.now());
  const e = await m.g.waitMsg("ended", 8000);
  assert.equal(e.winner, "guest"); assert.equal(e.reason, "forfeit_disconnect");
  const info = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
  assert.equal(info.stats.d1Rows, 1);
});

test("reconnect inside the grace window cancels the forfeit", async () => {
  const m = await startMatch(srv);
  m.h.hard();
  await m.g.waitMsg("peer", 3000, (x) => x.online === false);
  await sleep(1000);
  const h2 = await new Client(srv, m.room, m.hostToken, "host").connect(-1);
  await h2.waitMsg("welcome");
  // keep playing past the original forfeit deadline (progress also keeps the stall timer quiet)
  for (let n = 2; n < 9; n++) { h2.sendTurn(n); m.g.sendTurn(n); await sleep(400); }
  await m.g.waitTurn(8);
  assert.equal(m.g.msgs.some((x) => x.t === "ended"), false);
  h2.close(); m.g.close();
});

test("stall: connected seat that stops submitting is flagged then forfeits", async () => {
  const m = await startMatch(srv);
  m.g.sendTurn(2); // host never submits
  const s = await m.g.waitMsg("stall", 4000);
  assert.equal(s.seat, "host");
  const e = await m.g.waitMsg("ended", 8000);
  assert.equal(e.reason, "forfeit_stall"); assert.equal(e.winner, "guest");
});

test("one hash mismatch can heal; a second mismatch at a later turn ends the match with no winner (no snapshot recovery)", async () => {
  const m = await startMatch(srv);
  const H = (b) => new Uint8Array(8).fill(b);
  m.h.sendTurn(2, undefined, { hashTurn: 1, hash: H(1) }); m.g.sendTurn(2, undefined, { hashTurn: 1, hash: H(2) });
  await m.h.waitMsg("desync");
  await sleep(80);
  assert.equal(m.h.msgs.some((x) => x.t === "ended"), false, "a single mismatch does not end the match");
  assert.equal(m.h.msgs.some((x) => x.t === "snapshot_req" && x.reason === "desync"), false);
  m.h.sendTurn(3, undefined, { hashTurn: 2, hash: H(3) }); m.g.sendTurn(3, undefined, { hashTurn: 2, hash: H(4) });
  const e = await m.g.waitMsg("ended", 6000);
  assert.equal(e.reason, "desync"); assert.equal(e.winner, null);
});

test("stall with nobody submitting ends without a winner (no innocent forfeit)", async () => {
  const m = await startMatch(srv);
  const e = await m.g.waitMsg("ended", 8000);
  assert.equal(e.reason, "stall_both"); assert.equal(e.winner, null);
});

test("a recorded mismatch turns the stall forfeit into a no-winner abort (nobody 'forfeited')", async () => {
  const m = await startMatch(srv);
  const H = (b) => new Uint8Array(8).fill(b);
  m.h.sendTurn(2, undefined, { hashTurn: 1, hash: H(1) }); m.g.sendTurn(2, undefined, { hashTurn: 1, hash: H(2) });
  await m.h.waitMsg("desync");
  // the host stops submitting: the relay would normally forfeit the turn to the guest
  const e = await m.g.waitMsg("ended", 9000);
  assert.equal(e.winner, null, "a seat that may have caused the stop cannot win by forfeit");
  assert.equal(e.reason, "desync");
});

test("sync: host drops before sending the snapshot -> abandoned after the grace window, no D1 row", async () => {
  const m = await openLobby(srv);
  m.h.sendJson({ t: "ready" }); m.g.sendJson({ t: "ready" });
  await m.h.waitMsg("snapshot_req");
  m.h.hard();
  const p = await m.g.waitMsg("peer", 3000, (x) => x.online === false);
  assert.ok(p.forfeitAt > Date.now());
  const e = await m.g.waitMsg("ended", 6000);
  assert.equal(e.reason, "sync_abandoned"); assert.equal(e.winner, null);
  const info = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
  assert.equal(info.d1, null);
});

test("sync: host reconnects inside the grace window and is asked for the snapshot again", async () => {
  const m = await openLobby(srv);
  m.h.sendJson({ t: "ready" }); m.g.sendJson({ t: "ready" });
  await m.h.waitMsg("snapshot_req");
  m.h.hard();
  await m.g.waitMsg("peer", 3000, (x) => x.online === false);
  const h2 = await new Client(srv, m.room, m.hostToken, "host").connect(-1);
  await h2.waitMsg("snapshot_req", 3000, (x) => x.reason === "start");
  h2.sendSnapshot(0, START_SNAP);
  await m.g.waitFor(() => m.g.snapshots[0], 3000, "snapshot");
  m.g.sendJson({ t: "snapshot_ack", turn: 0 });
  await m.g.waitMsg("start");
  h2.close(); m.g.close();
});

test("sync: guest never acks -> sync_timeout, no winner", async () => {
  const m = await openLobby(srv);
  m.h.sendJson({ t: "ready" }); m.g.sendJson({ t: "ready" });
  await m.h.waitMsg("snapshot_req");
  m.h.sendSnapshot(0, START_SNAP);
  const e = await m.h.waitMsg("ended", 9000);
  assert.equal(e.reason, "sync_timeout"); assert.equal(e.winner, null);
});
