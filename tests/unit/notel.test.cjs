/* notel.js: PE_NOTEL() blocks every send to the production Workers for automation / dev runs, never for the real apps; ?telforce re-enables sending only
   to a given non-production endpoint (docs/TELEMETRY_TESTING.md). The real script is run in a bare vm context per case (no DOM needed). */
'use strict';
var H = require('./harness.cjs'), test = H.test, vm = require('vm'), fs = require('fs'), path = require('path');
var SRC = fs.readFileSync(path.join(__dirname, '..', '..', 'ios', 'WebGame', 'notel.js'), 'utf8');
var PROD_STATS = 'https://medieval-ages-stats.iamrapidrocket.workers.dev', PROD_PLAY = 'https://medieval-ages-play.iamrapidrocket.workers.dev';

/* o: { url, webdriver, ls: {k:v}, native: [flag names], oelog } */
function page(o) {
  o = o || {};
  var u = new URL(o.url || 'https://medieval-ages.pages.dev/play'), store = Object.assign({}, o.ls || {});
  var w = {
    location: { href: u.href, protocol: u.protocol, hostname: u.hostname === '' ? '' : u.hostname, search: u.search, hash: u.hash },
    navigator: { webdriver: o.webdriver === undefined ? false : o.webdriver },
    localStorage: { getItem: function (k) { return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; } },
    URL: URL, decodeURIComponent: decodeURIComponent, RegExp: RegExp
  };
  (o.native || []).forEach(function (f) { w[f] = true; });
  if (o.oelog) w.webkit = { messageHandlers: { oelog: {} } };
  w.window = w;
  vm.runInNewContext(SRC, w, { filename: 'notel.js' });
  return w.PE_NOTEL;
}

