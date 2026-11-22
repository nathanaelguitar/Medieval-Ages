#!/usr/bin/env python3
"""No-regression test for the v1.1 feedback card and the older "Coming soon" email card (owner decision: no regressions after retention Phase 1/4).
    python3 tests/test_feedback_card.py [--browser webkit|chromium]
a. The feedback card has its 5-star control, the title "Tell us honestly" and the "Nothing but your words and rating is sent" wording (EN + ES).
b. Choosing stars + a reason + a note and pressing Send posts /feedback with the same fields as v1.1 (rating, tags, msg, src, lv, started, tut).
c. A stars-only answer is still sent (rating without words); an empty card sends nothing.
d. The rating is PRIVATE: no star count, high or low, ever calls the native review request or changes it.
e. The old "Coming soon" card still posts /notify with exactly {email,on,plat,lang} (no consent fields), and removing posts on:0.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from _retention_helpers import *
from test_mounted_shooters import run


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); a = ap.parse_args()
    errors = []; check = Checker()
    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        net = Net()
        pg = new_page(br, net, ls=base_ls(), bridge=["requestReview", "openURL"], errors=errors)
        run(pg, "window.fbOpen('title')"); pg.wait_for_timeout(200)
        check(pg.evaluate("document.querySelectorAll('#fbStars button').length") == 5, "feedback card: 5 star buttons")
        check(pg.inner_text("#fbCard .pmTitle").lower() == "tell us honestly", "title: Tell us honestly")
        check("Nothing but your words and rating is sent." in pg.inner_text("#fbCard"), "wording: 'Nothing but your words and rating is sent.'")
        check(pg.evaluate("getComputedStyle(document.querySelector('#fbStars button')).fontSize") == "30px", "stars: layout CSS (30px)")
        pg.click("#fbStars button >> nth=3"); pg.wait_for_timeout(100)
        check(pg.evaluate("document.querySelectorAll('#fbStars button.on').length") == 4, "choosing the 4th star lights four")
        pg.click("#fbTags button >> nth=0"); pg.fill("#fbMsg", "too slow"); pg.click("#fbSend"); pg.wait_for_timeout(300)
        fb = net.last("/feedback"); fb = json.loads(fb["body"]) if fb else {}
        check(fb.get("rating") == 4 and fb.get("tags") == ["Intro too long"] and fb.get("msg") == "too slow" and fb.get("src") == "title"
              and {"lv", "started", "tut"} <= set(fb), f"POST /feedback carries rating + the v1.1 fields ({fb})")
        # c. stars only
        net2 = Net(); pg2 = new_page(br, net2, ls=base_ls(), errors=errors)
        run(pg2, "window.fbOpen('title')"); pg2.click("#fbSend"); pg2.wait_for_timeout(300)
        check(net2.n("/feedback") == 0, "empty card: nothing sent")
        run(pg2, "window.fbOpen('title')"); pg2.click("#fbStars button >> nth=0"); pg2.click("#fbSend"); pg2.wait_for_timeout(300)
        fb2 = net2.last("/feedback"); fb2 = json.loads(fb2["body"]) if fb2 else {}
        check(fb2.get("rating") == 1 and fb2.get("tags") == [] and fb2.get("msg") == "", f"stars-only answer is sent ({fb2})")
        # d. private: no star count touches the native review request
        for n in (0, 4):
            pg.evaluate("window.__posts.requestReview=[]")
            run(pg, "window.fbOpen('title')"); pg.click(f"#fbStars button >> nth={n}"); pg.click("#fbSend"); pg.wait_for_timeout(2200)
            check(len(pg.evaluate("window.__posts.requestReview||[]")) == 0 and "requestReview" not in pg.evaluate("document.getElementById('fbSend').outerHTML"),
                  f"{n + 1}-star rating never calls the store review request")
        src = (ROOT / "ios/WebGame/retention.js").read_text()
        body = src[src.index("function reviewOk"):src.index("function rateUrl")]
        check("rating" not in body and "fbStars" not in body, "retention.js review code never reads the rating")
        pg.context.close(); pg2.context.close()
        # a. Spanish
        pg3 = new_page(br, Net(), ls=base_ls(pe_lang="es"), errors=errors)
        run(pg3, "window.fbOpen('title')"); pg3.wait_for_timeout(200)
        t = pg3.inner_text("#fbCard")
        check("cuéntanos con franqueza" in t.lower() and "Solo se envían tus palabras y tu valoración." in t, "Spanish title and wording")
        check("Estrellas: 3" == pg3.evaluate("document.querySelectorAll('#fbStars button')[2].getAttribute('aria-label')"), "Spanish star label")
        pg3.context.close()
        # e. old email card
        net4 = Net(); pg4 = new_page(br, net4, ls=base_ls(), errors=errors)
        check(vis := pg4.evaluate("!document.getElementById('mmSoon').hidden"), "main menu: the old 'Coming soon' link is still there")
        pg4.click("#mmSoon"); pg4.fill("#nfMail", "old@example.com"); pg4.check("#nfOk"); pg4.click("#nfSend"); pg4.wait_for_timeout(400)
        r = net4.last("/notify"); body = json.loads(r["body"]) if r else {}
        check(r and r["method"] == "POST" and set(body) == {"email", "on", "plat", "lang"} and body["email"] == "old@example.com" and body["on"] == 1, f"old card: /notify body unchanged ({body})")
        pg4.wait_for_timeout(2000); pg4.click("#mmSoon"); pg4.fill("#nfMail", "old@example.com"); pg4.click("#nfRemove"); pg4.wait_for_timeout(400)
        body = json.loads(net4.last("/notify")["body"])
        check(body.get("on") == 0 and set(body) == {"email", "on", "plat", "lang"}, f"old card: remove posts on:0 ({body})")
        pg4.context.close()
        br.close()
    check.done(errors)


if __name__ == "__main__":
    main()
