/* Recruit Your Army: the referral screen, the invite button and the match reporting. Docs: docs/RETENTION_PLAN.md section 5 and 6, docs/REFERRAL_SETUP.md.
 *
 * Everything here is behind the remote flag `referral_ui` (and `referral_promo_card` for the one-time card). With the flag off nothing is
 * drawn and nothing is requested: the file only wraps PET.ev (no network) and counts finished matches locally.
 * The client NEVER decides a recruit, a reward or progress: "N / 5 recruited" is shown only from a server answer, and offline the
 * screen says "Connect to see your recruits". Nothing is sent to the referral server until the player opens the Recruit screen
 * and presses Continue on the notice (or enters a code).
 *
 * Install id and token (issued by the server, NOT the telemetry id) live in localStorage for now:
 * TODO native shells: move {iid, token} to Keychain (iOS) / Keystore-backed preferences (Android) through a secureGet/secureSet bridge.
 *
 * Contracts for native shells and the Phase 1 loader (nothing native is changed by this file):
 *   window.PE_REFERRAL_API        optional: base URL of the play Worker (tests point it at a mock)
 *   window.PE_REFERRAL_CATALOG    optional: {rewardId:{title:{en,es}}}. Ships EMPTY: no reward is shown or promised until the owner adds one.
 *   window.PE_FLAGS_LOCAL         optional: {referral_ui:true} local default / test override; remote config (window.PE_RC) wins when it answers
 *   window.OE_LAUNCH_REF = 'CODE' or a 'oe-launch-ref' event with detail = 'CODE' (universal link, app link or Play Install Referrer handoff)
 *   PE_REFERRAL.redeemReward(id)  extension point: records the claim on the server and fires 'pe-reward-unlocked' (Apple offer codes come later)
 */
