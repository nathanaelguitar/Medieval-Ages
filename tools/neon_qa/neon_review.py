#!/usr/bin/env python3
"""Send each scenario's screenshots to GEMINI NEON through the agy CLI and parse the answer into JSON findings. Runs on the MAC (agy is installed there).

    python3 tools/neon_qa/neon_review.py --results RUN_DIR [--cache CACHE_DIR] [--only substr] [--max-calls N] [--dry]

How images are passed: agy has no image flag. The prompt names absolute file paths of PNGs ("Open each of these image files ...") and agy's own
file-view tool opens them (verified 2026-11-22: a PNG under /tmp, outside the cwd, was read and described correctly with --dangerously-skip-permissions).
So up to MAX_IMAGES paths go in ONE call; frame sequences are contact sheets (one image, 12 frames) to save quota.

Quota rules: NEVER the Gemini API key (only `zsh -ic 'command agy ...'`, the Gemini subscription). 1 call per scenario (2 when it has > MAX_IMAGES images).
Each call runs in the background with its log in /tmp/agy_qa/<run>/<scenario>.log. A rate / quota / image-limit reply is NOT retried in a tight loop and the
API key is never a fallback: the script retries with exponential backoff (BACKOFF), and when still blocked it stops, writes "BLOCKED" state to the cache and exits 3 -
rerun the same command later and finished scenarios are skipped (cache = one JSON per scenario+browser).
"""
import argparse, json, os, re, shlex, subprocess, sys, time
from pathlib import Path

MODEL = "gemini-4-neon-high"
MAX_IMAGES = 6
BACKOFF = [120, 300, 900]             # seconds between retries on a quota / rate reply
CALL_TIMEOUT = 900
QUOTA_RE = re.compile(r"quota|rate.?limit|429|resource.?exhausted|try again (later|in)|too many requests|exceeded|limit reached|capacity", re.I)

PROMPT = """You are a senior game QA tester doing a MULTIMODAL review of screenshots from an automated play-test of "Medieval Ages", a mobile real-time-strategy game (Age of Empires style, isometric 2D sprites, open roam world). Do NOT edit, create or delete any file; only open the image files and answer.

STEP 1. Open EVERY one of these image files with your image-viewing ability (all of them, one by one):
{images}

What the scenario was (automated, headless browser, {browser}, viewport {viewport}):
  scenario id: {sid}
  intent: {desc}
  expected: {expect}
Automated checks already known for this run (do not just repeat them; use them as hints): {hints}

STEP 2. For each image, in 1-2 sentences, DESCRIBE what you actually see (units, buildings, HUD, text you can read). Be literal; if something is unreadable say so.

STEP 3. List every BUG you can see or strongly infer. Look especially for: sprites missing or drawn as flat vector cartoon figures instead of the detailed baked units; wrong team colour (team 0 must be blue/own colour, team 1 red/enemy; a unit with the wrong tint or no tint); units overlapping or standing inside each other or inside buildings; units floating, cut off, or drawn at the wrong scale; UI clipped, overlapping, off-screen or too small to tap; labels or buttons untranslated, wrong, truncated or with typos; fog-of-war glitches; odd or missing animations (units idle when they should fight, no attack pose, no death pose, ranged units not shooting); impossible states (negative or wrong numbers, over-cap population, duplicate/ghost units); visual artifacts (seams, flicker, blocky ground, z-order mistakes). In frame sequences (contact sheets labelled t=+Ns) judge the MOTION: do units move, attack and die plausibly?
GAME RULES THAT ARE BY DESIGN (do not report them as bugs):
- Team colours: the player (team 0) wears its CIVILISATION's colour and the enemy (team 1) the opposite one. England and Portugal are RED, the Holy Roman Empire is GOLD with black, Scotland / France / Spain / Italy are BLUE; the enemy is then blue (or red). So "team 0 is red and team 1 is blue" is normal. Report colours only when both sides share one colour, a unit has no team colour at all, or a unit's ring / banner / minimap dot disagrees with its own tint.
- The player's units are on the Defensive stance: an idle unit answers a foe only inside its short leash and does not walk out to a shooter that is farther away. Idle melee units standing out of reach of the enemy are therefore normal; report idle units only when an enemy stands inside their weapon range and they do nothing.
- A flat single-colour team silhouette is the loading placeholder of a sprite that is still loading: report it only if the SAME unit stays a silhouette in every image of the sequence.
- Screens are 844x390 phone landscape (very small units, dense HUD); toasts, tutorial hints and a "Wandering Peddler" / camps / banners from the open world may appear. Resources of 99999 and a dev-spawned crowd are test cheats.
Do NOT invent bugs: if everything looks fine say so. Do not report the same bug twice. Judge only what is visible; if you infer, say "inferred".

STEP 4. End your answer with ONE JSON block, exactly this shape, fenced with ```json:
```json
{{"summary": "2-3 sentences", "findings": [
  {{"title": "short", "severity": "Blocker|Major|Minor|Cosmetic", "area": "Sprites|Team colour|HUD|Text|Fog|Animation|Gameplay|Performance|Other", "image": "the exact file name (e.g. 03_foo.png) that shows it", "what": "what is wrong, concrete", "expected": "what should be", "repro": "how to reproduce: scenario id + the step"}}
]}}
```
Severity: Blocker = cannot play / crash / soft-lock; Major = clearly broken feature, wrong unit art, unusable UI; Minor = noticeable polish problem; Cosmetic = tiny visual nit. Empty "findings": [] if nothing is wrong."""


