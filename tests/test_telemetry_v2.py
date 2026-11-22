#!/usr/bin/env python3
"""Telemetry V2 (ios/WebGame/analytics.js, telemetry-worker/src/v2.js, docs/TELEMETRY_V2.md). Headless WebKit, file://, mock Worker (no data leaves the machine).
    python3 tests/test_telemetry_v2.py [--browser webkit|chromium]
a. The client table == the Worker table; every bucket list is one longer than its cut list.
b. Every v2 event is accepted with a valid payload and dropped with an invalid one; everything the client sends is accepted by the Worker (toV2).
c. Privacy shape: every v2 payload value is a small integer or a short enum token (no strings that look like emails or free text, no coordinates, no ids).
d. Events fire at the right moments: d_day once a day, d_sess when the app goes to the background, d_set on a setting change, the 5-minute d_snap, d_perf once a day,
   m_act on day 0 only, m_match (first match), d_end, m_age, world defeat (m_defeat, d_end), m_* once per install.
e. The "Share anonymous stats" opt-out sends nothing and does not use up the once-per-install flags.
f. Offline: events wait in a buffer of at most 30, then are dropped; the page life sends at most 150.
g. Remote config: telemetry_v2=false stops v2 only; telemetry_sample=0 stops every beacon (v1 too); an install is in or out of the sample by its id; the arm string follows the flags.
h. No page errors; v1 events still flow.
"""
import argparse, json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from _retention_helpers import *
from test_mounted_shooters import run, SETUP

DAY = 864e5
V2_NAMES = None
SAMPLES = {"d_day": {"lang": "en"}, "d_sess": {"dur": 3, "bm": 1}, "d_perf": {"p50": 0, "p95": 2, "lf": 1, "mem": 0, "ld": 1, "af": 0, "dc": 1, "os": 3, "sc": 1},
           "d_snap": {"mode": "world", "pop": 2, "bld": 1, "rs": 3, "q": 1, "rep": 0, "atk": 1, "map": 1, "dip": 0, "inp": "ptr", "snd": "on"}, "d_tutq": {"step": 7},
           "d_set": {"s": "sound", "v": "off"}, "d_end": {"mode": "world", "why": "resign"}, "m_act": {"tt": 1}, "m_match": {"mode": "skirm", "dur": 2}, "m_wtap": {},
           "m_wciv": {"civ": "spa"}, "m_wstart": {"civ": "spa"}, "m_5min": {"acts": 2}, "m_age": {"age": "castle", "mins": 2}, "m_raidw": {"mins": 2},
           "m_raido": {"out": "repelled", "mins": 3}, "m_town": {"st": "plundered", "mins": 3}, "m_monk": {"st": "monastery", "mins": 3}, "m_army": {"at": "10", "army": 2},
           "m_defeat": {"why": "stranded", "ses": 1}}
BAD = [("d_sess", {"dur": 9, "bm": 0}), ("d_sess", {"dur": 1.5, "bm": 0}), ("d_sess", {"dur": "1", "bm": 0}), ("d_sess", {"dur": 1}), ("m_wciv", {"civ": "a@b.com"}),
       ("m_wciv", {"civ": "Spa"}), ("d_tutq", {"step": 41}), ("d_set", {"s": "lang", "v": "on"}), ("d_day", {"lang": "fr"}), ("nope", {})]
TOKEN = re.compile(r"^[a-z0-9<+\-.]{0,24}$")


def v2events(p):
    return [e for e in beacons(p) if e["e"] in V2_NAMES]


def hide(p, on=True):
    p.evaluate("(h)=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>h});document.dispatchEvent(new Event('visibilitychange'))}", on)


