/* Unit tests for ios/WebGame/rating.js (docs/RATING_SYSTEM.md): the Glicko-2 maths, the house rules (step cap, RD range, floor, weights), the outcome scoring, the cold-start seed, the opponent-strength
 * table, the divisions and the difficulty suggestion. The module is pure and shared by the page, these tests and (Phase 1) the Worker, so this file is the contract for all three.
 * Glickman's published worked example runs at centre 1500 (his scale); the game's own centre is 1000 (doc 3.2). The simulations use a seeded RNG: deterministic, no flakiness. */
'use strict';
var H = require('./harness.cjs'), test = H.test;
var R = H.umd('rating.js');

function rng(seed) { var s = seed >>> 0; return function () { s = (s + 0x6D2B79F5) >>> 0; var t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function winP(a, b) { return 1 / (1 + Math.pow(10, -(a - b) / 400)); }   /* the Glicko-2 scale is 400 / ln 10: E = 1 / (1 + 10^(-d / 400)) exactly */

test('Glickman worked example (1500 / 200 / 0.06 vs 1400/30 win, 1550/100 loss, 1700/300 loss): r 1464.06, RD 151.52, sigma 0.05999', function (t) {
  var p = { r: 1500, rd: 200, vol: 0.06 }, o = { centre: 1500 };
  var res = [{ r: 1400, rd: 30, s: 1 }, { r: 1550, rd: 100, s: 0 }, { r: 1700, rd: 300, s: 0 }];
  var q = R.glicko2(p, res, o);
  t.near(q.r, 1464.06, 0.01, 'r'); t.near(q.rd, 151.52, 0.01, 'RD'); t.near(q.vol, 0.05999, 0.00001, 'sigma');
  t.near(R.g(30 / R.SCALE), 0.9955, 0.0001); t.near(R.g(100 / R.SCALE), 0.9531, 0.0001); t.near(R.g(300 / R.SCALE), 0.7242, 0.0001);
  t.near(R.E((1500 - 1500) / R.SCALE, (1400 - 1500) / R.SCALE, 30 / R.SCALE), 0.639, 0.001); t.near(R.E(0, 0.2878, 100 / R.SCALE), 0.432, 0.001); t.near(R.E(0, 1.1513, 300 / R.SCALE), 0.303, 0.001);
  t.deep(p, { r: 1500, rd: 200, vol: 0.06 }, 'the input is not modified');
});

test('the same example on the game scale (centre 1000: every rating shifted by -500) gives the same RD and sigma and a result shifted by -500', function (t) {
  var q = R.glicko2({ r: 1000, rd: 200, vol: 0.06 }, [{ r: 900, rd: 30, s: 1 }, { r: 1050, rd: 100, s: 0 }, { r: 1200, rd: 300, s: 0 }]);
  t.near(q.r, 964.06, 0.01); t.near(q.rd, 151.52, 0.01); t.near(q.vol, 0.05999, 0.00001);
});

test('no games in a period: only the deviation grows, by sqrt(phi^2 + sigma^2); the rating and sigma stay', function (t) {
  var q = R.glicko2({ r: 1234, rd: 50, vol: 0.06 }, []), phi = 50 / R.SCALE;
  t.eq(q.r, 1234); t.eq(q.vol, 0.06); t.near(q.rd, Math.sqrt(phi * phi + 0.0036) * R.SCALE, 1e-9);
});

test('RD decay with inactivity (doc 3.2): RD 50 is about 63 after 13 weeks and about 110 after 90 periods; it never passes rdMax and grows monotonically', function (t) {
  var p = { r: 1000, rd: 50, vol: 0.06 };
  t.near(R.inactive(p, 13).rd, 62.6, 0.3); t.near(R.inactive(p, 90).rd, 110.8, 0.5);
  var last = 0; for (var n = 0; n <= 60; n += 5) { var rd = R.inactive(p, n).rd; t.ge(rd, last); last = rd; }
  t.eq(R.inactive({ r: 1000, rd: 340, vol: 0.06 }, 5000).rd, 350, 'capped at 350');
  t.eq(R.inactive(p, 0).rd, 50); t.eq(R.inactive(p, 2.9).rd, R.inactive(p, 2).rd, 'whole periods only');
  t.eq(R.inactive(p, 13).r, 1000);
});

test('monotonic: win > draw > loss; beating a stronger opponent gains more than beating a weaker one; a larger RD moves more', function (t) {
  var p = { r: 1000, rd: 120, vol: 0.06 }, opp = { r: 1000, rd: 80 };
  var w = R.glicko2(p, [Object.assign({ s: 1 }, opp)]).r, d = R.glicko2(p, [Object.assign({ s: 0.5 }, opp)]).r, l = R.glicko2(p, [Object.assign({ s: 0 }, opp)]).r;
  t.gt(w, d); t.gt(d, l); t.near(d, 1000, 0.01, 'a draw against an equal does not move the rating');
  var up = R.glicko2(p, [{ r: 1300, rd: 80, s: 1 }]).r - 1000, down = R.glicko2(p, [{ r: 700, rd: 80, s: 1 }]).r - 1000;
  t.gt(up, down, 'upset > expected win'); t.gt(up, 0); t.gt(down, 0); t.lt(down, up / 3, 'a win against a much weaker opponent is worth little');
  var rdLo = R.glicko2({ r: 1000, rd: 60, vol: 0.06 }, [Object.assign({ s: 1 }, opp)]).r - 1000, rdHi = R.glicko2({ r: 1000, rd: 300, vol: 0.06 }, [Object.assign({ s: 1 }, opp)]).r - 1000;
  t.gt(rdHi, rdLo); t.lt(R.glicko2({ r: 1000, rd: 120, vol: 0.06 }, [{ r: 1000, rd: 80, s: 1 }]).rd, 120, 'a game lowers the deviation');
  for (var s = 0; s <= 1.0001; s += 0.1) t.ok(isFinite(R.glicko2(p, [{ r: 1000, rd: 80, s: s }]).r));
});

test('multi-result period equals the paper (order does not matter); the opposite results of one opponent cancel for the rating', function (t) {
  var p = { r: 1000, rd: 150, vol: 0.06 }, a = { r: 1100, rd: 60, s: 1 }, b = { r: 900, rd: 60, s: 0 }, c = { r: 1000, rd: 80, s: 0.5 };
  var x = R.glicko2(p, [a, b, c]), y = R.glicko2(p, [c, a, b]);
  t.near(x.r, y.r, 1e-9); t.near(x.rd, y.rd, 1e-9); t.near(x.vol, y.vol, 1e-12);
});

test('house rules: one event moves at most maxStep(rd) (40 at RD 350, 20 when settled); RD stays in 45..350; the rating floor is 600; the cap is not in the core', function (t) {
  t.eq(R.maxStep(350), 40); t.eq(R.maxStep(500), 40); t.eq(R.maxStep(80), 20); t.eq(R.maxStep(45), 20); t.near(R.maxStep(215), 30, 1e-9);
  var big = R.step({ r: 1000, rd: 350, vol: 0.06 }, [{ r: 1600, rd: 80, s: 1 }]);
  t.le(Math.abs(big.d), 40); t.eq(big.d, 40, 'the Glicko-2 jump here is larger than the cap, so the cap binds'); t.eq(big.r, 1040);
  t.gt(R.glicko2({ r: 1000, rd: 350, vol: 0.06 }, [{ r: 1600, rd: 80, s: 1 }]).r - 1000, 40, 'the core is the paper: uncapped');
  var set = R.step({ r: 1000, rd: 60, vol: 0.06 }, [{ r: 1300, rd: 80, s: 1 }]); t.le(set.d, 20);
  var lo = R.step({ r: 610, rd: 350, vol: 0.06 }, [{ r: 620, rd: 80, s: 0 }]); t.eq(lo.r, 600, 'the floor is 600'); t.ge(lo.rd, 45);
  var tight = R.step({ r: 1000, rd: 46, vol: 0.06 }, [{ r: 1000, rd: 30, s: 1 }]); t.ge(tight.rd, 45, 'RD never below 45');
  t.eq(R.step({ r: 1000, rd: 350, vol: 0.06 }, []).r, 1000);
});

test('weights (per-opponent diminishing returns): w scales the change; w 0 changes nothing', function (t) {
  var p = { r: 1000, rd: 150, vol: 0.06 }, r1 = R.step(p, [{ r: 1000, rd: 80, s: 1 }]), capd = R.maxStep(150), rh = R.step(p, [{ r: 1000, rd: 80, s: 1, w: 0.5 }]), r0 = R.step(p, [{ r: 1000, rd: 80, s: 1, w: 0 }]);
  t.near(rh.d, r1.d / 2, 1e-9); t.le(rh.d, capd / 2 + 1e-9, 'the cap first, then the weight'); t.eq(r0.d, 0); t.eq(r0.r, 1000); t.eq(r0.rd, 150);
});

test('outcome scoring (doc 2.2): attacker repelled 0, partial 0.5 + 0.3 m capped at 0.8, breached 1; the defender sees the complement; fights 0.7..1 / 0..0.3 (a loss is worth more the closer it was)', function (t) {
  t.eq(R.raidScore('repelled', 0.7), 0); t.eq(R.raidScore('breached', 0.2), 1); t.eq(R.raidScore('partial', 0), 0.5); t.near(R.raidScore('partial', 1), 0.8, 1e-9); t.near(R.raidScore('partial', 9), 0.8, 1e-9, 'the margin is capped'); t.near(R.raidScore('partial', -3), 0.5, 1e-9);
  t.eq(R.defenceScore('repelled'), 1); t.eq(R.defenceScore('breached'), 0); t.near(R.defenceScore('partial', 1), 0.2, 1e-9);
  t.near(R.fightScore(true, 0), 0.7, 1e-9); t.near(R.fightScore(true, 1), 1, 1e-9); t.near(R.fightScore(true, 40), 1, 1e-9); t.near(R.fightScore(false, 0), 0, 1e-9); t.near(R.fightScore(false, 1), 0.3, 1e-9); t.near(R.fightScore(true), 0.85, 1e-9, 'unknown margin = 0.5'); t.near(R.fightScore(false), 0.15, 1e-9);
  for (var m = 0; m <= 1; m += 0.1) { t.ge(R.fightScore(true, m), 0.7); t.le(R.fightScore(false, m), 0.3); }
});

test('cold start (doc 3.4): 1000 + 200 x score, RD 250; no score = 1000 / 350; the score is clamped to -1..1', function (t) {
  t.deep(R.seed(0.5), { r: 1100, rd: 250, vol: 0.06, seeded: true }); t.eq(R.seed(-1).r, 800); t.eq(R.seed(1).r, 1200); t.eq(R.seed(7).r, 1200); t.eq(R.seed(-7).r, 800);
  t.deep(R.seed(undefined), { r: 1000, rd: 350, vol: 0.06, seeded: false }); t.eq(R.seed(NaN).r, 1000); t.eq(R.seed(null).rd, 350);
  t.lt(R.seed(0.9).rd, 350); t.gt(R.seed(0.9).rd, R.C.provisionalRd, 'a seeded rating is still provisional');
});

test('opponent strength table: monotonic in tier, age, level and multiplier; Medium / Castle / tier 2 is 950; the adaptive term is bounded; bad input falls back', function (t) {
  var f = function (o) { return R.oppRating(o).r; };
  t.eq(f({ tier: 2, age: 3, level: 'medium', mul: 1, kind: 'camp' }), 950);
  for (var tier = 1; tier < 4; tier++) t.lt(f({ tier: tier }), f({ tier: tier + 1 }));
  for (var age = 2; age < 4; age++) t.lt(f({ age: age }), f({ age: age + 1 }));
  t.lt(f({ level: 'easy' }), f({ level: 'medium' })); t.lt(f({ level: 'medium' }), f({ level: 'hard' }));
  t.lt(f({ mul: 0.7 }), f({ mul: 1 })); t.lt(f({ mul: 1 }), f({ mul: 1.35 })); t.near(f({ mul: 2 }) - f({ mul: 1 }), 300, 1e-9); t.le(f({ mul: 1e9 }) - f({ mul: 1 }), 400 + 1e-9);
  t.gt(f({ kind: 'town' }), f({ kind: 'camp' })); t.eq(f({ kind: 'raid' }), f({ kind: 'camp' }));
  t.eq(f({}), 800); t.eq(f({ tier: 99, age: 99, level: 'x', mul: -1, kind: 'y' }), 1200 + 300 + 0 + 0); t.eq(R.oppRating({}).rd, 80);
  t.ok(f({ tier: 1, age: 2, level: 'easy', mul: 0.7 }) > 250 && f({ tier: 4, age: 4, level: 'hard', mul: 1.35 }) < 2200, 'the table spans about 300 (Easy tier 1 Feudal) to 2000 (Hard tier 4 Imperial)');
});

test('divisions (doc 3.6, as data): bands, three sub-tiers, progress, the provisional flag', function (t) {
  var names = R.DIVISIONS.map(function (d) { return d.name; }); t.deep(names, ['Peasant', 'Yeoman', 'Squire', 'Knight', 'Baron', 'Earl', 'Duke', 'King']);
  t.eq(R.tierOf(1000, 80).name, 'Squire'); t.eq(R.tierOf(999.9, 80).name, 'Yeoman'); t.eq(R.tierOf(799, 80).name, 'Peasant'); t.eq(R.tierOf(2000, 80).name, 'King'); t.eq(R.tierOf(5000, 80).name, 'King');
  t.eq(R.tierOf(1000, 80).sub, 'I'); t.eq(R.tierOf(1070, 80).sub, 'II'); t.eq(R.tierOf(1199, 80).sub, 'III'); t.eq(R.tierOf(2100, 80).sub, null);
  t.near(R.tierOf(1100, 80).progress, 0.5, 1e-9, 'half of the second third'); t.eq(R.tierOf(600, 80).sub, 'I'); t.eq(R.tierOf(750, 80).sub, 'III');
  t.ok(R.tierOf(1000, 111).provisional); t.no(R.tierOf(1000, 110).provisional); t.ok(R.tierOf(1000, 350).provisional);
  var prev = -1; for (var r = 500; r < 2300; r += 10) { var i = R.tierOf(r, 80).index; t.ge(i, prev); prev = i; }
});

test('difficulty suggestion (hysteresis): the level is left only 100 points beyond the midpoint to the next; the home ratings are 700 / 1000 / 1300', function (t) {
  t.deep(R.LEVEL_HOME, { easy: 700, medium: 1000, hard: 1300 });
  t.eq(R.suggestFor('medium', 1000), null); t.eq(R.suggestFor('medium', 1250), null); t.eq(R.suggestFor('medium', 1251), 'hard'); t.eq(R.suggestFor('medium', 750), null); t.eq(R.suggestFor('medium', 749), 'easy');
  t.eq(R.suggestFor('easy', 950), null); t.eq(R.suggestFor('easy', 951), 'medium'); t.eq(R.suggestFor('easy', 100), null, 'nothing below Easy');
  t.eq(R.suggestFor('hard', 1300), null); t.eq(R.suggestFor('hard', 1049), 'medium'); t.eq(R.suggestFor('hard', 9999), null, 'nothing above Hard'); t.eq(R.suggestFor('nope', 1500), null);
  t.eq(R.skillSignal(1000, 'medium'), 0); t.eq(R.skillSignal(1300, 'medium'), 1); t.eq(R.skillSignal(5000, 'medium'), 1); t.eq(R.skillSignal(0, 'medium'), -1); t.eq(R.skillSignal(1300, 'hard'), 0); t.near(R.skillSignal(1150, 'medium'), 0.5, 1e-9);
});

test('a new rating leaves "provisional" (RD <= 110) within 16 events against known opponents, a seeded one sooner; 8 events are enough for the suggestion (RD <= 180)', function (t) {
  [{ r: 1000, rd: 350, vol: 0.06 }, R.seed(0.5)].forEach(function (p0, k) {
    var p = p0, rnd = rng(7 + k), n = 0, at180 = 0, skill = 1100;
    while (p.rd > R.C.provisionalRd && n < 60) {
      var opp = R.oppRating({ tier: 1 + Math.floor(rnd() * 4), age: 3, level: 'medium' }), s = rnd() < winP(skill, opp.r) ? 1 : 0;
      p = R.step(p, [{ r: opp.r, rd: opp.rd, s: s }]); n++; if (!at180 && p.rd <= 180) at180 = n;
    }
    t.le(n, 16, 'events to leave provisional (start ' + p0.rd + ')'); t.le(at180, 8, 'events to RD 180');
  });
});

/* ---------------------------------------------------------------- simulations (seeded) */
function league(seed, skillsA, skillsB, games, every) {   /* every player starts 1000 / 350; random pairings of the whole league; both sides updated from the pre-game state; returns the checkpoints */
  var rnd = rng(seed), pl = [], ck = [];
  skillsA.forEach(function (s) { pl.push({ s: s, g: 'A', p: { r: 1000, rd: 350, vol: 0.06 } }); }); skillsB.forEach(function (s) { pl.push({ s: s, g: 'B', p: { r: 1000, rd: 350, vol: 0.06 } }); });
  function snap(g) { var xs = pl.filter(function (q) { return q.g === g; }); return xs.reduce(function (a, q) { return a + q.p.r; }, 0) / xs.length; }
  for (var i = 1; i <= games; i++) {
    var a = pl[Math.floor(rnd() * pl.length)], b = pl[Math.floor(rnd() * pl.length)]; if (a === b) { i--; continue; }
    var sa = rnd() < winP(a.s, b.s) ? 1 : 0, pa = a.p, pb = b.p;
    a.p = R.step(pa, [{ r: pb.r, rd: pb.rd, s: sa }]); b.p = R.step(pb, [{ r: pa.r, rd: pa.rd, s: 1 - sa }]);
    if (i % every === 0) ck.push({ n: i, A: snap('A'), B: snap('B') });
  }
  return { pl: pl, ck: ck };
}
function spread(n, mean, sd, seed) { var rnd = rng(seed), out = []; for (var i = 0; i < n; i++) { var u = 0; for (var k = 0; k < 12; k++) u += rnd(); out.push(mean + sd * (u - 6)); } return out; }   /* ~ normal, clear of the 600 floor */
function slope(ys, step) { var n = ys.length, mx = (n - 1) / 2, my = ys.reduce(function (a, v) { return a + v; }, 0) / n, sxy = 0, sxx = 0; ys.forEach(function (y, i) { sxy += (i - mx) * (y - my); sxx += (i - mx) * (i - mx); }); return sxy / sxx / (step / 1000); }   /* points per 1,000 games */

test('10,000-game simulation: two populations with different true skills (mean 1000 and 1200) converge to the true gap, and each player to the true skill', function (t) {
  var sk = spread(30, 1000, 90, 1).concat(spread(30, 1200, 90, 2)), A = sk.slice(0, 30), B = sk.slice(30);
  var L = league(11, A, B, 10000, 1000), last = L.ck[L.ck.length - 1];
  var trueGap = A.length ? B.reduce(function (a, v) { return a + v; }, 0) / B.length - A.reduce(function (a, v) { return a + v; }, 0) / A.length : 0, meanSkill = sk.reduce(function (a, v) { return a + v; }, 0) / sk.length;
  t.near(last.B - last.A, trueGap, 25, 'the gap between the populations vs the true gap of their members'); t.near(trueGap, 200, 30); t.near((last.A + last.B) / 2, 1000, 15, 'the league mean stays at its start: ratings are zero-sum around 1000');
  var err = L.pl.reduce(function (a, q) { return a + Math.abs(q.p.r - (q.s - (meanSkill - 1000))); }, 0) / L.pl.length;   /* the league's skills average meanSkill but the ratings average 1000: compare after removing that offset */
  t.lt(err, 70, 'mean absolute error of one rating after about 330 games each (' + Math.round(err) + ')');
  console.log('      sim: gap ' + (last.B - last.A).toFixed(1) + ' (true ' + trueGap.toFixed(1) + '), mean abs error ' + err.toFixed(1));
  var rs = L.pl.map(function (q) { return q.s; }), rr = L.pl.map(function (q) { return q.p.r; }), ma = rs.reduce(function (a, v) { return a + v; }, 0) / rs.length, mb = rr.reduce(function (a, v) { return a + v; }, 0) / rr.length, cov = 0, va = 0, vb = 0;
  for (var i = 0; i < rs.length; i++) { cov += (rs[i] - ma) * (rr[i] - mb); va += (rs[i] - ma) * (rs[i] - ma); vb += (rr[i] - mb) * (rr[i] - mb); }
  t.gt(cov / Math.sqrt(va * vb), 0.9, 'correlation of the rating with the true skill');
  L.pl.forEach(function (q) { t.le(q.p.rd, 350); t.ge(q.p.rd, 45); });
});

test('no drift between equal populations: two populations with the very same true skills, 10,000 games each of 5 seeds: the gap of the means drifts by less than 1 point per 1,000 games, the league mean too', function (t) {
  var slopes = [], mslopes = [];
  for (var seed = 1; seed <= 5; seed++) {
    var A = spread(30, 1000, 90, 100 + seed), B = A.slice().reverse(), L = league(300 + seed, A, B, 10000, 1000), tail = L.ck.slice(3);   /* from 4,000 games on: after the burn-in */
    if (seed === 1) console.log('      sim seed 1 checkpoints (games: mean A, mean B): ' + L.ck.map(function (c) { return c.n + ': ' + c.A.toFixed(1) + ', ' + c.B.toFixed(1); }).join(' | '));
    slopes.push(slope(tail.map(function (c) { return c.A - c.B; }), 1000)); mslopes.push(slope(tail.map(function (c) { return (c.A + c.B) / 2; }), 1000));
    var last = L.ck[L.ck.length - 1]; t.lt(Math.abs(last.A - last.B), 25, 'the populations do not separate (seed ' + seed + ')'); t.lt(Math.abs((last.A + last.B) / 2 - 1000), 15, 'the league mean stays near its start');
  }
  var m = slopes.reduce(function (a, v) { return a + v; }, 0) / slopes.length, mm = mslopes.reduce(function (a, v) { return a + v; }, 0) / mslopes.length;
  console.log('      sim: drift of the gap ' + m.toFixed(3) + ' and of the league mean ' + mm.toFixed(3) + ' points per 1,000 games (mean of 5 seeds; per-seed ' + slopes.map(function (v) { return v.toFixed(2); }).join(' ') + ')');
  t.lt(Math.abs(m), 1, 'mean drift of the gap per 1,000 games: ' + m.toFixed(3)); t.lt(Math.abs(mm), 1, 'mean drift of the league mean per 1,000 games: ' + mm.toFixed(3));
});

test('farming a weak opponent earns almost nothing (doc 2.1): a win over a rating 400 below moves a settled player by under 3 points, 600 below by under 1; a loss to it costs far more', function (t) {
  var p = { r: 1000, rd: 60, vol: 0.06 }, w4 = R.step(p, [{ r: 600, rd: 80, s: 1 }]).d, w6 = R.step(p, [{ r: 400, rd: 80, s: 1 }]).d, l4 = R.step(p, [{ r: 600, rd: 80, s: 0 }]).d;
  t.lt(w4, 3, 'win over -400: ' + w4.toFixed(2)); t.lt(w6, 1, 'win over -600: ' + w6.toFixed(2)); t.gt(-l4, 5 * w4, 'a loss to a weak opponent costs much more than a win earns');
});

test('the module is dependency-free and pure: no DOM, storage, clock or randomness in the source', function (t) {
  var src = require('fs').readFileSync(require('path').join(__dirname, '..', '..', 'ios', 'WebGame', 'rating.js'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '');
  ['Date', 'Math.random', 'localStorage', 'document.', 'XMLHttpRequest', 'fetch(', 'require(', 'setTimeout', 'setInterval'].forEach(function (w) { t.eq(src.indexOf(w), -1, w); });
});

H.run();
