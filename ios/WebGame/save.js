/* Medieval Ages: save / load layer, SaveV1 (docs/SAVE_V1.md).
 *
 * A plain classic script that sits beside index.html's one big game script and reaches its global
 * bindings (units, buildings, resources, grid, ...) at CALL time, so it can be loaded before or after
 * the game script and never touches the game's source. It exposes window.PE_SAVE:
 *
 *   PE_SAVE.version                1
 *   PE_SAVE.serialize(opts?)       -> SaveV1 snapshot object (plain JSON, no cycles), or null (see lastReason)
 *   PE_SAVE.hydrate(snap, opts?)   -> {ok:true, ...} | {ok:false, reason}; never throws; all-or-nothing (rolls back)
 *                                  opts: paused (default true), gate (show the sprite loading card), audio (start audio like Begin; needs a gesture)
 *   PE_SAVE.validate(snap)         -> null | reason string (checks version, shape, ids, references, checksum)
 *   PE_SAVE.autosave(slot?)        -> {ok, bytes} | {ok:false, reason}   (localStorage 'pe_save_v1', last good is kept)
 *   PE_SAVE.load(slot?)            -> snapshot | null   (null when absent or corrupt; falls back to the previous good save)
 *   PE_SAVE.has(slot?)             -> boolean
 *   PE_SAVE.summary(snapOrSlot?)   -> {civ, foe, age, mins, units, savedAt, level} | null   (for a "Continue" card)
 *   PE_SAVE.pack(snap) / unpack(s) -> async gzip+base64 string for upload (Phase 2: Cloudflare R2), RLE-only fallback
 *   PE_SAVE.audit()                -> entity fields that exist at runtime but are in neither the save nor the drop lists
 *   PE_SAVE.resetTransient()       -> clears renderer-only world state (particles, blood, corpses, floating text)
 *   PE_SAVE.onHydrate(fn)          -> reset hook: fn(snapshot) runs after a successful hydrate
 *   PE_SAVE.lastReason             -> why the last serialize / hydrate / load refused
 *
 * Scope v1: a running SKIRMISH (CAMP null). A campaign mission is refused with a reason.
 * Determinism: the engine draws from Math.random everywhere (rnd()); the snapshot reserves meta.rng for a seeded
 * generator later and hydrate() does NOT consume the game's random stream (it stubs Math.random while it rebuilds).
 */