def main():
    global V2_NAMES
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors = []; check = Checker(); now_ms = int(time.time() * 1000)
    wt = node_json("import {V2,BUCKETS,ARM_FLAGS} from './src/v2.js'; console.log(JSON.stringify({V2,BUCKETS,ARM_FLAGS}))")
    V2_NAMES = set(wt["V2"])
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        # a. tables
        p = new_page(br, Net(), ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1), errors=errors)
        ct = p.evaluate("JSON.parse(JSON.stringify({V2:PE_V2.V2,ARM_FLAGS:PE_V2.ARM_FLAGS}))")
        check(ct["V2"] == wt["V2"] and ct["ARM_FLAGS"] == wt["ARM_FLAGS"], "client v2 table == Worker v2 table")
        cuts = p.evaluate("PE_V2.CUT")
        check(all(len(wt["BUCKETS"][k]) == len(c) + 1 for k, c in cuts.items()), "every bucket list has one more label than cut points")
        check(set(SAMPLES) == set(wt["V2"]), "samples cover every v2 event")
        check(p.evaluate("[PE_V2.bk('dur',29),PE_V2.bk('dur',30),PE_V2.bk('dur',99999),PE_V2.bk('lf',0),PE_V2.bk('lf',5),PE_V2.bk('lf',6)]") == [0, 1, 5, 0, 1, 2], "bucket edges")

        # b. validation and Worker agreement (c. privacy shape)
        for n, pl in SAMPLES.items():
            check(p.evaluate("([n,p])=>PE_V2.ev(n,p)", [n, pl]) is True, f"valid {n} accepted")
        for n, pl in BAD:
            check(p.evaluate("([n,p])=>PE_V2.ev(n,p)", [n, pl]) is False, f"invalid {n} {pl} dropped")
        evs = [e for e in v2events(p) if e["e"] in SAMPLES and e["p"].get("a") is not None]
        sent = {e["e"] for e in evs}
        check(sent >= set(SAMPLES), f"all 21 valid events queued ({len(sent)})")
        bad = []
        for e in evs:
            for k, v in e["p"].items():
                if isinstance(v, bool) or not (isinstance(v, int) or (isinstance(v, str) and TOKEN.match(v) and "@" not in v)): bad.append((e["e"], k, v))
            if not re.match(r"^[01]{6}$", e["p"]["a"]): bad.append((e["e"], "a", e["p"]["a"]))
        check(not bad, f"every payload value is a small int or a short enum token {bad[:3]}")
        check(not any(re.search(r"@|lat|lng|lon|gps|email|name|text|msg", json.dumps(e["p"])) for e in evs), "no email / location / text keys or values")
        bodies = [b["b"] for b in p.evaluate("window.__bc")]
        res = node_json("import {toV2} from './src/v2.js'; import {CONFIG_DEFAULTS as C} from './src/config.js'; const bs=%s; console.log(JSON.stringify(bs.map(b=>{const j=JSON.parse(b);return [j.ev.filter(e=>e.e.startsWith('d_')||e.e.startsWith('m_')).length, toV2(j,C,Date.now()).length]})))" % json.dumps(bodies))
        check(all(n == 0 or s > 0 for n, s in res) and sum(n for n, _ in res) >= 21, f"the Worker accepts the client's v2 batches {res}")
        p.context.close()

        # d. moments. A returning install (day 3)
        net = Net()
        p = new_page(br, net, ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1), errors=errors)
        p.wait_for_timeout(1200)
        ev = v2events(p)
        check([e["p"]["lang"] for e in ev if e["e"] == "d_day"] == ["en"], "d_day once at launch")
        check(not [e for e in ev if e["e"] == "m_act"], "m_act is a day-0 event only (this is day 3)")
        p.reload(); p.wait_for_timeout(3200)
        check("d_day" not in [e["e"] for e in v2events(p)], "d_day not again the same calendar day")
        hide(p); hide(p, False)
        s = [e["p"] for e in v2events(p) if e["e"] == "d_sess"]
        check(len(s) == 1 and s[0]["dur"] == 0, f"d_sess when the app goes to the background ({s})")
        run(p, "document.getElementById('muteBtn').click()"); p.wait_for_timeout(400)
        st = [e["p"] for e in v2events(p) if e["e"] == "d_set"]
        check(st and st[-1]["s"] == "sound" and st[-1]["v"] in ("on", "off"), f"d_set on the sound toggle {st}")
        p.context.close()

        # the 5-minute snapshot, perf and match events in a running match
        net = Net()
        p = new_page(br, net, ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1), errors=errors)
        run(p, SETUP, ["spa", "fra", 1])
        p.evaluate("paused=false; time=290"); p.wait_for_timeout(1500)
        p.evaluate("time=301"); p.wait_for_timeout(1500)
        sn = [e["p"] for e in v2events(p) if e["e"] == "d_snap"]
        check(len(sn) == 1 and sn[0]["mode"] == "skirm" and sn[0]["snd"] in ("on", "off"), f"one 5-minute snapshot, seen live ({sn})")
        p.evaluate("time=302"); p.wait_for_timeout(1500)
        check(len([e for e in v2events(p) if e["e"] == "d_snap"]) == 1, "no second snapshot for the same match")
        for _ in range(40):   # enough frames while playing (a loaded machine renders slowly)
            if p.evaluate("PE_V2.frames()") >= 120: break
            p.wait_for_timeout(500)
        print("frames seen:", p.evaluate("PE_V2.frames()"), "playing:", p.evaluate("[typeof started!=='undefined'&&started, typeof over!=='undefined'&&over, paused]"))
        hide(p); hide(p, False)
        pf = [e["p"] for e in v2events(p) if e["e"] == "d_perf"]
        check(len(pf) == 1 and all(isinstance(v, int) for k, v in pf[0].items() if k != "a"), f"d_perf once, all bucket ints ({pf})")
        hide(p); hide(p, False)
        check(len([e for e in v2events(p) if e["e"] == "d_perf"]) == 1, "d_perf once per day")
        bm = [e["p"]["bm"] for e in v2events(p) if e["e"] == "d_sess"]
        check(bm and bm[0] == 1, f"background during a match is flagged (bm) {bm}")
        run(p, "end(true)"); p.wait_for_timeout(300)
        ev = v2events(p)
        check([e["p"] for e in ev if e["e"] == "d_end"] == [{"mode": "skirm", "why": "win", "a": "000001"}], "d_end on a won skirmish")
        check(len([e for e in ev if e["e"] == "m_match"]) == 1 and [e["p"]["mode"] for e in ev if e["e"] == "m_match"] == ["skirm"], "m_match: the first match, once")
        p.evaluate("PET.ev('camp_start',{c:'scot',m:1,s:'sco'});PET.ev('camp_end',{win:false,c:'scot',m:1,s:'sco',t:99})")
        ev = v2events(p)
        check(len([e for e in ev if e["e"] == "m_match"]) == 1 and [e["p"] for e in ev if e["e"] == "d_end"][-1]["why"] == "loss", "a later match: d_end yes, m_match no (once per install)")
        p.context.close()

        # day 0: first tap, once; the world: age-up and defeat
        net = Net()
        p = new_page(br, net, ls=None, hash_="#menu", errors=errors)
        p.mouse.click(300, 300); p.wait_for_timeout(300); p.mouse.click(310, 310); p.wait_for_timeout(300)
        ma = [e["p"] for e in v2events(p) if e["e"] == "m_act"]
        check(len(ma) == 1 and 0 <= ma[0]["tt"] <= 4, f"m_act once on a new install ({ma})")
        p.evaluate("PE_ROAM.active=true; time=720")
        p.evaluate("window.dispatchEvent(new CustomEvent('pe:age',{detail:{team:0,age:3}}));window.dispatchEvent(new CustomEvent('pe:age',{detail:{team:0,age:3}}));window.dispatchEvent(new CustomEvent('pe:age',{detail:{team:0,age:4}}))")
        ag = [e["p"] for e in v2events(p) if e["e"] == "m_age"]
        check([(x["age"], x["mins"]) for x in ag] == [("castle", 2), ("imperial", 2)], f"m_age castle then imperial, once each, minutes bucket ({ag})")
        p.evaluate("PE_ROAM.defeated=null; try{PE_ROAM.defeat('destroyed')}catch(e){}")
        ev = v2events(p)
        check([e["p"]["why"] for e in ev if e["e"] == "m_defeat"] == ["destroyed"] and [e["p"] for e in ev if e["e"] == "d_end" and e["p"]["mode"] == "world"][0]["why"] == "destroyed", "world defeat: m_defeat + d_end")
        check(json.loads(p.evaluate("localStorage.getItem('pe_v2_m')")).get("m_age.castle") == 1, "once-flags stored")
        p.context.close()

        # e. opt-out
        p = new_page(br, Net(), ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1, pe_tel="off"), errors=errors)
        p.evaluate("PE_V2.ev('d_set',{s:'sound',v:'on'});PE_V2.once('m_wtap',{})"); hide(p); hide(p, False)
        p.wait_for_timeout(500)
        check(len(p.evaluate("window.__bc")) == 0 and not v2events(p), "opt-out: nothing sent at all")
        check(p.evaluate("localStorage.getItem('pe_v2_m')") in (None, "{}") and p.evaluate("localStorage.getItem('pe_v2_day')") is None, "opt-out: the once-per-install flags are not used up")
        p.evaluate("PET.set(true)")
        p.evaluate("PE_V2.once('m_wtap',{})"); p.wait_for_timeout(100)
        check([e["e"] for e in v2events(p)] == ["m_wtap"], "turning stats back on: the milestone still fires")
        p.context.close()

        # f. offline cap
        net = Net()
        p = new_page(br, net, ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1), errors=errors)
        before = len(v2events(p))
        p.context.set_offline(True); p.wait_for_timeout(200)
        sent = p.evaluate("(()=>{let n=0;for(let i=0;i<100;i++)if(PE_V2.ev('d_set',{s:'music',v:i%2?'on':'off'}))n++;return n})()")
        check(p.evaluate("navigator.onLine") is False and sent == 30 and p.evaluate("PE_V2.buffered()") == 30, f"offline: the buffer is capped at 30, the rest dropped (accepted {sent})")
        p.context.set_offline(False); p.wait_for_timeout(200); p.evaluate("dispatchEvent(new Event('online'))"); p.wait_for_timeout(200)
        check(p.evaluate("PE_V2.buffered()") == 0 and len([e for e in v2events(p) if e["e"] == "d_set"]) == 30, "back online: the 30 are sent, the buffer is empty")
        p.evaluate("(()=>{for(let i=0;i<300;i++)PE_V2.ev('d_set',{s:'music',v:'on'})})()")
        check(len([e for e in v2events(p) if e["e"] == "d_set"]) <= 150, "one page life sends at most 150 v2 events")
        p.context.close()

        # g. remote config: kill switch, sample, arm
        net = Net(); net.cfg = {"telemetry_v2": False}
        p = new_page(br, net, ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1), errors=errors)
        p.evaluate("PE_CFG.refresh(true)"); p.wait_for_timeout(500)
        check(p.evaluate("PE_V2.on()") is False and p.evaluate("PE_V2.ev('d_set',{s:'music',v:'on'})") is False, "telemetry_v2=false: v2 stops")
        p.evaluate("PET.ev('menu',{st:'camp'});PET.flush()"); p.wait_for_timeout(200)
        check("menu" in [e["e"] for e in beacons(p)], "telemetry_v2=false: v1 events still flow")
        p.context.close()
        net = Net(); net.cfg = {"telemetry_sample": 0}
        p = new_page(br, net, ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1), errors=errors)
        n0 = len(p.evaluate("window.__bc"))
        p.evaluate("PE_CFG.refresh(true)"); p.wait_for_timeout(500)
        p.evaluate("PET.ev('menu',{st:'camp'});PET.ev('open',{});PET.flush()"); p.wait_for_timeout(300)
        check(p.evaluate("PE_V2.drop()") is True and len(p.evaluate("window.__bc")) == n0, "telemetry_sample=0: no further beacon of any kind")
        p.context.close()
        for iid, want in (("0000000000000000", True), ("ffff000000000000", False)):   # 0x0000 % 100 = 0, 0xffff % 100 = 35: sample 20 takes the first only
            net = Net(); net.cfg = {"telemetry_sample": 20}
            p = new_page(br, net, ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1, pe_iid=iid), errors=errors)
            p.evaluate("PE_CFG.refresh(true)"); p.wait_for_timeout(400)
            check(p.evaluate("PE_V2.on()") is want and p.evaluate("PE_V2.drop()") is (not want), f"sample 20: install {iid[:4]} is {'in' if want else 'out'}")
            p.context.close()
        net = Net(); net.cfg = {"referral_ui": True, "updates_ui": False}
        p = new_page(br, net, ls=base_ls(pe_first=now_ms - 3 * DAY, pe_ret_fl=1), errors=errors)
        p.evaluate("PE_CFG.refresh(true)"); p.wait_for_timeout(300)
        check(p.evaluate("PE_V2.arm()") == "100000", "the arm string follows the flags")
        p.evaluate("PE_V2.ev('d_set',{s:'sound',v:'on'})")
        check([e["p"]["a"] for e in v2events(p) if e["e"] == "d_set"] == ["100000"], "events carry the arm")
        p.context.close()
    check.done(errors)


if __name__ == "__main__":
    main()
