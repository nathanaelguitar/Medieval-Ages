# Frame rendering

Renders the roam world headless with Playwright and Chromium: one PNG per frame
at 1280x720 plus `manifest.json` with a sha256 and byte count for every frame.
It is CPU only. It never uses a GPU and never uses Blender.

`tools/render/render_frames.py` is the renderer. Two wrappers drive it on another
machine: `tools/render/run_remote.sh` for an ssh target (the dev VM by default)
and `tools/render/colab.sh` for a Google Colab runtime.

## One command (dev VM)

From a checkout on the Spark:

    tools/render/run_remote.sh --frames 3 --out /tmp/render-proof

That is the whole command. It connects to `colab-vm`, finds `~/venv/bin/python`
(the system `python3` has no playwright), syncs `tools/render/` into `~/work`,
and renders there. Defaults: target `colab-vm`, checkout `~/work`, output
`~/render/job`.

Options are overridable by flag or environment. A flag wins over the variable it
shares:

| flag | environment | default | meaning |
| --- | --- | --- | --- |
| `--frames N` | | `12` | frames to render |
| `--out DIR` | | `~/render/job` | output directory on the target |
| `--target HOST` | `RENDER_TARGET` | `colab-vm` | ssh host |
| `--dir DIR` | `RENDER_DIR` | `~/work` | checkout root on the target |
| `--python PATH` | `RENDER_PYTHON`, then `PYTHON` | first of `~/venv/bin/python` and `python3` that can import playwright | python on the target |
| `--upload` | `RENDER_UPLOAD=1` | off | copy the frames with rclone |
| `--upload-dest DEST` | `RENDER_UPLOAD_DEST` | `gdrive:ma-renders/<date>/job` | rclone destination |

`--colab` remains as shorthand for `--target colab --dir /content/work`, but the
Colab path that stages a runtime is `tools/render/colab.sh`.

A missing python fails in one line and exits 4, naming the path that is missing
or the interpreter that cannot import playwright. A missing checkout also exits
4 and names the missing path.

The target's checkout is what renders. The wrapper syncs only `tools/render/`
into it, so the game, tests and baked world come from the target, not from the
caller.

## What a runtime needs

- python with playwright. On the dev VM that is `~/venv/bin/python`.
- the Chromium build that matches that playwright. On the dev VM it is under
  `~/.cache/ms-playwright`; on a fresh machine run
  `python -m playwright install chromium`.
- a checkout at `--dir` containing `ios/WebGame/index.html`,
  `tests/test_overworld.py` and `art/source/world_out/`.
- for `--upload`: `rclone` on the target with a `gdrive:` remote. The token
  lives outside the repo.

## Keeping the output

The upload is off by default. `--upload` (or `RENDER_UPLOAD=1`) runs this on the
target:

    rclone copy <out> gdrive:ma-renders/<date>/job

If rclone is not installed on the target, or the named remote is not configured,
it prints one `upload skipped:` line and exits 0. Frames are about 1.9 MB each at
1280x720, so clear local output once the upload is verified.

## Colab

A Colab runtime exists only while its session is open. Start one and sign in with
the colab CLI yourself, then:

    colab new -s spark
    tools/render/colab.sh --frames 120 --out ~/render/colab-job

The renderer is CPU only, so no GPU is requested by default; `--gpu L4` (or
another type) asks colab for one anyway. `--dry-run` prints the target, paths,
playwright version and GPU choice without connecting. The script stages the game
tree, the two test helpers, the baked world and the renderer into `/content/work`,
installs playwright and Chromium into `/content/work/venv` when missing, pushes
the frames this machine already has, renders, pulls back every frame whose
sha256 it lacks, and verifies the pulled frames against the manifest.

## Resume

Every finished frame is written with its sha256 into `manifest.json`. Rerunning
the same command reads the manifest, checks each file on disk against its hash,
and renders only what is missing or damaged. Killing the job loses at most one
frame. A changed seed, viewport or engine clears the earlier frames because they
no longer line up.

## Proof: 3 frames on the dev VM, 2026-11-27

Run after the full `run_ci` run on that VM finished, so no browser overlapped it.
Exact command, from `/home/nathanaelguitar/ma-trees/render` on the Spark:

    tools/render/run_remote.sh --frames 3 --out /tmp/render-proof

Output:

```
python: /home/nathanael/venv/bin/python
syncing tools/render to colab-vm:/home/nathanael/work/tools/render
rendering 3 frame(s) on colab-vm in /home/nathanael/work
frames 3, already done 0, to render 3
frame 00000   1910066 bytes  t=0.00
frame 00001   1910552 bytes  t=2.00
frame 00002   1911007 bytes  t=4.00
wrote 3 frames to /tmp/render-proof
frames are in colab-vm:/tmp/render-proof
```

Verification on the VM: each PNG has the PNG signature, a 1280x720 IHDR, an IEND
chunk, and a sha256 and byte count equal to its `manifest.json` entry:

```
--- tail of frame_00000.png
 00 00 00 00 49 45 4e 44 ae 42 60 82
frame_00000.png sig=yes 1280x720 iend=yes bytes=1910066 sha256=b5b88898bca1d2c194d668549029cc690ce4089c71929aa3227f7d924bc6b1f9 manifest_match=yes
frame_00001.png sig=yes 1280x720 iend=yes bytes=1910552 sha256=218e8decef5a32fa465eb65b5837c29fa067a3892020335613b0dc75aecbd1b0 manifest_match=yes
frame_00002.png sig=yes 1280x720 iend=yes bytes=1911007 sha256=f4e10127d5de7c183735cca4d910d8f567f5049bae76e392da0c2387ee1b91e7 manifest_match=yes
manifest viewport=[1280, 720] frames_requested=3 items=3 pageErrors=[]
verify=OK
```

Both commands exited 0. The frames were then deleted (`rm -r /tmp/render-proof`). The manifest recorded
viewport `[1280, 720]`, three items, and no page errors.

## What is proven

- The one-command dev VM path above: 3 frames in a fresh `/tmp/render-proof`,
  each a valid 1280x720 PNG whose sha256 matches the manifest.
- Earlier on 2026-11-27: 12 frames of the roam world, uploaded to
  `gdrive:ma-renders/2026-11-27/smoke`, downloaded again and all 12 verified by
  sha256 against the manifest. Resume was proven by rerunning the same command
  and watching it report 12 of 12 already done.
- The optional upload skip path: a run with `--upload --upload-dest
  nosuchremote:tmp/x` printed `upload skipped: rclone remote 'nosuchremote' is
  not configured on colab-vm` and exited 0.

## What is not proven

- The Colab leg end to end. No runtime was reachable, and this machine's colab
  sign-in is not part of the repo. `tools/render/colab.sh` was dry-run, its
  verification block was tested on local fixtures, and its manifest handoff was
  tested against this proof's real manifest (the same job is accepted, a
  different seed is refused). Nothing was staged or rendered on a Colab runtime.
- A real `--upload` run against `gdrive:`. Only the skip path ran; the earlier
  12-frame upload was a manual rclone copy.
- `run_remote.sh` from the Mac. The proof ran from the Spark. The flags and
  environment variables are host-agnostic, but the Mac's ssh aliases were not
  exercised.
