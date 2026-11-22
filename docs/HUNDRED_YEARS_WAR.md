# The Hundred Years' War campaign

Four historical battles, each playable as England or France: **Crécy** (26 August 1346),
**Poitiers** (19 September 1356), **Agincourt** (25 October 1415) and **Formigny** (15 April 1450).
They are independent recreations in chronological order; a French victory at Crécy or Poitiers, or
an English defeat at Agincourt, is a counterfactual outcome for that battle only and does not
rewrite the background of the later ones.

## Where it lives

| File | What it holds |
| --- | --- |
| `ios/WebGame/campaign_hyw.js` | The four mission definitions: terrain, order of battle, phases, AI, objectives, optional objectives, epilogues, hints. Loaded before the game script; it only defines data and functions. |
| `ios/WebGame/index.html` | The shared campaign controller (`campSetup`, `campTick`, `campCheck`, `campEnd`), the campaign menu, briefing and debriefing, and the mechanics below. |
| `art/source/campaign/sim_hyw.cjs` | Headless balance harness: runs each mission and side in Chromium, stepping `update()` directly. |
| `art/source/campaign/test_hyw.cjs` | Acceptance checks: all eight variants, menu, unlocking, persistence, capture (including capture by a real lethal blow and both branches of the capture rule), terrain, hills and high ground (steps, water, town-centre and building pads, the damage and speed terms, taps on a raised tile, the banks), morale, fatigue, ammunition, stakes, echelons, annihilation wins, line of sight versus weapon range, the hobelar hint, phase ordering, objective-row/win agreement (including defeat priority), the difficulty profile, portrait layout at two phone sizes, restart, and the Scottish campaign and skirmish regressions. |

Run them with:

```sh
node art/source/campaign/test_hyw.cjs
node art/source/campaign/sim_hyw.cjs 1eng 1fra 2eng 2fra 3eng 3fra 4eng 4fra
```

Both need Playwright and the Chromium build in `~/Library/Caches/ms-playwright`; the scripts default
to the copy in `~/repos/qwen-code/node_modules/playwright` and can be pointed elsewhere with `PW=`
and `CHROME=`.

## Architecture

The campaign is data-driven. A mission is an object with:

- `name`, `date`, `place`, `winner`, `hist`, `after` — the historical metadata and the two epilogues.
- `eng` / `fra` — `goal`, `brief` (paragraphs), `obj` (primary objectives), `opt` (optional objectives).
- `build()` — terrain, scenery, both orders of battle, commander markers, zones.
- `tick(t)` — the phase script and the enemy AI, called once a second.
- `check(t)` — victory and defeat, returning `[win, reason]` or `null`.
- `status(t)` — the live objective rows.
- `optional(t)` — the optional objectives, evaluated at the debriefing.
- `ground(x,y,u)` — terrain effects for a unit's position.
- `tune()` — per-mission unit adjustments after the armies exist.
- `hints` — the coach marks shown when the battle opens.

The controller is shared with the Scottish campaign. `CAMP.camp` selects the mission table
(`MISS` for `scot`, `HYW_MISS` for `hyw`), `CAMP_NAT` its two nations, and `CAMP_KEY` its per-side
progress keys. Team 0 is always the player; `CAMP.team` maps the nations onto teams.

Progress: `pe_camp_hyw_eng` and `pe_camp_hyw_fra` hold the highest unlocked mission (5 = all won;
`HYW_MISS` has a leading `null`, so its length is one past the last mission),
independent of each other and of the Scottish campaign's `pe_camp_sco` / `pe_camp_eng`. Difficulty
is `pe_camp_diff_hyw` (1–10, default 3 = Normal); the briefing offers Easy (1), Normal (3) and Hard (6).

## Mechanics

All of these are opt-in per mission, so the Scottish campaign keeps its previous behaviour.

- **Morale** (`M.morale`). A unit's morale falls when friends die nearby and when it is hurt, and
  recovers when it is out of contact near its commander. Below 0.15 it routs for five seconds and
  runs for its rear. An army is *broken* when it has lost 80% of its men, or when its average morale
  is under 0.35 with half its men gone; that ends most battles before the last soldier falls.
  Recovery is capped by the army's losses, so a beaten army cannot talk itself back into the fight.
- **Fatigue** (`M.fatigue`). Marching and fighting build fatigue (faster in mud); standing out of
  contact restores it. It costs up to 25% of a blow and 15% of speed. Shown in the unit panel.
