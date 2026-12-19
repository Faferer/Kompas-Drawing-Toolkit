# -*- coding: utf-8 -*-
import unittest
import dlib


class DlibTest(unittest.TestCase):
    def test_interior_point_square(self):
        x, y = dlib._interior_point([(0, 0), (10, 0), (10, 10), (0, 10)])
        self.assertTrue(0 < x < 10 and 0 < y < 10)

    def test_hatch_is_native_op(self):
        d = dlib.Dwg("t")
        d.hatch([(0, 0), (10, 0), (10, 10), (0, 10)], 2.5, 45.0)
        self.assertEqual(d.ops[-1]["t"], "hatch")
        self.assertEqual(d.ops[-1]["step"], 2.5)

    def test_arc_direction_param(self):
        d = dlib.Dwg("t")
        d.arc(0, 0, 5, 10, 300, "main", 1)
        self.assertEqual(d.ops[-1]["t"], "arc")
        self.assertEqual(d.ops[-1]["dir"], 1)


if __name__ == "__main__":
    unittest.main()
