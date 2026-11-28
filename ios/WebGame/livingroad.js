/* Medieval Ages: THE LIVING ROAD (overworld slice 5, behind the hidden World flag; docs/OVERWORLD_DESIGN.md "Roaming and encounters").
 *
 * A plain classic script that wires encounters.js (window.PE_ENC: deterministic bandits, monasteries, relic shrines, ruins, hunting grounds and
 * wandering merchants) into the overworld through the places registry (PE_OW.econ.registerKind / registerPlaces / addPlace). Every encounter is
 * playable from the WALK view: when the army comes within the interact radius a small non-blocking prompt opens (the same style as the mercenary
 * camp's), and nothing is ever automatic except what the world economy already does.
 *
 *   monastery   Rest (heals the wounded; the first visit may hand over a relic), Hire a monk or a Teutonic Knight for gold.
 *   relic       Collect (once). Collected relics show as a "Relics N" chip in the top bar (tap it for the list).
 *   ruin        Search: a gold cache into the treasury (once).      hunt  Hunt: food into a simple world stock (once; shown only if non-zero).
 *   merchant    one tap per offer; gold and the world stock change; a toast refuses when short.
 *   bandits     a camp with the tier shown as pips. Prompt: "Bandits (tier N): their force X" Attack / Walk away. They are on defensive stance and never
 *               chase. Attack needs SOLDIERS in the roster (villagers never fight). It opens a battle instance (PE_VILLAGE.battle, village.js): a small
 *               deterministic map, the roster's soldiers against the band on hold, Retreat always works. Victory pays the loot and clears the camp (it
 *               re-grows after ECON.enc.banditRegrowMin minutes); defeat removes the soldiers only (settlers stay), never a game over.
 *
 * State lives in pe_world_v1 under e.x.enc (collected relics, looted ruins, cleared camps with their clock time, monasteries used, wounded count,
 * the world stock). Tuning: PE_OW.econ.tune.enc = PE_ENC.tuneDefault() plus the knobs below, in the same ECON table as the gold density.
 *   window.PE_LIVINGROAD  battleDone(report) (called once by village.js), state(), places(kind), prompt(), isSoldier(type), soldiers()
 */
