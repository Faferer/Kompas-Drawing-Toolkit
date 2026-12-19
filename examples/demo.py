# -*- coding: utf-8 -*-
"""Демо-лист А3: нативные объекты КОМПАС через API5 + API7."""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import dlib
from dlib import Dwg
from ks import KS

OUT = os.path.join(ROOT, "_build")
os.makedirs(OUT, exist_ok=True)


def main():
    d = Dwg("demo")
    # геометрия (API5)
    d.line(50, 130, 230, 130, "axial")
    d.poly([(50, 50), (150, 50), (150, 120), (50, 120)], True, "main")
    d.circle(210, 85, 25, "main")
    d.arc(280, 85, 22, 30, 300, "main", 1)
    d.text(50, 132, "Kompas Drawing Toolkit — demo", 4)

    # штатная штриховка
    d.hatch([(50, 50), (150, 50), (150, 120), (50, 120)], 2.5, 45.0)
    d.hatch_at(210, 85, 2.5, 135.0)

    api7 = {
        "dims": [
            {"x1": 50, "y1": 50, "x2": 150, "y2": 50, "x3": 100, "y3": 32},
            {"x1": 210, "y1": 60, "x2": 210, "y2": 110, "x3": 198, "y3": 85,
             "sign": 1},
        ],
        "roughs": [
            {"x": 70, "y": 120, "s": "Ra 1,6"},
            {"x": 70, "y": 50, "s": "Ra 3,2", "angle": -90},
        ],
        "positions": [
            {"x": 130, "y": 150, "s": "1", "arrow": 1, "shelf": 1,
             "branches": [[[100, 120]]]},
        ],
        "leaders": [
            {"x": 320, "y": 120, "x2": 235, "y2": 85, "text": "M30x1,5-6g",
             "shelf": 1, "arrow": 2},
        ],
        "cutlines": [
            {"pts": [[75, 138], [75, 160]], "s": "А", "arrowpos": False,
             "x1": 67, "y1": 142, "x2": 67, "y2": 165},
        ],
    }

    k = KS()
    try:
        k.connect()
        k.call("kompas_create_document", {
            "application_id": k.app, "kind": "drawing",
            "sheet_format": "a3", "sheet_orientation": "landscape"})
        k.refresh()
        print(dlib.run(d.dump()))

        apij = os.path.join(OUT, "demo_api7.json")
        with open(apij, "w", encoding="utf-8") as f:
            json.dump(api7, f, ensure_ascii=False, indent=2)

        r = subprocess.run(
            ["dotnet", "run", "--no-build", "--", "dims", apij],
            cwd=os.path.join(ROOT, "apidrv"),
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        print((r.stdout or r.stderr).strip())
        k.refresh()

        cdw = os.path.join(OUT, "demo.cdw")
        png = os.path.join(OUT, "demo.png")
        k.op("kompas_save_document", {"target_path": cdw})
        k.refresh()
        k.op("kompas_export_image", {
            "format": "png", "save_path": png,
            "long_side_px": 1600, "return_image_content": False})
        print("saved:", cdw)
        print("image:", png)
    finally:
        k.close()


if __name__ == "__main__":
    main()
