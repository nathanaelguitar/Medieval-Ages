// cold/batch wasm compile+instantiate per engine, fresh browser each time (3 cold launches)
const fs=require("fs"),HOME=process.env.HOME,path=require("path");
const wasm=fs.readFileSync(path.join(__dirname,"blocks.wasm")).toString("base64");
(async()=>{const pw=require(HOME+"/node_modules/playwright");const out={};
for(const engine of ["chromium","webkit"]){const exe={webkit:HOME+"/.cache/ms-playwright/webkit-2311/pw_run.sh",chromium:HOME+"/.cache/ms-playwright/chromium_headless_shell-1228/chrome-linux/headless_shell"}[engine];
 const colds=[];let batch,ver;
 for(let i=0;i<3;i++){const b=await pw[engine].launch({executablePath:exe});const p=await b.newPage();await p.setContent("<html></html>");
  const r=await p.evaluate(async(w)=>{const by=Uint8Array.from(atob(w),c=>c.charCodeAt(0));const t0=performance.now();const m=await WebAssembly.compile(by);const t1=performance.now();await WebAssembly.instantiate(m,{});const t2=performance.now();
   let bt=null;{const a=performance.now();for(let k=0;k<200;k++){const mm=await WebAssembly.compile(by);await WebAssembly.instantiate(mm,{})}bt=(performance.now()-a)/200}
   const b0=performance.now();const m2=await WebAssembly.instantiate(by,{});const t3=performance.now();
   return {cold:t2-t0,compile:t1-t0,inst:t2-t1,coldCombinedAPI:t3-b0,batchPer:bt}},wasm);
  colds.push(r);ver=b.version();await b.close()}
 out[engine]={ver,runs:colds}}
console.log(JSON.stringify(out,null,1))})();
