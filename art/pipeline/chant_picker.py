#!/usr/bin/env python3
"""Build the chant picker page (one HTML file, MP3 loops embedded as data URIs).

    python3 chant_picker.py art/source/chant picker.html
"""
import base64
import json
import sys
from pathlib import Path

CLIPS = [
    dict(id="a_monks_unison", group="Monastery chant", title="Unison in the nave",
         text="Salve, Regina, mater misericordiae",
         about="Six monks in unison, slow, big stone church. The plain default for walking up to any monastery."),
    dict(id="b_drone_unison", group="Monastery chant", title="Drone and unison",
         text="Kyrie eleison, Christe eleison",
         about="Four voices over a low three-part drone. Fuller and more solemn; the drone keeps the loop from feeling empty."),
    dict(id="c_muffled_far", group="Monastery chant", title="Heard through the walls",
         text="Salve, Regina (far)",
         about="The same kind of chant from outside: dark, mono, distant, with the level slowly breathing. For the approach, before you are close."),
    dict(id="d_christ_erstanden", group="Teutonic monastery", title="Christ ist erstanden",
         text="Crist ist erstanden von der marter alle",
         about="Seven men in unison, Middle High German. The Order sang it after Kaunas (1362) and before Grunwald (1410)."),
    dict(id="e_te_deum", group="Teutonic monastery", title="Te Deum laudamus",
         text="Te Deum laudamus: te Dominum confitemur",
         about="Six men on a recitation formula, monastery interior. For a Teutonic army arriving at a monastery."),
]


def main(src, out):
    src = Path(src)
    data = []
    for c in CLIPS:
        f = src / f"{c['id']}_loop.mp3"
        if not f.exists():
            continue
        c = dict(c)
        c["mp3"] = "data:audio/mpeg;base64," + base64.b64encode(f.read_bytes()).decode()
        data.append(c)
    html = TEMPLATE.replace("/*CLIPS*/", json.dumps(data))
    Path(out).write_text(html)
    print(out, round(len(html) / 1e6, 2), "MB")


