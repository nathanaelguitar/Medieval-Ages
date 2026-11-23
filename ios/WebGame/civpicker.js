/* The kingdom picker of the open world (owner 2026-11-21: "when you go into open world, you should be able to pick your civ before getting thrown into the map").
 *
 *   PE_CIVPICK.open(o)    what the main menu's World card calls (overworld.js) unless window.PE_SKIP_CIVPICK is set (tests and dev switches call PE_ROAM.begin() directly).
 *                         Owner rule: no new worlds unless you die or resign. A saved world opens at once (Continue only: no picker, no New world). The picker shows
 *                         (a) on the very first World start (nothing saved) and (b) after the world ENDS: roam.js's defeat card (defeat / resign / stranded) calls
 *                         open({restart: true, back: fn}); the saved world is already gone then. Back / Escape return to the menu (or to the defeat card via back()).
 *   PE_CIVPICK.close()    back to the menu (also Escape and the Back button)
 *   PE_CIVPICK.civs()     the civs offered: every key of CIV (index.html) that has a home settlement, so a civ added to CIV appears by itself
 *   PE_CIVPICK.isOpen()
 *
 * One card per civ: the herald, the name, its flavour line and unique unit, and a big "Start here". The card names no city: the engine picks the start settlement per
 * player (roam.js pickHome, homepick.js), so "Start here" calls PE_ROAM.begin({civ, fresh, randomHome}) (restart(civ, {randomHome}) after a defeat / resign). It stores the
 * civ exactly as the skirmish civ picker does (pe_civ / pe_foe / pe_side, setCivs for the in-memory colours, herald and voice keys); roam.js loads the voice bank.
 * Phones scroll the cards sideways with snap; a desktop shows two columns. No HUD is touched. */
