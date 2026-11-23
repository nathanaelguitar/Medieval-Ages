# Medieval Ages (Roam World) — QA Findings, Round 2 (Neon play-test harness)

**Test Date:** 2026-11-22
**Harness:** `tools/neon_qa/` (driver `run_qa.py` on the Spark, `neon_review.py` = Gemini Neon via agy, `aggregate.py`)
**Scope:** 73 scenario runs (73 executed, 0 skipped because the civ / unit does not exist yet) in webkit; civs found: eng, sco, fra, spa, hre, por, ita; unit types found: 27 (vill, swords, archer, pike, hob, knight, mxbow, mlong, mhc, jn, monk, treb, ram, mangonel, springald, cannon, gcb, highlander, condottiero, arquebusier, dop, hcn, arc, vaxe, berserker, varangian, normanknight).
**Page errors across all runs:** `0` uncaught JS exceptions; Neon findings merged: 270.

## Triage of the Major findings (2026-11-22)

Neon is a model: each Major was checked against the screenshot, the code or a re-run before it was accepted. Counts: CONFIRMED 7, KNOWN 37, NOT REPRODUCED 6, UNVERIFIED 9. Minor and Cosmetic findings are listed as Neon wrote them (not triaged).
Run: HEAD ba8ea73f export, WebKit, 73 scenarios, 60 reviewed before the agy quota ran out (13 units_* age scenarios of sco/spa/por/ita/hre-age4 unreviewed); Chromium: hard checks only (73/73 ok), no Neon call.

## Round notes (2026-11-22)

* Smoke round (7 start_* scenarios, working tree, before the fixes below): Neon Majors R2-F01 (the Empire's villagers stand in red rings): CONFIRMED, fixed 39e5f17c (TEAMR[0] stayed in the red slot for gold / black civs; ring and loading silhouette now gold); R2-F02 ("Garrison of Farnborough destroyed" toast on a fresh start): NOT REPRODUCED in the game, the harness's calm mode killed the towns' garrison men (fixed in the harness 05323194); R2-F03 (Portugal's villagers red): KNOWN, England and Portugal are red civs by design (the prompt now says so).
* Open for the owner: Halberdier shows no visible team cloth at game zoom (art, being rebaked); Arquebusier team colour and the nine UNVERIFIED Majors need a play check; Minor / Cosmetic findings are untriaged.
* Quota: about 76 agy calls (gemini-4-neon-high through `agy`, never the API key): 7 smoke + 6 aborted + 60 full; the quota ended at "Resets in 2h22m" during units_ita_age2; 13 scenarios and the 7 experimental ones (captured, 0 hard failures) were not reviewed, nor Chromium. Rerun later: `tools/neon_qa/run_all.sh --review-only full2` needs the results folder (kept on the Mac in /tmp/neon_qa_runs/full2 and on the Spark in ~/ma_final_head_logs/full2_results).
* Times: Spark capture of 73 scenarios 18 min (WebKit) / 17 min (Chromium); Neon about 4-5 min per call with 3 parallel calls (full review of 73 would take about 95 min).

---

## Executive Summary by Severity

| Severity | Count | New | Summary |
|---|---:|---:|---|
| **Blocker** | 0 | 0 | None. |
| **Major** | 59 | 59 | 5th enemy knight never engages in the fight; 8 of 12 enemy swordsmen stuck idle behind town wall, stalling fight; Archers shred 2 springalds in 6s with 0 archer deaths; Armies split by river and stone wall preventing melee engagement; Arquebusier sprites lack discernible blue team colour; Battering rams clip into Town Center and overlap units ... |
| **Minor** | 133 | 133 | Active enemy castle missing from minimap; Archers overlap trees with flat neon orange-red occlusion cutouts; Army banners render on top of Castle Age HUD toast; Arrow projectiles rendered backwards (180 degrees flipped); Attacking knights heavily stack and overlap in melee; Barracks red team flag floats detached above roof ... |
| **Cosmetic** | 23 | 23 | Army banner unit-count numbers overlap unit health bars; Banner squad count overlaps unit HP bar; Blocky unblended diamond river and shore tiles; Blocky unblended dirt-to-grass ground seams; Blocky unblended seams between grass and dirt tiles; Coarse pixelated terrain inside revealed World Map area ... |

### Quick Index (Grouped by Severity)

