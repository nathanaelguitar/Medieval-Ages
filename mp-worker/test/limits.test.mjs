import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { startServer } from "./helpers.mjs";

test("kill switch (admin), daily room cap and per-IP rate limit", async () => {
  const srv = await startServer({ MAX_ROOMS_PER_DAY: 5, CREATE_PER_MIN_IP: 9, ROOMS_PER_IP_DAY: 50 });
  try {
    assert.equal((await srv.admin("/v1/mp/admin/kill", "POST", { on: true })).body.kill, true);
    let r = await srv.post("/v1/mp/create", {});
    assert.equal(r.status, 503); assert.equal(r.body.reason, "kill_switch");
    await srv.admin("/v1/mp/admin/kill", "POST", { on: false });
    for (let i = 0; i < 5; i++) assert.equal((await srv.post("/v1/mp/create", {})).status, 200, "room " + i); // attempts 2..6
    r = await srv.post("/v1/mp/create", {}); // attempt 7
    assert.equal(r.status, 503); assert.equal(r.body.reason, "daily_cap");
    r = await srv.post("/v1/mp/create", {}); // 8
    assert.equal(r.body.reason, "daily_cap");
    r = await srv.post("/v1/mp/create", {}); // 9
    r = await srv.post("/v1/mp/create", {}); // 10 > 9/min
    assert.equal(r.status, 429); assert.equal(r.body.error, "rate_limited");
    const st = (await srv.admin("/v1/mp/admin/stats")).body.registry;
    assert.equal(st.day.created, 5); assert.equal(st.day.refused.daily_cap >= 2, true); assert.equal(st.day.refused.kill_switch, 1);
  } finally { await srv.stop(); }
});

test("usage guard refuses new rooms when estimated usage passes the fraction", async () => {
  const srv = await startServer({ ACCOUNT_REQ_BASELINE: 61000, GUARD_FRACTION: 0.6 });
  try {
    const r = await srv.post("/v1/mp/create", {});
    assert.equal(r.status, 503); assert.equal(r.body.reason, "usage_guard");
    const g = (await srv.admin("/v1/mp/admin/stats")).body.registry.guard;
    assert.equal(g.blocked, true);
  } finally { await srv.stop(); }
});

test("MP_DISABLED=1 env flag refuses everything but health/admin", async () => {
  const srv = await startServer({ MP_DISABLED: 1 });
  try {
    assert.equal((await srv.post("/v1/mp/create", {})).status, 503);
    assert.equal((await srv.post("/v1/mp/join", { room: "AAAAAA", secret: "x" })).status, 503);
    assert.equal((await srv.get("/v1/mp/health")).body.disabled, true);
  } finally { await srv.stop(); }
});

test("per-IP create rate limit uses a per-minute window", async () => {
  const srv = await startServer({ CREATE_PER_MIN_IP: 3 });
  try {
    const codes = [];
    for (let i = 0; i < 5; i++) codes.push((await srv.post("/v1/mp/create", {})).status);
    assert.deepEqual(codes, [200, 200, 200, 429, 429]);
  } finally { await srv.stop(); }
});
