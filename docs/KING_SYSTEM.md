# The King system (client and gameplay)

Status 2026-11-22/23. Code: `ios/WebGame/king.js` (`window.PE_KING`), small hooks in `index.html`, `save.js`, `remoteconfig.js`, `telemetry-worker/src/config.js`. Tests: `tests/unit/king.test.cjs`, `tests/test_king.py`, `tests/king_lineup.py`, runner `tests/run_king_all.sh`. Economy and ownership ledger: `docs/KING_ECONOMY.md` (another agent). Later expansion: `docs/KING_FLAGSHIP_EXPANSION.md`.

Everything is behind the remote flag **`king_system`** (default OFF; `?king` turns it on from `file://` or localhost only; `?king=all` also unlocks every item for LOOKING, dev only). With the flag off nothing here runs: a saved king is retired, the wardrobe button stays hidden, K does nothing, skirmish, campaign, roam and multiplayer are untouched (tests a.). Remote key `king_recovery_s` (default 60) is the wounded cooldown.

## 1. Audit: what already existed

| Question | Finding |
| --- | --- |
| A king, hero or commander unit? | No king. Campaign commanders exist (HYW): `campHero` / `campLeader` (index.html around 6362-6600, `HERO`, `LEADER`, fields `hero`, `leader`, `name`, `captureName`, `big`, `capture`), healing `campRegen` (0.25% maxhp/s), capture instead of death (`campCapture`), name labels `drawCampLabels`, gold box on the minimap. They are `swords` / `knight` units, only larger. The roam start unit is a Hobelar scout (`scout.js`, `u.sc`). |
| Foot sets (8 directions, idle 12 frames, walk 12, attack 10-16, death) | `man_at_arms` 144 px cell, `longsword` 144-208, `two_hander` 192-248, `halberdier` 208, `condottiero` 176, `highlander`, `berserker`, `pike`, archers; `villager_m/f` 144 (walk 12f, work clips); `monk` 160 (robed, heal clip). Cloth is recoloured at runtime from `masks/<set>_<clip>_d<n>.png` (`make_team_masks.py`): blue baked, red tinted. |
| Mounted sets | `knight`, `cavalier`, `gendarme` 300-364 px cells (idle 336), walk 24 fps; `hobelar` 280-300; `mxbow/mlong/mhc/jn` ride the hobelar's garron; `pony`. |
| Regional gendarme looks | `knight_variants.js` (`PE_KNIGHTS`): table by civ (`fra`, `esp`, `hre`, `ita`, `ger`) giving steel grade (bright, blued, polished, milan), cloth (team or a colour), plume (style and colours), semy pattern; applied only when the Gendarme set is drawn, civ taken from `TEAM_CIV[u.team]`; metal mask `masks/gendarme_metal_*` exists only for the gendarme. England, Scotland and Portugal have no variant (the knight set). |
| Weapons, shields, heraldry | Baked into the sets only (halberd heads from `polearm_heads.py`); no standalone weapon art. Heraldry as images: `img/herald_{england,lions3,france,france_lis,scotland,lion,spain,hre,italy,portugal,almoravid}.png` (163x256) used by `drawStandards`; `banner.js` is the owner's own banner (shapes, dyes, trim, `PE_BANNER`). |
| Imperial pips and variants | `imperial.js` (`PE_IMP`): `knightSet`, `pikeSet`, `badge(u,sx,sy)` after the sprite (gold pip, plume placeholder), `dAtk`, `dHp`, `spdMul`, `uname`: the precedent for per-type hooks. |
| Unit panel, selection, minimap, bars | `refreshPanel` / `unitStats`, panel title is `uname(type)` (hook added for the king), `showHP`/`drawBar`, selection ring loop, minimap dots, hotkeys (K was free). |
| AI, flee, guard, follow, escort | Monk flee (`monk.js` `fleeSpot`, `pre`), `leash`, `stance`, garrison (`enterGarrison`, `garrisonVillagers`, `releaseGarrison`, `canGarrison`), ram crew `board`. No escort or follow order for units. |
| Save | `save.js` field tables (`F.unit.save`), localStorage `pe_save_v1`, roam sidecar; `window.js` parks units of far chunks (`exportDormant`), garrisoned units follow their building. |
| Comic walk | none baked; the villager and monk walks are plain. |

