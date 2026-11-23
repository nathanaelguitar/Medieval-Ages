// Prints the free-tier capacity tables (markdown). Usage: node tools/costmodel.mjs [--json '{"turnMs":100}']
import { matchCost, limitsPerMatch, concurrency, FREE, DEFAULT_PARAMS } from "./model.mjs";
const argJson = process.argv.includes("--json") ? JSON.parse(process.argv[process.argv.indexOf("--json") + 1]) : {};
const f = (x, d = 0) => Number(x).toLocaleString("en-US", { maximumFractionDigits: d });
const out = [];
const P = { ...DEFAULT_PARAMS, ...argJson };
const c = matchCost(P);
out.push(`Parameters: ${JSON.stringify(P)}`, "");
out.push("### Per match (25 min, two seats)", "", "| Quantity | Value |", "|---|---|");
for (const [k, v] of [
  ["turns relayed", c.turns], ["avg commands per turn per player", c.cmdsPerTurn.toFixed(2)],
  ["incoming WS messages (billed 20:1)", c.msgIn], ["outgoing WS messages (free)", c.msgOut],
  ["bytes in / out", `${f(c.bytesIn)} / ${f(c.bytesOut)}`],
  ["DO requests (connects + msgIn/20 + alarms + RPC + registry reports)", c.doReq.toFixed(0)],
  ["  of which incoming-message requests", (c.msgIn / 20).toFixed(0)], ["  of which alarm invocations", c.alarms],
  ["Worker HTTP requests", c.workerReq], ["total billed requests (pooled)", c.billedReq.toFixed(0)],
  ["DO duration GB-s (128 MB x awake seconds)", c.gbs.toFixed(1)], ["DO SQLite rows written", c.doRowsW], ["D1 rows written", c.d1Rows],
]) out.push(`| ${k} | ${typeof v === "number" ? f(v, 1) : v} |`);
out.push("", "### Matches per day each limit allows (one limit at a time)", "", "| Limit | per match | matches/day |", "|---|---|---|");
const lim = limitsPerMatch(c);
for (const l of lim) out.push(`| ${l.name} | ${f(l.perMatch, 1)} | ${f(l.matchesPerDay)} |`);
const first = [...lim].sort((a, b) => a.matchesPerDay - b.matchesPerDay)[0];
out.push("", `**First limit hit: ${first.name}, at ${f(first.matchesPerDay)} matches/day (~${f(first.matchesPerDay * 2)} player-matches/day).**`, "");
out.push("### Simultaneous players: how many hours per day the free plan sustains that load", "", "| Players at once | matches at once | binding limit | hours/day until it is exhausted | next limit (hours) |", "|---|---|---|---|---|");
for (const n of [2, 10, 100]) {
  const r = concurrency(c, n);
  out.push(`| ${n} | ${n / 2} | ${r[0].name} | ${f(r[0].hours, 2)} h | ${r[1].name}: ${f(r[1].hours, 2)} h |`);
}
out.push("", "### 1,000 daily players", "", "| Share of players who play one 25-min live match/day | matches/day | GB-s needed | requests needed | verdict |", "|---|---|---|---|---|");
for (const share of [1, 0.25, 0.1, 0.05]) {
  const m = 1000 * share / 2;
  const gbs = m * c.gbs, req = m * c.billedReq;
  const ok = gbs <= FREE.doGbsDay && req <= FREE.doReqDay;
  out.push(`| ${share * 100}% | ${f(m)} | ${f(gbs)} (${f(gbs / FREE.doGbsDay * 100)}% of limit) | ${f(req)} (${f(req / FREE.doReqDay * 100)}% of limit) | ${ok ? "fits" : "over: " + (gbs > FREE.doGbsDay ? "GB-s" : "requests")} |`);
}
out.push("", "### Sensitivity: turn length and checkpoint tick (matches/day allowed, first limit)", "", "| turnMs | checkpointMs | matches/day (first limit) | first limit |", "|---|---|---|---|");
for (const turnMs of [100, 200, 300, 500]) for (const checkpointMs of [8000, 9000]) {
  const cc = matchCost({ ...P, turnMs, checkpointMs });
  const l = [...limitsPerMatch(cc)].sort((a, b) => a.matchesPerDay - b.matchesPerDay)[0];
  out.push(`| ${turnMs} | ${checkpointMs} | ${f(l.matchesPerDay)} | ${l.name} |`);
}
out.push("", "### Match length matrix (free plan matches per day, each limit on its own)", "");
for (const tm of [100, 200]) {
  out.push(`turnMs ${tm}:`, "", "| match length | GB-s | billed requests | DO rows written | matches/day by duration | by requests | by DO rows | first limit |", "|---|---|---|---|---|---|---|---|");
  for (const min of [10, 25, 30, 60, 180]) {
    const cc = matchCost({ ...P, turnMs: tm, matchMin: min });
    const L = limitsPerMatch(cc);
    const fl = [...L].sort((a, b) => a.matchesPerDay - b.matchesPerDay)[0];
    out.push(`| ${min} min | ${f(cc.gbs)} | ${f(cc.billedReq)} | ${f(cc.doRowsW)} | ${f(L[0].matchesPerDay)} | ${f(L[1].matchesPerDay)} | ${f(L[2].matchesPerDay)} | ${fl.name.split(" (")[0]} |`);
  }
  out.push("");
}
const alt = matchCost({ ...P, matchMin: 10 });
out.push("", `For comparison a 10-minute match costs ${alt.gbs.toFixed(0)} GB-s and ${alt.billedReq.toFixed(0)} requests: ${f(FREE.doGbsDay / alt.gbs)} matches/day on the duration limit.`);
const perTurnAlarm = matchCost({ ...P, checkpointMs: P.turnMs });
out.push("", `Rejected design (alarm every turn): ${f(perTurnAlarm.alarms)} alarm invocations and ${f(perTurnAlarm.alarms * 2)} SQLite rows written per match = ${f(FREE.doReqDay / perTurnAlarm.billedReq)} matches/day on requests alone (vs ${f(lim[1].matchesPerDay)} with message-driven turns).`);
console.log(out.join("\n"));
