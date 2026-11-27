# Medieval Ages multiplayer relay protocol (v1)

Status: implemented in `mp-worker/` and covered by its tests. Written 2026-11-22, updated for the start snapshot (STEP 0), bounded log + checkpoints, match cap, agreed result reports and short PIN join. Aligned with `docs/MULTIPLAYER_REALTIME_ARCH.md` sections 5 to 7 and `ios/WebGame/mp.js` (see section 9: seat naming, record shape, what the client must do).
Scope: the wire format between the two game clients and the Cloudflare relay (Worker + one Durable Object per match).
The relay is **game-agnostic and never simulates**: it relays opaque command packets per turn and compares opaque state hashes. Alignment with the ARCH agent's `docs/MULTIPLAYER_REALTIME_ARCH.md` and the C codec in `mp-core/` is pending (neither had landed when this was written): the only coupling points are listed in "What the C codec must provide" at the end.

## 1. Model: barrier lockstep, message driven

* Turn index `n` is a non-negative integer. A turn lasts `turnMs` (advisory, default **100 ms** = 2 ticks of 50 ms, as in the ARCH doc; sent by the relay).
* `delay` (default 2) turns of input delay: turns `0..delay-1` are implicitly empty and never sent. The first turn each seat submits is `firstTurn = delay`.
* Every seat sends exactly **one TURN frame per turn, in order**, even when it has no commands (empty payload). When both seats have submitted turn `n`, the relay appends `{n, host payload, guest payload}` to its log and sends a TURNS frame to both. Nothing runs on a timer: if a seat is silent the barrier simply holds (that is the pause).
* The simulation applies turn `n` as: apply host payload, then guest payload (fixed order), advance sim ticks for that turn.
* Commands are relayed at most once per (seat, turn) and per (seat, `cmdSeq`): see section 5.

## 2. Transport and auth

HTTP (JSON), all under `/v1/mp/`:

| Request | Body | Response |
|---|---|---|
| `POST /create` | `{playId?}` (`playId` = anonymous client-generated id, 8 to 64 chars `[A-Za-z0-9_-]`) | `{room, pin, shortCode, joinSecret, invite, hostToken, expiresAt, hardExpiresAt, turnMs}` |
| `POST /join` | `{room, secret, playId?}`, `{invite, playId?}`, or (with `MP_CODE_ONLY=1`) `{room, pin, playId?}` | `{room, guestToken, turnMs}` |
| `GET /health` | | `{ok, disabled}` |
| `GET /ws?room=CODE&token=TOKEN&ack=N` | WebSocket upgrade | see section 3 |

* `room` is a 6-char code from the alphabet `ABCDEFGHJKMNPQRSTUVWXYZ23456789` (no 0/O/1/I/L). It is only a routing name. `joinSecret` (30 chars base64url, an HMAC-bound 128-bit tag) is what authorises joining; the host shares `invite = CODE.SECRET`.
* Short PIN join (only when `MP_CODE_ONLY=1`): `pin` is a 4-digit string (zero padded) and `shortCode = CODE-PIN`. The guest may send `{room, pin}` instead of the long secret. A wrong PIN returns `bad_pin` with `attemptsLeft`; the 10th wrong PIN returns `bad_pin` with `attemptsLeft: 0` and locks that room's PIN path (`room_locked` on later attempts, including a correct PIN). The counter is stored in the room Durable Object and resets when the match starts or an unplayed room ends. The secret and invite paths remain valid, including after a PIN lock. The PIN path returns `not_found` (404) when the room has no state.
* Tokens (`hostToken`, `guestToken`) are bearer tokens bound to (room, seat, room incarnation, expiry). **The same token is the resume token**: reconnect with it. Keep it out of logs.
* `ack` = the last turn index the client has applied (`-1` = "I still hold the start state", `-2` = "I lost my state"). The relay replays logged turns after `ack` (section 5, bounded log).
* Errors: `{error: code}` with 400 bad request, 401 bad token, 403 bad secret, bad PIN (with `attemptsLeft`), room locked, or origin, 404 unknown room (PIN path), 409 room full, 410 ended or expired, 426 not a WebSocket, 429 rate limited, 503 `{error:"unavailable", reason: kill_switch|daily_cap|usage_guard|ip_cap}` or `mp_disabled`.
* Room lifetime: unjoined rooms expire after 30 min, any room after 4 h (hard).
* CORS: `Origin` absent (native), `null`/`file://` (WebView), `capacitor://localhost`, `http(s)://localhost|127.0.0.1[:port]` and the `ALLOWED_ORIGINS` list are accepted.

