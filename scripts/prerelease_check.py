#!/usr/bin/env python3
"""Implementation of scripts/prerelease_check.sh. Read-only."""
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
import argparse, glob, json, os, plistlib, re, subprocess, sys, tempfile, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(ROOT, "ios", "WebGame")
PROD_STATS = "https://medieval-ages-stats.iamrapidrocket.workers.dev"
PROD_PLAY = "https://medieval-ages-play.iamrapidrocket.workers.dev"
RES = {"fail": 0, "warn": 0}


def say(level, msg):
    if level in RES: RES[level] += 1
    print("%-5s %s" % (level.upper() if level != "ok" else "ok", msg), flush=True)


def read(p):
    return open(p, encoding="utf-8", errors="replace").read()


def check_syntax():
    bad = []
    files = sorted(glob.glob(os.path.join(W, "*.js")) + glob.glob(os.path.join(ROOT, "telemetry-worker", "src", "*.js")) + glob.glob(os.path.join(W, "audio", "*.js")) + glob.glob(os.path.join(W, "sprites", "manifest_*.js")))
    for f in files:
        if subprocess.run(["node", "--check", f], capture_output=True).returncode: bad.append(os.path.relpath(f, ROOT))
    # the inline scripts of every html page (the game's own big script lives in index.html)
    n_inline = 0
    for h in sorted(glob.glob(os.path.join(W, "*.html"))):
        for i, m in enumerate(re.finditer(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", read(h), re.S)):
            body = m.group(1)
            if not body.strip(): continue
            n_inline += 1
            with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as t: t.write(body)
            if subprocess.run(["node", "--check", t.name], capture_output=True).returncode: bad.append("%s inline script #%d" % (os.path.relpath(h, ROOT), i))
            os.unlink(t.name)
    say("fail" if bad else "ok", "node --check: %d files + %d inline scripts%s" % (len(files), n_inline, (": BAD " + ", ".join(bad)) if bad else ""))


def check_assets():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "asset_audit.py"), "--json"], capture_output=True, text=True)
    try: d = json.loads(r.stdout)
    except Exception: return say("fail", "asset_audit.py did not run: %s" % r.stderr[-200:])
    say("fail" if d["missing"] else "ok", "manifest PNGs: %d missing%s" % (len(d["missing"]), (" e.g. " + ", ".join(m[0] for m in d["missing"][:3])) if d["missing"] else ""))
    junk = [os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(W, "**", "*"), recursive=True) if re.search(r"\.(orig|bak|rej|swp|DS_Store)$|~$", p)]
    say("fail" if junk else "ok", "no .orig/.bak/.DS_Store in the web bundle%s" % ((": " + ", ".join(junk[:5])) if junk else ""))
    print("      decoded size if every set were resident: %s MB (frame cache cap in index.html: FRAME_CAP)" % d["decoded_total_mb"])


def check_endpoints():
    idx = read(os.path.join(W, "index.html"))
    m = re.search(r"const PET_PROD\s*=\s*'([^']*)'", idx)   # PET_URL = PE_NOTEL.url(PET_PROD): '' for automation (notel.js)
    say("ok" if m and m.group(1) == PROD_STATS else "fail", "telemetry endpoint PET_PROD = %s (expected production %s)" % (m.group(1) if m else None, PROD_STATS))
    fs = re.findall(r'<script src="([^"]+)"', idx)
    say("ok" if fs[:1] == ["notel.js"] and "PE_NOTEL.url(PET_PROD)" in idx else "fail", "notel.js is the first script and gates PET (PE_NOTEL: test traffic never reaches the Workers, docs/TELEMETRY_TESTING.md)")
    for f, pat in (("referral.js", r"DEFAULT_API\s*=\s*'([^']*)'"), ("signin.js", r"DEFAULT_API\s*=\s*'([^']*)'")):
        m = re.search(pat, read(os.path.join(W, f)))
        say("ok" if m and m.group(1) == PROD_PLAY else "fail", "%s DEFAULT_API = %s" % (f, m.group(1) if m else None))
    urls = set()
    for f in glob.glob(os.path.join(W, "*.js")) + [os.path.join(W, "index.html")]:
        if f.endswith(("world_inline.js", "lang_es.js")): continue
        urls |= set(re.findall(r"https?://[A-Za-z0-9._-]+(?:\.[a-z]{2,})(?::\d+)?", read(f)))
    local = [u for u in urls if re.search(r"localhost|127\.0\.0\.1|192\.168\.|10\.\d+\.\d+\.\d+|\.local\b|ngrok|trycloudflare", u)]
    say("fail" if local else "ok", "no dev/LAN hosts in the web bundle%s" % ((": " + ", ".join(sorted(local))) if local else ""))
    print("      hosts the bundle can reach: " + ", ".join(sorted(u.split("//")[1] for u in urls if not re.search(r"w3\.org|apple\.com|example", u)))[:600])