**Gaps.** No crowned or regal figure in any set; no per-unit tint hook (a custom cloth colour would need a new tint key); no weapon, shield, crown or cape art; no escort AI; `banners_new.js` is not wired.

## 2. Asset strategy per slot

| Slot | Reuse (exists today) | Procedural (JS drawn, in king.js) | Needs a NEW bake later | Feasible now |
| --- | --- | --- | --- | --- |
| Body: stout (free) | `monk` set (a robed man), non-uniform scale 1.3 x 1.0, waddle (roll and bob), speed 1.3x | crown, cape, banner | 1 bake: a real overweight crowned robed king, 8 dirs x idle/walk/attack/death (about 1 day: one TRELLIS or hand model, existing human rig) | yes, honestly comic but crude |
| Body: athletic / muscular / slim | `man_at_arms` (scaled 1.0 / 1.12), `villager_m` (0.94) | none | none | yes |
| Head | the set's own head | crown (simple, royal, iron), helm glyphs (nasal, great helm, crowned helm) at the head top | per-frame head anchors for non-gendarme sets (`add_head_anchor.py`) to place overlays exactly (0.5 day) | yes (placed by a per-set constant) |
| Armour | `man_at_arms`; mounted: the Gendarme set with civ steel/cloth/plume; gilding = a colour wash clipped to the frame | gilt / lamellar-style wash (`tinted()`), pauldrons | a gilt metal grade in `make_metal_masks.py` for crisp gilding (0.5 day) | yes |
| Cloak / clothing | none | cape, robe, ermine mantle (white fur, black tails, red velvet) drawn behind and at the shoulders, in the king's colours | cloth-mask recolour for a custom cloth colour on the body (needs a tint key per colour, 0.5 day) | yes |
| Weapon | the set's own attack clip | sceptre, sword, axe, mace, spear, zweihander glyphs at the hand | a weapon overlay per attack frame, or a sword bake (1 day) | glyph only |
| Shield | none | heater, kite, arms shield with the civ's `herald_*.png` charge | shield in the arm per frame (1 day) | glyph only |
| Mount | `knight`, `hobelar`, `gendarme` (+ `pony`) | none | caparison (trapper) in blue and gold with a coat of arms, chamfron: new gendarme render pass with a cloth layer (2 days) | the horse as is |
| Banner | `img/herald_*.png`, a pole | the banner drawn behind him | none | yes |
| Squires, guards | `man_at_arms`, `arquebusier`, villager sets | none | none | NOT built: data and design only (see 5) |
| Flagship | carrack hull | none | one large hull bake (see KING_FLAGSHIP_EXPANSION.md) | no |

**Minimum new bakes for the final look:** (1) one stout crowned robed king set (free default, 8 directions), (2) a gendarme render with a cloth layer for the royal caparison, chamfron and gilt, (3) an optional high-resolution preview pass (section 11), (4) later the flagship hull. None is started.

## 3. Data model

