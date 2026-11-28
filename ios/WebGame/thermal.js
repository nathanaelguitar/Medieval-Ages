/* Medieval Ages: thermal and low-power state for the in-match banner (OEWebGame.m pushes it from NSProcessInfo; mpui.js poll reads it).
 *   PE_THERMAL.state     nominal | fair | serious | critical   (NSProcessInfoThermalState)
 *   PE_THERMAL.lowPower  NSProcessInfo.isLowPowerModeEnabled
 *   PE_THERMAL.set(int, lowPower)   what the native observer calls; an integer 0..3, or one of the names above
 *   PE_THERMAL.hot()                true for serious/critical
 * A browser (or an older native bundle that never pushes) keeps the nominal default, so nothing changes there. */
(function (root) {
  'use strict';
  var NAMES = ['nominal', 'fair', 'serious', 'critical'];
  var T = root.PE_THERMAL = {
    state: 'nominal',
    lowPower: false,
    set: function (state, low) {
      var s = typeof state === 'number' ? (NAMES[state] || 'nominal') : String(state || 'nominal');
      T.state = NAMES.indexOf(s) >= 0 ? s : 'nominal';
      T.lowPower = !!low;
      return T;
    },
    hot: function () { return T.state === 'serious' || T.state === 'critical'; }
  };
})(window);
