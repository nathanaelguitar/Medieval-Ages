# Open Empire (glouw/openempire) lockstep notes

Read for ideas only. **Nothing from it is copied into this tree.** Pinned tarball (the commit our CMake fetch uses):
`https://github.com/glouw/openempire/archive/466fc251f1bcad69c917c31c94ffa4c069700cc2.tar.gz`, read on the Spark in `~/ma-mparch/oe/`.

## License (recorded, do not paste its source)

`LICENSE` is a three-part notice: (1) Microsoft Game Content Usage Rules License (the AoE2 art/data it needs; non-commercial fan content only, not something we can ship),
(2) GNU GPL v3 for the code, (3) SIL OFL for the Terminus font. Our repo is GPL v3 (COPYING), so GPL code could in principle live here, but we ship an App Store game: GPL v3 plus the App Store
terms is a real constraint, and the Microsoft rules make the game content unusable. Decision: mp-core is written from our own design and our needs; Open Empire is a reference for concepts only.
If copying a specific piece ever looks worth it, stop and ask the owner first (licence implications).

## What it is

About 11.7k lines of C99 + SDL2/SDL2_net. One authoritative-ish **relay server** (src/Sockets.c, server loop in src/main.c from line ~198) and N clients running the full simulation in lockstep.
Everything is integer/fixed-point. Clients send their whole `Overview` struct every frame; the server stamps the commands with an execute cycle and rebroadcasts.

## Turns, ticks, input delay

* Client loop (src/main.c, ~L61-135): each frame the client sends one `Overview` (mouse/keys/selection `Event`, the local `parity`, its cycle count, queue size, ping) over TCP (`UTIL_TCP_SEND`), then
  reads one `Packet` back (`Packet_Get`). A `Packet` (src/Packet.h) carries up to COLOR_COUNT overviews, `turn`, **`exec_cycle`**, `seed`, `control`, `is_stable`, `is_out_of_sync`, `game_running`.
  The client queues packets in a 32-slot ring (src/Packets.c: `Packets_Queue / ClearStale / MustExecute`) and executes a packet only when its own cycle counter equals `exec_cycle`
  (`Units_PacketService`), then calls `Units_Caretake` (the sim step) and `cycles++`.
* **Input delay is chosen by the server**: `exec_cycle = max_cycle + max_ping / CONFIG_MAIN_LOOP_SPEED_MS (15 ms) + buffer (3)` (src/Sockets.c `Send`, ~L144-146, with a comment that the buffer must grow if a client drives harder).
  Lesson: delay = measured worst RTT in ticks + a fixed safety margin. Our `mp_sched_delay(rtt, jitter, turn_ms)` does the same (rtt/2 + 2*jitter, in turns, clamped 2..8) and changes it through a command so all seats switch together.
