#!/usr/bin/env python3
"""Merge the tiles.json files of several partial bakes of one ship (bake_ship.py run per state in parallel) into one tiles dir.

    python3 art/pipeline/merge_tiles.py art/out/carrack_sail/_tiles art/out/carrack_moored/_tiles ... --out art/out/carrack/_tiles
"""
import argparse
import json
import os
import shutil


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    merged = None
    for d in a.dirs:
        m = json.load(open(os.path.join(d, "tiles.json")))
        for f in os.listdir(d):
            if f.endswith(".png"):
                shutil.copy2(os.path.join(d, f), os.path.join(a.out, f))
        if merged is None:
            merged = m
        else:
            merged["tiles"] += m["tiles"]
            merged["states"].update(m["states"])
    json.dump(merged, open(os.path.join(a.out, "tiles.json"), "w"), indent=1)
    print(len(merged["tiles"]), "tiles merged ->", a.out)


if __name__ == "__main__":
    main()
