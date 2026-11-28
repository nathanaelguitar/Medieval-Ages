/* Medieval Ages: FORTIFIED TOWNS and LAZY RE-ROSTER at first contact (docs/FORTIFIED_TOWNS.md, docs/ENEMY_REALMS.md). Owner feedback 2026-11-22: "my foes were still all weak feudal ... only bandits, no major
 * villages with walls and fortifications to crack".
 *
 * 1. FORTIFIED TOWNS. realm.js plans a fort level (ft 0, 2, 3, 4) for every AI town (a pure function of rank, distance tier and distance from home; PE_REALM.fortLevel / fortify) and cities.js lays the
 *    walls, gates, towers and keep out for it (site.fort). Those parts are still "scenery" (re-created from the layout at every window shift, never parked, never counted for pop or victory) but get
 *    REAL hit points here (part()): a hostile town's gate is closed, its towers shoot, and walls / gates / towers / keep can be attacked and destroyed (index.html sNo()). What is broken is remembered per
 *    town (F, saved with the realm sidecar as `fo`) so a shift does not rebuild it; the town repairs itself when its garrison regrows. A neutral town (never attacked) keeps open gates, quiet towers and
 *    walls nobody auto-attacks; the first blow on a part flips the realm to Enemy exactly like a blow on a garrison man (b.gar = the town id, b.neu).
 * 2. SIEGE DEFENDERS: from the Castle Age a level 3+ town fields springalds, from the Imperial Age (or level 4) mangonels (roster(), scaled by the difficulty table's siege multiplier). Towers fire more arrows
 *    with the level, the age and the difficulty (b.xarr).
 * 3. LAZY RE-ROSTER: camps and garrisons are rostered when their chunk first wakes. Each man is stamped with the enemy age of that roster (u.ea). When a place wakes again (or is not in view) and its men are
 *    ALL asleep or out of sight, undamaged, with an older stamp (an old save has none), they are replaced by the roster of the player's CURRENT age (and difficulty). Never while watched, never a heal.
 * API PE_FORT: K, level(id) active(id) part(b,p,st) roster(ros,t) leash(t,def) broke(b) tick() stats(id) label(fort) state() reroster(id) lazyOn(on) */
