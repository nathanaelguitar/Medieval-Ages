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
    scan: 0.25         // seconds between monastery-list refreshes
  };
  /* the four loop recordings named in the task: the two pieces and their Logic renders */
  var TRACKS = [
    { key: 'a_monks_unison_loop', file: 'a_monks_unison_loop.ogg', what: 'Salve Regina, six monks' },
    { key: 'a_monks_unison_logic_loop', file: 'a_monks_unison_logic_loop.ogg', what: 'Salve Regina, Logic render' },
    { key: 'b_drone_unison_loop', file: 'b_drone_unison_loop.ogg', what: 'Kyrie over the D drone' },
    { key: 'b_drone_unison_logic_loop', file: 'b_drone_unison_logic_loop.ogg', what: 'Kyrie, Logic render' }
  ];
  var S = {
    src: null, gain: null, key: null, level: 0, target: 0, endsAt: 0, restUntil: 0,
    plays: 0, hist: [], rate: 1, prevT: 0, scanT: 0, list: null, bankAsked: false
  };

  function now() { return typeof time === 'number' ? time : 0; }
  function rnd() {
    try { if (root.PE_MP && PE_MP.fxRand) return PE_MP.fxRand(); } catch (_) { }
    return Math.random();
  }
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
  }
  function restart() {
    stopSource();
    S.restUntil = now() + K.restMin + rnd() * (K.restMax - K.restMin);
  }
  function start() {
    if (!running() || ready() < 1 || !ensureGain()) { askBank(); return false; }
    var last2 = S.hist.slice(-2), pool = [];
    for (var i = 0; i < TRACKS.length; i++) {
      var t = TRACKS[i];
      if (entry(t.key) && last2.indexOf(t.key) < 0) pool.push(t);
    }
    if (!pool.length) for (var j = 0; j < TRACKS.length; j++) if (entry(TRACKS[j].key)) pool.push(TRACKS[j]);
    if (!pool.length) return false;
    var pick = pool[Math.floor(rnd() * pool.length) % pool.length], e = entry(pick.key);
    var buf = e.bufs[Math.floor(rnd() * e.bufs.length) % e.bufs.length];
    var src;
    try { src = ctx().createBufferSource(); } catch (_) { return false; }
    src.buffer = buf;
    src.loop = false;
    S.rate = 1 + (rnd() * 2 - 1) * K.rateJitter;
    try { src.playbackRate.value = S.rate; } catch (_) { }
    S.level = 0;                              /* the source starts under a faded-in gain, never at full */
    if (S.gain) { try { S.gain.gain.value = 0; } catch (_) { } }
    try { src.connect(S.gain); src.start(0, 0); } catch (_) {
      try { src.disconnect(); } catch (__) { }
      return false;
    }
    S.src = src;
    S.key = pick.key;
    S.endsAt = now() + (buf.duration || 0) / S.rate;
    S.restUntil = 0;
    S.plays++;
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
      var near = closest(), inside = !!(near && near.d <= K.radius);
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
      level: S.level, target: S.target, restUntil: S.restUntil, plays: S.plays,
      history: S.hist.slice(), rate: S.rate, ready: ready(), audio: running(),
      radius: K.radius, full: K.full, restMin: K.restMin, restMax: K.restMax,
      time: now(), endsAt: S.endsAt
    };
  }
  function endNow() { if (S.src) restart(); }
  function stop() {
    stopSource();
    S.level = 0; S.target = 0; S.endsAt = 0; S.restUntil = 0;
    S.list = null; S.scanT = 0; S.prevT = 0;
    if (S.gain) { try { S.gain.gain.value = 0; } catch (_) { } }
  }
  function reset() {
    stop();
    S.plays = 0;
    S.hist = []; S.prevT = 0; S.scanT = 0; S.list = null; S.bankAsked = ready() > 0;
  }

  root.PE_CHANT = {
    K: K,
    tracks: TRACKS.map(function (t) { return { key: t.key, file: t.file, what: t.what }; }),
    tick: tick,
    state: state,
    ready: ready,
    stop: stop,
    _end: endNow,
    _reset: reset
  };
})(typeof self !== 'undefined' ? self : this);
