/* Civ themes: the pure selection logic of the background music's calm slots (docs/SOUND_DESIGN.md "Civ themes"; index.html soundtrack).
 *
 *   CIV.<id>.theme = 'music_spa'      a civ declares its theme as the name of its track file: audio/music_spa.js registers window.PE_TRACKS['spa'].
 *   PE_CIVTHEME.key(theme)            'music_spa' -> 'spa' (the track key playTrack / loadTrack use), '' for no theme
 *   PE_CIVTHEME.want(theme, slot, fallback, broken)
 *                                     which track a calm slot wants. slot is how many calm pieces (a dusk piece or the theme) have STARTED since the world began
 *                                     (index.html themeSlot, reset to 0 when a new roam world begins). Slot 0 and every 2nd slot after it (0, 2, 4 ...) is the theme, the
 *                                     others are `fallback` (the dusk piece whose turn it is). A civ without a theme, and a theme whose file failed to load (broken),
 *                                     get `fallback`: the rotation of the other civs is untouched.
 *   PE_CIVTHEME.EVERY                 2: the theme takes every 2nd calm slot
 * The battle march is not a calm slot: it still takes over whenever people fight (musicWant), the theme fades out for it like a dusk piece does. */
(function (root) {
  'use strict';
  var EVERY = 2;
  function key(theme) { return typeof theme === 'string' && /^music_[a-z0-9_]+$/.test(theme) ? theme.slice(6) : ''; }
  function want(theme, slot, fallback, broken) {
    var k = key(theme);
    if (!k || broken) return fallback;
    return (slot | 0) % EVERY === 0 ? k : fallback;
  }
  root.PE_CIVTHEME = { key: key, want: want, EVERY: EVERY };
})(typeof self !== 'undefined' ? self : this);
