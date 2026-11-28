#!/usr/bin/env python3
"""Headless WebKit checks for the Teutonic Knight at monasteries (owner queue item 48), against file:// as the iOS app loads it.

    python3 tests/test_teutonic.py [--browser webkit|chromium] [--out DIR]

a. The unit exists with the intended heavy-infantry row (120 hp, 12 attack, 1.1 s swing, 1.8 tiles/s), its Castle Age set,
   and a sprite set that is actually loaded.
b. At a map monastery in the open world: no offer in the Feudal Age; from the Castle Age the panel offers one knight for 185 gold;
   hiring takes exactly 185 gold, puts one hired Teutonic Knight next to the army, and the row disappears (one per house).
c. It fights: a full-strength blow does exactly its 12 attack, and an ordered fight against a held enemy lands repeated 12-damage blows.
d. The voice: the packed Sassa take is loaded as voice_teutonic/soldier_de_sassa, the bank bytes are the owner's
   soldier_de_attack_8_g11.wav, and voice('attack', knight) asks for soldier_de_sassa (not the generic soldier line).
e. Spanish: the unit is 'Caballero teutonico', and the monastery row reads 'Contratar 1 Caballero teutonico: 185g'. No page errors.
Screenshots in --out: teutonic_monastery.png (the hired knight beside a monastery).
"""
import argparse, base64, json, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try: import sys as _s, pathlib as _p; _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / 'tests' / 'pw_common.py').exists()) / 'tests')); import pw_common  # noqa: E402,F401 (blocks the production Worker hosts: tests/pw_common.py)
except Exception: print('WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked', file=__import__('sys').stderr)
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "ios" / "WebGame"
URL = (WEB / "index.html").as_uri()
# the same page init as tests/test_overworld.py, kept local so this suite does not need art/source/world_out (not copied to the dev VM)
INIT = "try{if(!sessionStorage.getItem('__t')){sessionStorage.setItem('__t','1');localStorage.removeItem('pe_world_v1');}}catch(_){};try{localStorage.setItem('pe_civ','sco');localStorage.setItem('pe_foe','eng');localStorage.setItem('pe_tutorial_done','1');localStorage.setItem('pe_first_run','1');}catch(_){};window.PE_SKIP_INTRO=true;window.PE_SKIP_CIVPICK=true;"
PIN = "window.addEventListener('load',function(){try{var e=PE_OW.econ.tune.enc;e.graceRadius=18;e.firstContact=0;PE_OW.econ.tune.raidEnabled=false}catch(_){}});"
INIT = INIT + PIN
INIT_ES = INIT + "try{localStorage.removeItem('pe_roam_v1');localStorage.removeItem('pe_world_v1');localStorage.setItem('pe_lang','es')}catch(_){};"


