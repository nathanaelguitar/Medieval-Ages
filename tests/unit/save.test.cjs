/* save.js: SaveV1 serialize / validate / hydrate round trip, checksum tamper detection, corrupt input, versions, the localStorage slots,
   pack/unpack (gzip + base64), the byte-plane codec. A small skirmish world is built inside the context (entities made there, so the codec's
   prototype check sees ordinary objects). */
'use strict';
var H = require('./harness.cjs'), test = H.test;

var WORLD = [
  'var TEAM_CIV = ["sco", "eng"], TEAM_COL = ["#2f6fd0", "#c4372d"], CIV_NAME = { sco: "Scots", eng: "English", fra: "French", spa: "Castilians" }, LEVELS = [{ name: "Easy", res: 1, wave: 1 }, { name: "Normal", res: 1, wave: 1 }, { name: "Hard", res: 1, wave: 1 }];',
  'var LV = LEVELS[0], myCiv = "sco", foeCiv = "eng", OE_VERSION = "test";',
  'function setCivs(a, b) { TEAM_CIV[0] = a; TEAM_CIV[1] = b; myCiv = a; foeCiv = b; } function setPaused(p) { paused = p; } function $() { return document.createElement("div"); }',
  'function fogInit() { FOG = { n: MAP, exp: new Uint8Array(MAP * MAP) }; } function fogUpdate() {}',
  'for (var i = 0; i < MAP * MAP; i++) { var x = i % MAP, y = (i / MAP) | 0; tiles[i] = (x + y * 3) % 17 === 0 ? 1 : (x > 50 ? 2 : 0); tileCol[i] = tiles[i] === 2 ? "#3c6ea0" : GRASS[(x * 7 + y) % 7]; elev[i] = (x > 20 && x < 24 && y > 20 && y < 24) ? 1 : 0; decor[i] = (x * y) % 9 === 0 ? 2 : 0; waterD[i] = tiles[i] === 2 ? 120 : 0; grid[i] = tiles[i] === 2 ? 0 : 1; }',
  'tileCol[5] = undefined;',
  'var tc = mkBuilding(0, "tc", 10, 40, true), hs = mkBuilding(0, "house", 15, 40, false); hs.progress = 0.25; var etc2 = mkBuilding(1, "tc", 40, 10, true); tc.queue = [{ type: "vill", t: 3.5, total: 12, _w: 99 }];',
  'var tree = { kind: "tree", tx: 30, ty: 30, gx: 30.5, gy: 30.5, amt: 100, dead: false }, boar = { kind: "boar", tx: 33, ty: 33, gx: 33.5, gy: 33.5, amt: 300, amt0: 300, dead: false, animal: true, hp: 60, maxhp: 60 }; resources.push(tree, boar); resMap.set(30 * MAP + 30, tree);',
  'var v1 = mkUnit(0, "vill", 12.5, 44.5), v2 = mkUnit(0, "vill", 13.5, 44.5), sw = mkUnit(1, "swords", 38.5, 14.5), gone = mkUnit(1, "archer", 30, 30);',
  'v1.order = { type: "gather", res: tree, kind: "tree", ctype: "w", phase: "go" }; v1.lastTask = { type: "gather", res: tree }; v1.path = [[13, 44], [14, 43]];',
  'v2.order = { type: "build", b: hs }; sw.order = { type: "attack", target: v1 }; sw.foe = gone; gone.dead = true; units = units.filter(function (u) { return !u.dead; });',
  'v1.carry = NaN; v2.stuckIn = Infinity; sw.fleeT = -Infinity;',
  'arrows.push({ kind: "arrow", x: 20, y: 20, px: 19, py: 19, tx: 25, ty: 25, target: v2, src: sw, dmg: 4, team: 1, life: 1, hit: new Set([v1]) });',
  'selection = [v1, tc]; groups[1] = [v1, v2]; res[0] = { w: 100, f: 200, g: 50, s: 10 }; time = 321.5; uid = 99; ptc = tc; etc = etc2;'
].join('\n');
function setup(o) {
  var c = H.makeContext(Object.assign({ map: 56 }, o || {}));
  H.load(c, 'save.js'); H.ev(c, WORLD);
  return c;
}
function snapOf(c) { var s = H.ev(c, 'PE_SAVE.serialize()'); if (!s) throw new Error('serialize refused: ' + H.ev(c, 'PE_SAVE.lastReason')); return JSON.parse(JSON.stringify(s)); }
function reCheck(c, snap) { var copy = Object.assign({}, snap); delete copy.check; snap.check = H.ev(c, 'PE_SAVE._test.fnv')(JSON.stringify(copy)); return snap; }
function val(c, snap) { c.__s = snap; return H.ev(c, 'PE_SAVE.validate(__s)'); }

