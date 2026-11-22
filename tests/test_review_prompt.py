#!/usr/bin/env python3
"""Native review request hardening (retention plan 4.2; ios/WebGame/retention.js reviewAsk + the two hooks in index.html). Headless WebKit, file://.
    python3 tests/test_review_prompt.py [--browser webkit|chromium]
The native side (SKStoreReviewController / Play In-App Review) is stubbed by window.webkit.messageHandlers.requestReview, which counts calls.
a. Natural moments only: a won skirmish at level 2+, a won campaign battle from the 2nd win; never a defeat, a resignation, a level-1 win.
b. Defaults keep the ORIGINAL v1.1 triggers (no history/spacing/crash condition); always: at most 3 per 365 days, stored timestamps, no request with
   the feedback card open, the kill switch, no request once the result card is gone. Optional remote-config guards (history, spacing, crash) default off.
c. review_prompt_shown is sent per request. The feedback card is not opened over a request; it still opens when no request is made.
d. Static: only retention.js posts requestReview (no click handler, no other page code); no reward wording anywhere near it.
"""
import argparse, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from _retention_helpers import *
from test_mounted_shooters import run, SETUP, STEP

DAY = 864e5


def now_ms(): return int(time.time() * 1000)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors = []; check = Checker()
    seen = base_ls(pe_first=now_ms() - 5 * DAY, pe_ret_fl=1, pe_ret_sess=5)   # an established player

    def page(br, **kw):
        ls = dict(seen); ls.update({k: str(v) for k, v in kw.items()})
        return new_page(br, Net(), ls=ls, bridge=["requestReview", "openURL"], errors=errors)

    def asks(p): return len(p.evaluate("window.__posts.requestReview||[]"))

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        # a. real game flows
        p = page(br); run(p, SETUP, ["spa", "fra", 2]); run(p, "end(false,true)"); p.wait_for_timeout(2200)
        check(asks(p) == 0, "resigned skirmish: no request")
        p.context.close()
        p = page(br); run(p, SETUP, ["spa", "fra", 2]); run(p, "end(false)"); p.wait_for_timeout(2200)
        check(asks(p) == 0, "lost skirmish: no request")
        p.context.close()
        p = page(br); run(p, SETUP, ["spa", "fra", 1]); run(p, "end(true)"); p.wait_for_timeout(2200)
        check(asks(p) == 0, "won level-1 skirmish (tutorial level): no request")
        p.context.close()
        p = page(br); run(p, SETUP, ["spa", "fra", 2]); run(p, "end(true)"); p.wait_for_timeout(900)
        check(asks(p) == 0, "not before the result card has been up (1.5 s)")
        p.wait_for_timeout(1500)
        check(asks(p) == 1, "won level-2 skirmish: exactly one request")
        check(p.evaluate("window.__posts.requestReview[0]") == 2, "the level is passed through as before")
        ts = p.evaluate("JSON.parse(localStorage.getItem('pe_review_ts'))")
        check(len(ts) == 1 and abs(ts[0] - now_ms()) < 20000, "timestamp stored")
        check([e["p"] for e in beacons(p) if e["e"] == "review_prompt_shown"] == [{"st": "skirmish"}], "review_prompt_shown {skirmish}")
        check(p.evaluate("document.getElementById('fbOv').style.display") != "flex", "feedback card not opened over the request")
        p.wait_for_timeout(2600)
        check(p.evaluate("document.getElementById('fbOv').style.display") != "flex", "...nor right after it")
        p.context.close()
        p = page(br, pe_fb_auto=0); run(p, SETUP, ["spa", "fra", 1]); run(p, "end(true)"); p.wait_for_timeout(3600)
        check(asks(p) == 0 and p.evaluate("document.getElementById('fbOv').style.display") == "flex", "no request made: the feedback card still opens by itself")
        p.context.close()

        # b. guards, calling reviewAsk with the result card up
        def ask(p, kind="campaign"):
            p.evaluate("document.getElementById('endOv').style.display='flex'")
            ok = p.evaluate("([k])=>PE_RET.reviewAsk(k,60,3)", [kind]); p.wait_for_timeout(300); return ok

        # defaults: the ORIGINAL v1.1 triggers fire with no history, spacing or crash condition (those numbers are remote config, default 0 = off)
        p = page(br, pe_ret_sess=1, pe_first=now_ms() - 3600e3)
        check(ask(p) is True and asks(p) == 1, "defaults: first launch, same day: still asks (original trigger)")
        check(ask(p) is True, "defaults: no spacing between our requests (the native once-per-version guard applies)")
        p.context.close()
        p = page(br, pe_ret_err=now_ms() - 2 * DAY)
        check(ask(p) is True, "defaults: a crash 2 days ago does not suppress the original trigger")
        p.context.close()
        p = page(br)
        p.evaluate("localStorage.setItem('pe_review_ts',JSON.stringify([Date.now()-200*864e5,Date.now()-100*864e5,Date.now()-40*864e5]))")
        check(ask(p) is False, "three requests within the year: a fourth is suppressed (Apple's own limit)")
        p.evaluate("localStorage.setItem('pe_review_ts',JSON.stringify([Date.now()-400*864e5,Date.now()-100*864e5,Date.now()-40*864e5]))")
        check(ask(p) is True, "requests older than 365 days do not count")
        p.context.close()
        p = page(br)
        p.evaluate("document.getElementById('fbOv').style.display='flex'")
        check(ask(p) is False and asks(p) == 0, "feedback card open: no request")
        p.context.close()
        # optional guards the owner can turn on remotely (all default off)
        def cfgpage(c, **kw): return page(br, pe_cfg=json.dumps({"t": 9999999999999, "c": c}), **kw)
        p = cfgpage({"review_min_sessions": 3, "review_min_days": 2}, pe_ret_sess=1, pe_first=now_ms() - 3600e3)
        check(ask(p) is False and asks(p) == 0, "configured history guard: 1 launch, same day: no request")
        p.context.close()
        p = cfgpage({"review_min_sessions": 3, "review_min_days": 2}, pe_ret_sess=1, pe_first=now_ms() - 3 * DAY)
        check(ask(p) is True, "configured history guard: 3 days since first launch: ok")
        p.context.close()
        p = cfgpage({"review_min_gap_days": 30})
        check(ask(p) is True and ask(p) is False, "configured spacing: a second request right away is suppressed")
        p.evaluate("localStorage.setItem('pe_review_ts',JSON.stringify([Date.now()-29*864e5]))")
        check(ask(p) is False, "configured spacing: 29 days after the last one: suppressed")
        p.evaluate("localStorage.setItem('pe_review_ts',JSON.stringify([Date.now()-31*864e5]))")
        check(ask(p) is True, "configured spacing: 31 days after: allowed")
        p.context.close()
        p = cfgpage({"review_crash_days": 7}, pe_ret_err=now_ms() - 2 * DAY)
        check(ask(p) is False, "configured crash guard: a crash 2 days ago: no request")
        p.context.close()
        p = cfgpage({"review_crash_days": 7}, pe_ret_err=now_ms() - 9 * DAY)
        check(ask(p) is True, "configured crash guard: a crash 9 days ago: ok")
        p.context.close()
        p = cfgpage({"review_crash_days": 7}); p.evaluate("PET.ev('err',{m:'boom',l:1})")
        check(ask(p) is False, "configured crash guard: a crash in this session suppresses it (PET err hook)")
        p.context.close()
        p = page(br, pe_cfg=json.dumps({"t": 9999999999999, "c": {"review_prompt": False}}))
        check(ask(p) is False and asks(p) == 0, "review_prompt=false (kill switch): no request")
        p.context.close()
        p = page(br, pe_cfg=json.dumps({"t": 9999999999999, "c": {"review_min_gap_days": 0, "review_max_per_year": 1}}))
        check(ask(p) is True and ask(p) is False, "config numbers apply (max 1 per year)")
        p.context.close()
        p = page(br)
        p.evaluate("document.getElementById('endOv').style.display='flex'")
        p.evaluate("PE_RET.reviewAsk('campaign',200,3)"); p.evaluate("document.getElementById('endOv').style.display='none'"); p.wait_for_timeout(500)
        check(asks(p) == 0 and p.evaluate("localStorage.getItem('pe_review_ts')") is None, "result card closed before the delay: no request, no timestamp")
        p.context.close()
        p = new_page(br, Net(), ls=seen, errors=errors)   # no native bridge (web)
        p.evaluate("document.getElementById('endOv').style.display='flex'")
        check(p.evaluate("PE_RET.reviewAsk('campaign',50,3)") is False, "web (no bridge): never asks")
        p.context.close()
        p = page(br)
        p.evaluate("document.getElementById('endOv').style.display='flex'")
        p.evaluate("PE_RET.reviewAsk('bogus',50,3)"); p.wait_for_timeout(300)
        check(asks(p) == 1 and not [e for e in beacons(p) if e["e"] == "review_prompt_shown"], "unknown kind: request made, event dropped by validation (never invents a value)")
        p.context.close()
        # campaign hook: wins
        p = page(br); p.evaluate("CAMP={wins:1,M:{},side:'sco'}")
        check(p.evaluate("reviewAsk()") is False, "campaign: first win asks nothing")
        p.evaluate("CAMP.wins=2;document.getElementById('endOv').style.display='flex'")
        check(p.evaluate("reviewAsk()") is True, "campaign: second win schedules a request")
        p.wait_for_timeout(1700)
        check(asks(p) == 1 and [e["p"] for e in beacons(p) if e["e"] == "review_prompt_shown"] == [{"st": "campaign"}], "campaign request + event")
        p.context.close()
        br.close()

    # d. static
    root = ROOT / "ios" / "WebGame"
    idx = (root / "index.html").read_text(); ret = (root / "retention.js").read_text()
    check("requestReview" not in idx, "index.html never references requestReview (only retention.js posts it)")
    check(len(re.findall(r"bridge\('requestReview'\)", ret)) == 2 and ret.count("h.postMessage(arg || 0)") == 1, "retention.js: one postMessage site, inside reviewAsk")
    body = ret[ret.index("function reviewAsk"):ret.index("function rateUrl")]
    check("addEventListener" not in body and "click" not in body, "reviewAsk is not wired to any click")
    check(not re.search(r"reward|gift|bonus|unlock", body, re.I), "no reward wording in the review code")
    check("requestReview" not in ret[ret.index("function build()"):ret.index("function pushToggle")], "the Settings screen never calls the review API")
    check(not re.search(r"\.\s*click\(\s*\).*requestReview", idx), "no click handler triggers a request")
    check.done(errors)


if __name__ == "__main__":
    main()
