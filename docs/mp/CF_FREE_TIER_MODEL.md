# Cloudflare Free-tier model for the 1v1 lockstep relay

Written 2026-11-22. Nothing is deployed; every figure is either a documented Cloudflare limit (cited) or computed by `mp-worker/tools/model.mjs` / measured on a LOCAL relay by `mp-worker/tools/loadsim.mjs`. Regenerate tables with `node tools/costmodel.mjs [--json '{"turnMs":100}']` (run it on the Spark).

## 1. Official limits used (all pages read 2026-11-22)

| Limit (Free plan) | Value | Source |
|---|---|---|
| Workers requests | 100,000 / day (resets 00:00 UTC) | https://developers.cloudflare.com/workers/platform/limits/ |
| Workers CPU | 10 ms per HTTP request / cron (the page does not say it applies to Durable Object invocations; the DO limits page gives a 30 s default per request "including WebSocket messages") | same, and https://developers.cloudflare.com/durable-objects/platform/limits/ |
| Workers startup | 1 s; memory 128 MB per isolate; size: no compressed limit, 64 MiB uncompressed | workers/platform/limits |
| Durable Objects requests | 100,000 / day; WebSocket connect = 1 request; **incoming WS messages billed 20:1** (100 messages = 5 requests); outgoing messages and protocol pings free; **alarm invocations are billed as requests**; each RPC session is a request | https://developers.cloudflare.com/durable-objects/platform/pricing/ |
| Durable Objects duration | **13,000 GB-s / day**, billed on 128 MB per object whether used or not (GB-s = seconds x 0.125) | same |
| DO SQLite rows | 5,000,000 read / day, 100,000 written / day; each `setAlarm()` = 1 row written; SQLite-backed only on Free; 5 GB total | same |
| Hibernation | "Idle objects that are eligible for hibernation are not billed for duration, even before the runtime actually hibernates them." Eligible only if no `setTimeout`/`setInterval` pending, no unfinished I/O or `waitUntil`, no request in flight, and **idle for 10 s** (no incoming request or event). Hibernation discards in-memory state; sockets stay connected. `accept()` without the Hibernation API bills duration for the whole connection. | https://developers.cloudflare.com/durable-objects/concepts/durable-object-lifecycle/ and https://developers.cloudflare.com/durable-objects/best-practices/websockets/ |
| WebSocket attachment | `serializeAttachment` max 16,384 bytes | websockets best-practices page |
| DO message size / throughput | received WS message up to 32 MiB; soft 1,000 requests/s per object (we use ~10/s) | durable-objects/platform/limits |
| D1 | 5,000,000 rows read / day, **100,000 rows written / day**, 5 GB account, 500 MB per database; "Indexes will add an additional written row when writes include the indexed column" | https://developers.cloudflare.com/d1/platform/pricing/ and https://developers.cloudflare.com/d1/platform/limits/ |
| WebAssembly | Workers run pre-compiled wasm via `WebAssembly.instantiate`; bigger Workers start slower; docs say nothing on DO-specific wasm limits | https://developers.cloudflare.com/workers/runtime-apis/webassembly/ |

Unresolved in the docs (treated conservatively): whether the Workers 100k and the Durable Objects 100k request limits are one pool (the model pools them: DO requests plus Worker HTTP requests against 100,000); whether the 10 ms Worker CPU limit applies to Durable Object WebSocket handlers (the DO page says 30 s; our handler does a few microseconds of work, see section 5); the DO free-plan per-object storage figure is inconsistent in the docs (1 GB vs 10 GB), irrelevant here (a few KB).

## 2. Design choices that follow from the limits

