#!/usr/bin/env python3
"""Settings "Updates" card (ios/WebGame/retention.js) and the feedback card without stars. Headless WebKit, file://.
    python3 tests/test_settings_updates.py [--browser webkit|chromium]
a. First launch is unchanged: no Updates card, no /notify, no new network call; the entry points exist on the main menu and in the pause menu.
b. The card: email + 13+ consent + Subscribe, Unsubscribe, privacy link; validation makes no request; the consent text/version are sent with /notify.
c. Subscribe -> POST /notify {email,on:1,consent:'updates-v1',src}; "Subscribed as ..."; newsletter_subscribed event; failure keeps the form.
d. Unsubscribe -> POST on:0; typing no email gives guidance and no request.
e. The notifications toggle is HIDDEN unless push_ui is on AND the native push bridge exists; the answer goes through PE_RET.pushResult.
f. "Rate Medieval Ages" opens the store page (apps.apple.com / play.google.com) through openURL, never the review API; absent on web.
g. updates_ui=false hides the entries. Spanish strings. Every string in retention.js is translated. No reward wording.
h. The feedback card has no star control and sends rating 0.
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from playwright.sync_api import sync_playwright
from _retention_helpers import *
from test_mounted_shooters import run, SETUP

EMAIL = "reader@example.com"
ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"


def vis(p, sel): return p.evaluate("(s)=>{const e=document.querySelector(s);if(!e)return false;const r=e.getBoundingClientRect();return !e.hidden&&getComputedStyle(e).display!=='none'&&r.width>0&&r.height>0}", sel)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors = []; check = Checker()
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        # a. first launch unchanged
        net = Net()
        p = new_page(br, net, ls=None, hash_="", errors=errors); p.wait_for_timeout(2500)
        check(not vis(p, "#updOv") and p.evaluate("document.getElementById('updOv')===null || document.getElementById('updOv').style.display!=='flex'"), "first launch: no Updates card, no prompt")
        check(net.n("/notify") == 0 and net.n("/v1/config") == 0, "first launch: no /notify, no /v1/config request")
        p.context.close()

        # main menu entry
        net = Net()
        p = new_page(br, net, ls=base_ls(), errors=errors)
        check(vis(p, "#mmUpd"), "main menu: Updates link visible")
        check(p.evaluate("document.getElementById('mmUpd').parentElement.classList.contains('mmLinks')"), "Updates sits in the menu links row (not a new big card)")
        p.click("#mmUpd"); p.wait_for_timeout(300)
        check(vis(p, "#updOv") and vis(p, "#updMail") and vis(p, "#updOk") and vis(p, "#updSub") and vis(p, "#updUns") and vis(p, "#updPriv"), "card shows email, consent, Subscribe, Unsubscribe, privacy link")
        txt = p.evaluate("document.getElementById('updCard').innerText")
        check("game announcements" in txt.lower() and "13 or older" in txt and "unsubscribe here at any time" in txt and "No account needed" in txt, "consent wording present")
        check(not vis(p, "#updPushRow") and not vis(p, "#updRateRow"), "web: notifications toggle hidden, Rate row hidden")
        check(p.evaluate("PE_RET.CONSENT_TEXT") in txt.replace("\n", " ") or "agree to get these emails" in txt, "card carries PE_RET.CONSENT_TEXT")
        # b. validation
        p.click("#updSub"); check("valid email" in p.inner_text("#updErr"), "empty email: error"); 
        p.fill("#updMail", "nope"); p.click("#updSub"); check("valid email" in p.inner_text("#updErr"), "bad email: error")
        p.fill("#updMail", EMAIL); p.click("#updSub"); check("Tick the box" in p.inner_text("#updErr"), "no consent tick: error")
        check(net.n("/notify") == 0, "validation failures make no request")
        # c. subscribe
        p.check("#updOk"); p.click("#updSub"); p.wait_for_timeout(500)
        rq = net.last("/notify"); body = json.loads(rq["body"]) if rq else {}
        check(rq and rq["method"] == "POST" and body.get("email") == EMAIL and body.get("on") == 1 and body.get("consent") == "updates-v1" and body.get("src") == "menu", f"POST /notify with consent + src {body}")
        check("iid" not in body, "the signup is not tied to the install id")
        check(p.evaluate("localStorage.getItem('pe_notify')") == "1" and "Subscribed as " + EMAIL in p.inner_text("#updCard"), "UI shows Subscribed as ...")
        check(not vis(p, "#updSub"), "form hidden once subscribed")
        check([e["p"] for e in beacons(p) if e["e"] == "newsletter_subscribed"] == [{"st": "menu"}], "newsletter_subscribed event (menu)")
        # d. unsubscribe
        p.click("#updUns"); p.wait_for_timeout(500)
        rq = net.last("/notify"); body = json.loads(rq["body"])
        check(body["on"] == 0 and body["email"] == EMAIL, "Unsubscribe posts on:0 for the stored address")
        check(p.evaluate("localStorage.getItem('pe_notify')") is None and vis(p, "#updSub"), "back to the signup form")
        n = net.n("/notify"); p.fill("#updMail", ""); p.click("#updUns")
        check(net.n("/notify") == n and "type your email" in p.inner_text("#updErr"), "unsubscribe with no address: guidance, no request")
        p.fill("#updMail", "other@example.com"); p.click("#updUns"); p.wait_for_timeout(400)
        check(json.loads(net.last("/notify")["body"]) == {**json.loads(net.last("/notify")["body"]), "email": "other@example.com", "on": 0}, "a typed address can be unsubscribed")
        # failure keeps the form
        net.notify_status = 500
        p.fill("#updMail", EMAIL); p.check("#updOk"); p.click("#updSub"); p.wait_for_timeout(400)
        check("Could not send" in p.inner_text("#updErr") and p.evaluate("localStorage.getItem('pe_notify')") is None and vis(p, "#updSub"), "network/server failure: error, not subscribed, form kept")
        p.click("#updDone"); check(not vis(p, "#updOv"), "Done closes the card")
        p.context.close()

        # pause menu entry -> src=settings
        net = Net()
        p = new_page(br, net, ls=base_ls(), errors=errors)
        run(p, SETUP, ["spa", "fra", 1]); run(p, "setPaused(true)"); p.wait_for_timeout(200)
        check(vis(p, "#pmUpd"), "pause menu: Updates button visible")
        p.click("#pmUpd"); p.fill("#updMail", EMAIL); p.check("#updOk"); p.click("#updSub"); p.wait_for_timeout(400)
        check(json.loads(net.last("/notify")["body"])["src"] == "settings", "from the pause menu src=settings")
        check([e["p"] for e in beacons(p) if e["e"] == "newsletter_subscribed"] == [{"st": "settings"}], "newsletter_subscribed (settings)")
        p.click("#updDone"); check(run(p, "paused") is True, "closing the card leaves the game paused as it was")
        p.context.close()

        # e. notifications toggle: needs flag AND native bridge
        def push_case(flag, bridge, label):
            ls = base_ls(pe_cfg=json.dumps({"t": 9999999999999, "c": {"push_ui": flag}}))
            pg = new_page(br, Net(), ls=ls, bridge=bridge, errors=errors)
            pg.evaluate("PE_RET.open('menu')"); pg.wait_for_timeout(200)
            return pg
        pg = push_case(False, ["openURL", "requestReview"], "x"); check(not vis(pg, "#updPushRow"), "push_ui off, no push bridge: hidden"); pg.context.close()
        pg = push_case(True, ["openURL"], "x"); check(not vis(pg, "#updPushRow"), "push_ui ON but no native push bridge: still hidden (no dead control)"); pg.context.close()
        pg = push_case(False, ["pushRegister"], "x"); check(not vis(pg, "#updPushRow"), "native push bridge but push_ui off: hidden"); pg.context.close()
        pg = push_case(True, ["pushRegister"], "x")
        check(vis(pg, "#updPushRow") and "Notifications: Off" in pg.inner_text("#updPush"), "push_ui ON + bridge: toggle shown (Off)")
        pg.click("#updPush"); check(pg.evaluate("window.__posts.pushRegister") == ["on"], "toggle asks the native side")
        pg.evaluate("PE_RET.pushResult('granted')"); pg.wait_for_timeout(100)
        check("Notifications: On" in pg.inner_text("#updPush"), "native answer granted -> On")
        pg.evaluate("PE_RET.pushResult('declined')")
        check([e["p"] for e in beacons(pg) if e["e"] == "push_permission"] == [{"st": "granted"}, {"st": "declined"}], "push_permission events granted/declined")
        pg.evaluate("PE_RET.pushResult('maybe')"); check(len([e for e in beacons(pg) if e["e"] == "push_permission"]) == 2, "unknown answer ignored")
        pg.context.close()

        # f. rate link
        pg = new_page(br, Net(), ls=base_ls(), bridge=["openURL", "requestReview", "oelog"], errors=errors)
        pg.evaluate("PE_RET.open('settings')"); pg.wait_for_timeout(200)
        check(vis(pg, "#updRate"), "native app: Rate Medieval Ages visible")
        pg.click("#updRate")
        u = pg.evaluate("window.__posts.openURL")
        check(u and len(u) == 1 and re.match(r"https://apps\.apple\.com/app/id6821430069\?action=write-review$", u[0]), f"opens the App Store write-review page ({u})")
        check(not pg.evaluate("window.__posts.requestReview"), "the Rate link never calls the review API")
        pg.click("#updPriv"); check(pg.evaluate("window.__posts.openURL")[-1] == "https://medieval-ages.pages.dev/privacy", "privacy link goes through openURL")
        pg.context.close()
        pg = new_page(br, Net(), ls=base_ls(), bridge=["openURL", "requestReview"], ua=ANDROID, errors=errors)
        pg.evaluate("PE_RET.open('settings')"); pg.click("#updRate")
        check(pg.evaluate("window.__posts.openURL") == ["https://play.google.com/store/apps/details?id=com.nathanaelguitar.medievalages"] and not pg.evaluate("window.__posts.requestReview"), "Android: Play listing, not the in-app review flow")
        pg.context.close()

        # g. kill switch, Spanish
        pg = new_page(br, Net(), ls=base_ls(pe_cfg=json.dumps({"t": 9999999999999, "c": {"updates_ui": False}})), errors=errors)
        check(not vis(pg, "#mmUpd"), "updates_ui=false: Updates link hidden")
        pg.context.close()
        pg = new_page(br, Net(), ls=base_ls(pe_lang="es"), bridge=["openURL"], errors=errors)
        check("Novedades" in pg.inner_text("#mmUpd"), "Spanish: link label")
        pg.click("#mmUpd"); t = pg.inner_text("#updCard")
        for w in ("Anuncios del juego", "Suscribirme", "Darme de baja", "Valorar Medieval Ages", "Política de privacidad", "Tengo 13 años o más", "Listo"):
            check(w.lower() in t.lower(), f"Spanish card: {w}")
        pg.fill("#updMail", "x"); pg.click("#updSub"); check("correo" in pg.inner_text("#updErr").lower(), "Spanish validation message")
        pg.context.close()
        src = (ROOT / "ios/WebGame/retention.js").read_text(); es = (ROOT / "ios/WebGame/lang_es.js").read_text()
        keys = set(re.findall(r'data-t="([^"]+)"', src)) | set(re.findall(r"T\('([^']+)'", src))
        keys |= {re.search(r"CONSENT_TEXT = '([^']+)'", src).group(1)}
        keys -= {"' + CONSENT_TEXT + '"}
        miss = [k for k in keys if ('"%s":' % k) not in es]
        check(not miss, f"every retention.js string is in lang_es.js ({miss})")
        low = (" ".join(keys) + " " + " ".join(re.findall(r"STORE_[A-Z]+ = '([^']+)'", src))).lower()
        check(not re.search(r"reward|gift|bonus|free|unlock|earn|prize|gold|silver", low), "no reward wording in any Updates / Rate string")

        # h. feedback card
        net = Net()
        pg = new_page(br, net, ls=base_ls(), errors=errors)
        run(pg, "window.fbOpen('title')"); pg.wait_for_timeout(200)
        check(pg.evaluate("document.getElementById('fbStars')") is None and pg.evaluate("document.querySelectorAll('#fbCard button').length>0"), "feedback card: no star control")
        check("★" not in pg.inner_text("#fbCard") and "rating" not in pg.inner_text("#fbCard").lower(), "feedback card: no star glyph, no 'rating' wording")
        check(pg.inner_text("#fbCard .pmTitle").lower() == "send feedback", "feedback card title")
        pg.click("#fbTags button >> nth=0"); pg.fill("#fbMsg", "too slow"); pg.click("#fbSend"); pg.wait_for_timeout(300)
        fb = net.last("/feedback"); fb = json.loads(fb["body"]) if fb else {}
        check(fb.get("rating") == 0 and fb.get("tags") == ["Intro too long"] and fb.get("msg") == "too slow", f"feedback still sent, rating 0 ({fb})")
        pg.context.close()
        br.close()
    check.done(errors)


if __name__ == "__main__":
    main()
