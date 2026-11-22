// Private owner dashboard. GET /admin serves the page (no data); POST /admin/data returns the numbers
// only when the x-key header equals the ADMIN_KEY secret. Nothing here is linked from the game.
import { RETENTION_EVENTS } from './events.js';
import { BUCKETS, ARM_FLAGS } from './v2.js';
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
// Telemetry V2 (docs/TELEMETRY_V2.md): tiny reads of the agg table (a few thousand rows at most), in a separate batch so a database without migrations/0003_v2.sql still gets the v1 dashboard.
const QV2 = {
  v2c: "SELECT k, b, g, SUM(n) n FROM agg WHERE d >= date('now','-30 day') AND k NOT LIKE 'ms.%' AND k <> 'ret' GROUP BY k, b, g ORDER BY n DESC LIMIT 3000",
  v2m: "SELECT k, b, g, SUM(n) n FROM agg WHERE d >= date('now','-90 day') AND k LIKE 'ms.%' GROUP BY k, b, g ORDER BY n DESC LIMIT 3000",
  // cohorts that have a day-0 row (installs seen at launch by v2) and are at least N days old
  v2r: "SELECT r.b b, r.g g, SUM(r.n) ret FROM agg r WHERE r.k='ret' AND r.b IN ('1','3','7','14','30') AND r.d <= date('now','-' || r.b || ' day') AND r.d >= date('now','-60 day') AND r.d IN (SELECT d FROM agg WHERE k='ret' AND b='0') GROUP BY r.b, r.g",
  v2b: "SELECT t.b b, z.g g, SUM(z.n) base FROM (SELECT '1' b UNION SELECT '3' UNION SELECT '7' UNION SELECT '14' UNION SELECT '30') t JOIN agg z ON z.k='ret' AND z.b='0' AND z.d <= date('now','-' || t.b || ' day') AND z.d >= date('now','-60 day') GROUP BY t.b, z.g",
  v2d: "SELECT d, SUM(n) n FROM agg WHERE k='dau' AND d >= date('now','-30 day') GROUP BY d ORDER BY d DESC LIMIT 30",
  v2f: "SELECT e, COUNT(*) n FROM ms WHERE e IN ('order','contact') GROUP BY e",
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
    try { const vn = Object.keys(QV2), vr = await env.DB.batch(vn.map((n) => env.DB.prepare(QV2[n]))); vn.forEach((n, i) => { out[n] = vr[i].results; }); out.v2ok = 1; } catch { out.v2ok = 0; }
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
<div id="v2off" class="c sm" hidden>Telemetry V2 tables are not there yet: run migrations/0003_v2.sql (docs/TELEMETRY_V2.md).</div>
<div class="c"><h2>Onboarding funnel (last 90 days of installs)</h2><div id="v2on"></div></div>
<div class="c"><h2>Retention by install day (cohorts of the last 60 days)</h2><div id="v2ret"></div></div>
<div class="c"><h2>Sessions (last 30 days)</h2><div id="v2ses"></div></div>
<div class="c"><h2>Performance by platform and device class</h2><div id="v2perf"></div></div>
<div class="c"><h2>Open world funnel and age-up times</h2><div id="v2ow"></div></div>
<div class="c"><h2>5-minute economy snapshot (medians)</h2><div id="v2eco"></div></div>
<div class="c"><h2>Feature usage at the 5-minute mark</h2><div id="v2use"></div></div>
<div class="c"><h2>Flag arms (flags: ${ARM_FLAGS.join(', ')})</h2><div id="v2arm"></div></div>
<div class="c"><h2>Retention events (players per event, every defined name)</h2><div id="ret"></div></div>
<div class="c"><h2>Feedback</h2><div id="fbs"></div></div>
<div class="c"><h2>Errors</h2><div id="errs"></div></div>
<div class="c"><h2>Email list</h2><div id="subs"></div></div>
<div class="c"><h2>Platforms &amp; versions</h2><div id="plat"></div></div>
<p class="sm"><button id="re">Refresh</button> &nbsp; <button id="out">Lock</button></p></div>
<script>
window.RET_NAMES=${JSON.stringify(Object.keys(RETENTION_EVENTS))};window.BUCKETS=${JSON.stringify(BUCKETS)};
const $=id=>document.getElementById(id),esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let key='';try{key=sessionStorage.getItem('k')||''}catch(_){}
const pct=(a,b)=>b?Math.round(100*a/b)+'%':'n/a';
const tbl=(h,rows)=>'<table><tr>'+h.map(x=>'<th>'+x+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>';

/* ---- Telemetry V2 cards (no template-literal syntax in here: this whole script is one JS template string) ---- */
function v2(d){
 $('v2off').hidden=!!d.v2ok; if(!d.v2ok)return;
 const BK=window.BUCKETS,C=d.v2c||[],M=d.v2m||[];
 const sum=(rows,f)=>rows.filter(f||(()=>true)).reduce((a,x)=>a+x.n,0);
 const pk=(rows,k)=>rows.filter(x=>x.k===k);
 const comp=(rows,k,i,gf)=>{const o={};pk(rows,k).filter(x=>!gf||gf(x.g)).forEach(x=>{const v=String(x.b).split('.')[i];o[v]=(o[v]||0)+x.n});return o};
 const lab=(bk,i)=>(BK[bk]&&BK[bk][+i]!==undefined)?BK[bk][+i]:i;
 const med=(o,bk)=>{const ks=Object.keys(o).sort((a,b)=>(+a)-(+b)),t=ks.reduce((a,k)=>a+o[k],0);if(!t)return 'n/a';let c=0;for(const k of ks){c+=o[k];if(c*2>=t)return lab(bk,k)}return 'n/a'};
 const share=(o,pred)=>{const t=Object.values(o).reduce((a,b)=>a+b,0),y=Object.keys(o).filter(pred).reduce((a,k)=>a+o[k],0);return pct(y,t)};
 const dist=(o,bk,order)=>{const ks=(order||Object.keys(o).sort((a,b)=>(+a)-(+b))),t=ks.reduce((a,k)=>a+(o[k]||0),0)||1;return ks.map(k=>'<div class="sm">'+esc(lab(bk,k))+' &middot; '+(o[k]||0)+' ('+pct(o[k]||0,t)+')</div><div class="bar" style="width:'+Math.round(100*(o[k]||0)/t)+'%"></div>').join('')};
 const msN=(k)=>sum(pk(M,k));
 // onboarding
 const top=Math.max(msN('ms.act'),msN('ms.wtap'),1);
 const steps=[['First tap or key','ms.act'],['First match finished','ms.match'],['Tapped World','ms.wtap'],['Picked a civ','ms.wciv'],['Started the world','ms.wstart'],['Played 5 world minutes','ms.5min']];
 const tutq=comp(C,'tutq',0,0);
 $('v2on').innerHTML=steps.map(s=>{const n=msN(s[1]);return '<div class="sm">'+s[0]+' &middot; '+n+' ('+pct(n,top)+' of the first row)</div><div class="bar" style="width:'+Math.round(100*n/top)+'%"></div>'}).join('')+
  '<h2 style="margin-top:12px">Time to first tap</h2>'+dist(comp(M,'ms.act',0),'tt')+
  '<h2 style="margin-top:12px">First match duration by mode</h2>'+tbl(['Mode','Matches','Median duration'],['camp','skirm','tut'].map(m=>{const o={};pk(M,'ms.match').filter(x=>x.b.split('.')[0]===m).forEach(x=>{const v=x.b.split('.')[1];o[v]=(o[v]||0)+x.n});return [m,Object.values(o).reduce((a,b)=>a+b,0),med(o,'dur')]}))+
  '<h2 style="margin-top:12px">Tutorial step the app was left on (backgrounded)</h2>'+(Object.keys(tutq).length?dist(tutq,'step'):'<span class="sm">None yet.</span>');
 // retention
 const base={},ret={};(d.v2b||[]).forEach(x=>{base[x.b]=(base[x.b]||0)+x.base});(d.v2r||[]).forEach(x=>{ret[x.b]=(ret[x.b]||0)+x.ret});
 $('v2ret').innerHTML=tbl(['Day','Returned','Cohort size','Rate'],['1','3','7','14','30'].map(n=>['D'+n,ret[n]||0,base[n]||0,pct(ret[n]||0,base[n]||0)]));
 // sessions
 const sd=comp(C,'sess',0),bm=comp(C,'sess',1),dau=sum(C,x=>x.k==='dau'),ns=sum(pk(C,'sess'));
 $('v2ses').innerHTML='<div class="sm">Sessions per active player-day: '+(dau?(ns/dau).toFixed(2):'n/a')+' &middot; spans ended while a match was running: '+pct(bm['1']||0,ns)+' &middot; median span '+med(sd,'dur')+'</div>'+dist(sd,'dur')+
  '<h2 style="margin-top:12px">Active players per day</h2>'+tbl(['Day','Players'],(d.v2d||[]).slice(0,14).map(x=>[x.d,x.n]));
 // perf
 const pg={};pk(C,'perf').forEach(x=>{(pg[x.g]=pg[x.g]||[]).push(x)});
 const eg={};pk(C,'env').forEach(x=>{const p=x.g;(eg[p]=eg[p]||[]).push(x)});
 $('v2perf').innerHTML=Object.keys(pg).length?tbl(['Platform.class','Samples','Median frame','Median p95 frame','Long frames 6+','Memory warning'],Object.keys(pg).sort().map(g=>{const r=pg[g],c=(i)=>{const o={};r.forEach(x=>{const v=x.b.split('.')[i];o[v]=(o[v]||0)+x.n});return o};
   return [esc(g),sum(r),med(c(0),'ft'),med(c(1),'ft'),share(c(2),k=>+k>=2),share(c(3),k=>k==='1')]}))+
  '<h2 style="margin-top:12px">Load time, asset failures, OS and screen by platform</h2>'+tbl(['Platform','Samples','Median load','Any asset failure','Top OS','Top screen'],Object.keys(eg).sort().map(g=>{const r=eg[g],c=(i)=>{const o={};r.forEach(x=>{const v=x.b.split('.')[i];o[v]=(o[v]||0)+x.n});return o};
   const top=o=>{const k=Object.keys(o).sort((a,b)=>o[b]-o[a])[0];return k===undefined?'n/a':k};return [esc(g),sum(r),med(c(0),'ld'),share(c(1),k=>+k>0),esc(lab('os',top(c(2)))),esc(lab('sc',top(c(3))))]})):'<span class="sm">No samples yet.</span>';
 // open world
 const ow=[['World tapped','ms.wtap'],['Civ picked','ms.wciv'],['World started','ms.wstart'],['5 minutes played','ms.5min'],['Castle Age','ms.age.castle'],['Imperial Age','ms.age.imperial'],['First raid warning','ms.raidw'],['First raid outcome','ms.raido'],['Enemy town found','ms.town.found'],['Attacked a town','ms.town.attacked'],['Plundered a town','ms.town.plundered'],['Subjugated a town','ms.town.subjugated'],['Monastery built','ms.monk.monastery'],['Monk trained','ms.monk.monk'],['Army at 10 min','ms.army.10'],['Army at 20 min','ms.army.20'],['Army at 40 min','ms.army.40'],['First defeat','ms.defeat']];
 const wtop=Math.max(msN('ms.wtap'),1);
 const civs={};pk(M,'ms.wstart').forEach(x=>{civs[x.b]=(civs[x.b]||0)+x.n});
 const ends={};pk(C,'end').forEach(x=>{const p=x.b.split('.');if(p[0]==='world')ends[p[1]]=(ends[p[1]]||0)+x.n});
 const ageD=k=>{const o={};pk(M,k).forEach(x=>{o[x.b]=(o[x.b]||0)+x.n});return o};
 $('v2ow').innerHTML=tbl(['Step','Players','Of those who tapped World'],ow.map(s=>{const n=msN(s[1]);return [s[0],n,pct(n,wtop)]}))+
  '<h2 style="margin-top:12px">Civ the world was started with</h2>'+tbl(['Civ','Worlds'],Object.keys(civs).sort((a,b)=>civs[b]-civs[a]).map(k=>[esc(k),civs[k]]))+
  '<h2 style="margin-top:12px">Minutes to Castle Age</h2>'+dist(ageD('ms.age.castle'),'mins')+'<h2 style="margin-top:12px">Minutes to Imperial Age</h2>'+dist(ageD('ms.age.imperial'),'mins')+
  '<h2 style="margin-top:12px">How a world ended</h2>'+(Object.keys(ends).length?tbl(['Reason','Times'],Object.keys(ends).map(k=>[esc(k),ends[k]])):'<span class="sm">None yet.</span>');
 // economy medians and usage by mode
 const modes=['camp','skirm','world'];
 $('v2eco').innerHTML=tbl(['Mode','Snapshots','Population','Buildings','Resources'],modes.map(m=>{const r=pk(C,'snap.eco').filter(x=>x.g===m),c=i=>{const o={};r.forEach(x=>{const v=x.b.split('.')[i];o[v]=(o[v]||0)+x.n});return o};return [m,sum(r),med(c(0),'pop'),med(c(1),'bld'),med(c(2),'rs')]}));
 $('v2use').innerHTML=tbl(['Mode','Snapshots','Queue','Repeat','Attack sheet','Map','Diplomacy','Keys or both','Sound on'],modes.map(m=>{const r=pk(C,'snap.use').filter(x=>x.g===m),n=sum(r),bit=i=>sum(r,x=>x.b.split('.')[0][i]==='1');
  return [m,n,pct(bit(0),n),pct(bit(1),n),pct(bit(2),n),pct(bit(3),n),pct(bit(4),n),pct(sum(r,x=>x.b.split('.')[1]!=='ptr'),n),pct(sum(r,x=>x.b.split('.')[2]==='on'),n)]}));
 // flag arms: the arm is the 0/1 string after the first dot of dau.g, and the whole g of milestones and returns
 const arms={};
 pk(C,'dau').forEach(x=>{const a=String(x.g).split('.').slice(1).join('.');(arms[a]=arms[a]||{days:0,base:{},ret:{},ms:{}}).days+=x.n});
 (d.v2b||[]).forEach(x=>{(arms[x.g]=arms[x.g]||{days:0,base:{},ret:{},ms:{}}).base[x.b]=x.base});(d.v2r||[]).forEach(x=>{(arms[x.g]=arms[x.g]||{days:0,base:{},ret:{},ms:{}}).ret[x.b]=x.ret});
 M.forEach(x=>{(arms[x.g]=arms[x.g]||{days:0,base:{},ret:{},ms:{}}).ms[x.k]=(arms[x.g].ms[x.k]||0)+x.n});
 const FL='${ARM_FLAGS.join(',')}'.split(',');
 $('v2arm').innerHTML=tbl(['Arm','Flags on','Player-days','D1','D7','Started a world','Castle Age'],Object.keys(arms).sort().map(a=>{const v=arms[a],on=FL.filter((f,i)=>a[i]==='1').join(', ')||'none',st=v.ms['ms.wstart']||0,tp=v.ms['ms.wtap']||1;
  return [esc(a||'(none)'),esc(on),v.days,pct(v.ret['1']||0,v.base['1']||0),pct(v.ret['7']||0,v.base['7']||0),st+' ('+pct(st,tp)+' of tappers)',(v.ms['ms.age.castle']||0)]}));
}
async function load(){$('err').textContent='';
 const r=await fetch('/admin/data',{method:'POST',headers:{'x-key':key}});
 if(!r.ok){$('gate').hidden=false;$('app').hidden=true;$('err').textContent='Wrong key';try{sessionStorage.removeItem('k')}catch(_){}return}
 try{sessionStorage.setItem('k',key)}catch(_){}
 const d=await r.json();$('gate').hidden=true;$('app').hidden=false;
 const R=d.ret[0]||{},fb=d.fbAvg[0]||{},F=Object.fromEntries(d.funnel.map(x=>[x.e,x.n]));(d.v2f||[]).forEach(x=>{F[x.e]=Math.max(F[x.e]||0,x.n)});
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
 $('plat').innerHTML=tbl(['Platform','Version','Players'],d.plat.map(x=>[esc(x.plat),esc(x.ver),x.n]));
 try{v2(d)}catch(e){$('v2off').hidden=false;$('v2off').textContent='V2 cards failed: '+e.message}}
$('go').onclick=()=>{key=$('k').value;load()};$('k').onkeydown=e=>{if(e.key==='Enter')$('go').click()};$('re').onclick=load;$('out').onclick=()=>{try{sessionStorage.removeItem('k')}catch(_){}location.reload()};
if(key)load();
</script></body></html>`;
