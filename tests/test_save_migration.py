#!/usr/bin/env python3
"""SAVE MIGRATION (docs/PRODUCTION_READINESS.md section 1): an Open World save written by an OLDER build, or damaged, must load or fall back to a fresh
world; it must never leave the player stuck on the loading card or throw. Headless WebKit against file://.

    python3 tests/test_save_migration.py [--browser webkit|chromium]

A real world is played for 30 s and saved (slot `pe_save_v1:roam`, sidecar `pe_roam_v1`). Then each variant is loaded in a new browser context:
  old_sidecar_no_home_seed   sidecar without hid / hs (the world's home node and seed: first sidecar version)
  old_sidecar_no_modules     sidecar without the module keys added later (dip, sx, rd, vk, sc, hm, imp, ag, enc, rz, ow) - every one 'an old save has none'
  old_slot_no_new_fields     slot snapshot without building face / rep, meta.imp and the other fields added after v1 (stripped recursively by name)
  legacy_flat_imp            slot snapshot whose meta.imp is the old flat list of team 0's ids and whose meta has no market prices
  future_version             slot version 2 and sidecar v 2 (a newer build's save): refused cleanly -> fresh world
  unknown_unit_type          one unit of a type this build does not know (a newer build's unit): refused or skipped, never a throw
  truncated_slot             the slot text cut in half: corrupt -> the previous good save or a fresh world
  sidecar_only / slot_only   one of the two files missing
Each must reach PE_ROAM.ready && PE_ROAM.active, keep simulating for 5 s, and raise no page error (Linux WebKit's audio EncodingError is ignored)."""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_mounted_shooters import URL

SKIP = "try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng')}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;"
SIDE_NEW = ["dip", "sx", "rd", "vk", "sc", "hm", "imp", "ag", "enc", "rz", "ow", "rl"]
SLOT_NEW = ["face", "rep", "imp", "mkt", "dustT", "smk", "axis", "axisHint", "stakeT"]


