# King relics, catalog v1 (2026-11-22)

Data: `king-worker/catalog/relics.json` (source of truth; this page is generated from it). Economy and ownership rules: `docs/KING_ECONOMY.md`. Prices are PROPOSALS in silver.

## Rules for every relic
- Relics are DISCOVERED at a site (ruin, monastery, abandoned castle, temple, landmark) which reveals its history, appearance and silver price, and are PURCHASED with silver only. Never gold. Owned relics live in the Royal Treasury, persist across matches and devices.
- Text always says what the game is doing: 'In the game's fiction, ... attributed in tradition to ...'. We never claim a surviving object is authentic. Where a real artifact exists (Imperial Crown of the Holy Roman Empire, Iron Crown of Lombardy, medieval ivory oliphants) the text says it is a separate object.
- Neutral legend text only: no religious claims beyond what a tradition says, no disrespect to real people. Saladin and Richard are shown with the same respect; no medical or sectarian content.
- Effects are cosmetic, or a small capped bonus (value <= cap <= 5%) that applies only outside ranked and multiplayer (`rankedEnabled:false`). Normalised per `docs/KING_SYSTEM.md` when it lands.
- `appearance.baseAsset` names are placeholders for the king doc's equipment slots (`king_sword`, `king_crown` ...); each relic is a recolour or overlay of an existing base model, so one art bake per base shape, not per relic. `artStatus: needs_art_bake` means the shop shows 'Coming soon'.
- Biome and site hints are for the open-world generator (`docs/AOE_DESIGN_REFERENCE.md`, `docs/OPEN_WORLD_DATA.md`): a relic site is a T0 to T3 set piece (camp-tier guardians for ruins and landmarks, abbey nodes for monasteries) placed deterministically from the world seed; one site per relic per world region, so players explore to find them.

## Catalog

| Relic | Slot | Tier | Silver | Supply | Site | Region hint |
|---|---|---|---|---|---|---|
| Alexander's Robe | garment | notable | 1,800 | unlimited | temple | arid plains / ruined palace terraces (Persia-Near East) |
| Caesar's Sword | weapon | prestigious | 7,500 | limited 100 | ruin | temperate Roman-era ruins, road junctions, aqueduct remains |
| Charlemagne's Crown | crown | legendary | 30,000 | UNIQUE | monastery | temperate Frankish heartland, abbey on a river |
| Constantine's Diadem | crown | prestigious | 8,500 | limited 100 | ruin | Mediterranean coast, ruined imperial city |
| Martel's Hammer | weapon | notable | 2,200 | unlimited | abandoned_castle | temperate Frankish marches, hilltop ruins |
| Saint George's Spear (Ascalon) | weapon | prestigious | 9,000 | limited 100 | monastery | temperate chapel or hill shrine; Levant/Cappadocia flavour optional |
| Roland's Horn (Olifant) | trinket | notable | 1,900 | unlimited | landmark | mountain pass (Pyrenees-like), narrow valley |
| Attila's Sword of Mars | weapon | prestigious | 8,000 | limited 100 | ruin | steppe or river-plain, burnt-out fort |
| The Sword of the Lake | weapon | legendary | 30,000 | UNIQUE | ruin | Atlantic Britain: misty lake, ruined abbey or fort |
| Hannibal's Elephant Crest | crest | notable | 1,700 | unlimited | landmark | alpine pass, dry riverbed |
| Saladin's Scimitar | weapon | prestigious | 8,500 | limited 100 | abandoned_castle | arid hill fortress, desert road |
| Richard's Crown | crown | notable | 2,500 | unlimited | abandoned_castle | temperate Angevin lands, Norman keep |
| William's Mace | weapon | notable | 2,000 | unlimited | landmark | Norman coast, hill above a battlefield |

## Catalog slot map (client vocabulary)

The client wears one item per slot, `PE_KING.SLOTS` in `ios/WebGame/king.js`: `body, head, armor, cloak, weapon, shield, mount, banner, squires, guards`. The server catalogs (`items.json`, `relics.json`) use their own slot names. `PE_KING.CATALOG_SLOT_MAP` is the only table between them; `PE_KING.CATALOG_SLOT_NONE_WHY` and the last column here give the reason for every `none`.

