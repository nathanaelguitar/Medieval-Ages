# Cycles bakes on the Colab L4

Status: 2026-11-28. `bake_sprites.py` runs end to end on a Colab L4 under OptiX and writes frames to a
Google Drive mount as they finish. This is the render recipe, not a queue run. Validated at branch
`feature/far-tap-and-point-blank` tip `d7ef83d9`; the flags below are unchanged at `28ede8da`.

## What a bake needs

| job | Blender entry point | Input at render time | Python | Output |
|---|---|---|---|---|
| Unit sprites (`run_*_v1.sh`, `art/source/monk/run_monk_v1.sh`) | `bake_sprites.py` (+ `cycles_device.py`, `sprites_post.py`) | the rig `.blend` only, e.g. `art/models/monk_v1/monk_rig.blend` (27.4 MiB, textures packed) | Blender's own Python: `bpy`, `numpy`, `mathutils`; post runs in system `python3`: Pillow + numpy | `art/out/<unit>/_tiles`, `sprites`, `sprites@2x`, `previews`, `manifest_snippet.json` |
| Ships (`run_ship_bake.sh`, `run_ship_nocloth.sh`) | `bake_ship.py` + `ship_lib.py` + `ship_sail_js.py` (+ `post_ship.py`) | `art/source/<ship>/<ship>_model.py` (procedural) | same | `art/out/<ship>/...` |
| World bundle (`run_world_bake.sh`) | `world_bake.py` + `world_preview.py` (no Cycles) | `art/source/world/` (Natural Earth, GeoNames) | system `python3`: pyshp, shapely, rasterio, scipy, Pillow, numpy | `art/source/world_out/` |

`bake_ship_gn.py` is not in the branch tree at `d7ef83d9`; it exists only in older worktrees.

**The transport fact.** A unit bake reads only the rig `.blend`; `art/source/<unit>` is consumed by the
TRELLIS/rig stage, not by `bake_sprites.py`. `art/source/` is 792 MB; the monk rig is 27.4 MiB. Do not
copy `art/source` to the runtime for a bake.

Rig-stage source subtrees, for reference: `art/source/monk` (15 MB), `art/source/knight` (25 MB),
`art/source/man_at_arms_v5` (14 MB), `art/source/caravel` (64 KB), `art/source/ships_real` (16 MB),
`art/source/world_out` (1.2 MB). Unit rigs also read the base clips in `art/source/zeroad_clips/` and
derived clips under `art/out/man_at_arms_v4/motion/`; neither is needed at bake time.

Output lands in `art/out/<unit>/` (gitignored). `install_unit_sprites.py art/out/<unit>/sprites@2x <unit>`
copies the PNGs to `ios/WebGame/sprites/` and writes `manifest_<unit>.js`; team masks go to
`ios/WebGame/sprites/masks/` via `make_team_masks.py`, then `quantize_sprites.py`.

## Blender

Use the stock Blender 4.5.9 LTS linux-x64 tarball. The Dockerfile's Ubuntu `blender` package is CPU-only.
The Spark helper installs it at `/content/opt` and symlinks `/usr/local/bin/blender`:

    curl -LO https://download.blender.org/release/Blender4.5/blender-4.5.9-linux-x64.tar.xz
    tar -xf blender-4.5.9-linux-x64.tar.xz -C /content/opt
    ln -sf /content/opt/blender-4.5.9-linux-x64/blender /usr/local/bin/blender
    blender -b --version | head -1     # Blender 4.5.9 LTS

The runtime disk is ephemeral: install again after every new session.

## Session

The commands below run on the Spark, where `ma-gpu` is the ssh alias for the Colab runtime.

    ~/bin/colab-gpu sessions                 # check the meter first
    ~/bin/colab-gpu new -s ma-gpu --gpu L4   # a 503 on assign is L4 capacity; retry
    ssh ma-gpu 'nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader'
    # NVIDIA L4, 23034 MiB, 580.82.07

`ssh ma-gpu` starts a billed CPU session if none exists. Stop with `colab-gpu stop -s ma-gpu` (there is
no `colab kill`).

## Drive output and resume

Copy the Spark's rclone config to the runtime, then install rclone and mount `gdrive:`:

    ssh ma-gpu 'mkdir -p /content/bake /root/.config/rclone'
    rsync -a -e ssh ~/.config/rclone/rclone.conf ma-gpu:/content/bake/rclone.conf
    ssh ma-gpu 'install -m600 /content/bake/rclone.conf /root/.config/rclone/rclone.conf'

    ssh ma-gpu 'apt-get -qq update; apt-get -qq install -y fuse3 unzip; \
      curl -fsSL https://downloads.rclone.org/rclone-current-linux-amd64.zip -o /tmp/rclone.zip; \
      unzip -oq /tmp/rclone.zip -d /tmp; \
      install -m755 /tmp/rclone-*-linux-amd64/rclone /usr/local/bin/rclone; \
      mkdir -p /content/drive; \
      rclone mount gdrive: /content/drive --vfs-cache-mode writes --vfs-write-back 1s \
        --dir-cache-time 5s --daemon'

