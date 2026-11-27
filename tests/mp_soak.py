#!/usr/bin/env python3
"""Compressed long-match soak: two pages play a bot match through the real relay for N simulated minutes (turbo: the runner executes buffered turns beyond real time), the bots
run an economy, build up to Castle Age with siege and fight; every simulated 5 minutes both pages are sampled (JS heap, wasm memory, DOM nodes, entity / particle / text counts,
tick p95) and the hashes compared. Asserts: no desync, and no unbounded growth (last third of the samples vs the middle third, per counter).
    python3 tests/mp_soak.py --sim-minutes 180 [--browser chromium] [--turbo-ms 60] [--out docs/mp/soak.json]
Run on the Spark through spark-claim, nice 19, no GPU. A 3 hour match is 216000 ticks."""
import argparse, json, sys, time
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa
except Exception: print('WARNING: tests/pw_common.py not found', file=sys.stderr)
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent / "mp"))
from mp_relay import Relay
import test_mp_client as T

BOT = r"""(()=>{
  if(window.__bot)return; const R=(a,b)=>a+Math.floor(Math.random()*(b-a+1)); let last=-1, n=0;
  window.__bot=function(){
    const tn=PE_MP.turn(); if(tn-last<100)return; last=tn; n++;               // every 10 simulated seconds (random: outside the sim, cosmetic)
    const me=LT, tc=buildings.find(b=>b.team===me&&b.type==='tc'&&!b.dead); if(!tc||over)return;
    const mine=units.filter(u=>u.team===me&&!u.dead&&!u.garrisoned), vills=mine.filter(u=>u.type==='vill'), mil=mine.filter(u=>u.type!=='vill'&&!DEFS[u.type].siege), siege=mine.filter(u=>DEFS[u.type].siege);
    const done=t=>buildings.filter(b=>b.team===me&&b.type===t&&b.done&&!b.dead);
    const place=(type)=>{const d=DEFS[type];if(!d||!d.size||(d.minAge||2)>AGE[me]||!canAfford(me,d.cost))return false;
      for(let k=0;k<30;k++){const a=Math.random()*6.28,r=R(5,16),x=Math.round(tc.cx+Math.cos(a)*r),y=Math.round(tc.cy+Math.sin(a)*r);if(x<1||y<1||x>MAP-d.size-1||y>MAP-d.size-1)continue;
        if(canPlace(x,y,d.size,type)){selection=vills.slice(0,2);PE_MPUI.place(type,x,y,d,false);selection=[];return true}} return false};
    if(vills.length<24&&popOf(me)<popCap[me]-1)tryQueue(tc,'vill');
    if(popOf(me)>=popCap[me]-3)place('house');
    if(AGE[me]<3&&n>12&&done('barracks').length)tryAge(tc);
    const cnt=t=>buildings.filter(b=>b.team===me&&b.type===t&&!b.dead).length;
    if(cnt('house')<9&&n%3===0)place('house'); if(cnt('barracks')<1)place('barracks'); if(AGE[me]>=3){if(cnt('stable')<1)place('stable'); if(cnt('siege')<1)place('siege'); if(cnt('castle')<1&&n%7===0)place('castle')}
    if(cnt('farm')<8&&n%2===0)place('farm');
    const rax=done('barracks')[0]; if(rax&&mil.length<30&&popOf(me)<popCap[me])tryQueue(rax,n%2?'swords':'archer');
    const st=done('stable')[0]; if(st&&mil.length<30&&popOf(me)<popCap[me])tryQueue(st,'knight');
    const sw=done('siege')[0]; if(sw&&siege.length<4&&popOf(me)<popCap[me])tryQueue(sw,DEFS.ram?'ram':'treb');
    // idle villagers gather the nearest resource
    const idle=vills.filter(u=>u.order.type==='idle'); if(idle.length){const r=resources.filter(q=>!q.dead&&(q.kind==='tree'||q.kind==='berry'||q.kind==='gold')&&Math.hypot(q.gx-tc.cx,q.gy-tc.cy)<22).sort((a,b)=>Math.hypot(a.gx-tc.cx,a.gy-tc.cy)-Math.hypot(b.gx-tc.cx,b.gy-tc.cy))[0]; if(r)PE_MPUI.cmd('gather',{res:resources.indexOf(r),ids:idle.map(u=>u.id)})}
    // every 6 minutes the armies meet in the middle (never the Town Center: the match must not end)
    if(n%36===0&&mil.length){PE_MPUI.cmd('amove',{x:MAP/2+R(-3,3),y:MAP/2+R(-3,3),ids:mil.concat(siege).map(u=>u.id)})}
    if(n%36===18&&mil.length){PE_MPUI.cmd('move',{form:0,x:tc.cx+R(-4,4),y:tc.cy+R(-4,4),ids:mil.concat(siege).map(u=>u.id)},'home')}
  }; setInterval(()=>{try{window.__bot()}catch(e){window.__botErr=String(e)}},400);
})()"""

