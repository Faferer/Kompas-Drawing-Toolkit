# -*- coding: utf-8 -*-
"""Библиотека построения чертежа в КОМПАС-3D через драйвер drv.exe.

Python считает геометрию и раскладку, драйвер вызывает API5. Лист А3
альбомный: рамка 20,5…415,292; основная надпись 230,5…415,60.
"""
from __future__ import annotations

import json
import math
import os
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
DRV = os.path.join(BASE, "drv", "bin", "Debug", "net10.0", "drv.exe")
TMP = os.path.join(BASE, "_build")
os.makedirs(TMP, exist_ok=True)

H = 3.5          # высота размерного шрифта
HT = 5.0         # высота букв сечений
AR = 4.0         # длина стрелки


class Dwg:
    def __init__(self, name: str):
        self.name = name
        self.ops: list[dict] = []

    # ---------------------------------------------------------- примитивы
    def line(self, x1, y1, x2, y2, st="main"):
        self.ops.append({"t": "line", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "st": st})

    def poly(self, pts, closed=True, st="main"):
        self.ops.append({"t": "poly", "pts": [[round(x, 4), round(y, 4)] for x, y in pts],
                         "closed": closed, "st": st})

    def circle(self, x, y, r, st="main"):
        self.ops.append({"t": "circle", "x": x, "y": y, "r": r, "st": st})

    def arc(self, x, y, r, a1, a2, st="main", direction=1):
        self.ops.append({"t": "arc", "x": x, "y": y, "r": r, "a1": a1, "a2": a2,
                         "dir": direction, "st": st})

    def text(self, x, y, s, h=H, al="l", vb="b", ang=0.0):
        self.ops.append({"t": "text", "x": round(x, 3), "y": round(y, 3), "s": s,
                         "h": h, "al": al, "vb": vb, "ang": ang})

    def arrow(self, x, y, ang, term=2, L=4.0, w=1.15):
        """Стрелка КОМПАС: остриё в точке (x, y) по направлению ang."""
        self.ops.append({"t": "arrow", "x": round(x, 3), "y": round(y, 3),
                         "ang": ang, "term": term})

    # ------------------------------------------------------------ штриховка
    def hatch_at(self, x, y, step=3.0, angle=45.0):
        """Штатная штриховка КОМПАС по замкнутому контуру вокруг точки (x, y)."""
        self.ops.append({"t": "hatch", "x": round(x, 4), "y": round(y, 4),
                         "step": step, "ang": angle})

    def hatch(self, pts, step=3.0, angle=45.0, st="thin"):
        x, y = _interior_point(pts)
        self.hatch_at(x, y, step, angle)

    # -------------------------------------------------------------- размеры

    # ------------------------------------------------------------ символы
    def tt(self, x, y, lines, h=H, step=6.0, title="Технические требования:"):
        self.text(x, y, title, h)
        for i, s in enumerate(lines, 1):
            self.text(x, y - i * step, "%d. %s" % (i, s), h)

    # ---------------------------------------------------------------- вывод
    def dump(self, save=None, png=None):
        js = os.path.join(TMP, self.name + ".json")
        with open(js, "w", encoding="utf-8") as f:
            data = {"ops": self.ops}
            if save:
                data["save"] = save
            json.dump(data, f, ensure_ascii=False)
        return js


# ------------------------------------------------------------------ штриховка
def _point_in_poly(x, y, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _interior_point(pts):
    """Точка внутри простого многоугольника: центроид, иначе центр самой широкой хорды."""
    n = len(pts)
    if n < 3:
        return pts[0]
    a = cx = cy = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        cr = x1 * y2 - x2 * y1
        a += cr
        cx += (x1 + x2) * cr
        cy += (y1 + y2) * cr
    if abs(a) > 1e-9:
        x, y = cx / (3.0 * a), cy / (3.0 * a)
        if _point_in_poly(x, y, pts):
            return x, y
    ys = sorted({round(p[1], 4) for p in pts})
    best = None
    for i in range(len(ys) - 1):
        y = 0.5 * (ys[i] + ys[i + 1])
        xs = []
        for j in range(n):
            x1, y1 = pts[j]
            x2, y2 = pts[(j + 1) % n]
            if (y1 > y) != (y2 > y):
                xs.append(x1 + (x2 - x1) * (y - y1) / (y2 - y1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            w = xs[k + 1] - xs[k]
            if best is None or w > best[0]:
                best = (w, 0.5 * (xs[k] + xs[k + 1]), y)
    if best:
        return best[1], best[2]
    return sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n



# оценка ширины строки шрифтом типа Б (наклонным), в мм
_CW = {" ": 0.35, ",": 0.32, ".": 0.32, "(": 0.38, ")": 0.38, "+": 0.62, "-": 0.36,
       "–": 0.6, "±": 0.75, "Ø": 0.8, "×": 0.6, "…": 0.6, ":": 0.32, "1": 0.5}


def _tw(s: str, h: float) -> float:
    if not s:
        return 0.0
    w = 0.0
    for c in s:
        w += _CW.get(c, 0.62 if c.isdigit() else 0.64)
    return w * h * 1.22




def run(js, png=None):
    """Выполнить скрипт в уже созданном активном документе КОМПАСа."""
    r = subprocess.run([DRV, js], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError("drv: %s %s" % (r.stdout, r.stderr))
    return r.stdout


def save_sheet(src_big, dst, width=3000):
    """Уменьшить снимок листа до нужной ширины и сохранить в img/."""
    from PIL import Image
    im = Image.open(src_big).convert("L")
    h = int(im.height * width / float(im.width))
    im.resize((width, h), Image.LANCZOS).save(dst, optimize=True)
    return dst
