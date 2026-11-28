#!/usr/bin/env node
/* PE_MP.fingerprint (mp.js): the lobby handshake value must be a pure function of the build's content, not of when a page happens to
 * fingerprint it. Some DEFS rows are registered from a zero-delay timer (viking.js loads before DEFS is declared): with the timer not
 * yet fired the table has 63 keys and fp be66f3ad, with it fired 67 keys and fp f350ac8b. Windows / engines that run the timer after the
 * lobby opens then refuse a same-build match ("Your game versions differ"). fingerprint() settles root.PE_CONTENT first. */
'use strict';
var fs = require('fs'), path = require('path');
var H = require('./harness.cjs'), t = H.t, test = H.test;

function mk(defs, hooks) {
  var c = H.makeContext({ engine: false, dom: false, globals: { DEFS: defs, PE_CONTENT: hooks || [] } });
  H.load(c, 'mp.js');
  H.ev(c, 'PE_MP.info = { version: 1 }');
  return c;
}
function fp(c) { return H.ev(c, 'PE_MP.fingerprint()'); }

test('same table -> same value in two fresh contexts, independent of insertion order and of repeat calls', function (t) {
  var a = mk({ vill: {}, tc: {}, knight: {} }), b = mk({ knight: {}, vill: {}, tc: {} });
  t.eq(fp(a), fp(b)); t.eq(fp(a), fp(a)); t.ok(/^[0-9a-f]{1,8}$/.test(fp(a)), 'lowercase hex');
});

test('deferred rows are settled before hashing: a pending registrar lands in the same value as an already complete table', function (t) {
  var full = mk({ vill: {}, tc: {}, vaxe: {}, berserker: {}, varangian: {}, normanknight: {} });
  var runs = 0, base = { vill: {}, tc: {} };
  var pending = mk(base, [function () { runs++; base.vaxe = {}; base.berserker = {}; base.varangian = {}; base.normanknight = {}; }]);
  t.eq(fp(pending), fp(full), 'the settled 67-key table hashes like the 67-key table');
  t.eq(runs, 1); t.eq(fp(pending), fp(full)); t.eq(runs, 2, 'the hook runs on every call and stays idempotent');
  t.ne(fp(mk({ vill: {}, tc: {}})), fp(full), 'a table the hook never fills is a genuine mismatch');
});

test('a throwing registrar cannot stop the fingerprint', function (t) {
  var c = mk({ a: {}, b: {} }, [function () { throw new Error('bad registrar'); }, function () { c.DEFS.c = {}; }]);
  t.eq(fp(c), fp(mk({ a: {}, b: {}, c: {} })));
});

test('genuine mismatch still changes the value: key set, mp-core version, app version', function (t) {
  var a = mk({ a: {}, b: {} });
  t.ne(fp(a), fp(mk({ a: {}, b: {}, c: {} })), 'one added def');
  t.ne(fp(a), fp(mk({ a: {} })), 'one removed def');
  var v = mk({ a: {}, b: {} }); H.ev(v, 'PE_MP.info.version = 2'); t.ne(fp(a), fp(v), 'mp-core version');
  var o = mk({ a: {}, b: {} }); H.ev(o, 'window.OE_VERSION = "2026.11.23"'); t.ne(fp(a), fp(o), 'app version');
});

test('shipped wiring: version.js sets OE_VERSION to the release build id, and the page loads it before mp.js', function (t) {
  var yml = fs.readFileSync(path.join(H.ROOT, 'release', 'project.yml'), 'utf8');
  var mv = /MARKETING_VERSION:\s*"([^"]+)"/.exec(yml), bv = /CURRENT_PROJECT_VERSION:\s*"([^"]+)"/.exec(yml);
  t.ok(mv && bv, 'release/project.yml carries MARKETING_VERSION and CURRENT_PROJECT_VERSION');
  var want = mv[1] + '.' + bv[1];
  var c = mk({ vill: {}, tc: {} });                       /* what every consumer sees today if the file is missing or blank */
  t.eq(H.ev(c, 'window.OE_VERSION'), undefined, 'the harness context starts with no version');
  var unset = fp(c);
  H.load(c, 'version.js');
  var v = H.ev(c, 'window.OE_VERSION');
  t.eq(typeof v, 'string', 'version.js assigns a string, not undefined');
  t.eq(v, want, 'the build id is MARKETING_VERSION.CURRENT_PROJECT_VERSION (' + want + ')');
  t.ok(v.length > 0 && v.length <= 16, 'non-empty and inside the telemetry Worker cap of 16 characters (' + v.length + ')');
  t.ne(fp(c), unset, 'the fingerprint with the build id differs from the one without it (' + unset + ' -> ' + fp(c) + ')');
  var a = mk({ vill: {}, tc: {} }); H.ev(a, 'window.OE_VERSION = "1.2.1.12"');
  t.ne(fp(c), fp(a), 'two builds of the same content are two different fingerprints');
  var html = H.gameSrc('index.html'), tags = [], m, re = /<script src="([^"]+)"/g;
  while ((m = re.exec(html))) tags.push(m[1]);
  var vi = tags.indexOf('version.js'), ni = tags.indexOf('notel.js'), mi = tags.indexOf('mp.js'), pi = html.indexOf('const PET=');
  t.eq(ni, 0, 'notel.js stays the first script');
  t.ok(vi > ni && vi >= 0, 'version.js is loaded after notel.js (' + vi + ')');
  t.ok(vi < mi, 'and before mp.js, which hashes it (' + vi + ' < ' + mi + ')');
  t.ok(html.indexOf('version.js') < pi && pi > 0, 'and before the inline telemetry block that reports it');
});

test('shipped wiring: every late DEFS registrar is in PE_CONTENT and the viking timer is kept for the game', function (t) {
  var vk = H.gameSrc('viking.js'), mp = H.gameSrc('mp.js');
  t.ok(/\(root\.PE_CONTENT = root\.PE_CONTENT \|\| \[\]\)\.push\(ensureDefs\)/.test(vk), 'viking.js pushes ensureDefs');
  t.ok(/setTimeout\(ensureDefs, 0\)/.test(vk), 'viking.js still registers its rows for play, not only for the handshake');
  t.ok(/function settleContent\(\)[^\n]*PE_CONTENT/.test(mp) && /MP\.fingerprint = function \(\) \{ settleContent\(\);/.test(mp), 'mp.js settles before hashing');
  var late = [];
  ['viking.js', 'portugal.js', 'hre.js', 'ships.js', 'imperial.js', 'devspawn.js'].forEach(function (f) {
    H.gameSrc(f).split('\n').forEach(function (line, i) {
      if (/setTimeout|\.onload\s*=/.test(line) && /DEFS\[/.test(line)) late.push(f + ':' + (i + 1));
    });
  });
  t.none(late, 'no other script writes DEFS from a timer or onload');
});
H.run();
