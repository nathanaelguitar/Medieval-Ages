/* Medieval Ages unit-test harness (plain Node, no dependencies, no browser, no network). docs/UNIT_TESTS.md
 *
 * 1. A tiny test runner: test(name, fn) / knownBug(id, name, fn) / run(). Every assertion goes through `t` (t.ok, t.eq, t.deep, ...) and is counted.
 *    knownBug is a STRICT expected failure: it is green while the bug reproduces (the body throws), and fails the suite the day it stops reproducing
 *    (so whoever fixes the bug flips the tag to a plain test). The child prints one line `__UNIT_RESULT__ {json}` that run_all.cjs aggregates.
 * 2. Loading the game's classic scripts WITHOUT require(): ios/WebGame/*.js sit under a package.json scope that may say "type": "module" (the owner's
 *    ~/package.json does), so require() would treat them as ES modules and they would export nothing. The UMD files (encounters.js, world_decode.js)
 *    are compiled with vm.compileFunction(src, ['module', 'exports', 'require']) in this realm; the browser-global files run in a fresh
 *    vm context (makeContext) whose globals are the fakes of the engine (the prelude is SOURCE evaluated inside the context, so objects created
 *    there have the context's Object.prototype, which save.js's codec checks).
 * 3. The real definitions of index.html (DEFS, KCT, GATHER_RATE, MKT/mktSell, vnoise, grassPick, ...) are extracted by name with a comment- and
 *    string-aware scanner and evaluated in the context, so the code under test runs with the game's own tables.
 * 4. The baked world (world_inline.js) decoded once per process with world_decode.js (node zlib).
 */
'use strict';
var fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert'), zlib = require('zlib');

var ROOT = path.resolve(__dirname, '..', '..');
var GAME = path.join(ROOT, 'ios', 'WebGame');
function gameSrc(file) { return fs.readFileSync(path.join(GAME, file), 'utf8'); }

/* ------------------------------------------------------------------------------------------------ runner */
var R = { file: path.basename(process.argv[1] || 'unit'), asserts: 0, tests: 0, passed: 0, failed: 0, xfail: 0, xpass: 0, fails: [], known: [] };
var queue = [];
function plain(v) { return v === undefined ? undefined : JSON.parse(JSON.stringify(v)); }
var t = {
  ok: function (v, msg) { R.asserts++; assert.ok(v, msg); },
  no: function (v, msg) { R.asserts++; assert.ok(!v, msg); },
  eq: function (a, b, msg) { R.asserts++; assert.strictEqual(a, b, msg); },
  ne: function (a, b, msg) { R.asserts++; assert.notStrictEqual(a, b, msg); },
  deep: function (a, b, msg) { R.asserts++; assert.deepStrictEqual(plain(a), plain(b), msg); },
  notDeep: function (a, b, msg) { R.asserts++; assert.notDeepStrictEqual(plain(a), plain(b), msg); },
  near: function (a, b, eps, msg) { R.asserts++; assert.ok(Math.abs(a - b) <= eps, (msg || 'near') + ': ' + a + ' vs ' + b + ' (eps ' + eps + ')'); },
  ge: function (a, b, msg) { R.asserts++; assert.ok(a >= b, (msg || 'ge') + ': ' + a + ' >= ' + b); },
  gt: function (a, b, msg) { R.asserts++; assert.ok(a > b, (msg || 'gt') + ': ' + a + ' > ' + b); },
  le: function (a, b, msg) { R.asserts++; assert.ok(a <= b, (msg || 'le') + ': ' + a + ' <= ' + b); },
  lt: function (a, b, msg) { R.asserts++; assert.ok(a < b, (msg || 'lt') + ': ' + a + ' < ' + b); },
  none: function (list, msg) { R.asserts++; assert.ok(!list.length, (msg || 'no violations') + ': ' + list.length + ' e.g. ' + JSON.stringify(list.slice(0, 3))); },
  throws: function (fn, re, msg) { R.asserts++; assert.throws(fn, re, msg); },
  doesNotThrow: function (fn, msg) { R.asserts++; assert.doesNotThrow(fn, msg); },
  rejects: async function (p, msg) { R.asserts++; await assert.rejects(p, msg); }
};
/* node's assert, every call counted (for test files written in plain assert style: encounters.test.cjs) */
var cassert = new Proxy(assert, {
  apply: function (target, self, args) { R.asserts++; return target.apply(self, args); },
  get: function (target, k) { var f = target[k]; if (typeof f !== 'function' || k === 'AssertionError') return f; return function () { R.asserts++; return f.apply(target, arguments); }; }
});
function test(name, fn) { queue.push({ name: name, fn: fn, known: null }); }
/* id: the entry in docs/UNIT_TEST_FINDINGS.md */
function knownBug(id, name, fn) { queue.push({ name: 'KNOWN BUG ' + id + ': ' + name, fn: fn, known: id }); }
process.on('unhandledRejection', function (e) { R.failed++; R.fails.push({ name: 'unhandledRejection', err: String(e && e.stack || e) }); });
async function run() {
  var t0 = Date.now();
  for (var i = 0; i < queue.length; i++) {
    var q = queue[i], err = null, a0 = R.asserts, tq = Date.now(); R.tests++;
    try { await q.fn(t); } catch (e) { err = e; }
    if (q.known) {
      if (err) { R.xfail++; R.known.push(q.known); console.log('XFAIL ' + q.name + '  (reproduces: ' + String(err.message || err).split('\n')[0].slice(0, 140) + ')'); }
      else { R.xpass++; R.failed++; R.fails.push({ name: q.name, err: 'UNEXPECTED PASS: the bug no longer reproduces; turn this knownBug into a plain test and close it in docs/UNIT_TEST_FINDINGS.md' }); console.log('XPASS ' + q.name + '  <-- no longer reproduces'); }
    } else if (err) { R.failed++; R.fails.push({ name: q.name, err: String(err && err.stack || err) }); console.log('FAIL  ' + q.name + '\n      ' + String(err && err.message || err).split('\n').join('\n      ')); }
    else { R.passed++; console.log('ok    ' + q.name + '  [' + (R.asserts - a0) + ' asserts, ' + (Date.now() - tq) + ' ms]'); }
  }
  R.ms = Date.now() - t0;
  console.log('__UNIT_RESULT__ ' + JSON.stringify(R));
  process.exitCode = R.failed ? 1 : 0;
}

