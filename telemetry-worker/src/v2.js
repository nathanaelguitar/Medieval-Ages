// Telemetry V2 (docs/TELEMETRY_V2.md): bucketed, anonymous, cheap. ONE table (V2) is the Worker's allowlist; ios/WebGame/analytics.js carries the same table
// (tests/test_telemetry_v2.py asserts they are identical). Every field is a small integer (an index into a bucket list, see BUCKETS) or a fixed enum;
// anything else drops the event. Nothing here stores free text, an id other than the pe_iid install id (milestones only) or a precise value.
//
// Storage (D1 free tier: 100k ROWS WRITTEN per day, so every design choice below is about writes):
//   agg(d,k,b,g,n)  daily counters, WITHOUT ROWID => one upsert = ONE row written (no secondary index). d = the day (counters) or the install cohort day (milestones, ret).
//                   k = metric, b = packed bucket indexes ("2.3.0"), g = group (platform, mode, flag arm). Several events of one request that hit the same key are summed first.
//   ms(iid,e,...)   one row per install and milestone, PRIMARY KEY (iid,e) WITHOUT ROWID: the once-per-install guard AND the raw record (purged after telemetry_raw_days).
// kind 'ctr' = a counter event (agg only). kind 'ms' = a milestone (raw row + cohort counter, counted only the first time: retries and double sends are harmless).
const MODES = ['camp', 'skirm', 'world'], WHY = ['win', 'loss', 'resign', 'destroyed', 'stranded'];
export const V2 = {
  d_day:    { k: 'ctr', f: { lang: ['en', 'es', 'other'] } },                                                  // once per install and calendar day (launch)
  d_sess:   { k: 'ctr', f: { dur: 6, bm: 2 } },                                                               // a foreground span ended: duration bucket, was a match running
  d_perf:   { k: 'ctr', f: { p50: 4, p95: 4, lf: 4, mem: 2, ld: 4, af: 3, dc: 3, os: 11, sc: 4 } },            // once per install and day
  d_snap:   { k: 'ctr', f: { mode: MODES, pop: 5, bld: 5, rs: 5, q: 2, rep: 2, atk: 2, map: 2, dip: 2, inp: ['ptr', 'key', 'both'], snd: ['on', 'off'] } },   // the 5-minute checkpoint
  d_tutq:   { k: 'ctr', f: { step: 41 } },                                                                    // the app was backgrounded during the tutorial: the step it was on
  d_set:    { k: 'ctr', f: { s: ['sound', 'music', 'stats'], v: ['on', 'off'] } },                            // a setting changed ('stats' is only ever sent when turned ON)
  d_end:    { k: 'ctr', f: { mode: MODES, why: WHY } },                                                       // a match / world ended
  m_act:    { k: 'ms', f: { tt: 5 } },                                                                        // time to the first tap or key
  m_match:  { k: 'ms', f: { mode: ['camp', 'skirm', 'tut'], dur: 6 } },                                       // first match finished: mode and duration
  m_wtap:   { k: 'ms', f: {} },                                                                               // open world: the World card was tapped
  m_wciv:   { k: 'ms', f: { civ: 'civ' } },                                                                   // a civ was picked
  m_wstart: { k: 'ms', f: { civ: 'civ' } },                                                                   // the world started
  m_5min:   { k: 'ms', f: { acts: 4 } },                                                                      // taps in the first 5 minutes of the world
  m_age:    { k: 'ms', key: 'age', f: { age: ['castle', 'imperial'], mins: 6 } },
  m_raidw:  { k: 'ms', f: { mins: 6 } },                                                                      // first raid warning
  m_raido:  { k: 'ms', f: { out: ['repelled', 'partial', 'breached'], mins: 6 } },                            // first raid outcome
  m_town:   { k: 'ms', key: 'st', f: { st: ['found', 'attacked', 'plundered', 'subjugated'], mins: 6 } },
  m_monk:   { k: 'ms', key: 'st', f: { st: ['monastery', 'monk'], mins: 6 } },
  m_army:   { k: 'ms', key: 'at', f: { at: ['10', '20', '40'], army: 6 } },                                   // army size bucket at 10/20/40 minutes
  m_defeat: { k: 'ms', f: { why: WHY, ses: 4 } },                                                             // first defeat: reason and sessions so far
};
// Bucket index -> label (the dashboard shows these; the wire only ever carries the index). The upper bounds are the client's cut points (analytics.js).
export const BUCKETS = {
  tt:   ['<5s', '5-15s', '15-60s', '1-3m', '3m+'],
  dur:  ['<30s', '30-120s', '2-5m', '5-15m', '15-30m', '30m+'],
  mins: ['0-5', '5-10', '10-20', '20-40', '40-60', '60+'],
  ft:   ['<17ms', '17-25ms', '25-40ms', '40ms+'],
  lf:   ['0', '1-5', '6-30', '31+'],
  ld:   ['<1s', '1-3s', '3-8s', '8s+'],
  af:   ['0', '1-2', '3+'],
  pop:  ['0-9', '10-19', '20-39', '40-79', '80+'],
  bld:  ['0-4', '5-9', '10-19', '20-39', '40+'],
  rs:   ['<500', '500-1k', '1k-3k', '3k-10k', '10k+'],
  army: ['0', '1-9', '10-24', '25-49', '50-99', '100+'],
  ses:  ['1', '2', '3-4', '5+'],
  acts: ['0', '1-5', '6-20', '21+'],
  dc:   ['low', 'mid', 'high'],
  os:   ['ios<16', 'ios16', 'ios17', 'ios18', 'ios19+', 'and<10', 'and10-11', 'and12-13', 'and14+', 'web', 'other'],
  sc:   ['<360', '360-430', '430-700', '700+'],
};
// The flags whose values form the "arm" string every v2 event carries (one 0/1 per flag, in this order): the flag-arm comparison on the dashboard.
export const ARM_FLAGS = ['referral_ui', 'referral_promo_card', 'notify_prompt', 'push_ui', 'store_ui', 'updates_ui'];
export const RET_DAYS = [0, 1, 2, 3, 4, 5, 6, 7, 10, 14, 21, 30];
const FIELD_OK = (spec, v) => typeof spec === 'number' ? Number.isInteger(v) && v >= 0 && v < spec
  : Array.isArray(spec) ? typeof v === 'string' && spec.includes(v) : spec === 'civ' ? typeof v === 'string' && /^[a-z]{3,4}$/.test(v) : false;
