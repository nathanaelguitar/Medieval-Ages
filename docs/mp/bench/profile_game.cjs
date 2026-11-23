// Headless profile of the REAL game sim at N units. usage: node profile_game.cjs <chromium|webkit> <outfile.json> [Ns...]
const pw = require("/home/nathanaelguitar/node_modules/playwright");
const fs = require("fs");
const which = process.argv[2] || "chromium";
const out = process.argv[3] || `prof_${which}.json`;
const Ns = process.argv.slice(4).map(Number);
const NS = Ns.length ? Ns : [100, 300, 600, 1000];
const HOME = process.env.HOME;
const exe = which === "webkit" ? HOME + "/.cache/ms-playwright/webkit-2311/pw_run.sh"
  : HOME + "/.cache/ms-playwright/chromium_headless_shell-1228/chrome-linux/headless_shell";
const URL = "file://" + (process.env.GAME || HOME + "/wt/rustbench/src/ios/WebGame/index.html") + "#sandbox=fra";

const PAGE_SETUP = (N) => {
  // seeded Math.random so every engine sees the same scenario
  let s = 12345; Math.random = () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  if (!paused) setPaused(true, true);
  units.length = 0; arrows.length = 0; parts.length = 0;
  const types = ["swords", "swords", "swords", "swords", "archer", "archer", "pike", "knight"];
  const tiles0 = [], tiles1 = [];
  for (let y = 3; y < MAP - 3; y++) for (let x = 3; x < MAP - 3; x++) { if (!passable(x, y, 0)) continue; (x < MAP / 2 - 2 ? tiles0 : tiles1).push([x, y]); }
  const per = Math.floor(N / 2);
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
  for (let team = 0; team < 2; team++) {
    const tl = team ? tiles1 : tiles0;
    for (let i = 0; i < per; i++) {
      const t = pick(tl), ty = types[i % types.length];
      const u = mkUnit(team, ty, t[0] + 0.2 + Math.random() * 0.6, t[1] + 0.2 + Math.random() * 0.6);
      u.hp = u.maxhp = 1e6;
      const tx = team ? 8 : MAP - 8, tyy = MAP / 2 + (Math.random() - 0.5) * 20;
      u.order = { type: "amove", x: tx, y: tyy, tgt: null }; u.path = null; u.nT = 0; setPath(u, tx, tyy);
    }
  }
  // cheap counters (no timing in the hot wrappers: performance.now is coarse)
  window.__cnt = { acquire: 0, findPath: 0, updArrow: 0, damage: 0, spawnArrow: 0, combat: 0 };
  if (!window.__wrapped) {
    window.__wrapped = true;
    window.__orig = { acquire: window.acquire, findPath: window.findPath, separation: window.separation };
    for (const n of Object.keys(window.__cnt)) { const f = window[n]; window[n] = function () { window.__cnt[n]++; return f.apply(this, arguments); }; }
    const sep = window.separation; window.separation = function () { const a = performance.now(); sep(); window.__sepT = performance.now() - a; };
  }
  window.__DT = 1 / 30;
  return units.length;
};