test('serialize -> JSON -> validate: a skirmish snapshot is valid plain JSON with references as ids', function (t) {
  var c = setup(), s = snapOf(c);
  t.eq(s.v, 1); t.eq(s.kind, 'skirmish'); t.eq(s.meta.map, 56); t.eq(s.meta.time, 321.5); t.eq(s.meta.uid, 99); t.deep(s.meta.civ, ['sco', 'eng']);
  t.eq(val(c, s), null, 'valid');
  var v1 = s.units.filter(function (u) { return u.type === 'vill'; })[0];
  t.deep(v1.order.res, { '@r': 0 }, 'resource reference by index'); t.deep(s.units.filter(function (u) { return u.type === 'swords'; })[0].order.target, { '@u': v1.id }, 'unit reference by id');
  t.deep(v1.carry, { '@f': 'nan' }, 'NaN tagged'); t.eq(s.ghosts.length, 1, 'the dead archer is a ghost'); t.eq(s.ghosts[0].dead, true);
  t.deep(s.arrows[0].hit, { '@s': [{ '@u': v1.id }] }, 'a Set of references'); t.eq(s.buildings[0].queue[0]._w, undefined, '_ caches dropped');
  t.eq(s.ui.selection.length, 2); t.deep(s.ui.groups['1'], [v1.id, s.units[1].id]);
});

test('hydrate round trip: serialize -> hydrate -> serialize gives the same world (bar the save time and checksum)', function (t) {
  var c = setup(), s1 = snapOf(c); c.__s = s1;
  var r = H.ev(c, 'PE_SAVE.hydrate(__s)'); t.eq(r.ok, true, r.reason); t.eq(r.units, 3); t.eq(r.buildings, 3); t.eq(r.arrows, 1);
  var s2 = snapOf(c);
  [s1, s2].forEach(function (s) { delete s.meta.savedAt; delete s.check; });
  t.deep(s2, s1);
  t.eq(H.ev(c, 'units[0].order.res === resources[0]'), true, 'references are live objects again'); t.eq(H.ev(c, 'arrows[0].hit instanceof Set'), true);
  t.eq(H.ev(c, 'Number.isNaN(units[0].carry)'), true); t.eq(H.ev(c, 'units[1].stuckIn'), Infinity); t.eq(H.ev(c, 'paused'), true, 'loads paused');
});

test('checksum: any tampering is detected (a field, a byte plane, the check itself, a missing check)', function (t) {
  var c = setup(), s = snapOf(c);
  function tamper(fn) { var x = JSON.parse(JSON.stringify(s)); fn(x); return val(c, x); }
  t.eq(tamper(function (x) { x.units[0].hp = 9999; }), 'checksum mismatch (corrupt save)');
  t.eq(tamper(function (x) { x.meta.res[0].g = 1e6; }), 'checksum mismatch (corrupt save)');
  t.eq(tamper(function (x) { x.terrain.tiles.d = x.terrain.tiles.d.replace(/^./, x.terrain.tiles.d[0] === 'A' ? 'B' : 'A'); }), 'checksum mismatch (corrupt save)');
  t.eq(tamper(function (x) { x.check = '0'; }), 'checksum mismatch (corrupt save)');
  t.eq(tamper(function (x) { delete x.check; }), 'checksum mismatch (corrupt save)');
  t.eq(tamper(function (x) { x.units.reverse(); }), 'checksum mismatch (corrupt save)', 'order matters');
});