* The server sends every `CONFIG_SOCKETS_SERVER_CYCLES_PER_SEND` = 5 server cycles of 10 ms (src/Config.h ~L89-91), i.e. a packet every 50 ms: that is its "turn".
* **Speed control**: a small controller on the server (`Cache_CalculateControl`, src/Cache.c) tells ahead clients to skip rendering (`control > 0` => `continue` in the client loop) and keeps the cycle counts of all clients inside `CONFIG_PLAYER_CYCLE_WINDOW` = 180 cycles; beyond that the game is declared out of sync.
  Lesson: free-running clients with a catch-up controller is the alternative to a hard barrier; we use a hard barrier (a turn does not run until every seat's commands for it are in), which is simpler and exact.

## Packet / command format and bandwidth

* Fixed-size structs sent raw ("NO POINTERS ANYWHERE IN HERE! PERFECT FOR TCP", src/Packet.h): the whole `Overview` has a `Point pan`, a selection `Rect`, mouse `Point`, an `Event` of key booleans, `Share`, resolution... per client per frame.
  That is hundreds of bytes per client per 15 ms frame. We send only commands: measured payload of our scripted match is 18 bytes per command on average (max 43), 2.5 commands per second, i.e. ~3 bytes per seat per 100 ms turn (empty turn = 1 byte payload).
  Lesson (pitfall): raw struct dumps bake in endianness/padding and make every UI field part of the wire format; our codec is varint-based and explicit.

## Determinism approach

* **Fixed point, no libm**: `Point` is two `int32_t` (src/Point.h), a grid cell is 100 units (`CONFIG_GRID_CELL_SIZE`), `Point_Mag` uses an integer square root `Util_Sqrt` of an int64 sum of squares, normalisation is integer mul/div. No float anywhere in the sim.
  Lesson: the owner's JS engine is float-based (positions are doubles), so we cannot copy this; instead we replace the engine-divergent libm calls (hypot/sin/cos/atan2/pow/exp/log/random) with exact-IEEE or own-polynomial versions in C/wasm, and keep + - * / sqrt, which are bit-exact everywhere (measured, docs/mp/MATH_DETERMINISM.md and tests/mp/mp_math_probe.py).
* **RNG** (src/Util.c ~L63-72): a tiny LCG `next = next*1103515245 + 12345`, 15-bit output via `(next/65536) % 32768`, seeded by `Util_Srand(seed)`; the server picks `seed` (`rand()` in `Cache_Make`, 16 bits) and hands it to every client in each packet. After a resync restore the client re-seeds from the packet.
  Lesson: one shared seeded stream, re-seedable. Pitfall: a 16-bit seed and a 15-bit-output LCG are weak (low bits, short period); ours is PCG32 with a 64-bit seed and explicit save/restore of (state, inc, call count), the call count being part of the state hash so a consumption mismatch is caught at once.
* `Units_Generate` uses `Util_Rand()` for starting scatter (src/Units.c ~L768, ~L1649); entropy fields per unit (`Point_Rand`, `Util_Rand` in src/Unit.c ~L203) make crowd behaviour random but seeded.

## State checksums

* `Units_Xor` (src/Units.c ~L1553-1575): XOR over all units of `cell + id + file + health`, XOR a packed word of each colour's (age, population, food, wood, gold, stone). Computed every frame and sent in the `Overview` as `parity` with the client's `cycles`.
* The server keeps a short history of (cycles, parity) per client (`History`, src/History.h) and compares them for equal cycle numbers (`MisMatch`, `Cache_CheckParity`, src/Cache.c ~L20-58); a mismatch sets `is_out_of_sync` (prints "OUT OF SYNC DETECTED") but only when `is_stable` (setpoint above `CONFIG_SOCKETS_THRESHOLD_START` = 15 cycles) so start-up jitter is ignored.
  Pitfalls: XOR is order-blind and self-cancelling (two identical drifts cancel), it covers cells (not sub-cell position), health and a few resources but not RNG state, orders, queues, projectiles or building progress. Ours hashes positions, hp, cooldowns, order types, building progress and queues, resource stocks and amounts, clock, id counter, arrows and the RNG call count, as two 32-bit lanes; the replay tool splits it into 5 subsystem hashes so the first diverging subsystem is named.
  Lesson: compare per cycle, ignore the warm-up, and send the checksum with every client report so the server (relay) can compare without knowing the game.

## Desync handling

* On `is_out_of_sync` (src/main.c ~L75-92, src/Sockets.c ~L300-320): the server asks one spectator client (or a client) to pack a full `Restore` of the unit table (`Units_PackRestore`, paths freed first), sends it to a dedicated "reset" socket, every client applies it (`Units_ApplyRestore`), sets `cycles = restore.cycles`, re-seeds the RNG, clears its packet queue and flushes the socket, then waits one send period so the server is ahead again ("RESTORE TRANSMITTED TO CYCLE NUMBER").
  Lesson: a full-state resync built on the same serializer as save games is the practical recovery. We copy the idea: PE_SAVE.serialize/hydrate (gzip, ~15 KB for a 60-unit skirmish) framed in 1 KiB CRC'd chunks (mp_snap_*), a new epoch number so stale in-flight turn packets are dropped, `mp_run_seek(turn, epoch)` on both sides, and the host (not a spectator) is the state authority.
  Pitfall: they free all unit paths before the snapshot (paths are derived state); ours keeps `path` in the snapshot because PE_SAVE already does and the post-resync hashes matched in WebKit/Chromium.

## Pause / disconnect / roles

* `game_running = users_connected == users` (`Cache_GetGameRunning`): the game does not start until every seat is connected (a lobby screen, `Video_PrintLobby`); there is no pause-on-disconnect or reconnect in the code we read; a dropped socket just stops contributing and the cycle window eventually fails. Spectators exist (`Color`/`spectator`).
  Lesson: they have no reconnect story, we need one: the Durable Object keeps a turn log, a reconnecting seat resumes from its last applied turn (`ack`), the barrier simply stalls (it is lockstep), 60 s grace, then forfeit.
* Roles: dumb relay server + identical clients (no host authority). Same as our relay design; our host differs only for snapshots.
* Threads: the server sends to clients from one SDL thread per client "so a hang on one client does not delay the others" (src/Sockets.c ~L159): with Durable Objects that is free (one message out per seat).

## What mp-core needs, taken from this reading

1. A fixed, server-chosen execute turn per command batch and an input delay derived from RTT (done: mp_sched_delay + MP_CMD_DELAY).
2. A per-cycle checksum carried with client traffic, compared per cycle by the relay, warm-up ignored (done: hash every N turns, relay compares bytes).
3. One seeded RNG, re-seedable after resync (done: PCG32, save/restore).
4. A snapshot/restore from the save-game serializer and an epoch so old packets cannot leak across a resync (done).
5. Speed control / catch-up so a fast client does not run away (our barrier makes this unnecessary; `MP.frame` runs at most 8 catch-up steps per frame).
6. Integer/fixed-point or exact-IEEE math in the sim (done as the libm replacements; a full fixed-point port is not needed, see the porting ledger).

## File pointers (in the pinned tarball)

`src/Packet.h` (packet layout), `src/Packets.c` (ring queue, MustExecute), `src/Sockets.c` (`Send`, `Sockets_Send`, resync), `src/Cache.c` (parity history, `CheckParity`, control loop), `src/main.c` (client and server loops),
`src/Units.c` (`Units_Xor`, `Units_PackRestore/ApplyRestore`, `Units_PacketService`), `src/Point.c` / `src/Util.c` (fixed-point math, LCG), `src/Config.h` (cycle lengths, windows).
