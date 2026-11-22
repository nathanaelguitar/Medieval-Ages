# SaveV1: save / load of a running skirmish

Phase 1, first deliverable of the open-world update: a versioned, explicit JSON snapshot of the RTS world with `serialize()` and
`hydrate()`. Code: `ios/WebGame/save.js` (plain classic script, `window.PE_SAVE`). Tests: `tests/test_save.py`.

`index.html` loads it with one `<script src="save.js"></script>` line after the other plain script tags (the file reaches the game's
global bindings at call time, so its position relative to the game script does not matter). Nothing is wired into the game loop: there is
no autosave timer and no Continue card.

## API

| Call | Result |
| --- | --- |
| `PE_SAVE.serialize()` | SaveV1 snapshot object (plain JSON, no cycles), or `null` and `PE_SAVE.lastReason` |
| `PE_SAVE.hydrate(snap, {paused:true, gate:false, audio:false, skipValidate:false})` | `{ok:true, units, buildings, resources, arrows, time}` or `{ok:false, reason}`. Never throws; all or nothing |
| `PE_SAVE.validate(snap)` | `null` or a reason (version, kind, map size, checksum, ids, references, ranges) |
| `PE_SAVE.autosave(slot?)` | `{ok, bytes}` or `{ok:false, reason}`; writes localStorage `pe_save_v1` (slot `s` -> `pe_save_v1:s`) |
| `PE_SAVE.load(slot?)` | the stored snapshot (validated) or `null`; falls back to the previous good save |
| `PE_SAVE.has(slot?)`, `PE_SAVE.clear(slot?)` | exists / remove |
| `PE_SAVE.summary(snapOrSlot?)` | `{civ, foe, age, mins, units, savedAt, level}` for a Continue card; the stored one is a few hundred bytes in `pe_save_v1:sum`, no parse of the big save |
| `PE_SAVE.pack(snap)` / `unpack(s)` | async gzip + base64 (`z:` prefix; `j:` plain JSON when CompressionStream is missing), for upload |
| `PE_SAVE.audit()` | fields that exist on live entities but are in neither the save nor the drop table (must be empty) |
| `PE_SAVE.resetTransient()` | clears renderer-only world state (particles, blood stains, corpses, floating text, projectile trails) |
| `PE_SAVE.onHydrate(fn)` | reset hook: `fn(snapshot)` runs after a successful hydrate (UI refresh, Phase 3 overworld state, ...) |

`serialize()` refuses, returning `null` with a reason: a campaign mission (`CAMP` set), a finished match (`over`), a match that has not
started, a running tutorial, or an engine that is not loaded. v1 is skirmish only.

`hydrate()` does the following, in this order, and none of it calls the title or start flow:

1. `validate()`: nothing is touched until the snapshot passes (version, kind, map size, FNV-1a checksum, entity ranges, unique ids, every
   reference resolves).
2. Captures a rollback copy of the whole world. Any exception during the rebuild restores it (tested: a constructor that throws on the 5th
   building leaves the world exactly as it was).
3. Replaces `Math.random` with a constant for the duration of the rebuild (the constructors call `rnd()`), so hydrating does not consume the
   game's random stream.
4. Clears the world, sets the civs (`setCivs`: team colours, banners), level (`LV`), ages, treasury, clock, AI timers.
5. Terrain planes byte for byte, then `rebuildVH()`.
6. Resources, then buildings (via `mkBuilding`, while `units` is empty so no unit is nudged off a footprint), then units (via `mkUnit`), then
   arrows. Every field in the snapshot is written over what the constructor made; constructor-only defaults the snapshot did not carry are
   removed. References are resolved by id in a second pass.
7. Derived structures (below), UI continuity (selection, control groups, camera), `started = true`, `over = false`, start overlay hidden,
   `setPaused(true, true)` (paused, no menu card), `refreshPanel(true)`, `PELoad.warm()` (queues the sprite sets the hydrated units draw
   with). `{gate:true}` also shows the loading card until they are in (tested: it closes). `{audio:true}` does what the Begin handler does
   (`initAudio(); acResume(); initMusic(); loadBank('sfx'|'voice'|'voice_sco'|'voice_<civ>')`); the engine starts audio nowhere else and the
   browser needs a user gesture for it, so a Continue button's click handler must pass it (or call those itself, then `setPaused(false)`).
   `setPaused(false)` alone resumes an AudioContext that exists (`acResume`) but never creates one.

