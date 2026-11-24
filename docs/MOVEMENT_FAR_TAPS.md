# Far taps, water and long marches (movement patch, 2026-11-24)

File touched: `ios/WebGame/roam.js`, plus three strings in `ios/WebGame/lang_es.js` and a new
test `tests/test_roam_water.py`. `release/open-empire-mobile/` is hardlinked, so it follows.

## 1. Why a far tap stopped short of the goal

`R.go` clamped the tap to the map and started a walk with no check of the ground: the goal
could be open sea. `hopFor` then aimed each man at a point up to 30 tiles away along 14
fixed rays; when every ray landed on water or rock it gave up, the walkers kept the order
they had, and `steerWalk` only called the walk off after 14 s without the goal getting
closer. A far order therefore marched a while, stalled, and then quietly dropped its goal
with no word to the player. That is the reported "my army doesn't even go there".

## 2. What the patch does

1. **A water goal is not a marching goal.** `orderPoint` reads the ground under the tap
   (the live window tile, or the baked world past the window edge) and, when it is water,
   snaps the order to the nearest walkable landing tile, preferring the shore that faces
   the group. The order always has a real destination.
2. **One comment before the march, and only when it is true.** The comment comes from the
   widest run of water on the straight line, not from the line merely touching water:
   - the tap was water, or the line crosses two or more tiles of water: one short comment
     naming the water and how to get round it;
   - a tap across a single tile of water, which is a ford or a bridge (window.js stamps
     fords and bridges dry, so the line seldom touches them at all): no comment.
   Wording by kind: sea says build a boat or march round the coast, a lake says march round
   the lake (no ship can cross a lake), a river says find a ford or a bridge.
3. **A blocked hop walks the reachable ground toward the goal.** When every ray fails,
   `nearPath` floods the walkable window from the man's own tile and paths him to the tile
   nearest the goal. A ford or a bridge on that ground is found by the flood itself, so the
   group follows the river bank to the crossing instead of stopping a hop short.
4. **The walk ends on the group, not on one straggler.** Arrival is the group's centre
   within 2.5 tiles of the goal. The no-progress rule is now 14 s without the group moving
   3 tiles, so a detour along a bank counts as progress and a shuffle in front of a wall
   does not. "Every man blocked" alone is not a verdict: it uses the same 14 s.

## 3. What did not change

Short orders inside the window behave as before. Nothing about speed, damage, path costs or
the strategic overworld view changed; `overworld.js` already had its own harbour-and-crossing
announcement from `f48a4eeb` and was not touched. No new dependency, no `Math.random` in the
new decision code (the comment and the snap are pure functions of the map), so a replay stays
deterministic.

## 4. Tests

`tests/test_roam_water.py` (new): a sea tap snaps to walkable land, exactly one comment names
the sea and says how to get round it, the group then closes on the shore; a dry march toward
home says nothing about water; a lake 232 tiles off says "march round the lake" and never
"boat".

Green on the Spark with `nice -n 19`, headless WebKit:

| Test | Result |
|---|---|
| `tests/test_roam_water.py` | ALL PASS, twice |
| `tests/test_roam_goal.py` | ALL PASS, twice (the "cannot progress stops by itself" case still passes) |
| `tests/test_roam_encounters.py` | ALL PASSED, four runs |

## 5. Not verified

- Real touch hardware. Input was synthetic taps and direct `PE_ROAM.go` calls in WebKit.
- A long order that crosses water with a harbour on both shores: the army still walks; it
  does not yet build or board a boat from the army view. Ships and docks exist in
  `ships.js`; hiring a crossing from a tap is a separate feature.
- Chromium. Only WebKit was run.
- The group pathing round a lake larger than the window was exercised only through the
  world-cell snap, not through a full march.
