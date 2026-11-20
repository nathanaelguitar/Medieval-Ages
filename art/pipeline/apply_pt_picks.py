#!/usr/bin/env python3
"""Apply the owner's Portuguese soldier picks (picker collection criespick_pt) to a make_voices.py output dir (out_pt).

Attack set: one clip per cry, in cry order 1..9, from the picked source (custom Gemini take = RAW: finish_clip +
trim_fade_norm + resample to 22.05 kHz; local Chatterbox take = the file in game_local_attack/).  Select set: dropped
lines move to game/dropped/ and the rest is renumbered.  The previous attack/select files + manifest are backed up in
game_before_picks/.  Afterwards run fix_voice_tails.py and check_voice_clips.py on the soldier_pt voice.

    venv/bin/python apply_pt_picks.py --out out_pt --picks voice_cry_picks.json
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))
import make_voices as mv  # noqa: E402
import gemini_battlecries as gb  # noqa: E402

V = "soldier_pt"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--picks", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    game = out / "game"
    picks = json.loads(Path(a.picks).read_text())
    bk = out / "game_before_picks"
    if not bk.exists():
        bk.mkdir()
        for p in game.glob(f"{V}_*.wav"):
            shutil.copy2(p, bk / p.name)
        shutil.copy2(game / "voice_manifest.json", bk / "voice_manifest.json")
    dropped = game / "dropped"
    dropped.mkdir(exist_ok=True)
    tmp = out / "picks_tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    # attack: build into tmp first (the old numbering overlaps the new one)
    files = []
    for n, c in enumerate(picks["attack"], 1):
        src = Path(c["clip"].replace("art/out/voice_pt/", str(out) + "/"))
        w, sr = sf.read(src, dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        name = f"{V}_attack_{n}.wav"
        if c["kind"] == "custom":
            w, note, _ = gb.finish_clip(w, sr)
            w, _ = mv.trim_fade_norm(w, sr)
            w = mv.resample(w, sr, mv.SR_GAME)
            sr = mv.SR_GAME
            print(name, "finished from raw", src.name, note)
        else:
            print(name, "local", src.name)
        sf.write(tmp / name, w, sr, subtype="PCM_16")
        files.append(name)
    for p in game.glob(f"{V}_attack_*.wav"):
        shutil.move(str(p), dropped / ("old_" + p.name)) if not (dropped / ("old_" + p.name)).exists() else p.unlink()
    for p in tmp.glob("*.wav"):
        shutil.move(str(p), game / p.name)
    # select: keep list in order, renumber
    sel = []
    olds = {int(k.rsplit("_", 1)[1]): k for k in (f"{V}_select_{i}" for i in range(1, 9)) if (bk / (k + ".wav")).exists()}
    stage = []
    for i, keep in sorted(picks["select"].items(), key=lambda x: int(x[0])):
        stage.append((int(i), keep))
    newn = 0
    tmp2 = out / "picks_tmp2"
    shutil.rmtree(tmp2, ignore_errors=True)
    tmp2.mkdir()
    for i, keep in stage:
        f = bk / f"{V}_select_{i}.wav"
        if keep:
            newn += 1
            shutil.copy2(f, tmp2 / f"{V}_select_{newn}.wav")
            sel.append(f"{V}_select_{newn}.wav")
        else:
            shutil.copy2(f, dropped / f.name)
    for p in game.glob(f"{V}_select_*.wav"):
        p.unlink()
    for p in tmp2.glob("*.wav"):
        shutil.move(str(p), game / p.name)
    shutil.rmtree(tmp)
    shutil.rmtree(tmp2)
    mp = game / "voice_manifest.json"
    man = json.loads(mp.read_text())
    man["voices"][V]["attack"]["files"] = files
    man["voices"][V]["select"]["files"] = sel
    mp.write_text(json.dumps(man, indent=1, ensure_ascii=False))
    (game / "voice_cry_picks.json").write_text(json.dumps(picks, indent=1, ensure_ascii=False))
    print("attack", files)
    print("select", sel)


if __name__ == "__main__":
    main()
