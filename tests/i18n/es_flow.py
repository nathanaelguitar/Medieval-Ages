# Walks the launch flow and prints the player-visible text at each stop. Usage: flow.py <WebGame dir> <locale> <outfile> [shotprefix] [engine]
import asyncio, sys, json
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.async_api import async_playwright
root,locale,out=sys.argv[1:4]
shot=sys.argv[4] if len(sys.argv)>4 else ''
eng=sys.argv[5] if len(sys.argv)>5 else 'webkit'
URL='file://'+root+'/_t.html'
L=[];errs=[]
def P(k,v): L.append(k+': '+str(v).replace('\n',' | '))
async def txt(pg,sel):
    try: return await pg.inner_text(sel)
    except Exception as e: return 'ERR '+sel
async def boot(ctx,hash_='',wait='started'):
    pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
    async def route(r): await r.fulfill(status=204)
    await pg.route('https://stats.test/**',route)
    await pg.goto(URL+hash_)
    return pg
async def main():
    async with async_playwright() as p:
        b=await getattr(p,eng).launch()
        ctx=await b.new_context(viewport={'width':844,'height':390},locale=locale)
        pg=await boot(ctx)
        await pg.wait_for_function("typeof started!=='undefined'&&started&&!PELoad.busy()",timeout=90000); await pg.wait_for_timeout(900)
        await pg.wait_for_function("H.on",timeout=30000); await pg.wait_for_timeout(400)
        P('first.line',await txt(pg,'#firstLine')); P('first.obj',await txt(pg,'#objBox'))
        if shot: await pg.screenshot(path=shot+'_first.png')
        for i in range(1,4):
            P('first.hint%d'%i,(await txt(pg,'#hintN'))+' / '+(await txt(pg,'#hintS'))+' / '+(await txt(pg,'#hintNext')))
            if i==1 and shot: await pg.screenshot(path=shot+'_hint1.png')
            await pg.click('#hintNext'); await pg.wait_for_timeout(300)
        # pause menu inside the campaign battle
        await pg.click('#ppause'); await pg.wait_for_timeout(400); P('pause.camp',await txt(pg,'#pauseOv'))
        if shot: await pg.screenshot(path=shot+'_pause.png')
        await pg.click('#pmResume'); await pg.wait_for_timeout(300)
        await pg.evaluate("campEnd(true,'The English vanguard is destroyed at the bridge.')"); await pg.wait_for_timeout(7500)
        P('outro',await txt(pg,'#outroCol'))
        if shot: await pg.screenshot(path=shot+'_outro.png')
        await pg.click('#outroGo'); await pg.wait_for_timeout(600)
        P('end.card',await txt(pg,'#endOv'))
        if shot: await pg.screenshot(path=shot+'_end.png')
        await pg.wait_for_timeout(2600)
        P('feedback.card',await txt(pg,'#fbCard') if await pg.is_visible('#fbCard') else 'not shown')
        if await pg.is_visible('#fbCard'):
            if shot: await pg.screenshot(path=shot+'_fb.png')
            await pg.click('#fbCancel'); await pg.wait_for_timeout(300)
        await pg.click('#campBackBtn'); await pg.wait_for_timeout(2500)
        P('menu',await txt(pg,'#startOv'))
        if shot: await pg.screenshot(path=shot+'_menu.png')
        await pg.click('#mmSkir'); await pg.wait_for_timeout(300)
        P('skirmish.setup',await txt(pg,'#startOv'))
        if shot: await pg.screenshot(path=shot+'_setup.png')
        await pg.click('#startBtn'); await pg.wait_for_function("started&&!PELoad.busy()",timeout=90000); await pg.wait_for_timeout(1500)
        P('skirmish.hud',(await txt(pg,'#resbar'))+' / '+(await txt(pg,'#pmLevel')))
        await pg.click('#ppause'); await pg.wait_for_timeout(400); P('pause.skirmish',await txt(pg,'#pauseOv'))
        await pg.click('#pmResume'); await pg.wait_for_timeout(300)
        await pg.evaluate("end(false,true)"); await pg.wait_for_timeout(1500); P('skirmish.end',await txt(pg,'#endOv'))
        await pg.close()
        # tutorial: first three lessons
        pg=await boot(ctx,'#menu'); await pg.wait_for_timeout(2500)
        await pg.click('#mmLearn'); await pg.wait_for_function("started&&!PELoad.busy()",timeout=90000); await pg.wait_for_timeout(1500)
        for i in range(4):
            P('tut%d'%i,(await txt(pg,'#tutN'))+' / '+(await txt(pg,'#tutS'))+' / '+(await txt(pg,'#tutNext'))+' / voiceBtn visible '+str(await pg.is_visible('#tutVoice')))
            if i==0 and shot: await pg.screenshot(path=shot+'_tut.png')
            await pg.click('#tutNext'); await pg.wait_for_timeout(500)
        await pg.close()
        # campaign menus
        pg=await boot(ctx,'#menu'); await pg.wait_for_timeout(2500)
        await pg.click('#mmCamp'); await pg.wait_for_timeout(1200); P('camp.card',await txt(pg,'#campOv'))
        if shot: await pg.screenshot(path=shot+'_campcard.png')
        await pg.click('.cmCamp[data-c="hyw"]'); await pg.wait_for_timeout(500); P('camp.sides',await txt(pg,'#campOv'))
        await pg.click('.cmSide[data-s="fra"]'); await pg.wait_for_timeout(500); P('camp.list',await txt(pg,'#campOv'))
        if shot: await pg.screenshot(path=shot+'_camplist.png')
        await pg.close()
        # briefings
        for h in ['1sco','1eng','2sco','3eng','hyw1eng','hyw2fra','hyw3eng','hyw4fra']:
            pg=await boot(ctx,'#camp='+h); await pg.wait_for_function("typeof BF!=='undefined'&&BF.open",timeout=60000); await pg.wait_for_timeout(500)
            P('brief.'+h,await txt(pg,'#briefOv'))
            if shot and h in('1sco','hyw2fra'): await pg.screenshot(path=shot+'_brief_'+h+'.png')
            # status rows after the battle starts
            await pg.evaluate("campStart()"); await pg.wait_for_function("started&&!PELoad.busy()",timeout=90000); await pg.wait_for_timeout(2500)
            P('obj.'+h,await txt(pg,'#objBox'))
            await pg.close()
        P('pageerrors',errs)
        await b.close()
    open(out,'w').write('\n'.join(L)+'\n')
asyncio.run(main())
