/* Medieval Ages: monastery chant (owner queue item 47; docs/CHANT_AUDIO.md).
 *
 * Proximity ambient only. The chant plays while a unit of YOURS that you trained (never a
 * mercenary, a hired monk, a conscript or an enemy) is near a map monastery. There is no
 * event on selection, hiring or marching: only distance starts and stops it.
 *
 * The four loop recordings are packed by art/pipeline/pack_chant.py into audio/chant_bank.js
 * (base64, because WKWebView blocks fetch() under file://). Each play is one pass of one loop,
 * picked with a no-repeat-in-2 shuffle, then 3-5 s of rest. Gain follows the distance from the
 * monastery WALLS: full within K.full tiles, silent at K.radius tiles, and always faded rather
 * than cut. A missing bank, a decode failure or a blocked AudioContext leaves the game running
 * and silent; nothing here throws out of tick().
 *
 * Every ~10 passes (the first at pass 10, then 8 to 12 apart) a full-piece pass substitutes the
 * longest render of a piece other than the one just heard, played from its start at rate 1.0.
 * The bank holds only the four loop recordings, so that longest render is the fullest piece
 * available; no key outside audio/chant_bank.js is referenced and no file is downloaded.
 *
 * Selection is deterministic: each draw hashes the world seed (PE_WINDOW.state().seed), the
 * monastery the listener is near (its encounter id, or its global cell) and the pass number.
 * There is no Math.random here, so replaying the same game state hears the same chant.
 *
 * Test hooks: PE_CHANT.state(), PE_CHANT.ready(), PE_CHANT._end(), PE_CHANT._reset().
 */
