/* Medieval Ages: multiplayer network client (PE_MPNET). The relay client for docs/mp/PROTOCOL.md (mp-worker/): create / join over HTTP, one WebSocket per seat,
 * TURN frames out, TURNS frames in (-> PE_MP.turns), the start snapshot ("sync" phase) and the desync snapshot, ping/RTT, exponential-backoff reconnect with
 * an exactly-once resend of OUR OWN identical TURN frames, iOS background / foreground, online / offline, and the end-of-match report.
 * Dormant until PE_MPNET.create()/join() is called (only the Multiplayer screen does that, behind the `mp_realtime` flag or ?mp). Docs: docs/mp/CLIENT.md.
 *
 *   PE_MPNET.base()                       -> relay base URL ('' = not configured: the Multiplayer button stays hidden)
 *   PE_MPNET.create(info) / join(invite, info) -> Promise<{room, invite, seat}>; info = opaque {civ,name,fp}, sent with `ready`
 *   PE_MPNET.ready(on)                    lobby: ready / un-ready (info as given at create/join)
 *   PE_MPNET.on(event, fn)                events: state, lobby, peer, sync, start, turn, desync, stall, ended, error, net, wait
 *   PE_MPNET.report(winnerSeat, hashHex)  send `end {winner, hash}` (both seats do; the relay needs them to agree)
 *   PE_MPNET.leave()                      close for good (no reconnect)
 *   PE_MPNET.S                            live state (state, seat, room, peer, rtt, epoch, forfeitAt, ...) for the overlay and the tests
 */
