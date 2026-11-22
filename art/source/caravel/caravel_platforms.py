"""Deck platform slots of the caravel (model units: +X = the ship's left, bow = -Y, z up). Plain python (no Blender): read by
art/pipeline/post_ship_sail.py (--platforms) to bake per-heading sprite-px offsets into the manifest header, the same way the cog does.
One slot = one soldier / villager (docs/SHIPS.md). Capacity 24 (owner, 2026-11-21: size determines capacity)."""
DECK_W, DECK_F, DECK_T = 1.7, 3.4, 4.9
CAPACITY = 24


def platforms():
    rows = (-10.2, -6.4, -0.6, 2.9, 5.9)                       # clear of the masts (y = -13.2, -2.8, 10.6) and the hatches' centres
    waist = [(x, y, DECK_W) for y in rows for x in (-2.7, 0.0, 2.7) if not (x == 0.0 and y == 5.9)]            # 14
    fore = [(-2.4, -15.6, DECK_F), (0.0, -15.6, DECK_F), (2.4, -15.6, DECK_F), (0.0, -18.2, DECK_F)]            # 4 (ranged, high ground)
    stern = [(-2.4, 9.0, DECK_T), (2.4, 9.0, DECK_T), (-2.4, 13.2, DECK_T), (2.4, 13.2, DECK_T), (-1.8, 16.6, DECK_T), (1.8, 16.6, DECK_T)]   # 6
    return {"deck": waist, "fore": fore, "stern": stern}