(function (root) {
  'use strict';
  var K = {
    radius: 16,        // tiles from the monastery walls: silent beyond this
    full: 3,           // tiles from the walls: full gain
    fade: 1.1,         // seconds for the gain to travel the whole range (no hard cut)
    vol: 0.20,         // peak gain; the clips are already -23 LUFS, the owner wants it low
    restMin: 3,        // seconds of rest between two plays ...
    restMax: 5,        // ... picked uniformly in [restMin, restMax)
    rateJitter: 0.02,  // playback rate +-2% per play, as the doc asks
    subEvery: 10,      // passes between full-piece substitutions ...
    subJitter: 2,      // ... 8 to 12 apart after the first, which lands on pass 10
    scan: 0.25         // seconds between monastery-list refreshes
  };
  /* the four loop recordings named in the task: the two pieces and their Logic renders.
     piece is the chant a file renders, so a substitution can avoid the piece just heard. */
  var TRACKS = [
    { key: 'a_monks_unison_loop', piece: 'a', file: 'a_monks_unison_loop.ogg', what: 'Salve Regina, six monks' },
    { key: 'a_monks_unison_logic_loop', piece: 'a', file: 'a_monks_unison_logic_loop.ogg', what: 'Salve Regina, Logic render' },
    { key: 'b_drone_unison_loop', piece: 'b', file: 'b_drone_unison_loop.ogg', what: 'Kyrie over the D drone' },
    { key: 'b_drone_unison_logic_loop', piece: 'b', file: 'b_drone_unison_logic_loop.ogg', what: 'Kyrie, Logic render' }
  ];
  var S = {
    src: null, gain: null, key: null, level: 0, target: 0, endsAt: 0, restUntil: 0,
    plays: 0, hist: [], rate: 1, prevT: 0, scanT: 0, list: null, bankAsked: false,
    full: false, subs: 0, nextSub: K.subEvery, lastKey: null, near: null, mono: '', base: 0
  };

  function now() { return typeof time === 'number' ? time : 0; }
  function ctx() { try { return typeof AC !== 'undefined' ? AC : null; } catch (_) { return null; } }
  function running() { var a = ctx(); return !!(a && a.state === 'running'); }
  function volScale() { try { return (typeof volSfx === 'number' ? volSfx : 70) / 70; } catch (_) { return 1; } }
  function gate() {
    try { if (typeof audioGateG !== 'undefined' && audioGateG) return audioGateG; } catch (_) { }
    var a = ctx(); return a ? a.destination : null;
  }
  function bank() { try { return typeof BANK !== 'undefined' ? BANK : null; } catch (_) { return null; } }
  function entry(key) {
    var B = bank(), e = B && B[key];
    return e && e.bufs && e.bufs.length ? e : null;
  }
  function ready() {
    var n = 0;
    for (var i = 0; i < TRACKS.length; i++) if (entry(TRACKS[i].key)) n++;
    return n;
  }
  function askBank() {
    if (S.bankAsked) return;
    if (ready()) { S.bankAsked = true; return; }
    S.bankAsked = true;
    try { if (typeof loadBank === 'function') loadBank('chant'); } catch (_) { }
  }
  function fileOf(key) {
    for (var i = 0; i < TRACKS.length; i++) if (TRACKS[i].key === key) return TRACKS[i].file;
    return null;
  }
  function pieceOf(key) {
    if (!key) return '';
    for (var i = 0; i < TRACKS.length; i++) if (TRACKS[i].key === key) return TRACKS[i].piece;
    return key.split('_')[0];            /* a future b_owner_* key still groups by its first field */
  }

  /* ---- deterministic draws: a pure hash of (world seed, monastery, pass number) ---- */
  function worldSeed() {
    try {
      var st = root.PE_WINDOW && root.PE_WINDOW.state();
      if (st && st.seed != null) return st.seed | 0;
    } catch (_) { }
    return 1415;                         /* the same default PE_WINDOW.create uses */
  }
  function strHash(s) {
    var h = 2166136261;
    for (var i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
    return h >>> 0;
  }
  function h2(a, b) {
    var h = (Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263)) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177); h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  }
  function monoKey(b) {
    if (!b) return '-';
    if (b.enc != null) return 'e' + b.enc;
    return 'p' + Math.round(b.cx) + ':' + Math.round(b.cy);
  }
  function draw(n, purpose) {
    var k = monoKey(S.near && S.near.b);
    if (S.mono !== k) { S.mono = k; S.base = (worldSeed() ^ strHash(k)) >>> 0; }
    return h2(S.base ^ Math.imul(n | 0, 2654435761), purpose | 0);
  }

  /* the monasteries of the running world: player-built ones and the map stations (scenery + use) */
  function scan() {
    var list = [];
    try {
      if (typeof buildings !== 'undefined') for (var i = 0; i < buildings.length; i++) {
        var b = buildings[i];
        if (!b || b.dead || b.type !== 'monastery') continue;
        if (b.scenery && !b.use && !b.free && !b.fort) continue;
        list.push(b);
      }
    } catch (_) { }
    S.list = list;
  }
  /* the closest own, trained, living unit to any monastery wall; enemies, hired units,
     conscripts and garrisoned units never count */
  function closest() {
    var best = null;
    if (!S.list || typeof units === 'undefined') return null;
    for (var i = 0; i < S.list.length; i++) {
      var b = S.list[i], half = (b.size || 3) / 2;
      for (var j = 0; j < units.length; j++) {
        var u = units[j];
        if (u.team !== 0 || u.dead || u.garrisoned || u.animal) continue;
        if (u.hired || u.conscript) continue;
        var d = Math.hypot(u.x - b.cx, u.y - b.cy) - half;
        if (d < 0) d = 0;
        if (!best || d < best.d) best = { b: b, u: u, d: d };
      }
    }
    return best;
  }
  function smooth(f) {
    if (f <= 0) return 0;
    if (f >= 1) return 1;
    return f * f * (3 - 2 * f);
  }
  function ensureGain() {
    var a = ctx();
    if (!a) return false;
    if (S.gain) return true;
    try {
      S.gain = a.createGain();
      S.gain.gain.value = 0;
      var g = gate();
      if (!g) return false;
      S.gain.connect(g);
      return true;
    } catch (_) { S.gain = null; return false; }
  }
  function stopSource() {
    if (S.src) {
      try { S.src.stop(0); } catch (_) { }
      try { S.src.disconnect(); } catch (_) { }
      S.src = null;
    }
    S.key = null;
    S.full = false;
  }
  function restart() {
    stopSource();
    S.restUntil = now() + K.restMin + draw(S.plays, 3) * (K.restMax - K.restMin);
  }
  /* the longest render of any loaded piece other than the one just heard */
  function fullPool(lastKey) {
    var lp = pieceOf(lastKey), pool = [];
    for (var i = 0; i < TRACKS.length; i++) {
      var t = TRACKS[i];
      if (entry(t.key) && t.key !== lastKey && pieceOf(t.key) !== lp) pool.push(t);
    }
    return pool;
  }
  function longest(list) {
    var best = null;
    for (var i = 0; i < list.length; i++) {
      var e = entry(list[i].key);
      if (!e) continue;
      for (var j = 0; j < e.bufs.length; j++) {
        var b = e.bufs[j], dur = b.duration || 0;
        if (!best || dur > best.dur) best = { t: list[i], buf: b, dur: dur };
      }
    }
    return best;
  }
  function start() {
    if (!running() || ready() < 1 || !ensureGain()) { askBank(); return false; }
    var n = S.plays + 1, full = false, pick = null, buf = null;
    if (n >= S.nextSub) {
      var f = longest(fullPool(S.lastKey));   /* due: substitute a different full piece */
      if (f) { pick = f.t; buf = f.buf; full = true; }
    }
    if (!full) {
      var last2 = S.hist.slice(-2), pool = [];
      for (var i = 0; i < TRACKS.length; i++) {
        var t = TRACKS[i];
        if (entry(t.key) && last2.indexOf(t.key) < 0) pool.push(t);
      }
      if (!pool.length) for (var j = 0; j < TRACKS.length; j++) if (entry(TRACKS[j].key)) pool.push(TRACKS[j]);
      if (!pool.length) return false;
      pick = pool[Math.floor(draw(n, 1) * pool.length) % pool.length];
      var e = entry(pick.key);
      buf = e.bufs[Math.floor(draw(n, 5) * e.bufs.length) % e.bufs.length];
      if (n >= S.nextSub) S.nextSub = n;   /* due, but no other piece is loaded: try again next pass */
    }
    var src;
    try { src = ctx().createBufferSource(); } catch (_) { return false; }
    src.buffer = buf;
    src.loop = false;
    S.rate = full ? 1 : 1 + (draw(n, 2) * 2 - 1) * K.rateJitter;
    try { src.playbackRate.value = S.rate; } catch (_) { }
    S.level = 0;                              /* the source starts under a faded-in gain, never at full */
    if (S.gain) { try { S.gain.gain.value = 0; } catch (_) { } }
    try { src.connect(S.gain); src.start(0, 0); } catch (_) {
      try { src.disconnect(); } catch (__) { }
      return false;
    }
    S.src = src;
    S.key = pick.key;
    S.lastKey = pick.key;
    S.full = full;
    if (full) {
      S.subs++;
      S.nextSub = n + K.subEvery + (Math.floor(draw(n, 4) * (K.subJitter * 2 + 1)) - K.subJitter);
    }
    S.endsAt = now() + (buf.duration || 0) / S.rate;
    S.restUntil = 0;
    S.plays = n;
    S.hist.push(pick.key);
    if (S.hist.length > 2) S.hist.shift();
    return true;
  }

  function tick() {
    try {
      var a = ctx(), t = now();
      if (!a) { stopSource(); S.level = 0; return; }
      if (!running()) {            /* blocked autoplay / paused context: stay silent, no error */
        stopSource();
        S.level = 0;
        if (S.gain) S.gain.gain.value = 0;
        return;
      }
      if (!S.list || t >= S.scanT || S.scanT - t > 2) { scan(); S.scanT = t + K.scan; }
      if (!S.list.length) { restart(); S.level = 0; if (S.gain) S.gain.gain.value = 0; return; }
      var near = closest(); S.near = near;
      var inside = !!(near && near.d <= K.radius);
      if (inside) askBank();

      var dt = S.prevT ? t - S.prevT : 0.05;
      if (!(dt > 0) || dt > 0.25) dt = 0.05;
      S.prevT = t;

      var top = K.vol * volScale(), target = 0;
      if (inside) {
        target = top * smooth((K.radius - near.d) / (K.radius - K.full));
        if (S.src && S.endsAt > 0 && t > S.endsAt - 1.5) target *= Math.max(0, (S.endsAt - t) / 1.5);
      }
      S.target = target;
      var step = top * dt / K.fade;
      if (target > S.level) S.level = Math.min(target, S.level + step);
      else if (target < S.level) S.level = Math.max(target, S.level - step);
      if (S.level < 0.0005) S.level = 0;
      if (S.gain) S.gain.gain.value = S.level;

      if (S.src && (t >= S.endsAt || (!inside && S.level <= 0))) restart();
      if (!S.src && inside && t >= S.restUntil) start();
    } catch (_) {
      /* audio must never take the game down */
      try { stopSource(); } catch (__) { }
      S.level = 0;
      try { if (S.gain) S.gain.gain.value = 0; } catch (__) { }
    }
  }

  function state() {
    return {
      active: !!S.src, playing: !!S.src, key: S.key, file: fileOf(S.key),
      piece: pieceOf(S.key), level: S.level, target: S.target, restUntil: S.restUntil,
      plays: S.plays, history: S.hist.slice(), rate: S.rate, ready: ready(), audio: running(),
      radius: K.radius, full: K.full, fullPass: S.full, subs: S.subs, nextSub: S.nextSub,
      restMin: K.restMin, restMax: K.restMax, time: now(), endsAt: S.endsAt
    };
  }
  function endNow() { if (S.src) restart(); }
  function stop() {
    stopSource();
    S.level = 0; S.target = 0; S.endsAt = 0; S.restUntil = 0;
    S.list = null; S.scanT = 0; S.prevT = 0; S.near = null;
    if (S.gain) { try { S.gain.gain.value = 0; } catch (_) { } }
  }
  function reset() {
    stop();
    S.plays = 0; S.subs = 0; S.nextSub = K.subEvery; S.full = false; S.lastKey = null;
    S.hist = []; S.prevT = 0; S.scanT = 0; S.list = null; S.mono = ''; S.base = 0;
    S.bankAsked = ready() > 0;
  }

  root.PE_CHANT = {
    K: K,
    tracks: TRACKS.map(function (t) { return { key: t.key, piece: t.piece, file: t.file, what: t.what }; }),
    tick: tick,
    state: state,
    ready: ready,
    stop: stop,
    _end: endNow,
    _reset: reset
  };
})(typeof self !== 'undefined' ? self : this);
