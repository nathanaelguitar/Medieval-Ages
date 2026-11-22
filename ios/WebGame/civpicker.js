/* The kingdom picker of the open world (owner 2026-11-21: "when you go into open world, you should be able to pick your civ before getting thrown into the map").
 *
 *   PE_CIVPICK.open()     what the main menu's World card calls (overworld.js) unless window.PE_SKIP_CIVPICK is set (tests and dev switches call PE_ROAM.begin() directly).
 *                         With a saved world: a small "Continue your world / New world" choice first; New world opens the picker and, once a kingdom is chosen,
 *                         asks a second time (Keep my world / Start a new world) before the saved world is replaced. Without one: the picker straight away.
 *   PE_CIVPICK.close()    back to the menu (also Escape and the Back button)
 *   PE_CIVPICK.civs()     the civs offered: every key of CIV (index.html) that has a home settlement, so a civ added to CIV appears by itself
 *   PE_CIVPICK.isOpen()
 *
 * One card per civ: the herald, the name, the home city, where it starts, its unique unit / bonus, the nearest other realm (from the baked world, filled in
 * when it has decoded; skipped if it cannot be) and a big "Start here". "Start here" stores the civ exactly as the skirmish civ picker does (pe_civ / pe_foe /
 * pe_side, setCivs for the in-memory colours, herald and voice keys) and calls PE_ROAM.begin({civ, fresh}), which starts at that civ's home site and loads
 * its voice bank. Phones scroll the cards sideways with snap; a desktop shows two columns. No HUD is touched. */
