#!/usr/bin/env python3
"""Retention/referral telemetry events (ios/WebGame/retention.js, telemetry-worker/src/events.js, docs/TELEMETRY_EVENTS.md). Headless WebKit, file://.
    python3 tests/test_telemetry_events.py [--browser webkit|chromium]
a. The client table and the Worker table are identical; the docs list every event.
b. PE_RET.ev validates (unknown name / bad enum dropped); everything it sends is accepted by the Worker's toRows (client and Worker agree); no PII.
c. first_launch once per install (never for an upgrade); session_return once per day with the right day bucket.
d. mode_selected (campaign, skirmish, world), first_match_started / first_match_completed once, from the existing PET.ev calls.
e. The "Share anonymous stats" opt-out stops all of them and does not use up the once-only flags.
f. Referral / DLC / push / promo events are defined but never fire in normal play.
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from _retention_helpers import *
from test_mounted_shooters import run, SETUP, STEP

DAY = 864e5


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors = []; check = Checker()
    wt = node_json("import {RETENTION_EVENTS as E} from './src/events.js'; console.log(JSON.stringify(E,(k,v)=>v instanceof RegExp?String(v):v))")
    docs = (ROOT / "docs" / "TELEMETRY_EVENTS.md").read_text()
    check(all(("`%s`" % n) in docs for n in wt), "docs/TELEMETRY_EVENTS.md lists every Worker event")
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        net = Net()
        p = new_page(br, net, ls=base_ls(pe_ret_fl=1), errors=errors)
        ct = p.evaluate("JSON.parse(JSON.stringify(PE_RET.EVENTS,(k,v)=>v instanceof RegExp?String(v):v))")
        check(ct == wt, "client event table == Worker event table")
        live = [n for n, s in wt.items() if s["live"]]; dead = [n for n, s in wt.items() if not s["live"]]
        check(len(wt) == 15, f"15 events defined ({len(wt)})")

        # b. validation + Worker agreement + no PII
        samples = {"first_launch": {}, "session_return": {"st": "2-3"}, "mode_selected": {"st": "world"}, "first_match_started": {"st": "tutorial"},
                   "first_match_completed": {"st": "win", "x": "campaign", "t": 312.4}, "review_prompt_shown": {"st": "campaign"}, "newsletter_subscribed": {"st": "settings"},
                   "push_permission": {"st": "declined"}, "referral_link_shared": {"st": "copy"}, "referral_verified": {"lv": 3}, "dlc_reward_earned": {"st": "civ_spain"},
                   "dlc_reward_redeemed": {"st": "civ_spain"}, "promo_shown": {"st": "referral", "x": "b"}, "promo_dismissed": {"st": "referral", "x": "invite"}, "invite_button_tapped": {"st": "promo"}}
        check(set(samples) == set(wt), "samples cover every event")
        for n, pl in samples.items():
            check(p.evaluate("([n,p])=>PE_RET.ev(n,p)", [n, pl]) is True, f"valid {n} accepted")
        for n, pl in [("nope", {}), ("mode_selected", {"st": "evil"}), ("session_return", {}), ("first_launch", {"st": "x"}), ("dlc_reward_earned", {"st": "A B"}), ("first_match_completed", {"st": "win"})]:
            check(p.evaluate("([n,p])=>PE_RET.ev(n,p)", [n, pl]) is False, f"invalid {n} {pl} dropped")
        evs = beacons(p)
        got = [e for e in evs if e["e"] in wt]
        check(sorted(e["e"] for e in got) == sorted(samples), "exactly the 15 valid events were queued")
        fm = next(e for e in got if e["e"] == "first_match_completed")["p"]
        check(fm == {"st": "win", "x": "campaign", "t": 312}, f"payload is small enums/ints only {fm}")
        body = json.dumps(wt)  # noqa
        bodies = [b["b"] for b in p.evaluate("window.__bc")]
        check(not any(re.search(r"@|email|token|code\"", b) for b in bodies if "first_match" in b or "newsletter" in b), "no email / token / code in the batches")
        # the Worker accepts every batch the client sent
        batch = json.loads(bodies[0])
        res = node_json("import {toRows} from './src/index.js'; const b=%s; console.log(JSON.stringify(toRows(b).map(r=>r[5])))" % json.dumps(batch))
        check(res == [e["e"] for e in batch["ev"] if not e["e"].startswith(("d_", "m_"))] and len(res) == len([e for e in batch["ev"] if not e["e"].startswith(("d_", "m_"))]), f"Worker toRows accepts the client's batch ({len(res)}/{len(batch['ev'])})")
        p.context.close()

        # c. first_launch / session_return
        net = Net()
        p = new_page(br, net, ls=None, hash_="#menu", errors=errors)   # a brand new install (day 0)
        n1 = [e["e"] for e in wait_event(p, "first_launch")].count("first_launch")
        p.reload(); settle(p)
        check(n1 == 1 and names(p).count("first_launch") == 0, f"new install: first_launch exactly once across a reload (first {n1})")
        check("session_return" not in names(p), "day 0: no session_return")
        p.context.close()
        p = new_page(br, Net(), ls=base_ls(pe_first=int(__import__("time").time() * 1000 - 10 * DAY)), errors=errors)
        wait_event(p, "session_return")
        check("first_launch" not in names(p) and p.evaluate("localStorage.getItem('pe_ret_fl')") == "1", "upgrade (day 10, no flag): no false first_launch, flag set")
        check([e["p"] for e in beacons(p) if e["e"] == "session_return"] == [{"st": "8-30"}], "upgrade on day 10: session_return 8-30")
        p.context.close()
        for days, want in ((1, "1"), (3, "2-3"), (6, "4-7"), (20, "8-30"), (40, "31+")):
            p = new_page(br, Net(), ls=base_ls(pe_first=int(__import__("time").time() * 1000 - days * DAY), pe_ret_fl=1), errors=errors)
            e1 = [e["p"].get("st") for e in wait_event(p, "session_return") if e["e"] == "session_return"]
            p.reload(); settle(p)
            e2 = [e["p"].get("st") for e in beacons(p) if e["e"] == "session_return"]
            check(e1 == [want] and e2 == [], f"day {days}: session_return {want}, once per calendar day (first {e1}, after reload {e2})")
            p.context.close()

        # d. modes and first match
        p = new_page(br, Net(), ls=base_ls(pe_first=int(__import__("time").time() * 1000 - 2 * DAY), pe_ret_fl=1), errors=errors)
        run(p, "document.getElementById('mmSkir').click()"); p.wait_for_timeout(300)
        run(p, "document.getElementById('mmCamp').click()"); p.wait_for_timeout(600)
        ms = [e["p"] for e in beacons(p) if e["e"] == "mode_selected"]
        check({"st": "skirmish"} in ms and {"st": "campaign"} in ms, f"menu choices -> mode_selected {ms}")
        p.context.close()
        p = new_page(br, Net(), ls=base_ls(pe_first=int(__import__("time").time() * 1000 - 2 * DAY), pe_ret_fl=1), errors=errors)
        run(p, SETUP, ["spa", "fra", 1])
        p.evaluate("PET.ev('start',{lv:1,tut:false,civ:'spa',foe:'fra'})")
        p.evaluate("PET.ev('start',{lv:1,tut:false})")
        run(p, "end(true)"); p.wait_for_timeout(300)
        p.evaluate("PET.ev('camp_start',{c:'scot',m:1,s:'sco'});PET.ev('camp_end',{win:false,c:'scot',m:1,s:'sco',t:99})")
        ev = beacons(p)
        st = [e for e in ev if e["e"] == "first_match_started"]; en = [e for e in ev if e["e"] == "first_match_completed"]
        check(len(st) == 1 and st[0]["p"] == {"st": "skirmish"}, f"first_match_started once, the first one ({[e['p'] for e in st]})")
        check(len(en) == 1 and en[0]["p"]["st"] == "win" and en[0]["p"]["x"] == "skirmish", f"first_match_completed once, the first one ({[e['p'] for e in en]})")
        check(p.evaluate("localStorage.getItem('pe_ret_ms')") == "1" and p.evaluate("localStorage.getItem('pe_ret_mc')") == "1", "once-flags stored")
        p.context.close()
        p = new_page(br, Net(), ls=base_ls(pe_first=int(__import__("time").time() * 1000 - 2 * DAY), pe_ret_fl=1), errors=errors)
        p.evaluate("PET.ev('camp_start',{c:'scot',m:1,s:'sco'});PET.ev('camp_end',{win:true,c:'scot',m:1,s:'sco',t:250});")
        ev = beacons(p)
        check([e["p"] for e in ev if e["e"] == "first_match_started"] == [{"st": "campaign"}] and [e["p"] for e in ev if e["e"] == "first_match_completed"] == [{"st": "win", "x": "campaign", "t": 250}], "campaign first match: started + completed(win, 250 s)")
        p.context.close()
        p = new_page(br, Net(), ls=base_ls(pe_first=int(__import__("time").time() * 1000 - 2 * DAY), pe_ret_fl=1), errors=errors)
        p.evaluate("PET.ev('start',{lv:1,tut:true})")
        check([e["p"] for e in beacons(p) if e["e"] == "first_match_started"] == [{"st": "tutorial"}], "tutorial match is labelled tutorial")
        p.context.close()
        # world
        p = new_page(br, Net(), ls=base_ls(pe_first=int(__import__("time").time() * 1000 - 2 * DAY), pe_ret_fl=1), errors=errors)
        try: p.wait_for_function("window.PE_ROAM && String(PE_ROAM.begin).indexOf('mode_selected') >= 0", timeout=15000)   # retention.js wraps begin once the world module is up
        except Exception: pass
        p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready || PE_ROAM.err", timeout=90000); p.wait_for_timeout(500)   # poll for the world instead of a fixed 2.5 s (slow on a loaded runner)
        wn = [e["p"] for e in beacons(p) if e["e"] == "mode_selected"]
        p.evaluate("PE_ROAM.begin()")
        wn2 = [e["p"] for e in beacons(p) if e["e"] == "mode_selected"]
        check(wn == [{"st": "world"}] and wn2 == wn, f"world: mode_selected once per begin, not on repeat calls while active ({wn2})")
        # f. nothing defined-but-not-live fired during all of the above in this page
        check(not [e["e"] for e in beacons(p) if e["e"] in dead], "not-yet-live events never fire")
        p.context.close()

        # e. opt-out
        p = new_page(br, Net(), ls=base_ls(pe_tel="off", pe_first=int(__import__("time").time() * 1000 - 5 * DAY), pe_ret_fl=1), errors=errors)
        p.evaluate("PET.ev('camp_start',{});PET.ev('end',{win:true,t:30,r:false});PE_RET.ev('mode_selected',{st:'skirmish'})")
        check(not [e for e in beacons(p) if e["e"] in wt] and p.evaluate("window.__bc.length") == 0, "stats off: no retention event is sent")
        check(p.evaluate("localStorage.getItem('pe_ret_ms')") is None and p.evaluate("localStorage.getItem('pe_ret_mc')") is None and p.evaluate("localStorage.getItem('pe_ret_rd')") is None,
              "stats off: once-flags are not consumed")
        p.context.close()
        br.close()
    check.done(errors)


if __name__ == "__main__":
    main()
