// Spanish coverage for the king screen (king.js). The es_audit walks index.html and campaign_hyw.js only, so the wardrobe
// was half Spanish: "Regal" had an entry and "Stout" did not. This loads king.js the way the page does and asks for every
// item name, every item description, every identity, every realm name, and every literal passed to tr(), then checks each
// one against window.ES. Zero missing expected.
// Usage:  NODE_PATH=/usr/share/nodejs node tests/i18n/king_es.cjs [path/to/ios/WebGame]
const fs = require('fs');
const path = require('path');
const W = (process.argv[2] && !process.argv[2].startsWith('--') ? process.argv[2] : path.join(__dirname, '..', '..', 'ios', 'WebGame')).replace(/\/?$/, '/');

// the page's globals, just enough for king.js to load: it guards every DOM call with typeof document, so a bare window works
const win = {};
new Function('window', fs.readFileSync(W + 'king.js', 'utf8'))(win);
new Function('window', fs.readFileSync(W + 'lang_es.js', 'utf8'))(win);
const K = win.PE_KING, ES = win.ES || {};
if (!K) { console.log('FAIL king.js did not define PE_KING'); process.exit(1); }

const miss = [];
const want = (tag, id, s) => { if (typeof s === 'string' && /[A-Za-z]{2}/.test(s) && !ES[s]) miss.push([tag, id, s]); };
for (const id of Object.keys(K.ITEMS)) { const it = K.ITEMS[id]; want('item name', id, it.name); want('item desc', id, it.desc); }
for (const id of Object.keys(K.IDENTITIES)) { const d = K.IDENTITIES[id]; want('identity name', id, d.name); want('identity desc', id, d.desc); }
for (const c of Object.keys(K.CIVS)) want('realm', c, K.CIVS[c].name);

// every literal handed to tr() in king.js (labels, toasts, the aura line, the recovery lines)
let trKeys = 0;
try {
  const acorn = require('acorn'), walk = require('acorn-walk');
  const ast = acorn.parse(fs.readFileSync(W + 'king.js', 'utf8'), { ecmaVersion: 2022, allowReturnOutsideFunction: true });
  const lit = (n, out) => {   // all string shapes an expression can take; a dynamic part makes it unwritable and is skipped
    if (!n) return out;
    if (n.type === 'Literal') { if (typeof n.value === 'string') out.push(n.value); return out; }
    if (n.type === 'TemplateLiteral') { out.push(n.quasis.map(q => q.value.cooked).join('{0}')); return out; }
    if (n.type === 'BinaryExpression' && n.operator === '+') { const a = lit(n.left, []), b = lit(n.right, []); for (const x of a) for (const y of b) out.push(x + y); return out; }
    if (n.type === 'ConditionalExpression') { lit(n.consequent, out); lit(n.alternate, out); return out; }
    return out;
  };
  walk.simple(ast, { CallExpression(n) {
    if (n.callee.type !== 'Identifier' || (n.callee.name !== 'tr' && n.callee.name !== 'trx')) return;
    for (const s of lit(n.arguments[0], [])) { trKeys++; want('tr()', '', s); }
  } });
} catch (e) {
  console.log('WARNING acorn not available (' + e.message + '): the tr() literal scan did not run, only the tables were checked');
}

console.log('king.js strings: items ' + Object.keys(K.ITEMS).length + ' identities ' + Object.keys(K.IDENTITIES).length +
  ' realms ' + Object.keys(K.CIVS).length + ' tr() keys ' + trKeys + ' | missing from ES: ' + miss.length);
for (const [tag, id, s] of miss) console.log('MISSING [' + tag + (id ? ' ' + id : '') + '] ' + s);
process.exit(miss.length ? 1 : 0);
