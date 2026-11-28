/* Medieval Ages: multiplayer lockstep glue (PE_MP). Thin marshalling over mp-core (C, wasm): docs/MULTIPLAYER_REALTIME_ARCH.md.
 * Everything here is dormant until PE_MP.init() runs, which only the `mp_realtime` flag path does (default OFF): with PE_MP.on false the
 * game loop, update(), the AI and every Math.* call are exactly what single-player has always run.
 *
 *   PE_MP.load()                      -> Promise (instantiates the wasm from mpcore_wasm.js; works from file://, no fetch)
 *   PE_MP.init({seats,seat,seed,delay,tpt,hashEvery,send,onDesync,onResult})   start a lockstep match from the CURRENT world
 *                                       (both clients must hold the same world: host snapshot via PE_MP.snapshotPack / snapshotApply)
 *   PE_MP.cmd(name, payload)          queue a local command (sent in the next turn packet); returns its id. Names: PE_MP.CMDS
 *   PE_MP.apply(cmd)                  {seat,type,id,args}: the one place a command mutates the sim (called by the turn runner, tests may call it)
 *   PE_MP.frame(dtSeconds)            called from frame() instead of update(): runs as many fixed steps as the turns allow
 *   PE_MP.recv(Uint8Array)            a packet from the relay -> status (see mp_pkt_in); PE_MP.send(bytes) is called for every packet to relay
 *   PE_MP.hash() -> {lo,hi}           canonical sim-state hash;  PE_MP.enter()/leave() swap the deterministic Math.* in/out
 *   PE_MP.snapshotPack() / snapshotApply(bytes, turn, epoch)   host snapshot resync (PE_SAVE + gzip, framed by mp-core)
 */