1. **Message-driven barrier lockstep, no per-turn alarm.** An alarm at turn cadence would cost one billed request and one SQLite row per turn (7,500 per 25 min match at 200 ms) versus 1/20 of a request per incoming message. See the "rejected design" line below.
2. **No `setTimeout`/`setInterval` in the Room.** A pending timer blocks hibernation. The only timer is one DO alarm, re-armed only when an earlier deadline appears or after it fires (late is free: the handler recomputes).
3. **Hibernation does not reduce the bill while a match is active.** Each seat sends 5 turn frames/s, so the object is never idle for 10 s: it is billed for the full wall-clock of the match (25 min x 60 x 0.125 = 187.5 GB-s). The pessimistic bound (always awake) therefore equals the realistic one for active play; hibernation only saves the pauses (a seat dropped, lobby) and the guard/model do not count those. The Hibernation API is still used so that idle gaps cost nothing, and `setWebSocketAutoResponse("ping"->"pong")` handles keepalive without waking the object.
4. **State must survive eviction (hibernation wipes memory).** The relay checkpoints its state (lobby readiness, turn log, cursors, pending turns) to DO storage on every seat drop and from a **checkpoint alarm 8 s after any change while dirty, in every non-ended status** (below the 10 s idle threshold, so a checkpoint always lands before the runtime can evict, including in the lobby and while a seat is offline). Cost: ~190 alarm invocations and ~570 rows per match (up to two `setAlarm` plus one checkpoint put per cycle), included below. If memory is lost anyway the relay detects it (`relay_state_lost`) instead of corrupting the match.
5. **Invalid join and WebSocket traffic never wakes a Room.** Room code format, join secret HMAC, seat-token HMAC and Origin are verified in the Worker before any stub call, and per-isolate per-IP rate limits run first. `POST /create` is the one unauthenticated path that does reach a Durable Object (the Registry, which writes one row per accepted or refused create); it is bounded by the per-IP per-minute limit, the per-IP and global daily caps, and the kill switch.
6. **D1 only for results:** one `INSERT OR IGNORE` into a `WITHOUT ROWID` table = **1 row written per match** (3 with the optional anonymous players table). The test asserts the rows_written reported by D1.

## 3. Usage guard (automatic) and kill switches

`Registry` (one Durable Object) keeps the UTC day's counters; Rooms report deltas every 30 s and at match end.

```
estReq = ACCOUNT_REQ_BASELINE + sum(room-reported DO requests) + 4 * roomsCreatedToday
         room-reported DO requests = websocket connects + incoming messages / 20 + alarm invocations
estGBs = sum(playing wall seconds) * 0.125          (pessimistic: never hibernating)
refuse a new room when estReq >= GUARD_FRACTION * 100,000  or  estGBs >= GUARD_FRACTION * 13,000     (GUARD_FRACTION = 0.6)
also refuse: MAX_ROOMS_PER_DAY (60), ROOMS_PER_IP_DAY (20), per-minute per-IP limits, admin kill, MP_DISABLED=1
```
`ACCOUNT_REQ_BASELINE` must be set to the requests/day the other Workers on the account already use (telemetry beacons etc.): the guard only knows its own traffic. At the default 60 rooms/day the cap sits below the free limit (69 matches/day on duration), and the 60% fraction trips earlier if matches run long.

## 4. Capacity numbers (model; command rates are placeholders until the ARCH baseline lands in docs/mp/)

Command-rate inputs: idle 1.5 cmds/s, battle 15 cmds/s per player, 25% of the time in battle, 10 bytes per command. **Replace these when the ARCH agent's measured baseline appears** (`docs/mp/` had only SIM_PROFILE.md, which measures sim cost, not command rates). Message counts do not depend on the command rate at all in this design (one frame per seat per turn, empty or not); only bytes do, and bytes are not a limit.

Parameters: {"matchMin":25,"turnMs":200,"idleCmdsPerSec":1.5,"battleCmdsPerSec":15,"battleFraction":0.25,"cmdBytes":10,"checkpointMs":8000,"reportMs":30000,"pingEverySec":15,"reconnects":0.3,"lobbySec":45,"d1Players":false}

### Per match (25 min, two seats)

| Quantity | Value |
|---|---|
| turns relayed | 7,500 |
| avg commands per turn per player | 0.97 |
| incoming WS messages (billed 20:1) | 15,204.2 |
| outgoing WS messages (free) | 15,221 |
| bytes in / out | 456,050 / 458,300 |
| DO requests (connects + msgIn/20 + alarms + RPC + registry reports) | 1008 |
|   of which incoming-message requests | 760 |
|   of which alarm invocations | 191 |
| Worker HTTP requests | 4.3 |
| total billed requests (pooled) | 1012 |
| DO duration GB-s (128 MB x awake seconds) | 187.5 |
| DO SQLite rows written | 628 |
| D1 rows written | 1 |

