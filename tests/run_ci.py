#!/usr/bin/env python3
"""Whole-suite runner (docs/PRODUCTION_READINESS.md section 5).  Run it on the Spark, not on the Mac:

    tests/run_ci.sh                 # from a Mac checkout: syncs a copy to the Spark, runs there under spark-claim, prints the summary
    python3 tests/run_ci.py         # on the machine that should run it (what run_ci.sh calls)
    python3 tests/run_ci.py -j 6 --only roam_home,save --skip perf --no-retry

Phases: 1 static (node --check of every game script, telemetry worker + unit tests), 2 functional WebKit tests in parallel
(-j, default 4), 3 timing-sensitive tests ONE AT A TIME (they compare frame cost and measure nothing under load).
A test that fails under parallel load is re-run alone once: pass-on-retry is listed as FLAKY (load-sensitive, exit code 0),
fail-on-retry is FAIL (exit code 1). Logs: <logdir>/<test>.log. Summary: <logdir>/summary.json.  Exit code 0 only when nothing FAILed."""
import argparse, concurrent.futures as cf, glob, json, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests")
# Timing/frame-cost tests: serial, alone, never in the parallel pool (docs/PRODUCTION_READINESS.md section 5, flaky list).
SERIAL = ["test_roam_perf", "test_knight_variants", "test_roam_world", "test_roam_home", "test_roam_home_sight", "test_roam_endless", "test_roam_fog_ghost", "test_world_economy", "test_queue", "test_world_bake"]
# Not tests: helpers and probes.
SKIP = {"_probe_home", "_retention_helpers", "banner_tint_probe", "diag_mask"}
TIMEOUT = {"default": 600, "test_roam_world": 1200, "test_roam_perf": 900}


def node_path():
    """acorn + acorn-walk for tests/i18n/es_audit.cjs: NODE_PATH if already set, else the first known place that has acorn."""
    if os.environ.get("NODE_PATH"): return os.environ["NODE_PATH"]
    for c in ("/usr/share/nodejs", os.path.expanduser("~/repos/qwen-code/node_modules"), os.path.join(ROOT, "node_modules")):
        if os.path.isdir(os.path.join(c, "acorn")) and os.path.isdir(os.path.join(c, "acorn-walk")): return c
    return ""


