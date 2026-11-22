#!/usr/bin/env python3
"""Neon QA driver: runs data-driven SCENARIOS (scenarios.json) against the roam world in headless WebKit and Chromium (Playwright), takes screenshots and
frame sequences, records page/console errors, the figure-bug counters, FPS and hard assertions. Run it on the Spark, through spark-claim (run_all.sh does).

    python3 tools/neon_qa/run_qa.py --web ios/WebGame --out OUT [--only substr,substr] [--tag dry|smoke|full|experimental] [--browsers webkit,chromium]

A scenario for a civ / unit / research that this build does not have yet is SKIPPED with a note (status "skipped"); nothing fails because art or code has not landed.
Output: OUT/<browser>/<scenario_id>/{result.json, shots/*.png, frames/*.png, sheet_*.png}, OUT/discovery.json, OUT/run.json.
No game code is edited; the page is driven through its own globals (units, mkUnit, DEFS, PE_*) with tools/neon_qa/qa_helpers.js.
"""
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
import argparse, copy, fnmatch, itertools, json, re, sys, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOISE = re.compile(r"EncodingError|decodeAudioData|Unable to decode audio|audio.*decode|The operation couldn.t be completed|AudioContext", re.I)
FOE_DEF = {"sco": "eng", "eng": "sco", "fra": "eng", "spa": "fra", "hre": "fra"}
VIEWPORTS = {"phone_land": (844, 390), "phone_port": (390, 844), "desktop": (1280, 720), "tablet": (1024, 768)}


class Skip(Exception):
    pass


def subst(o, ctx):
    if isinstance(o, str):
        m = re.fullmatch(r"\{(\w+)\}", o)
        if m and m.group(1) in ctx:
            return ctx[m.group(1)]
        return re.sub(r"\{(\w+)\}", lambda m: str(ctx.get(m.group(1), m.group(0))), o)
    if isinstance(o, list):
        return [subst(x, ctx) for x in o]
    if isinstance(o, dict):
        return {k: subst(v, ctx) for k, v in o.items()}
    return o


def expand(data, disc):
    """scenarios.json -> concrete scenario list (foreach / each templates resolved)."""
    out = []
    for sc in data["scenarios"]:
        ctxs = [{}]
        if "foreach" in sc:
            keys = list(sc["foreach"].keys())
            vals = []
            for k in keys:
                v = sc["foreach"][k]
                if v == "@civs":
                    v = disc.get("civs") or []
                elif v == "@units":
                    v = [u["t"] for u in disc.get("units", [])]
                vals.append(v)
            ctxs = [dict(zip(keys, c)) for c in itertools.product(*vals)]
        elif "each" in sc:
            ctxs = sc["each"]
        base = {k: v for k, v in sc.items() if k not in ("foreach", "each")}
        for c in ctxs:
            out.append(subst(copy.deepcopy(base), c))
    return out


