#!/usr/bin/env python3
"""Headless skirmish sim harness for the multiplayer prototype (docs/MULTIPLAYER_REALTIME_ARCH.md).

    python3 tests/mp/mp_harness.py bench  --browser webkit|chromium --units 100 --ticks 400 [--out docs/mp/bench_x.json]
    python3 tests/mp/mp_harness.py trace  --browser webkit --units 100 --ticks 600 --seed 7 --out run.json
    python3 tests/mp/mp_harness.py compare a.json b.json

A run loads the skirmish (file://), starts it, reseeds Math.random (mulberry32), pauses the frame loop, and drives update(STEP) with a
fixed step and a scripted command log (same log every run). Every `--every` ticks it records a quantised state hash (hq), an exact-bits
hash (hx), the RNG call counter, and (with --full) compact per-entity state so a divergence can be located to a tick/entity/field.
"""
import argparse, json, sys, time
from pathlib import Path

try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()

INIT = """
try{localStorage.setItem('pe_civ','spa');localStorage.setItem('pe_foe','fra');localStorage.setItem('pe_tutorial_done','1');}catch(_){}
window.PE_SKIP_INTRO=true;
(function(){ // seedable Math.random: the harness reseeds it right before the sim starts, and counts calls
  function mulberry(a){return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
  window.__rngN=0;let g=mulberry(12345);const real=Math.random.bind(Math);
  window.__sim=true;   // seeded while the world is built at load and during step(); the real Math.random otherwise (render, audio, loaders)
  window.__reseed=function(s){__rngN=0;g=mulberry(s)};
  Math.random=function(){if(__sim){__rngN++;return g()}return real()};
  addEventListener('DOMContentLoaded',()=>{__sim=false});
})();
"""

