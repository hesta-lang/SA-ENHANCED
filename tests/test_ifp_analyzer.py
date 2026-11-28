import struct
import unittest

from tools.ifp_analyzer import IFPError, parse_ifp


def fixed(value: str, size: int = 24) -> bytes:
    raw = value.encode("ascii") + b"\0"
    return raw.ljust(size, b"\0")


def make_ifp(key_type: int = 3, frames: int = 2) -> bytes:
    frame_size = 10 if key_type == 3 else 16
    header = b"ANP3" + struct.pack("<I", 0) + fixed("Death Anims") + struct.pack("<I", 1)
    animation = fixed("SF10") + struct.pack("<III", 1, frame_size * frames, 1)
    bone = fixed("Pelvis") + struct.pack("<III", key_type, frames, 1)
    frame_data = b"".join(
        struct.pack("<hhhhh", 0, 0, 0, 4096, i * 30)
        + (struct.pack("<hhh", 0, 0, 0) if key_type == 4 else b"")
        for i in range(frames)
    )
    return header + animation + bone + frame_data


class ANP3ParserTests(unittest.TestCase):
    def test_rotation_only_track(self):
        result = parse_ifp(make_ifp(3), "fixture.ifp")
        animation = result["animations"][0]
        self.assertEqual(result["package_name"], "Death Anims")
        self.assertEqual(animation["name"], "SF10")
        self.assertEqual(animation["bones"][0]["bone_name"], "Pelvis")
        self.assertEqual(animation["bones"][0]["frame_count"], 2)
        self.assertAlmostEqual(animation["bones"][0]["duration_seconds"], 0.5)
        self.assertEqual(result["trailing_bytes"], 0)

    def test_rotation_translation_track(self):
        result = parse_ifp(make_ifp(4), "fixture.ifp")
        self.assertEqual(result["animations"][0]["parsed_frame_bytes"], 32)
        self.assertEqual(result["animations"][0]["bones"][0]["track_type_name"], "rotation+translation")

    def test_rejects_wrong_magic(self):
        with self.assertRaises(IFPError):
            parse_ifp(b"ANPK" + bytes(100))

    def test_rejects_truncated_file(self):
        with self.assertRaises(IFPError):
            parse_ifp(make_ifp()[:-1])

    def test_rejects_unknown_track_type(self):
        with self.assertRaises(IFPError):
            parse_ifp(make_ifp(3).replace(struct.pack("<I", 3), struct.pack("<I", 9), 1))


if __name__ == "__main__":
    unittest.main()
