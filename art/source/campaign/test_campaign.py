#!/usr/bin/env python3
"""Playwright WebKit checks for the campaign, run on the Spark against a file:/// URL (the app loads the
page from file://, so canvas tainting and fetch() limits match the device).

    rsync -a --delete ios/WebGame/ spark:~/ma_camp/WebGame/
    scp art/source/campaign/test_campaign.py spark:~/ma_camp/
    ssh spark 'cd ~/ma_camp && python3 test_campaign.py [smoke|full|sim]'

smoke: boot one mission, print state and errors, screenshot.
full:  title -> Campaign -> side -> mission list; each of the 6 side/mission combinations: briefing,
       objectives, spawns, Begin, hints, a few seconds of play, screenshot; forced win and loss (debug
       hooks) with unlock and epilogue checks; skirmish and tutorial still start.
sim:   let each mission run on fast-forward with a crude player AI, to see the scripted events fire and
       roughly how the fights go.
"""
import asyncio, json, os, sys
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.async_api import async_playwright
D = os.path.expanduser('~/ma_camp')
URL = 'file://' + D + '/WebGame/index.html'
SHOTS = D + '/shots'
os.makedirs(SHOTS, exist_ok=True)
STUB = """window.__msgs=[];window.webkit={messageHandlers:{}};
for(const n of ['oelog','openURL','requestReview'])window.webkit.messageHandlers[n]={postMessage:m=>window.__msgs.push([n,String(m)])};window.OE_NATIVE_INTRO=true;"""
ERRS = []


async def page(b, url=URL, storage=None):
    ctx = await b.new_context(viewport={'width': 844, 'height': 390}, has_touch=True)
    p = await ctx.new_page()
    await p.add_init_script(STUB)
    if storage:
        await p.add_init_script("try{" + ";".join(f"localStorage.setItem({json.dumps(k)},{json.dumps(v)})" for k, v in storage.items()) + "}catch(e){}")
    p.on('pageerror', lambda e: ERRS.append((url[-20:], 'pageerror', str(e))))
    p.on('console', lambda m: ERRS.append((url[-20:], 'console', m.text)) if m.type == 'error' else None)
    await p.goto(url)
    await p.wait_for_timeout(1500)
    return ctx, p


async def state(p):
    return await p.evaluate('window.PE_CAMP&&PE_CAMP.state()')


async def boot_mission(b, m, s, storage=None):
    ctx, p = await page(b, URL + f'#camp={m}{s}', storage)
    return ctx, p


async def smoke(b):
    ctx, p = await boot_mission(b, 1, 'sco')
    print('brief shown', await p.evaluate("document.getElementById('briefOv').style.display"),
          'title hidden', await p.evaluate("getComputedStyle(document.getElementById('startOv')).display"))
    await p.screenshot(path=SHOTS + '/smoke_brief.png')
    await p.tap('#bfGo'); await p.wait_for_timeout(2500)
    print(json.dumps(await state(p), indent=1))
    await p.screenshot(path=SHOTS + '/smoke_play.png')
    await ctx.close()