SAMPLE = """(()=>{const m=performance.memory||{};const s=PE_MPSTAT.snapshot();
  return {turn:PE_MP.turn(),simMin:Math.round(PE_MP.turn()*0.1/60),heap:m.usedJSHeapSize?Math.round(m.usedJSHeapSize/1048576):0,wasm:PE_MP.X?PE_MP.X.memory.buffer.byteLength:0,dom:document.getElementsByTagName('*').length,canvases:document.getElementsByTagName('canvas').length,
   units:units.length,blds:buildings.length,res:resources.length,arrows:arrows.length,parts:typeof parts!=='undefined'?parts.length:0,texts:typeof texts!=='undefined'?texts.length:0,corpses:typeof corpses!=='undefined'?corpses.length:0,
   toasts:document.getElementById('toasts')?document.getElementById('toasts').children.length:0,tick95:s.tick_p95,tickMax:s.tick_max,desync:!!PE_MP.desync,botErr:window.__botErr||null,pop:[popOf(0),popOf(1)],age:[AGE[0],AGE[1]],ticks:PE_MP.stats.ticks,
   net:(typeof PE_MPNET!=='undefined'&&PE_MPNET.S)?{state:PE_MPNET.S.state,why:PE_MPNET.S.why}:null}})()"""

def slope(vals):
    n = len(vals); xs = range(n); mx = sum(xs) / n; my = sum(vals) / n
    d = sum((x - mx) ** 2 for x in xs) or 1; return sum((x - mx) * (v - my) for x, v in zip(xs, vals)) / d