(function (root) {
  'use strict';
  if (typeof document === 'undefined') return;
  var doc = document, ov = null, open = false, saved = null, opts = {}, mode = 'pick', onKey = null;
  var FOE_DEF = { sco: 'eng', eng: 'sco', fra: 'eng', spa: 'fra', hre: 'fra', por: 'spa', ita: 'fra' };
  /* one line of flavour per civ (its CIV bonus in words); a civ added later without one just shows its unique unit */
  var FLAVOUR = { sco: 'Swift infantry; pikemen from the Castle Age that hold the line in schiltrons.', eng: 'Tougher archers with a longer reach: the Longbowman.', fra: 'Knights strike archers 50% harder.', spa: 'Castilian voices and the Conquistador, the Castle\'s mounted gunner.', hre: 'Doppelsoldner swordsmen, hand cannons and the empire\'s gunsmiths.', por: 'Portuguese voices and the Arcabuzeiro, an arquebusier trained at the Castle a whole age early, with the best aim in the game.', ita: 'Genoese pavise crossbowmen, the Condottiero, and mercenaries hired 15% cheaper.' };
  var ARMS_FALLBACK = { sco: 'img/herald_scotland.png', eng: 'img/herald_england.png', fra: 'img/herald_france.png', spa: 'img/herald_spain.png', hre: 'img/herald_hre.png', por: 'img/herald_portugal.png', ita: 'img/herald_italy.png' };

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
  function armsOf(c) {
    var p = g('CIV_ARMS'); try { if (p && p[c] && p[c].src) return ARMS_FALLBACK[c] || p[c].getAttribute('src') || p[c].src; } catch (_) {}
    return ARMS_FALLBACK[c] || '';
  }
  function uniqueOf(c) {
    try { var t = g('CIV'), d = g('DEFS'), u = t[c] && t[c].unique && t[c].unique[0]; if (!u && root.PE_IMP && PE_IMP.UNIQUE3) u = PE_IMP.UNIQUE3[c]; if (u && d && d[u]) return T(d[u].name); } catch (_) {}   /* a Castle Age unique that imperial.js owns (Italy's Genoese Crossbowman) */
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

  /* the start settlement is the engine's choice per player (roam.js pickHome / homepick.js), so a card names no city, region or neighbour; the decoded world is only warmed here */
  function warm() { try { if (root.PE_ROAM && PE_ROAM.getWorld) PE_ROAM.getWorld().catch(function () {}); } catch (_) {} }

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
      '.cpTx h3{margin:0 0 2px;font-size:19px;letter-spacing:.05em;color:#ecd29a}.cpTx p{margin:2px 0 0;font-size:13px;line-height:1.28;color:#d9d1bd}.cpTx p[hidden]{display:none}.cpTx .cpUni{color:#f1cf7a;font-weight:700}' +
      '.cpFoot{grid-column:1/3;display:flex;align-items:center;gap:10px}.cpBn{display:flex;align-items:center;gap:6px;font-size:11px;color:#bdb59f;line-height:1.1}.cpBn canvas{width:26px;height:38px}.cpBn[hidden]{display:none}' +
      '.cpGo,.cpBtn{flex:1;min-height:46px;padding:0 16px;border-radius:11px;border:1px solid #c9a253;background:#6b5a34;color:#fff3d0;font:700 17px Palatino,Georgia,serif;letter-spacing:.04em;cursor:pointer;touch-action:manipulation}' +
      '.cpLocked .cpArms{filter:grayscale(.85) brightness(.7) drop-shadow(0 3px 6px rgba(0,0,0,.6))}.cpLocked .cpGo{background:rgba(255,255,255,.08);border-color:rgba(227,194,122,.45);color:#e3c27a}.cpSoon{grid-column:1/3;margin:0;text-align:center;font-size:13px;color:#ecd29a}.cpSoon[hidden]{display:none}' +
      '.cpSnd{flex:none;width:46px;min-height:46px;padding:0;border-radius:11px;border:1px solid rgba(227,194,122,.55);background:rgba(255,255,255,.06);color:#ecd29a;cursor:pointer;touch-action:manipulation;display:flex;align-items:center;justify-content:center}.cpSnd svg{width:22px;height:22px}.cpSnd.on{background:#6b5a34;color:#fff3d0;border-color:#e3c27a}' +
      '.cpGo:active,.cpBtn:active{transform:scale(.98)}.cpBtn.cpSec{background:rgba(255,255,255,.06);font-size:15px;font-weight:600}' +
      '@media (min-width:900px) and (min-height:560px){#cpRow{display:grid;grid-template-columns:1fr 1fr;grid-auto-rows:min-content;overflow-x:hidden;overflow-y:auto;scroll-snap-type:none;align-content:start;max-width:980px;width:100%;margin:0 auto;padding-bottom:12px}.cpCard{flex:none;max-height:none}.cpArms{width:84px;height:112px}.cpCard{grid-template-columns:84px 1fr}}' +
      '@media (max-height:460px){#cpHead{margin-bottom:4px}#cpHead h2{font-size:17px}#cpBack{height:34px}.cpCard{flex-basis:min(62vw,380px);padding:9px 11px;gap:4px 10px}.cpArms{width:60px;height:80px}.cpCard{grid-template-columns:60px 1fr}.cpTx h3{font-size:17px}.cpTx p{font-size:12px;margin-top:1px}.cpGo{min-height:40px;font-size:16px}.cpBn canvas{width:20px;height:30px}}';
    doc.head.appendChild(s);
  }
  function build() {
    if (ov) return; css();
    ov = doc.createElement('div'); ov.id = 'cpOv'; ov.setAttribute('role', 'dialog'); ov.setAttribute('aria-modal', 'true');
    ov.innerHTML = '<div id="cpHead"><button type="button" id="cpBack">' + esc(T('Back')) + '</button><h2 id="cpTitle"></h2><i></i></div><div id="cpBody"></div>';
    ((doc.getElementById('startOv') || {}).parentNode || doc.body).appendChild(ov);
    ['pointerdown', 'mousedown', 'touchstart', 'click', 'wheel'].forEach(function (n) { ov.addEventListener(n, function (e) { e.stopPropagation(); }); });
    ov.querySelector('#cpBack').addEventListener('click', back);
  }

  function isLocked(c) { try { return !!(root.PE_CIVUNLOCK && PE_CIVUNLOCK.locked(c)); } catch (_) { return false; } }   /* civ_unlock.js: a paid civ shows a locked card but stays in the world */
  /* a civ with a theme (CIV.<id>.theme, civtheme.js) gets a small speaker button: 15 s of it at the music level (index.html themePreview), stopped when the picker closes */
  function themeBtn(c) {
    try { var k = root.PE_CIVTHEME && PE_CIVTHEME.key(g('CIV')[c].theme); if (!k || typeof root.themePreview !== 'function') return ''; var lab = esc(T('Hear the theme'));
      return '<button type="button" class="cpSnd" data-theme="' + k + '" aria-pressed="false" aria-label="' + lab + '" title="' + lab + '"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 7.2h3l4-3.2v12l-4-3.2H3z" fill="currentColor"/><path d="M12.4 6.3c1.8 1.2 1.8 6.2 0 7.4M14.8 3.9c3.4 2.4 3.4 9.8 0 12.2" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg></button>'; } catch (_) { return ''; }
  }
  function cardHtml(c) {
    var uni = uniqueOf(c), fl = FLAVOUR[c] ? T(FLAVOUR[c]) : '', lk = isLocked(c);
    return '<article class="cpCard' + (lk ? ' cpLocked' : '') + '" tabindex="0" data-civ="' + c + '"' + (lk ? ' data-locked="1"' : '') + ' aria-label="' + esc(nameOf(c)) + '"><img class="cpArms" alt="" src="' + esc(armsOf(c)) + '"><div class="cpTx"><h3>' + esc(nameOf(c)) + '</h3>' +
      (fl ? '<p class="cpFlav">' + esc(fl) + '</p>' : '') +
      (uni ? '<p class="cpUni">' + esc(T('Unique unit: {0}', uni)) + '</p>' : '') + '</div>' +
      '<div class="cpFoot"><div class="cpBn" hidden><canvas width="52" height="76"></canvas><span>' + esc(T('Your banner')) + '</span></div>' + themeBtn(c) + '<button type="button" class="cpGo" data-civ="' + c + '">' + esc(lk ? T('Play as {0}: unlock', nameOf(c)) : T('Start here')) + '</button></div><p class="cpSoon" hidden></p></article>';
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
    try { if (root.PE_ENEMY) PE_ENEMY.fresh(); } catch (_) {}   /* the remembered difficulty (enemyage.js) */
    body.innerHTML = '<div id="cpDiff"></div><div id="cpRow" role="listbox">' + list.map(cardHtml).join('') + '</div>';
    try { if (root.PE_DIFF) PE_DIFF.mount(body.querySelector('#cpDiff'), {}); } catch (_) {}
    var row = body.querySelector('#cpRow');
    row.addEventListener('click', function (e) {
      var snd = e.target.closest('.cpSnd'), go_ = e.target.closest('.cpGo'), card = e.target.closest('.cpCard'); if (!card) return;
      if (snd) {   // the theme preview: a tap plays it, another stops it; the card is selected, the world is not started
        select(card.getAttribute('data-civ'), false);
        var on = false; try { on = root.themePreview(snd.getAttribute('data-theme'), function () { snd.setAttribute('aria-pressed', 'false'); snd.classList.remove('on'); }); } catch (_) {}
        snd.setAttribute('aria-pressed', on ? 'true' : 'false'); snd.classList.toggle('on', !!on); return;
      }
      var c = card.getAttribute('data-civ'); select(c, false);
      if (go_) { try { if (typeof root.sfx === 'function') root.sfx('sel'); } catch (_) {} start(c); }
    });
    if (list.indexOf(pre) >= 0) { select(pre, false); var pc = row.querySelector('.cpCard[data-civ="' + pre + '"]'); try { pc.scrollIntoView({ block: 'nearest', inline: 'center' }); } catch (_) {} }
    paintBanners(); warm();
    var f = row.querySelector('.cpCard.on') || row.querySelector('.cpCard'); if (f) f.focus({ preventScroll: true });
  }
  /* ---- actions ---- */
  function setCiv(c) {   // the same bookkeeping as the skirmish civ picker (pickCivs): colours, herald and voice keys through setCivs, and the stored choice
    var foe = FOE_DEF[c] || (civs().filter(function (x) { return x !== c; })[0]) || 'eng';
    try { if (typeof root.setCivs === 'function') root.setCivs(c, foe); else g('setCivs') && g('setCivs')(c, foe); } catch (_) {}
    try { root.localStorage.setItem('pe_civ', c); root.localStorage.setItem('pe_foe', foe); root.localStorage.setItem('pe_side', c === 'eng' ? '1' : '0'); } catch (_) {}
  }
  function launch(c, fresh) {
    var rs = opts.restart; setCiv(c); close(); try { if (rs && root.PE_ROAM && PE_ROAM.restart) PE_ROAM.restart(c, { randomHome: true }); else if (root.PE_ROAM && PE_ROAM.begin) PE_ROAM.begin({ civ: c, fresh: !!fresh, randomHome: !!fresh }); } catch (_) {}
  }
  function start(c) {
    if (isLocked(c)) {   // a paid civ: the purchase flow (PE_CIVUNLOCK.onRequest) if one is registered, else a short note on the card
      var asked = false; try { asked = PE_CIVUNLOCK.request(c); } catch (_) {}
      if (!asked && ov) { var n = ov.querySelector('.cpCard[data-civ="' + c + '"] .cpSoon'); if (n) { n.textContent = T('Coming soon'); n.hidden = false; } }
      return;
    }
    launch(c, true);
  }
  function back() { var f = opts.back; close(); if (typeof f === 'function') { try { f(); } catch (_) {} } }
  function close() { try { if (typeof root.themePreviewStop === 'function') root.themePreviewStop(0.2); } catch (_) {} if (!ov) return; ov.style.display = 'none'; open = false; if (onKey) { doc.removeEventListener('keydown', onKey, true); doc.removeEventListener('keyup', swallowUp, true); onKey = null; } }
  function swallowUp(e) { if (open) e.stopPropagation(); }
  function keys(e) {
    if (!open) return;
    var k = e.key;
    if (k === 'Escape' || k === 'Esc') { e.stopPropagation(); e.preventDefault(); back(); return; }
    e.stopPropagation();
    if (mode !== 'pick') return;
    var cards = [].slice.call(ov.querySelectorAll('.cpCard')), cur = cards.indexOf(doc.activeElement.closest && doc.activeElement.closest('.cpCard')), n = cards.length;
    if (k === 'ArrowRight' || k === 'ArrowDown' || k === 'ArrowLeft' || k === 'ArrowUp') {
      var d = (k === 'ArrowRight' || k === 'ArrowDown') ? 1 : -1; if (cur < 0) cur = d > 0 ? -1 : 0;
      var c = cards[(cur + d + n) % n]; if (c) { select(c.getAttribute('data-civ'), true); } e.preventDefault();
    } else if ((k === 'Enter' || k === ' ') && doc.activeElement && doc.activeElement.classList.contains('cpCard')) { start(doc.activeElement.getAttribute('data-civ')); e.preventDefault(); }
  }
  function openPicker(o) {
    opts = o || {}; saved = opts.restart ? null : savedWorld();
    if (saved) { launch(saved.civ, false); return; }   // a saved world: Continue only
    build(); ov.style.display = 'flex'; open = true;
    if (!onKey) { onKey = keys; doc.addEventListener('keydown', onKey, true); doc.addEventListener('keyup', swallowUp, true); }
    showPick();
  }
  root.PE_CIVPICK = { open: openPicker, close: close, civs: civs, isOpen: function () { return open; }, savedWorld: savedWorld };
})(typeof self !== 'undefined' ? self : this);
