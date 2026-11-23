# Spanish option checks (Playwright, WebKit by default). Narration audio itself: es_narration_test.py.  Usage: es_test.py <WebGame dir with _t.html> [engine]
# 1. es-MX first run: html lang, no English words on menu / setup / pause / hints / briefing / HUD / tutorial, no page errors, telemetry lang
# 2. language switch persists (main menu and pause menu), first-run default per navigator.language
# 3. no English speech banks fetched in Spanish (ES-AUDIO: unit voices stay silent; narration has Spanish twins, see es_narration_test.py), still fetched in English
# 4. 844x390 and 390x844: nothing overflows horizontally, buttons stay on screen
import asyncio, sys, re, subprocess, json, os
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.async_api import async_playwright
ROOT=sys.argv[1].rstrip('/'); ENG=sys.argv[2] if len(sys.argv)>2 else 'webkit'
URL='file://'+ROOT+'/_t.html'; SH=os.path.expanduser('~/ma_tel/shots_es/')
os.makedirs(SH,exist_ok=True)
EN_WORDS=re.compile(r"\b(the|and|your|with|you|will|from|then|this|that|into|must|have|are|was|were|army|soldiers|build|tap|click|resume|paused|campaign|skirmish|select|battle|village|enemy|resources|survive|objectives?|difficulty|hint|lesson|victory|defeat|welcome|train|feedback|support|privacy|back|next|begin|continue|skip|loading|menu|resign|music|sound)\b",re.I)
OK_WORDS={'menu'}   # none are legal in Spanish text: 'menú' carries an accent
fails=[];notes=[]
def check(label,cond,extra=''):
    (notes if cond else fails).append(('ok   ' if cond else 'FAIL ')+label+(' '+str(extra) if extra and not cond else ''))
def english(label,text):
    # a stoplist of English words that cannot be Spanish; proper names are fine
    text=re.sub(r'Robert the Bruce','',text)   # a proper name, kept as is
    hits=sorted({m.group(0).lower() for m in EN_WORDS.finditer(text)})
    check('no English words in '+label,not hits,hits)
errs=[];posts=[]
INIT="try{localStorage.setItem('pe_telforce','https://tel-mock.test')}catch(e){};window.PE_TRLOG=new Set();window.__bt=[];const OB=window.Blob;window.Blob=function(parts,o){try{if(o&&o.type==='text/plain'&&typeof parts[0]==='string')window.__bt.push(parts[0])}catch(e){}return new OB(parts,o)};window.Blob.prototype=OB.prototype"
async def boot(ctx,hash_=''):
    pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
    async def route(r):
        posts.append((r.request.url,r.request.post_data)); await r.fulfill(status=204,headers={'access-control-allow-origin':'*'})
    await pg.route('https://stats.test/**',route)
    await pg.goto(URL+hash_); return pg
async def txt(pg,s):
    try: return await pg.inner_text(s)
    except Exception: return ''