async def full(b):
    # title -> campaign card -> side -> list
    ctx, p = await page(b)
    await p.evaluate("window.dispatchEvent(new Event('oe-intro-done'))")
    await p.screenshot(path=SHOTS + '/00_title.png')
    await p.tap('#campBtn'); await p.wait_for_timeout(400)
    await p.screenshot(path=SHOTS + '/01_campaign_card.png')
    await p.tap('.cmSide[data-s="eng"]'); await p.wait_for_timeout(300)
    await p.screenshot(path=SHOTS + '/02_list_eng_locked.png')
    rows = await p.evaluate("[...document.querySelectorAll('.cmRow')].map(r=>r.className+' | '+r.innerText.replace(/\\n/g,' / '))")
    print('eng rows (fresh):', rows)
    await p.tap('.cmRow[data-m="2"]'); await p.wait_for_timeout(500)   # locked: must stay on the list
    print('locked click stays:', await p.evaluate("location.hash"), await p.evaluate("document.getElementById('campOv').style.display"))
    await p.tap('#cmBack'); await p.tap('.cmSide[data-s="sco"]'); await p.wait_for_timeout(200)
    # clicking an unlocked mission reloads into it
    await p.tap('.cmRow[data-m="1"]'); await p.wait_for_timeout(2000)
    print('after mission click:', (await state(p) or {}).get('m'), (await state(p) or {}).get('side'),
          await p.evaluate("document.getElementById('briefOv').style.display"))
    await ctx.close()
    for m in (1, 2, 3):
        for s in ('sco', 'eng'):
            ctx, p = await boot_mission(b, m, s)
            info = await p.evaluate("""({name:bfName.textContent,num:bfNum.textContent,date:bfDate.textContent,
              text:bfText.innerText.length,obj:[...bfObj.children].map(l=>l.textContent),
              side:sideC,teams:CAMP.team})""")
            print(f'\n== M{m} {s}: {info["num"]} | {info["name"]} | {info["date"]} | brief {info["text"]} chars | sideC {info["side"]} {info["teams"]}')
            for o in info['obj']:
                print('   obj:', o)
            await p.screenshot(path=SHOTS + f'/m{m}{s}_1_brief.png')
            await p.tap('#bfGo'); await p.wait_for_timeout(1200)
            st = await state(p)
            print('   started', st['started'], 'units', st['units'], 'mine', st['mine'], 'theirs', st['theirs'], 'heroes', st['heroes'])
            print('   hint:', await p.evaluate("document.getElementById('hint').hidden?'(none)':document.getElementById('hintS').textContent"))
            await p.screenshot(path=SHOTS + f'/m{m}{s}_2_hint.png')
            await p.tap('#hintNext'); await p.wait_for_timeout(300)
            await p.screenshot(path=SHOTS + f'/m{m}{s}_3_hint2.png')
            await p.tap('#hintNext'); await p.wait_for_timeout(300)
            # let the script run a while on fast-forward (events fire at script time CAMP.t)
            await p.evaluate("PE_CAMP.skip(20)"); await p.wait_for_timeout(4000)
            st = await state(p)
            print('   t', st['t'], 'over', st['over'], 'fallen', st['fallen'])
            print('   tracker:', st['obj'].replace('\n', ' | '))
            await p.screenshot(path=SHOTS + f'/m{m}{s}_4_play.png')
            # forced win: unlock + epilogue
            await p.evaluate('PE_CAMP.win()'); await p.wait_for_timeout(1300)
            end = await p.evaluate("({t:endTitle.textContent,sub:endSub.textContent,epi:endEpi.innerText,next:nextBtn.style.display,nextT:nextBtn.textContent,again:againBtn.textContent,camp:campBackBtn.style.display})")
            print('   WIN:', end)
            print('   unlocked after win:', (await state(p))['unlocked'])
            await p.screenshot(path=SHOTS + f'/m{m}{s}_5_win.png')
            await ctx.close()
            ctx, p = await boot_mission(b, m, s)
            await p.tap('#bfGo'); await p.wait_for_timeout(500)
            await p.evaluate('PE_CAMP.lose()'); await p.wait_for_timeout(1300)
            end = await p.evaluate("({t:endTitle.textContent,epi:endEpi.innerText.slice(0,60),next:nextBtn.style.display,again:againBtn.textContent})")
            print('   LOSE:', end)
            await p.screenshot(path=SHOTS + f'/m{m}{s}_6_lose.png')
            await ctx.close()
    # progression: with Scotland at 2, the list shows 1 done, 2 open, 3 locked; Next Mission goes on
    ctx, p = await page(b, URL + '#campmenu=sco', {'pe_camp_sco': '2'})
    rows = await p.evaluate("[...document.querySelectorAll('.cmRow')].map(r=>r.className+' | '+r.innerText.replace(/\\n/g,' / '))")
    print('\nsco rows with progress 2:', rows)
    await p.screenshot(path=SHOTS + '/07_list_sco_progress.png')
    await ctx.close()
    ctx, p = await boot_mission(b, 1, 'sco')
    await p.tap('#bfGo'); await p.wait_for_timeout(300); await p.evaluate('PE_CAMP.win()'); await p.wait_for_timeout(1300)
    await p.tap('#nextBtn'); await p.wait_for_timeout(2000)
    print('next mission ->', (await state(p) or {}).get('m'), (await state(p) or {}).get('side'))
    await ctx.close()
    # skirmish and tutorial unchanged
    ctx, p = await page(b)
    await p.evaluate("window.dispatchEvent(new Event('oe-intro-done'))")
    await p.tap('#startBtn'); await p.wait_for_timeout(1500)
    print('\nskirmish: started', await p.evaluate('started'), 'CAMP', await p.evaluate('CAMP'), 'level', await p.evaluate('level'),
          'units', await p.evaluate('units.length'), 'bld', await p.evaluate('buildings.length'), 'tut on', await p.evaluate('T.on'))
    await p.screenshot(path=SHOTS + '/08_skirmish.png')
    await ctx.close()
    ctx, p = await page(b, URL, {'pe_tutorial_done': '1'})
    await p.tap('#tutBtn'); await p.wait_for_timeout(1500)
    print('tutorial: T.on', await p.evaluate('T.on'), 'caption', await p.evaluate("tutS.textContent"))
    await p.screenshot(path=SHOTS + '/09_tutorial.png')
    await ctx.close()


