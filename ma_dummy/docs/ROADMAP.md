# Roadmap

Ideas the user has asked to keep for later, not yet scheduled. Newest first.

## Levels and a difficulty curve (requested 2026-10-09, deferred)

Turn the single skirmish into a progression of levels where the enemy starts gentle and gets
harder as the player levels up.

- **Early levels:** the enemy takes its time. It builds slowly, its first attack comes late,
  attacks are small and far apart, and the player has room to learn the economy.
- **Later levels:** each level tightens the screws: earlier first attack, shorter gaps between
  waves, bigger waves, a faster and stronger enemy economy, more archers in the mix, and towers
  and walls on its side.
- **Progression:** win a level to unlock the next; remember the highest level reached between
  sessions.

Where the knobs live today (`ios/WebGame/index.html`, enemy AI around `aiThink`): the first-attack
and between-wave timer (`ai.next`, currently 150 s between waves), the wave size (`ai.wave`, which
grows by 2 up to 12), the enemy's starting resources (`res[1]`), its villager count (six at start)
and its build and train choices. A level would be a table of these values plus map tweaks
(resource richness, distance between the Town Centers).

Not now: the user wants other work finished first.

## Historical campaigns (idea, 2026-10-16, deferred until adoption justifies it)

Single-player campaigns based on real events, in the spirit of Age of Empires' historical campaigns.
The banner picker (Scotland under the Lion Rampant vs England under the three lions) is the first
step; more civilizations would follow (each side today = a name, a banner and a team colour).

- **First candidate: the Wars of Scottish Independence (1296–1328).** Scenarios such as Stirling
  Bridge (1297), Falkirk (1298) and Bannockburn (1314), told by a narrator between missions, with
  scripted objectives (hold a bridge, survive a cavalry charge, relieve or take Stirling Castle).
- **Ages tie-in:** the current game is the Feudal Age (II); the Castle Age (III) adds the castle,
  pikeman, mounted knight, England's Longbowman upgrade and a Siege Workshop (ram, mangonel,
  springald). There is no Age I. A possible Imperial Age (IV) would add trebuchets, trained at the Castle. Plan and concepts:
  docs/CASTLE_AGE.md. Stirling Bridge and Falkirk stay Feudal; Bannockburn 1314 is Castle Age.
- **Cheap civs first:** units are too small on a phone for unique sprites to matter, so a civ = a name +
  a banner + whichever team colour (blue/red sprite set) is free in that match, plus optionally one small
  AoE-style bonus (one line each). Live: England archers +1 range (+2 as Longbowmen in Castle Age);
  Scotland men-at-arms +10% speed. Unlimited civs for the cost of a flag.
- **Home colours:** each civ has a fixed colour (England red, Holy Roman Empire red, Franks blue, Scotland blue);
  when both sides share one, the second side takes an alternate colour (AoE-style player colours).
- **More than two colours:** today only blue and red sprite sets exist (~37 MB per colour across man-at-arms,
  archer and both villagers). Preferred path: one team-colour MASK sprite set (~15 MB) and runtime tinting via
  canvas compositing (no getImageData, so file:// tainting is fine), cached per frame and colour, giving any
  number of colours. Fallback: offline hue-shifted copies of the blue set (+37 MB per colour; iOS app size
  approaches the 200 MB cellular-download prompt after about two extra colours).
- **What it needs:** scenario scripting (fixed maps, starting armies, triggers and objectives),
  narration per mission (the existing narrator pipeline), cinematic intros (the promo pipeline),
  and possibly unique units per civ.
- **Marketing link:** each scenario doubles as a history Short (the Bannockburn short is the template).

Not now: the user wants to see adoption first.

**Built 2026-10-16 (on the phone for review, not yet shipped):** the first campaign, *The Wars of Scottish
Independence*: Stirling Bridge (1297), Falkirk (1298) and Bannockburn (1314), each playable as Scotland or
England on the same map with the same scripted events (Campaign button on the title screen; progress per
side in `pe_camp_sco` / `pe_camp_eng`). Code: the campaign block in `ios/WebGame/index.html` (`MISS`,
`campSetup`, `campTick`); narration: `art/source/campaign/make_vo_campaign.py` -> `audio/camp_<m><s>_bank.js`;
WebKit checks: `art/source/campaign/test_campaign.py`. Engine additions it needed: impassable water (campaign
maps only), a bridge deck, bog tiles (55% speed), per-unit attack/leash/sight, braced schiltrons (melee damage
x0.4 when standing in a group), named heroes. Next: cavalry and spearmen sprites, more civs, cinematic intros.
