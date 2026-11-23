# Client team routing (LT): checklist of the hard-coded team-0 sites

`LT` = the local team (0 in single-player and for the host, 1 for the guest), `ET` = the other team. Only UI, input, presentation and render read it; the sim never does (the sim is the same code on both clients, a seat acts through `PE_MP.cmd`). Generated from `ios/WebGame/index.html` at bafca2ed by a grep of `team===0/1`, `selUnits(0)`, `res[0]`, `AGE[0]`, `pay(0,`, `canAfford(0,`, `civ(0,`, ... (line numbers are of that file before the change; the transform is `mp client: LT/ET`).

## Summary

| class | status | sites |
|---|---|---|
| AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) | 15 |
| UI: command panel, HUD, hotkeys | LT/ET (done) | 46 |
| UI: input, orders, placement | LT/ET (done) | 60 |
| campaign / roam (not in mp) | LEFT (not a player-facing path in mp) | 25 |
| definition / init | LEFT (not a player-facing path in mp) | 1 |
| other | LEFT (not a player-facing path in mp) | 3 |
| render / fog / banners / minimap | LT/ET (done) | 15 |
| sim code (feedback or AI/asymmetry) | LT/ET (done) | 38 |
| sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) | 28 |
| tutorial (not in mp) | LEFT (not a player-facing path in mp) | 11 |
| update(): camera, panel refresh | LT/ET (done) | 5 |

## Rules used

* **UI / input / panel / HUD / render**: `LT` / `ET`. Mechanical regex per zone, reviewed by diff (175 lines changed).
* **Sim code with presentation side effects** (toast, sfx, shake, floating text, ping): `LT` only where the gated branch draws no RNG and writes nothing the sim reads back. The one place that did (`Math.random()<0.45` for damage numbers, `(t.team===0||fromTeam===0)&&Math.random()`) now draws for every hit and filters afterwards, so the RNG call count never depends on the seat.
* **Sim asymmetries between player and AI** (left alone, identical on both clients, so no desync; unfair-but-symmetric-by-seat items listed in "Open items"): `leash` (4.5 vs 9), idle seek radius (4.2 vs 6.5), `ramTarget`, treb auto-aim, alerts / sally by team 1, `LV.gather`.
* `canGround` split: `canGroundT` is team-neutral (used by the `ground` command for either seat), `canGround` adds `team===LT` for the UI.
* `end(win)` / `checkEnd` are untouched: the mp `end()` (mp.js) reports a winner SEAT, the result screen compares it with `LT`.

## Command routing (every player order path; ids, never objects)

| path | how |
|---|---|
| move / formation | `orderMove` first line: `MPC("move",{form,x,y,ids})` |
| attack unit / building | `tap`: `MPC("attack",...)`; focus (tower/TC): `MPC("focus",...)` |
| gather resource / farm | `MPC("gather",{res:index})`; a farm is its building id negated (mp.js) |
| build | `tryPlace` -> `PE_MPUI.place` -> `build` per footprint (a group farm tap = one build per field with one villager each); helping an unfinished building = `repair` (mp.js assigns the build) |
| train / research / repeat / cancel | `tryQueue` (affordability toast first, then `queue`), `setRepeat`, `cancelQueued` |
| age up | `tryAge` -> `age` (also the Imperial age) |
| garrison / ungarrison / stance | `garrisonVillagers`, `ungarrison`, `setStance` guards |
| rally | `tap`: `rally` (resource index or point) |
| delete | `requestBuildingRemoval`, `delSel` -> `del` |
| repair | `repairTap`, `callRepairers` -> `repair` |
| ground attack | `attackGround` -> `ground` |
| attack-move | the army button / key -> `amove` |
| resign / leave | pause menu: `PE_MPUI.resign()` -> `resign` command; Leave = resign, then back to the menu once the result arrives |

The guard form is `MPC(name,payload)` = `PE_MPUI.cmd`: it returns true (and queues `PE_MP.cmd`, coalescing the ids of one tap) only when `PE_MP.on` and **not inside the sim step** (`PE_MP.inSim`), so the same mutators run unchanged when the sim applies a command, and in single-player the guard is false.

### Not available in multiplayer v1 (toast "Not available in multiplayer yet" or hidden)

