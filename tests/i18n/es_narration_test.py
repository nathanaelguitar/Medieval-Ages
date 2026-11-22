# Spanish narration checks (Playwright).  Usage: es_narration_test.py <WebGame dir with _t.html> [engine]
# In Spanish: the briefing narrator fetches es_camp_<m><s>_bank.js (never camp_*), tutorial step N plays the matching
# Spanish clip (narrator_sNN: the AudioBufferSource started has that clip's duration), the toggle works, unit voices stay silent.
# In English: the English banks are fetched, never an es_ one, and the English clips play.  No page errors.
import asyncio, sys, re, os, json
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.async_api import async_playwright
ROOT=os.path.abspath(sys.argv[1]); ENG=sys.argv[2] if len(sys.argv)>2 else 'webkit'
URL='file://'+ROOT+'/_t.html'
fails=[];notes=[];errs=[]
def check(label,cond,extra=''):
    (notes if cond else fails).append(('ok   ' if cond else 'FAIL ')+label+(' '+str(extra) if extra and not cond else ''))
# every BufferSource.start() records its buffer's duration; decodeAudioData failures are counted
INIT="""window.__st=[];window.__dec=[0,0];
const S=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(){try{window.__st.push(+(this.buffer?this.buffer.duration:0).toFixed(3))}catch(e){}return S.apply(this,arguments)};
const D=BaseAudioContext.prototype.decodeAudioData;BaseAudioContext.prototype.decodeAudioData=function(b,ok,bad){return D.call(this,b,x=>{window.__dec[0]++;ok&&ok(x)},e=>{window.__dec[1]++;bad&&bad(e)})}"""
async def boot(ctx,hash_,reqs):
    pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.on('request',lambda r:reqs.append(r.url) if '_bank.js' in r.url else None)
    async def route(r): await r.fulfill(status=204,headers={'access-control-allow-origin':'*'})
    await pg.route('https://stats.test/**',route)
    await pg.goto(URL+hash_); return pg