(function () {
  'use strict';
  const DEFAULT_API = 'https://medieval-ages-play.iamrapidrocket.workers.dev';
  const ALPHABET = 'ABCDEFGHJKMNPQRSTVWXYZ23456789';
  const DEFAULT_FLAGS = { referral_ui: false, referral_promo_card: false };
  const $ = (id) => document.getElementById(id);
  const lsg = (k) => { try { return localStorage.getItem(k); } catch (_) { return null; } };
  const lss = (k, v) => { try { localStorage.setItem(k, v); } catch (_) { /* storage blocked: the feature simply stays quiet */ } };
  const T = (s, ...a) => (typeof tr === 'function' ? tr(s, ...a) : s.replace(/\{(\d)\}/g, (m, i) => (a[i] !== undefined ? a[i] : m)));

  /* ---------- Spanish ---------- */
  window.ES = Object.assign(window.ES || {}, {
    'Recruit Your Army': 'Recluta a tu ejército', 'Recruit': 'Reclutar',
    'Invite friends': 'Invitar amigos', 'Copy link': 'Copiar enlace', 'Copied': 'Copiado', 'Not now': 'Ahora no', 'Continue': 'Continuar', 'Close': 'Cerrar',
    '{0} / {1} recruited': '{0} / {1} reclutados', 'Your invite code': 'Tu código de invitación',
    'A friend counts as a recruit once they install the game, enter your code and finish a battle.': 'Un amigo cuenta como recluta cuando instala el juego, escribe tu código y termina una batalla.',
    'Have a friend\'s code?': '¿Tienes el código de un amigo?', 'Enter code': 'Escribe el código', 'Use code': 'Usar código',
    'Connect to see your recruits': 'Conéctate para ver tus reclutas', 'Connecting...': 'Conectando...', 'Try again': 'Intentar de nuevo',
    'Recruiting is not open yet.': 'El reclutamiento aún no está abierto.',
    'Recruiting works in the mobile app. You can still share the game.': 'El reclutamiento funciona en la aplicación móvil. Aun así puedes compartir el juego.',
    '{0} under review': '{0} en revisión', 'Reward unlocked': 'Recompensa desbloqueada', 'Claim': 'Reclamar', 'Reward': 'Recompensa',
    'Join me in Medieval Ages, a medieval strategy game. Use my code {0}.': 'Únete a mí en Medieval Ages, un juego de estrategia medieval. Usa mi código {0}.',
    'Link copied': 'Enlace copiado', 'Copy this link': 'Copia este enlace',
    'This creates an anonymous invite ID on our server and sends your invite code, app version and platform. No name or email.': 'Esto crea un identificador de invitación anónimo en nuestro servidor y envía tu código de invitación, la versión de la aplicación y la plataforma. Sin nombre ni correo.',
    'A friend invited you. Enter their code below.': 'Un amigo te invitó. Escribe su código abajo.',
    'Done. Finish a full battle and it counts for your friend.': 'Listo. Termina una batalla completa y cuenta para tu amigo.',
    'That code does not look right.': 'Ese código no parece correcto.', 'We could not find that code.': 'No encontramos ese código.',
    'You already used an invite code.': 'Ya usaste un código de invitación.', 'That is your own code.': 'Ese es tu propio código.',
    'Invite codes only work in your first days.': 'Los códigos solo funcionan en tus primeros días.',
    'Invite codes only work before your first battle.': 'Los códigos solo funcionan antes de tu primera batalla.',
    'Too many tries. Please wait a little.': 'Demasiados intentos. Espera un poco.', 'Something went wrong. Try again.': 'Algo salió mal. Intenta de nuevo.',
    'Invite 5 friends and unlock {0}.': 'Invita a 5 amigos y desbloquea {0}.', 'Invite friends who play Medieval Ages.': 'Invita a amigos que jueguen Medieval Ages.',
    'Invite': 'Invitar',
  });

  /* ---------- flags ---------- */
  function flag(name) {
    try {
      const rc = window.PE_RC || window.PE_REMOTE_CONFIG;                 // Phase 1 loader (ios/WebGame/remoteconfig.js), whichever shape it exposes
      if (rc) {
        if (typeof rc.flag === 'function') { const v = rc.flag(name); if (v !== undefined && v !== null) return !!v; }
        if (typeof rc.get === 'function') { const v = rc.get(name); if (v !== undefined && v !== null) return !!v; }
        if (rc.config && name in rc.config) return !!rc.config[name];
        if (name in rc && typeof rc[name] === 'boolean') return rc[name];
      }
      if (window.PE_FLAGS_LOCAL && name in window.PE_FLAGS_LOCAL) return !!window.PE_FLAGS_LOCAL[name];
    } catch (_) { /* fall through to the defaults, which are OFF */ }
    return DEFAULT_FLAGS[name] === true;
  }

  const plat = () => (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.oelog ? 'ios' : /Android/i.test(navigator.userAgent) ? 'android' : 'web');
  const api = () => String(window.PE_NOTEL ? PE_NOTEL.url(DEFAULT_API, window.PE_REFERRAL_API) : (window.PE_REFERRAL_API || DEFAULT_API)).replace(/\/+$/, '');   /* '' under PE_NOTEL: http() then reports offline and nothing is sent (notel.js) */
  const ev = (e, p) => { try { if (typeof PET !== 'undefined' && PET.ev) PET.ev(e, p || {}); } catch (_) { /* telemetry never breaks the screen */ } };
  const catalog = () => Object.assign({}, window.PE_REFERRAL_CATALOG || {});
  const catTitle = (id) => { const c = catalog()[id]; if (!c) return ''; const t = c.title; return t && typeof t === 'object' ? (typeof LANG !== 'undefined' && LANG === 'es' && t.es) || t.en || '' : String(t || ''); };

  /* ---------- credentials (server-issued; see TODO above) ---------- */
  const cred = () => { try { const c = JSON.parse(lsg('pe_ref_cred') || 'null'); return c && /^[0-9a-f]{32}$/.test(c.iid) && /^[0-9a-f]{64}$/.test(c.token) ? c : null; } catch (_) { return null; } };

  async function http(method, path, body, auth) {
    const ctl = typeof AbortController === 'function' ? new AbortController() : null;
    const tm = ctl ? setTimeout(() => ctl.abort(), 9000) : 0;
    try {
      if (!api()) return { offline: true };   /* PE_NOTEL: no request at all */
      const h = { 'content-type': 'application/json' };
      if (auth) h.authorization = 'Bearer ' + auth.iid + '.' + auth.token;
      const r = await fetch(api() + path, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body), signal: ctl ? ctl.signal : undefined });
      let j = null; try { j = await r.json(); } catch (_) { /* empty body */ }
      return { ok: r.ok, status: r.status, j: j || {} };
    } catch (_) { return { offline: true }; } finally { if (tm) clearTimeout(tm); }
  }
  async function ensureCred() {
    let c = cred(); if (c) return c;
    if (plat() === 'web') return null;                                       // web installs never count: no id is created
    const first = parseInt(lsg('pe_first'), 10);
    const r = await http('POST', '/v1/install/register', { plat: plat(), ver: String(window.OE_VERSION || ''), age_days: first ? Math.floor((Date.now() - first) / 864e5) : undefined });
    if (!r.ok || !r.j.iid) return r.offline ? 'offline' : r.j && r.j.error === 'disabled' ? 'disabled' : null;
    lss('pe_ref_cred', JSON.stringify({ iid: r.j.iid, token: r.j.token })); return cred();
  }
  async function authed(method, path, body) {
    const c = await ensureCred();
    if (c === 'offline') return { offline: true };
    if (c === 'disabled') return { ok: false, status: 403, j: { error: 'disabled' } };
    if (!c) return { ok: false, status: 0, j: { error: 'no_id' } };
    return http(method, path, body, c);
  }

  /* ---------- deep links: ?ref=CODE, /invite/CODE, launch args from the native shell ---------- */
  const cleanCode = (c) => { c = String(c || '').toUpperCase().replace(/[\s-]/g, ''); return c.length === 8 && [...c].every((x) => ALPHABET.includes(x)) ? c : null; };
  function parseRef() {
    let c = null;
    try { c = new URLSearchParams(location.search).get('ref'); } catch (_) { /* old webview */ }
    if (!c) { const h = String(location.hash).match(/[#&]ref=([A-Za-z0-9]{8})(?:&|$)/); if (h) c = h[1]; }
    if (!c) { const m = String(location.pathname).match(/\/invite\/([A-Za-z0-9]{8})\/?$/); if (m) c = m[1]; }
    if (!c) c = window.OE_LAUNCH_REF;
    return cleanCode(c);
  }
  function takeLaunchRef(c) { c = cleanCode(c); if (c && !lsg('pe_ref_used')) lss('pe_ref_pending', c); }

  /* ---------- match reporting: only for players already in the programme (they opened the Recruit screen or entered a code) ---------- */
  let cur = null;                                                             // {nonce, t0} of the running match, in memory only
  async function matchStart(mode) {
    cur = null;
    if (!flag('referral_ui') || !cred()) return;
    const t0 = Date.now(); const r = await authed('POST', '/v1/match/start', { mode });
    if (r.ok && r.j.nonce) cur = { nonce: r.j.nonce, t0 };
  }
  async function matchEnd(result) {
    const m = cur; cur = null;
    if (!m || !flag('referral_ui') || !cred()) return;
    await authed('POST', '/v1/match/complete', { nonce: m.nonce, result, secs: Math.round((Date.now() - m.t0) / 1000) });
  }
  const matches = () => parseInt(lsg('pe_ref_matches'), 10) || 0;
  function wrapPET() {
    if (typeof PET === 'undefined' || !PET.ev || PET.__ref) return;
    const orig = PET.ev; PET.__ref = true;
    PET.ev = function (e, p) {
      try {
        p = p || {};
        if (e === 'start' && !p.tut) matchStart('skirmish');
        else if (e === 'camp_start') matchStart('campaign');
        else if (e === 'end') { lss('pe_ref_matches', String(matches() + 1)); matchEnd(p.r ? 'resign' : p.win ? 'win' : 'loss'); }
        else if (e === 'camp_end') { lss('pe_ref_matches', String(matches() + 1)); matchEnd(p.win ? 'win' : 'loss'); }
      } catch (_) { /* never break the game's own telemetry */ }
      return orig.apply(this, arguments);
    };
  }

  /* ---------- UI ---------- */
  const CSS = `
#rcBtn{position:fixed;top:calc(10px + env(safe-area-inset-top));right:calc(12px + env(safe-area-inset-right));z-index:12;width:44px;height:44px;border-radius:50%;border:1.5px solid #e3c27a;background:radial-gradient(circle at 35% 30%,#7a5f24,#3b2c0d);color:#fff;display:none;align-items:center;justify-content:center;cursor:pointer;touch-action:manipulation;box-shadow:0 3px 10px rgba(0,0,0,.55);padding:0;font-family:inherit}
#rcBtn svg{width:24px;height:24px}
#rcBtn i{position:absolute;top:-5px;right:-8px;min-width:22px;padding:1px 4px;border-radius:9px;background:#b0302a;border:1px solid #f2e4c6;font:700 11px/16px inherit;font-style:normal;text-align:center}
#rcBtn i:empty{display:none}
#rcOv{position:fixed;inset:0;z-index:62;display:none;align-items:center;justify-content:center;background:rgba(6,10,5,.62)}
#rcCard{width:min(430px,92vw);max-height:94vh;overflow:auto;padding:14px 16px 12px;border-radius:14px;background:rgba(14,18,11,.97);border:1px solid rgba(255,255,255,.18);box-shadow:0 10px 30px rgba(0,0,0,.6);color:#efe8d6;text-align:center;font-family:inherit}
#rcCard p{margin:4px 0 8px;font-size:13px;color:#d9d1bd;line-height:1.35}
#rcCard .rcProg{font-size:18px;font-weight:800;color:#e3c27a;margin:6px 0 4px}
#rcShields{display:flex;justify-content:center;gap:7px;margin:2px 0 8px}
#rcShields b{width:22px;height:26px;background:rgba(255,255,255,.12);clip-path:polygon(0 0,100% 0,100% 55%,50% 100%,0 55%)}#rcShields b.on{background:#e3c27a}
#rcCode{font:800 26px/1.1 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.2em;color:#fff;margin:2px 0;user-select:all}
#rcCard input{box-sizing:border-box;width:100%;padding:10px;border-radius:8px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.07);color:#efe8d6;font:16px inherit;font-family:inherit;text-transform:uppercase;letter-spacing:.12em;text-align:center}
#rcCard .rcRow{display:flex;gap:8px;margin-top:8px}#rcCard .rcRow .pmBtn{margin:0;flex:1}
#rcCard .rcMsg{min-height:1em;color:#e9c98a}#rcCard .rcMsg.err{color:#e9a08a}
#rcCard .rcNote{font-size:12px;color:#b9b19b}
#rcPromo{position:fixed;left:50%;bottom:calc(14px + env(safe-area-inset-bottom));transform:translateX(-50%);z-index:12;width:min(420px,90vw);display:none;padding:10px 12px;border-radius:12px;background:rgba(14,18,11,.96);border:1px solid #e3c27a;color:#efe8d6;box-shadow:0 8px 24px rgba(0,0,0,.6);text-align:center;font-family:inherit}
#rcPromo p{margin:0 0 8px;font-size:14px;line-height:1.3}
#rcPromo .rcRow{display:flex;gap:8px}#rcPromo .rcRow .pmBtn{margin:0;flex:1;padding:9px 10px}
#rcToast{position:fixed;left:50%;top:calc(14px + env(safe-area-inset-top));transform:translateX(-50%);z-index:70;padding:8px 14px;border-radius:10px;background:rgba(14,18,11,.97);border:1px solid #e3c27a;color:#efe8d6;font-size:14px;display:none}
@media (max-height:520px){#rcCard{padding:8px 12px}#rcCard p{margin:2px 0 4px;font-size:12px}#rcCode{font-size:22px}#rcCard .rcProg{font-size:16px;margin:2px 0}#rcShields{margin:0 0 4px}}`;
  const ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 2.5v19" stroke="#f2e4c6" stroke-width="2" stroke-linecap="round"/><path d="M6 4h13l-3.2 4.2L19 12.4H6z" fill="#e3c27a" stroke="#1b140d" stroke-width="1" stroke-linejoin="round"/></svg>';

  let built = false, state = { phase: 'idle' }, badge = '', src = 'menu', hidden = false;
  const el = (tag, id, html, parent) => { const e = document.createElement(tag); if (id) e.id = id; if (html !== undefined) e.innerHTML = html; (parent || document.body).appendChild(e); return e; };

  function build() {
    if (built) return; built = true;
    const st = document.createElement('style'); st.id = 'rcCss'; st.textContent = CSS; document.head.appendChild(st);
    const b = el('button', 'rcBtn', ICON + '<i></i>'); b.setAttribute('aria-label', T('Recruit Your Army'));
    b.addEventListener('click', () => { ev('invite_button_tapped', { st: 'menu' }); open('menu'); });
    const ov = el('div', 'rcOv', '<div id="rcCard" role="dialog" aria-label="' + T('Recruit Your Army') + '"></div>');
    ov.addEventListener('click', (e) => { if (e.target === ov) close(); });
    const pr = el('div', 'rcPromo', '<p></p><div class="rcRow"><button class="pmBtn" id="rcPromoNo"></button><button class="pmBtn" id="rcPromoGo"></button></div>');
    $('rcPromoNo').addEventListener('click', () => { promoDone('dismiss'); });
    $('rcPromoGo').addEventListener('click', () => { promoDone('invite'); ev('invite_button_tapped', { st: 'promo' }); open('promo'); });
    el('div', 'rcToast', '');
    // settings (pause menu) rows
    const lang = $('pmLang');
    if (lang && lang.parentNode && !$('pmRecruit')) {
      const r1 = document.createElement('button'); r1.className = 'pmBtn'; r1.id = 'pmRecruit'; r1.textContent = T('Recruit Your Army');
      r1.addEventListener('click', () => { ev('invite_button_tapped', { st: 'settings' }); open('settings'); });
      lang.parentNode.insertBefore(r1, lang);
      const r2 = document.createElement('button'); r2.className = 'pmBtn'; r2.id = 'pmRecruitCode'; r2.textContent = T('Have a friend\'s code?');
      r2.addEventListener('click', () => { open('settings', true); });
      lang.parentNode.insertBefore(r2, lang);
    }
  }
  function toast(msg) { const t = $('rcToast'); if (!t) return; t.textContent = msg; t.style.display = 'block'; clearTimeout(toast.t); toast.t = setTimeout(() => { t.style.display = 'none'; }, 2400); }

  /* the button is visible on the title screen (main menu, not the skirmish setup) */
  function syncButton() {
    const b = $('rcBtn'); if (!b) return;
    const so = $('startOv'), mm = $('mainMenu');
    const onTitle = so && getComputedStyle(so).display !== 'none' && mm && mm.style.display !== 'none';
    const on = onTitle && !hidden && flag('referral_ui');
    b.style.display = on ? 'flex' : 'none';
    const dot = lsg('pe_ref_pending') && !lsg('pe_ref_used') ? '!' : badge;
    b.querySelector('i').textContent = dot;
    const pm = $('pmRecruit'), pc = $('pmRecruitCode');
    if (pm) pm.style.display = flag('referral_ui') && !hidden ? '' : 'none';
    if (pc) pc.style.display = flag('referral_ui') && !hidden && plat() !== 'web' ? '' : 'none';
    maybePromo();
  }

  /* ---------- the Recruit screen ---------- */
  const card = () => $('rcCard');
  const msg = (t, err) => { const m = card() && card().querySelector('.rcMsg'); if (m) { m.textContent = t || ''; m.className = 'rcMsg' + (err ? ' err' : ''); } };
  function open(from, focusCode) {
    if (!flag('referral_ui')) return;
    src = from; build(); $('rcOv').style.display = 'flex';
    if (plat() === 'web') { state = { phase: 'web' }; return render(); }
    if (!cred() && !lsg('pe_ref_consent')) { state = { phase: 'notice', focusCode }; return render(); }
    refresh(focusCode);
  }
  function close() { const o = $('rcOv'); if (o) o.style.display = 'none'; }
  async function refresh(focusCode) {
    state = { phase: 'loading', focusCode }; render();
    const r = await authed('GET', '/v1/referral/me');
    if (r.offline) { state = { phase: 'offline', focusCode }; return render(); }
    if (r.j && r.j.error === 'disabled') { hidden = true; syncButton(); close(); return; }
    if (r.status === 401) { try { localStorage.removeItem('pe_ref_cred'); } catch (_) { /* gone */ } state = { phase: 'error', focusCode }; return render(); }
    if (!r.ok) { state = { phase: 'error', focusCode }; return render(); }
    const d = r.j; state = { phase: 'ready', d, focusCode };
    badge = d.eligible ? d.recruited + '/' + (d.required || 5) : '';
    const seen = parseInt(lsg('pe_ref_seen'), 10) || 0;
    if (d.recruited > seen) { for (let i = seen; i < d.recruited; i++) ev('referral_verified'); lss('pe_ref_seen', String(d.recruited)); }
    for (const rw of d.rewards || []) {
      const k = 'pe_ref_rw_' + rw.reward_id;
      if ((rw.state === 'ready' || rw.state === 'claimed') && !lsg(k)) { lss(k, '1'); if (catalog()[rw.reward_id]) ev('dlc_reward_earned', { st: rw.reward_id }); }
    }
    render(); syncButton();
  }
  function render() {
    const c = card(); if (!c) return;
    const d = state.d || {}, req = d.required || 5, n = d.recruited || 0;
    const showCode = (matches() >= 1 || src === 'settings' || (lsg('pe_ref_pending') && !lsg('pe_ref_used'))) && plat() !== 'web' && !lsg('pe_ref_used');
    let h = '<div class="pmTitle">' + T('Recruit Your Army') + '</div>';
    if (state.phase === 'notice') {
      h += '<p>' + T('This creates an anonymous invite ID on our server and sends your invite code, app version and platform. No name or email.') + '</p><div class="rcRow"><button class="pmBtn" id="rcNo">' + T('Not now') + '</button><button class="pmBtn" id="rcYes">' + T('Continue') + '</button></div>';
    } else if (state.phase === 'loading') {
      h += '<p>' + T('Connecting...') + '</p>';
    } else if (state.phase === 'offline' || state.phase === 'error') {
      h += '<p>' + T(state.phase === 'offline' ? 'Connect to see your recruits' : 'Something went wrong. Try again.') + '</p><div class="rcRow"><button class="pmBtn" id="rcRetry">' + T('Try again') + '</button><button class="pmBtn" id="rcCloseB">' + T('Close') + '</button></div>';
    } else if (state.phase === 'web') {
      h += '<p>' + T('Recruiting works in the mobile app. You can still share the game.') + '</p><div class="rcRow"><button class="pmBtn" id="rcShare">' + T('Invite friends') + '</button><button class="pmBtn" id="rcCloseB">' + T('Close') + '</button></div>';
    } else if (state.phase === 'ready') {
      if (!d.eligible) h += '<p>' + T('Recruiting works in the mobile app. You can still share the game.') + '</p>';
      else {
        h += '<p>' + T('A friend counts as a recruit once they install the game, enter your code and finish a battle.') + '</p>';
        h += '<div class="rcProg" id="rcProg">' + T('{0} / {1} recruited', n, req) + '</div><div id="rcShields">' + Array.from({ length: req }, (_, i) => '<b class="' + (i < n ? 'on' : '') + '"></b>').join('') + '</div>';
        if (d.under_review) h += '<p class="rcNote">' + T('{0} under review', d.under_review) + '</p>';
        for (const rw of d.rewards || []) {
          const t = catTitle(rw.reward_id); if (!t) continue;                    // the catalog ships empty: no reward line, no promise
          h += '<p>' + T('Reward') + ': <b class="rcRw" data-id="' + String(rw.reward_id).replace(/[^a-z0-9_]/g, '') + '"></b></p>';
          if (rw.state === 'ready') h += '<button class="pmBtn" id="rcClaim" data-id="' + String(rw.reward_id).replace(/[^a-z0-9_]/g, '') + '">' + T('Claim') + '</button>';
          else if (rw.state === 'claimed') h += '<p>' + T('Reward unlocked') + '</p>';
        }
        h += '<div class="rcNote">' + T('Your invite code') + '</div><div id="rcCode"></div>';
        h += '<div class="rcRow"><button class="pmBtn" id="rcShare">' + T('Invite friends') + '</button><button class="pmBtn" id="rcCopy">' + T('Copy link') + '</button></div>';
      }
      if (showCode || state.focusCode) h += '<p style="margin-top:10px">' + T('Have a friend\'s code?') + '</p>' + (lsg('pe_ref_pending') ? '<p class="rcNote">' + T('A friend invited you. Enter their code below.') + '</p>' : '') + '<input id="rcIn" maxlength="12" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="' + T('Enter code') + '"><div class="rcRow"><button class="pmBtn" id="rcUse">' + T('Use code') + '</button></div>';
      h += '<div class="rcMsg"></div><div class="rcRow"><button class="pmBtn" id="rcCloseB">' + T('Close') + '</button></div>';
    }
    c.innerHTML = h;
    const set = (id, fn) => { const b = $(id); if (b) b.addEventListener('click', fn); };
    set('rcCloseB', close); set('rcNo', close);
    set('rcYes', () => { lss('pe_ref_consent', '1'); refresh(state.focusCode); });
    set('rcRetry', () => open(src, state.focusCode));
    set('rcShare', () => share()); set('rcCopy', () => copyLink());
    set('rcUse', useCode); set('rcClaim', () => redeemReward($('rcClaim').dataset.id));
    if (d.code && $('rcCode')) $('rcCode').textContent = d.code;
    c.querySelectorAll('.rcRw').forEach((b) => { b.textContent = catTitle(b.dataset.id); });
    const inp = $('rcIn'); if (inp) { const p = lsg('pe_ref_pending'); if (p && !lsg('pe_ref_used')) inp.value = p; if (state.focusCode) { try { inp.focus(); } catch (_) { /* ok */ } } }
  }

  /* share: native sheet (navigator.share: Safari, WKWebView, Android WebView where available), else copy */
  const inviteLink = () => (state.d && state.d.link) || 'https://medieval-ages.pages.dev/';
  const inviteText = () => (state.d && state.d.code ? T('Join me in Medieval Ages, a medieval strategy game. Use my code {0}.', state.d.code) : T('Invite friends who play Medieval Ages.'));
  async function copyText(t) {
    try { if (navigator.clipboard && navigator.clipboard.writeText) { await navigator.clipboard.writeText(t); return true; } } catch (_) { /* fall through */ }
    try { const ta = document.createElement('textarea'); ta.value = t; ta.style.cssText = 'position:fixed;opacity:0;top:0'; document.body.appendChild(ta); ta.select(); const ok = document.execCommand('copy'); ta.remove(); if (ok) return true; } catch (_) { /* fall through */ }
    return false;
  }
  async function copyLink() {
    const ok = await copyText(inviteLink());
    if (ok) { ev('referral_link_shared', { st: 'copy' }); toast(T('Link copied')); const b = $('rcCopy'); if (b) b.textContent = T('Copied'); }
    else msg(T('Copy this link') + ': ' + inviteLink());
  }
  async function share() {
    const data = { title: 'Medieval Ages', text: inviteText(), url: inviteLink() };
    if (typeof navigator.share === 'function') {
      try { await navigator.share(data); ev('referral_link_shared', { st: 'share' }); return; }
      catch (e) { if (e && e.name === 'AbortError') return; /* cancelled by the player: nothing shared */ }
    }
    copyLink();
  }

  async function useCode() {
    const inp = $('rcIn'); const code = cleanCode(inp && inp.value);
    if (!code) return msg(T('That code does not look right.'), true);
    msg(T('Connecting...'));
    const r = await authed('POST', '/v1/referral/redeem', { code });
    if (r.offline) return msg(T('Connect to see your recruits'), true);
    if (r.ok) { lss('pe_ref_used', '1'); try { localStorage.removeItem('pe_ref_pending'); } catch (_) { /* ok */ } return refresh().then(() => msg(T('Done. Finish a full battle and it counts for your friend.'))); }
    const e = (r.j && r.j.error) || '';
    const map = { bad_code: 'That code does not look right.', unknown_code: 'We could not find that code.', already_redeemed: 'You already used an invite code.', self_referral: 'That is your own code.', too_old: 'Invite codes only work in your first days.', already_played: 'Invite codes only work before your first battle.', rate_limited: 'Too many tries. Please wait a little.', disabled: 'Recruiting is not open yet.' };
    if (e === 'already_redeemed' || e === 'too_old' || e === 'already_played') lss('pe_ref_used', '1');
    msg(T(map[e] || 'Something went wrong. Try again.'), true);
  }

  /* Extension point. Today: record the claim on the server and say "Reward unlocked", only for rewards that exist in the catalog.
     The catalog ships empty, so nothing is shown or granted. Apple offer-code redemption (StoreKit) is a later step that needs App Store
     Connect; it would run here before the claim is recorded. */
  async function redeemReward(rewardId) {
    rewardId = String(rewardId || '');
    if (!catalog()[rewardId]) return { ok: false, reason: 'not_in_catalog' };
    const r = await authed('POST', '/v1/entitlements/claim', { reward_id: rewardId });
    if (!r.ok) return { ok: false, reason: r.offline ? 'offline' : (r.j && r.j.error) || 'failed' };
    ev('dlc_reward_redeemed', { st: rewardId });
    toast(T('Reward unlocked'));
    try { window.dispatchEvent(new CustomEvent('pe-reward-unlocked', { detail: { reward_id: rewardId, item_id: r.j.item_id, kind: r.j.kind } })); } catch (_) { /* old webview */ }
    if ($('rcOv') && $('rcOv').style.display === 'flex') refresh();
    return { ok: true, item_id: r.j.item_id };
  }

  /* ---------- one-time promo card (flag referral_promo_card), after the first completed match, on the title screen, never next to another card ---------- */
  const busy = () => ['fbOv', 'nfOv', 'pauseOv', 'rcOv', 'endOv', 'campOv'].some((id) => { const e = $(id); return e && getComputedStyle(e).display !== 'none'; });
  function maybePromo() {
    if (!flag('referral_ui') || !flag('referral_promo_card') || lsg('pe_ref_promo') || matches() < 1 || hidden) return;
    const so = $('startOv'), mm = $('mainMenu');
    if (!(so && getComputedStyle(so).display !== 'none' && mm && mm.style.display !== 'none') || busy()) return;
    const bt = parseInt(lsg('pe_ref_promo_wait'), 10);
    if (!bt) { lss('pe_ref_promo_wait', String(Date.now())); return; }
    if (Date.now() - bt < 2500) return;                                       // let the result flow finish first
    build(); const p = $('rcPromo'); if (!p || p.style.display === 'block') return;
    const t = (() => { const rw = Object.keys(catalog())[0]; const title = rw ? catTitle(rw) : ''; return title ? T('Invite 5 friends and unlock {0}.', title) : T('Invite friends who play Medieval Ages.'); })();
    p.querySelector('p').textContent = t; $('rcPromoNo').textContent = T('Not now'); $('rcPromoGo').textContent = T('Invite friends');
    p.style.display = 'block'; lss('pe_ref_promo', '1'); ev('promo_shown', { st: 'after_match', x: 'b' });
  }
  function promoDone(act) { const p = $('rcPromo'); if (p) p.style.display = 'none'; ev('promo_dismissed', { st: 'after_match', x: act }); }

  /* ---------- boot ---------- */
  let tm = 0, boots = 0;
  function tick() {
    if (!flag('referral_ui')) { hideAll(); return; }
    build(); const p = parseRef(); if (p) takeLaunchRef(p);
    syncButton();
  }
  function hideAll() { for (const id of ['rcBtn', 'rcOv', 'rcPromo']) { const e = $(id); if (e) e.style.display = 'none'; } const a = $('pmRecruit'), b = $('pmRecruitCode'); if (a) a.style.display = 'none'; if (b) b.style.display = 'none'; }
  function start() {
    wrapPET();
    window.addEventListener('oe-launch-ref', (e) => { if (flag('referral_ui')) takeLaunchRef(e.detail); });
    // the remote config answers a little after load: look again for a while, then settle to a slow check (cheap: no network)
    const loop = () => { tick(); boots++; tm = setTimeout(loop, boots < 20 ? 1000 : 4000); };
    loop();
  }
  window.PE_REFERRAL = { redeemReward, open, refresh: tick, flag, _cleanCode: cleanCode, _parseRef: parseRef };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