/* ------------------------------------------------------------------------------------------------ index.html extraction */
var INDEX = null;
function indexSrc() {
  if (INDEX) return INDEX;
  var html = gameSrc('index.html'), best = '', re = /<script>([\s\S]*?)<\/script>/g, m;
  while ((m = re.exec(html))) if (m[1].length > best.length) best = m[1];   /* the one big inline game script */
  return (INDEX = best);
}
/* scan from `start` to the end of one top-level declaration: a function body's closing brace, or the `;` / newline that ends a const at depth 0.
   Strings, template literals and comments are skipped (DEFS has comments with apostrophes). */
function scanDecl(s, start, isFn) {
  var i = start, depth = 0, n = s.length, seenBrace = false;
  while (i < n) {
    var c = s[i], d = s[i + 1];
    if (c === '/' && d === '*') { var e = s.indexOf('*/', i + 2); i = e < 0 ? n : e + 2; continue; }
    if (c === '/' && d === '/') { var e2 = s.indexOf('\n', i); i = e2 < 0 ? n : e2; continue; }
    if (c === '"' || c === "'" || c === '`') { var q = c; i++; while (i < n && s[i] !== q) { if (s[i] === '\\') i++; i++; } i++; continue; }
    if (c === '{' || c === '(' || c === '[') { depth++; if (c === '{') seenBrace = true; i++; continue; }
    if (c === '}' || c === ')' || c === ']') { depth--; i++; if (isFn && depth === 0 && c === '}' && seenBrace) return i; continue; }
    if (!isFn && depth === 0 && (c === ';' || c === '\n')) return i + (c === ';' ? 1 : 0);
    i++;
  }
  throw new Error('unterminated declaration at ' + start);
}
/* the source of the named top-level declarations of the game script, `const`/`let` rewritten to `var` so they are globals of the context */
function fromIndex(names) {
  var s = indexSrc(), out = [];
  names.forEach(function (name) {
    var re = new RegExp('^(?:function ' + name + '\\(|const ' + name + '=|let ' + name + '=)', 'm'), m = re.exec(s);
    if (!m) throw new Error('index.html: no top-level declaration of ' + name);
    var isFn = m[0].charAt(0) === 'f', end = scanDecl(s, m.index + (isFn ? 0 : m[0].length), isFn), code = s.slice(m.index, end);
    if (!isFn) code = 'var ' + code.replace(/^(const|let) /, '');
    out.push(code);
  });
  return out.join('\n');
}

