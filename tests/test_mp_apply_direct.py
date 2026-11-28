#!/usr/bin/env python3
"""PE_MP.apply mutates the sim even when it is called outside a turn (mp.js).

    python3 tests/test_mp_apply_direct.py [--browser webkit|chromium]

A replay, tools/mp/hash_cross_engine.py and any headless driver call PE_MP.apply directly
without going through the turn runner. The age, queue, cancelq and repeat handlers call the
UI helpers, and those hand the command to PE_MPUI.cmd while inSim is false: so a direct
apply of a queue or an age was re-batched to the network instead of applied, and the sim
ignored it. Nothing failed loudly: the replay generator in tests/mp/mp_replay.py emits queue
and age commands, and both the recording and the replay dropped them, so the hash sequences
still agreed while those commands never ran.

This proves the direct path mutates the simulator, and that the flag is restored whatever it
was before (a turn that calls apply must stay inSim for the rest of the turn).
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent / "mp"))
import mp_harness as H   # the shared boot: INIT, SCEN (__H), open_page, the same file:// URL


APPLY = """(() => { const cmd = PE_MP.encode(NAME, PAYLOAD);
  const before = { inSim: !!PE_MP.inSim };
  const ok = PE_MP.apply({ seat: SEAT, type: cmd.type, id: 0, args: cmd.args });
  before.after = !!PE_MP.inSim; before.ok = ok; before.type = cmd.type; return before; })()"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620})
        p, errors = H.open_page(ctx, 0.05)
        p.evaluate("__H.setupScenario(0, 7)")
        p.wait_for_function("started===true", timeout=120000)

        def ev(js):
            return p.evaluate(js)

        def apply(name, payload, seat=0):
            js = APPLY.replace("NAME", json.dumps(name)).replace("PAYLOAD", json.dumps(payload)).replace("SEAT", str(seat))
            return ev(js)

        # multiplayer gating on, no relay: this is the state every headless driver boots into
        ready = ev("PE_MP.load().then(function(){PE_MP.on=true; paused=true; return {on: PE_MP.on, mpon: MPON(), inSim: !!PE_MP.inSim};})")
        print("boot:", json.dumps(ready))
        check(ready["mpon"] is True and ready["inSim"] is False, "multiplayer is on and no turn is running (%s)" % json.dumps(ready))

        tc = ev("(() => { const b = buildings.find(x => x.team === 0 && x.type === 'tc' && x.done && !x.dead); return b ? {id: b.id, q: b.queue.length, w: res[0].w, f: res[0].f} : null; })()")
        check(tc is not None, "the start has a finished Town Center (%s)" % json.dumps(tc))

        # ---- 1. queue through a direct apply actually queues
        r = apply("queue", {"bld": tc["id"], "type": "vill"})
        after = ev("(() => { const b = buildings.find(x => x.id === %d); return {q: b.queue.length, t: b.queue.map(x => x.type)}; })()" % tc["id"])
        print("queue:", json.dumps({"apply": r, "after": after}))
        check(after["q"] == tc["q"] + 1, "a queued villager ordered by a direct apply is in the queue (%s -> %s)" % (tc["q"], after["q"]))
        check(r["inSim"] is False and r["after"] is False, "the in-turn flag is restored to false after the apply (%s)" % json.dumps(r))

        # ---- 2. cancelq through a direct apply removes it again
        r2 = apply("cancelq", {"bld": tc["id"]})
        after2 = ev("(() => { const b = buildings.find(x => x.id === %d); return b.queue.length; })()" % tc["id"])
        check(after2 == tc["q"], "a direct cancelq takes the villager back out (%s -> %s)" % (after["q"], after2))

        # ---- 3. the flag is not cleared under a running turn: apply inside a turn keeps inSim true throughout
        inside = ev("""(() => { let seen = null;
          PE_MP.inSim = true;                       /* what stepOnce does around turnStart */
          try { const cmd = PE_MP.encode('queue', {bld: %d, type: 'vill'});
                PE_MP.apply({seat: 0, type: cmd.type, id: 0, args: cmd.args});
                seen = { during: !!PE_MP.inSim }; } finally { PE_MP.inSim = SAVED; }
          return seen; })()""".replace("SAVED", "false") % tc["id"])
        check(inside["during"] is True, "an apply inside a turn leaves the turn flag set (%s)" % json.dumps(inside))
        ev("(() => { const b = buildings.find(x => x.id === %d); b.queue.length = 0; })()" % tc["id"])

        # ---- 4. age through a direct apply starts the Town Center on the next age
        #      ageStatus wants a barracks plus two of the economy buildings; they are placed directly, as the harness does,
        #      because this test is about the command path and not about how the prerequisites get built
        setup = ev("""(() => { const tc = buildings.find(x => x.team === 0 && x.type === 'tc' && x.done);
          if (!tc) return null;
          res[0] = { w: 5000, f: 5000, g: 5000, s: 5000 };   /* the advance costs food and gold; the start has 600 food and cannot pay for it */
          const has = t => buildings.some(b => !b.dead && b.done && b.team === 0 && b.type === t);
          const want = []; if (!has('barracks')) want.push('barracks');
          AGE_ECO.map(e => e[0]).filter(t => !has(t)).slice(0, 2 - AGE_ECO.filter(e => has(e[0])).length).forEach(t => want.push(t));
          let placed = 0;
          for (const t of want) {
            let spot = null;
            for (let r = 3; r < 16 && !spot; r++) for (let j = -r; j <= r && !spot; j++) for (let i = -r; i <= r; i++) {
              if (canPlace(tc.tx + i, tc.ty + j, DEFS[t].size)) { spot = [tc.tx + i, tc.ty + j]; break; } }
            if (!spot) continue;
            const b = mkBuilding(0, t, spot[0], spot[1]); b.done = true; b.progress = 1; placed++; }
          const st = ageStatus(0);
          return { placed, want, ok: st.ok, text: st.text, age: AGE[0] }; })()""")
        print("age prerequisites:", json.dumps(setup))
        if setup and setup["ok"]:
            r3 = apply("age", {"bld": tc["id"]})
            aged = ev("(() => { const b = buildings.find(x => x.id === %d); return {q: b.queue.map(x => x.type), age: AGE[0], inSim: !!PE_MP.inSim}; })()" % tc["id"])
            print("age:", json.dumps({"apply": r3, "after": aged}))
            check("age" in aged["q"], "a direct age apply starts the advance on the Town Center (%s)" % json.dumps(aged))
            check(aged["inSim"] is False, "and the turn flag is false again afterwards (%s)" % json.dumps(aged))
            # let it finish off the clock, the way a match does
            done = ev("""(() => { for (let i = 0; i < 4000 && buildings.find(x => x.id === %d).queue.some(q => q.type === 'age'); i++) { time += 0.05; update(0.05); }
              return { age: AGE[0], q: buildings.find(x => x.id === %d).queue.map(q => q.type) }; })()""" % (tc["id"], tc["id"]))
            print("age finished:", json.dumps(done))
            check(done["age"] == 3, "and the Town Center reaches the Castle Age through the command (%s)" % json.dumps(done))
        else:
            check(False, "the age prerequisites could be placed (%s)" % json.dumps(setup))

        # ---- 5. the market price is in the snapshot and comes back on apply
        market0 = ev("(() => { MKT.w = 177; return PE_MP.hash(); })()")
        packed = ev("PE_MP.snapshotPack().then(function (s) { return { chunks: s.chunks, bytes: s.bytes }; })")
        ev("MKT.w = 333")
        market1 = ev("PE_MP.snapshotApply(0, 1).then(function (r) { return { ok: !!(r && r.ok), w: MKT.w, hash: PE_MP.hash() }; })")
        print("market:", json.dumps({"pack": packed, "after": market1}))
        check(market1["w"] == 177, "a market price is restored by the snapshot (177 -> %s)" % market1["w"])
        check(market1["hash"] == market0, "the market price round trip leaves the hash unchanged (%s vs %s)" % (json.dumps(market0), json.dumps(market1["hash"])))

        # ---- 6. both teams' researched sets are in the canonical hash
        rh = ev("""(() => { const id = 'cavalier';
          PE_IMP.ungrant(1, [id]);
          const before = PE_MP.hash();
          const n = PE_IMP.grant(1, [id], false);
          const after = PE_MP.hash();
          return { id: id, n: n, before: before, after: after, has1: PE_IMP.has(1, id) }; })()""")
        print("research hash:", json.dumps(rh))
        check(rh["n"] == 1 and rh["has1"] is True and rh["before"] != rh["after"],
              "a team-1 research moves the canonical hash (%s -> %s)" % (json.dumps(rh["before"]), json.dumps(rh["after"])))

        # ---- 7. a snapshot keeps team 1's research (hydrate used to wipe it)
        rt = ev("""(() => { const id = 'cavalier';
          PE_IMP.ungrant(1, [id]); PE_IMP.grant(1, [id], false);
          return PE_MP.snapshotPack().then(function () { return PE_MP.snapshotApply(0, 1); }).then(function (r) {
            return { ok: !!(r && r.ok), has1: PE_IMP.has(1, id), has0: PE_IMP.has(0, id) }; }); })()""")
        print("research round trip:", json.dumps(rt))
        check(rt["ok"] is True and rt["has1"] is True, "team 1 keeps its research through a snapshot round trip (%s)" % json.dumps(rt))

        # ---- 8. the lobby fingerprint moves with the hash layout, so a mixed old/new build refuses to start
        fp = ev("""(() => { const lay = PE_MP.HASH_LAYOUT, a = PE_MP.fingerprint();
          PE_MP.HASH_LAYOUT = lay + 1; const b = PE_MP.fingerprint(); PE_MP.HASH_LAYOUT = lay;
          return { lay: lay, a: a, b: b, back: PE_MP.fingerprint() === a }; })()""")
        print("fingerprint:", json.dumps(fp))
        check(isinstance(fp["lay"], int) and fp["lay"] >= 1, "the hash layout carries a version (%s)" % json.dumps(fp["lay"]))
        check(fp["a"] != fp["b"], "a different hash layout changes the lobby fingerprint (%s -> %s)" % (fp["a"], fp["b"]))
        check(fp["back"] is True, "and putting the layout back restores the same fingerprint")

        # ---- 9. the page carries a build id, and the lobby fingerprint reads it (window.OE_VERSION from version.js)
        bv = ev("""(() => { const v = window.OE_VERSION, a = PE_MP.fingerprint();
          window.OE_VERSION = ''; const b = PE_MP.fingerprint(); window.OE_VERSION = undefined; const c = PE_MP.fingerprint();
          window.OE_VERSION = v; return { v: v, kind: typeof v, a: a, b: b, c: c, back: PE_MP.fingerprint() === a }; })()""")
        print("build version:", json.dumps(bv))
        check(bv["kind"] == "string" and len(bv["v"]) > 0, "the page reports a build id (%r)" % bv["v"])
        check(bv["a"] != bv["b"] and bv["a"] != bv["c"], "without it the lobby fingerprint differs (%s vs %s vs %s)" % (bv["a"], bv["b"], bv["c"]))
        check(bv["back"] is True, "and restoring it restores the same fingerprint")

        check(not errors, "no page errors (%s)" % errors[:3])
        br.close()
    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    if fails:
        for f in fails: print("  - " + f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