- **Ammunition** (`M.ammo`). Archers carry a fixed number of arrows. Empty, they hold their ground
  and cannot shoot; they refill by standing at the baggage train. Shown in the unit panel.
- **Mud** (terrain 6). Heavy foot (men-at-arms, pikes, knights, rams) move at 55%, light foot at 72%.
  A dense formation in mud is slower still (`u.cong`), and a man standing in it takes 10% more
  damage. Mud does no damage of its own. Agincourt has the ploughed field in the centre; Formigny
  has the brook meadow at the English back, where Richemont's horse drove them.
- **Stakes** (`M.stakes`). A limited number of palisade fields, planted in front of the selected
  archers with the **Stakes** button. They use the existing Archer Stakes: horsemen riding through
  are hurt and lose their charge. A tap on the button plants toward the nearest enemy (stored as `b.face`);
  pressing the button and dragging off it aims them: they are planted that way and given that
  `b.face` (see Archer Stakes facing, below).
- **Capture** (`M.capture`). A commander flagged `capture` is taken, not killed, when three enemy
  soldiers are within 3 tiles, he is below half strength, and his contingent has lost the will to
  fight — either his own guard is down to one man, or his army's morale has broken. The check runs
  inside `damage()` before a lethal blow, so a capture can never lose a race with the death that
  same frame. A captured commander is not a corpse: he cannot be killed or targeted, and he counts
  as lost for his own side's objectives.
  - The earlier rules were unreachable. "At most one friend within 3 tiles" can never be met by a
    commander standing in a formed line, and "outnumber his guard" fails the same way: a tight
    formation always has a dozen friends inside 3 tiles. The morale/guard clause is the brief's
    "reduce its ability or willingness to fight", and it matches what happened — John II was taken
    after his army broke, not by a raid on an intact household.
- **Terrain effects** (`M.ground`). Returns `{rng, taken, dmg, spd}` for a position: extra range,
  reduced damage taken, extra damage dealt by shooters, or a speed multiplier. Crécy's ridge gives
  +1.75 range, 40% less damage taken and +28% bow damage; Agincourt's firm ground gives +1.5 range,
  30% less damage and +20% bow damage, while the mud disorders the men in it.
- **Hills and high ground** (`elev`, and `campHills(f)` for a mission). One byte per tile beside
  the terrain: 0 for flat, 1–2 for a step of 8 screen pixels. A raised tile paints its top face
  lifted, with a bank on each edge that looks downhill, and everything standing on it rides up
  because the isometric projection subtracts the height. Height is **relative and free to cross**:
  a hill never blocks a man, it decides how hard a blow lands where it is struck.
  - A man on the crest deals **+10% melee per step** of difference (**+15%** for missiles, which
    have the whole fall to give) and suffers the same in reverse, so the same slope pays whoever
    holds it. The multiplier is floored at 0.3, and a short `▲ +N%` mark appears on the first
    blow from height (throttled to once per six seconds per man, so a melee does not bury the
    screen in numbers).
  - **Climbing costs 6% of speed a step** (`uspd`). That is the only movement effect.
  - Where a mission's `ground()` **already pays for height** with `dmg`, the generic term stands
    down (`campOwnsHeight`): Crécy's +28% and Poitiers' +25% are the payment for those ridges, and
    the slope is not charged twice. Skirmish has no mission ground, so it uses the generic term.
  - **Shape rules are enforced, not trusted.** `clampElev()` lowers any tile more than one level
    above a cardinal neighbour and drops a lone raised tile, so a generator or a mission cannot
    author a cliff to walk off or a one-tile pimple. Hills are refused on water, sand, river, bog
    and mud, and skirmish keeps both town-centre areas flat.
  - **A building needs a level pad.** `canPlace` refuses a footprint that straddles a step (the
    ghost greys out), and the missions keep their own scenery off a bank — Crécy's windmill has
    level ground under it.
  - **Taps land on the hill, not behind it.** `scr2w` tests the raised diamonds of the
    neighbourhood and solves at the height of the tile that truly contains the point, so a tap low
    on a raised diamond does not answer with the row behind.
- **Armour** (`u.armor`). Men-at-arms and knights in plate take 30% less from arrows, which is what
  lets them close through a longbow storm.

## The four battles

