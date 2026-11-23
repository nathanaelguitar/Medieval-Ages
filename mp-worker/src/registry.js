// @ts-check
// Registry Durable Object (singleton "global"): daily room counter, usage guard, kill switch, stats.
// Every call from the Worker or a Room is one billed DO request, so Rooms report only every REPORT_MS.
import { DurableObject } from "cloudflare:workers";
import { cfg, guardState } from "./lib.js";

function freshDay(date) {
  return { date, created: 0, started: 0, ended: 0, reqs: 0, gbs: 0, msgIn: 0, msgOut: 0, bytesIn: 0, bytesOut: 0, turns: 0, desyncs: 0, d1Rows: 0, forfeits: 0, refused: { kill_switch: 0, daily_cap: 0, usage_guard: 0, ip_cap: 0 } };
}

export class Registry extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.c = cfg(env);
    /** @type {any} */ this.day = null;
    /** @type {boolean|null} */ this.kill = null;
    /** @type {Map<string, number>} best-effort per-IP rooms/day (memory only) */ this.ips = new Map();
    ctx.blockConcurrencyWhile(async () => {
      this.kill = (await ctx.storage.get("kill")) ?? false;
      this.day = (await ctx.storage.get("day")) ?? null;
    });
  }

  rollover() {
    const today = new Date().toISOString().slice(0, 10);
    if (!this.day || this.day.date !== today) {
      this.day = freshDay(today);
      this.ips.clear();
    }
    return this.day;
  }

  /** Decide whether a new room may be created. Persists the created counter (1 row write). */
  async reserve(/** @type {string} */ ip) {
    const d = this.rollover();
    const refuse = async (reason) => {
      d.refused[reason]++;
      await this.ctx.storage.put("day", d);
      return { ok: false, reason };
    };
    if (this.kill || this.c.MP_DISABLED === "1") return refuse("kill_switch");
    if (d.created >= this.c.MAX_ROOMS_PER_DAY) return refuse("daily_cap");
    if (guardState(this.c, d).blocked) return refuse("usage_guard");
    const n = (this.ips.get(ip) || 0) + 1;
    if (n > this.c.ROOMS_PER_IP_DAY) return refuse("ip_cap");
    this.ips.set(ip, n);
    d.created++;
    await this.ctx.storage.put("day", d);
    return { ok: true };
  }

  async report(/** @type {any} */ r) {
    const d = this.rollover();
    d.reqs += r.reqs || 0;
    d.gbs += r.gbs || 0;
    if (r.final) {
      d.ended++;
      for (const k of ["msgIn", "msgOut", "bytesIn", "bytesOut", "turns", "desyncs", "d1Rows"]) d[k] += r[k] || 0;
      if (r.forfeit) d.forfeits++;
    }
    await this.ctx.storage.put("day", d);
    return { ok: true };
  }

  async stats() {
    const d = this.rollover();
    return { kill: this.kill, day: d, guard: guardState(this.c, d), caps: { maxRoomsPerDay: this.c.MAX_ROOMS_PER_DAY, guardFraction: this.c.GUARD_FRACTION } };
  }

  async setKill(/** @type {boolean} */ on) {
    this.kill = !!on;
    await this.ctx.storage.put("kill", this.kill);
    return { kill: this.kill };
  }

  async isKilled() {
    return !!this.kill;
  }
}
