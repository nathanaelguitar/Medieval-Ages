#!/usr/bin/env python3
"""App Preview for the App Store: 1920x886 landscape, 30 fps, H.264 High@4.0 CBR 11 Mbps, stereo AAC 256 kbps.

Apple's rules this follows (fetched 2026-10-14):
  * App preview specifications (ASC Help): 15-30 s; up to 30 fps; H.264 10-12 Mbps progressive,
    up to High Profile Level 4.0; stereo 256 kbps AAC at 44.1/48 kHz; 1920x886 landscape for every
    current iPhone size; .mov/.m4v/.mp4.
    https://developer.apple.com/help/app-store-connect/reference/app-information/app-preview-specifications
  * Guideline 2.3.4: "previews may only use video screen captures of the app itself ... You can add
    narration and video or textual overlays". Every shot below is the real game (capture.py, phone
    layout); no FastH3/Veo cinematic, no intro film, no device or hands. The white touch dot in the
    HUD shots is an input indicator overlay (2.3.3 names "an animated touch point").
  * App previews page: autoplay is muted, so short captions carry the message; dissolves only;
    keep it all-ages, so combat shots stop before hit effects build up.
    https://developer.apple.com/app-store/app-previews/
Music: the game's own battle march (ios/WebGame/audio/music_march.js, decoded), no SFX.

Usage: make_preview.py CLIPS_DIR MUSIC_M4A [OUT_DIR]
  CLIPS_DIR holds <scene>_pv.mp4 from `run.sh pv <scenes> -- --vw 960 --vh 443 --dpr 2 --tag pv`.
"""
import os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
CLIPS, MUSIC = sys.argv[1], sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "art/out/appstore/preview")
os.makedirs(OUT, exist_ok=True)
W, H, FPS, XF = 1920, 886, 30, 0.3            # XF: dissolve length between shots
MUSIC_AT = 21.5                                # the march's accent at 22 s lands half a second in
PAL = "/System/Library/Fonts/Palatino.ttc"; BOLD = 2
GOLD, SHADOW = (227, 194, 122), (62, 46, 14)

# (clip, in, out, caption, caption y) -- caption None where the game's own toasts already explain
EDL = [
    ("charge",      0.0, 2.8, "COMMAND A MEDIEVAL ARMY", 34),
    ("phone_army",  0.6, 4.6, "STEER IT WITH YOUR THUMB", 112),   # below the resource bar
    ("phone_build", 0.7, 7.0, None, 0),                           # "Drag across the map to select", "Placing House", "House complete"
    ("village",     1.0, 5.0, "BUILD A LIVING VILLAGE", 34),
    ("gate",        0.0, 3.4, "HOLD THE GATE", 34),
    ("banners",     1.0, 4.0, "MARCH UNDER YOUR BANNER", 34),
    ("victory",     3.6, 9.0, "TAKE THEIR TOWN CENTER", 34),        # ends on the game's Victory card
]

def tracked_w(d, text, f, tr): return sum(d.textlength(c, font=f) for c in text) + tr * (len(text) - 1)

def caption(text, y, path):
    f = ImageFont.truetype(PAL, 58, index=BOLD); tr = 5
    fg = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(fg)
    w = tracked_w(d, text, f, tr); x = (W - w) / 2
    for c in text: d.text((x, y), c, font=f, fill=GOLD + (255,)); x += d.textlength(c, font=f) + tr
    a = fg.split()[3]; bb = a.getbbox()
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pool = Image.new("L", (W, H), 0)
    ImageDraw.Draw(pool).rounded_rectangle([bb[0] - 70, bb[1] - 26, bb[2] + 70, bb[3] + 26], 40, fill=150)
    p = Image.new("RGBA", (W, H), (8, 6, 3, 0)); p.putalpha(pool.filter(ImageFilter.GaussianBlur(22))); out.alpha_composite(p)
    hd = Image.new("RGBA", (W, H), SHADOW + (0,)); hd.putalpha(a); out.alpha_composite(hd, (0, 3))
    out.alpha_composite(fg); out.save(path)

def main():
    args, fc, labels = [], [], []
    durs = [o - i for _, i, o, _, _ in EDL]
    for k, (clip, t0, t1, cap, cy) in enumerate(EDL):
        d = t1 - t0
        args += ["-ss", f"{t0}", "-t", f"{d}", "-i", os.path.join(CLIPS, f"{clip}_pv.mp4")]
        v = f"[{k}:v]setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H},format=yuv420p[v{k}]"
        fc.append(v)
    n = len(EDL); ci = n
    for k, (clip, t0, t1, cap, cy) in enumerate(EDL):
        if not cap: labels.append(f"v{k}"); continue
        cp = os.path.join(OUT, f"cap_{k:02d}.png"); caption(cap, cy, cp)
        d = t1 - t0; fin = 0.15 if k else 0.0; fout = d - (XF + 0.45)
        args += ["-loop", "1", "-t", f"{d}", "-framerate", f"{FPS}", "-i", cp]
        fc.append(f"[{ci}:v]format=rgba,fade=in:st={fin}:d=0.3:alpha=1,fade=out:st={fout:.2f}:d=0.35:alpha=1[c{k}]")
        fc.append(f"[v{k}][c{k}]overlay=0:0:format=auto,format=yuv420p[o{k}]")
        labels.append(f"o{k}"); ci += 1
    cur, acc = labels[0], durs[0]
    for k in range(1, n):
        off = acc - XF
        fc.append(f"[{cur}][{labels[k]}]xfade=transition=fade:duration={XF}:offset={off:.3f}[x{k}]")
        cur = f"x{k}"; acc = off + durs[k]
    total = acc
    fc.append(f"[{cur}]fade=in:st=0:d=0.2,fade=out:st={total - 0.6:.3f}:d=0.6,format=yuv420p[vout]")
    args += ["-ss", f"{MUSIC_AT}", "-t", f"{total}", "-i", MUSIC]
    fc.append(f"[{ci}:a]aformat=sample_rates=48000:channel_layouts=stereo,afade=in:st=0:d=0.15,"
              f"afade=out:st={total - 1.8:.3f}:d=1.8,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[aout]")
    out = os.path.join(OUT, "medieval_ages_preview_1920x886.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", *args, "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
           "-c:v", "libx264", "-profile:v", "high", "-level:v", "4.0", "-preset", "slow",
           "-b:v", "11M", "-minrate", "11M", "-maxrate", "11M", "-bufsize", "11M", "-pix_fmt", "yuv420p", "-r", f"{FPS}",
           "-x264-params", "keyint=30:min-keyint=30:scenecut=0:nal-hrd=cbr",
           "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", "-t", f"{total:.3f}", "-movflags", "+faststart", out]
    open(os.path.join(OUT, "ffmpeg_cmd.txt"), "w").write(" ".join(f"'{c}'" if (" " in c or ";" in c) else c for c in cmd))
    subprocess.run(cmd, check=True)
    print(f"wrote {out}  ({total:.2f} s)")
    # poster frame: the two banners closing (ASC defaults to 5 s, which lands on a HUD shot)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "2.0", "-i", out, "-frames:v", "1",
                    os.path.join(OUT, "poster_frame_at_2.0s.png")], check=True)

if __name__ == "__main__":
    main()
