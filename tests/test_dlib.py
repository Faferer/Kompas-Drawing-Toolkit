# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import dlib


class DlibTest(unittest.TestCase):
    def test_interior_point_square(self):
        x, y = dlib._interior_point([(0, 0), (10, 0), (10, 10), (0, 10)])
        self.assertTrue(0 < x < 10 and 0 < y < 10)

    def test_interior_point_concave_u_shape(self):
        # Центроид U-образного контура попадает в пустой вырез; должна выбраться хорда внутри фигуры.
        pts = [(0, 0), (10, 0), (10, 10), (8, 10), (8, 2), (2, 2), (2, 10), (0, 10)]
        x, y = dlib._interior_point(pts)
        self.assertTrue(dlib._point_in_poly(x, y, pts))

    def test_interior_point_empty_raises(self):
        with self.assertRaises(ValueError):
            dlib._interior_point([])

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

    def test_point_and_tol_ops(self):
        d = dlib.Dwg("t")
        d.point(10, 20, ps=2)
        self.assertEqual(d.ops[-1], {"t": "point", "x": 10, "y": 20, "ps": 2})
        d.tol(30, 40, "Ø45k6", "+0,018", "\u22120,002")
        op = d.ops[-1]
        self.assertEqual(op["t"], "tol")
        self.assertEqual(op["ei"], "-0,002")

    def test_gost_helpers_replace_unicode_minus(self):
        self.assertEqual(dlib.gost_text("Ra \u22120,5"), "Ra -0,5")
        self.assertEqual(dlib.gost_num(-1.25, 2), "-1,25")
        self.assertEqual(dlib.gost_num(1.5), "1,5")

    def test_dump_omits_empty_save_and_uses_out_path(self):
        d = dlib.Dwg("sample")
        d.circle(1, 2, 3)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sub" / "scene.json"
            js = d.dump(save="", out_path=str(out))
            self.assertEqual(js, str(out))
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertNotIn("save", data)
            self.assertEqual(len(data["ops"]), 1)

    def test_run_api7_writes_json_and_invokes_apidrv(self):
        spec = {"bases": [{"x0": 10, "y0": 20, "bx": 10, "by": 5, "text": "А"}]}
        with tempfile.TemporaryDirectory() as tmp:
            js = Path(tmp) / "a7.json"
            fake_proc = mock.Mock(returncode=0, stdout="bases placed: 1\n", stderr="")
            with mock.patch.object(dlib, "find_apidrv", return_value=["apidrv.exe"]), \
                 mock.patch.object(dlib.subprocess, "run", return_value=fake_proc) as run_mock:
                out = dlib.run_api7(spec, json_path=str(js))
            self.assertIn("bases placed: 1", out)
            self.assertEqual(json.loads(js.read_text(encoding="utf-8")), spec)
            run_mock.assert_called_once()
            self.assertEqual(run_mock.call_args[0][0], ["apidrv.exe", "dims", str(js)])

    def test_find_drv_respects_env(self):
        with mock.patch.dict(os.environ, {"KOMPAS_DRV": "C:\\tools\\drv.dll"}):
            self.assertEqual(dlib.find_drv(), ["dotnet", "C:\\tools\\drv.dll"])
        with mock.patch.dict(os.environ, {"KOMPAS_DRV": "C:\\tools\\drv.exe"}):
            self.assertEqual(dlib.find_drv(), ["C:\\tools\\drv.exe"])


if __name__ == "__main__":
    unittest.main()