(function (root) {
  'use strict';

  var VERSION = 1;
  var KEY = 'pe_save_v1';
  var KIND = 'skirmish';

  /* ---------------------------------------------------------------------------------------------
   * Field tables. Every property an entity can carry is classified here:
   *   SAVE  = logical state, written to the snapshot (references become ids)
   *   DROP  = renderer-only / derived each tick; rebuilt or defaulted on hydrate (names starting "_" are caches)
   * A runtime field that is in neither list is reported by audit() and kept if it is plain data.
   * ------------------------------------------------------------------------------------------- */
  var F = {
    unit: {
      save: ('id team type x y hp maxhp cd order lastTask path pi dx dy carry gt gres lastRes face anim stuck retries lx ly nT fleeT ' +
        'moving engaged fire sex hd stuckIn sax say wallQ workT workAt workClip workAlt oq garrisoned garrison gcap sh foe swung stillT ' +
        'runD acqT scoutBack myHitT acq hold leash stance steer steerT detour jstuck tp ammo noAmmoT remT dism disHd ' +
        /* campaign-only (v2): carried so the schema does not change when campaigns are added */
        'cong fat mor rout sallyT stakeT elevT chargeT spd atk mounted nat tag hero leader captured name route fi enc slot pT sc king kdef recS recW recT ' +
        /* the result of the last move order (setPath writes all four): here = already standing on the
           ground asked for, partial = no route so the nearest reachable tile was taken, water = water in
           between, waitT = the short standing beat before a crossing starts. Saved so a snapshot taken
           straight after an order round-trips to the same unit. */
        'here partial water waitT').split(' '),
      drop: 'kind dead flash drove lpx lpy gl ship'.split(' ')
    },
    bld: {
      save: ('id team type tx ty size hh hp maxhp done progress paidCost queue garrison gcap rally rallyRes alertT cd cx cy gx gy amt ' +
        'focus seen hold leash name axis axisHint face scenery rep ' +   /* face: Archer Stakes facing (radians), absent on old saves */
           /* rep: Repeat production flags {unitType:1} (old saves lack it: Repeat off) */
        /* cosmetic timers that still draw from Math.random when they fire (site dust, damage smoke): saved so the random stream stays aligned */
        'dustT smk ' +
        'myHitT').split(' '),   /* myHitT: damage() stamps the game time the player last hit any target (it keeps the health bar up for 4 s); on a building too, saved like the unit's so the round trip stays equal */
      drop: 'kind dead flash popT sailT sailV sailA gateOpen'.split(' ')
    },
    res: {
      save: ('kind tx ty gx gy amt amt0 dead animal hx hy wt wax way face flee fx fy hp maxhp bite hd vT cryT foe slain owner goal enc').split(' '),
      drop: 'flash mv'.split(' ')
    },
    arrow: {
      save: 'kind x y px py tx ty ux uy L target src sp dmg team life trav h0 h1 arc R lane rem hit'.split(' '),
      drop: 'dead trail'.split(' ')
    }
  };
  Object.keys(F).forEach(function (k) {
    F[k].saveSet = Object.create(null); F[k].dropSet = Object.create(null);
    F[k].save.forEach(function (n) { F[k].saveSet[n] = 1; });
    F[k].drop.forEach(function (n) { F[k].dropSet[n] = 1; });
  });

  /* ------------------------------------------------------------------------------------------ */
  var lastReason = '';
  var hooks = [];

  function fail(reason) { lastReason = reason; return null; }

  function hasEngine() {
    try {
      return typeof units !== 'undefined' && typeof buildings !== 'undefined' && typeof mkUnit === 'function' &&
        typeof mkBuilding === 'function' && typeof MAP !== 'undefined';
    } catch (e) { return false; }
  }

  /* ---- bytes <-> base64, RLE ---- */
  function b64e(u8) {
    var s = '', i, n = u8.length;
    for (i = 0; i < n; i += 0x6000) s += String.fromCharCode.apply(null, u8.subarray(i, Math.min(n, i + 0x6000)));
    return btoa(s);
  }
  function b64d(str) {
    var s = atob(str), u8 = new Uint8Array(s.length), i;
    for (i = 0; i < s.length; i++) u8[i] = s.charCodeAt(i);
    return u8;
  }
  function rle(u8) {
    var out = [], i = 0, n = u8.length;
    while (i < n) {
      var v = u8[i], j = i + 1;
      while (j < n && u8[j] === v && j - i < 255) j++;
      out.push(j - i, v); i = j;
    }
    return Uint8Array.from(out);
  }
  function unrle(pairs, n) {
    var out = new Uint8Array(n), p = 0, i;
    if (pairs.length % 2) throw new Error('bad rle length');
    for (i = 0; i < pairs.length; i += 2) {
      var run = pairs[i], v = pairs[i + 1];
      if (!run || p + run > n) throw new Error('bad rle run');
      out.fill(v, p, p + run); p += run;
    }
    if (p !== n) throw new Error('rle length mismatch');
    return out;
  }
  /* a byte plane: {n, e:'rle'|'raw', d:base64}; whichever is smaller */
  function packBytes(u8) {
    var r = rle(u8);
    return r.length < u8.length ? { n: u8.length, e: 'rle', d: b64e(r) } : { n: u8.length, e: 'raw', d: b64e(u8) };
  }
  function unpackBytes(o, n) {
    if (!o || o.n !== n || typeof o.d !== 'string') throw new Error('bad byte plane');
    var raw = b64d(o.d);
    if (o.e === 'rle') return unrle(raw, n);
    if (o.e === 'raw' && raw.length === n) return raw;
    throw new Error('bad byte plane encoding');
  }
  function fnv(str) {
    var h = 0x811c9dc5, i;
    for (i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
    return h.toString(16);
  }

  /* ---- value codec: entity references become ids ---- */
  function isResLike(v) {
    return v && typeof v === 'object' && v.kind !== 'unit' && v.kind !== 'bld' && typeof v.tx === 'number' && typeof v.gx === 'number' && 'amt' in v;
  }
  function newCtx() {
    return { u: new Map(), b: new Map(), r: new Map(), ghosts: [], gKey: new Map(), unclassified: Object.create(null), warn: [] };
  }
  function ghostOf(v, cx) {
    var key, g;
    if (v.kind === 'unit') key = 'u' + v.id;
    else if (v.kind === 'bld') key = 'b' + v.id;
    else key = 'r' + v.kind + ':' + v.tx + ',' + v.ty + ':' + (v.gx) + ',' + (v.gy);
    if (cx.gKey.has(key)) return cx.gKey.get(key);
    if (v.kind === 'unit') g = { kind: 'unit', id: v.id, team: v.team, type: v.type, x: v.x, y: v.y, hp: 0, maxhp: v.maxhp, dead: true };
    else if (v.kind === 'bld') g = { kind: 'bld', id: v.id, team: v.team, type: v.type, tx: v.tx, ty: v.ty, size: v.size, hh: v.hh, cx: v.cx, cy: v.cy, hp: 0, maxhp: v.maxhp, done: !!v.done, dead: true };
    else g = { kind: v.kind, tx: v.tx, ty: v.ty, gx: v.gx, gy: v.gy, amt: 0, dead: true, animal: !!v.animal };
    cx.ghosts.push(g);
    cx.gKey.set(key, cx.ghosts.length - 1);
    return cx.ghosts.length - 1;
  }
  function enc(v, cx) {
    if (v === null || v === undefined) return null;
    var t = typeof v;
    if (t === 'number') return isFinite(v) ? v : { '@f': v !== v ? 'nan' : v > 0 ? 'inf' : '-inf' };
    if (t === 'string' || t === 'boolean') return v;
    if (t !== 'object') { cx.warn.push('unsupported ' + t); return null; }
    if (Array.isArray(v)) return v.map(function (x) { return enc(x, cx); });
    if (v instanceof Set) return { '@s': Array.from(v, function (x) { return enc(x, cx); }) };
    var id;
    if ((id = cx.u.get(v)) !== undefined) return { '@u': id };
    if ((id = cx.b.get(v)) !== undefined) return { '@b': id };
    if ((id = cx.r.get(v)) !== undefined) return { '@r': id };
    if (v.kind === 'unit' || v.kind === 'bld' || isResLike(v)) return { '@g': ghostOf(v, cx) };
    var proto = Object.getPrototypeOf(v);
    if (proto !== Object.prototype && proto !== null) { cx.warn.push('unsupported object'); return null; }
    var o = {}, k;
    for (k in v) if (v[k] !== undefined && k.charAt(0) !== '_') o[k] = enc(v[k], cx);   /* _x = a UI/render cache (e.g. a queue item's _w) */
    return o;
  }
  /* dec: lookups are by the tables in dx = {u:{id:obj}, b:{id:obj}, r:[obj], g:[obj]} */
  function dec(v, dx) {
    if (v === null || typeof v !== 'object') return v;
    if (Array.isArray(v)) return v.map(function (x) { return dec(x, dx); });
    var keys = Object.keys(v), k, o, x;
    if (keys.length === 1 && keys[0].charAt(0) === '@') {
      k = keys[0]; x = v[k];
      if (k === '@u') { o = dx.u[x]; if (!o) throw new Error('dangling unit ' + x); return o; }
      if (k === '@b') { o = dx.b[x]; if (!o) throw new Error('dangling building ' + x); return o; }
      if (k === '@r') { o = dx.r[x]; if (!o) throw new Error('dangling resource ' + x); return o; }
      if (k === '@g') { o = dx.g[x]; if (!o) throw new Error('dangling ghost ' + x); return o; }
      if (k === '@s') { if (!Array.isArray(x)) throw new Error('bad set'); return new Set(x.map(function (y) { return dec(y, dx); })); }
      if (k === '@f') { if (x === 'nan') return NaN; if (x === 'inf') return Infinity; if (x === '-inf') return -Infinity; throw new Error('bad number tag'); }
      throw new Error('unknown tag ' + k);
    }
    o = {};
    for (k in v) {
      if (k.charAt(0) === '@') throw new Error('stray tag ' + k);
      o[k] = dec(v[k], dx);
    }
    return o;
  }
  /* reference scan used by validate(): every tagged reference must hit a known id/index */
  function scan(v, sc, depth) {
    if (v === null || typeof v !== 'object') return;
    if (depth > 40) throw new Error('nesting too deep');
    if (Array.isArray(v)) { for (var i = 0; i < v.length; i++) scan(v[i], sc, depth + 1); return; }
    var keys = Object.keys(v), k = keys[0];
    if (keys.length === 1 && k.charAt(0) === '@') {
      var x = v[k];
      if (k === '@u') { if (!sc.u.has(x)) throw new Error('dangling unit ' + x); return; }
      if (k === '@b') { if (!sc.b.has(x)) throw new Error('dangling building ' + x); return; }
      if (k === '@r') { if (!(x >= 0 && x < sc.nr && Math.floor(x) === x)) throw new Error('dangling resource ' + x); return; }
      if (k === '@g') { if (!(x >= 0 && x < sc.ng && Math.floor(x) === x)) throw new Error('dangling ghost ' + x); return; }
      if (k === '@s') { if (!Array.isArray(x)) throw new Error('bad set'); for (var j = 0; j < x.length; j++) scan(x[j], sc, depth + 1); return; }
      if (k === '@f') { if (x !== 'nan' && x !== 'inf' && x !== '-inf') throw new Error('bad number tag'); return; }
      throw new Error('unknown tag ' + k);
    }
    for (var n = 0; n < keys.length; n++) {
      if (keys[n].charAt(0) === '@') throw new Error('stray tag ' + keys[n]);
      scan(v[keys[n]], sc, depth + 1);
    }
  }

  /* entity -> {field: encoded}, honouring the allow-list; unclassified plain fields are kept and reported */
  function encEntity(o, tab, cx, name) {
    var out = {}, k, v;
    for (k in o) {
      v = o[k];
      if (v === undefined) continue;
      if (tab.saveSet[k]) { out[k] = enc(v, cx); continue; }
      if (tab.dropSet[k] || k.charAt(0) === '_') continue;
      cx.unclassified[name + '.' + k] = 1;
      out[k] = enc(v, cx);
    }
    return out;
  }

  /* ---- the world, in the order the engine keeps it ---- */
  function refusal() {
    if (!hasEngine()) return 'the game engine is not loaded';
    if (CAMP) return 'campaign missions are not saveable in SaveV1';
    if (over) return 'the match is over';
    if (!started) return 'the match has not started';
    if (T && T.on) return 'the tutorial is running';
    return '';
  }

  function serialize() {
    lastReason = '';
    try {
      var why = refusal();
      if (why) return fail(why);
      var cx = newCtx(), i, o;
      var us = units.filter(function (u) { return !u.dead; });
      var bs = buildings.filter(function (b) { return !b.dead; });
      us.forEach(function (u) { cx.u.set(u, u.id); });
      bs.forEach(function (b) { cx.b.set(b, b.id); });
      resources.forEach(function (r, ix) { cx.r.set(r, ix); });

      var snap = { v: VERSION, kind: KIND };
      snap.meta = {
        game: (root.OE_VERSION !== undefined ? root.OE_VERSION : null), savedAt: Date.now(),
        civ: [TEAM_CIV[0], TEAM_CIV[1]], col: [TEAM_COL[0], TEAM_COL[1]], level: level,
        age: [AGE[0], AGE[1]], imp: root.PE_IMP ? [root.PE_IMP.exportState(0), root.PE_IMP.exportState(1)] : undefined,
        mkt: typeof MKT === 'object' ? Object.assign({}, MKT) : undefined,
        res: [Object.assign({}, res[0]), Object.assign({}, res[1])], popCap: [popCap[0], popCap[1]],
        time: time, uid: uid, map: MAP, ai: Object.assign({}, ai),
        /* reserved: the engine draws from Math.random today (rnd()); a seeded generator will put its algorithm and state here */
        rng: { algo: null, seed: null, state: null }
      };
      /* terrain */
      var pal = [], palIx = Object.create(null), colIx = new Uint8Array(MAP * MAP);
      for (i = 0; i < MAP * MAP; i++) {
        var c = tileCol[i];
        if (typeof c !== 'string') { colIx[i] = 255; continue; }
        if (palIx[c] === undefined) { if (pal.length >= 254) throw new Error('tile palette overflow'); palIx[c] = pal.length; pal.push(c); }
        colIx[i] = palIx[c];
      }
      snap.terrain = {
        tiles: packBytes(tiles), decor: packBytes(decor), waterD: packBytes(waterD), elev: packBytes(elev), grid: packBytes(grid),
        palette: pal, tileCol: packBytes(colIx)
      };
      /* resources keep their array index (dead ones included, so indices stay valid for references) */
      snap.resources = resources.map(function (r) { return encEntity(r, F.res, cx, 'res'); });
      snap.buildings = bs.map(function (b) { return encEntity(b, F.bld, cx, 'bld'); });
      snap.units = us.map(function (u) { return encEntity(u, F.unit, cx, 'unit'); });
      snap.arrows = arrows.filter(function (a) { return !a.dead; }).map(function (a) { return encEntity(a, F.arrow, cx, 'arrow'); });
      /* fog of war: skirmishes have none today (FOG is null); the explored plane is saved when it exists (open world) */
      snap.fog = null;
      if (typeof FOG !== 'undefined' && FOG) snap.fog = { n: FOG.n, exp: packBytes(FOG.exp) };
      /* UI continuity (not logic): selection, control groups, camera */
      var live = new Set(us.concat(bs));
      snap.ui = {
        selection: selection.filter(function (s) { return live.has(s); }).map(function (s) { return s.kind === 'unit' ? { u: s.id } : { b: s.id }; }),
        groups: {}, cam: { x: camX, y: camY, zoom: zoom }
      };
      groups.forEach(function (g, n) {
        if (!g) return;
        var ids = g.filter(function (s) { return live.has(s); }).map(function (s) { return s.id; });
        if (ids.length) snap.ui.groups[n] = ids;
      });
      snap.ghosts = cx.ghosts;
      snap.meta.unclassified = Object.keys(cx.unclassified).sort();
      if (cx.warn.length) snap.meta.warnings = cx.warn.slice(0, 20);
      snap.check = fnv(JSON.stringify(snap));
      return snap;
    } catch (e) {
      return fail('serialize failed: ' + (e && e.message || e));
    }
  }

  /* ---- validation: nothing touches the world until this passes ---- */
  function validate(snap) {
    try {
      if (!snap || typeof snap !== 'object' || Array.isArray(snap)) return 'not a snapshot object';
      if (snap.v !== VERSION) return 'unsupported save version ' + snap.v + ' (this build reads ' + VERSION + ')';
      if (snap.kind !== KIND) return 'unsupported save kind ' + snap.kind;
      if (!hasEngine()) return 'the game engine is not loaded';
      var m = snap.meta, t = snap.terrain;
      if (!m || !t) return 'missing meta or terrain';
      if (m.map !== MAP) return 'map size mismatch (' + m.map + ' vs ' + MAP + ')';
      var chk = snap.check, copy = Object.assign({}, snap);
      delete copy.check;
      if (typeof chk !== 'string' || chk !== fnv(JSON.stringify(copy))) return 'checksum mismatch (corrupt save)';
      if (!Array.isArray(m.civ) || !Array.isArray(m.age) || !Array.isArray(m.res) || !Array.isArray(m.popCap)) return 'bad meta';
      if (!CIV_NAME[m.civ[0]] || !CIV_NAME[m.civ[1]]) return 'unknown civ';
      if (!(m.level >= 1 && m.level <= LEVELS.length)) return 'bad level';
      if (!isFinite(m.time) || !isFinite(m.uid) || m.uid < 1) return 'bad clock or id counter';
      if (!(m.age[0] >= 2 && m.age[0] <= 4 && m.age[0] % 1 === 0) || !(m.age[1] >= 2 && m.age[1] <= 4 && m.age[1] % 1 === 0)) return 'bad age';
      var n = MAP * MAP;
      ['tiles', 'decor', 'waterD', 'elev', 'grid', 'tileCol'].forEach(function (k) { unpackBytes(t[k], n); });
      if (!Array.isArray(t.palette)) return 'bad palette';
      ['resources', 'buildings', 'units', 'arrows', 'ghosts'].forEach(function (k) { if (!Array.isArray(snap[k])) throw new Error('missing ' + k); });
      var sc = { u: new Set(), b: new Set(), nr: snap.resources.length, ng: snap.ghosts.length }, ids = new Set(), maxId = 0;
      snap.buildings.forEach(function (b) {
        if (!DEFS[b.type] || !DEFS[b.type].size || b.size !== DEFS[b.type].size) throw new Error('bad building ' + b.type);
        if (b.team !== 0 && b.team !== 1) throw new Error('bad building team');
        if (!(b.tx >= 0 && b.ty >= 0 && b.tx + b.size <= MAP && b.ty + b.size <= MAP)) throw new Error('building off the map');
        if (!Number.isInteger(b.id) || ids.has(b.id)) throw new Error('duplicate or bad id ' + b.id);
        ids.add(b.id); sc.b.add(b.id); maxId = Math.max(maxId, b.id);
        if (!isFinite(b.hp) || !isFinite(b.maxhp)) throw new Error('bad building hp');
      });
      snap.units.forEach(function (u) {
        if (!DEFS[u.type] || u.type === 'age' || DEFS[u.type].size) throw new Error('bad unit type ' + u.type);
        if (u.team !== 0 && u.team !== 1) throw new Error('bad unit team');
        if (!isFinite(u.x) || !isFinite(u.y) || !isFinite(u.hp) || !isFinite(u.maxhp)) throw new Error('bad unit numbers');
        if (!Number.isInteger(u.id) || ids.has(u.id)) throw new Error('duplicate or bad id ' + u.id);
        ids.add(u.id); sc.u.add(u.id); maxId = Math.max(maxId, u.id);
      });
      if (maxId >= m.uid) return 'id counter is behind the entities';
      snap.resources.forEach(function (r) {
        if (typeof r.kind !== 'string' || !(r.tx >= 0 && r.tx < MAP && r.ty >= 0 && r.ty < MAP) || !isFinite(r.gx) || !isFinite(r.gy) || !isFinite(r.amt)) throw new Error('bad resource');
      });
      [snap.resources, snap.buildings, snap.units, snap.arrows, snap.ghosts].forEach(function (list) { list.forEach(function (e) { scan(e, sc, 0); }); });
      snap.arrows.forEach(function (a) { if (!isFinite(a.x) || !isFinite(a.y)) throw new Error('bad arrow'); });
      if (snap.fog) { if (!snap.fog.n) return 'bad fog'; unpackBytes(snap.fog.exp, snap.fog.n * snap.fog.n); }
      return null;
    } catch (e) {
      return 'corrupt save: ' + (e && e.message || e);
    }
  }

  /* ---- hydrate ---- */
  function getTC() { try { return [ptc, etc]; } catch (e) { return null; } }
  function setTC(p, e) { try { ptc = p; etc = e; } catch (x) {} }
  function capture() {
    var bk = {
      units: units, buildings: buildings, resources: resources, resMap: new Map(resMap), arrows: arrows, parts: parts, texts: texts,
      gate: new Map(gateAt), stake: new Map(stakeAt), grid: grid.slice(), tiles: tiles.slice(), decor: decor.slice(), waterD: waterD.slice(),
      elev: elev.slice(), tileCol: tileCol.slice(), uid: uid, age: AGE.slice(), res: [Object.assign({}, res[0]), Object.assign({}, res[1])],
      popCap: popCap.slice(), time: time, ai: Object.assign({}, ai), level: level, LV: LV, FOG: FOG, selection: selection.slice(),
      groups: groups.slice(), started: started, paused: paused, over: over, myCiv: myCiv, foeCiv: foeCiv, cam: [camX, camY, zoom],
      stains: stains, corpses: corpses, sheepSel: sheepSel, mkt: typeof MKT === 'object' ? Object.assign({}, MKT) : null,
      imp: root.PE_IMP ? [root.PE_IMP.exportState(0), root.PE_IMP.exportState(1)] : null, tc: getTC()
    };
    return bk;
  }
  function restore(bk) {
    units = bk.units; buildings = bk.buildings; resources = bk.resources; arrows = bk.arrows; parts = bk.parts; texts = bk.texts;
    resMap.clear(); bk.resMap.forEach(function (v, k) { resMap.set(k, v); });
    gateAt.clear(); bk.gate.forEach(function (v, k) { gateAt.set(k, v); });
    stakeAt.clear(); bk.stake.forEach(function (v, k) { stakeAt.set(k, v); });
    grid.set(bk.grid); tiles.set(bk.tiles); decor.set(bk.decor); waterD.set(bk.waterD); elev.set(bk.elev);
    bk.tileCol.forEach(function (c, i) { tileCol[i] = c; });
    uid = bk.uid; AGE[0] = bk.age[0]; AGE[1] = bk.age[1]; res[0] = bk.res[0]; res[1] = bk.res[1]; popCap[0] = bk.popCap[0]; popCap[1] = bk.popCap[1];
    time = bk.time; Object.keys(ai).forEach(function (k) { delete ai[k]; }); Object.assign(ai, bk.ai);
    level = bk.level; LV = bk.LV; FOG = bk.FOG; selection = bk.selection; groups.length = 0;
    bk.groups.forEach(function (g, n) { if (g) groups[n] = g; });
    started = bk.started; paused = bk.paused; over = bk.over;
    setCivs(bk.myCiv, bk.foeCiv); camX = bk.cam[0]; camY = bk.cam[1]; zoom = bk.cam[2];
    stains = bk.stains; corpses = bk.corpses; sheepSel = bk.sheepSel; if (bk.tc) setTC(bk.tc[0], bk.tc[1]);
    if (typeof MKT === 'object' && bk.mkt) { MKT.w = bk.mkt.w; MKT.f = bk.mkt.f; MKT.s = bk.mkt.s; }
    if (root.PE_IMP && bk.imp) root.PE_IMP.load(bk.imp);   /* a failed hydrate must not leave the new research applied */
    rebuildVH();
  }

  function applyFields(target, src, tab, dx) {
    var k;
    for (k in src) target[k] = dec(src[k], dx);
    /* constructor defaults the snapshot did not carry are removed, so the object is exactly what was saved */
    for (k in target) if (tab.saveSet[k] && !(k in src)) delete target[k];
  }

  function hydrate(snap, opts) {
    opts = opts || {};
    lastReason = '';
    var why = opts.skipValidate ? null : validate(snap);
    if (why) { lastReason = why; return { ok: false, reason: why }; }
    var bk = null, realRandom = Math.random;
    try {
      bk = capture();
      /* hydrate must not consume the game's random stream (the constructors call rnd()) */
      Math.random = function () { return 0.5; };
      var m = snap.meta, t = snap.terrain, n = MAP * MAP, i;

      /* 1. clear the world (fresh arrays: nothing else holds the old ones) */
      units = []; buildings = []; resources = []; arrows = []; parts = []; texts = [];
      resMap.clear(); gateAt.clear(); stakeAt.clear();
      selection = []; groups.length = 0; sheepSel = []; stains = []; corpses = [];
      if (typeof placing !== 'undefined') placing = null;
      if (typeof box !== 'undefined') box = null;
      if (typeof groundPick !== 'undefined') groundPick = false;
      if (typeof garrisonPick !== 'undefined') garrisonPick = false;
      if (typeof selArm !== 'undefined') selArm = false;
      if (T.on && typeof tutEnd === 'function') { try { tutEnd(true); } catch (e) {} }
      T.on = false;

      /* 2. match setup: civs and team colours, level, ages, treasury */
      setCivs(m.civ[0], m.civ[1]);
      level = m.level; LV = LEVELS[level - 1];
      AGE[0] = m.age[0]; AGE[1] = m.age[1];
      if (root.PE_IMP) root.PE_IMP.load(m.imp);   /* both teams' researched upgrades and techs (a flat list is an old save) */
      res[0] = Object.assign({}, m.res[0]); res[1] = Object.assign({}, m.res[1]);
      if (m.mkt && typeof m.mkt === 'object' && typeof MKT === 'object') {
        /* a hand-edited save may carry one key or none: only a number replaces a price, never undefined */
        ['w', 'f', 's'].forEach(function (k) { if (typeof m.mkt[k] === 'number' && isFinite(m.mkt[k])) MKT[k] = m.mkt[k]; });
      }
      time = m.time;
      Object.keys(ai).forEach(function (k) { delete ai[k]; });
      Object.assign(ai, m.ai || {});

      /* 3. terrain planes (exact bytes), then the derived hill surface */
      tiles.set(unpackBytes(t.tiles, n)); decor.set(unpackBytes(t.decor, n)); waterD.set(unpackBytes(t.waterD, n)); elev.set(unpackBytes(t.elev, n));
      var colIx = unpackBytes(t.tileCol, n);
      for (i = 0; i < n; i++) tileCol[i] = colIx[i] === 255 ? undefined : t.palette[colIx[i]];
      rebuildVH();

      /* 4. entities. Stage 1: the shells, so references can be resolved by id */
      var dx = { u: Object.create(null), b: Object.create(null), r: [], g: [] };
      snap.ghosts.forEach(function (g) { dx.g.push(Object.assign({}, g)); });
      snap.resources.forEach(function (s) {
        var r = {}; dx.r.push(r); resources.push(r);
      });
      /* buildings first, while `units` is empty: mkBuilding would step a unit off a new footprint */
      var bshell = snap.buildings.map(function (s) {
        var b = mkBuilding(s.team, s.type, s.tx, s.ty, !!s.done, s.paidCost && typeof s.paidCost === 'object' ? s.paidCost : null);
        dx.b[s.id] = b; return b;
      });
      var ushell = snap.units.map(function (s) {
        var u = mkUnit(s.team, s.type, s.x, s.y);
        dx.u[s.id] = u; return u;
      });
      /* arrows */
      var ashell = snap.arrows.map(function () { return {}; });
      /* Stage 2: fill every field, decoding references against the tables */
      snap.resources.forEach(function (s, ix) { applyFields(dx.r[ix], s, F.res, dx); });
      snap.buildings.forEach(function (s, ix) { var b = bshell[ix]; applyFields(b, s, F.bld, dx); b.kind = 'bld'; b.dead = false; });
      snap.units.forEach(function (s, ix) { var u = ushell[ix]; applyFields(u, s, F.unit, dx); u.kind = 'unit'; });
      snap.arrows.forEach(function (s, ix) {
        var a = ashell[ix]; applyFields(a, s, F.arrow, dx);
        a.dead = false; a.trail = [];
        if (s.hit !== undefined && !(a.hit instanceof Set)) a.hit = new Set();
        arrows.push(a);
      });
      /* ghosts decode their own (plain) fields already; nothing else references them mutably */

      /* 5. derived structures */
      grid.set(unpackBytes(t.grid, n));                       /* exact: constructors above painted it, the snapshot is the truth */
      resources.forEach(function (r) { if (!r.animal && r.kind !== 'fish' && !r.dead) resMap.set(r.ty * MAP + r.tx, r); });   /* a shoal is water: it claims no tile (window.js rebuildIndex) */
      /* the build-time shortcuts to each side's Town Center (read only by applyLevel, but kept honest) */
      setTC(buildings.find(function (b) { return b.team === 0 && b.type === 'tc'; }) || null, buildings.find(function (b) { return b.team === 1 && b.type === 'tc'; }) || null);
      uid = m.uid;
      recalcPop(); popCap[0] = m.popCap[0]; popCap[1] = m.popCap[1];   /* recalcPop is derived (capped at 60); the saved value wins */
      if (snap.fog) {
        fogInit([]); FOG.exp.set(unpackBytes(snap.fog.exp, snap.fog.n * snap.fog.n)); fogUpdate();
      } else FOG = null;

      /* 6. UI continuity */
      var ui = snap.ui || {};
      selection = (ui.selection || []).map(function (s) { return s.u !== undefined ? dx.u[s.u] : dx.b[s.b]; }).filter(Boolean);
      Object.keys(ui.groups || {}).forEach(function (k) { groups[+k] = ui.groups[k].map(function (id) { return dx.u[id]; }).filter(Boolean); });
      if (ui.cam) { camX = ui.cam.x; camY = ui.cam.y; zoom = ui.cam.zoom; clampCam(); }

      /* 7. the game is running, paused: no title/start flow */
      over = false; started = true;
      try { $('startOv').style.display = 'none'; } catch (e) {}
      try { var io = $('introOv'); if (io) io.style.display = 'none'; } catch (e) {}
      try { var eo = $('endOv'); if (eo) eo.style.display = 'none'; } catch (e) {}
      try { $('pmLevel').textContent = tr('Level {0}', level) + ' · ' + LV.name; } catch (e) {}
      try { nativeGameActivity(true); } catch (e) {}
      Math.random = realRandom;
      try { setPaused(opts.paused !== false, true); } catch (e) { paused = opts.paused !== false; }
      try { refreshPanel(true); } catch (e) {}
      try { if (typeof PELoad !== 'undefined' && PELoad.warm) PELoad.warm(); } catch (e) {}
      /* opts.audio: what the Begin handler does (needs a user gesture; the engine only starts audio there) */
      if (opts.audio) {
        try { initAudio(); acResume(); initMusic(); loadBank('sfx'); loadBank('voice'); loadBank('voice_sco'); loadBank('voice_teutonic'); var vk = civ(0, 'voice'); if (vk) loadBank('voice_' + vk); } catch (e) {}
      }
      if (opts.gate) { try { PELoad.gate(tr('Skirmish'), function () {}); } catch (e) {} }
      hooks.forEach(function (fn) { try { fn(snap); } catch (e) {} });
      return { ok: true, units: units.length, buildings: buildings.length, resources: resources.length, arrows: arrows.length, time: time };
    } catch (e) {
      Math.random = realRandom;
      var msg = 'hydrate failed: ' + (e && e.message || e);
      try { if (bk) restore(bk); } catch (e2) { msg += ' (rollback also failed: ' + (e2 && e2.message || e2) + ')'; }
      lastReason = msg;
      return { ok: false, reason: msg };
    } finally {
      Math.random = realRandom;
    }
  }

  /* ---- renderer-only world state ---- */
  function resetTransient() {
    parts = []; texts = []; stains = []; corpses = [];
    arrows.forEach(function (a) { a.trail = []; });
    units.forEach(function (u) { u.flash = 0; u._dir = false; u._lastF = null; });
    buildings.forEach(function (b) { b.flash = 0; });
  }

  /* ---- audit: fields present at runtime that the tables do not classify ---- */
  function audit() {
    var seen = Object.create(null);
    function chk(list, tab, name) {
      list.forEach(function (o) { for (var k in o) if (!tab.saveSet[k] && !tab.dropSet[k] && k.charAt(0) !== '_') seen[name + '.' + k] = 1; });
    }
    chk(units, F.unit, 'unit'); chk(buildings, F.bld, 'bld'); chk(resources, F.res, 'res'); chk(arrows, F.arrow, 'arrow');
    return Object.keys(seen).sort();
  }

  /* ---- localStorage autosave ---- */
  function slotKey(slot) { return slot && slot !== 'auto' ? KEY + ':' + slot : KEY; }
  function ls() { try { return root.localStorage || null; } catch (e) { return null; } }
  function summaryOf(snap) {
    if (!snap || !snap.meta) return null;
    var m = snap.meta, n = 0;
    (snap.units || []).forEach(function (u) { if (u.team === 0) n++; });
    return { civ: m.civ[0], foe: m.civ[1], age: m.age[0], mins: Math.floor(m.time / 60), units: n, savedAt: m.savedAt, level: m.level };
  }
  function autosave(slot) {
    var L = ls(), k = slotKey(slot);
    if (!L) return { ok: false, reason: 'localStorage unavailable' };
    var snap = serialize();
    if (!snap) return { ok: false, reason: lastReason };
    var str, sum;
    try { str = JSON.stringify(snap); sum = JSON.stringify(summaryOf(snap)); } catch (e) { return { ok: false, reason: 'stringify failed' }; }
    var prev = null;
    try { prev = L.getItem(k); } catch (e) {}
    function put() { L.setItem(k, str); L.setItem(k + ':sum', sum); }
    try {
      /* the last good save is kept as :prev; if the browser is short of space it is sacrificed first, never the new one */
      if (prev) { try { L.setItem(k + ':prev', prev); } catch (e) { try { L.removeItem(k + ':prev'); } catch (e2) {} } }
      try { put(); } catch (e) {
        try { L.removeItem(k + ':prev'); } catch (e3) {}
        put();
      }
      return { ok: true, bytes: str.length };
    } catch (e) {
      /* the write failed: the previous save in `k` is untouched (setItem is atomic) */
      return { ok: false, reason: 'quota: ' + (e && e.name || e) };
    }
  }
  function readSlot(k) {
    var L = ls(); if (!L) return null;
    try {
      var s = L.getItem(k); if (!s) return null;
      var snap = JSON.parse(s);
      return validate(snap) ? null : snap;
    } catch (e) { return null; }
  }
  function load(slot) {
    var k = slotKey(slot);
    return readSlot(k) || readSlot(k + ':prev');
  }
  function has(slot) {
    var L = ls(); if (!L) return false;
    var k = slotKey(slot);
    try { return !!(L.getItem(k) || L.getItem(k + ':prev')); } catch (e) { return false; }
  }
  function summary(arg) {
    if (arg && typeof arg === 'object') return summaryOf(arg);
    var L = ls(); if (!L) return null;
    try { var s = L.getItem(slotKey(arg) + ':sum'); return s ? JSON.parse(s) : null; } catch (e) { return null; }
  }
  function clear(slot) {
    var L = ls(), k = slotKey(slot);
    if (L) try { L.removeItem(k); L.removeItem(k + ':prev'); L.removeItem(k + ':sum'); } catch (e) {}
  }

  /* ---- gzip for upload (Phase 2) ---- */
  function pack(snap) {
    var str = JSON.stringify(snap);
    if (typeof CompressionStream === 'undefined') return Promise.resolve('j:' + str);
    var cs = new CompressionStream('gzip'), w = cs.writable.getWriter();
    w.write(new TextEncoder().encode(str)); w.close();
    return new Response(cs.readable).arrayBuffer().then(function (buf) { return 'z:' + b64e(new Uint8Array(buf)); });
  }
  function unpack(s) {   // always a promise: malformed input rejects, it never throws
    try {
      if (typeof s !== 'string') return Promise.reject(new Error('bad packed save'));
      if (s.slice(0, 2) === 'j:') return Promise.resolve().then(function () { return JSON.parse(s.slice(2)); });
      if (s.slice(0, 2) !== 'z:' || typeof DecompressionStream === 'undefined') return Promise.reject(new Error('cannot unpack'));
      var ds = new DecompressionStream('gzip'), w = ds.writable.getWriter(), bytes = b64d(s.slice(2));
      w.write(bytes).catch(function () {}); w.close().catch(function () {});   // a truncated stream errors here too: the read below carries the rejection
      return new Response(ds.readable).text().then(function (t) { return JSON.parse(t); });
    } catch (e) { return Promise.reject(e); }
  }

  root.PE_SAVE = {
    version: VERSION, key: KEY, fields: F,
    serialize: serialize, hydrate: hydrate, validate: validate,
    autosave: autosave, load: load, has: has, clear: clear, summary: summary,
    pack: pack, unpack: unpack, audit: audit, resetTransient: resetTransient,
    onHydrate: function (fn) { if (typeof fn === 'function') hooks.push(fn); },
    get lastReason() { return lastReason; }
  };
  /* unit tests only (tests/unit/harness.cjs sets __PE_TEST__): the byte-plane codec and the checksum */
  if (root.__PE_TEST__) root.PE_SAVE._test = { rle: rle, unrle: unrle, packBytes: packBytes, unpackBytes: unpackBytes, fnv: fnv, b64e: b64e, b64d: b64d };
})(typeof window !== 'undefined' ? window : this);
