#!/usr/bin/env python3
"""Native cloud save (ios/WebGame/cloudsave.js, docs/CLOUD_SAVE.md) in the REAL game page, two devices = two browser contexts (separate localStorage) that share one FAKE
cloud held in this script (window.OE_CLOUD_ADAPTER, the same adapter interface the iOS / Android bridges implement). Headless WebKit against file:// as the apps load it.

    python3 tests/test_cloudsave.py [--browser webkit|chromium] [--out DIR]

a. Flag off (the default): with an adapter present and a world saved, nothing happens: no engine, no pe_cs_* key, no cloud call, no button, no autosave wrapper, no card.
b. Flag on, device A: a real open-world kingdom is played and saved, PE_CLOUD.sync() uploads ONE envelope (rev 1) that holds the world + sidecar + banner + campaign keys and NOT
   the entitlement / session / install-id / volume keys.
c. Reinstall / new device B (empty storage): the card offers the kingdom (never silently), "Restore from cloud" writes it, reloads, the game loads the SAME world, and the next save
   uploads rev 2 (the restore-pending guard clears after the reload).
d. During a match a newer cloud version is a status line and a toast, never a modal; offline edits on both devices, then online: the conflict card shows both sides, nothing is
   overwritten; "Keep both" keeps the cloud side in the backup list; "Use cloud" on the other device loads it after a safety copy; "Use this device" uploads on top.
e. Corrupt cloud blob on a new device: nothing is applied, no prompt, no error. A save over the 900 KB cap is not uploaded (status too-big), local data untouched.
f. Spanish strings in the card. No page errors.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Workers)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright
from test_overworld import URL

SEED = """try{if(!sessionStorage.getItem('__cs_seed')){sessionStorage.setItem('__cs_seed','1');
 localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1');localStorage.setItem('pe_world','1');
 localStorage.setItem('pe_cfg',JSON.stringify({t:Date.now(),c:{cloud_save:%FLAG%}}));%EXTRA%}}catch(_){};
