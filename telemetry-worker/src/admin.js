// Private owner dashboard. GET /admin serves the page (no data); POST /admin/data returns the numbers
// only when the x-key header equals the ADMIN_KEY secret. Nothing here is linked from the game.
import { RETENTION_EVENTS } from './events.js';
const RET_LIST = Object.keys(RETENTION_EVENTS).map((e) => "'" + e + "'").join(',');   // constants from events.js, never user input
const Q = {
  daily: "SELECT date(at,'unixepoch') d, COUNT(DISTINCT iid) users, COUNT(DISTINCT CASE WHEN day=0 THEN iid END) fresh FROM events GROUP BY d ORDER BY d DESC LIMIT 21",
  funnel: "SELECT e, COUNT(DISTINCT iid) n FROM events GROUP BY e ORDER BY n DESC",
  plat: "SELECT plat, ver, COUNT(DISTINCT iid) n FROM events GROUP BY plat, ver ORDER BY n DESC LIMIT 12",
  ret: "WITH f AS (SELECT iid, MIN(at) t FROM events GROUP BY iid) SELECT " +
    "(SELECT COUNT(*) FROM f) installs, " +
    "(SELECT COUNT(*) FROM f WHERE t < unixepoch()-172800) c1, " +
    "(SELECT COUNT(DISTINCT e.iid) FROM events e JOIN f USING(iid) WHERE e.day=1 AND f.t < unixepoch()-172800) d1, " +
    "(SELECT COUNT(*) FROM f WHERE t < unixepoch()-691200) c7, " +
    "(SELECT COUNT(DISTINCT e.iid) FROM events e JOIN f USING(iid) WHERE e.day=7 AND f.t < unixepoch()-691200) d7",
  fb: "SELECT datetime(at,'unixepoch') at, plat, ver, rating, tags, msg, src, lv, started, tut FROM feedback ORDER BY at DESC LIMIT 60",
  fbAvg: "SELECT COUNT(*) n, ROUND(AVG(NULLIF(rating,0)),2) avg FROM feedback",
  errs: "SELECT st m, x l, COUNT(*) n, COUNT(DISTINCT iid) users, MAX(datetime(at,'unixepoch')) last FROM events WHERE e='err' GROUP BY st, x ORDER BY n DESC LIMIT 15",
  subs: "SELECT datetime(at,'unixepoch') at, email, plat, lang FROM subscribers ORDER BY at DESC LIMIT 50",
  subN: "SELECT COUNT(*) n FROM subscribers",
  // retention/referral events (docs/TELEMETRY_EVENTS.md): players and counts per event and value
  retEv: "SELECT e, st, x, COUNT(*) n, COUNT(DISTINCT iid) users FROM events WHERE e IN (" + RET_LIST + ") GROUP BY e, st, x ORDER BY e, n DESC",
};
const same = (a, b) => { // constant-time compare
  if (a.length !== b.length) return false;
  let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
};
export async function admin(req, env, path) {
  if (path === '/admin' && req.method === 'GET') return new Response(PAGE, { headers: { 'content-type': 'text/html;charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex' } });
  if (path === '/admin/data' && req.method === 'POST') {
    const k = req.headers.get('x-key') || '';
    if (!env.ADMIN_KEY || !same(k, env.ADMIN_KEY)) return new Response('no', { status: 401 });
    const names = Object.keys(Q);
    const res = await env.DB.batch(names.map((n) => env.DB.prepare(Q[n])));
    const out = {}; names.forEach((n, i) => { out[n] = res[i].results; });
    return new Response(JSON.stringify(out), { headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
  }
  return null;
}
const PAGE = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Medieval Ages stats</title>
<style>:root{--bg:#14110c;--card:#1f1a12;--ink:#efe8d6;--mut:#a89f8a;--gold:#d8b25a;--bad:#e9a08a;--ok:#9fd08a}
@media (prefers-color-scheme:light){:root{--bg:#f6f1e4;--card:#fff;--ink:#2a2418;--mut:#6f6652;--gold:#8a6a14;--bad:#a3341a;--ok:#2f6b1f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.4 system-ui,sans-serif;padding:16px;max-width:1000px;margin:auto}
h1{font-size:20px;color:var(--gold);margin:0 0 12px}h2{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);margin:0 0 8px}
.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:12px}.c{background:var(--card);border-radius:10px;padding:12px;margin-bottom:12px;overflow:auto}.g .c{margin:0}
.big{font-size:28px;font-weight:700}.sm{color:var(--mut);font-size:12px}table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:left;padding:4px 8px 4px 0;vertical-align:top;border-bottom:1px solid rgba(128,128,128,.2)}
.bar{height:8px;background:var(--gold);border-radius:4px;min-width:2px}input,button{font:inherit;padding:8px 10px;border-radius:8px;border:1px solid var(--mut);background:var(--card);color:var(--ink)}button{cursor:pointer}
#err{color:var(--bad)}</style></head><body>
<h1>Medieval Ages: players &amp; feedback</h1>
<div id="gate"><p class="sm">Owner key</p><input id="k" type="password" autocomplete="current-password"> <button id="go">Open</button><p id="err"></p></div>
<div id="app" hidden>
<div class="g" id="kpi"></div>
<div class="c"><h2>First-session funnel (players who reached each step)</h2><div id="fun"></div></div>
<div class="c"><h2>New and active players per day</h2><div id="day"></div></div>
<div class="c"><h2>Retention events (players per event, every defined name)</h2><div id="ret"></div></div>
<div class="c"><h2>Feedback</h2><div id="fbs"></div></div>
<div class="c"><h2>Errors</h2><div id="errs"></div></div>
<div class="c"><h2>Email list</h2><div id="subs"></div></div>
<div class="c"><h2>Platforms &amp; versions</h2><div id="plat"></div></div>
<p class="sm"><button id="re">Refresh</button> &nbsp; <button id="out">Lock</button></p></div>
<script>
window.RET_NAMES=${JSON.stringify(Object.keys(RETENTION_EVENTS))};
const $=id=>document.getElementById(id),esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let key='';try{key=sessionStorage.getItem('k')||''}catch(_){}
const pct=(a,b)=>b?Math.round(100*a/b)+'%':'n/a';
const tbl=(h,rows)=>'<table><tr>'+h.map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';
async function load(){$('err').textContent='';
 const r=await fetch('/admin/data',{method:'POST',headers:{'x-key':key}});
 if(!r.ok){$('gate').hidden=false;$('app').hidden=true;$('err').textContent='Wrong key';try{sessionStorage.removeItem('k')}catch(_){}return}
 try{sessionStorage.setItem('k',key)}catch(_){}
 const d=await r.json();$('gate').hidden=true;$('app').hidden=false;
 const R=d.ret[0]||{},fb=d.fbAvg[0]||{},F=Object.fromEntries(d.funnel.map(x=>[x.e,x.n]));
 $('kpi').innerHTML=[['Players',R.installs||0,'all time'],['Day 1 return',pct(R.d1,R.c1),(R.d1||0)+' of '+(R.c1||0)+' older than 2 days'],['Day 7 return',pct(R.d7,R.c7),(R.d7||0)+' of '+(R.c7||0)+' older than 8 days'],['Rating',fb.avg??'n/a',(fb.n||0)+' feedback notes'],['Emails',d.subN[0].n,'on the list']]
  .map(x=>'<div class="c"><div class="sm">'+x[0]+'</div><div class="big">'+x[1]+'</div><div class="sm">'+x[2]+'</div></div>').join('');
 const steps=[['open','Opened the game'],['first','Saw the first battle'],['order','Gave an order'],['contact','First blow struck'],['camp_end','Finished the battle'],['fb_open','Opened feedback']],top=F.open||1;
 $('fun').innerHTML=steps.map(([e,l])=>{const n=F[e]||0;return '<div style="margin:6px 0"><div class="sm">'+l+' &middot; '+n+' ('+pct(n,top)+')</div><div class="bar" style="width:'+Math.round(100*n/top)+'%"></div></div>'}).join('');
 const mx=Math.max(1,...d.daily.map(x=>x.users));
 $('day').innerHTML=tbl(['Day','Active','New',''],d.daily.map(x=>[x.d,x.users,x.fresh,'<div class="bar" style="width:'+Math.round(100*x.users/mx)+'%"></div>']));
 const RN=window.RET_NAMES,rb={};d.retEv.forEach(x=>{(rb[x.e]=rb[x.e]||[]).push(x)});
 $('ret').innerHTML=tbl(['Event','Players','Events','Values'],RN.map(n=>{const r=rb[n]||[];return [esc(n),r.reduce((a,x)=>Math.max(a,x.users),0),r.reduce((a,x)=>a+x.n,0),esc(r.filter(x=>x.st||x.x).map(x=>[x.st,x.x].filter(Boolean).join('/')+' '+x.n).join(', '))]}));
 $('fbs').innerHTML=d.fb.length?tbl(['When (UTC)','Stars','Reasons','Note','Where'],d.fb.map(x=>[esc(x.at),x.rating||'-',esc((x.tags||'').split('|').join(', ')),esc(x.msg),esc(x.plat+' '+x.ver+' / '+x.src+' / lv'+x.lv)])):'<span class="sm">No feedback yet.</span>';
 $('errs').innerHTML=d.errs.length?tbl(['Message','Line','Times','Players','Last'],d.errs.map(x=>[esc(x.m),esc(x.l),x.n,x.users,esc(x.last)])):'<span class="sm">None.</span>';
 $('subs').innerHTML=d.subs.length?tbl(['When (UTC)','Email','Platform','Language'],d.subs.map(x=>[esc(x.at),esc(x.email),esc(x.plat),esc(x.lang)])):'<span class="sm">Nobody yet.</span>';
 $('plat').innerHTML=tbl(['Platform','Version','Players'],d.plat.map(x=>[esc(x.plat),esc(x.ver),x.n]))}
$('go').onclick=()=>{key=$('k').value;load()};$('k').onkeydown=e=>{if(e.key==='Enter')$('go').click()};$('re').onclick=load;$('out').onclick=()=>{try{sessionStorage.removeItem('k')}catch(_){}location.reload()};
if(key)load();
</script></body></html>`;
