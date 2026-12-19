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

    def tol(self, x, y, pre, es="", ei="", h=H, al="c"):
        """Комбинированная запись: обозначение + дробь предельных отклонений."""
        if not es and not ei:
            self.text(x, y, pre, h, al)
            return
        if not ei:
            self.text(x, y, "%s(%s)" % (pre, es), h, al)
            return
        wp, wb = _tw(pre, h), _tw("(", h)
        w1, w2 = _tw(es, h * 0.72), _tw(ei, h * 0.72)
        wf = max(w1, w2) + 0.6
        total = wp + wb + wf + wb
        x0 = x - total / 2.0 if al == "c" else (x - total if al == "r" else x)
        self.text(x0, y, pre, h)
        self.text(x0 + wp, y, "(", h)
        fx = x0 + wp + wb
        ymid = y + h / 2.0
        self.line(fx, ymid, fx + wf, ymid, "thin")
        if es:
            self.text(fx + (wf - w1) / 2.0, ymid + h * 0.14, es, h * 0.72)
        if ei:
            self.text(fx + (wf - w2) / 2.0, ymid - h * 0.14 - h * 0.72, ei, h * 0.72)
        self.text(fx + wf, y, ")", h)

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
    def dim_h(self, x1, x2, y, text, y0=None, ext=True, h=H):
        """Горизонтальный размер: выносные выходят за размерную на 2 мм."""
        if ext and y0 is not None:
            for x in (x1, x2):
                d = -3.0 if y < y0 else 3.0
                self.line(x, y0, x, y + d, "thin")
        self.line(x1, y, x2, y, "thin")
        self.arrow(x1, y, 180)
        self.arrow(x2, y, 0)
        self.text((x1 + x2) / 2.0, y + 1.0, text, h, "c")

    def dim_v(self, x, y1, y2, text=None, x0=None, ext=True, h=H, side="r"):
        """Вертикальный размер с текстом вдоль линии и разрывом под него."""
        if ext and x0 is not None:
            for y in (y1, y2):
                d = 3.0 if x > x0 else -3.0
                self.line(x0, y, x + d, y, "thin")
        mid = (y1 + y2) / 2.0
        if text:
            w = _tw(text, h)
            gap1, gap2 = mid - w / 2.0 - 1.6, mid + w / 2.0 + 1.6
            self.line(x, y1, x, gap1, "thin")
            self.line(x, gap2, x, y2, "thin")
            self.arrow(x, y1, 270)
            self.arrow(x, y2, 90)
            self.text(x + h * 0.42, mid - w / 2.0, text, h, "l", "b", ang=90)
        else:
            self.line(x, y1, x, y2, "thin")
            self.arrow(x, y1, 270)
            self.arrow(x, y2, 90)

    def dim_diam(self, cx, cy, r, text, h=H):
        """Диаметр на валу: вертикальная линия внутри контура, текст вдоль неё."""
        for sgn in (1, -1):
            self.line(cx - 2.5, cy + sgn * r, cx + 2.5, cy + sgn * r, "thin")
        self.dim_v(cx, cy - r, cy + r, text, h=h)

    def dim_diam_tol(self, cx, cy, r, pre, es=None, ei=None, h=H):
        """Диаметр с полем допуска; отклонения — дробью (ГОСТ 2.307)."""
        for sgn in (1, -1):
            self.line(cx - 2.5, cy + sgn * r, cx + 2.5, cy + sgn * r, "thin")
        if not es:
            self.dim_v(cx, cy - r, cy + r, pre, h=h)
            return

        ht = h * 0.72
        w_pre = _tw(pre, h)
        w_br = _tw("(", h)
        w1 = _tw(es, ht)
        w2 = _tw(ei, ht) if ei else 0.0
        wf = max(w1, w2) + 0.8
        total = (w_pre + w_br + wf + w_br) * 1.30
        mid = cy
        y0 = mid - total / 2.0
        ystart = y0 + total * 0.115

        # разрыв размерной линии под запись
        self.line(cx, cy - r, cx, y0 - 1.2, "thin")
        self.line(cx, y0 + total + 1.2, cx, cy + r, "thin")
        self.arrow(cx, cy - r, 270)
        self.arrow(cx, cy + r, 90)

        xb = cx + h * 0.45              # базовая линия текста
        self.text(xb, ystart, pre, h, "l", "b", ang=90)
        self.text(xb, ystart + w_pre, "(", h, "l", "b", ang=90)

        # дробь: верхнее отклонение — справа от оси записи, нижнее — слева
        fy = ystart + w_pre + w_br
        self.line(xb + ht * 0.45, fy, xb + ht * 0.45, fy + wf, "thin")
        self.text(xb + ht * 0.45 + 0.6, fy + (wf - w1) / 2.0, es, ht, "l", "b", ang=90)
        if ei:
            self.text(xb + ht * 0.45 - 0.6 - ht, fy + (wf - w2) / 2.0, ei, ht, "l", "b", ang=90)
        self.text(xb, fy + wf, ")", h, "l", "b", ang=90)

    # ------------------------------------------------------------ символы
    def rough(self, x, y, s="Ra 0,8", up=True, h=H, lift=0.0):
        """Знак шероховатости по ГОСТ 2.309: вершина на поверхности."""
        if lift:
            self.line(x, y, x, y + lift, "thin")
            y = y + lift
        k = 1.0 if up else -1.0
        ax, ay = x, y
        self.line(ax, ay, ax - h * 0.55, ay + k * h * 0.95, "thin")
        self.line(ax, ay, ax + h * 0.75, ay + k * h * 2.4, "thin")
        self.text(ax + h * 0.75 + 0.6, ay + k * h * 2.4 + (0.2 if up else -h), s, h, "l",
                  "b" if up else "t")

    def tolframe(self, x, y, cells, h=H, pad=1.2):
        """Рамка допуска формы/расположения: cells — список строк."""
        widths = [max(4.0, len(c) * h * 0.62) + 2 * pad for c in cells]
        w = sum(widths)
        self.poly([(x, y), (x + w, y), (x + w, y + h + 2 * pad), (x, y + h + 2 * pad)],
                  True, "main")
        cx = x
        for c, cw in zip(cells, widths):
            self.text(cx + cw / 2.0, y + pad + 0.3, c, h, "c", "b")
            cx += cw
            if cx < x + w - 0.01:
                self.line(cx, y, cx, y + h + 2 * pad, "main")
        return w

    def leader(self, x1, y1, x2, y2, sx, text, h=H, al="l"):
        """Линия-выноска с полкой и надписью."""
        self.arrow(x1, y1, math.degrees(math.atan2(y1 - y2, x1 - x2)) + 180)
        self.line(x1, y1, x2, y2, "thin")
        self.line(x2, y2, x2 + sx, y2, "thin")
        self.text(x2 + (0.0 if al == "l" else sx), y2 + 1.0, text, h, al)

    def section_mark(self, x, y1, y2, letter, side=1):
        """Метка сечения: штрихи, стрелка и буква."""
        self.line(x, y1, x, y1 + side * 4, "thick")
        self.line(x, y2, x, y2 - side * 4, "thick")
        if side > 0:
            self.arrow(x, y1 + 4, 90)
            self.arrow(x, y2 - 4, 270)
            self.text(x + 1.5, y1 + 4, letter, HT, "l", "m")
            self.text(x + 1.5, y2 - 4, letter, HT, "l", "m")
        else:
            self.arrow(x, y1 + 4, 270)
            self.arrow(x, y2 - 4, 90)
            self.text(x + 1.5, y1 + 4, letter, HT, "l", "m")
            self.text(x + 1.5, y2 - 4, letter, HT, "l", "m")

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


def _hatch_lines(pts, step, angle):
    """Отрезки штриховки внутри многоугольника pts (простой контур)."""
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    # поворот в систему штриховки
    rp = [(x * ca + y * sa, -x * sa + y * ca) for x, y in pts]
    ys = [p[1] for p in rp]
    y0, y1 = min(ys), max(ys)
    out = []
    n = int((y1 - y0) / step) + 2
    for i in range(n + 1):
        yy = y0 + i * step
        xs = []
        m = len(rp)
        for j in range(m):
            xa, ya = rp[j]
            xb, yb = rp[(j + 1) % m]
            if (ya - yy) * (yb - yy) <= 0 and abs(ya - yb) > 1e-12:
                t = (yy - ya) / (yb - ya)
                xs.append(xa + t * (xb - xa))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            if xs[k + 1] - xs[k] < 1e-6:
                continue
            p1 = _unrot(xs[k], yy, ca, sa)
            p2 = _unrot(xs[k + 1], yy, ca, sa)
            out.append((p1, p2))
    return out


def _unrot(u, v, ca, sa):
    return (u * ca - v * sa, u * sa + v * ca)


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


def circle_pts(cx, cy, r, n=180):
    return [(cx + r * math.cos(2 * math.pi * i / n),
             cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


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
