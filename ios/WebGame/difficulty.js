/* Medieval Ages: DIFFICULTY CHOICE (docs/DIFFICULTY.md). Three chips (Easy / Medium / Hard) and an "Adaptive: On / Off" toggle, shown on the kingdom picker BEFORE the roam world starts and in the in-game
 * Settings (gear) card, so the level can be changed at any time (it takes effect for the next raids, garrison spawns and age rosters: nothing on the map is reset).
 * The state and every number live in enemyage.js (PE_ENEMY: level, adaptive, LEVELS); this file is only the control. The remote-config key difficulty_ui (default on) hides it and plays Medium.
 * API  PE_DIFF.mount(el, {settings})   fill an element with the control and keep it in step with PE_ENEMY; PE_DIFF.html() */
(function (root) {
  'use strict';
  var doc = root.document, mounted = [];
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function E() { return root.PE_ENEMY; }
  var NAME = { easy: 'Easy', medium: 'Medium', hard: 'Hard' };
  var DESC = { easy: 'Relaxed: smaller, slower enemies', medium: 'Balanced', hard: 'For veterans: elite, fast enemies' };
  function css() {
    if (!doc || doc.getElementById('dfCss')) return; var s = doc.createElement('style'); s.id = 'dfCss';
    s.textContent = '.dfBox{margin:8px 0 2px;text-align:center;color:#efe8d6;font-family:inherit}.dfRow{display:flex;gap:6px;justify-content:center;align-items:stretch}' +
      '.dfChip{flex:1 1 0;min-width:0;padding:8px 6px;border-radius:9px;border:1px solid rgba(227,194,122,.4);background:rgba(10,14,9,.7);color:#efe8d6;font-weight:700;font-size:14px;font-family:inherit;cursor:pointer;touch-action:manipulation}' +
      '.dfChip.on{border-color:#e3c27a;background:linear-gradient(rgba(96,70,22,.9),rgba(40,30,10,.9));color:#fff3d0;box-shadow:0 0 0 1px #c9a253}.dfChip:active{transform:scale(.98)}' +
      '.dfAd{flex:0 0 auto;padding:8px 9px;border-radius:9px;border:1px solid rgba(255,255,255,.22);background:rgba(255,255,255,.07);color:#d9d1bd;font-weight:600;font-size:12px;font-family:inherit;cursor:pointer;touch-action:manipulation}.dfAd.on{border-color:#9fd18a;color:#d8f2c8}' +
      '.dfDesc{margin:5px 0 0;font-size:12px;line-height:1.25;color:#cfc7b2}.dfBadge{display:inline-block;margin:0 0 4px;padding:1px 8px;border-radius:9px;background:rgba(227,194,122,.16);color:#ecd29a;font-size:11px;letter-spacing:.04em}' +
      '.dfSug{margin:6px auto 0;max-width:420px;padding:5px 8px;border-radius:8px;background:rgba(159,209,138,.12);border:1px solid rgba(159,209,138,.3);color:#d8f2c8;font-size:12px;line-height:1.3}.dfSugB{margin:0 0 0 6px;padding:2px 8px;border-radius:7px;border:1px solid rgba(255,255,255,.25);background:rgba(255,255,255,.08);color:#efe8d6;font-size:11px;font-family:inherit;cursor:pointer;touch-action:manipulation}' +
      '#cpDiff{flex:none;max-width:560px;width:100%;margin:0 auto 2px;padding:0 4px}';
    doc.head.appendChild(s);
  }
  function badgeText() { var e = E(); return T(NAME[e.levelKey()]) + ' · ' + (e.adaptive() ? T('Adaptive') : T('Fixed')); }
  function sugHtml() {   /* ONE small, non-blocking line from the hidden local rating (ratinglocal.js), at most one at a time; Not now remembers */
    var L = root.PE_RATING_LOCAL, s = L && L.suggestion && L.suggestion(); if (!s) return '';
    var lv = T(NAME[s.to]), txt = s.up ? T('You have been winning easily: try {0}?', lv) : T('This is looking tough: try {0}?', lv);
    return '<p class="dfSug" id="dfSug">' + txt + '<button type="button" class="dfSugB" data-sug="go">' + T('Switch') + '</button><button type="button" class="dfSugB" data-sug="no">' + T('Not now') + '</button></p>';
  }
  function html(o) {
    var e = E(); if (!e || !e.uiOn()) return '';
    var lv = e.levelKey(), ad = e.adaptive();
    return '<div class="dfBox">' + (o && o.settings ? '<div class="dfBadge" id="dfBadge">' + badgeText() + '</div>' : '') + '<div class="dfRow" role="radiogroup" aria-label="' + T('Difficulty') + '">' +
      ['easy', 'medium', 'hard'].map(function (k) { return '<button type="button" class="dfChip' + (k === lv ? ' on' : '') + '" data-lv="' + k + '" role="radio" aria-checked="' + (k === lv) + '">' + T(NAME[k]) + '</button>'; }).join('') +
      '<button type="button" class="dfAd' + (ad ? ' on' : '') + '" data-ad="1" aria-pressed="' + ad + '">' + T('Adaptive') + ': ' + T(ad ? 'On' : 'Off') + '</button></div><p class="dfDesc">' + T(DESC[lv]) + '</p>' + sugHtml() + '</div>';
  }
  function render(m) {
    var e = E(); if (!m.el) return;
    var show = !!e && e.uiOn() && (!m.o.settings || !!(root.PE_ROAM && root.PE_ROAM.active));   /* the settings control is only for the roam world */
    m.el.style.display = show ? '' : 'none'; m.el.innerHTML = show ? html(m.o) : '';
  }
  function mount(el, o) {
    if (!el || !E()) return null; css();
    var m = { el: el, o: o || {} }; mounted.push(m);
    el.addEventListener('click', function (ev) {
      var b = ev.target.closest && ev.target.closest('button'); if (!b) return; ev.stopPropagation();
      var e = E(), L = root.PE_RATING_LOCAL;
      if (b.getAttribute('data-sug')) { var sg = L && L.suggestion && L.suggestion(); if (b.getAttribute('data-sug') === 'go' && sg) e.setLevel(sg.to); else if (L && L.dismiss) L.dismiss(); mounted.forEach(render); }
      else if (b.getAttribute('data-lv')) e.setLevel(b.getAttribute('data-lv'));
      else if (b.getAttribute('data-ad')) e.setAdaptive(!e.adaptive());
      try { if (typeof root.sfx === 'function') root.sfx('sel'); } catch (_) {}
    });
    render(m); return m;
  }
  if (E() && E().onChange) E().onChange(function () { mounted.forEach(render); });
  if (root.PE_RATING_LOCAL && root.PE_RATING_LOCAL.onChange) root.PE_RATING_LOCAL.onChange(function () { mounted.forEach(render); });
  function boot() {   /* the Settings card: the control sits above the stats toggle; it is re-drawn each time the card opens (the world may have started since) */
    var el = doc && doc.getElementById('pmDiff'); if (!el) return;
    mount(el, { settings: true });
    var ov = doc.getElementById('pauseOv'); if (ov && root.MutationObserver) new MutationObserver(function () { mounted.forEach(render); }).observe(ov, { attributes: true, attributeFilter: ['style', 'class'] });
  }
  if (doc) { if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', boot); else boot(); }
  root.PE_DIFF = { mount: mount, html: html, badge: badgeText };
})(window);
