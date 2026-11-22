/* NEW CIV BANNERS (Italy, Portugal), registered for the civ agents; NOT loaded by index.html yet (wire nothing until the civ lands).
   PE_BANNERS_NEW.<civ> = { herald, arms, name_en, name_es, mainColour, tint, tintFill, tintCandidates, history }
     herald      the picker / card banner, 163x256 swallow-tail like img/herald_france.png (the same file serves PICK_ARMS and CIV_ARMS)
     arms        the picker's one-line label (ARMS_TXT)
     mainColour  the banner's dominant colour (cloth)
     tint        the chosen UNIT tint: 'blue' | 'red' use the baked sprite colours; any other name needs TINT_FILL[name] = tintFill (runtime mask tint, like PE_HRE.setTint)
   Owner rule 2026-11-21: historic banner per civ, then a tint that goes well with the banner colour; the tint is only the team colour on the sprites.
   Reasoning and screenshots: docs/OVERWORLD_DESIGN.md, section "Italy and Portugal banners and tints". */
(function (root) {
  'use strict';
  var B = {
    italy: {
      herald: 'img/herald_italy.png',
      arms: 'Cross of St George',
      arms_es: 'Cruz de San Jorge',
      name_en: 'Italy', name_es: 'Italia',
      mainColour: 'white with a red cross (argent, a cross gules)',
      tint: 'blue', tintFill: null,                                  /* baked blue sprites; foe red (England) */
      tintCandidates: { blue: '#3060c0', green: '#2f8a4a', black: '#2b2b2e' },   /* tested: blue picked (docs/OVERWORLD_DESIGN.md) */
      history: 'Genoa: argent a cross gules, the commune banner (insigna cruxata) documented from 1218, painted on Genoese pavises; Venice (gold winged lion on red) is the alternative.'
    },
    portugal: {
      herald: 'img/herald_portugal.png',
      arms: 'Royal Arms of Portugal',
      arms_es: 'Armas Reales de Portugal',
      name_en: 'Portugal', name_es: 'Portugal',
      mainColour: 'white with the royal arms (five blue quinas, red bordure with seven gold castles)',
      tint: 'red', tintFill: null,                                   /* baked red sprites (the runtime mask tint); foe blue */
      tintCandidates: { red: '#e04a4a', green: '#2f8a4a', gold: '#e6b422' },     /* tested: red picked (docs/OVERWORLD_DESIGN.md) */
      history: 'Royal arms as reformed by Joao II in 1485 (all five escutcheons upright, five bezants each, no Avis cross, seven castles); the pre-1485 arms had the two side escutcheons sideways and the green Avis cross.'
    }
  };
  root.PE_BANNERS_NEW = B;
})(typeof window !== 'undefined' ? window : this);
