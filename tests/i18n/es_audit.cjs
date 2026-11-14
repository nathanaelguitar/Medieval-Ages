// Spanish coverage audit for Medieval Ages. Walks index.html and campaign_hyw.js (acorn AST) and the static HTML, collecting every English
// string the game can ask the ES table for: UI strings, toasts, tutorial and hint captions, hotkey card, unit names and, for every mission,
// the name / date / place / history / aftermath / goal / briefing paragraphs / objectives / optional objectives / live status lines /
// end reasons / event banners / commander names. Then reports any that are missing from window.ES (lang_es.js). Zero expected.
// Usage:  NODE_PATH=/usr/share/nodejs node es_audit.cjs [path/to/ios/WebGame]      (needs acorn + acorn-walk)
const acorn=require('acorn'),walk=require('acorn-walk'),fs=require('fs');
const W=(process.argv[2]&&!process.argv[2].startsWith('--')?process.argv[2]:__dirname+'/../../ios/WebGame').replace(/\/?$/,'/');
const K=new Map(); // key -> Set(source tags)
let CUR='';
const add=(k,tag)=>{tag=CUR+':'+tag;if(typeof k!=='string')return;k=k.replace(/\u0001/g,'#');if(!/[A-Za-z]{2}/.test(k))return;if(!K.has(k))K.set(k,new Set());K.get(k).add(tag)};
const N='\u0001';
// variants(node): all string shapes an expression can take; dynamic parts -> N
function V(n){
 if(!n)return[N];
 switch(n.type){
  case'Literal':return[typeof n.value==='string'?n.value:(typeof n.value==='number'?N:String(n.value))];
  case'TemplateLiteral':{let out=[''];for(let i=0;i<n.quasis.length;i++){out=out.flatMap(o=>[o+n.quasis[i].value.cooked]);if(i<n.expressions.length){const v=V(n.expressions[i]);out=out.flatMap(o=>v.map(x=>o+x))}}return out}
  case'BinaryExpression':if(n.operator==='+'){const a=V(n.left),b=V(n.right);return a.flatMap(x=>b.map(y=>x+y))}return[N];
  case'ConditionalExpression':return[...V(n.consequent),...V(n.alternate)];
  case'LogicalExpression':return[...V(n.left),...V(n.right)];
  case'ParenthesizedExpression':return V(n.expression);
  case'CallExpression':{ // holdFor(90) etc -> numeric; mmss -> clock; others dynamic
   return[N]}
  default:return[N]}}
const strs=(n,tag)=>{ // all literal strings inside a subtree
 walk.full(n,x=>{if(x.type==='Literal'&&typeof x.value==='string')add(x.value,tag);if(x.type==='TemplateElement')add(x.value.cooked,tag)})};