/* ------------------------------------------------------------------------------------------------ fake DOM (canvas + 2D context) */
var DOM_PRELUDE = [
  'function __ctx2d(cv){',
  '  var o={canvas:cv,createImageData:function(w,h){return {width:w,height:h,data:new Uint8ClampedArray(w*h*4)}},',
  '    getImageData:function(x,y,w,h){return {width:w,height:h,data:new Uint8ClampedArray(w*h*4)}},',
  '    createRadialGradient:function(){return {addColorStop:function(){}}},createLinearGradient:function(){return {addColorStop:function(){}}},',
  '    createPattern:function(){return {}},measureText:function(s){return {width:String(s).length*6}}};',
  '  return new Proxy(o,{get:function(t,k){if(k in t)return t[k];return function(){}},set:function(t,k,v){t[k]=v;return true}});',
  '}',
  'function __el(tag){var cls=new Set(),kids=[],ls={},e={tagName:String(tag).toUpperCase(),style:{},dataset:{},children:kids,childNodes:kids,textContent:"",innerHTML:"",hidden:false,width:0,height:0,',
  '  classList:{add:function(c){cls.add(c)},remove:function(c){cls.delete(c)},contains:function(c){return cls.has(c)},toggle:function(c,on){if(on===undefined?!cls.has(c):on)cls.add(c);else cls.delete(c)}},',
  '  appendChild:function(c){kids.push(c);return c},insertBefore:function(c){kids.push(c);return c},removeChild:function(c){var i=kids.indexOf(c);if(i>=0)kids.splice(i,1);return c},remove:function(){},',
  '  setAttribute:function(){},getAttribute:function(){return null},addEventListener:function(n,f){(ls[n]||(ls[n]=[])).push(f)},removeEventListener:function(){},',
  '  querySelector:function(){return __el("div")},querySelectorAll:function(){return []},getBoundingClientRect:function(){return {left:0,top:0,width:100,height:100,right:100,bottom:100}},',
  '  setPointerCapture:function(){},focus:function(){},blur:function(){},click:function(){},',
  '  getContext:function(){return this.__c||(this.__c=__ctx2d(this))}};return e}',
  'var __ids={};',
  'var document={readyState:"complete",hidden:false,head:__el("head"),body:__el("body"),documentElement:__el("html"),',
  '  createElement:function(t){return __el(t)},getElementById:function(id){return __ids[id]||null},querySelector:function(){return null},querySelectorAll:function(){return []},',
  '  addEventListener:function(){},removeEventListener:function(){}};',
  'var location={hash:"",search:"",href:"file:///test",reload:function(){}};',
  'var __ls={};var localStorage={getItem:function(k){return Object.prototype.hasOwnProperty.call(__ls,k)?__ls[k]:null},setItem:function(k,v){__ls[k]=String(v)},removeItem:function(k){delete __ls[k]},clear:function(){__ls={}}};',
  'var performance={now:function(){return Date.now()}};',
  'function addEventListener(){} function removeEventListener(){} function requestAnimationFrame(){return 0} function cancelAnimationFrame(){}',
  'var innerWidth=844, innerHeight=390, devicePixelRatio=1;'
].join('\n');

