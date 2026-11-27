/* Medieval Ages: multiplayer screens and match glue (PE_MPUI). The Multiplayer card on the main menu, the private-match lobby (Create / Join / civ / Ready / Start),
 * the sync screen, the in-match "waiting / away / reconnecting" banner, the result screen, and the start sequence that joins the relay client (mpnet.js) to the lockstep
 * core (mp.js) and the game. Shown only when `mp_realtime` is on (remote config) or the page is opened with ?mp, AND a relay base URL is configured (mp_base / ?mpbase=).
 * Single-player never calls into this file except through guarded hooks in index.html that are false while PE_MP.on is false. docs/mp/CLIENT.md.
 *
 *   PE_MPUI.enabled()   -> boolean (flag or ?mp, and a relay base)       PE_MPUI.open() / close()     the screen
 *   PE_MPUI.cmd(name, payload, batchKey)   route a player order: PE_MP.cmd when PE_MP.on (coalesced per event), returns true when it was routed
 *   PE_MPUI.resign() / leave()             the pause menu's Resign and Leave
 */
(function (root) {
  'use strict';
  var U = root.PE_MPUI = { st: 'off', mySeat: 0, civ: 'sco', foe: null, lastResult: null };
  var doc = root.document, N = null, ov = null, bar = null, fp = '', roomInfo = null, pollT = 0, resultShown = false, applying = false, wantStart = false;
  function T(s) { return typeof root.tr === 'function' ? root.tr.apply(null, arguments) : s; }
  function $(id) { return doc.getElementById(id); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function G(name) { try { switch (name) { case 'CIV_NAME': return CIV_NAME; case 'setCivs': return setCivs; case 'units': return units; case 'buildings': return buildings; } } catch (_) { } return undefined; }
  U.enabled = function () {
    var on = false; try { on = /[?&#]mp(\b|=)/.test(root.location.search + root.location.hash) || (root.PE_CFG && root.PE_CFG.flag('mp_realtime')); } catch (_) { }
    return !!on && !!(root.PE_MPNET && PE_MPNET.base());
  };
  var PICK = ['sco', 'eng', 'fra', 'spa', 'hre', 'por', 'ita'], ARMS = { sco: 'img/herald_scotland.png', eng: 'img/herald_england.png', fra: 'img/herald_france.png', spa: 'img/herald_spain.png', hre: 'img/herald_hre.png', por: 'img/herald_portugal.png', ita: 'img/herald_italy.png' };
  function civs() { var nm = G('CIV_NAME') || {}, locked = ''; try { locked = root.PE_CFG ? String(root.PE_CFG.get('civ_paid') || '') : ''; } catch (_) { } var lk = locked ? locked.split(',') : []; return PICK.filter(function (c) { return nm[c] && lk.indexOf(c) < 0; }); }

  /* ---------------- styles and markup (the menu's own palette: Palatino, gold on dark parchment) ---------------- */
  function css() {
    if ($('mpCss')) return; var s = doc.createElement('style'); s.id = 'mpCss';
    s.textContent = '#mpOv{position:fixed;inset:0;z-index:9000;display:none;align-items:center;justify-content:center;background:radial-gradient(ellipse at 50% 30%,rgba(40,34,16,.96),rgba(10,12,8,.98));color:#efe8d6;font-family:Palatino,"Palatino Linotype",Georgia,serif;text-align:center;overflow:auto;padding:env(safe-area-inset-top) 16px env(safe-area-inset-bottom)}' +
      '#mpOv .mpBox{width:min(460px,94vw);margin:auto;display:flex;flex-direction:column;align-items:stretch;gap:10px;padding:14px 0}' +
      '#mpOv h2{margin:0;font-size:24px;letter-spacing:.08em;color:#ecd29a}#mpOv p{margin:0;font-size:14px;font-style:italic;color:#d9d1bd;line-height:1.35}' +
      '#mpOv .mpCode{font:800 44px/1 Palatino,Georgia,serif;letter-spacing:.22em;color:#f3dca0;padding:10px 6px;border:1px dashed rgba(227,194,122,.5);border-radius:12px;background:rgba(0,0,0,.35);user-select:all}' +
      '#mpOv .mpIn{font:800 30px/1.2 Palatino,Georgia,serif;letter-spacing:.14em;text-transform:uppercase;text-align:center;color:#f3dca0;background:rgba(0,0,0,.45);border:1px solid rgba(227,194,122,.5);border-radius:12px;padding:10px;width:100%;box-sizing:border-box}' +
      '#mpOv .mpRow{display:flex;gap:8px;flex-wrap:wrap;justify-content:center}#mpOv .mpCivs{display:flex;flex-wrap:wrap;gap:6px;justify-content:center}' +
      '#mpOv .mpCiv{display:flex;align-items:center;gap:8px;padding:6px 10px;border-radius:10px;border:1px solid rgba(227,194,122,.32);background:rgba(10,14,9,.72);color:#efe8d6;font:700 14px Palatino,Georgia,serif;cursor:pointer}' +
      '#mpOv .mpCiv img{width:26px;height:26px;object-fit:contain}#mpOv .mpCiv.on{border-color:#e3c27a;background:linear-gradient(rgba(60,44,14,.82),rgba(18,16,8,.82))}#mpOv .mpCiv[disabled]{opacity:.35}' +
      '#mpOv .mpSt{font-size:15px;color:#e3c27a;min-height:20px}#mpOv .mpErr{color:#ff9a8a}' +
      '#mpOv .bigbtn,#mpOv .mpBtn{font:800 18px Palatino,Georgia,serif;letter-spacing:.06em;color:#241a08;background:linear-gradient(#e8c981,#c99c4f);border:0;border-radius:12px;padding:12px 22px;cursor:pointer;touch-action:manipulation}' +
      '#mpOv .mpBtn.alt{color:#efe8d6;background:rgba(10,14,9,.72);border:1px solid rgba(227,194,122,.4)}#mpOv .bigbtn[disabled],#mpOv .mpBtn[disabled]{opacity:.45}' +
      '#mpOv .mpSpin{width:34px;height:34px;margin:6px auto;border-radius:50%;border:3px solid rgba(227,194,122,.25);border-top-color:#e3c27a;animation:mpspin 1s linear infinite}@keyframes mpspin{to{transform:rotate(360deg)}}' +
      '#mpBar{position:fixed;left:50%;top:calc(env(safe-area-inset-top) + 8px);transform:translateX(-50%);z-index:8000;display:none;padding:7px 16px;border-radius:18px;background:rgba(20,14,6,.9);border:1px solid #c9a253;color:#f3dca0;font:700 14px Palatino,Georgia,serif;box-shadow:0 4px 16px rgba(0,0,0,.5);pointer-events:none;text-align:center}' +
      '#mpDbg{position:fixed;left:6px;bottom:6px;z-index:8100;display:none;padding:6px 8px;border-radius:6px;background:rgba(0,0,0,.72);color:#9fe08a;font:11px/1.35 ui-monospace,Menlo,monospace;white-space:pre;pointer-events:none}';
    doc.head.appendChild(s);
  }
  function mk() {
    if (ov) return; css(); ov = doc.createElement('div'); ov.id = 'mpOv'; ov.setAttribute('role', 'dialog'); ov.innerHTML = '<div class="mpBox" id="mpBox"></div>'; doc.body.appendChild(ov);
    bar = doc.createElement('div'); bar.id = 'mpBar'; doc.body.appendChild(bar);
  }
  function box(html) { mk(); $('mpBox').innerHTML = html; ov.style.display = 'flex'; }
  /* A redraw must not throw away the civilization the player just picked: the join form and the lobby both
     redraw on every tap, and defaulting to civs()[0] each time silently reset the choice (measured 2026-11-23: the
     guest tapped England, the form redrew, the lobby showed Scotland, and the match could not start). */
  function pickCiv() { var l = civs(); U.civ = l.indexOf(U.civ) >= 0 ? U.civ : (l[0] || 'sco'); return U.civ; }
  function civRow(sel, taken) {
    var nm = G('CIV_NAME') || {};
    return '<div class="mpCivs" id="mpCivs">' + civs().map(function (c) { return '<button class="mpCiv' + (c === sel ? ' on' : '') + '" data-civ="' + c + '"' + (c === taken ? ' disabled' : '') + '><img src="' + ARMS[c] + '" alt="">' + esc(T(nm[c])) + '</button>'; }).join('') + '</div>';
  }
  function bindCivs(cb) { var r = $('mpCivs'); if (!r) return; r.onclick = function (e) { var b = e.target.closest('.mpCiv'); if (!b || b.disabled) return; U.civ = b.dataset.civ; try { sfx('sel'); } catch (_) { } cb(); }; }
  function st(msg, err) { var e = $('mpSt'); if (e) { e.textContent = msg || ''; e.className = 'mpSt' + (err ? ' mpErr' : ''); } }
  function errText(e) {
    var c = e && (e.code || e.message) || 'error';
    var m = { bad_secret: 'That invitation is not valid.', bad_invite: 'That invitation is not valid.', room_full: 'That match already has two players.', unknown_room: 'No match with that code. Check the code and try again.', not_found: 'No match with that code. Check the code and try again.', gone: 'That match has ended or expired.', ended: 'That match has ended or expired.', rate_limited: 'Too many tries. Wait a minute and try again.', unavailable: 'Multiplayer is not available right now.', mp_disabled: 'Multiplayer is not available right now.', network: 'No connection to the game server. Check your network.', no_base: 'Multiplayer is not available right now.', http_404: 'No match with that code.', http_409: 'That match already has two players.', http_410: 'That match has ended or expired.', http_429: 'Too many tries. Wait a minute and try again.', http_503: 'Multiplayer is not available right now.', http_403: 'That invitation is not valid.' };
    return T(m[c] || 'Could not connect. Try again.');
  }

  /* ---------------- menu card ---------------- */
  function addCard() {
    var after = $('mmSkir'); if (!after || $('mmMulti') || !U.enabled()) return;
    var b = doc.createElement('button'); b.className = 'mmCard'; b.id = 'mmMulti'; b.innerHTML = '<b>' + esc(T('Multiplayer')) + '</b><span>' + esc(T('Play a friend, one on one.')) + '</span>';
    after.parentNode.insertBefore(b, after.nextSibling); b.addEventListener('click', function () { try { sfx('sel'); } catch (_) { } U.open(); });
  }
  U.close = function () { if (ov) ov.style.display = 'none'; };
  U.open = function () {
    N = root.PE_MPNET; U.close(); box('<h2>' + esc(T('Multiplayer')) + '</h2><p>' + esc(T('A private one-on-one match with a friend.')) + '</p>' +
      '<button class="bigbtn" id="mpCreate">' + esc(T('Create private match')) + '</button><button class="bigbtn" id="mpJoin">' + esc(T('Join match')) + '</button><button class="mpBtn alt" id="mpBack">' + esc(T('Back')) + '</button>');
    $('mpCreate').onclick = function () { lobbyUi(true); }; $('mpJoin').onclick = function () { joinUi(); }; $('mpBack').onclick = function () { U.close(); };
    if (root.PE_MP) PE_MP.load().then(function () { fp = PE_MP.fingerprint(); }).catch(function () { });
    U.st = 'menu';
  };

  /* ---------------- create / join ---------------- */
  function info() { return { civ: U.civ, fp: fp, v: 1 }; }
  function lobbyUi(host) {
    U.mySeat = host ? 0 : 1; pickCiv();
    box('<h2>' + esc(T(host ? 'Private match' : 'Joining')) + '</h2><div class="mpSpin"></div><div class="mpSt" id="mpSt">' + esc(T('Connecting...')) + '</div>');
    var p = PE_MP.load().then(function () { fp = PE_MP.fingerprint(); return host ? N.create(info()) : null; });
    p.then(function (r) { if (host) { roomInfo = r; renderLobby(); } }, function (e) { showErr(e); });
  }
  function showErr(e) { box('<h2>' + esc(T('Multiplayer')) + '</h2><p class="mpErr">' + esc(errText(e)) + '</p><button class="bigbtn" id="mpOk">' + esc(T('Back')) + '</button>'); $('mpOk').onclick = U.open; }
  function joinUi() {
    U.mySeat = 1; pickCiv();
    var pre = ''; try { var m = /[#&?]join=([A-Za-z0-9._~-]+)/.exec(root.location.hash + root.location.search); if (m) pre = m[1]; } catch (_) { }
    box('<h2>' + esc(T('Join match')) + '</h2><p>' + esc(T('Enter the code and PIN from your friend, or paste the invitation.')) + '</p><input class="mpIn" id="mpCodeIn" autocomplete="off" autocapitalize="characters" autocorrect="off" spellcheck="false" inputmode="text" maxlength="80" placeholder="ABC234" value="' + esc(pre) + '"><input class="mpIn" id="mpPinIn" autocomplete="off" inputmode="numeric" pattern="[0-9]*" maxlength="6" placeholder="PIN 4821" style="font-size:24px">' +
      '<div class="mpSt" id="mpSt"></div><p>' + esc(T('Your civilization')) + '</p>' + civRow(U.civ) + '<div class="mpRow"><button class="bigbtn" id="mpGo">' + esc(T('Join')) + '</button><button class="mpBtn alt" id="mpBack">' + esc(T('Back')) + '</button></div>');
    bindCivs(joinUi.refresh); $('mpBack').onclick = U.open;
    $('mpGo').onclick = function () {
      var v = $('mpCodeIn').value; if (!v.trim()) { st(T('Enter the code first.'), true); return; }
      try { initAudio(); acResume(); } catch (_) { }
      $('mpGo').disabled = true; st(T('Connecting...'));
      PE_MP.load().then(function () { fp = PE_MP.fingerprint(); return N.join(v, info(), $('mpPinIn') ? $('mpPinIn').value : ''); }).then(function () { renderLobby(); }, function (e) { $('mpGo').disabled = false; st(errText(e), true); });
    };
  }
  joinUi.refresh = function () { var v = $('mpCodeIn') ? $('mpCodeIn').value : '', pn = $('mpPinIn') ? $('mpPinIn').value : ''; joinUi(); if ($('mpCodeIn')) $('mpCodeIn').value = v; if ($('mpPinIn')) $('mpPinIn').value = pn; };

  function foeCiv() { var S = N.S, o = S.info && (S.mySeat === 0 ? S.info.guest : S.info.host); return o && o.civ; }
  function renderLobby() {
    var S = N.S, host = S.seat === 0, peerHere = S.peer && S.peer.joined, online = S.peer && S.peer.online, theirs = S.info && (host ? S.info.guest : S.info.host), mine = S.ready && (host ? S.ready.host : S.ready.guest), theirsReady = S.ready && (host ? S.ready.guest : S.ready.host);
    var inviteTxt = host ? (S.invite || S.room) : '', link = '';
    try { link = root.location.origin && /^https?:/.test(root.location.protocol) ? root.location.origin + root.location.pathname + '#join=' + (S.invite || S.room) : ''; } catch (_) { }
    var h = '<h2>' + esc(T(host ? 'Private match' : 'Match found')) + '</h2>';
    if (host) h += '<p>' + esc(T('Give this code to your friend:')) + '</p><div class="mpCode" id="mpCode">' + esc(S.room) + '</div>' + (S.pin ? '<p>' + esc(T('PIN')) + ' <b style="font-size:22px;letter-spacing:.2em">' + esc(S.pin) + '</b></p>' : '') + '<div class="mpRow"><button class="mpBtn alt" id="mpCopy">' + esc(T('Copy invitation')) + '</button></div>';
    h += '<p>' + esc(T('Your civilization')) + '</p>' + civRow(U.civ, theirs && theirs.civ);
    var msg = !peerHere ? T('Waiting for your friend...') : !online ? T('Your friend lost connection...') : theirs ? T('Opponent connected') + ' · ' + esc(((G('CIV_NAME') || {})[theirs.civ]) || '') + (theirsReady ? ' · ' + T('ready') : '') : T('Opponent connected');
    var mismatch = theirs && theirs.fp && fp && theirs.fp !== fp;
    h += '<div class="mpSt' + (mismatch ? ' mpErr' : '') + '" id="mpSt">' + esc(mismatch ? T('Your game versions differ. Both players need the same version of Medieval Ages.') : msg) + '</div>';
    var canGo = peerHere && online && !mismatch && !(theirs && theirs.civ === U.civ) && (!host || !!theirs);   /* the host starts only once the guest is ready (its info carries the civ and the build fingerprint) */
    h += '<div class="mpRow"><button class="bigbtn" id="mpReady"' + (canGo ? '' : ' disabled') + '>' + esc(T(mine ? 'Not ready' : host ? 'Start' : 'Ready')) + '</button><button class="mpBtn alt" id="mpCancel">' + esc(T('Cancel')) + '</button></div>';
    if (mine && peerHere) h += '<p>' + esc(T(theirsReady ? 'Starting...' : 'Waiting for your friend to be ready...')) + '</p>';
    box(h); bindCivs(function () { if (mine) N.ready(false); N.setInfo(info()); renderLobby(); });
    var c = $('mpCopy'); if (c) c.onclick = function () { copy((link || '') + (link ? '\n' : '') + T('Medieval Ages: join my match with code {0}', S.invite || S.room)); c.textContent = T('Copied'); };
    $('mpReady').onclick = function () { try { initAudio(); acResume(); } catch (_) { } N.setInfo(info()); N.ready(!mine); };
    $('mpCancel').onclick = function () { N.leave(); U.open(); };
    U.st = 'lobby';
  }
  function copy(t) { try { if (root.navigator.clipboard) { root.navigator.clipboard.writeText(t); return; } } catch (_) { } try { var a = doc.createElement('textarea'); a.value = t; doc.body.appendChild(a); a.select(); doc.execCommand('copy'); a.remove(); } catch (_) { } }

  /* ---------------- start sequence ---------------- */
  var syncMsg = null;
  function syncUi(msg) { box('<h2>' + esc(T('Preparing the battle')) + '</h2><div class="mpSpin"></div><div class="mpSt" id="mpSt">' + esc(msg || T('Synchronising with your friend...')) + '</div>'); U.st = 'sync'; }
  function waitFor(f, ms, step) { return new Promise(function (res, rej) { var t0 = Date.now(); (function p() { var v; try { v = f(); } catch (_) { } if (v) return res(v); if (Date.now() - t0 > ms) return rej(new Error('timeout')); setTimeout(p, step || 100); })(); }); }
  function prepHost() {   /* the host builds the world (civs picked in the lobby) with the game's own Begin, then holds it paused for the snapshot */
    var inf = N.S.info, sc = G('setCivs'); sc(inf.host.civ, inf.guest.civ);
    var sb = $('startBtn'); try { paused = true; } catch (_) { }   /* frozen before the world is revealed: the AI must not take a step */
    if (!started_()) sb.click();
    return waitFor(function () { return started_(); }, 120000, 150).then(function () { paused = true; fairStart(); });
  }
  function started_() { try { return started; } catch (_) { return false; } }
  function fairStart() { try { res[1] = Object.assign({}, res[0]); } catch (_) { } }
  function onSync() {
    syncUi(T('Synchronising with your friend...'));
    try { initAudio(); acResume(); } catch (_) { }
    if (N.S.seat === 0) { prepHost().then(function () { hostReady = true; if (snapReq) answerSnapReq(snapReq); }, function (e) { fail('prep ' + e.message); }); }
  }
  var hostReady = false, snapReq = null;
  function answerSnapReq(m) {
    snapReq = null;
    PE_MP.load().then(function () { return N.sendSnapshot(m.turn || 0); }).then(function (r) { U.lastSnap = r; }, function (e) { fail('snapshot ' + (e && e.message)); });
  }
  function fail(why) { box('<h2>' + esc(T('Multiplayer')) + '</h2><p class="mpErr">' + esc(T('The match could not start.')) + ' (' + esc(why) + ')</p><button class="bigbtn" id="mpOk">' + esc(T('Back to menu')) + '</button>'); $('mpOk').onclick = function () { N.leave(); root.location.hash = 'menu'; root.location.reload(); }; }

  var epoch = 0;
  function beginPlay(startMsg) {
    var S = N.S, seat = S.seat, snap = N.lastSnapshot();
    N.holdTurns = true;
    var go = function () {
      PE_MP.init({ seats: 2, seat: seat, seed: startMsg.seed >>> 0, delay: startMsg.delay || 2, tpt: 2, hashEvery: 10, relay: true, onPayload: N.onPayload, onHash: N.onHash, onResult: U.onResult, onDesync: function () { } });
      if (root.PE_MPSTAT) PE_MPSTAT.begin();
      PE_MP.hold = true; epoch = 1; N.S.epoch = 1;
      var first = startMsg.firstTurn != null ? startMsg.firstTurn : (startMsg.delay || 2);
      N.loadSnapshotBytes(seat === 1 ? snap.data : N.lastSent);
      return PE_MP.snapshotApply(0, epoch, first);
    };
    PE_MP.load().then(go).then(function () {
      LT = seat; ET = 1 - seat; selection = []; sheepSel = [];
      try { var tc = buildings.find(function (b) { return b.team === seat && b.type === 'tc' && !b.dead; }); if (tc) { centreOn([tc]); } } catch (_) { }
      try { refreshPanel(true); } catch (_) { }
      N.holdTurns = false; var fr = N.early(); if (fr.length) PE_MP.turns(fr);
      PE_MP.hold = false; paused = false; try { setPaused(false, true); } catch (_) { }
      ov.style.display = 'none'; U.st = 'play'; U.matchT0 = Date.now(); U.active = true; pollT = setInterval(poll, 250);
      if (root.PE_MPSTAT) PE_MPSTAT.start();
    }).catch(function (e) { fail('start ' + (e && e.message || e)); });
  }

  /* ---------------- in-match banner ---------------- */
  function fmt(ms) { return Math.max(0, Math.ceil(ms / 1000)); }
  function poll() {
    var S = N.S, now = Date.now(), msg = '';
    if (endPending) msg = T('Waiting for the match server to confirm the result...');
    else if (S.state === 'ended') { msg = ''; }
    else if (S.bg) msg = '';
    else if (S.myDropAt) msg = T('Reconnecting... you will forfeit in {0} s', fmt(S.myDropAt + S.graceMs - now));
    else if (S.peer && !S.peer.online && S.forfeitAt) msg = T('Your opponent is away: {0} s before the match is forfeited', fmt(S.forfeitAt - now));
    else if (S.peer && !S.peer.online) msg = T('Your opponent is away...');
    else if (U.capAt && U.capAt - now < 16 * 60000 && U.capAt > now) msg = T('Time limit: this match ends in {0} min', Math.ceil((U.capAt - now) / 60000));
    else { var w = 0; try { w = PE_MP.stallMs(); } catch (_) { } if (w > 1500) msg = T('Waiting for the slower device...'); }
    if (U.catchUp) msg = T('Catching up...');
    if (bar) { bar.style.display = msg ? 'block' : 'none'; if (bar.textContent !== msg) bar.textContent = msg; }
    if (root.PE_MPSTAT) PE_MPSTAT.tick();
  }

  /* ---------------- end of match ---------------- */
  U.onResult = function (r) {
    if (resultShown || U.lastResult) return; U.lastResult = r;
    var h = null; try { var x = PE_MP.hash(); h = N.hex(x.lo, x.hi); } catch (_) { }
    N.report(r.winner, h, r.turn); if (root.PE_MPSTAT) PE_MPSTAT.end(r);
    /* This seat's simulation is not the referee. The relay compares both seats' reports (turn, hash and winner)
       and answers with `ended`; showing the local result first is how two seats end up on opposite cards when the
       sims disagreed. Wait for the verdict instead. */
    waitEnd();
  };
  var endWaitT = 0, endPending = false;
  /* Bounded: if the relay cannot be reached at all, show a neutral card, never a winner. The wait is longer than
     the relay's own END_WAIT_MS (60 s, mp-worker/src/lib.js) so a reachable relay always answers first. */
  function waitEnd() {
    endPending = true;   /* the in-match banner says why the board stopped, until the verdict arrives */
    clearTimeout(endWaitT);
    endWaitT = setTimeout(function () {
      endWaitT = 0; if (resultShown) return;
      showResult({ winner: -1, why: 'unconfirmed' });
    }, 75000);
  }
  function showResult(r, why) {
    if (resultShown) return; resultShown = true; endPending = false; clearTimeout(endWaitT); clearInterval(pollT); if (bar) bar.style.display = 'none';
    var me = N.S.seat, won = r.winner === me, draw = r.winner !== 0 && r.winner !== 1;
    try { sfx(won ? 'victory' : 'defeat'); } catch (_) { }
    var reason = r.why === 'time_cap' ? 'The time limit was reached.' :
      r.why === 'desync' ? 'The two games stopped agreeing, so the match was abandoned with no winner.' :
      r.why === 'disputed' ? 'The two players reported different results, so the match was abandoned with no winner.' :
      r.why === 'stall' ? 'Neither player could continue the match, so it was abandoned with no winner.' :
      r.why === 'abandoned' ? 'Both players left the match, so it was abandoned with no winner.' :
      r.why === 'aborted' ? 'The match ended without a result.' :
      r.why === 'unconfirmed' ? 'The match server could not confirm a result, so this match has no winner.' :
      r.why === 'unconfirmed_result' ? 'Only one player reported a result, so this match has no winner.' :
      r.why === 'resign' ? (won ? 'Your opponent resigned.' : 'You resigned.') :
      r.why === 'forfeit' ? (won ? 'Your opponent left the match.' : 'You were disconnected for too long.') :
      r.why === 'stalled' ? (won ? 'Your opponent stopped sending turns, so they forfeited.' : 'You stopped sending turns, so you forfeited.') :
      draw ? 'The match ended level.' : (won ? 'You destroyed the enemy Town Center.' : 'Your Town Center was destroyed.');
    box('<h2 id="mpResult">' + esc(T(draw ? 'Draw' : won ? 'Victory' : 'Defeat')) + '</h2><p>' + esc(T(reason)) + '</p><button class="bigbtn" id="mpBackMenu">' + esc(T('Back to menu')) + '</button>');
    $('mpBackMenu').onclick = function () { N.leave(); root.location.hash = 'menu'; root.location.reload(); };
    U.st = 'result';
  }
  U.resign = function () { if (!root.PE_MP || !PE_MP.on) return false; PE_MP.cmd('resign', {}); return true; };
  U.leave = function () { if (!U.resign()) return false; setTimeout(function () { N.leave(); root.location.hash = 'menu'; root.location.reload(); }, 2500); return true; };

  /* ---------------- relay events ---------------- */
  function wire() {
    N = root.PE_MPNET;
    N.on('lobby', function () { if (U.st === 'lobby') renderLobby(); });
    N.on('peer', function () { if (U.st === 'lobby') renderLobby(); });
    N.on('state', function (s) { if (s === 'lobby' && U.st !== 'lobby' && U.st !== 'menu') renderLobby(); });
    N.on('sync', function () { onSync(); });
    N.on('snapshot_req', function (m) { if (m.reason === 'start') { if (hostReady) answerSnapReq(m); else snapReq = m; } else if (m.reason === 'checkpoint') checkpointSnap(m); else desyncSnap(m); });
    N.on('timecap', function (m) { U.capAt = m.endsAt; });
    N.on('snapshot', function (s) { if (N.S.state === 'sync' || !U.active) { N.ackSnapshot(s.turn); } else applyDesyncSnap(s); });
    N.on('start', function (m) { if (!U.active && !applying) { applying = true; beginPlay(m); } });
    N.on('desync', function () { });
    N.on('ended', function (m) {
      /* the relay's verdict is the only result shown: null winner -> Draw (desync, disputed, stall, expiry) */
      if (resultShown) return; var w = m.winner === 'host' ? 0 : m.winner === 'guest' ? 1 : -1, z = m.reason || '';
      showResult({ winner: w, why: z === 'reported' ? 'town_center' : z === 'reported_unconfirmed' ? 'unconfirmed_result' :
        z === 'forfeit_disconnect' ? 'forfeit' : z === 'forfeit_stall' ? 'stalled' : z === 'stall_both' ? 'stall' :
        z === 'abandoned' ? 'abandoned' : z === 'time_cap' ? 'time_cap' : z === 'desync' ? 'desync' : z === 'disputed' ? 'disputed' : 'aborted' });
    });
    N.on('net', function (n) { if (n.back && N.S.state === 'playing' && n.awayMs > 15000) U.catchUp = true; });
    N.on('turn', function () { if (U.catchUp && PE_MP.stallMs() < 500) { /* cleared by poll when caught up */ } });
    N.on('error', function (e) { if (root.PE_MPSTAT) PE_MPSTAT.ev('err_' + (e.code || '')); });
  }
  /* desync recovery (relay asks the HOST for a snapshot at a turn boundary; the guest loads it) */
  function desyncSnap(m) {
    PE_MP.hold = true;
    var t0 = Date.now(); (function p() {
      if (PE_MP.atBoundary()) { var turn = PE_MP.turn(); N.sendSnapshot(turn).then(function () { epoch++; N.S.epoch = epoch; return PE_MP.snapshotApply(turn, epoch, N.S.nextSend); }).then(function () { PE_MP.hold = false; }, function () { PE_MP.hold = false; }); return; }
      if (Date.now() - t0 < 10000) setTimeout(p, 20); else PE_MP.hold = false;
    })();
  }
  /* bounded-log checkpoint (relay asks the host): stop exactly at turn T, send the snapshot, resume; nothing to apply. If we are already past T, skip: the relay asks again. */
  function checkpointSnap(m) {
    var T0 = m.turn; if (!PE_MP.on || PE_MP.turn() > T0) return; PE_MP.holdAt = T0;
    var t0 = Date.now(); (function p() {
      if (PE_MP.atBoundary() && PE_MP.turn() >= T0) { if (PE_MP.turn() !== T0) { PE_MP.holdAt = null; return; } N.sendSnapshot(T0).then(function () { PE_MP.holdAt = null; }, function () { PE_MP.holdAt = null; }); return; }
      if (Date.now() - t0 < 8000) setTimeout(p, 20); else PE_MP.holdAt = null;
    })();
  }
  function applyDesyncSnap(s) {
    PE_MP.hold = true; N.loadSnapshotBytes(s.data); epoch++; N.S.epoch = epoch;
    PE_MP.snapshotApply(s.turn, epoch, N.S.nextSend).then(function () { PE_MP.hold = false; }, function () { PE_MP.hold = false; });
  }

  /* ---------------- command routing (docs/mp/CLIENT_TEAM_ROUTING.md, section commands) ---------------- */
  var batch = null;
  U.cmd = function (name, payload, key) {
    if (!root.PE_MP || !PE_MP.on) return false;
    if (U.inSim()) return false;
    var idk = payload && payload.ids ? 'ids' : payload && payload.bids ? 'bids' : null, k = name + '|' + (key !== undefined ? key : idk ? JSON.stringify(Object.assign({}, payload, { ids: 0, bids: 0 })) : JSON.stringify(payload || {}));
    if (!batch) { batch = {}; Promise.resolve().then(flush); }
    var b = batch[k]; if (!b) { b = batch[k] = { name: name, payload: Object.assign({}, payload), idk: idk }; if (idk) b.payload[idk] = []; }
    if (idk) payload[idk].forEach(function (i) { if (b.payload[idk].indexOf(i) < 0) b.payload[idk].push(i); });
    return true;
  };
  function flush() { var b = batch; batch = null; if (!b) return; Object.keys(b).forEach(function (k) { try { PE_MP.cmd(b[k].name, b[k].payload); } catch (e) { if (root.console) console.error('mp cmd', e); } }); }
  /* a building: one `build` command per footprint (the sim pays, places and sends the builders at the turn); a group tap on a farm lays out neighbouring fields like single-player */
  U.place = function (type, tx, ty, d, queued) {
    var vills = selUnits(LT).filter(function (u) { return u.type === 'vill'; }), cost = d.cost, k, n = 1, spots = [], i, j, sz = d.size, free;
    function afford(m) { for (k in cost) if (res[LT][k] < cost[k] * m) return false; return true; }
    if (!afford(1)) { toast(tr('Not enough resources')); sfx('no'); return false; }
    if (type === 'farm' && !queued && vills.length > 1) {
      for (j = -3; j <= 3; j++) for (i = -3; i <= 3; i++) if (i || j) spots.push([tx + i * sz, ty + j * sz, i * i + j * j]);
      spots.sort(function (a, b) { return a[2] - b[2]; });
      var picks = [[tx, ty]]; for (i = 0; i < spots.length && picks.length < vills.length; i++) { if (!afford(picks.length + 1)) break; if (!canPlace(spots[i][0], spots[i][1], sz)) continue; picks.push([spots[i][0], spots[i][1]]); }
      picks.forEach(function (pk, ix) { U.cmd('build', { type: type, tx: pk[0], ty: pk[1], ids: [vills[ix].id] }, 'b' + ix); });
      return true;
    }
    U.cmd('build', { type: type, tx: tx, ty: ty, ids: vills.map(function (u) { return u.id; }) }, 'b' + tx + ',' + ty);
    return true;
  };
  U.inSim = function () { return !!(root.PE_MP && PE_MP.inSim); };
  U.ids = function (list) { return list.map(function (e) { return e.id; }); };

  /* ---------------- boot ---------------- */
  function boot() { try { if (!U.enabled()) { U.st = 'off'; return; } wire(); addCard(); css(); U.st = 'menu0'; var m = /[#&?]join=/.test(root.location.hash + root.location.search); if (m) { var t = setInterval(function () { if ($('mmSkir')) { clearInterval(t); U.open(); joinUi(); } }, 300); } } catch (e) { if (root.console) console.error('mpui boot', e); } }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', boot); else boot();
  if (root.PE_CFG && root.PE_CFG.onChange) root.PE_CFG.onChange(function () { try { if (!U.enabled()) return; if (!N) wire(); addCard(); } catch (_) { } });
  U._test = { fp: function () { return fp; }, st: function () { return U.st; }, epoch: function () { return epoch; } };
})(window);