`tests/unit/king_slots.test.cjs` loads both real catalogs and the real table and fails if a catalog slot has no row, a map row has no catalog item, a destination is not in `SLOTS`, or an item lands in a `none` slot without a written reason. A `none` item is not dropped: it stays in the catalog and the treasury, but it is not wearable until the missing piece exists. This table maps slot vocabulary only, not item ids: a catalog item still needs its own client registry entry (or an id alias) before `equip()` can wear it; that id mapping is the open question in `docs/KING_SYSTEM.md`.

Rule: a new catalog slot is added in one place, `PE_KING.CATALOG_SLOT_MAP` in `ios/WebGame/king.js`, with its one-line reason, and the same row is mirrored here. Do not add a second translation table in the worker, the store or the client UI. A `none` row is an explicit decision, not a missing entry: the item stays purchasable and owned, but it has no drawable home until the named piece exists. We do not stretch a ship, crest or trinket onto a slot that would draw the wrong thing, and we do not add an empty wardrobe slot the player cannot fill.

| Catalog slot | Client slot | items.json | relics.json | Items and reason / what would have to exist |
|---|---|---|---|---|
| `armor` | `armor` | 2 | 0 | Gilded Plate, Tourney Harness. Drawn as a wash over the foot set or as the gendarme harness. |
| `garment` | `cloak` | 1 | 1 | Crimson Cloak, Alexander's Robe. The cloak slot draws capes, robes and mantles; the robe's `king_cloak` base is this slot. |
| `helm` | `head` | 1 | 0 | Plumed Helm. The head anchor draws crowns and helm glyphs. |
| `crown` | `head` | 0 | 3 | Charlemagne's Crown, Constantine's Diadem, Richard's Crown. The head anchor draws crowns. |
| `weapon` | `weapon` | 0 | 7 | Caesar's Sword, Martel's Hammer, Saint George's Spear, Attila's Sword, The Sword of the Lake, Saladin's Scimitar, William's Mace. Drawn as a glyph at the hand. |
| `appearance` | `none` | 1 | 0 | Legendary Gendarme: a full look across body, armour and mount, not one slot. It needs an `IDENTITIES` preset (one loadout applied by `applyIdentity`) or to be split into body/armor/mount items. |
| `crest` | `none` | 0 | 1 | Hannibal's Elephant Crest: a helmet ornament, but `head` holds one item (a crown or helm) and draws no crest overlay. It needs a separate crest layer on the head anchor, or a combined helm+crest head item. |
| `identity` | `none` | 1 | 0 | Historical identity: El Cid. Identity is a profile key into `IDENTITIES`, not a loadout slot, and `IDENTITIES` has no El Cid entry. It needs an `el_cid` preset (a whole loadout) and `applyIdentity` ownership gating for the identity item. |
| `ship` | `none` | 1 | 0 | Great Carrack (flagship). The client models the flagship as `mount_flagship` (slot `mount`, `v.pending`), but no hull is baked and `draw()` never uses `compose().ship`. It needs the hull bake and a king-aboard draw path; after that this slot maps to `mount`. |
| `ship_skin` | `none` | 2 | 0 | Flagship sail: Golden Lions; Flagship hull: Black and Gilt. No per-flagship sail or hull variant slot: `mount_flagship` would have to carry a skin choice and `PE_SAILS.sailFor` plus the hull tint would have to read it. |
| `trinket` | `none` | 0 | 1 | Roland's Horn (Olifant). No accessory slot: the client draws only a weapon glyph at the hand. A trinket needs its own worn layer (belt or neck) or a combined hand prop, plus the art (`king_horn`). |

Totals: `items.json` has 9 items (4 mapped, 5 `none`); `relics.json` has 13 items (11 mapped, 2 `none`); 22 items in all (15 mapped to a drawable client slot, 7 documented `none`). The mapping is by slot value, so `garment` follows today's two cloak/robe items; a future garment that is not a cloak needs a more specific catalog slot, or the mapping has to be revisited.

## Entries