TEMPLATE = r"""<title>Monastery Chant Picker</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,600;1,500&family=Inter:wght@400;600&display=swap">
<style>
/* layout: a single reading column; one card per clip, controls under the words being sung */
:root{--bg:#e8e9e4;--panel:#f3f4f0;--fg:#1c2220;--mute:#59625e;--line:#c9ccc4;--accent:#2f6656;--accent-fg:#f3f4f0;--warn:#8a5a14;
--display:"Cormorant Garamond","Iowan Old Style",Georgia,serif;--body:"Inter",system-ui,sans-serif}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#131817;--panel:#1b2220;--fg:#e4e8e3;--mute:#98a39d;--line:#2d3633;--accent:#7fb8a5;--accent-fg:#10201b;--warn:#d9a95a;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#131817;--panel:#1b2220;--fg:#e4e8e3;--mute:#98a39d;--line:#2d3633;--accent:#7fb8a5;--accent-fg:#10201b;--warn:#d9a95a;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font:16px/1.55 var(--body);padding-block:28px 56px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}
main{max-width:720px;margin:0 auto;display:flex;flex-direction:column;gap:20px}
h1{font:600 2.2rem/1.1 var(--display);margin:0;text-wrap:balance}
h2{font:600 .78rem/1 var(--body);letter-spacing:.12em;text-transform:uppercase;color:var(--mute);margin:14px 0 0}
p{margin:0}.lede{color:var(--mute);max-width:60ch}
.card{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:18px;display:flex;flex-direction:column;gap:12px;min-width:0}
.card h3{font:600 1.5rem/1.15 var(--display);margin:0}
.sung{font:italic 1.05rem/1.4 var(--display);color:var(--mute)}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
button{font:inherit;font-size:.9rem;border:1px solid var(--line);background:transparent;color:var(--fg);padding:9px 14px;border-radius:4px;cursor:pointer;min-height:40px}
button:hover{border-color:var(--accent)}button:focus-visible,textarea:focus-visible,input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
button.play{background:var(--accent);color:var(--accent-fg);border-color:var(--accent);min-width:104px}
button[aria-pressed="true"]:not(.play){background:var(--accent);color:var(--accent-fg);border-color:var(--accent)}
.vol{display:flex;align-items:center;gap:10px;flex:1 1 220px;min-width:0;font-size:.85rem;color:var(--mute)}
.vol input{flex:1;min-width:0;accent-color:var(--accent)}
textarea{width:100%;min-height:64px;box-sizing:border-box;font:inherit;font-size:.92rem;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:4px;padding:8px 10px;resize:vertical}
.note{font-size:.85rem;color:var(--mute);max-width:62ch}.note b{color:var(--warn);font-weight:600}
.out{white-space:pre-wrap;font:.82rem/1.5 ui-monospace,Menlo,monospace;background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:12px;min-height:3em}
.meta{font-size:.8rem;color:var(--mute)}
</style>
<main>
<header>
<h1>Monastery Chant Picker</h1>
<p class="lede">Five candidate loops for the monasteries. Each plays on a loop; the distance slider turns it down the way the game would as you walk away. Mark what you want to keep, jot notes, then copy your picks and send them back.</p>
</header>
<p class="note">Everything here is synthesised from scratch for the game, so there is no recording to license. The melodies are public domain. Loudness is matched at -23 LUFS, so the slider is the only thing changing the volume. Use headphones, the church reverb is long.</p>
<div id="cards"></div>
<section class="card">
<h3>Your picks</h3>
<textarea id="general" placeholder="Overall notes: too long, too slow, which monks for which civ, anything missing..." aria-label="Overall notes"></textarea>
<div class="row"><button id="copy">Copy my picks</button><span class="meta" id="copied"></span></div>
<div class="out" id="summary" aria-live="polite"></div>
</section>
</main>
<script>
const CLIPS=/*CLIPS*/;
const ls={get(k){try{return localStorage.getItem(k)}catch(e){return null}},set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
let ctx=null,current=null;const buffers={};
function b64ToBuf(uri){const s=atob(uri.split(',')[1]);const u=new Uint8Array(s.length);for(let i=0;i<s.length;i++)u[i]=s.charCodeAt(i);return u.buffer}
async function ensure(c){if(!ctx)ctx=new (window.AudioContext||window.webkitAudioContext)();if(ctx.state==='suspended')await ctx.resume();
 if(!buffers[c.id])buffers[c.id]=await ctx.decodeAudioData(b64ToBuf(c.mp3));return buffers[c.id]}
function stop(){if(!current)return;const {src,gain,ui}=current;const t=ctx.currentTime;gain.gain.cancelScheduledValues(t);gain.gain.setValueAtTime(gain.gain.value,t);gain.gain.linearRampToValueAtTime(0,t+0.4);src.stop(t+0.45);ui.play.textContent='Play loop';ui.play.setAttribute('aria-pressed','false');current=null}
async function play(c,ui,fade){stop();const buf=await ensure(c);const src=ctx.createBufferSource();src.buffer=buf;src.loop=true;
 const gain=ctx.createGain();const lvl=Math.pow(+ui.vol.value/100,2);const t=ctx.currentTime;
 gain.gain.setValueAtTime(0,t);gain.gain.linearRampToValueAtTime(lvl,t+(fade?1.5:0.15));
 src.connect(gain).connect(ctx.destination);src.start();current={src,gain,ui,c};
 ui.play.textContent='Stop';ui.play.setAttribute('aria-pressed','true');
 if(fade){const stopAt=Math.min(buf.duration-1.5,12);gain.gain.setValueAtTime(lvl,t+stopAt);gain.gain.linearRampToValueAtTime(0,t+stopAt+1.5);src.stop(t+stopAt+1.6);src.onended=()=>{if(current&&current.src===src){current=null;ui.play.textContent='Play loop';ui.play.setAttribute('aria-pressed','false')}}}}
const picks=JSON.parse(ls.get('chant-picks')||'{}');const notes=JSON.parse(ls.get('chant-notes')||'{}');
function save(){ls.set('chant-picks',JSON.stringify(picks));ls.set('chant-notes',JSON.stringify(notes));summary()}
function summary(){const lines=[];for(const c of CLIPS){const p=picks[c.id]||'-';const n=(notes[c.id]||'').trim();lines.push(c.title+' ('+c.id+'): '+p+(n?' | '+n:''))}
 const g=(document.getElementById('general').value||'').trim();if(g)lines.push('Overall: '+g);document.getElementById('summary').textContent=lines.join('\n')}
const root=document.getElementById('cards');let lastGroup='';
for(const c of CLIPS){
 if(c.group!==lastGroup){const h=document.createElement('h2');h.textContent=c.group;root.appendChild(h);lastGroup=c.group}
 const el=document.createElement('article');el.className='card';
 el.innerHTML=`<h3></h3><p class="sung"></p><p class="note"></p>
 <div class="row"><button class="play" aria-pressed="false">Play loop</button><button class="fade">Fade in/out</button>
 <label class="vol">Near<input type="range" min="5" max="100" value="70" aria-label="Distance"><span>Close</span></label></div>
 <div class="row picks" role="group" aria-label="Verdict"></div><textarea placeholder="Notes on this one" aria-label="Notes"></textarea>`;
 el.querySelector('h3').textContent=c.title;el.querySelector('.sung').textContent=c.text;el.querySelector('.note').textContent=c.about;
 const ui={play:el.querySelector('.play'),vol:el.querySelector('input[type=range]')};
 const label=el.querySelector('.vol span');
 ui.vol.addEventListener('input',()=>{label.textContent=+ui.vol.value>66?'Close':+ui.vol.value>33?'Mid':'Far';if(current&&current.ui===ui)current.gain.gain.setTargetAtTime(Math.pow(+ui.vol.value/100,2),ctx.currentTime,0.05)});
 ui.play.addEventListener('click',()=>{if(current&&current.ui===ui)stop();else play(c,ui,false).catch(e=>{ui.play.textContent='Cannot play'})});
 el.querySelector('.fade').addEventListener('click',()=>play(c,ui,true).catch(()=>{}));
 const pr=el.querySelector('.picks');
 for(const v of ['Use','Maybe','No']){const b=document.createElement('button');b.textContent=v;b.setAttribute('aria-pressed',picks[c.id]===v?'true':'false');
  b.addEventListener('click',()=>{picks[c.id]=picks[c.id]===v?'':v;pr.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',picks[c.id]===x.textContent?'true':'false'));save()});pr.appendChild(b)}
 const ta=el.querySelector('textarea');ta.value=notes[c.id]||'';ta.addEventListener('input',()=>{notes[c.id]=ta.value;save()});
 root.appendChild(el)}
const gen=document.getElementById('general');gen.value=ls.get('chant-general')||'';gen.addEventListener('input',()=>{ls.set('chant-general',gen.value);summary()});
document.getElementById('copy').addEventListener('click',async()=>{const t=document.getElementById('summary').textContent;const m=document.getElementById('copied');
 try{await navigator.clipboard.writeText(t);m.textContent='Copied'}catch(e){const r=document.createRange();r.selectNodeContents(document.getElementById('summary'));const s=getSelection();s.removeAllRanges();s.addRange(r);m.textContent='Selected, press copy'}});
summary();
</script>
"""

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