async def started(pg): await pg.wait_for_function("typeof started!=='undefined'&&started&&!PELoad.busy()",timeout=90000)
async def main():
    async with async_playwright() as p:
        b=await getattr(p,ENG).launch()
        # ---- 1. Spanish first run (es-MX) ----
        ctx=await b.new_context(viewport={'width':844,'height':390},locale='es-MX'); await ctx.add_init_script(INIT)
        pg=await boot(ctx)
        await started(pg); await pg.wait_for_function("H.on",timeout=30000); await pg.wait_for_timeout(500)
        check('html lang=es',await pg.evaluate("document.documentElement.lang")=='es')
        check('LANG=es by default for es-MX',await pg.evaluate("LANG")=='es')
        await pg.screenshot(path=SH+'es_first.png')
        english('first-battle line',await txt(pg,'#firstLine')); english('objectives box',await txt(pg,'#objBox'))
        for i in range(3):
            t=await txt(pg,'#hintS'); english('first-battle hint %d'%(i+1),t); check('hint %d not empty'%(i+1),len(t)>10)
            if i==0: await pg.screenshot(path=SH+'es_hint1.png')
            await pg.click('#hintNext'); await pg.wait_for_timeout(300)
        # no English speech banks in Spanish
        sp=await pg.evaluate("Object.keys(BANK).filter(k=>/^(vill_|soldier_)/.test(k))")
        check('ES-AUDIO: no English speech clips loaded in Spanish',not sp,sp[:5])
        await pg.click('#ppause'); await pg.wait_for_timeout(400); t=await txt(pg,'#pauseOv'); english('pause menu',t)
        check('pause menu has the language button',await pg.is_visible('#pmLang'))
        reach=await pg.evaluate("(()=>{const c=document.getElementById('pauseCard');return ['pmLang','pmResign','pmMenu'].map(i=>{const r=document.getElementById(i).getBoundingClientRect();return [i,(r.top>=0&&r.bottom<=innerHeight+1)||c.scrollHeight>c.clientHeight||getComputedStyle(document.getElementById('pauseOv')).overflowY!=='visible']})})()")
        check('pause menu: language / main menu / resign reachable (on screen or card scrolls)',all(r[1] for r in reach),reach)
        await pg.screenshot(path=SH+'es_pause.png'); await pg.click('#pmResume'); await pg.wait_for_timeout(300)
        await pg.evaluate("PET.flush()"); await pg.wait_for_timeout(300)
        bt=await pg.evaluate("window.__bt"); evb=[x for x in bt+[x[1] for x in posts if x[1]] if '"ev"' in x]
        check('telemetry events carry lang:es (beacon bodies seen: %d)'%len(evb),bool(evb) and all('"lang":"es"' in x for x in evb),evb[:1])
        await pg.evaluate("campEnd(true,'The English vanguard is destroyed at the bridge.')"); await pg.wait_for_timeout(7500)
        english('outro',await txt(pg,'#outroCol')); await pg.screenshot(path=SH+'es_outro.png')
        await pg.click('#outroGo'); await pg.wait_for_timeout(600); english('end card',await txt(pg,'#endOv')); await pg.screenshot(path=SH+'es_end.png')
        await pg.wait_for_timeout(2600)
        if await pg.is_visible('#fbCard'): english('feedback card',await txt(pg,'#fbCard')); await pg.screenshot(path=SH+'es_fb.png'); await pg.click('#fbCancel'); await pg.wait_for_timeout(300)
        await pg.click('#campBackBtn'); await pg.wait_for_timeout(2500)
        mm=await txt(pg,'#startOv'); english('main menu',mm); await pg.screenshot(path=SH+'es_menu.png')
        check('main menu shows Campaña / Escaramuza / Aprende a jugar',all(w in mm for w in ['Campaña','Escaramuza','Aprende a jugar']),mm[:200])
        if await pg.is_visible('#mmSoon'): english('coming-soon tile',await txt(pg,'#mmSoon'))
        await pg.click('#mmSkir'); await pg.wait_for_timeout(300); english('skirmish setup',await txt(pg,'#startOv')); await pg.screenshot(path=SH+'es_setup.png')
        await pg.click('#startBtn'); await started(pg); await pg.wait_for_timeout(1200)
        english('skirmish HUD',await txt(pg,'#resbar')+' '+await txt(pg,'#pmLevel'))
        # select the Town Center to read the command panel
        await pg.evaluate("selection=[homeTC()];refreshPanel(true)"); await pg.wait_for_timeout(400); english('town center panel',await txt(pg,'#panel')); await pg.screenshot(path=SH+'es_panel.png')
        await pg.evaluate("selection=units.filter(u=>u.team===0&&u.type==='vill').slice(0,2);refreshPanel(true)"); await pg.wait_for_timeout(400); english('villager panel',await txt(pg,'#panel'))
        # pause menu language switch asks twice and lands on the main menu in English
        await pg.click('#ppause'); await pg.wait_for_timeout(400)
        await pg.click('#pmLang'); await pg.wait_for_timeout(300)
        check('pause language button asks before leaving the match',await pg.is_visible('#pmLang') and 'idioma' not in (await txt(pg,'#pmLang')).lower()[:6],await txt(pg,'#pmLang'))
        await pg.click('#pmLang'); await pg.wait_for_function("document.getElementById('mmCamp')&&getComputedStyle(document.getElementById('startOv')).display!=='none'",timeout=20000); await pg.wait_for_timeout(1500)
        check('pause switch -> pe_lang=en',await pg.evaluate("localStorage.getItem('pe_lang')")=='en')
        check('pause switch -> main menu in English',(await txt(pg,'#mmCamp')).startswith('Campaign'),await txt(pg,'#mmCamp'))
        # ---- 2. persistence from the main menu ----
        await pg.reload(); await pg.wait_for_timeout(2000)
        check('English persists across reload',(await txt(pg,'#mmCamp')).startswith('Campaign'))
        await pg.click('#langBtn'); await pg.wait_for_timeout(2500)
        check('main-menu switch -> Spanish',(await txt(pg,'#mmCamp')).startswith('Campaña') and await pg.evaluate("localStorage.getItem('pe_lang')")=='es' and 'menu' in await pg.evaluate("location.hash"))
        await pg.reload(); await pg.wait_for_timeout(2000); check('Spanish persists across reload',(await txt(pg,'#mmCamp')).startswith('Campaña'))
        await pg.close()
        # first-run default for an English locale
        ctx2=await b.new_context(viewport={'width':844,'height':390},locale='en-US'); pg=await boot(ctx2,'#menu'); await pg.wait_for_timeout(2500)
        check('first-run default is English for en-US',await pg.evaluate("LANG")=='en' and (await txt(pg,'#mmCamp')).startswith('Campaign'))
        sp=await pg.evaluate("(async()=>{initAudio();loadBank('voice');loadBank('narr');await new Promise(r=>setTimeout(r,2500));return Object.keys(BANK).filter(k=>/^(vill_|soldier_)/.test(k)).length})()")
        check('English still loads its speech banks',sp>0,sp); await pg.close()
        # ---- 3. Spanish campaign briefings: no narrator, full text ----
        ctx3=await b.new_context(viewport={'width':844,'height':390},locale='es-MX'); await ctx3.add_init_script(INIT)
        trmiss=set()
        for h in ['1sco','1eng','2sco','2eng','3sco','3eng','hyw1eng','hyw1fra','hyw2eng','hyw2fra','hyw3eng','hyw3fra','hyw4eng','hyw4fra']:
            pg=await boot(ctx3,'#camp='+h); await pg.wait_for_function("typeof BF!=='undefined'&&BF.open",timeout=60000); await pg.wait_for_timeout(600)
            t=await txt(pg,'#briefOv'); english('briefing '+h,t)
            check('briefing '+h+(': Spanish narrator button hidden (no narration)' if h.startswith('hyw') else': Spanish narrator button shown'),(not await pg.is_visible('#bfVoice')) if h.startswith('hyw') else await pg.is_visible('#bfVoice'))
            if h in('1sco','hyw2fra','hyw4fra'): await pg.screenshot(path=SH+'es_brief_%s.png'%h)
            await pg.evaluate("campStart()"); await started(pg); await pg.wait_for_timeout(2500)
            english('objectives '+h,await txt(pg,'#objBox'))
            await pg.evaluate("(()=>{for(const t of[0,30,90,200,400,700]){CAMP.t=t;try{campStatus(true)}catch(e){}try{campOpt()}catch(e){}}})()")
            trmiss|=set(await pg.evaluate("[...window.PE_TRLOG]")); await pg.close()
        # ---- tutorial captions ----
        pg=await boot(ctx3,'#menu'); await pg.wait_for_timeout(2500); await pg.click('#mmLearn'); await started(pg); await pg.wait_for_timeout(1500)
        for i in range(6):
            english('tutorial lesson %d'%(i+1),await txt(pg,'#tutN')+' '+await txt(pg,'#tutS')+' '+await txt(pg,'#tutNext'))
            if i==0: check('tutorial narration toggle shown in Spanish (Spanish narration)',await pg.is_visible('#tutVoice'))
            await pg.click('#tutNext'); await pg.wait_for_timeout(500)
        await pg.close()
        # ---- feedback tags: shown in Spanish, but the English tag is what is sent ----
        pg=await boot(ctx3,'#menu'); await pg.wait_for_timeout(2500); posts.clear()
        await pg.evaluate("fbOpen('title')"); await pg.wait_for_timeout(300)
        tagtxt=[await t.inner_text() for t in await pg.query_selector_all('#fbTags button')]
        check('feedback tags are Spanish on screen',any('difícil' in t.lower() for t in tagtxt),tagtxt)
        await pg.click('#fbTags button[data-t="Too hard"]'); await pg.click('#fbStars button:nth-child(4)'); await pg.click('#fbSend'); await pg.wait_for_timeout(500)
        fbp=[x[1] for x in posts if x[0].endswith('/feedback')]
        check('feedback post carries the English tag, not the Spanish label',bool(fbp) and '"Too hard"' in fbp[0] and 'difícil' not in fbp[0].lower(),fbp[:1])
        await pg.close()
        # ---- 4. layouts ----
        CLIP="(()=>{const bad=[];for(const el of document.querySelectorAll('body *')){const cs=getComputedStyle(el);if(cs.display==='none'||cs.visibility==='hidden'||!el.offsetParent&&cs.position!=='fixed')continue;const r=el.getBoundingClientRect();if(!r.width||!r.height)continue;if(!/^(CANVAS|IMG|svg|path|DIV)$/.test(el.tagName)||el.children.length===0&&el.textContent.trim()){if(r.right>innerWidth+1||r.left<-1)bad.push(el.id||el.className||el.tagName);else if((cs.overflowX==='hidden'||cs.textOverflow==='ellipsis')&&el.scrollWidth>el.clientWidth+1&&el.textContent.trim())bad.push('clipped:'+(el.id||el.className||el.tagName))}}return [...new Set(bad)].slice(0,8)})()"
        for name,vp in [('landscape',{'width':844,'height':390}),('portrait',{'width':390,'height':844})]:
            c=await b.new_context(viewport=vp,locale='es-MX')
            for h,tag in [('#menu','menu'),('#camp=hyw4fra','brief_long'),('#camp=3eng','brief_scot')]:
                pg=await boot(c,h); await pg.wait_for_timeout(2800)
                over=await pg.evaluate("document.documentElement.scrollWidth>innerWidth+1")
                check('%s %s: no horizontal page scroll'%(name,tag),not over)
                if tag=='menu':
                    vis=await pg.evaluate("['langBtn','fbBtn','mmSoon','mmCamp','mmSkir','mmLearn'].map(i=>{const e=document.getElementById(i);if(!e||e.hidden)return [i,'hidden'];const r=e.getBoundingClientRect();return [i,r.top>=0&&r.bottom<=innerHeight+1&&r.left>=0&&r.right<=innerWidth+1]})")
                    check('%s menu: buttons inside the viewport'%name,all(v[1] in(True,'hidden') for v in vis),vis)
                    check('%s menu: no clipped or off-screen text'%name,not await pg.evaluate(CLIP),await pg.evaluate(CLIP))
                if tag!='menu':
                    r=await pg.evaluate("(()=>{const b=document.getElementById('bfGo').getBoundingClientRect(),o=document.getElementById('briefOv');return {inView:b.bottom<=innerHeight+1&&b.top>=0, scroll:o.scrollHeight>o.clientHeight}})()")
                    check('%s %s: To Battle button reachable (on screen, or the card scrolls)'%(name,tag),r['inView'] or r['scroll'],r)
                await pg.screenshot(path=SH+'es_%s_%s.png'%(name,tag)); await pg.close()
            await c.close()
        eng=[m for m in trmiss if EN_WORDS.search(m)]
        check('runtime: no English string reached tr()/trn() without an ES entry across 14 mission-sides',not eng,eng[:8])
        check('no page errors',not errs,errs[:3])
        await b.close()
    print('\n'.join(notes+fails)); print('RESULT:',len(fails),'failure(s)')
    sys.exit(1 if fails else 0)
asyncio.run(main())
