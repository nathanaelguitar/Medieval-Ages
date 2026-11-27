#!/usr/bin/env node
/* spawnFrom (index.html): a soldier trained with no rally flag marches to its side's biggest company (the army's standard).
 * In single-player LT is 0 and the spawn's team is 0, so the guard reads exactly as it did before the 2026-11-27 MP desync fix
 * (`MPON()` is false, `mainCompany(b.team)` gets the team `mainCompany(LT)` got, and the two rnd draws are the same two).
 * In multiplayer LT is the LOCAL seat, so the old `b.team===LT` gate moved the host's fresh soldier and left the peer's idle at
 * the same turn: a relay desync at turn 302. The regression checks below run the real spawnFrom/companies/mainCompany out of
 * index.html with the seat on either side. */
'use strict';
var H = require('./harness.cjs'), t = H.t, test = H.test;

function setup(mp, lt) {
  var c = H.makeContext({ map: 56, engine: false, dom: false, random: 'allow' });
  /* the real MPON definition, lifted from the game script: the test must not restate it */
  var m = /MPON=(\(\)=>!!\(window\.PE_MP&&PE_MP\.on\))/.exec(H.gameSrc('index.html'));
  if (!m) throw new Error('index.html: MPON definition not found');
  H.ev(c, [
    'var MAP=56, units=[], resources=[], __paths=[], __gathers=[], __draws=0, __id=100;',
    'var window=globalThis; window.PE_MP={on:' + (mp ? 'true' : 'false') + '};',
    'var LT=' + (lt || 0) + ';',
    'var DEFS={swords:{hp:40},archer:{hp:24},vill:{hp:25},ram:{hp:100},monk:{hp:30},treb:{hp:80,engine:true}};',
    'var KCT={tree:"w",gold:"g",berry:"f"};',
    'var __rnd=Math.random; Math.random=function(){__draws++;return __rnd()};',
    H.fromIndex(['dist2', 'rnd', 'isEngine', 'companies', 'mainCompany', 'spawnFrom']),
    'var MPON=' + m[1] + ';',
    'function mkUnit(team,type,x,y){var u={kind:"unit",id:++__id,team:team,type:type,x:x,y:y,order:{type:"idle"},path:null};units.push(u);return u}',
    'function freeTileAround(b){return [b.tx,b.ty]}',
    'function setPath(u,x,y){u.path=[[x,y]];__paths.push([u.team,u.type,x,y])}',
    'function setGather(u,r){__gathers.push([u.team,r.kind])}'
  ].join('\n'));
  return c;
}
function soldier(c, team, x, y) { return H.ev(c, 'mkUnit(' + team + ',"swords",' + x + ',' + y + ')'); }
function barracks(c, team) { return H.ev(c, '({kind:"bld",id:900+' + team + ',team:' + team + ',type:"barracks",tx:8,ty:8,size:3,cx:9.5,cy:9.5,rally:null,rallyRes:null})'); }
/* spawn one soldier from the barracks and return it: the last unit in the list */
function spawn(c, team, type) { H.ev(c, 'spawnFrom(' + JSON.stringify(barracks(c, team)) + ',"' + (type || 'swords') + '")'); return H.ev(c, 'units[units.length-1]'); }

test('the gate is MPON()||b.team===LT with the spawned unit\'s own team: no seat-local mainCompany in spawnFrom', function (t) {
  var src = H.gameSrc('index.html');
  t.ok(/else if\(MPON\(\)\|\|b\.team===LT\)\{const g=mainCompany\(b\.team,u\);/.test(src), 'the fixed guard is in place');
  t.ok(!/mainCompany\(LT,u\)/.test(src), 'nothing in index.html still asks mainCompany for the local seat at spawn');
});

test('single-player (PE_MP.on false, LT 0): a fresh soldier with no rally still marches to its company', function (t) {
  var c = setup(false, 0);
  t.eq(H.ev(c, 'MPON()'), false);
  soldier(c, 0, 20, 20); soldier(c, 0, 20.6, 20); soldier(c, 0, 21, 20);
  var u = spawn(c, 0);
  t.eq(u.order.type, 'move'); t.ok(u.path && u.path.length === 1, 'a path was set');
  t.near(u.path[0][0], 20, 0.8); t.near(u.path[0][1], 20, 0.8);
  t.eq(H.ev(c, '__draws'), 2, 'two rnd draws, the scatter around the standard (one per axis)');
});

test('single-player: the enemy side is still untouched (b.team===LT alone used to gate this, and it still would)', function (t) {
  var c = setup(false, 0);
  soldier(c, 1, 40, 40); soldier(c, 1, 40.6, 40);
  var u = spawn(c, 1);
  t.eq(u.order.type, 'idle'); t.ok(!u.path, 'no march for a side that is not the local seat in single-player');
});

test('multiplayer, guest seat (LT 1): a soldier trained on the HOST\'s barracks marches too -- the turn-302 desync', function (t) {
  var c = setup(true, 1);
  t.eq(H.ev(c, 'MPON()'), true);
  soldier(c, 0, 20, 20); soldier(c, 0, 20.6, 20); soldier(c, 0, 21, 20);
  var u = spawn(c, 0);
  t.eq(u.order.type, 'move'); t.ok(u.path, 'the peer now runs the same branch the host ran');
  t.near(u.path[0][0], 20, 0.8); t.near(u.path[0][1], 20, 0.8);
  t.eq(H.ev(c, '__draws'), 2, 'the same two draws on both seats, so the lockstep hash cannot split here');
});

test('multiplayer: each side\'s fresh soldier goes to its OWN company, not to the local seat\'s', function (t) {
  var c = setup(true, 1);
  soldier(c, 0, 20, 20); soldier(c, 0, 20.6, 20); soldier(c, 0, 21, 20);
  soldier(c, 1, 40, 40); soldier(c, 1, 40.6, 40);
  var mine = spawn(c, 1);
  t.near(mine.path[0][0], 40, 0.8); t.near(mine.path[0][1], 40, 0.8);
  var theirs = spawn(c, 0);
  t.near(theirs.path[0][0], 20, 0.8); t.near(theirs.path[0][1], 20, 0.8);
});

test('no company: a fresh soldier stays where it spawned, in single-player and in multiplayer', function (t) {
  [setup(false, 0), setup(true, 1)].forEach(function (c) {
    var u = spawn(c, 0);
    t.eq(u.order.type, 'idle'); t.ok(!u.path); t.eq(H.ev(c, '__draws'), 0, 'no draws without a standard');
  });
});

test('villagers are untouched: with no rally they gather the nearest resource and never march to the army', function (t) {
  [setup(false, 0), setup(true, 1)].forEach(function (c) {
    H.ev(c, 'resources.push({kind:"tree",gx:12,gy:12,amt:100}); resources.push({kind:"gold",gx:30,gy:30,amt:100})');
    soldier(c, 0, 20, 20);
    var v = spawn(c, 0, 'vill');
    t.eq(v.order.type, 'idle'); t.ok(!v.path, 'no march');
    t.deep(H.ev(c, '__gathers'), [[0, 'tree']], 'gathers the tree beside the barracks');
  });
});

H.run();