`KING_ITEMS` (`PE_KING.ITEMS`): `id, slot, name, desc, silver (display only; 0 = free), fx (capped effects), v (how it is drawn), civ ('any' or a civ key), style, region, tier, relic, rarity, provenance, freeFor (the civ for which it is free), later (hidden)`. Slots: body, head, armor, cloak, weapon, shield, mount, banner, squires, guards. `PE_KING.IDENTITIES`: presets over the registry (`king_john`, the seven `civ_<c>` free looks, the seven `royal_<c>` top tiers, `richard`, `charlemagne`, `william`, `european_royal` (the owner's reference), `custom`). `PE_KING.LATER_IDS`: deferred archetypes. `compose(loadout, haveSet)` returns the look: `{set, sx, sy, waddle, strut, mounted, tier, variantCiv, crown, cape, banner, weapon, shield, ...}`.

Registry rules: nothing is culture-gated; any item mixes with any other (a French king in Castilian plate on an Italian charger composes, test). The Gendarme variant (steel grade, cloth, plume) comes from the worn mount or armour (`variantCiv`), not from the team's civ. The set flourish (five or more worn pieces of one style = a thin accent ring) is cosmetic and adds no stat.

`pe_king` (localStorage, versioned v1): `name`, `identity`, `loadout{slot:id}`, `titles[]` (max 24), `history{battles,victories,kingdoms,relics}` (bounded), `treasury[{id,since,proof,trusted,serial}]` (CACHE), `recover{recS,recW,tot}`. `migrate()` cleans hostile or old records (unknown ids, wrong slots, numbers clamped).

## 4. The free king and the aura (tuning table, `PE_KING.K`)

King John (`DEFS.king`, `king:true`, `noAutoFight:true`): hp 130 (a man-at-arms has 95, a knight 180), attack 3, speed 2.73 (2.1 x 1.3, the speed-walk), 1 per player. He is never trained: `PE_KING.ensure()` spawns him next to the Town Center when none exists (not in campaigns, not in lockstep multiplayer, and in the roam world only after checking that no king sleeps in a parked chunk). Name from `pe_king` (default King John, free to change, 20 characters, letters and digits only, a filter hook `PE_KING.setFilter`).

| Number | Value | Why |
| --- | --- | --- |
| aura radius | 6 tiles | about a small army's width: he must stand in the fight to help it, which is the risk |
| aura attack | +10% | noticeable, far below a knight charge or an age |
| aura speed | +5% | a pursuit edge, not a free retreat |
| garrisoned | half strength (+5% / +2%) around the building | safe play costs strength |
| who | soldiers only (not villagers, monks, siege engines, ships, animals, other kings) | gatherers are not buffed; a king never buffs himself |
| stacking | none: the strongest single source wins | two kings or future sources never add |
| recompute | every 0.25 s of sim time, integer percent, written to `u._kA` / `u._kS` | cheap and deterministic; read in `uatk()` and `uspd()` (one property test each) |
| flee | an idle king steps 5 tiles away from a foe within 4.5 tiles (a `move` order, never a garrison, never when ordered) | vulnerable support unit |
| enemy pull | an enemy measures a king as 20% closer (`acquire`, squared 0.64) | protecting him matters, modest |
| `kingDeathLoses` | false | skirmish and campaign keep their win/lose rules; a later mode may set it |

Hooks in index.html (all `window.PE_KING`-guarded or keyed on `u.king`): `DEFS.king`, `DIR_UNIT.king`, `dirSet`, `uatk`, `uspd`, `updUnit` idle case, `damage` (return fire excludes him, armour multiplier `kdef`), `kill` (wound, never die), `acquire` (pull), `canGarrison`, `update` (`PE_KING.tick`), `drawUnit` (the king's own draw), panel title and stats, key K, `hud` (the recovering label), pause menu button `pmKing`.

## 5. Gear, caps, followers

Effects are small and capped per stat over the whole loadout (`K.cap`): hp +25%, speed +25%, armour +20% (damage taken multiplier), attack +6 points (3 to 9, a man-at-arms), aura +5 points and +2 tiles. The best item of every slot together cannot pass these (unit test), so the king stays a support unit; the look never changes balance beyond the capped effects. The aura of the free king is never removed.
Squires and guards are data and cosmetics in this slice (`v.n`); the escort units (two small followers using the existing infantry sets, with a follow order that does not exist in the engine yet) are NOT built: effort about 1 day (new `follow` order, cap 2 + 2, they die normally).

## 6. Garrison (owner addition)

The king garrisons ONLY by the player's order: `canGarrison` accepts him, so the existing paths work unchanged (Garrison button and tap, `garrisonVillagers`, the mp `garrison` / `ungarrison` commands). Never into a ram (`canRam` is separate). Inside: not targetable (the whole engine skips `garrisoned` units), heals 2 hp/s, the building's arrow count includes him like any garrisoned man, the aura rule is **half strength around the building** (decided and tested), Unload (`ungarrison`) releases him next to the building and selects him, a destroyed or captured building releases him alive (`releaseGarrison`). The flee behaviour never garrisons (tests). In the roam world a garrisoned king follows his building through a window shift (window.js), and `ensure()` never spawns a second king.

## 7. Defeat and recovery (owner addition)

Lethal damage calls `kill()`, which asks `PE_KING.fell(u)`: he is WOUNDED, never dead. Immediately: the aura is gone (`auraTick(true)`), he leaves the selection and waits inside his castle (else Town Center) with the label "King <name>: recovering N s", alert "Your king has fallen! He recovers in 60 s". After the cooldown he stands beside the castle at 50% hp with all gear (nothing is ever lost on defeat). K shows the timer. A second lethal blow does not restart the clock. If no castle or Town Center stands he waits for one.
Persistence (`recS` game seconds, `recW` wall-clock deadline in ms, `recT` the full length, all in the unit's saved fields and mirrored in `pe_king.recover`): **the LATER of the two counts**, but the wall term is capped at one full recovery, so a clock set forward cannot skip it (the game-time term still holds), a clock set back cannot lock him out longer than one recovery, and closing the app does not skip it. In lockstep multiplayer only the ticks count (no wall clock in the sim). For the shared world the Worker is authoritative (`/king/me` `recoverUntil`, KING_ECONOMY.md section 10): the client merges `max(local, server)` and the cloud-save restore takes the later of each deadline; an older save can never shorten it. Never sold: there is no silver path to skip, resurrect or shorten. Honest limit (same as KING_ECONOMY.md): an offline single-player player who edits both the system clock and the save can skip a local cooldown; it costs nothing.

## 8. Persistence and cloud save

`docs/CLOUD_SAVE.md` was not in the tree when this was written. `PE_KING.exportEnvelope()` / `importEnvelope()` give a plain `{kind:'pe_king', v, data, ownershipTrusted:false}` object for it. What is stored: preferences (name, loadout, identity), history counters, titles, discovery and relic rows, the recovery deadlines. Ownership truth is the ledger: `applyEntitlements(rows, proof)` replaces the treasury cache with the server's rows from `GET /king/me` and the verified token; until then the cache lets him WEAR an item offline but its numbers do not count where it matters (`trusted()`; always in lockstep multiplayer). Item ids: the registry ids are the proposal for the economy catalog (the sample `cos_*` ids in `king-worker/catalog/items.json` need mapping: open question 4).
Saves: the king is part of the normal world save (`king kdef recS recW recT` added to the unit field table; his name is the existing `name` field). Roam dormant export keeps them as plain data.

## 9. Multiplayer

The aura, armour, speed and recovery are integer or exact float ops on the same inputs (no `Math.random`, `hypot`, `sin`, `cos`, `atan2`; the flee directions are a constant table); the recovery counts the sim's fixed dt; the loadout's numbers are baked into the unit at spawn. NOT wired yet (honest): lockstep matches do not spawn kings (`ensure()` returns in mp) and the wardrobe button is hidden in mp. To enable: both clients send the capped loadout (`PE_KING.stats(loadout)` + item ids) in lobby `ready.info`, the host snapshot or the first commands spawn both kings, the king's loadout hash joins the fingerprint, and effects count only for items with a server proof. **Owner decision (recommended default):** in ranked or fair matches the king is standard (identical aura and a normalised loadout, premium items cosmetic only); in unranked matches the capped effects apply. A same-state hash check with a king present in WebKit and Chromium is pending the mp harness (the single-run determinism test is in the unit tests).

## 10. The Royal Wardrobe ("Your King", pause menu)

The king is the hero of the screen: a stage of about 58% of the height (portrait) or width (landscape), safe-area aware. Drag turns him through the 8 baked directions (one per 38 px, or the arrow buttons), tap cycles idle, walk, attack; double-tap or pinch zooms 0.7x to 2.2x. Under it: tabs (Looks, Head, Armor, Cloak, Weapon, Shield, Mount, Banner, Squires, Guards, Body, Relics), a realm filter, and a carousel of cards with price and lock badges. Selecting a card previews it LIVE through the game's own `draw()` aimed at the stage canvas (so every overlay is drawn at the preview scale on the same anchors); Equip commits what you own, Reset returns to your realm's free king. Locked items show the silver price and "not available yet"; there is no purchase flow anywhere. Free looks: the cloak and banner of YOUR civ are free (`freeFor`); the default king wears them.

## 11. Art direction, reference image, and magnification

Reference: `art/source/king/refs/decked_out_king.jpeg` (owner, internal only): a crowned steel helm, ermine-trimmed crimson mantle over gilt-etched plate with a jewelled collar, a gilded sword, a barded warhorse with a gilded chamfron and a blue and gold caparison with a crowned coat of arms, royal standards, plain steel gendarmes beside him.

| Feature in the reference | Reuse or new |
| --- | --- |
| Gendarme on a barded horse | reuse (`gendarme` set, civ steel, cloth, plume via `PE_KNIGHTS`) |
| Crowned helm | procedural `crownedhelm` overlay (gold band, fleurons) on the helm at the head anchor |
| Ermine mantle, crimson velvet | procedural: white fur collar and edges with black tails, crimson cloth behind the body |
| Gilt plate, jewelled collar | `tinted()` gold wash clipped to the frame now; a gilt metal grade in the steel recolour later |
| Sword with red scabbard | sword glyph at the hand now; a baked weapon later |
| Chamfron with a shield on the forehead, blue and gold caparison with a coat of arms | NEW (not available from the existing horse frames): needs a cloth layer render; interim: the horse as baked with the team cloth |
| Royal standards | reuse (`herald_*.png` on a pole behind him) |
| Pavilions, background | the wardrobe's castle-hall backdrop only |

MAGNIFICATION (measured by `tests/king_lineup.py`, numbers below): see the run log section at the end.

## 12. Later (deferred by the owner, 2026-11-22)

Launch scope is the seven civs we have. Kept as `later: true` registry data (hidden): Sultan (turban, kaftan, scimitar, round shield, jinete or steppe horse), Khan (fur hat, lamellar, sabre, steppe pony), Odin-inspired and Thor-inspired looks (neutral names: Allfather's Hat, Wanderer's Cloak, Allfather's Spear, Thunderer's Hammer; "inspired", never the deity), the jacked Doppelsoldner body (`two_hander` set scaled with shoulder overlay), more later (Byzantine, Mongol, Samurai: not now). Any archetype that needs new overlays or bakes waits until its civ is added. The flagship: docs/KING_FLAGSHIP_EXPANSION.md.

## 13. Tests

`node tests/unit/king.test.cjs` (pure: tuning, registry, caps, names, compose for every item, aura, garrison rule, flee, defeat and recovery, clock arithmetic, persistence, ownership cache vs proof, civ packs, mixing, determinism, flag off); `tests/test_king.py` (real game, WebKit: a-i); `tests/king_lineup.py` (screenshots); `tests/run_king_all.sh` (the one Spark lane: all of it plus test_errors, test_continue, test_save, test_imperial, test_roam_civ_picker, test_spain, test_remote_config and the unit suite).

## 14. Balance notes and open questions for the owner

1. Ranked or fair multiplayer: standard king (recommended) or capped effects for all.
2. Free civ look: the cloak and banner of your own civ are free and the king wears them by default (recommended), or King John everywhere.
3. Defeat in skirmish: wounded and back after 60 s (implemented, same as the open world) or a real defeat condition (`kingDeathLoses`).
4. Catalog item ids: adopt the registry ids in the economy catalog (recommended) or map the `cos_*` ids.
5. Escorts (squires, guards) as real units: build next (about 1 day) or keep them cosmetic.

## 15. READY TO TEST (the Spark lane was busy: the owner chose to wait)

**State of the work.** Written and verified without a browser: `ios/WebGame/king.js` (syntax), `tests/unit/king.test.cjs` (19 tests, 1,903 assertions, all pass in plain Node: tuning, registry, caps, names, compose for every item, aura, garrison rule, flee, defeat and recovery, clock arithmetic, persistence, ownership cache vs proof, civ packs, cross-culture mixing, determinism, flag off). NOT yet run in a browser: everything else. The engine hooks (`tools/king/apply_hooks.py <root>`: DEFS.king, DIR_UNIT.king, dirSet, uatk, uspd, updUnit idle, damage, kill, acquire, canGarrison, update tick, drawUnit, panel, key K, hud, the pmKing button, the save.js field list, `king_system` and `king_recovery_s` in remoteconfig.js and the Worker config) are **NOT committed**: they touch hot engine paths and have not been loaded in WebKit. They were checked only with `node --check` and an inline-script parse, and they apply cleanly to HEAD `068a65f7` (exact-string hunks, each with a match-count assertion). Without the hooks nothing loads king.js: the game is byte-identical.

**Where the verification run is.** On the Spark, tree `~/ma-king` (an older HEAD + the hooks + king.js + the tests), one `spark-claim` lane is QUEUED behind the heavy lock (log `/tmp/king_run.log`, output `/tmp/king_run`); it starts by itself when the lane frees. To start it by hand: `cd ~/ma-king && ~/bin/spark-claim -n 'medieval king' -d 'king lineup + tests + regressions' -m 6 -- nice -n 19 bash tests/run_king_all.sh /tmp/king_run > /tmp/king_run.log 2>&1`. It runs, in order: `king_lineup.py` (15 kings, wardrobe portrait and landscape at 3x dpr, a `MEASURE` line with the baked frame size per set), `test_king.py` (a to i), `node tests/unit/run_all.cjs`, then test_errors, test_continue, test_save, test_imperial, test_roam_civ_picker, test_spain, test_remote_config.

**Expected.**
- `king_lineup.py`: `/tmp/king_run/shots/king_lineup_idle.png`, `king_lineup_walk.png`, `wardrobe_{portrait,landscape}_{free,top,eur}.png`; no page errors. Baked frames (measured by `sips`): gendarme and knight idle cell 336x336 (attack 300), man-at-arms 144x144, monk 160x160. `MEASURE` should show the real figure heights (expected about 250 px for the rider and horse, about 100 px for the foot man). A 60% stage on a 3x phone is about 1,500 device px tall for a 40-62 game-px figure, so the mounted king is magnified about 3x per baked pixel and the foot king about 8x: soft, see the screenshots.
- `test_king.py`: every line PASS: a. flag off (no king, button hidden, K nothing), b. one King John (hp 130, atk 3, speed 2.73), aura +10% attack and +5% speed through `uatk()` and `uspd()` inside 6 tiles only, c. flees a foe and never garrisons, d. garrison in Town Center, tower and castle (half aura +5%, heals, Unload, ejected alive on destruction, no auto-garrison), e. defeat (aura gone at once, in the castle, back at hp 65 after 60 s with gear), f. name survives a reload, recovery survives a reload and serialize/hydrate with the wall clock far past, h. wardrobe (stage above half the height, silver cards with no purchase flow, live preview, Equip refuses premium, a free cloak equips, Reset), i. `PERF {kingDrawMs, maaDrawMs, updateMs, auraTickMs}` (expected: aura tick well under 0.5 ms, king draw under 3 ms).
- Still to write after that run: the roam-world scenario g (a window shift with a garrisoned king, no second king; use `PE_WINDOW.shiftTo` as in tests/test_ram_garrison.py), the WebKit-vs-Chromium state-hash check with a king present (mp harness `tests/mp/mp_harness.py`), a save-while-garrisoned hydrate round trip.
- Regression suite: unchanged and green (flag off by default).
- Likeliest suspects if something fails: `draw()` in a page whose Gendarme manifest is missing (`haveSet`), the `TEAM_CIV` override in `draw()`, `hdFor()` in the wardrobe (uses `dirIndex`), `ensure()` in the roam world (dormant scan), the `BLD` helper in the test (`canPlace`).

**Commit procedure once green.** `APPLY=1 tools/king/commit_king.sh "King hooks: ..."` re-applies the hooks onto the CURRENT HEAD blobs and commits through a temporary index; then replace the MAGNIFICATION line in section 11 with the measured numbers, copy the lineup to `/tmp/ow_preview/king_lineup.png` and `open -a "Google Chrome"`.

## 16. First Spark run (2026-11-23, tree of base 3982d1c8 + hooks) and what changed after it

Result: the whole existing suite passed with the hooks present and the flag off (unit suite 31 files, test_errors, test_continue, test_save, test_imperial, test_roam_civ_picker, test_spain, test_remote_config). `test_king.py` passed 67 checks (flag off no king; one King John 130/3/2.73; aura +10% and +5% through `uatk`/`uspd`, none outside or for villagers; flee without garrisoning; garrison in Town Center, tower and castle with half aura, healing, Unload and ejection on destruction; defeat wounds him, aura gone at once, castle; custom name, recovery timer and hydrate survive; wardrobe opens, stage above half the height, silver cards without a purchase flow, preview, Equip refuses premium, Reset) with perf `kingDrawMs 0.015`, `updateMs 0.10` per tick with king, aura and 40 soldiers, `auraTickMs 0.003`. Four failures, all test-side or cosmetic: (1) the recovery return test advanced only game time while the wall-clock term (by design, the later of the two) still had about 59 s: the test now moves `Date.now` forward too; (2, 3) the K key assertions (dispatched as a real KeyboardEvent now, and printing the selection); (4) the lineup's baked-frame measurement used `getImageData` on a `file://` canvas (SecurityError): it now reads the PNGs with PIL.

How it looked (honest): the seven mounted royal kings read as gendarmes on barded horses with their civ's arms banner and a crown, distinct by banner, plume and caparison. The first overlays were far too big: the crown floated about 20 game px above the head (head anchors were guesses), outlines were fat black ropes on the wardrobe stage (a game-pixel outline scaled up), the cape was a flat box, the banner and sceptre were oversized, and the free foot king (the monk set seen from behind, 160 px cell) was small and read as a monk with a banner. Fixes applied after the run: head anchors lowered to measured values (gendarme 29, knight 27, monk 23), outlines held at about 2 device px at any magnification, glyph scales cut to 0.55 to 0.8, cape narrowed to a drape. The re-run (`/tmp/king_run2` on the Spark) has not finished.
Magnified on the wardrobe stage the baked frames (336 px cell for mounted, 144 to 160 px for foot sets) are soft but acceptable for the mounted gendarme at about 3x; the foot king is too small to carry a 60% stage, so the free default king needs the NEW stout-king bake (section 2), and the optional high-resolution gendarme preview pass is the fix for a crisp hero screen.

**Re-run result (same day).** After the fixes: 45 checks pass and one fails, the K key on a recovering king, because the test pressed it while the game was paused (the page swallows every key but Tab and the menu keys while paused). The test now unpauses for the keypress; that change is not re-run. Measured baked frames (PIL, direction 2): gendarme and knight 336 px cell with a 298 px figure (alpha box 239 wide), man-at-arms 144 px cell with a 113 px figure, monk 160 px cell with a 114 px figure, gendarme walk 348 px cell with a 302 px figure. On a 3x phone in portrait the 58% stage is about 1,470 device px tall and the king fills 60% of it (about 880 px): that is 2.95x per baked pixel for the gendarme (soft, usable) and about 7.8x for a 113 px foot figure (too coarse). Perf on the re-run: king draw 0.025 ms, aura tick 0.003 ms, 0.17 ms per update tick with a king and 40 soldiers. Screenshots on the Spark: `/tmp/king_run2/shots` (lineup idle and walk, wardrobe portrait and landscape for the free, top-tier and European-royal looks).