### Matches per day each limit allows (one limit at a time)

| Limit | per match | matches/day |
|---|---|---|
| DO duration (13,000 GB-s/day) | 187.5 | 69 |
| Requests (100,000/day, DO+Worker pooled) | 1,011.8 | 98 |
| DO SQLite rows written (100,000/day) | 628 | 159 |
| D1 rows written (100,000/day) | 1 | 100,000 |

**First limit hit: DO duration (13,000 GB-s/day), at 69 matches/day (~138 player-matches/day).**

### Simultaneous players: how many hours per day the free plan sustains that load

| Players at once | matches at once | binding limit | hours/day until it is exhausted | next limit (hours) |
|---|---|---|---|---|
| 2 | 1 | DO duration (13,000 GB-s/day) | 28.89 h | Requests (100,000/day, DO+Worker pooled): 41.18 h |
| 10 | 5 | DO duration (13,000 GB-s/day) | 5.78 h | Requests (100,000/day, DO+Worker pooled): 8.24 h |
| 100 | 50 | DO duration (13,000 GB-s/day) | 0.58 h | Requests (100,000/day, DO+Worker pooled): 0.82 h |

### 1,000 daily players

| Share of players who play one 25-min live match/day | matches/day | GB-s needed | requests needed | verdict |
|---|---|---|---|---|
| 100% | 500 | 93,750 (721% of limit) | 505,905 (506% of limit) | over: GB-s |
| 25% | 125 | 23,438 (180% of limit) | 126,476 (126% of limit) | over: GB-s |
| 10% | 50 | 9,375 (72% of limit) | 50,591 (51% of limit) | fits |
| 5% | 25 | 4,688 (36% of limit) | 25,295 (25% of limit) | fits |

### Sensitivity: turn length and checkpoint tick (matches/day allowed, first limit)

| turnMs | checkpointMs | matches/day (first limit) | first limit |
|---|---|---|---|
| 100 | 8000 | 56 | Requests (100,000/day, DO+Worker pooled) |
| 100 | 9000 | 57 | Requests (100,000/day, DO+Worker pooled) |
| 200 | 8000 | 69 | DO duration (13,000 GB-s/day) |
| 200 | 9000 | 69 | DO duration (13,000 GB-s/day) |
| 300 | 8000 | 69 | DO duration (13,000 GB-s/day) |
| 300 | 9000 | 69 | DO duration (13,000 GB-s/day) |
| 500 | 8000 | 69 | DO duration (13,000 GB-s/day) |
| 500 | 9000 | 69 | DO duration (13,000 GB-s/day) |

For comparison a 10-minute match costs 75 GB-s and 413 requests: 173 matches/day on the duration limit.

Rejected design (alarm every turn): 7,503 alarm invocations and 15,006 SQLite rows written per match = 12 matches/day on requests alone (vs 98 with message-driven turns).

## 5. Measured on a local relay (`tools/loadsim.mjs`, wrangler dev --local, Spark, 2 fake clients, 25 simulated minutes at 25x speed)

Message counts and bytes are exact because lockstep sends one frame per seat per turn regardless of speed. Alarm invocations and GB-s depend on wall-clock and come from the model (a compressed run cannot measure them).