test('garbage never throws: non-objects, arrays, empty objects, truncated JSON, wrong shapes all give a reason string', function (t) {
  var c = setup(), s = snapOf(c), str = JSON.stringify(s);
  [null, undefined, 0, 'save', [], [s], true].forEach(function (g) { var r; t.doesNotThrow(function () { r = val(c, g); }); t.eq(typeof r, 'string'); });
  t.eq(val(c, {}), 'unsupported save version undefined (this build reads 1)');
  for (var cut = 1; cut < str.length; cut = Math.ceil(cut * 1.9)) { var bad = false; try { JSON.parse(str.slice(0, cut)); } catch (e) { bad = true; } t.ok(bad, 'truncated JSON at ' + cut + ' does not parse'); }
  /* a well-formed snapshot with broken internals (checksum recomputed so validation reaches them) */
  function broken(fn) { var x = JSON.parse(str); fn(x); reCheck(c, x); var r; t.doesNotThrow(function () { r = val(c, x); }); return r; }
  t.ok(/dangling unit/.test(broken(function (x) { x.units[2].order.target = { '@u': 12345 }; })));
  t.ok(/unknown tag/.test(broken(function (x) { x.units[0].order = { '@zz': 1 }; })));
  t.ok(/stray tag/.test(broken(function (x) { x.units[0].order = { '@u': 1, other: 2 }; })));
  t.ok(/bad byte plane/.test(broken(function (x) { x.terrain.elev.n = 7; })));
  t.ok(/bad rle|rle length|bad byte plane/.test(broken(function (x) { x.terrain.tiles = { n: 3136, e: 'rle', d: 'AAA=' }; })));
  t.ok(/duplicate or bad id/.test(broken(function (x) { x.units[1].id = x.units[0].id; })));
  t.ok(/off the map/.test(broken(function (x) { x.buildings[0].tx = 55; })));
  t.eq(broken(function (x) { x.meta.uid = 2; }), 'id counter is behind the entities');
  t.eq(broken(function (x) { x.meta.civ = ['sco', 'zulu']; }), 'unknown civ');
  t.ok(/nesting too deep/.test(broken(function (x) { var o = {}, cur = o; for (var i = 0; i < 60; i++) { cur.a = {}; cur = cur.a; } x.units[0].order = o; })));
  t.ok(/missing units/.test(broken(function (x) { delete x.units; })));
});

test('unknown fields are tolerated (kept), versions and kinds are refused with a clear reason, map size must match', function (t) {
  var c = setup(), s = snapOf(c);
  var u = JSON.parse(JSON.stringify(s)); u.futureField = { a: 1 }; u.units[0].zzz = 5; reCheck(c, u); t.eq(val(c, u), null, 'extra fields are fine');
  var v2 = JSON.parse(JSON.stringify(s)); v2.v = 2; reCheck(c, v2); t.eq(val(c, v2), 'unsupported save version 2 (this build reads 1)');
  var v0 = JSON.parse(JSON.stringify(s)); v0.v = '1'; t.eq(val(c, v0), 'unsupported save version 1 (this build reads 1)', 'a string version is not 1');
  var k = JSON.parse(JSON.stringify(s)); k.kind = 'campaign'; reCheck(c, k); t.eq(val(c, k), 'unsupported save kind campaign');
  var m = JSON.parse(JSON.stringify(s)); m.meta.map = 96; reCheck(c, m); t.eq(val(c, m), 'map size mismatch (96 vs 56)');
  var c96 = setup({ map: 96 }); t.eq(val(c96, s), 'map size mismatch (56 vs 96)', 'a 56 save never loads in a 96 window');
});

test('serialize refuses outside a running skirmish: not started, over, a campaign, the tutorial', function (t) {
  [['started = false', 'the match has not started'], ['over = true', 'the match is over'], ['CAMP = { id: 1 }', 'campaign missions are not saveable in SaveV1'], ['T.on = true', 'the tutorial is running']].forEach(function (q) {
    var c = setup(); H.ev(c, q[0]); t.eq(H.ev(c, 'PE_SAVE.serialize()'), null); t.eq(H.ev(c, 'PE_SAVE.lastReason'), q[1]);
  });
});

test('a failed hydrate rolls back: the world is exactly as before', function (t) {
  var c = setup(), s = snapOf(c), before = snapOf(c);
  s.units[0].order = { '@u': 424242 }; reCheck(c, s); c.__s = s;
  var r = H.ev(c, 'PE_SAVE.hydrate(__s, { skipValidate: true })'); t.eq(r.ok, false); t.ok(/dangling unit/.test(r.reason));
  var after = snapOf(c); delete before.meta.savedAt; delete after.meta.savedAt; delete before.check; delete after.check;
  t.deep(after, before, 'rolled back'); t.eq(H.ev(c, 'typeof Math.random'), 'function'); t.throws(function () { H.ev(c, 'Math.random()'); }, /unseeded/, 'the real Math.random is back');
});

