# Point-blank gun accuracy, measured

Task B1 of `docs/UNFINISHED.md`. `ff1d4545` set the point-blank radius to 2 tiles and nothing had
measured it. This is the measurement, taken at `da293b8a` (the `feature/far-tap-and-point-blank`
tip that includes the gilt fix).

## The code under test

`ios/WebGame/gunacc.js`:

```js
function accuracy(p) {
  var far = p.far === undefined ? T.far : p.far, rng = p.rng > 0 ? p.rng : 1, k = clamp((p.dist || 0) / rng, 0, 1);
  var a = p.base * (1 - (1 - far) * k);
  if (p.pb > 0 && (p.dist || 0) <= p.pb) return 1;   /* point blank: a sure hit, ahead of every multiplier and the clamp */
  if (p.tMoving) a *= (p.movingMul === undefined ? T.movingTarget : p.movingMul);
  if (p.cover) a *= T.cover;
  if (p.sMoving) a *= T.shooterMoving;
  a += (p.bonus || 0) + volleyBonus(p.volley || 0);
  return clamp(a, T.min, T.max);
}
```

The radius is `T.pbAt`:

```js
pbAt: 2,
```

The real hand-gun call site passes it every shot:

```js
function gunAcc(u, t, d) {
  var def = DEFS[u.type], base = gunBase(u.type, civOf(u.team), def);
  return accuracy({ base: base, dist: d, rng: urng(u), pb: T.pbAt, tMoving: !!t.moving, cover: sheltered(t), sMoving: !!u.moving, volley: volleyCount(t, u) });
}
```

The Bombard's call site (`cannon()`) passes the same `pb: T.pbAt` with `far: T.artFar`.

## Method

`tests/test_gun_pointblank_measure.py`, headless Chromium against `file://`, one Playwright suite at a
time under `flock /tmp/ma-suite.lock`. Every cell is one lone gunner and one lone stationary
`swords` target with 1e9 hp on flat open ground, fired directly through the real
`GUNACC.fire()` / `spawnCannon()` path, with `time += 1` between shots so the volley window never
overlaps.

- 2000 shots per cell. The RNG is `GUN_RNG.seed(20261128)`, the same hook the existing gun tests
  use. A 2000-shot binomial has a 95% half-width of at most 2.2 percentage points at p=0.5 and
  1.8 at p=0.2; the CI describes seed-to-seed variation (a given seed always reproduces its rate).
- Each cell was run twice: as shipped (`T.pbAt = 2`) and with `T.pbAt` forced to `0`, which is the
  pre-`ff1d4545` model.
- "roll hits" is the accuracy decision (`GUNACC.stats.hits` for a hand gun, `cshots`/`cmiss` for the
  Bombard). "dmg hits" is a shot that removed hp from the target. For the hand guns they match
  exactly because `fire()` sends a roll-miss down `spawnMiss()`, which sets `skip: t`, so a miss
  cannot hit its intended target.
- The model column is the real `GUNACC.accuracy()` output for the same inputs; for hand guns the
  suite also calls `GUNACC.gunAcc(u, t, d)` and asserts it equals `accuracy()`.
- Units: every `DEFS` row with `gun: true` (`mhc`, `hcn`, `arquebusier`, `arc`) plus the Bombard
  (`cannon`, the artillery path through `GUNACC.cannon()`).

Command:

```sh
export PATH=$HOME/node22/bin:$PATH NODE_PATH=/usr/share/nodejs
flock /tmp/ma-suite.lock bash -c "cd ~/wt-gun && ~/venv/bin/python tests/test_gun_pointblank_measure.py --browser chromium --n 2000"
```

## The measured table

`mean dmg` is the mean per shot that removed hp; `max dmg` is the largest single shot.

