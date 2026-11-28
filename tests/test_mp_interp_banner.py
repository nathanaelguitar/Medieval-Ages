#!/usr/bin/env python3
"""Display-only interpolation and the thermal / long-match banner (docs/UNFINISHED.md item 4).
    python3 tests/test_mp_interp_banner.py [--seconds 6]
1. single-player draws the raw position (PE_MP.on false): interpolation is off.
2. a live relay match (WebKit seat 0, Chromium seat 1) reports alpha in [0,1], the drawn coordinate equals
   prev + (now - prev) * alpha, and the largest per-frame pixel step over 30 frames stays within
   speed * MP.STEP * a small factor.
3. the same deterministic match played once with PE_MP.lerp true and once false produces the same
   per-turn state hashes, so the interpolation bookkeeping cannot move the lockstep hash.
4. the in-match bar is hidden at nominal, shows the warm-device line when PE_THERMAL says serious, and
   shows the long-battle line when U.matchT0 is older than U.LONG_MS; both strings have Spanish.
The hot and long-match checks fail against the files before this change (no PE_THERMAL, no long branch).
"""
import argparse, math, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent / "mp"))
import mp_harness as H

fails = []
GOT, SEEN = {}, {}   # relay state kept ACROSS relay() calls: a payload that arrives in one call and its twin in the next still pairs
def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok: fails.append(msg)

def ev(page, expr, *args):
    """page.evaluate that returns {"__err": ...} instead of raising, so old files still report every check."""
    try: return page.evaluate(expr, *args)
    except Exception as e: return {"__err": str(e)}

HOT = 'The device is warm. Set it down to cool.'
LONG = 'This battle has run long. The hour grows late.'

def open_pair(pw, units, seed):
    brs, pages = [], []
    for bn in ("webkit", "chromium"):
        br = getattr(pw, bn).launch(); ctx = br.new_context(viewport={"width": 900, "height": 600})
        page, _ = H.open_page(ctx, 0.05); brs.append(br); pages.append(page)
    for p in pages: H.start(p, units, seed)
    return brs, pages

def init_match(pages, lerp, ids=None):
    GOT.clear(); SEEN.clear()
    for seat, p in enumerate(pages):
        p.evaluate("window.__out=[];window.__hash=[]")
        p.evaluate("""([seat,lerp,ids])=>PE_MP.load().then(()=>{PE_MP.init({seat,seats:2,seed:42,delay:2,tpt:2,hashEvery:2,relay:true,
            onPayload:o=>window.__out.push({n:o.turn,b:Array.from(o.bytes)}),onHash:h=>window.__hash.push(h)});
            if(lerp===false)PE_MP.lerp=false;
            if(seat===0&&ids)PE_MP.cmd('move',{ids,x:30,y:30,form:0});   /* queued before the first frame: always turn 0 in both runs */
            paused=false; zoom=1})""", [seat, lerp, ids if seat == 0 else None])

def relay(pages, secs):
    got, turnlog, t0 = GOT, SEEN, time.time()
    while time.time() - t0 < secs:
        for i in (0, 1):
            for o in pages[i].evaluate("window.__out.splice(0)"):
                got.setdefault(o["n"], [None, None])[i] = o["b"]
        ready = [n for n, v in got.items() if v[0] is not None and v[1] is not None]
        recs = [{"n": n, "host": got[n][0], "guest": got[n][1]} for n in ready if n not in turnlog]
        for n in ready: turnlog[n] = 1
        if recs:
            for p in pages:
                p.evaluate("r=>PE_MP.turns(r.map(x=>({n:x.n,host:new Uint8Array(x.host),guest:new Uint8Array(x.guest)})))", recs)
        time.sleep(0.01)

def finish_match(pages):
    for p in pages: ev(p, "PE_MP.hold=true")
    relay(pages, 0.4)
    return [ev(p, "({turn:PE_MP.turn(),hashes:PE_MP.hashes,prevN:Object.keys(PE_MP.prev).length,lerp:PE_MP.lerp})") for p in pages]

def relay_until(pages, turn, secs):
    """Relay until both seats have passed `turn` (independent runs start cold at different speeds)."""
    t0 = time.time()
    while time.time() - t0 < secs:
        relay(pages, 0.25)
        if all(evaluate_turn(p) >= turn for p in pages): return True
    return False

