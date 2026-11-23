#!/usr/bin/env python3
"""Recruit Your Army (ios/WebGame/referral.js) against a mock play Worker, in Playwright WebKit, loaded from file:// as the app loads it.

    python3 tests/test_referral_ui.py [--browser webkit|chromium] [--html path/to/index.html]

The mock Worker is a tiny local http server in this file (it implements the endpoints the page calls and records every request).
The flag is the local default `window.PE_FLAGS_LOCAL`; the platform is Android through the user agent (web installs never count).
 1. Flag OFF: no button, no settings row, no Recruit screen, no promo, NO request to the Worker, no id stored, a ?ref= link is ignored.
 2. Flag ON: invite button on the title screen only, settings rows; nothing is requested before the notice is accepted ("Not now" sends nothing).
 3. Progress comes from the server ("N / 5 recruited", shields); offline shows "Connect to see your recruits" and no stale count.
 4. Share sheet (navigator.share) with the link and the code, copy-link fallback, copy button; telemetry events.
 5. Enter-a-code: hidden from the menu until a first match is finished (shown from Settings), validation, server errors, success.
 6. Match start/complete are sent only for a player in the programme, never for the tutorial; resign is reported as such.
 7. Rewards: empty catalog shows nothing and redeemReward() refuses; a catalog entry shows Claim, records it, says "Reward unlocked".
 8. One-time promo card (flag referral_promo_card, OFF by default): after the first finished match, on the title screen, once.
 9. Deep link ?ref=CODE prefills the code box; web installs get no id; Spanish strings; no review/rating wording; no page errors.
"""
import argparse, json, re, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ANDROID = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
CODE = "K7M29QXA"


class Mock:
    """State and request log of the fake play Worker."""
    def __init__(self):
        self.log, self.recruited, self.required, self.rewards = [], 2, 5, []
        self.disabled, self.under_review = False, 0

    def reset(self):
        self.log.clear(); self.recruited, self.rewards, self.disabled, self.under_review = 2, [], False, 0

    def paths(self):
        return [f"{m} {p}" for m, p, _, _ in self.log]


