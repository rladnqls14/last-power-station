"""PNG 필터·색 변환과 손상된 이미지의 실패 경로를 검증한다."""

from pathlib import Path
import os
import struct
import unittest
import zlib

from assets import decode_png, load_screen


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(raw, width=2, height=2, color=2, depth=8, interlace=0):
    header = struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, interlace)
    compressed = zlib.compress(raw)
    midpoint = len(compressed) // 2
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", compressed[:midpoint]) + chunk(b"IDAT", compressed[midpoint:])
            + chunk(b"IEND", b""))


class AssetTests(unittest.TestCase):
    def test_all_five_filters_restore_known_pixels(self):
        rows = (
            ((10, 20, 30, 40, 50, 60), (70, 80, 90, 100, 110, 120)),
            ((10, 20, 30, 30, 30, 30), (70, 80, 90, 30, 30, 30)),
            ((10, 20, 30, 40, 50, 60), (60, 60, 60, 60, 60, 60)),
            ((10, 20, 30, 35, 40, 45), (65, 70, 75, 45, 45, 45)),
            ((10, 20, 30, 30, 30, 30), (60, 60, 60, 30, 30, 30)),
        )
        expected = bytes.fromhex("08a3 2987 428b 636f")
        for mode, (first, second) in enumerate(rows):
            with self.subTest(filter=mode):
                raw = bytes((mode, *first, mode, *second))
                self.assertEqual(decode_png(png(raw), (2, 2)), expected)

    def test_rgba_composites_over_black(self):
        raw = bytes((0, 255, 0, 0, 255, 0, 0, 255, 128))
        self.assertEqual(decode_png(png(raw, height=1, color=6), (2, 1)), bytes.fromhex("f800 0010"))

    def test_corrupt_truncated_and_excess_pixels_are_rejected(self):
        good = png(bytes(14))
        corrupt = bytearray(good)
        corrupt[29] ^= 1
        cases = (b"not png", bytes(corrupt), good[:-1], good + b"x",
                 png(bytes(13)), png(bytes(15)), png(bytes([5]) + bytes(13)))
        for data in cases:
            with self.subTest(length=len(data)):
                with self.assertRaises(ValueError):
                    decode_png(data, (2, 2))

    def test_unsupported_exports_give_an_error(self):
        for options in ({"depth": 16}, {"color": 3}, {"interlace": 1}, {"width": 3}):
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    decode_png(png(bytes(14), **options), (2, 2))

    def test_user_screens_load_from_another_working_directory(self):
        original = Path.cwd()
        try:
            os.chdir(Path(__file__).resolve().parent)
            frames = [load_screen(name) for name in ("title", "victory", "defeat")]
            self.assertTrue(all(len(frame) == 115200 for frame in frames))
            self.assertEqual(len(set(frames)), 3)
        finally:
            os.chdir(original)


if __name__ == "__main__":
    unittest.main()
