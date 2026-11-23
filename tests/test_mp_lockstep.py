#!/usr/bin/env python3
"""Two real game pages (host = WebKit seat 0, guest = Chromium seat 1) play lockstep through a Python relay, driven by the game's own frame loop.
    python3 tests/test_mp_lockstep.py [--seconds 14] [--host webkit] [--guest chromium] [--loss 0.1]
1. single-player is untouched while PE_MP.on is false (no wasm, native Math, the AI plays).  2. A scripted 1v1 (commands from both seats through PE_MP.cmd) runs
cross-engine: no desync flagged, and every state hash both pages computed for the same turn is equal.  3. A packet loss/duplication/reordering relay still ends equal.
4. A local corruption on the guest is detected by the hash exchange on both sides; the host snapshot resync (PE_SAVE + mp-core framing) repairs it and the pages
agree again afterwards."""
import argparse, random, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent / "mp"))
import mp_harness as H

fails = []
def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok: fails.append(msg)

INFL = [[], []]

def relay(pages, secs, loss=0.0, rnd=random.Random(3)):
    t0 = time.time(); inflight = INFL
    while time.time() - t0 < secs:
        for i in (0, 1):
            out = pages[i].evaluate("window.__out.splice(0)")
            for pk in out:
                if rnd.random() < loss: continue
                for _ in range(2 if rnd.random() < loss else 1): inflight[1 - i].append((time.time() + rnd.random() * 0.06, pk))
        for i in (0, 1):
            due = [p for p in inflight[i] if p[0] <= time.time()]; inflight[i] = [p for p in inflight[i] if p[0] > time.time()]
            rnd.shuffle(due)
            if due: pages[i].evaluate("a=>a.forEach(x=>PE_MP.recv(new Uint8Array(x)))", [p[1] for p in due])
        time.sleep(0.02)
    return inflight

def hashes(p): return p.evaluate("PE_MP.hashes")

def common(a, b):
    ks = sorted(set(a) & set(b), key=int); return ks, [k for k in ks if a[k] != b[k]]

def start_by_snapshot(pw, a):
    """0. match start: the guest loads a DIFFERENT world (other load seed) and level; the host's snapshot at turn 0 (step 0 of the protocol) makes both identical, then lockstep holds."""
    pages = []
    for k, bn in enumerate((a.host, a.guest)):
        old = H.INIT
        if k == 1: H.INIT = H.INIT.replace("mulberry(12345)", "mulberry(999)")
        br = getattr(pw, bn).launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620}); page, _ = H.open_page(ctx, 0.05); H.INIT = old; pages.append(page)
    for k, p in enumerate(pages): H.start(p, 40 + 20 * k, 7 + k)
    check(pages[0].evaluate("PE_SAVE.serialize().check") != pages[1].evaluate("PE_SAVE.serialize().check"), "the two clients start in different worlds")
    for seat, p in enumerate(pages):
        p.evaluate("window.__out=[]")
        p.evaluate("(seat)=>PE_MP.load().then(()=>{PE_MP.init({seat,seats:2,seed:42,delay:2,tpt:2,hashEvery:2,send:b=>window.__out.push(Array.from(b))});PE_MP.hold=true})", seat)
    info = pages[0].evaluate("PE_MP.snapshotPack().then(s=>{window.__snap=s;return {chunks:s.chunks,bytes:s.bytes}})")
    print("start snapshot", info)
    for i in range(info["chunks"]): pages[1].evaluate("a=>PE_MP.recv(new Uint8Array(a))", pages[0].evaluate("i=>Array.from(__snap.packet(i))", i))
    for p in pages: p.evaluate("([t,e])=>PE_MP.snapshotApply(t,e).then(()=>{paused=false})", [0, 1])
    h = [p.evaluate("PE_MP.hash()") for p in pages]
    check(h[0] == h[1], f"after the start snapshot both clients hash equal {h}")
    for p in pages: p.evaluate("PE_MP.hold=false")
    relay(pages, 10.0)
    for p in pages: p.evaluate("PE_MP.hold=true")
    relay(pages, 0.5)
    ks, bad = common(hashes(pages[0]), hashes(pages[1])); st = [p.evaluate("PE_MP.desync") for p in pages]
    check(len(ks) >= 5 and not bad and not any(st), f"lockstep from the start snapshot: {len(ks)} common hashes, {len(bad)} differ, desync {st}")
    check(info["bytes"] < 131072, f"start snapshot {info['bytes']} bytes gzip in {info['chunks']} chunks")

