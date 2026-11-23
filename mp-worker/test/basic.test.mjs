import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer, startMatch, bytes, eq, sleep, Client } from "./helpers.mjs";

let srv;
before(async () => { srv = await startServer({ GRACE_MS: 2500, STALL_MS: 60000, STALL_FORFEIT_MS: 120000, CHECKPOINT_MS: 1000 }); });
after(async () => { await srv?.stop(); });

test("create/join/ws/start: two clients exchange turns in order", async () => {
  const m = await startMatch(srv);
  assert.equal(m.start.delay, 2);
  assert.equal(m.start.seed, m.startGuest.seed);
  assert.equal(m.start.info.host.civ, "france");
  for (let n = 2; n < 8; n++) {
    m.h.sendTurn(n, n % 2 ? bytes(1, n) : undefined, { cmdSeq: n % 2 ? n : 0 });
    m.g.sendTurn(n, bytes(9, n), { cmdSeq: n });
  }
  const t = await m.h.waitTurn(7); await m.g.waitTurn(7);
  assert.deepEqual(m.h.turns.map((x) => x.n), [2, 3, 4, 5, 6, 7]);
  assert.deepEqual(m.g.turns.map((x) => x.n), [2, 3, 4, 5, 6, 7]);
  assert.ok(eq(t.g, bytes(9, 7)) && eq(t.h, bytes(1, 7)));
  assert.equal(m.h.turns[0].h.length, 0); // empty turn from host at n=2
  m.h.close(); m.g.close();
});
