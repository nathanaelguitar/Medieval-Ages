/* Unit tests for the civ-theme hook (ios/WebGame/civtheme.js, wired in index.html's soundtrack; docs/SOUND_DESIGN.md "Civ themes"): the key of a theme name, which calm slot
   plays the theme (the first slot of a world, then every 2nd), that a civ without a theme (or a theme that would not load) keeps the plain dusk rotation, and that the shipped
   wiring agrees (CIV.spa.theme -> audio/music_spa.js registers PE_TRACKS.spa; no other civ has a theme yet). The browser side is tests/test_civ_theme.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, fs = require('fs'), path = require('path'), vm = require('vm');
var GAME = path.join(__dirname, '..', '..', 'ios', 'WebGame');
function src(f) { return fs.readFileSync(path.join(GAME, f), 'utf8'); }
var ctx = vm.createContext({ self: {} }); vm.runInContext(src('civtheme.js') + '\nthis.X = self.PE_CIVTHEME;', ctx);
var X = ctx.X;

/* the soundtrack's calm rotation as index.html runs it: calmNext alternates the dusk pieces after a dusk piece ends, themeSlot counts calm pieces started */
function rotation(theme, n, broken) {
  var slot = 0, calmNext = 'dusk_a', out = [];
  for (var i = 0; i < n; i++) {
    var k = X.want(theme, slot, calmNext, broken); out.push(k); slot++;
    if (k.indexOf('dusk') === 0) calmNext = k === 'dusk_a' ? 'dusk_b' : 'dusk_a';
  }
  return out;
}

test('key: music_<name> -> <name>; anything else is no theme', function (t) {
  t.eq(X.key('music_spa'), 'spa'); t.eq(X.key('music_hre_war'), 'hre_war');
  [undefined, null, '', 'spa', 'music_', 'music_A', 'audio/music_spa.js', 42, {}].forEach(function (v) { t.eq(X.key(v), '', String(v)); });
});
test('a civ with a theme: the first calm slot is the theme, then every 2nd slot, the dusk pieces keep taking turns in between', function (t) {
  t.deep(rotation('music_spa', 8), ['spa', 'dusk_a', 'spa', 'dusk_b', 'spa', 'dusk_a', 'spa', 'dusk_b']);
  t.eq(X.want('music_spa', 0, 'dusk_a', false), 'spa', 'slot 0 (a new world) is the theme');
  t.eq(X.EVERY, 2);
});
test('a civ without a theme keeps the old rotation exactly: dusk_a, dusk_b, dusk_a ...', function (t) {
  [undefined, null, '', 'nonsense'].forEach(function (th) { t.deep(rotation(th, 6), ['dusk_a', 'dusk_b', 'dusk_a', 'dusk_b', 'dusk_a', 'dusk_b'], String(th)); });
});
test('a theme that would not load (broken) falls back to the dusk rotation', function (t) {
  t.deep(rotation('music_spa', 4, true), ['dusk_a', 'dusk_b', 'dusk_a', 'dusk_b']);
});
test('the slot is coerced: a new world (slot 0) always starts with the theme, whatever the dusk turn was', function (t) {
  t.eq(X.want('music_spa', 0, 'dusk_b', false), 'spa'); t.eq(X.want('music_spa', '4', 'dusk_b', false), 'spa'); t.eq(X.want('music_spa', 3, 'dusk_b', false), 'dusk_b');
});
test('shipped wiring: Spain declares music_spa, no other civ does, the file registers the key, index.html and the picker call the hook', function (t) {
  var h = src('index.html');
  t.ok(/spa:\{[^\n]*theme:'music_spa'/.test(h), 'CIV.spa.theme');
  t.eq((h.match(/\btheme:'music_[a-z0-9_]+'/g) || []).length, 1, 'exactly one civ theme so far');
  var js = src('audio/music_spa.js'); t.ok(/^\/\*[^\n]*\*\/\nwindow\.PE_TRACKS=window\.PE_TRACKS\|\|\{\};window\.PE_TRACKS\['spa'\]='[A-Za-z0-9+\/=]+';\n$/.test(js), 'registry entry like music_noble.js');
  t.ok(js.length < 3.6e6, 'base64 stays under about 3.6 MB: ' + js.length);
  t.ok(/<script src="civtheme\.js"><\/script>/.test(h), 'civtheme.js is loaded'); t.ok(h.indexOf('civtheme.js') < h.indexOf('civpicker.js'));
  t.ok(/themeReset\(\)/.test(src('roam.js')), 'a new roam world resets the slot'); t.ok(/themePreview/.test(src('civpicker.js')), 'the picker has the preview button');
  t.ok(!/Lavc|Lavf/.test(Buffer.from(js.split("='")[1].split("'")[0], 'base64').toString('latin1')), 'no encoder tag in the shipped file');
});
H.run();
