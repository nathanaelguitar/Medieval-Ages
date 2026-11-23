#!/usr/bin/env python3
"""Deterministic replays + the divergence finder (docs/MULTIPLAYER_REALTIME_ARCH.md, "porting ledger").

    python3 tests/mp/mp_replay.py record  --browser webkit --units 100 --ticks 600 --seed 7 --out tests/mp/replays/skirmish_100.json
    python3 tests/mp/mp_replay.py verify  tests/mp/replays/skirmish_100.json --browser chromium      (fails on any hash mismatch)
    python3 tests/mp/mp_replay.py diverge tests/mp/replays/skirmish_100.json --a webkit --b chromium [--native]   (first differing tick, subsystem, entity, field)

Replay file (format "mp-replay-1"): seed, units, step, ticks, cmds = [[tick, seat, type, [int args]]...] exactly as PE_MP.apply receives them (the ordered
command stream of a match), and per-tick subsystem hashes sub[tick] = [pos, hp, bld, eco, rng] (32-bit each). A replay reproduces the same hash sequence
in WebKit and Chromium (mp-core math), or it is a bug. --native replays WITHOUT the mp-core math (the engine's own Math.*) to show where an engine diverges."""
import argparse, json, random, sys
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=sys.stderr)
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent))
import mp_harness as H

