#!/usr/bin/env python3
"""Mid-match resync, end to end, on two live pages (Chromium + WebKit).

What this proves. Two full game pages are started through the real PE_MP.init({seed}) path in
relay mode and kept in lockstep by a Python relay that mirrors the Worker: one TURNS record per
turn, delivered in MAX_BATCH=16 frames. The guest is then held (PE_MP.hold, no TURNS delivered)
for --pause-turns turns while the host keeps playing. Match time passes the 64-turn mp-core
ring, because the harness supplies empty guest payloads during the pause (the production relay
holds the barrier instead; this test isolates the client's replay path).

On resume the guest receives the host's SNAPSHOT(0) start bytes and the relay's whole replay
(turns 2..N in 16-record frames, with no pacing). It must catch up, rebuild every per-turn hash,
and agree with the host afterwards, without a reload, a desync or a result. Both then play on
for --after turns with real payloads.

The harness stands in for the relay, so no forfeit or dispute decision exists here. The test
asserts the client state that precedes one: no desync, no MP.result, same page identity.

    python3 tests/test_mp_resync.py [--browser chromium] [--guest-browser webkit]
                                    [--warmup 30] [--pause-turns 700] [--after 20]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try:
    import sys as _s
    import pathlib as _p
    _s.path.insert(0, str(next(p for p in _p.Path(__file__).resolve().parents if (p / "tests" / "pw_common.py").exists()) / "tests"))
    import pw_common  # noqa: E402,F401 (blocks the production Worker hosts)
except Exception:
    print("WARNING: tests/pw_common.py not found, production Worker hosts are NOT blocked", file=sys.stderr)

from playwright.sync_api import sync_playwright

from test_mounted_shooters import run, SETUP, open_game

SEED = 20261127
MAX_BATCH = 16  # mp-worker/src/lib.js MAX_BATCH

INIT = """(([seat, seed]) => PE_MP.load().then(() => {
  window.__out = [];
  window.__boot = String(Date.now()) + ':' + seat;
  PE_MP.init({ seat: seat, seats: 2, seed: seed, seedHi: 0, delay: 2, tpt: 2, hashEvery: 1, relay: true,
    onPayload: function (p) { window.__out.push([p.turn, Array.from(p.bytes)]); } });
  /* PE_MP.on STAYS true. Clearing it to stop the page driving turns also switches on two single-player
     branches inside the step (the sprite gate in index.html that holds a finished unit at q.t=q.total, and
     aiThink): a live host and a replaying guest then differ by whole turns purely on when a sprite landed.
     The page calls PE_MP.frame from its animation loop even while paused in MP, so gate that call instead
     and drive the runner only from __step(). */
  var realFrame = PE_MP.frame;
  window.__drive = false;
  PE_MP.frame = function (dt) { if (window.__drive) realFrame.call(PE_MP, dt); };
  window.__step = function (dt) { window.__drive = true; try { realFrame.call(PE_MP, dt); } finally { window.__drive = false; } };
  PE_MP.hold = true;
  return { turn: PE_MP.turn(), boot: window.__boot, calls: PE_MP.X.mp_rng_calls() };
}))"""

PACK0 = """(() => PE_MP.snapshotPack().then(function (s) {
  window.__snap0 = new Uint8Array(PE_MP.X.memory.buffer, PE_MP.X.mp_snapbuf(), s.bytes).slice();
  return { bytes: s.bytes, chunks: s.chunks, data: Array.from(window.__snap0) };
}))"""

LOAD0 = """((a) => {
  var d = Uint8Array.from(a);
  new Uint8Array(PE_MP.X.memory.buffer, PE_MP.X.mp_snapbuf(), d.length).set(d);
  return { len: d.length, seal: PE_MP.X.mp_snap_seal(d.length), ready: PE_MP.snapshotReady() };
})"""

APPLY0 = """(([t, e, x]) => PE_MP.snapshotApply(t, e, x).then(function (r) {
  PE_MP.hold = false;
  paused = true;   /* keep the page's own update loop from racing the manual runner */
  return { ok: !!r, turn: PE_MP.turn(), epoch: PE_MP.X.mp_epoch(), ticks: PE_MP.stats.ticks };
}))"""

STEP1 = """(() => { window.__step(0.051); return PE_MP.turn(); })"""

DRAIN = """(() => window.__out.splice(0))"""

DELIVER = """((r) => PE_MP.turns([r]))"""

STATE = """(() => ({ turn: PE_MP.turn(), ticks: PE_MP.stats.ticks, stalls: PE_MP.stats.stalls,
  desync: PE_MP.desync, result: PE_MP.result || null, boot: window.__boot,
  hashes: Object.keys(PE_MP.hashes).length }))"""

HASHES = """(() => PE_MP.hashes)"""

CMD = """(() => {
  var mine = units.filter(function (u) { return u.team === PE_MP.seat && !u.dead && !u.garrisoned; });
  var ids = mine.filter(function (u) { return u.type !== 'vill'; }).slice(0, 3).map(function (u) { return u.id; });
  /* after a long pause the army may be gone; a villager's move is still a real order that both pages carry */
  if (!ids.length) ids = mine.slice(0, 3).map(function (u) { return u.id; });
  if (!ids.length) return { sent: 0, ids: [] };
  return { sent: PE_MP.cmd('amove', { ids: ids, x: 26 + 4 * PE_MP.seat, y: 32 + 4 * PE_MP.seat }), ids: ids };
})"""

# Record the payload bytes each page hands to mp-core, per (turn, seat), with an FNV-1a of the bytes.
# The wasm exports are frozen in both engines (Object.isFrozen(Instance.exports) === true), so a wrapper on
# X.mp_payload_in is silently discarded. The last JS boundary that still owns the bytes is PE_MP.turns, which
# either feeds a record now or queues it in MP.pend for MP.drainTurns to feed later; hook both and record each
# record exactly once, at the moment it is fed. These bytes show what was in flight; the hashes decide agreement.
PIN = """(() => {
  window.__pin = [];
  function rec(r) {
    for (var s = 0; s < 2; s++) {
      var pay = s ? r.guest : r.host, h = 2166136261, i;
      if (!pay) continue;
      for (i = 0; i < pay.length; i++) h = Math.imul(h ^ pay[i], 16777619);
      window.__pin.push([r.n, s, pay.length, 1, h >>> 0]);
    }
  }
  var origTurns = PE_MP.turns, origDrain = PE_MP.drainTurns;
  PE_MP.turns = function (records) {
    var p0 = PE_MP.pend.length, out = origTurns.call(PE_MP, records), i;
    if (PE_MP.pend.length === p0) for (i = 0; i < records.length; i++) rec(records[i]);   /* fed now, not queued */
    return out;
  };
  PE_MP.drainTurns = function () {
    var before = PE_MP.pend.slice(), out = origDrain.call(PE_MP), fed = before.length - PE_MP.pend.length, i;
    for (i = 0; i < fed; i++) rec(before[i]);
    return out;
  };
  return true;
})()"""

PIN_RESET = "(() => { window.__pin = []; return true; })()"

PIN_GET = "(() => window.__pin)"

# Host keeps playing alone. Every payload it emits for turn t is echoed back with an empty guest
# payload, which is what the relay would need to keep advancing while the guest's JS is suspended.
HOST_ADVANCE = """(([target]) => {
  var log = [], guard = 0;
  function take() {
    var o = window.__out.splice(0), i, t;
    for (i = 0; i < o.length; i++) {
      t = o[i][0];
      var g = (window.__guestpay && window.__guestpay[t]) || [];
      PE_MP.turns([{ n: t, host: o[i][1], guest: g }]);
      log.push({ n: t, host: o[i][1], guest: g });
    }
  }
  while (PE_MP.turn() < target && guard++ < (target + 8) * 20) {
    window.__step(0.051);
    take();
  }
  take();
  return { turn: PE_MP.turn(), ticks: PE_MP.stats.ticks, stalls: PE_MP.stats.stalls,
    epoch: PE_MP.X.mp_epoch(), desync: PE_MP.desync, result: PE_MP.result || null,
    log: log, hashes: Object.keys(PE_MP.hashes).length };
})"""

# Guest resume, the relay log_gap path: SNAPSHOT(0), then the whole log in MAX_BATCH frames with
# no pacing, then run until caught up.
GUEST_RESUME = """(([data, turn, expect, log, target]) => {
  var d = Uint8Array.from(data);
  new Uint8Array(PE_MP.X.memory.buffer, PE_MP.X.mp_snapbuf(), d.length).set(d);
    PE_MP.X.mp_snap_seal(d.length);
    var epoch = (PE_MP.X.mp_epoch() + 1) & 255;
  return PE_MP.snapshotApply(turn, epoch, expect).then(function (r) {
    var i;
    PE_MP.applied = [];   /* diagnostic: commands the replay actually applies, for comparison with the host */
    for (i = 0; i < log.length; i += 16) PE_MP.turns(log.slice(i, i + 16));
    PE_MP.hold = false;
    paused = true;   /* keep the page's own update loop from racing the replay */
    var guard = 0;
    while (PE_MP.turn() < target && guard++ < (target + 16) * 20) window.__step(0.051);
    return { ok: !!r, turn: PE_MP.turn(), ticks: PE_MP.stats.ticks, stalls: PE_MP.stats.stalls,
      epoch: PE_MP.X.mp_epoch(), hashes: Object.keys(PE_MP.hashes).length, applied: PE_MP.applied.length };
  });
})"""

APPLIED = """(() => PE_MP.applied)"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", default="chromium")
    ap.add_argument("--guest-browser", default="webkit")
    ap.add_argument("--warmup", type=int, default=30)
    ap.add_argument("--pause-turns", type=int, default=700, help="turns the guest is held; 700 turns = 70 s at 100 ms")
    ap.add_argument("--after", type=int, default=20)
    a = ap.parse_args()

    errors, fails = [], []

    def check(ok, msg):
        print(("PASS " if ok else "FAIL ") + msg, flush=True)
        if not ok:
            fails.append(msg)

    def drain(page):
        return [(int(t), pay) for t, pay in page.evaluate(DRAIN)]

    def deliver(page, rec):
        return page.evaluate(DELIVER, rec)

    def pin_map(pin):
        """Last accepted (bytes, fnv) per (turn, seat) from the mp_payload_in wrapper."""
        m = {}
        for t, seat, ln, ret, h in pin:
            if ret <= 1:   # MP_OK or MP_DUP
                m[(int(t), int(seat))] = (int(ln), int(h))
        return m

    def seats_at(m, t):
        return (m.get((t, 0)), m.get((t, 1)))

    def exchange(pages, stores, delivered, records, target, commands_at=None, guard_scale=20):
        """Mirror the Worker: pair host/guest payloads for each turn, deliver one TURNS record."""
        guard = 0
        last, stuck = None, 0
        while guard < (target + 10) * guard_scale:
            guard += 1
            st = [p.evaluate(STATE) for p in pages]
            cur = min(s["turn"] for s in st)
            if cur >= target:
                break
            if cur == last:
                stuck += 1
                if stuck > 150:
                    print(f"STALL exchange at turn {cur} (target {target})", flush=True)
                    break
            else:
                last, stuck = cur, 0
            for i, p in enumerate(pages):
                p.evaluate(STEP1)
            for i, p in enumerate(pages):
                for t, pay in drain(p):
                    old = stores[i].get(t)
                    if old is not None and old != pay:
                        check(False, f"seat {i} emitted two payloads for turn {t}")
                    stores[i][t] = pay
            for t in sorted(set(stores[0]) & set(stores[1])):
                if t in delivered:
                    continue
                rec = {"n": t, "host": stores[0][t], "guest": stores[1][t]}
                for p in pages:
                    deliver(p, rec)
                delivered.add(t)
                records.append(rec)
            if commands_at and st[0]["turn"] >= commands_at and "cmd" not in delivered:
                sent = [p.evaluate(CMD) for p in pages]
                print(f"warmup orders: {sent}", flush=True)
                check(all(s["sent"] > 0 for s in sent), f"both seats issued a real order before the pause {sent}")
                delivered.add("cmd")
        return guard

    with sync_playwright() as pw:
        br0 = getattr(pw, a.browser).launch()
        br1 = getattr(pw, a.guest_browser).launch()
        ctx0 = br0.new_context(viewport={"width": 1100, "height": 620})
        ctx1 = br1.new_context(viewport={"width": 1100, "height": 620})
        page0 = open_game(ctx0, "spa", "fra", errors)
        page1 = open_game(ctx1, "spa", "fra", errors)
        pages = [page0, page1]
        for p in pages:
            run(p, SETUP, ["spa", "fra", 6])

        # Same seed, same start: relay STEP 0. The host packs turn 0 and both pages hydrate it.
        boots = []
        for seat, p in enumerate(pages):
            st = run(p, INIT, [seat, SEED])
            boots.append(st["boot"])
            print(f"seat {seat}: {st}")
            check(st["calls"] == 0, f"seat {seat} starts from the match seed, not a test seed")
        pack = page0.evaluate(PACK0)
        print(f"start snapshot: {pack['bytes']} bytes gzip in {pack['chunks']} chunks")
        check(pack["bytes"] < 131072, f"start snapshot fits the 128 KiB cap ({pack['bytes']} bytes)")
        l0 = page0.evaluate(LOAD0, pack["data"])
        l1 = page1.evaluate(LOAD0, pack["data"])
        check(l0["seal"] == pack["chunks"] and l1["seal"] == pack["chunks"],
              f"both pages sealed the SNAPSHOT(0) bytes {l0} {l1}")
        for p in pages:
            r = p.evaluate(APPLY0, [0, 1, 2])
            check(r["ok"] and r["turn"] == 0, f"snapshotApply(0, epoch 1, expect 2) -> {r}")
        for p in pages:
            p.evaluate(PIN)

        stores = [{}, {}]
        delivered = set()
        records = []
        exchange(pages, stores, delivered, records, a.warmup, commands_at=6)
        st = [p.evaluate(STATE) for p in pages]
        print("warmup:", st)
        check(all(s["turn"] >= a.warmup for s in st), f"both seats reached turn {a.warmup}: {[s['turn'] for s in st]}")
        check(all(s["desync"] is None and s["result"] is None for s in st), f"no desync or result in warmup {st}")

        # One last exchange so every payload the warmup produced is in the log. Unpaired host
        # payloads are put back in __out so HOST_ADVANCE sees them; the guest's real payloads are
        # handed to it as __guestpay so the pause does not drop the guest's last commands.
        for i, p in enumerate(pages):
            for t, pay in drain(p):
                stores[i][t] = pay
        for t in sorted(set(stores[0]) & set(stores[1])):
            if t not in delivered:
                rec = {"n": t, "host": stores[0][t], "guest": stores[1][t]}
                for p in pages:
                    deliver(p, rec)
                delivered.add(t)
                records.append(rec)
        unpaired = [[t, stores[0][t]] for t in sorted(stores[0]) if t not in delivered]
        page0.evaluate("(a) => { window.__out = a; window.__guestpay = {}; }", unpaired)
        page0.evaluate("(m) => { window.__guestpay = m; }", {str(t): pay for t, pay in stores[1].items()})

        guest_before = page1.evaluate(STATE)
        pause_turn = guest_before["turn"]
        page1.evaluate("(() => { PE_MP.hold = true; return true; })()")
        check(guest_before["desync"] is None and guest_before["result"] is None,
              f"seat 1 is healthy at the pause, turn {pause_turn}")

        # Seat 0 plays on while seat 1 is suspended. Match time passes 64+ turns.
        target = pause_turn + a.pause_turns
        pause_cmd = page0.evaluate(CMD)
        check(pause_cmd["sent"] > 0, f"the host issued a real order during the pause {pause_cmd}")
        host_adv = page0.evaluate(HOST_ADVANCE, [target])
        print(f"host after pause: turn {host_adv['turn']}, ticks {host_adv['ticks']}, "
              f"stalls {host_adv['stalls']}, hashes {host_adv['hashes']}, replayed {len(host_adv['log'])} turns")
        check(host_adv["turn"] >= target, f"host advanced past the 64-turn ring: {host_adv['turn']} >= {target}")
        check(host_adv["desync"] is None, "host did not flag a desync during the pause")
        check("cmd" in delivered, "the host issued a command before the pause")
        pause_orders = [(int(r["n"]), len(r["host"]), len(r["guest"])) for r in host_adv["log"] if len(r["host"]) > 1]
        check(bool(pause_orders), f"the pause log carries a non-empty host payload {pause_orders[:5]}")

        # The host issues one more order during the pause; it travels only in the replay log.
        run(page0, CMD)
        # Flush that order into a payload the log can carry.
        extra = page0.evaluate(HOST_ADVANCE, [host_adv["turn"] + 6])
        host_adv["log"].extend(extra["log"])
        host_adv["turn"] = extra["turn"]
        host_hashes = page0.evaluate(HASHES)
        host_applied = page0.evaluate(APPLIED)   # (turn, seat, type, id, args) the host ran with

        # Seat 1 resumes exactly as the relay log_gap path would: SNAPSHOT(0) then the log.
        full_log = records + host_adv["log"]
        seen = set()
        full_log = [r for r in full_log if not (r["n"] in seen or seen.add(r["n"]))]
        max_n = max(r["n"] for r in full_log)
        expect = max_n + 1
        resume_target = host_adv["turn"]
        pay_len = {int(r["n"]): (len(r["host"]), len(r["guest"])) for r in full_log}
        page1.evaluate(PIN_RESET)   # keep only what the replay applies on the guest
        resume = page1.evaluate(GUEST_RESUME, [pack["data"], 0, expect, full_log, resume_target])
        print(f"guest after resume: {resume}", flush=True)
        check(resume["ok"], "guest hydrated SNAPSHOT(0)")
        check(resume["turn"] >= resume_target,
              f"guest caught up through the replay without a restart: turn {resume['turn']} >= {resume_target}")

        st = [p.evaluate(STATE) for p in pages]
        print("after resume:", st)
        check(st[0]["boot"] == boots[0] and st[1]["boot"] == boots[1],
              "neither page reloaded during the resume")
        check(st[0]["ticks"] > 0 and st[1]["ticks"] > guest_before["ticks"],
              f"seat 1 advanced its own tick counter, no reset ({st[1]['ticks']} > {guest_before['ticks']})")
        check(st[0]["desync"] is None and st[1]["desync"] is None,
              f"no desync declared after the resync {[s['desync'] for s in st]}")
        check(st[0]["result"] is None and st[1]["result"] is None,
              f"no result or forfeit declared after the resync {[s['result'] for s in st]}")

        guest_hashes = page1.evaluate(HASHES)
        hk = sorted(set(host_hashes) & set(guest_hashes), key=int)
        bad = [k for k in hk if host_hashes[k] != guest_hashes[k]]
        after_pause = [k for k in hk if int(k) > pause_turn]
        bad_after = [k for k in after_pause if host_hashes[k] != guest_hashes[k]]
        print(f"hashes: {len(hk)} common, {len(bad)} differ; {len(after_pause)} after the pause, {len(bad_after)} differ", flush=True)

        # Per-turn evidence: the bytes each page actually fed mp-core, not the log's intent.
        # A differing turn is a harness artifact only if the two pages applied different bytes.
        host_ev = pin_map(page0.evaluate(PIN_GET))
        guest_ev = pin_map(page1.evaluate(PIN_GET))

        def window(t):
            return "warmup" if t <= pause_turn else ("pause" if t <= pause_turn + a.pause_turns else "after")
        print(f"differing turns ({len(bad)}): turn window recordB(host,guest) applied host(s0,s1) guest(s0,s1)",
              flush=True)
        same_input, other_input = 0, 0
        for k in bad:
            t = int(k)
            hb, gb = pay_len.get(t, (-1, -1))
            hs, gs = seats_at(host_ev, t), seats_at(guest_ev, t)
            same = hs == gs and hs != (None, None)
            same_input += 1 if same else 0
            other_input += 0 if same else 1
            print(f"  {t:>5} {window(t):>7} ({hb:>4},{gb:>5}) "
                  f"host {hs} guest {gs} {'same-bytes' if same else 'DIFFERENT-BYTES'}", flush=True)
        print(f"  inputs: {same_input} differing turns got identical applied bytes, {other_input} got different bytes",
              flush=True)

        pause_recs = [(t, hb, gb) for t, (hb, gb) in sorted(pay_len.items()) if pause_turn < t <= pause_turn + a.pause_turns]
        pause_real = [x for x in pause_recs if x[1] > 1]
        print(f"pause records: {len(pause_recs)} turns, {len(pause_real)} with a non-empty host payload; "
              f"guest payload lengths {sorted(set(x[2] for x in pause_recs))}; first real {pause_real[:3]}", flush=True)
        wins = {}
        for k in bad:
            hb, gb = pay_len.get(int(k), (-1, -1))
            wins.setdefault(window(int(k)), [0, 0, set()])
            wins[window(int(k))][0] += 1
            wins[window(int(k))][1] += 1 if (hb, gb) == (1, 1) else 0
            wins[window(int(k))][2].add((hb, gb))
        for w, (cnt, empty, pairs) in wins.items():
            print(f"  {w}: {cnt} differing turns, {empty} with empty/empty (1,1 B) payloads, byte pairs {sorted(pairs)[:6]}", flush=True)

        pause_apply_bad = [t for t, hb, gb in pause_real
                           if seats_at(host_ev, t) != seats_at(guest_ev, t)]
        check(not pause_apply_bad,
              f"the guest replay applied the pause order bytes exactly ({pause_apply_bad[:6]})")

        guest_applied = page1.evaluate(APPLIED)
        hA, gA = [list(x) for x in host_applied], [list(x) for x in guest_applied]
        m = min(len(hA), len(gA))
        amis = [i for i in range(m) if hA[i] != gA[i]]
        print(f"applied commands: host {len(hA)}, guest {len(gA)}, compared {m}, first mismatch {amis[:3]}", flush=True)
        if amis:
            i = amis[0]
            print(f"  host  [{i}]: {hA[i]}", flush=True)
            print(f"  guest [{i}]: {gA[i]}", flush=True)
        else:
            ht = [x[0] for x in hA]
            print(f"  identical command stream; host turns {min(ht) if ht else '-'}..{max(ht) if ht else '-'}", flush=True)

        check(len(hk) >= 64, f"the replay rebuilt at least the 64-turn ring worth of hashes ({len(hk)})")
        check(len(after_pause) >= 64, f"the comparison covers 64+ turns after the pause ({len(after_pause)})")
        check(not bad and not bad_after, f"per-turn hashes match after the resync (first diff {bad[:3] + bad_after[:3]})")

        # Lockstep continues with both seats back online and exchanging real payloads.
        delivered.update(r["n"] for r in host_adv["log"])
        for i, p in enumerate(pages):
            for t, pay in drain(p):
                stores[i][t] = pay
        post_cmds = [p.evaluate(CMD) for p in pages]
        check(all(c["sent"] > 0 for c in post_cmds), f"both seats issued a real order after the resume {post_cmds}")
        before_turns = [p.evaluate(STATE)["turn"] for p in pages]
        n_rec = len(records)
        # +8 turns of headroom: a command is queued for the seat's next unsent turn (delay 2), so the
        # payload that carries it lands a few turns after the order, not in it.
        exchange(pages, stores, delivered, records, max(before_turns) + a.after + 8)
        post_len = {int(r["n"]): (len(r["host"]), len(r["guest"])) for r in records[n_rec:]}
        st = [p.evaluate(STATE) for p in pages]
        print("after post-resume play:", st)
        check(all(s["desync"] is None and s["result"] is None for s in st),
              f"no desync or result after both seats play on {st}")
        host_hashes = page0.evaluate(HASHES)
        guest_hashes = page1.evaluate(HASHES)
        hk = sorted(set(host_hashes) & set(guest_hashes), key=int)
        bad = [k for k in hk if host_hashes[k] != guest_hashes[k]]
        new = [k for k in hk if int(k) > resume_target]
        bad_new = [k for k in new if host_hashes[k] != guest_hashes[k]]
        print(f"post-resume hashes: {len(new)} new common turns, {len(bad_new)} differ")
        host_ev = pin_map(page0.evaluate(PIN_GET))
        guest_ev = pin_map(page1.evaluate(PIN_GET))
        post_unequal = [t for t in new if seats_at(host_ev, int(t)) != seats_at(guest_ev, int(t))]
        post_real = [t for t in new if any(x and x[0] > 1 for x in seats_at(host_ev, int(t)))]
        for k in new:
            t = int(k)
            hb, gb = post_len.get(t, (-1, -1))
            hs, gs = seats_at(host_ev, t), seats_at(guest_ev, t)
            print(f"  new turn {t}: record ({hb},{gb}) B, applied host {hs} guest {gs}, "
                  f"hash {'=' if host_hashes[k] == guest_hashes[k] else '!='}, "
                  f"{'same-bytes' if hs == gs else 'DIFFERENT-BYTES'}", flush=True)
        check(bool(post_real), f"post-resume turns carry non-empty payloads seen by both pages {post_real[:6]}")
        check(not post_unequal, f"both pages applied identical payload bytes after the resume ({post_unequal[:6]})")
        check(len(new) >= 8 and not bad_new, f"lockstep continues after the resync ({len(new)} new turns, {len(bad_new)} differ)")
        check(not bad, f"the whole shared hash history still matches ({len(bad)} differ)")

        check(not errors, f"no page errors {errors[:3]}")
        page0.close()
        page1.close()
        br0.close()
        br1.close()

    print("FAILED: %d" % len(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
