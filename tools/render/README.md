# Cloud rendering

Frames of the roam world, rendered headless and kept resumably.

## On the dev VM

    ssh colab-vm
    cd ~/work && ~/venv/bin/python tools/render/render_frames.py --frames 12 --out ~/render/job

Or from the Spark:

    tools/render/run_remote.sh --frames 12 --out ~/render/job

## On a Colab GPU runtime

A Colab runtime exists only while its notebook is open, so start one first, then:

    tools/render/run_remote.sh --colab --frames 12 --out /content/render/job

It fails with a clear message when no runtime answers.

## Resume

Every finished frame is written with its sha256 into `manifest.json`. Rerunning the
same command reads the manifest, checks each file on disk against its hash, and renders
only what is missing or damaged. Killing the job loses at most one frame. A changed
seed, viewport or engine clears the earlier frames because they no longer line up.

## Keeping the output

    rclone copy ~/render/job gdrive:ma-renders/$(date +%F)/job

Frames are about 1.9 MB each at 1280x720, so clear the runtime's local copy once the
upload is verified. The Drive token on the VM started hitting a 403 per-minute quota
on 2026-11-27; a retry a minute later worked, so retry before assuming the token died.

## What is proven

The VM path is proven end to end on 2026-11-27: 12 frames of the roam world, uploaded
to `gdrive:ma-renders/2026-11-27/smoke`, downloaded again and all 12 verified by
sha256 against the manifest. Resume was proven by rerunning the same command and
watching it report 12 of 12 already done.

## What is not proven

The Colab leg. No GPU runtime has been reachable since 2026-11-26 because the browser
session that opens Colab is signed out, so the GPU command has never run end to end.
Its job is written to work the moment one exists.
