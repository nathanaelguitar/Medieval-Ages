"""Deck platform slots of the carrack (model units: +X = the ship's left, bow = -Y, z up). Plain python (no Blender): read by
art/pipeline/post_ship_sail.py (--platforms) to bake per-heading sprite-px offsets into the manifest header, like the cog.
One slot = one soldier / villager (docs/SHIPS.md); mounted units take 3 slots. Capacity 60 (owner, 2026-11-21: size determines capacity)."""
DECK_W, DECK_F, DECK_Q, DECK_P = 4.6, 10.9, 10.8, 15.9
CAPACITY = 60


def platforms():
    cols = (-6.5, -4.0, -1.5, 1.5, 4.0, 6.5)                   # a 3-unit gap in the middle clears the masts (y = -16.8, -4.2) and the capstan
    rows = (-14.2, -11.2, -8.2, -4.2, -1.0, 2.2)
    waist = [(x, y, DECK_W) for y in rows for x in cols]                                                     # 36
    fore = [(-3.7, -20.6, DECK_F), (3.7, -20.6, DECK_F), (0.0, -20.6, DECK_F), (0.0, -21.9, DECK_F), (-3.7, -22.8, DECK_F), (3.7, -22.8, DECK_F)]   # 6
    half = [(-5.0, 7.6, DECK_Q), (-2.5, 7.6, DECK_Q), (2.5, 7.6, DECK_Q), (5.0, 7.6, DECK_Q), (-5.6, 9.3, DECK_Q), (5.6, 9.3, DECK_Q),
            (-5.4, 11.0, DECK_Q), (-3.0, 11.0, DECK_Q), (3.0, 11.0, DECK_Q), (5.4, 11.0, DECK_Q)]            # 10
    poop = [(-4.0, 17.8, DECK_P), (4.0, 17.8, DECK_P), (-4.0, 20.6, DECK_P), (4.0, 20.6, DECK_P), (-3.4, 23.4, DECK_P), (3.4, 23.4, DECK_P),
            (0.0, 18.8, DECK_P), (0.0, 21.8, DECK_P)]                                                         # 8
    return {"deck": waist, "fore": fore, "half": half, "poop": poop}
