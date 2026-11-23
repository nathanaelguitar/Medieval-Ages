// Shared by node and the browsers (plain script, no modules). Returns {fn: Float64Array(N)} for every Math function under test.
(function (g) {
  const FNS = ["sin", "cos", "tan", "atan2", "atan", "pow", "exp", "log", "sqrt", "hypot", "asin", "acos", "sinh", "cbrt", "log2", "expm1"];
  function compute(N) {
    let s = 0x9e3779b9 >>> 0;
    const rnd = () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
    const res = {};
    for (const f of FNS) res[f] = new Float64Array(N);
    for (let i = 0; i < N; i++) {
      // angle-like inputs: mostly the game range [-2pi, 2pi], 20% larger [-1000,1000]
      const a = (rnd() - 0.5) * (i % 5 === 0 ? 2000 : 12.566370614359172);
      const u = (rnd() - 0.5) * 200, v = (rnd() - 0.5) * 200;
      const p = 0.01 + rnd() * 10, q = (rnd() - 0.5) * 10;
      const e = (rnd() - 0.5) * 40;
      res.sin[i] = Math.sin(a); res.cos[i] = Math.cos(a); res.tan[i] = Math.tan(a);
      res.atan2[i] = Math.atan2(u, v); res.atan[i] = Math.atan(u);
      res.pow[i] = Math.pow(p, q); res.exp[i] = Math.exp(e); res.log[i] = Math.log(p * 100);
      res.sqrt[i] = Math.sqrt(p * 100); res.hypot[i] = Math.hypot(u, v);
      const c = (rnd() - 0.5) * 2; res.asin[i] = Math.asin(c); res.acos[i] = Math.acos(c);
      res.sinh[i] = Math.sinh(q); res.cbrt[i] = Math.cbrt(u); res.log2[i] = Math.log2(p * 100); res.expm1[i] = Math.expm1(q);
    }
    return res;
  }
  g.MATHGEN = { FNS, compute };
})(typeof globalThis !== "undefined" ? globalThis : window);
