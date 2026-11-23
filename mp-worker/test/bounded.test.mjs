// A 3-hour match, time-compressed: 12,000 turns pumped open-loop (3 h at 10 turns/s is 108,000; the point
// is that memory and the log do NOT grow with match length once checkpoints run).
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer, startMatch, START_SNAP, bytes, sleep, Client } from "./helpers.mjs";

let srv;
const EVERY = 300, LEAD = 20;
before(async () => { srv = await startServer({ SNAP_EVERY_TURNS: EVERY, LOG_MAX_BYTES: 65536, CP_LEAD_TURNS: LEAD, SNAP_EVERY_MS: 99999999, STALL_MS: 60000, STALL_FORFEIT_MS: 120000, GRACE_MS: 60000 }); });
after(async () => { await srv?.stop(); });

test("bounded log + checkpoints over a long match; reconnect mid-match gets checkpoint + recent turns", async () => {
  const m = await startMatch(srv);
  let n = m.start.firstTurn, cpIdx = 0, maxLog = 0, maxBytes = 0, rss0 = null;
  const scanCp = () => {
    for (; cpIdx < m.h.msgs.length; cpIdx++) {
      const x = m.h.msgs[cpIdx];
      if (x.t === "snapshot_req" && x.reason === "checkpoint") pending.push(x.turn);
    }
    const got = m.h.turns.length ? m.h.turns[m.h.turns.length - 1].n : -1;
    while (pending.length && got >= pending[0] - 1) m.h.sendSnapshot(pending.shift(), START_SNAP);
  };
  const pending = [];
  const TOTAL = 12000;
  while (n < TOTAL) {
    for (let k = 0; k < 50; k++, n++) {
      const p = n % 3 ? bytes(1, n & 255, 7, 7) : undefined;
      m.h.applied = m.g.applied = n - 1;
      m.h.sendTurn(n, p, { cmdSeq: p ? n : 0 }); m.g.sendTurn(n, bytes(1), { cmdSeq: 0 });
    }
    await m.g.waitTurn(n - 1, 20000); await m.h.waitTurn(n - 1, 20000);
    scanCp();
    if (n % 1000 === 0) {
      const info = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
      maxLog = Math.max(maxLog, info.logLen); maxBytes = Math.max(maxBytes, info.logBytes);
      if (n === 3000) rss0 = srv.rssMB();
    }
    m.h.turns.length = 0; m.g.turns.length = 0; // the fake clients apply and forget (their memory is not under test)
    m.h.msgs.splice(0, cpIdx); cpIdx = 0;
    m.g.msgs.length = 0;
  }
  const rss1 = srv.rssMB();
  const info = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
  console.log(`# turns ${n}, maxLog ${maxLog}, maxLogBytes ${maxBytes}, checkpoints ${info.stats.cpSnaps}, rss ${rss0?.toFixed(0)} -> ${rss1.toFixed(0)} MB`);
  assert.ok(info.stats.cpSnaps >= 25, "checkpoints keep being taken: " + info.stats.cpSnaps);
  assert.ok(maxLog <= EVERY + LEAD + 120, "log bounded by the checkpoint interval, not the match length: " + maxLog);
  assert.ok(maxBytes <= 65536, "hard byte cap: " + maxBytes);
  assert.ok(info.cp.turn > n - EVERY - LEAD - 150, "latest checkpoint is recent: " + info.cp.turn);
  if (rss0 !== null) assert.ok(rss1 - rss0 < 30, `memory is flat: ${rss0} -> ${rss1} MB`);

  // "hour 2" reconnect: a seat that lost its state (ack=-2) or is far behind (ack=100) gets checkpoint + the log above it
  for (const ack of [-2, 100]) {
    m.g.hard();
    await m.h.waitMsg("peer", 3000, (x) => x.online === false && x.seat === "guest").catch(() => {});
    const g2 = await new Client(srv, m.room, m.guestToken, "guest").connect(ack);
    await g2.waitMsg("welcome");
    await g2.waitFor(() => g2.snapshots[0], 5000, "checkpoint snapshot");
    const cpTurn = g2.snapshots[0].turn;
    assert.ok(cpTurn > 1000 && cpTurn <= n);
    await g2.waitFor(() => g2.turns.length && g2.turns[g2.turns.length - 1].n >= n - 1, 5000, "replay up to the present");
    assert.equal(g2.turns[0].n, cpTurn, "replay starts at the checkpoint turn, never at turn 0");
    assert.ok(g2.turns.length <= EVERY + LEAD + 150, "bounded replay: " + g2.turns.length);
    for (let i = 1; i < g2.turns.length; i++) assert.equal(g2.turns[i].n, g2.turns[i - 1].n + 1, "contiguous");
    // and it keeps playing
    g2.applied = n - 1;
    g2.sendTurn(n, bytes(1)); m.h.sendTurn(n, undefined);
    await g2.waitTurn(n);
    n++;
    m.g = g2; // next loop iteration drops this one
  }
  m.h.close(); m.g.close();
});