| unit | civ | tiles | pbAt | shots | roll hits | roll rate | model | dmg hits | dmg rate | mean dmg | max dmg | roll-miss that hit |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Conquistador | spa | 0 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Conquistador | spa | 0 | 0 | 2000 | 1145 | 57.2% | 0.580 | 1145 | 57.2% | 25.50 | 25.50 | 0 |
| Conquistador | spa | 1 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Conquistador | spa | 1 | 0 | 2000 | 1057 | 52.8% | 0.534 | 1057 | 52.8% | 25.50 | 25.50 | 0 |
| Conquistador | spa | 2 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Conquistador | spa | 2 | 0 | 2000 | 965 | 48.2% | 0.487 | 965 | 48.2% | 25.50 | 25.50 | 0 |
| Conquistador | spa | 3 | 2 | 2000 | 878 | 43.9% | 0.441 | 878 | 43.9% | 25.50 | 25.50 | 0 |
| Conquistador | spa | 3 | 0 | 2000 | 878 | 43.9% | 0.441 | 878 | 43.9% | 25.50 | 25.50 | 0 |
| Hand Cannoneer | hre | 0 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Hand Cannoneer | hre | 0 | 0 | 2000 | 1362 | 68.1% | 0.680 | 1362 | 68.1% | 25.50 | 25.50 | 0 |
| Hand Cannoneer | hre | 1 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Hand Cannoneer | hre | 1 | 0 | 2000 | 1244 | 62.2% | 0.626 | 1244 | 62.2% | 25.50 | 25.50 | 0 |
| Hand Cannoneer | hre | 2 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Hand Cannoneer | hre | 2 | 0 | 2000 | 1124 | 56.2% | 0.571 | 1124 | 56.2% | 25.50 | 25.50 | 0 |
| Hand Cannoneer | hre | 3 | 2 | 2000 | 1021 | 51.0% | 0.517 | 1021 | 51.0% | 25.50 | 25.50 | 0 |
| Hand Cannoneer | hre | 3 | 0 | 2000 | 1021 | 51.0% | 0.517 | 1021 | 51.0% | 25.50 | 25.50 | 0 |
| Arquebusier | spa | 0 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Arquebusier | spa | 0 | 0 | 2000 | 1647 | 82.3% | 0.820 | 1647 | 82.3% | 25.50 | 25.50 | 0 |
| Arquebusier | spa | 1 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Arquebusier | spa | 1 | 0 | 2000 | 1510 | 75.5% | 0.754 | 1510 | 75.5% | 25.50 | 25.50 | 0 |
| Arquebusier | spa | 2 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 25.50 | 25.50 | 0 |
| Arquebusier | spa | 2 | 0 | 2000 | 1379 | 69.0% | 0.689 | 1379 | 69.0% | 25.50 | 25.50 | 0 |
| Arquebusier | spa | 3 | 2 | 2000 | 1237 | 61.9% | 0.623 | 1237 | 61.9% | 25.50 | 25.50 | 0 |
| Arquebusier | spa | 3 | 0 | 2000 | 1237 | 61.9% | 0.623 | 1237 | 61.9% | 25.50 | 25.50 | 0 |
| Arcabuzeiro | por | 0 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 24.00 | 24.00 | 0 |
| Arcabuzeiro | por | 0 | 0 | 2000 | 1900 | 95.0% | 0.950 | 1900 | 95.0% | 24.00 | 24.00 | 0 |
| Arcabuzeiro | por | 1 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 24.00 | 24.00 | 0 |
| Arcabuzeiro | por | 1 | 0 | 2000 | 1760 | 88.0% | 0.881 | 1760 | 88.0% | 24.00 | 24.00 | 0 |
| Arcabuzeiro | por | 2 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 24.00 | 24.00 | 0 |
| Arcabuzeiro | por | 2 | 0 | 2000 | 1626 | 81.3% | 0.812 | 1626 | 81.3% | 24.00 | 24.00 | 0 |
| Arcabuzeiro | por | 3 | 2 | 2000 | 1474 | 73.7% | 0.743 | 1474 | 73.7% | 24.00 | 24.00 | 0 |
| Arcabuzeiro | por | 3 | 0 | 2000 | 1474 | 73.7% | 0.743 | 1474 | 73.7% | 24.00 | 24.00 | 0 |
| Bombard | fra | 0 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 68.00 | 68.00 | 0 |
| Bombard | fra | 0 | 0 | 2000 | 1665 | 83.2% | 0.850 | 2000 | 100.0% | 68.00 | 68.00 | 335 |
| Bombard | fra | 1 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 64.14 | 64.14 | 0 |
| Bombard | fra | 1 | 0 | 2000 | 1665 | 83.2% | 0.832 | 2000 | 100.0% | 58.81 | 64.14 | 335 |
| Bombard | fra | 2 | 2 | 2000 | 2000 | 100.0% | 1.000 | 2000 | 100.0% | 60.95 | 60.95 | 0 |
| Bombard | fra | 2 | 0 | 2000 | 1634 | 81.7% | 0.814 | 2000 | 100.0% | 55.18 | 60.95 | 366 |
| Bombard | fra | 3 | 2 | 2000 | 1599 | 80.0% | 0.795 | 2000 | 100.0% | 48.30 | 54.57 | 401 |
| Bombard | fra | 3 | 0 | 2000 | 1599 | 80.0% | 0.795 | 2000 | 100.0% | 48.30 | 54.57 | 401 |

