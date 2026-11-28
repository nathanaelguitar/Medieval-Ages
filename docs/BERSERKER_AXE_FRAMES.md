# Berserker axe head: the 27 frames that kept the dark head

`docs/HANDOFF_2026-11-23.md` and `docs/HANDOFF_2026-11-24.md` record that 27 of the 368
baked Berserker frames still show the dark axe head after `7b52f00e` ("Berserker axe
head: bright polished silver"). This note records which frames they are and how that was
proved, so the list survives independent of any worktree.

## How the 27 were identified

`7b52f00e` rewrote all 368 frames. A frame that got the silver head shows a large
per-pixel change against its pre-recolour parent. A frame that was missed shows only
palette requantization noise. Extracting `7b52f00e^` and diffing every frame on the
maximum channel delta separates them with no overlap:

- missed frames: max channel delta 25 to 30
- recoloured frames: max channel delta 89 or more

## The frames (27)

    walk_d6_4  walk_d6_5  walk_d6_6  walk_d6_7  walk_d6_8
    idle_d2_6
    attack_d6_0  attack_d6_9
    attack_d2_6  attack_d2_7
    attack_d3_1  attack_d3_2  attack_d3_4
    death_d3_3  death_d3_4  death_d3_6  death_d3_7  death_d3_8  death_d3_9  death_d3_10  death_d3_11
    death_d4_9  death_d4_10  death_d4_11
    death_d7_0  death_d7_1  death_d7_2

All under `ios/WebGame/sprites/`, named `berserker_blue_<clip>_d<dir>_<i>.png`.

## Status

Pixel repair not yet applied as of this note. The silver reference ramp sampled from
frames that are already correct is in the repair commit that follows.

## Repair progress

Six of the 27 are fixed and committed:

    walk_d6_4  walk_d6_5  walk_d6_6  walk_d6_7  walk_d6_8  idle_d2_6

Method: for each frame, the head mask of the nearest correct frame in the same clip and
direction was translated onto the target by whole-silhouette alignment, then the target
head pixels took the colour of the aligned correct frame at the same offset. That copies
the baked silver exactly, including its highlights, instead of approximating it. Alpha,
palette length and every pixel outside the head stay byte-identical; 1 or 2 brown shaft
pixels per frame that fell inside the mask were left alone.

Head sizes differ by direction, which is why the mask must come from the same clip and
direction: about 380 px facing the camera (d0, d4), about 210 px at d3, about 90 px at
d6 and d2.

## The 21 still to do

    attack_d3_1  attack_d3_2  attack_d3_4  attack_d6_9
    attack_d6_0  attack_d2_6  attack_d2_7
    death_d3_3  death_d3_4  death_d3_6  death_d3_7  death_d3_8  death_d3_9  death_d3_10  death_d3_11
    death_d4_9  death_d4_10  death_d4_11
    death_d7_0  death_d7_1  death_d7_2

What blocks them:

- `attack_d6_0`, `attack_d2_6`, `attack_d2_7`, `death_d7_0`, `death_d7_1`, `death_d7_2`:
  the head is dark or blown-out white, so no colour rule separates it from armour.
- `attack_d3_1`, `attack_d3_2`, `attack_d3_4`, `attack_d6_9`: the axe is mid-swing and
  the blade is near edge-on, so its silhouette changes every frame and a mask cannot be
  translated from a neighbour. The steel rule finds a 94 to 170 px sliver, while correct
  frames in the same direction carry a solid 164 to 321 px wedge.
- `death_d3_*` and `death_d4_9` to `death_d4_11`: the falling pose moves the axe against
  the ground, the head is partly occluded, and the correct-frame masks in these
  directions are themselves scattered single pixels rather than a blade shape.

Fixing these needs either a per-frame hand-authored mask or a re-bake from the source rig.
