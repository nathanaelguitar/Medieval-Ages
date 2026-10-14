#!/usr/bin/env python3
"""Validate every App Store text field in this folder against Apple's limits and keyword rules.

Fields are marked in the .md files like this (the fenced block is the exact text to paste):

    <!-- field: en-US.keywords -->
    ```
    castle,empire,war
    ```

The part after the last dot picks the rule set (name, subtitle, promo, description, keywords,
whats_new, iae_ref, iae_name, iae_short, iae_long, cpp_ref, cpp_promo, nom_name, nom_desc,
nom_details); the part before it is the locale or variant, used to pair keywords with the
name/subtitle they must not repeat (a CPP or variant may name its base locale with "@en-US").

Limits (sources, fetched 2026-10-14):
  developer.apple.com/app-store/product-page/  and  App Store Connect Help > App information /
  Platform version information: name 2-30, subtitle 30, promotional text 170, description 4000,
  keywords 100 (bytes per the Help page, characters per the product-page article: both checked),
  What's New 4000.
  App Store Connect Help > In-app events: reference name 64, event name 30, short description 50,
  long description 120.  Custom product pages: promotional text 170.  Product page optimization /
  CPP reference names 64.  Featuring nomination template: name 60, description 1000, details 500.
Keyword rules (product-page article + Help): comma-separated with no spaces around commas; each
keyword longer than two characters; no duplicates; nothing already in the app name, subtitle or
company name; no plurals of words already present; no category names or the word "app"; no
special characters such as # or @; no competitor or trademarked names.
Exit status 1 if any field fails.
"""
import glob, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIMITS = {"name": 30, "subtitle": 30, "promo": 170, "description": 4000, "keywords": 100, "whats_new": 4000,
          "iae_ref": 64, "iae_name": 30, "iae_short": 50, "iae_long": 120, "cpp_ref": 64, "cpp_promo": 170,
          "nom_name": 60, "nom_desc": 1000, "nom_details": 500}
COMPANY = {"victors", "conquerors"}                       # the seller/company name is searchable already
CATEGORY = {"app", "apps", "game", "games", "strategy", "simulation", "iphone", "ios", "free"}
# competitor games/studios and trademarks a medieval RTS might be tempted by (Guideline 2.3.7)
TRADEMARKS = ["age of empires", "aoe", "aoe2", "age of mythology", "stronghold", "civilization", "civ",
              "total war", "rise of kingdoms", "clash of clans", "clash", "warcraft", "starcraft", "command & conquer",
              "command and conquer", "kingdom rush", "northgard", "manor lords", "crusader kings", "mount & blade",
              "mount and blade", "settlers", "anno", "lords mobile", "game of thrones", "microsoft", "ensemble"]
# other platforms / storefronts (Guideline 2.3.10) and prices (2.3.7) in any public text
PLATFORMS = ["android", "google play", "play store", "steam", "windows", "xbox", "playstation", "nintendo", "poki"]
PRICE = re.compile(r"[$€£]\s?\d|\b\d+(\.\d\d)?\s?(usd|dollars)\b", re.I)

def words(s): return re.findall(r"[a-z0-9áéíóúñü']+", s.lower())

def stem(w):
    """Singular form, so a plural of a word already present is caught (armies/army, castles/castle)."""
    if len(w) > 4 and w.endswith("ies"): return w[:-3] + "y"
    if len(w) > 4 and w.endswith(("ses", "xes", "ches", "shes")): return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"): return w[:-1]
    return w

def fields():
    out = []
    for path in sorted(glob.glob(os.path.join(HERE, "*.md"))):
        txt = open(path, encoding="utf-8").read()
        for m in re.finditer(r"<!--\s*field:\s*([^\s]+)\s*-->\s*\n```[a-z]*\n(.*?)\n```", txt, re.S):
            out.append((os.path.basename(path), m.group(1), m.group(2)))
    return out

def main():
    F = fields(); errors = 0; by_key = {k: v for _, k, v in F}
    print(f"{'field':44} {'chars':>5} {'bytes':>5} {'limit':>5}  result")
    for fn, key, val in F:
        kind = key.rsplit(".", 1)[-1]; loc = key.rsplit(".", 1)[0]
        lim = LIMITS.get(kind)
        if lim is None: print(f"{key:44} unknown field kind"); errors += 1; continue
        n, nb = len(val), len(val.encode("utf-8")); probs = []
        if n > lim: probs.append(f"{n} chars > {lim}")
        if kind == "keywords" and nb > lim: probs.append(f"{nb} bytes > {lim}")
        if kind == "name" and n < 2: probs.append("name shorter than 2")
        if "\n" in val and kind in ("name", "subtitle", "keywords", "iae_name", "iae_short", "iae_ref", "cpp_ref", "nom_name"):
            probs.append("line break in a one-line field")
        low = val.lower()
        for t in TRADEMARKS:
            if re.search(r"(?<![a-z])" + re.escape(t) + r"(?![a-z])", low): probs.append(f"trademark/competitor '{t}'")
        if not kind.startswith("nom_"):
            for p in PLATFORMS:
                if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", low): probs.append(f"other platform '{p}'")
            if PRICE.search(val): probs.append("price in metadata")
        if kind == "keywords":
            base = loc.split("@")[-1] if "@" in loc else loc
            terms = val.split(",")
            if any(t != t.strip() for t in terms): probs.append("space before/after a comma (wasted characters)")
            if any(not t.strip() for t in terms): probs.append("empty keyword (double or trailing comma)")
            if re.search(r"[#@;|]", val): probs.append("special character")
            for t in terms:
                if len(t.strip()) <= 2: probs.append(f"keyword '{t}' not longer than 2 characters")
            taken = {}
            for src in ("name", "subtitle"):
                for w in words(by_key.get(f"{base}.{src}", "")): taken.setdefault(stem(w), f"{src} '{w}'")
            for w in COMPANY: taken.setdefault(stem(w), f"company '{w}'")
            seen = {}
            for t in terms:
                for w in words(t):
                    s = stem(w)
                    if w in CATEGORY: probs.append(f"category/generic word '{w}'")
                    if s in taken: probs.append(f"'{w}' repeats {taken[s]}")
                    elif s in seen and seen[s] != t: probs.append(f"'{w}' repeats keyword '{seen[s]}'")
                    elif s in seen: probs.append(f"'{w}' duplicated")
                    seen.setdefault(s, t)
            if len(set(x.strip().lower() for x in terms)) != len(terms): probs.append("duplicate keyword")
            info = f"  [{len(terms)} keywords, {lim - nb} bytes spare]"
        else:
            info = ""
        res = "OK" if not probs else "FAIL: " + "; ".join(dict.fromkeys(probs))
        errors += bool(probs)
        print(f"{key:44} {n:5} {nb:5} {lim:5}  {res}{info}")
    print(f"\n{len(F)} fields checked, {errors} failing")
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
