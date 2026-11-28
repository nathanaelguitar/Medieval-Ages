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
  if(window.__bot)return; window.__botCastle={knight:0,ram:0}; const R=(a,b)=>a+Math.floor(Math.random()*(b-a+1)); let last=-1, n=0, busy=new Set();
  window.__bot=function(){
    const tn=PE_MP.turn(); if(tn-last<100)return; last=tn; n++; busy=new Set();   // every 10 simulated seconds (random: outside the sim, cosmetic)
    const me=LT, tc=buildings.find(b=>b.team===me&&b.type==='tc'&&!b.dead); if(!tc||over)return;
    const isSiege=u=>u.type==='ram'||!!DEFS[u.type].siege;   // the Ram is DEFS.ram.engine (index.html:1055), not .siege
    const mine=units.filter(u=>u.team===me&&!u.dead&&!u.garrisoned), vills=mine.filter(u=>u.type==='vill'), mil=mine.filter(u=>u.type!=='vill'&&!isSiege(u)), siege=mine.filter(isSiege);
    const done=t=>buildings.filter(b=>b.team===me&&b.type===t&&b.done&&!b.dead), cnt=t=>buildings.filter(b=>b.team===me&&b.type===t&&!b.dead).length;
    // A unit can only exist because the `queue` command ran, and a real match adds it on a later turn (the queue length read right
    // after MPC is still 0), so the Castle Age branch is counted from the units that actually appear -- the most any tick has seen.
    const kn=mil.filter(u=>u.type==='knight').length, rm=siege.filter(u=>u.type==='ram').length;
    if(kn>window.__botCastle.knight)window.__botCastle.knight=kn; if(rm>window.__botCastle.ram)window.__botCastle.ram=rm;
    const st=AGE[me]<3?ageStatus(me):null;
    const savingAge=!!(st&&st.ok&&!ageBusy(me));                          // prerequisites up: hoard 800f/200g for the advance
    const needCastle=AGE[me]>=3&&(window.__botCastle.knight<1||window.__botCastle.ram<1);   // the knight (70f 80g) and the ram (160w 75g) are not out yet
    const castleBuild=AGE[me]>=3&&(cnt('stable')<1||cnt('siege')<1);      // 375 wood still to find for the two Castle Age buildings
    // A site keeps its crew: only villagers that are not already building start a new one. Before this every placement took the same
    // two villagers, so the last site placed (a farm or a house) held them and no prerequisite ever finished: the bot never left Feudal.
    const place=(type)=>{const d=DEFS[type];if(!d||!d.size||(d.minAge||2)>AGE[me]||!canAfford(me,d.cost))return false;
      const free=vills.filter(u=>u.order.type!=='build'&&!busy.has(u.id)), crew=free.filter(u=>u.order.type==='idle').concat(free.filter(u=>u.order.type!=='idle')).slice(0,2);
      if(!crew.length)return false;
      for(let k=0;k<60;k++){const a=Math.random()*6.28,r=R(5,20),x=Math.round(tc.cx+Math.cos(a)*r),y=Math.round(tc.cy+Math.sin(a)*r);if(x<1||y<1||x>MAP-d.size-1||y>MAP-d.size-1)continue;
        if(canPlace(x,y,d.size,type)){selection=crew;PE_MPUI.place(type,x,y,d,false);selection=[];crew.forEach(u=>busy.add(u.id));return true}} return false};
    // put gatherers onto the resource the next purchase needs (gold for the age and the units, wood for the buildings, food for the rest)
    const steer=(kinds,max)=>{const r=resources.filter(q=>!q.dead&&q.amt>0&&kinds.indexOf(q.kind)>=0&&Math.hypot(q.gx-tc.cx,q.gy-tc.cy)<24).sort((a,b)=>Math.hypot(a.gx-tc.cx,a.gy-tc.cy)-Math.hypot(b.gx-tc.cx,b.gy-tc.cy))[0];
      if(!r)return; const v=vills.filter(u=>u.order.type==='gather'&&kinds.indexOf(u.order.kind)<0&&!busy.has(u.id)).slice(0,max);
      if(v.length)PE_MPUI.cmd('gather',{res:resources.indexOf(r),ids:v.map(u=>u.id)}); v.forEach(u=>busy.add(u.id))};
    const f=res[me].f;
    // villagers: grow to 12, then stop while the age is saved for. needCastle must NOT stop them: the six villagers this
    // used to leave could never fund the 375 wood and 155 gold the Stable, the Siege Workshop, the knight and the ram need.
    if(vills.length<12&&popOf(me)<popCap[me]-1&&!savingAge)tryQueue(tc,'vill');
    // age prerequisites first, so they get the free villagers: ageStatus needs a finished Barracks plus two of mill/woodyard/mine/market
    if(AGE[me]<3&&cnt('mill')<1)place('mill'); if(AGE[me]<3&&cnt('woodyard')<1)place('woodyard'); if(cnt('barracks')<1)place('barracks');
    if(savingAge&&canAfford(me,DEFS.age.cost))tryAge(tc);                  // tryQueue('age') refuses silently when 800f/200g are not there
    if(popOf(me)>=popCap[me]-3&&cnt('house')<10)place('house');   // 5 houses cap the seat at 30 pop, which blocks the ram's spawn slot
    if(AGE[me]>=3){if(cnt('siege')<1)place('siege'); if(cnt('stable')<1)place('stable'); if(cnt('castle')<1&&n%7===0)place('castle')}
    // farms last: 60 wood each, and the Castle Age needs that wood for the Stable and the Siege Workshop first
    if(!castleBuild&&cnt('farm')<6&&n%2===0)place('farm');
    // Roles, not a scramble: a group already at its target is left alone, so villagers stop bouncing between wood, gold and food.
    const on=kinds=>vills.filter(u=>u.order.type==='gather'&&kinds.indexOf(u.order.kind)>=0).length;
    const to=(kinds,target)=>{const cur=on(kinds); if(cur<target)steer(kinds,target-cur)};
    if(savingAge){to(['berry','boar','sheep','farm'],Math.max(3,Math.round(vills.length*0.5))); to(['gold'],Math.max(2,Math.round(vills.length*0.25)))}
    else if(castleBuild||needCastle){to(['tree'],Math.max(2,Math.round(vills.length*0.3))); to(['gold'],Math.max(2,Math.round(vills.length*0.2))); to(['berry','boar','sheep','farm'],Math.max(3,Math.round(vills.length*0.35)))}
    else{to(['berry','boar','sheep','farm'],Math.max(2,Math.round(vills.length*0.3))); to(['tree'],Math.max(2,Math.round(vills.length*0.3))); to(['gold'],2)}
    const rax=done('barracks')[0]; if(rax&&mil.length<30&&popOf(me)<popCap[me]&&!savingAge&&!needCastle)tryQueue(rax,n%2?'swords':'archer');
    // The ram comes first: it and the knight compete for gold, and knights queued ahead of it kept the 75 gold it needs out of reach.
    const sw=done('siege')[0]; if(sw&&siege.length<4&&popOf(me)<popCap[me])tryQueue(sw,DEFS.ram?'ram':'treb')
    const bl=done('stable')[0]; if(bl&&mil.length<30&&popOf(me)<popCap[me]&&(window.__botCastle.ram>0||mil.length<6))tryQueue(bl,'knight')
    // idle villagers gather what is scarce
    const idle=vills.filter(u=>u.order.type==='idle'&&!busy.has(u.id));
    if(idle.length){const want=(savingAge||(castleBuild||needCastle)&&f<300)?['berry','boar','sheep','farm']:['tree','berry','gold'];
      const r=resources.filter(q=>!q.dead&&q.amt>0&&want.indexOf(q.kind)>=0&&Math.hypot(q.gx-tc.cx,q.gy-tc.cy)<22).sort((a,b)=>Math.hypot(a.gx-tc.cx,a.gy-tc.cy)-Math.hypot(b.gx-tc.cx,b.gy-tc.cy))[0];
      if(r)PE_MPUI.cmd('gather',{res:resources.indexOf(r),ids:idle.map(u=>u.id)});idle.forEach(u=>busy.add(u.id))}
    // every 6 minutes the armies meet in the middle (never the Town Center: the match must not end)
    if(n%36===0&&mil.length){PE_MPUI.cmd('amove',{x:MAP/2+R(-3,3),y:MAP/2+R(-3,3),ids:mil.concat(siege).map(u=>u.id)})}
    if(n%36===18&&mil.length){PE_MPUI.cmd('move',{form:0,x:tc.cx+R(-4,4),y:tc.cy+R(-4,4),ids:mil.concat(siege).map(u=>u.id)},'home')}
  }; setInterval(()=>{try{window.__bot()}catch(e){window.__botErr=String(e)}},400);
})()"""

SAMPLE = """(()=>{const m=performance.memory||{};const s=PE_MPSTAT.snapshot();
  return {turn:PE_MP.turn(),simMin:Math.round(PE_MP.turn()*0.1/60),heap:m.usedJSHeapSize?Math.round(m.usedJSHeapSize/1048576):0,wasm:PE_MP.X?PE_MP.X.memory.buffer.byteLength:0,dom:document.getElementsByTagName('*').length,canvases:document.getElementsByTagName('canvas').length,
   units:units.length,blds:buildings.length,res:resources.length,arrows:arrows.length,parts:typeof parts!=='undefined'?parts.length:0,texts:typeof texts!=='undefined'?texts.length:0,corpses:typeof corpses!=='undefined'?corpses.length:0,
   toasts:document.getElementById('toasts')?document.getElementById('toasts').children.length:0,tick95:s.tick_p95,tickMax:s.tick_max,desync:!!PE_MP.desync,botErr:window.__botErr||null,pop:[popOf(0),popOf(1)],age:[AGE[0],AGE[1]],ticks:PE_MP.stats.ticks,stock:[res[0].w,res[0].f,res[0].g,res[0].s],
   net:(typeof PE_MPNET!=='undefined'&&PE_MPNET.S)?{state:PE_MPNET.S.state,why:PE_MPNET.S.why}:null,botCastle:window.__botCastle||null,
   ageWhy:buildings.some(function(b){return b.team===LT&&b.type==='tc'&&!b.dead})?ageStatus(LT).text:''}})()"""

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
                print(f"[sim {sm:4d} min wall {time.time()-t0:5.0f}s] host heap {hs['heap']} MB dom {hs['dom']} units {hs['units']} parts {hs['parts']} tick95 {hs['tick95']} | guest heap {gs['heap']} units {gs['units']} | hashes {n} bad {len(bad)} pop {hs['pop']} age {hs['age']}/{gs['age']} castle {hs['botCastle']}/{gs['botCastle']}", flush=True)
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
    # The soak claims the bots reach the Castle Age and field a knight and a ram, so prove it from the samples: a run that never
    # left the Feudal Age (the missing mill / wood yard kept ageStatus refusing) used to pass on the growth numbers alone.
    aged = any(max(s[who]["age"]) >= 3 for s in out["samples"] for who in ("host", "guest"))
    castle = {who: {k: max((s[who].get("botCastle") or {}).get(k, 0) for s in out["samples"]) for k in ("knight", "ram")} for who in ("host", "guest")}
    castle_ok = all(c["knight"] > 0 and c["ram"] > 0 for c in castle.values())
    out["age_reached"], out["castle_queues"] = aged, castle
    if not aged: print("FAIL: no sample shows the Castle Age (AGE>=3) on either side")
    if not castle_ok: print("FAIL: the Castle Age branch never queued both a knight and a ram (%s)" % json.dumps(castle))
    if out["samples"] and (not aged or not castle_ok):
        for who in ("host", "guest"):
            last = out["samples"][-1][who]
            print("LAST %s: age %s %s | stock %s | castle %s | botErr %s" % (who, last["age"], last.get("ageWhy"), last.get("stock"), last.get("botCastle"), last.get("botErr")))
    ok = not bad and not out["verdict"]["pages_errors"] and not fault and not out.get("stalled") and all(s["bad"] == 0 for s in out["samples"]) and len(out["samples"]) >= 2 and aged and castle_ok
    print("GROWTH FLAGS", bad); print("AGE SAMPLES host", [s["host"]["age"] for s in out["samples"]], "guest", [s["guest"]["age"] for s in out["samples"]], "CASTLE QUEUES", castle); print(json.dumps(out["verdict"], indent=0)[:1500])
    if a.out: Path(a.out).write_text(json.dumps(out))
    print("SOAK PASS" if ok else "SOAK FAIL"); return 0 if ok else 1

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--sim-minutes", type=float, default=30); ap.add_argument("--every", type=float, default=5); ap.add_argument("--browser", default="chromium")
    ap.add_argument("--turbo-ms", type=int, default=60); ap.add_argument("--wall-limit", type=float, default=90); ap.add_argument("--no-progress", type=float, default=180); ap.add_argument("--out", default="")
    sys.exit(run(ap.parse_args()))
