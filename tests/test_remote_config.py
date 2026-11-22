#!/usr/bin/env python3
"""Remote config (ios/WebGame/remoteconfig.js + telemetry-worker/src/config.js). Headless WebKit against file://.
    python3 tests/test_remote_config.py [--browser webkit|chromium]
a. Client and Worker default maps are identical; every NEW feature flag is OFF (updates_ui and review_prompt are the two kill switches, ON).
b. The very first launch makes NO config request (and no /notify); a later launch asks once and applies the answer, cached in pe_cfg.
c. Offline (request aborted / 500 / garbage / never answered): defaults or the cached copy, no page error, the game is interactive at once.
d. Wrong types, unknown keys and out-of-range numbers in an answer are ignored; the server can switch a flag OFF again (kill switch).
e. With every new flag OFF nothing referral/store related exists in the DOM or on the network.
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from _retention_helpers import *


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors = []; check = Checker()
    wd = node_json("import {CONFIG_DEFAULTS as C} from './src/config.js'; console.log(JSON.stringify(C))")
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        # a. defaults
        net = Net()
        p = new_page(br, net, ls=base_ls(), errors=errors)
        cd = p.evaluate("PE_CFG.DEFAULTS")
        check(cd == wd, "client defaults == Worker defaults")
        for k in ("referral_ui", "referral_promo_card", "notify_prompt", "push_ui", "store_ui"):
            check(cd[k] is False and p.evaluate("PE_CFG.flag(%r)" % k) is False, f"{k} is OFF by default")
        check(cd["updates_ui"] is True and cd["review_prompt"] is True, "updates_ui / review_prompt are the two ON kill switches (existing behaviour)")
        p.context.close()

        # b. first launch: no config request, no /notify, game starts
        net = Net(); net.cfg = {"referral_ui": True}
        p = new_page(br, net, ls=None, hash_="", errors=errors)
        p.wait_for_timeout(3000)
        check(p.evaluate("!!(window.PE_DIRECT&&PE_DIRECT.first)"), "first launch detected (direct boot)")
        check(net.n("/v1/config") == 0 and net.n("/notify") == 0, f"first launch: no config / notify request ({[r['path'] for r in net.reqs]})")
        check(p.evaluate("PE_CFG.flag('referral_ui')") is False, "first launch: flags are the defaults")
        check(p.evaluate("typeof PE_ROAM!=='undefined'||document.getElementById('game')!==null"), "first launch: game page is up")
        p.context.close()

        # b2. a later launch asks once and applies the answer
        net = Net(); net.cfg = {"referral_ui": True, "review_min_gap_days": 45, "updates_ui": True}
        p = new_page(br, net, ls=base_ls(), errors=errors)
        p.wait_for_timeout(1500)
        check(net.n("/v1/config") == 1, f"later launch: one config request ({net.n('/v1/config')})")
        rq = net.last("/v1/config")
        check(rq["body"] in (None, "") and rq["method"] == "GET", "config request is a bare GET (no id, no body)")
        check(p.evaluate("PE_CFG.flag('referral_ui')") is True and p.evaluate("PE_CFG.get('review_min_gap_days')") == 45, "answer applied")
        cached = p.evaluate("JSON.parse(localStorage.getItem('pe_cfg'))")
        check(cached["c"]["referral_ui"] is True and cached["t"] > 0, "answer cached in pe_cfg")
        # reload within 6 h: served from cache, no second request
        p.reload(); p.wait_for_timeout(3500)
        check(net.n("/v1/config") == 1, "within 6 hours: no second request")
        check(p.evaluate("PE_CFG.flag('referral_ui')") is True, "cached flag still applies after reload")
        # onChange + forced refresh = kill switch
        net.cfg = {"referral_ui": False}
        p.evaluate("window.__chg=0;PE_CFG.onChange(()=>window.__chg++)")
        ok = p.evaluate("PE_CFG.refresh(true)")
        check(ok is True and p.evaluate("PE_CFG.flag('referral_ui')") is False and p.evaluate("window.__chg") == 1, "server switches a flag OFF again; onChange fired")
        p.context.close()

        # c. offline variants: defaults, cache, never blocks
        net0 = Net(); tb0 = time.time(); pb = new_page(br, net0, ls=base_ls(), errors=errors); base_s = time.time() - tb0; pb.context.close()   # baseline load time of this machine (a loaded runner loads slowly)
        for mode in ("abort", "500", "garbage", "hang"):
            net = Net(); net.cfg_mode = mode
            t0 = time.time()
            p = new_page(br, net, ls=base_ls(), errors=errors)
            check(time.time() - t0 < 6.5 + 2 * base_s, f"{mode}: page loaded without waiting for the config ({time.time() - t0:.1f}s, baseline {base_s:.1f}s)")
            check(p.evaluate("typeof PE_CFG.flag")=="function" and p.evaluate("PE_CFG.flag('referral_ui')") is False and p.evaluate("PE_CFG.flag('updates_ui')") is True, f"{mode}: defaults in force")
            check(p.evaluate("!!document.getElementById('mmSkir')&&getComputedStyle(document.getElementById('mmSkir')).display!=='none'"), f"{mode}: main menu is usable")
            t1 = time.time(); r = p.evaluate("PE_CFG.refresh(true)"); dt = time.time() - t1
            check(r is False and (mode != "hang" or 1.5 < dt < 4.0), f"{mode}: refresh resolves false (took {dt:.1f}s; hang is cut at ~2s)")
            p.context.close()
        net = Net(); net.cfg_mode = "abort"
        old = json.dumps({"t": 1, "c": {"referral_ui": True, "store_ui": "yes", "evil": True, "review_min_days": -5}})
        p = new_page(br, net, ls=base_ls(pe_cfg=old), errors=errors)
        check(p.evaluate("PE_CFG.flag('referral_ui')") is True, "offline: the cached copy applies even when stale")
        check(p.evaluate("PE_CFG.flag('store_ui')") is False and p.evaluate("PE_CFG.get('review_min_days')") == 0 and p.evaluate("PE_CFG.get('evil')") is None, "cache: wrong types, out-of-range numbers and unknown keys ignored")
        p.context.close()
        p = new_page(br, Net(), ls=base_ls(pe_cfg="{not json"), errors=errors)
        check(p.evaluate("PE_CFG.flag('updates_ui')") is True, "corrupt cache: defaults")
        p.context.close()

        # d. hostile answer
        net = Net(); net.cfg = {"referral_ui": "true", "push_ui": 1, "store_ui": None, "review_max_per_year": 99999, "review_min_days": "3", "x": 1, "notify_prompt": True}
        p = new_page(br, net, ls=base_ls(), errors=errors); p.wait_for_timeout(1200)
        check(p.evaluate("PE_CFG.flag('referral_ui')") is False and p.evaluate("PE_CFG.flag('push_ui')") is False and p.evaluate("PE_CFG.flag('store_ui')") is False, "string/number/null for a boolean flag ignored")
        check(p.evaluate("PE_CFG.get('review_max_per_year')") == 3 and p.evaluate("PE_CFG.get('review_min_days')") == 0, "out-of-range / string numbers ignored")
        check(p.evaluate("PE_CFG.flag('notify_prompt')") is True, "a valid key in the same answer still applies")
        p.context.close()

        # e. flags off: nothing referral/store anywhere
        net = Net()
        p = new_page(br, net, ls=base_ls(), errors=errors); p.wait_for_timeout(1500)
        dom = p.evaluate("(()=>{const c=document.body.cloneNode(true);c.querySelectorAll('script,style').forEach(e=>e.remove());return (c.textContent+' '+[...c.querySelectorAll('[id],[class]')].map(e=>e.id+' '+e.className).join(' ')).toLowerCase()})()")
        check(not any(w in dom for w in ("recruit your army", "invite friends", "invite code", "referral", "promo")), "flags off: no referral UI in the DOM")
        check(all(not r["path"].startswith(("/v1/referral", "/v1/store", "/v1/push", "/v1/install")) for r in net.reqs), "flags off: no referral/store/push request")
        p.context.close()
        br.close()
    check.done(errors)


if __name__ == "__main__":
    main()
