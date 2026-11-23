#!/usr/bin/env python3
"""Which Math.* functions give bit-different results in JavaScriptCore (WebKit) vs V8 (Chromium)? Runs the same 200k deterministic inputs through
each function in both engines and reports, per function, the count of bit-differing results and the max ulp distance.
    python3 tests/mp/mp_math_probe.py > docs/mp/math_probe.txt"""
import json, sys
from playwright.sync_api import sync_playwright
JS = r"""(()=>{
 function mulberry(a){return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
 const r=mulberry(99),N=200000,xs=[],ys=[];
 for(let i=0;i<N;i++){xs.push((r()-0.5)*100);ys.push((r()-0.5)*100)}
 const fns={
  sqrt:(x)=>Math.sqrt(Math.abs(x)),hypot2:(x,y)=>Math.hypot(x,y),sin:(x)=>Math.sin(x),cos:(x)=>Math.cos(x),tan:(x)=>Math.tan(x),atan2:(x,y)=>Math.atan2(y,x),atan:(x)=>Math.atan(x),
  pow:(x,y)=>Math.pow(Math.abs(x)+0.01,y/20),exp:(x)=>Math.exp(x/10),log:(x)=>Math.log(Math.abs(x)+0.01),
  sin_small:(x)=>Math.sin(x/100),cos_small:(x)=>Math.cos(x/100),sinh:(x)=>Math.sinh(x/10),cbrt:(x)=>Math.cbrt(x),
  mul_add:(x,y)=>x*y+x/3,floor_round:(x)=>Math.round(x*7.77)/7.77,
  hypot_dist:(x,y)=>Math.hypot(x*0.01,y*0.01)*57.3};
 const dv=new DataView(new ArrayBuffer(8)),out={};
 for(const k in fns){const a=[];for(let i=0;i<N;i++){dv.setFloat64(0,fns[k](xs[i],ys[i]));a.push(dv.getInt32(0)+':'+dv.getInt32(4))}out[k]=a}
 return out})()"""
res = {}
with sync_playwright() as pw:
    for b in ("webkit", "chromium"):
        br = getattr(pw, b).launch(); pg = br.new_page(); pg.set_content("<html></html>"); res[b] = pg.evaluate(JS); br.close()
print(f"{'function':14s} differing/200000   max_ulp")
for k in res["webkit"]:
    a, b = res["webkit"][k], res["chromium"][k]
    diff = 0; mx = 0
    for x, y in zip(a, b):
        if x != y:
            diff += 1
            def tobits(s):
                hi, lo = map(int, s.split(':')); return ((hi & 0xffffffff) << 32) | (lo & 0xffffffff)
            d = abs(tobits(x) - tobits(y)); mx = max(mx, d)
    print(f"{k:14s} {diff:8d}        {mx}")
