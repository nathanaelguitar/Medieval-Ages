#!/usr/bin/env python3
"""Cut the Castle Age trailer and the App Store preview from the captured frame sequences (runs on the Spark).

  assemble_ca.py PLAN OUT.mp4 [--card-line "Free on iPhone, Android and Mac"] [--crop 1920x886] [--no-audio]

A plan (plans_ca.py) is: shots [(scene, src_in_s, dur_s, [sfx..])], the end card length, and the music cut. Video is the
captured game frames (frames_<scene>/NNNNN.jpg, 30 fps, 1920x1080), hard cuts on whole seconds (the music's beat is
1 s), then an end card on the last battle frame. Audio: the game's own music-bed file used by the earlier promos plus the
game's own sound-effect clips from audio/sfx_bank.js, mixed and normalised to about -14 LUFS.
"""
import json, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plans_ca as P

ROOT = os.path.expanduser("~/trailer_ca")
FR = os.path.join(ROOT, "v1")        # captured frames
SFX = os.path.join(ROOT, "sfx")
MUSIC = os.path.join(ROOT, "Siege_of_the_Iron_Gate.mp3")
W = os.path.join(ROOT, "work"); os.makedirs(W, exist_ok=True)
FPS = 30

def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode: print(" ".join(map(str, cmd))[:1500]); print(r.stderr[-2500:]); sys.exit(1)
    return r

def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

plan = getattr(P, sys.argv[1]); out = sys.argv[2]
line = arg("--card-line", "Free on iPhone, Android and Mac")
crop = arg("--crop", "")
tag = os.path.splitext(os.path.basename(out))[0]

PAL = "/usr/share/fonts/opentype/urw-base35/P052-Bold.otf"
PALI = "/usr/share/fonts/opentype/urw-base35/P052-Italic.otf"
GOLD, CREAM = (227, 194, 122), (232, 224, 204)

def card_png(path, bgframe):
    im = Image.open(bgframe).convert("RGB").resize((1920, 1080), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(5))
    dark = Image.new("RGB", im.size, (10, 8, 5)); im = Image.blend(im, dark, 0.62)
    d = ImageDraw.Draw(im, "RGBA")
    def centered(text, font, y, fill, track=0):
        ws = [d.textlength(c, font=font) for c in text]; tw = sum(ws) + track * (len(text) - 1)
        x = 960 - tw / 2
        for c, w in zip(text, ws):
            d.text((x + 3, y + 4), c, font=font, fill=(8, 6, 2, 200)); d.text((x, y), c, font=font, fill=fill + (255,)); x += w + track
    centered("MEDIEVAL AGES", ImageFont.truetype(PAL, 172), 330, GOLD, 10)
    d.line([(660, 560), (1260, 560)], fill=GOLD + (200,), width=3)
    centered("Kingdom RTS", ImageFont.truetype(PALI, 76), 590, CREAM, 3)
    centered(line, ImageFont.truetype(PAL, 46), 730, CREAM, 2)
    im.save(path)

# ---- video ----------------------------------------------------------------------------------------------------
segs = []
for i, (scene, t0, dur, _sfx) in enumerate(plan["shots"]):
    seg = os.path.join(W, f"{tag}_{i:02d}.mp4")
    start = int(round(t0 * FPS))
    vf = "format=yuv420p"
    if crop: vf = f"crop={crop.split('x')[0]}:{crop.split('x')[1]}:0:{(1080 - int(crop.split('x')[1])) // 2}," + vf
    run(["nice", "ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-start_number", str(start), "-i", f"{FR}/frames_{scene}/%05d.jpg",
         "-frames:v", str(int(round(dur * FPS))), "-vf", vf, "-c:v", "libx264", "-crf", "13", "-preset", "medium", "-r", str(FPS), seg])
    segs.append(seg)
# end card: the last battle frame, darkened, with a slow push-in
bg = os.path.join(FR, f"frames_{plan['card_bg'][0]}", f"{plan['card_bg'][1]:05d}.jpg")
cp = os.path.join(W, f"{tag}_card.png"); card_png(cp, bg)
card = os.path.join(W, f"{tag}_card.mp4"); cd = plan["card"]
cw, chh = (crop.split("x") if crop else ("1920", "1080"))
zp = f"zoompan=z='1+0.035*on/{int(cd * FPS)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(cd * FPS)}:s=1920x1080:fps={FPS}"
if crop: zp += f",crop={cw}:{chh}:0:{(1080 - int(chh)) // 2}"
fade = f"fade=t=in:st=0:d=0.5"
run(["nice", "ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", cp, "-vf", f"{zp},{fade},format=yuv420p", "-t", str(cd), "-c:v", "libx264", "-crf", "13", "-r", str(FPS), card])
segs.append(card)
lst = os.path.join(W, f"{tag}_list.txt"); open(lst, "w").write("".join(f"file '{s}'\n" for s in segs))
silent = os.path.join(W, f"{tag}_v.mp4")
run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
total = sum(s[2] for s in plan["shots"]) + cd

# ---- audio -----------------------------------------------------------------------------------------------------
if "--no-audio" in sys.argv:
    os.replace(silent, out); sys.exit(0)
body = total - cd
m = plan["music"]   # (body_start_in_file, card_start_in_file)
xf = 0.25
a_body = os.path.join(W, f"{tag}_mb.wav"); a_card = os.path.join(W, f"{tag}_mc.wav")
run(["ffmpeg", "-y", "-v", "error", "-ss", str(m[0]), "-t", str(body + xf), "-i", MUSIC, "-ac", "2", "-ar", "48000", a_body])
run(["ffmpeg", "-y", "-v", "error", "-ss", str(m[1]), "-t", str(cd), "-i", MUSIC, "-ac", "2", "-ar", "48000",
     "-af", f"afade=t=out:st={cd - 1.2}:d=1.2", a_card])
music = os.path.join(W, f"{tag}_music.wav")
run(["ffmpeg", "-y", "-v", "error", "-i", a_body, "-i", a_card, "-filter_complex", f"[0][1]acrossfade=d={xf}:c1=tri:c2=tri", music])
# the game's own effect clips on the shots' cues: (clip, time_in_shot_s, gain_db)
inputs = ["-i", music]; filt = []; labels = ["[0:a]"]; t = 0.0; n = 1
for scene, t0, dur, sfx in plan["shots"]:
    for clip, ts, db in sfx:
        inputs += ["-i", os.path.join(SFX, clip + ".wav")]
        ms = int(round((t + ts) * 1000))
        filt.append(f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={db}dB,adelay={ms}|{ms}[s{n}]"); labels.append(f"[s{n}]"); n += 1
    t += dur
mix = os.path.join(W, f"{tag}_mix.wav")
fc = ";".join(filt + [f"{''.join(labels)}amix=inputs={n}:normalize=0:duration=first,atrim=0:{total}"]) if filt else "[0:a]anull"
run(["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", fc, "-ar", "48000", "-ac", "2", mix])
# loudness: measure, then one linear gain to -14 LUFS with a true-peak ceiling
def lufs(p):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1))
I, pk = lufs(mix); g = -14 - I
norm = os.path.join(W, f"{tag}_norm.wav")
run(["ffmpeg", "-y", "-v", "error", "-i", mix, "-af", f"volume={g}dB,alimiter=limit=0.84:level=disabled", norm])
I2, pk2 = lufs(norm); print(f"audio {I:.1f} -> {I2:.1f} LUFS, peak {pk2:.1f} dBFS")
run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", norm, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
     "-af", f"afade=t=out:st={total - 0.8}:d=0.8", "-shortest", "-movflags", "+faststart", out])
print("wrote", out, total, "s")
