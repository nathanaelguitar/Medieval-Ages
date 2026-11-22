/* Medieval Ages: DIPLOMACY in the roam world (docs/OVERWORLD_DESIGN.md "Diplomacy", docs/DIPLOMACY.md). One small button on the minimap rim opens ONE compact panel that lists
 * the realms you have found, each with a three-way stance toggle Enemy / Neutral / Ally. Nothing else: no treaties, tribute screens or timers.
 *
 * A REALM is a baked world region (manifest.regions: id, name, colour) in which at least one settlement has been DISCOVERED (the fog's discovered grid). Your own civ's home
 * region is shown as "Yours" with no toggle. The stance you choose is saved in the roam sidecar (pe_roam_v1, key "dip"); an old save has none: everything Neutral.
 *
 * THE AI ANSWER TABLE (deterministic; no dice, no timers, never nags). A realm ANSWERS an Ally request (shows the small "mutual" tick) only when BOTH hold:
 *     1. its region id is in FRIENDLY[your civ] below (old ties and shared enemies), and
 *     2. you have not razed any of its settlements (noteRaze(regionId), called when a realm building of that region is razed).
 *   Otherwise the realm stays Neutral: the effective stance is Neutral and the row shows a muted "refuses". Enemy needs no answer (you can declare war on anybody),
 *   Neutral is always accepted. So today:   your civ   friendly realms (region ids)
 *                                           sco        4 Ireland, 5 France, 7 Brittany                      (the Auld Alliance)
 *                                           eng        2 Wales, 4 Ireland, 8 Aquitaine, 9 Burgundy, 10 Burgundian Low Countries, 15 Portugal
 *                                           fra        3 Scotland, 6 Normandy, 7 Brittany, 8 Aquitaine, 11 Languedoc, 12 Castile, 13 Aragon, 14 Navarre
 *                                           spa        5 France, 13 Aragon, 14 Navarre, 15 Portugal
 *                                           por        1 England (the Treaty of Windsor, 1386), 12 Spain (Castile and Aragon: Tordesillas 1494, the royal marriages)
 *   Every other region (Holy Roman Empire, Italian States, ...) refuses, and so does any realm you have razed.
 *
 * EFFECTS today (each is tiny): effective Ally = shared sight (all the realm's settlements are revealed, a small disc of fog around each) and canTrade(id) true (a flag for the
 * future trade carts and cogs); Enemy = atWar(id) true (a flag for the future raid targets) and a red ring on that realm's settlements on the minimap and the big map; an Ally's
 * settlements get a green outline. Neutral = nothing. Your own realm: canTrade true, atWar false.
 *
 * API  PE_DIPLO: realms() stance(id) effective(id) mutual(id) set(id, 'enemy'|'neutral'|'ally') canTrade(id) atWar(id) noteRaze(id) exportState() restore(o) reset()
 *      open() close() toggle() isOpen() makeButton(wrap) mmRing(ctx, x, y, r, site) mapRing(ctx, X, Y, r, node)  (id = region id) */