banks=lambda reqs:sorted({re.sub(r'.*/audio/','',u) for u in reqs})
async def started(pg): await pg.wait_for_function("typeof started!=='undefined'&&started&&!PELoad.busy()",timeout=90000)
async def main():
    async with async_playwright() as p:
        b=await getattr(p,ENG).launch(args=['--autoplay-policy=no-user-gesture-required'] if ENG=='chromium' else [])
        for loc,L in (('es-MX','es'),('en-US','en')):
            ctx=await b.new_context(viewport={'width':844,'height':390},locale=loc); await ctx.add_init_script(INIT)
            # ---- briefing narrator ----
            reqs=[]; pg=await boot(ctx,'#camp=2sco',reqs); await pg.wait_for_function("typeof BF!=='undefined'&&BF.open",timeout=60000); await pg.wait_for_timeout(3500)
            bk=banks(reqs); want='es_camp_2s_bank.js' if L=='es' else 'camp_2s_bank.js'; other='camp_2s_bank.js' if L=='es' else 'es_camp_2s_bank.js'
            check(f'[{L}] briefing fetches {want}',want in bk,bk); check(f'[{L}] briefing does not fetch {other}',other not in bk,bk)
            check(f'[{L}] narrator button visible on a Scottish-campaign briefing',await pg.is_visible('#bfVoice'))
            keys=await pg.evaluate("Object.keys(BANK).filter(k=>/^camp_/.test(k))"); dec=await pg.evaluate("window.__dec")
            print(f'  [{L}] {ENG}: banks {bk} BANK keys {keys} decode ok/fail {dec}')
            if dec[0]==0 and dec[1]>0: notes.append(f'note [{L}] this engine cannot decode AAC (decode fails {dec[1]}); playback asserted on fetch only')
            canplay=dec[0]>0
            if canplay:
                await pg.evaluate("(async()=>{if(AC&&AC.resume)await AC.resume()})()"); await pg.wait_for_timeout(1500)
                clip=await pg.evaluate("BANK['camp_2s_brief']&&BANK['camp_2s_brief'].bufs[0]&&BANK['camp_2s_brief'].bufs[0].duration")
                st=await pg.evaluate("window.__st")
                check(f'[{L}] briefing clip camp_2s_brief started ({clip})',bool(clip) and any(abs(x-clip)<0.01 for x in st),(clip,st))
                # the toggle stops / restarts it
                await pg.click('#bfVoice'); await pg.wait_for_timeout(300); check(f'[{L}] narrator toggle: stopped',await pg.evaluate("campSrc===null"))
                await pg.click('#bfVoice'); await pg.wait_for_timeout(600); check(f'[{L}] narrator toggle: plays again',await pg.evaluate("campSrc!==null"))
                # victory / defeat narration (campEnd plays camp_<m><s>_win|lose through campSay)
                for k in ('win','lose'):
                    await pg.evaluate("campHush();window.__st=[]"); ok=await pg.evaluate(f"campSay('camp_2s_{k}')"); await pg.wait_for_timeout(300)
                    d=await pg.evaluate(f"BANK['camp_2s_{k}'].bufs[0].duration"); st=await pg.evaluate("window.__st")
                    check(f'[{L}] camp_2s_{k} narration plays ({d:.1f}s)',ok and any(abs(x-d)<0.01 for x in st),(ok,st))
            await pg.evaluate("campStart()"); await started(pg); await pg.close()
            # ---- Hundred Years' War briefings have no narrator, either language ----
            reqs=[]; pg=await boot(ctx,'#camp=hyw1eng',reqs); await pg.wait_for_function("typeof BF!=='undefined'&&BF.open",timeout=60000); await pg.wait_for_timeout(800)
            check(f'[{L}] HYW briefing: no narrator button, no camp bank',not await pg.is_visible('#bfVoice') and not any('camp_' in u for u in reqs),banks(reqs)); await pg.close()
            # ---- victory narration key ----
            # ---- tutorial narration ----
            reqs=[]; pg=await boot(ctx,'#menu',reqs); await pg.wait_for_timeout(2500); await pg.click('#mmLearn'); await started(pg); await pg.wait_for_timeout(2500)
            bk=banks(reqs); want='es_narr_bank.js' if L=='es' else 'narr_bank.js'; other='narr_bank.js' if L=='es' else 'es_narr_bank.js'
            check(f'[{L}] tutorial fetches {want}',want in bk,bk); check(f'[{L}] tutorial does not fetch {other}',other not in bk,bk)
            check(f'[{L}] tutorial narration toggle visible',await pg.is_visible('#tutVoice'))
            nk=await pg.evaluate("Object.keys(BANK).filter(k=>/^narrator_/.test(k)&&BANK[k].bufs.length).length"); print(f'  [{L}] narrator clips decoded: {nk}')
            canplay=nk>0
            if canplay:
                check(f'[{L}] tutorial clips decoded (27)',nk==27,nk)
                # step 0 narration: its clip started, and the step is held while it talks
                await pg.evaluate("(async()=>{if(AC&&AC.resume)await AC.resume()})()"); await pg.evaluate("window.__st=[]; tutGo(0)"); await pg.wait_for_timeout(2500)
                d0=await pg.evaluate("BANK['narrator_'+TUT[0].v].bufs[0].duration"); st=await pg.evaluate("window.__st")
                check(f'[{L}] tutorial step 0 plays narrator_s00 ({d0:.2f}s)',any(abs(x-d0)<0.01 for x in st),st)
                held=await pg.evaluate("performance.now()<narrEndT")
                check(f'[{L}] step held while the line speaks',held)
                # every step's own clip plays when the step opens
                bad=[]
                for i in range(len(await pg.evaluate("TUT.map(s=>s.v)"))):
                    await pg.evaluate(f"window.__st=[];T.sayT=time;narrStop();tutGo({i})"); await pg.wait_for_timeout(1300)
                    v=await pg.evaluate(f"TUT[{i}].v"); d=await pg.evaluate(f"(BANK['narrator_'+TUT[{i}].v]||{{bufs:[{{duration:-1}}]}}).bufs[0].duration"); st=await pg.evaluate("window.__st")
                    if not any(abs(x-d)<0.01 for x in st): bad.append((i,v,d,st))
                check(f'[{L}] each tutorial step i plays its own clip',not bad,bad[:3])
                # toggle off: nothing plays
                await pg.click('#tutVoice'); await pg.wait_for_timeout(200); await pg.evaluate("window.__st=[];T.sayT=time;tutGo(3)"); await pg.wait_for_timeout(1500)
                check(f'[{L}] tutorial toggle off silences the narrator',not await pg.evaluate("window.__st.filter(x=>x>2.5).length"),await pg.evaluate("window.__st"))   # sound effects are shorter than any clip
                await pg.click('#tutVoice')   # back on (persisted setting)
            await pg.close()
            # ---- unit voices ----
            reqs=[]; pg=await boot(ctx,'#menu',reqs); await pg.wait_for_timeout(2000)
            await pg.evaluate("initAudio();loadBank('voice');loadBank('voice_sco')"); await pg.wait_for_timeout(2500)
            vv=await pg.evaluate("Object.keys(BANK).filter(k=>/^(vill_|soldier_)/.test(k)).length")
            check(f'[{L}] unit voice banks {"not loaded (silent)" if L=="es" else "loaded"}',(vv==0) if L=='es' else vv>0,vv); await pg.close()
            await ctx.close()
        check('no page errors',not errs,errs[:3])
        await b.close()
asyncio.run(main())
print('\n'.join(notes+fails)); print('RESULT: %d failure(s)'%len(fails)); sys.exit(1 if fails else 0)
