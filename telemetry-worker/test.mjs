import w, { toRows } from './src/index.js';
import assert from 'node:assert/strict';
const good = { iid: 'a1b2c3d4e5f60718', sid: 'xyz', plat: 'ios', day: 1, w: 844, h: 390, dpr: 3,
  ev: [{ e: 'tut', t: 5000, p: { i: 3, d: 14 } }, { e: 'bg', t: 9000, p: { st: 'tut3', lv: 1, t: 61 } }, { e: 'evil', t: 1, p: {} }] };
const pts = toRows(good);
assert.equal(pts.length, 2); assert.equal(pts[0][5], 'tut'); assert.equal(pts[0][11], 14); assert.equal(pts[1][7], 'tut3');
assert.equal(toRows({ iid: 'nope', ev: good.ev }).length, 0);
const written = [];
const r = await w.fetch(new Request('https://x/', { method: 'POST', body: JSON.stringify(good) }), { DB: { prepare: () => ({ bind: (...a) => a }), batch: async rs => written.push(...rs) } });
assert.equal(r.status, 204); assert.equal(written.length, 2);
assert.equal((await w.fetch(new Request('https://x/', { method: 'POST', body: 'x'.repeat(9000) }), {})).status, 413);
console.log('worker ok');