## 3. Control messages (WebSocket TEXT frames, JSON `{"t": ...}`)

Relay to client:

| `t` | Fields | Meaning |
|---|---|---|
| `welcome` | `v:1, room, seat:"host"\|"guest", status:"open"\|"lobby"\|"sync"\|"playing", now, turnMs, delay, maxBatch, limits:{maxMsgBytes,maxSnapshotBytes,maxAhead}, peer:{joined,online}, ready:{host,guest}, cur, expect, seed, info` | first message on every (re)connect. `expect` = the next turn index the relay wants from this seat (`null` before start). `cur` = next turn the relay will finalise. |
| `peer` | `seat, joined, online, forfeitAt?` | the other seat connected or dropped; `forfeitAt` (unix ms) while it is offline during play |
| `lobby` | `ready:{host,guest}, info?:{host,guest}` | readiness changed |
| `sync` | `deadline` | both ready: STEP 0 begins (section 6). The relay then sends `snapshot_req` to the host and `snapshot_pending` to the guest. |
| `start` | `seed (uint32), delay, firstTurn, turnMs, startedAt, capAt, info:{host,guest}` | both ready: begin. `seed` comes from the relay, use it for the deterministic RNG. `info` = the opaque `info` each seat sent in `ready` (civ, name, map choice...). |
| `desync` | `turn, host, guest` | the hashes for `turn` differ (hex). Broadcast, not fatal: only a later mismatching turn ends the match |
| `snapshot_req` | `reason:"start"\|"log_gap"\|"checkpoint", turn:int\|null, to:"guest"\|"host"\|"relay"` | send a SNAPSHOT frame (binary). `start`: turn 0, forwarded to the guest. `log_gap`: the seat is behind the bounded log, forwarded to `to`. `checkpoint`: **`turn` is a turn about 20 turns ahead**: hold at that turn boundary, `snapshotPack()`, send SNAPSHOT(turn) addressed to the relay (`to:"relay"`), release the hold. A hash mismatch never uses this path (see the Desync block). |
| `time_cap_warning` | `endsAt, inMs` | the match hits its hard cap in `inMs` (15 min before; cap default 3 h from `start`) |
| `end_pending` | `by` | the other seat reported the result: send your own `end` now |
| `snapshot_pending` | `reason` | you will receive a SNAPSHOT frame, load it, then continue with the TURNS that follow |
| `stall` | `seat, forfeitAt` | `seat` is connected but not submitting turns |
| `ended` | `winner:"host"\|"guest"\|"draw"\|null, reason, turns, durationS, desyncs, by?` | match over; the relay closes the socket (1000). `winner` is null whenever the two seats did not report the same result, including `reported_unconfirmed` (only one seat reported: that claim is kept in `claims` but names no winner). `disputed`/`unconfirmed`/`claims` appear when relevant. `reason`: `reported, reported_unconfirmed, disputed, time_cap, sync_timeout, sync_abandoned, forfeit_disconnect, forfeit_stall, stall_both, abandoned, desync, snapshot_timeout, expired, hard_expiry, relay_state_lost, log_gap` |
| `error` | `code, ...` | `gap` (+`expect`), `too_far_ahead`, `not_playing`, `not_lobby`, `bad_turn`, `bad_json`, `bad_frame`, `unknown_type`, `unexpected_snapshot`, `bad_snapshot_turn`, `bad_winner` |

Client to relay:

