#!/usr/bin/env python3
"""Browser sign-in gate (ios/WebGame/signin.js + referral-worker/src/auth.js). Headless WebKit; nothing leaves the machine.
    python3 tests/test_web_signin.py [--browser webkit|chromium]
The game is served by request interception (as https://medieval-ages.pages.dev, or http://localhost:PORT), the play Worker is a mock with the
same routes, and Google's GIS script (accounts.google.com/gsi/client) is replaced by a stub that defines google.accounts.id.
a. Gate: shows on the production host, blocks the menu (inert + covered), card content, consent box unchecked, 13+ line, no guest button, Spanish.
b. Never gated: native shell flags (OE_NATIVE_INTRO, OE_MAC, webkit oelog bridge), file://, localhost, ?nosignin on localhost, flag off, preview host,
   __PE_ORIGIN ignored off localhost; ?nosignin does nothing on the real host; no GIS request, no account request when not gated.
c. Google flow (success, rejection), email-code flow (success, wrong code, expired code, sender not configured), server unreachable.
d. Session: persists across reload, re-validated in the background, offline grace of 7 days, older than 7 days asks the server, 401 closes the game again.
e. Sign out in Settings returns to the gate. Telemetry events have no PII. No page errors.
"""
import argparse, json, mimetypes, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from _retention_helpers import BEACON, PROD_HOST as HOST, Net, Checker, base_ls, beacons

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "ios" / "WebGame"
PROD = "https://medieval-ages.pages.dev"
API = "https://medieval-ages-play.iamrapidrocket.workers.dev"
MOCK = "http://mock-play.test"
DAY = 86400


class Mock:
    """Stands in for the play Worker: same routes and error codes as referral-worker/src/auth.js."""
    def __init__(self):
        self.reqs = []; self.email_enabled = True; self.client_id = "test-client.apps.googleusercontent.com"; self.me_status = None
        self.tokens = set(); self.n = 0; self.verify_mode = "ok"; self.config_status = 200

    def tok(self):
        self.n += 1; t = ("%064x" % (0xabc000 + self.n)); self.tokens.add(t); return t

    def handler(self, route):
        r = route.request; path = r.url.split("//", 1)[1].split("/", 1)[1].split("?")[0]; path = "/" + path
        body = json.loads(r.post_data) if r.post_data else {}
        auth = (r.headers.get("authorization") or "").replace("Bearer ", "")
        self.reqs.append({"m": r.method, "p": path, "b": body, "auth": auth})
        h = {"access-control-allow-origin": "*", "access-control-allow-headers": "content-type, authorization", "access-control-allow-methods": "GET, POST, OPTIONS", "content-type": "application/json"}
        def out(s, j): return route.fulfill(status=s, headers=h, body=json.dumps(j))
        if r.method == "OPTIONS": return route.fulfill(status=204, headers=h)
        if path == "/auth/config":
            if self.config_status != 200: return out(self.config_status, {"error": "server_error"})
            return out(200, {"enabled": True, "google_client_id": self.client_id, "email_enabled": self.email_enabled, "min_age": 13})
        if path == "/auth/google":
            if body.get("credential") == "good-credential" and body.get("age_confirmed") is True:
                return out(200, {"token": self.tok(), "expires_at": int(time.time()) + 30 * DAY, "account": {"email": "knight@example.com"}})
            return out(401, {"error": "invalid_token"})
        if path == "/auth/email/start":
            if not self.email_enabled: return out(501, {"error": "email_unavailable"})
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", body.get("email", "")) or body.get("age_confirmed") is not True: return out(400, {"error": "bad_email"})
            return out(200, {"ok": True, "expires_in": 600})
        if path == "/auth/email/verify":
            if self.verify_mode == "expired": return out(400, {"error": "code_expired"})
            if body.get("code") == "123456": return out(200, {"token": self.tok(), "expires_at": int(time.time()) + 30 * DAY, "account": {"email": body.get("email")}})
            return out(400, {"error": "bad_code"})
        if path == "/me":
            if self.me_status: return out(self.me_status, {"error": "unauthorized"} if self.me_status == 401 else {})
            if auth in self.tokens: return out(200, {"account": {"email": "knight@example.com"}, "expires_at": int(time.time()) + 30 * DAY})
            return out(401, {"error": "unauthorized"})
        if path == "/auth/logout": self.tokens.discard(auth); return out(200, {"ok": True})
        return out(404, {"error": "not_found"})

    def n_(self, path): return sum(1 for x in self.reqs if x["p"] == path)


