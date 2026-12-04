import tempfile
import unittest
from pathlib import Path

from review.delivery import publish


class DeliveryTests(unittest.TestCase):
    def test_concurrent_change_preserves_entire_delivery(self):
        with tempfile.TemporaryDirectory() as folder:
            base, snap, work = [Path(folder) / n for n in ("base", "snap", "work")]
            for root in (base, snap, work):
                root.mkdir()
                for name in ("a.py", "b.py"):
                    (root / name).write_bytes(b"fixed\n" if root == snap else b"before\n")
            (work / "b.py").write_bytes(b"user edit")
            self.assertEqual(publish(base, snap, work), "b.py")
            self.assertEqual((work / "a.py").read_bytes(), b"before\n")
            self.assertEqual((work / "b.py").read_bytes(), b"user edit")

    def test_staged_line_ending_conversion_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            roots = [Path(folder) / n for n in ("base", "snap", "work")]
            for root, data in zip(roots, (b"old\r\n", b"fixed\r\n", b"old\n")):
                root.mkdir()
                (root / "a.py").write_bytes(data)
            self.assertIsNone(publish(*roots))
            self.assertEqual((roots[2] / "a.py").read_bytes(), b"fixed\n")