PAGE_JS = r"""
window.__RP = (function(){
  function mix(h,v){return Math.imul(h^v,16777619)>>>0}
  const dv=new DataView(new ArrayBuffer(8));
  function F(h,x){dv.setFloat64(0,x);h=mix(h,dv.getInt32(0));return mix(h,dv.getInt32(4))}
  function S(h,s){for(let i=0;i<s.length;i++)h=mix(h,s.charCodeAt(i));return h}
  function sub(){   // [positions, hp+cooldowns, buildings, economy, rng/clock]
    let p=2166136261>>>0,q=p,b=p,e=p,r=p;
    for(const u of units){p=mix(p,u.id);p=F(p,u.x);p=F(p,u.y);q=F(q,u.hp);q=F(q,u.cd);q=mix(q,u.dead?1:0);q=S(q,u.order.type);q=F(q,u.carry||0)}
    for(const x of buildings){b=mix(b,x.id);b=F(b,x.hp);b=F(b,x.progress||0);b=mix(b,x.done?1:0);b=mix(b,x.queue.length);b=F(b,x.queue[0]?x.queue[0].t:0);b=F(b,x.cd||0)}
    for(const x of resources){e=F(e,x.amt||0);e=mix(e,x.dead?1:0)}
    for(const t of[0,1]){e=F(e,res[t].w);e=F(e,res[t].f);e=F(e,res[t].g);e=F(e,res[t].s);e=mix(e,popCap[t]);e=mix(e,AGE[t])}
    r=F(r,time);r=mix(r,uid);r=mix(r,arrows.length);for(const a of arrows){r=F(r,a.x);r=F(r,a.y)}
    r=mix(r,(PE_MP.X&&MPON)?PE_MP.X.mp_rng_calls():0);
    return [p,q,b,e,r]}
  function full(){return {u:units.map(u=>[u.id,u.team,u.type,u.x,u.y,u.hp,u.cd,u.order.type,u.carry||0,u.path?u.path.length:-1,u.pi,u.stuck,u.dead?1:0]),
    b:buildings.map(b=>[b.id,b.type,b.hp,b.progress||0,b.queue.length,b.queue[0]?b.queue[0].t:0,b.cd||0]),
    r:resources.map((r,i)=>[i,r.amt||0,r.dead?1:0]).filter(x=>x[1]!==0||x[2]),s:[0,1].map(t=>[res[t].w,res[t].f,res[t].g,res[t].s,popCap[t],AGE[t]]),a:arrows.map(a=>[a.x,a.y]),clock:[time,uid]}}
  let MPON=false;
  const FIELDS={u:['id','team','type','x','y','hp','cd','order','carry','pathlen','pi','stuck','dead'],b:['id','type','hp','progress','queue','q0t','cd'],r:['i','amt','dead']};
  // a scripted match: both seats issue a mix of commands from a JS PRNG kept OUT of the sim (it only picks which command; the sim's own numbers are untouched)
  function genCmds(tick,R,out){
    if(tick%8!==3)return;
    const seat=(tick/8|0)%2,team=seat,pick=a=>a[(R()*a.length)|0];
    const my=units.filter(u=>u.team===team&&!u.dead&&!u.garrisoned),mil=my.filter(u=>u.type!=='vill'),vil=my.filter(u=>u.type==='vill'),blds=buildings.filter(b=>b.team===team&&!b.dead&&b.done);
    const foeTc=buildings.find(b=>b.team===1-team&&b.type==='tc'&&!b.dead);const grp=(l,n)=>l.slice(0,Math.min(n,l.length)).map(u=>u.id);
    const k=(R()*14)|0,c=(nm,p)=>{const e=PE_MP.encode(nm,p);out.push([tick,seat,e.type,e.args])};
    const sh=a=>{a=a.slice();for(let i=a.length-1;i>0;i--){const j=(R()*(i+1))|0;[a[i],a[j]]=[a[j],a[i]]}return a};
    if(k<3&&mil.length)c('move',{ids:grp(sh(mil),12),x:6+R()*44,y:6+R()*44,form:(R()*3)|0});
    else if(k<5&&mil.length&&foeTc)c('amove',{ids:grp(sh(mil),16),x:foeTc.cx+(R()-.5)*6,y:foeTc.cy+(R()-.5)*6});
    else if(k<6&&mil.length){const foes=units.filter(u=>u.team===1-team&&!u.dead);if(foes.length)c('attack',{ids:grp(sh(mil),10),target:pick(foes).id})}
    else if(k<8&&vil.length){const rs=resources.map((r,i)=>[r,i]).filter(x=>!x[0].dead&&x[0].amt>0&&['tree','berry','gold','stone'].includes(x[0].kind));if(rs.length)c('gather',{ids:grp(sh(vil),6),res:pick(rs)[1]})}
    else if(k<10){const tc=blds.find(b=>b.type==='tc');if(tc)c('queue',{bld:tc.id,type:pick(['vill','vill','vill'])})}
    else if(k<11&&vil.length){const tc=blds.find(b=>b.type==='tc');if(tc)c('build',{type:pick(['house','barracks','mill','woodyard']),tx:tc.tx+((R()*16)|0)-8,ty:tc.ty+((R()*16)|0)-8,ids:grp(vil,3)})}
    else if(k<12&&mil.length)c('stance',{ids:grp(mil,20),stance:pick(['def','agg','stand'])});
    else if(k<13){const bx=blds.find(b=>b.type==='barracks');if(bx)c('queue',{bld:bx.id,type:pick(['swords','archer','pike'])});else{const tc=blds.find(b=>b.type==='tc');if(tc)c('age',{bld:tc.id})}}
    else if(blds.length)c('rally',{bids:[pick(blds).id],x:10+R()*30,y:10+R()*30});
  }
  function mulberry(a){return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
  function init(seed,units_,mp){
    MPON=mp;
    return PE_MP.load().then(()=>{PE_MP.on=true;   // the sim gates (no AI, no sprite-load wait, audio RNG apart) are the multiplayer ones in both modes

      paused=true;advanceAge(0);advanceAge(1);res[0]={w:5000,f:5000,g:3000,s:3000};res[1]={w:5000,f:5000,g:3000,s:3000};
      __reseed(seed);__sim=true;try{__H.spawn(units_)}finally{__sim=false}
      if(mp){PE_MP.X.mp_rng_seed(seed>>>0,0);LV=Object.assign({},LV,{gather:1,econ:0})}})}
  // run ticks [0,upto): cmds = replay cmd list (apply) or null (generate + record into out)
  function run(rep,upto,gen,wantAt){
    const cmdsAt={};if(rep.cmds)for(const c of rep.cmds)(cmdsAt[c[0]]||(cmdsAt[c[0]]=[])).push(c);
    const out=[],subs=[],R=mulberry(rep.seed*7919+1);let state=null;
    const stepFn=()=>{
      for(let t=0;t<upto;t++){
        if(gen)genCmds(t,R,out);
        for(const c of (gen?out.filter(o=>o[0]===t):(cmdsAt[t]||[])))PE_MP.apply({seat:c[1],type:c[2],id:0,args:c[3]});
        time+=rep.step;update(rep.step);subs.push(sub());
        if(wantAt===t+1)state=full();
      }};
    if(MPON)PE_MP.sim(stepFn);else{__sim=true;try{stepFn()}finally{__sim=false}}
    return {cmds:out,sub:subs,state}}
  return {init,run,sub,full,FIELDS}})();
"""

def launch(pw, bn):
    br = getattr(pw, bn).launch(); ctx = br.new_context(viewport={"width": 1100, "height": 620}); page, errs = H.open_page(ctx, 0.05)
    return br, page, errs

def play(pw, bn, rep, gen=False, upto=None, want=None, mp=True):
    br, page, errs = launch(pw, bn)
    try:
        page.evaluate("window.__reseed=window.__reseed")
        page.evaluate("__H.setupScenario(0,%d)" % rep["seed"]); page.wait_for_function("started===true", timeout=90000)
        page.evaluate(PAGE_JS)
        page.evaluate("([s,u,m])=>__RP.init(s,u,m)", [rep["seed"], rep["units"], mp])
        r = page.evaluate("([rep,upto,gen,want])=>__RP.run(rep,upto,gen,want)", [rep, upto or rep["ticks"], gen, want])
        r["errors"] = errs[:3]
        return r
    finally:
        br.close()

