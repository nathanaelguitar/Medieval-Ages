// usage: node run_c.cjs <node|chromium|webkit|firefox> [quick]  -> prints JSON, writes ~/wt/rustbench/out/c_<engine>.json
const fs = require("fs"), path = require("path"), HOME = process.env.HOME;
const wasmBytes = fs.readFileSync(path.join(__dirname, "blocks.wasm")), simdBytes = fs.readFileSync(path.join(__dirname, "blocks_simd.wasm"));
const src = fs.readFileSync(path.join(__dirname, "bench_c.js"), "utf8");
const engine = process.argv[2] || "node", quick = process.argv[3] === "quick";
(async () => {
  let res, ver;
  if (engine === "node") { eval(src); ver = "node " + process.version + " V8 " + process.versions.v8; res = await globalThis.BENCH_C.run({ wasmBytes, simdBytes, quick }); }
  else {
    const pw = require(HOME + "/node_modules/playwright");
    const exe = { webkit: HOME + "/.cache/ms-playwright/webkit-2311/pw_run.sh", chromium: HOME + "/.cache/ms-playwright/chromium_headless_shell-1228/chrome-linux/headless_shell" }[engine];
    const b = await pw[engine].launch(exe ? { executablePath: exe } : {});
    const p = await b.newPage(); await p.setContent("<html></html>");
    await p.addScriptTag({ content: src });
    ver = engine + " " + b.version();
    res = await p.evaluate(async ({ w, s, quick }) => { const u = (b64) => Uint8Array.from(atob(b64), c => c.charCodeAt(0)); return await BENCH_C.run({ wasmBytes: u(w), simdBytes: u(s), quick }); }, { w: wasmBytes.toString("base64"), s: simdBytes.toString("base64"), quick });
    await b.close();
  }
  res.engine = engine; res.version = ver; res.gzBytes = require("zlib").gzipSync(wasmBytes, { level: 9 }).length;
  fs.mkdirSync(HOME + "/wt/rustbench/out", { recursive: true });
  fs.writeFileSync(HOME + "/wt/rustbench/out/c_" + engine + (quick ? "_quick" : "") + ".json", JSON.stringify(res, null, 1));
  console.log(engine, "checks failed:", res.checks.filter(c => !c.equal).map(c => c.name + " " + c.a + " vs " + c.b).join("; ") || "none", "| env", JSON.stringify(res.env).slice(0, 400));
})();
