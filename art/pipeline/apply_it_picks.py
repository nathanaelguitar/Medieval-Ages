#!/usr/bin/env python3
"""Apply the owner's Italian soldier picks (picker collection criespick_it) to the voice_it game dir.  Rerunnable.

Attack set: one clip per cry, cry order 1..12.  Every picked clip is already a finished game-format file (custom Gemini takes were
finished + trimmed + resampled when the bank was built and live in game/; local Chatterbox takes live in game_local_attack/), so they
are copied as they are.  Custom picks are read from game_before_picks/ (the backup of the original game/ attack files), so a second run
gives the same result.  Select (soldier + villagers) and every villager set stay untouched (owner: keep all the rest).
The previous attack files + manifest are backed up once in game_before_picks/, the replaced attack files go to game/dropped/old_*.
Afterwards: check_voice_clips.py on the soldier_it voice, then pack_audio.py voice_it.

    python3 apply_it_picks.py --out art/out/voice_it --picks art/pipeline/it_cry_picks.json
"""
import argparse
import json
import shutil
from pathlib import Path

V = "soldier_it"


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
        for p in game.glob(f"{V}_attack_*.wav"):
            shutil.copy2(p, bk / p.name)
        shutil.copy2(game / "voice_manifest.json", bk / "voice_manifest.json")
    dropped = game / "dropped"
    dropped.mkdir(exist_ok=True)
    tmp = out / "picks_tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    files = []
    for n, c in enumerate(picks["attack"], 1):
        assert c["n"] == n, c
        name = Path(c["clip"]).name
        src = (bk if c["kind"] == "custom" else out / "game_local_attack") / name
        dst = f"{V}_attack_{n}.wav"
        shutil.copy2(src, tmp / dst)
        files.append(dst)
        print(dst, c["cry"], c["choice"], "<-", src.relative_to(out))
    for p in game.glob(f"{V}_attack_*.wav"):
        d = dropped / ("old_" + p.name)
        if d.exists():
            p.unlink()
        else:
            shutil.move(str(p), d)
    for p in tmp.glob("*.wav"):
        shutil.move(str(p), game / p.name)
    shutil.rmtree(tmp)
    mp = game / "voice_manifest.json"
    man = json.loads(mp.read_text())
    old = json.loads((bk / "voice_manifest.json").read_text())["lines"]       # line metadata follows the new numbering
    for k in [k for k in man["lines"] if k.startswith(f"{V}_attack_")]:
        del man["lines"][k]
    for n, c in enumerate(picks["attack"], 1):
        man["lines"][f"{V}_attack_{n}.wav"] = dict(old[Path(c["clip"]).name], picked=c["choice"])
    man["voices"][V]["attack"]["files"] = files
    mp.write_text(json.dumps(man, indent=1, ensure_ascii=False))
    (game / "voice_cry_picks.json").write_text(json.dumps(picks, indent=1, ensure_ascii=False))
    print("attack", files)


if __name__ == "__main__":
    main()