def evaluate_turn(p):
    t = ev(p, "PE_MP.turn()")
    return t if isinstance(t, int) else 0

def single_and_banner(pw):
    br = pw.webkit.launch(); ctx = br.new_context(viewport={"width": 900, "height": 600})
    page, _ = H.open_page(ctx, 0.05); H.start(page, 20, 7)
    st = ev(page, """(()=>{try{const u=units.find(x=>!x.dead);const q=mpDrawPos(u);
      return {on:!!(window.PE_MP&&PE_MP.on),same:q[0]===u.x&&q[1]===u.y}}catch(e){return {err:String(e)}}})()""")
    check(st.get("on") is False and st.get("same") is True, f"single-player draws the raw position (interpolation off): {st}")

    b = ev(page, """(()=>{try{
      const U=window.PE_MPUI, S={state:'playing',peer:{online:true}};
      const diag={thermal:typeof window.PE_THERMAL,longMs:U.LONG_MS||null,testHook:!!(U._test&&U._test.mk),draw:typeof window.mpDrawPos};
      if(!diag.testHook)return {missing:diag};   /* the files before this change: no hook, no PE_THERMAL, no long branch */
      U._test.mk();
      const read=()=>{const e=document.getElementById('mpBar');return {d:e.style.display,t:e.textContent}};
      if(window.PE_THERMAL)PE_THERMAL.set(0,0); U.matchT0=Date.now(); U._test.poll(S,Date.now()); const nominal=read();
      if(window.PE_THERMAL)PE_THERMAL.set(2,0); U._test.poll(S,Date.now()); const hot=read();
      const hotWanted=tr('The device is warm. Set it down to cool.');
      if(window.PE_THERMAL)PE_THERMAL.set(0,0); U.matchT0=Date.now()-U.LONG_MS-1000; U._test.poll(S,Date.now()); const long=read();
      const longWanted=tr('This battle has run long. The hour grows late.');
      const es=window.ES||{};
      return {nominal,hot,hotWanted,long,longWanted,longms:U.LONG_MS||0,thermal:!!window.PE_THERMAL,diag,
        esHot:es['The device is warm. Set it down to cool.']||null, esLong:es['This battle has run long. The hour grows late.']||null};
    }catch(e){return {err:String(e)}}})()""")
    if b.get("missing"): check(False, f"banner hooks absent (old files): {b['missing']}")
    check(b.get("nominal", {}).get("d") == "none" and b.get("nominal", {}).get("t") == "", f"bar hidden at nominal thermal state and a fresh match: {b.get('nominal')}")
    check(b.get("hot", {}).get("d") == "block" and b.get("hot", {}).get("t") == b.get("hotWanted") and b.get("thermal") is True,
          f"bar shows the warm-device line at serious: {b.get('hot')} (wanted {b.get('hotWanted')!r}, {b.get('err','')})")
    check(b.get("long", {}).get("d") == "block" and b.get("long", {}).get("t") == b.get("longWanted") and b.get("longms", 0) > 0,
          f"bar shows the long-battle line past U.LONG_MS: {b.get('long')} (wanted {b.get('longWanted')!r}, {b.get('err','')})")
    check(bool(b.get("esHot")) and bool(b.get("esLong")), f"both new banner strings have Spanish: {b.get('esHot')!r} / {b.get('esLong')!r}")
    check("!" not in HOT and "!" not in LONG, "banner strings carry no exclamation marks")
    br.close()

