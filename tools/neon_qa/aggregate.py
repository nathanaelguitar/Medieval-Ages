#!/usr/bin/env python3
"""Merge the driver's hard errors (run_qa.py results) and Neon's findings (neon_review.py cache) into docs/QA_NEON_FINDINGS_R2.md, in the format of
docs/QA_NEON_FINDINGS.md (summary by severity, quick index, findings with evidence images copied to docs/qa_shots_r2/, repro steps), de-duplicated
against the first run's findings (marked known / known-fixed).

    python3 tools/neon_qa/aggregate.py --results RUN_DIR [--cache RUN_DIR/neon_cache] [--docs DOCS_DIR] [--first docs/QA_NEON_FINDINGS.md]
"""
import argparse, collections, json, re, shutil, sys, time
from pathlib import Path

SEV = ["Blocker", "Major", "Minor", "Cosmetic"]


def norm(s):
    return set(w for w in re.findall(r"[a-z0-9]{4,}", (s or "").lower()) if w not in {"that", "with", "this", "from", "when", "have", "there", "which", "should", "units", "unit", "game", "shows", "image", "screenshot"})


def sim(a, b):
    a, b = norm(a), norm(b)
    return len(a & b) / max(1, min(len(a), len(b)))


def parse_first(path):
    """the first run's findings: [{id, title, text, fixed}]"""
    out = []
    if not Path(path).exists():
        return out
    txt = Path(path).read_text()
    for m in re.finditer(r"^#### (F\d+[^:\n]*?):? (.+)$\n(.*?)(?=^#### |^### |^## |\Z)", txt, re.S | re.M):
        head = m.group(1)
        out.append({"id": head.split()[0].rstrip(":"), "title": m.group(2), "text": m.group(3)[:1500], "fixed": "FIXED" in head or "FIXED" in m.group(2)})
    return out