Run A: defaults above, turnMs 200. (The model's command-packet row is higher than measured because it assumes a uniform battle mix; the loadsim picks battle blocks pseudo-randomly. Run B, with a uniform mix, matches.)

| quantity | measured (local relay) | model |
|---|---|---|
| turns relayed | 7,500 | 7,500 |
| incoming WS messages (excl. keepalive pings) | 15,003 | 15,003 |
| outgoing WS messages (excl. pongs, welcome etc.) | 15,011 | 15,212 |
| bytes in | 449,253 | 456,050 |
| bytes out | 446,947 | 458,300 |
| command packets | 6,301 | 9,342.1 |
| turn wait p50 ms (upper bucket bound) | 5 | n/a |
| turn wait p95 ms (upper bucket bound) | 10 | n/a |
| D1 rows written | 1 | 1 |
| duplicate turns / cmds dropped | 0 / 0 | 0 / 0 |
workerd CPU over the run: 12.48 s for 30,014 messages in+out = 0.416 ms per message (includes the runtime's WebSocket transport, idle overhead and alarms; wrangler's node proxy is not counted). Free-plan CPU limit: 10 ms per invocation.
billed requests from messages: 750 (incoming/20). Keepalive pings and alarms are added by the model.

Run B: turnMs 100, battle 100% of the time at 20 cmds/s per player (worst case).

| quantity | measured (local relay) | model |
|---|---|---|
| turns relayed | 15,000 | 15,000 |
| incoming WS messages (excl. keepalive pings) | 30,003 | 30,003 |
| outgoing WS messages (excl. pongs, welcome etc.) | 30,011 | 30,212 |
| bytes in | 1,213,453 | 1,218,800 |
| bytes out | 1,522,349 | 1,530,800 |
| command packets | 25,836 | 25,939.9 |
| turn wait p50 ms (upper bucket bound) | 5 | n/a |
| turn wait p95 ms (upper bucket bound) | 5 | n/a |
| D1 rows written | 1 | 1 |
| duplicate turns / cmds dropped | 0 / 0 | 0 / 0 |
workerd CPU over the run: 16.35 s for 60,014 messages in+out = 0.272 ms per message (includes the runtime's WebSocket transport, idle overhead and alarms; wrangler's node proxy is not counted). Free-plan CPU limit: 10 ms per invocation.
billed requests from messages: 1500 (incoming/20). Keepalive pings and alarms are added by the model.

CPU (measured): the loadsim reads the workerd process's user+system CPU from /proc before and after the run: **0.27 to 0.42 ms of CPU per WebSocket message (in+out) for the whole runtime**, including its WebSocket transport, alarms and idle overhead, on a shared and loaded machine (the figure is for the whole process and is not per invocation; wrangler's node proxy is not counted; a real deployment will differ). That is 25 to 40 times below the 10 ms Free limit, and the DO limits page quotes 30 s for Durable Object requests anyway. Re-measure with `wrangler tail` after the first approved deploy.

Why the relay is JS and not the C wasm module: the relay never decodes the payload (it copies opaque bytes, compares 8-byte hashes, counts), so there is no codec or hash work to reuse; a wasm module would add start-up cost (1 s startup limit, larger bundle) and a second build artefact for zero gain. The C code belongs in the clients. If the owner later wants server-side validation or a headless referee, the Worker supports pre-compiled wasm and the module can be bound then.

## 6. Reading the result

* **First limit hit: Durable Object duration (13,000 GB-s/day), at about 69 matches of 25 minutes per day (~138 players).** Second: requests (~98 matches/day, pooled). DO SQLite rows (~159 matches) and D1 rows (100,000 matches) are not binding. Bandwidth is free in both directions on Workers/DOs (outgoing WS is free).
* One match at a time can run for 28.9 h/day on the duration limit, i.e. around the clock; 5 simultaneous matches (10 players) for 5.8 h/day; 50 simultaneous matches (100 players) for ~35 minutes/day. The free plan is fine for friend tests and a TestFlight cohort, not for public 100-player load.
* 1,000 daily players fit only if at most about 13% of them play a 25-minute live match per day (duration limit); at 10% (the assumption used in docs/MULTIPLAYER_COSTS.md) it fits with 72% of GB-s used.
* Levers if the free duration limit binds: shorter matches (10 min = 173 matches/day), or the paid Workers plan ($5/month, owner decision) which raises both limits; turn length matters only for requests (100 ms turns: 56 matches/day on requests) and not for duration.
* Optimistic bound asked for in the brief: if duration were billed only while handlers run it would be negligible, but the lifecycle documentation says an object is billed whenever it is not hibernation-eligible, and a 200 ms barrier cadence never leaves it idle for 10 s, so that bound is not credible during play and is not used.