/* ------------------------------------------------------------------------------------------------ engine fakes (the window.js / home.js / scout.js surface of index.html) */
var ENGINE_PRELUDE = [
  'var TW2=32,TH2=16,TW=64,TH=32;',
  'var tiles=new Uint8Array(MAP*MAP),elev=new Uint8Array(MAP*MAP),grid=new Uint8Array(MAP*MAP),decor=new Uint8Array(MAP*MAP),waterD=new Uint8Array(MAP*MAP),tileCol=new Array(MAP*MAP);',
  'var units=[],buildings=[],resources=[],arrows=[],parts=[],texts=[],stains=[],corpses=[],selection=[],groups=[],sheepSel=[];',
  'var resMap=new Map(),gateAt=new Map(),stakeAt=new Map();',
  'var placing=null,box=null,groundPick=false,garrisonPick=false,selArm=false,T={on:false},FOG=null,uid=1,time=0,started=true,over=false,paused=false,camX=0,camY=0,zoom=1,cw=844,ch=390,ptc=null,etc=null,CAMP=null;',
  /* index.html:let mapRev (the movement caches key on it); the same counter has to exist here, and the
     grid fakes below have to bump it exactly as gridBlock / gateBlock do in the game */
  'var mapRev=0;',
  'var res=[{w:0,f:0,g:0,s:0},{w:0,f:0,g:0,s:0}],popCap=[200,200],AGE=[2,2],level=1,ai={};',
  'var __toasts=[];function toast(m){__toasts.push(String(m))}',
  'function tr(s){var a=arguments;return String(s).replace(/\\{(\\d)\\}/g,function(_,n){return a[+n+1]})}',
  'function rebuildVH(){} function refreshPanel(){} function recalcPop(){} function sfx(){}',
  'function gridBlock(b,on){mapRev++;for(var j=0;j<b.size;j++)for(var i=0;i<b.size;i++){var x=b.tx+i,y=b.ty+j;if(x>=0&&y>=0&&x<MAP&&y<MAP)grid[y*MAP+x]=on?0:1}}',
  'function gateBlock(b,on){mapRev++;gateAt.set(b.ty*MAP+b.tx,b)}',
  'function mkBuilding(team,type,tx,ty,done){var d=DEFS[type]||{size:2,hp:100,hh:10};var b={kind:"bld",id:uid++,team:team,type:type,tx:tx,ty:ty,size:d.size,hh:d.hh,hp:d.hp,maxhp:d.hp,done:!!done,progress:done?1:0,',
  '  paidCost:null,queue:[],garrison:[],gcap:0,rally:null,rallyRes:null,cx:tx+d.size/2,cy:ty+d.size/2,gx:tx+d.size/2,gy:ty+d.size/2,dead:false,amt:type==="farm"?300:undefined};buildings.push(b);gridBlock(b,true);return b}',
  'function mkUnit(team,type,x,y){var d=DEFS[type]||{hp:40};var u={kind:"unit",id:uid++,team:team,type:type,x:x,y:y,hp:d.hp,maxhp:d.hp,order:{type:"idle"},lastTask:null,path:null,pi:0,dx:x,dy:y,lx:x,ly:y,carry:0,nT:0,moving:false,dead:false};units.push(u);return u}',
  'function setGather(u,r){u.lastTask={type:"gather",res:r};u.order={type:"gather",res:r,kind:r.kind==="bld"?"farm":r.kind,ctype:KCT[r.kind]||"f",phase:"go"};u.path=null}',
  'function assignBuild(u,b){u.order={type:"build",b:b};u.lastTask={type:"build",b:b}}',
  'function deplete(r){r.amt=0;r.dead=true}',
  'function completeB(b){b.done=true}',
  'function advanceAge(t){AGE[t]++}',
  'function spawnFrom(b,type){return mkUnit(b.team,type,b.cx+b.size,b.cy)}',
  'function popOf(t){var n=0;units.forEach(function(u){if(u.team===t&&!u.dead)n++});if(window.PE_WINDOW&&PE_WINDOW.state())n+=PE_WINDOW.dormantPop(t).units;return n}',
  'function passable(x,y){return x>=0&&y>=0&&x<MAP&&y<MAP&&grid[y*MAP+x]===1}',
  'function findPath(){return null}',
  'function scr2wS(x,y){return [x,y]} function w2s(x,y){return [(x-y)*TW2,(x+y)*TH2]} function clampCam(){}',
  'function freeTileAround(b){for(var r=1;r<7;r++)for(var j=b.ty-r;j<=b.ty+b.size-1+r;j++)for(var i=b.tx-r;i<=b.tx+b.size-1+r;i++){if(j>b.ty-r&&j<b.ty+b.size-1+r&&i>b.tx-r&&i<b.tx+b.size-1+r)continue;',
  '  if(passable(i,j)&&!units.some(function(u){return Math.abs(u.x-(i+0.5))<0.6&&Math.abs(u.y-(j+0.5))<0.6}))return [i,j]}return [b.tx+b.size,b.ty+b.size]}'
].join('\n');

/* index.html tables and pure helpers the modules read (the REAL definitions) */
var INDEX_NAMES = ['clamp', 'dist2', 'elevAt', 'DEFS', 'KCT', 'DROP_SERVES', 'GATHER_RATE', 'MKT', 'mktSell', 'SIGHT', 'vnoise', 'GRASS', 'DIRT', 'SAND', 'grassPick', 'dirtPick', 'elevBlocked', 'clampElev', 'nearBldRaw', 'rnd', 'openBeside', 'findResByKind', 'sightOf'];

/* a fresh browser-like realm. opts: map (MAP, default 56), engine (default true: the engine fakes + index.html tables), dom (default true),
   hash (location.hash), streams (default true: CompressionStream & co), random ('throw' default | 'allow'), globals ({name: value} set after the preludes) */
