/* Medieval Ages: THE ONE-TAP ATTACK FLOW (docs/ENEMY_REALMS.md "Attack sheet"). The round sword button (bottom left of the roam HUD) opens a compact "Nearby targets" sheet:
 * the nearest attackable places for the DEPLOYED army, each with a difficulty chip (the army's power against the garrison / camp), the spoils and a big Attack button. Attack closes the
 * sheet and the army starts marching at once (attack-move: it engages on arrival). A "Quick attack" row picks the best Fair target in one tap.
 *
 * DEPLOYED = exactly the current selection (soldiers, monks, scouts and villagers, box-selected or tapped; the ghost box-select has already woken sleepers); with nothing selected, all
 * soldiers (no villagers, no monks, no scouts). A row of type chips (count per type) can exclude a type. Villagers, monks and scouts are SUPPORT: they march with the army but hold at
 * attackHold tiles from the town until you move them (so they are not slaughtered); the fighters attack-move into the town. The whole party walks at its slowest unit's speed.
 * Top half: PURE (difficulty, quick pick, ordering, counts, party speed, hold point; tests/unit/attack.test.cjs). Bottom half: the sheet and the march. */
(function (root) {
  'use strict';
  var doc = root.document, X = {};
  var K = { attackEasy: 2.5, attackFair: 1.2, attackHard: 0.7, attackHold: 14, attackRows: 5, attackMaxRows: 12, attackEnabled: true };
  var SUPPORT = { vill: 1, monk: 1 };
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  /* ================================================================== PURE ================================================================== */
  X.K = K;
  X.tune = function (over) { var k = {}, o = over || {}, n; for (n in K) k[n] = typeof o[n] === typeof K[n] && (typeof K[n] !== 'number' || isFinite(o[n])) ? o[n] : K[n]; return k; };
  /* army power against defender power: Easy >= attackEasy x, Fair >= attackFair x, Hard >= attackHard x, else Deadly. No defenders = easy; no army = deadly. */
  X.difficulty = function (army, foe, k) {
    k = k || K; army = Math.max(0, +army || 0); foe = Math.max(0, +foe || 0);
    if (foe <= 0) return 'easy'; if (army <= 0) return 'deadly';
    var r = army / foe; return r >= k.attackEasy ? 'easy' : r >= k.attackFair ? 'fair' : r >= k.attackHard ? 'hard' : 'deadly';
  };
  X.isSupport = function (type, sc) { return !!(sc || SUPPORT[type]); };
  X.sortRows = function (rows) { return rows.slice().sort(function (a, b) { return a.dist - b.dist || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); }); };
  /* the best Fair target nearest to you, else the nearest Easy, else none (rows in any order) */
  X.quickPick = function (rows) {
    var s = X.sortRows(rows), i; for (i = 0; i < s.length; i++) if (s[i].diff === 'fair') return s[i];
    for (i = 0; i < s.length; i++) if (s[i].diff === 'easy') return s[i];
    return null;
  };
  /* counts by type, most numerous first: [{type, n, support}] */
  X.counts = function (list) {
    var m = {}; list.forEach(function (u) { m[u.type] = m[u.type] || { type: u.type, n: 0, support: X.isSupport(u.type, u.sc) }; m[u.type].n++; });
    return Object.keys(m).map(function (k) { return m[k]; }).sort(function (a, b) { return b.n - a.n || (a.type < b.type ? -1 : 1); });
  };
  /* power of the fighters (support adds 0): units [{type, sc}], powerOf(type) */
  X.armyPower = function (list, powerOf) { var p = 0; list.forEach(function (u) { if (!X.isSupport(u.type, u.sc)) p += powerOf(u.type) || 0; }); return p; };
  /* the deployed set: the selection when there is one, else every soldier; excluded = {type: true} */
  X.deployList = function (selected, all, excluded) {
    var base = selected.length ? selected : all.filter(function (u) { return !X.isSupport(u.type, u.sc) && !u.sc; });
    return base.filter(function (u) { return !(excluded && excluded[u.type]); });
  };
  X.partySpeed = function (speeds) { var m = Infinity; speeds.forEach(function (s) { if (s > 0 && s < m) m = s; }); return m === Infinity ? 0 : m; };
  X.holdPoint = function (target, from, dist) {                    /* attackHold tiles from the target, towards where the army comes from */
    var vx = from.x - target.x, vy = from.y - target.y, L = Math.hypot(vx, vy) || 1; if (L <= dist) return { x: from.x, y: from.y };
    return { x: target.x + vx / L * dist, y: target.y + vy / L * dist };
  };

  if (typeof module !== 'undefined' && module.exports) module.exports = X;
  root.PE_ATTACK = X;
  if (!doc) return;

  /* ================================================================== ENGINE: the sheet and the march ================================================================== */
  var sheet = null, openNow = false, excl = {}, css = false, timer = null, sig = '', pace = [];
  function kk() { var e = root.PE_OW && root.PE_OW.econ, t = e && e.tune, o = {}; if (t) for (var n in K) if (n in t) o[n] = t[n]; return X.tune(o); }
  function R() { return root.PE_ROAM; }
  function on() { var r = R(); return !!(r && r.active && r.ready && !r.defeated && root.PE_WINDOW && root.PE_WINDOW.state()); }
  function say(m) { try { toast(m); } catch (_) {} }
  function powerOf(t) { return root.PE_HOME && PE_HOME.raidUnitPower ? PE_HOME.raidUnitPower(t) : 1; }
  function liveOwn(u) { return u && u.kind === 'unit' && u.team === 0 && !u.dead && !u.garrisoned && units.indexOf(u) >= 0; }
  X.selected = function () { return selection.filter(liveOwn); };
  X.deploy = function () {
    var all = units.filter(liveOwn); return X.deployList(X.selected(), all, excl);
  };
  X.deployAll = function () { var s = X.selected(), all = units.filter(liveOwn); return X.deployList(s, all, {}); };   /* before the type chips */
  X.exclude = function (type) { if (excl[type]) delete excl[type]; else excl[type] = true; render(); return !!excl[type]; };
  X.excluded = function () { return Object.keys(excl); };
  X.center = function () {
    var st = PE_WINDOW.state(), l = X.deploy(); if (!l.length) l = units.filter(liveOwn);
    if (!l.length) { var g = R().info().group; return { gx: g.gx, gy: g.gy }; }
    var x = 0, y = 0; l.forEach(function (u) { x += u.x; y += u.y; }); return { gx: x / l.length + st.ox, gy: y / l.length + st.oy };
  };
  X.headerInfo = function () {
    var all = X.deployAll(), c = X.counts(all); return { total: X.deploy().length, chips: c.map(function (e) { return { type: e.type, n: e.n, support: e.support, off: !!excl[e.type] }; }) };
  };
  function unitName(t) { var e = root.PE_OW && root.PE_OW.econ; var n = e && e.unitName ? e.unitName(t) : (DEFS[t] && DEFS[t].name) || t; return n; }

  /* the rows: realm towns and bandit camps, nearest first */
  X.rows = function () {
    if (!on()) return []; var from = X.center(), k = kk(), set = X.deploy(), ap = X.armyPower(set, powerOf), rows = [], D = root.PE_DIPLO;
    if (root.PE_REALM && PE_REALM.active()) PE_REALM.targets(from).forEach(function (t) {
      var fp = PE_REALM.forcePower(t.id), st = D ? D.stance(t.realmId) : 'neutral';
      rows.push({ id: t.id, kind: 'town', name: t.name, realm: t.realm, dist: t.dist, men: t.left, tier: t.tier, diff: X.difficulty(ap, fp, k), foe: fp, spoils: PE_REALM.purseFor(t.id), plunder: t.plunderText, tribute: t.tribute,
        hint: t.hostile ? '' : (st === 'ally' && !t.own) ? 'ally' : 'surprise', gx: t.gx, gy: t.gy });
    });
    if (root.PE_RENC && PE_RENC.active()) PE_RENC.targets(from).forEach(function (c) {
      var ros = root.PE_ENC.banditForce(c.tier, null), fp = 0, u; for (u in ros) fp += ros[u] * powerOf(u);
      rows.push({ id: c.id, kind: 'camp', name: c.name, realm: '', dist: c.dist, men: c.force, tier: c.tier, diff: X.difficulty(ap, fp, k), foe: fp, spoils: c.loot, tribute: 0, hint: '', gx: c.gx, gy: c.gy });
    });
    return X.sortRows(rows).slice(0, k.attackMaxRows);
  };
  X.quick = function () { return X.deploy().length ? X.quickPick(X.rows()) : null; };   /* no army to send = no quick pick (X.go would only say 'No army yet') */

  /* ---------------------------------------------------------------- the march */
  function clearPace() { pace.forEach(function (u) { if (u._spd0 !== undefined) { if (u._spd0) u.spd = u._spd0; else delete u.spd; delete u._spd0; } }); pace = []; }
  function applyPace(list) {
    clearPace(); var m = X.partySpeed(list.map(function (u) { return DEFS[u.type].spd; })); if (!m) return;
    list.forEach(function (u) { if (u.sc) return; u._spd0 = u.spd || 0; u.spd = m; pace.push(u); });
  }
  X.paced = function () { return pace.length; };
  X.go = function (id) {
    if (!on()) return false; var row = X.rows().filter(function (r) { return r.id === id; })[0];
    if (!row) { var tw = root.PE_REALM && PE_REALM.town(id); var cp = root.PE_RENC && PE_RENC.posOf && PE_RENC.posOf(id); if (!tw && !cp) return false; row = { id: id, gx: tw ? PE_REALM.posOf(id).gx : cp.gx, gy: tw ? PE_REALM.posOf(id).gy : cp.gy, name: id, kind: tw ? 'town' : 'camp' }; }
    var set = X.deploy(); if (!set.length) { say(T('No army yet: train troops in the Barracks')); return false; }
    var k = kk(), st = PE_WINDOW.state(), fighters = set.filter(function (u) { return !X.isSupport(u.type, u.sc) && !u.sc; }), support = set.filter(function (u) { return X.isSupport(u.type, u.sc) || u.sc; }), c = X.center(), r0 = R();
    close(); try { if (root.PE_OW && root.PE_OW.isOpen()) root.PE_OW.close(); } catch (_) {}
    applyPace(set); var saved = selection;
    if (support.length) {                                          /* villagers, monks, scouts: to the hold point behind the fight */
      var hp = X.holdPoint({ x: row.gx, y: row.gy }, { x: c.gx, y: c.gy }, k.attackHold); selection = support; r0.go(hp.x, hp.y, true);
    }
    if (fighters.length) { selection = fighters; r0.go(row.gx, row.gy, true); if (r0.goal) r0.goal.am = true; }   /* attack-move: auto-engage on the way and on arrival, neutral or not */
    selection = set; try { refreshPanel(true); } catch (_) {}
    X.last = { id: id, fighters: fighters.length, support: support.length, goal: r0.goal ? { x: r0.goal.x, y: r0.goal.y, am: !!r0.goal.am } : null, paced: pace.length };
    say(T('Attacking {0}', row.name || id)); try { sfx('atk'); } catch (_) {}
    return true;
  };
  X.quickGo = function () { var q = X.quick(); if (!q) { say(T('No good targets nearby: explore with your scout')); return false; } return X.go(q.id); };
  X.tick = function () { if (pace.length && R() && !R().goal && !(R().xw && R().xw.length)) clearPace(); };

  /* ---------------------------------------------------------------- the sheet */
  function addCss() {
    if (css) return; css = true; var s = doc.createElement('style');
    s.textContent = '#atkSheet{position:fixed;z-index:42;left:calc(10px + env(safe-area-inset-left));bottom:calc(98px + env(safe-area-inset-bottom));width:min(320px,calc(100vw - 20px));max-height:min(62vh,420px);overflow-y:auto;-webkit-overflow-scrolling:touch;touch-action:pan-y;box-sizing:border-box;background:rgba(10,14,9,.94);border:1px solid #c9a253;border-radius:12px;padding:8px 10px 10px;box-shadow:0 6px 20px rgba(0,0,0,.6);font:12px/1.3 Palatino,Georgia,serif;color:#efe8d6;display:none}' +
      '#atkSheet h4{margin:0 0 4px;font-size:13px;color:#ecd29a;letter-spacing:.03em;display:flex;justify-content:space-between;align-items:center}#atkSheet h4 button{font:700 14px Palatino,Georgia,serif;color:#e6dcc0;background:none;border:0;padding:2px 8px;cursor:pointer}' +
      '#atkSheet .atkDep{color:#bdb59f;margin-bottom:6px}#atkSheet .atkChips{display:flex;flex-wrap:wrap;gap:4px;margin:3px 0 6px}#atkSheet .atkChip{font:700 11px Palatino,Georgia,serif;color:#e6dcc0;background:rgba(255,255,255,.06);border:1px solid rgba(201,162,83,.5);border-radius:10px;padding:4px 8px;cursor:pointer;touch-action:manipulation}#atkSheet .atkChip.off{opacity:.4;text-decoration:line-through}#atkSheet .atkChip.sup{border-style:dashed}' +
      '#atkSheet .atkRow{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 0;border-top:1px solid rgba(201,162,83,.25)}#atkSheet .atkRow>div{min-width:0}#atkSheet b{color:#f3e6c0;font-size:12.5px}#atkSheet .atkNo{color:#d9d1bd;white-space:nowrap}#atkSheet .atkHint{color:#9a9482;font-size:10.5px}' +
      '#atkSheet .atkGo{flex:none;min-width:74px;min-height:40px;font:700 13px Palatino,Georgia,serif;color:#fff3d0;background:#8e2a22;border:1px solid #e0a27a;border-radius:9px;padding:6px 10px;cursor:pointer;touch-action:manipulation}#atkSheet .atkQuick{width:100%;min-height:44px;margin:2px 0 4px;font:700 14px Palatino,Georgia,serif;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:10px;cursor:pointer;touch-action:manipulation}' +
      '#atkSheet .atkD{display:inline-block;font:700 10.5px Palatino,Georgia,serif;border-radius:8px;padding:1px 7px;margin-left:4px}#atkSheet .atkD.easy{background:#2f7a45;color:#fff}#atkSheet .atkD.fair{background:#b8902a;color:#1b1408}#atkSheet .atkD.hard{background:#c4651f;color:#fff}#atkSheet .atkD.deadly{background:#a8322a;color:#fff}' +
      '#atkSheet .atkNone{color:#bdb59f;padding:6px 0}#atkSheet .atkScout{margin-top:4px;min-height:40px;padding:6px 12px;font:700 13px Palatino,Georgia,serif;color:#fff3d0;background:#7a5a1c;border:1px solid #c9a253;border-radius:9px;cursor:pointer}';
    doc.head.appendChild(s);
  }
  var DL = { easy: 'Easy', fair: 'Fair', hard: 'Hard', deadly: 'Deadly' };
  function html() {
    var k = kk(), rows = X.rows(), q = X.quick(), hd = X.headerInfo(), h = '<h4><span>' + esc(T('Nearby targets')) + '</span><button type="button" data-x="1" aria-label="' + esc(T('Close')) + '">×</button></h4>';
    h += '<div class="atkDep">' + esc(T('Deploying: {0}', hd.total)) + '</div><div class="atkChips">' + hd.chips.map(function (c) { return '<button type="button" class="atkChip' + (c.off ? ' off' : '') + (c.support ? ' sup' : '') + '" data-t="' + esc(c.type) + '">' + esc(unitName(c.type)) + ' ' + c.n + '</button>'; }).join('') + '</div>';
    if (!rows.length) {
      h += '<div class="atkNone">' + esc(T('No targets discovered yet. Explore to find them.')) + '</div>';
      if (root.PE_SCOUT && PE_SCOUT.units && PE_SCOUT.units().length) h += '<button type="button" class="atkScout" data-scout="1">' + esc(T('Send scout')) + '</button>';
      return h;
    }
    h += '<button type="button" class="atkQuick" data-quick="1">' + esc(T('Quick attack')) + (q ? ' · ' + esc(q.name) : '') + '</button>';
    if (!q) h += '<div class="atkNone">' + esc(T('No good targets nearby: explore with your scout')) + '</div>';
    rows.slice(0, k.attackRows + 0).forEach(function (r) {
      var hint = r.hint === 'surprise' ? ' <span class="atkHint">' + esc(T('(surprise attack)')) + '</span>' : r.hint === 'ally' ? ' <span class="atkHint">' + esc(T('(breaks the alliance)')) + '</span>' : '';
      h += '<div class="atkRow" data-row="' + esc(r.id) + '"><div><b>' + esc(r.name) + '</b>' + (r.realm ? ' <span class="atkNo">' + esc(r.realm) + '</span>' : '') + '<span class="atkD ' + r.diff + '">' + esc(T(DL[r.diff])) + '</span>' + hint + '<br><span class="atkNo">' + esc(T('{0} km', Math.round(r.dist))) + '</span> · <span class="atkNo">' +
        (r.men === 1 ? esc(T('1 man')) : esc(T('{0} men', r.men))) + '</span> · <span class="atkNo">' + esc(r.kind === 'town' ? T('Plunder: {0}', r.plunder || T('nothing')) + ' · ' + T('Tribute: {0} gold every {1} min', r.tribute, 5) : T('Loot {0}', r.spoils)) + '</span></div><button type="button" class="atkGo" data-id="' + esc(r.id) + '">' + esc(T('Attack')) + '</button></div>';
    });
    return h;
  }
  function signature() { var r = X.rows(), hd = X.headerInfo(); return r.map(function (x) { return x.id + x.diff + x.men + Math.round(x.dist); }).join('|') + '#' + hd.total + hd.chips.map(function (c) { return c.type + c.n + c.off; }).join(','); }
  function render() { if (!sheet || !openNow) return; sig = signature(); sheet.innerHTML = html(); }
  function mk() {
    if (sheet) return sheet; addCss(); sheet = doc.createElement('div'); sheet.id = 'atkSheet'; sheet.setAttribute('role', 'dialog'); sheet.setAttribute('aria-label', T('Nearby targets'));
    ['pointerdown', 'touchstart', 'mousedown'].forEach(function (n) { sheet.addEventListener(n, function (ev) { ev.stopPropagation(); }); });
    sheet.addEventListener('click', function (ev) {
      ev.stopPropagation(); var t = ev.target, b;
      if ((b = t.closest && t.closest('button[data-x]'))) return close();
      if ((b = t.closest && t.closest('button[data-t]'))) return X.exclude(b.getAttribute('data-t'));
      if ((b = t.closest && t.closest('button[data-quick]'))) return X.quickGo();
      if ((b = t.closest && t.closest('button[data-scout]'))) { try { PE_SCOUT.explore(PE_SCOUT.units()); } catch (_) {} close(); return; }
      if ((b = t.closest && t.closest('button[data-id]'))) return X.go(b.getAttribute('data-id'));
    });
    doc.body.appendChild(sheet); return sheet;
  }
  function open() {
    if (openNow || !on()) return false; mk(); excl = {}; openNow = true; sheet.style.display = 'block'; render();
    timer = setInterval(function () { if (!on()) return close(); if (signature() !== sig) render(); }, 700); return true;
  }
  function close() { if (!openNow) return false; openNow = false; if (sheet) sheet.style.display = 'none'; if (timer) { clearInterval(timer); timer = null; } return true; }
  X.open = open; X.close = close; X.toggle = function () { return openNow ? close() : open(); }; X.isOpen = function () { return openNow; };
  /* index.html commandSelected(): the sword in the roam world. false = keep the old behaviour (a placing building, only villagers selected, towers) */
  X.onSword = function () {
    if (!on() || !kk().attackEnabled || (typeof placing !== 'undefined' && placing)) return false;
    var sel = selection.filter(function (s) { return s.kind === 'unit' && s.team === 0 && !s.dead; });
    if (sel.length && sel.every(function (u) { return u.type === 'vill'; })) return false;
    if (!sel.length && selection.some(function (s) { return s.kind === 'bld'; })) return false;
    X.toggle(); return true;
  };
  doc.addEventListener('pointerdown', function (ev) { if (!openNow) return; var t = ev.target; if (t && t.closest && (t.closest('#atkSheet') || t.closest('#sword'))) return; close(); }, true);
  doc.addEventListener('keydown', function (ev) { if (openNow && (ev.key === 'Escape' || ev.key === 'Esc')) close(); }, true);
})(typeof self !== 'undefined' ? self : this);
