#!/usr/bin/env python3
"""A real desync must end the match on ONE shared screen, never with two opposite cards.
Two pages play a real private 1v1 through the real relay; the guest's own simulation is then mutated
locally (an hp change nobody else applies), so the next hash exchange disagrees. Then:
  1. the relay ends the room with no winner and reason "desync";
  2. both pages show the SAME card (Draw), not host Victory / guest Defeat;
  3. the local result path cannot preempt that card (the relay's verdict is the only one shown).
    python3 tests/test_mp_desync_abort.py [--host webkit] [--guest chromium] [--secs 25]
Single-player is untouched; this only runs with ?mp&mpbase=..."""
import argparse, json, sys, time, urllib.request
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa
except Exception: print('WARNING: tests/pw_common.py not found', file=sys.stderr)
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).parent / "mp"))
from mp_relay import Relay

ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()
INIT = "try{localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;"
ADMIN = "test-admin-secret-0123456789"
fails = []

def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg, flush=True)
    if not ok: fails.append(msg)

def room(base, code):
    req = urllib.request.Request(base + "/v1/mp/admin/stats?room=" + code, headers={"authorization": "Bearer " + ADMIN})
    try:
        with urllib.request.urlopen(req, timeout=5) as r: return (json.loads(r.read()) or {}).get("room") or {}
    except Exception as e: return {"err": str(e)}

def open_page(br, base, name):
    ctx = br.new_context(viewport={"width": 1100, "height": 620}); pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)) if "EncodingError" not in str(e) else None)
    pg.add_init_script(INIT); pg.goto(URL + f"?mp&mpbase={base}")
    pg.wait_for_selector("#mmMulti", state="visible", timeout=60000); return pg, errs

def run(a):
    with sync_playwright() as pw, Relay() as relay:
        bh = getattr(pw, a.host).launch(); bg = getattr(pw, a.guest).launch()
        H, he = open_page(bh, relay.base, "host"); G, ge = open_page(bg, relay.base, "guest")
        H.click("#mmMulti"); H.click("#mpCreate"); H.wait_for_selector("#mpCode", timeout=30000)
        invite = H.evaluate("PE_MPNET.S.invite"); code = H.evaluate("PE_MPNET.S.room")
        G.click("#mmMulti"); G.click("#mpJoin"); G.fill("#mpCodeIn", invite); G.click(".mpCiv[data-civ=eng]"); G.fill("#mpCodeIn", invite); G.click("#mpGo")
        G.wait_for_selector("#mpReady", timeout=30000); G.click("#mpReady")
        H.wait_for_function("/ready/.test(document.getElementById('mpSt').textContent)", timeout=30000)
        H.click("#mpReady")
        for p in (H, G): p.wait_for_function("PE_MPUI.st==='play'", timeout=180000)
        time.sleep(6)
        # hashes are agreeing on a live match before the fault
        hs, gs = H.evaluate("PE_MP.hashes"), G.evaluate("PE_MP.hashes")
        common = set(hs) & set(gs)
        check(len(common) >= 2 and not [k for k in common if hs[k] != gs[k]], f"hashes agree before the fault: {len(common)} common")
        # the guest's simulation drifts on its own (nothing the host applies)
        G.evaluate("(()=>{const u=units.find(u=>u.team===1&&!u.dead);u.hp-=3;return u.hp})()")
        t0 = time.time(); r = {}
        while time.time() - t0 < a.secs and r.get("status") != "ended": r = room(relay.base, code); time.sleep(1)
        res = r.get("result") or {}
        check(r.get("status") == "ended", f"the relay ended the room (status {r.get('status')})")
        check(res.get("winner") is None, f"the relay named no winner (winner {res.get('winner')!r})")
        check(res.get("reason") == "desync", f"the relay's reason is desync (reason {res.get('reason')!r})")
        for nm, p in (("host", H), ("guest", G)):
            try: p.wait_for_selector("#mpResult", timeout=30000)
            except Exception: pass
        rh = H.evaluate("document.getElementById('mpResult')?document.getElementById('mpResult').textContent:''")
        rg = G.evaluate("document.getElementById('mpResult')?document.getElementById('mpResult').textContent:''")
        check(rh == rg == "Draw", f"both pages show the same card (host {rh!r}, guest {rg!r})")
        check(not {rh, rg} & {"Victory", "Defeat"}, f"no page shows Victory or Defeat ({rh!r}, {rg!r})")
        # neither seat ever got a local end(): the sims never reached a winner, so the card can only be the relay's
        check(H.evaluate("PE_MP.result||null") is None and G.evaluate("PE_MP.result||null") is None, "no seat's local simulation ended the match")
        errs = he + ge; check(not errs, f"no page errors {errs[:3]}")
        bh.close(); bg.close()
    print("FAILED: %d" % len(fails) if fails else "ALL PASSED")
    return 1 if fails else 0

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--host", default="webkit"); ap.add_argument("--guest", default="chromium"); ap.add_argument("--secs", type=float, default=25)
    sys.exit(run(ap.parse_args()))