test('a real browser on the live site is not blocked and keeps the production URLs', function (t) {
  var n = page();
  t.eq(n(), false, 'PE_NOTEL()'); t.eq(n.why(), '', 'why');
  t.eq(n.url(PROD_STATS), PROD_STATS, 'stats url'); t.eq(n.url(PROD_PLAY), PROD_PLAY, 'play url');
  t.eq(n.url(PROD_STATS, 'https://mock.test'), 'https://mock.test', 'an explicit override still wins in a real run');
});
test('navigator.webdriver === true blocks (and only === true)', function (t) {
  var n = page({ webdriver: true }); t.eq(n(), true, 'blocked'); t.eq(n.why(), 'webdriver', 'why'); t.eq(n.url(PROD_STATS), '', 'no stats url'); t.eq(n.url(PROD_PLAY, 'https://x.test'), '', 'an override does not lift it either');
  t.eq(page({ webdriver: 1 })(), false, 'truthy but not true is not automation');
  t.eq(page({ webdriver: undefined })(), false, 'a browser without the flag');
});
test('?notel in the query or the hash, localStorage pe_notel=1', function (t) {
  t.eq(page({ url: 'https://medieval-ages.pages.dev/play?notel' })(), true, '?notel');
  t.eq(page({ url: 'https://medieval-ages.pages.dev/play?a=1&notel=1' })(), true, '&notel=1');
  t.eq(page({ url: 'https://medieval-ages.pages.dev/play#menu&notel' })(), true, '#notel');
  t.eq(page({ url: 'https://medieval-ages.pages.dev/play?notelx=1' })(), false, 'a longer parameter name is not ?notel');
  t.eq(page({ ls: { pe_notel: '1' } })(), true, 'pe_notel=1'); t.eq(page({ ls: { pe_notel: '0' } })(), false, 'pe_notel=0');
});
test('localhost and test hosts are blocked outside the apps', function (t) {
  ['http://localhost:8123/index.html', 'http://127.0.0.1:8000/', 'http://[::1]:8000/', 'http://qa.test/', 'http://game.localhost/'].forEach(function (u) { t.eq(page({ url: u })(), true, u); });
  t.eq(page({ url: 'http://localhost:8123/', native: ['OE_NATIVE_INTRO'] })(), false, 'localhost inside a native shell');
});
test('file:// is blocked outside the apps and open inside every native shell', function (t) {
  var f = 'file:///Users/x/ios/WebGame/index.html';
  t.eq(page({ url: f })(), true, 'a plain file:// page'); t.eq(page({ url: f }).why(), 'file', 'why');
  t.eq(page({ url: f, native: ['OE_NATIVE_INTRO'] })(), false, 'iOS (OE_NATIVE_INTRO)');
  t.eq(page({ url: f, native: ['OE_NATIVE_INTRO', 'OE_MAC'] })(), false, 'Mac (OE_MAC)');
  t.eq(page({ url: f, native: ['OEAndroid'] })(), false, 'Android (OEAndroid)');
  t.eq(page({ url: f, oelog: true })(), false, 'a webkit oelog handler counts as native');
  t.eq(page({ url: f, native: ['OE_NATIVE'] })(), false, 'OE_NATIVE (signin.js marker)');
  t.eq(page({ url: 'https://appassets.androidplatform.net/game/index.html', native: ['OE_NATIVE_INTRO'] })(), false, 'Android app origin');
  t.eq(page({ url: 'https://appassets.androidplatform.net/game/index.html' })(), false, 'Android origin without flags (late bridge) is never blocked by host');
});
test('automation, ?notel and pe_notel block even inside a native shell', function (t) {
  var f = 'file:///a/index.html';
  t.eq(page({ url: f, native: ['OE_NATIVE_INTRO'], webdriver: true })(), true, 'webdriver');
  t.eq(page({ url: f + '?notel', native: ['OE_NATIVE_INTRO'] })(), true, '?notel');
  t.eq(page({ url: f, native: ['OE_NATIVE_INTRO'], ls: { pe_notel: '1' } })(), true, 'pe_notel');
});
test('?telforce=<endpoint> lifts the block only toward that endpoint', function (t) {
  var n = page({ webdriver: true, url: 'http://127.0.0.1:9001/index.html?telforce=http%3A%2F%2F127.0.0.1%3A9001%2F' });
  t.eq(n(), false, 'sending allowed'); t.eq(n.url(PROD_STATS), 'http://127.0.0.1:9001', 'stats goes to the mock, slash cut');
  t.eq(n.url(PROD_PLAY), 'http://127.0.0.1:9001', 'play also goes ONLY to the forced endpoint');
  t.eq(n.url(PROD_PLAY, 'https://other.test'), 'https://other.test', 'an explicit non-production override (a test mock Worker) wins for its own Worker');
  t.eq(n.url(PROD_PLAY, PROD_PLAY), 'http://127.0.0.1:9001', 'a production override never does');
  t.eq(page({ webdriver: true, ls: { pe_telforce: 'https://tel-mock.test' } }).url(PROD_STATS), 'https://tel-mock.test', 'localStorage form');
});
test('telforce never points at a production host', function (t) {
  [PROD_STATS, PROD_PLAY, 'https://anything.workers.dev', 'https://medieval-ages-stats.example.com', 'not a url', 'ftp://x.test'].forEach(function (e) {
    var n = page({ webdriver: true, ls: { pe_telforce: e } }); t.eq(n(), true, 'still blocked for ' + e); t.eq(n.url(PROD_STATS), '', 'no url for ' + e);
  });
});
test('telforce=1 allows only an explicit non-production override', function (t) {
  var n = page({ webdriver: true, ls: { pe_telforce: '1' } });
  t.eq(n(), false, 'unblocked'); t.eq(n.url(PROD_STATS), '', 'no override: nothing is sent, the production default is never used');
  t.eq(n.url(PROD_PLAY, 'http://127.0.0.1:7/'), 'http://127.0.0.1:7/', 'a mock override');
  t.eq(n.url(PROD_PLAY, PROD_PLAY), '', 'a production override is refused');
});
test('PE_NOTEL.isProd', function (t) {
  var n = page();
  t.eq(n.isProd(PROD_STATS), true, 'stats'); t.eq(n.isProd(PROD_PLAY), true, 'play'); t.eq(n.isProd('https://a.b.workers.dev/x'), true, 'any workers.dev');
  t.eq(n.isProd('http://127.0.0.1:8000'), false, 'loopback'); t.eq(n.isProd('https://tel-mock.test'), false, 'mock'); t.eq(n.isProd(''), true, 'empty counts as production');
});

H.run();
