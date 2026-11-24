/* Medieval Ages: THE SIEGE ALERT and the one-tap SORTIE (docs/FORTIFIED_TOWNS.md "Siege sources and the siege alert", docs/RAIDS.md "The siege alert").
 *
 * A realm at war that sends a raid with rams or mangonels is a different danger from a band of foot raiders: the walls will not stop it, so the player is told in plain words and
 * given the answer in the same card. When an enemy siege engine (any team-1 unit with DEFS[t].engine) comes within K.range tiles of one of your buildings, or its first blow
 * lands on one, ONE alert fires per site per K.alertSec seconds:
 *   - a toast ("<Realm> is sieging <the place>: 2 rams, 1 mangonel"), the words only;
 *   - the attack horn (attackHorn, the trumpet of a blow on your village: not the 'horn' of the raid warning);
 *   - a ping in the world and a pulsing ring on the minimap at the siege (mmDraw, hooked in endless.js);
 *   - Space / Home jumps there (lastNote, the existing last-notification rule);
 *   - a Targets list row while the engines are there (roamenc.js renderTargets) and the small alert card with SORTIE.
 * SORTIE (the card, the Targets row and the command panel next to Unload): the nearest soldiers in a garrison near the siege step out, attack-move the nearest engine at once,
 * and walk back inside when they are idle after K.sortieSec seconds. Villagers stay inside. Nothing is saved: the rows are read from the live units, and a reload finds the
 * engines where they are.
 *
 * English copy only, and every line here has its Spanish key in lang_es.js. API  PE_SIEGE: K tick() rows() near(b, range) sortie(arg) hit(engine, building) mmDraw(...)
 * cardShown() alerts() state() reset() */