GIS_STUB = """window.__gisLoaded=(window.__gisLoaded||0)+1;
window.google={accounts:{id:{initialize:function(o){window.__gis=o},
 renderButton:function(el,o){var b=document.createElement('button');b.id='fakeGoogle';b.textContent='Sign in with Google';b.onclick=function(){window.__gis.callback({credential:window.__cred||'good-credential'})};el.appendChild(b)},
 prompt:function(){window.__prompted=1}}}};"""


class Site:
    """One browser context. host: 'prod' serves the game as https://medieval-ages.pages.dev; 'local' as http://localhost:8123."""
    def __init__(self, br, mock, errors, host="prod", ls=None, init="", ua=None, viewport=(1100, 620)):
        self.mock = mock; self.gis = 0; self.stats = Net()
        kw = {"viewport": {"width": viewport[0], "height": viewport[1]}}
        if ua: kw["user_agent"] = ua
        self.ctx = br.new_context(**kw)
        self.base = {"prod": PROD, "local": "http://localhost:8123", "preview": "https://abc123.medieval-ages.pages.dev", "other": "https://example.test"}.get(host, host)
        self.ctx.route(f"**://{HOST}/**", self.stats.handler)
        self.ctx.route(API + "/**", mock.handler); self.ctx.route(MOCK + "/**", mock.handler); self.ctx.route("http://127.0.0.1:9/**", lambda r: r.abort())
        self.ctx.route("https://accounts.google.com/gsi/client", self._gis)
        self.ctx.route(self.base + "/**", self._serve)
        self.p = self.ctx.new_page()
        self.p.on("pageerror", lambda e: None if ("EncodingError" in str(e) or "Fetch API cannot load" in str(e) or "access control checks" in str(e)) else errors.append(str(e)))
        seed = "" if ls is None else "if(!sessionStorage.__seed){sessionStorage.__seed=1;var S=%s;for(var k in S)localStorage.setItem(k,S[k])}" % json.dumps(ls)
        self.p.add_init_script("try{" + seed + "}catch(_){};" + REAL_BROWSER + "window.PE_SKIP_INTRO=true;" + BEACON + PERSIST + init)

    def _gis(self, route): self.gis += 1; route.fulfill(status=200, content_type="application/javascript", body=GIS_STUB)

    def _serve(self, route):
        path = route.request.url.split(self.base, 1)[1].split("?")[0].split("#")[0] or "/"
        f = WEB / ("index.html" if path in ("/", "") else path.lstrip("/"))
        if not f.is_file() or WEB not in f.resolve().parents: return route.fulfill(status=404, body="nf")
        route.fulfill(status=200, content_type=mimetypes.guess_type(str(f))[0] or "application/octet-stream", body=f.read_bytes())

    def go(self, query="", hash_="#menu", wait=2500):
        self.p.goto(self.base + "/index.html" + query + hash_); self.p.wait_for_timeout(wait); return self.p

    def gated(self): return self.p.evaluate("!!document.getElementById('peGate')")
    def close(self): self.ctx.close()


# This test plays a real visitor on the live site against route mocks (nothing leaves the machine): navigator.webdriver is hidden so the game does not treat the run as automation (ios/WebGame/notel.js), pe_telforce=1 lifts the local-host block for the mocked PE_AUTH_API.
REAL_BROWSER = "try{Object.defineProperty(Navigator.prototype,'webdriver',{get:function(){return false},configurable:true})}catch(_){};try{localStorage.setItem('pe_telforce','1')}catch(_){};"
PERSIST = """(function(){var o=navigator.sendBeacon;navigator.sendBeacon=function(u,b){try{b.text().then(function(t){var a=JSON.parse(sessionStorage.__bcs||'[]');a.push(t);sessionStorage.__bcs=JSON.stringify(a)})}catch(e){}return true}})();"""