SCEN = r"""
window.__H = (function(){
  const dvb=new DataView(new ArrayBuffer(8));
  const STEP=__STEP__;
  function mix(h,v){return Math.imul(h^v,16777619)>>>0}
  function hashAll(exact){
    let h=2166136261>>>0;
    const f=exact?(x=>{dvb.setFloat64(0,x);h=mix(h,dvb.getInt32(0));h=mix(h,dvb.getInt32(4))}):(x=>{h=mix(h,Math.round(x*256)|0)});
    const s=str=>{for(let i=0;i<str.length;i++)h=mix(h,str.charCodeAt(i))};
    for(const u of units){h=mix(h,u.id);h=mix(h,u.team);s(u.type);f(u.x);f(u.y);f(u.hp);f(u.cd);s(u.order.type);h=mix(h,u.dead?1:0);f(u.carry||0);h=mix(h,u.garrisoned?1:0)}
    h=mix(h,0xB1D);
    for(const b of buildings){h=mix(h,b.id);h=mix(h,b.team);s(b.type);f(b.hp);f(b.progress||0);h=mix(h,b.done?1:0);h=mix(h,b.queue.length);if(b.queue[0])f(b.queue[0].t);f(b.cd||0)}
    h=mix(h,0x4E5);
    for(let i=0;i<resources.length;i++){f(resources[i].amt||0);h=mix(h,resources[i].dead?1:0)}
    for(const t of[0,1]){f(res[t].w);f(res[t].f);f(res[t].g);f(res[t].s);h=mix(h,popCap[t]);h=mix(h,AGE[t])}
    f(time);h=mix(h,uid);h=mix(h,arrows.length);for(const a of arrows){f(a.x);f(a.y);f(a.dmg||0)}
    return h>>>0}
  function full(){return {u:units.map(u=>[u.id,u.team,u.type,u.x,u.y,u.hp,u.cd,u.order.type,u.carry||0,u.path?u.path.length:-1,u.pi,u.stuck]),
    b:buildings.map(b=>[b.id,b.type,b.hp,b.progress||0,b.queue.length,b.queue[0]?b.queue[0].t:0,b.cd||0]),
    r:resources.filter(r=>r.amt!==undefined).map((r,i)=>[i,r.amt]).filter((_,i)=>i%1===0), s:[res[0].w,res[0].f,res[0].g,res[0].s,res[1].w,res[1].f,res[1].g,res[1].s],
    a:arrows.map(a=>[a.x,a.y])}}
  const WORLD={};
  function setupScenario(N,seed,ai){
    paused=true;
    // scripted army: N units split over the two teams on the middle of the map, a few villagers, both start in the Castle Age
    document.getElementById('startBtn').click();
  }
  function spawn(N){
    const types=['swords','archer','pike','swords','archer','knight'];
    let k=0,per=Math.floor(N/2);
    for(let team=0;team<2;team++){
      const bx=team?34:20, by=team?20:34;
      for(let i=0;i<per;i++){
        const col=i%12,row=Math.floor(i/12);
        const x=bx+(col-6)*0.8+(team?0:0.4), y=by+row*0.8*(team?1:-1);
        const type=(i%7===0)?'vill':types[i%types.length];
        mkUnit(team,type,x,y)}}
    popCap[0]=popCap[1]=1000;
  }
  // one scripted command log, identical every run: [tick, team, fn]
  function cmds(tick){
    const mine=t=>units.filter(u=>u.team===t&&!u.dead&&u.type!=='vill');
    if(tick===1){for(const t of[0,1]){const foe=buildings.find(b=>b.team===1-t&&b.type==='tc');
      for(const u of mine(t)){u.order={type:'amove',x:foe.cx,y:foe.cy,tgt:null};u.path=null;u.nT=0;setPath(u,foe.cx,foe.cy)}}}
    if(tick===1){for(const u of units.filter(u=>u.type==='vill'&&!u.dead)){const tc=buildings.find(b=>b.team===u.team&&b.type==='tc');const r=findResByKind(['tree','berry'],tc.cx,tc.cy,20);if(r)setGather(u,r)}}
    if(tick===120){const ms=mine(0).slice(0,Math.floor(mine(0).length/3));orderMove(ms,14,38)}
    if(tick===200){const tc=buildings.find(b=>b.team===0&&b.type==='tc');res[0].f+=500;res[0].w+=500;for(let i=0;i<3;i++)tryQueue(tc,'vill')}
    if(tick===260){const tc=buildings.find(b=>b.team===0&&b.type==='tc');const v=units.find(u=>u.team===0&&u.type==='vill'&&!u.dead);
      if(v){res[0].w+=300;const bb=mkBuilding(0,'house',tc.tx+4,tc.ty-5,false,DEFS.house.cost);assignBuild(v,bb)}}
    if(tick===330){for(const u of mine(0)){u.order={type:'amove',x:40,y:14,tgt:null};u.path=null;u.nT=0;setPath(u,40,14)}}
  }
  let MPMODE=false;
  function step(tick){
    if(MPMODE){PE_MP.sim(()=>{cmds(tick);time+=STEP;update(STEP)});return}   // deterministic Math.* (mp-core wasm) + mpRand, only inside the step
    __sim=true;try{cmds(tick);time+=STEP;update(STEP)}finally{__sim=false}}
  function useMP(seed){MPMODE=true;return PE_MP.load().then(()=>{PE_MP.X.mp_rng_seed(seed>>>0,0);LV=Object.assign({},LV,{gather:1,econ:0})})}
  return {hashAll,full,step,spawn,setupScenario,cmds,STEP,useMP,mp:()=>MPMODE};
})();
"""

def open_page(ctx, step):
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: None if "EncodingError" in str(e) else errs.append(str(e)))
    page.add_init_script(INIT)
    page.goto(URL)
    page.wait_for_timeout(2500)
    page.evaluate(SCEN.replace("__STEP__", repr(step)))
    return page, errs

def start(page, units, seed):  # noqa
    page.evaluate("__H.setupScenario(0,%d)" % seed)
    page.wait_for_function("started===true", timeout=90000)
    page.evaluate("(()=>{paused=true;advanceAge(0);advanceAge(1);res[0]={w:300,f:300,g:300,s:300};res[1]={w:300,f:300,g:300,s:300};__reseed(%d);__sim=true;try{__H.spawn(%d)}finally{__sim=false}})()" % (seed, units))

