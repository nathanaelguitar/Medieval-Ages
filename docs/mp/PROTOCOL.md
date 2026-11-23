# Medieval Ages multiplayer relay protocol (v1)

Status: implemented in `mp-worker/` and covered by its tests. Written 2026-11-22.
Scope: the wire format between the two game clients and the Cloudflare relay (Worker + one Durable Object per match).
The relay is **game-agnostic and never simulates**: it relays opaque command packets per turn and compares opaque state hashes. Alignment with the ARCH agent's `docs/MULTIPLAYER_REALTIME_ARCH.md` and the C codec in `mp-core/` is pending (neither had landed when this was written): the only coupling points are listed in "What the C codec must provide" at the end.

## 1. Model: barrier lockstep, message driven

* Turn index `n` is a non-negative integer. A turn lasts `turnMs` (advisory, default 200 ms, sent by the relay).
* `delay` (default 2) turns of input delay: turns `0..delay-1` are implicitly empty and never sent. The first turn each seat submits is `firstTurn = delay`.
* Every seat sends exactly **one TURN frame per turn, in order**, even when it has no commands (empty payload). When both seats have submitted turn `n`, the relay appends `{n, host payload, guest payload}` to its log and sends a TURNS frame to both. Nothing runs on a timer: if a seat is silent the barrier simply holds (that is the pause).
* The simulation applies turn `n` as: apply host payload, then guest payload (fixed order), advance sim ticks for that turn.
* Commands are relayed at most once per (seat, turn) and per (seat, `cmdSeq`): see section 5.

## 2. Transport and auth

HTTP (JSON), all under `/v1/mp/`:

| Request | Body | Response |
|---|---|---|
| `POST /create` | `{playId?}` (`playId` = anonymous client-generated id, 8 to 64 chars `[A-Za-z0-9_-]`) | `{room, joinSecret, invite, hostToken, expiresAt, hardExpiresAt, turnMs}` |
| `POST /join` | `{room, secret, playId?}` or `{invite, playId?}` | `{room, guestToken, turnMs}` |
| `GET /health` | | `{ok, disabled}` |
| `GET /ws?room=CODE&token=TOKEN&ack=N` | WebSocket upgrade | see section 3 |

* `room` is a 6-char code from the alphabet `ABCDEFGHJKMNPQRSTUVWXYZ23456789` (no 0/O/1/I/L). It is only a routing name. `joinSecret` (30 chars base64url, an HMAC-bound 128-bit tag) is what authorises joining; the host shares `invite = CODE.SECRET`.
* Tokens (`hostToken`, `guestToken`) are bearer tokens bound to (room, seat, room incarnation, expiry). **The same token is the resume token**: reconnect with it. Keep it out of logs.
* `ack` = the last turn index the client has applied (`-1` for none). The relay replays every logged turn after it.
* Errors: `{error: code}` with 400 bad request, 401 bad token, 403 bad secret or origin, 404 unknown room, 409 room full, 410 ended or expired, 426 not a WebSocket, 429 rate limited, 503 `{error:"unavailable", reason: kill_switch|daily_cap|usage_guard|ip_cap}` or `mp_disabled`.
* Room lifetime: unjoined rooms expire after 30 min, any room after 4 h (hard).
* CORS: `Origin` absent (native), `null`/`file://` (WebView), `capacitor://localhost`, `http(s)://localhost|127.0.0.1[:port]` and the `ALLOWED_ORIGINS` list are accepted.

## 3. Control messages (WebSocket TEXT frames, JSON `{"t": ...}`)

Relay to client:

