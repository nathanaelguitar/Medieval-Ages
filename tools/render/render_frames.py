#!/usr/bin/env python3
"""Render deterministic frames of the roam world, resumably.

Drives the real game headless in Chromium at a fixed viewport, advances the
simulation by a fixed step, and writes one PNG per frame with a manifest that
records the hash of each finished frame. Killing it and starting again skips
the frames that are already on disk and still match their hash.

    python3 tools/render/render_frames.py --frames 12 --out ~/render/smoke
"""
import argparse, hashlib, json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from playwright.sync_api import sync_playwright          # noqa: E402
from test_overworld import INIT, URL                      # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(path):
    try:
        return json.loads(path.read_text())
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=12)
    ap.add_argument("--out", default=str(Path.home() / "render" / "smoke"))
    ap.add_argument("--seed", type=int, default=20261127)
    ap.add_argument("--step", type=float, default=0.05)
    ap.add_argument("--ticks", type=int, default=40, help="simulation steps between frames")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--browser", default="chromium")
    a = ap.parse_args()

    out = Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    mpath = out / "manifest.json"
    man = load_manifest(mpath) or {
        "scene": "roam-world-home", "seed": a.seed, "viewport": [a.width, a.height],
        "frames": a.frames, "step": a.step, "ticks": a.ticks, "engine": a.browser,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "items": {},
    }
    # a changed scene or viewport invalidates earlier frames
    if (man["seed"] != a.seed or man["viewport"] != [a.width, a.height]
            or man.get("engine") != a.browser):
        print("scene changed, clearing earlier frames")
        for f in out.glob("frame_*.png"):
            f.unlink()
        man["items"] = {}
        man.update(seed=a.seed, viewport=[a.width, a.height], engine=a.browser)
    man["frames"] = a.frames
    man["ticks"] = a.ticks
    man["step"] = a.step
    mpath.write_text(json.dumps(man, indent=1))

    def done(i):
        rec = man["items"].get(str(i))
        p = out / ("frame_%05d.png" % i)
        return bool(rec and p.exists() and sha256(p) == rec["sha256"])

    todo = [i for i in range(a.frames) if not done(i)]
    print("frames %d, already done %d, to render %d" % (a.frames, a.frames - len(todo), len(todo)))
    if not todo:
        print("nothing to do")
        return 0

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": a.width, "height": a.height})
        p = ctx.new_page()
        errs = []
        p.on("pageerror", lambda e: errs.append(str(e)))
        p.add_init_script(INIT)
        p.goto(URL + "#world")
        p.wait_for_timeout(1800)
        p.evaluate("PE_ROAM.begin()")
        p.wait_for_timeout(2500)
        # walk to the first frame we still need, so a resumed run lines up with the same simulation time
        first = todo[0]
        if first:
            p.evaluate("(n) => { PE_ROAM.ff(n, %f); return 0; }" % a.step, first * a.ticks)
        for i in todo:
            if i > first:
                p.evaluate("(n) => { PE_ROAM.ff(n, %f); return 0; }" % a.step, a.ticks)
            p.evaluate("() => { try { render(); } catch (_) {} return 0; }")
            path = out / ("frame_%05d.png" % i)
            p.screenshot(path=str(path))
            man["items"][str(i)] = {
                "sha256": sha256(path), "bytes": path.stat().st_size,
                "t": i * a.ticks * a.step,
            }
            mpath.write_text(json.dumps(man, indent=1))
            print("frame %05d  %8d bytes  t=%.2f" % (i, path.stat().st_size, i * a.ticks * a.step))
        br.close()
    man["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    man["pageErrors"] = errs[:5]
    mpath.write_text(json.dumps(man, indent=1))
    print("wrote %d frames to %s" % (a.frames, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
