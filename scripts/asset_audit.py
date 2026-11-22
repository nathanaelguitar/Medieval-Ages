#!/usr/bin/env python3
"""Asset audit of ios/WebGame (docs/PRODUCTION_READINESS.md section 2). Read-only: never deletes anything.
    python3 scripts/asset_audit.py            # report; exit 1 when a manifest names a PNG that is missing (a hard bug)
    python3 scripts/asset_audit.py --json     # machine readable
  1. MISSING: every file named by a sprites/manifest_*.js that does not exist on disk (exit code 1).
  2. UNREFERENCED (rough): a file in sprites/, sprites/masks/, img/, audio/, vendor/ whose name is neither in a manifest nor
     mentioned (whole name, or its stem for generated names) in any .js/.html/.json/.py under ios/WebGame or tests/.
     Paths built at run time ('sprites/' + set + '_' + clip ...) are NOT seen, so this is a candidate list for a human, not a delete list.
  3. decoded size per sprite set (w*h*4 from the PNG header) = what the frame cache holds when the whole set is loaded."""
import json, os, re, struct, sys, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(ROOT, "ios", "WebGame")


def png_wh(p):
    with open(p, "rb") as f: h = f.read(24)
    return struct.unpack(">II", h[16:24]) if h[:8] == b"\x89PNG\r\n\x1a\n" else (0, 0)


def main():
    sp = os.path.join(W, "sprites")
    named = collections.defaultdict(set)   # file -> manifests naming it
    for m in sorted(os.listdir(sp)):
        if m.startswith("manifest_") and m.endswith(".js"):
            txt = open(os.path.join(sp, m), encoding="utf-8", errors="replace").read()
            for f in re.findall(r'"([^"/]+\.(?:png|jpg|jpeg|webp))"', txt): named[f].add(m)
    # masks live in sprites/masks (manifest_masks*.js)
    missing = []
    for f, ms in sorted(named.items()):
        if not (os.path.exists(os.path.join(sp, f)) or os.path.exists(os.path.join(sp, "masks", f)) or os.path.exists(os.path.join(W, "img", f))):
            missing.append((f, sorted(ms)[0]))
    corpus = []
    for base in (W, os.path.join(ROOT, "tests")):
        for dp, dn, fn in os.walk(base):
            if "sprites" in dp.split(os.sep) and not dp.endswith("sprites"): pass
            for n in fn:
                if n.startswith("manifest_") or not re.search(r"\.(js|html|json|py|cjs|mjs)$", n) or os.path.getsize(os.path.join(dp, n)) > 3e6 and n.endswith("_bank.js"): continue
                corpus.append(open(os.path.join(dp, n), encoding="utf-8", errors="replace").read())
    blob = "\n".join(corpus)
    unref = []
    for sub in ("sprites", "sprites/masks", "img", "audio", "vendor", "fonts", ""):
        d = os.path.join(W, sub)
        for n in sorted(os.listdir(d)):
            p = os.path.join(d, n)
            if not os.path.isfile(p) or n.startswith("manifest_") or n in named or re.search(r"\.(js|html)$", n) and sub == "": continue
            if re.search(r"\.(png|jpg|jpeg|webp|mp3|m4a|ogg|wav|woff2?|ttf|otf|js|orig|json)$", n) is None: continue
            stem = re.sub(r"(_d\d+_\d+|_\d+)?\.[a-z0-9]+$", "", n)
            if n in blob or (sub.startswith("sprites") and stem and stem in blob) or os.path.splitext(n)[0] in blob: continue
            unref.append((os.path.join(sub, n), os.path.getsize(p)))
    decoded = collections.Counter(); files = collections.Counter(); disk = collections.Counter()
    sets = sorted({re.match(r"manifest_(.*)\.js", m).group(1) for m in os.listdir(sp) if m.startswith("manifest_")}, key=len, reverse=True)
    for n in os.listdir(sp):
        if n.endswith(".png"):
            s = next((s for s in sets if n.startswith(s + "_")), "(" + n.split("_")[0] + ")")
            w, h = png_wh(os.path.join(sp, n)); decoded[s] += w * h * 4; files[s] += 1; disk[s] += os.path.getsize(os.path.join(sp, n))
    out = {"missing": missing, "unreferenced": unref, "decoded_mb": {k: round(v / 1e6, 1) for k, v in decoded.most_common()}, "disk_mb": {k: round(v / 1e6, 1) for k, v in disk.items()}, "files": dict(files), "decoded_total_mb": round(sum(decoded.values()) / 1e6, 1)}
    if "--json" in sys.argv: print(json.dumps(out, indent=1)); return 1 if missing else 0
    print("manifest files missing on disk: %d" % len(missing)); [print("  MISSING %s (named in %s)" % x) for x in missing[:40]]
    tb = sum(s for _, s in unref); print("unreferenced candidates: %d files, %.1f MB" % (len(unref), tb / 1e6))
    for p, s in sorted(unref, key=lambda x: -x[1])[:25]: print("  %8.1f KB  %s" % (s / 1e3, p))
    print("decoded RGBA if a whole set is resident (MB), total %.0f MB over %d sets:" % (out["decoded_total_mb"], len(decoded)))
    for k, v in decoded.most_common(12): print("  %-14s %7.1f MB decoded  %6.1f MB on disk  %4d files" % (k, v / 1e6, disk[k] / 1e6, files[k]))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
