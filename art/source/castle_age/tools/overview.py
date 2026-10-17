"""Castle Age concept review board -> art/out/castle_age/overview.png (phone-readable portrait)."""
import os
from PIL import Image, ImageDraw, ImageFont
R = os.path.expanduser('~/Documents/Python/Medieval-Ages')
S = R + '/art/source/castle_age/'
F = '/System/Library/Fonts/Supplemental/'
fT = ImageFont.truetype(F + 'Georgia Bold.ttf', 64); fH = ImageFont.truetype(F + 'Georgia Bold.ttf', 38)
fS = ImageFont.truetype(F + 'Georgia.ttf', 28)
W, PAD, COL = 1500, 20, 720
BG, GOLD, TXT, DIM = (22, 22, 28), (232, 196, 110), (235, 230, 218), (165, 160, 150)
def fit(im, w, h=None):
    h = h or round(im.height * w / im.width); return im.convert('RGBA').resize((w, h), Image.LANCZOS)
mock = fit(Image.open(S + 'castle_mockup_blue.jpg'), W - 2 * PAD)
cells = [('Mounted Knight', 'Castle · heavy cavalry · beats archers', 'knight_turntable.png'),
         ('Pikeman', 'Barracks · schiltron · beats knights', 'pikeman_turntable.png'),
         ('Longbowman', 'England only · archer upgrade, +2 range (team blue here)', 'longbowman_turntable.png')]
H = 170 + mock.height + 110 + 3 * 0 + 2 * (COL + 120) + 60
img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
d.text((PAD, 28), 'Castle Age (III)', font=fT, fill=GOLD)
d.text((PAD, 110), 'Feudal Age (II) to Castle Age (III) · concept review, not in the game yet', font=fS, fill=DIM)
y = 170; img.paste(mock, (PAD, y), mock); y += mock.height + 12
d.text((PAD, y), 'Castle (5×5 tiles) beside the Town Center (3×3), in-game render', font=fH, fill=TXT); y += 50
d.text((PAD, y), 'Blue flags = team colour; England/red gets them re-tinted (bottom right).', font=fS, fill=DIM); y += 60
slots = [(PAD, y), (W - PAD - COL, y), (PAD, y + COL + 120), (W - PAD - COL, y + COL + 120)]
for (x0, y0), (t, sub, f) in zip(slots, cells):
    im = fit(Image.open(S + f), COL, COL); img.paste(im, (x0, y0), im)
    d.text((x0, y0 + COL + 10), t, font=fH, fill=TXT); d.text((x0, y0 + COL + 58), sub, font=fS, fill=DIM)
# castle sprite, blue over red, on grass
x0, y0 = slots[3]
g = Image.new('RGBA', (COL, COL), (74, 112, 48, 255))
b = fit(Image.open(S + 'med_castle.png'), COL - 40); r = fit(Image.open(S + 'med_castle_red.png'), COL - 40)
b = fit(b, COL // 2 + 60); r = fit(r, COL // 2 + 60)
g.alpha_composite(b, (0, COL // 2 - b.height // 2 - 60)); g.alpha_composite(r, (COL - r.width, COL // 2 - r.height // 2 + 90))
img.paste(g, (x0, y0), g)
d.text((x0, y0 + COL + 10), 'Castle sprite · team colour', font=fH, fill=TXT)
d.text((x0, y0 + COL + 58), 'Blue (Scotland) / red (England) via flag mask', font=fS, fill=DIM)
out = R + '/art/out/castle_age/overview.png'; img.save(out); img.save(out[:-4] + '.jpg', quality=90); print(out, img.size)
