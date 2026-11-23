# Elite Springald (Imperial Age siege engine, unit set `springald_elite`)
The Springald upgrade (`PE_IMP` `elite_springald`). Baked set `springald_elite`, drawn instead of `springald`.
Concept (Codex): `art/source/imperial_siege/gen/concept_springald_elite.png` (heavier twin-arm torsion bolt-thrower on a wheeled carriage with iron fittings and a mounted iron-bound shield plate in front, 2 crew).
Process shared: `art/source/imperial_siege/` (`E=springald_elite`).
- views `view_springald_elite_{right,front,back,left}`; TRELLIS shape from `right`, texture from all four.
- rig: `rig_siege.py --engine springald_elite` = the springald logic (`upper` = bow + stock + shield on the turntable: scans in idle, recoils on the shot); 2 crewmen (windlass + loader); length 9.2 = 1.15x.
- clips: idle 6, walk 6, attack 6 (recoil; the bolt leaves at `u.fire` = impact frame 0), death 6.
- install: as the others (`make_team_masks.py springald_elite --prune`).
