# Diplomacy (roam world, slice D1)

Design: `docs/OVERWORLD_DESIGN.md` "Diplomacy". Code: `ios/WebGame/diplomacy.js` (`PE_DIPLO`), wired in `endless.js` (the button and the minimap ring), `roam.js` (save/restore, razing),
`overworld.js` (the ring on the big map). Test: `tests/test_roam_diplomacy.py`.

## What the player sees
- One small crossed-banners button on the minimap rim, top-right (the house button is top-left); 36 px touch target. Nothing else was added to the HUD.
- Tap it: a compact panel (max 280 px, scrolls) lists the realms you have found. Tap it again, tap outside, or press Escape to close.
- A realm is a baked world region (`manifest.regions`) with at least one discovered settlement. Each row: colour swatch, name, "N towns", and Enemy / Neutral / Ally.
  Your own civ's home region says "Yours" and has no toggle. With no other realm found the panel says "No other realms found yet. Explore to meet them."
- Everything starts Neutral. A first-time player never has to open this.
- The stance is saved in the roam sidecar `pe_roam_v1` (`dip`); an old save has none, so all Neutral.

## The answer table (AI realms)
Deterministic, no dice, no timers, no nagging. A realm answers Ally (the small "mutual" tick) when its region is in your civ's friendly list AND you have not razed any of its settlements.
Otherwise it stays Neutral for real and the row shows a muted "refuses". Enemy needs no answer. Neutral is always accepted.

| your civ | friendly realms (region id) |
|---|---|
| Scotland | 4 Ireland, 5 France, 7 Brittany |
| England | 2 Wales, 4 Ireland, 8 Aquitaine, 9 Burgundy, 10 Burgundian Low Countries, 15 Portugal |
| France | 3 Scotland, 6 Normandy, 7 Brittany, 8 Aquitaine, 11 Languedoc, 12 Spain, 14 Navarre |
| Spain | 5 France, 14 Navarre, 15 Portugal |

**Spain is one realm** (owner, 2026-11-21: Castile and Aragon as in 1500). The baked Aragon region (13) folds into Castile's id (12): one diplomacy row "Spain", one stance, one home territory. A Spanish player sees Aragon as "Yours" (no toggle, no garrisons, no Attack-sheet targets); every other civ meets one realm, Spain. Navarre (14, annexed 1512) and Portugal (15) stay separate. The fold is `PE_DIPLO.realmOf` (and the same map in `realm.js`); the nearest-rival computation never counts Aragon for a Spanish home. Catalonia and Valencia are not separate baked regions.

Every other region (Holy Roman Empire, Italian States, ...) refuses. Razing a realm building flagged with its region (`b.realm`, a future siege slice) calls `PE_DIPLO.noteRaze(regionId)` and that realm refuses from then on.

## What each stance does today
| stance | effect now |
|---|---|
| Ally (realm answers) | every settlement of the realm is discovered (a disc of fog revealed around each, again after a reload); `PE_DIPLO.canTrade(id)` true; green outline on its settlements on the minimap and the big map |
| Ally (realm refuses) | nothing; effective stance Neutral; muted "refuses" |
| Neutral | nothing: no shared sight, `canTrade` false, `atWar` false |
| Enemy | `PE_DIPLO.atWar(id)` true; red ring on the realm's settlements on the minimap and the big map |
| Yours | `canTrade` true, `atWar` false |

Scenery cities are not attackable targets today, so Ally/Neutral realms already are never attacked by your units.

## Deferred
- Trade carts and cogs (they will read `canTrade`); raid targets and AI armies (they will read `atWar`, and an Enemy realm attacking you).
- AI armies that fight or co-defend: no AI realm has an army yet.
- Human players: the stance panel would list their realms and the Ally counts only when both sides set it (the same "mutual" tick).
- The AI answering by strength and distance (design note), and "Enemy by default for anyone who attacks you".
- Telling a realm when you break an alliance.
