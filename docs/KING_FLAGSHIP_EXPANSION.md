# Royal flagship and the legendary gendarme king: LATER EXPANSION

Status: PLANNED, later (owner, 2026-11-22). Nothing here is built. The core king (docs/KING_SYSTEM.md) and multiplayer come first; this document records the owner's spec and what the core data model already leaves room for, so the expansion drops in without a rewrite.

## 1. Owner spec (in substance)

**Legendary Gendarme King.** Premium customisation can turn the king into an elite mounted warrior that reuses the regional Gendarme assets: plate armour and heraldry, barded warhorses, swords, lances, shields and helmets, royal capes, crowns and decorations, the existing mounted animations. Players may MIX equipment from different regions and periods. He keeps the leadership aura and his persistent identity. Premium gear gives modest advantages only; he stays vulnerable to a sufficiently strong force.

**Royal Flagship (silver).** Significantly larger than the galleon, ornate, royal banners, customised sails; carries the king AND his army; an elevated royal deck where the king is visibly represented; dynasty heraldry; persistent across open-world sessions; a floating royal castle.
Advantages over a galleon: more troop capacity, durability, a royal leadership bonus for nearby friendly ships, extra defence. Tradeoffs: slower, less manoeuvrable, more vulnerable to concentrated attacks. Powerful, not invincible. Free players keep viable ships. European LAND warfare stays the focus: no elaborate naval combat system.

**Ownership and destruction (this supersedes the earlier "returns repaired" note).** A permanent premium purchase. If the flagship is destroyed: (1) the king is wounded and returns to his castle under the recovery rules (docs/KING_SYSTEM.md section 7); (2) the flagship becomes TEMPORARILY UNAVAILABLE; (3) the player can REPAIR or REBUILD it with EARNED GOLD and a cooldown; (4) it never has to be re-bought with silver. Purchased equipment, ship decorations and relics stay owned. docs/KING_ECONOMY.md section 11 already specifies the server side (`item_state.availableAfter`, `repairCostGold`, `reportShipDestroyed`).

**Later monetisation (silver only, NOT now):** royal sail designs, decorative hulls and figureheads, royal cabins, historical ship appearances, royal naval banners, flagship armour and decorations. No auctions or other monetisation systems in this task.

**Integration notes.** Inspect gendarme, horse, ship, galleon and naval movement assets first; reuse; keep the JS engine; tie flagship ownership to the persistent king, the Royal Treasury and cloud saves; keep ship movement compatible with deterministic lockstep; simple mobile UI; AVOID OVERSIZED SHIP COLLISION GEOMETRY BLOCKING NARROW WATERWAYS (a smaller collision hull than the sprite); tests for naval movement, troop transport, combat, destruction, recovery and persistence.

## 2. Historical model (to verify before any public copy)

Henri Grace a Dieu ("Great Harry"), launched 1514, about 1,000 tons burthen, four masts, a heavy gun battery. Alternative: Henry V's Grace Dieu (1418). Both are inside the game's pre-1600 cutoff. docs/KING_ECONOMY.md section 11 cites a secondary source (Wikipedia) and says to re-check against a primary or museum source; this document does not add a new claim. The galleon (docs/SHIPS_GAMEPLAY.md: capacity 70, 48 m, mostly after 1600) is planned later; the flagship is larger than it. Existing hulls today: cog, caravel, carrack (manifests `cog`, `caravel`, `carrack`, `longboat`).

## 3. What the core king data model already leaves room for (implemented in king.js)

| Need | Already in the core |
| --- | --- |
| Ship as a mount | `KING_ITEMS.mount_flagship`: slot `mount`, `kind: 'ship'`, `v.pending: true` (art needs a bake), `silver` display price, `forSale` decided by the catalog. `compose()` returns `ship: true` and never tries to draw it as a horse. |
| Dynasty heraldry on sails | each civ pack carries a `herald` (img/herald_<name>.png); `banner_<civ>` items use it today on the banner; the same `h:<name>` charge feeds `PE_SAILS sailFor` later. |
| Mixed-region equipment | every item has `civ` (`any` for generic) and `style`; nothing is culture-gated; `variantCiv` is chosen by the worn mount or armour, not by the team's civ. |
| Flagship ownership rows | the treasury is a list of `{id, since, proof, trusted, serial}` rows, the same shape for relics and for the ship; `applyEntitlements(rows, proof)` is the single entry point the economy agent calls. A ship's availability (`availableAfter`, `repairCostGold`) is NOT stored in `pe_king`: it comes from `/king/me` (server) and the save keeps only a mirror. |
| Aura at sea | `benefits()` already excludes ships today; the expansion adds `kingAboard(ship)` as a second aura centre with its own table row (`aura.sea`), reusing `auraTick`. |
| Recovery coupling | `fell()` is the one place that wounds the king; the flagship sinking calls it too and starts the ship's own timer next to the king's. |
| Persistence | `pe_king` v1 has `recover` today; the ship state adds `ships: {<itemId>: {availableAfter}}` in a v2 migration (`migrate()` is versioned and drops unknown fields safely). |

## 4. Plan (not started)

1. Inspect ships.js (cap table, GUNS profile, water A*), ship_sails.js (`sailFor`), the carrack bake (`art/pipeline/bake_ship.py`, `ship_lib.py`) and the heraldry sails.
2. Fallback art for the first slice: the carrack hull scaled 1.35x with a royal sail (`PE_SAILS`), no new bake.
3. NEW BAKE (optional, later, not started): one large four-masted hull, 8 views. Pipeline: Codex reference image -> TRELLIS image-to-3D -> rig (`rig_*.py` style, sails as separate cloth objects like `ship_sail_js.py`) -> `bake_ship.py` with the existing masks (`make_team_masks.py`). Effort estimate: 2 to 3 days including sail separation and QA; GPU required, so it is a separate Spark request.
4. Gameplay row in `SHIPS`: cap above the galleon, hp above, `spd` and `turn` below a carrack, guns from the ship GUNS table (broadside + swivels, heavier), `king` passenger slot, royal bonus for friendly ships within R tiles.
5. Collision: the footprint used by water pathing is a hull of about 2 tiles wide regardless of sprite size, so narrow channels stay passable.
6. Tests: naval movement, troop transport, combat, destruction (king wounded, ship unavailable, repair with gold, no silver), recovery, persistence, lockstep hash with a flagship.

## 5. Deferred archetypes (owner re-scope, 2026-11-22)

Launch scope is the seven civs we have (Scotland, England, France, Castile, the Empire, Italy, Portugal), each from its own existing assets. The Sultan, Khan, Odin-inspired, Thor-inspired and jacked-Doppelsoldner looks stay in the registry as `later: true` data (hidden from the wardrobe and the identities) and are built only when those civs and kings are added. See docs/KING_SYSTEM.md section 12.