def sev_of(x):
    x = (x or "").strip().capitalize()
    return x if x in SEV else "Minor"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--cache", default="")
    ap.add_argument("--docs", default=str(Path(__file__).resolve().parents[2] / "docs"))
    ap.add_argument("--first", default="")
    ap.add_argument("--out-name", default="QA_NEON_FINDINGS_R2.md")
    ap.add_argument("--shots-name", default="qa_shots_r2")
    a = ap.parse_args()
    res = Path(a.results).resolve()
    docs = Path(a.docs)
    cache = Path(a.cache) if a.cache else res / "neon_cache"
    first = parse_first(a.first or docs / "QA_NEON_FINDINGS.md")
    shots_dir = docs / a.shots_name
    shots_dir.mkdir(parents=True, exist_ok=True)

    scen = []
    for rf in sorted(res.glob("*/*/result.json")):
        R = json.loads(rf.read_text())
        R["_dir"] = rf.parent
        scen.append(R)
    disc = json.loads((res / "discovery.json").read_text()) if (res / "discovery.json").exists() else {}

    F = []      # raw findings

    def add(**k):
        k.setdefault("shots", [])
        k.setdefault("scenarios", [])
        F.append(k)

    def shot_of(R, pred=None):
        for s in R["shots"]:
            if pred is None or pred(s):
                return (R, s)
        return None

    def last_shot(R):
        return (R, R["shots"][-1]) if R["shots"] else None

    # ---------------- driver findings
    by_sprite = collections.defaultdict(list)
    for R in scen:
        for x in R["assertions"]:
            if x["ok"]:
                continue
            m = re.match(r"sprite:(\w+)", x["name"])
            if m:
                by_sprite[m.group(1)].append((R, x))
                continue
            ev = last_shot(R)
            if x["name"].startswith("ui_overflow"):
                add(title="HUD element drawn off-screen or text cut off (%s)" % x["name"].split("@")[-1], severity=sev_of(x["severity"]), area="HUD", source="driver", key="ui:" + x["name"] + R["viewport"].split(" ")[-1],
                    what="DOM audit at %s: %s" % (R["viewport"], x["detail"]), expected="Every visible HUD element fully on screen, text not truncated.", scenarios=[R], shots=[ev] if ev else [])
            elif x["name"] == "auto_engage":
                add(title="Units do not engage each other on their own (%s)" % R["id"], severity="Major", area="Gameplay", source="driver", key="engage:" + R["id"],
                    what=x["detail"], expected="Hostile units within reach attack without an order.", scenarios=[R], shots=[ev] if ev else [])
            elif x["name"] == "no_idle_in_contact":
                add(title="Units stand idle in contact range during a fight (%s)" % R["id"], severity="Major", area="Animation", source="driver", key="idle:" + R["id"], what=x["detail"],
                    expected="No unit idles while an enemy is in reach.", scenarios=[R], shots=[ev] if ev else [])
            else:
                add(title="Check failed: %s (%s)" % (x["name"], R["id"]), severity=sev_of(x["severity"]), area="Other", source="driver", key="as:%s:%s" % (x["name"], R["id"]), what=x["detail"],
                    expected="Assertion %s holds." % x["name"], scenarios=[R], shots=[ev] if ev else [])
    for t, lst in by_sprite.items():
        shots = []
        for R, x in lst[:3]:
            sh = shot_of(R, lambda s, t=t: ("'%s'" % t) in s["caption"] or ("'%s'," % t) in s["caption"]) or last_shot(R)
            if sh:
                shots.append(sh)
        add(title="Unit type `%s` is drawn without its baked sprite (vector fallback / no frame)" % t, severity="Major", area="Sprites", source="driver", key="sprite:" + t,
            what="In %d scenario run(s) the engine drew `%s` as the flat vector figure or found no baked frame: %s" % (len(lst), t, lst[0][1]["detail"]),
            expected="Every unit type of both teams draws its baked sprite set (window.__figFallback stays 0).", scenarios=[r for r, _ in lst], shots=shots)
    errs = collections.defaultdict(list)
    for R in scen:
        for e in R["page_errors"]:
            errs[e[:160]].append(R)
    for e, lst in errs.items():
        add(title="Uncaught JS exception: %s" % e[:90], severity="Major", area="Other", source="driver", key="pe:" + e[:80], what="pageerror in %d scenario run(s): `%s`" % (len(lst), e), expected="No uncaught exceptions.",
            scenarios=lst, shots=[last_shot(lst[0])] if lst[0]["shots"] else [])
    cons = collections.defaultdict(list)
    for R in scen:
        for c in R["console"]:
            if c["type"] == "error":
                cons[c["text"][:140]].append(R)
    for t, lst in cons.items():
        add(title="Console error: %s" % t[:90], severity="Minor", area="Other", source="driver", key="ce:" + t[:80], what="console.error in %d scenario run(s): `%s`" % (len(lst), t), expected="No console errors.", scenarios=lst)
    reqs = collections.defaultdict(list)
    for R in scen:
        for r in R["failed_requests"]:
            reqs[re.sub(r"^\d+ ", "", r)[-80:]].append(R)
    for t, lst in reqs.items():
        add(title="Failed / 4xx request: %s" % t[-70:], severity="Minor", area="Other", source="driver", key="rq:" + t, what="request failed in %d run(s): %s" % (len(lst), t), expected="Every asset loads.", scenarios=lst)
    for R in scen:
        for c in R["counters"]:
            if c.get("at") == "end" and (c.get("figFallback") or c.get("teamFallback")):
                add(title="Fallback counters non-zero at the end of %s" % R["id"], severity="Major", area="Sprites", source="driver", key="ctr:" + R["id"],
                    what="`__figFallback=%s`, `__teamFallback=%s`, `__figLoading=%s`, `__imgRetries=%s`" % (c.get("figFallback"), c.get("teamFallback"), c.get("figLoading"), c.get("imgRetries")),
                    expected="Both fallback counters 0 for every unit that has a baked set.", scenarios=[R], shots=[last_shot(R)] if R["shots"] else [])
        for f in R["fps"]:
            if f["fps"] < 5:
                add(title="Low frame rate in %s (%s fps)" % (R["id"], f["fps"]), severity="Minor", area="Performance", source="driver", key="fps:" + R["id"],
                    what="rAF sampling: %s fps, worst frame %s ms (headless software rendering on the Spark, so treat as relative)" % (f["fps"], f["worstMs"]), expected=">= 5 fps headless.", scenarios=[R])
        if R["status"] == "error":
            add(title="Scenario aborted: %s" % R["id"], severity="Major", area="Other", source="driver", key="abort:" + R["id"], what=" | ".join(R["notes"])[:500] + " (could be the harness; check the step log in result.json)",
                expected="Scenario completes.", scenarios=[R], shots=[last_shot(R)] if R["shots"] else [])

    # ---------------- Neon findings
    n_neon = 0
    for cf in sorted(cache.glob("*.json")) if cache.exists() else []:
        if cf.name == "BLOCKED.json":
            continue
        N = json.loads(cf.read_text())
        R = next((r for r in scen if r["id"] == N["id"] and r["browser"] == N["browser"]), None)
        if not R:
            continue
        for f in N["findings"]:
            if f.get("meta"):
                continue
            n_neon += 1
            sh = None
            for s in R["shots"]:
                if s["file"].split("/")[-1] == f.get("image"):
                    sh = (R, s)
            add(title=f.get("title", "?"), severity=sev_of(f.get("severity")), area=f.get("area", "Other"), source="neon", key="neon:" + (f.get("title") or "")[:60], what=f.get("what", ""), expected=f.get("expected", ""),
                repro=f.get("repro", ""), scenarios=[R], shots=[sh] if sh else ([last_shot(R)] if R["shots"] else []))

    # ---------------- merge duplicates (same area, similar title+what), then compare with the first run
    merged = []
    for f in F:
        for m in merged:
            if m["area"] == f["area"] and (m["key"] == f["key"] or sim(m["title"] + " " + m["what"], f["title"] + " " + f["what"]) >= 0.6):
                m["scenarios"] += f["scenarios"]
                m["shots"] += f["shots"]
                m["sources"].add(f["source"])
                if SEV.index(f["severity"]) < SEV.index(m["severity"]):
                    m["severity"] = f["severity"]
                break
        else:
            f["sources"] = {f["source"]}
            merged.append(f)
    for m in merged:
        m["status"] = "NEW"
        for o in first:
            a_, b_ = norm(m["title"]), norm(o["title"] + " " + o["text"])
            if len(a_ & b_) >= 3 and len(a_ & b_) / max(1, len(a_)) >= 0.75:
                m["status"] = ("known, FIXED in round 1 (REGRESSION?): %s" if o["fixed"] else "known (already in round 1): %s") % o["id"]
                break
    merged.sort(key=lambda m: (SEV.index(m["severity"]), m["status"] != "NEW", m["title"]))
    for i, m in enumerate(merged, 1):
        m["id"] = "R2-F%02d" % i

    # ---------------- evidence images
    def copy_shot(R, s):
        dst = "%s_%s_%s" % (R["browser"], R["id"], s["file"].replace("/", "_"))
        shutil.copy(R["_dir"] / s["file"], shots_dir / dst)
        return "docs/%s/%s" % (a.shots_name, dst)
    for m in merged:
        seen, paths = set(), []
        for R, s in m["shots"]:
            p = copy_shot(R, s)
            if p not in seen and len(paths) < 4:
                seen.add(p)
                paths.append(p)
        m["paths"] = paths

    # ---------------- write
    cnt = collections.Counter(m["severity"] for m in merged)
    new = collections.Counter(m["severity"] for m in merged if m["status"] == "NEW")
    ran = [r for r in scen if r["status"] != "skipped"]
    skipped = [r for r in scen if r["status"] == "skipped"]
    brs = sorted({r["browser"] for r in scen})
    L = []
    L.append("# Medieval Ages (Roam World) — QA Findings, Round 2 (Neon play-test harness)\n")
    L.append("**Test Date:** %s" % time.strftime("%Y-%m-%d"))
    L.append("**Harness:** `tools/neon_qa/` (driver `run_qa.py` on the Spark, `neon_review.py` = Gemini Neon via agy, `aggregate.py`)")
    L.append("**Scope:** %d scenario runs (%d executed, %d skipped because the civ / unit does not exist yet) in %s; civs found: %s; unit types found: %d (%s)." % (
        len(scen), len(ran), len(skipped), ", ".join(brs), ", ".join(disc.get("civs", [])) or "?", len(disc.get("units", [])), ", ".join(u["t"] for u in disc.get("units", []))))
    L.append("**Page errors across all runs:** `%d` uncaught JS exceptions; Neon findings merged: %d.\n" % (sum(len(r["page_errors"]) for r in scen), n_neon))
    L.append("---\n\n## Executive Summary by Severity\n")
    L.append("| Severity | Count | New | Summary |\n|---|---:|---:|---|")
    for sv in SEV:
        items = [m for m in merged if m["severity"] == sv]
        L.append("| **%s** | %d | %d | %s |" % (sv, cnt[sv], new[sv], "; ".join(m["title"] for m in items[:6]) + (" ..." if len(items) > 6 else "") if items else "None."))
    L.append("\n### Quick Index (Grouped by Severity)\n")
    for sv in SEV:
        items = [m for m in merged if m["severity"] == sv]
        if not items:
            continue
        L.append("#### %s (%d)" % (sv, len(items)))
        for m in items:
            L.append("- **[%s](#%s)** — %s%s" % (m["id"], m["id"].lower(), m["title"], "" if m["status"] == "NEW" else " _(%s)_" % m["status"]))
        L.append("")
    L.append("---\n\n## Detailed Findings\n")
    for sv in SEV:
        items = [m for m in merged if m["severity"] == sv]
        if not items:
            continue
        L.append("### %s Findings\n" % sv)
        for m in items:
            scs = []
            for r in m["scenarios"]:
                k = "`%s` (%s)" % (r["id"], r["browser"])
                if k not in scs:
                    scs.append(k)
            L.append("#### %s: %s" % (m["id"], m["title"]))
            L.append("- **Severity:** %s" % sv)
            L.append("- **Area:** %s" % m["area"])
            L.append("- **Status:** %s" % m["status"])
            L.append("- **Found by:** %s" % " + ".join(sorted(m["sources"])))
            L.append("- **Screenshots:** %s" % (", ".join("`%s`" % p for p in m["paths"]) or "none (no image)"))
            L.append("- **What happened:** %s" % m["what"])
            L.append("- **Expected:** %s" % (m["expected"] or "see title"))
            L.append("- **Scenarios:** %s" % ", ".join(scs[:8]))
            ids = sorted({r["id"] for r in m["scenarios"]})
            bs = sorted({r["browser"] for r in m["scenarios"]})
            L.append("- **Repro:** `tools/neon_qa/run_all.sh --only %s --browsers %s` then open the scenario's `result.json` steps (scenario file: `tools/neon_qa/scenarios.json`)%s." % (ids[0], ",".join(bs), ("; Neon's repro: " + m.get("repro")) if m.get("repro") else ""))
            L.append("")
    L.append("---\n\n## Skipped Scenarios (not in this build yet; they run automatically once the content lands)\n")
    sk = collections.defaultdict(list)
    for r in skipped:
        sk[r["skip_reason"]].append("%s/%s" % (r["browser"], r["id"]))
    for why, lst in sorted(sk.items()):
        L.append("- %s: %d (%s%s)" % (why, len(lst), ", ".join(lst[:4]), " ..." if len(lst) > 4 else ""))
    if not sk:
        L.append("- none")
    L.append("\n---\n\n## Run Log (%d scenario runs)\n" % len(scen))
    L.append("| # | Scenario | Browser | Viewport | Status | Time | Checks failed |\n|---:|---|---|---|---|---:|---|")
    for i, r in enumerate(scen, 1):
        L.append("| %d | `%s` | %s | %s | %s | %ss | %s |" % (i, r["id"], r["browser"], r.get("viewport") or "-", r["status"], r.get("elapsed", "?"), ", ".join(x["name"] for x in r["assertions"] if not x["ok"])[:80] or "-"))
    out = docs / a.out_name
    out.write_text("\n".join(L) + "\n")
    print("wrote %s: %d findings (%s)" % (out, len(merged), ", ".join("%s %d" % (s, cnt[s]) for s in SEV)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