def make_server(mock):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def _send(self, status, obj=None):
            body = json.dumps(obj if obj is not None else {}).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("access-control-allow-origin", "*")
            self.send_header("access-control-allow-headers", "content-type, authorization")
            self.send_header("access-control-allow-methods", "GET, POST, OPTIONS")
            self.send_header("content-length", str(len(body)))
            self.end_headers(); self.wfile.write(body)

        def do_OPTIONS(self): self._send(204)

        def _handle(self, method):
            n = int(self.headers.get("content-length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            auth = self.headers.get("authorization", "")
            mock.log.append((method, self.path, body, auth))
            if mock.disabled: return self._send(403, {"error": "disabled"})
            if self.path == "/v1/install/register":
                return self._send(201, {"iid": "a" * 32, "token": "b" * 64, "eligible": True})
            if not re.match(r"^Bearer [0-9a-f]{32}\.[0-9a-f]{64}$", auth): return self._send(401, {"error": "unauthorized"})
            if self.path == "/v1/referral/me":
                return self._send(200, {"eligible": True, "code": CODE, "link": f"https://medieval-ages.pages.dev/invite/{CODE}", "recruited": mock.recruited,
                                        "required": mock.required, "pending": 0, "under_review": mock.under_review, "rewards": mock.rewards})
            if self.path == "/v1/referral/redeem":
                c = body.get("code")
                if c == "ZZZZZZZZ": return self._send(404, {"error": "unknown_code"})
                if c == CODE: return self._send(403, {"error": "self_referral"})
                return self._send(201, {"ok": True, "state": "pending"})
            if self.path == "/v1/match/start": return self._send(201, {"nonce": "c" * 32, "min_secs": 180})
            if self.path == "/v1/match/complete": return self._send(200, {"ok": True, "counted": "none"})
            if self.path == "/v1/entitlements/claim":
                return self._send(200, {"reward_id": body.get("reward_id"), "kind": "civ_dlc", "item_id": "civ_test", "state": "claimed"})
            return self._send(404, {"error": "not_found"})

        def do_GET(self): self._handle("GET")
        def do_POST(self): self._handle("POST")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def init_script(api, flags, catalog=None, extra=""):
    s = "window.PE_SKIP_INTRO=true;try{localStorage.setItem('pe_tutorial_done','1')}catch(_){}"
    s += f"window.PE_REFERRAL_API={json.dumps(api)};try{{localStorage.setItem('pe_telforce','https://tel-mock.test')}}catch(_){{}};"   # webdriver mutes the Workers (ios/WebGame/notel.js): telemetry goes to a dead mock host (the beacon stub reads it); the referral calls use PE_REFERRAL_API, an explicit mock, which wins
    if flags is not None: s += f"window.PE_FLAGS_LOCAL={json.dumps(flags)};"
    if catalog is not None: s += f"window.PE_REFERRAL_CATALOG={json.dumps(catalog)};"
    s += "window.__beacons=[];navigator.sendBeacon=(u,b)=>{b.text().then(t=>{try{__beacons.push(JSON.parse(t))}catch(_){}});return true};"
    return s + extra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="webkit")
    ap.add_argument("--html", default=str(ROOT / "ios" / "WebGame" / "index.html"))
    a = ap.parse_args()
    url = Path(a.html).resolve().as_uri()
    mock = Mock(); srv = make_server(mock); api = f"http://127.0.0.1:{srv.server_address[1]}"
    fails, errors = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    def open_page(ctx, flags, hash_="#menu", catalog=None, extra="", wait=1800, api_=None):
        # a fresh browser context per page: file:// pages share one localStorage, so scenarios must not leak state into each other
        # (fbe0f5d7 swallowed this fix of 5e8b604c: section 1's finished matches then showed the code field in section 2)
        c = br.new_context(viewport={"width": 844, "height": 390}, **({"user_agent": ANDROID} if ctx == "android" else {}))
        page = c.new_page()
        page.on("pageerror", lambda e, h=hash_: None if ("EncodingError: Decoding failed" in str(e) or "due to access control checks" in str(e)) else errors.append(f"[{h} {flags}] {e!r}"[:300]))
        page.add_init_script(init_script(api_ or api, flags, catalog, extra))
        page.goto(url + hash_)
        page.wait_for_timeout(wait)
        if flags and flags.get("referral_ui") and "#menu" in hash_:       # a loaded Spark is slow: wait for the title screen instead of trusting a fixed delay
            try: page.wait_for_selector("#rcBtn", state="visible", timeout=20000)
            except Exception: pass
        return page

    def vis(page, sel):
        return page.evaluate("(s)=>{const e=document.querySelector(s);if(!e)return false;const c=getComputedStyle(e);return c.display!=='none'&&c.visibility!=='hidden'&&e.getBoundingClientRect().width>0}", sel)

    def events(page):
        page.evaluate("PET.flush()"); page.wait_for_timeout(250)
        return page.evaluate("__beacons.flatMap(b=>b.ev).map(e=>({e:e.e,p:e.p}))")

    def card_text(page): return page.evaluate("document.getElementById('rcCard')?document.getElementById('rcCard').innerText:''")

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = "android"

        # ---- 1. flag OFF ----
        mock.reset()
        for label, flags in (("no flag", None), ("flag false", {"referral_ui": False, "referral_promo_card": True})):
            page = open_page(ctx, flags, "?ref=ABCDEFGH#menu", wait=2500)
            check(not vis(page, "#rcBtn"), f"flag off ({label}): the invite button is not visible")
            check(not vis(page, "#pmRecruit") and not vis(page, "#pmRecruitCode"), f"flag off ({label}): no Settings row")
            check(not vis(page, "#rcOv") and not vis(page, "#rcPromo"), f"flag off ({label}): no Recruit screen, no promo")
            page.evaluate("PET.ev('end',{win:true,t:300});PET.ev('camp_start',{c:'x',m:1,s:'a'});PET.ev('camp_end',{win:true,c:'x',m:1,s:'a',t:300})")
            page.wait_for_timeout(3500)
            check(not vis(page, "#rcPromo"), f"flag off ({label}): the promo card stays away even after a finished match")
            check(mock.log == [], f"flag off ({label}): not one request reached the Worker ({mock.paths()})")
            check(page.evaluate("localStorage.getItem('pe_ref_cred')") is None and page.evaluate("localStorage.getItem('pe_ref_pending')") is None, f"flag off ({label}): no id and no invite code stored")
            page.close()

        # ---- 2 + 3 + 4. flag ON ----
        mock.reset()
        FLAGS = {"referral_ui": True, "referral_promo_card": False}
        page = open_page(ctx, FLAGS, "#menu", extra="window.__shared=[];navigator.share=async d=>{__shared.push(d)};window.__clip=[];try{Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{__clip.push(t)}},configurable:true})}catch(_){}")
        check(vis(page, "#rcBtn"), "flag on: the invite button shows on the title screen")
        check(page.evaluate("(()=>{const b=document.getElementById('rcBtn').getBoundingClientRect();return b.width<=48&&b.height<=48})()"), "the invite button is small (CoC style)")
        check(page.evaluate("getComputedStyle(document.getElementById('pmRecruit')).display")!="none", "flag on: Settings (pause menu) has the Recruit Your Army row")
        check(mock.log == [], "nothing is requested until the player opens the screen")
        page.screenshot(path="/tmp/ref_menu.png") if False else None
        page.click("#rcBtn"); page.wait_for_timeout(400)
        check("anonymous invite ID" in card_text(page), "first open shows the one-time notice")
        check(mock.log == [], "the notice itself sends nothing")
        page.click("#rcNo"); page.wait_for_timeout(200)
        check(not vis(page, "#rcOv") and mock.log == [], "Not now closes it and still sends nothing")
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(1200)
        paths = mock.paths()
        check(paths[:2] == ["POST /v1/install/register", "GET /v1/referral/me"], f"after Continue: register then me ({paths})")
        t = card_text(page)
        check("2 / 5 recruited" in t, "progress is the server's: 2 / 5 recruited")
        check(page.evaluate("document.querySelectorAll('#rcShields b.on').length")==2 and page.evaluate("document.querySelectorAll('#rcShields b').length")==5, "five shields, two lit")
        check(CODE in t, "the invite code is shown")
        check(page.evaluate("JSON.parse(localStorage.getItem('pe_ref_cred')).iid")=="a"*32, "the server-issued id is stored (localStorage for now)")
        check(not vis(page, "#rcIn"), "the enter-a-code field is not on the first menu visit (no match finished yet)")
        check(re.search(r"review|rating|reseña|calificaci|\bAI\b|stars?\b", t, re.I) is None, "no review / rating / AI wording on the screen")
        page.screenshot(path="/tmp/ref_screen.png")
        # share
        page.click("#rcShare"); page.wait_for_timeout(300)
        sh = page.evaluate("__shared")
        check(len(sh)==1 and sh[0]["url"].endswith("/invite/"+CODE) and CODE in sh[0]["text"], f"navigator.share gets the link and the code ({sh})")
        page.evaluate("navigator.share=undefined"); page.click("#rcShare"); page.wait_for_timeout(300)
        check(page.evaluate("__clip")==[f"https://medieval-ages.pages.dev/invite/{CODE}"], "without a share sheet the link is copied")
        page.evaluate("__clip.length=0"); page.click("#rcCopy"); page.wait_for_timeout(300)
        check(len(page.evaluate("__clip"))==1, "Copy link copies")
        evs = events(page)
        names = [e["e"] for e in evs]
        check(names.count("referral_link_shared")==3 and {e["p"]["st"] for e in evs if e["e"]=="referral_link_shared"}=={"share","copy"}, "referral_link_shared telemetry (share / copy)")
        check(any(e["e"]=="invite_button_tapped" and e["p"].get("st")=="menu" for e in evs), "invite_button_tapped telemetry")
        check(any(e["e"]=="referral_verified" for e in evs), "referral_verified fires when the server count rises")
        for e in evs:
            check(CODE not in json.dumps(e) , "no invite code inside a telemetry event") if e["e"].startswith("referral") else None
        # progress follows the server
        mock.recruited, mock.under_review = 3, 1
        page.click("#rcCloseB"); page.click("#rcBtn"); page.wait_for_timeout(900)
        t = card_text(page)
        check("3 / 5 recruited" in t and "1 under review" in t, "progress updates from the server: 3 / 5 and 1 under review")
        check(page.evaluate("document.getElementById('rcBtn').innerText.trim()")=="3/5", "the button badge shows 3/5 once the programme has started")
        page.click("#rcCloseB")
        # settings rows only on the title? the pause row exists; the button is hidden off the title screen
        page.evaluate("document.getElementById('startOv').style.display='none'"); page.wait_for_timeout(1300)
        check(not vis(page, "#rcBtn"), "the invite button is hidden off the title screen (never in a match)")
        page.evaluate("document.getElementById('startOv').style.display='flex'")
        page.close()

        # ---- 5. enter a code ----
        mock.reset()
        page = open_page(ctx, FLAGS, "#menu")
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(900); page.click("#rcCloseB")
        check(not vis(page, "#rcIn"), "menu route: no code field before the first finished match")
        page.evaluate("document.getElementById('pmRecruitCode').click()"); page.wait_for_timeout(900)
        check(vis(page, "#rcIn") and "friend's code" in card_text(page), "Settings route: the code field is reachable")
        page.fill("#rcIn", "abc"); page.click("#rcUse"); page.wait_for_timeout(300)
        check("does not look right" in card_text(page) and not any("redeem" in p for p in mock.paths()), "a malformed code is refused locally")
        page.fill("#rcIn", "zzzz zzzz"); page.click("#rcUse"); page.wait_for_timeout(700)
        check("could not find" in card_text(page), "an unknown code shows the server's answer")
        page.fill("#rcIn", CODE); page.click("#rcUse"); page.wait_for_timeout(700)
        check("own code" in card_text(page), "the owner's own code is refused by the server")
        page.fill("#rcIn", "QWRT-2345"); page.click("#rcUse"); page.wait_for_timeout(1200)
        red = [b for m, p, b, _ in mock.log if p == "/v1/referral/redeem"]
        check(red and red[-1]["code"] == "QWRT2345", f"a good code is sent normalised ({red[-1:]})")
        check("Finish a full battle" in card_text(page), "success tells the player what counts")
        page.close()
        mock.reset()
        page = open_page(ctx, FLAGS, "#menu")
        page.evaluate("PET.ev('end',{win:true,t:300})")                   # a first finished match (local count only)
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(1000)
        check(vis(page, "#rcIn"), "after a first finished match the code field shows from the menu button too")
        page.close()

        # ---- 6. match reporting ----
        mock.reset()
        page = open_page(ctx, FLAGS, "#menu")
        page.evaluate("PET.ev('camp_start',{c:'x',m:1,s:'a'})"); page.wait_for_timeout(300)
        check(mock.log == [], "a player who never opened the Recruit screen sends no match calls")
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(900); page.click("#rcCloseB"); mock.log.clear()
        page.evaluate("PET.ev('start',{lv:1,tut:true,civ:'sco',foe:'eng'})"); page.wait_for_timeout(300)
        check(mock.log == [], "the tutorial is not reported")
        page.evaluate("PET.ev('camp_start',{c:'x',m:1,s:'a'})"); page.wait_for_timeout(500)
        page.wait_for_timeout(1500)
        page.evaluate("PET.ev('camp_end',{win:true,c:'x',m:1,s:'a',t:3})"); page.wait_for_timeout(500)
        ms = [(m, p, b, au) for m, p, b, au in mock.log if p.startswith("/v1/match")]
        check([p for _, p, _, _ in ms] == ["/v1/match/start", "/v1/match/complete"], f"campaign start and end are reported ({[p for _, p, _, _ in ms]})")
        check(ms and ms[0][2] == {"mode": "campaign"} and ms[1][2]["nonce"] == "c" * 32 and ms[1][2]["result"] == "win" and 1 <= ms[1][2]["secs"] <= 6, f"the nonce comes back with the result and the elapsed seconds ({ms[1:][:1]})")
        check(ms[0][3].startswith("Bearer " + "a" * 32 + "."), "calls carry the install token")
        mock.log.clear()
        page.evaluate("PET.ev('start',{lv:2,tut:false,civ:'sco',foe:'eng'})"); page.wait_for_timeout(400)
        page.evaluate("PET.ev('end',{win:false,t:5,r:true,lv:2})"); page.wait_for_timeout(500)
        check([b for _, p, b, _ in mock.log if p == "/v1/match/complete"][0]["result"] == "resign", "a resignation is reported as resign")
        mock.log.clear(); page.evaluate("PET.ev('end',{win:true,t:5,lv:2})"); page.wait_for_timeout(300)
        check(mock.log == [], "an end without a start sends nothing")
        page.close()
        # a real campaign start reaches the hook
        mock.reset()
        page = open_page(ctx, FLAGS, "#menu", extra="localStorage.setItem('pe_ref_cred',JSON.stringify({iid:'%s',token:'%s'}));" % ("a" * 32, "b" * 64), wait=1500)
        page.evaluate("location.hash='#camp=1sco'"); page.reload(); page.wait_for_timeout(2500)
        page.evaluate("document.getElementById('bfGo')&&document.getElementById('bfGo').click()"); page.wait_for_timeout(4000)
        check(any(p == "/v1/match/start" for _, p, _, _ in mock.log), f"the real game's campaign start is reported ({mock.paths()})")
        page.close()

        # ---- 7. rewards ----
        mock.reset(); mock.recruited = 5; mock.rewards = [{"reward_id": "civ_dlc_placeholder", "kind": "civ_dlc", "threshold": 5, "item_id": "civ_dlc_placeholder", "state": "ready"}]
        page = open_page(ctx, FLAGS, "#menu")
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(1000)
        check("5 / 5 recruited" in card_text(page) and not vis(page, "#rcClaim") and "Reward" not in card_text(page), "empty catalog: 5 / 5 shows, but no reward line and no Claim button")
        r = page.evaluate("PE_REFERRAL.redeemReward('civ_dlc_placeholder')")
        check(r["ok"] is False and not any("claim" in p for p in mock.paths()), "redeemReward refuses a reward that is not in the catalog (no request)")
        page.close()
        mock.reset(); mock.recruited = 5; mock.rewards = [{"reward_id": "civ_test", "kind": "civ_dlc", "threshold": 5, "item_id": "civ_test", "state": "ready"}]
        page = open_page(ctx, FLAGS, "#menu", catalog={"civ_test": {"title": {"en": "the Test Civilization", "es": "la Civilización de Prueba"}}})
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(1000)
        check(vis(page, "#rcClaim") and "the Test Civilization" in card_text(page), "catalog entry: reward title and Claim button show")
        page.evaluate("window.__unlocked=[];addEventListener('pe-reward-unlocked',e=>__unlocked.push(e.detail))")
        mock.rewards[0]["state"] = "claimed"
        page.click("#rcClaim"); page.wait_for_timeout(1000)
        check(any(p == "/v1/entitlements/claim" for _, p, _, _ in mock.log), "Claim records the entitlement on the server")
        check(page.evaluate("document.getElementById('rcToast').innerText")=="Reward unlocked" and page.evaluate("__unlocked")[0]["item_id"]=="civ_test", "'Reward unlocked' and the pe-reward-unlocked event")
        names = [e["e"] for e in events(page)]
        check("dlc_reward_earned" in names and "dlc_reward_redeemed" in names, "dlc_reward_earned / dlc_reward_redeemed telemetry")
        page.close()

        # ---- 3b. offline, disabled ----
        mock.reset()
        page = open_page(ctx, FLAGS, "#menu", api_="http://127.0.0.1:1", extra="localStorage.setItem('pe_ref_consent','1');")
        page.click("#rcBtn"); page.wait_for_timeout(1500)
        t = card_text(page)
        check("Connect to see your recruits" in t and "recruited" not in t.replace("see your recruits", ""), f"offline: 'Connect to see your recruits' and no invented progress ({t!r})")
        page.close()
        mock.reset(); mock.disabled = True
        page = open_page(ctx, FLAGS, "#menu")
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(1200)
        check(not vis(page, "#rcOv") and not vis(page, "#rcBtn"), "a server that answers 'disabled' hides the button and the screen")
        page.close()

        # ---- 8. promo card ----
        mock.reset()
        page = open_page(ctx, {"referral_ui": True, "referral_promo_card": True}, "#menu", wait=3500)
        check(not vis(page, "#rcPromo"), "promo: not shown before a first finished match")
        page.evaluate("PET.ev('camp_end',{win:true,c:'x',m:1,s:'a',t:300})"); page.wait_for_timeout(6000)
        check(vis(page, "#rcPromo"), "promo: shown on the title screen after the first finished match")
        check(re.search(r"review|rating|\bAI\b", page.inner_text("#rcPromo"), re.I) is None, "promo: no review / rating wording")
        page.click("#rcPromoNo"); page.wait_for_timeout(300)
        check(not vis(page, "#rcPromo") and mock.log == [], "promo: Not now closes it and sends nothing")
        page.reload(); page.wait_for_timeout(6000)
        check(not vis(page, "#rcPromo") and vis(page, "#rcBtn"), "promo: never again, the button stays")
        names = [(e["e"], e["p"]) for e in events(page)]
        page.close()
        page = open_page(ctx, {"referral_ui": True, "referral_promo_card": True}, "#menu", wait=1500)
        # (events of the first page were flushed in that page; check them via a fresh flow below)
        page.evaluate("localStorage.removeItem('pe_ref_promo');localStorage.removeItem('pe_ref_promo_wait');PET.ev('end',{win:true,t:9})"); page.wait_for_timeout(5500)
        check(vis(page, "#rcPromo"), "promo: shows once per install key")
        page.click("#rcPromoGo"); page.wait_for_timeout(500)
        evs = events(page)
        check(any(e["e"]=="promo_shown" for e in evs) and any(e["e"]=="promo_dismissed" and e["p"]["x"]=="invite" for e in evs) and any(e["e"]=="invite_button_tapped" and e["p"]["st"]=="promo" for e in evs), "promo telemetry: promo_shown, promo_dismissed(invite), invite_button_tapped(promo)")
        check(vis(page, "#rcOv"), "Invite friends opens the Recruit screen")
        page.close()
        mock.reset()
        page = open_page(ctx, {"referral_ui": True, "referral_promo_card": False}, "#menu", wait=1500)
        page.evaluate("PET.ev('end',{win:true,t:9})"); page.wait_for_timeout(6000)
        check(not vis(page, "#rcPromo"), "promo flag off: the card never shows even with the button on")
        page.close()

        # ---- 9. deep link, web, Spanish, errors ----
        mock.reset()
        page = open_page(ctx, FLAGS, "?ref=QWRT2345#menu", wait=1800)
        check(page.evaluate("localStorage.getItem('pe_ref_pending')") == "QWRT2345", "?ref=CODE is remembered locally (no request)")
        check(page.evaluate("document.getElementById('rcBtn').innerText.trim()") == "!", "the button shows a dot while a friend's code waits")
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(1200)
        check(page.input_value("#rcIn") == "QWRT2345" and "A friend invited you" in card_text(page), "the code box is prefilled from the link")
        page.close()
        page = open_page(ctx, FLAGS, "#menu", extra="window.OE_LAUNCH_REF='abcd-efgh'.toUpperCase().replace('-','').replace(/[IO]/g,'A');", wait=1800)
        check(page.evaluate("localStorage.getItem('pe_ref_pending')") == "ABCDEFGH", "a native shell can hand over the code with window.OE_LAUNCH_REF")
        page.close()
        page = open_page(ctx, FLAGS, "#menu", extra="localStorage.setItem('pe_lang','es');", wait=1800)
        page.click("#rcBtn"); page.click("#rcYes"); page.wait_for_timeout(1000)
        t = card_text(page)
        check("recluta a tu ejército" in t.lower() and "2 / 5 reclutados" in t, f"Spanish strings ({t[:60]!r})")
        page.close()
        web = br.new_context(viewport={"width": 844, "height": 390})
        mock.reset()
        page = open_page(web, FLAGS, "#menu")
        page.click("#rcBtn"); page.wait_for_timeout(600)
        check("mobile app" in card_text(page) and mock.log == [] and page.evaluate("localStorage.getItem('pe_ref_cred')") is None, "web: no id, no request, an honest message")
        page.close(); web.close()
        check(not errors, f"no page errors {errors[:2]}")
        br.close()

    srv.shutdown()
    print("\n%s" % ("ALL PASSED" if not fails else f"{len(fails)} FAILED"))
    raise SystemExit(1 if fails else 0)


if __name__ == "__main__":
    main()