### Alexander's Robe
- Attribution: In the game's fiction, a robe attributed in tradition to Alexander the Great.
- Flavour: A purple court robe of the eastern kings, said to have clothed a conqueror.
- Historical note: Ancient writers (e.g. Plutarch, Life of Alexander) report that Alexander adopted elements of Persian court dress; no garment survives. This item is legend, not a claim of authenticity.
- Source: Plutarch, Life of Alexander; Arrian, Anabasis (secondary reading)
- Appearance: reuse `king_cloak`, recolour royal purple + gold hem, overlay gold-thread border
- Effect: cosmetic only

### Caesar's Sword
- Attribution: In the game's fiction, a gladius attributed in tradition to Julius Caesar.
- Flavour: A short blade of the legions, kept by those who say it served a dictator.
- Historical note: Roman writers describe Caesar's campaigns and his sword Hispaniensis-style gladius is a modern term for the type; no specific sword is known. Legend only.
- Source: Suetonius, Life of Julius Caesar (general background)
- Appearance: reuse `king_sword`, recolour steel with gold pommel, overlay Roman eagle on the guard
- Effect: cosmetic only

### Charlemagne's Crown
- Attribution: In the game's fiction, a crown attributed in tradition to Charlemagne, crowned Emperor in Rome in 800. (Real crowns of the Empire, the Iron Crown of Lombardy and the Imperial Crown of the Holy Roman Empire, exist today but are separate objects, and the Imperial Crown is dated to the 10th century.)
- Flavour: The ring of gold said to have been set on a Frankish king's head on Christmas Day.
- Historical note: Charlemagne was crowned by Pope Leo III on 25 December 800. The surviving Imperial Crown is generally dated to about the 960s; this game item is legend.
- Source: Einhard, Vita Karoli Magni; Royal Frankish Annals
- Appearance: reuse `king_crown`, recolour gold with enamel plaques, overlay arched hoop and cross
- Effect: king_aura_radius_pct +3% (cap 5%), not in ranked

### Constantine's Diadem
- Attribution: In the game's fiction, a diadem attributed in tradition to Constantine the Great.
- Flavour: A band of pearls and gold from the court of the first Christian emperor.
- Historical note: Late Roman writers describe Constantine adopting the jewelled diadem as an imperial mark; no diadem survives. Legend only.
- Source: Aurelius Victor, De Caesaribus; Eutropius, Breviarium
- Appearance: reuse `king_crown`, recolour gold band, overlay pearl rows and central jewel
- Effect: cosmetic only

### Martel's Hammer
- Attribution: In the game's fiction, a hammer attributed in tradition to Charles Martel, victor of Tours in 732.
- Flavour: A heavy war-hammer of the Franks, handed down with a famous nickname.
- Historical note: His byline 'Martel' (hammer) is recorded by later medieval chroniclers; there is no evidence he carried such a weapon. Legend only.
- Source: Chronicle tradition (Fredegar continuations; later medieval sources)
- Appearance: reuse `king_mace`, recolour dark iron, overlay Frankish knotwork
- Effect: king_melee_pct +2% (cap 5%), not in ranked

### Saint George's Spear (Ascalon)
- Attribution: In the game's fiction, the lance named Ascalon, attributed in later medieval legend to Saint George.
- Flavour: A lance named for a coastal city, carried in stories of a dragon-slayer.
- Historical note: The lance is named Ascalon (after Ashkelon) in later medieval English tradition; the story of Saint George and the dragon is a medieval legend. Legend only.
- Source: The Golden Legend, Jacobus de Voragine (13th c.); Richard Johnson, Seven Champions (later tradition)
- Appearance: reuse `king_lance`, recolour pale steel, overlay red cross pennon
- Effect: cosmetic only

### Roland's Horn (Olifant)
- Attribution: In the game's fiction, the Olifant of the knight Roland.
- Flavour: An ivory war-horn blown in a mountain pass, heard, the song says, for miles.
- Historical note: The Song of Roland (c. 1100) tells of the horn Olifant at Roncevaux (778); the poem is a literary legend. Several medieval ivory horns (oliphants) survive, none tied to Roland.
- Source: La Chanson de Roland (Oxford manuscript)
- Appearance: reuse `king_horn`, recolour ivory with brass bands, overlay carved hunt scene
- Effect: king_rally_radius_pct +3% (cap 5%), not in ranked