def run(a):
    out = {"args": vars(a), "samples": []}
    with sync_playwright() as pw, Relay() as relay:
        br = [getattr(pw, a.browser).launch(args=["--enable-precise-memory-info"] if a.browser == "chromium" else []) for _ in range(2)]
        H, he = T.open_page(br[0], relay.base, "host"); G, ge = T.open_page(br[1], relay.base, "guest")
        H.click("#mmMulti"); H.click("#mpCreate"); H.wait_for_selector("#mpCode", timeout=30000); inv = H.evaluate("PE_MPNET.S.invite")
        G.click("#mmMulti"); G.click("#mpJoin"); G.fill("#mpCodeIn", inv); G.click(".mpCiv[data-civ=eng]"); G.fill("#mpCodeIn", inv); G.click("#mpGo"); G.wait_for_selector("#mpReady", timeout=30000)
        G.click("#mpReady"); H.wait_for_function("/ready/.test(document.getElementById('mpSt').textContent)", timeout=15000); H.click("#mpReady")
        for p in (H, G): p.wait_for_function("PE_MPUI.st==='play'", timeout=180000)
        for p in (H, G):
            p.evaluate("[PE_MP.turbo=true, PE_MP.budget=%d]" % a.turbo_ms); p.evaluate("window.muted=true"); p.evaluate(BOT)
        t0 = time.time(); want = a.sim_minutes; nxt = 0; last_turn = -1; last_prog = time.time()
        while True:
            hs, gs = H.evaluate(SAMPLE), G.evaluate(SAMPLE); sm = min(hs["simMin"], gs["simMin"])
            if sm >= nxt:
                n, bad = T.agree(H, G); out["samples"].append({"wall": round(time.time() - t0), "host": hs, "guest": gs, "common_hashes": n, "bad": len(bad)})
                print(f"[sim {sm:4d} min wall {time.time()-t0:5.0f}s] host heap {hs['heap']} MB dom {hs['dom']} units {hs['units']} parts {hs['parts']} tick95 {hs['tick95']} | guest heap {gs['heap']} units {gs['units']} | hashes {n} bad {len(bad)} pop {hs['pop']} age {hs['age']}", flush=True)
                nxt += a.every
                if bad or hs["desync"] or gs["desync"]: print("DESYNC", bad[:3]); break
            net = [hs.get("net") or {}, gs.get("net") or {}]
            if any(x.get("state") == "ended" for x in net):
                out["ended"] = net
                print(f"RELAY ENDED at sim {sm} min: host {net[0]} guest {net[1]}", flush=True)
                break
            turn = max(hs["turn"], gs["turn"])
            if turn != last_turn: last_turn, last_prog = turn, time.time()
            elif time.time() - last_prog > a.no_progress:
                out["stalled"] = {"turn": turn, "secs": a.no_progress, "host": net[0], "guest": net[1]}
                print(f"NO SIM PROGRESS for {a.no_progress}s at turn {turn}: host {net[0]} guest {net[1]}", flush=True)
                break
            if sm >= want or H.evaluate("over") or G.evaluate("over"): break
            if time.time() - t0 > a.wall_limit * 60: print("wall limit"); break
            time.sleep(2)
        verdict = {"pages_errors": (he + ge)[:3]}
        for who in ("host", "guest"):
            S = out["samples"]; k = len(S)
            if k >= 6:
                for key in ("heap", "dom", "units", "parts", "texts", "corpses", "toasts", "arrows", "canvases", "wasm"):
                    mid = [s[who][key] for s in S[k // 3:2 * k // 3]]; last = [s[who][key] for s in S[2 * k // 3:]]
                    if not mid or not last: continue
                    mm, ml = sum(mid) / len(mid), sum(last) / len(last); grow = (ml - mm) / (abs(mm) + 1e-9)
                    verdict[f"{who}.{key}"] = {"mid": round(mm, 1), "last": round(ml, 1), "growth": round(grow, 3)}
        out["verdict"] = verdict
    bad = [k for k, v in out["verdict"].items() if isinstance(v, dict) and v["growth"] > 0.5 and k.split(".")[1] in ("heap", "dom", "parts", "texts", "corpses", "toasts", "canvases", "wasm") and v["last"] > 20]
    # A relay end is a fault only when the match died: a reported result (a Town Centre fell) or the time cap is a legitimate
    # finish, and the samples above already decide whether it proved what the soak claims. Every other reason the relay sends is a
    # death -- desync, log_gap, disputed, expired, hard_expiry, sync_timeout, sync_abandoned, abandoned, forfeit_disconnect,
    # forfeit_stall, snapshot_timeout, stall_both, relay_state_lost, reported_unconfirmed -- and an end with no reason counts too.
    fault = [w for w in [(x.get("why") or "(none)") for x in (out.get("ended") or [])] if w not in ("reported", "time_cap")]
    ok = not bad and not out["verdict"]["pages_errors"] and not fault and not out.get("stalled") and all(s["bad"] == 0 for s in out["samples"]) and len(out["samples"]) >= 2
    print("GROWTH FLAGS", bad); print(json.dumps(out["verdict"], indent=0)[:1500])
    if a.out: Path(a.out).write_text(json.dumps(out))
    print("SOAK PASS" if ok else "SOAK FAIL"); return 0 if ok else 1

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--sim-minutes", type=float, default=30); ap.add_argument("--every", type=float, default=5); ap.add_argument("--browser", default="chromium")
    ap.add_argument("--turbo-ms", type=int, default=60); ap.add_argument("--wall-limit", type=float, default=90); ap.add_argument("--no-progress", type=float, default=180); ap.add_argument("--out", default="")
    sys.exit(run(ap.parse_args()))
