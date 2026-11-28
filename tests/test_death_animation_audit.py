import unittest
from tools.audit_death_animations import animation_group, classify_hanim_id

class AnimationGroupTests(unittest.TestCase):
    def test_known_groups(self):
        cases={"F1":"F","SF44":"SF","HF15":"HF","HB10":"HB","H3":"H","B21":"B","R13":"R","L12":"L"}
        for name, expected in cases.items():
            with self.subTest(name=name):
                self.assertEqual(animation_group(name), expected)

    def test_unknown_or_malformed_names(self):
        for name in ("F","SFx","Walk1","HF-1"):
            with self.subTest(name=name):
                self.assertEqual(animation_group(name), "OTHER")

class HAnimClassificationTests(unittest.TestCase):
    def test_nub_tracks_are_classified_as_auxiliary(self):
        for bone_id in (303, 304, 305, 306, 307):
            with self.subTest(bone_id=bone_id):
                self.assertEqual(classify_hanim_id(bone_id), "auxiliary_nub")

    def test_regular_hierarchy_ids_are_not_classified_as_nubs(self):
        for bone_id in (0, 1, 5, 21, 201, 301, 302):
            with self.subTest(bone_id=bone_id):
                self.assertEqual(classify_hanim_id(bone_id), "regular_hierarchy")


if __name__ == "__main__":
    unittest.main()