function makeContext(opts) {
  opts = opts || {};
  var sb = { console: console, setTimeout: setTimeout, clearTimeout: clearTimeout, setInterval: function () { return 0; }, clearInterval: function () {}, queueMicrotask: queueMicrotask,
    btoa: btoa, atob: atob, TextEncoder: TextEncoder, TextDecoder: TextDecoder, Blob: Blob, Response: Response, structuredClone: structuredClone };
  if (opts.streams !== false) { sb.CompressionStream = CompressionStream; sb.DecompressionStream = DecompressionStream; }
  /* DONT_CONTEXTIFY (Node >= 22.8): the new realm's global is an ordinary object, not an intercepted sandbox. Global lookups (Math, Uint8Array,
     the engine fakes) are then as fast as in a page; a contextified sandbox is 20 to 500 times slower on this hot generator code. */
  var ctx = vm.constants && vm.constants.DONT_CONTEXTIFY ? vm.createContext(vm.constants.DONT_CONTEXTIFY) : vm.createContext({});
  for (var g in sb) ctx[g] = sb[g];
  var pre = 'var self=globalThis, window=globalThis, __PE_TEST__=true; var MAP=' + (opts.map || 56) + ';\n';
  if (opts.dom !== false) pre += DOM_PRELUDE + '\n';
  if (opts.hash) pre += 'location.hash=' + JSON.stringify(opts.hash) + ';\n';
  if (opts.engine !== false) pre += ENGINE_PRELUDE + '\n' + fromIndex(INDEX_NAMES) + '\n';
  vm.runInContext(pre, ctx, { filename: 'harness-prelude.js' });
  if (opts.random !== 'allow') vm.runInContext('Math.random=function(){throw new Error("unseeded Math.random called")};', ctx);
  if (opts.globals) for (var k in opts.globals) ctx[k] = opts.globals[k];
  return ctx;
}
function load(ctx, file) { vm.runInContext(gameSrc(file), ctx, { filename: path.join(GAME, file) }); return ctx; }
function ev(ctx, code) { return vm.runInContext(code, ctx); }

/* UMD modules (encounters.js, world_decode.js) in this realm, whatever the package.json scope says */
function umd(file) {
  var m = { exports: {} }, fn = vm.compileFunction(gameSrc(file), ['module', 'exports', 'require'], { filename: path.join(GAME, file) });
  fn.call(globalThis, m, m.exports, require);
  return m.exports;
}

/* a self-contained classic script (no engine globals: cities.js) compiled in THIS realm with `self` = root: no vm-context global interceptors, about
   2x faster for hot pure code. The script attaches its API to root as it would to window. */
function hostScript(file, root) {
  root = root || {};
  vm.compileFunction(gameSrc(file), ['self'], { filename: path.join(GAME, file) })(root);
  return root;
}

/* ------------------------------------------------------------------------------------------------ the baked world */
var WORLD = null, INLINE = null;
function inlineWorld() {
  if (INLINE) return INLINE;
  var c = vm.createContext(vm.constants && vm.constants.DONT_CONTEXTIFY ? vm.constants.DONT_CONTEXTIFY : {}); vm.runInContext('var window=globalThis;', c); vm.runInContext(gameSrc('world_inline.js'), c, { filename: 'world_inline.js' });
  return (INLINE = JSON.parse(JSON.stringify(c.MA_WORLD)));
}
async function bakedWorld() {
  if (WORLD) return WORLD;
  WORLD = await umd('world_decode.js').fromInline(inlineWorld());
  return WORLD;
}
/* a small synthetic world in the decoder's shape: every cell `fill` (default plains), optional painter(x, y) -> class */
function synthWorld(W, H, o) {
  o = o || {};
  var n = W * H, w = { W: W, H: H, terrain: new Uint8Array(n), elev: new Uint8Array(n), river: new Uint8Array(n), nav: new Uint8Array(n), region: new Uint8Array(n), nodes: o.nodes || [], rivers: o.rivers || [], lakes: [] };
  for (var y = 0; y < H; y++) for (var x = 0; x < W; x++) {
    var i = y * W + x, c = o.paint ? o.paint(x, y) : (o.fill === undefined ? 3 : o.fill); w.terrain[i] = c;
    w.nav[i] = c >= 3 && c <= 6 ? 1 : (c <= 1 ? 2 : 0); w.region[i] = c >= 3 ? 1 : 0;
  }
  w.isWalk = function (cx, cy) { return cx >= 0 && cy >= 0 && cx < W && cy < H && (w.nav[cy * W + cx] & 1) !== 0; };
  return w;
}

module.exports = { t: t, assert: cassert, test: test, knownBug: knownBug, run: run, R: R, makeContext: makeContext, load: load, ev: ev, umd: umd, hostScript: hostScript, fromIndex: fromIndex,
  bakedWorld: bakedWorld, inlineWorld: inlineWorld, synthWorld: synthWorld, gameSrc: gameSrc, plain: plain, ROOT: ROOT, GAME: GAME, vm: vm, zlib: zlib };
