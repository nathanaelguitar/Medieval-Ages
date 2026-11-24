"""Regression checks for the selected 0 A.D. sprite sources and bake manifest."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bake_zeroad_art", ROOT / "scripts/bake_zeroad_art.py")
assert spec and spec.loader
bake = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bake)


def strip_leading_comments(text):
    """Return text with any leading run of // line comments and /* ... */ block comments removed.

    The art pipeline writes a provenance comment block at the top of every manifest_*.js, and the
    number of lines grows as passes are added (the generator line, then one per post-processing
    pass). Match whole comments rather than popping a fixed count of lines, so a one-line comment,
    a run of them, and a multi-line block all reduce to the same manifest body.
    """
    i = 0
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if text.startswith("//", i):
            end = text.find("\n", i)
            i = len(text) if end < 0 else end + 1
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                break  # unterminated block: leave it for the prefix assertion to report
            i = end + 2
        else:
            break
    return text[i:]


class ZeroADArtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = bake.ActorIndex()

    def test_biped_skeleton_has_static_prop_bones(self):
        dae = ROOT / "ios/ZeroADArt/meshes/skeletal/new/m_armor_tunic_short.dae"
        bones, parents = bake.parse_skeleton(dae, with_parents=True)
        for name in ("Biped_helmet", "Biped_weapon_R", "Biped_sheath_01_R",
                     "Biped_leg_R", "Biped_leg_L"):
            self.assertIn(name, bones)
            self.assertEqual(len(bones[name]), 16)
        self.assertIsNotNone(parents["Biped_helmet"])

    def test_fauna_actor_meshes_and_textures_resolve(self):
        expected = {
            "fauna/boar.xml": ("skeletal/animal_boar.dae", "skeletal/animal_boar_01.png"),
            "fauna/sheep1.xml": ("skeletal/sheep.dae", "skeletal/animal_sheep_a.dds"),
        }
        for actor, (mesh, texture) in expected.items():
            with self.subTest(actor=actor):
                parts = list(self.index.expand(actor, props=False))
                self.assertEqual(len(parts), 1)
                self.assertEqual(parts[0][:2], (mesh, texture))
                self.assertTrue((ROOT / "ios/ZeroADArt/meshes" / mesh).is_file())
                self.assertTrue((ROOT / "ios/ZeroADArt/textures/skins" / texture).is_file())

    def test_spearman_props_keep_their_named_attachpoints(self):
        parts = list(self.index.expand("units/athenians/hero_infantry_spearman_pericles.xml"))
        attachpoints = {part[2] for part in parts}
        self.assertTrue({"helmet", "weapon_R", "sheath_01_R", "leg_R", "leg_L"}
                        <= attachpoints)

    def test_sprite_manifests_are_complete_and_webkit_loadable(self):
        """The shipping sprite set (ios/WebGame/sprites/manifest_*.js, written by the art pipeline)
        names only files that exist, and every animal has idle, walk and dead clips in 8 facings.
        The 0 A.D. manifest.js/.json and their sprites are gone from the game."""
        sprite_dir = ROOT / "ios/WebGame/sprites"
        self.assertFalse((sprite_dir / "manifest.js").exists())
        self.assertFalse((sprite_dir / "manifest.json").exists())
        prefix = "window.POCKET_EMPIRES_SPRITES = Object.assign(window.POCKET_EMPIRES_SPRITES || {}, "
        manifest = {}
        for path in sorted(sprite_dir.glob("manifest_*.js")):
            # manifest_masks.js is the team-colour mask index (window.PE_TEAM_MASKS), not a
            # sprite manifest; it was added after this test and is not part of the sprite set.
            # (manifest_masks_<unit>.js, such as manifest_masks_cog_r.js, are the per-unit mask files: same exemption.)
            if path.name.startswith("manifest_masks"):
                continue
            body = strip_leading_comments(path.read_text())
            self.assertTrue(body.startswith(prefix), path.name)
            manifest.update(json.loads(body[len(prefix):].rstrip().removesuffix(");")))
        for kind in ("boar", "sheep"):
            for clip in ("idle", "walk", "dead"):
                for d in range(8):
                    group = manifest[f"animal_{kind}_{clip}_d{d}"]
                    self.assertEqual(group["group"], "animation")
                    self.assertGreaterEqual(len(group["files"]), 1 if clip == "dead" else 2)
        for name, entry in manifest.items():
            files = [entry["file"]] if "file" in entry else entry.get("files", [])
            for filename in files:
                with self.subTest(sprite=name, file=filename):
                    self.assertTrue((sprite_dir / filename).is_file())

if __name__ == "__main__":
    unittest.main(verbosity=2)