## Schema

```
{ v: 1, kind: "skirmish", check: "<fnv1a hex of the JSON of everything above this key>",
  meta: { game: window.OE_VERSION|null, savedAt: ms, civ:[a,b], col:["blue","red"], level, age:[2|3,2|3],
          res:[{w,f,g,s},{w,f,g,s}], popCap:[n,n], time, uid, map: 56, ai:{t,wave,next,siegeOn?},
          rng:{algo:null, seed:null, state:null},        // reserved, see Known gaps
          unclassified:[...], warnings?:[...] },
  terrain: { tiles, decor, waterD, elev, grid, tileCol, palette },
  resources: [ {...} ], buildings: [ {...} ], units: [ {...} ], arrows: [ {...} ],
  ghosts: [ {...} ],                                     // dead things that something still points at
  fog: null | { n, exp },                               // null in a skirmish today
  ui: { selection:[{u:id}|{b:id}], groups:{n:[ids]}, cam:{x,y,zoom} } }
```

* **Byte planes** (`tiles decor waterD elev grid tileCol fog.exp`) are `{n, e:"rle"|"raw", d:base64}`: run-length pairs `(run<=255, value)`
  or the raw bytes, whichever is smaller. `tileCol` (CSS colour strings) is palette-indexed: `palette` holds the distinct colours,
  `tileCol` the per-tile index (255 = none). `vhCache` (hill surface) is derived, not stored.
* **References.** Anywhere a field holds an entity, it is stored as a tagged id, never an object:
  `{"@u":id}` unit, `{"@b":id}` building (farms included), `{"@r":i}` resource by index into `resources` (resources have no ids; the array is saved
  whole, dead ones included, so indices are stable), `{"@g":i}` a ghost, `{"@s":[...]}` a Set, `{"@f":"nan"|"inf"|"-inf"}` a non-finite number.
  Plain objects and arrays inside (orders, queued orders, paths, rally flags, queue items) are written as is. Keys starting with `_` are UI/render
  caches and are never written (a queue item's `_w`, a unit's `_dir`).
* **Ghosts.** An order can point at something that has since died and been filtered out of the world arrays (`order.target`, an arrow's
  `src`, `lastTask.res` of a felled tree). Those become small stand-ins `{kind, id, team, type, x, y, hp:0, dead:true, ...}` listed in
  `ghosts`, so `target.dead` and `DEFS[src.type]` keep working after a load.
* Dead entities (`dead:true`, not yet swept) are not saved; arrows that are dead are not saved.
* The snapshot is exact: doubles round-trip through `JSON.stringify` unchanged, so positions are identical, not merely within 1e-6.

### Unit (`units[]`, array order is the engine's iteration order and is kept)

| Fields | Meaning |
| --- | --- |
| `id team type x y hp maxhp` | identity, side (0 you, 1 AI), `DEFS` key, position in tiles, health |
| `order` | current order, a plain object keyed by `type`: `idle move{wp} amove{x,y,tgt} attack{target,auto,ax,ay,sally} gather{res,kind,ctype,phase,nearT,noPath,noDrop,skip,dskip} build{b} garrison{building} board{ram} drive agnd{x,y,pt}`; entity fields are references |
| `oq` | Shift-queued orders after the current one: `{t:'move',x,y}`, `{t:'gather',r}`, `{t:'build',b}`, `{t:'attack',e}` |
| `lastTask lastRes gres wallQ` | what a villager resumes after a garrison / the last resource worked; wall crew list |
| `path pi dx dy nT stuck retries stuckIn sax say lx ly` | planned route (array of `[x,y]`), index, goal, re-path timers, stuck detection |
| `cd fire engaged swung stillT acqT myHitT fleeT` | combat timers (absolute game seconds or countdowns), see `combat()` in the engine |
| `carry gt workT workAt workClip workAlt` | gathered load, gather tick, work animation timing |
| `garrisoned garrison gcap` | the holder (building or ram) a unit is inside; a ram's passengers and capacity |
| `moving face anim sex hd foe` | stance for the renderer that the engine also reads (`moving`), facing (`face`), animation phase, villager sex, heading, current opponent |
| `dism disHd remT` | mounted shooter dismounted / heading / remount timer |
| `runD chargeT elevT stakeT` | knight charge distance and recharge, elevation and archer-stake timers |
| `scoutBack` | AI hobelar scouting state |
| `tp ammo noAmmoT` | the siege engines' delayed shot `{t,x,y,b}` (release time, scattered-aim point, `b` = the targeted building, a ref saved like `order.target`), trebuchet ammo |
| `acq hold leash stance steer steerT detour jstuck` | leash / stance / joystick steering |
| `cong fat mor rout sallyT spd atk mounted nat tag hero leader captured name route fi` | campaign-only; carried so adding campaigns does not change the schema |