def run(cmd, log, timeout, cwd=ROOT):
    t0 = time.time()
    env = dict(os.environ); np_ = node_path()
    if np_: env["NODE_PATH"] = np_
    try:
        with open(log, "w") as f:
            p = subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, timeout=timeout, env=env)
        rc = p.returncode
    except subprocess.TimeoutExpired:
        rc = 124
    except FileNotFoundError as e:
        rc = 127
        with open(log, "a") as f: f.write(str(e))
    return rc, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-j", type=int, default=4); ap.add_argument("--only", default=""); ap.add_argument("--skip", default="")
    ap.add_argument("--no-retry", action="store_true"); ap.add_argument("--logdir", default=os.path.join(ROOT, "ci-logs"))
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    only = [w for w in a.only.split(",") if w]; skip = [w for w in a.skip.split(",") if w]
    names = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(TESTS, "test_*.py")))
    # tests/i18n/es_test.py and es_narration_test.py need command-line arguments (a root and an engine): run by hand, not here
    names = [n for n in names if n not in SKIP and (not only or any(w in n for w in only)) and not any(w in n for w in skip)]
    serial = [n for n in names if n in SERIAL]; par = [n for n in names if n not in SERIAL]
    if a.list:
        print("parallel:", *par, "\nserial:", *serial); return 0
    os.makedirs(a.logdir, exist_ok=True)
    rows = []   # (phase, name, status, seconds)
    def static():
        jobs = []
        for js in sorted(glob.glob(os.path.join(ROOT, "ios", "WebGame", "*.js")) + glob.glob(os.path.join(ROOT, "telemetry-worker", "src", "*.js"))):
            jobs.append(("node --check " + os.path.relpath(js, ROOT), ["node", "--check", js]))
        if os.path.exists(os.path.join(TESTS, "unit", "run_all.cjs")): jobs.append(("unit (node tests/unit/run_all.cjs)", ["node", os.path.join(TESTS, "unit", "run_all.cjs")]))
        if os.path.exists(os.path.join(ROOT, "telemetry-worker", "test.mjs")): jobs.append(("telemetry-worker/test.mjs", ["node", os.path.join(ROOT, "telemetry-worker", "test.mjs")]))
        if os.path.exists(os.path.join(TESTS, "i18n", "es_audit.cjs")) and node_path(): jobs.append(("i18n es_audit.cjs", ["node", os.path.join(TESTS, "i18n", "es_audit.cjs")]))
        if os.path.exists(os.path.join(TESTS, "i18n", "king_es.cjs")) and node_path(): jobs.append(("i18n king_es.cjs", ["node", os.path.join(TESTS, "i18n", "king_es.cjs")]))   # the king wardrobe strings live in king.js, outside the es_audit walk
        if os.path.exists(os.path.join(TESTS, "i18n", "es_audit.cjs")) and not node_path():
            rows.append(("static", "i18n es_audit.cjs (acorn and acorn-walk not found: NOT RUN, set NODE_PATH)", "FAIL", 0))   # never skipped silently
        for label, cmd in jobs:
            rc, dt = run(cmd, os.path.join(a.logdir, "static_" + label.replace("/", "_").replace(" ", "_")[:60] + ".log"), 300)
            rows.append(("static", label, "PASS" if rc == 0 else "FAIL", dt))
    def one(n):
        rc, dt = run([sys.executable, os.path.join(TESTS, n + ".py")], os.path.join(a.logdir, n.replace("/", "_") + ".log"), TIMEOUT.get(n, TIMEOUT["default"]))
        return n, rc, dt
    t0 = time.time()
    if not only: static()
    failed = []
    with cf.ThreadPoolExecutor(max_workers=max(1, a.j)) as ex:
        for n, rc, dt in ex.map(one, par):
            if rc == 0: rows.append(("parallel", n, "PASS", dt))
            else: failed.append((n, rc, dt))
    # retry the parallel failures alone: pass-on-retry = FLAKY (load-sensitive)
    for n, rc, dt in failed:
        if a.no_retry: rows.append(("parallel", n, "FAIL", dt)); continue
        n2, rc2, dt2 = one(n)
        rows.append(("parallel", n, "FLAKY" if rc2 == 0 else "FAIL", dt + dt2))
    for n in serial:
        n2, rc2, dt2 = one(n)
        if rc2 != 0 and not a.no_retry:
            n3, rc3, dt3 = one(n); rc2 = rc3; dt2 += dt3
            rows.append(("serial", n, "FLAKY" if rc3 == 0 else "FAIL", dt2)); continue
        rows.append(("serial", n, "PASS" if rc2 == 0 else "FAIL", dt2))
    cnt = {s: sum(1 for r in rows if r[2] == s) for s in ("PASS", "FLAKY", "FAIL")}
    # nothing is skipped silently: tests that skipped checks inside themselves (unittest "skipped=N", or a "SKIP" line) and everything the runner leaves out are listed
    import re
    skipped = []
    for ph, n, st, dt in rows:
        lg = os.path.join(a.logdir, n.replace("/", "_") + ".log")
        if ph == "static" or not os.path.exists(lg): continue
        txt = open(lg, errors="replace").read()
        m = re.search(r"skipped=\d+", txt) or re.search(r"^SKIP.*$", txt, re.M)
        if m: skipped.append((n, m.group(0)[:100]))
    for n, why in skipped: print("SKIPPED INSIDE  %-40s %s" % (n[:40], why))
    print("NOT RUN BY DESIGN: helpers %s; tests/i18n/es_test.py and es_narration_test.py need a root and an engine argument (run them by hand); C engine tests (scripts/test.sh)" % sorted(SKIP))
    print("\n%-9s %-48s %-6s %7s" % ("phase", "test", "result", "secs"))
    for ph, n, st, dt in rows:
        if st != "PASS" or "-v" in sys.argv: print("%-9s %-48s %-6s %7.1f" % (ph, n[:48], st, dt))
    print("\nTOTAL %d  PASS %d  FLAKY %d  FAIL %d  wall %.0fs  logs %s" % (len(rows), cnt["PASS"], cnt["FLAKY"], cnt["FAIL"], time.time() - t0, a.logdir))
    json.dump({"rows": rows, "counts": cnt, "skipped_inside": skipped, "excluded_helpers": sorted(SKIP), "wall": time.time() - t0}, open(os.path.join(a.logdir, "summary.json"), "w"), indent=1)
    return 1 if cnt["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
