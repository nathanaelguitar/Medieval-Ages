#!/usr/bin/env python3
"""Prove the short PIN join end to end through the real client page and a local relay.

    python3 tests/test_mp_pin_join.py [--host chromium] [--guest chromium]

The relay is mp-worker under `wrangler dev --local` (never Cloudflare, no deploy). The host is a real
WebGame page that clicks Create and shows a room code plus PIN; the guest is a real WebGame page that
types the code and a PIN and clicks Join. The test reads the JSON the browser actually receives:
  1. three wrong PINs return 403 bad_pin with attemptsLeft 9, 8, 7 (the request body carries room+pin);
  2. the right PIN returns 200 guestToken, the token is the one the relay mints for that room, and the
     guest socket enters the lobby (the host sees "Opponent connected");
  3. ten wrong PINs return attemptsLeft 9..0, the next try returns room_locked (also after an eviction
     that loses memory), and the long invite secret still joins the room.
It also measures whole-process workerd CPU from /proc/<pid>/schedstat around HTTP-only PIN batches
(the process-level approach of mp-worker/tools/loadsim.mjs) and prints the measured request and
response sizes. It never edits ios/WebGame.
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try:
    import pw_common  # noqa: F401  (blocks production Worker hosts from every browser context)
except Exception:
    print("WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked", file=sys.stderr)
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent / "mp"))
from mp_relay import Relay

ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()
MP_SECRET = "test-mp-secret-0123456789abcdef"  # what tests/mp/mp_relay.py passes as MP_SECRET
ADMIN = "test-admin-secret-0123456789"
PLAY_ID = "pinjoinprobe0001"
INIT = "try{localStorage.setItem('pe_tutorial_done','1')}catch(_){};window.PE_SKIP_INTRO=true;"

fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg, flush=True)
    if not ok:
        fails.append(msg)


def info(msg):
    print("INFO " + msg, flush=True)


def gap(msg):
    print("GAP  " + msg, flush=True)


# ------------------------------------------------------------------ tokens (mirror src/lib.js)

def b64u(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def unb64u(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def uid_from_join_secret(join_secret):
    return unb64u(join_secret)[:6].hex()


def mint_guest_token(code, uid, hard_expires_at):
    """mintToken(MP_SECRET, {r: code, s: "guest", u: uid, e: hardExpiresAt}) from src/lib.js."""
    body = b64u(json.dumps({"r": code, "s": "guest", "u": uid, "e": hard_expires_at}, separators=(",", ":")).encode())
    sig = hmac.new(MP_SECRET.encode(), b"tok|" + body.encode(), hashlib.sha256).digest()[:16]
    return body + "." + b64u(sig)


def token_payload(tok):
    return json.loads(unb64u(tok.split(".")[0]))


# ------------------------------------------------------------------ HTTP helpers

def post(base, path, body=None, timeout=20):
    data = json.dumps(body if body is not None else {}, separators=(",", ":")).encode()
    req = urllib.request.Request(base + path, data=data, method="POST", headers={"content-type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
    return status, json.loads(raw or b"{}"), len(data), len(raw), (time.time() - t0) * 1000.0


def get(base, path, timeout=20):
    try:
        with urllib.request.urlopen(base + path, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def admin(base, path, method="GET", body=None):
    data = json.dumps(body or {}, separators=(",", ":")).encode() if method == "POST" else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"authorization": "Bearer " + ADMIN, "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def wrong_pin(pin):
    return "0000" if pin != "0000" else "0001"


# ------------------------------------------------------------------ workerd CPU (same /proc method as test/helpers.mjs)

def workerd_cpu(pgid):
    """CPU seconds used by the workerd process(es) of the relay group (Linux /proc, test/helpers.mjs method).

    Prefers /proc/<pid>/schedstat (nanosecond resolution) over utime+stime (one 10 ms tick here)."""
    pids = subprocess.run(["pgrep", "-g", str(pgid)], capture_output=True, text=True).stdout.split()
    total = 0.0
    for pid in pids:
        try:
            if not re.search(r"^Name:\s+workerd", Path(f"/proc/{pid}/status").read_text(), re.M):
                continue
            sched = Path(f"/proc/{pid}/schedstat").read_text().split()
            total += int(sched[0]) / 1e9
        except (OSError, IndexError, ValueError):
            continue
    return total


def measure(label, n, fn, pgid):
    time.sleep(0.3)
    c0 = workerd_cpu(pgid)
    t0 = time.time()
    for i in range(n):
        fn(i)
    c1 = workerd_cpu(pgid)
    total_ms = (c1 - c0) * 1000.0
    per = total_ms / n
    wall = (time.time() - t0) * 1000.0 / n
    print("MEASURE %-22s %3d calls  %8.1f ms workerd CPU total  %6.3f ms CPU per call  %6.2f ms wall per call" % (label, n, total_ms, per, wall), flush=True)
    return per, total_ms, wall


def cpu_measurements(base, pgid):
    status, raw = get(base, "/v1/mp/health")
    check(status == 200 and json.loads(raw).get("ok") is True, "relay health is ok")
    # warm up V8 and isolate start-up so they do not land in the measured windows
    for _ in range(50):
        get(base, "/v1/mp/health")
    for _ in range(5):
        _, wc, _, _, _ = post(base, "/v1/mp/create", {"playId": PLAY_ID})
        for _ in range(2):
            post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": wc["room"], "pin": wrong_pin(wc["pin"])})
        _, rc, _, _, _ = post(base, "/v1/mp/create", {"playId": PLAY_ID})
        post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": rc["room"], "pin": rc["pin"]})
    time.sleep(0.5)

    health_ms, _, health_wall = measure("GET /health", 100, lambda i: get(base, "/v1/mp/health"), pgid)
    create_ms, _, create_wall = measure("POST /create", 20, lambda i: post(base, "/v1/mp/create", {"playId": PLAY_ID}), pgid)

    st, probe, crq, crs, _ = post(base, "/v1/mp/create", {"playId": PLAY_ID})
    status, bad, jrq, jrs, _ = post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": probe["room"], "pin": wrong_pin(probe["pin"])})
    sizes = {"create_request": crq, "create_response": crs, "join_request": jrq, "bad_pin_response": jrs}
    rooms = [post(base, "/v1/mp/create", {"playId": PLAY_ID})[1] for _ in range(10)]

    def wrong_once(i):
        c = rooms[i // 10]
        st, body, _, _, _ = post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": c["room"], "pin": wrong_pin(c["pin"])})
        if st != 403 or body.get("error") != "bad_pin":
            fails.append("CPU batch wrong PIN %d: %s %s" % (i, st, json.dumps(body)))

    wrong_ms, _, wrong_wall = measure("POST /join (bad PIN)", 100, wrong_once, pgid)

    right_rooms = [post(base, "/v1/mp/create", {"playId": PLAY_ID})[1] for _ in range(20)]
    right_ms, _, right_wall = measure("POST /join (right PIN)", 20,
                                      lambda i: post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": right_rooms[i]["room"], "pin": right_rooms[i]["pin"]}), pgid)

    locked_rooms = []
    for _ in range(10):
        _, lc, _, _, _ = post(base, "/v1/mp/create", {"playId": PLAY_ID})
        for _ in range(10):
            post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": lc["room"], "pin": wrong_pin(lc["pin"])})
        locked_rooms.append(lc)
    time.sleep(0.5)

    def locked_once(i):
        st, body, _, _, _ = post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": locked_rooms[i]["room"], "pin": locked_rooms[i]["pin"]})
        if st != 403 or body.get("error") != "room_locked":
            fails.append("CPU batch locked PIN %d: %s %s" % (i, st, json.dumps(body)))

    locked_ms, _, locked_wall = measure("POST /join (locked)", 10, locked_once, pgid)

    def room_stats(code):
        st, js = admin(base, "/v1/mp/admin/stats?room=" + code)
        s = ((js or {}).get("room") or {}).get("stats") or {}
        return {k: s.get(k) for k in ("alarms", "checkpoints", "connects", "turns")}

    miss_stats, hit_stats = room_stats(rooms[0]["room"]), room_stats(right_rooms[0]["room"])
    info("sizes (bytes): %s" % json.dumps(sizes))
    info("PIN miss room after init + 10 wrong PINs: %s" % json.dumps(miss_stats))
    info("PIN hit room after init + 1 right PIN:   %s" % json.dumps(hit_stats))
    info("request model per call (src/index.js, src/room.js, src/registry.js): create = 1 Worker HTTP + 2 DO RPC (registry.reserve, room.init) + 3 SQLite row writes (day, checkpoint, setAlarm); PIN miss = 1 Worker HTTP + 1 DO RPC + 1 row write (checkpoint of the counter); PIN hit = 1 Worker HTTP + 1 DO RPC + 1 row write (the join checkpoint; the room total is 2 with init); room_locked = 1 Worker HTTP + 1 DO RPC + 0 row writes")
    marginal = {k: round(v - health_ms, 3) for k, v in (("create", create_ms), ("join_bad_pin", wrong_ms), ("join_right_pin", right_ms), ("join_locked", locked_ms))}
    info("marginal workerd CPU per call above the GET /health floor (%.3f ms): %s" % (health_ms, json.dumps(marginal)))
    return {"health_ms": health_ms, "create_ms": create_ms, "wrong_join_ms": wrong_ms, "locked_join_ms": locked_ms,
            "right_join_ms": right_ms, "sizes": sizes, "pin_miss_room": miss_stats, "pin_hit_room": hit_stats,
            "marginal_ms": marginal,
            "wall": {"health": health_wall, "create": create_wall, "wrong": wrong_wall, "right": right_wall, "locked": locked_wall}}


# ------------------------------------------------------------------ browser helpers

def open_page(br, base, name):
    ctx = br.new_context(viewport={"width": 1100, "height": 620})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)) if "EncodingError" not in str(e) else None)
    pg.on("console", lambda m: print("[%s] console %s: %s" % (name, m.type, m.text[:200]), flush=True) if m.type == "error" else None)
    pg.add_init_script(INIT)
    pg.goto(URL + "?mp&mpbase=" + base)
    pg.wait_for_selector("#mmMulti", state="visible", timeout=60000)
    return pg, errs


def open_join_form(page):
    page.click("#mmMulti")
    page.click("#mpJoin")
    page.wait_for_selector("#mpGo", timeout=30000)


def join_click(page, room, pin):
    page.fill("#mpCodeIn", room)
    page.fill("#mpPinIn", pin)
    with page.expect_response(lambda r: "/v1/mp/join" in r.url and r.request.method == "POST", timeout=30000) as got:
        page.click("#mpGo")
    resp = got.value
    sent = json.loads(resp.request.post_data) if resp.request.post_data else None
    return resp.status, resp.json(), sent


def join_status(page):
    return page.evaluate("(()=>{const e=document.getElementById('mpSt');return e?{text:e.innerText,err:/mpErr/.test(e.className)}:null})()")


def browser_flow(pw, a, base):
    def launch(name):
        kwargs = {"args": ["--disable-dev-shm-usage"]} if name == "chromium" else {}
        return getattr(pw, name).launch(**kwargs)

    bh, bg = launch(a.host), launch(a.guest)
    try:
        host, herr = open_page(bh, base, "host")
        guest, gerr = open_page(bg, base, "guest")

        # 1. the host creates a room through the real UI; the create response carries the code and PIN
        host.click("#mmMulti")
        with host.expect_response(lambda r: "/v1/mp/create" in r.url and r.request.method == "POST", timeout=60000) as got:
            host.click("#mpCreate")
        create = got.value.json()
        host.wait_for_selector("#mpCode", timeout=60000)
        shown_code = host.inner_text("#mpCode").strip()
        overlay = host.inner_text("#mpOv")
        check(re.fullmatch(r"[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{6}", create.get("room", "")) is not None,
              "create returned a 6 character room code (%s)" % create.get("room"))
        check(re.fullmatch(r"\d{4}", create.get("pin", "")) is not None, "create returned a 4 digit PIN (%s)" % create.get("pin"))
        check(shown_code == create["room"] and create["pin"] in overlay and "PIN" in overlay,
              "the host screen shows the room code and the PIN (code %s, overlay has PIN %s)" % (shown_code, create["pin"]))
        info("create body: %s" % json.dumps({k: create[k] for k in ("room", "pin", "shortCode")}))

        # 2. three wrong PINs from the real guest page
        open_join_form(guest)
        w = wrong_pin(create["pin"])
        gap_shown = False
        for i in range(3):
            status, body, sent = join_click(guest, create["room"], w)
            left = 9 - i
            print("JOIN wrong attempt %d: request %s -> %d %s" % (i + 1, json.dumps(sent), status, json.dumps(body)), flush=True)
            check(sent is not None and sent.get("room") == create["room"] and sent.get("pin") == w,
                  "the browser sent {room, pin} on attempt %d (%s)" % (i + 1, json.dumps(sent)))
            check(status == 403 and body.get("error") == "bad_pin" and body.get("attemptsLeft") == left,
                  "wrong PIN %d -> 403 bad_pin attemptsLeft %d (body %s)" % (i + 1, left, json.dumps(body)))
            ui = join_status(guest) or {}
            if i == 0:
                info('join screen after a wrong PIN: class err=%s text="%s"' % (ui.get("err"), ui.get("text")))
            if not gap_shown and "bad_pin" not in (ui.get("text") or "") and str(left) not in (ui.get("text") or ""):
                gap("the join screen does not show bad_pin or attemptsLeft (errText() in ios/WebGame/mpui.js has no bad_pin/room_locked entry); the browser receives the exact body above")
                gap_shown = True

        # 3. the right PIN returns the token the relay mints, and the guest enters the lobby
        status, body, sent = join_click(guest, create["room"], create["pin"])
        print("JOIN right attempt: request %s -> %d %s" % (json.dumps(sent), status, json.dumps(body)), flush=True)
        check(status == 200 and body.get("room") == create["room"], "right PIN -> 200 for room %s" % create["room"])
        expected = mint_guest_token(create["room"], uid_from_join_secret(create["joinSecret"]), create["hardExpiresAt"])
        check(body.get("guestToken") == expected, "PIN guestToken is byte-identical to the token the relay mints for this room")
        info("PIN token payload: %s" % json.dumps(token_payload(body.get("guestToken", ""))))
        guest.wait_for_function("PE_MPNET.S.state==='lobby'", timeout=30000)
        check(guest.evaluate("PE_MPNET.S.seat===1 && PE_MPNET.S.room==='" + create["room"] + "'"),
              "guest page is in the lobby as seat 1 of room %s" % create["room"])
        host.wait_for_function("/Opponent connected/.test((document.getElementById('mpSt')||{}).textContent||'')", timeout=30000)
        check(True, "host sees \"Opponent connected\" after the right PIN")

        # the long secret path returns the same minted token for its own room
        st2, c2, _, _, _ = post(base, "/v1/mp/create", {"playId": PLAY_ID})
        st3, j2, _, _, _ = post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": c2["room"], "secret": c2["joinSecret"]})
        exp2 = mint_guest_token(c2["room"], uid_from_join_secret(c2["joinSecret"]), c2["hardExpiresAt"])
        check(st3 == 200 and j2.get("guestToken") == exp2,
              "the long secret path returns the same minted guest token (room %s)" % c2["room"])
        info("secret token payload: %s" % json.dumps(token_payload(exp2)))

        # 4. ten wrong PINs lock the room; the lock survives an eviction that loses memory; the secret still works
        st, lockroom, _, _, _ = post(base, "/v1/mp/create", {"playId": PLAY_ID})
        lock_guest, lerr = open_page(bg, base, "lock")
        open_join_form(lock_guest)
        lw = wrong_pin(lockroom["pin"])
        for i in range(10):
            status, body, sent = join_click(lock_guest, lockroom["room"], lw)
            left = 9 - i
            print("LOCK wrong attempt %d: request %s -> %d %s" % (i + 1, json.dumps(sent), status, json.dumps(body)), flush=True)
            check(status == 403 and body.get("error") == "bad_pin" and body.get("attemptsLeft") == left,
                  "wrong PIN %d -> 403 bad_pin attemptsLeft %d (body %s)" % (i + 1, left, json.dumps(body)))
        st, ev = admin(base, "/v1/mp/admin/evict?room=" + lockroom["room"] + "&lose=1", "POST")
        check(st == 200 and ev.get("ok") is True, "room state evicted with unflushed memory lost (test hook)")
        status, body, sent = join_click(lock_guest, lockroom["room"], lockroom["pin"])
        print("LOCK right attempt after the lock: request %s -> %d %s" % (json.dumps(sent), status, json.dumps(body)), flush=True)
        check(status == 403 and body == {"error": "room_locked"}, "the right PIN after 10 wrong tries -> 403 room_locked (body %s)" % json.dumps(body))
        check(lock_guest.evaluate("PE_MPNET.S.state") == "idle", "the locked guest page did not enter the lobby")
        st, sj, _, _, _ = post(base, "/v1/mp/join", {"playId": PLAY_ID, "room": lockroom["room"], "secret": lockroom["joinSecret"]})
        check(st == 200 and sj.get("guestToken") == mint_guest_token(lockroom["room"], uid_from_join_secret(lockroom["joinSecret"]), lockroom["hardExpiresAt"]),
              "the long secret still joins the locked room (200 with the minted guestToken)")
        lock_ui = join_status(lock_guest) or {}
        info('join screen after room_locked: class err=%s text="%s"' % (lock_ui.get("err"), lock_ui.get("text")))

        check(not herr and not gerr and not lerr, "no page errors (%s)" % ((herr + gerr + lerr)[:3],))
    finally:
        bh.close()
        bg.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="chromium")
    ap.add_argument("--guest", default="chromium")
    a = ap.parse_args()
    with Relay({"MP_CODE_ONLY": "1"}) as relay:
        print("relay %s (wrangler dev --local, MP_CODE_ONLY=1)" % relay.base, flush=True)
        pgid = os.getpgid(relay.p.pid)
        got = cpu_measurements(relay.base, pgid)
        print("CPU measurements (ms of workerd CPU per call): %s" % json.dumps({k: v for k, v in got.items() if k.endswith("_ms")}), flush=True)
        with sync_playwright() as pw:
            browser_flow(pw, a, relay.base)
    print("FAILED: %d" % len(fails) if fails else "ALL PASSED", flush=True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
