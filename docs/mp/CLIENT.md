# Multiplayer client (flows, flags, URLs, debug overlay)

Files (all in `ios/WebGame/`, loaded after `mp.js`, dormant unless the flag path is used):
* `mpnet.js` `PE_MPNET`: relay client (HTTP create/join, one WebSocket, TURN/TURNS/SNAPSHOT frames, ping/RTT, reconnect, iOS lifecycle, end report).
* `mpui.js` `PE_MPUI`: Multiplayer card, lobby screens, start sequence, in-match banner, result screen, order routing (`PE_MPUI.cmd`, `place`, `resign`).
* `mpstat.js` `PE_MPSTAT`: local metrics, `?mpdebug` overlay, the single `mp_match_end` event.
* `index.html`: `LT/ET` (local team), `MPC(...)` guards at the mutators (docs/mp/CLIENT_TEAM_ROUTING.md); `mp.js`: `PE_MP.inSim`, `onTick`, catch-up budget, `gather` on farms, `repair` helps build.

## Flags and URLs
| what | how |
|---|---|
| show the Multiplayer card | remote flag `mp_realtime` = true **and** a relay base (`mp_base` in remote config), or open the page with `?mp` plus a base |
| relay base | `PE_CFG.get('mp_base')` (default `''`: not configured, the button stays hidden); override with `?mpbase=http://127.0.0.1:8787` or `window.PE_MPBASE` (tests, dev) |
| debug overlay | `?mpdebug` (or `#mpdebug`) |
| join from a link | `<page URL>#join=<invitation>` opens the Join screen with the invitation filled in. **The app has no URL scheme** (checked: no `CFBundleURLTypes` in `release/project.yml`), so inside the app the invitation is shared as text (Copy invitation) and pasted; a `medieval-ages://` scheme was NOT added. The web build can use the `#join=` link. |
Single-player cost when off: one `typeof` check per hook; `PE_MP.on` is false so every `MPC(...)` returns false and the original code runs.

## Flows
1. **Create**: `POST /v1/mp/create {playId}` (anonymous random id kept in localStorage) -> room code (6 chars) + `invite` (`CODE.SECRET`) + host token -> WebSocket `/v1/mp/ws?room&token&ack` -> lobby. The host sees the code and **Copy invitation**.
2. **Join**: paste the invitation (or the `#join=` link) -> `POST /v1/mp/join {invite}` -> guest token -> WebSocket -> lobby. *The relay requires the secret part: typing only the 6-character code is rejected (`bad_secret`). A typeable join code needs a relay change (e.g. an 8 character secret); open request to the relay agent.*
3. **Lobby**: civ picker (the guest cannot take the host's civ), `ready` with `{civ, fp, v}`; `fp` = `PE_MP.fingerprint()` (build + DEFS + mp-core); the host's Start stays disabled until the guest is ready, and a mismatch shows "Your game versions differ" and refuses.
4. **Sync** (relay status `sync`, docs/mp/PROTOCOL.md section "start snapshot"): `sync` -> host builds the world with the game's own Begin (frozen: `paused` before the click, AI never ticks), `snapshot_req reason:start` -> host sends one `SNAPSHOT` frame (turn 0, gzip, about 10 KB) -> guest loads it into mp-core's snapshot buffer and sends `snapshot_ack` -> relay sends `start {seed, delay, firstTurn}` -> **both** `PE_MP.init({relay:true})` then `snapshotApply(0, epoch 1, firstTurn)` (the host applies its own snapshot too, so both continue from identical normalised state) -> `LT = seat`, selection cleared, camera on the own Town Center, banner/overlays off.
5. **Play**: `PE_MP.frame` runs fixed 50 ms steps only when the turn is available; each turn's payload goes out as a TURN frame (with the pending state hash), TURNS records go into `PE_MP.turns`. Orders go through `PE_MPUI.cmd` (coalesced per tap, ids not objects) and only execute when the turn is applied on both clients. If a turn is late the sim waits ("Waiting for the slower device..." after 1.5 s) while drawing continues. When behind (slow device, return from background) the runner executes buffered turns beyond real time within a 12 ms per frame budget (`PE_MP.stats.fast`).
6. **Reconnect**: socket close -> exponential backoff 0.4 s doubling to 8 s with jitter -> `ack` = last applied turn -> `welcome.expect` -> the **identical cached TURN frames** from `expect` are resent (never merged: PROTOCOL.md section 5). Banner "Reconnecting... you will forfeit in N s" (own drop, N from `graceMs`, default 60 s, relay value used when `welcome.graceMs` exists) and "Your opponent is away: N s" (from `peer.forfeitAt`).
7. **iOS lifecycle**: `visibilitychange hidden` / `pagehide` close the socket on purpose (the relay then starts the grace period instead of reporting a stalled seat); on return `connect()` again, the relay replays the turns we missed and the runner catches up ("Catching up..."). `online` forces a fresh socket (Wi-Fi to cellular), `offline` shows the banner. *A full page reload (the system killed the web view) cannot rejoin yet (no state): the player forfeits after the grace period.* A checkpoint resync on long absence needs a client-requested snapshot in the relay (only desync/log_gap snapshots exist): until then the replay is the catch-up (about 24x real time).
8. **Desync**: relay `desync` -> `snapshot_req reason:desync` to the host -> host holds at a turn boundary, sends SNAPSHOT(turn), applies it itself; the guest loads it, epoch +1; both continue.
9. **End**: the mp `end()` (mp.js) reports the winner seat; each client sends `end {winner, hash}` once (the relay agent requires both to agree), shows Victory / Defeat / the reason, **Back to menu** reloads to the title. Resign = the `resign` command (applied by the sim on both). Leave = resign then menu.

## Debug overlay and metrics
`?mpdebug` shows (bottom left): turn, input delay (turns and ms), stall, frame p50/p95/p99, **sim tick** p50/p95/max (the lockstep tick: turn apply + `update()`; separate from the render time), RTT, WebSocket messages and KB in/out, desyncs, reconnects, resent frames, snapshots, JS heap (`performance.memory` where available; Safari has none: 0), duration, seat. Rings of 512 samples: bounded memory. `PE_MPSTAT.snapshot()` returns the same numbers (tests).
At match end one event `PET.ev('mp_match_end', {...})` (anonymous; blocked by PE_NOTEL in tests): `win, why(0 normal,1 resign,2 forfeit), dur, f95, t95, r50, r95, dl, kb, ds, rc, bg, mem` as bucket indexes (edges in `mpstat.js`: duration minutes 2,5,10,20,30,60,120; frame p95 ms 20,34,50,80,120; tick p95 ms 1,2,4,8,16,33; rtt p50 30,60,100,150,250,400; rtt p95 60,120,200,300,500,1000; delay turns 0..8; KB 50,200,500,1000,2000,5000; heap MB 50,100,150,250,400). No room code, token, device id or text. The stats Worker allowlist may reject an unknown event name: nothing is deployed from here; add `mp_match_end` to its allowlist when the owner deploys.

## Not in multiplayer v1
Walls, gates, stakes, ram boarding, Market (not in the snapshot), sheep, joystick-driven units (camera only), Shift-queued orders (plain order), render interpolation (units move at 20 Hz steps as in single-player; the update split of ARCH item 11 is not done), a real "Rejoin after the app was killed". See CLIENT_TEAM_ROUTING.md "Open items" for the seat asymmetries of a few sim rules.

## What is verified
Filled in by the last run of `tests/test_mp_client.py` (see the commit message and tests/mp/RESULTS.md). Everything is headless Playwright (WebKit, Chromium) against `wrangler dev --local`; **no iPhone has run this code**.