def strip(o, names):
    if isinstance(o, dict):
        return {k: strip(v, names) for k, v in o.items() if k not in names}
    if isinstance(o, list): return [strip(v, names) for v in o]
    return o


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    fails = []
    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page(); errs = []
        p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errs.append(str(e)[:200]))
        p.add_init_script(SKIP); p.goto(URL + "#world"); p.wait_for_timeout(1500)
        p.evaluate("PE_ROAM.begin()"); p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=240000); p.wait_for_timeout(1000)
        p.evaluate("PE_ROAM.ff(30)"); p.evaluate("autosaveNow()")
        raw = p.evaluate("(() => { const o = {}; for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (/^pe_(save|roam)_v1/.test(k)) o[k] = localStorage.getItem(k); } return o; })()")
        n0 = p.evaluate("units.length")
        # the slot carries an FNV-1a checksum of its own JSON (save.js fnv): to test a MIGRATION (not a corrupt save) the edited snapshot is re-stamped in the page
        RESTAMP = """([txt, names, unitType]) => { const strip = (o) => Array.isArray(o) ? o.map(strip) : (o && typeof o === 'object') ? Object.fromEntries(Object.entries(o).filter(([k]) => !names.includes(k)).map(([k, v]) => [k, strip(v)])) : o;
          let s = strip(JSON.parse(txt)); if (unitType) { const us = s.units || (s.ents && s.ents.units) || []; if (us.length) us[0].type = unitType; }
          delete s.check; const str = JSON.stringify(s); let h = 0x811c9dc5; for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
          s.check = h.toString(16); return JSON.stringify(s); }"""
        # a save from before imp became [team 0, team 1]: flatten it and drop the market prices, the two shapes the loader must still accept
        FLAT_IMP = """(txt) => { const s = JSON.parse(txt); if (!s.meta) return txt;
          const im = s.meta.imp; if (Array.isArray(im) && Array.isArray(im[0])) s.meta.imp = im[0];
          delete s.meta.mkt; delete s.check; const str = JSON.stringify(s); let h = 0x811c9dc5;
          for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
          s.check = h.toString(16); return JSON.stringify(s); }"""
        restamp = lambda txt, names, ut=None: p.evaluate(RESTAMP, [txt, names, ut])
        slot_k0 = next((k for k in raw if k == "pe_save_v1:roam"), None)
        stripped = restamp(raw[slot_k0], SLOT_NEW) if slot_k0 else None
        alien = restamp(raw[slot_k0], [], "zz_future_unit") if slot_k0 else None
        flatimp = p.evaluate(FLAT_IMP, raw[slot_k0]) if slot_k0 else None
        sum_alien = None
        ctx.close()
        check("pe_roam_v1" in raw and any(k.startswith("pe_save_v1") for k in raw) and not errs, "baseline world saved: keys %s, %d units, errors %s" % (sorted(raw), n0, errs[:2]))
        slot_k = next((k for k in raw if k == "pe_save_v1:roam"), None) or next((k for k in raw if k.startswith("pe_save_v1") and not k.endswith((":sum", ":prev"))), None)
        side = json.loads(raw["pe_roam_v1"]); print("sidecar keys:", sorted(side))
        snap = json.loads(raw[slot_k]) if slot_k and raw[slot_k][:1] == "{" else None

        def variant(name, kv, expect_restored=None):   # expect_restored True: the old data must LOAD (a migration), None: loading or a clean fresh world are both fine
            ctx = br.new_context(viewport={"width": 1100, "height": 620}); p = ctx.new_page(); errs = []
            p.on("pageerror", lambda e: None if "EncodingError" in str(e) else errs.append(str(e)[:200]))
            init = SKIP + "try{" + "".join("localStorage.setItem(%s,%s);" % (json.dumps(k), json.dumps(v)) for k, v in kv.items()) + "}catch(_){};"
            p.add_init_script(init)
            ok, why = False, ""
            try:
                p.goto(URL + "#world"); p.wait_for_timeout(1500); p.evaluate("PE_ROAM.begin()")
                p.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=240000); p.wait_for_timeout(1200)
                if p.evaluate("PE_ROAM.err"): why = "PE_ROAM.err=%s" % p.evaluate("PE_ROAM.err")
                else:
                    t0 = p.evaluate("time"); p.evaluate("PE_ROAM.ff(5)")
                    ok = bool(p.evaluate("PE_ROAM.active && units.length > 0")) and p.evaluate("time") > t0
                    rs = p.evaluate("!!PE_ROAM.restored"); why = "restored=%s units=%s" % (rs, p.evaluate("units.length"))
                    if expect_restored is not None and rs != expect_restored: ok = False; why += " (expected restored=%s)" % expect_restored
            except Exception as e:
                why = "exception " + str(e)[:150]
            ctx.close()
            check(ok and not errs, "%s: %s %s" % (name, why, errs[:2]))

        plain = {k: v for k, v in raw.items()}
        s1 = dict(side); [s1.pop(k, None) for k in ("hid", "hs")]
        variant("old_sidecar_no_home_seed", dict(plain, pe_roam_v1=json.dumps(s1)), True)
        s2 = dict(side); [s2.pop(k, None) for k in SIDE_NEW]
        variant("old_sidecar_no_modules", dict(plain, pe_roam_v1=json.dumps(s2)), True)
        if snap is not None:
            variant("old_slot_no_new_fields", dict(plain, **{slot_k: stripped}), True)
            variant("legacy_flat_imp", dict(plain, **{slot_k: flatimp}), True)
            sf = dict(snap); sf["v"] = 2; sf["version"] = 2
            variant("future_version", dict(plain, **{slot_k: json.dumps(sf)}, pe_roam_v1=json.dumps(dict(side, v=2))))
            variant("unknown_unit_type", dict(plain, **{slot_k: alien}))
        if slot_k: variant("truncated_slot", dict(plain, **{slot_k: raw[slot_k][: len(raw[slot_k]) // 2]}))
        variant("sidecar_only", {"pe_roam_v1": raw["pe_roam_v1"]})
        variant("slot_only", {k: v for k, v in raw.items() if k != "pe_roam_v1"})
        br.close()
    print("FAILED %d" % len(fails) if fails else "ALL PASS"); sys.exit(1 if fails else 0)


main()