const num=(s)=>{let i=0;return s.replace(/\u0001|\d+(?::\d\d)?/g,()=>'{'+(i++)+'}')};
function scriptsOf(f){const s=fs.readFileSync(W+f,'utf8');if(f.endsWith('.js'))return[{src:s}];const out=[];const re=/<script>([\s\S]*?)<\/script>/g;let m;while(m=re.exec(s))out.push({src:m[1]});return out}
const TIMED=[['for 90 seconds',['for 7 seconds']],['for six minutes',['for 7 minutes','for 7 min 7 s']],['within ten minutes',['within 7 minutes','within 7 min 7 s']],['midsummer: 12 minutes',['midsummer: 7 minutes','midsummer: 7 min 7 s']],['nightfall: 15 minutes',['nightfall: 7 minutes','nightfall: 7 min 7 s']],['30 Scots must fall',['7 Scots must fall']],['30 English soldiers must fall',['7 English soldiers must fall']]];
function objKeys(o,tag){let hit=false;for(const[p,rep]of TIMED)if(o.includes(p)){hit=true;for(const r of rep)add(num(o.replace(p,r)),tag+':timed')}if(!hit)add(o,tag)}
const fnStack=[];
for(const f of ['index.html','campaign_hyw.js']){
 CUR=f==='index.html'?'I':'H';
 for(const sc of scriptsOf(f)){
  const ast=acorn.parse(sc.src,{ecmaVersion:2022,allowReturnOutsideFunction:true});
  walk.ancestor(ast,{
   CallExpression(n,st,anc){const c=n.callee;if(c.type!=='Identifier')return;
    if(['tr','toast','notice','campNote','campPhase'].includes(c.name)){const a=c.name==='campPhase'?n.arguments[1]:n.arguments[0];if(!a)return;
      for(const v of V(a)){if(v.includes(N)&&c.name!=='tr'&&!/[A-Za-z]{3}/.test(v.replace(/\u0001/g,'')))continue;if(v===N||v==='')continue;add(v,c.name)}}
    if(c.name==='trx'&&n.arguments[1])for(const v of V(n.arguments[1]))add(v,'trx');
    if(c.name==='trn'){}
    if(c.name==='viaTC'){for(const i of[0,2])if(n.arguments[i])V(n.arguments[i]).forEach(v=>add(v,'hint/tut'))}
    if(['campHero','campLeader'].includes(c.name)&&n.arguments[1]&&n.arguments[1].type==='Literal')add(n.arguments[1].value,'heroname')},
   AssignmentExpression(n){if(n.left.type==='MemberExpression'&&n.left.property.name==='name'){V(n.right).forEach(v=>{if(!v.includes(N))add(v,'name=')})}},
   Property(n,st,anc){const k=n.key.name||n.key.value;if(typeof k!=='string')return;
    const inFn=anc.filter(a=>a.type==='Property'&&(a.key.name==='status'||a.key.name==='optional'||a.key.name==='check')).map(a=>a.key.name);
    if(k==='name'&&n.value.type==='Literal'&&anc.some(a=>a.type==='VariableDeclarator'&&a.id.name==='DEFS'))add(n.value.value,'defname');
    if((k==='archerName'||k==='swordsName')&&n.value.type==='ArrayExpression')n.value.elements.forEach(e=>add(e.value,'defname'));
    if(['name','date','place','hist','after','goal'].includes(k)&&n.value.type==='Literal'&&typeof n.value.value==='string'&&anc.some(a=>a.type==='ArrayExpression'))add(n.value.value,'mission:'+k);
    if((k==='brief')&&n.value.type==='ArrayExpression')n.value.elements.forEach(e=>V(e).forEach(v=>add(v,'brief')));
    if((k==='obj'||k==='opt')&&n.value.type==='ArrayExpression')n.value.elements.forEach(e=>V(e).forEach(v=>objKeys(v,k)));
    if((k==='t'||k==='dt')&&!inFn.length){const tmp=[];walk.full(n.value,x=>{if(x.type==='Literal'&&typeof x.value==='string'&&/\s/.test(x.value)&&x.value.length>10)tmp.push(x.value)});tmp.forEach(v=>add(v,'hint/tut'))}
    if((k==='l'||k==='s')&&anc.some(a=>a.type==='FunctionDeclaration'&&a.id&&a.id.name==='refreshPanel'))V(n.value).forEach(v=>{if(!v.includes(N)&&/[A-Za-z]{2}/.test(v))add(v,k==='s'?'act-short':'act')});
    if((k==='note'||k==='str')&&n.value.type==='Literal'&&typeof n.value.value==='string'&&n.value.value.length>3)add(n.value.value,'note');
    if(k==='str'&&n.value.type==='CallExpression'){}
    if(k==='s'&&inFn.length){V(n.value).forEach(v=>add(num(v),'status'))}
   },
   ReturnStatement(n,st,anc){ // check(): return[bool,'text']
    const p=anc.find(a=>a.type==='Property'&&a.key.name==='check');if(!p)return;
    if(n.argument&&n.argument.type==='ArrayExpression'&&n.argument.elements[1])V(n.argument.elements[1]).forEach(v=>add(num(v),'checkreason'))},
   VariableDeclarator(n){if(n.id.name==='KEYMAP')strs(n.init,'keymap')}
  });
  // check() reasons appear as return[...] inside arrow bodies as well: catch top-level arrays [true|false,'str']
  walk.full(ast,n=>{if(n.type==='ArrayExpression'&&n.elements.length===2&&n.elements[0]&&n.elements[0].type==='Literal'&&typeof n.elements[0].value==='boolean'&&n.elements[1]&&(n.elements[1].type==='Literal'||n.elements[1].type==='TemplateLiteral'))V(n.elements[1]).forEach(v=>add(num(v),'checkreason'))});
 }}
// optional(): objects {s:'..',ok:..} inside optional functions are covered by Property s with inFn
// FB tags
CUR='I';add('Intro too long','tag');add('Too slow to start','tag');add('Confusing','tag');add('Too hard','tag');add('Too easy','tag');add('Boring','tag');add('Bugs or crashes','tag');add('Looks off','tag');
// static HTML
CUR='I';{const html=fs.readFileSync(W+'index.html','utf8').replace(/<script[\s\S]*?<\/script>/g,'').replace(/<style[\s\S]*?<\/style>/g,'');
 const body=html.slice(html.indexOf('<body'));
 body.replace(/>([^<>]+)</g,(m,t)=>{t=t.replace(/&middot;/g,'·').replace(/&#10003;/g,'✓').replace(/&#8634;/g,'↺').replace(/&#8635;/g,'↻').replace(/&amp;/g,'&').trim();if(t)add(t,'html');return m});
 body.replace(/\b(aria-label|placeholder|title|alt)="([^"]*)"/g,(m,a,v)=>{add(v.replace(/&amp;/g,'&'),'html-'+a);return m})}
const EXTRA=['Delete {0}','Cancel {0}','Confirm Delete {0}','Confirm Cancel {0}','Delete','Cancel','Confirm Delete','Confirm Cancel','tap','click','commander','the Black Prince','King John II'];
for(const e of EXTRA)add(e,'I:extra');
for(const bad of ['Confirm # {0}','Confirm #','Group # · # set','Group # cleared','Group # · #','Your #','Your # is taken!','The enemy # is taken!'])K.delete(bad);   // composed at run time, covered by the {0} forms
// load the table
global.window={};new Function('window',fs.readFileSync(W+'lang_es.js','utf8'))(global.window);
const ES=global.window.ES||{};
let miss=0,total=0;const missing=[];
for(const[k,s]of K){total++;const tags=[...s].join(',');
  const isShort=/act-short/.test(tags);
  if(ES[k]||(isShort&&ES['btn::'+k]))continue;
  miss++;missing.push([tags,k])}
const used=new Set([...K.keys()].flatMap(k=>[k,'btn::'+k]));
const stale=Object.keys(ES).filter(k=>!used.has(k));
console.log('keys the game can ask for:',total,'| in ES:',Object.keys(ES).length,'| missing:',miss,'| ES entries nothing asks for:',stale.length);
for(const[t,k]of missing)console.log('MISSING ['+t+'] '+k);
if(process.argv.includes('--stale'))for(const k of stale)console.log('UNUSED '+k);
process.exit(miss?1:0);