const PAGE_MEASURE = ({ warm, ticks }) => {
  const dt = window.__DT, tot = [], sep = [];
  for (let i = 0; i < warm; i++) { time += dt; update(dt); }
  for (const k in __cnt) __cnt[k] = 0;
  for (let i = 0; i < ticks; i++) { time += dt; const a = performance.now(); update(dt); tot.push(performance.now() - a); sep.push(window.__sepT || 0); }
  const cnt = {}; for (const k in __cnt) cnt[k] = __cnt[k] / ticks;
  // aggregate micro-benches of the real functions on the live state
  const bench = (f, reps) => { const a = performance.now(); for (let r = 0; r < reps; r++) f(); return (performance.now() - a) / reps; };
  const aliveU = units.filter(u => !u.dead);
  const acqAll = bench(() => { for (const u of aliveU) __orig.acquire(u, 4.2); }, 10);       // one acquire per unit
  const oldCnt = { ...__cnt };
  let rs = 99; const rr = () => (rs = (rs * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff;
  const pairs = []; for (let i = 0; i < 100; i++) { const a = [Math.floor(rr() * 50) + 2, Math.floor(rr() * 50) + 2], b = [Math.floor(rr() * 50) + 2, Math.floor(rr() * 50) + 2]; if (passable(a[0], a[1], 0) && passable(b[0], b[1], 0)) pairs.push([a, b]); }
  const fpAll = bench(() => { for (const [a, b] of pairs) __orig.findPath(a[0], a[1], b[0], b[1], 0); }, 5) / Math.max(1, pairs.length);
  const uiCost = bench(() => { refreshPanel(); updHUD(); }, 20);
  // batch timing (fine resolution even with a 1 ms timer) and ablation of separation()
  const batchTicks = (k) => { const a = performance.now(); for (let i = 0; i < k; i++) { time += dt; update(dt); } return (performance.now() - a) / k; };
  const batchFull = []; for (let r = 0; r < 5; r++) batchFull.push(batchTicks(20));
  const sepSaved = window.separation; window.separation = function () { };
  const batchNoSep = []; for (let r = 0; r < 5; r++) batchNoSep.push(batchTicks(20));
  window.separation = sepSaved;
  const med = (a) => [...a].sort((x, y) => x - y)[a.length >> 1];
  const stat = (a) => { const s = [...a].sort((x, y) => x - y); const q = p => s[Math.min(s.length - 1, Math.floor(p * s.length))]; return { mean: a.reduce((x, y) => x + y, 0) / a.length, p50: q(.5), p95: q(.95), max: s[s.length - 1] }; };
  // render cost
  const rend = []; for (let i = 0; i < 60; i++) { const a = performance.now(); render(); rend.push(performance.now() - a); }
  return { batchTickMs: med(batchFull), batchTickNoSepMs: med(batchNoSep), units: units.length, update: stat(tot), separation: stat(sep), perTickCalls: cnt, acquirePerUnitMs: acqAll, acquireCallMs: acqAll / aliveU.length, findPathMs: fpAll, uiMs: uiCost, render: stat(rend), ammo: arrows.length };
};

const FPS = ({ secs }) => new Promise(res => {
  setPaused(false, true); let n = 0, worst = 0, last = performance.now(), upd = 0, rend = 0;
  const t0 = last;
  const u0 = window.update, r0 = window.render;
  window.update = function (d) { const a = performance.now(); u0(d); upd += performance.now() - a; };
  window.render = function () { const a = performance.now(); r0(); rend += performance.now() - a; };
  function f(ts) { const now = performance.now(); worst = Math.max(worst, now - last); last = now; n++; if (now - t0 < secs * 1000) requestAnimationFrame(f); else { window.update = u0; window.render = r0; setPaused(true, true); res({ fps: n / ((now - t0) / 1000), worstFrameMs: worst, avgUpdateMsPerFrame: upd / n, avgRenderMsPerFrame: rend / n, frames: n }); } }
  requestAnimationFrame(f);
});

(async () => {
  const results = { engine: which, N: {} };
  for (const N of NS) {
    const b = await pw[which === "webkit" ? "webkit" : "chromium"].launch({ executablePath: exe });
    const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
    const p = await ctx.newPage();
    p.on("pageerror", e => console.log("PAGEERR", e.message));
    await p.goto(URL);
    await p.waitForFunction(() => typeof started !== "undefined" && started, null, { timeout: 60000 });
    await p.waitForTimeout(2500);
    results.version = b.version();
    results.ua = await p.evaluate(() => navigator.userAgent);
    const n = await p.evaluate(PAGE_SETUP, N);
    let r = await p.evaluate(PAGE_MEASURE, { warm: 90, ticks: 240 });
    if (which === "chromium" && process.env.CDP !== "0") {
      const c = await ctx.newCDPSession(p);
      await c.send("Profiler.enable"); await c.send("Profiler.setSamplingInterval", { interval: 100 });
      await c.send("Profiler.start");
      await p.evaluate(({ ticks }) => { const dt = window.__DT; for (let i = 0; i < ticks; i++) { time += dt; update(dt); } }, { ticks: 200 });
      const { profile } = await c.send("Profiler.stop");
      const byId = new Map(profile.nodes.map(n => [n.id, n])); const self = {};
      const dts = profile.timeDeltas; let tot = 0;
      profile.samples.forEach((id, i) => { const nd = byId.get(id); const k = nd.callFrame.functionName || "(anon)" + ":" + nd.callFrame.lineNumber; self[k] = (self[k] || 0) + dts[i]; tot += dts[i]; });
      r.cdpTopSelf = Object.entries(self).sort((a, b) => b[1] - a[1]).slice(0, 28).map(([k, v]) => ({ fn: k, pct: +(v / tot * 100).toFixed(1), msPerTick: +(v / 1000 / 200).toFixed(3) }));
    }
    r.fps = await p.evaluate(FPS, { secs: 5 });
    results.N[N] = r; fs.writeFileSync(out, JSON.stringify(results, null, 1));
    console.log(which, N, JSON.stringify({ units: r.units, upd: r.update, sep: r.separation, calls: r.perTickCalls, acqU: r.acquireCallMs, fp: r.findPathMs, ui: r.uiMs, rend: r.render.p50, fps: r.fps.fps }));
    await b.close();
  }
  fs.writeFileSync(out, JSON.stringify(results, null, 1));
})();
