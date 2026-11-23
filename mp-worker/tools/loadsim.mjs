// LOAD / COST MEASUREMENT: two scripted fake clients play a (time-compressed) match against a LOCAL
// `wrangler dev --local` relay and the relay's own counters are read back from the admin endpoint.
// Usage: node tools/loadsim.mjs [--minutes 25] [--turnMs 100] [--speed 25] [--idle 1.5] [--battle 15]
//        [--battleFrac 0.25] [--cmdBytes 10] [--matches 1]
// Message counts and bytes do not depend on wall-clock speed in a barrier lockstep (one TURN frame
// per seat per turn), so a compressed run measures them exactly. Wall-clock-driven quantities (alarm
// invocations, duration GB-s) cannot be measured compressed: they come from tools/model.mjs.
import { startServer, startMatch, sleep } from "../test/helpers.mjs";
import { matchCost } from "./model.mjs";

const a = Object.fromEntries(process.argv.slice(2).reduce((acc, v, i, all) => (v.startsWith("--") ? [...acc, [v.slice(2), all[i + 1]]] : acc), []));
const P = { matchMin: +(a.minutes ?? 25), turnMs: +(a.turnMs ?? 100), idleCmdsPerSec: +(a.idle ?? 1.5), battleCmdsPerSec: +(a.battle ?? 15), battleFraction: +(a.battleFrac ?? 0.25), cmdBytes: +(a.cmdBytes ?? 18) };
const speed = +(a.speed ?? 25);
const turns = Math.floor((P.matchMin * 60 * 1000) / P.turnMs);

function rng(seed) { let s = seed >>> 0; return () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296); }
const rand = rng(1234);
const poisson = (lam) => { let L = Math.exp(-lam), k = 0, p = 1; do { k++; p *= rand(); } while (p > L); return k - 1; };

const srv = await startServer({ MAX_MSG_BYTES: 4096, LOG_MAX_TURNS: 4000 });
try {
  const m = await startMatch(srv);
  const t0 = Date.now();
  await sleep(1500);
  const cpu0 = srv.cpuSeconds();
  const blockTurns = Math.round(30000 / P.turnMs); // 30 s blocks, battle blocks chosen by fraction
  let seqH = 0, seqG = 0, applied = -1;
  const interval = Math.max(2, P.turnMs / speed);
  let next = Date.now();
  for (let n = m.start.firstTurn; n < m.start.firstTurn + turns; n++) {
    const battle = rand() < 0 ? false : ((Math.floor(n / blockTurns) * 2654435761 >>> 0) % 1000) / 1000 < P.battleFraction;
    const lam = ((battle ? P.battleCmdsPerSec : P.idleCmdsPerSec) * P.turnMs) / 1000;
    const hc = poisson(lam), gc = poisson(lam);
    const mk = (c) => (c ? new Uint8Array(c * P.cmdBytes).fill(7) : undefined);
    m.h.applied = m.g.applied = n - 1;
    const ex = n % 5 === 0 ? { hashTurn: n - 1, hash: new Uint8Array(8).fill(n & 255) } : {};
    m.h.sendTurn(n, mk(hc), { cmdSeq: hc ? (seqH += hc) : 0, ...ex });
    m.g.sendTurn(n, mk(gc), { cmdSeq: gc ? (seqG += gc) : 0, ...ex });
    next += interval;
    const d = next - Date.now();
    if (d > 0) await sleep(d);
    if (n % 500 === 0) await m.g.waitTurn(n - 4, 20000);
  }
  await m.h.waitTurn(m.start.firstTurn + turns - 1, 30000);
  const endMsg = { t: "end", winner: "host", turn: m.start.firstTurn + turns - 1, hash: "0011223344556677" };
  m.h.sendJson(endMsg); m.g.sendJson(endMsg);
  await m.g.waitMsg("ended", 10000);
  await sleep(300);
  const cpu1 = srv.cpuSeconds();
  const info = (await srv.admin(`/v1/mp/admin/stats?room=${m.room}`)).body.room;
  const model = matchCost({ ...P, reconnects: 0 });
  const s = info.stats;
  const fmt = (x) => (typeof x === "number" ? x.toLocaleString("en-US", { maximumFractionDigits: 1 }) : x);
  const row = (k, meas, pred) => `| ${k} | ${fmt(meas)} | ${fmt(pred)} |`;
  console.log(`Params ${JSON.stringify(P)} speed x${speed}; wall ${((Date.now() - t0) / 1000).toFixed(1)} s for ${P.matchMin} simulated minutes\n`);
  console.log("| quantity | measured (local relay) | model |\n|---|---|---|");
  console.log(row("turns relayed", s.turns, model.turns - 0));
  console.log(row("incoming WS messages (excl. keepalive pings)", s.msgIn, model.msgIn - model.reconnects * 4 - 2 * Math.floor(model.sec / model.pingEverySec)));
  console.log(row("outgoing WS messages (excl. pongs, welcome etc.)", s.msgOut, model.msgOut));
  console.log(row("bytes in", s.bytesIn, model.bytesIn));
  console.log(row("bytes out", s.bytesOut, model.bytesOut));
  console.log(row("command packets", s.cmdPackets, 2 * model.turns * (1 - Math.exp(-model.cmdsPerTurn))));
  console.log(row("turn wait p50 ms (upper bucket bound)", s.turnWaitMsP50, "n/a"));
  console.log(row("turn wait p95 ms (upper bucket bound)", s.turnWaitMsP95, "n/a"));
  console.log(row("D1 rows written", s.d1Rows, model.d1Rows));
  console.log(row("duplicate turns / cmds dropped", `${s.dupTurns} / ${s.dupCmds}`, "0 / 0"));
  const msgs = s.msgIn + s.msgOut;
  console.log(`\nworkerd CPU over the run: ${(cpu1 - cpu0).toFixed(2)} s for ${msgs.toLocaleString()} messages in+out = ${(((cpu1 - cpu0) * 1000) / msgs).toFixed(3)} ms per message (includes the runtime's WebSocket transport, idle overhead and alarms; wrangler's node proxy is not counted). Free-plan CPU limit: 10 ms per invocation.`);
  console.log(`billed requests from messages: ${(s.msgIn / 20).toFixed(0)} (incoming/20). Keepalive pings and alarms are added by the model.`);
} finally { await srv.stop(); }