// Returns the cleaned payload (only the known fields, plus the arm `a`), or null when anything is invalid or missing.
export function cleanV2(name, p) {
  const spec = V2[name]; if (!spec) return undefined;
  p = p && typeof p === 'object' ? p : {};
  const o = {};
  for (const [f, s] of Object.entries(spec.f)) { if (!FIELD_OK(s, p[f])) return null; o[f] = p[f]; }
  if (p.a !== undefined && !/^[01]{1,8}$/.test(String(p.a))) return null;
  o.a = p.a === undefined ? '' : String(p.a);
  return o;
}
// Install sampling: the same 16-bit slice of the random install id on the client and here, so a sampled install is complete (its funnel is whole).
export const inSample = (iid, pct) => pct >= 100 ? true : pct <= 0 ? false : (parseInt(String(iid).slice(0, 4), 16) % 100) < pct;
export const cohortOf = (nowMs, day) => new Date(nowMs - Math.max(0, Math.min(3650, day | 0)) * 864e5).toISOString().slice(0, 10);

export const AGG_SQL = 'INSERT INTO agg (d,k,b,g,n) VALUES (?,?,?,?,?) ON CONFLICT(d,k,b,g) DO UPDATE SET n=n+excluded.n';
// milestone counter: only when this install has no row yet (runs BEFORE the ms insert in the same batch)
export const MS_AGG_SQL = 'INSERT INTO agg (d,k,b,g,n) SELECT ?,?,?,?,1 WHERE NOT EXISTS (SELECT 1 FROM ms WHERE iid=? AND e=?) ON CONFLICT(d,k,b,g) DO UPDATE SET n=n+1';
export const MS_SQL = 'INSERT OR IGNORE INTO ms (iid,e,at,day,plat,ver,b,a) VALUES (?,?,unixepoch(),?,?,?,?,?)';