def bank(path, key):
    txt = Path(path).read_text()
    m = re.search(r'window\.PE_AUDIO\["'+re.escape(key)+r'"\]=(.*);\s*$', txt, re.S)
    assert m, "no PE_AUDIO assignment for " + key
    return json.loads(m.group(1))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--browser", default="webkit"); ap.add_argument("--out", default="/dev/shm/tk")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg)
        if not ok: fails.append(msg)

    # d (file half): the new bank carries exactly the owner's picked Sassa take
    de = bank(WEB / "audio" / "voice_de_bank.js", "voice_de")
    tk = bank(WEB / "audio" / "voice_teutonic_bank.js", "voice_teutonic")
    src = (ROOT / "art" / "out" / "voice_de" / "gemini" / "custom" / "soldier_de_attack_8_g11.wav").read_bytes()
    check(len(de.get("soldier_de_attack", {}).get("clips", [])) == 9, "the German bank still has its 9 picked attack cries")
    check(len(tk.get("soldier_de_sassa", {}).get("clips", [])) == 1, "voice_teutonic has one Sassa clip")
    check(base64.b64decode(tk["soldier_de_sassa"]["clips"][0]) == src,
          "the packed Sassa clip is the owner's soldier_de_attack_8_g11.wav byte for byte")

    with sync_playwright() as pw:
        br = getattr(pw, a.browser).launch()
        ctx = br.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=1)

        def new_page(init):
            q = ctx.new_page()
            q.on("pageerror", lambda e: None if "EncodingError" in str(e) else errors.append(str(e)))
            q.add_init_script(init)
            q.goto(URL + "#world"); q.wait_for_timeout(1200); q.click("#mmWorld")
            q.wait_for_function("window.PE_ROAM && (PE_ROAM.ready || PE_ROAM.err)", timeout=180000)
            q.wait_for_timeout(1200)
            return q

        p = new_page(INIT)
        ev = lambda js, arg=None: p.evaluate(js, arg) if arg is not None else p.evaluate(js)
        check(ev("PE_ROAM.err") is None, "the roam world started")
        ff = lambda n, dt=0.05: ev("([n, dt]) => PE_ROAM.ff(n, dt)", [n, dt])

        def goto_place(pid, dy=6):
            return ev("""([id, dy]) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx, P.gy + dy); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap();
                const S = PE_WINDOW.state(); return { gx: P.gx, gy: P.gy, ox: S.ox, oy: S.oy }; }""", [pid, dy])

        # ---------------------------------------------------------------- a. the row
        st = ev("""() => { const d = DEFS.teutonic || {}, u = mkUnit(0, 'teutonic', 20, 20);
            const r = { ready: !!PE_TEUTONIC.ready, name: d.name, hp: d.hp, atk: d.atk, rng: d.rng, cdr: d.cdr, spd: d.spd,
              maxhp: u.maxhp, uatk: uatk(u), ucdr: ucdr(u), uspd: uspd(u), set: DIR_UNIT.teutonic,
              hasSet: !!(window.POCKET_EMPIRES_SPRITES || {})[DIR_UNIT.teutonic], price: PE_TEUTONIC.K.price, minAge: PE_TEUTONIC.K.minAge };
            units.splice(units.indexOf(u), 1); return r; }""")
        check(st["ready"] and st["name"] == "Teutonic Knight", "the unit is registered as 'Teutonic Knight'")
        check([st["hp"], st["atk"], st["rng"], st["cdr"], st["spd"]] == [120, 12, 1.1, 1.1, 1.8], "stats are 120 hp / 12 attack / 1.1 reach / 1.1 s / 1.8 speed (%s)" % [st["hp"], st["atk"], st["rng"], st["cdr"], st["spd"]])
        check([st["maxhp"], st["uatk"], st["ucdr"], st["uspd"]] == [120, 12, 1.1, 1.8], "a spawned knight has those values through mkUnit/uatk/ucdr/uspd (%s)" % [st["maxhp"], st["uatk"], st["ucdr"], st["uspd"]])
        check(st["set"] in ("longsword", "man_at_arms") and st["hasSet"], "it wears an existing heavy-foot set (%s, loaded %s)" % (st["set"], st["hasSet"]))
        check(st["price"] == 185 and st["minAge"] == 3, "hire price 185 gold, Castle Age")

        # ---------------------------------------------------------------- b. hire at a monastery
        mon = ev("""() => { const l = PE_RENC.list('monastery').filter(q => q.data.station && !q.data.abbey).sort((a, b) => a.d - b.d); return { id: l[0].id, name: l[0].data.name }; }""")
        goto_place(mon["id"], 6)
        ev("AGE[0] = 2; res[0].g = 1000; 0")
        rows2 = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use); return PE_RENC.acts(b).map(a => a.l); }""", mon["id"])
        check(not any("Teutonic" in r for r in rows2), "Feudal Age: the monastery does not offer him (%s)" % rows2)
        ev("AGE[0] = 3; 0")
        rows3 = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use); return PE_RENC.acts(b).map(a => a.l); }""", mon["id"])
        check(any(r.startswith("Hire 1 Teutonic Knight: 185g") for r in rows3), "Castle Age: 'Hire 1 Teutonic Knight: 185g' (%s)" % rows3)

        h = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use); const used = PE_RENC.use(id, 'Hire 1 Teutonic Knight');
            const us = units.filter(u => u.team === 0 && u.type === 'teutonic' && !u.dead);
            return { used: used, g: res[0].g, n: us.length, ids: us.map(u => u.id), hired: us.map(u => !!u.hired),
              near: us.map(u => Math.hypot(u.x - b.cx, u.y - b.cy)), hp: us.map(u => [u.hp, u.maxhp]) }; }""", mon["id"])
        check(h["used"] and h["n"] == 1, "the monastery hires one Teutonic Knight")
        check(h["g"] == 815, "it costs exactly 185 gold (1000 -> %d)" % h["g"])
        check(h["hired"] == [True] and h["near"][0] < 12, "he appears next to the army (%.1f tiles) and is marked hired" % h["near"][0])
        check(h["hp"] == [[120, 120]], "he stands at full 120 hp")
        again = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use); return PE_RENC.use(id, 'Hire 1 Teutonic Knight'); }""", mon["id"])
        rows4 = ev("""(id) => { const b = buildings.find(q => q.enc === id && q.use); return PE_RENC.acts(b).map(a => a.l); }""", mon["id"])
        check(again is False and not any("Teutonic" in r for r in rows4), "one per house: the row is gone and a second hire is refused")

        ev("""() => { const k = units.find(u => u.type === 'teutonic' && u.team === 0); const w = w2s(k.x, k.y); zoom = 1.25; camX = w[0]; camY = w[1] - 20; clampCam(); followMute = 9; document.getElementById('toasts').innerHTML = ''; }""")
        p.wait_for_timeout(400); p.screenshot(path=str(out / "teutonic_monastery.png"))

        # ---------------------------------------------------------------- c. fight with those stats
        dmg = ev("""(id) => { const k = units.find(u => u.id === id), t = mkUnit(1, 'swords', k.x, k.y);
            t.hp = t.maxhp = 1000; const h = t.hp; damage(t, uatk(k), 0, k); const d = h - t.hp;
            units.splice(units.indexOf(t), 1); return { d: d, atk: uatk(k) }; }""", h["ids"][0])
        check(dmg["d"] == 12 and dmg["atk"] == 12, "one blow on level ground does exactly 12 (%s)" % dmg)

        fight = ev("""([id, mon]) => { const k = units.find(u => u.id === id), b = buildings.find(q => q.enc === mon && q.use);
            k.x = b.cx; k.y = b.cy; k.path = null; k.order = { type: 'idle' };
            const f = mkUnit(1, 'swords', k.x, k.y); f.maxhp = f.hp = 1000; f.hold = true; f.cd = 1e9; f.order = { type: 'idle' }; f.path = null;
            k.order = { type: 'attack', target: f }; k.path = null; k.nT = 0; k.cd = 0;
            window.__tk = [k.id, f.id]; return { h0: f.hp, d: Math.hypot(f.x - k.x, f.y - k.y) }; }""", [h["ids"][0], mon["id"]])
        ff(120)
        after = ev("""() => { const ids = window.__tk, k = units.find(u => u.id === ids[0]), f = units.find(u => u.id === ids[1]);
            return { hp: f.hp, khp: k.hp, order: k.order.type, dead: !!f.dead }; }""")
        dealt = fight["h0"] - after["hp"]
        check(after["khp"] == 120 and 60 <= dealt <= 84 and dealt % 12 == 0,
              "an ordered fight lands repeated 12-damage blows (%.0f damage in 6 s, knight %s hp)" % (dealt, after["khp"]))

        # ---------------------------------------------------------------- d. the Sassa hook
        load = ev("""() => ({ loaded: !!BANK.soldier_de_sassa, vol: BANK.soldier_de_sassa && BANK.soldier_de_sassa.vol,
            bufs: BANK.soldier_de_sassa ? BANK.soldier_de_sassa.bufs.length : -1, clips: window.PE_AUDIO ? !!window.PE_AUDIO.voice_teutonic : false })""")
        check(load["loaded"] and load["vol"] == 1, "voice_teutonic/soldier_de_sassa is in the bank (vol %s)" % load["vol"])
        seen = ev("""() => { const k = units.find(u => u.type === 'teutonic' && u.team === 0), old = playS, keys = [];
            playS = function (key, v, s) { keys.push(key); return true; };
            voiceT = 0; voice('attack', k); voiceT = 0; playS = old; return keys; }""")
        check(seen == ["soldier_de_sassa"], "an attack order asks for the Sassa line (%s)" % seen)

        p.close()

        # ---------------------------------------------------------------- e. Spanish
        q = new_page(INIT_ES)
        qe = lambda js, arg=None: q.evaluate(js, arg) if arg is not None else q.evaluate(js)
        qe("AGE[0] = 3; res[0].g = 1000; 0")
        m2 = qe("""() => { const l = PE_RENC.list('monastery').filter(x => x.data.station && !x.data.abbey).sort((a, b) => a.d - b.d); return l[0].id; }""")
        qe("""([id, dy]) => { const P = PE_RENC.place(id); PE_ROAM.teleport(P.gx, P.gy + dy); for (let i = 0; i < 12; i++) { time += 0.05; update(0.05); PE_ROAM.tick(); } PE_ROAM.snap(); 0 }""", [m2, 6])
        es = qe("""(id) => { const b = buildings.find(q => q.enc === id && q.use), st = PE_RENC.state(); return { name: DEFS.teutonic.name, rows: PE_RENC.acts(b).map(a => a.l),
            ready: !!(window.PE_TEUTONIC && PE_TEUTONIC.ready), age: AGE[0], min: PE_TEUTONIC.K.minAge, rec: st.rec[id], tk: units.filter(u => u.type === 'teutonic').length }; }""", m2)
        check(es["name"] == "Caballero teutónico", "Spanish unit name: %s" % es["name"])
        check(any(r == "Contratar 1 Caballero teutónico: 185g" for r in es["rows"]), "Spanish monastery row: %s" % es["rows"])
        q.close()

    if errors:
        print("PAGE ERRORS:", errors[:5]); fails.append("page errors")
    else:
        print("PASS no page errors")
    print("\n%s" % ("ALL PASSED" if not fails else "FAILED: %d" % len(fails)))
    for f in fails: print(" -", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
