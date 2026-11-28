/* king.js: the KING (docs/KING_SYSTEM.md). window.PE_KING. Behind the remote flag `king_system` (default OFF; `?king` turns it on from file:// or localhost only).
 * With the flag off nothing here runs: every hook in index.html is `window.PE_KING && PE_KING.on()` or a unit that only exists when a king was spawned.
 *
 * The king is one unit per team (`u.king = 1`, DEFS.king): a free, vulnerable support unit (King John) whose LEADERSHIP AURA lifts the friendly soldiers near him.
 * Gear (KING_ITEMS, KING_LOADOUT) is data: reused sprite sets + procedural overlays (crown, plume, cape, banner), small CAPPED effects.
 *
 * Determinism (lockstep multiplayer, docs/MULTIPLAYER_REALTIME_ARCH.md): everything that changes the simulation here uses +,-,*,/ and comparisons on the same
 * values on both clients, no Math.random / hypot / sin / cos / atan2 (the 8 flee directions are a constant table), the timers count the engine's fixed dt, and
 * the loadout's EFFECTS are baked into the unit's saved numbers (maxhp, atk, spd) at spawn from a capped sum. The wall clock is read only outside mp (recovery guard).
 * Ownership of premium items is NOT decided here: the local treasury is an untrusted cache until the backend ledger (docs/KING_ECONOMY.md) verifies it.
 * Pure helpers (name, sums, compose, recovery arithmetic, flee spot) take plain data, so tests/unit/king.test.cjs runs them without a browser. */