### Attila's Sword of Mars
- Attribution: In the game's fiction, the Sword of Mars, attributed in tradition to Attila the Hun.
- Flavour: A war-god's sword, found by a herdsman, the old tale says, and carried by a khan.
- Historical note: Jordanes (6th c.), citing Priscus, says a sword sacred to Mars was found and given to Attila. Legend only.
- Source: Jordanes, Getica 35 (citing Priscus)
- Appearance: reuse `king_sword`, recolour blackened iron, overlay curved crossguard, red wrapped grip
- Effect: cosmetic only

### The Sword of the Lake
- Attribution: In the game's fiction, the legendary Excalibur of King Arthur. A tale from romance, not history.
- Flavour: A blade given, they say, by a hand rising from a lake.
- Historical note: Caliburnus appears in Geoffrey of Monmouth, Historia Regum Britanniae (c. 1136); the lake and Excalibur name appear in later romances. Arthur himself is a legendary figure.
- Source: Geoffrey of Monmouth, Historia Regum Britanniae; Le Morte d'Arthur (Malory, 1485)
- Appearance: reuse `king_sword`, recolour bright steel, overlay runes on the blade, scabbard
- Effect: king_aura_radius_pct +3% (cap 5%), not in ranked

### Hannibal's Elephant Crest
- Attribution: In the game's fiction, a crest attributed in tradition to Hannibal of Carthage.
- Flavour: A bronze elephant for a helmet, in memory of a general who crossed the Alps with elephants.
- Historical note: Livy and Polybius describe Hannibal's crossing of the Alps with elephants (218 BC); a helmet crest is invented for the game.
- Source: Polybius, Histories 3; Livy 21
- Appearance: reuse `king_helm_crest`, recolour bronze, overlay elephant head and tusks
- Effect: cosmetic only

### Saladin's Scimitar
- Attribution: In the game's fiction, a sabre attributed in tradition to Saladin (Salah ad-Din, died 1193).
- Flavour: A curved blade of watered steel, honored by friend and foe alike.
- Historical note: Chroniclers on both sides admired Saladin's chivalry; no specific sword is identified. The 'scimitar' is a Western label; an invented item.
- Source: Baha ad-Din, Life of Saladin; Ambroise, Estoire de la guerre sainte
- Appearance: reuse `king_sabre`, recolour damascus-pattern steel, overlay gold inlaid hilt
- Effect: cosmetic only

### Richard's Crown
- Attribution: In the game's fiction, a crown attributed in tradition to Richard I of England, crowned in 1189.
- Flavour: A golden circlet worn at a lionhearted coronation.
- Historical note: Richard was crowned at Westminster on 3 September 1189; his actual regalia is not preserved. Legend only.
- Source: Roger of Howden, Gesta Regis Ricardi
- Appearance: reuse `king_crown`, recolour gold, overlay three leopards and trefoils
- Effect: cosmetic only

### William's Mace
- Attribution: In the game's fiction, a mace attributed in tradition to William the Conqueror.
- Flavour: A plain club of command, raised in a famous battle to show the duke still lived.
- Historical note: The Bayeux Tapestry shows William lifting his helm at Hastings (1066) and a cleric-warrior with a club; no weapon survives. Legend only.
- Source: Bayeux Tapestry; William of Poitiers, Gesta Guillelmi
- Appearance: reuse `king_mace`, recolour iron, overlay banded head, leather grip
- Effect: king_melee_pct +2% (cap 5%), not in ranked

## Source verification
Historical notes were written from general knowledge of the cited primary sources and are NOT individually re-verified online (only the Henry Grace a Dieu data in the economy doc was fetched). Before public copy, a historian pass (or the Gemini-via-agy cross-check from the memory rules) should confirm each line; items most worth checking: Martel's nickname origin, Ascalon naming date, Richard's coronation date, Bayeux Tapestry club scene.