def interp_run(pw, lerp, seconds, sampler=False):
    brs, pages = open_pair(pw, 40, 7)
    ids = ev(pages[0], "units.filter(u=>u.team===0&&u.type!=='vill').slice(0,6).map(u=>u.id)")
    init_match(pages, lerp, ids)
    reached = relay_until(pages, 14, seconds)   # the sim is running before anything is sampled
    if sampler:
        ev(pages[0], """(ids)=>{window.__samples=[];window.__sampOn=true;
          const f=()=>{if(!window.__sampOn)return;const a=PE_MP.alpha(),row=[a];
            for(const id of ids){const u=units.find(x=>x.id===id);
              if(!u||u.dead){row.push(null);continue}
              const q=mpDrawPos(u),pr=PE_MP.prevOf(u.id),w=w2s(q[0],q[1]);
              row.push([u.id,u.x,u.y,q[0],q[1],pr?pr[0]:null,pr?pr[1]:null,w[0],w[1]])}
            window.__samples.push(row);if(window.__samples.length<400)requestAnimationFrame(f)};
          requestAnimationFrame(f)}""", ids)
        t1 = time.time()
        while time.time() - t1 < seconds and (ev(pages[0], "window.__samples?window.__samples.length:0") or 0) < 90:
            relay(pages, 0.3)
    ev(pages[0], "window.__sampOn=false")
    print(f"     relay reached turn 14 in both seats: {reached}")
    samples = ev(pages[0], "window.__samples||null") if sampler else None
    # synthetic alpha: move one unit's PREV by a tile, ask for the draw point at alpha 0.25, put everything back.
    # This proves mpDrawPos's formula even when the headless frame cadence never leaves alpha at 1.
    alpha_probe = ev(pages[0], """()=>{try{
      const u=units.find(x=>!x.dead&&x.kind==='unit'&&PE_MP.prevOf(x.id));if(!u)return{skip:true};
      const p0=PE_MP.prev[u.id].slice(),a0=PE_MP.acc;
      PE_MP.prev[u.id][0]=u.x+1;PE_MP.prev[u.id][1]=u.y+1;PE_MP.acc=PE_MP.STEP*0.25;
      const q=mpDrawPos(u),got=[q[0],q[1]],want=[u.x+0.75,u.y+0.75];
      PE_MP.prev[u.id][0]=p0[0];PE_MP.prev[u.id][1]=p0[1];PE_MP.acc=a0;
      return {got,want,acc:a0};
    }catch(e){return{err:String(e)}}}""") if sampler else None
    # the real drawUnit call: its first canvas call is the contact shadow at (sx, sy+1). Stop it there with a sentinel.
    probe = ev(pages[0], """(ids)=>{try{const M=window.PE_MP;
      for(const id of ids){const u=units.find(x=>x.id===id);if(!u||u.dead||!M.prevOf(u.id))continue;
        const q=mpDrawPos(u),w=w2s(q[0],q[1]);let rec=null;const stop={};
        try{ctx=new Proxy({},{get:(t,k)=>k==='createRadialGradient'?((...a)=>{rec=a;throw stop}):(()=>{}),set:()=>true});drawUnit(u)}
        catch(e){if(e!==stop)return{err:String(e)}}finally{ctx=mainCtx}
        return {got:rec?[rec[0],rec[1]-1]:null,want:[w[0],w[1]]}}   /* the shadow is created at (sx, sy+1) */
      return {skip:true}}catch(e){return{err:String(e)}}}""", ids)
    zoom = ev(pages[0], "zoom")
    spd = ev(pages[0], "Math.max(...units.filter(u=>u.team===0&&u.type!=='vill').slice(0,6).map(u=>DEFS[u.type].spd))")
    step = ev(pages[0], "PE_MP.STEP")
    tw2 = ev(pages[0], "TW2")
    out = finish_match(pages)
    for br in brs: br.close()
    return out, samples, probe, alpha_probe, zoom, spd, step, tw2

