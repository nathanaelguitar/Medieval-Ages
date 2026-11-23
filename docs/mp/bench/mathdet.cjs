// usage: node mathdet.cjs run <engine> | compare ; engines: node chromium webkit firefox
const fs = require("fs"), path = require("path"), HOME = process.env.HOME;
const OUT = HOME + "/wt/rustbench/out"; fs.mkdirSync(OUT, { recursive: true });
const N = 400000;
const src = fs.readFileSync(path.join(__dirname, "mathgen.js"), "utf8");
function toB64(res) { const names = Object.keys(res); const parts = names.map(n => Buffer.from(res[n].buffer)); return { names, buf: Buffer.concat(parts) }; }
async function run(engine) {
  let res, ver;
  if (engine === "node") { eval(src); res = globalThis.MATHGEN.compute(N); ver = "node " + process.version + " V8 " + process.versions.v8; }
  else {
    const pw = require(HOME + "/node_modules/playwright");
    const exe = { webkit: HOME + "/.cache/ms-playwright/webkit-2311/pw_run.sh", chromium: HOME + "/.cache/ms-playwright/chromium_headless_shell-1228/chrome-linux/headless_shell", firefox: undefined }[engine];
    const b = await pw[engine].launch(exe ? { executablePath: exe } : {});
    const p = await b.newPage(); await p.setContent("<html></html>");
    await p.addScriptTag({ content: src });
    ver = engine + " " + b.version() + " | " + await p.evaluate(() => navigator.userAgent);
    const out = await p.evaluate((N) => { const r = MATHGEN.compute(N); const o = {}; for (const k of MATHGEN.FNS) { const u = new Uint8Array(r[k].buffer); let s = ""; for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode.apply(null, u.subarray(i, i + 8192)); o[k] = btoa(s); } return o; }, N);
    res = {}; for (const k of Object.keys(out)) { const bf = Buffer.from(out[k], "base64"); res[k] = new Float64Array(bf.buffer, bf.byteOffset, bf.length / 8); }
    await b.close();
  }
  for (const k of Object.keys(res)) fs.writeFileSync(`${OUT}/math_${engine}_${k}.bin`, Buffer.from(res[k].buffer, res[k].byteOffset, res[k].byteLength));
  fs.writeFileSync(`${OUT}/math_${engine}.txt`, ver);
  console.log("done", engine, ver);
}
function compare() {
  const engines = ["node", "chromium", "webkit", "firefox"].filter(e => fs.existsSync(`${OUT}/math_${e}.txt`));
  const names = ["sin", "cos", "tan", "atan2", "atan", "pow", "exp", "log", "sqrt", "hypot", "asin", "acos", "sinh", "cbrt", "log2", "expm1"];
  const ld = (e, k) => { const b = fs.readFileSync(`${OUT}/math_${e}_${k}.bin`); return new Float64Array(b.buffer, b.byteOffset, b.length / 8); };
  const rows = [];
  for (const k of names) {
    const base = ld("node", k);
    for (const e of engines) {
      if (e === "node") continue;
      const o = ld(e, k); let diff = 0, maxUlp = 0;
      const bb = new BigInt64Array(1), dd = new Float64Array(bb.buffer);
      for (let i = 0; i < base.length; i++) {
        if (Object.is(base[i], o[i]) || (base[i] !== base[i] && o[i] !== o[i])) continue;
        diff++; dd[0] = base[i]; const a = bb[0]; dd[0] = o[i]; const c = bb[0];
        const u = Number(a > c ? a - c : c - a); if (u > maxUlp) maxUlp = u;
      }
      rows.push({ fn: k, engine: e + " vs node", n: base.length, diff, pct: +(diff / base.length * 100).toFixed(3), maxUlp });
    }
  }
  console.log(JSON.stringify(rows)); fs.writeFileSync(`${OUT}/math_compare.json`, JSON.stringify(rows, null, 1));
}
(async () => { if (process.argv[2] === "run") await run(process.argv[3]); else compare(); })();
