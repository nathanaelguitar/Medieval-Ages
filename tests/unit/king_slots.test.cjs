/* king_slots.test.cjs: the king economy's catalog slot vocabulary against the client's drawable slots.
   king-worker/catalog/items.json and relics.json use server slot names (garment, helm, crown, ship ...); king.js
   wears exactly SLOTS. PE_KING.CATALOG_SLOT_MAP is the one table between them ('none' = documented, not wearable yet).
   These tests load the real catalogs and the real table: a new catalog slot, a stale map row, an invented client slot
   or an undocumented 'none' fails here instead of surfacing when a purchase has to land in a slot. */
'use strict';
var fs = require('fs'), path = require('path'), H = require('./harness.cjs'), test = H.test;
var ROOT = path.resolve(__dirname, '..', '..');

function readCatalog(file, key) {
  var d = JSON.parse(fs.readFileSync(path.join(ROOT, 'king-worker', 'catalog', file), 'utf8'));
  return { name: file, list: d[key] };
}
var CATALOGS = [readCatalog('items.json', 'items'), readCatalog('relics.json', 'relics')];

/* the table lives in the game script; load that script, not a copy of the table */
var ctx = H.makeContext({ engine: false, dom: false, random: 'allow' });
H.load(ctx, 'king.js');
var K = H.ev(ctx, 'PE_KING');
var MAP = K.CATALOG_SLOT_MAP, WHY = K.CATALOG_SLOT_NONE_WHY;
var NONE = 'none';

function catalogSlots() {
  var use = {};
  CATALOGS.forEach(function (cat) {
    cat.list.forEach(function (it) { (use[it.slot] = use[it.slot] || []).push(cat.name + ':' + it.id); });
  });
  return use;
}

test('coverage: every catalog slot has one map row and every map row is used by a catalog (no stale rows)', function (t) {
  t.ok(MAP && typeof MAP === 'object' && !Array.isArray(MAP), 'PE_KING.CATALOG_SLOT_MAP is exported');
  t.ok(WHY && typeof WHY === 'object' && !Array.isArray(WHY), 'PE_KING.CATALOG_SLOT_NONE_WHY is exported');
  CATALOGS.forEach(function (cat) { t.ok(Array.isArray(cat.list) && cat.list.length > 0, cat.name + ' has items'); });
  t.gt(Object.keys(MAP).length, 0, 'the map is not empty');

  var use = catalogSlots(), missing = [], stale = [];
  Object.keys(use).forEach(function (slot) {
    if (!Object.prototype.hasOwnProperty.call(MAP, slot)) missing.push(slot + ' (' + use[slot].join(', ') + ')');
  });
  Object.keys(MAP).forEach(function (slot) { if (!use[slot]) stale.push(slot); });
  t.none(missing, 'catalog slots missing from PE_KING.CATALOG_SLOT_MAP; add a row and mirror it in docs/KING_RELICS.md');
  t.none(stale, 'CATALOG_SLOT_MAP rows with no catalog item; remove the row or the catalogs lost an item');
});

test('destinations: every mapped client slot is a real SLOTS entry, and none is not a client slot', function (t) {
  var bad = [], values = [];
  Object.keys(MAP).forEach(function (slot) {
    var v = MAP[slot];
    values.push(v);
    if (typeof v !== 'string' || (v !== NONE && K.SLOTS.indexOf(v) < 0)) bad.push(slot + ' -> ' + JSON.stringify(v));
  });
  t.none(bad, 'map destinations must be "none" or one of PE_KING.SLOTS');
  t.ok(K.SLOTS.indexOf(NONE) < 0, '"none" is a documented sentinel, never a drawable client slot');
  t.eq(values.filter(function (v) { return v === NONE; }).length, Object.keys(WHY).length, 'every none destination has a why entry');
});

test('items: every catalog item resolves to a client slot or to a documented none; nothing is dropped', function (t) {
  var unresolved = [], undocumented = [], extraWhy = [];
  Object.keys(WHY).forEach(function (slot) { if (MAP[slot] !== NONE) extraWhy.push(slot + ' -> ' + JSON.stringify(MAP[slot])); });
  CATALOGS.forEach(function (cat) {
    cat.list.forEach(function (it) {
      var where = cat.name + ':' + it.id + ' (slot ' + JSON.stringify(it.slot) + ')';
      if (!it.slot || !Object.prototype.hasOwnProperty.call(MAP, it.slot)) { unresolved.push(where); return; }
      var v = MAP[it.slot];
      if (v === NONE) { if (!WHY[it.slot] || !String(WHY[it.slot]).trim()) undocumented.push(where); }
      else if (K.SLOTS.indexOf(v) < 0) unresolved.push(where + ' -> ' + JSON.stringify(v));
    });
  });
  t.none(unresolved, 'catalog items with no destination');
  t.none(undocumented, 'catalog items in a none slot without a written reason');
  t.none(extraWhy, 'CATALOG_SLOT_NONE_WHY explains slots that are not none');
});

H.run();
