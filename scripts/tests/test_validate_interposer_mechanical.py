"""Negative/positive tests of the reference CAD comparison and outline gate."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate_interposer_mechanical as mech
from pcb_registry import ValidationError


class PlanarCad(unittest.TestCase):
    def setUp(self):
        self.rows = [[(i * 2.54, y) for i in range(14)] for y in (15.24, 0)]

    def test_translation_and_rotation(self):
        transformed = [[(100 + y, 80 - x) for x, y in row] for row in self.rows]
        self.assertAlmostEqual(mech.compare_rows(self.rows, transformed, .05), 0)

    def test_swap(self):
        bad = [row.copy() for row in self.rows]
        bad[1][3], bad[1][4] = bad[1][4], bad[1][3]
        with self.assertRaisesRegex(ValidationError, "coordinate error"):
            mech.compare_rows(self.rows, bad, .05)

    def test_mirror(self):
        bad = [[(x, -y) for x, y in row] for row in self.rows]
        with self.assertRaisesRegex(ValidationError, "mirrored"):
            mech.compare_rows(self.rows, bad, .05)

    def test_changed_pitch(self):
        bad = [[(x * 1.002, y) for x, y in row] for row in self.rows]
        with self.assertRaisesRegex(ValidationError, "coordinate error"):
            mech.compare_rows(self.rows, bad, .05)

    def board(self, extension=0):
        points = [(-1.27, -1.27), (34.29 + extension, -1.27),
                  (34.29 + extension, 16.51), (-1.27, 16.51)]
        return ["kicad_pcb"] + [["gr_line", ["start", *map(str, a)], ["end", *map(str, b)],
                                 ["layer", "Edge.Cuts"]] for a, b in zip(points, points[1:] + points[:1])]

    def test_nominal_outline(self):
        self.assertEqual(mech.check_outline(self.board(), self.rows, .05), [35.56, 17.78])

    def test_outline_too_large(self):
        with self.assertRaisesRegex(ValidationError, "outline corner"):
            mech.check_outline(self.board(.5), self.rows, .05)

    def test_incomplete_outline(self):
        with self.assertRaisesRegex(ValidationError, "four straight"):
            mech.check_outline(self.board()[:-1], self.rows, .05)


if __name__ == "__main__":
    unittest.main()