def run(args):
    out = {"browser": args.browser, "units": args.units, "ticks": args.ticks, "seed": args.seed, "step": args.step, "every": args.every, "recs": []}
    with sync_playwright() as pw:
        br = getattr(pw, args.browser).launch()
        ctx = br.new_context(viewport={"width": 390 if args.vary else 1100, "height": 844 if args.vary else 620})
        page, errs = open_page(ctx, args.step)
        if args.vary: page.evaluate("(()=>{zoom=2.3;camX+=500;selection=units.filter(u=>u.team===1).slice(0,5);muted=true;setDesk(!DESK)})()")
        start(page, args.units, args.seed)
        if args.mp: page.evaluate("__H.useMP(%d)" % args.seed)
        out["mp"] = bool(args.mp)
        out["tick0"] = page.evaluate("[__H.hashAll(false),__H.hashAll(true),units.length]")
        js = """(([a,b,every,full,bench])=>{const R=[];const ms=[];
          for(let t=a;t<b;t++){const t0=performance.now();__H.step(t);const d=performance.now()-t0;if(bench)ms.push(d);
            if((t+1)%every===0)R.push([t+1,__H.hashAll(false),__H.hashAll(true),(window.PE_MP&&PE_MP.X&&__H.mp())?PE_MP.X.mp_rng_calls():__rngN,units.length,full?__H.full():null])}
          return {R,ms}})"""
        res = page.evaluate(js, [0, args.ticks, args.every, args.full, args.cmd == "bench"])
        out["recs"] = res["R"]
        out["ms"] = res["ms"]
        out["errors"] = errs[:5]
        out["ua"] = page.evaluate("navigator.userAgent")
        out["final"] = page.evaluate("({units:units.length,blds:buildings.length,t:time,mil:[0,1].map(t=>units.filter(u=>u.team===t&&u.type!=='vill').length)})")
        br.close()
    return out

def pct(a, p):
    a = sorted(a); return a[min(len(a) - 1, int(len(a) * p))] if a else None

def compare(fa, fb):
    A, B = json.load(open(fa)), json.load(open(fb))
    print(f"A: {A['browser']} B: {B['browser']} units={A['units']} ticks={A['ticks']} seed={A['seed']}")
    print("tick0 hashes:", A["tick0"], B["tick0"])
    first_q = first_x = None
    for ra, rb in zip(A["recs"], B["recs"]):
        if first_x is None and ra[2] != rb[2]: first_x = ra[0]
        if first_q is None and ra[1] != rb[1]: first_q = ra[0]
    n = len(A["recs"])
    print(f"records={n}; first exact-bits divergence at tick {first_x}; first quantised(1/256) divergence at tick {first_q}")
    print("rng calls equal at end:", A["recs"][-1][3] == B["recs"][-1][3], A["recs"][-1][3], B["recs"][-1][3])
    t = first_q if first_q is not None else first_x
    if t is not None and A["recs"][0][5] is not None:
        ia = next(i for i, r in enumerate(A["recs"]) if r[0] == t)
        for ent, key in (("u", "units"), ("b", "buildings"), ("r", "res"), ("s", "stock")):
            ea, eb = A["recs"][ia][5][ent], B["recs"][ia][5][ent]
            bad = [(x, y) for x, y in zip(ea, eb) if x != y]
            print(f"  tick {t}: {len(bad)} of {len(ea)}/{len(eb)} {key} differ", "e.g. " + json.dumps(bad[:2]) if bad else "")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["bench", "trace", "compare"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--browser", default="webkit"); ap.add_argument("--units", type=int, default=100)
    ap.add_argument("--ticks", type=int, default=400); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--step", type=float, default=0.05); ap.add_argument("--every", type=int, default=10)
    ap.add_argument("--full", action="store_true"); ap.add_argument("--vary", action="store_true"); ap.add_argument("--mp", action="store_true"); ap.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "compare": return compare(*a.files)
    o = run(a)
    ms = o.pop("ms")
    if ms:
        o["bench"] = {"p50": pct(ms, .5), "p95": pct(ms, .95), "p99": pct(ms, .99), "max": max(ms), "mean": sum(ms) / len(ms), "n": len(ms)}
        print("update() ms", {k: round(v, 3) for k, v in o["bench"].items()}, o["final"])
    if a.out:
        Path(a.out).write_text(json.dumps(o))
    print("tick0", o["tick0"], "last", o["recs"][-1][:5] if o["recs"] else None, "errors", o["errors"])

if __name__ == "__main__":
    main()