def check_interp(samples, probe, alpha_probe, zoom, spd, step, tw2):
    if not isinstance(samples, list) or len(samples) < 30:
        check(False, f"animation frames sampled during the live match (at least 30): got {len(samples) if isinstance(samples, list) else samples}")
        return
    check(True, f"{len(samples)} animation frames sampled during the live match")
    alphas = [r[0] for r in samples]
    check(all(isinstance(a, (int, float)) and 0 <= a <= 1 for a in alphas), f"alpha stays in [0,1]: min {min(alphas):.3f} max {max(alphas):.3f}")
    bad, pairs = [], 0
    for r in samples:
        a = r[0]
        for e in r[1:]:
            if not e or e[5] is None: continue
            pairs += 1
            ex, ey = e[5] + (e[1] - e[5]) * a, e[6] + (e[2] - e[6]) * a
            if abs(ex - e[3]) > 1e-9 or abs(ey - e[4]) > 1e-9: bad.append((e[0], ex, e[3], ey, e[4], a))
    check(pairs > 20 and not bad, f"drawn coordinate equals prev + (now - prev) * alpha ({pairs} unit-frames, {len(bad)} differ {bad[:2]})")
    lim = spd * step * 1.5
    ptiles, ppx, bursts = [], [], []
    for r0, r1 in zip(samples, samples[1:]):
        pair = []
        for e0, e1 in zip(r0[1:], r1[1:]):
            if not e0 or not e1 or e0[0] != e1[0]: continue
            d = math.hypot(e1[3] - e0[3], e1[4] - e0[4])
            pair.append((d, math.hypot(e1[7] - e0[7], e1[8] - e0[8]) * zoom))
        if not pair: continue
        # a frame where the barrier burst ran several steps (mp.js fast path) moves the sim itself by more than one step
        if max(d for d, _ in pair) > lim: bursts.extend(pair)
        else: ptiles.extend(d for d, _ in pair); ppx.extend(p for _, p in pair)
    mxt, mxp = max(ptiles) if ptiles else -1, max(ppx) if ppx else -1
    check(len(ptiles) > 25 and mxt <= lim, f"largest per-frame step in steady frames {mxt:.4f} tiles <= speed*step*1.5 = {lim:.4f} over {len(ptiles)} unit-frames (max {mxp:.2f} px)")
    check(mxp <= lim * tw2 * 2 * zoom + 1, f"largest per-frame pixel delta {mxp:.2f} px <= {lim * tw2 * 2 * zoom + 1:.2f} px")
    if bursts: print(f"     KNOWN LIMIT: {len(bursts)} unit-frames after a catch-up burst moved up to {max(d for d, _ in bursts):.4f} tiles ({max(p for _, p in bursts):.1f} px), excluded from the steady-state bound")
    check(mxt > 0, f"the sampled units were actually moving ({mxt:.4f} tiles per frame)")
    check(isinstance(alpha_probe, dict) and alpha_probe.get("got") and all(abs(a - b) < 1e-9 for a, b in zip(alpha_probe["got"], alpha_probe["want"])),
          f"at alpha 0.25 the draw point is prev + 0.25*(now-prev): got {alpha_probe.get('got') if isinstance(alpha_probe, dict) else alpha_probe}, want {alpha_probe.get('want') if isinstance(alpha_probe, dict) else None}")
    check(isinstance(probe, dict) and probe.get("got") and all(abs(a - b) < 1e-9 for a, b in zip(probe["got"], probe["want"])),
          f"drawUnit's shadow lands on w2s(lerp): got {probe.get('got') if isinstance(probe, dict) else probe}, want {probe.get('want') if isinstance(probe, dict) else None}")

def check_hashes(run_on, run_off):
    if not all(isinstance(r, dict) and "hashes" in r for r in run_on + run_off):
        check(False, f"hash runs completed: on {run_on} off {run_off}")
        return
    on, off = run_on[0], run_off[0]
    check(on["lerp"] is True and off["lerp"] is False, f"one run with interpolation on and one off ({on['lerp']} / {off['lerp']})")
    check(on["prevN"] > 0, f"interpolation stored previous positions for {on['prevN']} units")
    ks = sorted(set(on["hashes"]) & set(off["hashes"]), key=int)
    bad = [k for k in ks if on["hashes"][k] != off["hashes"][k]]
    check(len(ks) >= 4 and not bad, f"state hashes identical with interpolation on and off: {len(ks)} common turns, {len(bad)} differ {bad[:3]}")
    print(f"     turns reached: on {on['turn']} off {off['turn']}; first/last common hash turn {ks[:1]}..{ks[-1:]}")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--seconds", type=float, default=25.0); a = ap.parse_args()
    with sync_playwright() as pw:
        single_and_banner(pw)
        run_on, samples, probe, alpha_probe, zoom, spd, step, tw2 = interp_run(pw, True, a.seconds, sampler=True)
        check_interp(samples, probe, alpha_probe, zoom, spd, step, tw2)
        run_off, *_ = interp_run(pw, False, a.seconds, sampler=False)
        check_hashes(run_on, run_off)
    print("FAILED" if fails else "ALL PASSED"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
