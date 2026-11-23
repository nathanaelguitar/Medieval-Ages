/* Banners (owner feature: "two banners: one with your civ, and a custom banner for you, your initials in an old English font").
 *
 *   YOUR BANNER   {bg, fg, initials, shape, trim}: bg / fg are colour ids (BANNER.COLOURS + 'cream'), initials 1 to 3 letters A-Z, shape swallowtail | rectangle | pennant,
 *                 trim none | gold | silver. Saved in localStorage 'pe_banner_v1' (the profile) and copied into the roam sidecar (key bn; read back only when the profile has none).
 *                 Until it is saved once, the player has NOT customised it: the plain team pennant stays on the buildings.
 *   CIV BANNER    the civ's herald coat of arms on the civ colours; automatic, not editable.
 *   bannerInitialsOk(s)   pure: true for 1-3 uppercase Latin letters that are not in the small blocked list (shared with the future clan names, see docs/CLANS_FRIENDS.md).
 *   Font: Grenze Gotisch (SIL OFL 1.1), subset to A-Z, bundled at fonts/banner-blackletter.woff2 (docs/FONT_LICENSES.md). Works offline.
 *   Cost: every banner size is painted once into an offscreen canvas and cached; the roam view only drawImage()s the small cached pennant (no per-frame text).
 *   UI: the pause menu's "Banner" button opens the BANNER card (#banOv): both banners side by side, 12 dye swatches, initials, shape, trim, Save.
 */
