import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer, startMatch, bytes, sleep, Client } from "./helpers.mjs";

let srv;
before(async () => { srv = await startServer({ UNJOINED_TTL_MS: 3000, GRACE_MS: 2500, STALL_MS: 1500, STALL_FORFEIT_MS: 3500, SNAPSHOT_TIMEOUT_MS: 2000, HARD_TTL_MS: 600000 }); });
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

test("snapshot timeout aborts the match with no winner", async () => {
  const m = await startMatch(srv);
  const H = (b) => new Uint8Array(8).fill(b);
  m.h.sendTurn(2, undefined, { hashTurn: 1, hash: H(1) }); m.g.sendTurn(2, undefined, { hashTurn: 1, hash: H(2) });
  await m.h.waitMsg("snapshot_req");
  const e = await m.g.waitMsg("ended", 6000);
  assert.equal(e.reason, "snapshot_timeout"); assert.equal(e.winner, null);
});

test("stall with nobody submitting ends without a winner (no innocent forfeit)", async () => {
  const m = await startMatch(srv);
  const e = await m.g.waitMsg("ended", 8000);
  assert.equal(e.reason, "stall_both"); assert.equal(e.winner, null);
});
