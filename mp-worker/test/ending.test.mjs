import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer, startMatch, openLobby, bytes, sleep, Client } from "./helpers.mjs";

let srv;
before(async () => { srv = await startServer({ MATCH_CAP_MS: 6000, CAP_WARN_MS: 3500, END_WAIT_MS: 2500, GRACE_MS: 2500, STALL_MS: 60000, STALL_FORFEIT_MS: 120000, CHECKPOINT_MS: 1000, SNAP_EVERY_TURNS: 100000, SNAP_EVERY_MS: 99999999 }); });
after(async () => { await srv?.stop(); });
const END = { t: "end", turn: 5, hash: "0123456789abcdef" };
const room = async (m) => (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;

test("end reports must agree: matching reports -> reported", async () => {
  const m = await startMatch(srv);
  m.h.sendJson({ ...END, winner: "guest" });
  m.g.sendJson({ ...END, winner: "guest" });
  const e = await m.h.waitMsg("ended");
  assert.equal(e.winner, "guest"); assert.equal(e.reason, "reported"); assert.equal(e.unconfirmed, undefined);
  assert.equal((await room(m)).stats.d1Rows, 1);
});

test("a loser claiming the win is DISPUTED: no winner, flagged, one D1 row with winner NULL", async () => {
  const m = await startMatch(srv);
  m.h.sendJson({ ...END, winner: "host" });  // host actually lost and lies
  m.g.sendJson({ ...END, winner: "guest" });
  const e = await m.g.waitMsg("ended");
  assert.equal(e.reason, "disputed"); assert.equal(e.winner, null); assert.equal(e.disputed, true);
  assert.equal(e.claims.host.winner, "host"); assert.equal(e.claims.guest.winner, "guest");
  const r = await room(m);
  assert.equal(r.result.winner, null); assert.equal(r.stats.d1Rows, 1);
});

test("same winner but a different final state hash is also disputed", async () => {
  const m = await startMatch(srv);
  m.h.sendJson({ ...END, winner: "host" });
  m.g.sendJson({ ...END, winner: "host", hash: "ffffffffffffffff" });
  const e = await m.g.waitMsg("ended");
  assert.equal(e.reason, "disputed");
});

test("bad end reports are refused; a repeated report from the same seat is ignored", async () => {
  const m = await startMatch(srv);
  m.h.sendJson({ t: "end", winner: "host" }); // no turn/hash
  await m.h.waitMsg("error", 3000, (x) => x.code === "bad_end");
  m.h.sendJson({ ...END, winner: "host" });
  m.h.sendJson({ ...END, winner: "guest" }); // the seat cannot change its mind
  m.g.sendJson({ ...END, winner: "host" });
  const e = await m.g.waitMsg("ended");
  assert.equal(e.reason, "reported"); assert.equal(e.winner, "host");
});

test("only one seat reports and the other stays silent: NO winner after END_WAIT, flagged unconfirmed", async () => {
  const m = await startMatch(srv);
  m.h.sendJson({ ...END, winner: "host" });
  await m.g.waitMsg("end_pending");
  const e = await m.g.waitMsg("ended", 6000);
  const eh = await m.h.waitMsg("ended", 6000);
  assert.deepEqual(e, eh, "both seats get the same end record");
  assert.equal(e.reason, "reported_unconfirmed"); assert.equal(e.unconfirmed, true);
  assert.equal(e.winner, null, "one seat's word cannot name a winner");
  assert.equal(e.claims.host.winner, "host", "the claim is kept for review");
  assert.equal(e.claims.guest, null, "the silent seat made no claim");
});

test("one seat reports then the other is gone: no winner after the wait, not a disconnect forfeit", async () => {
  const m = await startMatch(srv);
  m.g.hard();
  await m.h.waitMsg("peer", 3000, (x) => x.online === false);
  m.h.sendJson({ ...END, winner: "guest" }); // host reports that the (absent) guest won
  const e = await m.h.waitMsg("ended", 6000);
  assert.equal(e.reason, "reported_unconfirmed"); assert.equal(e.unconfirmed, true); assert.equal(e.winner, null);
  assert.equal(e.claims.host.winner, "guest", "the present seat's claim is kept for review");
  assert.equal(e.claims.guest, null, "the absent seat made no claim");
  const r = await room(m);
  assert.equal(r.result.reason, "reported_unconfirmed"); assert.equal(r.result.winner, null, "not a disconnect forfeit");
});

test("match time cap: warning before, clean 'time_cap' result at the cap, one D1 row", async () => {
  const m = await startMatch(srv);
  assert.ok(m.start.capAt > Date.now());
  const keep = setInterval(() => {}, 1000);
  let n = 2;
  const pump = setInterval(() => { try { m.h.sendTurn(n); m.g.sendTurn(n); n++; } catch {} }, 150); // keep both seats alive and progressing
  const w = await m.h.waitMsg("time_cap_warning", 5000);
  assert.ok(w.endsAt === m.start.capAt && w.inMs <= 3500);
  const e = await m.h.waitMsg("ended", 8000);
  clearInterval(pump); clearInterval(keep);
  assert.equal(e.reason, "time_cap"); assert.equal(e.winner, null); assert.equal(e.timeCap, true);
  assert.equal((await room(m)).stats.d1Rows, 1);
});

test("idle room: both seats gone -> no timers burn, state kept, resume cleanly inside the grace window", async () => {
  const m = await startMatch(srv);
  for (let n = 2; n < 6; n++) { m.h.sendTurn(n); m.g.sendTurn(n); }
  await m.h.waitTurn(5); await m.g.waitTurn(5);
  m.h.applied = m.g.applied = 5;
  m.h.hard(); m.g.hard();
  await sleep(500);
  const a0 = (await room(m)).stats.alarms;
  await sleep(1200);
  const a1 = (await room(m)).stats.alarms;
  assert.ok(a1 - a0 <= 1, `no periodic work while both seats are away (alarms ${a0} -> ${a1})`);
  const h2 = await new Client(srv, m.room, m.hostToken, "host").connect(5);
  const g2 = await new Client(srv, m.room, m.guestToken, "guest").connect(5);
  await h2.waitMsg("welcome"); const w = await g2.waitMsg("welcome");
  assert.equal(w.expect, 6);
  h2.sendTurn(6); g2.sendTurn(6);
  await h2.waitTurn(6); await g2.waitTurn(6);
  h2.close(); g2.close();
});

test("abandoned match (both seats gone past the grace window): ended once, one D1 row", async () => {
  const m = await startMatch(srv);
  m.h.hard(); m.g.hard();
  await sleep(3800);
  const r = await room(m);
  assert.equal(r.status, "ended"); assert.equal(r.result.reason, "abandoned"); assert.equal(r.stats.d1Rows, 1);
});