(function (root) {
  'use strict';
  var KEY = 'pe_banner_v1', FONT = 'BannerBL';

  var COLOURS = [
    { id: 'crimson', hex: '#9b1c2a', es: 'Carmesí' }, { id: 'azure', hex: '#2056a8', es: 'Azur' }, { id: 'vert', hex: '#1f6b3a', es: 'Sinople' },
    { id: 'sable', hex: '#201d1b', es: 'Sable' }, { id: 'purpure', hex: '#5d2a7a', es: 'Púrpura' }, { id: 'tenne', hex: '#d2691e', es: 'Tenné' },
    { id: 'argent', hex: '#e6e4dc', es: 'Plata' }, { id: 'gold', hex: '#d4a72c', es: 'Oro' }, { id: 'brown', hex: '#6b4426', es: 'Pardo' },
    { id: 'teal', hex: '#1b7a7a', es: 'Verdemar' }, { id: 'ochre', hex: '#b8892a', es: 'Ocre' }, { id: 'grey', hex: '#6f7378', es: 'Gris' }];
  var CREAM = '#f3ead2', HEX = { cream: CREAM };
  COLOURS.forEach(function (c) { HEX[c.id] = c.hex; });
  var SHAPES = ['swallowtail', 'rectangle', 'pennant'], TRIMS = ['none', 'gold', 'silver'];
  var TRIM_HEX = { gold: '#e2b64a', silver: '#cfd5dc' };
  var DEF_INI = { sco: 'SC', eng: 'EN', fra: 'FR', spa: 'SP', hre: 'HR', por: 'PO', ita: 'IT' };      /* the first two letters of the civ name (English, whatever the language) */

  /* ---- the safety filter: a small list of offensive 3-letter combinations (kept short on purpose: it must not block ordinary initials) ---- */
  var BLOCKED = ['ASS', 'CUM', 'CNT', 'DIK', 'FAG', 'FCK', 'FUK', 'KKK', 'NIG', 'NZI', 'NAZ', 'SEX', 'SHT', 'TIT', 'WTF', 'FUC', 'JEW', 'KYS', 'RAP'];
  function bannerInitialsOk(s) {
    return typeof s === 'string' && /^[A-Z]{1,3}$/.test(s) && BLOCKED.indexOf(s) < 0;
  }
  /* what the input does with typing: uppercase, drop everything that is not A-Z, keep three */
  function cleanInitials(s) { return String(s == null ? '' : s).toUpperCase().replace(/[^A-Z]/g, '').slice(0, 3); }

  var B = { COLOURS: COLOURS, SHAPES: SHAPES, TRIMS: TRIMS, BLOCKED: BLOCKED, KEY: KEY, FONT: FONT, bannerInitialsOk: bannerInitialsOk, cleanInitials: cleanInitials };
  root.bannerInitialsOk = bannerInitialsOk;
  if (typeof module === 'object' && module.exports) { module.exports = B; }
  if (typeof document === 'undefined') return;
  var doc = document;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  /* ---- data ---- */
  function civNow() { try { return typeof myCiv !== 'undefined' ? myCiv : 'sco'; } catch (_) { return 'sco'; } }
  function defaults() {
    var civ = civNow(), col = 'azure';
    try { col = (typeof TEAM_COL !== 'undefined' && TEAM_COL[0] === 'red') ? 'crimson' : 'azure'; } catch (_) {}
    return { bg: col, fg: 'cream', initials: DEF_INI[civ] || 'AA', shape: 'swallowtail', trim: 'gold' };
  }
  function valid(o) {
    if (!o || typeof o !== 'object' || !HEX[o.bg] || o.bg === 'cream' || !HEX[o.fg] || SHAPES.indexOf(o.shape) < 0 || TRIMS.indexOf(o.trim) < 0 || !bannerInitialsOk(o.initials)) return null;
    return { bg: o.bg, fg: o.fg, initials: o.initials, shape: o.shape, trim: o.trim };
  }
  var cur = null, custom = false;
  function load() {
    try { var o = valid(JSON.parse(root.localStorage.getItem(KEY))); if (o) { cur = o; custom = true; return; } } catch (_) {}
    cur = null; custom = false;
  }
  B.get = function () { if (cur === null && !custom) load(); return Object.assign({}, cur || defaults()); };
  B.isCustom = function () { if (cur === null && !custom) load(); return custom; };
  /* the best-contrast ink for a dye: dark on pale dyes, cream on the rest */
  B.inkFor = function (bgId) { var h = HEX[bgId] || '#000', r = parseInt(h.substr(1, 2), 16), g = parseInt(h.substr(3, 2), 16), b = parseInt(h.substr(5, 2), 16); return (0.299 * r + 0.587 * g + 0.114 * b) > 150 ? 'sable' : 'cream'; };
  B.set = function (o) {
    var v = valid(o); if (!v) return { ok: false, reason: o && !bannerInitialsOk(o.initials) ? 'initials' : 'invalid' };
    cur = v; custom = true; cache = {}; sprite = null;
    try { root.localStorage.setItem(KEY, JSON.stringify(Object.assign({ v: 1 }, v))); } catch (_) {}
    try { if (root.PE_ROAM && PE_ROAM.active && PE_ROAM.save) PE_ROAM.save(); } catch (_) {}
    touchHome(); B.refreshDip();
    return { ok: true };
  };
  B.reset = function () { cur = null; custom = false; cache = {}; sprite = null; try { root.localStorage.removeItem(KEY); } catch (_) {} };
  B.exportState = function () { return custom ? Object.assign({ v: 1 }, cur) : null; };
  B.restore = function (o) { if (B.isCustom()) return false; var v = valid(o); if (!v) return false; cur = v; custom = true; cache = {}; sprite = null; try { root.localStorage.setItem(KEY, JSON.stringify(Object.assign({ v: 1 }, v))); } catch (_) {} return true; };

  /* ---- font: loaded locally; until it is ready the initials use a serif fallback and nothing is cached ---- */
  var fontOk = false, fontFail = false, fontCbs = [];
  function addFontCss() {
    if (doc.getElementById('banFontCss')) return; var s = doc.createElement('style'); s.id = 'banFontCss';
    s.textContent = "@font-face{font-family:'" + FONT + "';src:url('fonts/banner-blackletter.woff2') format('woff2');font-weight:400;font-style:normal;font-display:block}";
    doc.head.appendChild(s);
  }
  function loadFont() {
    addFontCss(); if (fontOk || fontFail || !doc.fonts || !doc.fonts.load) return;
    doc.fonts.load("40px '" + FONT + "'", 'ABCDEFGHIJKLMNOPQRSTUVWXYZ').then(function (l) {
      if (l && l.length) { fontOk = true; cache = {}; sprite = null; fontCbs.splice(0).forEach(function (f) { try { f(); } catch (_) {} }); B.refreshDip(); } else fontFail = true;
    }, function () { fontFail = true; });
  }
  B.fontReady = function () { return fontOk; };
  B.onFont = function (f) { if (fontOk) f(); else fontCbs.push(f); };
  function inkFont(px) { return (fontOk ? '' : 'bold ') + px + "px '" + FONT + "',Georgia,serif"; }

  /* ---- painting ---- */
  function shapePath(g, shape, x0, y0, w, h) {         /* the cloth outline, hanging from the rod's lower edge y0 */
    g.beginPath();
    if (shape === 'pennant') { g.moveTo(x0, y0); g.lineTo(x0 + w, y0); g.lineTo(x0 + w / 2, y0 + h); }
    else if (shape === 'rectangle') { g.rect(x0, y0, w, h); }
    else { var n = h * 0.2; g.moveTo(x0, y0); g.lineTo(x0 + w, y0); g.lineTo(x0 + w, y0 + h); g.lineTo(x0 + w / 2, y0 + h - n); g.lineTo(x0, y0 + h); }
    g.closePath();
  }
  function shade(hex, k) { var r = parseInt(hex.substr(1, 2), 16), gg = parseInt(hex.substr(3, 2), 16), b = parseInt(hex.substr(5, 2), 16); function f(v) { return Math.max(0, Math.min(255, Math.round(k > 0 ? v + (255 - v) * k : v * (1 + k)))); } return 'rgb(' + f(r) + ',' + f(gg) + ',' + f(b) + ')'; }
  /* paints a hanging banner into g (canvas of size W x H): rod, cloth in `hex`, fold shading, trim, then the caller's `ink(g, cx, cy, cw, ch)` */
  function paint(g, W, H, spec, hex, ink, folds) {
    var rodH = Math.max(2, H * 0.055), x0 = W * 0.08, cw = W * 0.84, y0 = rodH * 0.8, ch = H - y0 - H * 0.03;
    g.clearRect(0, 0, W, H);
    g.save(); shapePath(g, spec.shape, x0, y0, cw, ch);
    g.shadowColor = 'rgba(0,0,0,.45)'; g.shadowBlur = W * 0.05; g.shadowOffsetY = W * 0.02; g.fillStyle = hex; g.fill(); g.restore();
    g.save(); shapePath(g, spec.shape, x0, y0, cw, ch); g.clip();
    g.fillStyle = hex; g.fillRect(0, 0, W, H);
    var gr = g.createLinearGradient(x0, 0, x0 + cw, 0), nf = folds || 3;     /* soft vertical folds: alternating light and dark bands */
    for (var i = 0; i <= nf * 2; i++) { var p = i / (nf * 2), a = (i % 2 ? 0.17 : 0.10); gr.addColorStop(p, i % 2 ? 'rgba(0,0,0,' + a + ')' : 'rgba(255,255,255,' + a + ')'); }
    g.fillStyle = gr; g.fillRect(x0, y0, cw, ch);
    var vg = g.createLinearGradient(0, y0, 0, y0 + ch); vg.addColorStop(0, 'rgba(0,0,0,.28)'); vg.addColorStop(0.16, 'rgba(0,0,0,0)'); vg.addColorStop(0.7, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(0,0,0,.22)');
    g.fillStyle = vg; g.fillRect(x0, y0, cw, ch);
    var lg = g.createLinearGradient(x0, 0, x0 + cw, 0); lg.addColorStop(0, 'rgba(0,0,0,.28)'); lg.addColorStop(0.12, 'rgba(0,0,0,0)'); lg.addColorStop(0.88, 'rgba(0,0,0,0)'); lg.addColorStop(1, 'rgba(0,0,0,.28)');
    g.fillStyle = lg; g.fillRect(x0, y0, cw, ch);
    if (spec.trim !== 'none') { g.strokeStyle = TRIM_HEX[spec.trim]; g.lineWidth = Math.max(1.2, W * 0.07); g.lineJoin = 'miter'; shapePath(g, spec.shape, x0, y0, cw, ch); g.stroke(); }
    g.restore();
    /* the ink sits in the upper two thirds so the swallow tail and the point never cut it */
    if (ink) ink(g, x0, y0, cw, ch);
    g.fillStyle = '#4b3523'; g.fillRect(W * 0.02, 0, W * 0.96, rodH);   /* the rod, with a lit top edge and two brass finials */
    g.fillStyle = 'rgba(255,230,170,.35)'; g.fillRect(W * 0.02, 0, W * 0.96, Math.max(1, rodH * 0.3));
    g.fillStyle = '#d9a93a'; [W * 0.02, W * 0.98].forEach(function (x) { g.beginPath(); g.arc(x, rodH / 2, rodH * 0.75, 0, 7); g.fill(); });
  }
  function initialsInk(spec) {
    return function (g, x0, y0, cw, ch) {
      var s = spec.initials; if (!s) return; var ink = HEX[spec.fg] || CREAM;
      var cy = spec.shape === 'pennant' ? y0 + ch * 0.27 : y0 + ch * 0.42, maxW = cw * (spec.shape === 'pennant' ? 0.6 : 0.78), px = ch * 0.34;
      g.font = inkFont(px); var m = g.measureText(s).width; if (m > maxW) { px *= maxW / m; g.font = inkFont(px); }
      g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = 'rgba(0,0,0,.4)'; g.fillText(s, x0 + cw / 2 + px * 0.04, cy + px * 0.05);
      g.fillStyle = ink; g.fillText(s, x0 + cw / 2, cy);
    };
  }
  var cache = {}, sprite = null;
  function canvasFor(key, W, H, fn) {
    var c = cache[key]; if (c) return c;
    c = doc.createElement('canvas'); c.width = Math.round(W); c.height = Math.round(H); fn(c.getContext('2d'), c.width, c.height);
    if (fontOk || !/ini/.test(key)) cache[key] = c; return c;
  }
  /* YOUR BANNER at W x H css px (rendered at dpr, drawn once and cached). spec defaults to the saved banner. */
  B.render = function (W, H, spec, dpr) {
    loadFont(); spec = spec || B.get(); dpr = dpr || 1; var key = 'ini' + [spec.bg, spec.fg, spec.initials, spec.shape, spec.trim, W, H, dpr].join('|');
    return canvasFor(key, W * dpr, H * dpr, function (g, w, h) { paint(g, w, h, spec, HEX[spec.bg], initialsInk(spec), 3); });
  };
  /* the civ banner: the herald's coat of arms on the civ colours; automatic */
  var ARMS_SRC = { sco: 'img/herald_scotland.png', eng: 'img/herald_england.png', fra: 'img/herald_france.png', spa: 'img/herald_spain.png', hre: 'img/herald_hre.png', por: 'img/herald_portugal.png', ita: 'img/herald_italy.png' }, armsIm = {};
  function arms(civ) {
    if (!armsIm[civ]) { var im = new Image(); im.onload = function () { cache = {}; if (open) draw(); }; im.src = ARMS_SRC[civ] || ARMS_SRC.sco; armsIm[civ] = im; } return armsIm[civ];
  }
  function civHex() { try { return (typeof TEAMC !== 'undefined' && TEAMC[0] && TEAMC[0].m) || '#2056a8'; } catch (_) { return '#2056a8'; } }
  B.civSpec = function () { return { shape: 'swallowtail', trim: 'gold', civ: civNow(), hex: civHex() }; };
  B.renderCiv = function (W, H, dpr) {
    dpr = dpr || 1; var sp = B.civSpec(), im = arms(sp.civ), ok = im.complete && im.naturalWidth > 0;
    return canvasFor('civ' + [sp.civ, sp.hex, W, H, dpr, ok ? 1 : 0].join('|'), W * dpr, H * dpr, function (g, w, h) {
      paint(g, w, h, sp, sp.hex, function (g2, x0, y0, cw, ch) {
        if (!ok) return; var bw = cw * 0.78, bh = ch * 0.66, k = Math.min(bw / im.naturalWidth, bh / im.naturalHeight), iw = im.naturalWidth * k, ih = im.naturalHeight * k;
        g2.drawImage(im, x0 + (cw - iw) / 2, y0 + ch * 0.07 + (bh - ih) / 2, iw, ih);
      }, 3);
    });
  };
  B.dataUrl = function (W, H) { try { return B.render(W, H, null, 2).toDataURL(); } catch (_) { return ''; } };

  /* ---- the small pennant on your buildings (roam and skirmish): painted once, then only drawImage ---- */
  var PW = 16, PH = 12;
  function spriteNow() {
    loadFont(); if (sprite) return sprite; var spec = B.get();
    var c = doc.createElement('canvas'); c.width = PW * 4; c.height = PH * 4; var g = c.getContext('2d'), hex = HEX[spec.bg];
    g.save(); g.scale(4, 4);
    /* a flag, not a hanging banner: cloth with the shape, trim and the first letter of the initials only when the glyph is big enough to read (else colour and trim alone) */
    g.fillStyle = hex; g.strokeStyle = TRIM_HEX[spec.trim] || 'rgba(0,0,0,.35)'; g.lineWidth = spec.trim === 'none' ? 0.7 : 1.3; g.lineJoin = 'miter';
    g.beginPath();
    if (spec.shape === 'pennant') { g.moveTo(0.6, 0.6); g.lineTo(PW - 0.6, PH / 2); g.lineTo(0.6, PH - 0.6); }
    else if (spec.shape === 'rectangle') { g.rect(0.6, 0.6, PW - 1.2, PH - 1.2); }
    else { g.moveTo(0.6, 0.6); g.lineTo(PW - 0.6, 0.6); g.lineTo(PW - 4.2, PH / 2); g.lineTo(PW - 0.6, PH - 0.6); g.lineTo(0.6, PH - 0.6); }
    g.closePath(); g.fill(); g.stroke();
    g.restore();
    var gr = g.createLinearGradient(0, 0, 0, c.height); gr.addColorStop(0, 'rgba(255,255,255,.18)'); gr.addColorStop(1, 'rgba(0,0,0,.22)'); g.globalCompositeOperation = 'source-atop'; g.fillStyle = gr; g.fillRect(0, 0, c.width, c.height); g.globalCompositeOperation = 'source-over';
    if (fontOk && spec.initials) {
      g.font = inkFont(PH * 4 * 0.78); g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = HEX[spec.fg] || CREAM; g.fillText(spec.initials.charAt(0), spec.shape === 'pennant' ? PW * 4 * 0.3 : PW * 4 * 0.42, PH * 4 * 0.54);
    }
    if (fontOk) sprite = c; return c;
  }
  /* drawn by drawBanner() in place of the red team flag; returns true when it drew. (px, py) is the pole's top, wv the game's wave */
  B.drawPennant = function (g, px, py, wv) {
    if (!B.isCustom()) return false; touchHome();
    var s = spriteNow(); g.save(); g.translate(px, py); g.transform(1, (wv || 0) * 0.05, 0, 1, 0, 0); g.drawImage(s, 0, 0, PW, PH); g.restore(); return true;
  };
  var homeDone = '';
  function touchHome() {   /* the minimap home marker: your dye on its rim and your initials in its tooltip */
    try {
      var h = doc.getElementById('mmHome'); if (!h || !B.isCustom()) return; var sp = B.get(), sig = sp.bg + sp.initials; if (homeDone === sig) return; homeDone = sig;
      h.style.borderColor = HEX[sp.bg]; h.style.boxShadow = '0 0 0 1.5px ' + HEX[sp.bg]; h.title = T('Home') + ' · ' + sp.initials; h.setAttribute('aria-label', h.title);
    } catch (_) {}
  }
  B.touchHome = touchHome;
  B.refreshDip = function () { try { if (root.PE_DIPLO && PE_DIPLO.refresh) PE_DIPLO.refresh(); } catch (_) {} };

  /* ---- the BANNER card ---- */
  var ov = null, open = false, work = null, pvC, civC, ini, errEl;
  function css() {
    if (doc.getElementById('banCss')) return; var s = doc.createElement('style'); s.id = 'banCss';
    s.textContent = '#banOv{position:absolute;inset:0;display:none;align-items:center;justify-content:center;background:rgba(6,10,5,.62);z-index:30;font-family:Palatino,Georgia,serif}' +
      '#banCard{box-sizing:border-box;width:min(560px,calc(100% - 20px));max-height:calc(100% - 16px);overflow-y:auto;-webkit-overflow-scrolling:touch;padding:12px 14px;border-radius:14px;background:rgba(14,18,11,.97);border:1px solid #c9a253;box-shadow:0 10px 30px rgba(0,0,0,.6);color:#efe8d6}' +
      '#banCard h3{margin:0 0 8px;font-size:17px;text-align:center;color:#ecd29a;letter-spacing:.04em}#banBody{display:flex;flex-wrap:wrap;gap:12px;justify-content:center;align-items:flex-start}' +
      '#banPrev{display:flex;gap:14px;justify-content:center}#banPrev figure{margin:0;text-align:center}#banPrev canvas{display:block;width:92px;height:132px;margin:0 auto 4px}#banPrev figcaption{font-size:11.5px;color:#bdb59f}' +
      '#banCtl{flex:1 1 230px;min-width:220px;max-width:300px}.banLab{font-size:11.5px;color:#bdb59f;margin:6px 0 3px}' +
      '#banSw{display:grid;grid-template-columns:repeat(6,1fr);gap:6px}#banSw button{height:30px;padding:0;border-radius:7px;border:2px solid rgba(255,255,255,.35);cursor:pointer;touch-action:manipulation}#banSw button.on{border-color:#fff;box-shadow:0 0 0 2px #c9a253}' +
      '#banIni{box-sizing:border-box;width:100%;height:38px;font:700 20px/1 Palatino,Georgia,serif;letter-spacing:.2em;text-align:center;text-transform:uppercase;color:#fff3d0;background:rgba(255,255,255,.07);border:1px solid #c9a253;border-radius:8px;-webkit-appearance:none}' +
      '.banSeg{display:flex;border:1px solid #c9a253;border-radius:8px;overflow:hidden}.banSeg button{flex:1;height:32px;margin:0;padding:0 2px;font:700 11.5px/1 Palatino,Georgia,serif;color:#e6dcc0;background:rgba(255,255,255,.04);border:0;border-left:1px solid rgba(201,162,83,.4);cursor:pointer;touch-action:manipulation}' +
      '.banSeg button:first-child{border-left:0}.banSeg button.on{background:#6b5a34;color:#fff}#banErr{min-height:15px;margin-top:4px;font-size:11.5px;color:#e88a7d;text-align:center}' +
      '#banAct{display:flex;gap:8px;margin-top:6px}#banAct button{flex:1;height:38px;border-radius:9px;font:700 14px/1 Palatino,Georgia,serif;cursor:pointer;touch-action:manipulation;border:1px solid #c9a253;color:#fff3d0;background:rgba(255,255,255,.06)}#banAct #banSave{background:#6b5a34}';
    doc.head.appendChild(s);
  }
  function seg(id, items, key) { return '<div class="banSeg" id="' + id + '" role="group">' + items.map(function (it) { return '<button type="button" data-v="' + it[0] + '" aria-pressed="false">' + esc(T(it[1])) + '</button>'; }).join('') + '</div>'; }
  function build() {
    if (ov) return; css();
    ov = doc.createElement('div'); ov.id = 'banOv'; ov.setAttribute('role', 'dialog'); ov.setAttribute('aria-label', T('Banner'));
    ov.innerHTML = '<div id="banCard"><h3>' + esc(T('Banner')) + '</h3><div id="banBody"><div id="banPrev"><figure><canvas id="banCiv" width="184" height="264"></canvas><figcaption>' + esc(T('Civ banner')) + '</figcaption></figure>' +
      '<figure><canvas id="banMine" width="184" height="264"></canvas><figcaption>' + esc(T('Your banner')) + '</figcaption></figure></div>' +
      '<div id="banCtl"><div class="banLab">' + esc(T('Colour')) + '</div><div id="banSw">' + COLOURS.map(function (c) { return '<button type="button" data-c="' + c.id + '" style="background:' + c.hex + '" title="' + esc(T(c.id.charAt(0).toUpperCase() + c.id.slice(1))) + '" aria-label="' + esc(T(c.id.charAt(0).toUpperCase() + c.id.slice(1))) + '" aria-pressed="false"></button>'; }).join('') + '</div>' +
      '<div class="banLab">' + esc(T('Initials')) + '</div><input id="banIni" type="text" inputmode="text" maxlength="3" autocomplete="off" autocapitalize="characters" spellcheck="false" aria-label="' + esc(T('Initials')) + '">' +
      '<div class="banLab">' + esc(T('Shape')) + '</div>' + seg('banShape', [['swallowtail', 'Swallowtail'], ['rectangle', 'Rectangle'], ['pennant', 'Pennant']]) +
      '<div class="banLab">' + esc(T('Trim')) + '</div>' + seg('banTrim', [['none', 'None'], ['gold', 'Gold'], ['silver', 'Silver']]) +
      '<div id="banErr" role="alert"></div><div id="banAct"><button type="button" id="banSave">' + esc(T('Save')) + '</button><button type="button" id="banClose">' + esc(T('Close')) + '</button></div></div></div></div>';
    ((doc.getElementById('pauseOv') || {}).parentNode || doc.body).appendChild(ov);
    pvC = ov.querySelector('#banMine'); civC = ov.querySelector('#banCiv'); ini = ov.querySelector('#banIni'); errEl = ov.querySelector('#banErr');
    ['pointerdown', 'mousedown', 'touchstart', 'click'].forEach(function (n) { ov.addEventListener(n, function (e) { e.stopPropagation(); }); });
    ov.addEventListener('click', function (e) { if (e.target === ov) B.close(); });
    ov.querySelector('#banSw').addEventListener('click', function (e) { var b = e.target.closest('button[data-c]'); if (!b) return; var autoInk = work.fg === B.inkFor(work.bg); work.bg = b.getAttribute('data-c'); if (autoInk) work.fg = B.inkFor(work.bg); draw(); });
    ov.querySelector('#banShape').addEventListener('click', function (e) { var b = e.target.closest('button[data-v]'); if (b) { work.shape = b.getAttribute('data-v'); draw(); } });
    ov.querySelector('#banTrim').addEventListener('click', function (e) { var b = e.target.closest('button[data-v]'); if (b) { work.trim = b.getAttribute('data-v'); draw(); } });
    ini.addEventListener('input', function () { var c = cleanInitials(ini.value); if (ini.value !== c) ini.value = c; work.initials = c; draw(); });
    ov.querySelector('#banSave').addEventListener('click', function () { var r = B.set(work); if (!r.ok) { err(); return; } errEl.style.color = '#9fe08a'; errEl.textContent = '✓ ' + T('Saved'); setTimeout(function () { if (errEl && errEl.textContent.charAt(0) === '✓') errEl.textContent = ''; }, 1600); });
    ov.querySelector('#banClose').addEventListener('click', function () { B.close(); });
    doc.addEventListener('keydown', function (e) { if (!open) return; e.stopPropagation(); if (e.key === 'Escape' || e.key === 'Esc') { B.close(); e.preventDefault(); } }, true);
    doc.addEventListener('keyup', function (e) { if (open) e.stopPropagation(); }, true);
  }
  function err() { errEl.style.color = '#e88a7d'; errEl.textContent = work.initials ? T('Please choose other initials.') : T('Type 1 to 3 letters.'); }
  function paintTo(cv, src) { var g = cv.getContext('2d'); g.clearRect(0, 0, cv.width, cv.height); g.drawImage(src, 0, 0, cv.width, cv.height); }
  function draw() {
    if (!ov) return;
    paintTo(civC, B.renderCiv(92, 132, 2)); paintTo(pvC, B.render(92, 132, work, 2));
    [].forEach.call(ov.querySelectorAll('#banSw button'), function (b) { var on = b.getAttribute('data-c') === work.bg; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
    [['banShape', 'shape'], ['banTrim', 'trim']].forEach(function (p) { [].forEach.call(ov.querySelectorAll('#' + p[0] + ' button'), function (b) { var on = b.getAttribute('data-v') === work[p[1]]; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); }); });
    errEl.style.color = '#e88a7d'; errEl.textContent = work.initials && !bannerInitialsOk(work.initials) ? T('Please choose other initials.') : '';
  }
  B.open = function () {
    build(); work = B.get(); ini.value = work.initials; ov.style.display = 'flex'; open = true; loadFont(); B.onFont(function () { if (open) draw(); }); draw();
  };
  B.close = function () { if (ov) ov.style.display = 'none'; open = false; };
  B.isOpen = function () { return open; };
  B.work = function () { return work && Object.assign({}, work); };

  function wire() {
    var b = doc.getElementById('pmBanner'); if (b && !b._ban) { b._ban = 1; b.addEventListener('click', function (e) { e.stopPropagation(); B.open(); }); }
    loadFont();
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', wire); else wire();
  root.PE_BANNER = B;
})(typeof window !== 'undefined' ? window : globalThis);