def agy_call(prompt, log, tag):
    """one agy run in the background (its own process group), logged; returns (rc, text)."""
    cmd = "zsh -ic %s" % shlex.quote("command agy --dangerously-skip-permissions --model %s -p %s" % (MODEL, shlex.quote(prompt)))
    with open(log, "w") as lf:
        p = subprocess.Popen(cmd, shell=True, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True, cwd="/tmp/agy_qa")
        t0 = time.time()
        while p.poll() is None:
            if time.time() - t0 > CALL_TIMEOUT:
                os.killpg(p.pid, 15)             # only this call's own process group
                time.sleep(2)
                return 124, Path(log).read_text()
            time.sleep(2)
    return p.returncode, Path(log).read_text()


def parse(text):
    m = list(re.finditer(r"```json\s*(\{.*?\})\s*```", text, re.S))
    cand = m[-1].group(1) if m else None
    if not cand:
        i = text.rfind('{"summary"')
        cand = text[i:] if i >= 0 else None
    if not cand:
        return None
    for attempt in (cand, re.sub(r",\s*([\]}])", r"\1", cand)):
        try:
            return json.loads(attempt)
        except Exception:
            pass
    return None


def pick_images(R, rdir):
    """the images to send: the contact sheets first, then the plain shots, capped; returns [(abs path, caption)]."""
    sheets = [s for s in R["shots"] if s["kind"] == "sheet"]
    shots = [s for s in R["shots"] if s["kind"] == "shot"]
    frames = [s for s in R["shots"] if s["kind"] == "frame"]
    out = sheets + shots
    if not sheets and frames:
        out += frames[:: max(1, len(frames) // 4)]
    return [(str((rdir / s["file"]).resolve()), s["caption"]) for s in out]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, help="run_qa.py output dir (contains <browser>/<scenario>/result.json)")
    ap.add_argument("--cache", default="", help="default RESULTS/neon_cache")
    ap.add_argument("--only", default="")
    ap.add_argument("--max-calls", type=int, default=60, help="stop after this many agy calls in this invocation (quota guard)")
    ap.add_argument("--workers", type=int, default=1, help="parallel agy calls (each is its own process; mind the quota)")
    ap.add_argument("--dry", action="store_true", help="build the prompts, do not call agy")
    a = ap.parse_args()
    res = Path(a.results).resolve()
    cache = Path(a.cache or res / "neon_cache")
    cache.mkdir(parents=True, exist_ok=True)
    runid = res.name
    logd = Path("/tmp/agy_qa") / runid
    logd.mkdir(parents=True, exist_ok=True)
    only = [x for x in a.only.split(",") if x]
    jobs = []
    for rf in sorted(res.glob("*/*/result.json")):
        R = json.loads(rf.read_text())
        if R["status"] == "skipped" or not R["shots"]:
            continue
        if only and not any(o in R["id"] for o in only):
            continue
        jobs.append((rf.parent, R))
    print("%d scenarios with images" % len(jobs), flush=True)
    import threading, concurrent.futures as cf_
    lock = threading.Lock(); stop = threading.Event(); st = {'calls': 0, 'rc': 0}
    def process(rdir, R):
        key = "%s__%s" % (R["browser"], R["id"])
        cf = cache / (key + ".json")
        if cf.exists() and json.loads(cf.read_text()).get("status") == "ok":
            print("cached  %s" % key, flush=True)
            return
        imgs = pick_images(R, rdir)
        chunks = [imgs[i:i + MAX_IMAGES] for i in range(0, len(imgs), MAX_IMAGES)][:2]      # at most 2 calls per scenario
        hints = []
        for x in R["assertions"]:
            if not x["ok"]:
                hints.append("FAILED %s: %s" % (x["name"], x["detail"][:140]))
        for c in R["console"][:4]:
            hints.append("console %s: %s" % (c["type"], c["text"][:100]))
        hints += ["page error: " + e[:100] for e in R["page_errors"][:3]]
        merged = {"id": R["id"], "browser": R["browser"], "status": "ok", "findings": [], "summaries": [], "images": [p for c in chunks for p, _ in c], "raw_logs": []}
        for ci, chunk in enumerate(chunks):
            listing = "\n".join("  %d. %s  (%s)" % (i + 1, p, cap[:160]) for i, (p, cap) in enumerate(chunk))
            prompt = PROMPT.format(images=listing, browser=R["browser"], viewport=R.get("viewport"), sid=R["id"], desc=R["desc"], expect=R.get("expect") or "(none given)", hints="; ".join(hints) or "none")
            if a.dry:
                print("---- prompt for %s chunk %d ----\n%s" % (key, ci, prompt[:1500]))
                continue
            with lock:
                over = st['calls'] >= a.max_calls
            if over or stop.is_set():
                if over: print("max-calls reached (%d): stopping; rerun to continue" % a.max_calls, flush=True)
                return
            for attempt in range(len(BACKOFF) + 1):
                log = logd / ("%s_%d_try%d.log" % (key, ci, attempt))
                with lock: st['calls'] += 1
                rc, text = agy_call(prompt, str(log), key)
                merged["raw_logs"].append(str(log))
                blocked = bool(QUOTA_RE.search(text[-1500:])) and parse(text) is None
                if rc == 0 and not blocked:
                    break
                if attempt < len(BACKOFF):
                    print("  quota/error on %s (rc=%s); waiting %ds before retry %d" % (key, rc, BACKOFF[attempt], attempt + 1), flush=True)
                    time.sleep(BACKOFF[attempt])
            else:
                (cache / "BLOCKED.json").write_text(json.dumps({"at": time.strftime("%FT%T"), "scenario": key, "last_log": str(log), "tail": text[-600:]}, indent=1))
                print("BLOCKED by agy quota / error at %s. NOT switching to the API key. State in %s. Rerun later." % (key, cache / "BLOCKED.json"), flush=True)
                stop.set(); st['rc'] = 3
                return
            j = parse(text)
            if j is None:
                merged["status"] = "unparsed"
                merged["findings"].append({"title": "Neon answer could not be parsed", "severity": "Cosmetic", "area": "Other", "image": "", "what": "see " + str(log), "expected": "", "repro": R["id"], "meta": True})
                merged["summaries"].append(text[-800:])
            else:
                merged["summaries"].append(j.get("summary", ""))
                for f in j.get("findings", []):
                    f["image"] = os.path.basename(str(f.get("image", "")))
                    merged["findings"].append(f)
            print("  %s chunk %d: %d findings" % (key, ci, len(j.get("findings", [])) if j else -1), flush=True)
        if not a.dry:
            merged["answered_at"] = time.strftime("%FT%T")
            cf.write_text(json.dumps(merged, indent=1))


    with cf_.ThreadPoolExecutor(max_workers=max(1, a.workers)) as ex:
        list(ex.map(lambda j: process(*j), jobs))
    if st['rc']:
        return st['rc']
    if (cache / "BLOCKED.json").exists() and not a.dry:
        (cache / "BLOCKED.json").unlink()
    return 0


if __name__ == "__main__":
    os.makedirs("/tmp/agy_qa", exist_ok=True)
    sys.exit(main())