def evs(p):
    """Every telemetry event sent by this tab, across reloads (the beacons are kept in sessionStorage)."""
    p.evaluate("PET.flush()"); p.wait_for_timeout(300)
    out = []
    for b in json.loads(p.evaluate("sessionStorage.__bcs||'[]'")):
        j = json.loads(b)
        for e in j.get("ev", []): out.append({**e, "_body": b})
    return out


def sess(age_days=0, exp_days=25, token="b" * 64):
    return {"pe_sess": json.dumps({"t": token, "at": int((time.time() - age_days * DAY) * 1000), "exp": int((time.time() + exp_days * DAY) * 1000)})}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors = []; check = Checker()
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        LS = base_ls()

        # ---------- a. the gate ----------
        m = Mock(); s = Site(br, m, errors, "prod", ls=LS); p = s.go()
        check(s.gated(), "production host, no session: the gate is up")
        check(p.evaluate("document.body.inert===true"), "the game behind it is inert")
        covered = p.evaluate("(()=>{const b=document.getElementById('mmCamp');if(!b)return 'nomenu';const r=b.getBoundingClientRect();const e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!(e&&e.closest('#peGate'))})()")
        check(covered is True or covered == "nomenu", f"the menu cannot be reached through the gate ({covered})")
        txt = p.inner_text("#peGate")
        check("Sign in to play" in txt and "Create your free account to save your kingdom and play with friends." in txt, "title and subtitle")
        check("Email me a code" in txt and "Email me about major updates (optional)" in txt and "You must be 13 or older." in txt and "By continuing you agree to the Terms and Privacy Policy." in txt, "email button, marketing line, age line, consent line")
        check(p.evaluate("document.getElementById('peMkt').checked") is False, "marketing consent box starts UNCHECKED")
        hrefs = p.evaluate("[...document.querySelectorAll('#peLegal a')].map(a=>a.href)")
        check(hrefs == [PROD + "/terms", PROD + "/privacy"], f"Terms and Privacy links {hrefs}")
        check(not re.search(r"guest|skip|later|without", txt, re.I) and p.evaluate("document.querySelectorAll('#peGate button').length") <= 3, "no guest / skip button")
        check(p.evaluate("!!document.getElementById('fakeGoogle')") and s.gis == 1, "Google button rendered from the (stubbed) GIS script, loaded once")
        check(p.evaluate("window.__gis.client_id") == m.client_id, "GIS initialised with the client id from the Worker")
        box = p.evaluate("(()=>{const r=document.getElementById('peCard').getBoundingClientRect();return [r.top>=0,r.bottom<=innerHeight,r.left>=0,r.right<=innerWidth]})()")
        check(all(box), f"the card fits the viewport {box}")
        check(m.n_("/auth/google") == 0 and m.n_("/me") == 0, "nothing but /auth/config was requested")
        ev = [e for e in evs(p) if e["e"] == "signin_shown"]
        check(len(ev) == 1 and ev[0]["p"] == {"st": "gate"}, f"signin_shown fired once {[e['p'] for e in ev]}")
        s.p.screenshot(path="/tmp/web_signin_gate.png")
        s.close()
        s = Site(br, Mock(), errors, "prod", ls={**LS, "pe_lang": "es"}); p = s.go(); txt = p.inner_text("#peGate")
        check("Inicia sesión para jugar" in txt and "Envíame un código por correo" in txt and "Debes tener 13 años o más." in txt and "Términos" in txt, "Spanish gate")
        s.close()

        # ---------- b. never gated ----------
        def not_gated(label, host="prod", query="", ls=LS, init="", **kw):
            mm = Mock(); st = Site(br, mm, errors, host, ls=ls, init=init, **kw); pg = st.go(query)
            ok = (not st.gated()) and pg.evaluate("document.body.inert!==true") and st.gis == 0 and not mm.reqs and pg.evaluate("typeof PE_SIGNIN!=='undefined'")
            check(ok, f"{label}: not gated, no GIS request, no account request (gated={st.gated()} gis={st.gis} reqs={len(mm.reqs)})")
            req = pg.evaluate("PE_SIGNIN.required"); st.close(); return req
        check(not_gated("native iOS/Android shim (OE_NATIVE_INTRO)", init="window.OE_NATIVE_INTRO=true;") is False, "native flag: required=false")
        not_gated("native Mac shell (OE_MAC)", init="window.OE_MAC=true;")
        not_gated("native webkit oelog bridge", init="window.webkit={messageHandlers:{oelog:{postMessage:function(){}}}};")
        not_gated("Android bridge object", init="window.OEAndroid={log:function(){}};")
        not_gated("localhost (dev, tests)", host="local")
        not_gated("localhost + spoofed prod origin but ?nosignin", host="local", query="?nosignin", init="window.__PE_ORIGIN='https://medieval-ages.pages.dev';")
        not_gated("preview deployment host", host="preview")
        not_gated("__PE_ORIGIN is ignored off localhost", host="other", init="window.__PE_ORIGIN='https://medieval-ages.pages.dev';")
        not_gated("remote flag web_signin_required=false (cached answer)", ls={**LS, "pe_cfg": json.dumps({"t": int(time.time() * 1000), "c": {"web_signin_required": False}})})
        # file:// like the apps
        mm = Mock(); ctx = br.new_context(); ctx.route(f"**://{HOST}/**", Net().handler); ctx.route("https://accounts.google.com/**", lambda r: r.abort())
        pg = ctx.new_page(); pg.on("pageerror", lambda e: None if ("EncodingError" in str(e) or "Fetch API cannot load" in str(e) or "access control checks" in str(e)) else errors.append(str(e)))
        pg.add_init_script("window.PE_SKIP_INTRO=true;window.__PE_ORIGIN='https://medieval-ages.pages.dev';" + BEACON)
        pg.goto((WEB / "index.html").as_uri() + "#menu"); pg.wait_for_timeout(2500)
        check(not pg.evaluate("!!document.getElementById('peGate')") and pg.evaluate("PE_SIGNIN.required") is False, "file:// (the apps' origin): never gated, even with a spoofed origin")
        ctx.close()
        # ?nosignin is NOT an escape on the real host
        s = Site(br, Mock(), errors, "prod", ls=LS); s.go("?nosignin"); check(s.gated(), "?nosignin does nothing on the production host"); s.close()
        # localhost with the test hook IS gated (the hook works only there)
        s = Site(br, Mock(), errors, "local", ls=LS, init="window.__PE_ORIGIN='https://medieval-ages.pages.dev';window.PE_AUTH_API='" + MOCK + "';"); s.go(); check(s.gated(), "localhost + __PE_ORIGIN: gated (test hook)"); s.close()

        # ---------- c. Google ----------
        m = Mock(); s = Site(br, m, errors, "prod", ls=LS); p = s.go()
        p.evaluate("document.getElementById('peMkt').click()"); p.click("#fakeGoogle"); p.wait_for_timeout(2800)
        g = next(x for x in m.reqs if x["p"] == "/auth/google")
        check(g["b"] == {"credential": "good-credential", "age_confirmed": True, "marketing_consent": True}, f"Google request body {g['b']}")
        check(not s.gated() and p.evaluate("document.body.inert!==true"), "after Google sign-in the gate is gone")
        sv = p.evaluate("JSON.parse(localStorage.getItem('pe_sess'))")
        check(re.fullmatch(r"[a-f0-9]{64}", sv["t"]) and set(sv) == {"t", "at", "exp"}, "session stored as token + times only")
        check("knight" not in json.dumps(p.evaluate("Object.assign({},localStorage)")), "no email in localStorage")
        p.wait_for_function("typeof mmCamp!=='undefined'||!!document.getElementById('mmCamp')"); p.evaluate("document.getElementById('mmCamp').click()"); p.wait_for_timeout(800)
        check(not p.evaluate("!!document.getElementById('peGate')"), "the menu is usable")
        evl = evs(p); got = [(e["e"], e["p"]) for e in evl if e["e"].startswith("signin") or e["e"] == "signout"]
        check(("signin_google", {}) in got and ("signin_completed", {"st": "google"}) in got, f"events {got}")
        check(not any(re.search(r"@|knight|good-credential|[a-f0-9]{64}", e["_body"]) for e in evl), "telemetry has no email, credential or token")
        s.close()

        m = Mock(); s = Site(br, m, errors, "prod", ls=LS); p = s.go(); p.evaluate("window.__cred='bad'"); p.click("#fakeGoogle"); p.wait_for_timeout(800)
        check(s.gated() and "could not be used" in p.inner_text("#peMsg") and p.evaluate("localStorage.getItem('pe_sess')") is None, "rejected Google token: error shown, still gated, no session")
        s.close()

        # ---------- c2. email ----------
        m = Mock(); s = Site(br, m, errors, "prod", ls=LS); p = s.go()
        p.fill("#peMail", "not an email"); p.click("#peMailBtn"); check("valid email" in p.inner_text("#peMsg") and m.n_("/auth/email/start") == 0, "bad address rejected in the page")
        p.fill("#peMail", "Knight@Example.com"); p.click("#peMailBtn"); p.wait_for_timeout(500)
        st = next(x for x in m.reqs if x["p"] == "/auth/email/start")
        check(st["b"] == {"email": "Knight@Example.com", "age_confirmed": True, "marketing_consent": False}, f"start body {st['b']} (box unticked -> false)")
        check(p.is_visible("#peCode") and "Knight@Example.com" in p.inner_text("#peSent"), "code step shown")
        p.fill("#peCode", "000000"); p.click("#peCodeBtn"); p.wait_for_timeout(400)
        check("not right" in p.inner_text("#peMsg") and s.gated(), "wrong code: message, still gated")
        m.verify_mode = "expired"; p.fill("#peCode", "123456"); p.click("#peCodeBtn"); p.wait_for_timeout(400)
        check("expired" in p.inner_text("#peMsg"), "expired code message")
        m.verify_mode = "ok"; p.click("#peResend"); p.wait_for_timeout(300); check(m.n_("/auth/email/start") == 2, "resend asks for a new code")
        p.fill("#peCode", "123456"); p.click("#peCodeBtn"); p.wait_for_timeout(2800)
        check(not s.gated() and p.evaluate("!!localStorage.getItem('pe_sess')"), "right code: signed in, session saved")
        got = [(e["e"], e["p"]) for e in evs(p) if e["e"].startswith("signin")]
        check(("signin_email_sent", {}) in got and ("signin_completed", {"st": "email"}) in got, f"email events {got}")
        check(not any(re.search(r"@|knight|123456", e["_body"], re.I) for e in evs(p)), "telemetry has no email or code")
        s.close()
        m = Mock(); m.email_enabled = False; s = Site(br, m, errors, "prod", ls=LS); p = s.go()
        check(p.is_disabled("#peMailBtn") and "not available yet" in p.inner_text("#peNote"), "no email sender: the button is disabled and says so (nothing faked)")
        check(p.evaluate("!!document.getElementById('fakeGoogle')"), "Google stays available")
        s.close()
        m = Mock(); m.client_id = None; s = Site(br, m, errors, "prod", ls=LS); p = s.go()
        check(s.gis == 0 and "Google sign-in is not available yet." in p.inner_text("#peGate") and not p.is_disabled("#peMailBtn"), "no Google client id yet: no GIS load, email still offered")
        s.close()
        m = Mock(); m.config_status = 500; s = Site(br, m, errors, "prod", ls=LS); p = s.go()
        check(s.gated() and "Something went wrong" in p.inner_text("#peMsg") and p.is_visible("#peRetry"), "server error on config: message + Try again")
        m.config_status = 200; p.click("#peRetry"); p.wait_for_timeout(600); check(p.evaluate("!!document.getElementById('fakeGoogle')"), "Try again recovers")
        s.close()
        s = Site(br, Mock(), errors, "local", ls=LS, init="window.__PE_ORIGIN='https://medieval-ages.pages.dev';window.PE_AUTH_API='http://127.0.0.1:9';"); p = s.go()
        check(s.gated() and "could not reach the server" in p.inner_text("#peMsg"), "server unreachable: clear message")
        s.close()

        # ---------- d. sessions ----------
        m = Mock(); tk = "b" * 64; m.tokens.add(tk); s = Site(br, m, errors, "prod", ls={**LS, **sess(1, token=tk)}); p = s.go(wait=3500)
        check(not s.gated() and m.n_("/me") >= 1 and m.n_("/auth/config") == 0, "recent session: opens at once, /me re-validates in the background, no gate")
        check(p.evaluate("JSON.parse(localStorage.getItem('pe_sess')).at") > time.time() * 1000 - 20000, "validation time refreshed")
        s.close()
        m = Mock(); s = Site(br, m, errors, "local", ls={**LS, **sess(3)}, init="window.__PE_ORIGIN='https://medieval-ages.pages.dev';window.PE_AUTH_API='http://127.0.0.1:9';"); p = s.go(wait=3500)
        check(not s.gated() and p.evaluate("!!localStorage.getItem('pe_sess')"), "offline, session validated 3 days ago: the game opens (offline grace)")
        s.close()
        s = Site(br, Mock(), errors, "local", ls={**LS, **sess(8)}, init="window.__PE_ORIGIN='https://medieval-ages.pages.dev';window.PE_AUTH_API='http://127.0.0.1:9';"); p = s.go(wait=3500)
        check(s.gated() and "offline" in p.inner_text("#peMsg").lower(), "offline, session older than 7 days: gate with an offline message")
        s.close()
        m = Mock(); tk = "c" * 64; m.tokens.add(tk); s = Site(br, m, errors, "prod", ls={**LS, **sess(9, token=tk)}); p = s.go(wait=3500)
        check(not s.gated() and m.n_("/me") >= 1, "session older than 7 days but valid on the server: asked once, then in")
        s.close()
        m = Mock(); s = Site(br, m, errors, "prod", ls={**LS, **sess(9)}); p = s.go(wait=3000)
        check(s.gated() and p.evaluate("localStorage.getItem('pe_sess')") is None, "session older than 7 days and refused (401): gate, session cleared")
        s.close()
        m = Mock(); m.me_status = 401; s = Site(br, m, errors, "prod", ls={**LS, **sess(1)}); p = s.go(wait=4000)
        check(s.gated() and p.evaluate("localStorage.getItem('pe_sess')") is None, "a revoked session (401 within the grace) closes the game again")
        s.close()
        m = Mock(); m.me_status = 500; s = Site(br, m, errors, "prod", ls={**LS, **sess(1)}); p = s.go(wait=3500)
        check(not s.gated() and p.evaluate("!!localStorage.getItem('pe_sess')"), "a server 500 inside the grace never locks anyone out")
        s.close()
        m = Mock(); s = Site(br, m, errors, "prod", ls={**LS, "pe_sess": "garbage"}); p = s.go(); check(s.gated(), "a corrupt stored session is ignored"); s.close()

        # ---------- e. sign out ----------
        m = Mock(); tk = "d" * 64; m.tokens.add(tk); s = Site(br, m, errors, "prod", ls={**LS, **sess(0, token=tk)}); p = s.go(wait=3000)
        check(p.evaluate("!!document.getElementById('pmSignOut')") and p.evaluate("document.getElementById('pmSignOut').textContent") == "Sign out", "Settings has a Sign out button when signed in")
        p.evaluate("document.getElementById('pmSignOut').click()"); check(p.evaluate("document.getElementById('pmSignOut').textContent") == "Sign out?", "first press asks to confirm")
        p.evaluate("document.getElementById('pmSignOut').click()"); p.wait_for_timeout(3000)
        check(tk not in m.tokens and m.n_("/auth/logout") == 1, "the Worker session was revoked")
        check(s.gated() and p.evaluate("localStorage.getItem('pe_sess')") is None, "after sign out the gate is back")
        check("signout" in [e["e"] for e in evs(p)], "signout event")
        s.close()
        s = Site(br, Mock(), errors, "local", ls=LS); p = s.go(); check(not p.evaluate("!!document.getElementById('pmSignOut')"), "no Sign out button when the gate does not apply (apps, dev)"); s.close()

        br.close()
    check.done(errors)


if __name__ == "__main__": main()