(function (root) {
  'use strict';
  var KEY = 'pe_king', VER = 1;

  /* ---------------------------------------------------------------------------------------------- tuning (every number has a why) */
  var K = {
    base: { hp: 130, atk: 3, spd: 2.73, name: 'King John' },   /* hp: a man-at-arms has 95, a knight 180: he dies to a few soldiers. spd: 2.1 (man-at-arms) x 1.3 = the speed-walk. atk 3: a villager's, he is no fighter */
    aura: { r: 6, atk: 10, spd: 5, half: 50, every: 0.25,
      why: { r: 'about the width of a small army; he must stand IN the fight to help it, which is the risk', atk: '+10%: noticeable, far below a knight charge (+14 flat, 20 s) or an age (+1 range)',
             spd: '+5%: a pursuit edge, not a free retreat', half: 'garrisoned (a building) the aura still reaches the units around it at half strength: safe play costs strength',
             who: 'soldiers only (not villagers, monks, siege engines, ships); the strongest single source wins, never added' } },
    flee: { r: 4.5, step: 5, every: 0.5 },   /* noAutoFight: idle, he steps away from a foe this close (a move, never a garrison); an ordered attack is still obeyed */
    heal: 2,                                 /* hp/s while garrisoned (a tower or castle is the safe place) */
    targetMul: 0.64,                         /* enemies measure a king as 20% closer (0.8^2 on squared distance): a modest pull toward him, so protecting him matters */
    recoverS: 60, recoverHp: 50,             /* defeat: wounded, away from the field for recoverS (remote king_recovery_s), back at recoverHp % */
    deathLoses: false,                       /* a mode flag for later: true = the old rule, his death is a real death (kill() proceeds) */
    cap: { hp: 25, spd: 25, def: 20, atk: 6, auraR: 2, aura: 5 },   /* per stat, summed over every slot: +% for hp/spd/def, +points of attack (6 -> 9 = a man-at-arms), +tiles / +points of aura */
    squires: 2, guards: 2
  };
  var DIRS8 = [[1, 0], [0.7071, 0.7071], [0, 1], [-0.7071, 0.7071], [-1, 0], [-0.7071, -0.7071], [0, -1], [0.7071, -0.7071]];   /* constants, not sin/cos */

  /* ---------------------------------------------------------------------------------------------- the registry */
  var SLOTS = ['body', 'head', 'armor', 'cloak', 'weapon', 'shield', 'mount', 'banner', 'squires', 'guards'];
  /* Catalog slot vocabulary (king-worker/catalog/items.json + relics.json) -> the client slot that wears it.
     'none' = the renderer has no home yet; the reason and the missing piece are in CATALOG_SLOT_NONE_WHY and
     docs/KING_RELICS.md ("Catalog slot map"). tests/unit/king_slots.test.cjs fails on a catalog slot with no row,
     a row with no catalog item, or a destination outside SLOTS. Item ids are a separate mapping (docs/KING_SYSTEM.md). */
  var CATALOG_SLOT_MAP = {
    armor: 'armor',          /* plate/mail wash on the foot set, or the gendarme set */
    garment: 'cloak',        /* capes, robes and mantles (cloak_* items; Alexander's Robe reuses king_cloak) */
    helm: 'head',            /* the head anchor draws crowns and helm glyphs */
    crown: 'head',           /* a crown is a head item, drawn by the same head anchor as a helm */
    weapon: 'weapon',        /* hand glyph at the attack anchor */
    appearance: 'none',      /* a whole look (body + armour + mount), not one slot */
    crest: 'none',           /* a helmet ornament; head holds one crown/helm and draws no crest */
    identity: 'none',        /* a profile preset key, not a loadout slot */
    ship: 'none',            /* the flagship is a pending mount placeholder, with no hull draw */
    ship_skin: 'none',       /* no sail/hull variant under the flagship */
    trinket: 'none'          /* no accessory layer */
  };
  var CATALOG_SLOT_NONE_WHY = {
    appearance: 'A full look across body, armour and mount, not one slot. It needs an IDENTITIES preset (one loadout applied by applyIdentity) or to be split into body/armor/mount items.',
    crest: 'A crest sits on a helmet, but the head slot holds one item (a crown or helm) and draws no crest overlay. It needs a separate crest layer on the head anchor, or a combined helm+crest head item.',
    identity: 'Identity is a profile key into IDENTITIES, not a loadout slot, and IDENTITIES has no El Cid entry. It needs an el_cid preset (a whole loadout) and applyIdentity ownership gating for the identity item.',
    ship: 'The client models the flagship as mount_flagship (slot mount, v.pending), but no hull is baked and draw() never uses compose().ship. It needs the hull bake and a king-aboard draw path; after that this slot maps to mount.',
    ship_skin: 'No per-flagship sail or hull variant slot. mount_flagship would have to carry a skin choice and PE_SAILS.sailFor plus the hull tint would have to read it.',
    trinket: 'No accessory slot: the client draws only a weapon glyph at the hand. A trinket needs its own worn layer (belt or neck) or a combined hand prop, plus the art (Roland\'s Horn = king_horn).'
  };
  /* silver: price in silver, DISPLAY ONLY (0 = free). fx: capped effects. v: how it is drawn (a reused set, a recolour, an overlay). tier: wardrobe look tier. */
  var I = {};
  function item(id, slot, name, desc, silver, fx, v, extra) { var o = { id: id, slot: slot, name: name, desc: desc, silver: silver, fx: fx || {}, v: v || {} }; if (extra) for (var k in extra) o[k] = extra[k]; I[id] = o; return o; }
  /* body */
  item('body_stout', 'body', 'Stout', 'Round and comfortable, the free king.', 0, {}, { set: 'monk', alt: 'villager_m', sx: 1.3, sy: 1.0, waddle: 1 });
  item('body_athletic', 'body', 'Athletic', 'A warrior-king in his prime.', 120, { spd: 3 }, { set: 'man_at_arms', sx: 1, sy: 1, waddle: 0 });
  item('body_muscular', 'body', 'Muscular', 'Broad shoulders, a heavier blow.', 120, { hp: 5 }, { set: 'man_at_arms', sx: 1.12, sy: 1.04, waddle: 0 });
  item('body_slim', 'body', 'Slim', 'Light and quick.', 120, { spd: 5 }, { set: 'villager_m', sx: 0.94, sy: 1.04, waddle: 0 });
  item('body_regal', 'body', 'Regal', 'A crowned king in his own robes, cloak and collar.', 160, { hp: 5 }, { set: 'king', sx: 1, sy: 1, waddle: 0 });
  /* head */
  item('head_crown', 'head', 'Simple Crown', 'A plain gold circlet.', 0, {}, { crown: 'simple' });
  item('head_royal_crown', 'head', 'Royal Crown', 'Gold, with points and jewels.', 150, { aura: 1 }, { crown: 'royal' });
  item('head_iron_crown', 'head', 'Iron Crown of the Lombards', 'Charlemagne is said to have taken it in 774. Tradition, not proof.', 400, { aura: 2 }, { crown: 'iron' }, { relic: true, rarity: 'legendary', provenance: 'Monza, Italy; the Lombard kings; by tradition a nail of the Cross inside' });
  item('head_nasal', 'head', 'Nasal Helm', 'The Norman helm of the Bayeux Tapestry.', 100, { def: 4 }, { crown: 'nasal' });
  item('head_great_helm', 'head', 'Great Helm', 'A flat-topped helm of the 1190s.', 140, { def: 6 }, { crown: 'greathelm' });
  item('head_royal_helm', 'head', 'Crowned Helm', 'A helm with the crown set on it.', 260, { def: 6, aura: 1 }, { crown: 'crownedhelm' });
  /* armour */
  item('armor_robes', 'armor', 'Royal Robes', 'Cloth only: no protection, full dignity.', 0, {}, { foot: null });
  item('armor_mail', 'armor', 'Mail Hauberk', 'Riveted chain, as at Hastings and Arsuf.', 180, { def: 8, hp: 5 }, { foot: 'man_at_arms', tint: '#aeb6c0' }, { tier: 'knight' });
  item('armor_plate_fra', 'armor', 'Plate (France)', 'A Frankish gendarme harness: bright steel, blue and gold cloth.', 420, { def: 12, hp: 10 }, { foot: 'man_at_arms', steel: 'fra' }, { tier: 'gendarme' });
  item('armor_plate_spa', 'armor', 'Plate (Spain)', 'Castilian harness in blued steel.', 420, { def: 12, hp: 10 }, { foot: 'man_at_arms', steel: 'spa' }, { tier: 'gendarme' });
  item('armor_plate_ita', 'armor', 'Plate (Italy)', 'Milanese polished white armour.', 420, { def: 12, hp: 10 }, { foot: 'man_at_arms', steel: 'ita' }, { tier: 'gendarme' });
  item('armor_plate_hre', 'armor', 'Plate (Empire)', 'A German Gothic harness.', 420, { def: 12, hp: 10 }, { foot: 'man_at_arms', steel: 'hre' }, { tier: 'gendarme' });
  item('armor_ceremonial', 'armor', 'Ceremonial Armour', 'Gilt and engraved, made to be seen.', 300, { def: 4, aura: 1 }, { foot: 'man_at_arms', tint: '#e6c35c' }, { tier: 'knight' });
  /* cloak / clothing */
  item('cloak_red', 'cloak', 'Royal Red Robe', 'The classic king: deep red with a white trim.', 0, {}, { col: '#a8262b', trim: '#f1e8d0', kind: 'cape' });
  item('cloak_blue', 'cloak', 'Carolingian Blue Cape', 'Blue and gold, after the imperial court.', 90, {}, { col: '#27408f', trim: '#e6c35c', kind: 'cape' }, { provenance: 'Carolingian court dress (Einhard, Vita Karoli)' });
  item('cloak_ermine', 'cloak', 'Ermine Mantle', 'White fur spotted with black tails.', 160, { aura: 1 }, { col: '#f4efe4', trim: '#222', kind: 'mantle' });
  item('cloak_angevin', 'cloak', 'Angevin Surcoat', 'Red and gold, the house of Anjou.', 110, {}, { col: '#b3262b', trim: '#e6c35c', kind: 'cape' });
  item('cloak_norman', 'cloak', 'Norman Cloak', 'Brown wool, a plain fastening at the shoulder.', 60, {}, { col: '#6b4a2b', trim: '#c9a35a', kind: 'cape' });
  /* weapon (the set's own attack clip plays; weapons change stats, not the clip, until a weapon bake exists) */
  item('weapon_sceptre', 'weapon', 'Sceptre', 'A rod of office. Not a weapon.', 0, {}, { glyph: 'sceptre' });
  item('weapon_sword', 'weapon', 'Arming Sword', 'A straight double-edged sword.', 140, { atk: 3 }, { glyph: 'sword' });
  item('weapon_axe', 'weapon', 'War Axe', 'A heavy one-handed axe.', 140, { atk: 3 }, { glyph: 'axe' });
  item('weapon_mace', 'weapon', 'Mace', 'Breaks mail where a sword would glance.', 140, { atk: 3 }, { glyph: 'mace' });
  item('weapon_spear', 'weapon', 'Boar Spear', 'Reach, for a king who hunts.', 120, { atk: 2 }, { glyph: 'spear' });
  item('weapon_lionheart', 'weapon', 'Sword of the Lionheart', 'Said to be Richard I at Jaffa. Attributed, not proven.', 600, { atk: 6 }, { glyph: 'sword' }, { relic: true, rarity: 'legendary', provenance: 'Angevin tradition; Richard I, Third Crusade (1189-92)' });
  item('weapon_joyeuse', 'weapon', 'Joyeuse', 'The sword of Charlemagne in the Song of Roland and in the French coronation ritual.', 600, { atk: 5, aura: 1 }, { glyph: 'sword' }, { relic: true, rarity: 'legendary', provenance: 'Chanson de Roland (c.1100); the coronation sword of French kings (displayed at the Louvre)' });
  /* shield */
  item('shield_none', 'shield', 'None', 'No shield.', 0, {}, {});
  item('shield_kite', 'shield', 'Kite Shield', 'The 12th-century kite, as on the Bayeux Tapestry.', 90, { def: 4 }, { shield: 'kite' });
  item('shield_heater', 'shield', 'Heater Shield', 'A short, painted heater.', 90, { def: 4 }, { shield: 'heater' });
  /* mount */
  item('mount_none', 'mount', 'On Foot', 'He walks, fast and funny.', 0, {}, {});
  item('mount_palfrey', 'mount', 'Palfrey', 'A riding horse: a quick king, not a fighting one.', 200, { spd: 12 }, { set: 'hobelar', mounted: true });
  item('mount_warhorse', 'mount', 'Warhorse', 'A destrier: mounted leadership.', 380, { spd: 15, hp: 5 }, { set: 'knight', mounted: true });
  item('mount_barded', 'mount', 'Barded Warhorse', 'The destrier in mail and cloth.', 520, { spd: 10, def: 8 }, { set: 'knight', mounted: true }, { tier: 'gendarme' });
  item('mount_gendarme', 'mount', 'Gendarme Charger', 'A regional gendarme\'s horse and harness, steel grade and plume by realm.', 700, { spd: 10, def: 8, hp: 5 }, { set: 'gendarme', alt: 'knight', mounted: true }, { tier: 'gendarme' });
  item('mount_flagship', 'mount', 'Royal Flagship', 'A great four-masted warship, bigger than the galleon (Henri Grace a Dieu, 1514, c.1,000 t). One per player, owned for good.', 2500, {}, { kind: 'ship', set: 'carrack', pending: true },
    { kind: 'ship', relic: false, rarity: 'legendary', provenance: 'Henri Grace a Dieu (1514); Henry V\'s Grace Dieu (1418). Needs a new hull bake; not playable yet' });
  /* banner */
  item('banner_none', 'banner', 'None', 'No banner.', 0, {}, {});
  item('banner_standard', 'banner', 'Royal Standard', 'A banner in your colours carried behind him.', 100, { aura: 1 }, { banner: 'standard' });
  item('banner_lions', 'banner', 'Three Lions', 'Angevin red and gold: the leopards of England.', 160, {}, { banner: 'lions' });
  item('banner_lis', 'banner', 'Fleur-de-lis', 'France ancient, the lilies on blue.', 160, {}, { banner: 'lis' });
  item('banner_norman', 'banner', 'Norman Leopards', 'Two golden leopards on red: the Duchy of Normandy.', 160, {}, { banner: 'norman' });
  item('banner_eagle', 'banner', 'Imperial Eagle', 'The black eagle of the Empire.', 160, {}, { banner: 'eagle' });
  /* followers */
  item('squires_none', 'squires', 'No squires', '', 0, {}, { n: 0 });
  item('squires_two', 'squires', 'Two Squires', 'Two lads who stay near him and carry his helm.', 180, {}, { n: 2 });
  item('guards_none', 'guards', 'No guard', '', 0, {}, { n: 0 });
  item('guards_two', 'guards', 'Royal Guard', 'Two armoured men-at-arms who walk with him and fight for him.', 320, { hp: 0 }, { n: 2 });


  /* ---- free-form archetype packs: more items over the SAME slots. Nothing is culture-gated: any item mixes with any other (a Khan in Milanese plate on a barded
     warhorse with a northern cloak is legal). `style` / `region` only drive the wardrobe filters and the purely cosmetic set flourish (see styleOf). Names are neutral and
     legendary figures are 'inspired' looks, never the person or the deity. */
  item('body_jacked', 'body', 'Jacked', 'Slab shoulders and a thick neck: the two-handed brute.', 160, { hp: 5 }, { set: 'two_hander', sx: 1.16, sy: 1.05, waddle: 0, strut: 1, pauldrons: 1 });
  item('body_berserker', 'body', 'Great-Axe Warrior', 'A northern axe-bearer\'s frame (the Berserker set).', 160, { hp: 5 }, { set: 'berserker', sx: 1.08, sy: 1.04, waddle: 0, strut: 1 });
  item('body_highland', 'body', 'Highland Brute', 'Long, loose and loud (the Highlander set).', 160, { spd: 3 }, { set: 'highlander', sx: 1.04, sy: 1.02, waddle: 0, strut: 1 });
  item('head_turban', 'head', 'Jewelled Turban', 'A wrapped silk turban with a jewel and an aigrette.', 150, { aura: 1 }, { crown: 'turban' });
  item('head_sultan_crown', 'head', 'Sultan\'s Diadem', 'A gold-banded cap of state.', 180, { aura: 1 }, { crown: 'sultan' });
  item('head_fur_hat', 'head', 'Steppe Fur Hat', 'A fur-brimmed cap with a gold plate.', 120, {}, { crown: 'furhat' });
  item('head_lamellar', 'head', 'Lamellar Helm', 'A rounded iron helm with a spike and a mail aventail.', 140, { def: 5 }, { crown: 'lamellar' });
  item('head_allfather', 'head', 'Allfather\'s Hat', 'A wide-brimmed hat pulled low over one eye (Odin-inspired).', 150, {}, { crown: 'widehat' }, { legend: 'mythic' });
  item('head_thunderer', 'head', 'Thunderer\'s Mane', 'A wild red mane and beard, a plain gold fillet (Thor-inspired).', 150, {}, { crown: 'mane' }, { legend: 'mythic' });
  item('head_landsknecht', 'head', 'Feathered Beret', 'A slashed beret with a great plume.', 120, {}, { crown: 'beret' });
  item('armor_lamellar', 'armor', 'Lamellar Coat', 'Laced iron plates over a padded coat, steppe fashion.', 200, { def: 8, hp: 3 }, { foot: 'man_at_arms', tint: '#8a6a3e', tintA: 0.35 }, { tier: 'knight' });
  item('armor_kaftan', 'armor', 'Brocade Kaftan', 'A long silk kaftan with a mail shirt beneath.', 160, { def: 4 }, { foot: null, robe: 1 });
  item('armor_doublet', 'armor', 'Slashed Doublet', 'Puffed and slashed in Landsknecht fashion over a breastplate.', 200, { def: 6 }, { foot: 'two_hander', tint: '#c2a24a', tintA: 0.2 }, { tier: 'knight' });
  item('armor_gilded', 'armor', 'Gilded Plate', 'Gilt-etched plate with jewelled collar: the crown jewel of a harness.', 560, { def: 12, hp: 10, aura: 1 }, { foot: 'man_at_arms', steel: 'fra', gilt: 1 }, { tier: 'gendarme' });
  item('cloak_ermine_crimson', 'cloak', 'Crimson Ermine Mantle', 'Crimson velvet lined and edged with ermine, gold embroidery.', 260, { aura: 1 }, { col: '#8c1c28', trim: '#f6f2ea', kind: 'mantle', ermine: 1 });
  item('cloak_kaftan_green', 'cloak', 'Green Silk Kaftan', 'Green and gold silk.', 90, {}, { col: '#1f6b46', trim: '#e6c35c', kind: 'robe' });
  item('cloak_kaftan_blue', 'cloak', 'Blue Silk Kaftan', 'Deep blue silk, gold braid.', 90, {}, { col: '#1f3d8a', trim: '#e6c35c', kind: 'robe' });
  item('cloak_khan', 'cloak', 'Fur-Lined Deel', 'A steppe coat in steel blue, fox fur at the collar.', 90, {}, { col: '#2f5d7c', trim: '#b5602c', kind: 'cape' });
  item('cloak_wanderer', 'cloak', 'Wanderer\'s Cloak', 'A deep blue-grey travelling cloak (Allfather-inspired).', 110, {}, { col: '#2c3550', trim: '#7d8796', kind: 'cape' }, { legend: 'mythic' });
  item('cloak_stormcape', 'cloak', 'Storm-Red Cape', 'A long red cape (Thunderer-inspired).', 110, {}, { col: '#b02a20', trim: '#e6c35c', kind: 'cape' }, { legend: 'mythic' });
  item('weapon_scimitar', 'weapon', 'Scimitar', 'A curved sabre.', 140, { atk: 3 }, { glyph: 'scimitar' });
  item('weapon_sabre', 'weapon', 'Steppe Sabre', 'A light curved sabre for the saddle.', 140, { atk: 3 }, { glyph: 'scimitar' });
  item('weapon_gungnir', 'weapon', 'Allfather\'s Spear', 'A long spear with a runed head (Odin-inspired).', 320, { atk: 3, aura: 1 }, { glyph: 'spear' }, { legend: 'mythic', relic: true, rarity: 'legendary', provenance: 'Norse myth (Poetic Edda, Grimnismal); an inspired look, not a claim' });
  item('weapon_thunder_hammer', 'weapon', 'Thunderer\'s Hammer', 'A short-hafted war hammer (Thor-inspired).', 320, { atk: 4 }, { glyph: 'hammer' }, { legend: 'mythic', relic: true, rarity: 'legendary', provenance: 'Norse myth (Mjollnir, Prose Edda); an inspired look, not a claim' });
  item('weapon_zweihander', 'weapon', 'Zweihander', 'The great two-handed sword of the Landsknechte.', 220, { atk: 4 }, { glyph: 'zweihander' });
  item('weapon_great_axe', 'weapon', 'Great Axe', 'A long-hafted bearded axe.', 180, { atk: 4 }, { glyph: 'greataxe' });
  item('shield_round', 'shield', 'Round Shield', 'A painted round shield: Norse linden board or a steppe and Saracen targe.', 90, { def: 4 }, { shield: 'round' });
  item('mount_jinete', 'mount', 'Andalusi Light Horse', 'The Nasrid jinete\'s barb (the Jinete set).', 380, { spd: 15 }, { set: 'jn', mounted: true });
  item('mount_steppe', 'mount', 'Steppe Pony', 'A tough garron of the steppe (the mounted archer\'s horse).', 300, { spd: 15 }, { set: 'mxbow', mounted: true });
  item('banner_crescent', 'banner', 'Crescent Standard', 'A green standard with a gold crescent.', 160, {}, { banner: 'crescent' });
  item('banner_horsetail', 'banner', 'Horsetail Standard', 'A steppe tug: horsetails below a gold finial.', 160, {}, { banner: 'tug' });
  item('banner_raven', 'banner', 'Raven Banner', 'A black raven on a dark field, after the Norse tradition.', 160, {}, { banner: 'raven' });
  item('squires_ravens', 'squires', 'Two Ravens', 'Two black birds that follow him (Allfather-inspired, cosmetic).', 120, {}, { n: 0, birds: 'ravens' }, { legend: 'mythic' });
  item('squires_wolves', 'squires', 'Two Wolves', 'Two grey wolves at his heels (cosmetic).', 120, {}, { n: 0, birds: 'wolves' });
  /* tags: style and region for the filters and the cosmetic set flourish */
  var TAGS = {
    european: ['head_crown', 'head_royal_crown', 'head_iron_crown', 'head_nasal', 'head_great_helm', 'head_royal_helm', 'armor_mail', 'armor_plate_fra', 'armor_plate_spa', 'armor_plate_ita', 'armor_plate_hre', 'armor_ceremonial', 'armor_gilded', 'cloak_red', 'cloak_blue', 'ermine', 'cloak_ermine', 'cloak_ermine_crimson', 'cloak_angevin', 'cloak_norman', 'weapon_sword', 'weapon_mace', 'weapon_lionheart', 'weapon_joyeuse', 'shield_kite', 'shield_heater', 'mount_palfrey', 'mount_warhorse', 'mount_barded', 'mount_gendarme', 'banner_standard', 'banner_lions', 'banner_lis', 'banner_norman', 'banner_eagle', 'weapon_sceptre', 'squires_two', 'guards_two', 'body_stout', 'body_athletic', 'body_muscular', 'body_slim'],
    sultan: ['head_turban', 'head_sultan_crown', 'armor_kaftan', 'cloak_kaftan_green', 'cloak_kaftan_blue', 'weapon_scimitar', 'mount_jinete', 'banner_crescent'],
    khan: ['head_fur_hat', 'head_lamellar', 'armor_lamellar', 'cloak_khan', 'weapon_sabre', 'mount_steppe', 'banner_horsetail'],
    norse: ['head_allfather', 'head_thunderer', 'cloak_wanderer', 'cloak_stormcape', 'weapon_gungnir', 'weapon_thunder_hammer', 'weapon_great_axe', 'banner_raven', 'squires_ravens', 'squires_wolves', 'body_berserker', 'body_highland'],
    landsknecht: ['head_landsknecht', 'armor_doublet', 'weapon_zweihander', 'body_jacked']
  };
  var REGION = { european: 'Europe', sultan: 'Andalus / Levant', khan: 'Steppe', norse: 'Northlands', landsknecht: 'Holy Roman Empire' };
  Object.keys(TAGS).forEach(function (st) { TAGS[st].forEach(function (id) { if (I[id]) { I[id].style = st; I[id].region = REGION[st]; } }); });
  Object.keys(I).forEach(function (id) { if (!I[id].style) { I[id].style = 'any'; I[id].region = 'Any'; } });
  I.shield_round.style = 'any'; I.shield_round.region = 'Any';


  /* ---- LAUNCH SCOPE (owner, 2026-11-22): one royal style pack per civ we have, built only from that civ's existing assets (its Gendarme/knight variant, steel, cloth, plume, heraldry).
     Every item carries `civ` ('any' for the generic ones); the cloak and banner of YOUR civ are free, everything else is silver, and any civ's item mixes with any other
     (a French king in Castilian plate on an Italian charger is legal). `variant` picks the Gendarme look (knight_variants.js CIV table) independent of the team's own civ. */
  var CIVS = {
    sco: { name: 'Scotland', king: 'King of Scots', cloak: ['#b3262b', '#e9c352'], herald: 'scotland', variant: null, plate: 'Highland-style plate (late Scottish harness)', desc: 'Red and gold, the lion rampant.' },
    eng: { name: 'England', king: 'King of England', cloak: ['#b3262b', '#e9c352'], herald: 'lions3', variant: null, plate: 'Plantagenet plate', desc: 'Plantagenet red and gold, the three lions.' },
    fra: { name: 'France', king: 'King of France', cloak: ['#27408f', '#e9c352'], herald: 'france_lis', variant: 'fra', plate: 'French gendarme harness', desc: 'France ancient, blue and gold with the fleur-de-lis.' },
    spa: { name: 'Castile', king: 'Rey de Castilla', cloak: ['#9c1c2b', '#e9c352'], herald: 'spain', variant: 'esp', plate: 'Castilian harness in blued steel', desc: 'Castile and Leon, crimson and gold.' },
    hre: { name: 'Holy Roman Empire', king: 'Kaiser', cloak: ['#d8b02a', '#16161a'], herald: 'hre', variant: 'hre', plate: 'German Gothic harness', desc: 'The black eagle on gold.' },
    ita: { name: 'Italy', king: 'King of Italy', cloak: ['#f4efe4', '#b3262b'], herald: 'italy', variant: 'ita', plate: 'Milanese white harness', desc: 'Milanese polished steel, the cross of Savoy and Milan.' },
    por: { name: 'Portugal', king: 'Rei de Portugal', cloak: ['#1f3d8a', '#f4efe4'], herald: 'portugal', variant: null, plate: 'Avis-era plate', desc: 'Blue and white, the Cross of Christ.' }
  };
  Object.keys(CIVS).forEach(function (c) {
    var d = CIVS[c];
    item('cloak_' + c, 'cloak', d.name + ' Royal Robe', d.desc, 0, {}, { col: d.cloak[0], trim: d.cloak[1], kind: 'cape' }, { civ: c, freeFor: c });
    item('banner_' + c, 'banner', d.name + ' Royal Banner', 'The royal arms of ' + d.name + '.', 0, {}, { banner: 'h:' + d.herald }, { civ: c, freeFor: c });
    item('shield_' + c, 'shield', d.name + ' Arms Shield', 'A heater shield painted with the arms of ' + d.name + '.', 90, { def: 4 }, { shield: 'h:' + d.herald }, { civ: c });
    item('armor_plate_' + c, 'armor', d.plate, 'A full harness in the fashion of ' + d.name + '.', 420, { def: 12, hp: 10 }, { foot: 'man_at_arms', variant: d.variant }, { civ: c, tier: 'gendarme' });
    item('mount_barded_' + c, 'mount', (d.variant ? 'Gendarme Charger (' : 'Barded Warhorse (') + d.name + ')', 'A barded charger in the fashion of ' + d.name + (d.variant ? ': its steel grade, cloth and plume.' : '.'), d.variant ? 700 : 520, { spd: 10, def: 8, hp: d.variant ? 5 : 0 }, { set: d.variant ? 'gendarme' : 'knight', alt: 'knight', mounted: true, variant: d.variant }, { civ: c, tier: 'gendarme' });
  });
  item('weapon_claymore', 'weapon', 'Claymore', 'The great two-handed sword of the Highlands.', 220, { atk: 4 }, { glyph: 'zweihander' }, { civ: 'sco' });
  item('head_crown_ita', 'head', 'Iron Crown (Lombard style)', 'A narrow iron-banded crown.', 150, { aura: 1 }, { crown: 'iron' }, { civ: 'ita' });
  item('head_crown_hre', 'head', 'Imperial Crown', 'The arched crown of the Empire.', 220, { aura: 1 }, { crown: 'royal' }, { civ: 'hre' });
  item('head_crown_hat', 'head', 'Feathered Sallet', 'A steel sallet with a gilt band and plume.', 180, { def: 6 }, { crown: 'crownedhelm' }, { civ: 'any' });
  /* the deferred archetypes (Sultan, Khan, Odin-inspired, Thor-inspired, jacked Doppelsoldner) stay in the registry as `later` data: hidden from the wardrobe and the identities until those civs ship */
  ['body_jacked', 'body_berserker', 'body_highland_x', 'head_turban', 'head_sultan_crown', 'head_fur_hat', 'head_lamellar', 'head_allfather', 'head_thunderer', 'head_landsknecht', 'armor_lamellar', 'armor_kaftan', 'armor_doublet',
   'cloak_kaftan_green', 'cloak_kaftan_blue', 'cloak_khan', 'cloak_wanderer', 'cloak_stormcape', 'weapon_scimitar', 'weapon_sabre', 'weapon_gungnir', 'weapon_thunder_hammer', 'weapon_great_axe', 'mount_jinete', 'mount_steppe',
   'banner_crescent', 'banner_horsetail', 'banner_raven', 'squires_ravens', 'squires_wolves', 'shield_round'].forEach(function (id) { if (I[id]) I[id].later = true; });
  Object.keys(I).forEach(function (id) { if (!I[id].civ) I[id].civ = 'any'; });
  I.mount_gendarme.later = true; I.mount_barded.civ = 'any';
  I.armor_gilded.v.variant = 'fra';

  var FREE_LOADOUT = { body: 'body_stout', head: 'head_crown', armor: 'armor_robes', cloak: 'cloak_red', weapon: 'weapon_sceptre', shield: 'shield_none', mount: 'mount_none', banner: 'banner_none', squires: 'squires_none', guards: 'guards_none' };

  /* legendary identities = presets over the registry (a combination of items, a name and abilities), plus `custom`. Sources in docs/KING_SYSTEM.md */
  var IDS = {
    king_john: { id: 'king_john', name: 'King John', free: true, desc: 'The classic king: stout, crowned, robed, quick on his feet. He leads, you protect him.', loadout: FREE_LOADOUT, ability: 'Leadership aura' },
    richard: { id: 'richard', name: 'Richard the Lionheart', desc: 'Richard I of England (1157-1199), the warrior-king of the Third Crusade: Angevin red and gold, three lions, mail, a straight sword.', ability: 'Lionheart: +5 attack points of his own, nearby foot soldiers hold longer (aura +1)',
      loadout: { body: 'body_athletic', head: 'head_great_helm', armor: 'armor_mail', cloak: 'cloak_angevin', weapon: 'weapon_lionheart', shield: 'shield_kite', mount: 'mount_warhorse', banner: 'banner_lions', squires: 'squires_two', guards: 'guards_none' } },
    charlemagne: { id: 'charlemagne', name: 'Charlemagne', desc: 'King of the Franks and Emperor (748-814): imperial regalia, the Iron Crown by tradition, Carolingian blue and gold.', ability: 'Imperial regalia: aura +3 points (his largest)',
      loadout: { body: 'body_muscular', head: 'head_iron_crown', armor: 'armor_ceremonial', cloak: 'cloak_blue', weapon: 'weapon_joyeuse', shield: 'shield_none', mount: 'mount_palfrey', banner: 'banner_eagle', squires: 'squires_none', guards: 'guards_two' } },
    william: { id: 'william', name: 'William the Conqueror', desc: 'Duke of Normandy, King of England 1066: a mail hauberk, a nasal helm, the leopards of Normandy, as on the Bayeux Tapestry.', ability: 'Conqueror: tougher on horseback (+def), a mounted leader',
      loadout: { body: 'body_muscular', head: 'head_nasal', armor: 'armor_mail', cloak: 'cloak_norman', weapon: 'weapon_mace', shield: 'shield_kite', mount: 'mount_warhorse', banner: 'banner_norman', squires: 'squires_two', guards: 'guards_none' } },
    legendary_gendarme: { id: 'legendary_gendarme', name: 'Legendary Gendarme', desc: 'A fully armoured king on a barded charger: the regional gendarme harness, plume and heraldry.', ability: 'Elite armoured knight (visual tier; stats capped like every loadout)',
      loadout: { body: 'body_athletic', head: 'head_royal_helm', armor: 'armor_plate_fra', cloak: 'cloak_blue', weapon: 'weapon_sword', shield: 'shield_heater', mount: 'mount_gendarme', banner: 'banner_lis', squires: 'squires_two', guards: 'guards_two' } },
    european_royal: { id: 'european_royal', name: 'European Royal (decked out)', desc: 'The reference: a crowned helm, gilded plate, a crimson ermine mantle, a barded charger and royal standards.', ability: 'Top tier look; stats capped like every loadout',
      loadout: { body: 'body_athletic', head: 'head_royal_helm', armor: 'armor_gilded', cloak: 'cloak_ermine_crimson', weapon: 'weapon_sword', shield: 'shield_none', mount: 'mount_barded_fra', banner: 'banner_lis', squires: 'squires_two', guards: 'guards_two' } },
    custom: { id: 'custom', name: 'Your King', desc: 'Any allowed combination, with your own name.', loadout: FREE_LOADOUT }
  };

  var LATER_IDS = {
    sultan: { id: 'sultan', name: 'The Sultan', desc: 'A sultan in green and gold: jewelled turban, silk kaftan, scimitar and round shield, on an Andalusi light horse (Nasrid jinete art).', ability: 'Court of silk: aura +2 points',
      loadout: { body: 'body_stout', head: 'head_turban', armor: 'armor_kaftan', cloak: 'cloak_kaftan_green', weapon: 'weapon_scimitar', shield: 'shield_round', mount: 'mount_jinete', banner: 'banner_crescent', squires: 'squires_two', guards: 'guards_none' } },
    khan: { id: 'khan', name: 'The Khan', desc: 'A steppe khan: fur hat, lamellar coat, curved sabre, a tough pony and the horsetail standard.', ability: 'Horse lord: the quickest mount (+15% speed, capped)',
      loadout: { body: 'body_athletic', head: 'head_fur_hat', armor: 'armor_lamellar', cloak: 'cloak_khan', weapon: 'weapon_sabre', shield: 'shield_none', mount: 'mount_steppe', banner: 'banner_horsetail', squires: 'squires_none', guards: 'guards_two' } },
    allfather: { id: 'allfather', name: 'Allfather-inspired King', desc: 'A one-eyed wanderer-king in a wide-brimmed hat and a blue-grey cloak, a long runed spear, two ravens (an inspired look, in the spirit of Norse myth).', ability: 'Allfather\'s Regalia: aura +2 points',
      loadout: { body: 'body_muscular', head: 'head_allfather', armor: 'armor_robes', cloak: 'cloak_wanderer', weapon: 'weapon_gungnir', shield: 'shield_none', mount: 'mount_none', banner: 'banner_raven', squires: 'squires_ravens', guards: 'guards_none' } },
    thunderer: { id: 'thunderer', name: 'Thunderer-inspired King', desc: 'A red-maned, broad-shouldered king with a great hammer and a storm-red cape (an inspired look, in the spirit of Norse myth).', ability: 'Thunderer\'s Hammer: +4 attack points of his own',
      loadout: { body: 'body_berserker', head: 'head_thunderer', armor: 'armor_robes', cloak: 'cloak_stormcape', weapon: 'weapon_thunder_hammer', shield: 'shield_none', mount: 'mount_none', banner: 'banner_none', squires: 'squires_wolves', guards: 'guards_none' } },
    doppelsoldner: { id: 'doppelsoldner', name: 'Doppelsoldner King', desc: 'A jacked Landsknecht-king: slab shoulders, a slashed doublet, a feathered beret and a zweihander.', ability: 'Double pay: a heavy blow of his own (+4 attack points, capped)',
      loadout: { body: 'body_jacked', head: 'head_landsknecht', armor: 'armor_doublet', cloak: 'cloak_red', weapon: 'weapon_zweihander', shield: 'shield_none', mount: 'mount_none', banner: 'banner_standard', squires: 'squires_none', guards: 'guards_two' } }
  };
  /* one free look and one top-tier look per civ, from that civ's own items; the free look needs no silver at all */
  var TOP = { sco: { body: 'body_athletic', head: 'head_great_helm', armor: 'armor_plate_sco', weapon: 'weapon_claymore', mount: 'mount_barded_sco' },
    eng: { body: 'body_athletic', head: 'head_royal_helm', armor: 'armor_plate_eng', weapon: 'weapon_lionheart', mount: 'mount_barded_eng' },
    fra: { body: 'body_athletic', head: 'head_royal_helm', armor: 'armor_gilded', weapon: 'weapon_joyeuse', mount: 'mount_barded_fra' },
    spa: { body: 'body_athletic', head: 'head_royal_helm', armor: 'armor_plate_spa', weapon: 'weapon_sword', mount: 'mount_barded_spa' },
    hre: { body: 'body_muscular', head: 'head_crown_hre', armor: 'armor_plate_hre', weapon: 'weapon_zweihander', mount: 'mount_barded_hre' },
    ita: { body: 'body_athletic', head: 'head_crown_ita', armor: 'armor_plate_ita', weapon: 'weapon_sword', mount: 'mount_barded_ita' },
    por: { body: 'body_athletic', head: 'head_royal_helm', armor: 'armor_plate_por', weapon: 'weapon_sword', mount: 'mount_barded_por' } };
  Object.keys(CIVS).forEach(function (c) {
    var d = CIVS[c], free = { cloak: 'cloak_' + c, banner: 'banner_' + c };
    var f = {}; SLOTS.forEach(function (sl) { f[sl] = free[sl] || FREE_LOADOUT[sl]; });
    IDS['civ_' + c] = { id: 'civ_' + c, civ: c, free: true, name: d.king, desc: d.desc + ' The free look for players of ' + d.name + ': robes, simple crown, royal banner.', loadout: f, ability: 'Leadership aura' };
    var t = {}; SLOTS.forEach(function (sl) { t[sl] = TOP[c][sl] || free[sl] || (sl === 'shield' ? 'shield_' + c : sl === 'squires' || sl === 'guards' ? sl + '_two' : FREE_LOADOUT[sl]); });
    t.cloak = c === 'fra' ? 'cloak_ermine_crimson' : 'cloak_' + c; t.banner = 'banner_' + c; t.shield = 'shield_' + c; t.squires = 'squires_two'; t.guards = 'guards_two';
    IDS['royal_' + c] = { id: 'royal_' + c, civ: c, name: d.king + ' (top tier)', desc: d.desc + ' Every premium piece of ' + d.name + ': ' + d.plate + ', a barded charger, the royal arms.', loadout: t, ability: 'Top-tier look; stats capped like every loadout' };
  });
  delete IDS.legendary_gendarme;   /* the per-civ top tiers replace it */

  /* ---------------------------------------------------------------------------------------------- pure helpers */
  var BAD = /(fuck|shit|cunt|nigg|fagg|rape|nazi|hitler)/i;
  var filter = function (n) { return BAD.test(n) ? K.base.name : n; };   /* the profanity-light hook: replace PE_KING.setFilter(fn) with a better list */
  function sanitizeName(s) {
    s = String(s == null ? '' : s);
    try { s = s.replace(/[^\p{L}\p{N} .'\-]/gu, ''); } catch (_) { s = s.replace(/[^A-Za-z0-9 .'\-]/g, ''); }
    s = s.replace(/\s+/g, ' ').trim().slice(0, 20);
    if (!s) return K.base.name;
    return filter(s);
  }
  function fullLoadout(l) { var o = {}; SLOTS.forEach(function (s) { var id = l && l[s]; o[s] = id && I[id] && I[id].slot === s ? id : FREE_LOADOUT[s]; }); return o; }
  function clamp(v, hi) { return v > hi ? hi : v < 0 && -v > hi ? -hi : v; }
  /* the capped sum of every worn item's effects: the only place gear touches gameplay. Integer points in, integer points out. */
  function sumFx(l, onlyTrusted) {
    l = fullLoadout(l); var t = { hp: 0, spd: 0, def: 0, atk: 0, aura: 0 };
    SLOTS.forEach(function (s) { if (onlyTrusted && !trusted(l[s])) return; var fx = I[l[s]].fx; for (var k in t) if (fx[k]) t[k] += fx[k]; });
    var c = K.cap, ar = t.aura > 2 * c.auraR ? c.auraR : (t.aura > c.auraR ? c.auraR : t.aura);   /* aura points double as range: 1 point per tile, never above cap */
    return { hp: Math.min(t.hp, c.hp), spd: Math.min(t.spd, c.spd), def: Math.min(t.def, c.def), atk: Math.min(t.atk, c.atk), aura: Math.min(t.aura, c.aura), auraR: Math.min(ar, c.auraR) };
  }
  /* the unit's saved numbers from a loadout (applied at spawn): maxhp, atk, spd and the damage taken multiplier (percent) */
  function stats(l) {
    var f = sumFx(l, inMp()), b = K.base;   /* lockstep multiplayer: only server-proven items add numbers (identical on both clients); the rest is cosmetic */
    return { maxhp: Math.floor(b.hp * (100 + f.hp) / 100), atk: b.atk + f.atk, spd: Math.round(b.spd * (100 + f.spd)) / 100, def: f.def, auraR: K.aura.r + f.auraR, auraAtk: K.aura.atk + f.aura, auraSpd: K.aura.spd };
  }
  function tierOf(l) {
    l = fullLoadout(l); var a = I[l.armor], m = I[l.mount];
    var hasPlate = a.tier === 'gendarme', hasGen = m.tier === 'gendarme';
    if (hasPlate && hasGen && l.banner !== 'banner_none' && (I[l.head].v.crown === 'crownedhelm' || I[l.head].relic || I[l.weapon].relic)) return 'legendary_gendarme';
    if (hasPlate && hasGen) return 'gendarme';
    if (m.v.mounted || a.tier) return 'knight';
    return 'commoner';
  }
  /* how the king is drawn: a reused set, a scale, overlays. `have(set)` says whether a sprite set is loaded (the gendarme manifest may be absent). */
  var STYLE_COL = { european: '#e9c352', sultan: '#2fa56b', khan: '#5b9ac4', norse: '#a9b7d6', landsknecht: '#d0443a' };
  /* the cosmetic set flourish: 5 or more worn items of one style = a thin accent ring under him. No stat effect, ever (tests assert it). */
  function styleOf(l) {
    l = fullLoadout(l); var n = {}, best = null, bn = 0;
    SLOTS.forEach(function (s) { var st = I[l[s]].style; if (st && st !== 'any' && I[l[s]].silver > 0) n[st] = (n[st] || 0) + 1; });
    for (var k in n) if (n[k] > bn) { bn = n[k]; best = k; }
    return bn >= 5 ? best : null;
  }
  function compose(l, have, civ) {
    l = fullLoadout(l); have = have || function () { return true; };
    var body = I[l.body].v, mount = I[l.mount].v, armor = I[l.armor].v, set, sx = 1, sy = 1, waddle = 0, mounted = false, strut = 0;
    var fighter = body.waddle === 0 && ['two_hander', 'berserker', 'highlander', 'man_at_arms'].indexOf(body.set) >= 0;   /* a fighter's frame keeps its own set under any armour */
    if (mount.mounted) {
      mounted = true; set = mount.set; if (!have(set) && mount.alt) set = mount.alt; if (!have(set)) set = 'knight';
    } else if (armor.foot) {
      set = fighter ? body.set : armor.foot; sx = fighter ? body.sx : (body.sx > 1 ? 1.06 : 1); sy = fighter ? body.sy : 1; strut = body.strut || 0;
    } else { set = body.set; if (!have(set) && body.alt) set = body.alt; sx = body.sx; sy = body.sy; waddle = body.waddle; strut = body.strut || 0; }
    if (!have(set)) set = 'man_at_arms';
    return { set: set, sx: sx, sy: sy, waddle: waddle, strut: strut, mounted: mounted, tier: tierOf(l), variantCiv: (mount.variant || armor.variant || null), steel: armor.steel || null, gilt: !!armor.gilt,   /* a gilded harness on a mounted king is graded through the metal mask (knight_variants 'gilt'), not washed over the whole frame: before this the wash never ran for a mounted king, so 560 silver bought nothing */ tint: armor.tint || null, tintA: armor.tintA || 0.3, robe: !!armor.robe,
      pauldrons: !!body.pauldrons, crown: I[l.head].v.crown, cape: I[l.cloak].v, banner: I[l.banner].v.banner || null, weapon: I[l.weapon].v.glyph || null, shield: I[l.shield].v.shield || null,
      squires: I[l.squires].v.n | 0, guards: I[l.guards].v.n | 0, birds: I[l.squires].v.birds || null, ship: mount.kind === 'ship', styleSet: styleOf(l) };
  }
  /* defeat recovery arithmetic. recS: game-seconds left; recW: wall-clock ms deadline (0 = none); tot: the full length. The LATER of the two counts, but the wall
     term can never exceed tot (a clock set back cannot lock him out for longer than one recovery), and in lockstep multiplayer only the ticks count. */
  function remaining(recS, recW, nowMs, tot, inMp) {
    var r = recS > 0 ? recS : 0;
    if (!inMp && recW > 0 && isFinite(nowMs)) { var w = (recW - nowMs) / 1000; if (w > tot) w = tot; if (w > r) r = w; }
    return r;
  }
  /* where he steps away from the foes: of 8 fixed directions, the one most opposed to the summed foe offsets that `ok` accepts; null when boxed in */
  function fleeSpot(m, foes, step, ok) {
    var vx = 0, vy = 0, i, j, best = null, bs = -1e9;
    for (i = 0; i < foes.length; i++) { vx += m.x - foes[i].x; vy += m.y - foes[i].y; }
    if (vx === 0 && vy === 0) vx = 1;
    for (j = 0; j < 8; j++) {
      var d = DIRS8[j], sc = d[0] * vx + d[1] * vy, x = m.x + d[0] * step, y = m.y + d[1] * step;
      if (!ok(x, y)) { x = m.x + d[0] * step * 0.5; y = m.y + d[1] * step * 0.5; if (!ok(x, y)) continue; sc -= 1e-3; }
      if (sc > bs) { bs = sc; best = { x: x, y: y }; }
    }
    return best;
  }
  function auraFor(st, garrisoned) { var p = garrisoned ? K.aura.half : 100; return { atk: Math.floor(st.auraAtk * p / 100), spd: Math.floor(st.auraSpd * p / 100), r: st.auraR }; }
  function benefits(t, isEngine) { return !!t && !t.dead && !t.king && !t.ship && !t.animal && t.type !== 'vill' && t.type !== 'monk' && !(isEngine && isEngine(t)); }

  /* ---------------------------------------------------------------------------------------------- the persistent profile (pe_king) */
  function blankProfile() { return { v: VER, name: K.base.name, identity: 'king_john', loadout: fullLoadout(null), titles: [], history: { battles: 0, victories: 0, kingdoms: 0, relics: 0 }, treasury: [], recover: null, updated: 0 }; }
  function migrate(raw) {
    var p = blankProfile(); if (!raw || typeof raw !== 'object') return p;
    p.name = sanitizeName(raw.name); p.identity = IDS[raw.identity] ? raw.identity : 'king_john'; p.loadout = fullLoadout(raw.loadout);
    p.titles = Array.isArray(raw.titles) ? raw.titles.filter(function (t) { return typeof t === 'string'; }).slice(0, 24).map(function (t) { return t.slice(0, 40); }) : [];
    var h = raw.history || {}; ['battles', 'victories', 'kingdoms', 'relics'].forEach(function (k) { var n = +h[k]; p.history[k] = isFinite(n) && n > 0 ? Math.min(Math.floor(n), 1e6) : 0; });
    p.treasury = Array.isArray(raw.treasury) ? raw.treasury.filter(function (e) { return e && I[e.id]; }).slice(0, 200).map(function (e) { return { id: e.id, since: +e.since || 0, proof: e.proof || null, trusted: false }; }) : [];
    var r = raw.recover; if (r && r.recS > 0) p.recover = { recS: Math.min(+r.recS, 3600), recW: +r.recW || 0, tot: Math.min(+r.tot || K.recoverS, 3600) };
    p.updated = +raw.updated || 0; return p;
  }
  var profile = null;
  function ls(f) { try { return f(root.localStorage); } catch (_) { return null; } }
  function load() { profile = migrate(ls(function (L) { return JSON.parse(L.getItem(KEY) || 'null'); })); return profile; }
  function P() { return profile || load(); }
  function save() { var p = P(); p.updated = Date.now(); ls(function (L) { L.setItem(KEY, JSON.stringify(p)); }); return p; }
  /* the cloud-save envelope (docs/CLOUD_SAVE.md was not in the tree when this was written): a plain JSON object, ownership stays UNTRUSTED until the ledger answers */
  function exportEnvelope() { var p = P(); return { kind: 'pe_king', v: VER, data: JSON.parse(JSON.stringify(p)), ownershipTrusted: false }; }
  function importEnvelope(env) { if (!env || env.kind !== 'pe_king' || !env.data) return false; profile = migrate(env.data); save(); return true; }

  /* ownership: free items are everyone's; a premium item counts only if the treasury holds it AND the ledger proved it (proof is a placeholder: nothing proves yet). `devAll` previews. */
  var devAll = false;
  function myCiv() { try { return typeof TEAM_CIV !== 'undefined' ? TEAM_CIV[0] : (root.localStorage && root.localStorage.getItem('pe_civ')) || null; } catch (_) { return null; } }
  function owned(id) { var it = I[id]; if (!it) return false; if (it.silver === 0 && (!it.freeFor || it.freeFor === myCiv() || devAll || !myCiv())) return true; if (devAll) return true; return P().treasury.some(function (e) { return e.id === id; }); }   /* the cache (docs/KING_ECONOMY.md section 12): enough to WEAR an item offline; its numbers count only when trusted (see trusted()) */
  function trusted(id) { var it = I[id]; if (!it) return false; if (it.silver === 0) return true; return P().treasury.some(function (e) { return e.id === id && !!e.proof && e.trusted === true; }); }
  /* the economy agent's entry point: rows from GET /king/me + the verified entitlement token. Replaces the local cache; nothing here talks to a store. */
  function applyEntitlements(rows, proof) { var p = P(); p.treasury = (rows || []).filter(function (r) { return r && I[r.id]; }).slice(0, 200).map(function (r) { return { id: r.id, since: +r.since || 0, proof: proof || r.proof || null, trusted: !!(proof || r.proof), serial: r.serial || null }; }); save(); refresh(); return p.treasury.length; }
  function canEquip(id) { return owned(id); }
  function equip(id) { var it = I[id]; if (!it || !canEquip(id)) return false; var p = P(); p.loadout[it.slot] = id; p.identity = 'custom'; save(); refresh(); return true; }
  function unequip(slot) { if (SLOTS.indexOf(slot) < 0) return false; var p = P(); p.loadout[slot] = FREE_LOADOUT[slot]; p.identity = 'custom'; save(); refresh(); return true; }
  function applyIdentity(id) {
    var d = IDS[id]; if (!d) return false; var l = fullLoadout(d.loadout);
    if (!SLOTS.every(function (s) { return owned(l[s]); })) return false;
    var p = P(); p.identity = id; p.loadout = l; if (!d.free && id !== 'custom') { /* the name stays the player's own */ } save(); refresh(); return true;
  }
  function setName(n) { var p = P(); p.name = sanitizeName(n); save(); var k = myKing(0); if (k) k.name = p.name; return p.name; }
  function note(k, n) { var h = P().history; if (h[k] !== undefined) { h[k] = Math.min(1e6, h[k] + (n || 1)); save(); } }

  /* ---------------------------------------------------------------------------------------------- engine glue (runs only with the flag on) */
  var devOn = false;
  try { var lh = root.location && root.location.hostname, pr = root.location && root.location.protocol; if ((pr === 'file:' || lh === 'localhost' || lh === '127.0.0.1') && /[?&]king(=|&|$|#)/.test(root.location.search)) { devOn = true; if (/king=all/.test(root.location.search)) devAll = true; } } catch (_) { }
  function on() { try { return devOn || (!!root.PE_CFG && PE_CFG.flag('king_system')); } catch (_) { return devOn; } }
  function inMp() { return !!(root.PE_MP && root.PE_MP.on); }
  function recoverSeconds() { try { var v = root.PE_CFG && PE_CFG.get('king_recovery_s'); return v >= 5 && v <= 3600 ? v : K.recoverS; } catch (_) { return K.recoverS; } }
  function haveSet(s) { try { if (!root.POCKET_EMPIRES_SPRITES) return true; return (!!root.POCKET_EMPIRES_SPRITES[s] || s === 'man_at_arms' || s === 'knight' || s === 'hobelar'); } catch (_) { return true; } }
    var lookMem = {};
  function effLoadout() { var p = P(); if (p.identity === 'king_john' && myCiv() && IDS['civ_' + myCiv()]) return fullLoadout(IDS['civ_' + myCiv()].loadout); return p.loadout; }
  function look(u) {   /* u._klo: a render-only loadout override (the lineup screenshots, the wardrobe preview); never saved */
    var l = (u && u._klo) || effLoadout(), k = JSON.stringify(l); if (!lookMem[k]) { lookMem[k] = compose(l, haveSet); } return lookMem[k];
  }
  function myKing(team) { if (typeof units === 'undefined') return null; for (var i = 0; i < units.length; i++) { var u = units[i]; if (u.king && u.team === team && !u.dead) return u; } return null; }
  function homeOf(team) {
    var best = null; for (var i = 0; i < buildings.length; i++) { var b = buildings[i]; if (b.dead || b.team !== team || !b.done || b.scenery) continue; if (b.type === 'castle') return b; if (b.type === 'tc' && !best) best = b; }
    return best;
  }
  /* put the loadout's numbers on the unit (keeps the hp fraction) */
  function apply(u) {
    var s = stats(effLoadout()), f = u.maxhp > 0 ? u.hp / u.maxhp : 1, L = look(u);
    u.maxhp = s.maxhp; u.hp = Math.max(1, Math.min(s.maxhp, Math.round(s.maxhp * f))); u.atk = s.atk; u.spd = s.spd; u.king = 1; u.kdef = s.def; u.mounted = L.mounted || undefined; u.name = P().name;
    u._kst = s; return u;
  }
  function refresh() { var k = typeof units !== 'undefined' ? myKing(0) : null; if (k && !inMp()) apply(k); }
  function spawn(team, x, y) {
    var u = mkUnit(team, 'king', x, y); u.hp = u.maxhp = K.base.hp; apply(u); return u;
  }
  function ensure() {
    if (typeof units === 'undefined' || typeof buildings === 'undefined') return;
    if (CAMP || inMp()) return;   /* campaigns and lockstep matches have their own rules (docs/KING_SYSTEM.md: mp sends the loadout at ready.info, not wired) */
    if (myKing(0)) return;
    if (root.PE_ROAM && PE_ROAM.active && root.PE_WINDOW && PE_WINDOW.exportDormant) {   /* open world: a king parked in a sleeping chunk is still THE king; never spawn a second one (throttled, cheap when no chunk sleeps) */
      if (time < nextDorm) return; nextDorm = time + 10;
      try { var d = PE_WINDOW.exportDormant(true); for (var i = 0; i < d.chunks.length; i++) for (var j = 0; j < d.chunks[i].units.length; j++) { var du = d.chunks[i].units[j]; if (du.king && du.team === 0 && !du.dead) return; } } catch (_) { return; }
    }
    var tc = homeOf(0) || buildings.find(function (b) { return b.team === 0 && !b.dead && !b.scenery; }); if (!tc) return;
    var s = freeTileAround(tc), u = spawn(0, s[0] + 0.5, s[1] + 0.5);
    var r = P().recover; if (r && r.recS > 0) { startRecovery(u, r.recS, r.recW, r.tot, true); }
    return u;
  }
  function startRecovery(u, recS, recW, tot, quiet) {
    var home = homeOf(u.team); u.recS = recS; u.recT = tot; u.recW = recW || 0;
    u.order = { type: 'idle' }; u.path = null; u.moving = false; u.garrisoned = home || null; u._kA = 0;
    if (home) { u.x = home.cx; u.y = home.cy; }
    if (typeof selection !== 'undefined') selection = selection.filter(function (s) { return s !== u; });
    if (!quiet && u.team === 0) notice(tr('Your king has fallen! He recovers in {0} s', Math.ceil(recS)));
    mirrorRecovery(u);
  }
  function mirrorRecovery(u) { if (u.team !== 0) return; var p = P(); p.recover = u.recS > 0 ? { recS: u.recS, recW: u.recW, tot: u.recT } : null; }
  /* kill(t) calls this for a king: he is wounded, never dead (the open-world rule everywhere; K.deathLoses restores a real death) */
  function fell(u) {
    if (!on() || K.deathLoses || !u.king) return false;
    var tot = recoverSeconds(); u.dead = false; u.hp = 1;
    if (u.recS > 0) return true;
    startRecovery(u, tot, inMp() ? 0 : Date.now() + tot * 1000, tot, false);
    auraTick(true); save(); return true;
  }
  function recoverTick(u, dt) {
    var inm = inMp();
    u.recS -= dt;
    var rem = remaining(u.recS, u.recW, Date.now(), u.recT || K.recoverS, inm);
    if (rem > 0) return;
    var home = u.garrisoned && u.garrisoned.kind === 'bld' && !u.garrisoned.dead ? u.garrisoned : homeOf(u.team);
    if (!home) { u.recS = 0.01; return; }   /* nowhere to stand: he waits until a Town Center or Castle stands */
    var s = spotNear(home);
    u.garrisoned = null; u.x = s[0] + 0.5; u.y = s[1] + 0.5; u.recS = 0; u.recW = 0; u.recT = 0; u.hp = Math.max(1, Math.round(u.maxhp * K.recoverHp / 100)); u.order = { type: 'idle' }; u.path = null;
    mirrorRecovery(u); save();
    if (u.team === 0) notice(tr('Your king has returned to the field'));
  }
  var nextAura = 0, lastTime = -1, nextDorm = 0;
  function auraTick(force) {
    if (typeof units === 'undefined') return;
    if (!force && time < nextAura) return; nextAura = time + K.aura.every;
    var ks = [], i, j, u, t;
    for (i = 0; i < units.length; i++) { u = units[i]; if (u._kA || u._kS) { u._kA = 0; u._kS = 0; } if (u.king && !u.dead && !(u.recS > 0)) ks.push(u); }
    for (i = 0; i < ks.length; i++) {
      var k = ks[i], st = k._kst || stats(effLoadout()), g = k.garrisoned && k.garrisoned.kind === 'bld' ? k.garrisoned : null, a = auraFor(st, !!g), r2 = a.r * a.r;
      var cx = g ? g.cx : k.x, cy = g ? g.cy : k.y;
      for (j = 0; j < units.length; j++) {
        t = units[j]; if (t.team !== k.team || t.garrisoned || !benefits(t, typeof isEngine === 'function' ? isEngine : null)) continue;
        if (dist2(cx, cy, t.x, t.y) > r2) continue;
        if (a.atk > (t._kA || 0)) t._kA = a.atk; if (a.spd > (t._kS || 0)) t._kS = a.spd;   /* never added: the strongest single source */
      }
    }
  }
  function tick(dt) {
    if (!on()) { if (typeof units !== 'undefined') for (var i = 0; i < units.length; i++) if (units[i].king && !units[i].dead) { units[i].dead = true; units[i].garrisoned = null; } return; }
    if (typeof started === 'undefined' || !started || over) return;
    if (time < lastTime) { nextAura = 0; } lastTime = time;
    if (!myKing(0)) ensure();
    for (var n = 0; n < units.length; n++) {
      var u = units[n]; if (!u.king || u.dead) continue;
      if (u.recS > 0) recoverTick(u, dt);
      else if (u.hp <= 0) fell(u);
      else if (u.garrisoned && u.garrisoned.kind === 'bld') { if (u.hp < u.maxhp) u.hp = Math.min(u.maxhp, u.hp + K.heal * dt); }
    }
    auraTick(false);
  }
  /* idle behaviour of the king (updUnit case 'idle'): never auto-fights; steps away from foes that come close. A move, never a garrison. */
  function idle(u, dt) {
    if (u.recS > 0 || u.garrisoned) return;
    if (time < (u.nT || 0)) return; u.nT = time + K.flee.every;
    var r2 = K.flee.r * K.flee.r, foes = [];
    for (var i = 0; i < units.length; i++) { var t = units[i]; if (t.team === u.team || t.dead || t.captured || t.garrisoned || t.peace || t.neu || t.animal || t.type === 'vill' || t.type === 'monk') continue; if (dist2(u.x, u.y, t.x, t.y) <= r2) foes.push(t); }
    if (!foes.length) return;
    var s = fleeSpot(u, foes, K.flee.step, function (x, y) { return x > 0.5 && y > 0.5 && x < MAP - 0.5 && y < MAP - 0.5 && passable(Math.floor(x), Math.floor(y), u.team); });
    if (s) { u.order = { type: 'move', flee: true }; u.nT = 0; setPath(u, s.x, s.y); }
  }
  function selectKing() {
    var k = myKing(0); if (!k) { toast(tr('No king')); sfx('no'); return false; }
    if (k.recS > 0) { var h = k.garrisoned || homeOf(0); toast(tr('King {0}: recovering {1} s', k.name || K.base.name, Math.ceil(remaining(k.recS, k.recW, Date.now(), k.recT || K.recoverS, inMp())))); if (h) { selection = [h]; refreshPanel(true); centreOn([h]); } sfx('sel'); return true; }
    var t = k.garrisoned && k.garrisoned.kind === 'bld' ? k.garrisoned : k;
    selection = [t]; sheepSel = []; placing = null; garrisonPick = false; refreshPanel(true); centreOn([t]); sfx('sel'); return true;
  }
  function title(u) { return tr('King {0}', u.name || P().name); }
  function auraLine(u) { var s = u._kst || stats(effLoadout()), a = auraFor(s, !!u.garrisoned); return tr('Leadership: +{0}% attack, +{1}% speed within {2} tiles', a.atk, a.spd, a.r); }
  function statsHtml(u, helpers) {
    var D = DEFS.king; return '<span class="pstat"><span class="pst" title="' + tr('Leadership aura') + '">' + auraLine(u) + '</span></span>';
  }

  /* ---------------------------------------------------------------------------------------------- drawing (render only, never touches the sim) */
  var HEAD_Y = { monk: 23, villager_m: 22, man_at_arms: 23, two_hander: 25, berserker: 25, highlander: 24, knight: 27, gendarme: 29, hobelar: 25, jn: 25, mxbow: 25, king: 25 };   /* px above the feet at DIR_K scale: where the head top sits (tuned by eye, docs/KING_SYSTEM.md) */
  var OFF = null;
  function ink(c, w) { var a = 1; try { a = c.getTransform().a || 1; } catch (_) { } c.strokeStyle = '#1b140d'; c.lineWidth = Math.min(w || 0.9, 2 / a); c.lineJoin = 'round'; }   /* about 2 device px at any magnification: a game-pixel outline is a fat black rope on the wardrobe stage */
  /* headgear / hair: small canvas glyphs at the head top (x, y = the crown of the head, s = scale) */
  function crownGlyph(c, kind, x, y, s) {
    c.save(); c.translate(x, y); c.scale(s, s); ink(c);
    if (kind === 'nasal' || kind === 'greathelm' || kind === 'crownedhelm' || kind === 'lamellar') {
      c.fillStyle = kind === 'nasal' ? '#aeb6c0' : kind === 'lamellar' ? '#8d949d' : '#c4cad2'; c.beginPath(); c.arc(0, 0, 3.8, Math.PI, 0); c.fill(); c.stroke();
      if (kind === 'nasal') { c.fillRect(-0.5, -1, 1.2, 4.5); }
      if (kind === 'greathelm') { c.fillRect(-3.8, -2, 7.6, 3.4); c.strokeRect(-3.8, -2, 7.6, 3.4); }
      if (kind === 'lamellar') { c.beginPath(); c.moveTo(0, -3.8); c.lineTo(0, -7); c.stroke(); c.fillStyle = '#6b563a'; c.fillRect(-4, 0, 8, 2.4); c.strokeRect(-4, 0, 8, 2.4); }
      if (kind === 'crownedhelm') { c.fillStyle = '#e9c352'; c.beginPath(); c.moveTo(-3.8, -2.2); c.lineTo(-4.2, -6.4); c.lineTo(-2, -4.2); c.lineTo(0, -7.2); c.lineTo(2, -4.2); c.lineTo(4.2, -6.4); c.lineTo(3.8, -2.2); c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#d0443a'; c.beginPath(); c.arc(0, -3.4, 0.8, 0, 7); c.fill(); }
    } else if (kind === 'turban') {
      c.fillStyle = '#f2ead6'; c.beginPath(); c.ellipse(0, -1.8, 4.7, 3.6, 0, 0, 7); c.fill(); c.stroke(); c.strokeStyle = '#c8b894'; c.lineWidth = 0.6; c.beginPath(); c.moveTo(-4, -2.6); c.quadraticCurveTo(0, -0.4, 4, -3); c.moveTo(-3, -4); c.quadraticCurveTo(0, -1.8, 3.6, -4.2); c.stroke();
      c.fillStyle = '#2fa56b'; c.beginPath(); c.arc(0, -1.1, 1.1, 0, 7); c.fill(); ink(c, 0.6); c.stroke(); c.strokeStyle = '#e9c352'; c.lineWidth = 0.9; c.beginPath(); c.moveTo(0, -3); c.lineTo(-0.6, -7); c.stroke();
    } else if (kind === 'sultan') {
      c.fillStyle = '#e9c352'; c.beginPath(); c.arc(0, -0.6, 3.9, Math.PI, 0); c.fill(); c.stroke(); c.fillStyle = '#2fa56b'; c.fillRect(-3.9, -1, 7.8, 1.6); c.strokeRect(-3.9, -1, 7.8, 1.6);
    } else if (kind === 'furhat') {
      c.fillStyle = '#6b4a2b'; c.beginPath(); c.ellipse(0, -0.8, 4.8, 2.6, 0, 0, 7); c.fill(); c.stroke(); c.fillStyle = '#3d2a18'; c.beginPath(); c.arc(0, -2.2, 3.4, Math.PI, 0); c.fill(); c.stroke(); c.fillStyle = '#e9c352'; c.beginPath(); c.arc(0, -1, 1, 0, 7); c.fill();
    } else if (kind === 'widehat') {
      c.fillStyle = '#2c3550'; c.beginPath(); c.ellipse(0, 0.2, 6.6, 1.9, 0, 0, 7); c.fill(); c.stroke(); c.beginPath(); c.moveTo(-3, 0); c.quadraticCurveTo(-2.6, -5.6, 0, -5.4); c.quadraticCurveTo(2.6, -5.6, 3, 0); c.closePath(); c.fill(); c.stroke();
      c.fillStyle = '#111'; c.beginPath(); c.arc(1.2, 3.3, 1, 0, 7); c.fill();   /* the eyepatch */
    } else if (kind === 'mane') {
      c.fillStyle = '#a8431f'; c.beginPath(); c.arc(0, 0.4, 4.4, Math.PI * 0.9, Math.PI * 2.1); c.lineTo(3.4, 5); c.lineTo(-3.4, 5); c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#e9c352'; c.fillRect(-3.9, -0.6, 7.8, 1);
    } else if (kind === 'beret') {
      c.fillStyle = '#2b2b33'; c.beginPath(); c.ellipse(0.6, -1.2, 5.2, 2.6, -0.15, 0, 7); c.fill(); c.stroke(); c.strokeStyle = '#e8e2d4'; c.lineWidth = 1.5; c.beginPath(); c.moveTo(2, -2.6); c.quadraticCurveTo(7, -9, 9, -3); c.stroke(); c.strokeStyle = '#d0443a'; c.lineWidth = 1; c.beginPath(); c.moveTo(2.4, -2.4); c.quadraticCurveTo(6.6, -7.4, 8.4, -3); c.stroke();
    } else {
      var gold = kind === 'iron' ? '#9aa3ad' : '#e9c352', n = kind === 'simple' ? 3 : 5;
      c.fillStyle = gold; c.beginPath(); c.moveTo(-3.8, 0); c.lineTo(-4.2, -4.4);
      for (var i = 0; i < n; i++) { var x0 = -4.2 + (8.4 * (i + 0.5)) / n; c.lineTo(x0 - 0.6, -2.4); c.lineTo(x0, -5.4); c.lineTo(x0 + 0.6, -2.4); }
      c.lineTo(4.2, -4.4); c.lineTo(3.8, 0); c.closePath(); c.fill(); c.stroke();
      if (kind === 'royal' || kind === 'iron') { c.fillStyle = kind === 'iron' ? '#e9c352' : '#d0443a'; c.beginPath(); c.arc(0, -1, 0.9, 0, 7); c.fill(); }
    }
    c.restore();
  }
  /* held weapon and shield: small glyphs at the hand, mirrored by the facing; the set's own attack clip still plays (a weapon bake would replace these) */
  function weaponGlyph(c, kind, x, y, dir, s) {
    c.save(); c.translate(x, y); c.scale(dir * s, s); ink(c, 1);
    var steel = '#d8dde3', wood = '#8a6a3e', gold = '#e9c352';
    function line(x1, y1, x2, y2, col, w) { c.strokeStyle = col; c.lineWidth = w; c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.stroke(); }
    if (kind === 'sceptre') { line(0, 2, 0, -13, '#1b140d', 2.2); line(0, 2, 0, -13, gold, 1.2); c.fillStyle = '#d0443a'; c.beginPath(); c.arc(0, -14, 1.9, 0, 7); c.fill(); c.strokeStyle = '#1b140d'; c.lineWidth = 0.7; c.stroke(); }
    else if (kind === 'sword') { line(0, 3, 0, -12, '#1b140d', 2.4); line(0, 3, 0, -12, steel, 1.3); line(-2.4, -1, 2.4, -1, '#1b140d', 2.4); line(-2.4, -1, 2.4, -1, gold, 1.2); }
    else if (kind === 'zweihander') { line(0, 4, 0, -19, '#1b140d', 2.6); line(0, 4, 0, -19, steel, 1.5); line(-3.4, -2, 3.4, -2, '#1b140d', 2.4); line(-3.4, -2, 3.4, -2, gold, 1.2); }
    else if (kind === 'scimitar') { c.strokeStyle = '#1b140d'; c.lineWidth = 2.4; c.beginPath(); c.moveTo(0, 3); c.quadraticCurveTo(-1, -6, 4, -12); c.stroke(); c.strokeStyle = steel; c.lineWidth = 1.2; c.stroke(); line(-2, -0.6, 2, -0.6, gold, 1.4); }
    else if (kind === 'axe' || kind === 'greataxe') { var L = kind === 'axe' ? 12 : 17; line(0, 3, 0, -L, '#1b140d', 2.2); line(0, 3, 0, -L, wood, 1.2); c.fillStyle = steel; c.beginPath(); c.moveTo(0, -L); c.lineTo(5.2, -L - 1); c.lineTo(5.2, -L + 6); c.lineTo(0, -L + 4); c.closePath(); c.fill(); c.stroke(); }
    else if (kind === 'mace' || kind === 'hammer') { line(0, 3, 0, -11, '#1b140d', 2.2); line(0, 3, 0, -11, wood, 1.2); c.fillStyle = kind === 'hammer' ? '#9aa3ad' : steel; if (kind === 'hammer') { c.fillRect(-4, -16, 8, 5.4); c.strokeRect(-4, -16, 8, 5.4); c.strokeStyle = gold; c.lineWidth = 0.8; c.strokeRect(-3.2, -15.2, 6.4, 3.8); } else { c.beginPath(); c.arc(0, -13, 3.2, 0, 7); c.fill(); c.stroke(); } }
    else if (kind === 'spear') { line(0, 6, 0, -21, '#1b140d', 2); line(0, 6, 0, -21, wood, 1); c.fillStyle = steel; c.beginPath(); c.moveTo(0, -27); c.lineTo(2.4, -20); c.lineTo(-2.4, -20); c.closePath(); c.fill(); c.stroke(); }
    c.restore();
  }
  function shieldGlyph(c, kind, x, y, dir, s) {
    c.save(); c.translate(x, y); c.scale(dir * s, s); ink(c, 1);
    if (kind.indexOf('h:') === 0) { var hm = herald(kind.slice(2)); c.beginPath(); c.moveTo(-4.2, -5); c.lineTo(4.2, -5); c.lineTo(4.2, 1); c.lineTo(0, 7.5); c.lineTo(-4.2, 1); c.closePath(); c.fillStyle = '#e8e2d4'; c.fill(); if (hm) { c.save(); c.clip(); c.drawImage(hm, -4.2, -5, 8.4, 13); c.restore(); } c.stroke(); c.restore(); return; }
    if (kind === 'round') { c.fillStyle = '#a8262b'; c.beginPath(); c.arc(0, 0, 5.2, 0, 7); c.fill(); c.stroke(); c.fillStyle = '#e9c352'; c.beginPath(); c.arc(0, 0, 1.6, 0, 7); c.fill(); c.strokeStyle = '#e8e2d4'; c.beginPath(); c.arc(0, 0, 3.6, 0, 7); c.stroke(); }
    else { c.fillStyle = '#c0392b'; c.beginPath(); c.moveTo(-4, -5); c.lineTo(4, -5); c.lineTo(4, 1); c.lineTo(0, kind === 'kite' ? 9 : 6); c.lineTo(-4, 1); c.closePath(); c.fill(); c.stroke(); c.fillStyle = '#e9c352'; c.fillRect(-0.7, -4, 1.4, 6); c.fillRect(-2.4, -2, 4.8, 1.3); }
    c.restore();
  }
  function furDots(c, x, y, w, h) { c.fillStyle = '#1b1b1b'; for (var i = 0; i < 6; i++) { c.fillRect(x + (w * (i % 3 + 0.5)) / 3, y + h * (i < 3 ? 0.3 : 0.75), 1, 1.8); } }
  var HER = {};
  function herald(n) { var h = HER[n]; if (!h) { h = HER[n] = new Image(); try { h.src = 'img/herald_' + n + '.png'; } catch (_) { } } return h.complete && h.naturalWidth ? h : null; }
  function banner(c, kind, x, y, col) {
    if (kind.indexOf('h:') === 0) { var im = herald(kind.slice(2)); c.save(); c.translate(x, y); c.strokeStyle = '#1b140d'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(0, 2); c.lineTo(0, -24); c.stroke(); c.strokeStyle = '#8a6a3e'; c.lineWidth = 0.9; c.stroke(); if (im) { c.drawImage(im, 0, -24, 11, 17.5); c.strokeStyle = '#1b140d'; c.lineWidth = 0.7; c.strokeRect(0, -24, 11, 17.5); } else { c.fillStyle = '#a8262b'; c.fillRect(0, -24, 11, 17.5); } c.restore(); return; }
    var body = { standard: col || '#a8262b', lions: '#b3262b', lis: '#27408f', norman: '#b3262b', eagle: '#e9c352', crescent: '#1f6b46', tug: '#e8e2d4', raven: '#1d2230' }[kind] || '#a8262b';
    c.save(); c.translate(x, y); c.strokeStyle = '#1b140d'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(0, 2); c.lineTo(0, -22); c.stroke();
    c.strokeStyle = '#8a6a3e'; c.lineWidth = 0.9; c.stroke(); c.fillStyle = body; ink(c, 0.7);
    if (kind === 'tug') { for (var i = 0; i < 3; i++) { c.beginPath(); c.moveTo(0, -17 + i); c.lineTo(8 - i, -13 + i * 2.5); c.lineTo(0, -12 + i * 2); c.closePath(); c.fill(); c.stroke(); } c.fillStyle = '#e9c352'; c.beginPath(); c.arc(0, -23, 1.8, 0, 7); c.fill(); c.restore(); return; }
    c.beginPath(); c.moveTo(0, -22); c.lineTo(9, -20.5); c.lineTo(7, -17.5); c.lineTo(9, -14.5); c.lineTo(0, -13); c.closePath(); c.fill(); c.stroke();
    c.fillStyle = kind === 'eagle' ? '#111' : kind === 'raven' ? '#c9ced8' : '#e9c352';
    if (kind === 'lis') { c.fillRect(3.4, -19.3, 1.8, 3.4); } else if (kind === 'lions' || kind === 'norman') { c.fillRect(2.6, -19.6, 3.6, 1.2); c.fillRect(2.6, -16.8, 3.6, 1.2); } else if (kind === 'eagle') { c.fillRect(3.4, -19, 2.6, 3); }
    else if (kind === 'crescent') { c.beginPath(); c.arc(4.4, -17.6, 2.3, 0.6, 5.7); c.fill(); } else if (kind === 'raven') { c.beginPath(); c.ellipse(4.4, -17.6, 2.2, 1.1, 0.4, 0, 7); c.fill(); }
    c.restore();
  }
  function aura(c, sx, sy, r, half) {
    var rx = r * 22 * 0.5, ry = r * 11 * 0.5;   /* a tile is 22 x 11 px on screen at zoom 1 (w2s), so r tiles of radius */
    c.save(); c.globalAlpha = half ? 0.35 : 0.5; c.setLineDash([5, 5]); c.lineWidth = 1.3; c.strokeStyle = '#ffd77a'; c.fillStyle = 'rgba(255,215,122,.06)';
    c.beginPath(); c.ellipse(sx, sy + 1.5, rx * 2, ry * 2, 0, 0, 7); c.fill(); c.stroke(); c.restore();
  }
  /* the frame painted with a colour wash clipped to its own pixels (gilded plate, a lamellar coat): one small offscreen, one unit */
  function tinted(f, col, a, sc) {
    var w = f.img.width, h = f.img.height; if (!OFF) OFF = document.createElement('canvas'); if (OFF.width < w || OFF.height < h) { OFF.width = Math.max(OFF.width, w); OFF.height = Math.max(OFF.height, h); }
    var g = OFF.getContext('2d'); g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1; g.clearRect(0, 0, OFF.width, OFF.height); g.drawImage(f.img, 0, 0);
    if (f.p && f.p.width) g.drawImage(f.p, f.pb[0], f.pb[1], f.pb[2], f.pb[3]);
    g.globalCompositeOperation = 'source-atop'; g.globalAlpha = a; g.fillStyle = col; g.fillRect(0, 0, w, h); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
    var m = SPRM[f.key], cx = m ? m[2] : w / 2, cy = m ? m[3] : h, K2 = DIR_K * sc; ctx.drawImage(OFF, 0, 0, w, h, -cx * K2, -cy * K2, w * K2, h * K2);
  }
  /* The whole king: ring under, body (reused set, non-uniform scale, waddle or strut), cape, armour wash, crown/hair, weapon, shield, banner. Returns true when it drew. */
  function draw(u, ds, sx, sy, G) {
    var L = look(u), c = ctx, moving = u.moving, wad = L.waddle && moving ? 1 : 0, str = L.strut && moving ? 1 : 0;
    var roll = wad ? Math.sin(u.anim * 1.9) * 0.085 : 0, bob = wad ? Math.abs(Math.sin(u.anim * 1.9)) * 2.2 : str ? Math.abs(Math.sin(u.anim * 1.6)) * 0.9 : 0;
    var sel = typeof selection !== 'undefined' && selection.indexOf(u) >= 0, dir = (u.face || 1) < 0 ? -1 : 1, mt = L.mounted;
    if (sel && !(u.recS > 0)) aura(c, sx, sy, (u._kst || stats(effLoadout())).auraR, false);
    if (L.styleSet) { c.save(); c.globalAlpha = 0.55; c.strokeStyle = STYLE_COL[L.styleSet]; c.lineWidth = 1.4; c.beginPath(); c.ellipse(sx, sy + 1.5, mt ? 17 : 11, mt ? 7.5 : 5, 0, 0, 7); c.stroke(); c.restore(); }
    var cp = L.cape, hh = (mt ? 20 : 17) * L.sy, w = (mt ? 3.6 : 4.6) * L.sx;
    if (L.birds === 'wolves') { c.save(); c.fillStyle = '#7d8087'; ink(c, 0.7); [-1, 1].forEach(function (k) { c.beginPath(); c.ellipse(sx + k * 15, sy + 1, 4.6, 2.2, 0, 0, 7); c.fill(); c.stroke(); c.beginPath(); c.arc(sx + k * 19.4, sy - 1, 1.8, 0, 7); c.fill(); c.stroke(); }); c.restore(); }
    if (cp && cp.kind && !(L.set === 'monk' && cp.kind === 'robe')) {   /* cape / robe / mantle: BEHIND the body, in the king's own colours (the reused cloth mask still follows the team) */
      c.save(); c.translate(sx, sy - bob); c.rotate(roll); var spread = cp.kind === 'mantle' ? 1.12 : cp.kind === 'robe' ? 0.8 : 0.95;
      c.fillStyle = cp.col; ink(c); c.beginPath(); c.moveTo(-w * 0.55, -hh); c.lineTo(w * 0.55, -hh); c.lineTo(w * spread, -2); c.lineTo(-w * spread, -2); c.closePath(); c.fill(); c.stroke();
      c.fillStyle = cp.trim; c.fillRect(-w * spread, -3, w * spread * 2, 1.4);
      if (cp.ermine) { c.fillStyle = '#f6f2ea'; c.fillRect(-w * spread - 1.6, -hh + 2, 2.4, hh - 3); c.fillRect(w * spread - 0.8, -hh + 2, 2.4, hh - 3); furDots(c, -w * spread - 1.4, -hh + 3, 2, hh - 6); furDots(c, w * spread - 0.6, -hh + 3, 2, hh - 6); }
      c.restore();
    }
    c.save(); c.translate(sx, sy - bob); c.rotate(roll); c.scale(L.sx, L.sy);
    var done = false;
    if (G && G.knights && L.set === 'gendarme') {   /* the Gendarme variant (steel grade, cloth, plume) follows the worn pieces, not the team's own civ */
      var tcv = typeof TEAM_CIV !== 'undefined' ? TEAM_CIV : null, old = tcv ? tcv[u.team] : null;
      if (tcv && L.variantCiv) tcv[u.team] = L.gilt ? L.variantCiv + '|gilt' : L.variantCiv;   /* gilded plate: the realm's own variant with the steel graded to gold (knight_variants.js), so the caparison and plume survive */
      try { done = G.knights(ds, 0, 0); } finally { if (tcv) tcv[u.team] = old; }
    }
    if (!done) { if ((L.gilt || L.tint) && ds.img && ds.img.width > 0) tinted(ds, L.gilt ? '#e0b43c' : L.tint, L.gilt ? 0.34 : L.tintA, u.big || 1); else G.frame(ds, 0, 0, u.big || 1); }
    c.restore();
    var hy = (HEAD_Y[L.set] || 30) * L.sy * (u.big || 1), by = sy - bob;
    if (L.pauldrons) { c.save(); c.fillStyle = '#9aa3ad'; ink(c, 0.8); [-1, 1].forEach(function (k) { c.beginPath(); c.arc(sx + k * 8 * L.sx, by - 23 * L.sy, 4.4, 0, 7); c.fill(); c.stroke(); }); c.restore(); }
    if (cp && cp.ermine) { c.save(); c.fillStyle = '#f6f2ea'; ink(c, 0.8); c.beginPath(); c.ellipse(sx, by - hh + 1, w * 1.5, 2, 0, 0, 7); c.fill(); c.stroke(); c.restore(); }
    if (L.crown) crownGlyph(c, L.crown, sx, by - hy + 1, mt ? 0.62 : 0.8);
    if (L.shield) shieldGlyph(c, L.shield, sx - dir * (mt ? 6 : 6) * L.sx, by - (mt ? 14 : 10) * L.sy, dir, 0.62);
    if (L.weapon) weaponGlyph(c, L.weapon, sx + dir * (mt ? 7 : 6) * L.sx, by - (mt ? 13 : 8) * L.sy, dir, 0.62);
    if (L.banner) { c.save(); c.translate(sx - dir * (mt ? 12 : 8) * L.sx, by - 2); c.scale(0.55, 0.55); banner(c, L.banner, 0, 0, '#a8262b'); c.restore(); }
    if (L.birds === 'ravens') { c.save(); c.fillStyle = '#15151a'; var t0 = typeof time === 'number' ? time : 0; [-1, 1].forEach(function (k, i) { var bx = sx + k * 13, bY = by - hy - 2 + Math.sin(t0 * 3 + i * 2) * 1.5; c.beginPath(); c.ellipse(bx, bY, 2.6, 1.5, 0, 0, 7); c.fill(); c.beginPath(); c.moveTo(bx - 2, bY); c.lineTo(bx - 5, bY - 3 + Math.sin(t0 * 9 + i) * 1.4); c.lineTo(bx, bY - 0.6); c.closePath(); c.fill(); }); c.restore(); }
    return true;
  }
  /* world labels: the recovering king stands in his home building (a screen overlay, after the units) */
  function hud(c, w2sf) {
    var k = myKing(0); if (!k || !(k.recS > 0)) return; var h = k.garrisoned; if (!h || h.kind !== 'bld') return;
    var p = w2sf(h.cx, h.cy), s = tr('King {0}: recovering {1} s', k.name || K.base.name, Math.ceil(remaining(k.recS, k.recW, Date.now(), k.recT || K.recoverS, inMp())));
    c.save(); c.font = 'bold 10px sans-serif'; c.textAlign = 'center'; var w = c.measureText(s).width + 10; c.fillStyle = 'rgba(20,16,10,.78)'; c.fillRect(p[0] - w / 2, p[1] - 58, w, 15); c.fillStyle = '#ffd77a'; c.fillText(s, p[0], p[1] - 47); c.restore();
  }
  /* a lineup canvas for the screenshots and the wardrobe preview: every identity drawn by the real draw() into a 2D context */
  function setFilter(f) { if (typeof f === 'function') filter = f; }


  /* ---------------------------------------------------------------------------------------------- the Royal Wardrobe ("Your King", pause menu)
     The king is the hero of the screen: a large stage (about 60% of the height), drag or arrows to turn through the 8 baked directions, tap the stage to cycle idle / walk / attack,
     double-tap or pinch to zoom, slot chips under it open a carousel of cards (price and lock badges), selecting a card previews it live, Equip commits what you own, Reset returns to the civ look.
     The preview is the game's own renderer (draw()) pointed at the stage canvas, so every overlay (crown, plume, cape, banner, heraldry, gilding) is drawn at the preview scale on the right anchors. */
  var wd = { open: false, tab: 'looks', civ: 'all', prev: null, raf: 0, fake: null, ov: null, dir: 2, mode: 0, zoom: 1, t0: 0, ptrs: {}, lastTap: 0, pd: 0, msg: '' };
  var MODES = ['idle', 'walk', 'attack'];
  function el(t, cls, txt) { var e = document.createElement(t); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; }
  function wdLoadout() { return wd.prev || effLoadout(); }
  function hdFor(d) { for (var i = 0; i < 64; i++) { var h = i * Math.PI / 32; if (typeof dirIndex === 'function' && dirIndex(h) === d) return h; } return d * Math.PI / 4; }
  /* the stage backdrop: a castle hall (stone, a lit arched window, a flagged floor, a spotlight) so the magnified sprite sits in a scene instead of on a flat colour */
  function stageBg(g, W, H) {
    var f = g.createLinearGradient(0, 0, 0, H); f.addColorStop(0, '#1b1712'); f.addColorStop(0.62, '#2d261c'); f.addColorStop(0.621, '#3a3024'); f.addColorStop(1, '#1d1710'); g.fillStyle = f; g.fillRect(0, 0, W, H);
    g.fillStyle = 'rgba(0,0,0,.18)'; for (var y = 0; y < H * 0.62; y += H * 0.07) for (var x = ((y / (H * 0.07)) & 1) * W * 0.05; x < W; x += W * 0.1) g.fillRect(x + 2, y + 2, W * 0.1 - 4, H * 0.07 - 4);   /* masonry */
    var aw = W * 0.2, ax = W * 0.5 - aw / 2, at = H * 0.06, ab = H * 0.5; g.fillStyle = '#6f8aa8'; g.beginPath(); g.moveTo(ax, ab); g.lineTo(ax, at + aw / 2); g.arc(W * 0.5, at + aw / 2, aw / 2, Math.PI, 0); g.lineTo(ax + aw, ab); g.closePath(); g.fill();
    g.strokeStyle = '#17120c'; g.lineWidth = Math.max(2, W * 0.006); g.stroke(); g.beginPath(); g.moveTo(W * 0.5, at); g.lineTo(W * 0.5, ab); g.moveTo(ax, (at + ab) / 2); g.lineTo(ax + aw, (at + ab) / 2); g.stroke();
    g.fillStyle = 'rgba(160,190,220,.10)'; g.beginPath(); g.moveTo(ax, ab); g.lineTo(ax + aw, ab); g.lineTo(W * 0.78, H * 0.92); g.lineTo(W * 0.22, H * 0.92); g.closePath(); g.fill();
    var sp = g.createRadialGradient(W * 0.5, H * 0.66, 0, W * 0.5, H * 0.66, W * 0.62); sp.addColorStop(0, 'rgba(255,225,160,.30)'); sp.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = sp; g.fillRect(0, 0, W, H);
    g.strokeStyle = 'rgba(0,0,0,.35)'; g.lineWidth = 1; for (var i = 1; i < 7; i++) { g.beginPath(); g.moveTo(W * (i / 7 - 0.2) , H * 0.62); g.lineTo(W * (i / 7 - 0.5) * 2.1 + W * 0.5, H); g.stroke(); }   /* floor perspective */
  }
  function figureHeight(L) { return L.mounted ? 52 : 32; }   /* game px of the whole figure with its crown at DIR_K: what the stage scales to 60% */
  function wdDraw(ts) {
    if (!wd.open) return; wd.raf = requestAnimationFrame(wdDraw);
    var cv = wd.ov.querySelector('canvas'); if (!cv || typeof dirSprite !== 'function' || typeof drawDirFrame !== 'function') return;
    var dpr = Math.min(3, root.devicePixelRatio || 1), r = cv.getBoundingClientRect(), W = Math.max(64, Math.round(r.width * dpr)), H = Math.max(64, Math.round(r.height * dpr));
    if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
    var g = cv.getContext('2d'), L = wdLoadout(), main = ctx, tSave = time, T = (ts || 0) / 1000;
    g.setTransform(1, 0, 0, 1, 0, 0); g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; stageBg(g, W, H);
    var u = wd.fake || (wd.fake = { kind: 'unit', id: -77, team: 0, type: 'king', king: 1, x: 0, y: 0, hp: 130, maxhp: 130, order: { type: 'idle' }, face: 1, anim: 0, moving: false, engaged: -9, fire: -9, cd: 0, big: 1 });
    u._klo = L; u.hd = hdFor(wd.dir); u.face = 1; u.lpx = u.x; u.lpy = u.y;
    var mode = MODES[wd.mode]; u.moving = mode === 'walk'; if (u.moving) u.anim += 0.09; if (mode === 'attack') { u.engaged = T; if (u.fire < 0 || T - u.fire > 1.1) u.fire = T; } else { u.fire = -9; u.engaged = -9; }
    var look = compose(L, haveSet), k = (H * 0.6 / figureHeight(look)) * wd.zoom;
    try {
      ctx = g; time = T; g.save(); g.translate(W / 2, H * 0.84); g.scale(k, k);
      var ds = dirSprite(u);
      g.fillStyle = 'rgba(0,0,0,.45)'; g.beginPath(); g.ellipse(0, 1.5, look.mounted ? 22 : 12, look.mounted ? 7 : 4, 0, 0, 7); g.fill();   /* contact shadow on the stage floor */
      if (ds) draw(u, ds, 0, 0, { frame: drawDirFrame, knights: function (f, x, y) { return !!(root.PE_KNIGHTS && PE_KNIGHTS.unit(KV_G, ctx, f, x, y, u, dirSet(u), 1)); } });
      g.restore();
    } catch (e) { try { g.restore(); } catch (_) { } } finally { ctx = main; time = tSave; }
  }
  function card(txt, sub, badge, on, locked, fn) {
    var c = el('button', 'kwCard2' + (on ? ' on' : '') + (locked ? ' locked' : '')); c.appendChild(el('b', null, txt)); if (sub) c.appendChild(el('span', null, sub)); if (badge) c.appendChild(el('i', locked ? 'lock' : 'ok', badge)); c.onclick = fn; return c;
  }
  function wdRender() {
    var ov = wd.ov; if (!ov) return; var p = P(), L = wdLoadout(), st = stats(L), tier = tierOf(L);
    ov.querySelector('.kwName').value = p.name; ov.querySelector('.kwStats').textContent = tr('HP {0}  ATK {1}  SPD {2}  ARM {3}%  Aura +{4}% / {5} tiles', st.maxhp, st.atk, st.spd, st.def, st.auraAtk, st.auraR);
    ov.querySelector('.kwTier').textContent = tr(({ commoner: 'Free king', knight: 'Armoured king', gendarme: 'Gendarme king', legendary_gendarme: 'Legendary Gendarme' })[tier]) + (wd.prev ? tr('  (previewing)') : '');
    ov.querySelector('.kwMsg').textContent = wd.msg || (wd.prev ? tr('Preview only until you press Equip. Items marked silver are not available yet.') : tr('Drag the king to turn him. Tap him to change the pose.'));
    var tabs = ov.querySelector('.kwTabs'); tabs.innerHTML = '';
    var T = [['looks', tr('Looks')]].concat(SLOTS.filter(function (s) { return s !== 'body'; }).map(function (s) { return [s, tr(s[0].toUpperCase() + s.slice(1))]; })).concat([['body', tr('Body')], ['relics', tr('Relics')]]);
    T.forEach(function (t) { var b = el('button', 'kwTab' + (wd.tab === t[0] ? ' on' : ''), t[1]); b.onclick = function () { wd.tab = t[0]; wdRender(); }; tabs.appendChild(b); });
    var fl = ov.querySelector('.kwFilter'); fl.innerHTML = ''; ['all', 'sco', 'eng', 'fra', 'spa', 'hre', 'ita', 'por'].forEach(function (k) { var b = el('button', 'kwTab small' + (wd.civ === k ? ' on' : ''), k === 'all' ? tr('All realms') : tr(CIVS[k].name)); b.onclick = function () { wd.civ = k; wdRender(); }; fl.appendChild(b); });
    var car = ov.querySelector('.kwCar'); car.innerHTML = '';
    if (wd.tab === 'looks') {
      Object.keys(IDS).forEach(function (id) { var d = IDS[id]; if (d.later || id === 'custom' || (wd.civ !== 'all' && d.civ && d.civ !== wd.civ)) return; var l = fullLoadout(d.loadout), all = SLOTS.every(function (s) { return owned(l[s]); });
        car.appendChild(card(tr(d.name), d.civ ? tr(CIVS[d.civ].name) : '', all ? (d.free ? tr('Free') : tr('Owned')) : tr('Silver'), JSON.stringify(L) === JSON.stringify(l), !all, function () { wd.prev = l; wd.msg = tr(d.desc); wdRender(); })); });
    } else {
      Object.keys(I).forEach(function (id) {
        var it = I[id]; if (it.later || (wd.tab === 'relics' ? !it.relic : it.slot !== wd.tab) || (wd.civ !== 'all' && it.civ !== wd.civ && it.civ !== 'any')) return;
        var own = owned(id), worn = L[it.slot] === id;
        car.appendChild(card(tr(it.name), it.civ !== 'any' ? tr(CIVS[it.civ].name) : '', own ? (it.silver ? tr('Owned') : tr('Free')) : tr('{0} silver', it.silver), worn, !own, function () { wd.prev = Object.assign({}, wdLoadout()); wd.prev[it.slot] = id; wd.msg = tr(it.desc) + (own ? '' : ' ' + tr('Not available yet: silver purchases are not open.')) + (it.provenance ? ' [' + it.provenance + ']' : ''); wdRender(); }));
      });
    }
  }
  function wdEquip() {
    if (!wd.prev) { wd.msg = tr('Nothing to equip.'); wdRender(); return; }
    var pf = P(), cur = effLoadout(), nl = Object.assign({}, cur), skipped = 0, changed = 0;
    SLOTS.forEach(function (sl) { var id = wd.prev[sl]; if (id === cur[sl]) return; if (owned(id)) { nl[sl] = id; changed++; } else skipped++; });
    if (changed) { pf.loadout = nl; pf.identity = 'custom'; save(); refresh(); }
    wd.prev = null; wd.msg = skipped ? tr('{0} item(s) need silver and were not equipped.', skipped) + (changed ? tr(' The rest is equipped.') : '') : tr('Equipped.'); wdRender();
  }
  function wdReset() { var p = P(); p.loadout = fullLoadout(null); p.identity = 'king_john'; save(); refresh(); wd.prev = null; wd.msg = tr('Back to your realm\'s free king.'); wdRender(); }
  function wdOpen() {
    if (!wd.ov) {
      var css = el('style'); css.textContent = '#kingOv{position:fixed;inset:0;display:none;z-index:31;background:#120e09;color:#f0e6c8;font-family:Palatino,Georgia,serif;padding:env(safe-area-inset-top) env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left);-webkit-user-select:none;user-select:none;touch-action:none}'
        + '#kingOv .kwWrap{height:100%;display:grid;grid-template-rows:58% 1fr;grid-template-columns:1fr}#kingOv .kwStage{position:relative;min-height:0}#kingOv canvas{width:100%;height:100%;display:block;filter:contrast(1.06) saturate(1.08);touch-action:none}'
        + '#kingOv .kwArr{position:absolute;top:44%;width:44px;height:44px;border-radius:22px;border:1px solid #8a6a3e;background:rgba(36,28,18,.75);color:#f0e6c8;font-size:22px}#kingOv .kwPanel{min-height:0;overflow:auto;padding:6px 10px 8px;display:flex;flex-direction:column;gap:5px}'
        + '#kingOv .kwHead{position:absolute;left:10px;top:8px;right:10px;display:flex;gap:6px;align-items:center}#kingOv .kwName{flex:1;max-width:240px;min-width:0;padding:6px 8px;border-radius:6px;border:1px solid #8a6a3e;background:rgba(23,17,8,.8);color:#f0e6c8;font:inherit;font-size:16px}'
        + '#kingOv .kwBtn{padding:8px 12px;border-radius:8px;border:1px solid #8a6a3e;background:#35291a;color:#f0e6c8;font:inherit;font-size:14px;min-height:40px}#kingOv .kwBtn.pri{background:#7a5a24}#kingOv .kwInfo{position:absolute;left:10px;bottom:6px;right:10px;font-size:12px;text-shadow:0 1px 2px #000}#kingOv .kwTier{color:#ffd77a;font-size:14px}'
        + '#kingOv .kwTabs,#kingOv .kwFilter,#kingOv .kwCar{display:flex;gap:6px;overflow-x:auto;flex:none;-webkit-overflow-scrolling:touch;touch-action:pan-x}#kingOv .kwTab{flex:none;padding:6px 11px;border-radius:14px;border:1px solid #8a6a3e;background:#2a2014;color:#f0e6c8;font:inherit;font-size:13px;min-height:34px}#kingOv .kwTab.small{font-size:11px;min-height:28px;padding:3px 9px}#kingOv .kwTab.on{background:#7a5a24}'
        + '#kingOv .kwCard2{flex:none;width:132px;min-height:78px;padding:7px;border-radius:9px;border:1px solid #5a4528;background:#241c12;color:#f0e6c8;text-align:left;font:inherit;display:flex;flex-direction:column;gap:2px}#kingOv .kwCard2 b{font-size:13px}#kingOv .kwCard2 span{font-size:11px;opacity:.7}#kingOv .kwCard2.on{border-color:#e9c352}#kingOv .kwCard2 i{margin-top:auto;font-style:normal;font-size:11px}#kingOv .kwCard2 i.lock{color:#ffb070}#kingOv .kwCard2 i.ok{color:#9fe08a}'
        + '#kingOv .kwMsg{font-size:12px;opacity:.85;min-height:30px}#kingOv .kwAct{display:flex;gap:8px;margin-top:auto;padding-top:4px}#kingOv .kwStats{font-size:12px}'
        + '@media (orientation:landscape){#kingOv .kwWrap{grid-template-rows:1fr;grid-template-columns:58% 1fr}}';
      document.head.appendChild(css);
      var ov = el('div'); ov.id = 'kingOv'; ov.setAttribute('role', 'dialog'); ov.setAttribute('aria-label', tr('Your King')); var wr = el('div', 'kwWrap'), stg = el('div', 'kwStage'), cv = el('canvas'); stg.appendChild(cv);
      var hd = el('div', 'kwHead'); var nm = el('input', 'kwName'); nm.type = 'text'; nm.maxLength = 20; nm.setAttribute('aria-label', tr('King name')); nm.addEventListener('keydown', function (e) { e.stopPropagation(); }); hd.appendChild(nm);
      var sv = el('button', 'kwBtn', tr('Name')); sv.onclick = function () { nm.value = setName(nm.value); wd.msg = tr('Name saved (free).'); wdRender(); }; hd.appendChild(sv); var cl = el('button', 'kwBtn', tr('Close')); cl.onclick = wdClose; hd.appendChild(cl); stg.appendChild(hd);
      var inf = el('div', 'kwInfo'); inf.appendChild(el('div', 'kwTier')); inf.appendChild(el('div', 'kwStats')); stg.appendChild(inf);
      var la = el('button', 'kwArr', '‹'), ra = el('button', 'kwArr', '›'); la.style.left = '8px'; ra.style.right = '8px'; la.setAttribute('aria-label', tr('Turn left')); ra.setAttribute('aria-label', tr('Turn right'));
      la.onclick = function () { wd.dir = (wd.dir + 7) % 8; }; ra.onclick = function () { wd.dir = (wd.dir + 1) % 8; }; stg.appendChild(la); stg.appendChild(ra);
      /* drag = turn (one direction per 38 px), tap = next pose, double-tap = zoom, two fingers = pinch */
      var ptr = wd.ptrs, acc = 0;
      cv.addEventListener('pointerdown', function (e) { cv.setPointerCapture && cv.setPointerCapture(e.pointerId); ptr[e.pointerId] = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, t: Date.now() }; wd.pd = 0; acc = 0; });
      cv.addEventListener('pointermove', function (e) { var q = ptr[e.pointerId]; if (!q) return; var ids = Object.keys(ptr);
        if (ids.length === 2) { var a = ptr[ids[0]], b = ptr[ids[1]]; q.x = e.clientX; q.y = e.clientY; var d = Math.hypot(a.x - b.x, a.y - b.y); if (wd.pd) wd.zoom = Math.max(0.7, Math.min(2.2, wd.zoom * d / wd.pd)); wd.pd = d; return; }
        acc += e.clientX - q.x; q.x = e.clientX; q.y = e.clientY; while (acc > 38) { acc -= 38; wd.dir = (wd.dir + 1) % 8; } while (acc < -38) { acc += 38; wd.dir = (wd.dir + 7) % 8; } });
      var up = function (e) { var q = ptr[e.pointerId]; delete ptr[e.pointerId]; wd.pd = 0; if (!q) return; if (Math.abs(q.x0 - e.clientX) < 8 && Math.abs(q.y0 - e.clientY) < 8 && Date.now() - q.t < 400) { var n = Date.now(); if (n - wd.lastTap < 320) { wd.zoom = wd.zoom > 1.2 ? 1 : 1.5; wd.lastTap = 0; } else { wd.lastTap = n; wd.mode = (wd.mode + 1) % 3; wd.t0 = 0; } } };
      cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
      var pn = el('div', 'kwPanel'); pn.appendChild(el('div', 'kwTabs')); pn.appendChild(el('div', 'kwFilter')); pn.appendChild(el('div', 'kwCar')); pn.appendChild(el('div', 'kwMsg'));
      var ac = el('div', 'kwAct'); var eq = el('button', 'kwBtn pri', tr('Equip')); eq.onclick = wdEquip; var rs = el('button', 'kwBtn', tr('Reset')); rs.onclick = wdReset; ac.appendChild(eq); ac.appendChild(rs); pn.appendChild(ac);
      wr.appendChild(stg); wr.appendChild(pn); ov.appendChild(wr); document.body.appendChild(ov); wd.ov = ov;
    }
    wd.open = true; wd.prev = null; wd.msg = ''; wd.zoom = 1; wd.mode = 0; wd.ov.style.display = 'block'; wdRender(); cancelAnimationFrame(wd.raf); wd.raf = requestAnimationFrame(wdDraw);
  }
  function wdClose() { wd.open = false; if (wd.ov) wd.ov.style.display = 'none'; cancelAnimationFrame(wd.raf); wd.prev = null; }
  function wireMenu() {
    if (typeof document === 'undefined') return; var b = document.getElementById('pmKing'); if (!b) return;
    var upd = function () { b.hidden = !on() || inMp(); }; upd(); try { if (root.PE_CFG) PE_CFG.onChange(upd); } catch (_) { }
    b.addEventListener('click', function (e) { e.stopPropagation(); wdOpen(); });
  }
  if (typeof document !== 'undefined') { if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wireMenu); else wireMenu(); }
  /* how crisp is the king at this size? the real alpha height of the frame he is drawn from, in baked px (the docs table is made from this) */
  function measure(u) {
    var ds = dirSprite(u), L = look(u); if (!ds || !ds.img) return null; var w = ds.img.width, h = ds.img.height, c = document.createElement('canvas'); c.width = w; c.height = h; var g = c.getContext('2d'); g.drawImage(ds.img, 0, 0);
    var d = g.getImageData(0, 0, w, h).data, y0 = h, y1 = 0; for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) if (d[(y * w + x) * 4 + 3] > 24) { if (y < y0) y0 = y; if (y > y1) y1 = y; }
    return { set: L.set, cell: w + 'x' + h, figureH: y1 - y0 + 1 };
  }

  root.PE_KING = {
    K: K, SLOTS: SLOTS, CATALOG_SLOT_MAP: CATALOG_SLOT_MAP, CATALOG_SLOT_NONE_WHY: CATALOG_SLOT_NONE_WHY, ITEMS: I, IDENTITIES: IDS, FREE_LOADOUT: FREE_LOADOUT, VER: VER, KEY: KEY,
    on: on, load: load, save: save, profile: P, migrate: migrate, blankProfile: blankProfile, exportEnvelope: exportEnvelope, importEnvelope: importEnvelope,
    sanitizeName: sanitizeName, styleOf: styleOf, CIVS: CIVS, LATER_IDS: LATER_IDS, effLoadout: effLoadout, STYLE_COL: STYLE_COL, setName: setName, setFilter: setFilter, fullLoadout: fullLoadout, sumFx: sumFx, stats: stats, tierOf: tierOf, compose: compose, remaining: remaining, fleeSpot: fleeSpot,
    auraFor: auraFor, benefits: benefits, owned: owned, trusted: trusted, applyEntitlements: applyEntitlements, canEquip: canEquip, equip: equip, unequip: unequip, applyIdentity: applyIdentity, note: note,
    myKing: myKing, homeOf: homeOf, spawn: spawn, ensure: ensure, apply: apply, refresh: refresh, fell: fell, tick: tick, auraTick: auraTick, idle: idle, selectKing: selectKing,
    wdOpen: wdOpen, wdClose: wdClose, measure: measure, wd: wd, title: title, statsHtml: statsHtml, auraLine: auraLine, draw: draw, hud: hud, look: look,
    /* hooks the engine calls */
    atk: function (u, a) { return u._kA ? a * (100 + u._kA) / 100 : a; },
    spd: function (u, v) { return u._kS ? v * (100 + u._kS) / 100 : v; },
    set: function (u) { return look(u).set; },
    dmgMul: function (t) { return t.kdef ? (100 - t.kdef) / 100 : 1; },
    devAll: function (v) { if (v !== undefined) devAll = !!v; return devAll; }, _dev: function (v) { devOn = !!v; }
  };
})(typeof window !== 'undefined' ? window : globalThis);
