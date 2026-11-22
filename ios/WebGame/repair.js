/* Repair (docs/REPAIR.md). Classic script, no dependencies; the pure functions also load in Node (tests/unit/repair.test.cjs).
 * Owner (2026-11-22): "Why can't my villagers repair my treb? It should cost gold but I should be able to do it. Make all buildings and siege
 * engines/ships repairable for what they cost: wood, gold or stone (for castles and towers)."
 *
 * REPAIR is the tunable table AND the pure model. The game (index.html) owns the walking, the hammer fx, the orders and the UI; this file decides
 *   - what is repairable at all (repairable / why): a friendly, finished, damaged BUILDING, or a friendly damaged SIEGE ENGINE (DEFS.siege or DEFS.engine),
 *     or a SHIP (DEFS.ship / kind 'ship': the Ships work lands on this same test, see docs/SHIPS_GAMEPLAY.md), never an enemy / neutral one, never scenery;
 *   - how fast (rate): a building heals maxhp / (bldSecsMult x its build time) per villager-second, an engine maxhp / siegeSecs, a ship maxhp / shipSecs;
 *     several villagers on one target stack with diminishing returns: n villagers heal n^stack times one villager's rate (stack 0.7: 2 = 1.62x, 4 = 2.64x);
 *   - what it costs (fullCost / work): costShare (0.5) of the thing's OWN build cost, in proportion to the HP restored, paid continuously in steps of
 *     stepFrac (1%) of maxhp. Whole resources only are debited (the fraction is carried on the target), so a full repair costs exactly costShare x cost.
 *     The cost resources are the build cost's own: wood / gold for most, STONE for a castle, tower, wall or gate (their build cost has stone in it).
 * Hooks in index.html are all guarded by `window.REPAIR`. Caches on entities start with "_" (save.js leaves them out): _repAcc, _repCarry, _rcT, _rcN. */