| `t` | Fields | Meaning |
|---|---|---|
| `ready` | `info?:any, on?:false` | only once the guest has joined (status `lobby`; before that `error not_lobby`): ready (with opaque `info`) or un-ready. When both are ready and both connected the relay sends `start`. |
| `snapshot_ack` | `turn:0` | guest only, during `sync`: the start snapshot was loaded. The relay then sends `start`. |
| `end` | `winner:"host"\|"guest"\|"draw", turn:int, hash:"16 hex"` | report the result: `turn` = the last applied turn, `hash` = the 8-byte state hash after it (lo,hi little-endian, hex). **Both seats must report and must agree on winner, turn and hash** or the result is `disputed` (winner null, no rating/result effect). A seat's first report stands. If the other seat never reports (gone or silent) the single report counts after `END_WAIT_MS` (60 s) flagged `unconfirmed:true`. |

Keepalive and latency: send the **text frame `ping`**; the runtime answers `pong` without waking the object. Measure RTT locally and report it in the next TURN frame (`rtt` field). Suggested every 15 s.

Limits: any non-snapshot message at most `limits.maxMsgBytes` (4096; larger closes the socket with 1009). SNAPSHOT frames: start snapshot at most 64 KiB + 5 bytes (65,541), later (resync/checkpoint) at most `maxSnapshotBytes` = 128 KiB + 5 (131,077, the mp-core `MP_SNAP_MAX`).

## 4. Binary frames (WebSocket BINARY, little-endian)

```
TURN  (client -> relay)             one per turn
  u8   0x01
  u32  n            turn index
  u32  ack1         last applied turn + 1 (0 = none yet)
  u32  cmdSeq       id of the last command in this payload (0 = none); strictly increasing per seat
  u16  rtt          last measured RTT in ms (0xFFFF = unknown)
  u32  hashTurn     0xFFFFFFFF = no hash in this frame
  [u8  hash[8]]     present iff hashTurn != 0xFFFFFFFF: opaque state hash AFTER applying turn hashTurn
  u8   payload[]    rest of the frame: opaque command packet (empty = no commands)

TURNS (relay -> client)             one or more finalised turns, ascending, no gaps
  u8   0x02
  u16  count
  count x { u32 n; u16 hostLen; u16 guestLen; u8 host[hostLen]; u8 guest[guestLen] }

SNAPSHOT (host -> relay -> guest)   after snapshot_req
  u8   0x03
  u32  turn         the snapshot is the state at the START of this turn (all turns < turn applied)
  u8   data[]       opaque, compress it (gzip/deflate) before sending
```

## 5. Idempotency and ordering rules

* The relay accepts only `n == next expected` from a seat. `n` lower than expected is a resend (ignored, counted); higher is `error gap` with the expected value (the client resends from `expect`).
* A seat may run at most `maxAhead` (32) turns ahead of the barrier.
* Commands: `cmdSeq` must increase across a seat's packets. A payload whose non-zero `cmdSeq` is not greater than the last accepted one is **dropped (the turn is kept, empty)**. After a reconnect the client resends its **identical** TURN packets starting at `welcome.expect`; it must **never merge old and new commands into one packet** (such a packet carries a higher `cmdSeq` and would be relayed whole, applying the old commands twice). Do not reuse ids.
* A client must treat TURNS records as authoritative and apply each turn index once (it may receive a turn twice after resync or reconnect: ignore `n <= lastApplied`).

## 6. Sequences

STEP 0 (start snapshot), after both seats sent `ready`:
```
relay -> both  {"t":"sync","deadline":T}      relay -> host {"t":"snapshot_req","reason":"start","turn":0,"to":"guest"}
host   SNAPSHOT(turn 0, gzip bytes <= 64 KiB)  -> relay stores it (it is checkpoint 0) and forwards it to the guest. Accepted once: a resend is ignored.
guest  loads it, then {"t":"snapshot_ack","turn":0}   (a guest that reconnects before acking is sent the stored snapshot again; a host that
                                                       reconnects before sending is asked again)
relay -> both  {"t":"start","seed":S,"delay":2,"firstTurn":2,"turnMs":100,"capAt":...}   TURN frames are accepted from firstTurn only.
Failure: a seat offline for GRACE_MS (60 s) -> ended(sync_abandoned, winner null); whole phase over SYNC_TIMEOUT_MS (30 s) -> ended(sync_timeout). No D1 row (no match was played).
```