def check_dev_switches():
    idx = read(os.path.join(W, "index.html")); roam = read(os.path.join(W, "roam.js"))
    g1 = re.search(r"\.test\(L\.href\)\|\|window\.OE_NATIVE_INTRO", idx) is not None
    g2 = "OE_NATIVE_INTRO" in roam and "devOk" in roam
    say("ok" if g1 and g2 else "fail", "developer switches (?fresh ?cheat ?spawn #sandbox) are off under a native shell flag (index.html guard %s, roam.js guard %s); behaviour: tests/test_dev_switches_native.py" % (g1, g2))
    deb = [os.path.basename(f) for f in glob.glob(os.path.join(W, "*.js")) + [os.path.join(W, "index.html")] if re.search(r"^\s*debugger\s*;", read(f), re.M)]
    say("warn" if deb else "ok", "no `debugger;` statements%s" % ((": " + ", ".join(deb)) if deb else ""))
    pl = plistlib.load(open(os.path.join(ROOT, "release", "Info.plist"), "rb"))
    ats = "NSAppTransportSecurity" in pl; urlt = "CFBundleURLTypes" in pl
    say("fail" if ats or urlt else "ok", "release/Info.plist: no NSAppTransportSecurity exception (%s), no URL scheme (%s): nothing can hand the app a URL" % (ats, urlt))
    man = read(os.path.join(ROOT, "android", "app", "src", "main", "AndroidManifest.xml"))
    iv = len(re.findall(r"<data android:scheme", re.sub(r"<queries>.*?</queries>", "", man, flags=re.S)))
    say("fail" if iv else "ok", "AndroidManifest: no VIEW/data intent filter on the activity (%d)" % iv)


def plist_flat(p):
    d = plistlib.load(open(p, "rb")); out = {}
    def walk(k, v):
        if isinstance(v, dict): [walk(k + "." + a, b) for a, b in v.items()]
        elif isinstance(v, list): [walk("%s[%d]" % (k, i), b) for i, b in enumerate(v)]
        else: out[k] = str(v)
    walk("", d); return out


def check_plist_diff(old):
    new = plist_flat(os.path.join(ROOT, "release", "Info.plist")); o = plist_flat(old)
    added = {k: new[k] for k in new if k not in o}; removed = {k: o[k] for k in o if k not in new}; changed = {k: (o[k], new[k]) for k in new if k in o and o[k] != new[k]}
    ep = lambda d: {k: v for k, v in d.items() if re.search(r"https?://|URL|Endpoint|Host|Domain|API", k + str(v), re.I)}
    lost = [k for k, v in o.items() if re.search(r"https?://", v) and (k not in new or not new[k])]
    for k, v in sorted(added.items()): print("      + %s = %s" % (k, v))
    for k, v in sorted(removed.items()): print("      - %s = %s" % (k, v))
    for k, (a, b) in sorted(changed.items()): print("      ~ %s: %s -> %s" % (k, a, b))
    say("fail" if lost else "ok", "Info.plist vs %s: %d added, %d removed, %d changed; endpoint values lost or blanked: %s (xcodegen once blanked the sign-in URL: this is that check)" % (old, len(added), len(removed), len(changed), lost or "none"))
    pro = [k for k in new if k.endswith("ITSAppUsesNonExemptEncryption")]
    say("ok" if pro else "warn", "export-compliance key present")