### Building (`buildings[]`)

| Fields | Meaning |
| --- | --- |
| `id team type tx ty size hh cx cy hp maxhp` | identity, footprint, hit points |
| `done progress paidCost` | construction state and the cost held back for a site |
| `queue` | production queue, `{type, t, total, hold?}`; `type:'age'` is the Castle Age research |
| `rally rallyRes` | rally flag `{x,y}` and flagged resource (a reference) |
| `garrison gcap` | units inside (references) and capacity |
| `focus alertT cd seen` | tower/castle focus target, alert and arrow timers, enemy building seen under fog |
| `dustT smk` | site-dust and damage-smoke timers: cosmetic, but each draws from `Math.random` when it fires, so they are saved to keep the random stream aligned (found by the test: with `dustT` dropped, a loaded world drew a different number of randoms on its first tick) |
| `myHitT` | the game time the player last hit this building (damage() stamps it on any target; units carry it too, listed above): saved so a loaded game keeps the same health-bar state |
| `gx gy amt` | farm food |
| `axis axisHint scenery hold leash name` | gate axis, campaign extras |

### Resource (`resources[]`, includes wild animals)

`kind tx ty gx gy amt dead`; animals add `animal amt0 hx hy wt wax way face flee fx fy hp maxhp bite hd vT cryT foe slain owner goal`
(herd wander timers, boar target, sheep ownership and goal).

### Arrow (`arrows[]`: arrows, bolts, stones, cannon balls, hand-cannon shots in flight)

`kind x y px py tx ty ux uy L target src sp dmg team life trav h0 h1 arc R lane rem hit` (`hit` is a Set of units already struck).

### Dropped (renderer-only, rebuilt or defaulted)

Unit: `flash drove lpx lpy` and every `_x` cache (`_dir _hold _lastF _wf _dirT0`). Building: `flash popT sailT sailV sailA gateOpen`
(`gateOpen` is recomputed by the next `update()`). Resource: `flash mv`. Arrow: `trail` (reset to `[]`). World: `parts texts stains corpses`
(blood, sparks, dust, floating text, bodies), `motes`, bird flocks.

## Derived state rebuilt on hydrate

Searched for every cache keyed off units, buildings or resources:

