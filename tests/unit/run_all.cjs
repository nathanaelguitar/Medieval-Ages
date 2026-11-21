#!/usr/bin/env node
/* Runs every tests/unit/*.test.cjs in its own Node process, prints a summary table, exits non-zero on any failure (docs/UNIT_TESTS.md).
 *   node tests/unit/run_all.cjs            all files, 4 at a time
 *   node tests/unit/run_all.cjs -v         also print every test line
 *   node tests/unit/run_all.cjs home save  only files whose name contains one of the words
 */
'use strict';
var fs = require('fs'), path = require('path'), cp = require('child_process'), os = require('os');

var args = process.argv.slice(2), verbose = args.indexOf('-v') >= 0, words = args.filter(function (a) { return a[0] !== '-'; });
var dir = __dirname, files = fs.readdirSync(dir).filter(function (f) { return /\.test\.cjs$/.test(f) && (!words.length || words.some(function (w) { return f.indexOf(w) >= 0; })); }).sort();
var JOBS = Math.max(1, Math.min(4, os.cpus().length - 1));
/* static count of assertion call sites in a file (t.eq(...), assert.ok(...), ...): the executed count also counts every turn of a loop */
var SITE = /\b(?:t|assert)\.(?:ok|no|eq|ne|deep|notDeep|near|ge|gt|le|lt|none|throws|doesNotThrow|rejects|strictEqual|deepStrictEqual|notStrictEqual|notDeepStrictEqual|equal)\(|\bassert\(/g;

function runOne(f) {
  return new Promise(function (resolve) {
    var t0 = Date.now(), out = '', p = cp.spawn(process.execPath, [path.join(dir, f)], { cwd: path.resolve(dir, '..', '..') });
    p.stdout.on('data', function (d) { out += d; }); p.stderr.on('data', function (d) { out += d; });
    p.on('close', function (code) {
      var m = /__UNIT_RESULT__ (.*)$/m.exec(out), r = null; try { r = m && JSON.parse(m[1]); } catch (_) {}
      var sites = (fs.readFileSync(path.join(dir, f), 'utf8').match(SITE) || []).length;
      resolve({ file: f, code: code, out: out, r: r, ms: Date.now() - t0, sites: sites });
    });
  });
}
async function main() {
  var t0 = Date.now(), results = new Array(files.length), next = 0;
  async function worker() { while (next < files.length) { var i = next++; results[i] = await runOne(files[i]); } }
  var ws = []; for (var j = 0; j < JOBS; j++) ws.push(worker()); await Promise.all(ws);
  var tot = { tests: 0, passed: 0, failed: 0, xfail: 0, asserts: 0, sites: 0 }, bad = 0, known = {};
  function pad(s, n) { s = String(s); return s.length >= n ? s : s + ' '.repeat(n - s.length); }
  function lpad(s, n) { s = String(s); return s.length >= n ? s : ' '.repeat(n - s.length) + s; }
  console.log(pad('file', 26) + lpad('tests', 6) + lpad('pass', 6) + lpad('known', 7) + lpad('FAIL', 6) + lpad('asserts', 9) + lpad('sites', 7) + lpad('ms', 7));
  results.forEach(function (x) {
    var r = x.r;
    if (verbose || !r || r.failed || x.code) console.log(x.out.split('\n').filter(function (l) { return l.indexOf('__UNIT_RESULT__') < 0; }).join('\n'));
    if (!r) { bad++; console.log(pad(x.file, 26) + '  CRASHED (exit ' + x.code + ', no result line)'); return; }
    if (r.failed || x.code) bad++;
    (r.known || []).forEach(function (k) { known[k] = (known[k] || 0) + 1; });
    tot.tests += r.tests; tot.passed += r.passed; tot.failed += r.failed; tot.xfail += r.xfail; tot.asserts += r.asserts; tot.sites += x.sites;
    console.log(pad(x.file, 26) + lpad(r.tests, 6) + lpad(r.passed, 6) + lpad(r.xfail, 7) + lpad(r.failed, 6) + lpad(r.asserts, 9) + lpad(x.sites, 7) + lpad(x.ms, 7));
    r.fails.forEach(function (f) { console.log('    FAIL ' + f.name + '\n      ' + String(f.err).split('\n').slice(0, 6).join('\n      ')); });
  });
  console.log(pad('TOTAL', 26) + lpad(tot.tests, 6) + lpad(tot.passed, 6) + lpad(tot.xfail, 7) + lpad(tot.failed, 6) + lpad(tot.asserts, 9) + lpad(tot.sites, 7) + lpad(Date.now() - t0, 7));
  var kk = Object.keys(known).sort();
  console.log('\nasserts = assertion calls executed (loops count every turn); sites = assertion calls written in the source.');
  if (kk.length) console.log('known bugs reproduced (expected failures, docs/UNIT_TEST_FINDINGS.md): ' + kk.map(function (k) { return k + (known[k] > 1 ? ' x' + known[k] : ''); }).join(', '));
  console.log(bad ? '\nUNIT TESTS FAILED (' + bad + ' file' + (bad > 1 ? 's' : '') + ')' : '\nALL UNIT TESTS PASSED (' + files.length + ' files, ' + ((Date.now() - t0) / 1000).toFixed(1) + ' s)');
  process.exitCode = bad ? 1 : 0;
}
main();
