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

## The 21 that were still to do at 9dd832ad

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

Those blockers were real for a mask guessed from colour. The fix that landed uses the rig's
material geometry, so none of them remains; see below.

## Finished: 365 of 365 visible heads read silver

The fix on top of `9dd832ad` recolours 31 frames: the 18 visible frames from the list above,
plus 13 other frames that `7b52f00e` had only partly covered, including `idle_d2_6` from the
six 9dd832ad repairs. `death_d3_4`, `death_d3_7` and `death_d3_8` have no visible head pixel
and are not opened.

### Why the first recolour missed them

`7b52f00e` had no geometric head mask. It decided per frame which pixels were the head from
colour and brightness thresholds, so 27 frames kept the dark head (their largest channel
change against the pre bake was 38/255 or less) and 13 other frames got only part of the
head. `9dd832ad` then translated a neighbouring frame's silhouette onto the six frames where
that shape lined up, which is why it fixed six of the 27.

### Where the head is now

The head is one rig material, `*_steel_dk`, in three instances (carry, attack and death).
`art/pipeline/bake_sprites.py --id-head _steel_dk --id-only` renders that material white
and every other surface black at the same camera and cell as the shipped frame. A body part
in front renders black and hides the head, and the ground is excluded, so the white pixels
are exactly the visible head. The tree decides the mask per frame; there is no frame list.

### Colour

The shipped 7b52f00e recolour is a per-channel affine map of the pre-recolour bake, fitted
over 81,421 head pixels in 341 frames. With 8-bit input values:

    out_R = 82.114 + 0.63165 * in_R
    out_G = 74.737 + 0.73929 * in_G
    out_B = 58.127 + 0.89350 * in_B

The median residual is 2.9/255 and the 90th percentile 8.5/255. At the pre-bake core
(131,130,135) the map gives (165,171,179), against the gate target (164,170,179). The
finished set's median core is (163,169,178), off by 1/255.

The tuned L4 re-bake (base 0.233,0.255,0.280) hits (165,170,179) on the flat canonical
frames, but its shadowed head is (67,80,100) where the shipped frames read (119,123,130);
only 5 of 72 attack frames land within 8/255 of the target core. It was not used. The map
is applied inside the ID mask and on a 1 px ring only where `R - B <= 18`, which leaves the
warm ash shaft and hand alone.

### Coverage and size

Before: 334 of 365 visible frames read silver. After: 365 of 365. The write changes 2,990
pixels in 31 frames, none outside the head plus ring, and no alpha value changes. The 368
blue Berserker files grow from 1,514,745 to 1,519,300 bytes (+4,555); the largest frame
grows by 240 bytes.

`tests/test_berserker_axe.py` reads the masks and the recorded 9dd832ad cores from
`tests/data/berserker_axe_head_masks.npz` and requires all 365 visible frames to read
silver. It counts the 31 frames that were unfinished at 9dd832ad, fails if fewer than 31
are found, and fails by name if any of them is still dark. Against the 9dd832ad sprites it
reports 31 dark frames; against the finished set it passes 365 of 365.

### The literal rebake gate

That gate cannot be passed. Feeding `7b52f00e^`, the shipped recolour's own source frames,
in as `--new` gives 0 of 368 literal passes: mean MAE 0.629/255, median 0.570, p90 0.963,
max 1.038, and a 157/255 maximum pixel difference. The gate asks for MAE below 0.5 and no
pixel above 8/255 outside its head mask, so no faithful bake can meet it. After this
change, 337 of 368 frames pass literal. The 31 that do not are the 18 intentionally changed
heads the gate still expects to fail, 12 already-correct frames at the same noise floor, and
`idle_d2_6`.