| Structure | How it is rebuilt |
| --- | --- |
| `grid` (walkable/buildable bytes) | saved exactly. `mkBuilding` paints footprints (`gridBlock`) while rebuilding and the saved bytes are written over the result last, so ore tiles, farms and stakes (value 2) are exact |
| `resMap` (tile -> resource) | every non-animal, non-dead resource at `ty*MAP+tx` (animals never claim a tile) |
| `gateAt` (tile -> team) and `stakeAt` (tile -> Archer Stakes building) | by `mkBuilding` (`gateBlock` / `gridBlock`); checked equal to the source world by the test |
| `vhCache` hill surface | `rebuildVH()` from `elev` |
| `popCap` | `recalcPop()` (derived, capped at 60), then the saved value is restored: a debug/test world may have raised it |
| `uid` | restored; the engine's id counter for units and buildings |
| `ptc`, `etc` (top-level shortcuts to each side's Town Center, read by `applyLevel` only; `aiThink` has its own locals) | repointed with `buildings.find`, and part of the rollback |
| `ai` (`t wave next siegeOn`), `LV` | saved; `LV = LEVELS[level-1]`; the pause-menu level label is rewritten |
| team colours, banners, `TEAMC/TEAMR/...` | `setCivs(civ0, civ1)` |
| `FOG` | `fogInit([])`, `FOG.exp` restored, `fogUpdate()` recomputes `vis` and the fog canvas, and refreshes `b.seen`. Null in a skirmish today |
| unit `garrisoned` / building and ram `garrison[]` | both directions are saved and written back; the test checks equality |
| `selection`, control `groups`, camera | saved as ids / numbers, restored; `refreshPanel(true)` rebuilds the command panel |
| `ageBusy`, `companies()`, `popOf`, `idleOf`, `myVills`, ... | pure functions over the world, nothing to rebuild |
| minimap | `renderMM()` redraws from live state every frame in a skirmish; the baked `campMM` is campaign-only |
| terrain drawing | straight from `tiles / tileCol / decor / waterD / elev` every frame; `groundPats` and the hill atlas are texture caches independent of the world |
| sprite frames, tint patches, `PRELOADED`, `u._hold` | renderer caches; `PELoad.warm()` asks for the sets the hydrated units use |
| HUD (`hudC`), command panel signature, `prodSig` | diffed against the world on the next frame |

Not part of the world and not touched: audio (music, voices, banks), telemetry (`PET`), `TREB/BOLT` test counters, `shownOnce` toast set,
formation mode, hit-stop and shake.

## Size

Mid-game skirmish at t = 60 s (65 units, 35 buildings, 289 resources, Castle Age, 5 queue items, 8 garrisoned): **84 KB raw JSON, 16.7 KB
gzip** (terrain 9.9 KB, units 37 KB, buildings 9.5 KB, resources 26 KB raw, ghosts 0.4 KB). `pack()` gives about 24 KB of base64 gzip.
localStorage holds the raw JSON (about 86 KB with the summary) plus the previous good copy. The cap asserted by the test is 150 KB gzip.
Resources are the biggest line because world generation draws from `Math.random`, so none of it can be regenerated from a seed.

## Autosave behaviour

`autosave()` serializes, writes the previous value of the key to `<key>:prev`, then writes the new value and `<key>:sum`. If the browser is
short of space the `:prev` copy is sacrificed first and the write retried once; if that also fails (`QuotaExceededError`) the key still holds
the last good save, because `setItem` is atomic (tested). `load()` validates (checksum included) and falls back to `:prev` when the main
key is corrupt. Every localStorage access is inside try/catch, and nothing happens when storage is unavailable.

## Known gaps

1. **`Math.random` determinism.** The engine draws from `Math.random` everywhere (`rnd()` and direct calls: AI choices, spawn jitter, animal
   wander, combat). A loaded game continues correctly but not identically to the original unless the generator is seeded; `meta.rng` is
   reserved for `{algo, seed, state}` once there is one. The test proves nothing else is hidden: both worlds, with `Math.random` replaced by
   the same LCG inside every 5 s slice, stay equal for 30 s. Cosmetic code also draws from the same stream (particles, blood, the `dustT`/`smk` timers above), which is why those timers are saved. Two non-gameplay draws sit on the same stream and must move to their own generator
   when the seeded RNG lands: (a) the **render loop** (`requestAnimationFrame` draws between simulation ticks, so a stream seeded in one call
   drifts; the test re-seeds inside every `STEP` evaluation) and (b) **audio** (`playS` takes a pitch jitter from `Math.random` only when an
   AudioContext and a decoded bank exist, so a world loaded into a page whose audio is not up yet draws fewer numbers). The test stubs
   `playS` in both pages and says why. **The 30 s lock-step result therefore holds only with `playS` and `PELoad.typeReady` stubbed in both pages** (the call-by-call `Math.random` log of test b3 is run the same way).
2. **Sprite readiness gate.** A trained unit waits in its building until its sprite set is loaded, for at most 6 s (`PELoad.typeReady`,
   `q.hold`). That makes production output depend on how much of the art has loaded, which differs between a long-running page and a
   freshly hydrated one. The test stubs `typeReady` for the equality check and reports the divergence you get with the real gate (a delayed or
   reordered spawn, nothing lost). `hydrate({gate:true})` loads the sets first.
3. **Campaign missions are refused** in v1 (`CAMP`, the mission script state `CAMP.M`, `once()` flags, heroes, morale, `campMM`, difficulty
   scaling). The campaign-only unit fields are already in the allow-list so the schema will not change; the mission state is what is missing.
4. **Audio and animation state.** Music, voices and in-flight sounds are not saved. Animation phase (`anim`), facing (`face`), unit heading
   (`hd`, though the renderer re-derives it every frame) and the smoke / site-dust timers (`smk`, `dustT`) are saved; hit flashes, sparks,
   blood stains, corpses, floating numbers, projectile trails and the mill sail angle are not. Resuming shows a clean frame.
5. **UI state** other than selection, control groups and camera is not saved: placement ghosts, armed buttons, formation mode, toast history,
   alert-horn timers, the sheep selection. A running tutorial is refused.
6. **Projectiles in flight are kept, their trail is not.** A dead unit that fired an arrow stays a ghost source; the arrow still deals its damage.
7. **Fog** is supported by the schema (`fog.exp`, `b.seen`) and tested by forcing it on, but a skirmish does not use it today. `fog.vis` is derived.
8. **`popCap`** is saved rather than recomputed so a world with a raised cap (the tests' 200) loads as it was.
9. **Audio is not started by default.** The engine creates its AudioContext only in the Begin handler. A game hydrated into a fresh page has
   none until the caller passes `{audio:true}` (inside a user gesture) or calls `initAudio()` and `loadBank()` itself.

## Phase 2: the city snapshot in Cloudflare R2

A city snapshot is the same schema with `kind:"city"` and a filtered body: the player's **buildings** (finished, with `hp`, `queue` dropped),
the **walls** among them (`palisade` with its optional `face`, `stonewall`, `gate` with its `axis`), and the **standing garrison** (the units whose `garrisoned` points at a
saved building, plus any units on the `hold` list), each with its references rewritten by the same codec; `res`, `arrows`, `fog`, `ui` and the
AI block are empty. `terrain` is either stored (about 10 KB, so the defender's AI instance and the attacker see the same ground) or replaced by
a terrain id when the open world's siege instances are generated from a seed. A city is then roughly 10 to 15 KB gzip.

* Upload: `PE_SAVE.pack(snap)` produces the `z:` string; the Worker stores it in R2 under `city/<account>/<rev>`; the checksum travels with it.
* Defender AI: the siege instance loads the snapshot through the same `validate()` + the same rebuild steps (buildings via `mkBuilding`, garrison
  via `mkUnit` + `enterGarrison`), with the city's side as team 1. A `kind` switch in `validate()` and `hydrate()` is the only change to this file;
  `hydrate()` refuses any `kind` other than the one it was taught.
* The version field is the compatibility contract: a v2 reader keeps a `migrate(v1)`; a v1 reader refuses v2 with
  `unsupported save version 2`, never half-loads it.

## Running the tests

```
rsync -a ios tests spark-ts:ma_save/        # own copy on the Spark
ssh spark-ts 'cd ~/ma_save && nice python3 tests/test_save.py'
```

Headless WebKit against `file://`, `save.js` injected with `add_script_tag`. Covers: round trip at ten checkpoints (orders, queued orders,
builders, garrisons, ram load, rally flags, production queues, unfinished buildings, fights) compared with an independent generic dump of
the live world; hydrate into a fresh page; 30 s of lock-step simulation, and a call-by-call comparison of the `Math.random` draws (with call-site stacks) between a live world and its hydrated copy; size caps; rejection of wrong-version, corrupt, truncated, dangling
and duplicate-id snapshots plus a rollback after a constructor failure; autosave quota and fallback; fog; in-flight stones, bolts and cannon
balls; Spain and England (mounted shooters that dismount); no page errors.