(function (root) {
  'use strict';
  var doc = root.document;
  var FRIENDLY = { sco: [4, 5, 7], eng: [2, 4, 8, 9, 10, 15], fra: [3, 6, 7, 8, 11, 12, 14], spa: [5, 14, 15], por: [1, 12], ita: [16, 19] };
  /* Spain is ONE realm (owner, 2026-11-21: Castile + Aragon as in 1500): the Aragon region id folds into Castile's id, so there is one row 'Spain', one stance, one home territory */
  var MERGE = { 13: 12, 20: 16 }, NAMES = { 12: 'Spain', 16: 'Holy Roman Empire', 17: 'Italy' };
  function realmOf(k) { return MERGE[k] || k; }
  var STANCES = ['enemy', 'neutral', 'ally'], REVEAL_R = 10;
  var D = { st: {}, rz: {} }, X = { table: FRIENDLY };
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function PW() { return root.PE_WINDOW; }
  function stateOk() { var P = PW(); try { return !!(P && P.state && P.state() && P.state().sites); } catch (_) { return false; } }
  function civ() { return (root.PE_ROAM && root.PE_ROAM.civ) || 'sco'; }
  function homeRegion() { var R = root.PE_ROAM; return R && R.site ? realmOf(R.site.k) : 0; }
  function regionInfo(id) { var P = PW(); if (!stateOk()) return null; var m = P.state().world && P.state().world.manifest, rs = (m && m.regions) || []; for (var i = 0; i < rs.length; i++) if (rs[i].id === id) return rs[i]; return null; }

  /* ------------------------------------------------------------ the realms and their stances ------------------------------------------------------------ */
  X.realms = function () {                                                                           /* [{id, name, color, towns, yours}] of the discovered realms, yours first, then by name */
    if (!stateOk()) return [];
    var st = PW().state(), E = root.PE_ENDLESS, home = homeRegion(), seen = {}, out = [];
    st.sites.forEach(function (s) {
      if (!(s.k > 0) || (E && E.discovered && !E.discovered(s.gx, s.gy))) return;
      var rk = realmOf(s.k), r = seen[rk]; if (!r) { var ri = regionInfo(rk); if (!ri) return; r = seen[rk] = { id: rk, name: NAMES[rk] || ri.name, color: ri.color, towns: 0, yours: rk === home }; out.push(r); }
      r.towns++;
    });
    if (root.PE_SARACEN && PE_SARACEN.realmRow) PE_SARACEN.realmRow(out);   /* the Saracens (a region-less realm with the Almoravid herald) after their first raid (saracen.js) */
    if (root.PE_VIKING && PE_VIKING.realmRow) PE_VIKING.realmRow(out);   /* the Vikings, once a threat or a longboat has revealed them (viking.js) */
    out.sort(function (a, b) { return (b.yours - a.yours) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0); });
    return out;
  };
  X.stance = function (id) { return D.st[id] || 'neutral'; };                                         /* what you chose */
  X.mutual = function (id) {                                                                          /* the realm's answer to Ally */
    if (id === homeRegion()) return true;
    return (FRIENDLY[civ()] || []).indexOf(id) >= 0 && !D.rz[id];
  };
  X.effective = function (id) { var s = X.stance(id); return s === 'ally' && !X.mutual(id) ? 'neutral' : s; };   /* what counts */
  X.canTrade = function (id) { return id === homeRegion() || X.effective(id) === 'ally'; };
  X.atWar = function (id) { return id !== homeRegion() && X.stance(id) === 'enemy'; };
  X.realmOf = realmOf; X.realmName = function (id) { return NAMES[id] || ''; };
  X.noteRaze = function (id) { id = realmOf(id); if (id > 0) { D.rz[id] = (D.rz[id] || 0) + 1; save(); render(); } };
  X.reveal = function (id) {                                                                          /* shared sight: every settlement of the realm is discovered */
    var E = root.PE_ENDLESS, n = 0; if (!E || !stateOk()) return 0;
    PW().state().sites.forEach(function (s) { if (realmOf(s.k) === id) { E.discoverDisc(s.gx, s.gy, REVEAL_R); n++; } });
    return n;
  };
  function save() {                                                                                   /* into the roam sidecar: a full save when the roam can, else patch the saved one */
    var R = root.PE_ROAM, ok = false;
    try { var r = R && R.save && R.save(); ok = !!(r && r.ok); } catch (_) {}
    if (!ok) { try { var o = JSON.parse(root.localStorage.getItem('pe_roam_v1')); if (o && o.v === 1) { o.dip = X.exportState(); root.localStorage.setItem('pe_roam_v1', JSON.stringify(o)); } } catch (_) {} }
  }
  X.set = function (id, v) {
    if (STANCES.indexOf(v) < 0 || !(id > 0) || id === homeRegion()) return false;
    if (v === 'neutral') delete D.st[id]; else D.st[id] = v;
    if (X.effective(id) === 'ally') X.reveal(id);
    save(); render(); return true;
  };
  X.exportState = function () { return { st: JSON.parse(JSON.stringify(D.st)), rz: JSON.parse(JSON.stringify(D.rz)) }; };
  X.restore = function (o) {                                                                          /* an old save (no dip): all Neutral */
    D = { st: {}, rz: {} };
    if (o && o.st) for (var k in o.st) if (STANCES.indexOf(o.st[k]) >= 0 && o.st[k] !== 'neutral' && +k > 0) D.st[+k] = o.st[k];
    if (o && o.rz) for (var j in o.rz) if (o.rz[j] > 0) D.rz[+j] = o.rz[j] | 0;
    for (var id in D.st) if (X.effective(+id) === 'ally') X.reveal(+id);
  };
  X.reset = function () { D = { st: {}, rz: {} }; render(); };

  /* ------------------------------------------------------------ rings on the maps ------------------------------------------------------------ */
  function ring(c, x, y, r, k) {
    var s = X.effective(k), want = X.stance(k); if (s === 'neutral' && want !== 'enemy') return;
    c.save(); c.lineWidth = want === 'enemy' ? 1.6 : 1.3; c.strokeStyle = want === 'enemy' ? '#e0453a' : '#5fcf7a'; c.beginPath(); c.arc(x, y, r + 2.4, 0, 6.2832); c.stroke(); c.restore();
  }
  X.mmRing = function (c, x, y, r, s) { if (s && s.k > 0 && realmOf(s.k) !== homeRegion()) ring(c, x, y, r, realmOf(s.k)); };
  X.mapRing = function (c, x, y, r, n) { if (n && n.k > 0 && realmOf(n.k) !== homeRegion()) ring(c, x, y, r + 1, realmOf(n.k)); };

  /* ------------------------------------------------------------ the button on the minimap rim and the panel ------------------------------------------------------------ */
  var btn = null, panel = null, openNow = false, sig = '', css = false;
  function addCss() {
    if (css || !doc) return; css = true; var s = doc.createElement('style');
    s.textContent = '#mmDip{position:absolute;right:-3px;top:-3px;width:36px;height:36px;padding:0;margin:0;border:0;background:none;cursor:pointer;touch-action:manipulation;display:none;-webkit-tap-highlight-color:transparent}' +
      '#mmDip i{position:absolute;left:5px;top:5px;width:24px;height:24px;border-radius:12px;background:rgba(10,14,9,.86);border:1px solid #c9a253;box-sizing:border-box;display:flex;align-items:center;justify-content:center}#mmDip.on i{background:#7a5a1c}#mmDip svg{width:16px;height:16px;display:block}' +
      '#dipPanel{position:fixed;z-index:41;box-sizing:border-box;width:280px;max-width:calc(100vw - 16px);overflow-y:auto;-webkit-overflow-scrolling:touch;touch-action:pan-y;padding:8px 10px 10px;border-radius:12px;background:rgba(14,18,11,.94);border:1px solid #c9a253;box-shadow:0 4px 18px rgba(0,0,0,.6);font:12px/1.3 Palatino,Georgia,serif;color:#efe8d6;display:none}' +
      '#dipPanel h4{margin:0 0 6px;font:700 13px/1.2 Palatino,Georgia,serif;color:#ecd29a;letter-spacing:.03em}#dipPanel .dipNone{color:#bdb59f;padding:4px 0 2px}' +
      '#dipPanel .dipRow{padding:6px 0 7px;border-top:1px solid rgba(201,162,83,.22)}#dipPanel .dipHd{display:flex;align-items:center;gap:7px;margin-bottom:5px}' +
      '#dipPanel .dipBn{flex:none;width:14px;height:20px;margin:-3px 0}' +
      '#dipPanel .dipSw{flex:none;width:14px;height:14px;border-radius:4px;border:1px solid rgba(255,255,255,.55)}#dipPanel .dipNm{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:700}#dipPanel .dipCt{flex:none;color:#bdb59f;font-size:11px}' +
      '#dipPanel .dipSeg{display:flex;border:1px solid #c9a253;border-radius:9px;overflow:hidden}#dipPanel .dipSeg button{flex:1;margin:0;padding:0;height:32px;font:700 11.5px/1 Palatino,Georgia,serif;color:#e6dcc0;background:rgba(255,255,255,.04);border:0;border-left:1px solid rgba(201,162,83,.4);cursor:pointer;touch-action:manipulation}' +
      '#dipPanel .dipSeg button:first-child{border-left:0}#dipPanel .dipSeg button.on[data-s=enemy]{background:#a8322a;color:#fff}#dipPanel .dipSeg button.on[data-s=neutral]{background:#6b5a34;color:#fff}#dipPanel .dipSeg button.on[data-s=ally]{background:#2f7a45;color:#fff}' +
      '#dipPanel .dipNote{min-height:14px;margin-top:3px;font-size:10.5px;color:#9fe08a}#dipPanel .dipNote.no{color:#9a9482}#dipPanel .dipYours{color:#ecd29a;font-size:11px}';
    doc.head.appendChild(s);
  }
  var FLAGS = '<svg viewBox="0 0 24 24" fill="none" stroke="#fff3d0" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 21L17 3M19 21L7 3"/><path d="M17 3l4 1.6-3 2.4zM7 3L3 4.6 6 7z" fill="#e0b25a" stroke="#fff3d0" stroke-width="1.2"/></svg>';
  X.makeButton = function (wrap) {
    if (btn || !doc || !wrap) return btn; addCss();
    btn = doc.createElement('button'); btn.id = 'mmDip'; btn.type = 'button'; btn.title = T('Diplomacy'); btn.setAttribute('aria-label', T('Diplomacy')); btn.setAttribute('aria-expanded', 'false'); btn.innerHTML = '<i>' + FLAGS + '</i>';
    btn.addEventListener('pointerdown', function (ev) { ev.stopPropagation(); });
    btn.addEventListener('click', function (ev) { ev.stopPropagation(); X.toggle(); });
    wrap.appendChild(btn); return btn;
  };
  X.showButton = function (on) { if (btn) { btn.style.display = on ? 'block' : 'none'; if (!on && openNow) X.close(); } };
  function mkPanel() {
    if (panel) return panel; addCss();
    panel = doc.createElement('div'); panel.id = 'dipPanel'; panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', T('Diplomacy'));
    ['pointerdown', 'touchstart', 'mousedown'].forEach(function (n) { panel.addEventListener(n, function (ev) { ev.stopPropagation(); }); });
    panel.addEventListener('click', function (ev) {
      ev.stopPropagation(); var b = ev.target.closest ? ev.target.closest('button[data-k]') : null; if (!b) return;
      X.set(+b.getAttribute('data-k'), b.getAttribute('data-s'));
    });
    doc.body.appendChild(panel); return panel;
  }
  function html() {
    var rs = X.realms(), others = 0, h = '<h4>' + esc(T('Diplomacy')) + '</h4>';
    rs.forEach(function (r) {
      var cnt = r.saracen && !r.towns ? T('Riders') : r.viking && !r.towns ? T('Longboats') : r.towns === 1 ? T('1 town') : T('{0} towns', r.towns);
      h += '<div class="dipRow" data-realm="' + r.id + '"><div class="dipHd">' + (r.arms ? '<img class="dipBn" alt="" width="14" height="22" src="' + esc(r.arms) + '">' : r.yours && root.PE_BANNER && PE_BANNER.isCustom() ? '<img class="dipBn" alt="" width="14" height="20" src="' + PE_BANNER.dataUrl(14, 20) + '">' : '<span class="dipSw" style="background:' + esc(r.color) + '"></span>') + '<span class="dipNm">' + esc(r.name) + '</span>' +
        (r.yours ? '<span class="dipYours">' + esc(T('Yours')) + '</span>' : '<span class="dipCt">' + esc(cnt) + '</span>') + '</div>';
      if (r.yours) h += '<div class="dipNote no" style="color:#bdb59f">' + esc(cnt) + '</div>';
      else {
        others++; var want = X.stance(r.id), eff = X.effective(r.id);
        h += '<div class="dipSeg" role="group" aria-label="' + esc(r.name) + '">' + STANCES.map(function (s) { return '<button type="button" data-k="' + r.id + '" data-s="' + s + '"' + (want === s ? ' class="on" aria-pressed="true"' : ' aria-pressed="false"') + '>' + esc(T(s === 'enemy' ? 'Enemy' : s === 'ally' ? 'Ally' : 'Neutral')) + '</button>'; }).join('') + '</div>';
        h += '<div class="dipNote' + (want === 'ally' && eff !== 'ally' ? ' no' : '') + '">' + (want === 'ally' ? (eff === 'ally' ? '&#10003; ' + esc(T('mutual')) + ' · ' + esc(T('Trade allowed')) : esc(T('refuses'))) : '') + (root.PE_REALM && PE_REALM.realmNote && PE_REALM.realmNote(r.id) ? (want === 'ally' ? ' \u00b7 ' : '') + esc(PE_REALM.realmNote(r.id)) : '') + '</div>';
      }
      h += '</div>';
    });
    if (!others) h += '<div class="dipNone">' + esc(T('No other realms found yet. Explore to meet them.')) + '</div>';
    return h;
  }
  function signature() { return X.realms().map(function (r) { return r.id + ':' + r.towns + ':' + X.stance(r.id) + ':' + X.effective(r.id) + (root.PE_REALM && PE_REALM.realmNote ? PE_REALM.realmNote(r.id) : ''); }).join('|') + '|' + root.innerWidth + 'x' + root.innerHeight; }
  function place() {                                                                                    /* left of the minimap when there is room for it, else under the caption and chip */
    if (!panel || !openNow) return;
    var mw = doc.getElementById('mmWrap'), m = mw ? mw.getBoundingClientRect() : { left: root.innerWidth - 150, right: root.innerWidth - 10, top: 10, bottom: 150 }, vw = root.innerWidth, vh = root.innerHeight, w = Math.min(280, vw - 16), top, right;
    var pr = 0, pb = 0; [].forEach.call(doc.querySelectorAll('#resbar .pill, #resbar > *'), function (e) { var r = e.getBoundingClientRect(); if (r.width > 1 && r.height > 1) { pr = Math.max(pr, r.right); pb = Math.max(pb, r.bottom); } });
    if (m.left >= w + 24) { right = vw - m.left + 8; top = Math.max(8, m.top); if (vw - right - w < pr + 6) top = Math.max(top, pb + 6); }   /* left of the minimap, under the resource pills when they reach that far */
    else { var hd = doc.getElementById('roamMm'), hb = hd && hd.style.display !== 'none' ? hd.getBoundingClientRect().bottom : m.bottom; top = Math.max(m.bottom, hb) + 6; right = Math.max(8, vw - m.right); }   /* narrow: under the caption and chip */
    panel.style.width = w + 'px'; panel.style.top = Math.round(top) + 'px'; panel.style.right = Math.round(right) + 'px'; panel.style.left = 'auto';
    panel.style.maxHeight = Math.max(110, vh - top - 8) + 'px';
  }
  function render() { if (!panel || !openNow) return; sig = signature(); panel.innerHTML = html(); place(); }
  var timer = null;
  X.open = function () { if (openNow || !btn || btn.style.display === 'none') return false; mkPanel(); openNow = true; panel.style.display = 'block'; btn.classList.add('on'); btn.setAttribute('aria-expanded', 'true'); render(); timer = setInterval(function () { if (signature() !== sig) render(); else place(); }, 400); return true; };
  X.close = function () { if (!openNow) return false; openNow = false; if (panel) panel.style.display = 'none'; if (btn) { btn.classList.remove('on'); btn.setAttribute('aria-expanded', 'false'); } if (timer) { clearInterval(timer); timer = null; } return true; };
  X.toggle = function () { return openNow ? X.close() : X.open(); };
  X.isOpen = function () { return openNow; };
  if (doc) {
    doc.addEventListener('pointerdown', function (ev) { if (!openNow) return; var t = ev.target; if (t && t.closest && (t.closest('#dipPanel') || t.closest('#mmDip'))) return; X.close(); }, true);
    doc.addEventListener('keydown', function (ev) { if (openNow && (ev.key === 'Escape' || ev.key === 'Esc')) { X.close(); } }, true);
  }
  root.PE_DIPLO = X;
})(typeof self !== 'undefined' ? self : this);
