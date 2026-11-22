"""Deck slots of the realistic longboat (model units: 1 unit = 1.0 x 1.0 m^2 of deck at the bake scale; bow = -Y, z up, waterline z = 0).
20 slots = the capacity (owner rule: size decides capacity): two files of ten along the waist, clear of the mast (y = -3)."""
DECK_Z = 1.4
CAPACITY = 20


def platforms():
    ys = [-17.5 + 3.4 * j for j in range(10)]
    return {"deck": [(x, y, DECK_Z) for y in ys for x in (-1.5, 1.5)]}
