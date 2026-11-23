#!/usr/bin/env python3
"""PE_NOTEL (ios/WebGame/notel.js): automated runs never reach the production Workers. Headless WebKit AND Chromium, file://.
    python3 tests/test_notel.py [--browser webkit|chromium] [--secs 60]
a. navigator.webdriver (every Playwright browser): a full session (main menu, world start, --secs of play, config refresh, feedback, referral, notify) makes ZERO
   requests to a production Worker host (counted at the network layer, before any route) and ZERO beacons; PET is inert; nothing hits a mock either.
   The same on the live-site origin (medieval-ages.pages.dev served by a route): the sign-in gate makes no play Worker request.
b. ?telforce=<mock>: the same session DOES send, to the mock only (beacon batches, /v1/config), never to production; ?telforce=<production url> is refused.
c. A simulated native shell (webdriver hidden, OE_NATIVE_INTRO injected, file://) DOES send to the (mocked) production host: the real apps keep their telemetry.
   The same shell with ?notel does not.
Nothing leaves the machine: production hosts are only ever routed to a local handler or aborted (tests/pw_common.py)."""
import argparse, json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import pw_common
from playwright.sync_api import sync_playwright
from _retention_helpers import BEACON, PROD_HOST, Checker, base_ls

ROOT = Path(__file__).resolve().parents[1]
URL = (ROOT / "ios" / "WebGame" / "index.html").as_uri()
PROD_PLAY = "medieval-ages-play.iamrapidrocket.workers.dev"
HIDE_WEBDRIVER = "try{Object.defineProperty(Navigator.prototype,'webdriver',{get:function(){return false},configurable:true})}catch(_){};"
NATIVE = "window.OE_NATIVE_INTRO=true;"


def mock_server():
    hits = []
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _do(self):
            n = int(self.headers.get("content-length") or 0); body = self.rfile.read(n).decode("utf-8", "replace") if n else ""
            hits.append({"m": self.command, "p": self.path, "b": body})
            self.send_response(200); self.send_header("access-control-allow-origin", "*"); self.send_header("access-control-allow-headers", "*")
            self.send_header("content-type", "application/json"); self.end_headers(); self.wfile.write(b"{}")
        do_GET = do_POST = do_OPTIONS = _do
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, hits


