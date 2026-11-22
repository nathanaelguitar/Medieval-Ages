/* trebacc.js: the PURE trebuchet scatter / friendly-fire model (docs/IMPERIAL_AGE.md "Trebuchet accuracy"). The stone flight, the splash and the toast are in tests/test_trebuchet_accuracy.py. */
'use strict';
var H = require('./harness.cjs'), test = H.test, fs = require('fs'), path = require('path'), vm = require('vm');
function load() {
  var src = fs.readFileSync(path.join(H.GAME || path.resolve(__dirname, '..', '..', 'ios', 'WebGame'), 'trebacc.js'), 'utf8'), ctx = vm.createContext({ Math: Math });
  vm.runInContext(src, ctx); return ctx.TREBACC;
}
var TREB = { rng: 16, minRng: 4, splash: 1.3 };

test('scatter radius: 1.2 tiles at the minimum range growing linearly to 3.0 at the maximum, clamped outside', function (t) {
  var A = load(), s = function (d) { return A.scatterRadius(d, 4, 16); };
  t.near(s(4), 1.2, 1e-9); t.near(s(16), 3.0, 1e-9); t.near(s(10), 2.1, 1e-9); t.near(s(1), 1.2, 1e-9); t.near(s(30), 3.0, 1e-9);
  for (var d = 4; d < 16; d += 0.5) t.ge(s(d + 0.5), s(d));
});
test('the landing point is uniform in the disc: never outside it, mean radius 2/3 S, all four quadrants used', function (t) {
  var A = load(); A.RNG.seed(11); var n = 4000, S = 2.1, sum = 0, q = [0, 0, 0, 0];
  for (var i = 0; i < n; i++) { var p = A.scatterPoint(10, 20, S), r = Math.hypot(p[0] - 10, p[1] - 20); t.le(r, S + 1e-9); sum += r; q[(p[0] > 10 ? 1 : 0) + (p[1] > 20 ? 2 : 0)]++; }
  t.near(sum / n, S * 2 / 3, 0.05); q.forEach(function (c) { t.gt(c, n * 0.2); });
});
test('the seeded RNG is repeatable and independent of the game rnd', function (t) {
  var A = load(); A.RNG.seed(5); var a = A.land(0, 0, 10, 0, TREB), b = A.land(0, 0, 10, 0, TREB); A.RNG.seed(5); t.deep(A.land(0, 0, 10, 0, TREB), a); t.deep(A.land(0, 0, 10, 0, TREB), b); t.ne(a[0], b[0]);
});
test('a unit target: the landing point stays within the scatter radius of the aim point', function (t) {
  var A = load(); A.RNG.seed(3); for (var i = 0; i < 500; i++) { var d = 4 + (i % 13), p = A.land(0, 0, d, 0, TREB), S = A.scatterRadius(d, 4, 16); t.le(Math.hypot(p[0] - d, p[1]), S + 1e-9); }
});
test('a building target: the stone always ends with the footprint inside the splash (200 of 200), and a landing inside the splash is left where it fell', function (t) {
  var A = load(), b = { tx: 20, ty: 20, size: 3 }; A.RNG.seed(9); var moved = 0, kept = 0;
  for (var i = 0; i < 2000; i++) {
    var p = A.land(0, 0, 20, 21.5, TREB, b), cx = Math.min(Math.max(p[0], b.tx), b.tx + b.size), cy = Math.min(Math.max(p[1], b.ty), b.ty + b.size);
    t.le(Math.hypot(cx - p[0], cy - p[1]), TREB.splash - 0.1); if (cx === p[0] && cy === p[1]) moved++; else kept++;
  }
  t.gt(moved, 100); t.gt(kept, 100);
  t.deep(A.clampToBuilding(30, 30, b, 1.3), [23, 23]); t.deep(A.clampToBuilding(23.5, 21, b, 1.3), [23.5, 21]); t.deep(A.clampToBuilding(21, 21, b, 1.3), [21, 21]);
});
test('friendly fire: the trebuchet hurts its own side in full, every other stone engine keeps half', function (t) {
  var A = load(); t.eq(A.friendlyMul('treb'), 1); ['mangonel', 'cannon', 'springald'].forEach(function (k) { t.eq(A.friendlyMul(k), 0.5, k); });
});
test('the Friendly fire toast: once per fight (re-armed only after a quiet spell)', function (t) {
  var A = load(); A.resetToast(); t.ok(A.friendlyFire(100)); t.no(A.friendlyFire(101)); t.no(A.friendlyFire(120)); t.no(A.friendlyFire(140)); t.ok(A.friendlyFire(180));
});
test('map clamp keeps a landing point on the map', function (t) {
  var A = load(); A.RNG.seed(1); for (var i = 0; i < 300; i++) { var p = A.land(0, 0, 0.2, 0.2, TREB, null, 56); t.ge(p[0], 0.5); t.ge(p[1], 0.5); t.le(p[0], 55.5); }
});

test('the trebuchet outranges the Bombard by 2: base 16 against 14, and a bonus on the Bombard (France +1, a range tech) is capped at treb - 2, for every civ and any tech', function (t) {
  var ctx = H.makeContext({ random: 'allow' }); H.ev(ctx, H.fromIndex(['urng', 'trebReach']) + '\nvar TREB_OUTRANGE=2;'); H.load(ctx, 'gunacc.js');
  t.eq(H.ev(ctx, 'DEFS.treb.rng'), 16); t.eq(H.ev(ctx, 'DEFS.cannon.rng'), 14); t.eq(H.ev(ctx, 'DEFS.treb.minRng'), 4);
  var capped = [];
  ['fra', 'spa', 'por', 'ita', 'hre', 'eng', 'sco'].forEach(function (c) {
    [[0, 0], [1, 0], [0, 1], [2, 3], [0, -2]].forEach(function (e) {   /* e = [bombard range tech, treb range tech]: even a tech that lifts only the Bombard, or lowers the treb, keeps the gap */
      ctx.TEAM_CIV = [c, 'fra']; ctx.PE_IMP = { dRng: function (u) { return u.type === 'cannon' ? e[0] : u.type === 'treb' ? e[1] : 0; } };
      var rt = H.ev(ctx, "urng({type:'treb',team:0})"), rb = H.ev(ctx, "urng({type:'cannon',team:0})");
      t.ge(rt - rb, 2 - 1e-9, c + ' ' + e); if (e[0] === 0 && e[1] === 0 && rb < 14 + (c === 'fra' ? 1 : 0)) capped.push(c);
    });
  });
  t.deep(capped, ['fra']);   /* the cap bites France only (its +1 would make 15) */
  ctx.TEAM_CIV = ['spa', 'fra']; ctx.PE_IMP = { dRng: function () { return 0; } }; t.eq(H.ev(ctx, "urng({type:'cannon',team:0})"), 14); ctx.TEAM_CIV = ['fra', 'spa']; t.eq(H.ev(ctx, "urng({type:'cannon',team:0})"), 14);
});
H.run();
