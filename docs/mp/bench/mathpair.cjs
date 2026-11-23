const fs=require("fs");const O=process.env.HOME+"/wt/rustbench/out";
const E=["node","chromium","webkit","firefox"],F=["sin","cos","tan","atan2","pow","exp","log","hypot"];
const ld=(e,k)=>{const b=fs.readFileSync(O+"/math_"+e+"_"+k+".bin");return new Float64Array(b.buffer,b.byteOffset,b.length/8)};
const rows=[];for(const k of F){const d={};for(const e of E)d[e]=ld(e,k);for(let i=0;i<4;i++)for(let j=i+1;j<4;j++){let c=0;const a=d[E[i]],b=d[E[j]];for(let t=0;t<a.length;t++)if(!Object.is(a[t],b[t]))c++;rows.push(k+" "+E[i]+"/"+E[j]+" "+c)}}
console.log(rows.join("\n"))