def cmd_record(a):
    rep = {"format": "mp-replay-1", "seed": a.seed, "units": a.units, "step": 0.05, "ticks": a.ticks, "cmds": []}
    with sync_playwright() as pw:
        r = play(pw, a.browser, rep, gen=True)
    rep["cmds"] = r["cmds"]; rep["sub"] = r["sub"]; rep["recorded_on"] = a.browser
    Path(a.out).write_text(json.dumps(rep, separators=(",", ":")))
    print(f"recorded {len(rep['cmds'])} commands, {rep['ticks']} ticks -> {a.out} ({Path(a.out).stat().st_size} bytes); final sub {rep['sub'][-1]}")

NAMES = ["positions", "hp+cooldowns", "buildings", "economy", "rng+clock"]

def first_diff(A, B):
    for t, (x, y) in enumerate(zip(A, B)):
        if x != y: return t + 1, [NAMES[i] for i in range(5) if x[i] != y[i]]
    return None, []

def cmd_verify(a):
    rep = json.loads(Path(a.replay).read_text()); fails = 0
    with sync_playwright() as pw:
        for bn in a.browser.split(","):
            r = play(pw, bn, rep, mp=not a.native)
            t, what = first_diff(rep["sub"], r["sub"])
            ok = t is None and not r["errors"]
            print(("PASS" if ok else "FAIL") + f" replay {Path(a.replay).name} on {bn}: {len(r['sub'])} ticks" + ("" if ok else f", first mismatch at tick {t} in {what}, errors {r['errors']}"))
            fails += 0 if ok else 1
    sys.exit(1 if fails else 0)

def diff_state(sa, sb):
    out = []
    for key, fields in (("u", "u"), ("b", "b"), ("r", "r")):
        A, B = {x[0]: x for x in sa[key]}, {x[0]: x for x in sb[key]}
        for k in A:
            if k not in B: out.append((key, k, "missing in B", None, None)); continue
            for i, (x, y) in enumerate(zip(A[k], B[k])):
                if x != y: out.append((key, k, PAGE_FIELDS[key][i], x, y)); break
        for k in B:
            if k not in A: out.append((key, k, "missing in A", None, None))
    if sa["s"] != sb["s"]: out.append(("stock", 0, "res/popCap/age", sa["s"], sb["s"]))
    if sa["clock"] != sb["clock"]: out.append(("clock", 0, "time/uid", sa["clock"], sb["clock"]))
    return out

PAGE_FIELDS = {"u": ['id', 'team', 'type', 'x', 'y', 'hp', 'cd', 'order', 'carry', 'pathlen', 'pi', 'stuck', 'dead'], "b": ['id', 'type', 'hp', 'progress', 'queue', 'q0t', 'cd'], "r": ['i', 'amt', 'dead']}

def cmd_diverge(a):
    rep = json.loads(Path(a.replay).read_text())
    with sync_playwright() as pw:
        ra = play(pw, a.a, rep, mp=not a.native); rb = play(pw, a.b, rep, mp=not a.native)
        t, what = first_diff(ra["sub"], rb["sub"])
        print(f"{a.a} vs {a.b} ({'native Math' if a.native else 'mp-core math'}): " + ("no divergence in %d ticks" % len(ra["sub"]) if t is None else f"first divergence at tick {t} in subsystem(s) {what}"))
        if t is None: return
        sa = play(pw, a.a, rep, upto=t, want=t, mp=not a.native)["state"]; sb = play(pw, a.b, rep, upto=t, want=t, mp=not a.native)["state"]
        d = diff_state(sa, sb)
        print(f"{len(d)} fields differ at tick {t}; first 8:")
        for e in d[:8]: print("  ", e)
        cmds_t = [c for c in rep["cmds"] if c[0] == t - 1 or c[0] == t]
        print("commands applied at that tick:", cmds_t[:4])

def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="c", required=True)
    r = sp.add_parser("record"); r.add_argument("--browser", default="webkit"); r.add_argument("--units", type=int, default=100); r.add_argument("--ticks", type=int, default=600); r.add_argument("--seed", type=int, default=7); r.add_argument("--out", required=True); r.set_defaults(f=cmd_record)
    v = sp.add_parser("verify"); v.add_argument("replay"); v.add_argument("--browser", default="webkit,chromium"); v.add_argument("--native", action="store_true"); v.set_defaults(f=cmd_verify)
    d = sp.add_parser("diverge"); d.add_argument("replay"); d.add_argument("--a", default="webkit"); d.add_argument("--b", default="chromium"); d.add_argument("--native", action="store_true"); d.set_defaults(f=cmd_diverge)
    a = ap.parse_args(); a.f(a)

if __name__ == "__main__":
    main()