def check_versions():
    yml = read(os.path.join(ROOT, "release", "project.yml"))
    mv = re.search(r'MARKETING_VERSION:\s*"([^"]+)"', yml); bn = re.search(r'CURRENT_PROJECT_VERSION:\s*"([^"]+)"', yml)
    g = read(os.path.join(ROOT, "android", "app", "build.gradle.kts")); vc = re.search(r"versionCode\s*=\s*(\d+)", g); vn = re.search(r'versionName\s*=\s*"([^"]+)"', g)
    print("      iOS/Mac %s (%s), Android %s (%s)" % (mv and mv.group(1), bn and bn.group(1), vn and vn.group(1), vc and vc.group(1)))
    if mv and vn and mv.group(1) != vn.group(1): say("warn", "marketing versions differ between iOS/Mac (%s) and Android (%s): fine if intended, store text must match each" % (mv.group(1), vn.group(1)))
    else: say("ok", "marketing versions agree")
    # window.OE_VERSION (ios/WebGame/version.js): the multiplayer lobby fingerprint, telemetry, referral and cloud-save app id.
    # A build bump that leaves it behind lets an old and a new client pass the handshake and desync at the first checkpoint.
    got = re.search(r"window\.OE_VERSION\s*=\s*'([^']*)'", read(os.path.join(W, "version.js")))
    want = mv and bn and mv.group(1) + "." + bn.group(1)
    say("ok" if got and got.group(1) == want else "fail",
        "window.OE_VERSION = %s (expected MARKETING_VERSION.CURRENT_PROJECT_VERSION %s, ios/WebGame/version.js)" % (got.group(1) if got else None, want))


def check_size(zipit):
    tot = 0; parts = {}
    for dp, dn, fn in os.walk(W):
        for n in fn:
            s = os.path.getsize(os.path.join(dp, n)); tot += s
            top = os.path.relpath(dp, W).split(os.sep)[0]; parts[top] = parts.get(top, 0) + s
    print("      web bundle %.0f MB uncompressed: %s" % (tot / 1e6, ", ".join("%s %.0f" % (k, v / 1e6) for k, v in sorted(parts.items(), key=lambda x: -x[1])[:6])))
    say("warn" if tot > 500e6 else "ok", "web bundle %.0f MB (Play base module limit 500 MB compressed; App Store 4 GB; the 200 MB cellular prompt is advisory: docs/STORE_ASSET_DELIVERY.md)" % (tot / 1e6))
    if zipit:
        import io
        z = 0
        for dp, dn, fn in os.walk(W):
            for n in fn:
                p = os.path.join(dp, n)
                if n.endswith((".png", ".jpg", ".woff2")): z += os.path.getsize(p)   # already compressed
                else: z += len(zipfile.zlib.compress(open(p, "rb").read(), 6))
        print("      estimated compressed (deflate; PNG/JPG as is): %.0f MB" % (z / 1e6))
        say("warn" if z > 200e6 else "ok", "estimated download size %.0f MB%s" % (z / 1e6, " (over the 200 MB cellular prompt: advisory only)" if z > 200e6 else ""))


def check_browser():
    try: import playwright  # noqa
    except Exception: return say("warn", "Playwright not installed here: file:// and http load checks SKIPPED (run on the Spark)")
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "prerelease_load.py")], capture_output=True, text=True)
    print("\n".join("      " + l for l in (r.stdout + r.stderr).strip().splitlines()[-8:]))
    say("fail" if r.returncode else "ok", "file:// and http load, Begin pressed, three seconds played, no page error")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--plist-old", default=""); ap.add_argument("--no-browser", action="store_true"); ap.add_argument("--no-zip", action="store_true"); ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    print("pre-release check of %s (%s)" % (ROOT, subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip() or "no git"))
    check_syntax(); check_assets(); check_endpoints(); check_dev_switches(); check_versions(); check_size(not (a.no_zip or a.quick))
    if a.plist_old: check_plist_diff(a.plist_old)
    else: say("warn", "Info.plist endpoint diff not run: pass --plist-old <Info.plist of the last good archive>")
    if not (a.no_browser or a.quick): check_browser()
    print("\nRESULT: %d FAIL, %d WARN" % (RES["fail"], RES["warn"])); return 1 if RES["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
