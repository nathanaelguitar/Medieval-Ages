"""Deck and castle slots of the realistic cog (model units): the same 34 slots as the procedural cog (20 deck + 6 fore + 6 stern + 2 top), capacity 34."""
DECK_Z, FORE_FLOOR, STERN_FLOOR, TOP_Z, MAST_Y = 3.6, 9.4, 10.4, 31.2, -2.6
CAPACITY = 34


def platforms():
    deck = [(x, y, DECK_Z) for y in (-8.6, -5.9, 0.7, 3.4, 6.1) for x in (-3.9, -1.3, 1.3, 3.9)]
    fore = [(x, -14.3, FORE_FLOOR) for x in (-3.6, 0.0, 3.6)] + [(x, -17.6, FORE_FLOOR) for x in (-3.0, 0.0, 3.0)]
    stern = [(x, 11.6, STERN_FLOOR) for x in (-3.6, 0.0, 3.6)] + [(x, 15.2, STERN_FLOOR) for x in (-3.6, 0.0, 3.6)]
    top = [(-1.1, MAST_Y, TOP_Z + 0.02), (1.1, MAST_Y, TOP_Z + 0.02)]
    return {"deck": deck, "fore": fore, "stern": stern, "top": top}