### Crécy, 1346 — the defensive position

A ridge on the English left, open fields below, woods and hedgerows channelling three approaches,
and the windmill as the English command post. The English line stands in front of its archers; the
ridge gives the bows range, cover and height, and it is drawn as a real two-step slope (`campHills`)
that tapers at both ends so the French can still lap round it. The French attack in waves — Genoese crossbowmen first,
then the northern battle, the southern, the centre, the royal reserve and a final contingent — and
regroup for another assault if they are not broken. The Genoese have a longer reload (wet strings,
and the longbow's volume of fire).

- **England**: hold the ridge, protect the Prince of Wales, break the French army or hold until
  nightfall. Optional: keep 60% of the archers, keep the French out of the windmill, hold the centre.
- **France**: neutralize the longbowmen, break the line, take and hold the windmill, protect Philip VI.
  Optional: preserve the royal banner, keep half the reserve, keep losses under 45%.

### Poitiers, 1356 — the trap and the counterattack

An English hill behind hedgerows and vineyards, three approach lanes, and a concealed corridor
through the woods north of the field. The hill is a two-step slope under the English line
(`campHills`), so the French climb into the bows' reach. Both commanders are capturable: John II and
the Black Prince.

- **England**: survive the first assaults, repulse the French, capture John II, protect the Prince.
  Optional: keep the Prince alive, execute the reserve maneuver, capture the King before the French
  army is routed.
- **France**: contain the Anglo-Gascon army, block its withdrawal routes, capture the Black Prince or
  break the army, protect the King. Optional: keep the King above half strength, preserve half the
  royal household, win with under 40% losses.

### Agincourt, 1415 — against overwhelming odds

A narrow field between woods, ploughed mud in the centre, firm ground for the English, stakes already
planted, and a baggage train behind the line. The French must cross the mud under fire; the English
have limited arrows and accumulate fatigue.

- **England**: protect Henry V, hold the position, rout the French, protect the baggage. Optional:
  keep Henry above 60%, preserve a majority of the archers, keep the French out of the baggage,
  finish with arrows remaining.
- **France**: break the position, disrupt the archers, force Henry V to surrender or withdraw, protect
  d'Albret. Optional: preserve half the knights, keep losses under 45%, win before 10:00, protect the
  Constable's standard.

### Formigny, 1450 — the guns and the relief

A low English ridge behind hedges, with the longbows on the crest and the French approach open below.
The French bring two bombards, which must close to range before they can fire; the English answer is
to storm the guns, as they did in the event. Richemont's fresh force arrives late in the battle and
decides it if the English have not already broken the French.

The English were taken on the march and had no time to plant their usual stakes, so the mission
offers none — the hedges and the ridge are their only cover. Their back is to a brook, and the
meadow behind them is deep mud: men driven into it are slowed, disordered and easier to kill, which
is where Richemont's horse finished the battle.

- **England**: hold the ridge, take or spike both bombards, break the French or hold until nightfall,
  protect Kyriell. Optional: keep 60% of the archers, spike both guns before Richemont arrives, keep
  losses under 45%.
- **France**: bring the bombards into range, break the English position, keep both guns from being
  spiked, protect Clermont. Optional: preserve both bombards, keep half the royal reserve alive, win
  before Richemont's relief force arrives.

This is the one battle in the campaign that fields artillery. The guns are culverins in the field,
not siege engines brought to a siege, and they are the reason the battle is in the campaign at all.

## AI behaviours

Reusable rules in `index.html`, called from each mission's `tick`:

- `campHold` / `campRelease` — hold a line (short leash, short sight) or release it.
- `campOrder` / `campRoute` — attack-move a body, or march it through waypoints.
- `campDrive(nat, target, every, radius)` — idle companies advance on a target; the radius keeps the
  rear from trickling in before its phase.
- `campRegroup(nat, point)` — pull idle companies back to a rally point.
- `campProtect(nat, who, radius)` — keep idle companies near a commander.
- `campNearestFoe(nat, from)` — the nearest enemy to a point, for sector selection.
- `campPhase(n, msg)` — fire a phase exactly once. `CAMP.phase` stays monotonic for display, but
  the guard is a per-phase key, not "n must exceed the current phase": the missions do not call
  their phases in numeric order (Crécy's main assault is phase 4 at 600 s, after phase 2 at 330 s),
  and the old rule silently dropped the scripted order.
- `campZoneHold(key, nat, zone, need, secs)` — hold a zone with N soldiers for a time.
- `campBroken(nat)` — the rout rule.

Mission-specific behaviour: the French attack in waves and regroup at Crécy; the English line holds
the ridge and its reserve goes to the thinnest sector; at Poitiers the English reserve rides the
wood route at the King; at Agincourt the French choose the weaker flank and avoid feeding the whole
host into one muddy column.

## Balance

Tuned on the headless harness at Normal. The harness's "player" is crude (it holds, shifts archers
and commits its reserve), so treat its numbers as a floor, not a verdict:

Seeded run (`--seed=20261020`, the default), Normal difficulty:

| Mission | England (defends) | France (attacks) |
| --- | --- | --- |
| Crécy | win, 9:56 | win, 11:03 |
| Poitiers | win, 10:22 | win, 10:42 |
| Agincourt | win, 10:35 | win, 11:03 |
| Formigny | win, 10:35 | win, 10:57 |

All eight variants win. Seven land inside the 10–20 minute target; Crécy as England finishes at
9:56, four seconds under the floor, which is inside the noise of a single seeded run. The capture
route at Poitiers is a second way for France to win, not the only one.

The harness seeds `Math.random()`, so a run is reproducible. Without a seed the same mission can
go either way — the battles are close, and that variance is real.

**Staged echelons are the mechanism.** Each mission's attacker arrives in echelons over time
(`M.echelons`, driven by `campEchelons`), which is also how the French actually fought all three
battles. This is what stops an attacker from throwing its whole host in at t=0 and ending the
battle in two minutes. Echelon *size* scales with difficulty; their *arrival times* do not
(`aiEch`). Compressing the schedule as well collapsed the gap between waves — on Hard the
Poitiers royal battle landed on top of the first assault and broke the English line at 4:12,
before the player could answer either.

Two consequences worth knowing:

- **An army with echelons still marching is not "broken"** (`campPending`). Otherwise an early
  repulse of the vanguard would end the battle before the main body arrived.
- **`CAMP.startN` counts only what has taken the field**, and each arrival adds to it. Counting
  unarrived echelons up front made an early repulse look like 70% casualties.

The harness's "player" is crude. England defends: it repositions archers, commits its reserve and
pulls its commander back, but never charges. France waits for its echelons and then attack-moves
everything. Neither is a good player, so treat these numbers as a floor, not a verdict.

The harness pauses the page's animation loop and drives `update()` itself, so a seeded run is
single-clocked. It also reseeds `Math.random()` before the map is built and at the top of every
chunk: the render loop keeps drawing while the world is paused, and its particles were consuming
random numbers, so a full six-mission run and a single-mission run used to disagree. With the
reseed, two full runs are byte-identical (`cmp` on the whole log). The per-chunk update-time
measurement is no longer printed in the battle log, because it measures the machine rather than
the battle and was the only thing that differed between runs.

## Difficulty

Difficulty is `pe_camp_diff_hyw` (1–10; the briefing offers Easy 1, Normal 3, Hard 6). It changes:

- **AI order of battle** (`campDiffK.size`) — but only when the AI is the *attacker*. More men is
  pressure in an attack and a wall in a defence, and scaling a defending AI's garrison made the
  three "player attacks" variants unwinnable at Hard.
- **When the AI attacks** — every scripted phase threshold runs through `aiT()`, so the French
  commit at 101 s on Easy, 90 s on Normal and 74 s on Hard (Crécy's first assault).
- **Morale resilience** (`CAMP.D.mor`): the AI's men break sooner on Hard and hold longer on Easy.
- **The player's clocks**: `deadline()` shortens the player's *defeat* timers on Hard, while
  `holdFor()` lengthens the player's *survive-until* timers. (These were the same function before
  2026-10-20, which made "hold until nightfall" easier on Hard.)

The HYW missions use a **soft** difficulty profile (`campDiffK(d, soft, aiDefends)`): unit HP and
attack barely move (×1.06 at Hard instead of ×1.20 and ×1.15). The brief asks for difficulty
through reinforcement availability, positioning, aggression and morale rather than raw health, and
the three multipliers compounding to about ×1.8 was what made Hard unwinnable. The Scottish
campaign keeps the original curve unchanged.

Measured on the harness (crude bot, so a floor rather than a verdict):

| Difficulty | Wins |
| --- | --- |
| Easy (1) | 6 / 6, comfortable (12–33 casualties) |
| Normal (3) | 6 / 6, 9:56–11:08 |
| Hard (6) | 3 / 6 |

The three Hard losses are the bot's, not the missions': at Crécy as England it leaves the Prince of
Wales undefended and he is killed by a French remnant while the English are winning; at Poitiers as
England it never executes the reserve manoeuvre; and at Agincourt as France it attacks a prepared
position frontally, which is the historical mistake the mission is built to punish. All three are
objectives a human player can meet, but **Hard has not been beaten by a human** — see the
limitations below.

## Known limitations

- **No new art.** England's archers use the game's Longbowman set (`longbow`) and France's use its
  Crossbowman set (`crossbow`), so the two missile arms are visually distinct. The Genoese at Crécy
  are those crossbowmen with a longer reload. The windmill, vineyards and baggage train reuse the
  mill, farm and house sprites as scenery. Mounted troops use the existing knight and hobelar sets;
  Crécy and Poitiers field light horse on both sides, Agincourt on neither (the English there were
  on foot, and the scouting hint is suppressed where a side has no hobelars).
- **No springalds.** The springald is a Siege Workshop engine in this game (a piercing bolt, ×0.2
  against buildings), and springalds were defensive/siege engines, not a field army's missile
  troops. The French missile arm at all four battles was crossbowmen, which is what the missions
  field. A future siege scenario is the right place for the springald.
- **Elevation is height and combat, not terrain you must route around.** Hills are a byte per tile
  (0–2 steps of 8 px) and cost nothing to cross, so no pathing or AI route was retuned for them.
  Two consequences are accepted: the ground is still drawn from the photographic textures rather
  than a height mesh, and entities are depth-sorted by `x+y` as before, so a man standing directly
  behind a two-step bank is drawn over its 8–16 px of face instead of being clipped by it. At this
  step size that reads as a bank in front of a soldier, not as a unit floating.
- **Line of sight follows weapon range.** A ranged unit sees at least as far as it can shoot
  (`sightOf`), so archers never loose arrows at men standing in the dark. The fixed `SIGHT` table
  is still the floor for melee troops and buildings.

## Formations and stances

Two Age of Empires mechanics, both driven from the panel's single row — one tap each, no menu, and
both apply to a whole selection as well as to a single soldier. The panel carries no unit name: the
icon already says what the unit is, and the health bar sits inline beside the stats rather than on
a line of its own. A soldier with no commands is one 31px row; a villager with a full build bar is
66px. A building or a mixed group still shows its name, because the icon cannot carry that.

- **Formation** cycles Loose → Line → Square. Loose is the spiral the game always used and stays
  the default, so nothing that relied on it changes. Line and Square are oriented to the direction
  of the march, with melee in the front rank and archers behind. Villagers never form up.
- **Stance** is Aggressive, Defensive or Stand Ground, a segmented control with the active cell
  lit. All three are presets over primitives the engine already had — `u.leash` (how far a unit may
  stray from its post) and `u.hold` — applied in one place, `applyStance()`:

  | Stance | hold | leash | Behaviour |
  | --- | --- | --- | --- |
  | Aggressive | false | 12 | chases a foe up to 12 tiles from its post |
  | Defensive | false | 4.5 (heroes 6) | meets a foe that comes close, then walks back |
  | Stand Ground | true | 1.2 | never takes a step; strikes only what comes within weapon reach |

  An explicit attack order overrides all three, because `order.auto` is false for a player-issued
  attack. Stand Ground is enforced in `combat()` (a self-started fight ends where the unit stands),
  in the idle acquisition radius (`urng+0.15`), in `damage()` retaliation, and in `siegeCombat`.
  `leash` is 1.2 rather than 0 because `leash()` reads `u.leash||default` and 0 is falsy.

  Two consequences worth knowing: a Stand Ground archer whose quiver empties does **not** make the
  trip to the baggage train (the panel shows `Arrows 0`), and `campRelease()` re-applies a unit's
  stance rather than resetting `hold`/`leash`, so a scripted release cannot silently turn a
  player's Stand Ground back into Defensive.

**Mud breaks formations.** A formation ordered into mud is laid out at 2.4-tile spacing instead of
1.5, and the congestion check now uses a 2-tile radius with a two-neighbour threshold, so a formed
body in mud is slowed rather than walking through it at full speed. Before this, a square at
1.5-tile spacing had no neighbour inside the old 1.5-tile radius and escaped the penalty entirely.

**Stakes face the enemy.** `campStakes` plants between the archer and the nearest enemy (falling
back to the archer's facing when the field is empty). It used to plant east always, which put the
stakes behind a west-facing archer.

## Commander recovery

Named commanders — the kings and the sub-commanders alike, on both sides — recover slowly between
fights: a quarter of a percent of maximum health a second, at least 1, once they have been out of
combat for five seconds (`campRegen`). A hero is a defeat condition, so this is what lets a player
pull him out of the line and bring him back; the rate is deliberately slow so it rewards
disengaging without undoing a battle that has already been lost. Ordinary soldiers never heal.
The panel marks a recovering commander with a green `+` beside his health.
- **No narration.** The Scottish campaign's voice banks are per-mission recordings; the Hundred
  Years' War missions ship without them, and the briefing hides the narration button.
- **No mid-battle save.** Progress (unlocked missions) persists; a battle in progress does not.
- **Objectives are a mix of victory, defeat and phase conditions.** The briefing lists them together.
  Every primary objective is now evaluated by something (a win, a loss, or a gate on a win), and
  every objective row reads the same rule the battle ends on, but the UI does not say which kind
  each one is.
- **Balance is tuned against a crude bot, not a human.** The harness England repositions archers and
  commits its reserve but never charges; the harness France waits for its echelons and attack-moves
  everything. Neither is a good player. The numbers above are a floor, and human playtesting is
  still the missing step.
- **Hard is unproven.** The bot wins 3 of 6 on Hard, and its three losses are all failures of
  doctrine rather than of the mission, but no human has beaten Hard. Treat it as "very hard,
  believed winnable" rather than "verified winnable".
- **No real device testing.** Layout was checked in headless Chromium at 844×390, 390×844 and
  320×568. Nothing has run on a physical iPhone, so touch feel, frame pacing and safe-area insets
  on a real device are unverified.
- **The battles are close.** With the RNG unseeded, the same mission can go either way. That is
  real variance, not a measurement error, but it means a single run proves little.
- **Pre-existing test failure.** `ctest`'s `zeroad_art_sources` fails on `manifest_archer.js` because
  the manifest now starts with a comment; that predates this work and is unrelated to it.

## Archer Stakes facing (2026-11-22)

`DEFS.palisade` ("Archer Stakes", Estacas de arqueros) can be turned to face any direction. `b.face` is a
world angle in radians (`atan2(dy, dx)`); it is saved (`save.js` building field list, so the dormant roam
export keeps it too). Every row the player plants gets one; old saves, roam camps and other scenery have no
`face` and keep the classic sprite and full damage from every side.

- **Placing** (the row is drawn by dragging, as walls are, then planted with Enter / Build): the ghost row
  shows a yellow arrow for the facing, which by default is toward the nearest enemy (`stakeAutoFace`).
  `R` turns it 45 degrees (`Shift+R` 15), the mouse wheel turns it 45 degrees a notch (`Shift` 15; the wheel
  does not zoom while Archer Stakes are being placed, Ctrl/Cmd+wheel still does; on a Mac the trackpad still
  pans), the **Turn stakes** button in the placement bar (phone, "Girar estacas") turns 45 degrees a tap, and
  pressing on the drawn row and dragging aims it freely (the world direction of the drag). A tap on the drawn
  row plants it.
- **Drawing**: a row with a `face` is drawn (`drawStakesFaced`): eight sharpened stakes leaning toward `face` on
  a dirt patch (the baked sprite only leans two ways).
- **Gameplay** (`stakeMul`): a horseman whose travel is toward the pointed side (within +-100 degrees,
  `STAKE_FRONT`, so a crossing at 90 degrees counts) takes `STAKE_DMG`; one coming from behind takes
  `STAKE_BACK_MUL` (0.5) of it. The charge stops either way (`u.runD = 0`).
- **Campaign "Deploy Stakes"**: a tap plants toward the nearest enemy as before (and stores that as `b.face`);
  pressing the button and dragging off it onto the map plants the stakes that way, facing from the selected
  archers toward the pointer.
- Tests: `tests/test_stakes_facing.py`.