(function (root) {
  'use strict';
  var OW = root.PE_OW, ENC = root.PE_ENC, E = OW && OW.econ, doc = root.document;
  if (!OW || !ENC || !E) return;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }

  var TUNE = E.tune.enc = Object.assign(ENC.tuneDefault(), {
    banditRegrowMin: 180,   // minutes (clock time) until a cleared bandit camp holds a band again
    ruinRegrowMin: 240,     // roam world (roamenc.js): minutes until a searched ruin holds a gold cache again
    huntRegrowMin: 120,     // ... until a hunted-out ground holds a herd again
    useR: 8,                // ... tiles: a monastery, camp, shrine, ruin or merchant is used by a group within this many tiles of it
    healR: 14,              // ... tiles: Rest heals the player's units within this distance of the monastery
    banditLeash: 5,         // ... tiles a bandit strays from its post when it answers a foe; then it walks back to camp
    graceZone: 1.6,         // ... camps closer to home than graceRadius x this stand their ground (hit only what is in weapon reach) while the home grace period lasts (awareness model: PE_OW.tune.graceMin cap, graceAfterCastleMin, graceFloorMin, graceOnSeen)
    leaveR: 4,              // a dismissed prompt re-arms once the army is this far from the place
    labelScale: 3,          // map zoom (px per cell) from which a place shows its label
    iconScale: 1            // ... and from which it shows its icon (below that: a coloured dot)
  });
  var KIND_NAME = { bandits: 'Bandits', monastery: 'Monastery', relic: 'Relic shrine', ruin: 'Ruins', hunt: 'Hunting ground', merchant: 'Merchant' };
  var KIND_COL = { bandits: '#b8322a', monastery: '#7fb0e8', relic: '#f2c230', ruin: '#a8a090', hunt: '#7cb25a', merchant: '#6fcf97' };
  var RES_NAME = { g: 'gold', f: 'food', w: 'wood', s: 'stone' };

  /* ---- state (e.x.enc), normalised once so a load never rewrites it differently ---- */
  var mine = [], byId = {}, cache = null, el = {}, shown = null, dismissed = null;
  function cleanStock(s) { var o = { f: 0, w: 0, s: 0 }; for (var k in o) { var n = Math.floor(s && s[k]); if (isFinite(n) && n > 0) o[k] = n; } return o; }
  function ensure() {
    var x = E.ext(); if (!x) return null;
    var e = x.enc && typeof x.enc === 'object' ? x.enc : {};
    var st = e.st && typeof e.st === 'object' ? e.st : {}, cl = {}, k;
    st = Object.assign(ENC.newState(), st);
    if (!Array.isArray(st.relics)) st.relics = [];
    st.armyLost = !!st.armyLost; st.gameOver = false;
    for (k in (e.cl || {})) if (isFinite(e.cl[k])) cl[k] = e.cl[k];
    x.enc = { st: st, cl: cl, wd: Math.max(0, Math.floor(e.wd) || 0), stock: cleanStock(e.stock) };
    return x.enc;
  }
  function en() { var x = E.ext(); return (x && x.enc) || ensure(); }
  function isSoldier(t) { return !!(typeof DEFS !== 'undefined' && DEFS[t] && !DEFS[t].size && t !== 'vill' && t !== 'monk'); }
  function soldiers() { var r = E.roster(), o = {}; for (var k in r) if (isSoldier(k) && r[k] > 0) o[k] = r[k]; return o; }
  function count(r) { var n = 0; for (var k in r) n += r[k]; return n; }
  function regrowMs() { return TUNE.banditRegrowMin * 60000; }
  function cleared(p) {
    if (root.PE_RENC && root.PE_RENC.active && root.PE_RENC.active()) return root.PE_RENC.cleared(p.id);   // the roam world owns the state of every encounter
    var e = en(); if (!e) return false;
    if (p.kind === 'bandits') { var t = e.cl[p.id]; return !!t && E.nowMs() - t < regrowMs(); }
    return !!e.st.cleared[p.id];
  }
  function force(p) { return ENC.banditForce(p.tier, p.enc.data.civ, p.enc.data.gentle ? (TUNE.firstContactForce || true) : 0); }

  /* ---- placement: the module's own pure function of the world, the seed and the civ's home; cached per world and civ ---- */
  E.registerPlaces(function () {
    ensure();
    var w = OW.world(), h = E.home(), key = E.civ() + ':' + E.tune.seed;
    if (!cache || cache.w !== w || cache.key !== key) {
      var t = Object.assign({}, TUNE, { home: { x: Math.floor(h.x), y: Math.floor(h.y) } });
      cache = { w: w, key: key, list: ENC.placeAll(w, E.tune.seed, t) };
    }
    mine = []; byId = {};
    cache.list.forEach(function (q) {
      var p = E.addPlace({ id: q.id, kind: q.kind, x: q.x + 0.5, y: q.y + 0.5, tier: q.tier, enc: q, d: E.distHome(q.x + 0.5, q.y + 0.5) });
      mine.push(p); byId[p.id] = p;
    });
  });

  /* ---- icons: a coloured badge and a glyph per kind, pre-rendered once (2x) ---- */
  var GLYPH = {
    bandits: function (c) { c.beginPath(); c.moveTo(7, 7); c.lineTo(21, 21); c.moveTo(21, 7); c.lineTo(7, 21); c.stroke(); c.beginPath(); c.moveTo(7, 11); c.lineTo(11, 7); c.moveTo(21, 11); c.lineTo(17, 7); c.stroke(); },
    monastery: function (c) { c.beginPath(); c.moveTo(14, 5); c.lineTo(14, 12); c.moveTo(11, 8); c.lineTo(17, 8); c.stroke(); c.beginPath(); c.moveTo(7, 22); c.lineTo(7, 14); c.lineTo(21, 14); c.lineTo(21, 22); c.moveTo(12, 22); c.lineTo(12, 18); c.quadraticCurveTo(14, 15.5, 16, 18); c.lineTo(16, 22); c.stroke(); },
    relic: function (c) { c.beginPath(); c.moveTo(9, 8); c.lineTo(19, 8); c.lineTo(17, 14); c.lineTo(11, 14); c.closePath(); c.moveTo(14, 14); c.lineTo(14, 20); c.moveTo(10, 21); c.lineTo(18, 21); c.stroke(); },
    ruin: function (c) { c.beginPath(); c.moveTo(6, 22); c.lineTo(6, 12); c.quadraticCurveTo(14, 2, 22, 12); c.lineTo(22, 22); c.moveTo(6, 22); c.lineTo(10, 22); c.moveTo(18, 22); c.lineTo(22, 22); c.moveTo(11, 22); c.lineTo(11, 17); c.stroke(); },
    hunt: function (c) { c.beginPath(); c.arc(14, 17, 4, 0, 6.2832); c.moveTo(11, 14); c.lineTo(8, 6); c.moveTo(8, 10); c.lineTo(5, 9); c.moveTo(17, 14); c.lineTo(20, 6); c.moveTo(20, 10); c.lineTo(23, 9); c.stroke(); },
    merchant: function (c) { c.beginPath(); c.arc(14, 14, 7, 0, 6.2832); c.stroke(); c.beginPath(); c.moveTo(14, 9); c.lineTo(14, 19); c.moveTo(11.5, 11.5); c.quadraticCurveTo(14, 9.5, 16.5, 11.5); c.moveTo(11.5, 16.5); c.quadraticCurveTo(14, 18.5, 16.5, 16.5); c.stroke(); }
  };
  var sprites = {};
  function sprite(kind, empty) {
    var key = kind + (empty ? '0' : ''); if (sprites[key]) return sprites[key];
    var cv = doc.createElement('canvas'); cv.width = 56; cv.height = 56; var c = cv.getContext('2d'); c.scale(2, 2);
    c.fillStyle = 'rgba(0,0,0,.3)'; c.beginPath(); c.ellipse(14, 25, 10, 2.6, 0, 0, 6.2832); c.fill();
    c.fillStyle = empty ? 'rgba(40,34,28,.8)' : 'rgba(18,14,10,.9)'; c.strokeStyle = empty ? '#6a6458' : KIND_COL[kind]; c.lineWidth = 2;
    c.beginPath(); c.arc(14, 14, 12, 0, 6.2832); c.fill(); c.stroke();
    c.strokeStyle = empty ? '#6a6458' : '#f1e6c8'; c.lineWidth = 1.7; c.lineCap = 'round'; c.lineJoin = 'round';
    if (empty) { c.beginPath(); c.moveTo(9, 20); c.lineTo(19, 20); c.moveTo(11, 20); c.lineTo(14, 12); c.lineTo(17, 20); c.stroke(); } else GLYPH[kind](c);
    return (sprites[key] = cv);
  }
  function drawLabel(c, txt, X, Y) {
    c.font = '700 11px Palatino,Georgia,serif'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    if (E.labelRoom && !E.labelRoom(X, Y, c.measureText(txt).width + 2)) { c.textAlign = 'start'; return; }   // a label that would sit on another label, a city name or the army is left out (the icon stays; zooming in gives it room)
    c.lineWidth = 3.2; c.strokeStyle = 'rgba(14,10,4,.92)'; c.strokeText(txt, X, Y); c.fillStyle = '#f3e6c0'; c.fillText(txt, X, Y); c.textAlign = 'start';
  }
  function registerKind(kind) {
    E.registerKind(kind, {
      draw: function (c, X, Y, sc, p) {
        var gone = cleared(p);
        if (gone && kind !== 'bandits') return;                                   // collected / looted places leave the map
        if (sc < TUNE.iconScale) { c.fillStyle = gone ? '#6a6458' : KIND_COL[kind]; c.strokeStyle = '#1b1408'; c.lineWidth = 1; c.beginPath(); c.arc(X, Y, 3, 0, 6.2832); c.fill(); c.stroke(); return; }
        c.drawImage(sprite(kind, gone), X - 14, Y - 14, 28, 28);
        var ly = Y + 21;
        if (kind === 'bandits' && !gone) {                                         // the tier: one pip each
          c.strokeStyle = '#1b0a08'; c.lineWidth = 1; c.fillStyle = '#e5534b';
          for (var i = 0; i < p.tier; i++) { c.beginPath(); c.arc(X + (i - (p.tier - 1) / 2) * 7, Y + 19, 2.6, 0, 6.2832); c.fill(); c.stroke(); }
          ly = Y + 29;
        }
        if (sc >= TUNE.labelScale) drawLabel(c, gone ? T('Empty camp') : T(KIND_NAME[kind]), X, ly);
      }
    });
  }
  Object.keys(KIND_NAME).forEach(registerKind);

  /* ---- the prompt and the HUD chips ---- */
  var CSS = '#owEnc{position:absolute;left:calc(12px + env(safe-area-inset-left));bottom:calc(34px + env(safe-area-inset-bottom));width:min(270px,calc(100% - 90px));background:rgba(10,14,9,.9);border:1px solid #c9a253;border-radius:12px;padding:8px 10px 10px;box-shadow:0 6px 18px rgba(0,0,0,.5);z-index:1}' +
    '#owEnc .owMH{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:4px}#owEnc .owMH b{font-size:14px;color:#ecd29a;letter-spacing:.02em;line-height:1.25}#owOv #owEX{padding:0 8px;font-size:18px;line-height:24px;border-radius:8px}' +
    '#owEnc .owEL{font-size:12px;color:#d9d1bd;margin:2px 0 4px}#owOv #owEnc .owMRow[disabled]{opacity:.45;cursor:default}#owOv #owEnc .owMRow.ghost{background:rgba(10,14,9,.82);color:#ecd29a}' +
    '#owOv #owRel{font-size:13px;padding:4px 11px;border-radius:16px;color:#f2c230}#owRelP{position:absolute;left:calc(12px + env(safe-area-inset-left));top:calc(54px + env(safe-area-inset-top));background:rgba(10,14,9,.92);border:1px solid #c9a253;border-radius:12px;padding:8px 12px;font-size:13px;color:#ecd29a;z-index:2}#owRelP div{padding:2px 0}#owRelP[hidden]{display:none}' +
    '#owStock{display:flex;gap:10px;background:rgba(10,14,9,.82);border:1px solid #c9a253;border-radius:16px;padding:5px 12px;font-size:13px;font-weight:700;color:#ecd29a;pointer-events:none;white-space:nowrap}#owStock[hidden],#owRel[hidden]{display:none}' +
    '@media (max-width:560px){#owTitle{display:none}}';
  function ensureDom() {
    if (el.box) return true;
    var ov = E.dom(); if (!ov) return false;
    var st = doc.createElement('style'); st.textContent = CSS; doc.head.appendChild(st);
    var box = doc.createElement('div'); box.id = 'owEnc'; box.style.display = 'none';
    box.innerHTML = '<div class="owMH"><b id="owET"></b><button id="owEX" aria-label="Close">×</button></div><div class="owEL" id="owEL"></div><div id="owER"></div>';
    ov.appendChild(box);
    var rp = doc.createElement('div'); rp.id = 'owRelP'; rp.hidden = true; ov.appendChild(rp);
    var bar = ov.querySelector('#owBar'), gold = ov.querySelector('#owGold');
    var rel = doc.createElement('button'); rel.id = 'owRel'; rel.hidden = true;
    var stock = doc.createElement('div'); stock.id = 'owStock'; stock.hidden = true;
    bar.insertBefore(stock, gold.nextSibling); bar.insertBefore(rel, gold.nextSibling);
    el = { box: box, t: box.querySelector('#owET'), l: box.querySelector('#owEL'), r: box.querySelector('#owER'), rel: rel, relP: rp, stock: stock };
    box.querySelector('#owEX').addEventListener('click', function () { dismissed = shown; shown = null; box.style.display = 'none'; });
    rel.addEventListener('click', function () { rp.hidden = !rp.hidden; });
    return true;
  }
  function relicName(id) { id = ENC.relicBase(id); for (var i = 0; i < ENC.RELICS.length; i++) if (ENC.RELICS[i].id === id) return ENC.RELICS[i].name; return id; }
  function refreshHud() {
    if (!ensureDom()) return; var e = en(); if (!e) return;
    var n = e.st.relics.length;
    el.rel.hidden = !n; el.rel.textContent = T('Relics') + ' ' + n;
    el.relP.innerHTML = ''; e.st.relics.forEach(function (id) { var d = doc.createElement('div'); d.textContent = T(relicName(id)); el.relP.appendChild(d); });
    if (!n) el.relP.hidden = true;
    var parts = []; [['f', 'Food'], ['w', 'Wood'], ['s', 'Stone']].forEach(function (k) { if (e.stock[k[0]] > 0) parts.push(T(k[1]) + ' ' + e.stock[k[0]]); });
    el.stock.hidden = !parts.length; el.stock.textContent = parts.join(' · ');
  }
  function resText(r) { return r.qty + ' ' + T(RES_NAME[r.res] || r.res); }

  /* what a place offers right now: a list of rows { text, price, fn, off, ghost } plus a line, or null when there is nothing to do */
  function offerOf(p) {
    var e = en(), d = p.enc.data, rows = [], line = '', title = T(d.name || KIND_NAME[p.kind]);
    if (p.kind === 'bandits') {
      if (cleared(p)) return null;
      var sold = soldiers(), f = count(force(p));
      title = T('Bandits (tier {0}): their force {1}', p.tier, f);
      var ok = count(sold) > 0;
      rows.push({ text: T('Attack'), off: !ok, fn: function () { attack(p); } });
      rows.push({ text: T('Walk away'), ghost: true, fn: function () { dismissed = p; hidePrompt(); } });
      if (!ok) line = T('You need soldiers: hire some or train them');
      return { title: title, line: line, rows: rows, tier: p.tier };
    }
    if (p.kind === 'monastery') {
      var firstRelic = d.relicId && !e.st.monasteryVisited[p.id], left = (d.monksAvailable != null ? d.monksAvailable : 1) - (e.st.monksHired[p.id] || 0);
      var tkPrice = (root.PE_TEUTONIC && PE_TEUTONIC.K.price) || 185;
      var tkLeft = (d.teutonicAvailable != null ? d.teutonicAvailable : 1) - ((e.st.teutonicHired && e.st.teutonicHired[p.id]) || 0);
      var tkMin = (root.PE_TEUTONIC && PE_TEUTONIC.K.minAge) || 3, tkOld = typeof AGE === 'undefined' || AGE[0] >= tkMin;   /* Castle Age, as in roamenc.js */
      if (e.wd > 0) line = T('Wounded: {0}', e.wd);
      if (e.wd > 0 || firstRelic) rows.push({ text: T('Rest'), fn: function () { act(p, {}); } });
      if (left > 0) rows.push({ text: T('Hire a monk'), price: d.monkCost, off: E.gold() < d.monkCost, soft: true, fn: function () { act(p, { action: 'hireMonk' }); } });
      if (tkLeft > 0 && tkOld) rows.push({ text: T('Hire a Teutonic Knight'), price: tkPrice, off: E.gold() < tkPrice, soft: true, fn: function () { act(p, { action: 'hireTeutonic' }); } });
      return rows.length ? { title: title, line: line, rows: rows } : null;
    }
    if (cleared(p)) return null;
    if (p.kind === 'relic') return { title: T(relicName(d.relicId)), line: '', rows: [{ text: T('Collect'), fn: function () { act(p, {}); } }] };
    if (p.kind === 'ruin') return { title: title, line: '', rows: [{ text: T('Search'), fn: function () { act(p, {}); } }] };
    if (p.kind === 'hunt') return { title: title, line: '', rows: [{ text: T('Hunt'), fn: function () { act(p, {}); } }] };
    if (p.kind === 'merchant') {
      (d.offers || []).forEach(function (o, i) {
        var have = o.give.res === 'g' ? E.gold() : e.stock[o.give.res] || 0;
        rows.push({ text: resText(o.give) + ' → ' + resText(o.get), off: have < o.give.qty, soft: true, fn: function () { act(p, { offerIndex: i }); } });
      });
      return { title: title, line: '', rows: rows };
    }
    return null;
  }
  function render(p, o) {
    el.t.textContent = o.title; el.l.textContent = o.line || ''; el.l.style.display = o.line ? '' : 'none'; el.r.innerHTML = '';
    o.rows.forEach(function (r, i) {
      var b = doc.createElement('button'); b.className = 'owMRow' + (r.ghost ? ' ghost' : '') + (r.soft && r.off ? ' poor' : ''); b.setAttribute('data-i', i);
      if (r.off && !r.soft) b.disabled = true;
      var s1 = doc.createElement('span'); s1.textContent = r.text; b.appendChild(s1);
      if (r.price != null) { var s2 = doc.createElement('em'); s2.textContent = String(r.price); b.appendChild(s2); }
      b.addEventListener('click', function () { if (!b.disabled) r.fn(); }); el.r.appendChild(b);
    });
    el.box.style.display = '';
  }
  function hidePrompt() { shown = null; if (el.box) el.box.style.display = 'none'; }
  function scan() {
    if (!OW.isOpen() || !ensureDom()) return;
    if (E.isRoam()) { hidePrompt(); return; }                                   // roam world: encounters are real entities in the game view, the map only lists them
    var a = E.army(), e = en(); if (!a || !e) return;
    if (e.st.armyLost && count(soldiers()) > 0) e.st.armyLost = false;
    if (dismissed && Math.hypot(dismissed.x - a.x, dismissed.y - a.y) > TUNE.leaveR) dismissed = null;
    var best = null, bd = TUNE.interactRadius, o = null;
    for (var i = 0; i < mine.length; i++) {
      var p = mine[i], d = Math.hypot(p.x - a.x, p.y - a.y); if (d > bd || p === dismissed) continue;
      var of = offerOf(p); if (!of) continue; bd = d; best = p; o = of;
    }
    if (best && E.camp()) best = null;                                           // the mercenary prompt owns the corner while it is open
    if (!best) { hidePrompt(); return; }
    shown = best; render(best, o);
  }

  /* ---- actions ---- */
  function treasury() { var s = en().stock; return { g: E.gold(), f: s.f, w: s.w, s: s.s }; }
  function ros() { return Object.assign({}, E.roster(), { wounded: en().wd }); }
  function commit(r) {                                                            // write an interact() result back into the world
    var e = en(); e.st = r.state;
    var rr = Object.assign({}, r.roster); e.wd = Math.max(0, Math.floor(rr.wounded) || 0); delete rr.wounded;
    E.setRoster(rr); e.stock = cleanStock(r.treasury); E.setGold(r.treasury.g || 0);
  }
  function act(p, opts) {
    var r = ENC.interact(p.enc, en().st, ros(), treasury(), opts);
    if (!r.ok) { E.toast(opts.offerIndex != null ? T('Not enough resources.') : T('Not enough gold.')); return; }
    var msg = '';
    if (p.kind === 'ruin') { E.float(p.x, p.y, '+' + r.gold); msg = T('+{0} gold', r.gold); }
    else if (p.kind === 'hunt') { E.float(p.x, p.y, '+' + r.food); msg = T('+{0} food', r.food); }
    else if (p.kind === 'relic') msg = T('Relic: {0}', T(relicName(r.relicId)));
    else if (p.kind === 'merchant') { var o = r.offer; msg = resText(o.give) + ' → ' + resText(o.get); }
    else if (opts.action === 'hireMonk') msg = T('Hired {0} {1}', 1, T('Monk'));
    else if (opts.action === 'hireTeutonic') msg = T('Hired {0} {1}', 1, T('Teutonic Knight'));
    else if (r.relicId) msg = T('The monks entrust you with the {0}', T(relicName(r.relicId)));
    else msg = r.healed > 0 ? T('Rested: the wounded are healed') : T('Rested');
    commit(r); E.toast(msg); E.save(); refreshHud(); scan();
  }
  function attack(p) {
    var sold = soldiers(); if (!count(sold)) { E.toast(T('You need soldiers: hire some or train them')); return { ok: false, reason: 'nosoldiers' }; }
    if (!root.PE_VILLAGE || !root.PE_VILLAGE.battle) return { ok: false, reason: 'nobattle' };
    var sk = ENC.startSkirmish(p.enc, {}), a = E.army();
    var spec = { id: p.id, name: T(p.enc.data.name), tier: p.tier, seed: sk.mapSeed, civ: E.civ(), foe: p.enc.data.civ, enemy: sk.enemyRoster, army: sold, wounded: en().wd, p: E.profileAt(a.x, a.y), loot: sk.loot };
    E.save();
    var r = root.PE_VILLAGE.battle(spec);
    if (!r.ok) { E.toast(T('Could not start the battle.')); return r; }
    OW.close(); return r;
  }

  /* ---- the end of a battle (called once by village.js): the roster reflects the survivors exactly ---- */
  function battleDone(rep) {
    var e = en(), p = byId[rep.placeId]; if (!e || !p) return { msg: '' };
    var base = {}, r = E.roster(); for (var k in r) if (!isSoldier(k)) base[k] = r[k];
    var surv = Object.assign({}, rep.survivors || {}), outcome = rep.outcome === 'win' ? 'win' : rep.outcome === 'loss' ? 'loss' : 'disengage';
    var merged = Object.assign({}, base, surv);
    var res = ENC.resolveSkirmish(p.enc, e.st, outcome === 'win' ? { result: 'win', survivors: merged } : outcome, merged, treasury());
    e.st = res.state;
    var msg = '';
    if (outcome === 'win') { e.cl[p.id] = E.nowMs(); E.setGold(res.treasury.g); msg = T('+{0} gold', res.loot) + ' · ' + T('The camp is cleared'); E.setRoster(merged); e.wd = rep.wounded | 0; }
    else if (outcome === 'loss') { E.setRoster(base); e.wd = 0; e.st.armyLost = true; msg = T('Hire or train new soldiers.'); }
    else { E.setRoster(merged); e.wd = Math.min(rep.wounded | 0, count(surv)); }
    E.save(); refreshHud();
    return { msg: msg, outcome: outcome, loot: outcome === 'win' ? res.loot : 0, roster: E.roster() };
  }

  E.onStep(function () { scan(); });
  E.onOpen(function () { ensureDom(); refreshHud(); dismissed = null; scan(); });
  root.PE_LIVINGROAD = {
    battleDone: battleDone, isSoldier: isSoldier, soldiers: soldiers, places: function (kind) { return mine.filter(function (p) { return !kind || p.kind === kind; }); },
    state: function () { var e = en(); return e ? JSON.parse(JSON.stringify(e)) : null; }, cleared: cleared, force: force,
    prompt: function () { return shown ? { id: shown.id, kind: shown.kind, title: el.t.textContent, rows: [].map.call(el.r.children, function (b) { return { text: b.textContent, disabled: b.disabled }; }) } : null; },
    attack: function (id) { return attack(byId[id]); }
  };
})(typeof self !== 'undefined' ? self : this);
