#!/usr/bin/env python3
"""DIFFICULTY GEOGRAPHY IN A LIVE WORLD (docs/FORTIFIED_TOWNS.md "Enemy settlement distance by difficulty").

    python3 tests/test_geo_place.py [--browser webkit|chromium] [--out DIR]

a. A NEW world started at Hard builds its frontier outpost: PE_ENEMY.geoPlace() is read by PE_RENC.init / PE_REALM.init BEFORE the picker's level is
   otherwise applied (roam.js), so the outpost exists, is planned as the nearest hostile town, is a rendered window site, and sits at hostileFirstKm.
b. Hard moves the rest of the row: the gentle first camp at campFirstKm, camps tier 2 sooner, a fort 4 inside capitalKm, never a fort 3 under fort3MinKm.
c. Easy and Medium are unchanged: no outpost, the same camp list (ids, positions, tiers), the first camp 40-48 km out and tier 2 only past 250 km.
No page errors.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import INIT, URL

JS = """() => {
  const S = PE_WINDOW.state(), site = PE_ROAM.site, hx = site.gx, hy = site.gy;
  const km = (gx, gy) => Math.hypot(gx - hx, gy - hy) / S.F * 4;
  const towns = PE_REALM.towns(), extra = PE_REALM.extraNodes();
  const camps = PE_RENC.list('bandits').map(p => ({ id: p.id, tier: p.tier, cx: p.cx, cy: p.cy,
    km: km(Math.floor((p.cx - S.c0x) * S.F), Math.floor((p.cy - S.c0y) * S.F)) })).sort((a, b) => a.km - b.km || (a.id < b.id ? -1 : 1));
  const t = extra.length ? PE_REALM.town(extra[0].id) : null, opg = t ? { gx: t.gx, gy: t.gy } : null;
  return { level: PE_ENEMY.levelKey(), geo: PE_ENEMY.geo(), home: site.id,
    extra: extra.map(o => ({ id: o.id, name: o.n, km: o.km })),
    town: t ? { id: t.id, name: t.name, rank: t.rank, tier: t.tier, ft: t.ft, own: t.own, men: t.men, km: opg ? km(opg.gx, opg.gy) : null } : null,
    site: opg ? S.sites.some(s => s.id === t.id && s.gx === opg.gx && s.gy === opg.gy) : false,
    nearestHostile: (towns.filter(x => !x.own)[0] || {}).name || null,
    fort3Near: towns.filter(x => x.ft >= 3 && x.km < PE_ENEMY.geo().fort3MinKm).map(x => x.name),
    fort4: towns.filter(x => x.ft === 4 && x.km <= PE_ENEMY.geo().capitalKm).map(x => x.name),
    camps: camps.length, firstCamp: camps[0] || null, firstT2: camps.filter(c => c.tier >= 2)[0] || null,
    campSig: JSON.stringify(camps.map(c => [c.id, c.cx, c.cy, c.tier])) };
}"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", "--host", dest="browser", default="webkit")
    ap.add_argument("--out", default="/tmp/ow_preview")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok:
            fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def world(level):
            ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)
            p = ctx.new_page()
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append("%s: %s" % (level, e)))
            p.add_init_script(INIT + ";try{localStorage.setItem('pe_diff', JSON.stringify({level:'%s', ad:false}));localStorage.removeItem('pe_roam_v1');}catch(_){}" % level)
            p.goto(URL + "#world")
            p.wait_for_timeout(1200)
            p.click("#mmWorld")
            p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
            p.wait_for_timeout(800)
            err = p.evaluate("PE_ROAM.err")
            shot = level == "hard"
            if shot:
                p.screenshot(path=str(out / "geo_place_hard.png"))
            res = p.evaluate(JS) if not err else None
            ctx.close()
            return err, res

        err, hard = world("hard")
        check(err is None and bool(hard), "a new world started at Hard loads (%s)" % (err or "ok"))
        if hard:
            g = hard["geo"]
            check(hard["level"] == "hard", "the world's level is Hard (%s)" % hard["level"])
            check(len(hard["extra"]) == 1 and hard["extra"][0]["id"].startswith("op-"),
                  "exactly one frontier outpost, id %s (%s)" % (hard["extra"][0]["id"] if hard["extra"] else "-", json.dumps(hard["extra"])))
            t = hard["town"]
            check(bool(t) and t["own"] is False and t["tier"] == 1 and t["rank"] == "hamlet",
                  "the outpost is planned as a tier-1 hamlet of a hostile realm (%s)" % json.dumps(t))
            check(hard["site"], "the outpost is a rendered window site (window.js o.nodes)")
            km = t["km"] if t else -1
            check(24 <= km <= 34, "the outpost sits at %.1f km (hostileFirstKm %d, realmMinKm 18)" % (km, g["hostileFirstKm"]))
            check(hard["nearestHostile"] == "Outpost", "it is the nearest hostile town (was Berwick at 126 km): %s" % hard["nearestHostile"])
            fc = hard["firstCamp"]
            check(bool(fc) and fc["id"] == "bandits-fc" and fc["km"] <= 27,
                  "the gentle first camp is at %.1f km (campFirstKm %d)" % (fc["km"] if fc else -1, g["campFirstKm"]))
            check(bool(hard["firstT2"]) and hard["firstT2"]["km"] < 200,
                  "the first tier-2 camp is at %.1f km (tierFactor %.1f)" % (hard["firstT2"]["km"] if hard["firstT2"] else -1, g["tierFactor"]))
            check(bool(hard["fort4"]), "a fort 4 is reachable inside %d km: %s" % (g["capitalKm"], json.dumps(hard["fort4"])))
            check(not hard["fort3Near"], "never a fort 3 closer than %d km: %s" % (g["fort3MinKm"], json.dumps(hard["fort3Near"])))

        sigs = {}
        for lv in ("easy", "medium"):
            err, r = world(lv)
            check(err is None and bool(r), "a new world started at %s loads (%s)" % (lv, err or "ok"))
            if not r:
                continue
            sigs[lv] = r["campSig"]
            check(r["level"] == lv, "%s: the world's level is %s" % (lv, lv))
            check(not r["extra"], "%s: no frontier outpost (%d)" % (lv, len(r["extra"])))
            check(not r["site"], "%s: no outpost site in the window" % lv)
            fc = r["firstCamp"]
            check(bool(fc) and fc["id"] == "bandits-fc" and 40 <= fc["km"] <= 49,
                  "%s: the first camp stays 40-48 km out (%.1f km)" % (lv, fc["km"] if fc else -1))
            t2 = r["firstT2"]
            check(bool(t2) and t2["km"] > 250, "%s: tier 2 only past 250 km (%.1f km)" % (lv, t2["km"] if t2 else -1))
        check(sigs.get("easy") == sigs.get("medium"), "Easy and Medium place the same bandit camps (ids, positions, tiers)")
        br.close()

    for e in errors:
        print("PAGEERROR " + e)
    print("page errors: %d" % len(errors))
    print("%d FAILED" % len(fails))
    return 1 if fails or errors else 0


if __name__ == "__main__":
    sys.exit(main())
