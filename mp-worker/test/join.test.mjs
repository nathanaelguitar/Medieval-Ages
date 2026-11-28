import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer } from "./helpers.mjs";

let srv;
before(async () => { srv = await startServer({ MP_CODE_ONLY: "1" }); });
after(async () => { await srv?.stop(); });

const wrongPin = (pin) => (pin === "0000" ? "0001" : "0000");

async function createRoom(s) {
  const c = await s.post("/v1/mp/create", {});
  assert.equal(c.status, 200, JSON.stringify(c));
  return c.body;
}

test("create returns a 4-digit pin and shortCode alongside the existing fields", async () => {
  const c = await createRoom(srv);
  assert.match(c.room, /^[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}$/);
  assert.match(c.pin, /^\d{4}$/);
  assert.equal(c.shortCode, `${c.room}-${c.pin}`);
  assert.equal(c.joinSecret.length, 30);
  assert.equal(c.invite, `${c.room}.${c.joinSecret}`);
  assert.equal(typeof c.hostToken, "string");
  assert.equal(typeof c.expiresAt, "number");
  assert.equal(typeof c.hardExpiresAt, "number");
  assert.equal(c.turnMs, 100);
});

test("join with the right pin returns a guestToken, then the room is full", async () => {
  const c = await createRoom(srv);
  const j = await srv.post("/v1/mp/join", { room: c.room, pin: c.pin });
  assert.equal(j.status, 200);
  assert.equal(j.body.room, c.room);
  assert.equal(typeof j.body.guestToken, "string");
  assert.equal(j.body.turnMs, 100);

  const again = await srv.post("/v1/mp/join", { room: c.room, pin: c.pin });
  assert.equal(again.status, 409);
  assert.equal(again.body.error, "room_full");
});

test("a wrong pin decrements attemptsLeft and the count survives an eviction", async () => {
  const c = await createRoom(srv);
  const w = wrongPin(c.pin);
  let r = await srv.post("/v1/mp/join", { room: c.room, pin: w });
  assert.equal(r.status, 403);
  assert.equal(r.body.error, "bad_pin");
  assert.equal(r.body.attemptsLeft, 9);
  r = await srv.post("/v1/mp/join", { room: c.room, pin: w });
  assert.equal(r.status, 403);
  assert.equal(r.body.error, "bad_pin");
  assert.equal(r.body.attemptsLeft, 8);

  // lose unflushed memory: the two failed guesses were checkpointed, so the count must still be there
  assert.equal((await srv.admin(`/v1/mp/admin/evict?room=${c.room}&lose=1`, "POST")).body.ok, true);
  r = await srv.post("/v1/mp/join", { room: c.room, pin: w });
  assert.equal(r.status, 403);
  assert.equal(r.body.error, "bad_pin");
  assert.equal(r.body.attemptsLeft, 7);
});

test("the 10th wrong pin locks the room; later PIN joins get room_locked; the secret still works", async () => {
  const c = await createRoom(srv);
  const w = wrongPin(c.pin);
  for (let i = 0; i < 10; i++) {
    const r = await srv.post("/v1/mp/join", { room: c.room, pin: w });
    assert.equal(r.status, 403, `guess ${i + 1}`);
    assert.equal(r.body.error, "bad_pin", `guess ${i + 1}`);
    assert.equal(r.body.attemptsLeft, 9 - i, `guess ${i + 1}`);
  }
  const locked = await srv.post("/v1/mp/join", { room: c.room, pin: c.pin });
  assert.equal(locked.status, 403);
  assert.equal(locked.body.error, "room_locked");
  assert.equal(locked.body.attemptsLeft, undefined);

  const s = await srv.post("/v1/mp/join", { room: c.room, secret: c.joinSecret });
  assert.equal(s.status, 200);
  assert.equal(typeof s.body.guestToken, "string");
});

test("the secret and invite paths still work with MP_CODE_ONLY=1", async () => {
  const c1 = await createRoom(srv);
  const bySecret = await srv.post("/v1/mp/join", { room: c1.room, secret: c1.joinSecret });
  assert.equal(bySecret.status, 200);
  assert.equal(typeof bySecret.body.guestToken, "string");

  const c2 = await createRoom(srv);
  const byInvite = await srv.post("/v1/mp/join", { invite: c2.invite });
  assert.equal(byInvite.status, 200);
  assert.equal(typeof byInvite.body.guestToken, "string");
});

test("MP_CODE_ONLY=0: a PIN-only join is rejected and the secret path is unchanged", async () => {
  const s = await startServer({ MP_CODE_ONLY: "0" });
  try {
    const c = await createRoom(s);
    assert.match(c.pin, /^\d{4}$/);
    let r = await s.post("/v1/mp/join", { room: c.room, pin: c.pin });
    assert.equal(r.status, 403);
    assert.equal(r.body.error, "bad_secret");
    r = await s.post("/v1/mp/join", { room: c.room, secret: c.joinSecret });
    assert.equal(r.status, 200);
    assert.equal(typeof r.body.guestToken, "string");
  } finally {
    await s.stop();
  }
});

test("a malformed PIN is refused without spending one of the ten tries", async () => {
  const s = await startServer({ MP_CODE_ONLY: "1" });
  try {
    const c = await createRoom(s);
    for (const bad of ["123", "12345", "", "abcd", "12a4"]) {
      const r = await s.post("/v1/mp/join", { room: c.room, pin: bad });
      assert.equal(r.status, 400, `${JSON.stringify(bad)}: ${JSON.stringify(r.body)}`);
      assert.equal(r.body.error, "bad_pin");
      assert.equal(r.body.attemptsLeft, undefined);
    }
    /* still nine tries left of ten: the right PIN joins */
    const ok = await s.post("/v1/mp/join", { room: c.room, pin: c.pin });
    assert.equal(ok.status, 200, JSON.stringify(ok.body));
    assert.equal(typeof ok.body.guestToken, "string");
  } finally {
    await s.stop();
  }
});

test("join by PIN keeps the existing per-IP 429 rate limit", async () => {
  const s = await startServer({ MP_CODE_ONLY: "1", JOIN_PER_MIN_IP: 3 });
  try {
    const c = await createRoom(s);
    const w = wrongPin(c.pin);
    const codes = [];
    for (let i = 0; i < 4; i++) codes.push((await s.post("/v1/mp/join", { room: c.room, pin: w })).status);
    assert.deepEqual(codes, [403, 403, 403, 429]);
  } finally {
    await s.stop();
  }
});
