"""Shared helpers for the retention tests (test_remote_config / test_telemetry_events / test_settings_updates / test_review_prompt).
Pages load file:// like the apps. Playwright sets navigator.webdriver, so the game (notel.js) sends nothing to a Worker unless the page is told
where the mock is: new_page seeds localStorage.pe_telforce=https://HOST, a mock host. The stats Worker is never contacted: sendBeacon is captured in the page and every request to the
mock host is fulfilled by a route (config, /notify, /feedback ...), so no test data leaves the machine."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()
WORKER = ROOT / "telemetry-worker"
PROD_HOST = "medieval-ages-stats.iamrapidrocket.workers.dev"   # the real Worker: no test may reach it (tests/pw_common.py aborts it; the game refuses it under webdriver, ios/WebGame/notel.js)
HOST = "tel-mock.test"   # the mock endpoint these tests force the game to use (?telforce / localStorage.pe_telforce), see docs/TELEMETRY_TESTING.md

BEACON = """window.__bc=[];window.__bn=0;navigator.sendBeacon=function(u,b){window.__bn++;try{b.text().then(function(t){window.__bc.push({u:String(u),b:t})})}catch(e){}return true};"""


class Net:
    """Records and answers every request to the Worker host. cfg: dict served at /v1/config; cfg_mode: ok|500|abort|hang|garbage."""
    def __init__(self):
        self.reqs = []; self.cfg = {}; self.cfg_mode = "ok"; self.notify_status = 204

    def handler(self, route):
        r = route.request; u = r.url; path = u.split(HOST, 1)[-1]
        self.reqs.append({"path": path, "method": r.method, "body": r.post_data})
        h = {"access-control-allow-origin": "*", "access-control-allow-headers": "*", "access-control-allow-methods": "*"}
        if r.method == "OPTIONS": return route.fulfill(status=204, headers=h)
        if path.startswith("/v1/config"):
            if self.cfg_mode == "abort": return route.abort()
            if self.cfg_mode == "500": return route.fulfill(status=500, headers=h, body="no")
            if self.cfg_mode == "garbage": return route.fulfill(status=200, headers=h, body="<html>", content_type="application/json")
            if self.cfg_mode == "hang": return  # never answered: the page must not wait
            return route.fulfill(status=200, headers={**h, "cache-control": "no-store"}, body=json.dumps(self.cfg), content_type="application/json")
        if path.startswith("/notify"): return route.fulfill(status=self.notify_status, headers=h)
        return route.fulfill(status=204, headers=h)

    def n(self, prefix): return sum(1 for x in self.reqs if x["path"].startswith(prefix))
    def last(self, prefix): return next((x for x in reversed(self.reqs) if x["path"].startswith(prefix)), None)


def new_page(br, net=None, ls=None, hash_="#menu", ua=None, bridge=None, viewport=(1100, 620), errors=None, init=""):
    """ls: localStorage seed applied ONCE per tab (survives reload via sessionStorage, so reloads keep what the page stored).
    bridge: names of window.webkit.messageHandlers to stub (each records its posts in window.__posts[name])."""
    kw = {"viewport": {"width": viewport[0], "height": viewport[1]}}
    if ua: kw["user_agent"] = ua
    ctx = br.new_context(**kw)
    if net: ctx.route(f"**://{HOST}/**", net.handler)
    p = ctx.new_page()
    if errors is not None:
        # EncodingError: Linux WebKit cannot decode the audio banks. "Fetch API cannot load ...": WebKit reports a request the test deliberately
        # aborted/failed (offline simulation) as a page error; the page code catches those fetch rejections.
        p.on("pageerror", lambda e: None if ("EncodingError" in str(e) or "NotReadableError" in str(e) or "Fetch API cannot load" in str(e) or "access control checks" in str(e)) else errors.append(str(e)))
    seed = "" if ls is None else "if(!sessionStorage.__seed){sessionStorage.__seed=1;var S=%s;for(var k in S)localStorage.setItem(k,S[k])}" % json.dumps(ls)
    br_js = ""
    if bridge:
        br_js = "window.__posts={};window.webkit={messageHandlers:{%s}};" % ",".join(
            "%s:{postMessage:function(m){(window.__posts['%s']=window.__posts['%s']||[]).push(m)}}" % (n, n, n) for n in bridge)
    p.add_init_script("try{" + seed + "}catch(_){};try{localStorage.setItem('pe_telforce','https://%s')}catch(_){};window.PE_SKIP_INTRO=true;" % HOST + BEACON + br_js + init)
    p.goto(URL + hash_)
    p.wait_for_timeout(2500)
    return p


def base_ls(**extra):
    d = {"pe_civ": "spa", "pe_foe": "fra", "pe_tutorial_done": "1", "pe_first_run": "1"}
    d.update({k: str(v) for k, v in extra.items()})
    return d


def beacons(p):
    """Flush the page's PET queue and return every event sent so far as dicts (with the batch's iid/day)."""
    p.evaluate("PET.flush()")
    try: p.wait_for_function("window.__bc.length >= window.__bn", timeout=8000)   # every beacon body is read asynchronously: wait for all of them, not a fixed 150 ms
    except Exception: pass
    out = []
    for b in p.evaluate("window.__bc"):
        j = json.loads(b["b"])
        for e in j.get("ev", []): out.append({**e, "_day": j.get("day"), "_iid": j.get("iid"), "_body": b["b"]})
    return out


def wait_event(p, name, timeout=10.0):
    """Poll (not a fixed wait) until an event `name` was sent, up to `timeout` s; returns the beacons either way."""
    import time
    t0 = time.time(); ev = beacons(p)
    while not any(e["e"] == name for e in ev) and time.time() - t0 < timeout:
        p.wait_for_timeout(250); ev = beacons(p)
    return ev


def settle(p):
    """After a reload: the page and its retention module are up (poll), then a short grace for events the load emits."""
    p.wait_for_load_state("load")
    try: p.wait_for_function("window.PET && window.PE_RET", timeout=15000)
    except Exception: pass
    p.wait_for_timeout(800)


def names(p): return [e["e"] for e in beacons(p)]


def node_json(code):
    r = subprocess.run(["node", "--input-type=module", "-e", code], cwd=str(WORKER), capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr)
    return json.loads(r.stdout)


class Checker:
    def __init__(self): self.fails = []
    def __call__(self, ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: self.fails.append(msg)
    def done(self, errors=None):
        if errors is not None: self(not errors, f"no page errors {errors[:3]}")
        print(("FAILED: %d" % len(self.fails)) if self.fails else "ALL PASS")
        sys.exit(1 if self.fails else 0)