## What the numbers say

- **The owner's property holds.** At 0 tiles every gun rolls a hit every time: 2000/2000 for the
  Conquistador, Hand Cannoneer, Arquebusier, Arcabuzeiro and Bombard. The same is true at 1 and 2
  tiles, the whole radius.
- **The radius is doing the work.** With `pbAt = 0` the 0-tile rates fall back to the civ base:
  Spain's Conquistador 57.2% (model 0.580), the Empire's Hand Cannoneer 68.1% (0.680), Spain's
  Arquebusier 82.3% (0.820), Portugal's Arcabuzeiro 95.0% (0.950), France's Bombard 83.2% (0.850).
  The feature changes the Conquistador's point-blank shot from a 58% roll to a certain hit.
- **Far range is untouched.** At 3 tiles, `pbAt = 2` and `pbAt = 0` produce the identical
  hit/miss sequence and the identical damage sequence for every unit, seed for seed. The measured
  3-tile rates match `accuracy()`: Conquistador 43.9% vs 0.441, Hand Cannoneer 51.0% vs 0.517,
  Arquebusier 61.9% vs 0.623, Arcabuzeiro 73.7% vs 0.743, Bombard 80.0% vs 0.795.
- **Portugal's bonus is intact.** The same `mhc` at 3 tiles scores 1173/2000 (58.7%, model 0.593)
  under Portugal against 878/2000 (43.9%, model 0.441) under Spain: a 14.8-point gap that follows
  the `por` `hc` row (0.78 vs `spa` 0.58). At 0 tiles both are 2000/2000.
- **Damage does not move with the roll for a hand gun.** A roll hit deals 25.50 (mhc, hcn,
  arquebusier) or 24.00 (arc) every time, at every range. `fire()` sends a roll-miss to
  `spawnMiss()`, which carries `skip: t`, so a miss never damages its intended target; the radius
  therefore changes the hit count, not the damage per hit.
- **The Bombard is a special case worth knowing.** Its roll goes from 83.2% to 100% at 0 tiles, but
  a roll-miss still ploughs through/explodes on the same lone target (335 roll-misses connected at
  0 tiles, 401 at 3), so the target's damage rate is 100% either way. The radius changes the
  Bombard's lane, not its damage against a single man standing at the muzzle. Its mean damage per
  damaging shot falls with range (68.00 at 0, 48.30 at 3), and at 1-2 tiles `pbAt = 2` also raises
  the mean (64.14 vs 58.81 at 1, 60.95 vs 55.18 at 2) because roll-misses land off-centre.

## Determinism, including multiplayer

- Same seed + same shot list twice reproduces the Conquistador's 3-tile hit/miss sequence and its
  per-shot damage sequence exactly. A second seed produces a different sequence; the 3-tile rate
  moved 1.3 points across the two seeds (878/2000 vs 903/2000).
