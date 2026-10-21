# El Cid Campeador (history Short, ES main + EN adaptation)

Third episode (owner, 2026-10-20): Rodrigo Díaz de Vivar, c. 1043-1099. Spanish is the main cut (Colombian register,
usted); English the adaptation. No El Cid campaign or Castilian civ exists, so the battles are staged in skirmish with
the game's 12th-century knights, men-at-arms and crossbowmen (scenes_cid.py, plain team-colour standards: no
heraldry in the 11th century), and the close is "build your own kingdom", not "play the campaign". No guns.
Outputs: art/out/promo/elcid/es (post first), .../en (days later).

Arc: the hook (the corpse-rider legend) -> who he was -> Campeador under Sancho II (game: the charge) -> exiled by
Alfonso VI, 1081 -> soldier of fortune for the Muslim king of Zaragoza, even against Christians (game: the field) ->
"el Cid", from the Arabic for lord -> Valencia, 1094 -> his death, 1099 -> the legend of Babieca, told as legend (game:
the besiegers' rout) -> the fact: Valencia fell in 1102 -> the game: a kingdom (village) -> end card.

## Shots

c_legend (hook) | c_young | cid_charge (game) | c_exile | c_zaragoza | cid_field (game) | c_zaragoza (second half) |
c_valencia (VALENCIA 1094) | c_death | c_legend (second half) | c_flee (the music's rise) | cid_rout (game) |
c_valencia (second half) | cid_kingdom (game) | end card ("Arme su propio reino. ¿Hasta dónde llegaría?").

Music: the game's "Survivors' Vow" (make_edl_cid.py): the quiet passage under the death and the legend, the rise
(187.02 s) on the besiegers' flight, faded to silence on the end card.

## Pipeline: as ../wallace2/script.md (run_codex.sh cid cid, gen_yaml_cid.py ~/fasth3_cid, runner.sh ~/fasth3_cid,
make_vo_cid_es.py / make_vo_cid.py (EN pins: l7, l10), capture_cid.py SCENE OUTDIR --game WebGame on the Oracle VM,
make_text_cid.py with the c_valencia keyframe, make_edl_cid.py, render_cid.py).

## Historical notes (Wikipedia: El Cid; Babieca; Siege of Valencia (1092-1094))

- Born c. 1043 in Vivar near Burgos. "Campeador" likely from his campaigns under Sancho II (a legend credits a single
  combat at Graus instead); "Cid" (from Arabic sayyid, lord) first appears in the Poema de Almería (1147-49), after
  his death, hence "lo llamarían" / "they would call him".
- Exiled by Alfonso VI in 1081; served al-Mu'taman ibn Hud of Zaragoza and his successor, fighting Aragon, Lleida
  and other Christian rivals (Almenar, 1082).
- Valencia besieged from 1092, taken 1094; he ruled it (nominally for Alfonso). Died there 10 July 1099.
- The corpse fitted with armour on Babieca leading a charge is called a legend by Wikipedia ("legend holds that
  Jimena ordered..."); the VO frames it as legend ("Cuenta la leyenda"), then states the fact: Jimena left in 1101
  and Valencia fell to the Almoravids in 1102.
- The besiegers in c_flee are dressed as Almoravids (veiled Saharan Berbers, round leather shields).

## Results (2026-10-21)

ES 57.97 s, EN 63.17 s, -14.1 / -14.0 LUFS; upload copies 9.16 / 9.19 MB.
