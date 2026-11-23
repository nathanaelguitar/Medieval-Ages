// Cost model for one Medieval Ages 1v1 match on the Cloudflare FREE plan. Pure functions, no I/O.
// Limits (read 2026-11-22, URLs in docs/mp/CF_FREE_TIER_MODEL.md):
export const FREE = {
  workerReqDay: 100000, // Workers Free: requests/day (shared pool assumed with DO requests, conservative)
  doReqDay: 100000, // Durable Objects Free: requests/day
  doGbsDay: 13000, // Durable Objects Free: duration GB-s/day
  doRowsWriteDay: 100000, // DO SQLite rows written/day
  doRowsReadDay: 5000000,
  d1RowsWriteDay: 100000,
  d1RowsReadDay: 5000000,
  doMemGb: 0.125, // billed memory per DO: 128 MB
  incomingPerBilledReq: 20, // 100 incoming WS messages = 5 requests
};

export const DEFAULT_PARAMS = {
  matchMin: 25,
  turnMs: 200,
  idleCmdsPerSec: 1.5, // per player (PLACEHOLDER until the ARCH baseline lands in docs/mp/)
  battleCmdsPerSec: 15, // per player
  battleFraction: 0.25,
  cmdBytes: 10, // average encoded command size (PLACEHOLDER: C codec)
  checkpointMs: 8000,
  reportMs: 30000,
  pingEverySec: 15, // client keepalive "ping" text frame (auto-responded, counted as incoming)
  reconnects: 0.3, // average reconnects per match (2 seats)
  lobbySec: 45, // time both seats are connected before start (not counted as awake: idle hibernates)
  d1Players: false,
};

export function matchCost(p = {}) {
  p = { ...DEFAULT_PARAMS, ...p };
  const sec = p.matchMin * 60;
  const turns = Math.floor((sec * 1000) / p.turnMs);
  const avgCmdRate = p.idleCmdsPerSec * (1 - p.battleFraction) + p.battleCmdsPerSec * p.battleFraction;
  const cmdsPerTurn = (avgCmdRate * p.turnMs) / 1000; // per player
  const hdr = 19;
  const turnFrameBytes = hdr + cmdsPerTurn * p.cmdBytes + (Math.floor(turns / 5) ? 8 / 5 : 0); // hash every ~5 turns
  const pings = 2 * Math.floor(sec / p.pingEverySec);
  const msgIn = 2 * turns + pings + 2 /*ready*/ + 1 /*end*/ + p.reconnects * 4;
  const turnsFrameOut = 3 + 8 + 2 * cmdsPerTurn * p.cmdBytes; // one TURNS frame (1 record) per turn per client
  const msgOut = 2 * turns + pings /*pongs*/ + 12 + p.reconnects * 30;
  const bytesIn = 2 * turns * turnFrameBytes + pings * 4;
  const bytesOut = 2 * turns * turnsFrameOut + pings * 4;
  const connects = 2 + p.reconnects;
  const alarms = Math.ceil((sec * 1000) / p.checkpointMs) + 3;
  const regReports = Math.ceil((sec * 1000) / p.reportMs) + 1;
  const doReq = connects + msgIn / FREE.incomingPerBilledReq + alarms + 3 /*init, join, reserve*/ + regReports;
  const workerReq = 4 + p.reconnects; // create, join, 2 ws upgrades (+ reconnect upgrades)
  const gbs = sec * FREE.doMemGb; // pessimistic AND realistic: 5 msgs/s per seat => never idle 10 s => never hibernates
  const doRowsW = alarms * 3 /*2 setAlarm (far deadline, then re-armed earlier) + 1 checkpoint put per cycle*/ + regReports + 4;
  const d1Rows = p.d1Players ? 3 : 1;
  return { ...p, sec, turns, cmdsPerTurn, turnFrameBytes, msgIn, msgOut, bytesIn, bytesOut, alarms, regReports, connects, doReq, workerReq, billedReq: doReq + workerReq, gbs, doRowsW, d1Rows };
}

/** Which free limit allows the fewest matches/day. */
export function limitsPerMatch(c) {
  return [
    { name: "DO duration (13,000 GB-s/day)", perMatch: c.gbs, limit: FREE.doGbsDay },
    { name: "Requests (100,000/day, DO+Worker pooled)", perMatch: c.billedReq, limit: FREE.doReqDay },
    { name: "DO SQLite rows written (100,000/day)", perMatch: c.doRowsW, limit: FREE.doRowsWriteDay },
    { name: "D1 rows written (100,000/day)", perMatch: c.d1Rows, limit: FREE.d1RowsWriteDay },
  ].map((l) => ({ ...l, matchesPerDay: Math.floor(l.limit / l.perMatch) }));
}

/** Concurrent-player scenario: sustained hours of play per day until each limit is exhausted. */
export function concurrency(c, players) {
  const matches = players / 2;
  const rates = limitsPerMatch(c).map((l) => ({ name: l.name, hours: l.limit / ((l.perMatch / c.sec) * matches) / 3600 }));
  rates.sort((a, b) => a.hours - b.hours);
  return rates;
}