Create and start:
```
host   POST /create -> {room, invite, hostToken}            (share invite out of band)
guest  POST /join {invite} -> {guestToken}
host   WS /ws?room&token=hostToken      <- welcome(status lobby)
guest  WS /ws?room&token=guestToken     <- welcome ; host <- peer(guest online)
host   {"t":"ready","info":{...}}       guest {"t":"ready","info":{...}}
relay  -> both {"t":"start","seed":S,"delay":2,"firstTurn":2,...}
loop:  both -> TURN(n, payload[, hash])        relay -> both TURNS([{n,host,guest}])
```
Reconnect (seat B drops during turn 41):
```
relay -> A {"t":"peer","seat":"B","online":false,"forfeitAt":T}   A keeps submitting (barrier holds, A may run ahead up to 32)
B     WS /ws?room&token&ack=39         relay -> B welcome(expect=41) + TURNS(40..) replay (exactly once)
relay -> A {"t":"peer","seat":"B","online":true"}
B resumes TURN(n>=expect). If B is gone longer than 60 s: relay -> A ended(winner A, forfeit_disconnect)
```
Desync:
```
both TURN(n, hash)  -> relay compares: equal = silent
mismatch:  relay -> both desync{turn}
the next turn that also mismatches:  relay -> both ended(winner null, reason "desync")
```
ONE mismatch is broadcast but not fatal: a frame resent around a reconnect can carry a hash computed before the
drop, and the next turn often agrees again. A second mismatch at a LATER turn means the simulations are really
apart; then the match ends for both seats on one shared card, and a stop with no progress ends it the same way
after `STALL_MS`. A turn that agrees again clears the record.

The two simulations no longer agree, so neither may name a winner: the match ends at once for both seats,
on one shared card. Snapshot recovery is not attempted for a desync (it could not converge: the relay replayed
the log to the snapshot recipient only, and the resume clears the turn slots, so both seats froze and the stall
forfeit then awarded a win nobody agreed on). Snapshot resync stays for `log_gap` and `checkpoint` only, and a
client shows this relay verdict, never its own local `end()` result.
End:
```
either client {"t":"end","winner":"host"}  -> relay ended to both, closes, ONE D1 row written (idempotent per room)
```

## 7. Long matches: bounded log, checkpoints, cap, idle rooms

* The relay keeps a **ring buffer of turn records above the newest checkpoint snapshot** (the start snapshot is checkpoint 0), hard-capped at `LOG_MAX_TURNS` (6000) and `LOG_MAX_BYTES` (256 KiB). It never holds the match history: 3 h = 108,000 turns costs the same memory as 5 minutes.
* **Checkpoints:** every `SNAP_EVERY_TURNS` (3000 turns = 5 min at 100 ms), `SNAP_EVERY_MS` (5 min) or when the log reaches half its byte cap, the relay sends the host `snapshot_req reason:"checkpoint"` for a turn ~20 turns ahead; the SNAPSHOT(turn) it receives becomes the new base (stored in DO storage, one row per checkpoint) and older turns are dropped. A missed checkpoint is retried after 30 s and never ends the match.
* **Reconnect:** a seat whose `ack+1` is inside the log gets the missing turns. A seat behind the log (or `ack=-2`) gets the **checkpoint SNAPSHOT(turn) followed by TURNS from that turn**, never the history: `snapshotApply(turn, epoch, expect)` then apply the turns. This works with the peer offline too.
* **Idle rooms:** while both seats are offline there are no timers except the single grace alarm; the object holds no sockets and is free to hibernate (no duration billing). Both seats back inside the grace window resume cleanly; otherwise `abandoned` (one D1 row).
* **Match cap:** `MATCH_CAP_MS` (default 3 h from `start`, `capAt` in `start`): `time_cap_warning` 15 min before, then `ended{reason:"time_cap", winner:null, timeCap:true}` and one D1 row.