walls / gates / stakes placement, ram boarding and crew, Market trading (`MKT` is not in the snapshot yet), sheep leading, the virtual joystick driving units (camera only), Shift-queued orders (a plain order), roam/campaign features, knight charge / hero abilities / monk heal.

### Open items

* seat asymmetries listed above (the guest is treated as the "AI side" by a few sim rules: idle seek radius 6.5, leash 9, hold-position alerts); both clients agree, but the guest has slightly different auto-aggro than the host. Symmetrising them under `PE_MP.on` changes the recorded replay hashes: decision for the sync agent.
* other `ios/WebGame/*.js` with team-0 assumptions (imperial.js 7 sites, ships.js, scout.js, monk.js, attack.js, repair.js): Imperial age UI is routed through `age`, the rest are roam/camp features.

## Sites (file:line before the change)

| line | class | status |
|---|---|---|
| index.html:620 | definition / init | LEFT (not a player-facing path in mp) |
| index.html:1356 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1360 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1514 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:1542 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1721 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1724 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1775 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1779 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1798 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1801 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1802 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1806 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:1807 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2085 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2088 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2094 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2115 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2136 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2137 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2159 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2167 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2172 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2185 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2189 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2194 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2198 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2201 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2204 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2206 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2222 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2225 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2228 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2229 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2281 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2316 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2326 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2332 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2353 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2409 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2472 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2536 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2557 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2593 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2607 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2611 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2616 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2621 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2627 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2635 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2637 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2643 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2717 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2720 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2722 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2726 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2727 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2728 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2730 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2731 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2732 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2744 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2755 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2789 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2825 | sim code (feedback or AI/asymmetry) | sim: LEFT (shared by both clients; see notes) |
| index.html:2871 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2889 | sim code (feedback or AI/asymmetry) | LT/ET (done) |
| index.html:2905 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2913 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2918 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2921 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2923 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2924 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2927 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2933 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2940 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2948 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2973 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2976 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2983 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2984 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:2985 | AI (aiThink: off in mp) | sim: LEFT (shared by both clients; see notes) |
| index.html:3001 | UI: input, orders, placement | LT/ET (done) |
| index.html:3003 | UI: input, orders, placement | LT/ET (done) |
| index.html:3007 | UI: input, orders, placement | LT/ET (done) |
| index.html:3013 | UI: input, orders, placement | LT/ET (done) |
| index.html:3015 | UI: input, orders, placement | LT/ET (done) |
| index.html:3041 | UI: input, orders, placement | LT/ET (done) |
| index.html:3042 | UI: input, orders, placement | LT/ET (done) |
| index.html:3060 | UI: input, orders, placement | LT/ET (done) |
| index.html:3066 | UI: input, orders, placement | LT/ET (done) |
| index.html:3087 | UI: input, orders, placement | LT/ET (done) |
| index.html:3088 | UI: input, orders, placement | LT/ET (done) |
| index.html:3090 | UI: input, orders, placement | LT/ET (done) |
| index.html:3098 | UI: input, orders, placement | LT/ET (done) |
| index.html:3103 | UI: input, orders, placement | LT/ET (done) |
| index.html:3108 | UI: input, orders, placement | LT/ET (done) |
| index.html:3122 | UI: input, orders, placement | LT/ET (done) |
| index.html:3124 | UI: input, orders, placement | LT/ET (done) |
| index.html:3138 | UI: input, orders, placement | LT/ET (done) |
| index.html:3149 | UI: input, orders, placement | LT/ET (done) |
| index.html:3154 | UI: input, orders, placement | LT/ET (done) |
| index.html:3175 | UI: input, orders, placement | LT/ET (done) |
| index.html:3177 | UI: input, orders, placement | LT/ET (done) |
| index.html:3181 | UI: input, orders, placement | LT/ET (done) |
| index.html:3185 | UI: input, orders, placement | LT/ET (done) |
| index.html:3191 | UI: input, orders, placement | LT/ET (done) |
| index.html:3196 | UI: input, orders, placement | LT/ET (done) |
| index.html:3197 | UI: input, orders, placement | LT/ET (done) |
| index.html:3198 | UI: input, orders, placement | LT/ET (done) |
| index.html:3201 | UI: input, orders, placement | LT/ET (done) |
| index.html:3202 | UI: input, orders, placement | LT/ET (done) |
| index.html:3211 | UI: input, orders, placement | LT/ET (done) |
| index.html:3212 | UI: input, orders, placement | LT/ET (done) |
| index.html:3220 | UI: input, orders, placement | LT/ET (done) |
| index.html:3228 | UI: input, orders, placement | LT/ET (done) |
| index.html:3230 | UI: input, orders, placement | LT/ET (done) |
| index.html:3234 | UI: input, orders, placement | LT/ET (done) |
| index.html:3246 | UI: input, orders, placement | LT/ET (done) |
| index.html:3248 | UI: input, orders, placement | LT/ET (done) |
| index.html:3252 | UI: input, orders, placement | LT/ET (done) |
| index.html:3253 | UI: input, orders, placement | LT/ET (done) |
| index.html:3254 | UI: input, orders, placement | LT/ET (done) |
| index.html:3255 | UI: input, orders, placement | LT/ET (done) |
| index.html:3256 | UI: input, orders, placement | LT/ET (done) |
| index.html:3257 | UI: input, orders, placement | LT/ET (done) |
| index.html:3261 | UI: input, orders, placement | LT/ET (done) |
| index.html:3262 | UI: input, orders, placement | LT/ET (done) |
| index.html:3268 | UI: input, orders, placement | LT/ET (done) |
| index.html:3277 | UI: input, orders, placement | LT/ET (done) |
| index.html:3279 | UI: input, orders, placement | LT/ET (done) |
| index.html:3283 | UI: input, orders, placement | LT/ET (done) |
| index.html:3291 | UI: input, orders, placement | LT/ET (done) |
| index.html:3295 | UI: input, orders, placement | LT/ET (done) |
| index.html:3299 | UI: input, orders, placement | LT/ET (done) |
| index.html:3302 | UI: input, orders, placement | LT/ET (done) |
| index.html:3309 | UI: input, orders, placement | LT/ET (done) |
| index.html:3314 | UI: input, orders, placement | LT/ET (done) |
| index.html:3317 | UI: input, orders, placement | LT/ET (done) |
| index.html:3324 | UI: input, orders, placement | LT/ET (done) |
| index.html:3383 | UI: input, orders, placement | LT/ET (done) |
| index.html:3389 | UI: input, orders, placement | LT/ET (done) |
| index.html:3540 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3549 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3553 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3556 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3560 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3565 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3566 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3592 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3610 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3611 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3651 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3663 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3682 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3688 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3707 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3708 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3711 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3712 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3714 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3715 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3717 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3719 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3724 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3730 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3732 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3735 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3761 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3764 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3777 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3783 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3811 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3812 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3818 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3819 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3821 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3827 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3831 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3860 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3873 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3880 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3883 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3890 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3933 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3938 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3949 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:3992 | UI: command panel, HUD, hotkeys | LT/ET (done) |
| index.html:5043 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5056 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5068 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5072 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5073 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5462 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5763 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5765 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5832 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5991 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5992 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5993 | render / fog / banners / minimap | LT/ET (done) |
| index.html:5994 | render / fog / banners / minimap | LT/ET (done) |
| index.html:6001 | render / fog / banners / minimap | LT/ET (done) |
| index.html:6008 | render / fog / banners / minimap | LT/ET (done) |
| index.html:6060 | update(): camera, panel refresh | LT/ET (done) |
| index.html:6115 | update(): camera, panel refresh | LT/ET (done) |
| index.html:6117 | update(): camera, panel refresh | LT/ET (done) |
| index.html:6153 | update(): camera, panel refresh | LT/ET (done) |
| index.html:6159 | update(): camera, panel refresh | LT/ET (done) |
| index.html:6290 | other | LEFT (not a player-facing path in mp) |
| index.html:6348 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6441 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6442 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6443 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6463 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6534 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6550 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6554 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6676 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6925 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6938 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6957 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:6978 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7071 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7077 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7081 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7173 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7222 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7245 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7246 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7255 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7272 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7273 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7283 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7289 | campaign / roam (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7350 | other | LEFT (not a player-facing path in mp) |
| index.html:7396 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7397 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7398 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7399 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7400 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7401 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7405 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7413 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7463 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7464 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7469 | tutorial (not in mp) | LEFT (not a player-facing path in mp) |
| index.html:7537 | other | LEFT (not a player-facing path in mp) |
