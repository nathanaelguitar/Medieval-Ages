#!/usr/bin/env python3
"""HIDDEN LOCAL RATING, Phase 0 of docs/RATING_SYSTEM.md (ios/WebGame/rating.js, ratinglocal.js; enemyage.js / difficulty.js read it), headless WebKit against file://.

    python3 tests/test_rating_local.py [--browser webkit|chromium] [--out DIR]

a. A fresh browser: rating 1000 / RD 350, 0 events; the Settings card has a rank line ("New player") and a Reset button.
b. A REAL camp fight (the camp's men removed, the engine's own `cleared`) is a rated win: mmr_local rises by at most the cap, is stored (pe_mmr_local), the sidecar mirrors it (`mm`), and it survives a reload
   (from localStorage; and from the sidecar alone when the browser copy is gone). A newer reset beats an older sidecar.
c. Losses: a lost camp fight (every man sent dead, the camp still standing) is a rated loss and lowers it; a raid result goes through raid.js finish (repelled up, breached down); a town capture is a rated win.
   The same camp / town beaten again within a week counts 1/2, 1/4, then nothing; an event never moves the rating by more than 40.
d. Dev sessions do not count: ?cheat, ?spawn=, ?spawnfoe=, #sandbox latch the session as unrated.
e. Kill switch rating_local false: no updates, no rank line, no suggestion, no adaptive seed.
f. The suggestion line: after lopsided results (N events) ONE line appears on the Settings card and the kingdom picker ("You have been winning easily: try Hard?"), Switch changes the level, Not now dismisses it and the dismissal is
   remembered across a reload; lopsided losses suggest the lower level.
g. The adaptive multiplier of a NEW world starts near the level the rating suggests (and stays 1.0 without a confident rating); the Easy / Medium / Hard tables are untouched.
h. Spanish strings render (rank line, suggestion, tier names).
i. OFFLINE: no fetch / XHR / beacon / http request is made by any of it.
No page errors. Screenshot in --out: rating_settings.png.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pw_common  # noqa: F401  (blocks the production Workers for every context made here)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

NET_PROBE = ("window.__net=[];(function(){var f=window.fetch;window.fetch=function(){window.__net.push('fetch:'+arguments[0]);return f.apply(this,arguments)};"
             "var o=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(m,u){window.__net.push('xhr:'+u);return o.apply(this,arguments)};"
             "if(navigator.sendBeacon){var sb=navigator.sendBeacon.bind(navigator);navigator.sendBeacon=function(u){window.__net.push('beacon:'+u);return sb.apply(null,arguments)}}})();")
PICKER_INIT = INIT.replace("window.PE_SKIP_CIVPICK=true;", "")
TUNE_FAST = "Object.assign(PE_OW.tune, {graceMin: 0, graceFloorMin: 0, graceAfterCastleMin: 0, graceOnSeen: 0}); Object.assign(PE_OW.econ.tune, {raidEnabled: false, vikingEnabled: false})"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails, httpreqs = [], [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)

        def new_page(init, extra=""):
            p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            p.on("request", lambda r: httpreqs.append(r.url) if r.url.startswith("http") else None)
            p.add_init_script(NET_PROBE + init + extra)
            return p

        def world(init, suffix="#world", fresh=True, extra=""):
            p = new_page(init, extra)
            p.goto(URL + suffix); p.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000)
            p.evaluate("(f) => PE_ROAM.begin({ fresh: f })", fresh)
            p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(800)
            return p

        S = lambda p: p.evaluate("PE_RATING_LOCAL.state()")
        FIGHT = "(a) => PE_RATING_LOCAL.fight(a[0], a[1], a[2], a[3])"

        # ------------------------------------------------------------------ a. fresh
        p = world(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        ev("localStorage.removeItem('pe_mmr_local'); 0")
        p.reload(); p.wait_for_function("window.PE_ROAM && PE_ROAM.begin", timeout=60000); ev("PE_ROAM.begin({ fresh: true })"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=120000); p.wait_for_timeout(800)
        s0 = S(p)
        check(s0["r"] == 1000 and s0["rd"] == 350 and s0["n"] == 0 and ev("PE_RATING_LOCAL.on()") is True, "a fresh browser starts at 1000 / RD 350 with no events (%s)" % json.dumps({k: s0[k] for k in ("r", "rd", "n")}))
        ev(TUNE_FAST); ev("setPaused(true)"); p.wait_for_timeout(500)
        line = ev("(() => { const e = document.getElementById('pmRating'); return e && e.style.display !== 'none' ? e.innerText : null; })()")
        check(line and "Rank" in line and "New player" in line and "Reset rating" in line and "Show my rating" not in line, "the Settings card has a rank line ('New player', no number) and a Reset button (%r)" % line)
        ev("setPaused(false)")
        net0 = len(ev("window.__net"))

        # ------------------------------------------------------------------ b. a real camp fight
        camp = ev("() => { const q = PE_RENC.list('bandits').filter(q => PE_RENC.place(q.id) && q.tier >= 3)[0]; return { id: q.id, tier: q.tier }; }")
        ev("(n) => { AGE[0] = n; PE_ENEMY.sync(); }", 3)
        before = S(p)
        ev("""(c) => { const P = PE_RENC.place(c.id); PE_ROAM.teleport(P.gx - 22, P.gy); PE_ROAM.ff(30, 0.1); PE_RENC.spawn(c.id);
                for (let i = units.length - 1; i >= 0; i--) if (units[i].enc === c.id) units.splice(i, 1); PE_ROAM.ff(60, 0.1); }""", camp)
        s1 = S(p)
        check(s1["n"] == before["n"] + 1 and s1["r"] > before["r"] and 0 < s1["r"] - before["r"] <= 40, "clearing a camp is one rated win: %.1f -> %.1f (cap 40), RD %.0f -> %.0f" % (before["r"], s1["r"], before["rd"], s1["rd"]))
        check(s1["hist"] and s1["hist"][-1][1] == "camp" and s1["hist"][-1][3] >= 0.7, "its score is a win score (%s)" % json.dumps(s1["hist"][-1:]))
        saved = ev("JSON.parse(localStorage.getItem('pe_mmr_local'))")
        check(saved and abs(saved["r"] - s1["r"]) < 0.01 and saved["n"] == 1, "stored in localStorage pe_mmr_local (%s)" % json.dumps({k: saved[k] for k in ("r", "rd", "n")}))
        ev("PE_ROAM.save(); 0")
        side = ev("JSON.parse(localStorage.getItem('pe_roam_v1'))")
        check(side and side.get("mm") and abs(side["mm"]["r"] - s1["r"]) < 0.01, "the roam sidecar mirrors it (mm)")
        # the same camp again within a week counts half; a third time a quarter; the fourth nothing
        rs = []
        for i in range(4):
            b = S(p); r = ev(FIGHT, ["camp", camp["id"], True, {"tier": camp["tier"]}]); rs.append((r or {}).get("w"))
        check(rs == [0.5, 0.25, None, None] or rs[:2] == [0.5, 0.25] and S(p)["n"] == 3, "the same camp again: weights %s (1/2, 1/4, then nothing); events counted %d" % (rs, S(p)["n"]))
        for i in range(12):
            b = S(p); ev(FIGHT, ["camp", "cap-test-%d" % i, True, {"tier": 4, "m": 1}]); d = S(p)["r"] - b["r"]
            if abs(d) > 40 + 1e-6:
                check(False, "one event moved the rating by %.1f (> 40)" % d)
        check(True, "no single event moved it by more than 40")
        p.screenshot(path=str(out / "rating_settings.png"))
        # reload: from localStorage
        keep = S(p); ev("PE_ROAM.save(); 0")
        p.close()
        p2 = world(INIT, fresh=False)
        s2 = S(p2)
        check(abs(s2["r"] - keep["r"]) < 0.01 and s2["n"] == keep["n"], "survives a reload (%.1f, %d events)" % (s2["r"], s2["n"]))
        # from the sidecar alone: the browser copy is gone before any script runs
        p2.close()
        p3 = world(INIT, fresh=False, extra="try{localStorage.removeItem('pe_mmr_local')}catch(_){};")
        s3 = S(p3)
        check(abs(s3["r"] - keep["r"]) < 0.5 and s3["n"] == keep["n"], "and from the sidecar alone when the browser copy is gone (%.1f, %d events)" % (s3["r"], s3["n"]))
        # a reset is a newer epoch: an older sidecar cannot bring the rating back
        p3.evaluate("PE_RATING_LOCAL.reset()"); check(S(p3)["n"] == 0 and S(p3)["r"] == 1000, "Reset rating: back to 1000 / 350 / 0 events")
        p3.close()
        p4 = world(INIT, fresh=False)
        check(S(p4)["n"] == 0 and S(p4)["r"] == 1000, "after a reset the older sidecar does not restore the old rating")
        p = p4; ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)

        # ------------------------------------------------------------------ c. losses, raids, towns
        ev("(n) => { AGE[0] = n; PE_ENEMY.sync(); }", 3)
        b = S(p)
        # a lost fight: our men next to a camp, all dead, the camp standing
        res = ev("""(c) => { const P = PE_RENC.place(c.id); PE_ROAM.teleport(P.gx - 22, P.gy); PE_ROAM.ff(30, 0.1); PE_RENC.spawn(c.id);
                const foes = units.filter(u => u.enc === c.id && !u.dead); if (!foes.length) return { err: 'no camp men' };
                const fx = foes[0].x, fy = foes[0].y, own = [];
                for (let i = 0; i < 4; i++) { const u = mkUnit(0, 'swords', fx - 3 - i * 0.6, fy + (i % 2)); own.push(u); }
                PE_RATING_LOCAL.tick(); const seen = Object.keys(PE_RATING_LOCAL._eng()).length;
                own.forEach(u => { u.hp = 0; u.dead = true; });
                PE_RATING_LOCAL.tick(); return { seen: seen, foes: foes.length }; }""", camp)
        s4 = S(p)
        check(res.get("seen") == 1 and s4["n"] == b["n"] + 1 and s4["r"] < b["r"], "a lost camp fight (every man sent is dead, %s foes standing) is one rated loss: %.1f -> %.1f" % (res.get("foes"), b["r"], s4["r"]))
        check(s4["hist"][-1][3] <= 0.3, "its score is a loss score (%s)" % json.dumps(s4["hist"][-1:]))
        ev("() => { for (let i = units.length - 1; i >= 0; i--) if (units[i].enc === " + json.dumps(camp["id"]) + " || units[i].dead) units.splice(i, 1); }")
        # raids through raid.js finish: repelled up, breached down
        b = S(p)
        ev("() => { PE_RAID.reset(); PE_ROAM.ff(2, 0.05); }")
        r1 = ev("() => PE_RATING_LOCAL.raid({ n: 91, tier: 3, men: 10, out: 'repelled', gold: 0, bounty: 20 }, {})")
        r2 = ev("() => PE_RATING_LOCAL.raid({ n: 92, tier: 3, men: 10, out: 'breached', gold: 300, bounty: 0 }, {})")
        r3 = ev("() => PE_RATING_LOCAL.raid({ n: 93, tier: 3, men: 10, out: 'partial', gold: 100, bounty: 0 }, {})")
        check(r1 and r1["d"] > 0 and r2 and r2["d"] < 0 and r3 and r3["s"] < 0.5, "raids: repelled +%.1f, breached %.1f, partial scores %.2f (defender's view, 0.2 to 0.5)" % (r1["d"], r2["d"], r3["s"]))
        # the real thing: a raid resolved by raid.js (the village is off-screen: the away resolver) is rated through finish()
        n0 = S(p)["n"]
        ev("""() => { PE_ROAM.teleport(PE_ROAM.home.x + 80, PE_ROAM.home.y); PE_ROAM.ff(20, 0.1); Object.assign(PE_OW.econ.tune, { raidEnabled: true, raidCooldownMin: 0 }); PE_RAID.reset(); PE_RAID._set({ n: 3 }); PE_RAID.start({ warn: 2 }); for (let i = 0; i < 60; i++) PE_ROAM.ff(1, 0.1); PE_ROAM.ff(1); }""")
        hist = ev("PE_RAID.history()")
        n1 = S(p)["n"]
        check(len(hist) >= 1 and n1 == n0 + 1 and S(p)["hist"][-1][1] == "raid", "a raid resolved by raid.js itself (%s) is rated once through finish() (%d events added)" % (json.dumps(hist[-1:] and {k: hist[-1][k] for k in ("n", "out", "mode")}), n1 - n0))
        # a town capture
        tw = ev("() => { const t = PE_REALM.towns()[0]; return t ? { id: t.id, tier: t.tier, rank: t.rank } : null; }")
        if tw:
            b = S(p); r = ev(FIGHT, ["town", tw["id"], True, {"tier": tw["tier"], "rank": tw["rank"]}]); check(r and r["d"] > 0, "a captured town is a rated win (+%.1f)" % r["d"])

        # ------------------------------------------------------------------ f. the suggestion line (medium level, lopsided wins)
        ev("() => { PE_RATING_LOCAL.reset(); PE_ENEMY.setLevel('medium'); PE_ENEMY.setAdaptive(false); AGE[0] = 4; PE_ENEMY.sync(); }")
        got = None
        for i in range(40):
            ev(FIGHT, ["camp", "sug-%d" % i, True, {"tier": 4, "m": 0.9}])
            sg = ev("PE_RATING_LOCAL.suggestion()")
            if sg and got is None:
                got = (i + 1, sg)
        st = S(p)
        check(got is not None and got[1]["to"] == "hard" and got[1]["up"] is True, "after lopsided wins on Medium the rating suggests Hard (after %s events, rating %.0f, RD %.0f)" % (got and got[0], st["r"], st["rd"]))
        check(got is not None and got[0] >= 8, "never before the 8th event (minEvents) nor before a streak of 5 (%s)" % (got and got[0]))
        ev("setPaused(true)"); p.wait_for_timeout(500)
        txt = ev("(() => { const e = document.querySelector('#pmDiff .dfSug'); return e ? e.innerText : null; })()")
        check(txt and "winning easily" in txt and "Hard" in txt and ev("document.querySelectorAll('.dfSug').length") == 1, "ONE small suggestion line on the Settings card: %r" % txt)
        ev("document.querySelector('#pmDiff .dfSugB[data-sug=no]').click()"); p.wait_for_timeout(300)
        check(ev("PE_RATING_LOCAL.suggestion()") is None and ev("document.querySelectorAll('.dfSug').length") == 0, "Not now dismisses it")
        dis = ev("JSON.parse(localStorage.getItem('pe_mmr_local')).dis")
        check(dis and dis["to"] == "hard", "and the dismissal is remembered in storage (%s)" % json.dumps(dis))
        ev("PE_ROAM.save(); 0"); p.close()
        p5 = world(INIT, fresh=False)
        check(p5.evaluate("PE_RATING_LOCAL.suggestion()") is None, "after a reload the dismissed suggestion stays hidden")
        # it comes back only after the rating moved 150 further
        p5.evaluate("() => { PE_ENEMY.setLevel('medium'); AGE[0] = 4; PE_ENEMY.sync(); }")
        for i in range(60):
            p5.evaluate(FIGHT, ["camp", "more-%d" % i, True, {"tier": 4, "m": 0.9}])
            if p5.evaluate("PE_RATING_LOCAL.suggestion()"):
                break
        check(S(p5)["r"] >= dis["r"] + 150 or p5.evaluate("PE_RATING_LOCAL.suggestion()") is None, "it returns only when the rating is 150 beyond the dismissal point (rating %.0f, dismissed at %.0f)" % (S(p5)["r"], dis["r"]))
        # Switch changes the level
        p5.evaluate("() => { PE_RATING_LOCAL.reset(); PE_ENEMY.setLevel('medium'); AGE[0] = 4; PE_ENEMY.sync(); }")
        for i in range(40):
            p5.evaluate(FIGHT, ["camp", "sw-%d" % i, True, {"tier": 4, "m": 0.9}])
            if p5.evaluate("PE_RATING_LOCAL.suggestion()"):
                break
        p5.evaluate("setPaused(true)"); p5.wait_for_timeout(500)
        p5.click("#pmDiff .dfSugB[data-sug=go]"); p5.wait_for_timeout(300)
        check(p5.evaluate("PE_ENEMY.levelKey()") == "hard" and p5.evaluate("PE_RATING_LOCAL.suggestion()") is None, "Switch changes the level to Hard and the line goes away")
        # lopsided losses suggest the lower level
        p5.evaluate("() => { PE_RATING_LOCAL.reset(); PE_ENEMY.setLevel('medium'); AGE[0] = 2; PE_ENEMY.sync(); }")
        for i in range(40):
            p5.evaluate(FIGHT, ["camp", "ls-%d" % i, False, {"tier": 4, "m": 0}])
            sg = p5.evaluate("PE_RATING_LOCAL.suggestion()")
            if sg:
                break
        check(sg and sg["to"] == "easy" and sg["up"] is False, "lopsided losses on Medium suggest Easy (rating %.0f)" % S(p5)["r"])
        p5.evaluate("setPaused(true)"); p5.wait_for_timeout(400)
        check("looking tough" in (p5.evaluate("(() => { const e = document.querySelector('#pmDiff .dfSug'); return e ? e.innerText : ''; })()") or ""), "with the 'looking tough' wording")
        p5.evaluate("setPaused(false)")

        # ------------------------------------------------------------------ g. the adaptive seed of a new world
        p5.evaluate("() => { PE_RATING_LOCAL.reset(); PE_ENEMY.setLevel('medium'); PE_ENEMY.setAdaptive(true); AGE[0] = 4; PE_ENEMY.sync(); }")
        none = p5.evaluate("() => { PE_ENEMY.fresh(); return [PE_ENEMY.DF.mul, PE_ENEMY.DF.score, PE_ENEMY.mmrSignal()]; }")
        check(none == [1, 0, None], "no rating yet: a new world starts neutral (mul 1, score 0): %s" % json.dumps(none))
        for i in range(14):
            p5.evaluate(FIGHT, ["camp", "seed-%d" % i, True, {"tier": 4, "m": 0.9}])
        rr = S(p5)["r"]
        up = p5.evaluate("() => { PE_ENEMY.fresh(); return [PE_ENEMY.DF.mul, PE_ENEMY.DF.score, PE_ENEMY.mmrSignal()]; }")
        check(up[0] > 1.05 and up[0] <= 1.21 + 1e-9 and up[1] > 0 and up[2] > 0, "a strong rating (%.0f) starts the next world's adaptive multiplier above 1 (mul %.3f, score %.2f, signal %.2f)" % (rr, up[0], up[1], up[2]))
        sig = p5.evaluate("PE_ENEMY.signals()")
        check(isinstance(sig.get("mmr"), (int, float)) and -1 <= sig["mmr"] <= 1, "and the rating is one more adaptive signal (%s)" % json.dumps(sig.get("mmr")))
        lv = p5.evaluate("PE_ENEMY.LEVELS")
        check(lv["easy"]["strength"] == 0.6 and lv["medium"]["strength"] == 1 and lv["hard"]["strength"] == 1.5 and lv["hard"]["garMul"] == 1.3 and lv["easy"]["ageOff"] == -1, "the Easy / Medium / Hard tables are untouched")
        p5.evaluate("() => { PE_RATING_LOCAL.reset(); PE_ENEMY.fresh(); }")

        # ------------------------------------------------------------------ h. Spanish
        check(p5.evaluate("""() => ['Rank', 'New player', 'Show my rating', 'Hide my rating', 'Reset rating', 'Tap again to reset', 'You have been winning easily: try {0}?', 'This is looking tough: try {0}?', 'Switch', 'Not now',
              'Peasant', 'Yeoman', 'Squire', 'Knight', 'Baron', 'Earl', 'Duke', 'King'].every(k => typeof ES[k] === 'string' && ES[k] && ES[k] !== k)"""), "every new string has a Spanish translation")
        p5.close()
        pe = world(INIT, extra="localStorage.setItem('pe_lang','es');")
        for i in range(12):
            pe.evaluate(FIGHT, ["camp", "es-%d" % i, True, {"tier": 4, "m": 0.9}])
        pe.evaluate("() => { PE_ENEMY.setLevel('medium'); AGE[0] = 4; PE_ENEMY.sync(); setPaused(true); }"); pe.wait_for_timeout(500)
        txt = pe.evaluate("document.getElementById('pmRating').innerText"); sug = pe.evaluate("(() => { const e = document.querySelector('#pmDiff .dfSug'); return e ? e.innerText : ''; })()")
        check("Rango" in txt and "Reiniciar puntuación" in txt, "Spanish rank line: %r" % txt)
        check(sug == "" or ("ganando con facilidad" in sug and "Difícil" in sug), "Spanish suggestion: %r" % sug)
        pe.close()

        # ------------------------------------------------------------------ d. dev sessions are not rated
        for suffix in ("?cheat#world", "?spawn=monk#world", "?spawnfoe=berserker#world", "?cheat&spawn=monk&spawnn=2#world"):
            pd = world(INIT, suffix=suffix)
            b = S(pd)
            r = pd.evaluate(FIGHT, ["camp", "dev-1", True, {"tier": 4, "m": 1}]); r2 = pd.evaluate("PE_RATING_LOCAL.raid({ n: 5, tier: 3, out: 'repelled', gold: 0 }, {})")
            check(pd.evaluate("PE_RATING_LOCAL.blocked()") is True and r is None and r2 is None and S(pd)["n"] == b["n"] and S(pd)["r"] == b["r"], "%s: the session is latched as unrated, nothing changes" % suffix)
            pd.close()
        pd = new_page(INIT); pd.goto(URL + "#sandbox=fra"); pd.wait_for_timeout(1500)
        check(pd.evaluate("PE_RATING_LOCAL.blocked()") is True and pd.evaluate("PE_RATING_LOCAL.on()") is False, "#sandbox: unrated")
        pd.close()
        pn = world(INIT)
        check(pn.evaluate("PE_RATING_LOCAL.blocked()") is False, "a normal session is not latched")
        pn.close()

        # ------------------------------------------------------------------ e. the kill switch
        pk = world(INIT, extra="try{localStorage.setItem('pe_cfg',JSON.stringify({t:Date.now(),c:{rating_local:false}}))}catch(_){};")
        b = S(pk)
        r = pk.evaluate(FIGHT, ["camp", "kill-1", True, {"tier": 4, "m": 1}])
        for i in range(12):
            pk.evaluate(FIGHT, ["camp", "kill-x%d" % i, True, {"tier": 4, "m": 1}])
        pk.evaluate("setPaused(true)"); pk.wait_for_timeout(500)
        check(pk.evaluate("PE_RATING_LOCAL.on()") is False and r is None and S(pk)["n"] == b["n"], "rating_local false: no update")
        check(pk.evaluate("(() => { const e = document.getElementById('pmRating'); return !e || e.style.display === 'none' || !e.innerText.trim(); })()"), "no rank line on the Settings card")
        check(pk.evaluate("PE_RATING_LOCAL.suggestion()") is None and pk.evaluate("PE_ENEMY.mmrSignal()") is None and pk.evaluate("document.querySelectorAll('.dfSug').length") == 0, "no suggestion and no adaptive signal")
        pk.evaluate("localStorage.removeItem('pe_cfg')")
        pk.close()

        # ------------------------------------------------------------------ i. offline
        pf = world(INIT); n_before = len(pf.evaluate("window.__net"))
        for i in range(6):
            pf.evaluate(FIGHT, ["camp", "off-%d" % i, True, {"tier": 3}])
        pf.evaluate("PE_RATING_LOCAL.reset()"); pf.evaluate("PE_ROAM.save(); 0")
        net = pf.evaluate("window.__net")
        check(len(net) == n_before and not any("rating" in x or "mmr" in x for x in net), "no fetch / XHR / beacon from the rating (%d calls before and after: %s)" % (len(net), net[:3]))
        pf.close()
        check(not [u for u in httpreqs if "rating" in u or "mmr" in u], "no http request mentions the rating (%d http requests in the whole run)" % len(httpreqs))
        br.close()
    if errors:
        print("PAGE ERRORS:", errors[:5]); fails.append("page errors")
    else:
        print("PASS no page errors")
    print("\n%s" % ("ALL PASSED" if not fails else "FAILED: %d" % len(fails)))
    for f in fails:
        print(" -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
