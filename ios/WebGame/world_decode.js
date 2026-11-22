/* Overworld bundle decoder (browser, WKWebView, Node). Spec: docs/OPEN_WORLD_DATA.md
 *   const w = await MAWorld.load('world/');          // fetch() the bundle files
 *   const w = await MAWorld.fromInline(window.MA_WORLD); // inlined script variant (works under file://)
 * Node: const w = await MAWorld.loadNode(dir)  (the file is plain script, not an ES module)
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(root);
  else root.MAWorld = factory(root);
})(typeof self !== 'undefined' ? self : (typeof globalThis !== 'undefined' ? globalThis : this), function (root) {
  'use strict';
  var IS_NODE = typeof process !== 'undefined' && process.versions && process.versions.node;

  async function inflate(u8) {                       // zlib-wrapped deflate
    if (IS_NODE) return new Uint8Array(require('zlib').inflateSync(Buffer.from(u8)));
    if (typeof DecompressionStream !== 'undefined') {
      var s = new Blob([u8]).stream().pipeThrough(new DecompressionStream('deflate'));
      return new Uint8Array(await new Response(s).arrayBuffer());
    }
    if (root.fflate) return root.fflate.unzlibSync(u8);   // fallback: https://github.com/101arrowz/fflate
    throw new Error('no inflate available (need DecompressionStream or fflate)');
  }
  function b64(s) {
    if (IS_NODE) return new Uint8Array(Buffer.from(s, 'base64'));
    var bin = atob(s), u = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
    return u;
  }

  function makeProj(man) {
    var p = man.projection, g = man.grid, R = p.R_km, rad = Math.PI / 180;
    var p1 = p.lat1 * rad, p2 = p.lat2 * rad, lon0 = p.lon0 * rad;
    var t = function (x) { return Math.tan(Math.PI / 4 + x / 2); };
    var n = Math.log(Math.cos(p1) / Math.cos(p2)) / Math.log(t(p2) / t(p1));
    var F = Math.cos(p1) * Math.pow(t(p1), n) / n;
    var rho0 = R * F / Math.pow(t(p.lat0 * rad), n);
    return {
      // lon/lat (deg) -> fractional cell coords [cx, cy]; cell (i,j) covers [i,i+1) x [j,j+1); centre = i+0.5
      project: function (lon, lat) {
        var rho = R * F / Math.pow(t(lat * rad), n), th = n * (lon * rad - lon0);
        var x = rho * Math.sin(th), y = rho0 - rho * Math.cos(th);
        return [(x - g.x0_km) / g.cell_km, (g.ytop_km - y) / g.cell_km];
      },
      unproject: function (cx, cy) {
        var x = g.x0_km + cx * g.cell_km, y = g.ytop_km - cy * g.cell_km;
        var dy = rho0 - y, rho = Math.hypot(x, dy), th = Math.atan2(x, dy);
        return [(lon0 + th / n) / rad, (2 * Math.atan(Math.pow(R * F / rho, 1 / n)) - Math.PI / 2) / rad];
      }
    };
  }

  async function build(man, bytesOf, nodesObj, geo) {
    var W = man.grid.width, H = man.grid.height, L = {};
    for (var k in man.layers) {
      if (k === 'lanes') continue;
      L[k] = await inflate(bytesOf(k));
      if (L[k].length !== W * H) throw new Error('layer size mismatch: ' + k);
    }
    var el = L.elev;                                  // undo horizontal delta (mod 256)
    for (var y = 0; y < H; y++) for (var x = 1; x < W; x++) el[y * W + x] = (el[y * W + x] + el[y * W + x - 1]) & 255;
    var lb = await inflate(bytesOf('lanes')), dv = new DataView(lb.buffer, lb.byteOffset, lb.byteLength);
    var nv = dv.getUint16(0, true), ne = dv.getUint16(2, true), o = 4;
    var vx = new Uint16Array(nv), vy = new Uint16Array(nv), ea = new Uint16Array(ne), eb = new Uint16Array(ne);
    for (var i = 0; i < nv; i++, o += 4) { vx[i] = dv.getUint16(o, true); vy[i] = dv.getUint16(o + 2, true); }
    for (i = 0; i < ne; i++, o += 4) { ea[i] = dv.getUint16(o, true); eb[i] = dv.getUint16(o + 2, true); }
    var P = makeProj(man), nav = man.nav_bits;
    /* Decoder patch (docs/OPEN_WORLD_DATA.md "Mountain passes", docs/UNIT_TEST_FINDINGS.md F1): the bake left the pass bit set on 14 edge cells of the corridors
       with the walk bit cleared: Brenner (478,370..372), St Gotthard (424,381..382; 423,383; 427..429,391..393), Roncesvalles (224,492), Perthus (316,499..500).
       A carved pass cell is walkable by definition, so set the walk bit wherever the pass bit is set (the bake data itself stays as it is). */
    var navBake = null;                                  // the layer as baked: the places (encounters.js) are seeded from it so their ids and positions do not move
    for (var pi = 0; pi < L.nav.length; pi++) if ((L.nav[pi] & nav.pass) !== 0 && (L.nav[pi] & nav.sail) === 0 && (L.nav[pi] & nav.walk) === 0) { if (!navBake) navBake = L.nav.slice(); L.nav[pi] |= nav.walk; }
    return {
      manifest: man, W: W, H: H, terrain: L.terrain, elev: L.elev, river: L.river, nav: L.nav, navBake: navBake || L.nav, region: L.region,
      nodes: nodesObj.nodes, admin1: nodesObj.admin1, rivers: geo.rivers, lakes: geo.lakes,
      lanes: { vx: vx, vy: vy, ea: ea, eb: eb },
      project: P.project, unproject: P.unproject,
      elevMeters: function (b) { return 4800 * (b / 255) * (b / 255); },
      isWalk: function (cx, cy) { return cx >= 0 && cy >= 0 && cx < W && cy < H && (L.nav[cy * W + cx] & nav.walk) !== 0; },
      isSail: function (cx, cy) { return cx >= 0 && cy >= 0 && cx < W && cy < H && (L.nav[cy * W + cx] & nav.sail) !== 0; }
    };
  }

  async function load(base) {
    if (base && base.slice(-1) !== '/') base += '/';
    var get = async function (f) { return new Uint8Array(await (await fetch(base + f)).arrayBuffer()); };
    var man = await (await fetch(base + 'manifest.json')).json();
    var nodes = await (await fetch(base + 'nodes.json')).json();
    var geo = await (await fetch(base + 'geo.json')).json();
    var buf = {};
    for (var k in man.layers) buf[k] = await get(man.layers[k].file);
    return build(man, function (k) { return buf[k]; }, nodes, geo);
  }
  async function fromInline(o) {
    return build(o.manifest, function (k) { return b64(k === 'lanes' ? o.lanes : o.layers[k]); }, o.nodes, o.geo);
  }
  async function loadNode(dir) {
    var fs = require('fs'), path = require('path');
    var rd = function (f) { return fs.readFileSync(path.join(dir, f)); };
    var man = JSON.parse(rd('manifest.json'));
    return build(man, function (k) { return new Uint8Array(rd(man.layers[k].file)); },
      JSON.parse(rd('nodes.json')), JSON.parse(rd('geo.json')));
  }
  var api = { load: load, fromInline: fromInline, loadNode: loadNode };

  return api;
});