test('localStorage slots: autosave keeps the last good save as :prev; a corrupt or truncated slot falls back to it; never throws', function (t) {
  var c = setup();
  t.eq(H.ev(c, 'PE_SAVE.has()'), false); t.eq(H.ev(c, 'PE_SAVE.load()'), null);
  var a1 = H.ev(c, 'PE_SAVE.autosave()'); t.eq(a1.ok, true); t.gt(a1.bytes, 1000);
  H.ev(c, 'time = 400'); t.eq(H.ev(c, 'PE_SAVE.autosave()').ok, true);
  t.eq(H.ev(c, 'PE_SAVE.load().meta.time'), 400); t.deep(H.ev(c, 'PE_SAVE.summary()'), { civ: 'sco', foe: 'eng', age: 2, mins: 6, units: 2, savedAt: H.ev(c, 'PE_SAVE.load().meta.savedAt'), level: 1 });
  H.ev(c, 'localStorage.setItem("pe_save_v1", localStorage.getItem("pe_save_v1").slice(0, 5000))');
  var l; t.doesNotThrow(function () { l = H.ev(c, 'PE_SAVE.load()'); }); t.eq(l.meta.time, 321.5, 'truncated slot: the previous good save');
  H.ev(c, 'localStorage.setItem("pe_save_v1:prev", "{\\"v\\":1}")'); t.eq(H.ev(c, 'PE_SAVE.load()'), null, 'both bad: null');
  H.ev(c, 'PE_SAVE.autosave("s1")'); t.eq(H.ev(c, 'PE_SAVE.has("s1")'), true); H.ev(c, 'PE_SAVE.clear("s1")'); t.eq(H.ev(c, 'PE_SAVE.has("s1")'), false);
  /* quota: the new save does not fit: the previous one stays */
  H.ev(c, 'PE_SAVE.autosave("q"); var __set = localStorage.setItem; localStorage.setItem = function (k, v) { if (String(v).length > 1000) { var e = new Error("full"); e.name = "QuotaExceededError"; throw e; } __set(k, v); }; time = 999;');
  var q = H.ev(c, 'PE_SAVE.autosave("q")'); t.eq(q.ok, false); t.ok(/quota/.test(q.reason)); H.ev(c, 'localStorage.setItem = __set');
  t.eq(H.ev(c, 'PE_SAVE.load("q").meta.time'), 400, 'the previous save survived');
  H.ev(c, 'localStorage = undefined'); t.eq(H.ev(c, 'PE_SAVE.autosave().ok'), false); t.eq(H.ev(c, 'PE_SAVE.load()'), null); t.eq(H.ev(c, 'PE_SAVE.has()'), false);
});

test('byte planes: RLE round trips every size and pattern; runs cap at 255; packBytes picks the smaller encoding', function (t) {
  var c = setup(), X = H.ev(c, 'PE_SAVE._test');
  [0, 1, 2, 3, 254, 255, 256, 257, 510, 511, 512, 3136, 9216, 70001].forEach(function (n) {
    [function () { return 7; }, function (i) { return i & 1; }, function (i) { return (i * 2654435761 >>> 24) & 255; }, function (i) { return (i >> 9) & 3; }].forEach(function (f, k) {
      var u = new Uint8Array(n); for (var i = 0; i < n; i++) u[i] = f(i);
      var r = X.rle(u); for (var j = 0; j < r.length; j += 2) if (r[j] < 1 || r[j] > 255) throw new Error('run out of range');
      t.deep(Array.from(X.unrle(r, n)), Array.from(u), 'rle ' + n + ' pattern ' + k);
      var p = X.packBytes(u); t.deep(Array.from(X.unpackBytes(JSON.parse(JSON.stringify(p)), n)), Array.from(u), 'plane ' + n + '/' + k);
      if (n > 600 && k === 0) t.eq(p.e, 'rle'); if (n > 600 && k === 2) t.eq(p.e, 'raw');
    });
  });
  t.throws(function () { X.unrle([1], 1); }, /bad rle length/); t.throws(function () { X.unrle([0, 5], 0); }, /bad rle run/);
  t.throws(function () { X.unrle([3, 1], 2); }, /bad rle run/); t.throws(function () { X.unrle([1, 1], 2); }, /rle length mismatch/);
  t.throws(function () { X.unpackBytes({ n: 4, e: 'raw', d: 'AAAA' }, 4); }, /bad byte plane encoding/); t.throws(function () { X.unpackBytes(null, 4); }, /bad byte plane/);
  t.eq(X.fnv(''), '811c9dc5', 'FNV-1a offset basis'); t.eq(X.fnv('a'), 'e40c292c', 'FNV-1a of "a"');
});