(function (root) {
  'use strict';
  if (typeof document === 'undefined') return;
  var doc = document, ov = null, open = false, saved = null, mode = 'pick', world = null, worldP = null, onKey = null;
  var FOE_DEF = { sco: 'eng', eng: 'sco', fra: 'eng', spa: 'fra' };
  /* one line of flavour per civ (its CIV bonus in words); a civ added later without one just shows its unique unit */
  var FLAVOUR = { sco: 'Swift infantry; pikemen from the Castle Age.', eng: 'Tougher archers with a longer reach: the Longbowman.', fra: 'Knights strike archers 50% harder.', spa: 'Knights strike archers 50% harder; Castilian voices.' };
  var ARMS_FALLBACK = { sco: 'img/herald_scotland.png', eng: 'img/herald_lions3.png', fra: 'img/herald_france.png', spa: 'img/herald_spain.png' };

  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function g(name) {   // the game's top-level consts (CIV, CIV_NAME, DEFS, CIV_ARMS) live in the global lexical scope, not on window
    try { switch (name) { case 'CIV': return CIV; case 'CIV_NAME': return CIV_NAME; case 'DEFS': return DEFS; case 'CIV_ARMS': return CIV_ARMS; case 'setCivs': return setCivs; } } catch (_) {}
    return undefined;
  }

  function homeId(c) { try { if (root.PE_ROAM && PE_ROAM.homeId) return PE_ROAM.homeId(c); if (root.PE_OW && PE_OW.econ && PE_OW.econ.homeId) return PE_OW.econ.homeId(c); } catch (_) {} return null; }
  function civs() {
    var t = g('CIV'), out = []; if (!t) return out;
    Object.keys(t).forEach(function (k) { if (k !== '_all' && homeId(k)) out.push(k); });
    return out;
  }
  function nameOf(c) { var n = g('CIV_NAME'); return (n && n[c]) || c; }
  function cityOf(id) { return String(id || '').replace(/^[a-z]+-/, '').split('-').map(function (w) { return w.charAt(0).toUpperCase() + w.slice(1); }).join(' '); }
  function armsOf(c) {
    var p = g('CIV_ARMS'); try { if (p && p[c] && p[c].src) return ARMS_FALLBACK[c] || p[c].getAttribute('src') || p[c].src; } catch (_) {}
    return ARMS_FALLBACK[c] || '';
  }
  function uniqueOf(c) {
    try { var t = g('CIV'), d = g('DEFS'), u = t[c] && t[c].unique && t[c].unique[0]; if (u && d && d[u]) return T(d[u].name); } catch (_) {}
    return '';
  }
  function savedWorld() {   // the roam world on disk, if any: { civ }
    try {
      var o = JSON.parse(root.localStorage.getItem('pe_roam_v1'));
      if (o && o.v === 1 && o.mode === 'world' && root.PE_SAVE && PE_SAVE.has('roam')) return { civ: o.civ };
    } catch (_) {}
    return null;
  }
  function storedCiv() { try { return root.localStorage.getItem('pe_civ'); } catch (_) { return null; } }

  /* ---- the baked world: home city / region / nearest realm (best effort, never blocks the picker) ---- */
  function ls(src) { return new Promise(function (ok, bad) { var s = doc.createElement('script'); s.src = src; s.onload = ok; s.onerror = function () { bad(new Error('load ' + src)); }; doc.head.appendChild(s); }); }
  function loadWorld() {
    if (world) return Promise.resolve(world);
    if (!worldP) worldP = (async function () {
      if (!root.MAWorld) await ls('world_decode.js');
      if (!root.MA_WORLD) await ls('world_inline.js');
      world = await root.MAWorld.fromInline(root.MA_WORLD); return world;
    })().catch(function () { worldP = null; return null; });
    return worldP;
  }
  function regionName(w, id) { var r = w.manifest.regions; for (var i = 0; i < r.length; i++) if (r[i].id === id) return r[i].name; return ''; }
  function fillWorld(w) {
    if (!w || !ov) return;
    civs().forEach(function (c) {
      var card = ov.querySelector('.cpCard[data-civ="' + c + '"]'), id = homeId(c); if (!card) return;
      var n = w.nodes.filter(function (x) { return x.id === id; })[0]; if (!n) return;
      try {
        card.querySelector('.cpCity').textContent = T('Home city: {0}', n.n);
        var rn = regionName(w, n.k); if (rn) { var r = card.querySelector('.cpReg'); r.textContent = T('Starts in {0}', rn); r.hidden = false; }
        if (root.PE_REALM && PE_REALM.plan) {
          var list = PE_REALM.plan(w.nodes, { x: n.x, y: n.y }, n.k, null, 4), near = list && list[0], nr = near && regionName(w, near.k);
          if (near && nr) { var q = card.querySelector('.cpRival'); q.textContent = T('Nearest rival realm: {0}, {1} km', nr, Math.round(near.km)); q.hidden = false; }
        }
      } catch (_) {}
    });
  }

  /* ---- DOM ---- */
  function css() {
    if (doc.getElementById('cpCss')) return; var s = doc.createElement('style'); s.id = 'cpCss';
    s.textContent =
      '#cpOv{position:absolute;inset:0;display:none;flex-direction:column;background:radial-gradient(ellipse at 50% 30%,#222f1a,#080c06);z-index:31;color:#efe8d6;font-family:Palatino,"Palatino Linotype",Georgia,serif;overflow:hidden;box-sizing:border-box;padding:max(10px,env(safe-area-inset-top)) max(12px,env(safe-area-inset-right)) max(10px,env(safe-area-inset-bottom)) max(12px,env(safe-area-inset-left))}' +
      '#cpOv *{box-sizing:border-box}' +
      '#cpHead{display:flex;align-items:center;gap:10px;flex:none;margin-bottom:8px}#cpHead h2{flex:1;margin:0;text-align:center;font-size:clamp(17px,4.6vw,24px);letter-spacing:.06em;color:#ecd29a;font-weight:700}' +
      '#cpBack{flex:none;min-width:64px;height:40px;padding:0 14px;border-radius:10px;border:1px solid rgba(227,194,122,.45);background:rgba(10,14,9,.7);color:#efe8d6;font:600 14px Palatino,Georgia,serif;cursor:pointer;touch-action:manipulation}#cpHead i{flex:none;min-width:64px}' +
      '#cpBody{flex:1;min-height:0;display:flex;flex-direction:column}' +
      '#cpRow{flex:1;min-height:0;display:flex;gap:12px;overflow-x:auto;overflow-y:hidden;scroll-snap-type:x mandatory;-webkit-overflow-scrolling:touch;padding:4px 2px 10px;align-items:center;overscroll-behavior:contain}' +
      '.cpCard{flex:0 0 min(86vw,340px);scroll-snap-align:center;display:grid;grid-template-columns:72px 1fr;grid-template-rows:auto auto;gap:6px 12px;padding:12px;border-radius:14px;border:1px solid rgba(227,194,122,.32);background:rgba(10,14,9,.78);box-shadow:0 6px 18px rgba(0,0,0,.45);max-height:100%;overflow-y:auto;outline:none}' +
      '.cpCard:focus-visible{box-shadow:0 0 0 3px #e3c27a}.cpCard.on{border-color:#e3c27a;background:linear-gradient(rgba(60,44,14,.86),rgba(18,16,8,.86));box-shadow:0 0 0 2px #c9a253,0 6px 18px rgba(0,0,0,.45)}' +
      '.cpArms{width:72px;height:96px;object-fit:contain;filter:drop-shadow(0 3px 6px rgba(0,0,0,.6))}.cpTx{min-width:0;text-align:left}' +
      '.cpTx h3{margin:0 0 2px;font-size:19px;letter-spacing:.05em;color:#ecd29a}.cpTx p{margin:2px 0 0;font-size:13px;line-height:1.28;color:#d9d1bd}.cpTx p[hidden]{display:none}.cpTx .cpUni{color:#f1cf7a;font-weight:700}.cpTx .cpRival{font-style:italic;color:#e3b5a8}' +
      '.cpFoot{grid-column:1/3;display:flex;align-items:center;gap:10px}.cpBn{display:flex;align-items:center;gap:6px;font-size:11px;color:#bdb59f;line-height:1.1}.cpBn canvas{width:26px;height:38px}.cpBn[hidden]{display:none}' +
      '.cpGo,.cpBtn{flex:1;min-height:46px;padding:0 16px;border-radius:11px;border:1px solid #c9a253;background:#6b5a34;color:#fff3d0;font:700 17px Palatino,Georgia,serif;letter-spacing:.04em;cursor:pointer;touch-action:manipulation}' +
      '.cpGo:active,.cpBtn:active{transform:scale(.98)}.cpBtn.cpSec{background:rgba(255,255,255,.06);font-size:15px;font-weight:600}' +
      '#cpChoice{margin:auto;width:min(420px,100%);display:flex;flex-direction:column;gap:12px;align-items:stretch;text-align:center}#cpChoice p{margin:0;font-size:15px;color:#d9d1bd}#cpChoice .cpArms{margin:0 auto}' +
      '#cpAsk{position:absolute;inset:0;display:none;align-items:center;justify-content:center;background:rgba(6,10,5,.8);padding:16px}#cpAsk div{width:min(380px,100%);padding:16px;border-radius:14px;background:rgba(14,18,11,.98);border:1px solid #c9a253;text-align:center}#cpAsk h3{margin:0 0 8px;color:#ecd29a;font-size:19px}#cpAsk p{margin:0 0 14px;font-size:14px;color:#d9d1bd}#cpAsk .cpAct{display:flex;gap:10px}' +
      '@media (min-width:900px) and (min-height:560px){#cpRow{display:grid;grid-template-columns:1fr 1fr;grid-auto-rows:min-content;overflow-x:hidden;overflow-y:auto;scroll-snap-type:none;align-content:start;max-width:980px;width:100%;margin:0 auto;padding-bottom:12px}.cpCard{flex:none;max-height:none}.cpArms{width:84px;height:112px}.cpCard{grid-template-columns:84px 1fr}}' +
      '@media (max-height:460px){#cpHead{margin-bottom:4px}#cpHead h2{font-size:17px}#cpBack{height:34px}.cpCard{flex-basis:min(62vw,380px);padding:9px 11px;gap:4px 10px}.cpArms{width:60px;height:80px}.cpCard{grid-template-columns:60px 1fr}.cpTx h3{font-size:17px}.cpTx p{font-size:12px;margin-top:1px}.cpGo{min-height:40px;font-size:16px}.cpBn canvas{width:20px;height:30px}}';
    doc.head.appendChild(s);
  }
  function build() {
    if (ov) return; css();
    ov = doc.createElement('div'); ov.id = 'cpOv'; ov.setAttribute('role', 'dialog'); ov.setAttribute('aria-modal', 'true');
    ov.innerHTML = '<div id="cpHead"><button type="button" id="cpBack">' + esc(T('Back')) + '</button><h2 id="cpTitle"></h2><i></i></div><div id="cpBody"></div><div id="cpAsk" role="alertdialog"><div><h3>' + esc(T('Leave this world?')) + '</h3><p>' + esc(T('Starting a new world erases your saved one.')) + '</p><div class="cpAct"><button type="button" class="cpBtn cpSec" id="cpKeep">' + esc(T('Keep my world')) + '</button><button type="button" class="cpBtn" id="cpNew">' + esc(T('Start a new world')) + '</button></div></div></div>';
    ((doc.getElementById('startOv') || {}).parentNode || doc.body).appendChild(ov);
    ['pointerdown', 'mousedown', 'touchstart', 'click', 'wheel'].forEach(function (n) { ov.addEventListener(n, function (e) { e.stopPropagation(); }); });
    ov.querySelector('#cpBack').addEventListener('click', back);
    ov.querySelector('#cpKeep').addEventListener('click', function () { ask(false); });
    ov.querySelector('#cpNew').addEventListener('click', function () { var c = ov.querySelector('#cpAsk').getAttribute('data-civ'); ask(false); go(c, true); });
  }
  function ask(on, civ) { var a = ov.querySelector('#cpAsk'); a.style.display = on ? 'flex' : 'none'; if (civ) a.setAttribute('data-civ', civ); if (on) ov.querySelector('#cpKeep').focus(); }

  function cardHtml(c) {
    var id = homeId(c), uni = uniqueOf(c), fl = FLAVOUR[c] ? T(FLAVOUR[c]) : '';
    return '<article class="cpCard" tabindex="0" data-civ="' + c + '" aria-label="' + esc(nameOf(c)) + '"><img class="cpArms" alt="" src="' + esc(armsOf(c)) + '"><div class="cpTx"><h3>' + esc(nameOf(c)) + '</h3>' +
      '<p class="cpCity">' + esc(T('Home city: {0}', cityOf(id))) + '</p><p class="cpReg" hidden></p>' + (fl ? '<p class="cpFlav">' + esc(fl) + '</p>' : '') +
      (uni ? '<p class="cpUni">' + esc(T('Unique unit: {0}', uni)) + '</p>' : '') + '<p class="cpRival" hidden></p></div>' +
      '<div class="cpFoot"><div class="cpBn" hidden><canvas width="52" height="76"></canvas><span>' + esc(T('Your banner')) + '</span></div><button type="button" class="cpGo" data-civ="' + c + '">' + esc(T('Start here')) + '</button></div></article>';
  }
  function paintBanners() {
    var B = root.PE_BANNER; if (!B || !B.isCustom || !B.isCustom()) return;
    [].forEach.call(ov.querySelectorAll('.cpBn'), function (b) {
      try { var cv = b.querySelector('canvas'), x = cv.getContext('2d'); x.clearRect(0, 0, cv.width, cv.height); x.drawImage(B.render(26, 38, null, 2), 0, 0, cv.width, cv.height); b.hidden = false; } catch (_) {}
    });
    if (B.onFont && !paintBanners.f) { paintBanners.f = 1; B.onFont(function () { paintBanners.f = 0; if (open) paintBanners(); }); }
  }
  function select(c, focus) {
    [].forEach.call(ov.querySelectorAll('.cpCard'), function (x) { var on = x.getAttribute('data-civ') === c; x.classList.toggle('on', on); x.setAttribute('aria-selected', on ? 'true' : 'false'); });
    var card = ov.querySelector('.cpCard[data-civ="' + c + '"]'); if (card && focus) { card.focus({ preventScroll: true }); card.scrollIntoView({ block: 'nearest', inline: 'center' }); }
  }
  function showPick() {
    mode = 'pick'; ov.querySelector('#cpTitle').textContent = T('Choose your kingdom');
    var list = civs(), body = ov.querySelector('#cpBody'), pre = storedCiv();
    body.innerHTML = '<div id="cpRow" role="listbox">' + list.map(cardHtml).join('') + '</div>';
    var row = body.querySelector('#cpRow');
    row.addEventListener('click', function (e) {
      var go_ = e.target.closest('.cpGo'), card = e.target.closest('.cpCard'); if (!card) return;
      var c = card.getAttribute('data-civ'); select(c, false);
      if (go_) { try { if (typeof root.sfx === 'function') root.sfx('sel'); } catch (_) {} start(c); }
    });
    if (list.indexOf(pre) >= 0) { select(pre, false); var pc = row.querySelector('.cpCard[data-civ="' + pre + '"]'); try { pc.scrollIntoView({ block: 'nearest', inline: 'center' }); } catch (_) {} }
    paintBanners(); if (world) fillWorld(world); else loadWorld().then(fillWorld);
    var f = row.querySelector('.cpCard.on') || row.querySelector('.cpCard'); if (f) f.focus({ preventScroll: true });
  }
  function showChoice() {
    mode = 'choice'; ov.querySelector('#cpTitle').textContent = T('Your world');
    var c = saved.civ, ar = armsOf(c);
    ov.querySelector('#cpBody').innerHTML = '<div id="cpChoice">' + (ar ? '<img class="cpArms" alt="" src="' + esc(ar) + '">' : '') + '<p>' + esc(nameOf(c)) + '</p><button type="button" class="cpBtn" id="cpCont">' + esc(T('Continue your world')) + '</button><button type="button" class="cpBtn cpSec" id="cpNewW">' + esc(T('New world')) + '</button></div>';
    ov.querySelector('#cpCont').addEventListener('click', function () { cont(); });
    ov.querySelector('#cpNewW').addEventListener('click', function () { showPick(); });
    ov.querySelector('#cpCont').focus();
  }

  /* ---- actions ---- */
  function setCiv(c) {   // the same bookkeeping as the skirmish civ picker (pickCivs): colours, herald and voice keys through setCivs, and the stored choice
    var foe = FOE_DEF[c] || (civs().filter(function (x) { return x !== c; })[0]) || 'eng';
    try { if (typeof root.setCivs === 'function') root.setCivs(c, foe); else g('setCivs') && g('setCivs')(c, foe); } catch (_) {}
    try { root.localStorage.setItem('pe_civ', c); root.localStorage.setItem('pe_foe', foe); root.localStorage.setItem('pe_side', c === 'eng' ? '1' : '0'); } catch (_) {}
  }
  function launch(c, fresh) {
    setCiv(c); close(); try { if (root.PE_ROAM && PE_ROAM.begin) PE_ROAM.begin({ civ: c, fresh: !!fresh }); } catch (_) {}
  }
  function start(c) { if (saved) ask(true, c); else launch(c, true); }   // a saved world is only replaced after the second tap
  function go(c, fresh) { launch(c, fresh); }
  function cont() { launch(saved && saved.civ || storedCiv() || civs()[0], false); }
  function back() { close(); }
  function close() { if (!ov) return; ask(false); ov.style.display = 'none'; open = false; if (onKey) { doc.removeEventListener('keydown', onKey, true); doc.removeEventListener('keyup', swallowUp, true); onKey = null; } }
  function swallowUp(e) { if (open) e.stopPropagation(); }
  function keys(e) {
    if (!open) return;
    var k = e.key, asking = ov.querySelector('#cpAsk').style.display === 'flex';
    if (k === 'Escape' || k === 'Esc') { e.stopPropagation(); e.preventDefault(); if (asking) ask(false); else close(); return; }
    e.stopPropagation();
    if (asking) { if (k === 'Tab') { var a = [ov.querySelector('#cpKeep'), ov.querySelector('#cpNew')], i = a.indexOf(doc.activeElement); a[(i + 1) % 2].focus(); e.preventDefault(); } return; }
    if (mode !== 'pick') return;
    var cards = [].slice.call(ov.querySelectorAll('.cpCard')), cur = cards.indexOf(doc.activeElement.closest && doc.activeElement.closest('.cpCard')), n = cards.length;
    if (k === 'ArrowRight' || k === 'ArrowDown' || k === 'ArrowLeft' || k === 'ArrowUp') {
      var d = (k === 'ArrowRight' || k === 'ArrowDown') ? 1 : -1; if (cur < 0) cur = d > 0 ? -1 : 0;
      var c = cards[(cur + d + n) % n]; if (c) { select(c.getAttribute('data-civ'), true); } e.preventDefault();
    } else if ((k === 'Enter' || k === ' ') && doc.activeElement && doc.activeElement.classList.contains('cpCard')) { start(doc.activeElement.getAttribute('data-civ')); e.preventDefault(); }
  }
  function openPicker() {
    build(); saved = savedWorld(); ov.style.display = 'flex'; open = true;
    if (!onKey) { onKey = keys; doc.addEventListener('keydown', onKey, true); doc.addEventListener('keyup', swallowUp, true); }
    if (saved && civs().indexOf(saved.civ) >= 0) showChoice(); else { saved = saved && civs().indexOf(saved.civ) >= 0 ? saved : null; showPick(); }
  }
  root.PE_CIVPICK = { open: openPicker, close: close, civs: civs, isOpen: function () { return open; }, savedWorld: savedWorld };
})(typeof self !== 'undefined' ? self : this);
