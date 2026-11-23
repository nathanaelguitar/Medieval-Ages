#!/usr/bin/env python3
"""Regression suite: every recorded replay in tests/mp/replays/*.json is re-played in WebKit and Chromium (mp-core math); any per-tick subsystem hash mismatch fails
and names the first differing tick/subsystem. Re-record (tests/mp/mp_replay.py record ...) only for a documented reason, e.g. the sim changed on purpose.
    python3 tests/test_mp_replay.py"""
import subprocess, sys
from pathlib import Path
root = Path(__file__).resolve().parent
fails = 0
for f in sorted((root / "mp" / "replays").glob("*.json")):
    r = subprocess.run([sys.executable, str(root / "mp" / "mp_replay.py"), "verify", str(f), "--browser", "webkit,chromium"])
    fails += r.returncode != 0
print("FAILED" if fails else "ALL PASSED"); sys.exit(1 if fails else 0)