(function (root) {
  'use strict';
  var X = null, io8 = null, io32 = null, f64 = null;
  var MP = root.PE_MP = { on: false, fxRand: Math.random.bind(Math), ready: null, STEP: 0.05, tpt: 2, seat: 0, stats: { ticks: 0, stalls: 0, packetsOut: 0, packetsIn: 0, fast: 0 }, desync: null, inSim: false, fast: false };   /* inSim: true only while a turn is being applied / a tick is running: UI order handlers (PE_MPUI.cmd) route to PE_MP.cmd whenever it is false */

  /* ---------------- display-only interpolation (index.html drawUnit / depth sort / cull) ----------------
     The sim steps at 20 Hz (MP.STEP) while the page paints at 60: a unit held its position for about three frames and then jumped a
     whole step. MP.prev keeps the position from BEFORE the last step, and MP.alpha() is the fraction of the NEXT step the accumulator
     has already covered, so the page draws prev + (now - prev) * alpha between two states. This is a copy that no sim code reads:
     PE_MP.hash() hashes the live unit fields only, so recording it cannot move the lockstep hash. Single-player never runs stepOnce
     (PE_MP.on is false there); MP.lerp=false is the same switch for tests. */
  MP.lerp = true;
  MP.prev = Object.create(null);
  MP.prevN = 0;
  MP.gen = 0;
  MP.alpha = function () { var a = MP.acc / MP.STEP; return a > 0 ? (a > 1 ? 1 : a) : 0; };
  MP.prevOf = function (id) { return MP.lerp ? MP.prev[id] : null; };
  MP.clearPrev = function () { MP.prev = Object.create(null); MP.prevN = 0; };
  MP.remember = function () {
    var P = MP.prev, g = ++MP.gen, n = 0, i, u, e, k;
    for (i = 0; i < units.length; i++) {
      u = units[i]; if (u.dead) continue;
      e = P[u.id]; if (!e) e = P[u.id] = [0, 0, 0];
      e[0] = u.x; e[1] = u.y; e[2] = g; n++;
    }
    for (k in P) if (P[k][2] !== g) delete P[k];   /* prune ids that died: a 3 hour match must not grow this map (one pass over the live units) */
    MP.prevN = n;
  };

  function b64(s) { var b = root.atob(s), u = new Uint8Array(b.length), i; for (i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
  MP.load = function () {
    if (MP.ready) return MP.ready;
    MP.ready = WebAssembly.instantiate(b64(root.PE_MPCORE_B64 || ''), {}).then(function (r) {
      X = MP.X = r.instance.exports;
      io8 = new Uint8Array(X.memory.buffer, X.mp_io(), 8192); io32 = new Int32Array(X.memory.buffer, X.mp_io(), 2048); f64 = new Float64Array(X.memory.buffer, X.mp_f64(), 2048);
      MP.info = { bytes: root.PE_MPCORE_B64.length * 3 / 4 | 0, version: X.mp_version() };
      return MP;
    });
    return MP.ready;
  };

  /* ---------------- deterministic Math inside the sim step ---------------- */
  var SAVED = null, depth = 0;
  function hypot() {
    if (arguments.length === 2) { var a = +arguments[0], b = +arguments[1]; return Math.sqrt(a * a + b * b); }   /* + * sqrt are exact IEEE in every engine */
    var s = 0, i; for (i = 0; i < arguments.length; i++) { var v = +arguments[i]; s += v * v; } return Math.sqrt(s);
  }
  MP.enter = function () {
    if (depth++) return;
    SAVED = { random: Math.random, hypot: Math.hypot, sin: Math.sin, cos: Math.cos, atan2: Math.atan2, log: Math.log, pow: Math.pow, exp: Math.exp };
    Math.random = X.mp_rand; Math.hypot = hypot; Math.sin = X.mp_sin; Math.cos = X.mp_cos; Math.atan2 = X.mp_atan2; Math.log = X.mp_log; Math.pow = X.mp_pow; Math.exp = X.mp_exp;
  };
  MP.leave = function () {
    if (--depth) return;
    Math.random = SAVED.random; Math.hypot = SAVED.hypot; Math.sin = SAVED.sin; Math.cos = SAVED.cos; Math.atan2 = SAVED.atan2; Math.log = SAVED.log; Math.pow = SAVED.pow; Math.exp = SAVED.exp;
  };
  MP.sim = function (fn) { MP.enter(); try { return fn(); } finally { MP.leave(); } };

  /* ---------------- commands ---------------- */
  var Q = function (v) { return Math.round(v * 256) | 0; }, U = function (v) { return v / 256; };
  /* A unit/building type travels as a 32-bit hash of its name (djb2), never as an index into Object.keys(DEFS): the key set and order of DEFS differ between clients
     (measured: the same build gave different indices in WebKit and Chromium, a seat-1 queue paid the wrong cost and the match desynced). */
  function nameIx(n) { var v = 5381, i; for (i = 0; i < n.length; i++) v = (Math.imul(v, 33) + n.charCodeAt(i)) | 0; return v; }
  function typeOf(h) { var k = Object.keys(DEFS), i; for (i = 0; i < k.length; i++) if (nameIx(k[i]) === h) return k[i]; return null; }
  function byId(id) {
    var i; for (i = 0; i < units.length; i++) if (units[i].id === id && !units[i].dead) return units[i];
    for (i = 0; i < buildings.length; i++) if (buildings[i].id === id && !buildings[i].dead) return buildings[i];
    return null;
  }
  function mine(team, ids) { var r = [], i, e; for (i = 0; i < ids.length; i++) { e = byId(ids[i]); if (e && e.kind === 'unit' && e.team === team && !e.garrisoned) r.push(e); } return r; }
  function mineB(team, ids) { var r = [], i, e; for (i = 0; i < ids.length; i++) { e = byId(ids[i]); if (e && e.kind === 'bld' && e.team === team) r.push(e); } return r; }
  function tgt(kind, id) { var e = byId(id); return e && (kind ? e.kind === 'bld' : e.kind === 'unit') ? e : null; }
  /* name -> [id, encode(payload) -> int array, run(team, int args)]. Coordinates travel as round(v*256) so every client applies the same numbers. */
  var C = {
    move:   [1, function (p) { return [p.form | 0, Q(p.x), Q(p.y)].concat(p.ids); }, function (t, a) { var l = mine(t, a.slice(3)); if (l.length) { var fm = formMode; formMode = FORMS[a[0]] || fm; try { orderMove(l, U(a[1]), U(a[2])); } finally { formMode = fm; } } }],
    amove:  [2, function (p) { return [Q(p.x), Q(p.y)].concat(p.ids); }, function (t, a) { var x = U(a[0]), y = U(a[1]); mine(t, a.slice(2)).forEach(function (u) { rememberTask(u); u.oq = null; u.order = { type: 'amove', x: x, y: y, tgt: null }; u.path = null; u.nT = 0; setPath(u, x, y); }); }],
    attack: [3, function (p) { return [p.bld ? 1 : 0, p.target].concat(p.ids); }, function (t, a) { var e = tgt(a[0], a[1]); if (!e || e.team === t) return; mine(t, a.slice(2)).forEach(function (u) { rememberTask(u); u.oq = null; u.order = { type: 'attack', target: e }; u.path = null; u.nT = 0; }); }],
    gather: [4, function (p) { return [p.res].concat(p.ids); }, function (t, a) { var r = a[0] < 0 ? byId(-a[0]) : resources[a[0]]; if (!r || r.dead || (a[0] < 0 && (r.kind !== 'bld' || r.type !== 'farm' || r.team !== t))) return; mine(t, a.slice(1)).forEach(function (u) { if (u.type === 'vill') { u.oq = null; setGather(u, r); } }); }],
    build:  [5, function (p) { return [nameIx(p.type), p.tx, p.ty].concat(p.ids); }, function (t, a) {
      var type = typeOf(a[0]), d = DEFS[type]; if (!d || !d.size || (d.minAge || 2) > AGE[t] || !canAfford(t, d.cost)) return;
      var pt = snapPad(type, clamp(a[1], 0, MAP - d.size), clamp(a[2], 0, MAP - d.size), d.size);
      if (!canPlace(pt[0], pt[1], d.size, type)) return;
      pay(t, d.cost); var b = mkBuilding(t, type, pt[0], pt[1], false, d.cost);
      mine(t, a.slice(3)).forEach(function (v) { if (v.type === 'vill') { v.oq = null; assignBuild(v, b); } }); }],
    repair: [6, function (p) { return [p.bld ? 1 : 0, p.target].concat(p.ids); }, function (t, a) { var e = tgt(a[0], a[1]); if (e) mine(t, a.slice(2)).forEach(function (u) { u.oq = null; if (e.kind === 'bld' && !e.done && e.team === t) assignBuild(u, e); else assignRepair(u, e); }); }],
    queue:  [7, function (p) { return [p.bld, nameIx(p.type)]; }, function (t, a) { var b = mineB(t, [a[0]])[0]; var ty = typeOf(a[1]); if (b && b.done && ty && DEFS[ty]) tryQueue(b, ty); }],
    age:    [8, function (p) { return [p.bld]; }, function (t, a) { var b = mineB(t, [a[0]])[0]; if (b && b.done) tryAge(b); }],
    cancelq:[9, function (p) { return [p.bld]; }, function (t, a) { var b = mineB(t, [a[0]])[0]; if (b) cancelQueued(b); }],
    rally:  [10, function (p) { return [Q(p.x), Q(p.y), p.res === undefined ? -1 : p.res].concat(p.bids); }, function (t, a) { var r = a[2] >= 0 ? resources[a[2]] : null; mineB(t, a.slice(3)).forEach(function (b) { b.rally = { x: U(a[0]), y: U(a[1]) }; b.rallyRes = r || null; }); }],
    garrison:[11, function (p) { return [p.bld].concat(p.ids); }, function (t, a) { var b = mineB(t, [a[0]])[0], l = mine(t, a.slice(1)); if (b && l.length) garrisonVillagers(l.filter(canGarrison), b); }],
    ungarrison:[12, function (p) { return [p.bld]; }, function (t, a) { var b = mineB(t, [a[0]])[0]; if (b) ungarrison(b); }],
    stance: [13, function (p) { return [['def', 'agg', 'stand'].indexOf(p.stance)].concat(p.ids); }, function (t, a) { var st = ['def', 'agg', 'stand'][a[0]]; if (st) setStance(mine(t, a.slice(1)).filter(function (u) { return u.type !== 'vill'; }), st); }],
    del:    [14, function (p) { return p.ids.slice(); }, function (t, a) { a.forEach(function (id) { var e = byId(id); if (!e || e.team !== t) return; if (e.kind === 'bld') destroyBuilding(e); else kill(e); }); }],
    repeat: [15, function (p) { return [p.bld, nameIx(p.type), p.on ? 1 : 0]; }, function (t, a) { var b = mineB(t, [a[0]])[0]; var ty = typeOf(a[1]); if (b && ty) setRepeat(b, ty, !!a[2]); }],
    trade:  [16, function (p) { return [p.bld, ['w', 'f', 's'].indexOf(p.res), p.sell ? 1 : 0]; }, function (t, a) {
      var m = mineB(t, [a[0]])[0], k = ['w', 'f', 's'][a[1]]; if (!m || !m.done || m.type !== 'market' || !k) return;
      if (a[2]) { if (res[t][k] < 100) return; var g = mktSell(k); res[t][k] -= 100; res[t].g += g; MKT[k] = Math.max(25, MKT[k] - 5); }
      else { var c = mktBuy(k); if (res[t].g < c) return; res[t].g -= c; res[t][k] += 100; MKT[k] = Math.min(400, MKT[k] + 5); } }],
    ground: [17, function (p) { return [Q(p.x), Q(p.y)].concat(p.ids); }, function (t, a) { var x = U(a[0]), y = U(a[1]); mine(t, a.slice(2)).filter(canGroundT).forEach(function (u) { u.oq = null; u.order = { type: 'agnd', x: x, y: y, pt: { kind: 'pt', x: x, y: y } }; u.path = null; u.nT = 0; }); }],
    focus:  [18, function (p) { return [p.bld ? 1 : 0, p.target].concat(p.bids); }, function (t, a) { var e = tgt(a[0], a[1]); if (e && e.team !== t) mineB(t, a.slice(2)).forEach(function (b) { if (SHOOTS[b.type] && b.done) b.focus = e; }); }],
    resign: [19, function () { return []; }, function (t) { MP.resigned = t; end(t !== 0, true); }]   /* team 0 resigns -> end(false); team 1 resigns -> end(true): the mp end() below reports the winner seat */
  };
  var BYID = {}; Object.keys(C).forEach(function (k) { BYID[C[k][0]] = k; });
  MP.CMDS = Object.keys(C);
  MP.cmd = function (name, payload) {
    var c = C[name]; if (!c) throw new Error('unknown mp command ' + name);
    var a = c[1](payload || {}), i, key = payload && payload.ids ? 'ids' : payload && payload.bids ? 'bids' : null;
    if (a.length > 24) {   /* MP_MAX_ARGS: a big group is split into several commands with the same other fields (never silently truncated) */
      if (!key) throw new Error('mp command ' + name + ' has too many arguments');
      var ids = payload[key], pre = a.length - ids.length, per = 24 - pre, id = -1, q, part;
      if (per < 1) throw new Error('mp command ' + name + ' prefix too long');
      for (i = 0; i < ids.length; i += per) { part = {}; for (q in payload) part[q] = payload[q]; part[key] = ids.slice(i, i + per); id = MP.cmd(name, part); }
      return id;
    }
    for (i = 0; i < a.length; i++) io32[i] = a[i];
    return X.mp_cmd(c[0], a.length);
  };
  MP.encode = function (name, payload) { var c = C[name]; if (!c) throw new Error('unknown mp command ' + name); return { type: c[0], args: c[1](payload || {}) }; };
  MP.apply = function (cmd) {
    var name = BYID[cmd.type]; if (!name) return false;
    /* The age, queue, cancelq and repeat handlers call the UI helpers (tryAge, tryQueue, cancelQueued, setRepeat), and those hand the
       command to PE_MPUI.cmd whenever inSim is false: they expect to be re-entering a turn that is already applying commands. A direct
       caller (a replay, tools/mp/hash_cross_engine.py, a test) is not inside a turn, so without this the command was re-batched to the
       network and the sim silently ignored it: a replay's own queue and age commands never ran. Restore the flag rather than clear it,
       because turnStart calls this with inSim already true and it must stay true for the rest of that turn. */
    var was = MP.inSim; MP.enter(); MP.inSim = true;
    try { C[name][2](cmd.seat, cmd.args); }   /* seat n plays team n */
    finally { MP.inSim = was; MP.leave(); }
    return true;
  };

  /* ---------------- canonical state hash ---------------- */
  var strc = Object.create(null);
  function sc(s) { var v = strc[s]; if (v === undefined) { v = 5381; for (var i = 0; i < s.length; i++) v = (Math.imul(v, 33) + s.charCodeAt(i)) | 0; strc[s] = v; } return v; }
  var fi = 0;
  function put(v) { f64[fi++] = v; if (fi === 2040) { X.mp_hash_f64s(fi, 0); fi = 0; } }
  MP.hash = function () {
    var i, j, e;
    X.mp_hash_begin(); fi = 0;
    for (i = 0; i < units.length; i++) { e = units[i]; put(e.id); put(e.team); put(sc(e.type)); put(e.x); put(e.y); put(e.hp); put(e.cd); put(sc(e.order.type)); put(e.carry || 0); put(e.garrisoned ? 1 : 0); put(e.dead ? 1 : 0); }
    put(-1);
    for (i = 0; i < buildings.length; i++) { e = buildings[i]; put(e.id); put(e.team); put(sc(e.type)); put(e.hp); put(e.progress || 0); put(e.done ? 1 : 0); put(e.queue.length); put(e.queue[0] ? e.queue[0].t : 0); put(e.queue[0] ? sc(e.queue[0].type) : 0); put(e.cd || 0); put(e.dead ? 1 : 0); }
    put(-2);
    for (i = 0; i < resources.length; i++) { put(resources[i].amt || 0); put(resources[i].dead ? 1 : 0); }
    for (j = 0; j < 2; j++) { put(res[j].w); put(res[j].f); put(res[j].g); put(res[j].s); put(popCap[j]); put(AGE[j]); }
    /* researched upgrades and techs, both teams: sorted so insertion order never moves the hash */
    for (j = 0; j < 2; j++) { var ids = root.PE_IMP ? root.PE_IMP.exportState(j) : []; ids.sort(); put(ids.length); for (i = 0; i < ids.length; i++) put(sc(ids[i])); }
    put(time); put(uid); put(arrows.length); for (i = 0; i < arrows.length; i++) { put(arrows[i].x); put(arrows[i].y); put(arrows[i].dmg || 0); }
    if (typeof MKT === 'object') { put(MKT.w || 0); put(MKT.f || 0); put(MKT.s || 0); } else put(0);
    put(X.mp_rng_calls());
    X.mp_hash_f64s(fi, 0); fi = 0;
    return { lo: X.mp_hash_end() >>> 0, hi: X.mp_hash_end_hi() >>> 0 };
  };

  /* ---------------- turn runner ---------------- */
  function out(n) { if (n > 0 && MP.send) { MP.stats.packetsOut++; MP.send(io8.slice(0, n)); } }
  MP.init = function (o) {
    if (!X) throw new Error('PE_MP.load() first');
    MP.seat = o.seat | 0; MP.tpt = o.tpt || 2; MP.STEP = o.step || 0.05; MP.hashEvery = o.hashEvery || 10;
    MP.relay = !!o.relay; MP.onPayload = o.onPayload || null; MP.onHash = o.onHash || null; MP.hold = false; MP.applied = []; MP.hashes = {}; MP.send = o.send || null; MP.onDesync = o.onDesync || null; MP.onResult = o.onResult || null; MP.resigned = -1; MP.desync = null; MP.acc = 0; MP.pend = []; MP.clearPrev();
    X.mp_run_init(o.seats || 2, MP.seat, o.delay || 2, MP.tpt);
    var s = o.seed >>> 0; X.mp_rng_seed(s, (o.seedHi || 0) >>> 0);
    LV = Object.assign({}, LV, { gather: 1, econ: 0 });   /* both seats are people: no AI bonuses, no AI income */
    if (o.relay) X.mp_run_relay(1);
    /* a multiplayer match must not touch the owner's single-player data: no Continue autosave, no level unlock / rating / review prompt / save clear (the original end() does all of those) */
    MP._orig = { autosaveNow: root.autosaveNow, autosave: root.PE_SAVE && PE_SAVE.autosave, end: root.end };
    root.autosaveNow = function () {}; if (root.PE_SAVE) PE_SAVE.autosave = function () { return { ok: false, reason: 'mp' }; };
    root.end = function (win, resigned) {   /* win = team 0 won; the sim's own checkEnd calls this */
      if (over) return; over = true; try { nativeGameActivity(false); } catch (_) {}
      MP.result = { winner: win ? 0 : 1, why: resigned ? 'resign' : 'town_center', turn: X.mp_run_turn() };
      if (typeof MP.onResult === 'function') MP.onResult(MP.result);
    };
    MP.on = true;
  };
  MP.stop = function () { MP.on = false; if (MP._orig) { root.autosaveNow = MP._orig.autosaveNow; if (root.PE_SAVE) PE_SAVE.autosave = MP._orig.autosave; root.end = MP._orig.end; MP._orig = null; } };
  /* Which fields PE_MP.hash() covers, and in what order. BUMP THIS whenever the hash layout changes: the lobby handshake
     compares the fingerprint, so two builds that hash differently must refuse to start rather than play and desync at the
     first checkpoint. History: 1 the original layout; 2 the building queue entry's type; 3 both seats' resolved research
     and the three market prices hashed separately. A change that only adds a field must still bump it, because an old
     client cannot know the field exists. */
  MP.HASH_LAYOUT = 3;
  /* content fingerprint for the lobby handshake: both clients must report the same value or the match must not start (different build, or DEFS registered differently) */
  /* Modules whose DEFS rows can still be pending register a finisher in root.PE_CONTENT (viking.js); run them all before hashing so
     the same build always hashes the same table whatever order the engine ran its timers in. */
  function settleContent() { var q = root.PE_CONTENT, i; if (!q) return; for (i = 0; i < q.length; i++) { try { q[i](); } catch (_) { } } }
  MP.fingerprint = function () { settleContent(); var k = Object.keys(DEFS).sort().join(','), h = 2166136261, i; k += '|' + (root.OE_VERSION !== undefined ? root.OE_VERSION : '') + '|' + MP.info.version + '|h' + MP.HASH_LAYOUT; for (i = 0; i < k.length; i++) h = Math.imul(h ^ k.charCodeAt(i), 16777619); return (h >>> 0).toString(16); };
  function turnStart() {
    var n, a, i, args;
    while ((n = X.mp_turn_next()) >= 0) {
      args = []; for (i = 0; i < n; i++) args.push(io32[4 + i]);
      if (MP.applied.length < 4000) MP.applied.push([X.mp_run_turn(), io32[0], io32[1], io32[2], args]);
      MP.apply({ seat: io32[0], type: io32[1], id: io32[2], args: args });
    }
  }
  function stepOnce() {
    var f;
    if (MP.hold && X.mp_run_at_boundary()) return false;   /* held at a turn boundary (snapshot resync in progress) */
    if (MP.holdAt != null && X.mp_run_at_boundary() && X.mp_run_turn() >= MP.holdAt) return false;   /* stop exactly at a turn (tests, snapshot at an agreed turn) */
    if (X.mp_run_hash_due(MP.hashEvery)) {
      var h = MP.hash(), t = X.mp_run_turn(); MP.hashes[t] = [h.lo, h.hi]; delete MP.hashes[t - 640];
      if (MP.relay) { if (MP.onHash) MP.onHash({ turn: t - 1, lo: h.lo, hi: h.hi }); }   /* relay: the state AFTER applying turn t-1 */
      else { out(X.mp_pkt_hash(t, h.lo, h.hi)); checkDesync(); }
    }
    f = X.mp_run_poll(); if (!f) return false;
    var tk0 = root.performance.now(); MP.enter(); MP.inSim = true;
    try {
      if (f & 2) turnStart();
      if (f & 4) {
        if (MP.relay) { var pn = X.mp_payload_take(); if (MP.onPayload) MP.onPayload({ turn: X.mp_payload_turn(), cmdSeq: X.mp_payload_cmdseq(), bytes: io8.slice(0, pn) }); X.mp_pkt_take(); }
        else out(X.mp_pkt_take());
      }
      if (MP.lerp) MP.remember();   /* before the step: prev is the state the page is still drawing from */
      time += MP.STEP; update(MP.STEP);
    } finally { MP.inSim = false; MP.leave(); }
    X.mp_run_tick_done(); MP.stats.ticks++; if (MP.onTick) MP.onTick(root.performance.now() - tk0); return true;
  }
  function checkDesync() {
    var t = X.mp_desync_turn(); if (t >= 0 && !MP.desync) { MP.desync = { turn: t, seat: X.mp_desync_seat() }; if (MP.onDesync) MP.onDesync(MP.desync); }
  }
  MP.frame = function (dt) {
    var n = 0; MP.acc += Math.min(dt, 0.25);
    while (MP.acc >= MP.STEP && n < 8) {
      MP.drainTurns();
      if (!stepOnce()) { X.mp_run_stall(MP.acc * 1000 | 0); MP.acc = Math.min(MP.acc, MP.STEP); MP.stats.stalls++; break; }
      MP.acc -= MP.STEP; n++;
    }
    /* behind real time (a slow device, or the page was in the background and the relay replayed turns): run buffered turns without waiting for the clock, within a 12 ms budget per frame */
    if (MP.fast || MP.turbo || n >= 8) { var t0 = root.performance.now(), more = 0, bud = MP.budget || 12; while (root.performance.now() - t0 < bud && (MP.drainTurns(), stepOnce())) { more++; MP.stats.fast++; } if (!more) MP.fast = false; MP.acc = Math.min(MP.acc, MP.STEP); }
  };
  MP.recv = function (bytes) {
    io8.set(bytes.subarray ? bytes : new Uint8Array(bytes)); MP.stats.packetsIn++;
    var r = X.mp_pkt_in(bytes.length); if (r === 2) checkDesync(); return r;
  };
  /* relay mode (docs/mp/PROTOCOL.md): feed the relay's TURNS records ({n, host:Uint8Array, guest:Uint8Array}); returns the number accepted.
     A log_gap resume replays many turns at once, but mp-core keeps only 64 of them: a record further ahead than that would be rejected (MP_FAR)
     and lost, and the seat would stall for good. Keep the overflow in a JS queue and feed it as the runner advances. A snapshot keeps the queued
     turns at or after its turn (the relay replays from there), so nothing needed is dropped. */
  MP.pend = [];
  MP.drainTurns = function () {
    var lim = X.mp_run_turn() + 48, ok = 0, r, s, pay;   /* 48 of 64: room for the runner to advance inside the same frame */
    while (MP.pend.length && MP.pend[0].n < lim) {
      r = MP.pend.shift();
      for (s = 0; s < 2; s++) { pay = s ? r.guest : r.host; io8.set(pay); if (X.mp_payload_in(s, r.n, pay.length) <= 1) ok++; }
    }
    return ok;
  };
  MP.turns = function (records) {
    var i, s, ok = 0, pay, r;
    if (!records.length) return 0;
    if (MP.pend.length || records[records.length - 1].n >= X.mp_run_turn() + 48) {
      for (i = 0; i < records.length; i++) MP.pend.push(records[i]);
      if (MP.pend.length > 8192) MP.pend.splice(0, MP.pend.length - 8192);   /* the relay's log is bounded; a real gap stalls anyway */
      return MP.drainTurns();
    }
    for (i = 0; i < records.length; i++) {
      r = records[i];
      for (s = 0; s < 2; s++) { pay = s ? r.guest : r.host; io8.set(pay); if (X.mp_payload_in(s, r.n, pay.length) <= 1) ok++; }
    }
    return ok;
  };
  MP.turn = function () { return X.mp_run_turn(); };
  function MP_DELAY0() { return X.mp_run_delay(); }
  MP.atBoundary = function () { return X.mp_run_at_boundary() === 1; };
  MP.seek = function (turn, epoch) { X.mp_run_seek(turn, epoch); MP.desync = null; MP.hashes = {}; MP.pend = MP.pend.filter(function (r) { return r.n >= turn; }); MP.clearPrev(); };
  MP.stallMs = function () { return X.mp_stall_ms(); };
  MP.delay = function () { return X.mp_run_delay(); };
  MP.setDelay = function (turns) { return X.mp_cmd.length >= 0 && (io32[0] = turns, X.mp_cmd(255, 1)); };
  MP.payloadFor = function (turn) { var n = X.mp_payload_get(turn); return n > 0 ? io8.slice(0, n) : null; };   /* relay mode: our own payload for a turn (resend after a reconnect; the relay ignores a turn it already has) */
  MP.resend = function (seat, turn) { var n = X.mp_pkt_turn(seat, turn); if (n > 0) out(n); return n; };

  /* ---------------- snapshot resync ---------------- */
  MP.snapshotPack = function () {
    var snap = PE_SAVE.serialize(); if (!snap) return Promise.reject(new Error(PE_SAVE.lastReason));
    X.mp_rng_save();   /* the snapshot object keeps its own checksum, so the lockstep state travels beside it, not inside it */
    var raw = new TextEncoder().encode(JSON.stringify({ snap: snap, mp: { turn: X.mp_run_turn(), rng: Array.from(io8.slice(0, 20)), lv: { gather: LV.gather, econ: LV.econ } } }));
    var p = typeof CompressionStream === 'function' ? new Response(new Blob([raw]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer().then(function (b) { return new Uint8Array(b); }) : Promise.resolve(raw);
    return p.then(function (bytes) {
      if (bytes.length > 131072) throw new Error('snapshot too large ' + bytes.length);
      new Uint8Array(X.memory.buffer, X.mp_snapbuf(), bytes.length).set(bytes);
      return { chunks: X.mp_snap_seal(bytes.length), bytes: bytes.length, packet: function (i) { var n = X.mp_snap_pkt(i); return io8.slice(0, n); } };
    });
  };
  MP.snapshotReady = function () { return X.mp_snap_done() === 1; };
  /* turn = the snapshot's turn; relay mode also needs `expect` (welcome.expect: the first turn the relay still needs from us). The HOST applies its own snapshot too (same bytes), so both sides continue from identical, serializer-normalised state. */
  MP.snapshotApply = function (turn, epoch, expect) {
    var n = X.mp_snap_len(), bytes = new Uint8Array(X.memory.buffer, X.mp_snapbuf(), n).slice();
    var gz = bytes[0] === 0x1f && bytes[1] === 0x8b;
    var p = gz ? new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : Promise.resolve(bytes.buffer);
    return p.then(function (ab) {
      var pack = JSON.parse(new TextDecoder().decode(ab)), r = PE_SAVE.hydrate(pack.snap, { paused: false });
      if (!r.ok) throw new Error('hydrate: ' + r.reason);
      io8.set(pack.mp.rng); X.mp_rng_load(); LV = Object.assign({}, LV, pack.mp.lv);
      if (MP.relay) {
        var exp = expect === undefined ? turn + MP_DELAY0() : expect, d = MP_DELAY0(), t;
        X.mp_run_relay_resume(turn, exp, epoch);
        /* The relay merges its first turn at `delay`, and the turns below that are empty for both seats (mp_run_init fills 0..delay-1). A resume clears the
           slot table, so at the start of a match the sim waited for turn 0 records nobody sends and never took a step (measured: turn 0, 0 ticks, ~1300
           stalls). Mark only that guaranteed-empty prefix, and cap it at `delay`: a mid-match resync can also arrive as SNAPSHOT(0) while `expect` is our
           next unsent turn, and those turns carry the peer's real commands, which the replay must still apply. */
        if (turn === 0) for (t = turn; t < exp && t < d; t++) { X.mp_payload_in(0, t, 0); X.mp_payload_in(1, t, 0); }
      } else X.mp_run_seek(turn, epoch);
      MP.desync = null; MP.hashes = {}; MP.pend = MP.pend.filter(function (q) { return q.n >= turn; }); MP.clearPrev(); return r;   /* a snapshot jumps the world: draw the new position, never a smear from the old one */
    });
  };
})(window);