(function (root) {
  'use strict';
  var R = {
    costShare: 0.5,        /* a full repair costs this share of the build cost (Trebuchet 200w+150g: 100w+75g) */
    bldSecsMult: 2,        /* one villager repairs a building in this many x its build time (DEFS.t): a House (10 s) 20 s, a Castle (75 s) 150 s */
    siegeSecs: 25,         /* one villager repairs a siege engine from 0 to full in this many seconds */
    shipSecs: 40,          /* a ship (when ships land: docs/SHIPS_GAMEPLAY.md) */
    stack: 0.7,            /* n villagers on one target heal n^stack x one villager (diminishing returns); 1 would be linear */
    stepFrac: 0.01,        /* the cost is debited every this share of maxhp restored (1%) */
    reach: 2.6,            /* squared tiles: a villager works this close to the target (like buildStep) */
    reachEngine: 2.2,      /* squared tiles to a unit target (a machine, a ship) */
    continueTiles: 6,      /* an idle repairer goes on to the next damaged thing within this many tiles */
    callTiles: 10,         /* the Repair button of a selected damaged thing calls the villagers within this many tiles... */
    callMax: 4,            /* ...the nearest this many */
    ai: { on: true, every: 4, below: 0.85, enemyTiles: 10, maxVills: 2, pull: true },   /* skirmish AI: repairs a thing under `below` x maxhp, with no enemy within enemyTiles of it, with up to maxVills villagers (idle ones first; with `pull` the nearest gatherers who carry nothing), every `every` s; never in the roam world */
    toast: 'Not enough {0} to repair'
  };
  /* the game's DEFS is a top-level `const` (not a property of window): index.html hands it over with REPAIR.defs = () => DEFS; Node tests set a global DEFS */
  var defs = function () { return (R.defs && R.defs()) || root.DEFS || {}; };
  var RES = ['w', 'f', 'g', 's'];

  /* 'bld' | 'siege' | 'ship' | null */
  R.classOf = function (t) {
    if (!t || t.dead) return null;
    if (t.kind === 'bld') return 'bld';
    if (t.kind === 'ship') return 'ship';
    if (t.kind === 'unit') { var d = defs()[t.type]; if (d && d.ship) return 'ship'; if (d && (d.siege || d.engine)) return 'siege'; }
    return null;
  };
  /* why a thing cannot be repaired by `team`: '' (it can), 'full', or 'invalid' (enemy / neutral / not a machine / scenery / unfinished / dead) */
  R.why = function (t, team) {
    var c = R.classOf(t);
    if (!c || t.team !== team) return 'invalid';
    if (c === 'bld' && (!t.done || t.scenery || t.use || t.free)) return 'invalid';
    if (c !== 'bld' && t.garrisoned) return 'invalid';
    if (!(t.hp < t.maxhp - 1e-9)) return 'full';
    return '';
  };
  R.repairable = function (t, team) { return R.why(t, team) === ''; };

  /* the build cost of a thing (its own DEFS cost): {w,f,g,s} or null (free) */
  R.buildCost = function (t) {
    var d = t && defs()[t.type], c = d && d.cost, k, any = false, o = {};
    if (!c) return null;
    for (k in c) if (c[k] > 0) { o[k] = c[k]; any = true; }
    return any ? o : null;
  };
  /* the cost of repairing hp points (default: everything missing), as exact (fractional) amounts */
  R.costOf = function (t, hp) {
    var c = R.buildCost(t), o = {}, k;
    if (!c) return o;
    if (hp === undefined) hp = t.maxhp - t.hp;
    for (k in c) o[k] = c[k] * R.costShare * Math.max(0, hp) / t.maxhp;
    return o;
  };
  R.fullCost = function (t) { return R.costOf(t, t.maxhp); };
  /* whole-number price of what is missing, for the button ("40w 30g") and the tooltip */
  R.priceStr = function (t) {
    var c = R.costOf(t), s = [];
    RES.forEach(function (k) { if (c[k] > 1e-9) s.push(Math.ceil(c[k] - 1e-9) + k); });
    return s.join(' ');
  };

  /* seconds one villager needs to repair this from 0 to full */
  R.secs = function (t) {
    var c = R.classOf(t);
    if (c === 'bld') { var d = defs()[t.type]; return R.bldSecsMult * ((d && d.t) || 10); }
    if (c === 'ship') return R.shipSecs;
    return R.siegeSecs;
  };
  /* hit points per second ONE of n villagers adds to this target */
  R.rate = function (t, n) {
    n = Math.max(1, n || 1);
    return t.maxhp / R.secs(t) * Math.pow(n, R.stack - 1);
  };

  /* one tick of one villager's work on t (n = villagers working on it, pool = the team's stockpile {w,f,g,s}). Heals in steps of stepFrac x maxhp,
     paying each step first. Mutates t.hp, pool, v._repAcc and t._repCarry. Returns {status:'ok'|'done'|'poor', res, healed}. */
  R.work = function (t, v, n, dt, pool) {
    var acc = (v._repAcc || 0) + R.rate(t, n) * dt, step = R.stepFrac * t.maxhp, healed = 0, out = { status: 'ok', res: null, healed: 0 };
    var cost = R.buildCost(t), carry = t._repCarry || (t._repCarry = {});
    for (;;) {
      var chunk = Math.min(step, t.maxhp - t.hp);
      if (chunk <= 1e-9) { out.status = 'done'; acc = 0; break; }
      if (acc < chunk - 1e-9) break;
      var need = {}, pay = {}, k, poor = null;
      if (cost) for (k in cost) {
        need[k] = (carry[k] || 0) + cost[k] * R.costShare * chunk / t.maxhp;
        pay[k] = Math.floor(need[k] + 1e-9);
        if (!poor && (pool[k] || 0) < pay[k]) poor = k;
      }
      if (poor) { out.status = 'poor'; out.res = poor; acc = 0; break; }
      if (cost) for (k in cost) { pool[k] -= pay[k]; carry[k] = Math.max(0, need[k] - pay[k]); }
      t.hp = Math.min(t.maxhp, t.hp + chunk); healed += chunk; acc -= chunk;
      if (t.maxhp - t.hp <= 1e-9) { t.hp = t.maxhp; out.status = 'done'; acc = 0; break; }
    }
    v._repAcc = acc; out.healed = healed;
    return out;
  };

  /* the resource the team cannot pay for the NEXT step of repairing t (null: it can start) */
  R.lacks = function (t, pool) {
    var cost = R.buildCost(t), k, chunk, carry;
    if (!cost) return null;
    chunk = Math.min(R.stepFrac * t.maxhp, t.maxhp - t.hp); carry = t._repCarry || {};
    for (k in cost) if ((pool[k] || 0) < Math.floor((carry[k] || 0) + cost[k] * R.costShare * chunk / t.maxhp + 1e-9)) return k;
    return null;
  };

  var edge = function (t, x, y) {   /* squared distance from (x,y) to the target: its footprint for a building, its centre for a unit */
    if (t.kind === 'bld') { var dx = Math.max(t.tx - x, 0, x - (t.tx + t.size)), dy = Math.max(t.ty - y, 0, y - (t.ty + t.size)); return dx * dx + dy * dy; }
    return (t.x - x) * (t.x - x) + (t.y - y) * (t.y - y);
  };
  R.dist2 = edge;
  /* the nearest repairable thing of `team` within `tiles` of (x,y), skipping `skip`; `list` = units + buildings */
  R.nearest = function (x, y, team, tiles, list, skip, ok) {
    var best = null, bd = tiles * tiles, i, t, d;
    for (i = 0; i < list.length; i++) {
      t = list[i]; if (t === skip || !R.repairable(t, team) || (ok && !ok(t))) continue;
      d = edge(t, x, y); if (d <= bd) { bd = d; best = t; }
    }
    return best;
  };
  /* is a foe of `team` within `tiles` of the thing (the AI does not send villagers into a fight) */
  R.contested = function (t, team, tiles, units) {
    var cx = t.kind === 'bld' ? t.cx : t.x, cy = t.kind === 'bld' ? t.cy : t.y, r2 = tiles * tiles, i, u;
    for (i = 0; i < units.length; i++) { u = units[i]; if (u.dead || u.team === team || u.garrisoned || u.animal) continue; if ((u.x - cx) * (u.x - cx) + (u.y - cy) * (u.y - cy) <= r2) return true; }
    return false;
  };

  root.REPAIR = R;
  if (typeof module !== 'undefined' && module.exports) module.exports = R;
})(typeof window !== 'undefined' ? window : this);
