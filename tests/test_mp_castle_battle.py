#!/usr/bin/env python3
"""A Castle Age battle plays through the command bus on two lockstep clients.

    python3 tests/test_mp_castle_battle.py [--host webkit] [--guest chromium] [--seed 7]

The other multiplayer tests stop short of a Castle Age fight: test_mp_apply_direct queues a villager and starts an age
advance, mp_replay only makes Feudal units, and test_mp_lockstep pre-spawns its army. This boots two real pages through
tests/mp/mp_harness.py, funds seat 0, advances it with the `age` command (never by writing AGE), builds a Stable and a
Siege Workshop through `build` commands, queues a knight and a ram with `queue`, then moves and attacks the enemy Town
Center until it falls. Both pages execute the same command list and the same fixed ticks, so the final PE_MP.hash()
equality is the lockstep assertion: a single-client driver could not show it.

Deterministic: the harness seeds Math.random at load, the wasm RNG is seeded through __H.useMP(seed), every step runs
inside PE_MP.sim(), and the budgets are fixed tick counts (no wall-clock waits). The page's own frame loop is detached
from the sim (PE_MP.frame is a no-op on these pages) so only the driver advances time. The product code is not modified;
a blocked step is reported with file:line and marked FAIL, never weakened.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent / "mp"))
import mp_harness as H   # the shared boot: INIT, SCEN (__H), open_page, the same file:// URL

STEP = 0.05

# Identical on both pages. run() applies the command list through PE_MP.apply and then runs fixed ticks inside
# PE_MP.sim(), so every Math.* call in the step is mp-core's deterministic one. Seat 0 is the local seat on both pages:
# MP.apply derives the team from the command's seat, which is all this driver needs.
DRIVER = r"""
window.__T = (function(){
  const STEP = 0.05, api = {win: null, ticks: 0};
  function tcOf(t){ const x = buildings.find(b => !b.dead && b.team === t && b.type === 'tc');
    return x ? {id:x.id, hp:x.hp, maxhp:x.maxhp, cx:+x.cx.toFixed(2), cy:+x.cy.toFixed(2)} : null; }
  function state(){
    return {time:+time.toFixed(2), age:[AGE[0],AGE[1]], pop:[popOf(0),popOf(1)], cap:[popCap[0],popCap[1]], over:!!over,
      win:api.win, ticks:api.ticks, tc:[tcOf(0),tcOf(1)], ageStatus:ageStatus(0),
      blds:buildings.filter(b => !b.dead && b.team === 0).map(b => b.type + ':' + (b.done ? 'done' : (+b.progress).toFixed(2))),
      units:units.filter(u => !u.dead).map(u => ({id:u.id, team:u.team, type:u.type, hp:u.hp, ord:u.order.type,
        x:+u.x.toFixed(2), y:+u.y.toFixed(2)}))};
  }
  function run(cmds, ticks){
    PE_MP.sim(function(){
      for (let i = 0; i < cmds.length; i++) {
        const c = cmds[i], e = PE_MP.encode(c[0], c[1]);
        PE_MP.apply({seat:c[2] | 0, type:e.type, id:0, args:e.args});
      }
      for (let t = 0; t < ticks; t++) { time += STEP; update(STEP); api.ticks++; }
    });
    return state();
  }
  function place(type){
    const d = DEFS[type], tc = buildings.find(b => !b.dead && b.team === 0 && b.type === 'tc');
    if (!tc || !d || !d.size) return null;
    for (let r = 3; r < 30; r++) for (let k = 0; k < 64; k++) {
      const a = k / 64 * Math.PI * 2;
      const tx = Math.round(tc.cx + Math.cos(a) * r - d.size / 2), ty = Math.round(tc.cy + Math.sin(a) * r - d.size / 2);
      if (tx < 1 || ty < 1 || tx > MAP - d.size - 1 || ty > MAP - d.size - 1) continue;
      if (canPlace(tx, ty, d.size, type)) return {tx:tx, ty:ty};
    }
    return null;
  }
  return {
    boot:function(seed){ return __H.useMP(seed).then(function(){
      PE_MP.frame = function () {};     /* the test drives update(); the page's animation loop must not step the sim too */
      PE_MP.on = true; paused = true;
      window.end = function(win){ over = true; api.win = !!win; };   /* no save/unlock/outro: the test owns the end condition */
      return {on:PE_MP.on, mpon:MPON(), paused:paused, inSim:!!PE_MP.inSim, frame:PE_MP.frame.toString(), age:AGE.slice()}; }); },
    fund:function(w,f,g,s){ res[0] = {w:w, f:f, g:g, s:s}; return res[0]; },
    state:state, run:run, place:place,
    hash:function(){ return PE_MP.hash(); },
    done:function(type){ return buildings.filter(b => !b.dead && b.team === 0 && b.type === type && b.done).length; },
    count:function(team,type){ return buildings.filter(b => !b.dead && b.team === team && b.type === type).length; },
    bldId:function(type){ const b = buildings.find(x => !x.dead && x.team === 0 && x.type === type); return b ? b.id : null; },
    tcId:function(team){ const b = buildings.find(x => !x.dead && x.team === team && x.type === 'tc'); return b ? b.id : null; },
    ids:function(team,type){ return units.filter(u => !u.dead && u.team === team && u.type === type).map(u => u.id); },
    queue:function(id){ const b = buildings.find(x => x.id === id); return b ? b.queue.map(q => q.type) : null; }
  };
})();
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="webkit")
    ap.add_argument("--guest", default="chromium")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    fails = []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg, flush=True)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        pages, errs = [], []
        for bn in (a.host, a.guest):
            br = getattr(pw, bn).launch()
            ctx = br.new_context(viewport={"width": 1100, "height": 620})
            p, e = H.open_page(ctx, STEP)
            p.evaluate(DRIVER)
            pages.append(p); errs.append(e)

        def step(cmds, ticks):
            """Apply the same commands on both clients, then run the same fixed ticks on both."""
            return [p.evaluate("([c,n])=>__T.run(c,n)", [cmds, ticks]) for p in pages]

        def hashes(msg):
            h = [p.evaluate("__T.hash()") for p in pages]
            ok = h[0] == h[1]
            check(ok, f"{msg}: both clients hash equal {json.dumps(h)}")
            if not ok:
                st = [p.evaluate("__T.state()") for p in pages]
                print("  diverge at " + msg + ": " + json.dumps([
                    {"age": s["age"], "pop": s["pop"], "time": s["time"], "tc": s["tc"],
                     "units": [[u["type"], u["team"], u["x"], u["y"], u["hp"]] for u in s["units"]]} for s in st]))
            return ok

        def done_on(type_):
            return pages[0].evaluate("(t)=>__T.done(t)", type_)

        def build(type_, vid, budget, label):
            spot = pages[0].evaluate("(t)=>__T.place(t)", type_)
            check(spot is not None, f"{label}: a legal {type_} site exists beside the seat-0 Town Center {spot}")
            if not spot: return
            n0 = pages[0].evaluate("(t)=>__T.count(0,t)", type_)
            step([["build", {"type": type_, "tx": spot["tx"], "ty": spot["ty"], "ids": [vid]}, 0]], 1)
            n1 = pages[0].evaluate("(t)=>__T.count(0,t)", type_)
            check(n0 == 0 and n1 == 1, f"{label}: the build command placed the {type_} site (seat-0 count {n0} -> {n1})")
            ticks = 1
            while ticks < budget and done_on(type_) < 1:
                step([], 50); ticks += 50
            check(done_on(type_) >= 1, f"{label}: the {type_} finishes through the sim after {ticks} ticks")

        for p in pages:
            p.evaluate("__H.setupScenario(0,%d)" % a.seed)
            p.wait_for_function("started===true", timeout=120000)
        boot = [p.evaluate("s=>__T.boot(s)", a.seed) for p in pages]
        check(all(b["on"] and b["mpon"] and b["paused"] and not b["inSim"] and "function () {}" == b["frame"] for b in boot),
              f"both clients enable multiplayer, pause the frame loop and detach it from the sim {json.dumps([{k:b[k] for k in ('on','mpon','paused','inSim')} for b in boot])}")

        fund = [p.evaluate("__T.fund(6000,6000,3000,3000)") for p in pages]
        check(fund[0] == fund[1] == {"w": 6000, "f": 6000, "g": 3000, "s": 3000}, f"seat 0 is funded on both clients {json.dumps(fund[0])}")
        st = [p.evaluate("__T.state()") for p in pages]
        check(all(s["age"] == [2, 2] for s in st), f"both seats start in the Feudal Age, before any age command {json.dumps([s['age'] for s in st])}")
        vills = pages[0].evaluate("__T.ids(0,'vill')")
        check(len(vills) >= 3, f"seat 0 has three villagers to build with {vills}")
        hashes("start")

        # ---- 1. the age prerequisites, built through `build` commands (barracks + mill + wood yard)
        for type_, vid in (("barracks", vills[0]), ("mill", vills[1]), ("woodyard", vills[2])):
            build(type_, vid, 1800, "age prerequisites")
        st = pages[0].evaluate("__T.state()")
        check(st["ageStatus"]["ok"], f"ageStatus is satisfied after the build commands {json.dumps(st['ageStatus'])}")
        check(all(done_on(t) == 1 for t in ("barracks", "mill", "woodyard")),
              f"the finished Barracks, Mill and Wood Yard stand for seat 0 {json.dumps(st['blds'])}")

        # ---- 2. the advance itself, through the `age` command
        tc0 = pages[0].evaluate("__T.tcId(0)")
        check(tc0 is not None, f"seat 0 still has a Town Center to research in {tc0}")
        step([["age", {"bld": tc0}, 0]], 1)
        q = pages[0].evaluate("(b)=>__T.queue(b)", tc0)
        check(q is not None and "age" in q, f"the age command puts the advance in the Town Center queue {json.dumps(q)}")
        ticks = 0
        while ticks < 2600:
            st = step([], 50)[0]; ticks += 50
            if st["age"][0] >= 3: break
        check(st["age"][0] == 3, f"seat 0 reaches the Castle Age through the age command after {ticks} ticks (age {st['age']})")
        check(st["age"][1] == 2, f"the enemy seat is still Feudal, so the advance was seat-local {st['age']}")
        hashes("after the Castle Age")

        # ---- 3. the Castle Age military buildings, built through `build` commands
        build("stable", vills[0], 2200, "Castle Age buildings")
        build("siege", vills[1], 2200, "Castle Age buildings")
        st = pages[0].evaluate("__T.state()")
        check(all(done_on(t) == 1 for t in ("stable", "siege")),
              f"a finished Stable and Siege Workshop stand for seat 0 {json.dumps(st['blds'])}")

        # ---- 4. a knight and a ram, queued through the command bus and waited out
        stable, siege = pages[0].evaluate("__T.bldId('stable')"), pages[0].evaluate("__T.bldId('siege')")
        step([["queue", {"bld": stable, "type": "knight"}, 0], ["queue", {"bld": siege, "type": "ram"}, 0]], 1)
        qk, qr = pages[0].evaluate("(b)=>__T.queue(b)", stable), pages[0].evaluate("(b)=>__T.queue(b)", siege)
        check(qk is not None and "knight" in qk, f"the Stable queue holds the knight {json.dumps(qk)}")
        check(qr is not None and "ram" in qr, f"the Siege Workshop queue holds the ram {json.dumps(qr)}")
        ticks = 0
        while ticks < 1400:
            st = step([], 25)[0]; ticks += 25
            if pages[0].evaluate("__T.ids(0,'knight')") and pages[0].evaluate("__T.ids(0,'ram')"): break
        knights, rams = pages[0].evaluate("__T.ids(0,'knight')"), pages[0].evaluate("__T.ids(0,'ram')")
        check(bool(knights), f"a knight exists for seat 0 after {ticks} ticks {knights}")
        check(bool(rams), f"a ram exists for seat 0 after {ticks} ticks {rams}")
        check(not pages[0].evaluate("__T.ids(1,'knight')") and not pages[0].evaluate("__T.ids(1,'ram')"),
              "the enemy seat owns neither unit, so they belong to seat 0")
        hashes("after the Castle Age units")

        # ---- 5. move the army to the enemy Town Center, then attack it, until the fighting is decided
        foe = pages[0].evaluate("__T.state()")["tc"][1]
        check(foe is not None, f"the enemy Town Center is still standing to attack {json.dumps(foe)}")
        army = knights + rams
        step([["move", {"form": 0, "x": foe["cx"], "y": foe["cy"], "ids": army}, 0]], 1)
        moved = pages[0].evaluate("__T.state()")["units"]
        mine = [u for u in moved if u["id"] in army]
        check(len(mine) == len(army) and all(u["ord"] == "move" for u in mine),
              f"the move command gave the army a move order {json.dumps([(u['type'], u['ord']) for u in mine])}")
        step([["attack", {"bld": True, "target": foe["id"], "ids": army}, 0]], 1)
        orders = pages[0].evaluate("__T.state()")["units"]
        mine = [u for u in orders if u["id"] in army]
        check(len(mine) == len(army) and all(u["ord"] == "attack" for u in mine),
              f"the attack command gave the army an attack order on the Town Center {json.dumps([(u['type'], u['ord']) for u in mine])}")
        ticks = 0
        st = pages[0].evaluate("__T.state()")
        while ticks < 9000:
            st = step([], 100)[0]; ticks += 100
            if st["over"] or not st["tc"][1]: break
        check(st["over"] and st["win"] is True and st["tc"][1] is None,
              f"the battle is decided after {ticks} ticks: the enemy Town Center fell (own TC {json.dumps(st['tc'][0])}, win {st['win']}, over {st['over']})")
        check(st["tc"][0] is not None, f"seat 0's own Town Center still stands {json.dumps(st['tc'][0])}")
        hashes("at the end of the battle")
        check(not (errs[0] + errs[1]), f"no page errors {json.dumps((errs[0] + errs[1])[:3])}")

    print("ALL PASS" if not fails else "FAILED: %d" % len(fails))
    for f in fails: print("  - " + f)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
