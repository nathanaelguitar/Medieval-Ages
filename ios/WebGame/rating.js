/* Medieval Ages: RATING MATHS (docs/RATING_SYSTEM.md). PURE and dependency-free: no DOM, no storage, no Date, no Math.random. Time and randomness are always passed in.
 * One file for three users: the page (window.PE_RATING), node (module.exports: unit tests, tests/unit/rating.test.cjs) and the Worker (Phase 1: the same file, so the client and the
 * server cannot disagree on a number). `globalThis` fallback so a Worker / ES-module wrapper can `import` it.
 *
 *   core        glicko2(p, results, o)     the literal Glicko-2 update (Glickman, "Example of the Glicko-2 system"): p = {r, rd, vol}, results = [{r, rd, s}], o = {centre, tau, ...}
 *               inactive(p, periods, o)    the rating-period update with no games (RD grows)
 *   wrapper     step(p, results, o)        glicko2 + the house rules: one event can move the rating at most maxStep(rd); RD kept in [rdMin, rdMax]; rating floor; optional weight w (0..1)
 *   scoring     raidScore / defenceScore   doc 2.2: repelled 0, partial 0.5 + 0.3 m, breached 1 (attacker view); fightScore(won, m) for a camp / town fight
 *   cold start  seed(localScore)           doc 3.4: 1000 + 200 x score, RD 250
 *   opponents   oppRating({tier, age, level, mul, kind})  a numeric strength for a camp / town / raid of the single-player world (the table is DATA: OPP)
 *   display     tierOf(r, rd)              doc 3.6 divisions (data: DIVISIONS): name, I / II / III, progress to the next one, provisional flag
 *   difficulty  suggestFor(level, r)       the level the rating points at, with the doc's hysteresis (data: SUGGEST, LEVEL_HOME)
 * Scale: the displayed rating has its centre at 1000 (doc 3.2); Glickman's own example uses 1500, so every function takes o.centre and the unit test runs his vectors at 1500.
 * The doc's displayed-vs-hidden rule: the number is never shown unless the player asks and the rating is no longer provisional (rd <= PROVISIONAL_RD). */
