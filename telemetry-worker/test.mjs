import w, { toRows, toFeedback, toNotify } from './src/index.js';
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
const fb = toFeedback({ iid: 'a1b2c3d4e5f60718', plat: 'ios', rating: 2, tags: ['Intro too long', 'evil'], msg: 'x'.repeat(900), src: 'pause', lv: 1, started: true });
assert.equal(fb[4], 2); assert.equal(fb[5], 'Intro too long'); assert.equal(fb[6].length, 500); assert.equal(fb[9], 1);
assert.equal(toFeedback({ iid: 'a1b2c3d4e5f60718' }), null); assert.equal(toFeedback({ iid: 'bad', rating: 5 }), null);
const stmts = [];
const db = { prepare: (q) => ({ bind: (...a) => ({ first: async () => ({ n: 0 }), run: async () => stmts.push([q, a]) }) }) };
const rf = await w.fetch(new Request('https://x/feedback', { method: 'POST', body: JSON.stringify({ iid: 'a1b2c3d4e5f60718', rating: 3, msg: 'hi' }) }), { DB: db });
assert.equal(rf.status, 204); assert.equal(stmts.length, 1); assert.match(stmts[0][0], /INSERT INTO feedback/);
const full = { prepare: () => ({ bind: () => ({ first: async () => ({ n: 5 }), run: async () => assert.fail('over limit') }) }) };
assert.equal((await w.fetch(new Request('https://x/feedback', { method: 'POST', body: JSON.stringify({ iid: 'a1b2c3d4e5f60718', rating: 3 }) }), { DB: full })).status, 204);
console.log('worker ok');
{ const n = toNotify({ email: ' A@B.com ', on: 1, plat: 'web', lang: 'es-MX' });
  assert.deepEqual(n, { email: 'a@b.com', on: 1, plat: 'web', lang: 'es-MX' });
  assert.equal(toNotify({ email: 'nope' }), null); assert.equal(toNotify({}), null); }
console.log('notify ok');
