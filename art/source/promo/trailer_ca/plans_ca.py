"""Edit plans for assemble_ca.py. A shot is (scene, source_in_s, dur_s, [(sfx_clip, time_in_shot_s, gain_db)]). Cuts sit on whole
seconds (the music bed, Siege of the Iron Gate, is on a 1 s beat with phrase hits every 8 s from its 8.0 s mark).
Sound effects are the game's own clips (audio/sfx_bank.js), placed on the visible action."""
import random
R = random.Random(7)

def hits(n, t0, t1, names, db=-9):
    ts = sorted(R.uniform(t0, t1) for _ in range(n))
    return [(R.choice(names), round(t, 2), db + R.uniform(-3, 0)) for t in ts]

MELEE = ["sword_hit_0", "sword_hit_1", "sword_hit_2", "sword_hit_3", "lance_hit_0", "lance_hit_1", "lance_hit_2", "lance_hit_3"]
BOWS = ["bow_release_0"]
ARR = ["arrow_hit_0", "arrow_hit_1", "arrow_hit_2", "arrow_hit_3", "arrow_hit_4"]

TRAILER = dict(
    shots=[
        ("ca_charge", 0.5, 3, hits(2, 2.2, 2.9, MELEE, -8)),
        ("ca_charge2", 1.0, 3, [("lance_hit_0", 1.1, -6), ("lance_hit_1", 1.25, -7), ("lance_hit_3", 1.4, -7)] + hits(5, 1.4, 2.9, MELEE, -8)),
        ("ca_charge", 3.5, 2, hits(4, 0.0, 1.9, MELEE, -9)),
        ("ca_volley", 1.0, 4, hits(7, 0.1, 3.9, BOWS, -7) + hits(6, 0.5, 3.9, ARR, -10) + hits(3, 1.5, 3.9, MELEE, -10)),
        ("ca_longbow", 1.0, 4, hits(8, 0.1, 3.9, BOWS, -7) + hits(6, 0.5, 3.9, ARR, -9)),
        ("ca_ram", 2.0, 4, [("hammer_hit_0", 0.3, -7), ("hammer_hit_1", 1.4, -7), ("hammer_hit_2", 2.3, -6), ("building_collapse_0", 3.0, -5)]),
        ("ca_siege2", 1.0, 2, [("building_collapse_1", 0.7, -9), ("hammer_hit_1", 1.4, -8)]),
        ("ca_siege", 3.3, 2, [("building_collapse_1", 0.4, -8), ("hammer_hit_2", 1.3, -8)]),
        ("ca_battle", 0.6, 4, hits(12, 0.3, 3.8, MELEE, -9) + hits(4, 0.0, 3.8, ARR, -10)),
        ("ca_battle2", 0.6, 4, hits(12, 0.3, 3.8, MELEE, -9) + hits(5, 0.0, 3.8, ARR, -10)),
    ],
    card=4, card_bg=("ca_battle2", 140), music=(8.0, 44.0))

# the App Store preview: the same shots, shorter
PREVIEW = dict(
    shots=[
        ("ca_charge", 0.5, 3, hits(2, 2.2, 2.9, MELEE, -8)),
        ("ca_charge2", 1.0, 3, [("lance_hit_0", 1.1, -6), ("lance_hit_1", 1.25, -7), ("lance_hit_3", 1.4, -7)] + hits(5, 1.4, 2.9, MELEE, -8)),
        ("ca_volley", 1.0, 2, hits(4, 0.1, 1.9, BOWS, -7) + hits(3, 0.5, 1.9, ARR, -10)),
        ("ca_longbow", 1.0, 2, hits(4, 0.1, 1.9, BOWS, -7) + hits(3, 0.5, 1.9, ARR, -9)),
        ("ca_ram", 2.0, 4, [("hammer_hit_0", 0.3, -7), ("hammer_hit_1", 1.4, -7), ("hammer_hit_2", 2.3, -6), ("building_collapse_0", 3.0, -5)]),
        ("ca_siege2", 1.0, 2, [("building_collapse_1", 0.7, -9), ("hammer_hit_1", 1.4, -8)]),
        ("ca_siege", 3.3, 2, [("building_collapse_1", 0.4, -8), ("hammer_hit_2", 1.3, -8)]),
        ("ca_battle", 0.6, 3, hits(8, 0.3, 2.8, MELEE, -9) + hits(3, 0.0, 2.8, ARR, -10)),
        ("ca_battle2", 0.6, 3, hits(8, 0.3, 2.8, MELEE, -9) + hits(3, 0.0, 2.8, ARR, -10)),
    ],
    card=3, card_bg=("ca_battle2", 140), music=(8.0, 44.0))
