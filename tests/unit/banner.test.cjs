/* Unit tests for ios/WebGame/banner.js: the pure part (bannerInitialsOk, cleanInitials, the palette and the shape / trim sets). The painting and the card are covered by tests/test_banner.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, B = H.umd('banner.js');

test('bannerInitialsOk accepts 1 to 3 uppercase Latin letters', function (t) {
  ['A', 'AB', 'ABC', 'EH', 'SC', 'ZZZ', 'MJR'].forEach(function (s) { t.ok(B.bannerInitialsOk(s), s); });
});
test('bannerInitialsOk rejects everything else', function (t) {
  ['', 'ab', 'Ab', 'aB', 'ABCD', 'A1', '12', 'A B', ' A', 'A ', 'A-B', 'Ñ', 'ÉA', 'A\n', 'A\u0000', 'АВ', 'ABß', 'ABCDE'].forEach(function (s) { t.no(B.bannerInitialsOk(s), JSON.stringify(s)); });
  [null, undefined, 5, {}, [], ['A'], true].forEach(function (s) { t.no(B.bannerInitialsOk(s), String(s)); });
});
test('the blocked list is rejected and stays small', function (t) {
  B.BLOCKED.forEach(function (s) { t.no(B.bannerInitialsOk(s), s); t.ok(/^[A-Z]{3}$/.test(s), 'list entries are 3 uppercase letters: ' + s); });
  ['ASS', 'SEX', 'KKK', 'WTF', 'FAG', 'NIG'].forEach(function (s) { t.no(B.bannerInitialsOk(s), s); });
  t.le(B.BLOCKED.length, 40, 'a small list'); t.ge(B.BLOCKED.length, 10);
  ['SAS', 'ASH', 'BAT', 'CAT', 'SEA', 'SE', 'AS', 'TI'].forEach(function (s) { t.ok(B.bannerInitialsOk(s), 'ordinary initials stay allowed: ' + s); });
});
test('cleanInitials uppercases, drops non letters, keeps three', function (t) {
  t.eq(B.cleanInitials('abc'), 'ABC'); t.eq(B.cleanInitials('a1b2c3d4'), 'ABC'); t.eq(B.cleanInitials('ña'), 'A'); t.eq(B.cleanInitials('  x y '), 'XY');
  t.eq(B.cleanInitials(''), ''); t.eq(B.cleanInitials(null), ''); t.eq(B.cleanInitials('abcdef'), 'ABC'); t.eq(B.cleanInitials('1234'), '');
});
test('twelve dyes, three shapes, three trims', function (t) {
  t.eq(B.COLOURS.length, 12); t.eq(new Set(B.COLOURS.map(function (c) { return c.id; })).size, 12); t.eq(new Set(B.COLOURS.map(function (c) { return c.hex; })).size, 12);
  B.COLOURS.forEach(function (c) { t.ok(/^#[0-9a-f]{6}$/i.test(c.hex), c.id); });
  ['crimson', 'azure', 'vert', 'sable', 'purpure', 'tenne', 'argent', 'gold', 'brown', 'teal', 'ochre', 'grey'].forEach(function (id) { t.ok(B.COLOURS.some(function (c) { return c.id === id; }), id); });
  t.deep(B.SHAPES, ['swallowtail', 'rectangle', 'pennant']); t.deep(B.TRIMS, ['none', 'gold', 'silver']);
});
H.run();