class Runner:
    def __init__(self, pw, bname, web, outdir, helpers, disc, args):
        self.pw, self.bname, self.web, self.out, self.helpers, self.disc, self.args = pw, bname, web, outdir, helpers, disc, args
        self.br = None
        self.launch()

    def launch(self):
        if self.br:
            try:
                self.br.close()
            except Exception:
                pass
        self.br = getattr(self.pw, self.bname).launch()

    # ------------------------------------------------------------------ one scenario
    def run(self, sc):
        sid = sc["id"]
        d = self.out / self.bname / sid
        (d / "shots").mkdir(parents=True, exist_ok=True)
        R = {"id": sid, "browser": self.bname, "desc": sc.get("desc", ""), "tags": sc.get("tags", []), "status": "ok", "skip_reason": None, "steps": [], "shots": [],
             "assertions": [], "page_errors": [], "console": [], "failed_requests": [], "counters": [], "fps": [], "notes": [], "viewport": None, "expect": sc.get("expect", "")}
        self.R, self.d, self.sc = R, d, sc
        self.ctx = self.page = None
        self.nshot = 0
        t0 = time.time()
        try:
            req = sc.get("requires", {})
            have_units = {u["t"] for u in self.disc.get("units", [])} | set(self.disc.get("devKnown", []))
            for c in req.get("civs", []):
                if self.disc.get("civs") and c not in self.disc["civs"]:
                    raise Skip("civ %s does not exist in this build" % c)
            for u in req.get("units", []):
                if have_units and u not in have_units:
                    raise Skip("unit type %s does not exist in this build" % u)
            for st in sc["steps"]:
                if time.time() - t0 > sc.get("timeout", 420):
                    raise RuntimeError("scenario timeout after %ds" % sc.get("timeout", 420))
                self.step(st)
        except Skip as e:
            R["status"], R["skip_reason"] = "skipped", str(e)
        except Exception as e:
            R["status"] = "error"
            R["notes"].append("ABORTED: %s" % e)
            R["steps"].append({"op": "abort", "ok": False, "note": traceback.format_exc()[-600:]})
            try:
                if self.page:
                    self.shot("zz_abort", "state when the scenario aborted")
            except Exception:
                pass
            if "closed" in str(e).lower() or "crash" in str(e).lower():
                self.launch()
        finally:
            try:
                if self.page:
                    self.counter("end")
            except Exception:
                pass
            try:
                if self.ctx:
                    self.ctx.close()
            except Exception:
                pass
        R["elapsed"] = round(time.time() - t0, 1)
        bad = [a for a in R["assertions"] if not a["ok"]]
        if R["status"] == "ok" and (bad or R["page_errors"]):
            R["status"] = "failed"
        (d / "result.json").write_text(json.dumps(R, indent=1))
        return R

    # ------------------------------------------------------------------ plumbing
    def ev(self, js, arg=None):
        return self.page.evaluate(js, arg) if arg is not None else self.page.evaluate(js)

    def assertion(self, name, ok, detail="", severity="major"):
        self.R["assertions"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:600], "severity": severity})

    def shot(self, name, caption=""):
        self.nshot += 1
        f = "%02d_%s.png" % (self.nshot, re.sub(r"[^\w.-]", "_", name))
        self.page.screenshot(path=str(self.d / "shots" / f))
        self.R["shots"].append({"file": "shots/" + f, "caption": caption or name, "kind": "shot"})

    def counter(self, at):
        c = self.ev("window.__qa ? __qa.counters() : {}")
        c["at"] = at
        try:
            c["trebFallback"] = self.ev("window.PE_TREB ? PE_TREB.fallback : 0")
        except Exception:
            pass
        self.R["counters"].append(c)
        return c

    def hook(self, page):
        R = self.R
        seen = {}

        def on_console(m):
            if m.type in ("error", "warning"):
                t = m.text[:300]
                if NOISE.search(t):
                    return
                k = (m.type, t)
                if k in seen:
                    seen[k]["count"] += 1
                else:
                    seen[k] = {"type": m.type, "text": t, "count": 1}
                    R["console"].append(seen[k])
        page.on("console", on_console)
        page.on("pageerror", lambda e: None if NOISE.search(str(e)) else R["page_errors"].append(str(e)[:400]))
        page.on("requestfailed", lambda r: R["failed_requests"].append(r.url[-120:]) if len(R["failed_requests"]) < 40 and not r.url.endswith(".mp3") else None)
        page.on("response", lambda r: R["failed_requests"].append("%d %s" % (r.status, r.url[-110:])) if r.status >= 400 and len(R["failed_requests"]) < 40 else None)

    def step(self, st):
        op = st["op"]
        t0 = time.time()
        fn = getattr(self, "op_" + op, None)
        if not fn:
            raise RuntimeError("unknown op %s" % op)
        try:
            note = fn(st)
            self.R["steps"].append({"op": op, "ok": True, "note": note or "", "secs": round(time.time() - t0, 1)})
        except Skip:
            raise
        except Exception as e:
            self.R["steps"].append({"op": op, "ok": False, "note": ("%s: %s" % (type(e).__name__, str(e)))[:300], "secs": round(time.time() - t0, 1)})
            if st.get("optional"):
                self.R["notes"].append("optional step %s failed: %s" % (op, str(e)[:160]))
            else:
                raise

    # ------------------------------------------------------------------ ops
    def op_start(self, s):
        civ = s.get("civ", "sco")
        if self.disc.get("civs") and civ not in self.disc["civs"]:
            raise Skip("civ %s does not exist in this build" % civ)
        foe = s.get("foe") or FOE_DEF.get(civ, "eng")
        w, h = VIEWPORTS[s.get("viewport", self.sc.get("viewport", "phone_land"))]
        self.R["viewport"] = "%dx%d" % (w, h)
        lang = self.sc.get("lang", s.get("lang", "en"))
        init = ("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','%s');localStorage.setItem('pe_foe','%s');localStorage.setItem('pe_first_run','1');"
                "localStorage.setItem('pe_lang','%s')}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;" % (civ, foe, lang))
        self.ctx = self.br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=bool(s.get("touch")))
        self.ctx.set_default_timeout(90000)
        p = self.page = self.ctx.new_page()
        self.hook(p)
        p.add_init_script(init)
        if s.get("calm", self.sc.get("calm", True)):
            p.add_init_script("window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});")
            p.add_init_script("setInterval(function(){try{units.forEach(function(u){if(u.team===1&&!u.dead&&!u.scenery&&!u._dev&&!u._keep&&!u.gar){u.hp=0;u.dead=true}})}catch(_){}},200)")
        q = "?fresh"
        if s.get("cheat", True):
            q += "&cheat"
        if s.get("dev", True):
            q += "&spawn=all&spawnn=1"
        for k, v in (s.get("query") or {}).items():
            q += "&%s=%s" % (k, v)
        url = (self.web / "index.html").as_uri() + q + "#world"
        p.goto(url)
        p.wait_for_timeout(1500)
        try:
            p.click("#mmWorld", timeout=15000)
        except Exception:
            self.R["notes"].append("#mmWorld not clickable; used PE_ROAM.begin")
            p.evaluate("PE_ROAM.begin({civ:%s})" % json.dumps(civ))
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=240000)
        err = self.ev("PE_ROAM.err")
        if err:
            raise RuntimeError("roam start error: %s" % err)
        p.wait_for_timeout(1500)
        self.ev(self.helpers)
        try:
            self.ev("__qa.preload()")
        except Exception as e:
            self.R["notes"].append("preload: %s" % str(e)[:120])
        got = self.ev("myCiv")
        self.assertion("civ_started", got == civ, "asked %s, game says %s" % (civ, got), "major")
        self.ev("(() => { if (window.__qa) __qa.clear(); })()") if s.get("clear_dev", True) else None
        self.counter("start")
        return "civ %s foe %s %dx%d %s" % (civ, foe, w, h, lang)

    def op_age(self, s):
        to = int(s["to"])
        a = self.ev("__qa.age(%d)" % to)
        for team, ids in (("0", s.get("research", [])), ("1", s.get("research_foe", []))):
            if ids:
                r = self.ev("__qa.research(%s, %s)" % (json.dumps(ids), team))
                if r["miss"]:
                    self.R["notes"].append("research not applied: %s" % r["miss"])
        if a[0] < to:
            self.R["notes"].append("age %s requested but the game stops at %s (no such age yet)" % (to, a[0]))
            if s.get("skip_if_short", True):
                raise Skip("age %d not available in this build (max %d)" % (to, a[0]))
        self.page.wait_for_timeout(500)
        return "ages %s" % a

    def op_ff(self, s):
        self.ev("(sec) => __qa.step(sec)", float(s.get("secs", 1)))
        self.page.wait_for_timeout(int(s.get("settle_ms", 150)))

    def op_wait(self, s):
        self.page.wait_for_timeout(int(s.get("ms", 500)))

    def op_js(self, s):
        v = self.ev(s["code"])
        if "assert" in s:
            self.assertion(s["assert"], bool(v), json.dumps(v)[:300], s.get("severity", "major"))
        if s.get("note"):
            self.R["notes"].append("%s: %s" % (s["note"], json.dumps(v)[:300]))
        return json.dumps(v)[:200]

    def op_skip_unless(self, s):
        if not self.ev(s["code"]):
            raise Skip(s.get("reason", "precondition false: " + s["code"][:80]))

    def op_shot(self, s):
        self.shot(s.get("name", "shot"), s.get("caption", ""))

    def op_key(self, s):
        self.page.keyboard.press(s["key"])
        self.page.wait_for_timeout(int(s.get("settle_ms", 300)))

    def op_click(self, s):
        self.page.click(s["selector"], timeout=int(s.get("timeout", 5000)))
        self.page.wait_for_timeout(int(s.get("settle_ms", 400)))

    def op_resize(self, s):
        w, h = VIEWPORTS[s["to"]]
        self.page.set_viewport_size({"width": w, "height": h})
        self.R["viewport"] = "%s -> %dx%d" % (self.R["viewport"], w, h)
        self.page.wait_for_timeout(900)
        self.ev("try{window.dispatchEvent(new Event('resize'))}catch(_){}")
        self.page.wait_for_timeout(500)

    def op_counters(self, s):
        c = self.counter(s.get("at", "check"))
        self.assertion("no_vector_fallback@%s" % s.get("at", "check"), c.get("figFallback", 0) == 0, "__figFallback=%s" % c.get("figFallback"), "major")
        return json.dumps(c)

    def op_fps(self, s):
        r = self.ev("(ms) => __qa.fps(ms)", int(s.get("ms", 2500)))
        r["at"] = s.get("at", "fps")
        self.R["fps"].append(r)
        return json.dumps(r)

    def op_ui_audit(self, s):
        a = self.ev("__qa.uiAudit()")
        self.assertion("ui_overflow@%s" % s.get("at", "ui"), not a["issues"], json.dumps(a["issues"][:8]), s.get("severity", "minor"))

    def op_reload(self, s):
        """save, reload the page, re-enter the roam world (its own save slot) and compare the summary."""
        before = self.ev("__qa.summary()")
        self.ev("autosaveNow()")
        self.page.wait_for_timeout(800)
        self.page.reload()
        self.page.wait_for_timeout(1500)
        self.page.click("#mmWorld", timeout=15000)
        self.page.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=240000)
        self.page.wait_for_timeout(1500)
        self.ev(self.helpers)
        after = self.ev("__qa.summary()")
        same = before["civ"] == after["civ"] and before["age"] == after["age"] and before["buildings"] == after["buildings"] and before["imp"] == after["imp"]
        self.assertion("save_reload_matches", same, "before %s | after %s" % (json.dumps(before), json.dumps(after)), "major")
        self.shot("after_reload", "after save + reload + re-entering the world")

    def op_frames(self, s):
        """frame sequence: every `every` game-seconds for `secs`, keeping the camera on the spawned units; contact sheet at the end."""
        every, secs = float(s.get("every", 0.5)), float(s.get("secs", 6))
        name = s.get("name", "frames")
        fd = self.d / "frames"
        fd.mkdir(exist_ok=True)
        files = []
        n = int(round(secs / every))
        for i in range(n + 1):
            if i:
                self.ev("(a) => { __qa.step(a); __qa.frame(__qa.ids, %s) }" % s.get("max_zoom", 1.4), every)
            f = "%s_%02d.png" % (name, i)
            self.page.screenshot(path=str(fd / f))
            files.append(("frames/" + f, i * every))
        self.sheet(name, files)
        return "%d frames" % len(files)

    def sheet(self, name, files, cols=4):
        try:
            from PIL import Image, ImageDraw
        except Exception:
            self.R["notes"].append("PIL missing: no contact sheet; frames only")
            for f, t in files:
                self.R["shots"].append({"file": f, "caption": "%s t=+%.1fs" % (name, t), "kind": "frame"})
            return
        ims = [(Image.open(self.d / f), t) for f, t in files]
        w, h = ims[0][0].size
        sc = 0.55
        tw, th = int(w * sc), int(h * sc)
        rows = (len(ims) + cols - 1) // cols
        S = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
        dr = ImageDraw.Draw(S)
        for i, (im, t) in enumerate(ims):
            x, y = (i % cols) * tw, (i // cols) * th
            S.paste(im.resize((tw, th)), (x, y))
            dr.rectangle([x, y, x + 62, y + 14], fill=(0, 0, 0))
            dr.text((x + 3, y + 1), "t=+%.1fs" % t, fill=(255, 255, 0))
        out = "sheet_%s.png" % name
        S.save(self.d / out)
        self.R["shots"].append({"file": out, "caption": "%s: contact sheet, %d frames, row-major, labelled with game seconds since the start (%s)" % (name, len(ims), "frames %.1fs apart" % (files[1][1] - files[0][1]) if len(files) > 1 else ""), "kind": "sheet"})

    def op_spawn(self, s):
        types = s.get("types", "@units")
        if types == "@units":
            types = [u["t"] for u in self.ev("__qa.discover()")["units"] if u["t"] not in ("treb",)]
        teams = s.get("teams", [0, 1])
        batch = int(s.get("batch", 6))
        name = s.get("name", "units")
        maxb = int(s.get("max_batches", 99))
        miss_all = []
        for bi, i in enumerate(range(0, len(types), batch)):
            if bi >= maxb:
                break
            part = types[i:i + batch]
            self.ev("__qa.clear()")
            r = self.ev("(a) => __qa.spawn(a)", {"types": part, "teams": teams, "immortal": True, "n": int(s.get("n", 1))})
            miss_all += r["missing"]
            on = self.ev("(ids) => __qa.frame(ids, %s)" % s.get("max_zoom", 1.6), r["ids"])
            self.ev("__qa.step(%s)" % s.get("settle", 1.5))
            bad_t, pr = set(), None
            for attempt in range(14):          # sprites load asynchronously: wait for the silhouettes to turn into baked frames
                self.page.wait_for_timeout(700)
                self.ev("__qa.step(0.2)")
                pr = self.ev("(ids) => __qa.probe(ids)", r["ids"])
                if pr.get("err"):
                    break
                if not pr["nodir"] and not pr["ld"]:
                    break
            if pr.get("err"):
                self.R["notes"].append("probe unavailable: %s" % pr["err"])
                pr = {"fb": 0, "noart": [], "nodir": [], "tfb": 0}
            for t in part:
                if t in r["missing"]:
                    continue
                badk = [x for x in pr["noart"] + pr["nodir"] if x.split("/")[0] == t]
                self.assertion("sprite:%s" % t, not badk and pr["fb"] == 0, ("units of this type draw no baked frame / the vector figure: %s (batch fb=%s)" % (badk, pr["fb"])) if (badk or pr["fb"]) else "baked frame on both teams",
                               "major")
            self.assertion("team_mask:%s_b%d" % (name, bi), pr["tfb"] == 0, "teamFallback draws in this batch: %s" % pr["tfb"], "major")
            self.shot("%s_b%d" % (name, bi), "units batch %d: types %s, team 0 (left / blue side) and team 1 (right / red side), %d of %d on screen" % (bi, part, on, len(r["ids"])))
            self.counter("batch%d" % bi)
        if miss_all:
            self.R["notes"].append("types without a DEFS entry skipped: %s" % sorted(set(miss_all)))
        self.ev("__qa.clear()")
        return "%d types" % len(types)

    def op_fight(self, s):
        a, b = s["a"], s["b"]
        gap = float(s.get("gap", 6))
        secs = float(s.get("secs", 24))
        for team, side in ((0, a), (1, b)):
            if side.get("research"):
                r = self.ev("__qa.research(%s, %d)" % (json.dumps(side["research"]), team))
                if r["miss"]:
                    self.R["notes"].append("research not applied: %s" % r["miss"])
        self.ev("__qa.clear()")
        bld = None
        if "building" in b:
            bld = self.ev("(a) => __qa.foeBuilding(a[0], a[1])", [b["building"], gap / 2])
            if not bld:
                raise Skip("no room for a %s" % b["building"])
            r = self.ev("(a) => __qa.army(a[0], {type: 'vill', n: 0}, a[1])", [a, gap])
        else:
            r = self.ev("(a) => __qa.army(a[0], a[1], a[2])", [a, b, gap])
        if r["missing"]:
            raise Skip("unit type(s) %s do not exist in this build" % r["missing"])
        for e in s.get("extra", []):
            x = self.ev("(a) => __qa.spawn(a)", {"types": [e["type"]], "teams": [e.get("team", 0)], "n": e.get("n", 1), "immortal": False})
            if x["missing"]:
                raise Skip("unit type %s does not exist in this build" % x["missing"])
        if s.get("wound"):
            self.ev("(f) => units.forEach(u => { if (u._qa && u.team === 0 && u.maxhp < 1e5 && DEFS[u.type].atk) u.hp = Math.max(1, u.maxhp * f) })", float(s["wound"]))
        if bld:
            self.ev("(id) => { const b = buildings.find(x => x.id === id); units.filter(u => u._qa && u.team === 0).forEach(u => { u.order = { type: 'attack', target: b } }) }", bld["id"])
        n0 = self.ev("__qa.fightState()")
        self.ev("(ids) => __qa.frame(ids, 1.6)", self.ev("__qa.ids"))
        self.ev("__qa.step(0.3)")
        self.shot("setup", "before the fight: %s x%s (team 0) vs %s x%s (team 1)" % (a["type"], a["n"], b.get("type") or b.get("building"), b.get("n", "")))
        self.page.wait_for_timeout(300)
        started = False
        if s.get("frames", True):
            self.op_frames({"name": "fight", "every": 0.5, "secs": float(s.get("frame_secs", 6))})
        t = float(s.get("frame_secs", 6)) if s.get("frames", True) else 0
        idle_hits, samples, forced = 0, [], False
        while t < secs:
            self.ev("__qa.step(1)")
            self.ev("(ids) => __qa.frame(ids, 1.6)", self.ev("__qa.ids"))
            t += 1
            st = self.ev("__qa.fightState()")
            samples.append(st)
            if st["idleNear"] > 0:
                idle_hits += 1
            moved = (st["dead0"] + st["dead1"]) > 0 or st["hp0"] < n0["hp0"] - 1 or st["hp1"] < n0["hp1"] - 1 or (st["bld"] and n0["bld"] and sum(st["bld"]) < sum(n0["bld"]))
            started = started or moved
            if not started and t >= 12 and not forced and "building" not in b and not s.get("expect_heal"):
                forced = True        # nothing happened on its own: the units did not engage; push them so the rest of the scenario is still useful
                self.ev("() => { const us = units.filter(u => u._qa && !u.dead); us.forEach(u => { const e = us.filter(v => v.team !== u.team && !v.dead).sort((p, q) => Math.hypot(p.x - u.x, p.y - u.y) - Math.hypot(q.x - u.x, q.y - u.y))[0]; if (e) u.order = { type: 'attack', target: e } }) }")
            if t in (12, 20) or (t >= secs - 1 and t < secs):
                self.shot("t%d" % t, "fight at +%ds: %s" % (t, json.dumps({k: st[k] for k in ("n0", "n1", "dead0", "dead1", "bld")})))
        end = self.ev("__qa.fightState()")
        self.shot("end", "end of the fight, +%ds: %s" % (secs, json.dumps({k: end[k] for k in ("n0", "n1", "dead0", "dead1", "hp0", "hp1", "bld")})))
        if not s.get("expect_heal"):
            self.assertion("auto_engage", not forced and started, "the units did not start fighting on their own within 12 s (idle, no damage)" if forced else "combat began by itself", "major")
            self.assertion("no_idle_in_contact", idle_hits < 4, "units standing idle while an enemy is within reach, in %d of %d samples (e.g. %s idle)" % (idle_hits, len(samples), end["idleNear"]), "major")
        if s.get("expect_heal"):
            self.assertion("monk_heals", end["hp0"] > n0["hp0"], "team 0 hp %s -> %s" % (n0["hp0"], end["hp0"]), "major")
        self.counter("fight")
        pr = self.ev("(ids) => __qa.probe(ids)", self.ev("__qa.ids"))
        if not pr.get("err"):
            self.assertion("sprites_in_fight", pr["fb"] == 0 and not pr["noart"], "noart=%s fb=%s" % (pr["noart"], pr["fb"]), "major")
        self.R["notes"].append("fight: start %s end %s" % (json.dumps({k: n0[k] for k in ("n0", "n1", "hp0", "hp1")}), json.dumps({k: end[k] for k in ("n0", "n1", "dead0", "dead1", "hp0", "hp1", "bld")})))
        self.ev("__qa.clear()")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default=str(HERE.parents[1] / "ios" / "WebGame"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--scenarios", default=str(HERE / "scenarios.json"))
    ap.add_argument("--only", default="", help="comma list: scenario id substrings or globs")
    ap.add_argument("--tag", default="", help="comma list of tags (dry, smoke, full, experimental); default smoke+full")
    ap.add_argument("--browsers", default="webkit,chromium")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    web = Path(a.web).resolve()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    helpers = (HERE / "qa_helpers.js").read_text()
    data = json.loads(Path(a.scenarios).read_text())
    t_start = time.time()
    with sync_playwright() as pw:
        # discovery: what this build has (civs, unit types, dev-registered types) -> expands the templates and decides skips
        br = getattr(pw, a.browsers.split(",")[0]).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390})
        p = ctx.new_page()
        p.add_init_script("try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;")
        p.goto((web / "index.html").as_uri() + "?fresh&spawn=all&spawnn=1#world")
        p.wait_for_timeout(1500)
        p.click("#mmWorld", timeout=15000)
        p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=240000)
        p.wait_for_timeout(1000)
        p.evaluate(helpers)
        disc = p.evaluate("__qa.discover()")
        ctx.close()
        br.close()
        (out / "discovery.json").write_text(json.dumps(disc, indent=1))
        print("discovered: civs %s; %d unit types: %s; dev-known %s" % (disc["civs"], len(disc["units"]), [u["t"] for u in disc["units"]], disc["devKnown"]), flush=True)
        scs = expand(data, disc)
        tags = set(filter(None, a.tag.split(","))) or {"smoke", "full"}
        only = [x for x in a.only.split(",") if x]
        sel = [s for s in scs if (set(s.get("tags", ["full"])) & tags) and (not only or any(o in s["id"] or fnmatch.fnmatch(s["id"], o) for o in only))]
        if a.list:
            for s in sel:
                print(s["id"], s.get("tags"))
            return 0
        print("%d scenarios x %s" % (len(sel), a.browsers), flush=True)
        run = {"started": time.strftime("%FT%T"), "browsers": a.browsers.split(","), "scenarios": [], "discovery": disc}
        for bn in a.browsers.split(","):
            r = Runner(pw, bn, web, out, helpers, disc, a)
            for s in sel:
                if s.get("browsers") and bn not in s["browsers"]:
                    continue
                t0 = time.time()
                res = r.run(s)
                bad = [x["name"] for x in res["assertions"] if not x["ok"]]
                print("[%s] %-34s %-8s %5.0fs  shots=%d errors=%d failed=%s%s" % (bn, s["id"], res["status"], time.time() - t0, len(res["shots"]), len(res["page_errors"]), bad[:4], ("  skip: " + res["skip_reason"]) if res["skip_reason"] else ""), flush=True)
                run["scenarios"].append({"id": s["id"], "browser": bn, "status": res["status"], "elapsed": res["elapsed"]})
            try:
                r.br.close()
            except Exception:
                pass
        run["elapsed"] = round(time.time() - t_start, 1)
        (out / "run.json").write_text(json.dumps(run, indent=1))
        print("done in %.0fs -> %s" % (run["elapsed"], out), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