## 8. What the relay does NOT do

No game rules, no command validation (clients validate on apply), no anti-cheat beyond result agreement (a colluding pair can agree on any result; there is no server-side re-simulation), no state storage other than the bounded turn log (kept in memory and checkpointed to Durable Object storage within 8 s of any change, and immediately when a seat drops) and the latest checkpoint snapshot.

## 9. Alignment with the ARCH doc, mp-core and mp.js (read at HEAD bafca2ed)

1. A command packet encoder/decoder (the `payload`), at most ~4 KiB per turn per seat. The relay does not parse it.
2. A strictly increasing per-seat command id; the id of the last command in a packet goes in `cmdSeq`.
3. An 8-byte state hash function (the relay compares bytes only).
4. The TURN/TURNS/SNAPSHOT envelope (this document, section 4) is about 60 lines of JS or C; either side may implement it. If ARCH prefers a different envelope the relay change is confined to `mp-worker/src/frames.js`.

Matches (no change needed): turn payload = `mp_payload_take` bytes (a 1-byte empty payload for an idle turn is fine; the relay may replace a payload by an empty one when `cmdSeq` is not greater than the last accepted, and the core treats a seat's own commands as coming from the TURNS record); `cmdSeq` = `mp_payload_cmdseq`; hash = 8 bytes (`lo`,`hi` LE) of the state after `hashTurn = n-1`; reconnect = resend `PE_MP.payloadFor(turn)` from `welcome.expect`; the relay owns the delay (`start.delay`, `MP_CMD_DELAY` is ignored in relay mode); `welcome.expect` is the `expect` of `snapshotApply(turn, epoch, expect)`.

For the client agent (differences or additions):
1. **Seat naming:** the wire says `"host"`/`"guest"`; mp.js says seat 0/1. host = seat 0, guest = seat 1 (the relay orders payloads host then guest, as the runner applies seat 0 then 1).
2. **TURNS record shape:** `PE_MP.turns([{n, host, guest}])`: the JS reference decoder in `mp-worker/src/frames.js` returns exactly `{n, host, guest}` (plus `h`/`g` aliases).
3. **Snapshots are ONE frame:** send the `snapshotPack()` gzip bytes as a single SNAPSHOT frame, not the 1 KiB `mp_snap_*` chunk packets (those are for lossy peer links; the relay transport is reliable, ordered TCP). If you keep the core's sealing/CRC, put the sealed bytes inside the frame; the relay never looks inside.
4. **Start:** after loading the snapshot the guest sends `snapshot_ack`; the host applies its own snapshot too. Then `PE_MP.init({delay: start.delay, seed: start.seed, ...})` (turns 0..delay-1 are implicit, the first TURN frame is `n = firstTurn`). `welcome.expect` is `null` until `start`.
5. **Checkpoint requests (new, not in the ARCH doc):** on `snapshot_req{reason:"checkpoint", turn:T}` hold at turn boundary T (`PE_MP.holdAt = T`), `snapshotPack()`, send SNAPSHOT(T), release the hold. If the client cannot, nothing breaks (retry every 30 s); it only loses the bounded-log benefit.
6. **`end` needs `turn` and `hash`:** `{t:"end", winner, turn, hash}` with `hash` = 16 hex chars of the 8-byte state hash after `turn`; send it from both clients; on `end_pending` send yours immediately.
7. **Resume ack:** connect with `ack=<last applied turn>`; `-1` only if you still hold the start state; `-2` after losing state (relay sends checkpoint + log).
8. **Time cap:** show a banner on `time_cap_warning`; `ended.reason == "time_cap"` has no winner.
9. **Cost note:** at the ARCH default of 100 ms turns (10 frames/s per seat) billed requests, not GB-s, are the first free-plan limit (docs/mp/CF_FREE_TIER_MODEL.md). Lever for the ARCH agent: send one TURN frame per 2 turns (or 200 ms turns) to halve requests; the relay would need a multi-turn TURN frame, not implemented.