(function (root) {
  'use strict';
  var X = {}, doc = root.document;
  var K = {
    range: 14,          /* an engine this close to one of your buildings is besieging it (the doc's N) */
    alertSec: 30,       /* one alert per site: again only after this many seconds while the siege lasts */
    cardSec: 20,        /* the card hides itself after this; the Targets row stays while the engines do */
    sortieSec: 20,      /* the men walk back inside when they are idle after this */
    sortieWalkSec: 40,  /* ... and they keep trying for this long after the fight, in case the walk home is long */
    sortieRange: 10,    /* the nearest enemy engine this close to the besieged building is the sortie's target */
    pickRange: 26,      /* a garrison this close to the site may send the sortie */
    hitMemorySec: 30,   /* a first blow counts as contact this long, even when the engine outranges the scan */
    hitRange: 24,       /* an engine that just struck is looked for this far from the building it hit */
    pulseSec: 8,        /* the minimap ring fades this long after an alert */
    maxRows: 3
  };
  X.K = K;
  var rows = [], last = {}, marks = [], sorties = [], alerts = 0, css = false, cardEl = null, cardT = 0, cardRow = null;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function now() { return typeof time === 'number' ? time : 0; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function D(t) { return typeof DEFS !== 'undefined' && DEFS[t] ? DEFS[t] : null; }
  function engine(u) { var d = u && D(u.type); return !!(u && u.kind === 'unit' && !u.dead && d && d.engine); }
  function soldier(u) { return !!(u && u.kind === 'unit' && u.team === 0 && !u.dead && u.type !== 'vill' && u.type !== 'monk' && !u.animal); }
  function st() { try { return root.PE_WINDOW && root.PE_WINDOW.state ? root.PE_WINDOW.state() : null; } catch (_) { return null; } }
  function say(m) { try { if (typeof root.toast === 'function') root.toast(m); } catch (_) {} }

  /* ---------------------------------------------------------------- words ---------------------------------------------------------------- */
  var PLURAL = {
    ram: ['1 ram', '{0} rams'], mangonel: ['1 mangonel', '{0} mangonels'], springald: ['1 springald', '{0} springalds'], cannon: ['1 bombard', '{0} bombards']
  };
  var ORDER = ['ram', 'mangonel', 'springald', 'cannon'];
  /* "2 rams, 1 mangonel": the counts by type, biggest danger first; a type without its own plural line keeps its translated name */
  function engText(counts) {
    var out = [];
    ORDER.forEach(function (t) { var n = counts[t] | 0; if (!n) return; var p = PLURAL[t]; out.push(n === 1 ? T(p[0]) : T(p[1], n)); });
    Object.keys(counts).forEach(function (t) {
      var n = counts[t] | 0; if (!n || ORDER.indexOf(t) >= 0) return; var d = D(t); out.push(T(d ? d.name : t) + ' x' + n);
    });
    return out.join(', ');
  }
  X.engText = engText;
  function siteName(b) {
    if (!b) return T('your village');
    if (b.type === 'tc') return T('your village');
    var d = D(b.type), n = d && d.name;
    return n ? T('your {0}', T(n)) : T('your village');
  }
  function realmName(u) {
    var a = null; try { a = root.PE_RAID && root.PE_RAID.act ? root.PE_RAID.act() : null; } catch (_) {}
    if (a && u && u.rdn !== undefined && a.n === u.rdn) return T((a.src && a.src.name) || 'Raiders');
    if (u && u.enc) return T('Bandits');
    if (u && u.gar) {
      try {
        var t = root.PE_REALM && PE_REALM.town ? PE_REALM.town(u.gar) : null, Dp = root.PE_DIPLO, rs = Dp && Dp.realms ? Dp.realms() : [];
        if (t) for (var i = 0; i < rs.length; i++) if (rs[i].id === t.k) return T(rs[i].name);
      } catch (_) {}
    }
    return T('Raiders');
  }
  /* a force with a plural name (Raiders, Asaltantes, Vikings, Vikingos) sieges in the plural */
  function pluralName(n) { return /s$/.test(String(n || '')); }

  /* ---------------------------------------------------------------- what is besieging what ---------------------------------------------------------------- */
  function recentHit(u) { return !!(u && u.__siegeHitT !== undefined && now() - u.__siegeHitT <= K.hitMemorySec); }
  function nearestBuilding(u) {
    var b = null, bd = recentHit(u) ? K.hitRange : K.range;
    if (typeof buildings === 'undefined') return null;
    for (var i = 0; i < buildings.length; i++) {
      var q = buildings[i]; if (q.team !== 0 || q.dead) continue;
      var d = Math.hypot(u.x - q.cx, u.y - q.cy); if (d <= bd) { bd = d; b = q; }
    }
    return b;
  }
  /* the live rows: one per building that has an enemy engine within reach (or that one just struck). Sorted by the first contact. */
  function scan() {
    var out = [], by = {}, i;
    if (typeof units === 'undefined' || typeof buildings === 'undefined') return out;
    for (i = 0; i < units.length; i++) {
      var u = units[i]; if (!engine(u) || u.team !== 1 || u.garrisoned) continue;
      var b = nearestBuilding(u); if (!b) continue;
      var r = by[b.id];
      if (!r) { r = by[b.id] = { id: 'siege:' + b.id, siteId: b.id, b: b, engines: {}, men: 0, us: [], t: now() }; out.push(r); }
      r.engines[u.type] = (r.engines[u.type] || 0) + 1; r.men++; r.us.push(u);
    }
    var s = st();
    out.forEach(function (r) {
      var u0 = r.us[0], ox = s ? s.ox : 0, oy = s ? s.oy : 0;
      r.t = Math.min.apply(null, r.us.map(function (u) { return u.__siegeHitT !== undefined ? u.__siegeHitT : now(); }));
      r.realm = realmName(u0); r.site = siteName(r.b);
      r.text = pluralName(r.realm) ? T('{0} are sieging {1}: {2}', r.realm, r.site, engText(r.engines)) : T('{0} is sieging {1}: {2}', r.realm, r.site, engText(r.engines));
      r.x = r.b.cx; r.y = r.b.cy;
      r.ex = u0.x; r.ey = u0.y;
      r.gx = r.b.cx + ox; r.gy = r.b.cy + oy;
      r.egx = u0.x + ox; r.egy = u0.y + oy;
    });
    out.sort(function (a, b) { return a.t - b.t || a.siteId - b.siteId; });
    return out.slice(0, K.maxRows);
  }
  function clean(r) {
    return { id: r.id, siteId: r.siteId, realm: r.realm, site: r.site, engines: Object.assign({}, r.engines), men: r.men, text: r.text, gx: r.gx, gy: r.gy, t: r.t };
  }
  X.rows = function () { return scan().map(clean); };
  function rowById(id) {
    var rs = rows.length ? rows : scan(), i;
    for (i = 0; i < rs.length; i++) if (rs[i].id === id || rs[i].siteId === id) return rs[i];
    rs = scan(); for (i = 0; i < rs.length; i++) if (rs[i].id === id || rs[i].siteId === id) return rs[i];
    return null;
  }
  function enginesNear(b, range) {
    var out = [];
    if (!b || typeof units === 'undefined') return out;
    for (var i = 0; i < units.length; i++) {
      var u = units[i]; if (!engine(u) || u.team !== 1 || u.garrisoned) continue;
      if (Math.hypot(u.x - b.cx, u.y - b.cy) <= range) out.push(u);
    }
    return out;
  }
  X.near = function (b, range) {
    if (!b) return false;
    if (enginesNear(b, range || K.sortieRange).length) return true;
    var rs = rows.length ? rows : scan();
    for (var i = 0; i < rs.length; i++) if (Math.hypot(rs[i].x - b.cx, rs[i].y - b.cy) <= (range || K.sortieRange) + 4) return true;
    return false;
  };

  /* ---------------------------------------------------------------- the alert ---------------------------------------------------------------- */
  function fire(r) {
    var t = now(), prev = last[r.siteId];
    if (prev !== undefined && t - prev < K.alertSec) return false;
    last[r.siteId] = t; alerts++;
    marks.push({ gx: r.egx, gy: r.egy, t: t }); if (marks.length > 12) marks.shift();
    say(r.text);
    try { if (typeof root.attackHorn === 'function') root.attackHorn(r.ex, r.ey); } catch (_) {}
    try { if (typeof root.ping === 'function') root.ping(r.ex, r.ey, '#ff8a7a'); } catch (_) {}
    try { lastNote = { x: r.ex, y: r.ey, t: t }; } catch (_) {}   /* Space / Home jumps to the siege (index.html goNote) */
    showCard(r);
    return true;
  }
  /* index.html damage(): the first blow of an engine on one of your buildings is siege contact even when the engine stands outside the scan */
  X.hit = function (eng, b) {
    if (!engine(eng) || eng.team !== 1 || !b || b.kind !== 'bld' || b.team !== 0 || b.dead) return;
    eng.__siegeHitT = now();
    var rs = scan(), i;
    for (i = 0; i < rs.length; i++) if (rs[i].siteId === b.id) { fire(rs[i]); return; }
  };

  /* ---------------------------------------------------------------- the card ---------------------------------------------------------------- */
  function addCss() {
    if (css || !doc) return; css = true;
    var s = doc.createElement('style');
    s.textContent = '#siegeCard{position:fixed;left:8px;top:168px;z-index:42;box-sizing:border-box;width:min(248px,calc(100vw - 16px));padding:8px 10px 9px;border-radius:12px;background:rgba(20,12,10,.95);border:1px solid #d08a5a;color:#efe8d6;font:12px/1.35 Palatino,Georgia,serif;box-shadow:0 6px 18px rgba(0,0,0,.5);display:none}' +
      '#siegeCard b{display:block;color:#ffb08a;font-size:13px;letter-spacing:.02em;margin-bottom:2px}#siegeCard .scL{color:#e8d8c8}' +
      '#siegeCard .scB{display:flex;gap:6px;margin-top:7px}#siegeCard button{flex:1;font:700 12px Palatino,Georgia,serif;color:#fff3d0;background:#8a4a26;border:1px solid #d08a5a;border-radius:9px;padding:7px 8px;min-height:34px;cursor:pointer;touch-action:manipulation}' +
      '#siegeCard button.ghost{flex:0 0 auto;background:rgba(10,14,9,.8);color:#ecd29a}';
    doc.head.appendChild(s);
  }
  function hideCard() { if (cardEl) cardEl.style.display = 'none'; }
  function showCard(r) {
    if (!doc) return; addCss(); cardRow = r;
    if (!cardEl) {
      cardEl = doc.createElement('div'); cardEl.id = 'siegeCard'; doc.body.appendChild(cardEl);
      ['pointerdown', 'touchstart', 'mousedown'].forEach(function (n) { cardEl.addEventListener(n, function (ev) { ev.stopPropagation(); }); });
      cardEl.addEventListener('click', function (ev) {
        var b = ev.target.closest ? ev.target.closest('button[data-a]') : null; if (!b) return; ev.stopPropagation();
        var a = b.getAttribute('data-a');
        if (a === 'sortie') { if (cardRow) X.sortie(cardRow); return; }
        if (a === 'view') {
          try { if (root.PE_ENDLESS && cardRow) PE_ENDLESS.lookAt(cardRow.gx, cardRow.gy); } catch (_) {}
        }
        hideCard();
      });
    }
    cardEl.innerHTML = '<b>' + esc(T('Siege alert')) + '</b><div class="scL">' + esc(r.text) + '</div><div class="scB"><button type="button" data-a="sortie">' + esc(T('Sortie')) +
      '</button><button type="button" class="ghost" data-a="view">' + esc(T('View')) + '</button><button type="button" class="ghost" data-a="x" aria-label="' + esc(T('Close')) + '">&#215;</button></div>';
    cardEl.style.display = 'block'; cardT = now() + K.cardSec;
  }
  X.cardShown = function () { return !!cardEl && cardEl.style.display !== 'none'; };

  /* ---------------------------------------------------------------- the tick ---------------------------------------------------------------- */
  X.tick = function () {
    if (typeof paused !== 'undefined' && paused) return;
    if (typeof units === 'undefined' || typeof buildings === 'undefined') return;
    var t = now();
    rows = scan();
    rows.forEach(fire);
    marks = marks.filter(function (m) { return t - m.t <= K.pulseSec; });
    sorties = sorties.filter(function (s) {
      if (!s.u || s.u.dead || s.u.garrisoned) return false;
      if (t < s.due) return true;
      if (!s.b.dead && s.b.gcap && s.b.garrison.length < s.b.gcap && (!s.u.order || s.u.order.type === 'idle') && typeof enterGarrison === 'function') {
        try { enterGarrison(s.u, s.b); } catch (_) {}
        return false;
      }
      return !s.b.dead && t < s.due + K.sortieWalkSec;   /* still out: keep the door open while the man may yet go idle */
    });
    if (cardEl && cardEl.style.display !== 'none' && t > cardT) hideCard();
  };

  /* ---------------------------------------------------------------- the sortie ---------------------------------------------------------------- */
  function menIn(b) { return b && b.garrison ? b.garrison.filter(function (u) { return soldier(u) && !u.dead; }) : []; }
  function nearestGarrisoned(b, range) {
    var best = null, bd = range;
    for (var i = 0; i < buildings.length; i++) {
      var q = buildings[i]; if (q.team !== 0 || q.dead || !q.done || !q.gcap) continue;
      if (!menIn(q).length) continue;
      var d = Math.hypot(q.cx - b.cx, q.cy - b.cy); if (d <= bd) { bd = d; best = q; }
    }
    return best;
  }
  /* arg: a row, a row id ('siege:<building id>'), a building ({kind:'bld'}), {site:<building id>} or {b:<building>} */
  X.sortie = function (arg) {
    var r = null, b = null;
    if (typeof arg === 'string') r = rowById(arg);
    else if (arg && typeof arg === 'object') { if (arg.id) r = rowById(arg.id); else if (arg.siteId !== undefined) r = rowById(arg.siteId); b = arg.b || (arg.kind === 'bld' ? arg : null); }
    if (!b && r) b = r.b;
    if (!b && arg && arg.site !== undefined) { for (var j = 0; j < buildings.length; j++) if (buildings[j].id === arg.site) { b = buildings[j]; break; } }
    if (!b) { say(T('No enemy siege near')); return 0; }
    var engs = enginesNear(b, K.sortieRange);
    if (!engs.length && r && r.us) engs = r.us.filter(function (u) { return !u.dead; });
    if (!engs.length) { say(T('No enemy siege near')); return 0; }
    engs.sort(function (p, q) { return Math.hypot(p.x - b.cx, p.y - b.cy) - Math.hypot(q.x - b.cx, q.y - b.cy) || p.id - q.id; });
    var e = engs[0], src = b;
    if (!menIn(src).length) src = nearestGarrisoned(b, K.pickRange);
    if (!src) { say(T('No soldiers are garrisoned nearby')); return 0; }
    var men = menIn(src).slice(), made = [];
    men.forEach(function (u) {
      var i = src.garrison.indexOf(u); if (i < 0) return;
      src.garrison.splice(i, 1); u.garrisoned = null;
      var spot = typeof spotNear === 'function' ? spotNear(src) : [Math.floor(src.cx), Math.floor(src.cy)];
      u.x = spot[0] + 0.5; u.y = spot[1] + 0.5; u.path = null; u.moving = false;
      u.order = { type: 'amove', x: e.x, y: e.y, tgt: e };
      try { setPath(u, e.x, e.y); } catch (_) {}
      made.push(u);
    });
    if (!made.length) { say(T('No soldiers are garrisoned nearby')); return 0; }
    try { selection = made.slice(); } catch (_) {}
    try { if (typeof root.sfx === 'function') root.sfx('ok'); } catch (_) {}
    made.forEach(function (u) { sorties.push({ u: u, b: src, due: now() + K.sortieSec }); });
    hideCard();
    say(made.length === 1 ? T('{0} man sorties from {1}', made.length, siteName(src)) : T('{0} men sortie from {1}', made.length, siteName(src)));
    X.lastSortie = { n: made.length, siteId: src.id, target: e.id, at: now() };
    return made.length;
  };

  /* ---------------------------------------------------------------- the minimap ring ---------------------------------------------------------------- */
  X.mmDraw = function (c, Xf, Yf, rim) {
    var t = now(), i;
    for (i = 0; i < marks.length; i++) {
      var m = marks[i], k = 1 - (t - m.t) / K.pulseSec; if (k <= 0) continue;
      var p = rim(Xf(m.gx), Yf(m.gy)), pulse = 0.5 + 0.5 * Math.sin(t * 7);
      c.save(); c.strokeStyle = 'rgba(255,138,122,' + (0.3 + 0.55 * k).toFixed(3) + ')'; c.lineWidth = 1.5;
      c.beginPath(); c.arc(p.x, p.y, 4 + 6 * (1 - k) + pulse, 0, 6.2832); c.stroke();
      c.fillStyle = '#ff8a7a'; c.beginPath(); c.arc(p.x, p.y, 1.9, 0, 6.2832); c.fill(); c.restore();
    }
  };

  X.alerts = function () { return alerts; };
  X.state = function () { return { alerts: alerts, sorties: sorties.length, rows: scan().map(clean) }; };
  X.reset = function () { rows = []; last = {}; marks = []; sorties = []; alerts = 0; cardRow = null; hideCard(); };

  root.PE_SIEGE = X;
  if (typeof module !== 'undefined' && module.exports) module.exports = X;
})(typeof self !== 'undefined' ? self : this);
