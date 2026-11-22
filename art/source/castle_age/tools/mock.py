# Castle mockup capture (scratch tool). Run from a scratch dir holding a COPY of ios/WebGame/ (as ./WebGame, with
# med_castle.png + med_castle_red.png added to its sprites/) and med_castle.json; adjust CH (Mac Chromium headless shell).
# usage: SIZE=5 python mock.py <outdir>   -- injects the castle at capture time; index.html is never edited.
import os, sys, json
sys.path.insert(0, os.path.expanduser('~/Documents/Python/Medieval-Ages/art/source/promo'))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from scenes import COMMON_JS, CLEAR
from capture_init import INIT
HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, 'WebGame')
CH = os.path.expanduser('~/Library/Caches/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-mac-arm64/chrome-headless-shell')
m = json.load(open(os.path.join(HERE, 'med_castle.json')))
HIDE_HUD = "#hud,#resbar,#panel,#sword,#joyZone,#mmWrap,#toasts,#selBtn,#ppause,#tut,#wallBar,.ui{display:none!important}"
SIZE=int(os.environ.get("SIZE","5"))
INJ = f"""
for (const [k,f] of [['med_castle','med_castle.png'],['med_castle_red','med_castle_red.png']]) {{
  SPRM[k] = [f, {m['fp_w']}, {m['fp_cx']}, {m['fp_cy']}, {m['w']}, {m['h']}];
  const im = new Image(); im.src = 'sprites/' + f; SPR[k] = im; }}
DEFS.castle = {{name:'Castle', hp:4800, size:{SIZE}, hh:80, t:60, garrison:15, cost:{{s:650,w:200}}, range:8, atk:11, cdr:1.2}};
DEFS.castle_r = Object.assign({{}}, DEFS.castle);
BLD.castle = BLD.tower; BLD.castle_r = BLD.tower;
BLDSPR.castle = 'med_castle'; BLDSPR.castle_r = 'med_castle_red';
"""
SETUPS = {
 'blue': CLEAR + r"""
  window.__tc = __place(0,'tc',22,26,true);
  window.__castle = __place(0,'castle',27,21,true);
  [[18,24],[19,29],[26,29]].map(p => __place(0,'house',p[0],p[1],true));
  __place(0,'barracks',16,20,true);
  __army(0,'swords',6,27.5,27.2,6,0.7); __army(0,'archer',4,29.5,28.4,4,0.7);
  for (let i=0;i<4;i++) mkUnit(0,'vill',23+i*0.7,30.5);
  __look(26,24.5,1.05);
 """,
 'red': CLEAR + r"""
  window.__tc = __place(1,'tc',22,26,true);
  window.__castle = __place(1,'castle_r',27,21,true);
  [[18,24],[19,29],[26,29]].map(p => __place(1,'house',p[0],p[1],true));
  __army(1,'swords',6,27.5,27.2,6,0.7); __army(1,'archer',4,29.5,28.4,4,0.7);
  __look(26,24.5,1.05);
 """,
}
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CH, args=['--allow-file-access-from-files'])
    for name, setup in SETUPS.items():
      for vw, vh, tag in [(540, 960, 'portrait'), (960, 540, 'landscape')]:
        ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=True)
        ctx.add_init_script(INIT)
        pg = ctx.new_page()
        pg.on('pageerror', lambda e: print('pageerror:', str(e)[:300]))
        pg.goto('file://' + os.path.join(GAME, 'index.html'))
        pg.wait_for_timeout(1500)
        pg.evaluate("document.getElementById('introOv') && (document.getElementById('introOv').style.display='none')")
        pg.click('#startBtn', force=True)
        pg.evaluate('window.__step(2, 33.33)')
        pg.add_style_tag(content=HIDE_HUD)
        pg.evaluate(COMMON_JS); pg.evaluate(INJ); pg.evaluate(setup)
        print(name, tag, 'castle?', pg.evaluate('!!window.__castle'), pg.evaluate("window.__castle&&[__castle.tx,__castle.ty]"))
        pg.evaluate('__preloadAll()')
        for _ in range(60):
            if pg.evaluate('__pending()') == 0: break
            pg.wait_for_timeout(500)
        for _ in range(12): pg.evaluate('window.__step(5, 33.33)')
        pg.evaluate("selection=[]")
        pg.wait_for_timeout(300); pg.evaluate('window.__step(1, 33.33)')
        pg.screenshot(path=os.path.join(out, f'mock_{name}_{tag}_s{SIZE}.png'))
        ctx.close()
    b.close()