def relay_mode(pw, a):
    """5. the barrier-relay transport of docs/mp/PROTOCOL.md: Python merges the per-turn payloads (what the Durable Object does) and feeds TURNS records back."""
    pages = []
    for bn in (a.host, a.guest):
        br = getattr(pw, bn).launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620}); page, _ = H.open_page(ctx, 0.05); pages.append(page)
    for p in pages: H.start(p, 60, 7)
    for seat, p in enumerate(pages):
        p.evaluate("window.__pay=[];window.__hash=[]")
        p.evaluate("""(seat)=>PE_MP.load().then(()=>{PE_MP.init({seat,seats:2,seed:42,delay:2,tpt:2,hashEvery:2,relay:true,
          onPayload:o=>window.__pay.push({n:o.turn,b:Array.from(o.bytes)}),onHash:h=>window.__hash.push(h)});paused=false})""", seat)
    got = {}; sent_to = [0, 0]; turnlog = {}; hashes = [{}, {}]; t0 = time.time(); fired = False
    while time.time() - t0 < 20:
        if not fired and time.time() - t0 > 2:
            pages[0].evaluate("(()=>{const ids=units.filter(u=>u.team===0&&u.type!=='vill').slice(0,8).map(u=>u.id);PE_MP.cmd('move',{ids,x:24,y:30,form:0})})()")
            pages[1].evaluate("(()=>{const tc=buildings.find(b=>b.team===1&&b.type==='tc');PE_MP.cmd('queue',{bld:tc.id,type:'vill'})})()"); fired = True
        for i in (0, 1):
            for o in pages[i].evaluate("window.__pay.splice(0)"): got.setdefault(o["n"], [None, None])[i] = o["b"]
            for h in pages[i].evaluate("window.__hash.splice(0)"): hashes[i][h["turn"]] = (h["lo"], h["hi"])
        ready = sorted(n for n, v in got.items() if v[0] is not None and v[1] is not None)
        recs = [{"n": n, "host": got[n][0], "guest": got[n][1]} for n in ready if n not in turnlog]
        for n in ready: turnlog[n] = 1
        if recs:
            for p in pages: p.evaluate("r=>PE_MP.turns(r.map(x=>({n:x.n,host:new Uint8Array(x.host),guest:new Uint8Array(x.guest)})))", recs)
        time.sleep(0.02)
    st = [p.evaluate("({turn:PE_MP.turn(),h:PE_MP.hashes})") for p in pages]
    ks = sorted(set(st[0]["h"]) & set(st[1]["h"]), key=int); bad = [k for k in ks if st[0]["h"][k] != st[1]["h"][k]]
    check(all(s["turn"] > 20 for s in st) and len(ks) >= 8 and not bad, f"relay mode (barrier relay, TURNS records): turns {[s['turn'] for s in st]}, {len(ks)} common hashes, {len(bad)} differ")
    cmds = sum(1 for n in got.values() for b in n if b and len(b) > 1)
    check(cmds >= 2, f"relay mode carried the commands ({cmds} non-empty payloads)")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seconds", type=float, default=30); ap.add_argument("--host", default="webkit"); ap.add_argument("--guest", default="chromium"); ap.add_argument("--loss", type=float, default=0.1)
    a = ap.parse_args()
    with sync_playwright() as pw:
        pages = []; errs = []
        for seat, bn in enumerate([a.host, a.guest]):
            br = getattr(pw, bn).launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620}); page, e = H.open_page(ctx, 0.05); errs.append(e)
            pages.append(page)
        for p in pages: H.start(p, 60, 7)
        # 1. single-player is untouched
        for p in pages:
            st = p.evaluate("({on:PE_MP.on, loaded:!!PE_MP.ready, native:Math.sin.toString().includes('native code')})")
            check(st == {"on": False, "loaded": False, "native": True}, f"PE_MP dormant before init: {st}")
        for seat, p in enumerate(pages):
            p.evaluate("window.__out=[]")
            p.evaluate("""(seat)=>PE_MP.load().then(()=>{PE_MP.init({seat,seats:2,seed:42,delay:2,tpt:2,hashEvery:2,send:b=>window.__out.push(Array.from(b))});
              paused=false; zoom=0.6; return true})""", seat)
        # scripted commands (both seats), wall-clock driven
        script = [
          (1.0, 0, "(()=>{const ids=units.filter(u=>u.team===0&&u.type!=='vill').slice(0,8).map(u=>u.id);PE_MP.cmd('move',{ids,x:24,y:30,form:0})})()"),
          (1.5, 1, "(()=>{const tc=buildings.find(b=>b.team===1&&b.type==='tc');PE_MP.cmd('queue',{bld:tc.id,type:'vill'});PE_MP.cmd('queue',{bld:tc.id,type:'vill'})})()"),
          (2.5, 1, "(()=>{const ids=units.filter(u=>u.team===1&&u.type!=='vill').map(u=>u.id).slice(0,20);const tc=buildings.find(b=>b.team===0&&b.type==='tc');PE_MP.cmd('amove',{ids,x:tc.cx,y:tc.cy})})()"),
          (3.5, 0, "(()=>{const ids=units.filter(u=>u.team===0&&u.type!=='vill').map(u=>u.id).slice(0,20);const tc=buildings.find(b=>b.team===1&&b.type==='tc');PE_MP.cmd('amove',{ids,x:tc.cx,y:tc.cy})})()"),
          (4.0, 0, "(()=>{const v=units.find(u=>u.team===0&&u.type==='vill');const tc=buildings.find(b=>b.team===0&&b.type==='tc');if(v)PE_MP.cmd('build',{type:'house',tx:tc.tx+4,ty:tc.ty-5,ids:[v.id]})})()"),
        ]
        t0 = time.time(); done = set(); infl = [[], []]
        while time.time() - t0 < a.seconds:
            for k, (when, seat, js) in enumerate(script):
                if k not in done and time.time() - t0 >= when: pages[seat].evaluate(js); done.add(k)
            relay(pages, 0.2, loss=0.0)
        for p in pages: p.evaluate("PE_MP.hold=true")
        relay(pages, 0.5)
        st = [p.evaluate("({turn:PE_MP.turn(), ticks:PE_MP.stats.ticks, desync:PE_MP.desync, stalls:PE_MP.stats.stalls, units:units.length, time:time})") for p in pages]
        print("state", st)
        ks, bad = common(hashes(pages[0]), hashes(pages[1]))
        if bad or any(s["desync"] for s in st):
            import json as _j; Path("/home/nathanaelguitar/ma-mparch/out/live_fail.json").write_text(_j.dumps([p.evaluate("({applied:PE_MP.applied,hashes:PE_MP.hashes,names:PE_MP.names})") for p in pages]))
        check(all(s["desync"] is None for s in st), "no desync flagged between WebKit and Chromium")
        check(len(ks) >= 5 and not bad, f"{len(ks)} common hash turns, {len(bad)} differ {bad[:3]}")
        check(all(s["turn"] > 25 for s in st), f"the game loop ran lockstep turns: {[s['turn'] for s in st]}")
        check(all(not e for e in errs), f"no page errors {errs}")
        # 3. lossy relay for a while
        for p in pages: p.evaluate("PE_MP.hold=false")
        t1 = time.time(); resend = 0
        while time.time() - t1 < 8:
            relay(pages, 0.25, loss=a.loss)
            # retransmit: each page re-sends the turns the other still needs (ack = the peer's turn), as the relay protocol does
            tt = [p.evaluate("PE_MP.turn()") for p in pages]
            for i in (0, 1):
                pages[i].evaluate("([s,t])=>{for(let k=t;k<t+10;k++)PE_MP.resend(s,k)}", [i, tt[1 - i]])
        for p in pages: p.evaluate("PE_MP.hold=true")
        relay(pages, 1.0, loss=0.0)
        for i in (0, 1): pages[i].evaluate("([s,t])=>{for(let k=t-6;k<t+10;k++)PE_MP.resend(s,k)}", [i, pages[1 - i].evaluate("PE_MP.turn()")])
        relay(pages, 1.0, loss=0.0)
        ks, bad = common(hashes(pages[0]), hashes(pages[1])); st = [p.evaluate("({turn:PE_MP.turn(),desync:PE_MP.desync})") for p in pages]
        check(all(s["desync"] is None for s in st) and not bad and len(ks) >= 20, f"lossy relay ({a.loss*100:.0f}% loss + dup + reorder): {len(ks)} common hashes, {len(bad)} differ, desync {[s['desync'] for s in st]}, turns {[s['turn'] for s in st]}")
        # 4. corruption -> detection -> snapshot resync (with Repeat production on and a villager repairing, the state save.js has to carry)
        for p in pages: p.evaluate("PE_MP.hold=false")
        # damage the Town Center on BOTH pages at the same agreed turn (a local mutation is only safe when both are stopped at the same boundary), then Repeat + a repair order
        T0 = max(p.evaluate("PE_MP.turn()") for p in pages) + 4
        for p in pages: p.evaluate("t=>PE_MP.holdAt=t", T0)
        t1 = time.time()
        while time.time() - t1 < 15 and not all(p.evaluate("PE_MP.atBoundary()&&PE_MP.turn()===%d" % T0) for p in pages): relay(pages, 0.1)
        for p in pages: p.evaluate("(()=>{const tc=buildings.find(b=>b.team===0&&b.type==='tc');tc.hp-=400})()")
        for p in pages: p.evaluate("PE_MP.holdAt=null")
        pages[0].evaluate("(()=>{const tc=buildings.find(b=>b.team===0&&b.type==='tc');PE_MP.cmd('repeat',{bld:tc.id,type:'vill',on:true});const v=units.filter(u=>u.team===0&&u.type==='vill').slice(0,2).map(u=>u.id);PE_MP.cmd('repair',{bld:true,target:tc.id,ids:v});window.__tcinfo=[tc.hp,tc.maxhp]})()")
        relay(pages, 2.5)
        ro = [p.evaluate("units.filter(u=>u.order&&u.order.type==='repair').length") for p in pages]; rep_on = [p.evaluate("!!buildings.find(b=>b.team===0&&b.type==='tc').rep") for p in pages]
        print("tc hp/maxhp", pages[0].evaluate("window.__tcinfo"), "repair orders:", ro, "repeat on:", rep_on)
        check(all(r > 0 for r in ro) and all(rep_on), f"a repair is in progress and Repeat is on when the resync happens {ro} {rep_on}")
        pages[1].evaluate("units.find(u=>u.team===0).hp-=1")   # the guest's local state drifts
        t2 = time.time()
        while time.time() - t2 < 8 and not all(p.evaluate("!!PE_MP.desync") for p in pages): relay(pages, 0.2)
        ds = [p.evaluate("PE_MP.desync") for p in pages]
        check(all(ds), f"both sides detected the desync: {ds}")
        for p in pages: p.evaluate("PE_MP.hold=true")
        relay(pages, 0.5)
        while not pages[0].evaluate("PE_MP.atBoundary()"):   # a held side only stops at a boundary
            pages[0].evaluate("PE_MP.hold=false"); relay(pages, 0.05); pages[0].evaluate("PE_MP.hold=true"); relay(pages, 0.05)
        T = pages[0].evaluate("PE_MP.turn()"); EP = 1
        info = pages[0].evaluate("PE_MP.snapshotPack().then(s=>{window.__snap=s;return {chunks:s.chunks,bytes:s.bytes}})")
        print("snapshot", info)
        check(info["bytes"] < 131072, f"resync snapshot {info['bytes']} bytes (gzip), {info['chunks']} chunks")
        for i in range(info["chunks"]):
            pk = pages[0].evaluate("i=>Array.from(__snap.packet(i))", i)
            r = pages[1].evaluate("a=>PE_MP.recv(new Uint8Array(a))", pk); assert r == 3, r
        check(pages[1].evaluate("PE_MP.snapshotReady()"), "guest reassembled the snapshot")
        pages[1].evaluate("([t,e])=>PE_MP.snapshotApply(t,e).then(()=>{paused=false})", [T, EP])
        pages[0].evaluate("([t,e])=>PE_MP.snapshotApply(t,e).then(()=>{paused=false})", [T, EP])   # the host loads its own snapshot too: both continue from the same normalised state
        for p in pages: p.evaluate("window.__out.length=0")
        INFL[0].clear(); INFL[1].clear()
        for p in pages: p.evaluate("PE_MP.hold=false")
        relay(pages, 10.0)
        for p in pages: p.evaluate("PE_MP.hold=true")
        relay(pages, 0.5)
        st = [p.evaluate("({turn:PE_MP.turn(),desync:PE_MP.desync})") for p in pages]
        ks, bad = common(hashes(pages[0]), hashes(pages[1])); ks = [k for k in ks if int(k) > T]
        bad = [k for k in bad if int(k) > T]
        check(all(s["desync"] is None for s in st), f"no desync after the resync: {st}")
        check(len(ks) >= 4 and not bad, f"after resync at turn {T}: {len(ks)} common hash turns, {len(bad)} differ {bad[:3]}")
        start_by_snapshot(pw, a)
        relay_mode(pw, a)
    print("FAILED" if fails else "ALL PASSED"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