// body: the parsed beacon; cfg: buildConfig() result. Returns a list of [sql, args] (empty when v2 is off, the install is outside the sample, or nothing is valid).
export function toV2(body, cfg, nowMs) {
  const iid = String(body.iid ?? '').slice(0, 32);
  if (!/^[0-9a-f]{16}$/.test(iid) || !cfg.telemetry_v2 || !inSample(iid, cfg.telemetry_sample)) return [];
  const plat = ['ios', 'android', 'web'].includes(body.plat) ? body.plat : 'other', ver = String(body.v ?? '').slice(0, 16);
  const day = Math.max(0, Math.min(3650, Math.round(+body.day) || 0)), today = new Date(nowMs).toISOString().slice(0, 10), cohort = cohortOf(nowMs, day);
  const agg = new Map(), ms = [], seen = new Set();
  const bump = (d, k, b, g) => { const key = d + '\u0001' + k + '\u0001' + b + '\u0001' + g; agg.set(key, (agg.get(key) || 0) + 1); };
  for (const x of (Array.isArray(body.ev) ? body.ev : []).slice(0, 40)) {
    if (!x || !V2[x.e]) continue;
    const p = cleanV2(x.e, x.p); if (!p) continue;
    const sp = V2[x.e], name = x.e.slice(2), a = p.a;
    if (sp.k === 'ms') {
      const kv = sp.key ? p[sp.key] : '', e = sp.key ? x.e + '.' + kv : x.e, b = Object.keys(sp.f).filter((f) => f !== sp.key).map((f) => p[f]).join('.');
      if (seen.has(e)) continue; seen.add(e);   // two copies in one request: the first wins (the SQL guard covers separate requests)
      ms.push({ e, k: 'ms.' + name + (sp.key ? '.' + kv : ''), b, a });
    } else if (x.e === 'd_day') { bump(today, 'dau', p.lang, plat + '.' + a); if (RET_DAYS.includes(day)) bump(cohort, 'ret', String(day), a); }
    else if (x.e === 'd_perf') {
      bump(today, 'perf', [p.p50, p.p95, p.lf, p.mem].join('.'), plat + '.' + p.dc);
      bump(today, 'env', [p.ld, p.af, p.os, p.sc].join('.'), plat);
    } else if (x.e === 'd_snap') {
      bump(today, 'snap.eco', [p.pop, p.bld, p.rs].join('.'), p.mode);
      bump(today, 'snap.use', '' + p.q + p.rep + p.atk + p.map + p.dip + '.' + p.inp + '.' + p.snd, p.mode);
    } else bump(today, name, Object.keys(sp.f).map((f) => p[f]).join('.'), plat);
  }
  const out = [];
  for (const m of ms) {
    out.push([MS_AGG_SQL, [cohort, m.k, m.b, m.a, iid, m.e]]);
    out.push([MS_SQL, [iid, m.e, day, plat, ver, m.b, m.a]]);
  }
  for (const [key, n] of agg) { const [d, k, b, g] = key.split('\u0001'); out.push([AGG_SQL, [d, k, b, g, n]]); }
  return out;
}
// The first-session funnel steps of v1 ('order', 'contact'), recorded once per install as milestones instead of a raw row per session.
export function legacyMs(iid, e, body, nowMs) {
  const day = Math.max(0, Math.min(3650, Math.round(+body.day) || 0));
  const plat = ['ios', 'android', 'web'].includes(body.plat) ? body.plat : 'other';
  return [[MS_AGG_SQL, [cohortOf(nowMs, day), 'ms.' + e, '', '', iid, e]], [MS_SQL, [iid, e, day, plat, String(body.v ?? '').slice(0, 16), '', '']]];
}