SIM_PLAYER_FN = """(()=>{ /* crude player: every few seconds, idle soldiers attack-move at the nearest enemy */
 const mine=units.filter(u=>u.team===0&&!u.dead&&u.type!=='vill'&&!u.hero);
 let tgt=null,bd=1e9;const c=mine.length?[mine[0].x,mine[0].y]:[28,28];
 for(const e of units){if(e.team!==1||e.dead)continue;const d=dist2(c[0],c[1],e.x,e.y);if(d<bd){bd=d;tgt=e}}
 if(tgt)mine.forEach(u=>{if(u.order.type==='idle'){u.order={type:'amove',x:tgt.x,y:tgt.y,tgt:null};u.path=null;u.nT=0;setPath(u,tgt.x,tgt.y)}});
})"""


async def sim(b, which):
    """Fast-forward: step update() directly (20 s of game time per call), with the crude player AI
    acting every 2 s of game time (or 'idle' = the player does nothing). Reports update cost too."""
    for m in (1, 2, 3):
        for s in ('sco', 'eng'):
            for mode in ('fight', 'idle'):
                if which and f'{m}{s}' not in which:
                    continue
                ctx, p = await boot_mission(b, m, s)
                await p.tap('#bfGo'); await p.wait_for_timeout(300)
                await p.evaluate("H.on&&hintEnd()")
                log = []
                for i in range(45):
                    r = await p.evaluate("""(mode)=>{const t0=performance.now();let n=0,worst=0;
                      for(let k=0;k<400&&!over;k++){const a=performance.now();time+=0.05;update(0.05);worst=Math.max(worst,performance.now()-a);n++;
                       if(mode==='fight'&&k%40===0)(%s)()}
                      return {ms:(performance.now()-t0)/Math.max(1,n),worst}}""".replace('%s', SIM_PLAYER_FN), mode)
                    st = await state(p)
                    if i % 3 == 0 or st['over']:
                        log.append(f"t{st['t']:4d} mine {st['mine']:3d} theirs {st['theirs']:3d} fallen {st['fallen']} upd {r['ms']:.2f}ms worst {r['worst']:.0f}ms")
                    if st['over']:
                        break
                end = await p.evaluate("endOv.style.display==='flex'||over?(endTitle.textContent+': '+endSub.textContent):'(running)'")
                await p.wait_for_timeout(1200)
                end = await p.evaluate("endTitle.textContent+': '+endSub.textContent") if (await state(p))['over'] else '(running)'
                print(f'M{m} {s} [{mode}]:', end)
                for l in log:
                    print('   ', l)
                await p.evaluate("render()")
                await p.screenshot(path=SHOTS + f'/sim_m{m}{s}_{mode}.png')
                await ctx.close()


async def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'smoke'
    async with async_playwright() as pw:
        b = await pw.webkit.launch()
        if mode == 'smoke':
            await smoke(b)
        elif mode == 'full':
            await full(b)
        else:
            await sim(b, sys.argv[2:])
        await b.close()
    print('\nerrors:', json.dumps(ERRS, indent=1))


asyncio.run(main())