- Two fresh pages, each started through the real `PE_MP.init({seed: 20261126})`, ran the same
  64-shot list at 3 tiles inside `PE_MP.sim()`. Both seats produced the same 31/64 hits and the
  same sequence; every shot drew exactly 3 `GUN_RNG` values (hit or miss), and every draw reached
  `PE_MP.X.mp_rng_calls()`, which `MP.hash()` hashes. `GUN_RNG.f` was null and `window.rnd`
  undefined, so `GUN_RNG.next()` fell through to `Math.random`, which `PE_MP.enter()` replaces
  with mp-core's PCG32 (`mp.js:64-65`). The accuracy path does not use `Math.random` directly.
  The existing `tests/test_gun_lockstep_hash.py` also passes on this tree for both the hand gun
  and the Bombard.

## Spain and the Conquistador balance re-check

`docs/FORTIFIED_TOWNS.md:73` asks for the `test_enemy_age` balance sim with Spain. That suite
passes on this tree (59 PASS, 0 FAIL, default 5 seeds), but its balance matrix uses a generic
player army, `{swords, archer, pike, knight}` at Castle and Imperial, and the enemy force is
`PE_ENC.banditForce(3, 'fra')`. **It contains no Conquistador**, so it cannot move the
Conquistador's numbers either way; the only `mhc` in it is the enemy Spain roster in the Imperial
bands check.

A supplemental headless real-battle check (ad hoc, not committed) put Spain's Conquistadors into
the player line and ran the same fight with `pbAt = 2` and `pbAt = 0`, 5 seeds each, 90 s:

| fight | pb=2 wins / player survivors / mhc survivors / enemy survivors | pb=0 | delta |
|---|---|---|---|
| 6 mhc vs 6 swords at 2 t | 0/5 / 0/30 / 0/30 / 21/30 (48/48 gun hits) | 0/5 / 0/30 / 0/30 / 29/30 (21/40) | 8 fewer enemy swords; still a loss |
| 8 mhc vs 8 swords at 3 t | 0/5 / 0/40 / 0/40 / 28/40 (67/72) | 0/5 / 0/40 / 0/40 / 32/40 (31/68) | 4 fewer enemy swords; still a loss |
| 8 mhc + 8 swords vs 8 swords + 2 archers at 2 t | 5/5 / 58/80 / 30/40 / 0/50 (86/96) | 5/5 / 56/80 / 29/40 / 0/50 (58/93) | +2 player, +1 mhc survivors; same 5/5 wins |

So the radius does move the Conquistador's close-range hit count (100% vs 46-62% in these
fights) and shifts survivors toward Spain, but it flipped no win/loss in these 15 fights. The
Conquistador normally fights at range 4; shots at 3+ tiles are outside the radius and unchanged.

## Limits

- One stationary `swords` target, no armour, no cover, no moving target, no moving shooter, no
  volley bonus, no techs, flat open ground. Moving/covered/sheltered cases are separate multipliers
  in `accuracy()` and were not measured here.
- The table is Chromium only. The existing `test_gun_accuracy`, `test_gun_pointblank` and
  `test_gun_lockstep_hash` suites were also run green on WebKit.
- The Bombard's damage includes both its lane hit and its end-of-flight splash; that is why a
  point-blank Bombard hit is 68.00, not 34.00. Its target had 1e9 hp, so no death or overkill
  effects are in the numbers.
- Roll hits are the model's decision. A roll-miss can still hurt a *different* enemy (the lane
  ball is by design), which a lone-target table cannot show; only the Bombard's own intended
  target is hit by its misses, as noted above.

## Reproduction

```sh
git worktree add ~/wt-gun -b gun-pb-measure origin/feature/far-tap-and-point-blank
export PATH=$HOME/node22/bin:$PATH NODE_PATH=/usr/share/nodejs
flock /tmp/ma-suite.lock bash -c "cd ~/wt-gun && ~/venv/bin/python tests/test_gun_pointblank_measure.py --browser chromium --n 2000"
```