(function (root) {
  'use strict';
  var X = {};
  var SCALE = 173.7178;                                                    /* Glicko-2 internal scale: mu = (r - centre) / SCALE */
  var C = { centre: 1000, tau: 0.5, rd0: 350, vol0: 0.06, rdMin: 45, rdMax: 350, floor: 600,
    provisionalRd: 110,                                                    /* doc 3.2: provisional while RD > 110 */
    stepRd: { hi: 350, lo: 80, maxHi: 40, maxLo: 20 },                     /* doc 2.2: one result moves at most 40 points at RD 350, about 20 for a settled rating */
    periodDays: 7,                                                         /* doc 3.2: an inactive rating period is one week */
    eps: 1e-6 };
  X.C = C; X.SCALE = SCALE;
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function num(v, d) { return typeof v === 'number' && isFinite(v) ? v : d; }
  function opt(o, k) { return o && typeof o[k] === 'number' && isFinite(o[k]) ? o[k] : C[k]; }

  /* ---------------------------------------------------------------- the Glicko-2 core */
  function g(phi) { return 1 / Math.sqrt(1 + 3 * phi * phi / (Math.PI * Math.PI)); }
  function Ex(mu, muj, phij) { return 1 / (1 + Math.exp(-g(phij) * (mu - muj))); }
  X.g = g; X.E = Ex;
  /* the new volatility: Glickman's step 5 (the Illinois variant of regula falsi) */
  function newVol(sigma, phi, v, delta, tau) {
    var a = Math.log(sigma * sigma), d2 = delta * delta, p2 = phi * phi;
    function f(x) { var ex = Math.exp(x); return ex * (d2 - p2 - v - ex) / (2 * Math.pow(p2 + v + ex, 2)) - (x - a) / (tau * tau); }
    var A = a, B, k = 0;
    if (d2 > p2 + v) B = Math.log(d2 - p2 - v);
    else { k = 1; while (f(a - k * tau) < 0 && k < 200) k++; B = a - k * tau; }
    var fA = f(A), fB = f(B), i = 0;
    while (Math.abs(B - A) > C.eps && i++ < 100) {
      var Cc = A + (A - B) * fA / (fB - fA), fC = f(Cc);
      if (fC * fB <= 0) { A = B; fA = fB; } else fA = fA / 2;
      B = Cc; fB = fC;
    }
    return Math.exp(A / 2);
  }
  /* p = {r, rd, vol}; results = [{r, rd, s}] (the opponents' rating, deviation and the score s in [0, 1]); returns a NEW {r, rd, vol}. No house rules here: this is the paper. */
  X.glicko2 = function (p, results, o) {
    var centre = opt(o, 'centre'), tau = opt(o, 'tau'), mu = (p.r - centre) / SCALE, phi = p.rd / SCALE, sigma = num(p.vol, C.vol0);
    if (!results || !results.length) { var ph = Math.sqrt(phi * phi + sigma * sigma); return { r: p.r, rd: ph * SCALE, vol: sigma }; }
    var v = 0, sum = 0, i, ops = results.map(function (x) { return { mu: (x.r - centre) / SCALE, phi: x.rd / SCALE, s: x.s }; });
    for (i = 0; i < ops.length; i++) { var gj = g(ops[i].phi), e = Ex(mu, ops[i].mu, ops[i].phi); v += gj * gj * e * (1 - e); sum += gj * (ops[i].s - e); }
    v = 1 / v; var delta = v * sum, sig2 = newVol(sigma, phi, v, delta, tau), phiStar = Math.sqrt(phi * phi + sig2 * sig2);
    var phi2 = 1 / Math.sqrt(1 / (phiStar * phiStar) + 1 / v), mu2 = mu + phi2 * phi2 * sum;
    return { r: mu2 * SCALE + centre, rd: phi2 * SCALE, vol: sig2 };
  };
  /* a rating period with no games: only the deviation grows (doc 3.2: applied lazily, `periods` at once) */
  X.inactive = function (p, periods, o) {
    var out = { r: p.r, rd: p.rd, vol: num(p.vol, C.vol0) }, n = Math.max(0, Math.floor(periods || 0)), rdMax = opt(o, 'rdMax');
    for (var i = 0; i < n && i < 2000; i++) out = X.glicko2(out, [], o);
    out.rd = Math.min(out.rd, rdMax); return out;
  };

  /* ---------------------------------------------------------------- the house rules */
  X.maxStep = function (rd, o) {   /* the cap on one event: 40 at RD >= 350, falling linearly to 20 at RD <= 80 */
    var s = C.stepRd, t = clamp((num(rd, s.hi) - s.lo) / (s.hi - s.lo), 0, 1); return s.maxLo + (s.maxHi - s.maxLo) * t;
  };
  /* glicko2 + caps. results may carry a weight w in [0, 1] (the doc's per-pair diminishing returns: the change is scaled by w). */
  X.step = function (p, results, o) {
    var out = X.glicko2(p, results, o), w = 1, i;
    if (results && results.length) { w = 0; for (i = 0; i < results.length; i++) w = Math.max(w, results[i].w === undefined ? 1 : clamp(num(results[i].w, 1), 0, 1)); }
    var d = out.r - p.r, cap = X.maxStep(p.rd, o);
    if (Math.abs(d) > cap) d = d < 0 ? -cap : cap;
    d *= w;                                                                /* the cap first, then the weight: a weight 1/2 event moves at most half the cap */
    var floor = opt(o, 'floor'), rd = clamp(w === 1 ? out.rd : p.rd + (out.rd - p.rd) * w, opt(o, 'rdMin'), opt(o, 'rdMax'));
    return { r: Math.max(floor, p.r + d), rd: rd, vol: out.vol, d: d };
  };

  /* ---------------------------------------------------------------- scoring an outcome (doc 2.2) */
  var M = { partialBase: 0.5, partialSpan: 0.3, winBase: 0.7, winSpan: 0.3, lossSpan: 0.3 };
  X.M = M;
  /* attacker's view of an async raid: repelled 0, partial 0.5 .. 0.8 from the margin m in [0, 1], breached 1 */
  X.raidScore = function (outcome, m) {
    m = clamp(num(m, 0), 0, 1);
    return outcome === 'repelled' ? 0 : outcome === 'breached' ? 1 : M.partialBase + M.partialSpan * m;
  };
  X.defenceScore = function (outcome, m) { return 1 - X.raidScore(outcome, m); };   /* the defender's view of the same raid */
  /* a camp / town fight: a win scores 0.7 .. 1 with the margin (the share of your force still standing), a loss 0 .. 0.3 with how close it was (the share of the enemy you still killed) */
  X.fightScore = function (won, m) {
    m = clamp(num(m, 0.5), 0, 1);
    return won ? M.winBase + M.winSpan * m : M.lossSpan * m;
  };

  /* ---------------------------------------------------------------- cold start (doc 3.4) */
  X.seed = function (localScore, o) {
    var sc = clamp(num(localScore, 0), -1, 1), has = typeof localScore === 'number' && isFinite(localScore);
    return has ? { r: opt(o, 'centre') + 200 * sc, rd: 250, vol: C.vol0, seeded: true } : { r: opt(o, 'centre'), rd: C.rd0, vol: C.vol0, seeded: false };
  };

  /* ---------------------------------------------------------------- opponents of the single-player world (DATA; docs/RATING_SYSTEM.md "Phase 0 status")
     strength = base[tier] + age[effective enemy age] + level[level] + kind[kind] + mulCoef x log2(multiplier), where the multiplier is the adaptive x remote x level strength
     the game actually spawned with. Age: 2 Feudal, 3 Castle, 4 Imperial. A rating of 1000 is "an average player": about even against a tier-2 Medium camp of the Castle Age. */
  var OPP = {
    base: { 1: 600, 2: 800, 3: 1000, 4: 1200 },
    age: { 2: 0, 3: 150, 4: 300 },
    level: { easy: -150, medium: 0, hard: 200 },      /* on top of the age shift the level already causes (Easy: an age behind, Hard: tier 3+ an age ahead) */
    kind: { camp: 0, town: 50, raid: 0 },
    mulCoef: 300,                                     /* the adaptive multiplier (0.7 .. 1.35) is a real change of the enemy's size: +-170 points at the ends */
    mulMax: 400,                                      /* |the multiplier term| never exceeds this */
    rd: 80                                            /* the AI's strength is hand-tuned and known: a small, fixed deviation */
  };
  X.OPP = OPP;
  X.oppRating = function (o) {
    o = o || {}; var t = clamp(Math.round(num(o.tier, 2)), 1, 4), a = clamp(Math.round(num(o.age, 2)), 2, 4), lv = OPP.level[o.level] !== undefined ? o.level : 'medium',
      mu = num(o.mul, 1), mul = mu > 0 ? mu : 1, kd = OPP.kind[o.kind] !== undefined ? o.kind : 'camp';
    var m = clamp(OPP.mulCoef * Math.log(mul) / Math.LN2, -OPP.mulMax, OPP.mulMax);
    return { r: OPP.base[t] + OPP.age[a] + OPP.level[lv] + OPP.kind[kd] + m, rd: OPP.rd, vol: C.vol0 };
  };

  /* ---------------------------------------------------------------- divisions (doc 3.6; DATA) */
  var DIVISIONS = [   /* min = the lowest rating of the division; three tiers (I / II / III) of equal width except the last */
    { key: 'peasant', name: 'Peasant', min: -Infinity, max: 800 }, { key: 'yeoman', name: 'Yeoman', min: 800, max: 1000 }, { key: 'squire', name: 'Squire', min: 1000, max: 1200 },
    { key: 'knight', name: 'Knight', min: 1200, max: 1400 }, { key: 'baron', name: 'Baron', min: 1400, max: 1600 }, { key: 'earl', name: 'Earl', min: 1600, max: 1800 },
    { key: 'duke', name: 'Duke', min: 1800, max: 2000 }, { key: 'king', name: 'King', min: 2000, max: Infinity }
  ];
  X.DIVISIONS = DIVISIONS;
  var ROMAN = ['I', 'II', 'III'];
  X.tierOf = function (r, rd) {
    r = num(r, C.centre); var i = 0; while (i < DIVISIONS.length - 1 && r >= DIVISIONS[i].max) i++;
    var d = DIVISIONS[i], sub = null, prog = 1;
    if (isFinite(d.min) && isFinite(d.max)) { var w = (d.max - d.min) / 3, k = clamp(Math.floor((r - d.min) / w), 0, 2); sub = ROMAN[k]; prog = clamp((r - d.min - k * w) / w, 0, 1); }
    else if (!isFinite(d.min)) { var w0 = 200 / 3, k0 = clamp(Math.floor((r - 600) / w0), 0, 2); sub = ROMAN[k0]; prog = clamp((r - 600 - k0 * w0) / w0, 0, 1); }   /* Peasant: 600 (the floor) to 800 */
    return { key: d.key, name: d.name, sub: sub, index: i, progress: prog, provisional: num(rd, C.rd0) > C.provisionalRd };
  };

  /* ---------------------------------------------------------------- difficulty suggestion (DATA) */
  var LEVEL_HOME = { easy: 700, medium: 1000, hard: 1300 };   /* the rating at which a level is a 50 / 50 fight: its enemies are about 300 points apart (OPP.level + the age shift) */
  var SUGGEST = { minEvents: 8, maxRd: 180, streak: 5, margin: 100, redo: 150, order: ['easy', 'medium', 'hard'] };
  X.LEVEL_HOME = LEVEL_HOME; X.SUGGEST = SUGGEST;
  /* the neighbouring level the rating points at, or null. A level is left only when the rating is `margin` points beyond the midpoint to the next one (hysteresis: "strongly disagrees"). */
  X.suggestFor = function (level, r) {
    var order = SUGGEST.order, i = order.indexOf(level); if (i < 0) return null; r = num(r, C.centre);
    if (i < order.length - 1 && r > (LEVEL_HOME[level] + LEVEL_HOME[order[i + 1]]) / 2 + SUGGEST.margin) return order[i + 1];
    if (i > 0 && r < (LEVEL_HOME[level] + LEVEL_HOME[order[i - 1]]) / 2 - SUGGEST.margin) return order[i - 1];
    return null;
  };
  /* the adaptive difficulty's view of the rating: -1 .. 1, 0 = at home on the chosen level */
  X.skillSignal = function (r, level) { return clamp((num(r, C.centre) - (LEVEL_HOME[level] || LEVEL_HOME.medium)) / 300, -1, 1); };

  var G = typeof globalThis !== 'undefined' ? globalThis : root;
  if (typeof module !== 'undefined' && module.exports) module.exports = X;
  else if (G && typeof G === 'object') G.PE_RATING = X;
})(typeof window !== 'undefined' ? window : this);