A 4 MiB write through the mount took 1.24 s (~3.4 MB/s) and was visible from the Spark immediately.
Blender closes each PNG when it writes it; rclone uploads on close with at most the 1 s write-back
delay. That is the checkpoint: a listed Drive file survives, but a hard runtime kill can drop the last
second of writes. The test found seven PNGs (three complete tiles plus one half tile) in the Drive
listing after the kill, so the completed tiles were already off the runtime.

Copy only the job inputs (create the remote directories first):

    ssh ma-gpu 'mkdir -p /content/bake/pipeline'
    rsync -a -e ssh art/pipeline/{bake_sprites.py,cycles_device.py,sprites_post.py} \
      ma-gpu:/content/bake/pipeline/
    rsync -a -e ssh art/models/monk_v1/monk_rig.blend ma-gpu:/content/bake/

Run the smallest real slice (one team, two clips, 12 frames, one direction):

    cd /content/bake
    PYTHONPATH=$PWD/pipeline CYCLES_DEVICE=GPU blender -b monk_rig.blend \
      --python pipeline/bake_sprites.py -- \
      --name monk --teams blue --clip idle=12:80 --clip walk=12:80 \
      --size 72 --supersample 2 --px-per-unit 14.34 --dirs 1 \
      --sun-elev 52 --sun-energy 5.0 --sun-color 1.0,0.9,0.78 --sun-angle 9 \
      --world-strength 0.55 --world-color 0.6,0.72,0.95 \
      --shadow-pass --shadow-samples 32 --shadow-opacity 0.4 --contrast 0.35 \
      --out /content/drive/ma-renders/2026-11-28-bake-colab/monk_pilot

Drop `--dirs 1` for the real 8-direction set. Do not use `pipeline.sh render`: it passes
`--factory-startup`, which discards the rig.

### Device proof

Blender's own log must say:

       Cycles on OPTIX: ['NVIDIA L4'] (CYCLES_DEVICE=GPU)

That line comes from `cycles_device.configure()` after it sets `scene.cycles.device = "GPU"` and marks
only the OptiX device. `nvidia-smi --query-compute-apps` during a local run showed `blender` at
186-740 MiB. If the log says "Falling back to CPU" or "no usable OptiX/CUDA device", stop.

This tarball has no OpenImageDenoise, so `bake_sprites.py` prints
"no OpenImageDenoise in this build; denoising off, 160 samples". That is the tested path; do not add
`CYCLES_DENOISE=optix` (the OptiX denoiser fails to create on this runtime and has been slower when it works).

### Resume

The resume unit is the tile PNG. `bake_sprites.py` skips any `_tiles/<name>.png` that exists; `tiles.json`
is written at the end of a run and rebuilt by the resumed run from the full frame list. Re-run the same
command. In the test, a kill after 3 complete tiles was resumed with "21 tiles rendered" (24 total).

A kill can land between a tile's beauty and shadow pass, leaving `<name>.png` without
`<name>_shadow.png`. The existence check then skips the broken tile. Delete the orphan before resuming:

    cd OUT/_tiles
    for f in *.png; do
      case $f in *_shadow.png) continue ;; esac
      [ -e "${f%.png}_shadow.png" ] || rm -f "$f"
    done

`--no-resume` re-renders everything.

## Measured cost

| path | tiles | wall | s/tile |
|---|---|---|---|
| local `/content/bake/out_local` | 24 | 29 s | 1.21 |
| Drive mount | 21 (resume) | 192 s | 9.1 |

The first tile on a fresh runtime took 50 s (OptiX kernel compilation is the likely cause); later
passes are ~0.6 s. The Drive mount adds ~8 s/tile of write latency (per-pass `Saving:` up to 2.85 s,
and one tile took 45.6 s), so a 384-frame set extrapolates to ~7.7 min local vs ~58 min through the
mount. That is a throughput note, not a tested alternative: the mount is the resumable path this run
validated. If the queue cannot pay the mount overhead, measure a local-render plus frequent-copy path
before using it; it was not tested here.

This run: 24 beauty tiles + 24 shadow tiles in `gdrive:ma-renders/2026-11-28-bake-colab/monk_pilot`
(`_tiles` 49 files / 941,395 B, `sprites` 25 / 102,334 B, `sprites@2x` 25 / 268,323 B, `previews` 2 /
108,297 B). Compute: 731.40 -> 730.63 CU, **0.77 CU** for ~21 min, then 0.00/hr and 0 assignments.

## Stop

    ~/bin/colab-gpu stop -s ma-gpu
    ~/bin/colab-gpu usage        # 0.00/hr, Active assignments: 0

Only one `colab ssh` connection is allowed at a time; a second returns HTTP 429 "Already-active SSH
session". Run long jobs under `nohup` inside one connection, or multiplex with `ControlMaster`.

rclone logs a notice that its shared Google Drive client_id is being retired during 2026; if Drive
uploads start failing, create a client_id and update `rclone.conf`.