(function (root) {
  'use strict';
  var N = root.PE_MPNET = { S: { state: 'idle', seat: 0, room: '', peer: { joined: false, online: false }, rtt: -1, epoch: 0, forfeitAt: 0, myDropAt: 0, graceMs: 60000, ready: { host: false, guest: false }, info: { host: null, guest: null }, expect: 0, lastApplied: -1, nextSend: 0, hasStart: false, reconnects: 0, offline: false, bg: false, why: '' } };
  var S = N.S, subs = {}, ws = null, tok = '', sent = {}, hashQ = null, pingT = 0, pingAt = 0, backoff = 0, retryT = 0, closing = false, snapBuf = null, pendingStart = null, myInfo = null, kaT = 0, hidAt = 0;
  var T = { frames: 0, bytesOut: 0, bytesIn: 0, msgsOut: 0, msgsIn: 0, resent: 0, snapsOut: 0, snapsIn: 0, snapBytes: 0 };
  N.T = T;
  function emit(ev, a, b) { var l = subs[ev]; if (l) l.slice().forEach(function (f) { try { f(a, b); } catch (e) { if (root.console) console.error('mpnet ' + ev, e); } }); }
  N.on = function (ev, fn) { (subs[ev] = subs[ev] || []).push(fn); return N; };
  N.off = function (ev, fn) { var l = subs[ev]; if (l) subs[ev] = l.filter(function (f) { return f !== fn; }); };
  function setState(s, why) { if (S.state === s) return; S.state = s; S.why = why || ''; emit('state', s, why); }

  /* ---------------- configuration ---------------- */
  N.base = function () {
    var b = '';
    try { var m = /[?&]mpbase=([^&#]+)/.exec(root.location.search + root.location.hash); if (m) b = decodeURIComponent(m[1]); } catch (_) { }
    if (!b && root.PE_MPBASE) b = root.PE_MPBASE;
    if (!b && root.PE_CFG) { try { b = root.PE_CFG.get('mp_base') || ''; } catch (_) { } }
    return String(b || '').replace(/\/+$/, '');
  };
  function wsBase() { return N.base().replace(/^http/, 'ws'); }
  function playId() { var k = 'pe_mp_pid', v = ''; try { v = root.localStorage.getItem(k) || ''; } catch (_) { } if (!/^[A-Za-z0-9_-]{8,64}$/.test(v)) { v = ''; var a = new Uint8Array(12); (root.crypto || root.msCrypto).getRandomValues(a); for (var i = 0; i < a.length; i++) v += (a[i] + 256).toString(36).slice(-2); try { root.localStorage.setItem(k, v); } catch (_) { } } return v; }
  function http(path, body) {
    var b = N.base(); if (!b) return Promise.reject({ code: 'no_base' });
    var ctl = typeof AbortController === 'function' ? new AbortController() : null, tm = ctl && setTimeout(function () { try { ctl.abort(); } catch (_) { } }, 10000);
    return fetch(b + path, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), signal: ctl ? ctl.signal : undefined })
      .then(function (r) { clearTimeout(tm); return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) throw { code: j.error || ('http_' + r.status), status: r.status, reason: j.reason, left: typeof j.attemptsLeft === 'number' ? j.attemptsLeft : (typeof j.triesLeft === 'number' ? j.triesLeft : undefined) }; return j; }); },
        function (e) { clearTimeout(tm); throw { code: 'network', err: String(e && e.message || e) }; });
  }

  /* ---------------- frames (docs/mp/PROTOCOL.md section 4) ---------------- */
  function hexTo8(h) { var o = new Uint8Array(8), i; for (i = 0; i < 8; i++) o[i] = parseInt(h.substr(i * 2, 2), 16); return o; }
  function encodeTurn(n, ack1, cmdSeq, rtt, hashTurn, hash8, payload) {
    var hl = hashTurn >= 0 ? 8 : 0, b = new Uint8Array(19 + hl + payload.length), v = new DataView(b.buffer);
    b[0] = 1; v.setUint32(1, n, true); v.setUint32(5, ack1 >>> 0, true); v.setUint32(9, cmdSeq >>> 0, true); v.setUint16(13, rtt < 0 || rtt > 0xfffe ? 0xffff : rtt | 0, true);
    v.setUint32(15, hashTurn >= 0 ? hashTurn >>> 0 : 0xffffffff, true);
    if (hl) b.set(hash8, 19); b.set(payload, 19 + hl); return b;
  }
  function decodeTurns(buf) {
    var v = new DataView(buf.buffer, buf.byteOffset, buf.byteLength), cnt = v.getUint16(1, true), o = 3, out = [], i, hl, gl, n;
    for (i = 0; i < cnt; i++) { n = v.getUint32(o, true); hl = v.getUint16(o + 4, true); gl = v.getUint16(o + 6, true); o += 8; out.push({ n: n, host: buf.slice(o, o + hl), guest: buf.slice(o + hl, o + hl + gl) }); o += hl + gl; }
    return out;
  }
  function encodeSnapshot(turn, data) { var b = new Uint8Array(5 + data.length); b[0] = 3; new DataView(b.buffer).setUint32(1, turn >>> 0, true); b.set(data, 5); return b; }
  N._enc = { encodeTurn: encodeTurn, decodeTurns: decodeTurns, encodeSnapshot: encodeSnapshot };

  function wsSend(d) {
    if (!ws || ws.readyState !== 1) return false;
    try { ws.send(d); T.msgsOut++; T.bytesOut += d.length !== undefined ? d.length : d.byteLength; return true; } catch (_) { return false; }
  }
  function sendJson(o) { return wsSend(JSON.stringify(o)); }

  /* A socket that can no longer send is dead even if no close event ever arrives: a phone that lost the network, or a
     half-open close the relay never answers (measured 2026-11-23: the guest stopped sending and froze for good, with
     onclose never fired and no retry scheduled). Every outbound frame checks the result, and the first failure takes
     the same path as a real close: count it, tell the UI, and retry with backoff. */
  function deadSocket() {
    if (closing || S.bg || !ws) return;
    var w = ws; ws = null; try { w.onclose = null; w.close(4000, 'dead'); } catch (_) { }
    onDrop('dead');
  }

  /* ---------------- create / join / lobby ---------------- */
  function adopt(seat, j, info) {
    S.seat = seat; S.room = j.room; tok = seat ? j.guestToken : j.hostToken; S.invite = j.invite || S.invite || ''; S.pin = j.pin || ''; S.joinSecret = j.joinSecret || S.joinSecret || '';
    S.turnMs = j.turnMs || 100; myInfo = info || null; sent = {}; S.nextSend = 0; S.lastApplied = -1; S.hasStart = false; S.epoch = 0; closing = false; backoff = 0;
    try { root.sessionStorage.setItem('pe_mp_sess', JSON.stringify({ room: S.room, seat: seat, t: Date.now() })); } catch (_) { }
  }
  N.create = function (info) {
    setState('creating');
    return http('/v1/mp/create', { playId: playId() }).then(function (j) { adopt(0, j, info); connect(); return { room: j.room, invite: j.invite, seat: 0, expiresAt: j.expiresAt }; }, function (e) { setState('idle', e.code); throw e; });
  };
  N.join = function (invite, info, pin) {
    setState('joining');
    var raw = String(invite || '').trim(), m = /(?:[#?&]join=|\/join\/)([A-Za-z0-9._~-]+)/.exec(raw); if (m) raw = m[1]; raw = raw.replace(/\s+/g, '');   /* the secret is base64url: case matters, never upper-case it */
    var body = { playId: playId() }; pin = String(pin || '').replace(/\D/g, '');
    if (pin.length >= 3 && /^[A-Za-z0-9]{4,10}$/.test(raw)) { body.room = raw.toUpperCase(); body.pin = pin; }   /* short code + PIN (relay: lockout on wrong tries) */
    else if (/^[A-Za-z0-9]{4,10}[.][A-Za-z0-9_-]{8,64}$/.test(raw)) body.invite = raw.replace(/^([A-Za-z0-9]+)/, function (a) { return a.toUpperCase(); }); else body.room = raw.toUpperCase();
    return http('/v1/mp/join', body).then(function (j) { adopt(1, j, info); connect(); return { room: j.room, seat: 1 }; }, function (e) { setState('idle', e.code); throw e; });
  };
  N.ready = function (on) { S.wantReady = on !== false; return sendJson({ t: 'ready', info: myInfo, on: on !== false }); };
  N.setInfo = function (info) { myInfo = info; };
  N.leave = function () { closing = true; clearTimeout(retryT); clearInterval(pingT); clearInterval(kaT); try { if (ws) ws.close(1000, 'leave'); } catch (_) { } ws = null; setState('idle', 'left'); try { root.sessionStorage.removeItem('pe_mp_sess'); } catch (_) { } };

  /* ---------------- socket ---------------- */
  function connect() {
    clearTimeout(retryT); if (closing || !tok) return;
    var ack = S.hasStart ? Math.max(-1, (root.PE_MP && root.PE_MP.on ? root.PE_MP.turn() - 1 : S.lastApplied)) : -1, u = wsBase() + '/v1/mp/ws?room=' + encodeURIComponent(S.room) + '&token=' + encodeURIComponent(tok) + '&ack=' + ack, sock;
    if (root.PE_MPSTAT) root.PE_MPSTAT.ev('connect');
    try { sock = new WebSocket(u); } catch (e) { return scheduleRetry(); }
    sock.binaryType = 'arraybuffer'; ws = sock;
    sock.onopen = function () { if (ws !== sock) return; clearInterval(pingT); pingT = setInterval(ping, 15000); ping(); };
    sock.onmessage = function (ev) { if (ws !== sock) return; T.msgsIn++; if (typeof ev.data === 'string') { T.bytesIn += ev.data.length; onText(ev.data); } else { T.bytesIn += ev.data.byteLength; onBin(new Uint8Array(ev.data)); } };
    sock.onclose = function (ev) { if (ws !== sock) return; ws = null; clearInterval(pingT); onDrop(ev && ev.code, ev && ev.reason); };
    sock.onerror = function () { };
  }
  function ping() { pingAt = Date.now(); if (!wsSend('ping')) deadSocket(); }
  function scheduleRetry() {
    if (closing || S.state === 'ended' || S.bg) return;
    var d = Math.min(8000, 400 * Math.pow(2, backoff++)) * (0.75 + Math.random() * 0.5);   /* exponential backoff with jitter (cosmetic Math.random: outside the sim step) */
    emit('net', { up: false, retryIn: d }); clearTimeout(retryT); retryT = setTimeout(connect, d);
  }
  function onDrop(code, reason) {
    if (closing || S.state === 'ended') return;
    if (code === 1009 || code === 1008) { setState('ended', 'socket_' + code); emit('error', { code: 'socket_' + code }); return; }
    if (S.state === 'playing' || S.state === 'sync') { if (!S.myDropAt) S.myDropAt = Date.now(); S.reconnects++; if (root.PE_MPSTAT) root.PE_MPSTAT.ev('drop'); }
    emit('net', { up: false, code: code, myForfeitAt: S.myDropAt ? S.myDropAt + S.graceMs : 0 });
    scheduleRetry();
  }

  /* ---------------- relay control messages ---------------- */
  var H = {
    welcome: function (m) {
      backoff = 0; S.myDropAt = 0; S.graceMs = m.graceMs || S.graceMs; S.peer = m.peer || S.peer; S.ready = m.ready || S.ready; S.info = m.info || S.info; S.turnMs = m.turnMs || S.turnMs; S.delay = m.delay || 2; S.limits = m.limits;
      S.expect = m.expect; emit('net', { up: true });
      if (m.status === 'lobby') { if (S.state !== 'lobby') setState('lobby'); if (S.wantReady) N.ready(true); }
      else if (m.status === 'sync') setState('sync');
      else if (m.status === 'playing') {
        if (!S.hasStart) { pendingStart = pendingStart || { seed: m.seed, delay: m.delay, firstTurn: m.delay, turnMs: m.turnMs, info: m.info, late: true }; setState('playing'); emit('start', pendingStart); }
        else { setState('playing'); resendFrom(m.expect); }
      }
      emit('lobby', { ready: S.ready, info: S.info, peer: S.peer });
    },
    peer: function (m) { S.peer = { joined: m.joined !== false, online: !!m.online }; S.forfeitAt = m.online ? 0 : (m.forfeitAt || 0); emit('peer', S.peer, S.forfeitAt); },
    lobby: function (m) { S.ready = m.ready || S.ready; if (m.info) S.info = m.info; emit('lobby', { ready: S.ready, info: S.info, peer: S.peer }); },
    sync: function (m) { setState('sync'); emit('sync', m); },
    snapshot_pending: function (m) { emit('snapwait', m); },
    snapshot_req: function (m) { emit('snapshot_req', m); },
    start: function (m) { pendingStart = m; S.hasStart = true; S.seed = m.seed; S.delay = m.delay; S.firstTurn = m.firstTurn; S.turnMs = m.turnMs || S.turnMs; S.info = m.info || S.info; setState('playing'); emit('start', m); },
    desync: function (m) { if (root.PE_MPSTAT) root.PE_MPSTAT.ev('desync'); emit('desync', m); },
    stall: function (m) { emit('stall', m); },
    warning: function (m) { emit('warning', m); },
    time_cap_warning: function (m) { S.capAt = m.endsAt; emit('timecap', m); },
    end_pending: function (m) { if (S.reported) sendJson(S.reported); else emit('end_pending', m); },
    ended: function (m) { closing = true; setState('ended', m.reason); emit('ended', m); try { if (ws) ws.close(1000, 'ended'); } catch (_) { } },
    error: function (m) {
      if (m.code === 'gap' && typeof m.expect === 'number') { resendFrom(m.expect); return; }
      if (m.code === 'too_far_ahead' || m.code === 'not_playing' || m.code === 'not_lobby' || m.code === 'unexpected_snapshot_ack') { emit('error', m); return; }
      emit('error', m);
    }
  };
  function onText(s) {
    if (s === 'pong') { S.rtt = Date.now() - pingAt; if (root.PE_MPSTAT) root.PE_MPSTAT.rtt(S.rtt); return; }
    var m; try { m = JSON.parse(s); } catch (_) { return; }
    var f = H[m.t]; if (f) f(m); else emit('msg', m);
  }
  function onBin(b) {
    if (b[0] === 2) {
      var recs; try { recs = decodeTurns(b); } catch (_) { return; }
      if (!root.PE_MP || !root.PE_MP.on || N.holdTurns) { N._early = (N._early || []).concat(recs).slice(-4000); return; }
      PE_MP.turns(recs); emit('turn', recs.length ? recs[recs.length - 1].n : -1);
    } else if (b[0] === 3) {
      var turn = new DataView(b.buffer, b.byteOffset, b.byteLength).getUint32(1, true); snapBuf = { turn: turn, data: b.slice(5) }; T.snapsIn++; T.snapBytes += b.length - 5; emit('snapshot', snapBuf);
    }
  }

  /* ---------------- turn out: the PE_MP callbacks ---------------- */
  /* Wire to PE_MP.init({relay:true, onPayload: PE_MPNET.onPayload, onHash: PE_MPNET.onHash}). */
  N.onPayload = function (p) {
    var hash = hashQ; hashQ = null;
    var fr = encodeTurn(p.turn, Math.max(0, PE_MP.turn()), p.cmdSeq, S.rtt, hash ? hash.turn : -1, hash ? hash.b8 : null, p.bytes);
    sent[p.turn] = fr; S.nextSend = p.turn + 1; delete sent[p.turn - 700]; T.frames++;
    if (root.PE_MPSTAT) root.PE_MPSTAT.turnOut(p.turn);
    if (!wsSend(fr)) deadSocket();
  };
  N.onHash = function (h) { var b8 = new Uint8Array(8), v = new DataView(b8.buffer); v.setUint32(0, h.lo, true); v.setUint32(4, h.hi, true); hashQ = { turn: h.turn, b8: b8, lo: h.lo, hi: h.hi }; S.lastHash = hashQ; };
  function resendFrom(n) {
    if (typeof n !== 'number') return;
    for (var i = n; i < S.nextSend; i++) { if (sent[i] && wsSend(sent[i])) T.resent++; }   /* the IDENTICAL cached frames, never merged (PROTOCOL.md section 5) */
  }
  N.resendFrom = resendFrom;
  N.hex = function (lo, hi) { var h = '', i, v; for (i = 0; i < 4; i++) { v = (lo >>> (8 * i)) & 255; h += (v + 256).toString(16).slice(1); } for (i = 0; i < 4; i++) { v = (hi >>> (8 * i)) & 255; h += (v + 256).toString(16).slice(1); } return h; };
  N.report = function (winnerSeat, hash, turn) {
    var w = winnerSeat === 0 ? 'host' : winnerSeat === 1 ? 'guest' : 'draw', o = { t: 'end', winner: w, turn: turn | 0, hash: hash };   /* both seats send the same {winner, turn, hash}: the relay needs them to agree */
    S.reported = o; var ok = sendJson(o); if (!ok) S.reportPending = true; return ok;
  };

  /* ---------------- snapshots ---------------- */
  /* host: pack the held state and send it as one SNAPSHOT frame; returns a Promise<turn>. The raw gzip bytes are what mp-core holds in its snapshot buffer. */
  N.sendSnapshot = function (turn) {
    return PE_MP.snapshotPack().then(function (s) {
      var data = new Uint8Array(PE_MP.X.memory.buffer, PE_MP.X.mp_snapbuf(), s.bytes).slice();
      N.lastSent = data; wsSend(encodeSnapshot(turn, data)); T.snapsOut++; T.snapBytes += data.length; return { turn: turn, bytes: data.length };
    });
  };
  /* guest (and host for itself on desync): put received bytes where snapshotApply reads them */
  N.loadSnapshotBytes = function (data) {
    new Uint8Array(PE_MP.X.memory.buffer, PE_MP.X.mp_snapbuf(), data.length).set(data); PE_MP.X.mp_snap_seal(data.length); return data.length;
  };
  N.ackSnapshot = function (turn) { return sendJson({ t: 'snapshot_ack', turn: turn }); };
  N.lastSnapshot = function () { return snapBuf; };
  N.early = function () { var e = N._early || []; N._early = []; return e; };

  /* ---------------- iOS lifecycle and connectivity ---------------- */
  function goBackground() {
    if (S.state === 'idle' || S.state === 'ended' || S.bg) return;
    S.bg = true; hidAt = Date.now(); clearTimeout(retryT); clearInterval(pingT);
    if (root.PE_MPSTAT) root.PE_MPSTAT.ev('bg');
    try { if (ws) { var w = ws; ws = null; w.onclose = null; w.close(1000, 'bg'); } } catch (_) { }   /* close on purpose: the relay then treats us as dropped (grace period), not as a stalled seat */
    if (S.state === 'playing') S.myDropAt = S.myDropAt || hidAt;
    emit('net', { up: false, bg: true });
  }
  function goForeground() {
    if (!S.bg) return; S.bg = false; S.awayMs = hidAt ? Date.now() - hidAt : 0; backoff = 0;
    if (root.PE_MPSTAT) root.PE_MPSTAT.ev('fg', S.awayMs);
    emit('net', { up: false, back: true, awayMs: S.awayMs }); if (S.state !== 'idle' && S.state !== 'ended') connect();
  }
  if (root.document) {
    root.document.addEventListener('visibilitychange', function () { if (root.document.hidden) goBackground(); else goForeground(); });
    root.addEventListener('pagehide', function () { goBackground(); });
    root.addEventListener('pageshow', function () { if (!root.document.hidden) goForeground(); });
    root.addEventListener('online', function () { S.offline = false; if (S.state === 'playing' || S.state === 'sync' || S.state === 'lobby') { backoff = 0; try { if (ws) { var w = ws; ws = null; w.onclose = null; w.close(4000, 'net'); } } catch (_) { } connect(); } });   /* Wi-Fi <-> cellular: the old socket is dead, start a fresh one now */
    root.addEventListener('offline', function () { S.offline = true; emit('net', { up: false, offline: true }); });
  }
  N._test = { drop: function () { try { if (ws) ws.close(4001, 'test'); } catch (_) { } }, bg: goBackground, fg: goForeground, send: wsSend, sendJson: sendJson, sent: function () { return sent; } };
})(window);