window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;
window.__csDoc=Math.random().toString(36).slice(2);
%ADAPTER%"""
ADAPTER = """window.OE_CLOUD_ADAPTER={
 info:()=>window.__cs('info').then(r=>{if(r&&r.err)throw new Error(r.err);return r}),
 get:k=>window.__cs('get',k).then(r=>{if(r&&r.err)throw new Error(r.err);return r.val}),
 set:(k,v)=>window.__cs('set',k,v).then(r=>{if(r&&r.err)throw new Error(r.err);return r}),
 remove:k=>window.__cs('remove',k).then(r=>{if(r&&r.err)throw new Error(r.err);return r}),
 onChange:()=>{}, kind:'icloud', where:'iCloud'};"""


class Cloud:
    def __init__(self): self.kv = {}; self.online = True; self.calls = 0; self.sets = 0
    def __call__(self, op, key=None, val=None):
        self.calls += 1
        if not self.online: return {'err': 'offline'}
        if op == 'info': return {'available': True, 'signedIn': True}
        if op == 'get': return {'val': self.kv.get(key)}
        if op == 'set': self.kv[key] = val; self.sets += 1; return {'ok': True}
        if op == 'remove': self.kv.pop(key, None); return {'ok': True}
        return {'err': 'op'}
    def env(self, k='env'):
        try: return json.loads(self.kv.get(k) or 'null')
        except Exception: return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--browser', default='webkit'); ap.add_argument('--out', default='/tmp/cs_out')
    a = ap.parse_args(); Path(a.out).mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(('PASS ' if ok else 'FAIL ') + msg)
        if not ok: fails.append(msg)

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()

        def device(cloud, flag=True, adapter=True, extra='', w=1280, h=720, url_hash='#world'):
            ctx = br.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1)
            if cloud is not None: ctx.expose_function('__cs', cloud)
            ctx.add_init_script(SEED.replace('%FLAG%', 'true' if flag else 'false').replace('%EXTRA%', extra).replace('%ADAPTER%', ADAPTER if adapter else ''))
            p = ctx.new_page(); p.on('pageerror', lambda e: None if 'EncodingError' in str(e) else errors.append(str(e)))
            p.goto(URL + url_hash); p.wait_for_timeout(1200); return p

        def world_ready(p, civ='sco'):
            p.evaluate("PE_ROAM.begin({civ:'%s'})" % civ)
            p.wait_for_function("PE_ROAM && PE_ROAM.ready && PE_ROAM.active", timeout=180000); p.wait_for_timeout(600)

        def ls(p, k): return p.evaluate("k => localStorage.getItem(k)", k)
        def engine_ready(p): p.wait_for_function("window.PE_CLOUD && PE_CLOUD.engine", timeout=15000)
        def sync(p, auto=False): return p.evaluate("PE_CLOUD.sync({auto:%s})" % ('true' if auto else 'false'))
        def st(p): return p.evaluate("(()=>{const s=PE_CLOUD.engine.state();return {status:s.status,prompt:s.prompt&&s.prompt.kind,base:s.base&&s.base.rev,signedIn:s.signedIn}})()")
        def card_open(p): return p.evaluate("(()=>{const o=document.getElementById('csOv');return !!o&&getComputedStyle(o).display!=='none'})()")
        # textContent, not innerText: the card headings are uppercased by CSS, so innerText would report
        # "GUARDADO EN LA NUBE" for a Spanish string that is written "Guardado en la nube".
        def card_text(p): return p.evaluate("document.getElementById('csCard')?document.getElementById('csCard').textContent:''")
        def open_card(p): p.evaluate("(document.getElementById('pmCloud')||document.getElementById('mmCloud')).click()"); p.wait_for_timeout(500)
        # The card applies "Use cloud" and reloads the page 400 ms later. The old fixed 2.5 s wait is shorter than that takes on a busy
        # machine (a resolve was measured at 9.2 s while four copies shared two cores), so wait for the new document itself.
        def use_cloud_and_wait(p):
            doc = p.evaluate("window.__csDoc")
            p.evaluate("document.getElementById('csUseCloud').click()")
            try:
                p.wait_for_function("d => window.__csDoc !== d", arg=doc, timeout=30000)
            except Exception:
                print('WARN the card did not reload; it says: %s' % card_text(p)[-200:])
            engine_ready(p)
        # The background 20 s autosave rewrites the world with a new savedAt, so the bytes change even when the kingdom did not. The
        # byte-for-byte checks in section d compare a snapshot taken before "Keep both" with what rev 4 holds, so both devices save only
        # when the test says so. The game is right to keep autosaving a device that is playing; this is the control the test already put on A
        # after its rev 1 upload (the 20 s autosave would make it 'changed'). Explicit PE_ROAM.save() calls are not affected.
        def freeze_autosave(p): p.evaluate("window.autosaveNow=function(){}")

        # ------------------------------------------------------------------------------------------ a. flag off
        cloud = Cloud(); p = device(cloud, flag=False)
        world_ready(p); p.evaluate("PE_ROAM.ff(400)"); r = p.evaluate("PE_ROAM.save()"); p.wait_for_timeout(2500)
        keys = p.evaluate("Object.keys(localStorage)")
        check(r.get('ok') is True, 'flag off: the world saves exactly as before')
        check(p.evaluate("!window.PE_CLOUD || PE_CLOUD.engine === null") and not any(k.startswith('pe_cs_') for k in keys), 'flag off: no engine, no pe_cs_* key in localStorage')
        check(cloud.calls == 0, 'flag off: the cloud adapter was never called (%d calls)' % cloud.calls)
        check(p.evaluate("!document.getElementById('pmCloud') && !document.getElementById('mmCloud') && !document.getElementById('csOv')"), 'flag off: no Cloud save button or card')
        check(p.evaluate("!PE_SAVE._csHooked"), 'flag off: PE_SAVE.autosave is not wrapped')
        p.context.close()

        # ------------------------------------------------------------------------------------------ b. device A saves
        cloud = Cloud()
        extraA = "localStorage.setItem('pe_banner_v1','{\"bg\":\"azure\"}');localStorage.setItem('pe_civ_owned','ita,por');localStorage.setItem('pe_vol_sfx','33');localStorage.setItem('pe_sess','{\"t\":\"secret\"}');localStorage.setItem('pe_iid','abc');"
        A = device(cloud, extra=extraA)
        engine_ready(A); A.wait_for_timeout(2500)      # the launch auto-sync (1.5 s after start) must see an empty cloud before the world exists
        check(cloud.env() is None, 'A: the launch sync found nothing to upload before the first kingdom exists')
        A.evaluate("localStorage.setItem('pe_camp_sco','3')")   # campaign progress is added only after that launch sync
        world_ready(A); A.evaluate("PE_ROAM.ff(2500)")
        check(A.evaluate("PE_ROAM.save().ok") is True and A.evaluate("!!PE_SAVE._csHooked"), 'A: world saved through the (wrapped) autosave')
        A.wait_for_timeout(300); r = sync(A)
        env = cloud.env(); check(r.get('action') == 'push' and env and env['rev'] == 1 and env['fmt'] == 'oecs', 'A: sync uploads envelope rev 1 (%s)' % r)
        bundle = A.evaluate("(async()=>{const o=await PE_CLOUD.core.open(%s,{unpack:s=>PE_SAVE.unpack(s)});return o.ok?Object.keys(o.bundle):o.reason})()" % json.dumps(cloud.kv['env']))
        check(isinstance(bundle, list) and 'pe_save_v1:roam' in bundle and 'pe_roam_v1' in bundle and 'pe_banner_v1' in bundle and 'pe_camp_sco' in bundle, 'A: the envelope holds the world, sidecar, banner and campaign progress')
        check(isinstance(bundle, list) and not any(k in bundle for k in ('pe_civ_owned', 'pe_sess', 'pe_iid', 'pe_vol_sfx', 'pe_cfg')), 'A: entitlements, session, install id, volume and config are NOT in the envelope')
        check(len(cloud.kv['env']) < 900 * 1024, 'A: envelope %d bytes (cap 921600)' % len(cloud.kv['env']))
        check(st(A)['status'] == 'synced', 'A: status synced')
        a_world = ls(A, 'pe_save_v1:roam')
        freeze_autosave(A)                             # A keeps its world as uploaded (the 20 s autosave would make it 'changed')

        # ------------------------------------------------------------------------------------------ c. new device B restores
        B = device(cloud, url_hash='#menu')
        engine_ready(B); B.wait_for_function("PE_CLOUD.engine.state().prompt", timeout=15000)
        check(st(B)['prompt'] == 'restore' and ls(B, 'pe_save_v1:roam') is None, 'B (empty device): the cloud kingdom is OFFERED, nothing written yet')
        check(card_open(B) and 'kingdom' in card_text(B), 'B: the restore card opened by itself on the title screen and describes the kingdom')
        B.screenshot(path=str(Path(a.out) / 'cloudsave_restore_card.png'))
        B.evaluate("document.getElementById('csUseCloud').click()")
        B.wait_for_function("PE_CLOUD.engine.state().base && PE_CLOUD.engine.state().base.rev === 1 && !!localStorage.getItem('pe_save_v1:roam')", timeout=15000)
        check(ls(B, 'pe_save_v1:roam') == a_world, 'B: the restored world is byte for byte the one A saved')
        check(ls(B, 'pe_civ_owned') is None and ls(B, 'pe_sess') is None, 'B: entitlement and session keys were not carried over')
        B.wait_for_timeout(1500)                       # the card reloads the page to the menu
        engine_ready(B)
        freeze_autosave(B)                             # the reload above started a fresh 20 s autosave timer
        check(B.evaluate("PE_SAVE.has('roam')") is True and B.evaluate("PE_CLOUD.engine.isPending()") is False, 'B: after the reload the world is there and the restore-pending guard is clear')
        world_ready(B)
        check(B.evaluate("PE_ROAM.restored") is True, 'B: the game LOADED the restored kingdom (restored=true), it did not start a new one')
        B.evaluate("PE_ROAM.ff(300)"); check(B.evaluate("PE_ROAM.save().ok") is True, 'B: saving works again after the restore (autosave is not blocked)')
        r = sync(B); env = cloud.env()
        check(r.get('action') == 'push' and env['rev'] == 2 and env['parentRev'] == 1 and env['saveId'] == cloud.env('env_prev')['saveId'], 'B: next save uploads rev 2 on the same lineage (%s)' % r)
        check(cloud.env('env_prev')['rev'] == 1, 'the previous cloud version is kept as env_prev')

        # ------------------------------------------------------------------------------------------ d. match, offline edits, conflict
        r = sync(A, auto=True)
        check(r.get('action') == 'pull' and not r.get('applied') and st(A)['status'] == 'pull-available', 'A (in a match): newer cloud progress waits as a status, it is not applied (%s)' % r)
        check(not card_open(A), 'A: no modal during a match')
        # take the pull on A through the pause-menu card, then go offline on both
        A.evaluate("setPaused(true)"); open_card(A); check(card_open(A) and 'Load cloud progress' in card_text(A), 'A: the card (opened from the pause menu) offers "Load cloud progress"')
        use_cloud_and_wait(A)
        check(A.evaluate("PE_CLOUD.engine.state().base.rev") == 2, 'A: loaded rev 2')
        freeze_autosave(A)                             # the reload above started a fresh 20 s autosave timer
        world_ready(A); cloud.online = False
        A.evaluate("PE_ROAM.ff(800)"); A.evaluate("PE_ROAM.save()"); B.evaluate("PE_ROAM.ff(900)"); B.evaluate("PE_ROAM.save()")
        ra = sync(A); rb = sync(B)
        check(st(A)['status'] == 'offline' and st(B)['status'] == 'offline', 'offline: both devices say "Waiting for network", gameplay and local saves continue')
        a_local, b_local = ls(A, 'pe_save_v1:roam'), ls(B, 'pe_save_v1:roam')
        cloud.online = True; ra = sync(A); check(ra.get('action') == 'push' and cloud.env()['rev'] == 3, 'back online: A uploads rev 3 (%s)' % ra)
        head = cloud.kv['env']; rb = sync(B)
        check(rb.get('action') == 'fork' and st(B)['status'] == 'conflict' and cloud.kv['env'] == head, 'B: both advanced = CONFLICT, the cloud was not overwritten (%s)' % rb)
        check(ls(B, 'pe_save_v1:roam') == b_local, "B: its own progress is untouched")
        check(not card_open(B), 'B: still in a match: no modal, just the status')
        B.evaluate("setPaused(true)"); open_card(B); txt = card_text(B)
        check('This device' in txt and 'iCloud' in txt and 'Use cloud' in txt and 'Keep both' in txt and 'Use this device' in txt, 'B: the chooser shows both sides and the three choices')
        B.screenshot(path=str(Path(a.out) / 'cloudsave_conflict_card.png'))
        # Keep both
        B.evaluate("document.getElementById('csBoth').click()"); B.wait_for_function("PE_CLOUD.engine.state().status === 'synced'", timeout=15000)
        kept = B.evaluate("PE_CLOUD.engine.backups().filter(e=>e.kind==='kept').length")
        check(kept == 1 and cloud.env()['rev'] == 4 and ls(B, 'pe_save_v1:roam') == b_local, 'Keep both: the cloud side is in the backup list, B continues and uploads rev 4')
        # A now sees B's rev 4 as a fast-forward but A has been playing: conflict, then "Use cloud" on A
        A.evaluate("PE_ROAM.ff(200)"); A.evaluate("PE_ROAM.save()"); freeze_autosave(A); a_local2 = ls(A, 'pe_save_v1:roam')
        ra = sync(A); check(ra.get('action') == 'fork', 'A (played on): conflict with B rev 4 (%s)' % ra)
        pre0 = A.evaluate("PE_CLOUD.engine.backups().filter(e=>e.kind==='pre').length")
        A.evaluate("setPaused(true)"); open_card(A); use_cloud_and_wait(A)
        check(ls(A, 'pe_save_v1:roam') == b_local, 'Use cloud: A now has exactly B\'s world')
        pre = A.evaluate("PE_CLOUD.engine.backups().filter(e=>e.kind==='pre').length")
        check(pre == pre0 + 1, 'Use cloud: A\'s own state was saved as a safety copy first (%d before, %d after)' % (pre0, pre))
        bid = A.evaluate("PE_CLOUD.engine.backups().filter(e=>e.kind==='pre')[0].id")
        rr = A.evaluate("PE_CLOUD.engine.restoreBackup('%s').then(r=>r.ok)" % bid); check(rr is True and ls(A, 'pe_save_v1:roam') == a_local2, 'the safety copy brings back what A had before')
        A.context.close(); B.context.close()

        # ------------------------------------------------------------------------------------------ e. corrupt cloud, too big
        cloud2 = Cloud(); cloud2.kv['env'] = '{"fmt":"oecs","v":1,"payload":"x"'; cloud2.kv['env_prev'] = 'garbage'
        C = device(cloud2, url_hash='#menu'); engine_ready(C); C.wait_for_timeout(2500)
        check(st(C)['prompt'] is None and ls(C, 'pe_save_v1:roam') is None and not card_open(C), 'corrupt cloud blob on a new device: nothing applied, no prompt')
        C.context.close()
        cloud3 = Cloud(); D = device(cloud3, extra="try{const a=new Uint8Array(1100000);const c=crypto;for(let i=0;i<a.length;i+=65536)c.getRandomValues(a.subarray(i,Math.min(a.length,i+65536)));let s='';for(let i=0;i<a.length;i+=30000)s+=String.fromCharCode.apply(null,a.subarray(i,i+30000));localStorage.setItem('pe_save_v1:roam',btoa(s));localStorage.setItem('pe_roam_v1','{\"v\":1}')}catch(e){};")
        engine_ready(D); r = sync(D)
        check(st(D)['status'] == 'too-big' and cloud3.sets == 0 and len(ls(D, 'pe_save_v1:roam') or '') > 1000000, 'a save over the 900 KB cap is not uploaded (status too-big), local data untouched (%s)' % r)
        D.context.close()

        # ------------------------------------------------------------------------------------------ f. Spanish
        cloud4 = Cloud(); E = device(cloud4, extra="localStorage.setItem('pe_lang','es');")
        engine_ready(E); open_card(E); tx = card_text(E)
        check('Guardado en la nube' in tx and 'Sincronizar ahora' in tx, 'Spanish card strings (%s)' % tx.replace('\n', ' | ')[:80])
        E.context.close()
        check(not errors, 'no page errors %s' % errors[:2])
        br.close()
    print('\n%d FAILED' % len(fails) if fails else '\nALL PASSED'); sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