test('pack / unpack (gzip + base64): round trips snapshots and odd-sized payloads; prefixes z: with CompressionStream, j: without', async function (t) {
  var c = setup(), P = H.ev(c, 'PE_SAVE'), s = snapOf(c);
  var z = await P.pack(s); t.eq(z.slice(0, 2), 'z:'); t.deep(await P.unpack(z), s);
  t.lt(z.length, JSON.stringify(s).length, 'gzip makes it smaller');
  for (var n of [0, 1, 2, 3, 4, 5, 0x5fff, 0x6000, 0x6001, 100003]) {
    var o = { s: 'x'.repeat(n), b: Array.from({ length: n % 97 }, function (_, i) { return i * 31 % 256; }) };
    t.deep(await P.unpack(await P.pack(o)), o, 'payload ' + n);
  }
  var c2 = setup({ streams: false }), P2 = H.ev(c2, 'PE_SAVE'), j = await P2.pack(s);
  t.eq(j.slice(0, 2), 'j:'); t.deep(await P2.unpack(j), s); await t.rejects(P2.unpack(z), 'z: without DecompressionStream');
  await t.rejects(P.unpack(42)); await t.rejects(P.unpack('q:abc'));
});

/* F8 (fixed): before the fix unpack was documented async, but malformed input throws synchronously (JSON.parse / atob run before any promise exists), so
   `PE_SAVE.unpack(s).catch(...)` does not catch it. Not wired to anything yet (Phase 2 upload). */
test('F8: unpack of malformed text returns a rejected promise instead of throwing', async function (t) {
  var c = setup(), P = H.ev(c, 'PE_SAVE'), p1, p2;
  t.doesNotThrow(function () { p1 = P.unpack('j:{bad'); }); t.doesNotThrow(function () { p2 = P.unpack('z:!!not base64!!'); });
  await t.rejects(p1); await t.rejects(p2);
});

test('a truncated gzip payload rejects (no hang)', async function (t) {
  var c = setup(), P = H.ev(c, 'PE_SAVE'), z = await P.pack({ a: 'medieval'.repeat(400) }), r = catchUnhandled();
  await t.rejects(P.unpack('z:' + z.slice(2, 2 + Math.floor((z.length - 2) / 8) * 4)));
  await r.done();
});
/* the writer side of the DecompressionStream is not awaited, so a corrupt payload ALSO leaves an unhandled rejection behind (a console error in the
   WebView; it would end a Node process). Same function as F8. */
function catchUnhandled() {
  var keep = process.listeners('unhandledRejection'), n = 0, h = function () { n++; };
  process.removeAllListeners('unhandledRejection'); process.on('unhandledRejection', h);
  /* poll (up to 3 s, the Mac can be under heavy load) for the stray rejection instead of a fixed sleep, then put the harness listener back */
  return { done: async function () { for (var w = 0; w < 300 && !n; w++) await new Promise(function (r) { setTimeout(r, 10); }); if (n) await new Promise(function (r) { setTimeout(r, 100); }); process.removeListener('unhandledRejection', h); keep.forEach(function (f) { process.on('unhandledRejection', f); }); return n; } };
}
test('F8: unpack of a truncated gzip payload leaves no unhandled promise rejection behind', async function (t) {
  var c = setup(), P = H.ev(c, 'PE_SAVE'), z = await P.pack({ a: 'medieval'.repeat(400) }), r = catchUnhandled();
  try { await P.unpack('z:' + z.slice(2, 2 + Math.floor((z.length - 2) / 8) * 4)); } catch (_) {}
  t.eq(await r.done(), 0, 'unhandled rejections');
});

H.run();