def session(br, init, query="", secs=60, errors=None, setup=None, viewport=(1100, 620)):
    """menu -> world start -> `secs` of play, poking every telemetry / config / referral entry point. Returns (page, urls seen at the network layer)."""
    ctx = br.new_context(viewport={"width": viewport[0], "height": viewport[1]})
    urls = []
    ctx.on("request", lambda r: urls.append(r.url))
    if setup: setup(ctx)
    p = ctx.new_page()
    if errors is not None:
        p.on("pageerror", lambda e: None if ("EncodingError" in str(e) or "NotReadableError" in str(e) or "Fetch API cannot load" in str(e) or "access control checks" in str(e) or "Load failed" in str(e)) else errors.append(str(e)))
    seed = json.dumps(base_ls(pe_first=1))
    p.add_init_script("try{if(!sessionStorage.__seed){sessionStorage.__seed=1;var S=%s;for(var k in S)localStorage.setItem(k,S[k])}}catch(_){};window.PE_SKIP_INTRO=true;" % seed + init + BEACON)
    p.goto(URL + query + "#menu"); p.wait_for_timeout(2500)
    p.evaluate("PET.ev('notel_probe',{})")
    p.evaluate("PET.flush()")
    p.evaluate("PE_CFG.refresh(true)")
    p.evaluate("PET.notify('a@example.com',1).catch(()=>0); PET.post('/feedback',{msg:'x'}); PE_REFERRAL.refresh()")
    p.goto(URL + query + "#world"); p.wait_for_timeout(1800)
    p.evaluate("PE_ROAM.begin()"); p.wait_for_function("PE_ROAM.ready", timeout=90000)
    for _ in range(max(1, secs // 5)):
        p.evaluate("PE_ROAM.ff(5)"); p.wait_for_timeout(5000)
    p.evaluate("PET.flush()"); p.wait_for_timeout(500)
    return p, urls


def prod(urls): return [u for u in urls if pw_common.PROD.match(u)]
def beacon_count(p): return p.evaluate("window.__bn||0")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default=""); ap.add_argument("--secs", type=int, default=60); a = ap.parse_args()
    check = Checker(); errors = []
    srv, hits = mock_server(); mock = f"http://127.0.0.1:{srv.server_address[1]}"
    with sync_playwright() as pw:
        for bn in ([a.browser] if a.browser else ["webkit", "chromium"]):
            br = getattr(pw, bn).launch(); tag = bn
            # a. webdriver: silence
            before = len(pw_common.BLOCKED); hits.clear()
            p, urls = session(br, "", secs=a.secs, errors=errors)
            check(p.evaluate("navigator.webdriver") is True, f"{tag}: the automation flag is set")
            check(p.evaluate("PE_NOTEL()") is True and p.evaluate("PE_NOTEL.why()") == "webdriver", f"{tag}: PE_NOTEL() is true, reason webdriver")
            check(p.evaluate("[PET.has, PET.url, PET.enabled()]") == [False, "", False], f"{tag}: PET is inert")
            check(prod(urls) == [] and len(pw_common.BLOCKED) == before, f"{tag}: ZERO requests to production hosts in a {a.secs} s session ({prod(urls)[:2]})")
            check(beacon_count(p) == 0 and not hits, f"{tag}: ZERO beacons, nothing sent to any mock ({beacon_count(p)} beacons, {len(hits)} mock hits)")
            check(p.evaluate("PET.post('/feedback',{})") is False and p.evaluate("PE_CFG.refresh(true)") is False, f"{tag}: feedback post and config refresh are no-ops")
            check(p.evaluate("typeof PE_ROAM!=='undefined'&&PE_ROAM.active") is True, f"{tag}: the world was really running")
            p.context.close()
            # a2. the live-site origin (route-served), webdriver on: the sign-in gate and everything else stay silent
            ctx = br.new_context(viewport={"width": 1100, "height": 620}); urls = []; ctx.on("request", lambda r: urls.append(r.url))
            def serve(route):
                path = route.request.url.split("medieval-ages.pages.dev", 1)[1].split("?")[0].split("#")[0] or "/"
                f = ROOT / "ios" / "WebGame" / ("index.html" if path in ("/", "") else path.lstrip("/"))
                if not f.is_file(): return route.fulfill(status=404, body="nf")
                import mimetypes; route.fulfill(status=200, content_type=mimetypes.guess_type(str(f))[0] or "application/octet-stream", body=f.read_bytes())
            ctx.route("https://medieval-ages.pages.dev/**", serve); ctx.route("https://accounts.google.com/**", lambda r: r.abort())
            q = ctx.new_page(); q.add_init_script("window.PE_SKIP_INTRO=true;try{localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1')}catch(_){}")
            q.goto("https://medieval-ages.pages.dev/index.html#menu"); q.wait_for_timeout(6000)
            check(q.evaluate("PE_NOTEL()") is True and prod(urls) == [], f"{tag}: live-site origin under webdriver: no production Worker request ({prod(urls)[:2]})")
            ctx.close()
            # b. telforce
            hits.clear(); before = len(pw_common.BLOCKED)
            p, urls = session(br, "", query="?telforce=" + mock, secs=25, errors=errors)
            check(p.evaluate("[PE_NOTEL(), PET.has, PET.url]") == [False, True, mock], f"{tag}: ?telforce lifts the block toward the mock only")
            paths = [h["p"] for h in hits]
            check(any(h["b"] and "notel_probe" in h["b"] for h in hits) or beacon_count(p) > 0, f"{tag}: the beacon batch went to the mock (beacons {beacon_count(p)}, mock hits {paths})")
            check(any(x.startswith("/v1/config") for x in paths), f"{tag}: the config fetch went to the mock ({paths})")
            check(prod(urls) == [] and len(pw_common.BLOCKED) == before, f"{tag}: nothing went to a production host with telforce on")
            p.context.close()
            hits.clear()
            p, urls = session(br, "", query="?telforce=https://" + PROD_HOST, secs=5, errors=errors)
            check(p.evaluate("PE_NOTEL()") is True and prod(urls) == [] and beacon_count(p) == 0, f"{tag}: ?telforce=<production url> is refused")
            p.context.close()
            # c. simulated native shell
            seen = {"stats": [], "play": []}
            def prod_mock(ctx):
                def h(kind):
                    def f(route):
                        seen[kind].append(route.request.url)
                        route.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"}, body="{}")
                    return f
                ctx.route(f"**://{PROD_HOST}/**", h("stats")); ctx.route(f"**://{PROD_PLAY}/**", h("play"))
            p, urls = session(br, HIDE_WEBDRIVER + NATIVE, secs=25, errors=errors, setup=prod_mock)
            check(p.evaluate("navigator.webdriver") is False and p.evaluate("PE_NOTEL()") is False, f"{tag}: native shell (file:// + OE_NATIVE_INTRO, no webdriver): PE_NOTEL() false")
            check(p.evaluate("[PET.has, PET.enabled()]") == [True, True] and p.evaluate("PET.url").endswith("workers.dev"), f"{tag}: native shell: PET active on the production URL")
            bc = p.evaluate("window.__bc"); check(any(PROD_HOST in b["u"] and "notel_probe" in b["b"] for b in bc), f"{tag}: native shell: the beacon batch targets the (mocked) production host ({len(bc)} batches)")
            check(any("/v1/config" in u for u in seen["stats"]), f"{tag}: native shell: the config fetch goes to the (mocked) production host ({seen['stats'][:3]})")
            p.context.close()
            seen["stats"].clear(); seen["play"].clear()
            p, urls = session(br, HIDE_WEBDRIVER + NATIVE, query="?notel", secs=5, errors=errors, setup=prod_mock)
            check(p.evaluate("PE_NOTEL()") is True and beacon_count(p) == 0 and not seen["stats"] and not seen["play"], f"{tag}: native shell + ?notel stays silent")
            p.context.close(); br.close()
            # d. layer 2 on the real send path: an unmuted client (old build / native shell), no beacon stub, no mock route. A dead proxy makes a leak impossible
            #    whatever happens; pw_common must abort the beacon batch and the config fetch itself.
            br = getattr(pw, bn).launch(proxy={"server": "http://127.0.0.1:1"})
            ctx = br.new_context(); urls = []; ctx.on("request", lambda r: urls.append((r.method, r.url)))
            before = len(pw_common.BLOCKED)
            q = ctx.new_page()
            q.add_init_script(HIDE_WEBDRIVER + NATIVE + "try{var S=%s;for(var k in S)localStorage.setItem(k,S[k])}catch(_){};window.PE_SKIP_INTRO=true;" % json.dumps(base_ls(pe_first=1)))
            q.goto(URL + "#menu"); q.wait_for_timeout(2500)
            q.evaluate("PET.ev('notel_probe',{})"); q.evaluate("PET.flush()"); q.evaluate("PE_CFG.refresh(true)"); q.wait_for_timeout(1500)
            bl = pw_common.BLOCKED[before:]
            check(q.evaluate("PE_NOTEL()") is False and any(PROD_HOST in u for _, u in urls), f"{tag}: layer 2: the unmuted client really tries the production Worker ({len(urls)} requests)")
            check(any(u.rstrip("/").endswith(PROD_HOST) for u in bl) and any("/v1/config" in u for u in bl), f"{tag}: layer 2: pw_common aborted the real beacon batch and the config fetch ({[u[-30:] for u in bl]})")
            ctx.close(); br.close()
    check.done(errors)


main()
