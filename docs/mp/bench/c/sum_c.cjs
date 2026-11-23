const E=["node","chromium","webkit"];const D={};for(const e of E)D[e]=require("./c_"+e+".json");
const keys=[];for(const r of D.node.rows)keys.push(r.group+"|"+r.name+"|"+r.n);
console.log("group | name | n | node | chromium | webkit  (median ms)");
for(const k of keys){const v=E.map(e=>{const r=D[e].rows.find(x=>x.group+"|"+x.name+"|"+x.n===k);return r?(r.median_ms<0.1?r.median_ms.toFixed(5):r.median_ms.toFixed(3)):"-"});console.log(k.replace(/\|/g," | ")+" | "+v.join(" | "))}
for(const e of E){const v=D[e].env;console.log(e,D[e].version,JSON.stringify({cold:[v.coldCompileMs,v.coldInstantiateMs],warm:[v.warmCompileMs,v.warmInstantiateMs],batch:v.batchCompileInstantiateMs,simd:v.simdValid,gz:D[e].gzBytes,errSin:v.maxAbsErrSin,errAtan2:v.maxAbsErrAtan2}));console.log(" checks",D[e].checks.length,"failed",D[e].checks.filter(c=>!c.equal).length)}
for(const k of ["sin","cos","atan2","sqrt"])console.log(k,E.map(e=>e+":"+JSON.stringify(D[e].env.mathSums[k])).join(" "))