(function (root) {
  'use strict';
  var X = {}, F = {}, lazy = true;
  var K = {
    hp: { 2: { wall: 1.6, gate: 1.6, tower: 1.4, keep: 1 }, 3: { wall: 2.5, gate: 2.2, tower: 2, keep: 1.3 }, 4: { wall: 4, gate: 3, tower: 3, keep: 1.8 } },   /* hit point multipliers by fort level and part (DEFS: wall 480, gate 420, tower 700, castle 4800) */
    arrows: { 2: 0, 3: 1, 4: 2 },                                    /* extra arrows per volley of a wall tower by level (+1 from the Castle Age, +1 Hard, -1 Easy) */
    siege: { 3: { 3: { springald: 1 }, 4: { springald: 1, mangonel: 1 } }, 4: { 3: { springald: 2, mangonel: 1 }, 4: { springald: 2, mangonel: 2 } } },   /* [level][enemy age] siege defenders (x the difficulty's siege multiplier) */
    leashInset: 2, minOffMen: 18, reTick: 2
  };
  X.K = K;
  var R = function () { return root.PE_REALM; }, E = function () { return root.PE_ENEMY; };
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function say(m) { try { toast(m); } catch (_) {} }
  function town(id) { var r = R(); return r && r.town ? r.town(id) : null; }
  function recOf(id) { var r = R(); return r && r.recRef ? r.recRef(id) : null; }
  function holdOn(id) { var r = recOf(id); return !!(r && r.hold && typeof time === 'number' && time < r.hold); }
  /* a town given to the torch has no garrison left to work its towers: the burn cannot be undone by its own arrows (realm.js razing) */
  function razingOn(id) { var r = recOf(id); return !!(r && r.razing); }
  function war(id) { var r = R(); try { return !!(r && r.hostile(id)); } catch (_) { return false; } }
  function eAge() { var e = E(); try { return e && e.active() ? e.age() : 2; } catch (_) { return 2; } }
  function lvl() { var e = E(); try { return e && e.active() ? e.levelKey() : 'medium'; } catch (_) { return 'medium'; } }
  function haveSet(t) { try { return typeof DIR_UNIT !== 'undefined' && !!DIR_UNIT[t]; } catch (_) { return false; } }
  function F$(id) { return F[id] || (F[id] = { b: {}, d: {} }); }

  /* the planned level of a town (static: the layout of the town must never change with its fortunes) and the CURRENT one (a captured, razed or re-founded town is no fortress any more) */
  X.planned = function (id) { var t = town(id); return t && t.ft ? t.ft | 0 : 0; };
  X.level = function (id) { var t = town(id); if (!t || !t.ft) return 0; var r = recOf(id); return r && (r.cap || r.rz || r.reb) ? 0 : t.ft | 0; };
  X.active = X.level;
  X.label = function (fort) { return fort >= 4 ? T('Citadel: needs siege') : fort >= 3 ? T('Fortress: needs siege') : fort >= 2 ? T('Fortified town: needs siege') : ''; };
  X.state = function () { return JSON.parse(JSON.stringify(F)); };

  var ROLE = { wall: 1, gate: 1, tower: 1, keep: 1 };
  function xarr(lv) { var a = (K.arrows[lv] || 0) + (eAge() >= 3 ? 1 : 0) + (lvl() === 'hard' ? 1 : lvl() === 'easy' ? -1 : 0); return Math.max(0, a); }
  /* window.js spawnScenery hook: a wall / gate / tower / keep of a fortified town becomes a real, targetable building */
  X.part = function (b, p, st) {
    var site = st.sites && st.sites[p.site]; if (!site || !ROLE[p.role]) return;
    var id = site.id, lv = X.level(id); if (!lv) return;
    var mul = (K.hp[Math.min(4, lv)] || K.hp[2])[p.role] || 1, key = p.x + ',' + p.y, d = F[id] && F[id].d[key];
    b.fort = lv; b.gar = id; b.fkey = key; b.frole = p.role; b.maxhp = Math.round(DEFS[p.type].hp * mul);
    b.hp = d > 0 ? Math.min(d, b.maxhp) : b.maxhp;
    var w = war(id); b.neu = !w; b.peace = !w || holdOn(id) || razingOn(id); b.fclosed = p.role === 'gate' && w;
    if (p.role === 'tower') b.xarr = xarr(lv);
  };
  /* realm.js keepPart wrapper: a broken part stays broken across window shifts */
  (function () { var r = R(); if (!r || r.__fort) return; r.__fort = 1; var kp = r.keepPart;
    r.keepPart = function (siteId, p) { if (kp && !kp.call(r, siteId, p)) return false; var f = F[siteId]; return !(f && f.b[p.x + ',' + p.y]); };
    r.fortOf = X.planned;
    var ex = r.exportState; r.exportState = function () { flush(); var o = ex.apply(r, arguments); if (o) { var any = false, k; for (k in F) { any = true; break; } if (any) o.fo = JSON.parse(JSON.stringify(F)); } return o; };
    var ini = r.init; r.init = function (o) { F = {}; try { var fo = o && o.state && o.state.fo; if (fo && typeof fo === 'object') for (var id in fo) { var s = fo[id]; if (s && typeof s === 'object') F[id] = { b: s.b && typeof s.b === 'object' ? s.b : {}, d: s.d && typeof s.d === 'object' ? s.d : {} }; } } catch (_) {} return ini.apply(r, arguments); };
    var tk = r.tick; r.tick = function () { var v = tk.apply(r, arguments); try { X.tick(); } catch (_) {} return v; };
    var wk = r.wake; r.wake = function (st, chunks) { return wrapWake('gar', wk, r, st, chunks); };
  })();
  (function () { var c = root.PE_RENC; if (!c || c.__fort) return; c.__fort = 1; var wk = c.wake; c.wake = function (st, chunks) { return wrapWake('enc', wk, c, st, chunks); }; })();

  /* damage is remembered; a broken part is recorded; the keep falling ends the garrison's will to fight */
  function remember(b) { if (b.hp < b.maxhp) F$(b.gar).d[b.fkey] = Math.max(1, Math.round(b.hp)); else if (F[b.gar] && F[b.gar].d[b.fkey]) delete F[b.gar].d[b.fkey]; }
  function flush() { try { buildings.forEach(function (b) { if (b.fort && b.gar && !b.dead) remember(b); }); } catch (_) {} }
  X.broke = function (b) {
    if (!b || !b.fort || !b.gar) return; var f = F$(b.gar); f.b[b.fkey] = 1; delete f.d[b.fkey];
    var t = town(b.gar), nm = t ? t.name : '';
    if (b.frole === 'keep') {
      var n = 0; try { units.forEach(function (u) { if (u.gar === b.gar && !u.dead) { u.hp = 0; u.dead = true; n++; } }); var st = root.PE_WINDOW && root.PE_WINDOW.state(); if (st && st.dormant) st.dormant.forEach(function (r) { r.units.forEach(function (u) { if (u.gar === b.gar && !u.dead) { u.dead = true; u.hp = 0; n++; } }); }); } catch (_) {}
      say(T('The keep of {0} has fallen: the garrison surrenders', nm));
    } else if (!f.said) { f.said = 1; say(T('Breach! The defences of {0} are broken', nm)); }
  };
  X.tick = function () {
    if (typeof time !== 'number' || typeof buildings === 'undefined') return; if (X._t && time - X._t < 0.5 && time >= X._t) return; X._t = time;
    buildings.forEach(function (b) {
      if (!b.fort || b.dead) return; var id = b.gar, w = war(id);
      b.neu = !w; b.peace = !w || holdOn(id) || razingOn(id);
      if (b.frole === 'gate') { var cl = w; if (cl !== !!b.fclosed) { b.fclosed = cl; try { gateBlock(b, cl); } catch (_) {} } }
      if (b.frole === 'tower') b.xarr = xarr(b.fort);
      remember(b);
    });
    lazyTick();
  };
  X.stats = function (id) {
    var o = { walls: 0, gates: 0, towers: 0, keep: 0, hp: 0, maxhp: 0, broken: 0 }; buildings.forEach(function (b) { if (b.fort && b.gar === id && !b.dead) { o[b.frole === 'wall' ? 'walls' : b.frole === 'gate' ? 'gates' : b.frole === 'tower' ? 'towers' : 'keep']++; o.hp += b.hp; o.maxhp += b.maxhp; } });
    var f = F[id]; if (f) for (var k in f.b) o.broken++; return o;
  };

  /* siege defenders and the leash of a fortress garrison */
  X.roster = function (ros, t) {
    var lv = t && t.ft | 0; if (lv < 3) return ros; var out = Object.assign({}, ros), e = E(), age = eAge(), L = e && e.active() ? e.L() : { siege: 1 }, row = K.siege[Math.min(4, lv)] && K.siege[Math.min(4, lv)][Math.min(4, age)];
    if (!row || age < 3) return out; Object.keys(row).forEach(function (ty) { var n = Math.round(row[ty] * (L.siege == null ? 1 : L.siege)); if (n > 0 && haveSet(ty)) out[ty] = (out[ty] || 0) + n; });
    return out;
  };
  X.leash = function (t, def) {
    if (!t || !(t.ft | 0)) return 0; var C = root.PE_CITY, r = (C && C.rankOf(t.t).r) || 6; return Math.max(3, Math.min(def || 9, r - K.leashInset));
  };

  /* ----------------------------------------------------------- lazy re-roster */
  function tagOf(u) { return u.gar || u.enc || null; }
  function liveIds() { var s = {}; try { units.forEach(function (u) { var g = tagOf(u); if (g && !u.dead) s[g] = (s[g] || 0) + 1; }); } catch (_) {} return s; }
  function targetAge(kind, id) {
    var e = E(); if (!e || !e.active() || !(e.scale() > 0)) return 0;
    if (kind === 'gar') { var t = town(id); return t ? e.effAge(t.gt || t.tier, undefined, t.rank) : 0; }
    var P = root.PE_RENC && root.PE_RENC.place && root.PE_RENC.place(id); if (!P || P.kind !== 'bandits' || (P.data && P.data.gentle)) return 0;
    return e.effAge(P.tier, undefined, undefined, false);
  }
  function reset(kind, id) { var m = kind === 'gar' ? R() : root.PE_RENC; return !!(m && m.resetSite && m.resetSite(id)); }
  function onScreen(x, y) { try { var p = w2s(x, y), sx = cw / 2 + (p[0] - camX) * zoom, sy = ch / 2 + (p[1] - camY) * zoom; return sx > -160 && sy > -160 && sx < cw + 160 && sy < ch + 160; } catch (_) { return true; } }
  function undamaged(list) { return list.every(function (u) { return !u.dead && u.hp >= u.maxhp - 0.5 && !u.hero; }); }
  /* chunks about to wake: dormant men of an old roster are dropped and the place rolls again at the current age (called BEFORE the module's own wake, which then respawns it) */
  function pre(kind, st, chunks) {
    if (!lazy || !st.dormant) return; var live = liveIds(), groups = {}, tag = kind === 'gar' ? 'gar' : 'enc';
    chunks.forEach(function (c) { var rec = st.dormant.get(c[0] + ',' + c[1]) || st.dormant.get(c[1] * st.NC + c[0]); if (rec) rec.units.forEach(function (u) { if (u[tag]) (groups[u[tag]] || (groups[u[tag]] = [])).push(u); }); });
    Object.keys(groups).forEach(function (id) {
      if (live[id]) return; var ta = targetAge(kind, id), list = groups[id]; if (!ta || !undamaged(list)) return;
      var have = Math.min.apply(null, list.map(function (u) { return u.ea || 0; })); if (have >= ta) return;
      if (!reset(kind, id)) return;
      st.dormant.forEach(function (rec) { rec.units = rec.units.filter(function (u) { return u[tag] !== id; }); });
      X.last = { kind: kind, id: id, from: have, to: ta }; (X.log || (X.log = [])).push(X.last);
    });
  }
  function wrapWake(kind, orig, self, st, chunks) {
    var before = null, cl = {}; try { before = new Set(units.filter(function (u) { return tagOf(u) && !u.dead; })); pre(kind, st, chunks); if (kind === 'gar') for (var id in F) { var rc = recOf(id); cl[id] = !!(rc && rc.cl); } } catch (_) {}
    /* call the original with ITS own arguments (st, chunks), never with this wrapper's: passing the wrapper's
       five would hand the token 'gar' to wake() where it expects the window state */
    var r = orig.call(self, st, chunks);
    try {
      if (before) units.forEach(function (u) { var g = tagOf(u); if (g && !u.dead && !before.has(u) && u.ea === undefined) { var ta = targetAge(u.gar ? 'gar' : 'enc', g); if (ta) u.ea = ta; } });
      for (var id2 in cl) { var rc2 = recOf(id2); if (cl[id2] && rc2 && !rc2.cl) delete F[id2]; }   /* its garrison regrew: the town repairs its walls (the scenery is rebuilt right after this wake) */
    } catch (_) {}
    return r;
  }
  /* the same for places that are LIVE but out of sight (a dev-switch age jump, a loaded save): every man undamaged, no soldier of yours within minOffMen tiles, not on screen */
  function lazyTick() {
    if (!lazy || X._lt && time - X._lt < K.reTick && time >= X._lt) return; X._lt = time; var e = E(); if (!e || !e.active() || !(e.scale() > 0)) return;
    var groups = {}, mine = [];
    units.forEach(function (u) { if (u.dead) return; if (u.team === 0) { if (u.type !== 'vill') mine.push(u); return; } var g = tagOf(u); if (g) (groups[g] || (groups[g] = [])).push(u); });
    Object.keys(groups).forEach(function (id) {
      var list = groups[id], kind = list[0].gar ? 'gar' : 'enc', ta = targetAge(kind, id); if (!ta || !undamaged(list)) return;
      if (Math.min.apply(null, list.map(function (u) { return u.ea || 0; })) >= ta) return;
      var cx = 0, cy = 0; list.forEach(function (u) { cx += u.x; cy += u.y; }); cx /= list.length; cy /= list.length;
      if (onScreen(cx, cy) || mine.some(function (u) { return Math.hypot(u.x - cx, u.y - cy) < K.minOffMen; })) return;
      X.reroster(id, kind, list);
    });
  }
  X.reroster = function (id, kind, list) {
    kind = kind || (town(id) ? 'gar' : 'enc'); list = list || units.filter(function (u) { return tagOf(u) === id && !u.dead; });
    var m = kind === 'gar' ? R() : root.PE_RENC; if (!m || !reset(kind, id)) return false;
    list.forEach(function (u) { u.dead = true; u.hp = 0; u.rerost = 1; });
    try { units = units.filter(function (u) { return !u.rerost; }); } catch (_) {}
    var n = m.spawn(id); X.last = { kind: kind, id: id, to: targetAge(kind, id), live: true, n: n }; (X.log || (X.log = [])).push(X.last);
    var ta = targetAge(kind, id); units.forEach(function (u) { if (tagOf(u) === id && !u.dead && u.ea === undefined && ta) u.ea = ta; });
    return true;
  };
  /* A difficulty change is NOT an age-up (docs/DIFFICULTY.md: the next spawn follows the new level; the men on the map keep their roster). Every man standing now takes the
     age the new level gives his place, live or asleep, so the lazy re-roster (pre / lazyTick) cannot read the level change as an old roster and replace him. Loading an old
     save still leaves its men unstamped (this runs only when the level changes), so they re-roster once, at first contact, as before. */
  X.restamp = function () {
    var e = E(); if (!e || !e.active || !e.active()) return 0;
    var n = 0, st = root.PE_WINDOW && root.PE_WINDOW.state ? root.PE_WINDOW.state() : null;
    function one(u) {
      if (!u || u.dead) return; var id = tagOf(u); if (!id) return;
      var ta = targetAge(u.gar ? 'gar' : 'enc', id); if (!ta || u.ea === ta) return;
      u.ea = ta; n++;
    }
    try { units.forEach(one); } catch (_) {}
    try { if (st && st.dormant) st.dormant.forEach(function (r) { r.units.forEach(one); }); } catch (_) {}
    return n;
  };
  X.lazyOn = function (on) { lazy = !!on; };
  root.PE_FORT = X;
  if (typeof module !== 'undefined' && module.exports) module.exports = X;
})(typeof window !== 'undefined' ? window : this);
