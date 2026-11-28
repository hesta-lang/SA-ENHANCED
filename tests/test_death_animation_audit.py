import unittest
from tools.audit_death_animations import animation_group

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

if __name__ == "__main__":
    unittest.main()