| `t` | Fields | Meaning |
|---|---|---|
| `welcome` | `v:1, room, seat:"host"\|"guest", status:"open"\|"lobby"\|"playing", now, turnMs, delay, maxBatch, limits:{maxMsgBytes,maxSnapshotBytes,maxAhead}, peer:{joined,online}, ready:{host,guest}, cur, expect, seed, info` | first message on every (re)connect. `expect` = the next turn index the relay wants from this seat (`null` before start). `cur` = next turn the relay will finalise. |
| `peer` | `seat, joined, online, forfeitAt?` | the other seat connected or dropped; `forfeitAt` (unix ms) while it is offline during play |
| `lobby` | `ready:{host,guest}, info?:{host,guest}` | readiness changed |
| `start` | `seed (uint32), delay, firstTurn, turnMs, startedAt, info:{host,guest}` | both ready: begin. `seed` comes from the relay, use it for the deterministic RNG. `info` = the opaque `info` each seat sent in `ready` (civ, name, map choice...). |
| `desync` | `turn, host, guest` | the hashes for `turn` differ (hex) |
| `snapshot_req` | `reason:"desync"\|"log_gap", turn:int\|null, to` | send a SNAPSHOT frame (binary) for the relay to forward to `to` |
| `snapshot_pending` | `reason` | you will receive a SNAPSHOT frame, load it, then continue with the TURNS that follow |
| `stall` | `seat, forfeitAt` | `seat` is connected but not submitting turns |
| `ended` | `winner:"host"\|"guest"\|"draw"\|null, reason, turns, durationS, desyncs, by?` | match over; the relay closes the socket (1000). `reason`: `reported, forfeit_disconnect, forfeit_stall, stall_both, abandoned, desync, snapshot_timeout, expired, hard_expiry, relay_state_lost, log_gap` |
| `error` | `code, ...` | `gap` (+`expect`), `too_far_ahead`, `not_playing`, `not_lobby`, `bad_turn`, `bad_json`, `bad_frame`, `unknown_type`, `unexpected_snapshot`, `bad_snapshot_turn`, `bad_winner` |

Client to relay:

| `t` | Fields | Meaning |
|---|---|---|
| `ready` | `info?:any, on?:false` | only once the guest has joined (status `lobby`; before that `error not_lobby`): ready (with opaque `info`) or un-ready. When both are ready and both connected the relay sends `start`. |
| `end` | `winner:"host"\|"guest"\|"draw"` | report the result. First valid report wins and is final (idempotent). Both clients may send it; the second is ignored. |

Keepalive and latency: send the **text frame `ping`**; the runtime answers `pong` without waking the object. Measure RTT locally and report it in the next TURN frame (`rtt` field). Suggested every 15 s.

Limits: any non-snapshot message at most `limits.maxMsgBytes` (4096; larger closes the socket with 1009). Snapshot frames at most `maxSnapshotBytes` (384 KiB).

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
mismatch:  relay -> both desync{turn} ; relay -> host snapshot_req ; relay -> guest snapshot_pending
host  SNAPSHOT(turn=S)  -> relay forwards to guest, then replays TURNS from S
guest loads state(S), applies TURNS >= S.   No snapshot within 15 s, or > 3 desyncs: ended(winner null).
```
End:
```
either client {"t":"end","winner":"host"}  -> relay ended to both, closes, ONE D1 row written (idempotent per room)
```

## 7. What the relay does NOT do

No game rules, no command validation (clients validate on apply), no anti-cheat (a friend-test trust model: the first `end` report is final; a later hardening is to require both seats to agree), no state storage other than a short turn log kept in memory and checkpointed to Durable Object storage within 8 s of any change (lobby, play and pause alike) and immediately when a seat drops.

## 8. What the C codec (mp-core) must provide to fit this

1. A command packet encoder/decoder (the `payload`), at most ~4 KiB per turn per seat. The relay does not parse it.
2. A strictly increasing per-seat command id; the id of the last command in a packet goes in `cmdSeq`.
3. An 8-byte state hash function (the relay compares bytes only).
4. The TURN/TURNS/SNAPSHOT envelope (this document, section 4) is about 60 lines of JS or C; either side may implement it. If ARCH prefers a different envelope the relay change is confined to `mp-worker/src/frames.js`.