#### Major (59)
- **[R2-F01](#r2-f01)** — 5th enemy knight never engages in the fight
- **[R2-F02](#r2-f02)** — 8 of 12 enemy swordsmen stuck idle behind town wall, stalling fight
- **[R2-F03](#r2-f03)** — Archers shred 2 springalds in 6s with 0 archer deaths
- **[R2-F04](#r2-f04)** — Armies split by river and stone wall preventing melee engagement
- **[R2-F05](#r2-f05)** — Arquebusier sprites lack discernible blue team colour
- **[R2-F06](#r2-f06)** — Battering rams clip into Town Center and overlap units
- **[R2-F07](#r2-f07)** — Blocky blue occlusion polygon on barracks roof
- **[R2-F08](#r2-f08)** — Broken red tree-occlusion blocks smear over mounted crossbowmen and trees
- **[R2-F09](#r2-f09)** — Clipped orange-red artifact over right trebuchet and tree
- **[R2-F10](#r2-f10)** — Dying pikeman renders as mismatched bright blue-and-yellow sprite
- **[R2-F11](#r2-f11)** — Enemy archers stay fully visible in fog of war on main viewport
- **[R2-F12](#r2-f12)** — Enemy blue batch 2 infantry wears red
- **[R2-F13](#r2-f13)** — Enemy swordsman stranded idle outside castle wall for entire fight
- **[R2-F14](#r2-f14)** — Enemy swordsmen spawn clipping into stone tower and gatehouse
- **[R2-F15](#r2-f15)** — Enemy units missing red team colour (appear dark blue or grey)
- **[R2-F16](#r2-f16)** — Fallback counters non-zero at the end of fight_dop_vs_archers
- **[R2-F17](#r2-f17)** — Fifth enemy swordsman never engages, stalling the fight
- **[R2-F18](#r2-f18)** — Fighting unit flickers into bright white-bodied red-topped sprite
- **[R2-F19](#r2-f19)** — Flat bright orange-red blob overlapping red mangonel
- **[R2-F20](#r2-f20)** — Flat bright red-orange blocky artifact on red mangonel and jn
- **[R2-F21](#r2-f21)** — Flat vector cartoon animal sprite instead of baked art
- **[R2-F22](#r2-f22)** — Flat vector cartoon bear sprite
- **[R2-F23](#r2-f23)** — Genoese crossbowmen lack blue team colour and bear red crosses
- **[R2-F24](#r2-f24)** — HRE cannon crew rendered in enemy blue
- **[R2-F25](#r2-f25)** — Halberdier sprites lack blue team colour
- **[R2-F26](#r2-f26)** — Halberdiers fail to close as a group and lose 6v6 to archers
- **[R2-F27](#r2-f27)** — Halberdiers lose 4-to-1 against Knights
- **[R2-F28](#r2-f28)** — Halberdiers missing blue team colour
- **[R2-F29](#r2-f29)** — Hostile castle off-screen during entire siege
- **[R2-F30](#r2-f30)** — Hostile castle, HP bar, impact effects, and damage numbers off-screen
- **[R2-F31](#r2-f31)** — Knight charge bonus triggers despite pikemen and pikemen lose 4v4 clash
- **[R2-F32](#r2-f32)** — Location HUD shows '40 km north-west of home' while still at home
- **[R2-F33](#r2-f33)** — MHC units fail to visibly shoot/kite, sit idle in range, and get wiped out by fewer swordsmen
- **[R2-F34](#r2-f34)** — Mangonels face NE into tree while firing ESE at tower
- **[R2-F35](#r2-f35)** — Mangonels overlap each other and z-order over foreground tree
- **[R2-F36](#r2-f36)** — Mismatched springald sprite geometry between blue and red teams
- **[R2-F37](#r2-f37)** — Missing heal animation and VFX
- **[R2-F38](#r2-f38)** — Most enemy men-at-arms fail to path around wall/river and abandon the fight
- **[R2-F39](#r2-f39)** — Mounted longbowmen horses vanish and reappear while idle
- **[R2-F40](#r2-f40)** — Neutral bear drawn as flat vector cartoon sprite
- **[R2-F41](#r2-f41)** — No visible arquebusier smoke, ignite flash, or ball projectiles
- **[R2-F42](#r2-f42)** — Opaque jagged team-colour silhouette artifact over roof and tree
- **[R2-F43](#r2-f43)** — Pavise vanishes in crossbow shooting pose and units freeze aiming
- **[R2-F44](#r2-f44)** — Persistent flat bright-red blob/silhouette overlapping right-side units
- **[R2-F45](#r2-f45)** — Pikes do not visibly stop Gendarme charge; 8 pikes wiped with 0 losses
- **[R2-F46](#r2-f46)** — Red cannon and springald fused together
- **[R2-F47](#r2-f47)** — Red friendly berserker shows blue occlusion silhouette behind tree
- **[R2-F48](#r2-f48)** — Selection panel background is completely transparent
- **[R2-F49](#r2-f49)** — Send group button overlaps Tribute text in Targets overlay
- **[R2-F50](#r2-f50)** — Send group button overlaps Tribute text in Targets panel
- **[R2-F51](#r2-f51)** — Team 0 siege and infantry units stacked/overlapping
- **[R2-F52](#r2-f52)** — Team 0 unit rendered in enemy blue in batch 2
- **[R2-F53](#r2-f53)** — Team 1 units spawn overlapping and clipping into Wandering Peddler buildings
- **[R2-F54](#r2-f54)** — Team-0 berserker stuck as flat red silhouette
- **[R2-F55](#r2-f55)** — Transparent selection panel makes buttons unreadable
- **[R2-F56](#r2-f56)** — Trebuchets render as flat 2D vector cartoon figures on setup
- **[R2-F57](#r2-f57)** — Two battering rams stack and clip inside each other
- **[R2-F58](#r2-f58)** — Two dead swordsmen invisible at +12s, pop in at +20s
- **[R2-F59](#r2-f59)** — Visible enemy units missing from minimap

#### Minor (133)
- **[R2-F60](#r2-f60)** — Active enemy castle missing from minimap
- **[R2-F61](#r2-f61)** — Archers overlap trees with flat neon orange-red occlusion cutouts
- **[R2-F62](#r2-f62)** — Army banners render on top of Castle Age HUD toast
- **[R2-F63](#r2-f63)** — Arrow projectiles rendered backwards (180 degrees flipped)
- **[R2-F64](#r2-f64)** — Attacking knights heavily stack and overlap in melee
- **[R2-F65](#r2-f65)** — Barracks red team flag floats detached above roof
- **[R2-F66](#r2-f66)** — Batch 3 infantry lack visible team colour tint
- **[R2-F67](#r2-f67)** — Battering rams overlap and clip into each other
- **[R2-F68](#r2-f68)** — Behind-building occlusion silhouettes have abrupt flat cutoffs on roofs
- **[R2-F69](#r2-f69)** — Behind-tree unit occlusion renders as an oversized bright-red blob
- **[R2-F70](#r2-f70)** — Blocky diamond river tiles and water ripples on beige ford
- **[R2-F71](#r2-f71)** — Blocky dirt-to-grass edges and visible diagonal grass tile seams
- **[R2-F72](#r2-f72)** — Blocky river shoreline tiles and water ripples on sandy tiles
- **[R2-F73](#r2-f73)** — Blocky stair-step grass-to-dirt terrain seams
- **[R2-F74](#r2-f74)** — Blocky unblended dirt edges and sharp diagonal grass seam
- **[R2-F75](#r2-f75)** — Blocky unblended dirt-to-grass terrain seams
- **[R2-F76](#r2-f76)** — Blocky unblended terrain and disconnected jagged river
- **[R2-F77](#r2-f77)** — Blocky unblended water/terrain tiles and disconnected river segment
- **[R2-F78](#r2-f78)** — Bottom selection panel and buttons too transparent to read clearly
- **[R2-F79](#r2-f79)** — Bottom selection panel lacks dark backdrop, causing poor text contrast
- **[R2-F80](#r2-f80)** — Bottom-left circular action button overlaps the selection panel edge
- **[R2-F81](#r2-f81)** — Castle Age modal obscures center of combat for ~4.5 seconds
- **[R2-F82](#r2-f82)** — Castle Age popup obstructs active combat for >6s
- **[R2-F83](#r2-f83)** — Castle Age toast blocks center screen for >12s
- **[R2-F84](#r2-f84)** — Center Castle Age banner obscures combat and floating combat text
- **[R2-F85](#r2-f85)** — Center-screen Castle Age banner obscures combat for >6s
- **[R2-F86](#r2-f86)** — Centered 'Castle Age' banner blocks the opening 3 seconds of combat
- **[R2-F87](#r2-f87)** — Condottieri front/side sprites and corpses lack visible blue team colour
- **[R2-F88](#r2-f88)** — Corpse sprites missing on blood pools and detached upright figure at +12s
- **[R2-F89](#r2-f89)** — Crossbow projectiles point backwards as white '>' chevrons
- **[R2-F90](#r2-f90)** — Dead MHC mounted units lose their horses and show infantry corpses
- **[R2-F91](#r2-f91)** — Dead archer corpse missing at +12s then pops in later
- **[R2-F92](#r2-f92)** — Dead pikemen vanish without visible death pose or corpse (inferred)
- **[R2-F93](#r2-f93)** — Desktop 'Press Space to look' prompt shown on mobile touch UI
- **[R2-F94](#r2-f94)** — Disconnected blocky river tiles and harsh terrain seams
- **[R2-F95](#r2-f95)** — Distance-from-home HUD text contradicts position and flickers
- **[R2-F96](#r2-f96)** — Enemy archer stays idle for entire fight, stalling battle at 3 vs 1
- **[R2-F97](#r2-f97)** — Enemy archers behind trees render in blue instead of red on setup
- **[R2-F98](#r2-f98)** — Enemy tower team colour unreadable during combat
- **[R2-F99](#r2-f99)** — Enemy units spawn behind/clipping into Wandering Peddler buildings
- **[R2-F100](#r2-f100)** — Fighting knights stack heavily on top of each other
- **[R2-F101](#r2-f101)** — Flat vector boulder projectile clashes with baked art
- **[R2-F102](#r2-f102)** — Floating Charge! text overlaps damage numbers
- **[R2-F103](#r2-f103)** — Floating combat text overlaps into garbled labels
- **[R2-F104](#r2-f104)** — Floating combat text overlaps into unreadable strings
- **[R2-F105](#r2-f105)** — Gendarmes stack heavily on top of each other during melee
- **[R2-F106](#r2-f106)** — Gold '5' count badge overlaps the Economic button corner
- **[R2-F107](#r2-f107)** — HRE cannon and springald overlap/fuse
- **[R2-F108](#r2-f108)** — HRE hand cannoneer sprites lack visible gold team colour
- **[R2-F109](#r2-f109)** — HUD IDLE count disagrees with visible idle-ringed villagers and shows ring on enemy villager
- **[R2-F110](#r2-f110)** — Hard diagonal grass seam and blocky unblended dirt patch
- **[R2-F111](#r2-f111)** — Hard unblended diagonal terrain seams
- **[R2-F112](#r2-f112)** — Hard unblended terrain seams between dirt and grass tiles
- **[R2-F113](#r2-f113)** — Hard unblended terrain seams between grass chunks and dirt
- **[R2-F114](#r2-f114)** — Hard unblended terrain tile seams on grass
- **[R2-F115](#r2-f115)** — Harsh solid-red tree-occlusion silhouettes and hit-flash smudge
- **[R2-F116](#r2-f116)** — Harsh straight-line geometric terrain seams on grass and dirt
- **[R2-F117](#r2-f117)** — Harsh unblended diagonal grass terrain seam
- **[R2-F118](#r2-f118)** — Harsh unblended diagonal terrain tile seams
- **[R2-F119](#r2-f119)** — Highlander death corpse missing at death then pops in late
- **[R2-F120](#r2-f120)** — Hostile tower has no visible team colour
- **[R2-F121](#r2-f121)** — Imperial Age banner lingers dead-center across the entire 6s fight
- **[R2-F122](#r2-f122)** — Imperial Age modal blocks center battlefield during opening combat
- **[R2-F123](#r2-f123)** — Imperial Age modal blocks combat center for over 6 seconds
- **[R2-F124](#r2-f124)** — Imperial Age modal obscures active combat for >4s
- **[R2-F125](#r2-f125)** — Imperial Age popup obscures active combat for entire 6s fight
- **[R2-F126](#r2-f126)** — Inconsistent springald wreckage despawn (0.5s vs stuck 20s+)
- **[R2-F127](#r2-f127)** — Knight barding renders as bright orange-red artifact over trees
- **[R2-F128](#r2-f128)** — Knight clips into Wandering Peddler roof with blue sprite bleed
- **[R2-F129](#r2-f129)** — Knights heavily stack and clip inside each other in melee
- **[R2-F130](#r2-f130)** — Large centered Imperial Age banner obscures combat for ~5 seconds
- **[R2-F131](#r2-f131)** — Location distance label changes from '4 km east of home' to 'At home' without camera movement
- **[R2-F132](#r2-f132)** — Lower cannon invisible in setup frame despite 8/10 pop
- **[R2-F133](#r2-f133)** — Mangonels invisible on initial setup frame despite 8/10 pop
- **[R2-F134](#r2-f134)** — Map markers overlap the Scotland label on the world map
- **[R2-F135](#r2-f135)** — Minimap distance label jumps from '4 km east of home' to 'At home'
- **[R2-F136](#r2-f136)** — Minimap distance reads '4–5 km east of home' while home is on screen
- **[R2-F137](#r2-f137)** — Minimap distance subtitle flickers while camera is stationary
- **[R2-F138](#r2-f138)** — Minimap distance subtitle jumps to '4 km east of home' without moving
- **[R2-F139](#r2-f139)** — Minimap distance text jumps from '4 km east of home' to 'At home' without camera movement
- **[R2-F140](#r2-f140)** — Minimap label switches to 'Open country / 39 km north-west of home' while viewing home base
- **[R2-F141](#r2-f141)** — Minimap unit dots disagree with Portugal's red team colour
- **[R2-F142](#r2-f142)** — Missing enemy return-fire projectiles and damage numbers
- **[R2-F143](#r2-f143)** — Monks do not walk to or face heal target
- **[R2-F144](#r2-f144)** — Mounted unit fused with idle villager near Town Center
- **[R2-F145](#r2-f145)** — No cannon/crew firing animation and flat muzzle flash VFX
- **[R2-F146](#r2-f146)** — No tower damage visuals or readable damage numbers
- **[R2-F147](#r2-f147)** — No visible ramming animation or building damage effects
- **[R2-F148](#r2-f148)** — Opaque white-and-red artifact over dying knight
- **[R2-F149](#r2-f149)** — Opaque white/grey patch flashes on knight during melee attacks
- **[R2-F150](#r2-f150)** — Orange-red rectangular occlusion artifact on knights behind trees
- **[R2-F151](#r2-f151)** — Oversized flat-grey halberd axe-head on Halberdier sprites
- **[R2-F152](#r2-f152)** — Population HUD reads 0/10 while a blue-ringed player unit is still fighting
- **[R2-F153](#r2-f153)** — Red varangian clipped into tree with flat bright red torso
- **[R2-F154](#r2-f154)** — Scout and civ banner missing on first frame
- **[R2-F155](#r2-f155)** — Scout overlaps Town Center right staircase
- **[R2-F156](#r2-f156)** — Scout spawns partially obscured behind HRE banner pole
- **[R2-F157](#r2-f157)** — Selection count badge overlaps header icon and Economic button
- **[R2-F158](#r2-f158)** — Selection panel background too transparent over forest terrain
- **[R2-F159](#r2-f159)** — Several batch 3 and 4 infantry lack clear team colour
- **[R2-F160](#r2-f160)** — Severe melee unit clumping and stacked corpses
- **[R2-F161](#r2-f161)** — Sharp diagonal grass tonal seam and unblended blocky dirt edges
- **[R2-F162](#r2-f162)** — Sharp jagged tile seams between grass and dirt terrain
- **[R2-F163](#r2-f163)** — Sharp unblended diagonal terrain seam across the ground
- **[R2-F164](#r2-f164)** — Sharp unblended diagonal terrain seams
- **[R2-F165](#r2-f165)** — Siege engines lack visible team-colour markings
- **[R2-F166](#r2-f166)** — Solid vertical light-blue bar artifact on tower edge during ram contact
- **[R2-F167](#r2-f167)** — Spawned cavalry units tightly overlap each other
- **[R2-F168](#r2-f168)** — Starting villagers occluded by House and Scout overlaps TC stairs
- **[R2-F169](#r2-f169)** — Stone walls and cottage overlap water tiles
- **[R2-F170](#r2-f170)** — Target plunder text clips right border and lines end with dangling middot
- **[R2-F171](#r2-f171)** — Targets panel shows no camps despite visible red-flagged tent (inferred)
- **[R2-F172](#r2-f172)** — Team 0 army banner count consistently off by one
- **[R2-F173](#r2-f173)** — Team 0 units occluded behind stone wall
- **[R2-F174](#r2-f174)** — Team 1 units occluded behind Ulm Town houses
- **[R2-F175](#r2-f175)** — Team colour missing or unreadable on villager and dark-armored infantry
- **[R2-F176](#r2-f176)** — Team-1 villager renders as flat bright orange-red blob
- **[R2-F177](#r2-f177)** — Transparent command panel causes poor icon and text contrast
- **[R2-F178](#r2-f178)** — Tree-occluded pikeman turns into unmasked flat red silhouette
- **[R2-F179](#r2-f179)** — Two dead pikemen appear upright/standing in blood pools
- **[R2-F180](#r2-f180)** — Two starting villagers spawn hidden behind House
- **[R2-F181](#r2-f181)** — Unblended grass-shade and dirt-to-grass terrain seams
- **[R2-F182](#r2-f182)** — Unblended straight diagonal terrain seams around starting grass plot
- **[R2-F183](#r2-f183)** — Unit count badge overlaps Economic button in villager panel
- **[R2-F184](#r2-f184)** — Unit stands on water tile and corpses clip into water and stone wall
- **[R2-F185](#r2-f185)** — Units clip into stone wall and hide behind Ulm houses
- **[R2-F186](#r2-f186)** — Units overlapping and clipping into other units and buildings
- **[R2-F187](#r2-f187)** — Villagers appear selected at start without selection panel open
- **[R2-F188](#r2-f188)** — Visible enemy archers missing from minimap
- **[R2-F189](#r2-f189)** — Visible enemy units do not appear on the minimap
- **[R2-F190](#r2-f190)** — West-facing jinete sprite lacks blue team colour
- **[R2-F191](#r2-f191)** — World Map icons overlap each other inside the explored area
- **[R2-F192](#r2-f192)** — World-space squad banners render above Castle Age HUD popup

#### Cosmetic (23)
- **[R2-F193](#r2-f193)** — Army banner unit-count numbers overlap unit health bars
- **[R2-F194](#r2-f194)** — Banner squad count overlaps unit HP bar
- **[R2-F195](#r2-f195)** — Blocky unblended diamond river and shore tiles
- **[R2-F196](#r2-f196)** — Blocky unblended dirt-to-grass ground seams
- **[R2-F197](#r2-f197)** — Blocky unblended seams between grass and dirt tiles
- **[R2-F198](#r2-f198)** — Coarse pixelated terrain inside revealed World Map area
- **[R2-F199](#r2-f199)** — Desktop hotkey badges shown on mobile touch layout
- **[R2-F200](#r2-f200)** — Four dead knight corpses stack and clip on the same spot
- **[R2-F201](#r2-f201)** — Knight health bar partially occluded by group banner
- **[R2-F202](#r2-f202)** — Minimap distance text flickers between '4 km east of home' and 'At home'
- **[R2-F203](#r2-f203)** — Mounted scout lacks a red team-colour ground ring
- **[R2-F204](#r2-f204)** — Mounted scout missing blue ground ring (inferred)
- **[R2-F205](#r2-f205)** — Mounted scout occluded behind east house and banner
- **[R2-F206](#r2-f206)** — Pixelated fog-of-war circle edge on desktop World Map
- **[R2-F207](#r2-f207)** — Red unit ground ring remains drawn under a dead corpse
- **[R2-F208](#r2-f208)** — Second base house missing blue team flag
- **[R2-F209](#r2-f209)** — Selection count badges overlap Economic button border
- **[R2-F210](#r2-f210)** — Singular 'INACTIVO 5' label for plural idle count
- **[R2-F211](#r2-f211)** — Squad banners overlap and obscure unit counts during melee
- **[R2-F212](#r2-f212)** — Squad count digit overlaps rider sprite without backing
- **[R2-F213](#r2-f213)** — Top HUD clips squad banner and floating '-6' overlaps banner count
- **[R2-F214](#r2-f214)** — Trailing middle dot on wrapped Target distance/men lines
- **[R2-F215](#r2-f215)** — Transient selection rings and HP bars on frame 1 with no selection HUD

---

## Detailed Findings

### Major Findings

#### R2-F01: 5th enemy knight never engages in the fight
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (by design / harness)
- **Triage:** Idle units hold their post (Defensive stance with a short leash, the AI's too in this arena) and the arena is the live world with walls and rivers; fight_* auto_engage and no_idle_in_contact are green in every scenario. Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_archer_vs_knight_shots_01_setup.jpg`
- **What happened:** One of the 5 spawned blue knights starts separated behind the Wandering Peddler stall and adjacent thatched house with its own banner and remains completely motionless in the exact same tile across all 26 seconds (01_setup.png through 05_end.png and all frames of sheet_fight.png), never joining the other 4 knights.
- **Expected:** All 5 spawned knights should move and engage the enemy archers together without getting stuck behind world buildings or stranded outside squad aggro.
- **Scenarios:** `fight_archer_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_archer_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_archer_vs_knight — observe the bottom-right area beside the Wandering Peddler from 01_setup.png through 05_end.png..

#### R2-F02: 8 of 12 enemy swordsmen stuck idle behind town wall, stalling fight
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (by design / harness)
- **Triage:** Idle units hold their post (Defensive stance with a short leash, the AI's too in this arena) and the arena is the live world with walls and rivers; fight_* auto_engage and no_idle_in_contact are green in every scenario. Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_arquebusier_vs_infantry_shots_05_end.jpg`
- **What happened:** Two-thirds of the team-1 men-at-arms (8 of 12) spawn SE of the player's stone wall and cottages and never move from 01_setup.png through 05_end.png (+26s), failing to path around/through the gate or attack nearby buildings; only 4 reach the arquebusiers, and the battle completely stalls at 3 vs 8 from +20s onward.
- **Expected:** All 12 men-at-arms should spawn on a clear battlefield or path/attack through the wall and gate so the full force engages the arquebusier line.
- **Scenarios:** `fight_arquebusier_vs_infantry` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_arquebusier_vs_infantry --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_arquebusier_vs_infantry and observe team-1 swordsmen from 01_setup.png through 05_end.png (+26s)..

#### R2-F03: Archers shred 2 springalds in 6s with 0 archer deaths
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (balance)
- **Triage:** Outcome of a staged fight with the current balance numbers (cdr, bonuses); not checked against the design tables.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_springald_vs_archer_sheet_fight.jpg`
- **What happened:** 6 archers deal 6 damage per shot and destroy both player springalds by t=+3.5s and t=+6.0s, while the springalds do not land visible damage until t=+3.0s and deal only 10 damage per hit, leaving all 6 archers alive with 280 HP (n0: 0, n1: 6, hp1: 280).
- **Expected:** Counters should behave properly for siege vs archers: springalds should resist arrow fire with high ranged armor and inflict heavy bolt damage rather than dying in 6 seconds without killing an archer.
- **Scenarios:** `fight_springald_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_springald_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_springald_vs_archer: observe combat from t=+0.0s to t=+6.0s in sheet_fight.png and final state in 05_end.png..

#### R2-F04: Armies split by river and stone wall preventing melee engagement
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (by design / harness)
- **Triage:** Idle units hold their post (Defensive stance with a short leash, the AI's too in this arena) and the arena is the live world with walls and rivers; fight_* auto_engage and no_idle_in_contact are green in every scenario. Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_dop_vs_archers_shots_03_t20.jpg`
- **What happened:** Four of the five Doppelsöldners start behind a stone wall and river opposite the six French archers while one starts isolated on the enemy bank and dies by +3.5s. From +12s to +26s, two front enemy archers shoot across the river and wall, killing a second Doppelsöldner and nearly killing a third, while the surviving Doppelsöldners stand completely stationary without pathing around the wall or across the ford (inferred: terrain/pathing blockage and/or Defensive-stance leash), and the four rear enemy archers also remain idle out of range.
- **Expected:** Both sides should spawn on unobstructed, mutually reachable terrain (or path around obstacles) so Doppelsöldners and archers engage each other with attack animations and proper counter behaviour.
- **Scenarios:** `fight_dop_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_dop_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_dop_vs_archers: observe setup (01_setup.png) and combat progression from t=+4.5s (sheet_fight.png) through +26s (02_t12.png to 05_end.png)..

#### R2-F05: Arquebusier sprites lack discernible blue team colour
- **Severity:** Major
- **Area:** Team colour
- **Status:** UNVERIFIED
- **Triage:** Same class as the Halberdier colour finding; not checked in a zoomed crop.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_arquebusier_vs_infantry_shots_03_t20.jpg`, `docs/qa_shots_r2/webkit_fight_halberdier_vs_knight_shots_02_t12.jpg`
- **What happened:** Team 0 (Spain) uses blue for its banner pennant, villager rings, and occlusion silhouettes, but the arquebusier sprites appear almost entirely neutral steel-grey and dark brown with no clear blue team tint, unlike the bright red tunics on team-1 swordsmen.
- **Expected:** Team-0 arquebusier sprites should display a clearly visible blue team-colour accent/tint matching Spain's faction colour.
- **Scenarios:** `fight_arquebusier_vs_infantry` (webkit), `fight_halberdier_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_arquebusier_vs_infantry --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_arquebusier_vs_infantry and inspect the team-0 arquebusiers near the farm in 01_setup.png through 03_t20.png..

#### R2-F06: Battering rams clip into Town Center and overlap units
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (harness staging)
- **Triage:** Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age3_shots_02_u_b1.jpg`, `docs/qa_shots_r2/webkit_units_fra_age4_shots_02_u_b1.jpg`
- **What happened:** The team-0 battering ram is wedged directly into the Town Center's right awning and palisade fence while overlapping a mounted unit, and the team-1 monk stands directly inside/overlapping the front of the team-1 battering ram.
- **Expected:** Units and siege engines should respect building footprints and unit collision radii without clipping into buildings or standing inside each other.
- **Scenarios:** `units_fra_age3` (webkit), `units_fra_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Scenario units_fra_age3, batch 1 (02_u_b1.png): spawn mxbow, mlong, mhc, jn, monk, and ram for both teams and inspect both battering rams..

#### R2-F07: Blocky blue occlusion polygon on barracks roof
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_barracks_shots_02_t12.jpg`
- **What happened:** When the front ram moves behind the upper-left wall of the barracks (sheet_fight.png t=+2.5s to +6.0s, 02_t12.png, 03_t20.png), a large, crude, semi-transparent flat-blue geometric polygon with straight vertical/horizontal cut edges renders over the barracks roof and remains bright blue even over the white hit-flash at t=+5.0s (inferred: broken behind-building occlusion/x-ray silhouette renderer).
- **Expected:** Occluded units behind buildings should render a clean, accurately shaped silhouette matching the ram sprite (or remain outside the building visual bounds) without blocky placeholder geometry or clashing with hit flashes.
- **Scenarios:** `fight_ram_vs_barracks` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_barracks --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_barracks — watch the front ram engage the upper-left wall of the enemy barracks from t=+2.5s through +20s (sheet_fight.png, 02_t12.png, 03_t20.png)..

#### R2-F08: Broken red tree-occlusion blocks smear over mounted crossbowmen and trees
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_mxbow_shots_05_end.jpg`
- **What happened:** Mounted crossbowmen near or behind trees render with bright solid flat-red patches over their horses and the overlapping tree leaves (in 04_t25.png and 05_end.png the red shapes have razor-sharp horizontal bottom edges matching the sprite bounding box and jagged leaf contours on top while riders draw normally above; in 02_t12.png a red blotch also bleeds onto bare dirt on the upper-center horse; inferred broken WebKit occlusion compositing).
- **Expected:** Units behind trees should either be cleanly occluded or display a subtle, accurate unit-shaped silhouette clipped strictly to the occluded unit pixels without solid bounding-box blocks, red-painted foliage, or bleeding onto open ground.
- **Scenarios:** `fight_highlander_vs_mxbow` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_mxbow --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run fight_highlander_vs_mxbow in WebKit and observe the enemy mounted crossbowmen positioned near the lower-right trees from 01_setup.png through 05_end.png..

#### R2-F09: Clipped orange-red artifact over right trebuchet and tree
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_treb_vs_castle_shots_02_t12.jpg`
- **What happened:** A bright translucent orange-red blotch with straight horizontal top/bottom edges, a straight vertical right edge cutting through the tree canopy, and a jagged leafy left edge permanently covers the right side of the right trebuchet where it overlaps the tree in front of it (present in 01_setup.png, sheet_fight.png, and 02_t12.png–05_end.png; inferred broken unit-behind-tree occlusion compositing).
- **Expected:** Tree canopies overlapping a unit should render cleanly in normal foliage colours, and any behind-tree occlusion highlight should conform strictly to the occluded unit silhouette without hard rectangular clipping over the tree.
- **Scenarios:** `fight_treb_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_treb_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_treb_vs_castle — inspect the right trebuchet overlapping the adjacent tree from 01_setup.png through 05_end.png..

#### R2-F10: Dying pikeman renders as mismatched bright blue-and-yellow sprite
- **Severity:** Major
- **Area:** Sprites
- **Status:** UNVERIFIED
- **Triage:** Animation / frame details seen only in 0.5 s samples; not reproduced yet.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_knight_shots_02_t12.jpg`
- **What happened:** Directly under the red '14' damage popup, the pikeman taking lethal damage is drawn as a bright, saturated sky-blue and golden-yellow chunky figure instead of the muted dark-slate/navy detailed baked pikeman sprite used by all living pikemen and corpses.
- **Expected:** The pikeman's hit/death animation should use the same detailed dark-armored baked art style and palette as its idle, attack, and corpse frames.
- **Scenarios:** `fight_pike_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_knight: advance to +12s (02_t12.png) as the fourth engaged pikeman takes lethal damage..

#### R2-F11: Enemy archers stay fully visible in fog of war on main viewport
- **Severity:** Major
- **Area:** Fog
- **Status:** UNVERIFIED
- **Triage:** Needs a play check of the fog mask against the enemy archers' position.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_springald_vs_archer_shots_02_t12.jpg`
- **What happened:** After both player springalds die at t=+6.0s, the minimap shrinks the bright-green vision circle back around the Town Center so the 6 enemy archers and their banner sit in dark-green fog of war (with no red minimap dots), yet the main viewport renders no fog darkening and keeps all 6 enemy archers, banner, and boars fully visible from +12s through +26s.
- **Expected:** Main viewport fog-of-war shading and enemy unit visibility should match active vision on the minimap, dimming explored fog and hiding enemy units once vision is lost.
- **Scenarios:** `fight_springald_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_springald_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_springald_vs_archer: let both player springalds die by t=+6.0s and compare minimap vision to main viewport in 02_t12.png through 05_end.png..

#### R2-F12: Enemy blue batch 2 infantry wears red
- **Severity:** Major
- **Area:** Team colour
- **Status:** KNOWN (by design)
- **Triage:** Team colour follows the civ: the enemy gets the opposite of the player's colour; in the Empire scenarios the foe is blue and the rest follows the player's gold.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age3_shots_03_u_b2.jpg`
- **What happened:** On the team 1 (blue) side just left of the lower blue '2' banner, a foot soldier (inferred highlander or condottiero) wears bright red clothing with no visible blue team tint.
- **Expected:** All team 1 units should display blue team colouring consistent with their blue fleur-de-lis banner.
- **Scenarios:** `units_hre_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age3, batch 2 (spawn mangonel, springald, cannon, gcb, highlander, condottiero for both teams).

#### R2-F13: Enemy swordsman stranded idle outside castle wall for entire fight
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (by design / harness)
- **Triage:** Idle units hold their post (Defensive stance with a short leash, the AI's too in this arena) and the arena is the live world with walls and rivers; fight_* auto_engage and no_idle_in_contact are green in every scenario. Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mhc_vs_swords_shots_02_t12.jpg`
- **What happened:** One of the 5 red swordsmen spawns on the outside (south-east) of the stone wall beside the thatched house, gets separated under its own banner, and remains idle outside the wall from 01_setup.png through 05_end.png (+26s) without pathing through the nearby gate.
- **Expected:** All 5 enemy swordsmen should spawn on the combat side of the wall or path through the gate to engage.
- **Scenarios:** `fight_mhc_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mhc_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mhc_vs_swords from setup through end of fight (01_setup.png to 05_end.png).

#### R2-F14: Enemy swordsmen spawn clipping into stone tower and gatehouse
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (harness staging)
- **Triage:** Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mhc_vs_swords_shots_01_setup.jpg`
- **What happened:** One red swordsman (under banner 3) spawns standing on top of/clipping directly into the stone castle tower crenellations, and another overlaps the stone wall gatehouse; in sheet_fight.png (t=+0.0s to t=+1.0s) the tower unit walks through the structure.
- **Expected:** Units should spawn on valid walkable ground without overlapping or clipping through castle towers and walls.
- **Scenarios:** `fight_mhc_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mhc_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mhc_vs_swords at initial spawn (01_setup.png / sheet_fight.png t=+0.0s).

#### R2-F15: Enemy units missing red team colour (appear dark blue or grey)
- **Severity:** Major
- **Area:** Team colour
- **Status:** KNOWN (by design)
- **Triage:** Team colour follows the civ: the enemy gets the opposite of the player's colour; in the Empire scenarios the foe is blue and the rest follows the player's gold.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age4_shots_04_u_b3.jpg`
- **What happened:** Multiple team-1 (red) units lack visible red tinting and look dark blue/slate (the unit immediately right of the red banner in 04_u_b3.png, the lone infantry right of the upper red banner in 03_u_b2.png, and the topmost mounted unit below-left of the red ram in 02_u_b1.png); additionally, armoured infantry on both teams in 04_u_b3.png share the same plain metallic grey with no visible team colour.
- **Expected:** Every team-1 unit should clearly display red team colouring and every team-0 unit blue colouring so teams cannot be confused.
- **Scenarios:** `units_fra_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age4 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_fra_age4 and compare team-0 and team-1 unit tints in batches 1, 2, and 3 (02_u_b1.png, 03_u_b2.png, 04_u_b3.png)..

#### R2-F16: Fallback counters non-zero at the end of fight_dop_vs_archers
- **Severity:** Major
- **Area:** Sprites
- **Status:** CONFIRMED (fixed 3bbe00cb)
- **Triage:** teamFallback 8 / 24 in the Empire scenarios = the bombard masks above; figFallback is 0.
- **Found by:** driver
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_dop_vs_archers_shots_05_end.jpg`, `docs/qa_shots_r2/webkit_fight_hcn_vs_infantry_shots_05_end.jpg`, `docs/qa_shots_r2/webkit_units_hre_age2_shots_05_u_b4.jpg`, `docs/qa_shots_r2/webkit_units_hre_age3_shots_05_u_b4.jpg`
- **What happened:** `__figFallback=0`, `__teamFallback=8`, `__figLoading=29`, `__imgRetries=0`
- **Expected:** Both fallback counters 0 for every unit that has a baked set.
- **Scenarios:** `fight_dop_vs_archers` (webkit), `fight_hcn_vs_infantry` (webkit), `units_hre_age2` (webkit), `units_hre_age3` (webkit), `units_hre_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_dop_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`).

#### R2-F17: Fifth enemy swordsman never engages, stalling the fight
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (by design / harness)
- **Triage:** Idle units hold their post (Defensive stance with a short leash, the AI's too in this arena) and the arena is the live world with walls and rivers; fight_* auto_engage and no_idle_in_contact are green in every scenario. Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mlong_vs_swords_shots_05_end.jpg`
- **What happened:** While four blue (team 1) swordsmen immediately charge northwest and fight, the fifth blue swordsman remains completely motionless in the bottom-right corner next to the blue-pennant banner behind the Wandering Peddler from t=+0.0s through +26s at full health (hp1: 100), leaving the battle stalled at 3v1 from +12s onward (inferred: spawned outside aggro radius or path-blocked by the Wandering Peddler/banner).
- **Expected:** All five spawned enemy swordsmen should aggro and engage with their group so the encounter resolves cleanly instead of stalling.
- **Scenarios:** `fight_mlong_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mlong_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mlong_vs_swords: run the mlong x5 vs swords x5 fight and observe the bottom-right blue swordsman from sheet_fight.png (t=+0.0s) through 05_end.png (+26s)..

#### R2-F18: Fighting unit flickers into bright white-bodied red-topped sprite
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** White flash when a unit takes a hit (hitFx).
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_pike_sheet_fight.jpg`
- **What happened:** At t=+0.5s, +2.0s, +4.0s, +4.5s, and +5.0s, a unit in the melee abruptly changes from its detailed dark-armored berserker sprite into a bulbous bright-white figure with a red top (taking 6 damage at +4.0s/+4.5s and appearing at the far right under the blue banner at +5.0s), then snaps back to normal art in adjacent frames.
- **Expected:** Units in melee should consistently render their dark-armored berserker (and blue pikeman) baked animation frames without flickering into mismatched white-bodied art.
- **Scenarios:** `fight_berserker_vs_pike` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_pike: observe the melee combat frames from t=+0.5s through t=+5.0s in sheet_fight.png..

#### R2-F19: Flat bright orange-red blob overlapping red mangonel
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age4_shots_03_u_b2.jpg`
- **What happened:** A flat, unshaded bright orange-red blocky blob with no discernible limbs or weapon overlaps the lower-right side of the team-1 mangonel and the adjacent tree where the third team-1 infantry unit should appear.
- **Expected:** The third team-1 infantry unit should render as a detailed, shaded baked sprite positioned clear of the mangonel and trees.
- **Scenarios:** `units_fra_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age4 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_fra_age4 and inspect the team-1 mangonel and infantry on the right in batch 2 (03_u_b2.png)..

#### R2-F20: Flat bright red-orange blocky artifact on red mangonel and jn
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age3_shots_03_u_b2.jpg`
- **What happened:** A flat, unshaded bright red-orange blocky patch draws over the front-right wheel of the red mangonel (where only 5 normal red baked sprites are clearly distinguishable, inferred as a broken/corrupted 6th red unit or sprite artifact); a similar flat bright red-orange blocky shape appears at the feet of the white-clad red jn unit in 02_u_b1.png.
- **Expected:** All units should render cleanly as shaded baked sprites with no flat unshaded colour blocks or corrupted overlays.
- **Scenarios:** `units_fra_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Scenario units_fra_age3, batch 2 (03_u_b2.png) and batch 1 (02_u_b1.png): inspect the front-right of the team-1 mangonel in 03_u_b2.png and the base of the team-1 unit under the red banner in 02_u_b1.png..

#### R2-F21: Flat vector cartoon animal sprite instead of baked art
- **Severity:** Major
- **Area:** Sprites
- **Status:** NOT REPRODUCED
- **Triage:** No bear exists in the game (wildlife = boar and sheep, both baked); every fight scenario has figFallback 0.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_tower_shots_03_t20.jpg`
- **What happened:** To the left of the battering rams, a wildlife unit (resembling a bear or boar) is drawn as a flat brown vector cartoon figure with thick dark outlines instead of a detailed baked isometric sprite (inferred: missing baked sprite for a bear or fallback sprite on a wild boar facing/state).
- **Expected:** All wildlife and units should use detailed baked isometric sprites matching the rest of the game's art style (like the baked boar seen in 02_t12.png, 04_t35.png, and 05_end.png).
- **Scenarios:** `fight_ram_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_tower at +20s (03_t20.png), observe the roaming animal to the left of the attacking rams..

#### R2-F22: Flat vector cartoon bear sprite
- **Severity:** Major
- **Area:** Sprites
- **Status:** NOT REPRODUCED
- **Triage:** No bear exists in the game (wildlife = boar and sheep, both baked); every fight scenario has figFallback 0.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_barracks_shots_02_t12.jpg`
- **What happened:** A brown bear at the left side of the map (also seen in 04_t35.png and 05_end.png) is drawn as a flat, untextured 2D vector cartoon silhouette with dark outlines, directly next to detailed shaded isometric wild boars.
- **Expected:** The bear should use a detailed, shaded isometric baked sprite matching the surrounding wildlife and game art style.
- **Scenarios:** `fight_ram_vs_barracks` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_barracks --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_barracks — observe the wildlife at the lower-left/mid-left of the viewport at +12s (02_t12.png), +35s (04_t35.png), and +36s (05_end.png)..

#### R2-F23: Genoese crossbowmen lack blue team colour and bear red crosses
- **Severity:** Major
- **Area:** Team colour
- **Status:** KNOWN (by design)
- **Triage:** The red cross is the Genoese emblem; the cloth takes the team colour.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_gcb_pavise_vs_archers_shots_02_t12.jpg`
- **What happened:** Team 0 (Scotland) uses blue on its banner border/pennant and villager rings against red team 1 (England), but Genoese crossbowmen wear untinted dark grey/charcoal armor with no blue team colour anywhere on their sprites, while their pavises feature a bright red cross matching the enemy team's colour.
- **Expected:** Team 0 Genoese crossbowmen should display Scotland's blue team colour on their armor/tunic or shield trim so they are immediately distinguishable from the red enemy.
- **Scenarios:** `fight_gcb_pavise_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_gcb_pavise_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_gcb_pavise_vs_archers: spawn team 0 Genoese crossbowmen as Scotland and inspect their sprites in 02_t12.png..

#### R2-F24: HRE cannon crew rendered in enemy blue
- **Severity:** Major
- **Area:** Team colour
- **Status:** CONFIRMED (fixed 3bbe00cb)
- **Triage:** The bombard set had no team masks, so under the Empire's runtime gold tint its cannons and crew drew the untinted blue frames (hre_team_mask_audit listed bombard idle/walk/attack falling back, 8 each). Masks generated; the audit now lists none.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age3_shots_03_u_b2.jpg`
- **What happened:** On the HRE (team 0, gold/black) side below the eagle banner, the figures flanking the cannon breech wear bright royal blue matching team 1's colour instead of HRE gold/black.
- **Expected:** All HRE (team 0) units and siege crew should be tinted in HRE gold/black colours.
- **Scenarios:** `units_hre_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age3, batch 2 (spawn mangonel, springald, cannon, gcb, highlander, condottiero for both teams).

#### R2-F25: Halberdier sprites lack blue team colour
- **Severity:** Major
- **Area:** Team colour
- **Status:** CONFIRMED (open, art)
- **Triage:** Cropped game-view screenshot of a red-team Halberdier: dark steel and grey halberd, no visible team cloth at 844x390. The set is being redone by the art agents (0525534e, 609d6325 after this run); recheck after the bake.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_maa_shots_01_setup.jpg`
- **What happened:** Team 0 (Scotland, blue) Halberdiers have no blue team-colour tint anywhere on their armour or clothing while standing (01_setup.png) or dead (02_t12.png–05_end.png), appearing entirely neutral grey/muted brown despite the Scottish banner having a blue pennant and the top-left villagers wearing blue.
- **Expected:** Scottish Halberdiers should display clear blue team-colour accents matching their faction banner and villagers so they are immediately distinguishable from enemies and neutral units.
- **Scenarios:** `fight_halberdier_vs_maa` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_maa --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_maa: inspect team 0 Halberdiers at setup (01_setup.png) and their corpses after the fight (02_t12.png)..

#### R2-F26: Halberdiers fail to close as a group and lose 6v6 to archers
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (by design / harness)
- **Triage:** Idle units hold their post (Defensive stance with a short leash, the AI's too in this arena) and the arena is the live world with walls and rivers; fight_* auto_engage and no_idle_in_contact are green in every scenario. Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_archer_shots_05_end.jpg`
- **What happened:** Halberdiers engage piecemeal (sheet_fight.png), lose 4 of 6 units while killing only 2 archers (with a third halberdier on the left shot dead between 02_t12.png and 03_t20.png without closing), and end in a 2v4 defeat/stalemate (hp0: 157 vs hp1: 187).
- **Expected:** Halberdiers should close on the archers and win the engagement at reach as expected by the scenario.
- **Scenarios:** `fight_halberdier_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_archer: run the 6 Halberdier vs 6 Archer combat scenario to +26s (sheet_fight.png through 05_end.png)..

#### R2-F27: Halberdiers lose 4-to-1 against Knights
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (balance)
- **Triage:** Outcome of a staged fight with the current balance numbers (cdr, bonuses); not checked against the design tables.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_knight_shots_02_t12.jpg`
- **What happened:** All 4 engaging Imperial Age Halberdiers are killed while only 1 of the 4 enemy Knights dies (3 Knights survive with 408 total HP); in sheet_fight.png Halberdiers only appear to hit for 17 while Knights deal 28! charge hits and 14 normal hits.
- **Expected:** Halberdiers should act as an effective anti-cavalry counter and defeat or trade strongly favorably against mounted Knights.
- **Scenarios:** `fight_halberdier_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_knight: spawn 6 Halberdiers (team 0) vs 4 Knights (team 1) and observe the fight through +12s (02_t12.png) and +26s (05_end.png)..

#### R2-F28: Halberdiers missing blue team colour
- **Severity:** Major
- **Area:** Team colour
- **Status:** CONFIRMED (open, art)
- **Triage:** Cropped game-view screenshot of a red-team Halberdier: dark steel and grey halberd, no visible team cloth at 844x390. The set is being redone by the art agents (0525534e, 609d6325 after this run); recheck after the bake.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_archer_shots_01_setup.jpg`
- **What happened:** All team 0 (Scotland) Halberdier sprites—both alive and dead—are rendered in neutral silver/grey armor and pale tan/brown tunics with no blue team colour at all, conflicting with their blue-pennant Scottish banners and the blue-ringed player villagers.
- **Expected:** Halberdiers should display clear blue team-colour accents matching Scotland's faction colour and banners, comparable in visibility to the red tunics on team 1 English archers.
- **Scenarios:** `fight_halberdier_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_archer: inspect the Halberdier sprites at setup (01_setup.png) and throughout the fight (02_t12.png to 05_end.png)..

#### R2-F29: Hostile castle off-screen during entire siege
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (harness)
- **Triage:** The fight camera frames the units, not the target building (cannon / trebuchet siege range is 12 tiles).
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_cannon_vs_castle_shots_02_t12.jpg`
- **What happened:** The hostile castle is completely outside the viewport to the bottom-right in 01_setup.png through 05_end.png (and clipped to a tiny stone corner underneath the virtual joystick in sheet_fight.png), hiding the castle sprite, its health bar, impact effects, and building damage numbers.
- **Expected:** The siege engagement should frame both the attacking cannons and the target castle so building HP drops, impact VFX, and damage numbers are readable.
- **Scenarios:** `fight_cannon_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_cannon_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_cannon_vs_castle: observe viewport throughout 01_setup.png–05_end.png and sheet_fight.png.

#### R2-F30: Hostile castle, HP bar, impact effects, and damage numbers off-screen
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (harness)
- **Triage:** The fight camera frames the units, not the target building (cannon / trebuchet siege range is 12 tiles).
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_treb_vs_castle_shots_03_t20.jpg`
- **What happened:** Throughout 01_setup.png, sheet_fight.png, and 02_t12.png–05_end.png, the camera stays centered on the Town Center and trebuchets and zooms in after setup while projectiles fly off the right edge of the viewport, leaving the target castle, its HP bar, siege impact effects, and damage numbers completely unseen.
- **Expected:** The hostile castle should be visible in view (or framed alongside the siege units) so building HP loss, siege impact effects, and damage numbers are readable.
- **Scenarios:** `fight_treb_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_treb_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_treb_vs_castle — play from 01_setup.png through 05_end.png and observe the trebuchets firing beyond the right edge of the screen..

#### R2-F31: Knight charge bonus triggers despite pikemen and pikemen lose 4v4 clash
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (balance)
- **Triage:** Outcome of a staged fight with the current balance numbers (cdr, bonuses); not checked against the design tables.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_knight_sheet_fight.jpg`
- **What happened:** At t=+2.0s a knight still triggers a '+14' charge bonus ('Charge! +14' / 'Charged! +14') against the pikemen, and all 4 engaged pikemen die while 2 of the 4 knights survive and retreat southeast into the trees (03_t20.png–05_end.png), leaving the fight stalled.
- **Expected:** Pikemen bracing should stop the knights' charge bonus on contact, and pikemen should counter knights rather than losing 4-to-2.
- **Scenarios:** `fight_pike_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_knight: observe the initial clash at t=+2.0s in sheet_fight.png and the resulting 4 dead pikemen vs 2 surviving knights in 03_t20.png–05_end.png..

#### R2-F32: Location HUD shows '40 km north-west of home' while still at home
- **Severity:** Major
- **Area:** HUD
- **Status:** KNOWN (harness)
- **Triage:** The whole player party died in that fight (pop 0/10): the minimap label then reads the open country. Not a start-state bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_archer_vs_knight_shots_03_t20.jpg`
- **What happened:** Once player population reaches 0/10, the minimap location label switches from 'Near Winchester / At home' to 'Open country / 40 km north-west of home' (and shows a '>>' button), even though the viewport only shifted slightly south-east, the village dirt edge and Wandering Peddler are still on screen, and the minimap camera box still touches the home icon (persists in 04_t25.png and 05_end.png).
- **Expected:** The location label and distance should accurately reflect the camera's actual position near Winchester / At home even when the player has 0 units.
- **Scenarios:** `fight_archer_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_archer_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_archer_vs_knight — wait until all player units die (pop 0/10) at +20s (03_t20.png)..

#### R2-F33: MHC units fail to visibly shoot/kite, sit idle in range, and get wiped out by fewer swordsmen
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (balance)
- **Triage:** Outcome of a staged fight with the current balance numbers (cdr, bonuses); not checked against the design tables.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mhc_vs_swords_sheet_fight.jpg`
- **What happened:** No clear ranged projectiles are visible across t=+0.0s to t=+6.0s (only one faint dot at t=+3.5s), the northernmost blue mhc above the farm remains motionless even at t=+5.0s-t=+6.0s while red swordsmen fight on the same farm just tiles away, and all 5 mhc die by 02_t12.png against only 4 active swordsmen (killing only 1).
- **Expected:** Mounted ranged/cavalry units should actively engage enemies in range with visible ranged/attack animations and perform competitively against melee swordsmen.
- **Scenarios:** `fight_mhc_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mhc_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mhc_vs_swords during combat (sheet_fight.png t=+0.0s to t=+6.0s and 02_t12.png).

#### R2-F34: Mangonels face NE into tree while firing ESE at tower
- **Severity:** Major
- **Area:** Animation
- **Status:** UNVERIFIED
- **Triage:** Animation / frame details seen only in 0.5 s samples; not reproduced yet.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mangonel_vs_tower_shots_03_t20.jpg`
- **What happened:** Both mangonels remain oriented up-right (northeast), facing directly into the adjacent oak tree, while launching boulders east-southeast out of their right flank toward the enemy tower.
- **Expected:** Mangonels should rotate to face southeast toward the tower they are attacking.
- **Scenarios:** `fight_mangonel_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mangonel_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mangonel_vs_tower: observe mangonel orientation during combat in 02_t12.png, 03_t20.png, and sheet_fight.png (t=+5.5s to +6.0s)..

#### R2-F35: Mangonels overlap each other and z-order over foreground tree
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (harness staging)
- **Triage:** Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mangonel_vs_tower_shots_02_t12.jpg`
- **What happened:** The two mangonels are stacked directly on top of one another with intersecting wheels, beams, and crew, and the upper mangonel's front beam and crewman draw on top of the large oak tree's foliage even though the tree trunk base is closer to the camera.
- **Expected:** Units should maintain collision spacing so their frames and crew do not interpenetrate, and isometric depth sorting should render the foreground tree canopy in front of units standing behind its trunk.
- **Scenarios:** `fight_mangonel_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mangonel_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mangonel_vs_tower: inspect the two mangonels and adjacent oak tree in 02_t12.png through 05_end.png..

#### R2-F36: Mismatched springald sprite geometry between blue and red teams
- **Severity:** Major
- **Area:** Sprites
- **Status:** UNVERIFIED
- **Triage:** Animation / frame details seen only in 0.5 s samples; not reproduced yet.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age2_shots_03_u_b2.jpg`
- **What happened:** The blue springald (rightmost blue siege engine) renders as a tall, boxy 4-wheeled wagon/carriage with four corner posts and a flat roof, whereas the red springald (bottom-right siege engine) renders as a low, unroofed 2-wheeled sloped torsion ballista with horizontal bow arms.
- **Expected:** Both teams' springald units should use consistent siege-engine art and geometry across teams and facing directions.
- **Scenarios:** `units_fra_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run units_fra_age2 batch 2 (03_u_b2.png) and compare the blue springald (rightmost blue siege engine) against the red springald (bottom-right red siege engine)..

#### R2-F37: Missing heal animation and VFX
- **Severity:** Major
- **Area:** Animation
- **Status:** NOT REPRODUCED
- **Triage:** fight_monk_heal's own check (monks heal) passes; the heal flash is a short ring Neon's 0.5 s frames can miss.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_monk_heal_shots_02_t12.jpg`
- **What happened:** While men-at-arms actively regain HP (left and bottom-left in sheet_fight.png t=+0.0s to +5.0s, and rightmost at ~75% HP in 02_t12.png), no healing particles, glow, beam, or casting animation play; both monks remain in the exact same static pose as when idle in 03_t17.png and 04_end.png.
- **Expected:** Monks should play a distinct healing/casting animation and display a clear visual heal effect on themselves and/or the healed unit while restoring HP.
- **Scenarios:** `fight_monk_heal` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_monk_heal --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_monk_heal: observe monks and wounded men-at-arms during healing in sheet_fight.png (t=+0.0s..+5.0s) and 02_t12.png (+12s)..

#### R2-F38: Most enemy men-at-arms fail to path around wall/river and abandon the fight
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (by design / harness)
- **Triage:** Idle units hold their post (Defensive stance with a short leash, the AI's too in this arena) and the arena is the live world with walls and rivers; fight_* auto_engage and no_idle_in_contact are green in every scenario. Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hcn_vs_infantry_shots_05_end.jpg`
- **What happened:** After killing one isolated HRE hand cannoneer by t=+3.0s, only 3 of the 10 blue men-at-arms complete the detour around the southern stone wall and far-left river end to engage the 5 remaining hand cannoneers (03_t20.png) and die (04_t25.png). The other 7 either stay idle near Ulm Town or walk part-way along the southern wall (02_t12.png, 03_t20.png) and then retreat back to Ulm Town (04_t25.png, 05_end.png), leaving 5 vs 7 units alive and unengaged at scenario end.
- **Expected:** Both sides should path cleanly to each other and sustain engagement until one side wins, without melee units abandoning their route around obstacles and returning to idle.
- **Scenarios:** `fight_hcn_vs_infantry` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hcn_vs_infantry --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_hcn_vs_infantry and observe unit movement from 02_t12.png through 05_end.png..

#### R2-F39: Mounted longbowmen horses vanish and reappear while idle
- **Severity:** Major
- **Area:** Sprites
- **Status:** UNVERIFIED
- **Triage:** Animation / frame details seen only in 0.5 s samples; not reproduced yet.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mlong_vs_swords_shots_04_t25.jpg`
- **What happened:** Two of the three stationary red mounted longbowmen (upper-left below Food 99999 and upper-right under the '3' banner) lose their brown horses completely in 04_t25.png, rendering as lone foot archers, before both horses reappear in the exact same spots 1 second later in 05_end.png (also flickers briefly on the upper-left unit in sheet_fight.png at t=+4.0s to t=+4.5s).
- **Expected:** Mounted longbowmen sprites should keep their horses consistently visible across all idle and combat animation frames without flickering out.
- **Scenarios:** `fight_mlong_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mlong_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mlong_vs_swords: spawn mlong x5 vs swords x5, let the surviving mlong units stand idle after +12s, and observe frames between +20s and +26s (03_t20.png -> 04_t25.png -> 05_end.png)..

#### R2-F40: Neutral bear drawn as flat vector cartoon sprite
- **Severity:** Major
- **Area:** Sprites
- **Status:** NOT REPRODUCED
- **Triage:** No bear exists in the game (wildlife = boar and sheep, both baked); every fight scenario has figFallback 0.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_pike_shots_03_t20.jpg`
- **What happened:** A brown bear near the bottom-left edge (~35% across) is rendered as a flat vector cartoon figure with thick black outlines and flat brown fills, clashing starkly with the detailed baked isometric wild boar immediately to its right.
- **Expected:** All wildlife units including bears should use detailed baked isometric sprites matching the boar and combat units.
- **Scenarios:** `fight_knight_vs_pike` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_pike at +20s (03_t20.png) as the neutral bear walks along the bottom edge of the viewport..

#### R2-F41: No visible arquebusier smoke, ignite flash, or ball projectiles
- **Severity:** Major
- **Area:** Animation
- **Status:** NOT REPRODUCED
- **Triage:** tests/test_gun_ignition.py passes at this HEAD: ignition, bang 0.26 s later, ball hits (5 ignitions, 5 bangs). Neon sampled 0.5 s frames.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_arquebusier_vs_infantry_shots_02_t12.jpg`
- **What happened:** Across all 13 combat frames in sheet_fight.png (t=+0.0s to +6.0s) and in 02_t12.png (+12s, where two arquebusiers are visibly aiming horizontally at a swordsman), no gunpowder smoke puffs, ignite/muzzle flashes, or musket ball projectiles are visible (inferred missing or too brief to register).
- **Expected:** Firing arquebusiers should display an ignite and shot animation with visible muzzle flash, lingering gunpowder smoke, and musket ball hits.
- **Scenarios:** `fight_arquebusier_vs_infantry` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_arquebusier_vs_infantry --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_arquebusier_vs_infantry and inspect the arquebusiers fighting during sheet_fight.png (t=+0.0s to +6.0s) and 02_t12.png (+12s)..

#### R2-F42: Opaque jagged team-colour silhouette artifact over roof and tree
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_mxbow_shots_05_end.jpg`
- **What happened:** When a blue mounted crossbowman stands behind the top-left edge of the Wandering Peddler building, a large, jagged, opaque flat bright-blue polygon renders across the brown roof shingles (also visible in 04_t25.png and sheet_fight.png at t=+1.5s to t=+2.5s and t=+6.0s). Similarly, a red berserker standing behind the oak tree renders as a solid opaque flat-red cutout over the tree trunk in 01_setup.png and all 13 frames of sheet_fight.png.
- **Expected:** Occluded units behind buildings or trees should either remain cleanly hidden or display a subtle, semi-transparent, properly shaped silhouette/outline rather than an opaque jagged colour blob over the roof or tree.
- **Scenarios:** `fight_berserker_vs_mxbow` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_mxbow --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_mxbow: let the fight run past +1.5s and to +25s/+26s as blue mxbow move behind the Wandering Peddler roof (or observe the berserker behind the oak tree at setup through +6s)..

#### R2-F43: Pavise vanishes in crossbow shooting pose and units freeze aiming
- **Severity:** Major
- **Area:** Animation
- **Status:** UNVERIFIED
- **Triage:** Animation / frame details seen only in 0.5 s samples; not reproduced yet.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_gcb_pavise_vs_archers_shots_03_t20.jpg`
- **What happened:** Genoese crossbowmen only display their pavise shield when crouched/reloading; whenever they switch to their standing crossbow-aiming/shooting pose (e.g., the two left-side crossbowmen in 03_t20.png, 04_t25.png, and 05_end.png, and the center crossbowman in 02_t12.png), the pavise disappears completely. After combat stops in 04_t25.png and 05_end.png, two survivors remain frozen in this pavise-less aiming pose.
- **Expected:** The pavise should remain held up or planted in front of Genoese crossbowmen while shooting, and units should return to an idle/cover pose once they stop firing.
- **Scenarios:** `fight_gcb_pavise_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_gcb_pavise_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_gcb_pavise_vs_archers: watch team 0 Genoese crossbowmen attack archers from 01_setup.png through 05_end.png..

#### R2-F44: Persistent flat bright-red blob/silhouette overlapping right-side units
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age2_shots_03_u_b2.jpg`
- **What happened:** At the exact same world position just above-left of the dark-green tree on the right, a bright flat orange-red/crimson blob with no baked sprite detail appears in all five screenshots: standalone in 01_u_b0.png, as a flat red patch under the white-clad unit in 02_u_b1.png, drawn directly over the front of the red mangonel in 03_u_b2.png, covering the lower body of the soldier under red banner 6 in 04_u_b3.png, and covering the torso of the red varangian under red banner 2 in 05_u_b4.png (inferred: persistent entity stuck as a flat team loading silhouette or sprite/z-order artifact).
- **Expected:** Only cleanly rendered baked sprites for the spawned red units should appear, with no flat bright-red placeholder silhouette or artifact overlapping them.
- **Scenarios:** `units_fra_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run units_fra_age2 and inspect the right-side red unit group just above-left of the dark-green tree across batches 0 through 4 (01_u_b0.png to 05_u_b4.png)..

#### R2-F45: Pikes do not visibly stop Gendarme charge; 8 pikes wiped with 0 losses
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (by design / harness)
- **Triage:** Idle units hold their post (Defensive stance with a short leash, the AI's too in this arena) and the arena is the live world with walls and rivers; fight_* auto_engage and no_idle_in_contact are green in every scenario. Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_gendarme_sheet_fight.jpg`
- **What happened:** At t=+1.0s and t=+1.5s the 4 Gendarmes land 'Charge! +19' directly into the pikemen with no visible brace negation/feedback, and by +12s all 8 pikemen are dead while all 4 Gendarmes survive (hp1: 858 at +26s; inferred brace failure or anti-cavalry imbalance).
- **Expected:** Pikemen should visibly brace to blunt or negate the Gendarmes' cavalry charge bonus and deal effective counter-damage rather than being wiped out with zero enemy losses.
- **Scenarios:** `fight_pike_vs_gendarme` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_gendarme --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_gendarme: engage 8 team-0 pikemen against 4 team-1 French Gendarmes and observe t=+0.0s to t=+6.0s and fight end..

#### R2-F46: Red cannon and springald fused together
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (harness staging)
- **Triage:** Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age3_shots_03_u_b2.jpg`, `docs/qa_shots_r2/webkit_units_fra_age4_shots_03_u_b2.jpg`
- **What happened:** Under the lower red English banner, the team-1 cannon and springald (along with their crewmen and green health bars) are stacked directly on top of each other into a single tangled overlap.
- **Expected:** Each siege engine should spawn and stand with clear separation so no two units are fused or overlapping.
- **Scenarios:** `units_fra_age3` (webkit), `units_fra_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Scenario units_fra_age3, batch 2 (03_u_b2.png): spawn mangonel, springald, cannon, gcb, highlander, and condottiero for both teams and inspect team 1 under the lower red banner..

#### R2-F47: Red friendly berserker shows blue occlusion silhouette behind tree
- **Severity:** Major
- **Area:** Team colour
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_pike_shots_04_t25.jpg`
- **What happened:** The wounded England (red, team 0) berserker standing under the left edge of the central oak tree canopy renders as a flat opaque bright-blue cutout silhouette—matching the enemy Scotland (blue, team 1) colour—while its grey axe blade remains normally drawn and detached to the left of the foliage (also begins on its head/shoulder in 03_t20.png and persists in 05_end.png).
- **Expected:** Behind-tree occlusion silhouettes should use the unit's own team colour (red for England, team 0) and stay visually consistent with its weapon and silhouette.
- **Scenarios:** `fight_berserker_vs_pike` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_pike: let the fight finish (+20s to +26s) as the surviving wounded berserker walks back under the oak tree canopy in 03_t20.png–05_end.png..

#### R2-F48: Selection panel background is completely transparent
- **Severity:** Major
- **Area:** HUD
- **Status:** KNOWN (by design)
- **Triage:** The command panel is the owner's 'liquid glass' (translucent gradient with backdrop blur, index.html #panel); headless WebKit shows less blur than a phone.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_port_fra_shots_02_tc_panel.jpg`
- **What happened:** The bottom selection panel (both Town Center in 02_tc_panel.png and Villagers in 03_vill_panel.png) renders with only thin translucent borders and no dark backdrop fill or blur. White labels and icons (such as 'Villager', '50', 'Castle Age', '5 units', and 'Economic') sit directly over the bright stone tower and grass behind the panel, severely hurting readability.
- **Expected:** The bottom selection panel and its action buttons should have a dark semi-opaque background matching the top HUD pills and 'Near Tours' badge so all text, icons, and costs remain high-contrast and readable over any terrain or building.
- **Scenarios:** `layout_phone_port_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_port_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_port_fra — select the Town Center (02_tc_panel.png) or villagers (03_vill_panel.png) in WebKit at 390x844..

#### R2-F49: Send group button overlaps Tribute text in Targets overlay
- **Severity:** Major
- **Area:** HUD
- **Status:** CONFIRMED (fixed 95509d9f)
- **Triage:** Reproduced on the World Map screenshot (Plunder / Tribute lines ran under the Send group button: nowrap spans in a shrinking flex column); wraps now, re-screenshot checked, test_roam_realms / encounters / diplomacy pass.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_port_sco_shots_04_map.jpg`
- **What happened:** In the Map screen's Targets card, the 'Send group' button for Perth sits directly on top of '5 min' in 'Tribute: 9 gold every 5 min', cutting off the upper half of the text; the Perth and Glasgow 'Send group' buttons are also horizontally misaligned with each other.
- **Expected:** Each target row's 'Send group' button should align consistently (e.g. right-aligned or placed on its own row) with clear padding and zero overlap over adjacent text.
- **Scenarios:** `layout_phone_port_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_port_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_port_sco: step 4 (open Map).

#### R2-F50: Send group button overlaps Tribute text in Targets panel
- **Severity:** Major
- **Area:** HUD
- **Status:** CONFIRMED (fixed 95509d9f)
- **Triage:** Reproduced on the World Map screenshot (Plunder / Tribute lines ran under the Send group button: nowrap spans in a shrinking flex column); wraps now, re-screenshot checked, test_roam_realms / encounters / diplomacy pass.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_sco_shots_04_map.jpg`, `docs/qa_shots_r2/webkit_layout_phone_land_sco_shots_04_map.jpg`
- **What happened:** In the World Map Targets panel, the 'Send group' button for Perth is shifted left out of alignment with the 'Attack' and Glasgow 'Send group' buttons, directly overlapping 'Tribute: 9 gold every' and obscuring the interval ('5 min').
- **Expected:** All 'Send group' buttons should right-align cleanly in a dedicated column without overlapping any target text.
- **Scenarios:** `layout_desktop_sco` (webkit), `layout_phone_land_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_sco: open the World Map (step 4)..

#### R2-F51: Team 0 siege and infantry units stacked/overlapping
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (harness staging)
- **Triage:** Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age2_shots_03_u_b2.jpg`
- **What happened:** Directly below Team 0's HRE eagle banner, the white-shield Genoese crossbowman, the blue-tinted figure, and the dark wheeled siege carriage with its crew overlap heavily into one cluster, obscuring the third Team 0 siege engine.
- **Expected:** All spawned units and siege engines should maintain clear collision separation without overlapping or fusing.
- **Scenarios:** `units_hre_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age2, batch 2 (03_u_b2.png) spawning siege and infantry on Team 0.

#### R2-F52: Team 0 unit rendered in enemy blue in batch 2
- **Severity:** Major
- **Area:** Team colour
- **Status:** CONFIRMED (fixed 3bbe00cb)
- **Triage:** The bombard set had no team masks, so under the Empire's runtime gold tint its cannons and crew drew the untinted blue frames (hre_team_mask_audit listed bombard idle/walk/attack falling back, 8 each). Masks generated; the audit now lists none.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age2_shots_03_u_b2.jpg`
- **What happened:** A unit directly under Team 0's HRE gold eagle banner (overlapping the upper-left of the dark wheeled siege carriage) is coloured bright royal blue matching enemy Team 1, and the adjacent infantryman left of the banner wears bright red with no clear HRE gold/black tint.
- **Expected:** Every Team 0 (HRE) unit should clearly display HRE gold-and-black team colouring and never use enemy blue.
- **Scenarios:** `units_hre_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age2, batch 2 (03_u_b2.png) spawning ['mangonel', 'springald', 'cannon', 'gcb', 'highlander', 'condottiero'] for both teams.

#### R2-F53: Team 1 units spawn overlapping and clipping into Wandering Peddler buildings
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (harness staging)
- **Triage:** Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_eng_age2_shots_03_u_b2.jpg`, `docs/qa_shots_r2/webkit_units_eng_age3_shots_03_u_b2.jpg`
- **What happened:** Across all 5 batches (01_u_b0.png through 05_u_b4.png), Team 1 (blue) units spawn behind or intersecting the Wandering Peddler stall and cottage. In 03_u_b2.png, blue siege engines visibly clip into the stall roof and cottage walls; in 02_u_b1.png and 05_u_b4.png, units including the ram and normanknight are completely hidden behind the right cottage.
- **Expected:** Units should respect building collision/clearance footprints and spawn on open ground without intersecting or being hidden inside world structures.
- **Scenarios:** `units_eng_age2` (webkit), `units_eng_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_eng_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_eng_age2 and inspect Team 1 spawns in batches 0–4 (01_u_b0.png to 05_u_b4.png), especially batch 2 siege units (03_u_b2.png) and batch 4 (05_u_b4.png)..

#### R2-F54: Team-0 berserker stuck as flat red silhouette
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN (by design)
- **Triage:** A unit behind a tree, building or wall is drawn as a flat team-colour silhouette (drawn with TEAMR[team], red for England / Portugal, blue for the others; the Empire's ring and silhouette were wrong until 39e5f17c). Code read: no unit is drawn in the other team's colour by it.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_archer_shots_05_end.jpg`
- **What happened:** The fourth living team-0 berserker directly under the English banner '4' (identifiable by its green HP bar and the squad count '4') remains a flat, solid-red humanoid loading silhouette across every image in the sequence (01_setup.png, all 13 frames of sheet_fight.png, 02_t12.png, 03_t20.png, 04_t25.png, and 05_end.png), while the three neighboring berserkers render their detailed baked sprites.
- **Expected:** All team-0 berserkers should resolve to their detailed baked unit sprites rather than staying stuck on the flat single-colour loading placeholder for the entire fight.
- **Scenarios:** `fight_berserker_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_berserker_vs_archer (webkit, 844x390) and observe the team-0 berserker under English banner '4' from setup (01_setup.png) through end of fight (+26s, 05_end.png)..

#### R2-F55: Transparent selection panel makes buttons unreadable
- **Severity:** Major
- **Area:** HUD
- **Status:** KNOWN (by design)
- **Triage:** The command panel is the owner's 'liquid glass' (translucent gradient with backdrop blur, index.html #panel); headless WebKit shows less blur than a phone.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_land_sco_shots_02_tc_panel.jpg`
- **What happened:** The bottom selection panel (Town Center in 02_tc_panel.png and 5 units in 03_vill_panel.png) renders with a nearly transparent background over live grass, trees, and buildings, leaving poor text contrast and making the dimmed Castle Age button's icon, label, hotkey, and cost almost unreadable.
- **Expected:** The bottom selection panel and its action buttons should have a dark, high-contrast background so all icons, labels, and costs—including disabled states—are clearly legible.
- **Scenarios:** `layout_phone_land_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_land_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_land_sco: step 02_tc_panel (select Town Center) and step 03_vill_panel (select villagers).

#### R2-F56: Trebuchets render as flat 2D vector cartoon figures on setup
- **Severity:** Major
- **Area:** Sprites
- **Status:** KNOWN
- **Triage:** The trebuchet draws the canvas figure until its baked set loads (trebFallback counter 1-3 in the first frames); test_trebuchet_sprites passes.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_treb_vs_castle_shots_01_setup.jpg`
- **What happened:** Both trebuchets in 01_setup.png are drawn as flat, thick-black-outlined 2D vector cartoon side-profiles without crewmen instead of the detailed shaded isometric baked trebuchet sprites seen in sheet_fight.png and 02_t12.png–05_end.png.
- **Expected:** Trebuchets should render with their detailed baked isometric sprites from setup onward rather than mismatched flat vector cartoon fallback art.
- **Scenarios:** `fight_treb_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_treb_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_treb_vs_castle — view both trebuchets on the right side of the Town Center in 01_setup.png before the fight frames begin..

#### R2-F57: Two battering rams stack and clip inside each other
- **Severity:** Major
- **Area:** Gameplay
- **Status:** KNOWN (harness staging)
- **Triage:** Harness staging: the arena spawns both armies on open ground of the live roam world, so buildings, walls, rivers, trees and the Wandering Peddler end up in the way; not a game bug.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_tower_shots_04_t35.jpg`
- **What happened:** Both team-0 battering rams (n0=2) occupy nearly the exact same coordinates during movement, combat, and post-combat idle, causing their roofs, wooden frames, and wheels to intersect into one overlapping shape with two closely offset blue flags.
- **Expected:** Unit collision/separation should keep both battering rams cleanly spaced apart so each siege engine is distinct without overlapping.
- **Scenarios:** `fight_ram_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_tower: spawn 2 rams and attack the enemy tower; observe them stacked in sheet_fight.png, 02_t12.png, 03_t20.png, 04_t35.png, and 05_end.png..

#### R2-F58: Two dead swordsmen invisible at +12s, pop in at +20s
- **Severity:** Major
- **Area:** Sprites
- **Status:** UNVERIFIED
- **Triage:** Animation / frame details seen only in 0.5 s samples; not reproduced yet.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_jn_vs_swords_shots_02_t12.jpg`
- **What happened:** Two of the five red blood pools (center-left behind the lower-middle jinete, and lower-right below the wounded jinete) have no corpse sprite at +12s, leaving bare red puddles; eight seconds later in 03_t20.png (and 04_t25.png/05_end.png), full red swordsman corpses suddenly appear inside both pools (inferred delayed corpse sprite load/render).
- **Expected:** All killed enemy swordsmen should animate their death and display their corpse sprites immediately upon dying, without disappearing and popping in seconds later.
- **Scenarios:** `fight_jn_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_jn_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_jn_vs_swords: let the 5 jn defeat the 5 swords, inspect 02_t12.png (+12s) and compare against 03_t20.png (+20s)..

#### R2-F59: Visible enemy units missing from minimap
- **Severity:** Major
- **Area:** HUD
- **Status:** UNVERIFIED
- **Triage:** Enemy dots outside the sight radius are hidden by the fog by design; not checked.
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_arquebusier_vs_infantry_shots_02_t12.jpg`, `docs/qa_shots_r2/webkit_fight_halberdier_vs_knight_shots_01_setup.jpg`, `docs/qa_shots_r2/webkit_fight_halberdier_vs_maa_shots_02_t12.jpg`, `docs/qa_shots_r2/webkit_units_fra_age4_shots_03_u_b2.jpg`
- **What happened:** Despite 8 to 12 red team-1 swordsmen standing inside revealed, fog-free terrain within the camera's white viewport diamond near Burgos, no red enemy dots appear anywhere on the top-right minimap across 01_setup.png through 05_end.png.
- **Expected:** Enemy units inside revealed terrain should be displayed on the minimap as red dots matching team 1's colour.
- **Scenarios:** `fight_arquebusier_vs_infantry` (webkit), `fight_halberdier_vs_knight` (webkit), `fight_halberdier_vs_maa` (webkit), `units_fra_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_arquebusier_vs_infantry --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_arquebusier_vs_infantry and inspect the top-right minimap in 01_setup.png through 05_end.png..

### Minor Findings

#### R2-F60: Active enemy castle missing from minimap
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_cannon_vs_castle_shots_02_t12.jpg`
- **What happened:** The top-right circular minimap shows the player's Town Center icon and a tiny white dot due east, but displays no red/enemy building marker to the southeast where the hostile castle is actively fighting the cannons.
- **Expected:** A discovered hostile castle within combat range of the player's units should be marked in the enemy team colour on the minimap.
- **Scenarios:** `fight_cannon_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_cannon_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_cannon_vs_castle: inspect the top-right minimap in 01_setup.png through 05_end.png.

#### R2-F61: Archers overlap trees with flat neon orange-red occlusion cutouts
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hob_vs_archer_shots_02_t12.jpg`
- **What happened:** Two enemy red archers stand directly inside the lower-middle trees across all frames (and a third is wedged behind a tree under the joystick); their occluded lower bodies and bows render as flat, unshaded bright orange-red silhouettes pasted over the tree canopies, clashing with their dark detailed heads and the dark crimson tunic of the unoccluded archer beside them.
- **Expected:** Units should not spawn or stand embedded inside impassable trees, and any behind-tree silhouette effect should look visually consistent with the unit's team tint and shading.
- **Scenarios:** `fight_hob_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hob_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_hob_vs_archer: inspect the two red archers in the lower-middle trees across 01_setup.png through 05_end.png..

#### R2-F62: Army banners render on top of Castle Age HUD toast
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_swords_shots_01_setup.jpg`
- **What happened:** The enemy English army banner ('4') overlaps and renders in front of the bottom-right corner and gold border of the Castle Age notification toast (and in sheet_fight.png at t=+2.0s, both army banners draw opaque over the fading toast text).
- **Expected:** Screen-space HUD toasts and modals should always render in front of world-space unit banners.
- **Scenarios:** `fight_highlander_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_highlander_vs_swords: view 01_setup.png and sheet_fight.png (t=+0.0s and t=+2.0s) while the Castle Age toast is on screen over unit banners..

#### R2-F63: Arrow projectiles rendered backwards (180 degrees flipped)
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_archer_shots_05_end.jpg`
- **What happened:** An arrow fired from the bottom-right red archers toward the top-left blue knights is drawn with its bright white V-shaped fletching ('>') on the leading (left) end and its brown shaft trailing to the right (also visible mid-flight to the left of the red '5' banner in 01_setup.png).
- **Expected:** Fired arrows should orient along their direction of travel, with the arrowhead leading toward the target (top-left) and the fletching trailing behind (bottom-right).
- **Scenarios:** `fight_knight_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_archer: observe red archers firing up-left at the blue knights in 01_setup.png and 05_end.png (+26s)..

#### R2-F64: Attacking knights heavily stack and overlap in melee
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_archer_vs_knight_shots_02_t12.jpg`
- **What happened:** During melee attacks in sheet_fight.png (t=+2.0s to t=+5.5s) and at the top-left of 02_t12.png, the 4 blue knights crowd onto nearly identical coordinates so their horses, riders, and lances intersect into a single overlapping mass.
- **Expected:** Mounted units should maintain collision/separation spacing around their target so individual knights remain distinct during melee.
- **Scenarios:** `fight_archer_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_archer_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_archer_vs_knight — observe the 4 blue knights engaging targets in sheet_fight.png (t=+2.0s–+5.5s) and top-left of 02_t12.png..

#### R2-F65: Barracks red team flag floats detached above roof
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_barracks_shots_02_t12.jpg`
- **What happened:** The enemy barracks' red triangular flag and pole float in empty grass well above the roof ridge, disconnected from the building structure (also visible in 01_setup.png, sheet_fight.png, and 03_t20.png; disappears when destroyed in 04_t35.png).
- **Expected:** The building's team flag should be anchored directly onto its roof, tower, or wall.
- **Scenarios:** `fight_ram_vs_barracks` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_barracks --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_barracks — inspect the red pennant above the enemy barracks in 01_setup.png, 02_t12.png, or 03_t20.png..

#### R2-F66: Batch 3 infantry lack visible team colour tint
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age3_shots_04_u_b3.jpg`
- **What happened:** Several batch 3 infantry units on both teams (including the steel-armoured soldier directly below the blue '6' banner, the unit below-left of it, and the grey soldiers below the HRE '4' banner) appear nearly uniform grey/brown with no clear team colour.
- **Expected:** Every unit should display clearly recognizable gold/black (HRE) or blue (enemy) team accents.
- **Scenarios:** `units_hre_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age3, batch 3 (spawn arquebusier, dop, hcn, arc, vaxe, berserker for both teams).

#### R2-F67: Battering rams overlap and clip into each other
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_barracks_shots_04_t35.jpg`
- **What happened:** The two battering rams stack tightly into each other along the same axis so the rear ram's iron head and front frame are buried inside the back half of the front ram, merging their roofs into one elongated vehicle (also visible in 05_end.png).
- **Expected:** Siege units should maintain collision separation and position around the target building without interpenetrating each other.
- **Scenarios:** `fight_ram_vs_barracks` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_barracks --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_barracks — send both rams to attack the enemy barracks and inspect their positions after the barracks is destroyed (04_t35.png, 05_end.png)..

#### R2-F68: Behind-building occlusion silhouettes have abrupt flat cutoffs on roofs
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_eng_age2_shots_05_u_b4.jpg`
- **What happened:** When Team 1 units stand behind the Wandering Peddler buildings (01_u_b0.png–05_u_b4.png), their occlusion silhouettes render as flat, opaque-looking bright blue cutouts over the thatch with ruler-straight horizontal bottom cutoffs (clearly seen on the normanknight in 05_u_b4.png and ram in 02_u_b1.png) and jagged blue triangles over the stall roof (03_u_b2.png).
- **Expected:** Behind-building unit silhouettes should render as clean, properly masked semi-transparent outlines/tints without abrupt rectangular clipping or jagged roof artifacts.
- **Scenarios:** `units_eng_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_eng_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_eng_age2 and observe the Wandering Peddler roofs in 01_u_b0.png–05_u_b4.png, particularly 05_u_b4.png..

#### R2-F69: Behind-tree unit occlusion renders as an oversized bright-red blob
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_swords_shots_03_t20.jpg`
- **What happened:** An English Swordsman standing behind the lower-center tree shows his normal head and shoulders above the foliage while his occluded lower body renders as a lumpy, flat bright-red blotch roughly 2-3x wider than his body on top of the tree leaves (similar flat red blotches appear on trees in 02_t12.png, 04_t25.png, and 05_end.png).
- **Expected:** Occluded units behind trees should render a clean silhouette accurately matching the unit's standing body proportions without oversized red blotches over the canopy.
- **Scenarios:** `fight_highlander_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_highlander_vs_swords: observe surviving Swordsmen standing behind the bottom-center-right trees in 02_t12.png through 05_end.png..

#### R2-F70: Blocky diamond river tiles and water ripples on beige ford
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age2_shots_05_u_b4.jpg`
- **What happened:** The river has harsh, unblended sawtooth diamond tile boundaries (including an isolated L-shaped dark water patch on the right), and curved white water-ripple highlights are drawn on top of the opaque tan/beige ford tiles (visible in all five screenshots, clearest in 05_u_b4.png).
- **Expected:** Water shorelines and river fords should blend smoothly with adjacent terrain without sharp checkerboard diamond edges or water ripples appearing over dry-looking beige tiles.
- **Scenarios:** `units_hre_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age2, inspect river and ford crossing in 05_u_b4.png (and 01_u_b0.png-04_u_b3.png).

#### R2-F71: Blocky dirt-to-grass edges and visible diagonal grass tile seams
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_treb_vs_castle_shots_02_t12.jpg`
- **What happened:** Transitions between brown dirt and green grass show hard, unblended isometric diamond edges, and the lower-right grass area displays crisp straight diagonal grid seams between mismatched shades of green (visible in 01_setup.png and 02_t12.png–05_end.png).
- **Expected:** Ground transitions between dirt and grass should be smoothly blended and adjacent grass tiles should join seamlessly without visible grid lines.
- **Scenarios:** `fight_treb_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_treb_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_treb_vs_castle — inspect the dirt road borders around the thatched house and the grass near the lower-right joystick in 01_setup.png and 02_t12.png–05_end.png..

#### R2-F72: Blocky river shoreline tiles and water ripples on sandy tiles
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_dop_vs_archers_shots_02_t12.jpg`
- **What happened:** The river has harsh zig-zag diamond tile seams with no shoreline blending (including a disconnected 3-tile water patch beneath Near Ulm), and curved white water-ripple arcs are drawn onto adjacent dry/beige sandy tiles along the bank and crossing.
- **Expected:** Water tiles should blend smoothly into shoreline banks and water ripple decals should only appear on water tiles.
- **Scenarios:** `fight_dop_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_dop_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_dop_vs_archers: inspect the river and adjacent beige tiles across the center of the viewport in 01_setup.png through 05_end.png..

#### R2-F73: Blocky stair-step grass-to-dirt terrain seams
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_archer_shots_03_t20.jpg`, `docs/qa_shots_r2/webkit_fight_highlander_vs_pike_shots_03_t20.jpg`, `docs/qa_shots_r2/webkit_fight_highlander_vs_swords_shots_01_setup.jpg`, `docs/qa_shots_r2/webkit_fight_pike_vs_knight_shots_03_t20.jpg`
- **What happened:** The border between the green grass and the brown dirt clearing shows razor-sharp, unblended isometric zig-zag tile seams forming blocky stair-step edges around the arena.
- **Expected:** Terrain transitions between grass and dirt should use blended/feathered edge tiles for a natural ground boundary.
- **Scenarios:** `fight_halberdier_vs_archer` (webkit), `fight_highlander_vs_pike` (webkit), `fight_highlander_vs_swords` (webkit), `fight_pike_vs_knight` (webkit), `units_eng_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_archer: observe the grass-to-dirt perimeter on the left and top edges of the clearing in any screenshot (e.g., 03_t20.png)..

#### R2-F74: Blocky unblended dirt edges and sharp diagonal grass seam
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_knight_shots_01_setup.jpg`
- **What happened:** The brown dirt patch on the left has harsh, stair-stepped rectangular borders against the grass, and a ruler-straight NE-to-SW diagonal seam cuts across the grass field where darker green abruptly transitions to bright yellow-green with no feathering (visible across all shots).
- **Expected:** Terrain transitions between dirt and grass and between grass shades should blend smoothly without hard straight tile seams.
- **Scenarios:** `fight_berserker_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_knight: inspect the ground around the thatched hut and battlefield in 01_setup.png or 02_t12.png..

#### R2-F75: Blocky unblended dirt-to-grass terrain seams
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_cannon_vs_castle_shots_02_t12.jpg`, `docs/qa_shots_r2/webkit_fight_halberdier_vs_maa_shots_01_setup.jpg`, `docs/qa_shots_r2/webkit_fight_mhc_vs_swords_shots_01_setup.jpg`, `docs/qa_shots_r2/webkit_layout_phone_land_sco_shots_01_start.jpg`
- **What happened:** The brown dirt patches on the left and along the bottom-right edge meet the green grass with harsh 90-degree isometric tile borders and no edge blending.
- **Expected:** Terrain transitions between dirt and grass tiles should be blended or feathered smoothly without stark rectangular seams.
- **Scenarios:** `fight_cannon_vs_castle` (webkit), `fight_halberdier_vs_maa` (webkit), `fight_mhc_vs_swords` (webkit), `layout_phone_land_sco` (webkit), `layout_phone_port_fra` (webkit), `save_reload_sco` (webkit), `start_eng` (webkit), `start_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_cannon_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_cannon_vs_castle: inspect the dirt/grass borders on the left and bottom-right in 01_setup.png–05_end.png.

#### R2-F76: Blocky unblended terrain and disconnected jagged river
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_hre_shots_01_frame1.jpg`
- **What happened:** The river along the bottom is rendered as harsh, unblended diamond tiles in a checkerboard pattern of water, sand, dirt, and grass, and is broken into two disconnected water patches on the bottom-left despite appearing continuous on the minimap; the large brown dirt area above the Town Center also has razor-sharp unblended tile edges.
- **Expected:** Smoothly blended terrain and shoreline transitions with a continuous river geometry matching the minimap.
- **Scenarios:** `start_hre` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_hre --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_hre: launch a roam world as HRE and inspect the bottom river and upper dirt terrain on frame 1 (also persists in 02_settled.png)..

#### R2-F77: Blocky unblended water/terrain tiles and disconnected river segment
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hcn_vs_infantry_shots_02_t12.jpg`
- **What happened:** The river is drawn as sharp, unblended isometric diamond tiles creating jagged sawtooth edges against land, and the tan crossing near Ulm Town completely severs the water into a small disconnected zigzag of water diamonds on the right. Terrain patches such as the 4 berry bushes on stark green diamonds inside flat brown dirt (03_t20.png, 04_t25.png) also show hard tile seams.
- **Expected:** Shorelines and terrain transitions should blend smoothly without jagged checkerboard seams or disconnected water tiles.
- **Scenarios:** `fight_hcn_vs_infantry` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hcn_vs_infantry --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_hcn_vs_infantry and inspect the river, crossing, and bottom-left berry bushes in 01_setup.png through 05_end.png..

#### R2-F78: Bottom selection panel and buttons too transparent to read clearly
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_fra_shots_02_tc_panel.jpg`
- **What happened:** The Town Center (and villager) selection panel and its action buttons have almost completely transparent backgrounds, letting buildings and grass show through at near-full brightness. 'Castle Age' and its '800 200' cost are low-contrast over the brown roof behind them, and the green HP bar blends into the green grass.
- **Expected:** The bottom selection panel and action buttons should have a darker semi-opaque backdrop (matching the top HUD pills and minimap label) so all button text, costs, and the HP bar remain clearly readable over any terrain.
- **Scenarios:** `layout_desktop_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_fra: select the Town Center (02_tc_panel.png) or select the 5 villagers (03_vill_panel.png) at 1280x720 in WebKit..

#### R2-F79: Bottom selection panel lacks dark backdrop, causing poor text contrast
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_land_fra_shots_02_tc_panel.jpg`
- **What happened:** The bottom selection panel and its action cards are nearly completely transparent (visible in both 02_tc_panel.png and 03_vill_panel.png), allowing stone walls, the watchtower roof, and grass to show through directly behind white and amber labels such as 'Town Center', 'Castle Age 800 200', 'Delete', 'Idle', '5 units', and 'Garrison'.
- **Expected:** The bottom selection panel should have a dark translucent backdrop (consistent with the top resource pills and minimap label) so all labels, icons, and costs remain crisp and legible over any terrain or building.
- **Scenarios:** `layout_phone_land_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_land_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_land_fra: select the Town Center (step 2) or the villagers (step 3) on an 844x390 landscape viewport..

#### R2-F80: Bottom-left circular action button overlaps the selection panel edge
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_land_fra_shots_03_vill_panel.jpg`, `docs/qa_shots_r2/webkit_save_reload_fra_shots_01_after_reload.jpg`
- **What happened:** In 03_vill_panel.png (and similarly in 02_tc_panel.png), the left rounded border of the bottom selection panel runs behind the right arc of the bottom-left circular hammer/sword button, crowding the first action card.
- **Expected:** The bottom selection panel should have clear horizontal margin from the bottom-left circular action button with no overlap.
- **Scenarios:** `layout_phone_land_fra` (webkit), `save_reload_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_land_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_land_fra: select the Town Center (step 2) or the villagers (step 3) at 844x390..

#### R2-F81: Castle Age modal obscures center of combat for ~4.5 seconds
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hob_vs_archer_sheet_fight.jpg`
- **What happened:** The large opaque 'Castle Age' popup sits in the center of the 844x390 screen from 01_setup.png through t=+4.5s in sheet_fight.png, completely blocking the view of the front hobelar's fight and death until t=+5.0s.
- **Expected:** Age-up notifications should be compact, positioned out of the center combat area (e.g., top banner), or dismissible/brief so they do not hide active battles on small mobile viewports.
- **Scenarios:** `fight_hob_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hob_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_hob_vs_archer: view 01_setup.png and frames t=+0.0s through t=+5.0s in sheet_fight.png..

#### R2-F82: Castle Age popup obstructs active combat for >6s
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mxbow_vs_swords_sheet_fight.jpg`
- **What happened:** The large opaque centered 'Castle Age' notification banner stays on screen across all 13 frames (t=+0.0s to t=+6.0s) with no dismiss button, completely hiding advancing red swordsmen around t=+1.5s to t=+2.5s and obstructing the middle of the fight.
- **Expected:** Age-up notifications should be positioned out of the center combat area (e.g., compact top banner), fade more quickly, or allow easy dismissal so they do not obscure active battles on a 844x390 screen.
- **Scenarios:** `fight_mxbow_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mxbow_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mxbow_vs_swords: advance to Castle Age at setup (01_setup.png) and immediately start the fight; observe the centered banner remaining through t=+6.0s in sheet_fight.png..

#### R2-F83: Castle Age toast blocks center screen for >12s
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_monk_heal_sheet_fight.jpg`
- **What happened:** The centered 'Castle Age' announcement banner remains fully opaque for all 6 seconds of sheet_fight.png (t=+0.0s to +6.0s) and is still fading out at +12s in 02_t12.png, obscuring the center units, upper-left monk, and squad banner.
- **Expected:** Age-up toasts should dismiss after a brief duration (e.g., 3-4 seconds) or sit higher/smaller so they do not obstruct center gameplay for over 12 seconds.
- **Scenarios:** `fight_monk_heal` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_monk_heal --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_monk_heal: advance to Castle Age at setup and observe the center toast persistence across 01_setup.png, sheet_fight.png, and 02_t12.png (+12s)..

#### R2-F84: Center Castle Age banner obscures combat and floating combat text
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_knight_shots_01_setup.jpg`
- **What happened:** The large dark 'Castle Age' notification sits dead-center over the battlefield from 01_setup.png through t=+4.0s in sheet_fight.png, hiding the front pikemen and covering/overlapping the 'Braced' and 'Charge! +14' floating combat text.
- **Expected:** Age-up notifications should be positioned near the top edge (or smaller/dismissible) so they do not obscure active combat and combat feedback in the center of the viewport.
- **Scenarios:** `fight_pike_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_knight: view 01_setup.png and sheet_fight.png from t=+0.0s to t=+4.0s..

#### R2-F85: Center-screen Castle Age banner obscures combat for >6s
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_knight_sheet_fight.jpg`, `docs/qa_shots_r2/webkit_fight_jn_vs_swords_sheet_fight.jpg`
- **What happened:** The large dark 'Castle Age' notification box sits dead-center of the 844x390 screen with no dismiss button from 01_setup.png through all 13 frames of sheet_fight.png (t=+0.0s to t=+6.0s), blocking units, banners, and damage numbers during the fight.
- **Expected:** Age-up notifications on landscape mobile screens should be compact, positioned away from the center battlefield (e.g., top toast), dismissible, or fade out quickly.
- **Scenarios:** `fight_berserker_vs_knight` (webkit), `fight_jn_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_knight: advance to Castle Age at setup and immediately engage (01_setup.png and sheet_fight.png)..

#### R2-F86: Centered 'Castle Age' banner blocks the opening 3 seconds of combat
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_archer_vs_knight_sheet_fight.jpg`
- **What happened:** On the 844x390 landscape viewport, the large dark 'Castle Age' modal covers the center of the battlefield from t=+0.0s to t=+3.0s, directly obscuring the knights' charge and initial melee clash with the archers.
- **Expected:** Age-up notifications should use a compact non-obstructive banner (e.g. near the top edge) or quick dismiss so active combat in the center of the screen remains visible.
- **Scenarios:** `fight_archer_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_archer_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_archer_vs_knight — trigger the age-up/start of fight and observe 01_setup.png and sheet_fight.png frames t=+0.0s through t=+3.0s..

#### R2-F87: Condottieri front/side sprites and corpses lack visible blue team colour
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_condottiero_vs_maa_shots_02_t12.jpg`
- **What happened:** Front- and side-facing Condottieri (top-left in 01_setup.png and 02_t12.png-05_end.png) and their three corpses appear almost entirely monochrome steel-grey/charcoal with minimal discernible blue team colour, inconsistent with their blue Scottish banner pennant, the bright cyan-blue lower garment visible on the north-facing team-0 unit in 01_setup.png, and the bright red enemy Men-at-Arms.
- **Expected:** Condottieri should display clear, consistent team-coloured accents across all facing directions and corpse frames so their team affiliation is readable at a glance without relying solely on squad banners.
- **Scenarios:** `fight_condottiero_vs_maa` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_condottiero_vs_maa --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_condottiero_vs_maa: inspect the team-0 Condottieri in 01_setup.png and the two survivors plus three grey corpses in 02_t12.png..

#### R2-F88: Corpse sprites missing on blood pools and detached upright figure at +12s
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_gendarme_shots_02_t12.jpg`
- **What happened:** At +12s (when all 8 pikemen are already dead and pop is 6/10), two large red blood pools in the upper-left have no corpses or pikes drawn on them, and the fallen pikeman just above them renders as a dark upright figure detached above his horizontal pike; by 03_t20.png all three appear as flat horizontal corpses on those exact spots.
- **Expected:** Fallen pikeman death animations should transition cleanly into horizontal corpse sprites aligned with their blood pools and weapons without disappearing or detaching.
- **Scenarios:** `fight_pike_vs_gendarme` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_gendarme --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_gendarme: inspect the upper-left battlefield immediately after the last pikeman dies at +12s (02_t12.png) vs +20s (03_t20.png)..

#### R2-F89: Crossbow projectiles point backwards as white '>' chevrons
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_archer_shots_03_t20.jpg`
- **What happened:** Bolts shot by the bottom-right team-1 crossbowmen toward the upper-left team-0 berserkers render as bare white '>' chevrons pointing right/east rather than bolts rotated along their up-left trajectory (also visible in 01_setup.png and 04_t25.png).
- **Expected:** Fired arrows/bolts should display a legible projectile oriented along their actual direction of travel (pointing up-left toward the target).
- **Scenarios:** `fight_berserker_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_berserker_vs_archer and watch projectiles fired from the bottom-right blue crossbowmen toward the upper-left berserkers at setup, +20s (03_t20.png), and +25s (04_t25.png)..

#### R2-F90: Dead MHC mounted units lose their horses and show infantry corpses
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mhc_vs_swords_shots_02_t12.jpg`
- **What happened:** The 3 slain blue mhc mounted units on and below the farm leave flat dismounted human infantry corpses in red blood puddles with no horses, whereas a proper dead-horse corpse sprite is visible at the upper-left corner of the farm in 03_t20.png and 04_t25.png.
- **Expected:** Slain mounted mhc units should display a cavalry/dead-horse death animation and corpse rather than vanishing their horses into infantry corpses.
- **Scenarios:** `fight_mhc_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mhc_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mhc_vs_swords after mhc units die (sheet_fight.png t=+5.0s-t=+6.0s, 02_t12.png to 05_end.png).

#### R2-F91: Dead archer corpse missing at +12s then pops in later
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hob_vs_archer_shots_02_t12.jpg`
- **What happened:** At +12s (n1=4, English banner shows 4), a large blood pool appears to the left of the English banner where the 5th archer died, but no corpse sprite is rendered; by +20s (03_t20.png, n1 still 4), the dead red archer corpse suddenly appears on top of that exact blood pool.
- **Expected:** The archer's death animation and corpse sprite should render immediately upon death without disappearing and popping in seconds later.
- **Scenarios:** `fight_hob_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hob_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_hob_vs_archer: observe the area left of the English banner at +12s (02_t12.png) vs +20s (03_t20.png)..

#### R2-F92: Dead pikemen vanish without visible death pose or corpse (inferred)
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_pike_sheet_fight.jpg`
- **What happened:** Between t=+4.5s and t=+5.5s, two of the five red pikemen die (leaving three alive through 05_end.png), yet no fallen pikeman corpses or death poses are visible on the open grass where they stood, whereas all four dead blue knights leave persistent corpses.
- **Expected:** Killed pikemen should animate a death pose and leave a fallen corpse consistent with knight deaths.
- **Scenarios:** `fight_knight_vs_pike` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_pike in sheet_fight.png across frames t=+4.5s, t=+5.0s, and t=+5.5s, and in 02_t12.png..

#### R2-F93: Desktop 'Press Space to look' prompt shown on mobile touch UI
- **Severity:** Minor
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_archer_shots_03_t20.jpg`, `docs/qa_shots_r2/webkit_fight_highlander_vs_mxbow_shots_04_t25.jpg`
- **What happened:** The top-center combat alert toast reads 'Under attack! Press Space to look' on an 844x390 mobile landscape viewport with virtual joystick and touch controls.
- **Expected:** On mobile/touch layouts, the alert should use a touch-appropriate instruction (e.g., tapping the notification or minimap) rather than referencing a keyboard Spacebar.
- **Scenarios:** `fight_highlander_vs_archer` (webkit), `fight_highlander_vs_mxbow` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_highlander_vs_archer: wait until +20s (03_t20.png through 05_end.png) while player units are taking archer fire to trigger the under-attack toast..

#### R2-F94: Disconnected blocky river tiles and harsh terrain seams
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_fra_shots_01_start.jpg`
- **What happened:** Water in Tours is drawn as flat, hard-edged teal-blue diamond tiles with no shoreline blending, leaving an isolated V-shaped water patch directly beneath the 'Tours' label separated from the main river channel by pavement. Grass biomes and the diagonal dirt road also meet along sharp straight seams, with a tree on the road and blurry ground beyond the road at top-right.
- **Expected:** River channels should be continuous with smooth shoreline transitions, and terrain/road edges should blend naturally without blurry outer tiles.
- **Scenarios:** `layout_desktop_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_fra: observe the starting camera view around Tours and the northeast road (01_start.png)..

#### R2-F95: Distance-from-home HUD text contradicts position and flickers
- **Severity:** Minor
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_maa_sheet_fight.jpg`
- **What happened:** The minimap subtitle reads '4 km east of home' in 01_setup.png while the home house is visible on-screen on the left, then flickers between '4 km east of home' and 'At home' across frames t=+0.0s to t=+5.0s, and finally shows 'At home' in 02_t12.png–05_end.png after the camera has moved further east off the house.
- **Expected:** The location distance label should stay consistently 'At home' when right next to the home base and smoothly reflect actual camera/unit distance without flickering.
- **Scenarios:** `fight_halberdier_vs_maa` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_maa --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_maa: compare the 'Near Stirling' subtitle under the minimap across sheet_fight.png (t=+0.0s to t=+6.0s) and between 01_setup.png and 02_t12.png..

#### R2-F96: Enemy archer stays idle for entire fight, stalling battle at 3 vs 1
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_gcb_pavise_vs_archers_shots_05_end.jpg`
- **What happened:** The southernmost enemy archer (bottom-right, near the joystick) stands completely idle in the exact same spot from 01_setup.png through 05_end.png (+26s) without advancing or firing while his 5 nearby teammates die, leaving the fight stalled at 3 crossbowmen vs 1 untouched archer.
- **Expected:** Enemy archers in an engaged squad should move into weapon range and join the fight rather than standing idle while their group is eliminated.
- **Scenarios:** `fight_gcb_pavise_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_gcb_pavise_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_gcb_pavise_vs_archers: track the bottom-right red archer from 01_setup.png through 05_end.png..

#### R2-F97: Enemy archers behind trees render in blue instead of red on setup
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_archer_shots_01_setup.jpg`
- **What happened:** Two Team 1 (English, red) archers occluded behind the bottom-center trees render with bright blue lower bodies/silhouettes (matching Team 0 Scotland's colour) before switching to red/orange in subsequent frames.
- **Expected:** Enemy archers and their tree-occlusion silhouettes should always render in Team 1's colour (red) from the moment they appear.
- **Scenarios:** `fight_highlander_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_highlander_vs_archer: observe the two enemy archers positioned in the bottom-center trees on the initial setup frame (01_setup.png)..

#### R2-F98: Enemy tower team colour unreadable during combat
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_tower_shots_02_t12.jpg`
- **What happened:** The hostile tower's only red team-colour marker is a tiny spire pennant that is hidden behind the top HUD ('IDLE 5') once centered; its walls have no red banner/tint, no red enemy dot is visible on the minimap, and its health bar is the same green colour as the friendly rams.
- **Expected:** Enemy towers should clearly display enemy team colour on the structure body (e.g., banner/trim), minimap, and/or enemy-coded health bar so hostility remains readable even when the roof peak is near the HUD.
- **Scenarios:** `fight_ram_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_tower at +12s (02_t12.png) and +20s (03_t20.png) once the camera centers on the siege..

#### R2-F99: Enemy units spawn behind/clipping into Wandering Peddler buildings
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_eng_age4_shots_03_u_b2.jpg`
- **What happened:** Across all 5 batches, team 1 units spawn directly behind the Wandering Peddler stall and adjacent thatched house. In 03_u_b2.png the blue cannon clips behind the stall roof (rendering a stark bright-blue wedge on the roof) and the blue mangonel and springald are wedged behind the buildings; in 04_u_b3.png 3 of 6 enemy units are hidden behind the roofs, and in 05_u_b4.png the blue Norman knight is almost fully obscured behind the house roof.
- **Expected:** Units should respect building footprints and occlusion clearance when spawning/positioning so siege engines, infantry, and cavalry remain clearly visible on open ground rather than wedged behind roofs as flat blue silhouettes.
- **Scenarios:** `units_eng_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_eng_age4 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_eng_age4 and inspect team 1 spawns near the Wandering Peddler across batches 0-4 (especially 03_u_b2.png, 04_u_b3.png, and 05_u_b4.png)..

#### R2-F100: Fighting knights stack heavily on top of each other
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_knight_sheet_fight.jpg`
- **What happened:** From t=+1.5s to t=+6.0s, all 4 red knights clump directly inside one another's footprints into a single overlapping red pile; in 02_t12.png–05_end.png the two fallen knights also stack on the same spot and living knight HP bars overlap the banner.
- **Expected:** Mounted units should maintain enough separation/collision radius in melee so individual knights, corpses, and health bars remain legible.
- **Scenarios:** `fight_pike_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_knight: observe the knight cluster during melee in sheet_fight.png (t=+1.5s to t=+6.0s) and 02_t12.png..

#### R2-F101: Flat vector boulder projectile clashes with baked art
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mangonel_vs_tower_shots_03_t20.jpg`
- **What happened:** The mangonel projectile is drawn as a small flat grey circle with a harsh black outline and no ground shadow or trail, clashing with the detailed baked isometric unit and building sprites.
- **Expected:** Siege boulders should use a shaded/textured rock sprite with a ground shadow or subtle trajectory effect matching the game's art style.
- **Scenarios:** `fight_mangonel_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mangonel_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mangonel_vs_tower: observe mid-air projectiles in 02_t12.png and 03_t20.png..

#### R2-F102: Floating Charge! text overlaps damage numbers
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_gendarme_sheet_fight.jpg`
- **What happened:** At t=+1.0s and t=+1.5s, the red 'Charge! +19' floating text spawns directly on top of damage numbers (18/38), rendering garbled overlapping text ('Char38! +19').
- **Expected:** Floating combat text and damage numbers should be vertically staggered or spaced so callouts remain readable during simultaneous hits.
- **Scenarios:** `fight_pike_vs_gendarme` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_gendarme --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_gendarme: observe the initial cavalry charge impact at t=+1.0s to t=+1.5s in sheet_fight.png..

#### R2-F103: Floating combat text overlaps into garbled labels
- **Severity:** Minor
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_knight_sheet_fight.jpg`
- **What happened:** At t=+2.0s and t=+2.5s, simultaneous 'Charge!', '28!', '+14', and '17' floating combat popups draw directly on top of one another, reading like 'Char28! +14'.
- **Expected:** Simultaneous combat text and damage numbers should be offset spatially or staggered so each label remains readable.
- **Scenarios:** `fight_halberdier_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_knight: watch the initial knight charge clash at t=+2.0s to t=+2.5s in sheet_fight.png..

#### R2-F104: Floating combat text overlaps into unreadable strings
- **Severity:** Minor
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_knight_sheet_fight.jpg`
- **What happened:** During combat (t=+1.5s to t=+2.5s), the 'Charge! +14' popup and damage numbers (e.g., '28', '14') spawn at the same screen position and collide directly, reading as 'Char28! +14' at t=+1.5s/+2.0s and an unreadable stack at t=+2.5s.
- **Expected:** Floating combat text and damage numbers should stagger vertically or horizontally so each label remains legible.
- **Scenarios:** `fight_highlander_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_highlander_vs_knight: watch the opening knight charge clash at t=+1.5s to t=+2.5s in sheet_fight.png..

#### R2-F105: Gendarmes stack heavily on top of each other during melee
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_gendarme_shots_02_t12.jpg`
- **What happened:** All 4 Gendarmes overlap tightly into a single dense clump during combat (sheet_fight.png t=+1.0s to t=+6.0s) and immediately after (02_t12.png), obscuring individual riders, corpses underneath, and a green HP bar behind the squad banner.
- **Expected:** Large cavalry units should maintain clearer unit separation/collision radius during melee so riders and health bars remain legible.
- **Scenarios:** `fight_pike_vs_gendarme` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_gendarme --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_gendarme: observe the 4 Gendarmes engaging pikemen from t=+1.0s through +12s..

#### R2-F106: Gold '5' count badge overlaps the Economic button corner
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_land_fra_shots_03_vill_panel.jpg`
- **What happened:** Directly under the person icon next to '5 units', a small gold circular '5' badge straddles and overlaps the top-left border of the 'Economic' button.
- **Expected:** Unit count indicators should be cleanly aligned within the panel header without overlapping the action buttons below.
- **Scenarios:** `layout_phone_land_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_land_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_land_fra: select the 5 starting villagers (step 3)..

#### R2-F107: HRE cannon and springald overlap/fuse
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age3_shots_03_u_b2.jpg`
- **What happened:** On the HRE side against the stone wall, the cannon carriage and barrel directly intersect the adjacent wooden springald sprite.
- **Expected:** Adjacent siege units should maintain proper footprint separation without intersecting or fusing.
- **Scenarios:** `units_hre_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age3, batch 2 (spawn siege engines for team 0).

#### R2-F108: HRE hand cannoneer sprites lack visible gold team colour
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hcn_vs_infantry_shots_02_t12.jpg`
- **What happened:** All HRE hand cannoneer sprites render as uniformly dark charcoal/black-grey figures with no visible gold trim or team tint, contrasting with their bright gold-and-black eagle banners and the brightly tinted blue enemy men-at-arms.
- **Expected:** HRE hand cannoneers should display recognizable gold-with-black faction colouring matching their banner so team identity is clear on the sprites themselves.
- **Scenarios:** `fight_hcn_vs_infantry` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hcn_vs_infantry --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_hcn_vs_infantry and inspect the HRE hand cannoneer sprites on the northwest riverbank in 02_t12.png or 05_end.png..

#### R2-F109: HUD IDLE count disagrees with visible idle-ringed villagers and shows ring on enemy villager
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_eng_age2_shots_04_u_b3.jpg`
- **What happened:** Inferred from 01_u_b0.png (6 red rings, IDLE 6) and 02_u_b1.png (5 red rings, IDLE 5) that ground rings mark idle villagers: 03_u_b2.png shows 2 red-ringed villagers on the dirt road while the HUD reads IDLE 1, and 04_u_b3.png shows 3 red-ringed villagers by the Town Center while the HUD reads IDLE 2. Additionally, the enemy Team 1 villager in 01_u_b0.png displays a blue ground ring between the Wandering Peddler buildings.
- **Expected:** The HUD IDLE counter should match the exact number of idle player villagers highlighted on the map, and enemy villagers should not display player-style idle rings.
- **Scenarios:** `units_eng_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_eng_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_eng_age2 and compare the HUD IDLE pill against ringed villagers in 01_u_b0.png, 03_u_b2.png, and 04_u_b3.png..

#### R2-F110: Hard diagonal grass seam and blocky unblended dirt patch
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_pike_shots_01_setup.jpg`
- **What happened:** A razor-sharp straight diagonal seam cuts across the battlefield between saturated green grass (upper-left) and paler yellow-green grass (lower-right), and the brown dirt patch around the thatched cottage has abrupt, unblended 90-degree geometric borders (visible across all screenshots).
- **Expected:** Grass biome/tile boundaries and dirt patches around buildings should blend organically without hard straight-line seams.
- **Scenarios:** `fight_berserker_vs_pike` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_pike: view the terrain around the thatched cottage and battlefield in 01_setup.png (and all subsequent shots)..

#### R2-F111: Hard unblended diagonal terrain seams
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_save_reload_fra_shots_01_after_reload.jpg`
- **What happened:** Sharp straight isometric lines abruptly separate bright green grass, olive-brown grass (top-left), brown dirt (top-right), and lighter yellowish-green grass (cutting directly beneath the five villagers), giving the ground a blocky, tiled look.
- **Expected:** Transitions between terrain textures/biomes should be blended or feathered rather than ending in razor-sharp straight lines.
- **Scenarios:** `save_reload_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only save_reload_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: save_reload_fra: inspect the ground around the Town Center after reloading and re-entering the world..

#### R2-F112: Hard unblended terrain seams between dirt and grass tiles
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_mxbow_shots_02_t12.jpg`, `docs/qa_shots_r2/webkit_fight_highlander_vs_archer_shots_01_setup.jpg`, `docs/qa_shots_r2/webkit_fight_hob_vs_archer_shots_01_setup.jpg`, `docs/qa_shots_r2/webkit_fight_monk_heal_shots_03_t17.jpg`
- **What happened:** Brown dirt patches and adjacent light/dark green grass tiles meet along ruler-sharp, unblended isometric rectangular and diagonal boundaries (including a straight seam cutting diagonally across the open battlefield grass in 02_t12.png through 05_end.png and stair-stepped dirt edges in 01_setup.png).
- **Expected:** Terrain biome and dirt-to-grass transitions should use blended edges or transition tiles so harsh grid seams are not visible.
- **Scenarios:** `fight_berserker_vs_mxbow` (webkit), `fight_highlander_vs_archer` (webkit), `fight_hob_vs_archer` (webkit), `fight_monk_heal` (webkit), `layout_desktop_sco` (webkit), `start_ita` (webkit), `start_spa` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_mxbow --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_mxbow: inspect the ground around the dirt road and central grass battlefield in 01_setup.png through 05_end.png..

#### R2-F113: Hard unblended terrain seams between grass chunks and dirt
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mangonel_vs_tower_shots_02_t12.jpg`
- **What happened:** A sharp diagonal straight-line seam cuts across the right-center battlefield, abruptly changing bright green grass to pale yellowish-green grass with zero blending, and the cottage's dirt patch has razor-sharp straight edges.
- **Expected:** Terrain biome/chunk boundaries and dirt-to-grass transitions should blend smoothly without stark straight seams.
- **Scenarios:** `fight_mangonel_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mangonel_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mangonel_vs_tower: inspect the grass seam behind the oak tree and the dirt border around the cottage in any screenshot..

#### R2-F114: Hard unblended terrain tile seams on grass
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age3_shots_05_u_b4.jpg`, `docs/qa_shots_r2/webkit_units_fra_age4_shots_01_u_b0.jpg`
- **What happened:** Sharp, straight diagonal edges abruptly divide bright yellow-green grass, darker green grass, and the top-right dirt area with no edge blending, creating a blocky tiled ground appearance across all five screenshots.
- **Expected:** Terrain biome and grass tone transitions should blend smoothly without harsh straight grid seams.
- **Scenarios:** `units_fra_age3` (webkit), `units_fra_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Scenario units_fra_age3, any batch screenshot (most prominent across the center of 05_u_b4.png)..

#### R2-F115: Harsh solid-red tree-occlusion silhouettes and hit-flash smudge
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_archer_shots_02_t12.jpg`
- **What happened:** Archers positioned behind tree foliage render with a harsh solid bright orange-red occlusion fill that leaves the archer right of the English banner as a flat red cutout for the entire fight, abruptly splits the lower-center archer into a normal head over a solid red torso, and turns a damaged/dying occluded archer in 02_t12.png into an unreadable glowing red-and-white blob.
- **Expected:** Units occluded behind trees should use a clean translucent tint or team-coloured outline without abrupt half-body splits or unreadable hit-flash blobs.
- **Scenarios:** `fight_halberdier_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_archer: observe the English archers standing inside/behind the trees near the bottom-right in 01_setup.png through 05_end.png, especially at +12s (02_t12.png)..

#### R2-F116: Harsh straight-line geometric terrain seams on grass and dirt
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_springald_vs_archer_shots_02_t12.jpg`
- **What happened:** Ruler-straight isometric diagonal seams sharply divide lighter and darker grass patches directly behind the archers in 02_t12.png–05_end.png (and divide grass shades and brown dirt at top-right of 01_setup.png) with no transition blending.
- **Expected:** Terrain transitions between grass shades and dirt should blend smoothly without visible straight-line tile seams.
- **Scenarios:** `fight_springald_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_springald_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_springald_vs_archer: inspect ground grass around the Town Center in 01_setup.png and behind the archers in 02_t12.png..

#### R2-F117: Harsh unblended diagonal grass terrain seam
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_archer_shots_02_t12.jpg`
- **What happened:** A razor-straight diagonal seam cuts across the entire viewport from top-right to bottom-left, abruptly changing grass from dark green (upper-left) to bright yellow-green (lower-right) with no blending and a small bright yellow-green horizontal gap artifact where the dirt patch corner meets the seam.
- **Expected:** Adjacent grass tiles/regions should transition smoothly without a hard straight-line colour seam or pixel stitching artifact.
- **Scenarios:** `fight_berserker_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_berserker_vs_archer and inspect the ground running diagonally between the upper-left berserkers and lower-right archers in any screenshot (e.g. 02_t12.png)..

#### R2-F118: Harsh unblended diagonal terrain tile seams
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_tower_shots_04_t35.jpg`, `docs/qa_shots_r2/webkit_units_eng_age3_shots_01_u_b0.jpg`
- **What happened:** Abrupt straight diagonal seams separate dark emerald-green and lighter yellow-olive isometric grass chunks across the ground with no blending, giving the terrain a blocky grid appearance.
- **Expected:** Adjacent grass terrain chunks should blend smoothly without stark straight tile borders.
- **Scenarios:** `fight_ram_vs_tower` (webkit), `units_eng_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_tower: observe the open grass field in any frame, most clearly visible in 04_t35.png and 05_end.png..

#### R2-F119: Highlander death corpse missing at death then pops in late
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_mxbow_shots_05_end.jpg`
- **What happened:** After the fourth Highlander (low yellow HP in 03_t20.png) dies before 04_t25.png (pop drops 10/10 to 9/10), only bare blood dots appear on the dirt with no corpse; one second later in 05_end.png, with no further deaths (still 9/10 pop and 3 full-HP survivors), a fallen Highlander corpse with poleaxe and blood pool suddenly appears on those exact blood dots. In sheet_fight.png the first Highlander also vanishes between t=+5.5s and t=+6.0s with no visible death pose or corpse (inferred delayed death-sprite load or corpse rendering glitch).
- **Expected:** Unit deaths should play their death animation immediately on death and leave a persistent corpse continuously from death until fade-out without vanishing and reappearing later.
- **Scenarios:** `fight_highlander_vs_mxbow` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_mxbow --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run fight_highlander_vs_mxbow and compare the bloodstain spot on the upper-left dirt between 03_t20.png (+20s), 04_t25.png (+25s), and 05_end.png (+26s), as well as sheet_fight.png frames t=+5.5s and t=+6.0s..

#### R2-F120: Hostile tower has no visible team colour
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mangonel_vs_tower_shots_02_t12.jpg`
- **What happened:** With Team 0 (England) coloured red, the visible left half of the hostile Team 1 stone tower shows only plain grey stone and dark wood with no blue banner, trim, or enemy ring to identify its allegiance (note: the right half is off-screen).
- **Expected:** Hostile buildings should clearly display Team 1's opposing team colour (blue) on banners, trim, or base indicators.
- **Scenarios:** `fight_mangonel_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mangonel_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mangonel_vs_tower: inspect the enemy tower on the right edge in 01_setup.png, 02_t12.png, and 03_t20.png..

#### R2-F121: Imperial Age banner lingers dead-center across the entire 6s fight
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_gendarme_sheet_fight.jpg`
- **What happened:** The large dark 'Imperial Age' notification modal from 01_setup.png remains fixed in the center of the 844x390 screen across all 13 frames (t=+0.0s to t=+6.0s), blocking view of the upper combat area and units behind it until disappearing by +12s.
- **Expected:** Age-up notifications should be compact, positioned away from the center of the playfield, or dismiss more quickly so they do not obscure active combat on small mobile screens.
- **Scenarios:** `fight_pike_vs_gendarme` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_gendarme --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_gendarme: advance to Imperial Age during setup and immediately start the fight (01_setup.png through sheet_fight.png)..

#### R2-F122: Imperial Age modal blocks center battlefield during opening combat
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_archer_shots_01_setup.jpg`
- **What happened:** A large opaque centered 'Imperial Age' banner (with no visible dismiss control) plus the 'Halberdier researched' toast cover the center of the 844x390 screen from t=+0.0s to t=+4.5s while combat is already underway, hiding the initial clash and early deaths.
- **Expected:** Age-up and tech notifications on phone landscape screens should be compact, positioned away from the center combat area, or dismissible so they do not obscure active fighting.
- **Scenarios:** `fight_halberdier_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_archer: view 01_setup.png and sheet_fight.png frames t=+0.0s through t=+4.5s right after Imperial Age and Halberdier research complete..

#### R2-F123: Imperial Age modal blocks combat center for over 6 seconds
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_gcb_pavise_vs_archers_sheet_fight.jpg`
- **What happened:** The large center-screen Imperial Age notification remains fixed over the middle of the battlefield across 01_setup.png and all 13 frames of sheet_fight.png (t=+0.0s to t=+6.0s) without a dismiss button, obscuring multiple crossbowmen, a unit death at t=+3.0s, and the Scottish banner.
- **Expected:** Age-up notifications should be compact, positioned away from the center playfield, dismissible, or fade out quickly so active combat remains visible on an 844x390 screen.
- **Scenarios:** `fight_gcb_pavise_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_gcb_pavise_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_gcb_pavise_vs_archers: trigger Age IV at setup and observe the opening 6 seconds of combat in sheet_fight.png..

#### R2-F124: Imperial Age modal obscures active combat for >4s
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_condottiero_vs_maa_sheet_fight.jpg`, `docs/qa_shots_r2/webkit_fight_halberdier_vs_knight_shots_01_setup.jpg`
- **What happened:** A large opaque dark 'Imperial Age' notification box sits dead-center on the 844x390 screen from t=+0.0s through t=+4.0s with no close button, completely hiding the opening melee and the first unit death at t=+3.0s.
- **Expected:** Age-up notifications should be compact, positioned away from the center of the battlefield (e.g., top banner), or dismissible on tap so active combat remains visible.
- **Scenarios:** `fight_condottiero_vs_maa` (webkit), `fight_halberdier_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_condottiero_vs_maa --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_condottiero_vs_maa: advance to Imperial Age at setup (01_setup.png) and observe frames t=+0.0s through t=+4.0s in sheet_fight.png..

#### R2-F125: Imperial Age popup obscures active combat for entire 6s fight
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_springald_vs_archer_sheet_fight.jpg`
- **What happened:** A large center-screen banner ('Imperial Age / You have reached the Imperial Age / New upgrades and technologies are available') stays up across 01_setup.png and all 13 frames of sheet_fight.png (t=+0.0s to t=+6.0s), blocking the lower springald, firing lane, and top enemy archer during the whole fight.
- **Expected:** Age-up notifications should use a smaller non-blocking toast or dismiss quickly so they do not cover the center of active combat on 844x390 screens.
- **Scenarios:** `fight_springald_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_springald_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_springald_vs_archer: start scenario after reaching Age IV and observe center screen across 01_setup.png and sheet_fight.png..

#### R2-F126: Inconsistent springald wreckage despawn (0.5s vs stuck 20s+)
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_springald_vs_archer_shots_05_end.jpg`
- **What happened:** In sheet_fight.png, the lower-right springald collapses at t=+3.5s and disappears completely by t=+4.0s, whereas the upper-left springald collapses at t=+6.0s into a wooden wreckage pile with planks and fallen crewman that stays unchanged with no fade-out through 05_end.png (+26s) despite dead0: 0.
- **Expected:** Destroyed springald wreckages should fade out and despawn consistently on the same timer.
- **Scenarios:** `fight_springald_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_springald_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_springald_vs_archer: compare lower springald death at t=+3.5s–t=+4.0s in sheet_fight.png with upper springald wreckage persisting at top-left in 02_t12.png through 05_end.png..

#### R2-F127: Knight barding renders as bright orange-red artifact over trees
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_knight_shots_02_t12.jpg`
- **What happened:** When an English Knight stands behind tree foliage (bottom-center Knight in 02_t12.png through 05_end.png, and bottom-right Knight in 01_setup.png), the horse's barding renders as a jagged, flat, bright orange-red patch drawn on top of the green tree canopy instead of being occluded or shaded like the other dark-crimson Knights (inferred occlusion-silhouette or z-order pass bug).
- **Expected:** Units behind trees should either be cleanly occluded by foreground foliage or use a subtle, properly shaped and shaded silhouette without bright unshaded color artifacts over the leaves.
- **Scenarios:** `fight_highlander_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_highlander_vs_knight: inspect the bottom-right Knight in trees at setup (01_setup.png) and the bottom-center Knight in trees after the fight at +12s to +26s (02_t12.png-05_end.png)..

#### R2-F128: Knight clips into Wandering Peddler roof with blue sprite bleed
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_knight_shots_03_t20.jpg`, `docs/qa_shots_r2/webkit_fight_pike_vs_gendarme_shots_03_t20.jpg`
- **What happened:** The lower-middle blue knight stands inside the left footprint of the Wandering Peddler building so its horse's head and forequarters are buried in the wall/roof, and a bright blue triangular piece of its sprite clips onto the lower-left roof corner (also visible in 02_t12.png, 04_t25.png, and 05_end.png).
- **Expected:** Units should be kept outside building collision footprints and should not clip into or render sprite fragments across building roofs.
- **Scenarios:** `fight_berserker_vs_knight` (webkit), `fight_pike_vs_gendarme` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_knight: observe the lower-right knights after the fight ends at +12s to +26s (02_t12.png through 05_end.png) beside the Wandering Peddler house..

#### R2-F129: Knights heavily stack and clip inside each other in melee
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_knight_sheet_fight.jpg`
- **What happened:** From t=+2.0s to t=+6.0s (worst at t=+5.5s and t=+6.0s), 4-5 mounted Knights crowd into nearly the same footprint around the Highlanders, clipping through each other's horses and lances into an indistinct clump.
- **Expected:** Units should maintain collision/separation spacing around melee targets so individual horses and fighters remain distinguishable without standing inside one another.
- **Scenarios:** `fight_highlander_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_highlander_vs_knight: observe the melee cluster at t=+5.5s and t=+6.0s in sheet_fight.png..

#### R2-F130: Large centered Imperial Age banner obscures combat for ~5 seconds
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_maa_sheet_fight.jpg`, `docs/qa_shots_r2/webkit_fight_mlong_vs_swords_sheet_fight.jpg`
- **What happened:** The opaque 'Imperial Age' notification box occupies the dead center of the 844x390 viewport from t=+0.0s through t=+4.5s (only fading at t=+5.0s) with no dismiss button, hiding most of the melee fight while 4 of 6 Halberdiers die behind it.
- **Expected:** Age-up notifications on landscape mobile viewports should be compact, positioned near the top edge, or quickly dismissible so they do not obscure active combat.
- **Scenarios:** `fight_halberdier_vs_maa` (webkit), `fight_mlong_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_maa --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_maa: advance to Imperial Age immediately before combat and watch frames t=+0.0s through t=+5.0s in sheet_fight.png..

#### R2-F131: Location distance label changes from '4 km east of home' to 'At home' without camera movement
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_archer_shots_02_t12.jpg`
- **What happened:** Below the minimap, the 'Near Tours' subtitle reads '4 km east of home' in 01_setup.png and throughout sheet_fight.png (t=+0.0s to +6.0s), then switches to 'At home' in 02_t12.png through 05_end.png even though the camera and minimap viewport diamond remain completely stationary next to the home icon.
- **Expected:** The location distance subtitle should accurately and consistently match the stationary camera position (showing 'At home' from the start).
- **Scenarios:** `fight_knight_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_archer: compare the minimap subtitle under 'Near Tours' between 01_setup.png / sheet_fight.png and 02_t12.png (+12s)..

#### R2-F132: Lower cannon invisible in setup frame despite 8/10 pop
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_cannon_vs_castle_shots_01_setup.jpg`
- **What happened:** Population already reads 8/10 (matching later frames with both cannons), but the lower cannon is not rendered between the house and farm; only a translucent grey circular disk appears on the grass until the cannon appears in sheet_fight.png t=+0.0s.
- **Expected:** Spawned cannons counted in population should render visibly in the initial setup frame rather than appearing blank or as a grey circle.
- **Scenarios:** `fight_cannon_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_cannon_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_cannon_vs_castle: inspect the grass between the thatched house and farm in 01_setup.png versus sheet_fight.png t=+0.0s and 02_t12.png.

#### R2-F133: Mangonels invisible on initial setup frame despite 8/10 pop
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mangonel_vs_tower_shots_01_setup.jpg`
- **What happened:** Although the HUD already shows 8/10 population (matching later screenshots with 5 villagers, 1 mounted unit, and 2 mangonels), neither mangonel sprite nor a team-coloured placeholder is drawn below the Imperial Age banner—only empty grass and a faint grey circle appear before the units become visible in sheet_fight.png t=+0.0s.
- **Expected:** Spawned mangonels should be visible immediately (or show a proper loading silhouette) on the setup frame.
- **Scenarios:** `fight_mangonel_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mangonel_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mangonel_vs_tower: capture setup state immediately after spawning units (01_setup.png) and compare with sheet_fight.png t=+0.0s..

#### R2-F134: Map markers overlap the Scotland label on the world map
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_port_sco_shots_04_map.jpg`
- **What happened:** At the center of the revealed map area, the blue flag pole, blue rings, and settlement icon sit directly over the pinkish-red 'Scotland' text label, obscuring its first letters.
- **Expected:** Map labels should be offset or prioritized so unit/group markers and icons do not obscure settlement or region names.
- **Scenarios:** `layout_phone_port_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_port_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_port_sco: step 4 (open Map).

#### R2-F135: Minimap distance label jumps from '4 km east of home' to 'At home'
- **Severity:** Minor
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_highlander_vs_swords_sheet_fight.jpg`, `docs/qa_shots_r2/webkit_fight_hob_vs_archer_sheet_fight.jpg`
- **What happened:** The minimap subtitle reads '4 km east of home' in 01_setup.png and sheet_fight.png (t=+0.0s to t=+3.0s) even though the home building is already visible on screen inside the minimap camera rectangle, then snaps directly to 'At home' at t=+3.5s with negligible camera movement.
- **Expected:** Distance text beneath the minimap should accurately match proximity to home and transition smoothly rather than jumping straight from 4 km to 'At home'.
- **Scenarios:** `fight_highlander_vs_swords` (webkit), `fight_hob_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_highlander_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_highlander_vs_swords: compare the 'Near Stirling' subtitle beneath the minimap in sheet_fight.png between t=+3.0s and t=+3.5s (and 01_setup.png vs 02_t12.png)..

#### R2-F136: Minimap distance reads '4–5 km east of home' while home is on screen
- **Severity:** Minor
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_knight_shots_01_setup.jpg`
- **What happened:** The subtitle below the minimap reads '4 km east of home' in 01_setup.png (and jumps to '5 km east of home' at t=+1.0s–+3.5s in sheet_fight.png) while the home cottage, palisade, and villagers are visibly on screen; shifting the camera slightly left in 02_t12.png abruptly flips it straight to 'At home'.
- **Expected:** The distance label should read 'At home' while viewing the home settlement and scale smoothly rather than jumping between 'At home' and 4–5 km over a 1–2 tile camera pan.
- **Scenarios:** `fight_pike_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_knight: compare the minimap subtitle in 01_setup.png, sheet_fight.png (t=+1.0s), and 02_t12.png..

#### R2-F137: Minimap distance subtitle flickers while camera is stationary
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_archer_sheet_fight.jpg`, `docs/qa_shots_r2/webkit_fight_highlander_vs_mxbow_sheet_fight.jpg`
- **What happened:** While the minimap camera rectangle stays completely still, the subtitle beneath 'Near Stirling' jumps from '4 km east of home' (t=+0.0s to +2.5s) to 'At home' (t=+3.0s to +5.5s), back to '4 km east of home' (t=+6.0s), and back to 'At home' (02_t12.png to 05_end.png).
- **Expected:** The distance-from-home label should remain consistent when the camera does not move and never instantaneously toggle between 0 km ('At home') and 4 km.
- **Scenarios:** `fight_halberdier_vs_archer` (webkit), `fight_highlander_vs_mxbow` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_archer: compare the text under the minimap across frames t=+2.5s, t=+3.0s, t=+5.5s, and t=+6.0s in sheet_fight.png..

#### R2-F138: Minimap distance subtitle jumps to '4 km east of home' without moving
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_pike_sheet_fight.jpg`, `docs/qa_shots_r2/webkit_fight_berserker_vs_swords_sheet_fight.jpg`, `docs/qa_shots_r2/webkit_fight_jn_vs_swords_sheet_fight.jpg`
- **What happened:** Between t=+1.5s and t=+2.0s in sheet_fight.png, with the camera stationary directly beside the player's cottage, the minimap subtitle jumps from 'At home' to '4 km east of home' (through t=+6.0s), then reverts to 'At home' in 02_t12.png even though the camera is panned further east.
- **Expected:** The location subtitle under the minimap should accurately and consistently reflect proximity to home without jumping to 4 km away right outside the starting house.
- **Scenarios:** `fight_berserker_vs_pike` (webkit), `fight_berserker_vs_swords` (webkit), `fight_jn_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_pike: compare the minimap subtitle at t=+1.5s vs t=+2.0s–+6.0s in sheet_fight.png and in 02_t12.png..

#### R2-F139: Minimap distance text jumps from '4 km east of home' to 'At home' without camera movement
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_condottiero_vs_maa_sheet_fight.jpg`
- **What happened:** From t=+0.0s (01_setup.png) through t=+3.0s, the minimap subtitle reads '4 km east of home' even though the camera diamond sits directly over the yellow home icon and the home building is visible on-screen; at t=+3.5s it abruptly changes to 'At home' without the camera moving.
- **Expected:** The location subtitle should accurately read 'At home' from t=+0.0s whenever the viewport is centered at home and only change when the camera actually moves.
- **Scenarios:** `fight_condottiero_vs_maa` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_condottiero_vs_maa --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_condottiero_vs_maa: compare the minimap subtitle between t=+3.0s and t=+3.5s in sheet_fight.png (or between 01_setup.png and 02_t12.png)..

#### R2-F140: Minimap label switches to 'Open country / 39 km north-west of home' while viewing home base
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mhc_vs_swords_shots_04_t25.jpg`
- **What happened:** Between 03_t20.png and 04_t25.png, with identical camera framing over the home Town Center and the home icon still inside the minimap viewport diamond, the location text changes from 'Near Burgos / At home' to 'Open country / 39 km north-west of home' with a new '>>' button; it stays wrong in 05_end.png while centered on the home castle.
- **Expected:** The minimap location text should continue to read 'Near Burgos / At home' while the camera is centered on the player's home settlement.
- **Scenarios:** `fight_mhc_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mhc_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mhc_vs_swords at +25s and +26s (04_t25.png, 05_end.png).

#### R2-F141: Minimap unit dots disagree with Portugal's red team colour
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_por_shots_02_settled.jpg`
- **What happened:** Inside the minimap's white viewport diamond just below the Town Center icon, the player's unit dots are rendered in blue in both 01_frame1.png and 02_settled.png, disagreeing with Portugal's red unit outfits, red ground rings, and red Town Center flag.
- **Expected:** Player unit dots on the minimap should match Portugal's red civilization colour rather than appearing blue.
- **Scenarios:** `start_por` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_por --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_por: start a roam world as por and inspect the unit dots inside the viewport diamond on the top-right minimap (01_frame1.png and 02_settled.png)..

#### R2-F142: Missing enemy return-fire projectiles and damage numbers
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_cannon_vs_castle_shots_04_t35.jpg`
- **What happened:** Both cannons' health bars steadily drop in lockstep from nearly full green to ~35% yellow across the fight, yet no castle arrows/projectiles, hit flashes, or floating damage numbers appear in any frame of sheet_fight.png or 02_t12.png–05_end.png.
- **Expected:** Incoming enemy castle projectiles, hit reactions/flashes, and readable damage numbers should render as cannons take damage.
- **Scenarios:** `fight_cannon_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_cannon_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_cannon_vs_castle: compare cannon HP bars and surrounding battlefield across sheet_fight.png (t=+4.5s–t=+6.0s) and 02_t12.png–05_end.png.

#### R2-F143: Monks do not walk to or face heal target
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_monk_heal_shots_02_t12.jpg`
- **What happened:** Neither monk changes position or facing direction across 01_setup.png through 04_end.png; in 02_t12.png, when only the rightmost man-at-arms is still wounded and healing, the nearest monk remains rooted and faces left (away from the target).
- **Expected:** Monks should walk within healing range when needed and turn to face the wounded unit they are actively healing.
- **Scenarios:** `fight_monk_heal` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_monk_heal --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_monk_heal: compare monk positions and facing in 01_setup.png, 02_t12.png (+12s while rightmost soldier heals), and 04_end.png (+18s)..

#### R2-F144: Mounted unit fused with idle villager near Town Center
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_eng_age2_shots_01_u_b0.jpg`
- **What happened:** Directly below the Town Center's white awning, a Team 0 mounted unit (hobelar) stands on the exact same footprint as an idle red villager, with both sprites visibly overlapping inside the villager's red ring.
- **Expected:** Units should maintain separation and never spawn fused into another unit's space.
- **Scenarios:** `units_eng_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_eng_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_eng_age2, batch 0 (01_u_b0.png), and inspect the fourth red-ringed villager below the Town Center awning..

#### R2-F145: No cannon/crew firing animation and flat muzzle flash VFX
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_cannon_vs_castle_sheet_fight.jpg`
- **What happened:** At t=+0.5s the lower cannon fires with a flat, untextured cream-yellow oval flash and an oversized grey sphere cannonball, while the carriage shows no recoil and all four crewmen stay completely frozen in the exact same standing pose across t=+0.0s–t=+6.0s and 02_t12.png–05_end.png.
- **Expected:** Cannons should recoil and crewmen should play a firing/reloading animation, paired with properly scaled projectile and blended muzzle-flash VFX.
- **Scenarios:** `fight_cannon_vs_castle` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_cannon_vs_castle --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_cannon_vs_castle: compare frames t=+0.0s, t=+0.5s, t=+1.0s, and t=+4.5s–t=+6.0s in sheet_fight.png.

#### R2-F146: No tower damage visuals or readable damage numbers
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mangonel_vs_tower_shots_03_t20.jpg`
- **What happened:** When reduced to 100 HP in 03_t20.png, the visible tower structure shows no fire, smoke, or cracks, and no floating damage numbers appear during impacts across sheet_fight.png or combat shots.
- **Expected:** Heavily damaged buildings should show fire/smoke/damage states, and siege hits should display readable damage numbers or clear impact effects.
- **Scenarios:** `fight_mangonel_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mangonel_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mangonel_vs_tower: watch tower hits in sheet_fight.png (t=+1.5s to +6.0s) and inspect the low-HP tower in 03_t20.png..

#### R2-F147: No visible ramming animation or building damage effects
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_barracks_sheet_fight.jpg`
- **What happened:** The visible rear ram remains completely static during the fight with no battering-log thrust, recoil, or impact particles, while the front ram is occluded behind the building. Feedback is limited to a flat white building flash (t=+2.5s, t=+5.0s) and a faint, low-contrast tan '40' damage number against the brown facade (t=+5.5s); at 30 HP (03_t20.png) the barracks shows no fire, smoke, or damage state before vanishing into bare grass (04_t35.png).
- **Expected:** Battering rams should play a clear ramming/recoil animation with readable impact effects and high-contrast damage numbers, and heavily damaged buildings should show fire/smoke/structural damage visuals.
- **Scenarios:** `fight_ram_vs_barracks` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_barracks --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_barracks — observe the siege frames from t=+2.5s to +20s (sheet_fight.png, 02_t12.png, 03_t20.png)..

#### R2-F148: Opaque white-and-red artifact over dying knight
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_pike_shots_02_t12.jpg`
- **What happened:** When a blue knight takes a lethal 18-damage hit from pikemen (seen in 02_t12.png and sheet_fight.png at t=+5.0s), an opaque bright-white rounded blob with a red three-lobed top and bright-blue base overlaps the knight's body, clashing with the painterly unit art.
- **Expected:** Hit and death animations/VFX should blend naturally with the baked knight sprite without drawing an opaque mismatched blob over the unit.
- **Scenarios:** `fight_knight_vs_pike` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_pike during the melee clash at +5.0s (sheet_fight.png) and +12s (02_t12.png) when a knight takes an 18-damage killing blow..

#### R2-F149: Opaque white/grey patch flashes on knight during melee attacks
- **Severity:** Minor
- **Area:** Animation
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_archer_sheet_fight.jpg`
- **What happened:** On the forward blue knight's melee strike frames (sheet_fight.png at t=+0.0s, +0.5s, +3.0s, +4.5s, +5.5s, and 01_setup.png), a prominent opaque pale-grey/white curved shape flashes on/under the dark-brown horse, then vanishes on non-attack frames. Inferred to be either a mismatched light-coloured horse frame in the attack animation or an opaque white hit/dust artifact.
- **Expected:** The knight's attack animation should consistently display the same dark-brown horse without an opaque white/grey shape popping in and out on strike frames.
- **Scenarios:** `fight_knight_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_archer: watch the center blue knight attack the red archers across sheet_fight.png (t=+0.0s to t=+6.0s)..

#### R2-F150: Orange-red rectangular occlusion artifact on knights behind trees
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_knight_shots_03_t20.jpg`
- **What happened:** When a red Knight stands behind a tree canopy (leftmost knight in 02_t12.png-05_end.png, rightmost in 02_t12.png, middle in 01_setup.png), a bright orange-red translucent rectangular block with straight edges draws on top of the green tree foliage over the horse's lower half.
- **Expected:** Units behind trees should either be cleanly occluded by the canopy or render a properly sprite-masked silhouette with no rectangular bounding box bleeding over foliage.
- **Scenarios:** `fight_halberdier_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_knight: observe knights positioned behind the lower-right trees in 02_t12.png through 05_end.png..

#### R2-F151: Oversized flat-grey halberd axe-head on Halberdier sprites
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_archer_shots_02_t12.jpg`
- **What happened:** The halberd weapon blade on standing and dead Halberdiers is disproportionately huge—nearly as large as the soldier's head and torso combined—and shaded in a flat, washed-out light grey.
- **Expected:** The halberd blade should be realistically proportioned to the unit sprite and shaded consistently with the rest of the baked unit art.
- **Scenarios:** `fight_halberdier_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_archer: inspect standing Halberdiers along the left edge and dead Halberdiers on the ground in 02_t12.png and 04_t25.png..

#### R2-F152: Population HUD reads 0/10 while a blue-ringed player unit is still fighting
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mhc_vs_swords_shots_03_t20.jpg`
- **What happened:** In 03_t20.png (+20s) and 04_t25.png (+25s), the top bar reports 0/10 population and IDLE 0 even though a blue-ringed player unit in front of the Town Center is still visibly alive and taking melee hits from 3 red swordsmen (inferred premature pop decrement or uncounted unit).
- **Expected:** Population counter should remain at least 1/10 until the final population-counting player unit actually dies.
- **Scenarios:** `fight_mhc_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mhc_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mhc_vs_swords at +20s and +25s (03_t20.png, 04_t25.png).

#### R2-F153: Red varangian clipped into tree with flat bright red torso
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age4_shots_05_u_b4.jpg`
- **What happened:** Under the red England banner (labelled 2), the team-1 varangian stands clipped into/behind the leftmost tree canopy so its lower legs are cut off and its weapon is hidden, while its cloak renders as an overly bright flat orange-red compared to the detailed, axe-wielding blue varangian on the left.
- **Expected:** The team-1 varangian should stand clear of tree foliage with matching baked armour detail, visible battleaxe, and shaded red colouring.
- **Scenarios:** `units_fra_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age4 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_fra_age4 and inspect the team-1 varangian under the red banner in batch 4 (05_u_b4.png)..

#### R2-F154: Scout and civ banner missing on first frame
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_eng_shots_01_frame1.jpg`, `docs/qa_shots_r2/webkit_start_fra_shots_01_frame1.jpg`, `docs/qa_shots_r2/webkit_start_por_shots_01_frame1.jpg`, `docs/qa_shots_r2/webkit_start_sco_shots_01_frame1.jpg`
- **What happened:** On frame 1, population already reads 6/10 with IDLE 5, but only the 5 villagers are visible; both the mounted scout and the English civ banner are completely absent with no loading silhouette, then pop in beside the Town Center in 02_settled.png (inferred: async load without placeholder or delayed spawn).
- **Expected:** The mounted scout (or a loading placeholder silhouette) and English civ banner should be visible on the first rendered frame matching the 6/10 population count.
- **Scenarios:** `start_eng` (webkit), `start_fra` (webkit), `start_por` (webkit), `start_sco` (webkit), `start_spa` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_eng --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_eng: launch roam world as eng and capture frame 1 immediately (01_frame1.png) versus settled state (02_settled.png)..

#### R2-F155: Scout overlaps Town Center right staircase
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_sco_shots_02_settled.jpg`
- **What happened:** The mounted scout stands tucked directly into and overlapping the Town Center's lower-right wooden staircase and railing, visually tangling with the building geometry.
- **Expected:** The starting scout should be positioned on clear ground outside the Town Center's footprint with clean separation similar to the 5 villagers.
- **Scenarios:** `start_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_sco: launch a roam world as Scotland (sco) and inspect the right side of the Town Center once settled (02_settled.png)..

#### R2-F156: Scout spawns partially obscured behind HRE banner pole
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_hre_shots_02_settled.jpg`
- **What happened:** The starting mounted scout stands tightly pressed against the right wooden fence of the Town Center directly behind the HRE civilization banner flagpole, making the dark unit partially occluded and easy to miss.
- **Expected:** The starting scout should spawn on open ground near the Town Center clear of the building footprint and civ banner pole.
- **Scenarios:** `start_hre` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_hre --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_hre: start a roam world as HRE and inspect the right side of the Town Center beneath the gold-and-black eagle banner (visible in both 01_frame1.png and 02_settled.png)..

#### R2-F157: Selection count badge overlaps header icon and Economic button
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_fra_shots_03_vill_panel.jpg`, `docs/qa_shots_r2/webkit_layout_phone_land_sco_shots_03_vill_panel.jpg`
- **What happened:** In the multi-unit selection panel, the small circular brown '5' badge sits tightly between the '5 units' group icon and the 'Economic' button, overlapping both the bottom of the group icon and the top-left border of the Economic button.
- **Expected:** The selection count badge should have clean spacing without overlapping the header icon above or the action button border below.
- **Scenarios:** `layout_desktop_fra` (webkit), `layout_phone_land_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_fra: select the 5 starting villagers (03_vill_panel.png)..

#### R2-F158: Selection panel background too transparent over forest terrain
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_port_sco_shots_02_tc_panel.jpg`
- **What happened:** In both 02_tc_panel.png (Town Center) and 03_vill_panel.png (5 units), the bottom selection panel uses a very low-opacity background, letting bright grass and tree trunks/foliage show strongly through the button labels and orange cost numbers ('50', '800 200'), lowering legibility.
- **Expected:** The selection panel should use a darker, higher-opacity backdrop (matching the top HUD pills) so button labels, borders, and costs remain high-contrast over any terrain.
- **Scenarios:** `layout_phone_port_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_port_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_port_sco: step 2 (select Town Center) and step 3 (select villagers).

#### R2-F159: Several batch 3 and 4 infantry lack clear team colour
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age3_shots_04_u_b3.jpg`
- **What happened:** Multiple infantry units appear nearly all dark grey/black with virtually no visible team colour—specifically the leftmost and rightmost team-1 infantry and two team-0 infantry near the thatched house/blue banner in 04_u_b3.png, as well as the team-0 varangian in 05_u_b4.png (contrasting sharply with the vivid red cloak on the team-1 varangian).
- **Expected:** Every unit sprite on both teams should display consistent, clearly legible blue (team 0) or red (team 1) team colour.
- **Scenarios:** `units_fra_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Scenario units_fra_age3, batch 3 (04_u_b3.png) and batch 4 (05_u_b4.png): inspect the infantry sprites for both teams..

#### R2-F160: Severe melee unit clumping and stacked corpses
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_knight_sheet_fight.jpg`
- **What happened:** During combat (frames t=+1.5s through t=+6.0s), all 5 blue knights stack densely on top of one another into a single overlapping mass with minimal separation; afterward (02_t12.png–05_end.png), 3 of the 4 dead berserkers lie stacked almost directly on top of each other in identical poses.
- **Expected:** Units should maintain collision separation during melee so individual sprites remain legible, and corpses should spread slightly rather than stacking directly on the same coordinates.
- **Scenarios:** `fight_berserker_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_knight: let the 5 berserkers engage the 5 knights and inspect t=+1.5s..+6.0s in sheet_fight.png and the corpses in 02_t12.png..

#### R2-F161: Sharp diagonal grass tonal seam and unblended blocky dirt edges
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_archer_vs_knight_shots_02_t12.jpg`
- **What happened:** The brown dirt area on the left terminates in harsh straight isometric rectangles with no transition into the grass, and a straight diagonal brightness/shade seam extends from the dirt border across the entire grassy map to the top-right edge (visible across all screenshots).
- **Expected:** Dirt-to-grass edges and terrain/region transitions should blend smoothly without abrupt straight-line seams across the ground.
- **Scenarios:** `fight_archer_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_archer_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_archer_vs_knight — view the ground along the dirt border and diagonally across the center grass in any shot (e.g. 02_t12.png, 03_t20.png)..

#### R2-F162: Sharp jagged tile seams between grass and dirt terrain
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_condottiero_vs_maa_shots_01_setup.jpg`, `docs/qa_shots_r2/webkit_fight_gcb_pavise_vs_archers_shots_02_t12.jpg`, `docs/qa_shots_r2/webkit_fight_highlander_vs_knight_shots_01_setup.jpg`, `docs/qa_shots_r2/webkit_fight_highlander_vs_mxbow_shots_01_setup.jpg`
- **What happened:** The transition between the green grass and brown dirt clearing along the left side of the screen renders as a hard, blocky sawtooth diamond tile boundary with no edge blending.
- **Expected:** Terrain type transitions should use blended transition tiles or feathered edges instead of stark isometric grid zigzags.
- **Scenarios:** `fight_condottiero_vs_maa` (webkit), `fight_gcb_pavise_vs_archers` (webkit), `fight_highlander_vs_knight` (webkit), `fight_highlander_vs_mxbow` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_condottiero_vs_maa --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_condottiero_vs_maa: observe the grass-to-dirt border along the left half of 01_setup.png (visible across all screenshots)..

#### R2-F163: Sharp unblended diagonal terrain seam across the ground
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_archer_shots_02_t12.jpg`
- **What happened:** Two straight diagonal lines meeting at an isometric corner near the bottom-right red banner abruptly separate yellowish-green grass from noticeably darker green grass across the center of the battlefield with no blending (present in all 6 images).
- **Expected:** Adjacent terrain tiles or biome regions should transition smoothly without hard straight-edge seams.
- **Scenarios:** `fight_knight_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_archer: inspect the grass ground through the center and bottom-right of the viewport from 01_setup.png through 05_end.png..

#### R2-F164: Sharp unblended diagonal terrain seams
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mxbow_vs_swords_shots_02_t12.jpg`, `docs/qa_shots_r2/webkit_fight_ram_vs_barracks_shots_04_t35.jpg`
- **What happened:** Hard, straight diagonal lines abruptly separate lighter yellow-green and darker emerald-green grass patches right across the middle of the battlefield (also visible around the Town Center and top-right dirt patch in 01_setup.png).
- **Expected:** Terrain tiles and biome patches should blend smoothly along their edges without obvious straight geometric seams.
- **Scenarios:** `fight_mxbow_vs_swords` (webkit), `fight_ram_vs_barracks` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mxbow_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mxbow_vs_swords: observe the ground around the Town Center in 01_setup.png and across the combat area in 02_t12.png through 05_end.png..

#### R2-F165: Siege engines lack visible team-colour markings
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age3_shots_03_u_b2.jpg`
- **What happened:** Both teams' mangonels (tan wood), springalds (dark wood), and battering rams (02_u_b1.png, dark wood) share identical neutral wood colours with no clearly visible blue or red team colour painted on the siege structures themselves.
- **Expected:** Siege engines should display unmistakable team-coloured trim, shields, or banners on the sprite itself so blue and red ownership is immediately readable.
- **Scenarios:** `units_fra_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Scenario units_fra_age3, batch 2 (03_u_b2.png) and batch 1 (02_u_b1.png): compare team-0 and team-1 mangonel, springald, and ram sprites..

#### R2-F166: Solid vertical light-blue bar artifact on tower edge during ram contact
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_ram_vs_tower_shots_02_t12.jpg`
- **What happened:** A crisp solid light-blue vertical bar (~4-5 px wide, matching the ram's height) appears along the left vertical edge of the stone tower where the rams press against it in 02_t12.png and 03_t20.png, then vanishes when the tower falls in 04_t35.png (inferred: broken occlusion silhouette or clipped sprite edge).
- **Expected:** No stray solid-blue rectangle should appear along the tower wall when rams attack or stand behind it.
- **Scenarios:** `fight_ram_vs_tower` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_ram_vs_tower --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_ram_vs_tower at +12s (02_t12.png) and +20s (03_t20.png) while the rams attack the left side of the tower..

#### R2-F167: Spawned cavalry units tightly overlap each other
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_eng_age4_shots_01_u_b0.jpg`
- **What happened:** Two red cavalry units under banner 3 next to the Town Center awnings in 01_u_b0.png are stacked nearly on top of each other with heavily overlapping sprites (and two blue cavalry units similarly overlap left of the Wandering Peddler in 02_u_b1.png).
- **Expected:** Units should maintain separation radius so no two cavalry sprites overlap or appear fused.
- **Scenarios:** `units_eng_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_eng_age4 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_eng_age4 and inspect batch 0 (01_u_b0.png) upper-right of the Town Center and batch 1 (02_u_b1.png) left of the Wandering Peddler..

#### R2-F168: Starting villagers occluded by House and Scout overlaps TC stairs
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_spa_shots_02_settled.jpg`
- **What happened:** The starting House sits directly south of the Town Center, completely hiding the middle villager behind its roof (only a faint blue occlusion silhouette shows through) and clipping the feet/rings of the two adjacent villagers; the mounted Scout also overlaps the Town Center's right wooden staircase and lacks a visible ground team ring.
- **Expected:** Starting units and buildings should be spaced so every villager and the Scout are clearly visible on open ground without overlapping building footprints.
- **Scenarios:** `start_spa` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_spa --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_spa: start a roam world as Spain and inspect the starting base layout once settled (01_frame1.png, 02_settled.png)..

#### R2-F169: Stone walls and cottage overlap water tiles
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_hre_shots_02_settled.jpg`
- **What happened:** Along the bottom shoreline, the diagonal stone wall terminates directly into a water tile, a separate L-shaped wall piece at bottom-center sits directly on the jagged water edge with a gap to the right wall, and the thatched cottage at bottom-right overlaps a dark blue water tile on its left side.
- **Expected:** Procedural walls and houses should be placed strictly on valid dry land tiles with clearance from water.
- **Scenarios:** `start_hre` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_hre --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_hre: start a roam world as HRE and inspect the walls and thatched house along the bottom-center and bottom-right shoreline (visible in both 01_frame1.png and 02_settled.png)..

#### R2-F170: Target plunder text clips right border and lines end with dangling middot
- **Severity:** Minor
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_sco_shots_04_map.jpg`, `docs/qa_shots_r2/webkit_layout_phone_land_sco_shots_04_map.jpg`, `docs/qa_shots_r2/webkit_layout_phone_port_sco_shots_04_map.jpg`
- **What happened:** In the Targets panel, Glasgow's line 'Plunder: 420 gold, 350 food, 140 wood, 70 stone' runs flush into and touches/clips the right border of the card, and both target summary lines ('32 km · 5 men ·' and '52 km · 6 men ·') have a dangling trailing middot.
- **Expected:** Long plunder strings should wrap cleanly inside the panel padding without touching the border, and trailing middots should be omitted when no third item follows.
- **Scenarios:** `layout_desktop_sco` (webkit), `layout_phone_land_sco` (webkit), `layout_phone_port_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_sco: open the World Map (step 4)..

#### R2-F171: Targets panel shows no camps despite visible red-flagged tent (inferred)
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_fra_shots_04_map.jpg`
- **What happened:** A tent icon with a red flag is clearly visible inside the explored circular region south-southwest of the blue player flag, yet the Targets panel reads 'No camps found yet. Explore to find them.' while the 'Attack' button remains highlighted in gold (inferred: assuming the red-flagged tent is an enemy camp).
- **Expected:** Discovered enemy camps inside the explored area should appear in the Targets list, and the Attack button should appear disabled when no target is available.
- **Scenarios:** `layout_desktop_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_fra: open the World map (04_map.png) and compare the revealed center region with the Targets box at top-right..

#### R2-F172: Team 0 army banner count consistently off by one
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_gcb_pavise_vs_archers_shots_02_t12.jpg`
- **What happened:** The count beneath the Scottish army banner consistently shows one fewer unit than the living Genoese crossbowmen: 4 for 5 living in 02_t12.png, 3 for 4 living in 03_t20.png, and 2 for 3 living in 04_t25.png and 05_end.png.
- **Expected:** The Scottish army banner should show the exact number of living units in the squad (5, 4, and 3 respectively), matching how the English banner counts all 6, 4, and 2 archers.
- **Scenarios:** `fight_gcb_pavise_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_gcb_pavise_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_gcb_pavise_vs_archers: compare the number beneath the Scottish banner against the living Genoese crossbowmen in 02_t12.png through 05_end.png..

#### R2-F173: Team 0 units occluded behind stone wall
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age2_shots_04_u_b3.jpg`
- **What happened:** A Team 0 unit beneath banner '4' stands directly behind the end of the stone wall with only its helmet and weapon tip visible (and in 05_u_b4.png Team 0's Norman knight stands pressed behind the stone wall so the crenellations clip its horse's lower body).
- **Expected:** Units should stand clear of walls rather than spawning clipped directly behind wall geometry.
- **Scenarios:** `units_hre_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age2, batch 3 (04_u_b3.png) and batch 4 (05_u_b4.png) on Team 0 side along the river stone wall.

#### R2-F174: Team 1 units occluded behind Ulm Town houses
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age2_shots_02_u_b1.jpg`
- **What happened:** Team 1 units consistently spawn directly behind or clipped against the three thatched houses at Ulm Town; in 02_u_b1.png one unit's hood barely peeks above the left roof and a sixth unit is inferred completely hidden behind a house (similar house occlusion occurs in 01_u_b0.png, 03_u_b2.png, 04_u_b3.png, and 05_u_b4.png).
- **Expected:** Units should spawn in open walkable tiles clear of building footprints and roof occlusion.
- **Scenarios:** `units_hre_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age2, batches 0-4 (01_u_b0.png through 05_u_b4.png) on Team 1 side near Ulm Town.

#### R2-F175: Team colour missing or unreadable on villager and dark-armored infantry
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age2_shots_04_u_b3.jpg`
- **What happened:** Several infantry sprites lack discernible team tint: in 04_u_b3.png the leftmost and rightmost red soldiers and two grey-armored blue soldiers (right of house and under banner 4) show almost pure dark grey/black armor with virtually no red or blue team colour, and in 01_u_b0.png the red villager left of the two boars shows no visible red tint.
- **Expected:** Every unit should display clearly identifiable team colour (blue for team 0, red for team 1) readable at mobile landscape scale.
- **Scenarios:** `units_fra_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run units_fra_age2 batch 0 (01_u_b0.png, red villager left of boars) and batch 3 (04_u_b3.png, dark-armored infantry on both sides)..

#### R2-F176: Team-1 villager renders as flat bright orange-red blob
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age4_shots_01_u_b0.jpg`
- **What happened:** To the right of the red England banner (labelled 5), the team-1 villager appears as a tiny, flat, overly bright orange-red unshaded shape lacking visible detail, limbs, or tool compared to the shaded blue villagers and darker crimson enemy soldiers.
- **Expected:** The team-1 villager should render with the same baked sprite detail, shading, and balanced red team colour as the blue villagers and other red units.
- **Scenarios:** `units_fra_age4` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age4 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario units_fra_age4 and inspect the team-1 villager next to the red banner in batch 0 (01_u_b0.png)..

#### R2-F177: Transparent command panel causes poor icon and text contrast
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_save_reload_fra_shots_01_after_reload.jpg`
- **What happened:** The bottom selection/command bar lacks a dark translucent scrim, making the white villager/cavalry icons and '6 units' label hard to read over the bright stone wall and rendering the inactive stance/formation buttons on the right (sword, stand-ground, scatter dots) very faint against the grass.
- **Expected:** The bottom command panel should have a semi-opaque dark backdrop so unit icons, counts, and inactive action buttons remain clearly legible over any terrain or building.
- **Scenarios:** `save_reload_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only save_reload_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: save_reload_fra: after reloading and re-entering the world with units selected over varied terrain/walls..

#### R2-F178: Tree-occluded pikeman turns into unmasked flat red silhouette
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_pike_shots_03_t20.jpg`
- **What happened:** When the rightmost red pikeman stands near the bottom-right tree (01_setup.png and 03_t20.png through 05_end.png; normal on open grass in 02_t12.png), his entire body—including head and shoulders extending over open grass above the tree canopy—becomes a flat opaque bright-red silhouette while his pike remains normally textured.
- **Expected:** Tree-occlusion highlighting should either mask only the occluded pixels with a subtle translucent tint/outline or render the whole unit consistently without turning unoccluded parts into a flat bright-red cutout.
- **Scenarios:** `fight_knight_vs_pike` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_pike at setup (01_setup.png) and +20s to +26s (03_t20.png through 05_end.png), inspecting the rightmost pikeman next to the bottom-right tree and joystick..

#### R2-F179: Two dead pikemen appear upright/standing in blood pools
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_gendarme_shots_03_t20.jpg`
- **What happened:** Two of the 8 pikeman corpses in the upper-center-left (below the stone 99999 and 6/10 HUD badges) render looking vertically upright and front-facing on top of round blood pools across 03_t20.png, 04_t25.png, and 05_end.png, unlike the 6 clearly supine/horizontal corpses next to them.
- **Expected:** All directional pikeman corpse sprites should clearly read as lying flat on the ground rather than standing upright inside a blood pool.
- **Scenarios:** `fight_pike_vs_gendarme` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_gendarme --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_gendarme: view the pikeman corpses in the upper-left once the Gendarmes move away at +20s to +26s..

#### R2-F180: Two starting villagers spawn hidden behind House
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_ita_shots_01_frame1.jpg`
- **What happened:** The starting House sits immediately southwest of the Town Center doorway, completely occluding 2 of the 5 starting villagers so only their translucent blue occlusion silhouettes show through the thatch roof.
- **Expected:** All 5 starting villagers should spawn in clear view in front of the Town Center, or the starting House should be offset so it does not cover starting units.
- **Scenarios:** `start_ita` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_ita --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_ita: launch a roam world as Italy and inspect the House southwest of the Town Center on frame 1 and settled..

#### R2-F181: Unblended grass-shade and dirt-to-grass terrain seams
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mlong_vs_swords_shots_02_t12.jpg`, `docs/qa_shots_r2/webkit_start_spa_es_shots_01_es_start.jpg`, `docs/qa_shots_r2/webkit_units_eng_age2_shots_01_u_b0.jpg`, `docs/qa_shots_r2/webkit_units_fra_age2_shots_01_u_b0.jpg`
- **What happened:** A razor-sharp straight diagonal seam divides darker green grass on the upper-left from lighter green grass on the lower-right across the middle of the battlefield, and the dirt patch ends in stark straight tile edges against the grass.
- **Expected:** Terrain tiles and grass shade variations should blend softly across tile boundaries without hard straight seams.
- **Scenarios:** `fight_mlong_vs_swords` (webkit), `start_spa_es` (webkit), `units_eng_age2` (webkit), `units_fra_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mlong_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mlong_vs_swords: inspect the grass and dirt boundary in the center and left of 02_t12.png (also visible across 01_setup.png through 05_end.png)..

#### R2-F182: Unblended straight diagonal terrain seams around starting grass plot
- **Severity:** Minor
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_land_fra_shots_01_start.jpg`, `docs/qa_shots_r2/webkit_start_fra_shots_02_settled.jpg`, `docs/qa_shots_r2/webkit_start_fra_es_shots_01_es_start.jpg`
- **What happened:** The bright green grass patch around the starting Town Center terminates in hard, ruler-straight diagonal seams against the adjacent dull olive grass (top-left and bottom-left) and brown dirt (top-right).
- **Expected:** Terrain biome/tile boundaries should blend smoothly rather than showing sharp straight-line edges.
- **Scenarios:** `layout_phone_land_fra` (webkit), `start_fra` (webkit), `start_fra_es` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_land_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_land_fra: start the scenario (step 1)..

#### R2-F183: Unit count badge overlaps Economic button in villager panel
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_sco_shots_03_vill_panel.jpg`
- **What happened:** The circular '5' count badge on the unit icon next to '5 units' extends downward and overlaps the top border of the 'Economic' button directly beneath it, and the bottom row of buttons has almost no bottom padding inside the panel.
- **Expected:** The header icon/badge should have enough vertical clearance above the action buttons so nothing overlaps, with balanced top and bottom panel padding.
- **Scenarios:** `layout_desktop_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_sco: select the 5 starting villagers (step 3)..

#### R2-F184: Unit stands on water tile and corpses clip into water and stone wall
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_dop_vs_archers_shots_03_t20.jpg`
- **What happened:** In 01_setup.png and sheet_fight.png (t=+0.0s), the isolated southeast Doppelsöldner stands directly on a dark blue river tile, and after dying his corpse and blood pool overlap the water (02_t12.png to 05_end.png). The second Doppelsöldner's corpse (03_t20.png to 05_end.png) clips into the base of the stone wall corner.
- **Expected:** Land units should be constrained to walkable ground tiles and corpses should not overlap water tiles or clip into solid stone walls.
- **Scenarios:** `fight_dop_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_dop_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_dop_vs_archers: inspect the southeast Doppelsöldner at setup (01_setup.png) and both corpses from 02_t12.png to 05_end.png..

#### R2-F185: Units clip into stone wall and hide behind Ulm houses
- **Severity:** Minor
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age3_shots_04_u_b3.jpg`
- **What happened:** An HRE batch 3 foot soldier stands clipped into/behind the end of the diagonal stone wall with only its helmet and weapon visible; on the blue side, the banner reads '6' but one unit is half-hidden behind a house roof and the sixth is completely occluded behind Ulm's houses (similar house occlusion occurs in 01_u_b0.png, 02_u_b1.png, and 03_u_b2.png).
- **Expected:** Units should not clip into wall tiles and should avoid spawning/standing completely hidden behind building footprints.
- **Scenarios:** `units_hre_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age3, batch 3 (and batches 0-2 around Ulm houses).

#### R2-F186: Units overlapping and clipping into other units and buildings
- **Severity:** Minor
- **Area:** Gameplay
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age2_shots_02_u_b1.jpg`
- **What happened:** Multiple units spawn fused/overlapping: in 02_u_b1.png the red monk stands inside the front-left wheels/frame of the red ram and the blue ram clips into the Town Center's right awning/fence (obscuring the 12th blue unit); in 01_u_b0.png the blue hob horseman stands directly on top of the 4th blue-ringed villager; in 03_u_b2.png the blue mangonel and springald crew overlap tightly.
- **Expected:** Spawned units should maintain collision spacing so no two units are fused together or clipping into building walls/awnings.
- **Scenarios:** `units_fra_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run units_fra_age2 batches 0, 1, and 2 (01_u_b0.png, 02_u_b1.png, 03_u_b2.png) and inspect unit spacing around the Town Center and siege engines..

#### R2-F187: Villagers appear selected at start without selection panel open
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_port_sco_shots_01_start.jpg`
- **What happened:** All 5 villagers show bright white-rimmed selection rings and green HP bars (identical to their selected state in 03_vill_panel.png, whereas unselected villagers in 02_tc_panel.png show plain blue rings and no HP bars), yet no unit selection panel is displayed and the bottom-left button shows a sword instead of the villager hammer.
- **Expected:** Unit selection visuals on the map should match the HUD state: either villagers start unselected (plain team rings, no HP bars) or the '5 units' selection panel and hammer button are shown.
- **Scenarios:** `layout_phone_port_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_port_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_port_sco: step 1 (start).

#### R2-F188: Visible enemy archers missing from minimap
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hob_vs_archer_shots_02_t12.jpg`
- **What happened:** No red enemy dots appear inside the white camera diamond on the circular minimap even though 4-5 red English archers are actively fighting in clear view.
- **Expected:** Visible enemy units within explored/active sight should be indicated as red dots on the minimap.
- **Scenarios:** `fight_hob_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hob_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_hob_vs_archer: inspect the white camera diamond on the top-right minimap in 01_setup.png through 05_end.png..

#### R2-F189: Visible enemy units do not appear on the minimap
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_fra_age2_shots_03_u_b2.jpg`
- **What happened:** Despite 2 to 6 enemy red units (including siege engines and a charging infantryman in the center of the revealed vision area in 03_u_b2.png) standing inside the viewport diamond, zero red dots appear on the top-right minimap in any of the five screenshots.
- **Expected:** Enemy units visible within the player's line of sight should render as red dots on the minimap.
- **Scenarios:** `units_fra_age2` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_fra_age2 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run units_fra_age2 and compare the visible red units inside the viewport against the top-right minimap across 01_u_b0.png–05_u_b4.png..

#### R2-F190: West-facing jinete sprite lacks blue team colour
- **Severity:** Minor
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_jn_vs_swords_shots_02_t12.jpg`
- **What happened:** The upper-left team-0 jinete (just right of the cottage roof, facing left/west) renders completely in dark grey/brown with a tan-grey rectangular shield/back and no visible blue team colour or javelin, unlike the other four jinetes which clearly display bright blue shields and white javelins (persists in 03_t20.png through 05_end.png).
- **Expected:** Every facing direction of team-0 jn should clearly show the player's blue team colour and consistent equipment art.
- **Scenarios:** `fight_jn_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_jn_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_jn_vs_swords: after combat ends in 02_t12.png, inspect the upper-left mounted jinete facing west near the cottage..

#### R2-F191: World Map icons overlap each other inside the explored area
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_land_fra_shots_04_map.jpg`
- **What happened:** In the center of the World Map, the '[people] 5' group badge overlaps the top of the brown tent icon below it, and the blue player flag partially obscures a gold coin icon directly behind the flag.
- **Expected:** Map markers and count badges should be offset or layered cleanly so nearby icons remain distinct and legible.
- **Scenarios:** `layout_phone_land_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_land_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_land_fra: open the World Map (step 4)..

#### R2-F192: World-space squad banners render above Castle Age HUD popup
- **Severity:** Minor
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mxbow_vs_swords_sheet_fight.jpg`
- **What happened:** At t=+6.0s, the blue fleur-de-lis squad banner's flagpole and pennant draw in front of the bottom gold border and dark panel of the 'Castle Age' popup (and at t=+5.0s the red banner/text cuts across the top border), whereas unit sprites correctly render behind the popup.
- **Expected:** Center HUD notification popups should render on a higher z-layer than all world-space squad banners and combat overlays.
- **Scenarios:** `fight_mxbow_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mxbow_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mxbow_vs_swords: during the fight while the Castle Age popup is active, move or pan so a squad banner touches the popup's top or bottom edge (visible at t=+5.0s and t=+6.0s in sheet_fight.png)..

### Cosmetic Findings

#### R2-F193: Army banner unit-count numbers overlap unit health bars
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_gcb_pavise_vs_archers_shots_03_t20.jpg`
- **What happened:** The white unit-count numbers beneath both squad banners collide directly with unit health bars beneath them (e.g., '3' overlapping a red HP bar and '2' overlapping a green HP bar in 03_t20.png, and '2' overlapping a green HP bar in 04_t25.png and 05_end.png).
- **Expected:** Squad banner labels should be positioned cleanly above unit health bars with no visual overlap.
- **Scenarios:** `fight_gcb_pavise_vs_archers` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_gcb_pavise_vs_archers --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_gcb_pavise_vs_archers: observe the numbers under the Scottish and English banners in 03_t20.png through 05_end.png..

#### R2-F194: Banner squad count overlaps unit HP bar
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_monk_heal_shots_03_t17.jpg`
- **What happened:** The white '4' count label directly beneath the Scottish lion banner overlaps the right end of the top-center man-at-arms' green HP bar.
- **Expected:** The banner and its squad-count badge should be offset vertically or depth-sorted cleanly so they do not overlap unit HP bars.
- **Scenarios:** `fight_monk_heal` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_monk_heal --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_monk_heal: inspect the Scottish banner above the top-center man-at-arms in 01_setup.png, 03_t17.png, or 04_end.png..

#### R2-F195: Blocky unblended diamond river and shore tiles
- **Severity:** Cosmetic
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_units_hre_age3_shots_01_u_b0.jpg`
- **What happened:** Across all five screenshots, the river water and adjacent sand/ford tiles meet along sharp, unblended isometric diamond edges, creating a jagged sawtooth shoreline.
- **Expected:** Water banks and terrain transitions should blend smoothly without harsh blocky diamond seams.
- **Scenarios:** `units_hre_age3` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only units_hre_age3 --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: units_hre_age3, any screenshot showing the river near Ulm (01_u_b0.png through 05_u_b4.png).

#### R2-F196: Blocky unblended dirt-to-grass ground seams
- **Severity:** Cosmetic
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_pike_vs_gendarme_shots_01_setup.jpg`
- **What happened:** The brown dirt road transitions to green grass along abrupt, stair-stepped straight rectangular tile edges with no blending (also visible in sheet_fight.png and 02_t12.png).
- **Expected:** Terrain transitions between dirt roads and grass should have softer/blended edges rather than hard rectangular tile steps.
- **Scenarios:** `fight_pike_vs_gendarme` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_pike_vs_gendarme --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_pike_vs_gendarme: inspect the dirt road edges around the Town Center and battlefield in 01_setup.png and 02_t12.png..

#### R2-F197: Blocky unblended seams between grass and dirt tiles
- **Severity:** Cosmetic
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_knight_shots_02_t12.jpg`
- **What happened:** The transition from green grass to the brown dirt clearing forms harsh jagged isometric diamond edges with visible hard tile seams.
- **Expected:** Grass-to-dirt terrain boundaries should use blended edge transitions or decals rather than stark blocky diamond seams.
- **Scenarios:** `fight_halberdier_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_knight: inspect the diagonal border between grass and dirt in 01_setup.png through 05_end.png..

#### R2-F198: Coarse pixelated terrain inside revealed World Map area
- **Severity:** Cosmetic
- **Area:** Other
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_sco_shots_04_map.jpg`
- **What happened:** The circular revealed map region in the center of the World Map displays very large, blurry square terrain pixels that clash with the crisp vector markers and UI.
- **Expected:** The revealed World Map terrain should render at a higher resolution or smoother filtering appropriate for the default zoom level.
- **Scenarios:** `layout_desktop_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_sco: open the World Map (step 4)..

#### R2-F199: Desktop hotkey badges shown on mobile touch layout
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_port_fra_shots_03_vill_panel.jpg`
- **What happened:** Action buttons in the bottom selection panel display desktop keyboard shortcut badges ('Q', 'W', 'T' in 03_vill_panel.png; 'Q', 'T' in 02_tc_panel.png) even though the phone portrait touch layout with an on-screen virtual joystick is active.
- **Expected:** Keyboard hotkey badges should be hidden on mobile/touch layouts to reduce clutter on small portrait buttons.
- **Scenarios:** `layout_phone_port_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_port_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_port_fra — select the Town Center (02_tc_panel.png) or villagers (03_vill_panel.png) on the 390x844 phone portrait viewport..

#### R2-F200: Four dead knight corpses stack and clip on the same spot
- **Severity:** Cosmetic
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_knight_vs_pike_shots_03_t20.jpg`
- **What happened:** All four fallen blue knights lie piled directly on top of one another on nearly the same spot with identical orientation, clipping bodies and lances together and persisting through +26s.
- **Expected:** Fallen unit corpses should either offset slightly or fade out over time to avoid cluttered overlapping corpse stacks.
- **Scenarios:** `fight_knight_vs_pike` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_knight_vs_pike --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_knight_vs_pike from +20s to +26s (03_t20.png through 05_end.png) in the center of the battlefield..

#### R2-F201: Knight health bar partially occluded by group banner
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_berserker_vs_knight_shots_02_t12.jpg`
- **What happened:** A damaged blue knight's green HP bar is partially covered behind the left edge of the Scottish unit-group banner ('5').
- **Expected:** Unit HP bars and floating group banners should be offset or layered so HP bars remain fully readable.
- **Scenarios:** `fight_berserker_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_berserker_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_berserker_vs_knight: inspect the Scottish banner ('5') right after the fight ends at +12s in 02_t12.png..

#### R2-F202: Minimap distance text flickers between '4 km east of home' and 'At home'
- **Severity:** Cosmetic
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_halberdier_vs_knight_sheet_fight.jpg`
- **What happened:** With the player's cottage on screen and the camera touching the home minimap icon, the subtitle reads '4 km east of home', switches to 'At home' at t=+2.0s-2.5s, reverts to '4 km east of home' at t=+3.0s-6.0s, and switches back to 'At home' by 02_t12.png over a tiny ~half-tile camera pan.
- **Expected:** Distance-from-home text should match actual proximity without jumping from 0 to 4 km over a tiny shift or flickering back and forth.
- **Scenarios:** `fight_halberdier_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_halberdier_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_halberdier_vs_knight: track the subtitle under 'Near Stirling' across sheet_fight.png and between 01_setup.png and 02_t12.png..

#### R2-F203: Mounted scout lacks a red team-colour ground ring
- **Severity:** Cosmetic
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_eng_shots_02_settled.jpg`
- **What happened:** All 5 villagers display a clear red elliptical ground ring beneath their feet, while the mounted scout to the right of the Town Center shows only a dark shadow with no red team ring.
- **Expected:** The mounted scout should display a consistent red team-colour ground ring like the other English units.
- **Scenarios:** `start_eng` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_eng --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_eng: start roam world as eng, wait for the scene to settle (02_settled.png), and compare the ground rings of the villagers and mounted scout..

#### R2-F204: Mounted scout missing blue ground ring (inferred)
- **Severity:** Cosmetic
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_ita_shots_02_settled.jpg`
- **What happened:** The three visible villagers each display a bright blue ring beneath their feet, whereas the mounted scout next to them has only a dark ground shadow and no blue ring (inferred if the ring is a team indicator rather than an idle-villager-only highlight).
- **Expected:** All owned units should consistently display their team ground ring (or idle-only indicators should be visually distinct from team colour).
- **Scenarios:** `start_ita` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_ita --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_ita: launch a roam world as Italy and compare the ground beneath the mounted scout and adjacent villagers once settled..

#### R2-F205: Mounted scout occluded behind east house and banner
- **Severity:** Cosmetic
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_save_reload_fra_shots_01_after_reload.jpg`
- **What happened:** The mounted unit is wedged between the Town Center, the French heraldic banner, and the east house, overlapping the banner pole with its health bar touching the shield and its horse/selection ring mostly hidden behind the house roof.
- **Expected:** Units should be positioned in clear, unobstructed open space around the Town Center rather than tucked behind buildings and banners.
- **Scenarios:** `save_reload_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only save_reload_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: save_reload_fra: after reloading and re-entering the world, observe the mounted unit to the upper-right of the five villagers beneath the French banner..

#### R2-F206: Pixelated fog-of-war circle edge on desktop World Map
- **Severity:** Cosmetic
- **Area:** Fog
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_desktop_fra_shots_04_map.jpg`, `docs/qa_shots_r2/webkit_layout_phone_land_fra_shots_04_map.jpg`
- **What happened:** The circular revealed area in the center of the World Map has a thick, jagged stair-stepped dark fog border and blurry terrain pixels at 1280x720 resolution.
- **Expected:** The fog-of-war reveal edge should be smoothly feathered/anti-aliased rather than visibly blocky.
- **Scenarios:** `layout_desktop_fra` (webkit), `layout_phone_land_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_desktop_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_desktop_fra: open the World map at 1280x720 (04_map.png)..

#### R2-F207: Red unit ground ring remains drawn under a dead corpse
- **Severity:** Cosmetic
- **Area:** Sprites
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_archer_vs_knight_shots_02_t12.jpg`
- **What happened:** In the top-left of 02_t12.png, immediately to the right of the 4 knights under the building corner, a fallen red unit corpse lying flat in a blood pool still displays a bright red ground ring underneath it.
- **Expected:** Unit selection/status ground rings should be removed as soon as a unit dies.
- **Scenarios:** `fight_archer_vs_knight` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_archer_vs_knight --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_archer_vs_knight — inspect the top-left village area near the knights at +12s (02_t12.png)..

#### R2-F208: Second base house missing blue team flag
- **Severity:** Cosmetic
- **Area:** Team colour
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_save_reload_fra_shots_01_after_reload.jpg`
- **What happened:** The Town Center and the east house both display a small blue French team pennant on their roofs, while the identical house directly south of the Town Center (inferred player-owned from its base position and the 6/15 pop cap) has no team flag.
- **Expected:** All player-owned houses should consistently display the player's blue team flag after save and reload.
- **Scenarios:** `save_reload_fra` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only save_reload_fra --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: save_reload_fra: Castle Age, build a house, save, reload, and re-enter the world; compare the roofs of the two houses near the Town Center..

#### R2-F209: Selection count badges overlap Economic button border
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_save_reload_sco_shots_01_after_reload.jpg`
- **What happened:** In the bottom selection panel ('6 units'), the circular '5' and '1' unit-count badges hang below the unit icons and overlap the top border line of the 'Economic' button directly underneath.
- **Expected:** The unit-count badges should sit cleanly inside the header row of the selection panel with clear vertical spacing above the action buttons.
- **Scenarios:** `save_reload_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only save_reload_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: save_reload_sco — after reloading and re-entering the world with the 6 starting units selected, inspect the top-left of the bottom selection bar..

#### R2-F210: Singular 'INACTIVO 5' label for plural idle count
- **Severity:** Cosmetic
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_fra_es_shots_01_es_start.jpg`, `docs/qa_shots_r2/webkit_start_spa_es_shots_01_es_start.jpg`
- **What happened:** The top HUD idle villager counter displays 'INACTIVO 5', using the singular Spanish adjective 'INACTIVO' with a count of 5.
- **Expected:** Use plural agreement when count > 1 (e.g., 'INACTIVOS 5') or a count-neutral Spanish label.
- **Scenarios:** `start_fra_es` (webkit), `start_spa_es` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_fra_es --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_fra_es: Launch a new game as France with pe_lang=es so 5 starting villagers are idle and check the top HUD pill in 01_es_start.png..

#### R2-F211: Squad banners overlap and obscure unit counts during melee
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hcn_vs_infantry_shots_03_t20.jpg`
- **What happened:** During the top-left melee clash, the blue enemy squad banner (3) renders directly over the gold HRE squad banner, hiding part of the HRE banner and its unit count.
- **Expected:** Nearby squad banners should offset or separate cleanly so both teams' emblems and unit counts remain readable during combat.
- **Scenarios:** `fight_hcn_vs_infantry` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hcn_vs_infantry --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: Run scenario fight_hcn_vs_infantry and observe the melee clash on the northwest riverbank at +20s (03_t20.png)..

#### R2-F212: Squad count digit overlaps rider sprite without backing
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_mxbow_vs_swords_shots_02_t12.jpg`
- **What happened:** The white squad count '5' below the blue fleur-de-lis banner renders directly over the center mounted crossbowman's helmet and weapon without a dark badge or sufficient vertical offset, reducing visual clarity.
- **Expected:** The squad count number should have a dark pill/outline backing or sit cleanly inside/above the banner so it does not collide with unit sprites.
- **Scenarios:** `fight_mxbow_vs_swords` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_mxbow_vs_swords --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_mxbow_vs_swords: inspect the blue fleur-de-lis squad banner above the center mounted crossbowman after the fight ends (02_t12.png through 05_end.png)..

#### R2-F213: Top HUD clips squad banner and floating '-6' overlaps banner count
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_fight_hob_vs_archer_shots_04_t25.jpg`
- **What happened:** The top of the Scottish squad banner is cut off behind the top resource pills across all frames, and in 04_t25.png and 05_end.png the floating '-6' damage popup overlaps the banner and partially obscures the squad count '2'.
- **Expected:** World-space squad banners and floating combat text should be layered and offset so they do not clip behind the top HUD bar or obscure each other.
- **Scenarios:** `fight_hob_vs_archer` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only fight_hob_vs_archer --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: fight_hob_vs_archer: inspect the top-left Scottish banner in 01_setup.png, 02_t12.png, 04_t25.png, and 05_end.png..

#### R2-F214: Trailing middle dot on wrapped Target distance/men lines
- **Severity:** Cosmetic
- **Area:** Text
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_layout_phone_land_sco_shots_04_map.jpg`, `docs/qa_shots_r2/webkit_layout_phone_port_sco_shots_04_map.jpg`
- **What happened:** Both target entries in the Targets panel display a dangling trailing separator dot ('32 km · 5 men ·' and '52 km · 6 men ·') at the end of the line.
- **Expected:** No trailing separator dot should appear at the end of a line.
- **Scenarios:** `layout_phone_land_sco` (webkit), `layout_phone_port_sco` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only layout_phone_land_sco --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: layout_phone_land_sco: step 04_map (open Map).

#### R2-F215: Transient selection rings and HP bars on frame 1 with no selection HUD
- **Severity:** Cosmetic
- **Area:** HUD
- **Status:** NEW
- **Found by:** neon
- **Screenshots:** `docs/qa_shots_r2/webkit_start_eng_shots_01_frame1.jpg`
- **What happened:** All 5 villagers display white selection rings and full green health bars on frame 1 even though no unit selection panel is present, and both vanish by 02_settled.png (inferred: unintended initial selection state on frame 1).
- **Expected:** Starting villagers should render consistently in their idle unselected state on frame 1, or show a matching selection HUD if intentionally pre-selected.
- **Scenarios:** `start_eng` (webkit)
- **Repro:** `tools/neon_qa/run_all.sh --only start_eng --browsers webkit` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`); Neon's repro: start_eng: start roam world as eng and compare 01_frame1.png against 02_settled.png..

---

## Skipped Scenarios (not in this build yet; they run automatically once the content lands)

- none

---

## Run Log (73 scenario runs)

| # | Scenario | Browser | Viewport | Status | Time | Checks failed |
|---:|---|---|---|---|---:|---|
| 1 | `fight_archer_vs_knight` | webkit | 844x390 | ok | 15.9s | - |
| 2 | `fight_arquebusier_vs_infantry` | webkit | 844x390 | ok | 14.8s | - |
| 3 | `fight_berserker_vs_archer` | webkit | 844x390 | ok | 12.6s | - |
| 4 | `fight_berserker_vs_knight` | webkit | 844x390 | ok | 12.8s | - |
| 5 | `fight_berserker_vs_mxbow` | webkit | 844x390 | ok | 13.4s | - |
| 6 | `fight_berserker_vs_pike` | webkit | 844x390 | ok | 13.9s | - |
| 7 | `fight_berserker_vs_swords` | webkit | 844x390 | ok | 11.7s | - |
| 8 | `fight_cannon_vs_castle` | webkit | 844x390 | ok | 18.8s | - |
| 9 | `fight_condottiero_vs_maa` | webkit | 844x390 | ok | 15.4s | - |
| 10 | `fight_dop_vs_archers` | webkit | 844x390 | ok | 16.5s | - |
| 11 | `fight_gcb_pavise_vs_archers` | webkit | 844x390 | ok | 13.3s | - |
| 12 | `fight_halberdier_vs_archer` | webkit | 844x390 | ok | 13.9s | - |
| 13 | `fight_halberdier_vs_knight` | webkit | 844x390 | ok | 13.1s | - |
| 14 | `fight_halberdier_vs_maa` | webkit | 844x390 | ok | 14.2s | - |
| 15 | `fight_hcn_vs_infantry` | webkit | 844x390 | ok | 16.1s | - |
| 16 | `fight_highlander_vs_archer` | webkit | 844x390 | ok | 17.0s | - |
| 17 | `fight_highlander_vs_knight` | webkit | 844x390 | ok | 22.6s | - |
| 18 | `fight_highlander_vs_mxbow` | webkit | 844x390 | ok | 23.5s | - |
| 19 | `fight_highlander_vs_pike` | webkit | 844x390 | ok | 19.6s | - |
| 20 | `fight_highlander_vs_swords` | webkit | 844x390 | ok | 18.9s | - |
| 21 | `fight_hob_vs_archer` | webkit | 844x390 | ok | 14.4s | - |
| 22 | `fight_jn_vs_swords` | webkit | 844x390 | ok | 11.9s | - |
| 23 | `fight_knight_vs_archer` | webkit | 844x390 | ok | 16.1s | - |
| 24 | `fight_knight_vs_pike` | webkit | 844x390 | ok | 14.2s | - |
| 25 | `fight_mangonel_vs_tower` | webkit | 844x390 | ok | 15.1s | - |
| 26 | `fight_mhc_vs_swords` | webkit | 844x390 | ok | 13.6s | - |
| 27 | `fight_mlong_vs_swords` | webkit | 844x390 | ok | 14.4s | - |
| 28 | `fight_monk_heal` | webkit | 844x390 | ok | 10.9s | - |
| 29 | `fight_mxbow_vs_swords` | webkit | 844x390 | ok | 13.0s | - |
| 30 | `fight_pike_vs_gendarme` | webkit | 844x390 | ok | 13.1s | - |
| 31 | `fight_pike_vs_knight` | webkit | 844x390 | ok | 14.6s | - |
| 32 | `fight_ram_vs_barracks` | webkit | 844x390 | ok | 18.6s | - |
| 33 | `fight_ram_vs_tower` | webkit | 844x390 | ok | 17.9s | - |
| 34 | `fight_springald_vs_archer` | webkit | 844x390 | ok | 15.4s | - |
| 35 | `fight_treb_vs_castle` | webkit | 844x390 | ok | 24.8s | - |
| 36 | `layout_desktop_fra` | webkit | 1280x720 | ok | 11.9s | - |
| 37 | `layout_desktop_sco` | webkit | 1280x720 | ok | 15.1s | - |
| 38 | `layout_phone_land_fra` | webkit | 844x390 | ok | 10.1s | - |
| 39 | `layout_phone_land_sco` | webkit | 844x390 | ok | 11.1s | - |
| 40 | `layout_phone_port_fra` | webkit | 390x844 | ok | 15.8s | - |
| 41 | `layout_phone_port_sco` | webkit | 390x844 | ok | 9.4s | - |
| 42 | `save_reload_fra` | webkit | 844x390 | ok | 14.0s | - |
| 43 | `save_reload_sco` | webkit | 844x390 | ok | 16.2s | - |
| 44 | `start_eng` | webkit | 844x390 | ok | 9.6s | - |
| 45 | `start_fra` | webkit | 844x390 | ok | 10.3s | - |
| 46 | `start_fra_es` | webkit | 844x390 | ok | 6.7s | - |
| 47 | `start_hre` | webkit | 844x390 | ok | 9.9s | - |
| 48 | `start_ita` | webkit | 844x390 | ok | 11.2s | - |
| 49 | `start_por` | webkit | 844x390 | ok | 9.6s | - |
| 50 | `start_sco` | webkit | 844x390 | ok | 9.8s | - |
| 51 | `start_spa` | webkit | 844x390 | ok | 9.8s | - |
| 52 | `start_spa_es` | webkit | 844x390 | ok | 6.1s | - |
| 53 | `units_eng_age2` | webkit | 844x390 | ok | 15.3s | - |
| 54 | `units_eng_age3` | webkit | 844x390 | ok | 18.6s | - |
| 55 | `units_eng_age4` | webkit | 844x390 | ok | 18.5s | - |
| 56 | `units_fra_age2` | webkit | 844x390 | ok | 14.3s | - |
| 57 | `units_fra_age3` | webkit | 844x390 | ok | 15.0s | - |
| 58 | `units_fra_age4` | webkit | 844x390 | ok | 15.7s | - |
| 59 | `units_hre_age2` | webkit | 844x390 | ok | 20.2s | - |
| 60 | `units_hre_age3` | webkit | 844x390 | ok | 18.3s | - |
| 61 | `units_hre_age4` | webkit | 844x390 | ok | 20.9s | - |
| 62 | `units_ita_age2` | webkit | 844x390 | ok | 14.2s | - |
| 63 | `units_ita_age3` | webkit | 844x390 | ok | 15.0s | - |
| 64 | `units_ita_age4` | webkit | 844x390 | ok | 14.4s | - |
| 65 | `units_por_age2` | webkit | 844x390 | ok | 18.4s | - |
| 66 | `units_por_age3` | webkit | 844x390 | ok | 14.3s | - |
| 67 | `units_por_age4` | webkit | 844x390 | ok | 14.9s | - |
| 68 | `units_sco_age2` | webkit | 844x390 | ok | 16.7s | - |
| 69 | `units_sco_age3` | webkit | 844x390 | ok | 15.3s | - |
| 70 | `units_sco_age4` | webkit | 844x390 | ok | 15.0s | - |
| 71 | `units_spa_age2` | webkit | 844x390 | ok | 13.4s | - |
| 72 | `units_spa_age3` | webkit | 844x390 | ok | 13.1s | - |
| 73 | `units_spa_age4` | webkit | 844x390 | ok | 14.6s | - |
