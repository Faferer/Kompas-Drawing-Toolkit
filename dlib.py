# -*- coding: utf-8 -*-
"""Библиотека построения чертежа в КОМПАС-3D через драйверы drv.exe и apidrv.

Python считает геометрию и раскладку, драйверы вызывают API5/API7. Лист А3
альбомный: рамка 20,5…415,292; основная надпись 230,5…415,60.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

BASE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(BASE, "_build")

H = 3.5          # высота размерного шрифта
HT = 5.0         # высота букв сечений
AR = 4.0         # длина стрелки


def _candidate_binaries(project: str, name: str) -> list[str]:
    root = Path(BASE) / project / "bin"
    out: list[str] = []
    for plat in ("", "x64"):
        base = root / plat if plat else root
        for cfg in ("Debug", "Release"):
            for target in ("net10.0",):
                for ext in (".exe", ".dll"):
                    p = base / cfg / target / f"{name}{ext}"
                    out.append(str(p))
    return out


def find_drv() -> list[str]:
    """Вернуть команду запуска API5-драйвера drv (env KOMPAS_DRV или собранный bin/)."""
    env = os.environ.get("KOMPAS_DRV", "").strip()
    if env:
        return ["dotnet", env] if env.lower().endswith(".dll") else [env]
    for path in _candidate_binaries("drv", "drv"):
        if os.path.isfile(path):
            return ["dotnet", path] if path.lower().endswith(".dll") else [path]
    raise FileNotFoundError(
        "Не найден драйвер drv. Соберите его: dotnet build drv\\drv.csproj -c Debug"
    )


def find_apidrv() -> list[str]:
    """Вернуть команду запуска API7-драйвера apidrv (env KOMPAS_APIDRV или собранный bin/)."""
    env = os.environ.get("KOMPAS_APIDRV", "").strip()
    if env:
        return ["dotnet", env] if env.lower().endswith(".dll") else [env]
    for path in _candidate_binaries("apidrv", "apidrv"):
        if os.path.isfile(path):
            return ["dotnet", path] if path.lower().endswith(".dll") else [path]
    # Запасной путь через dotnet run --no-build, если сборка лежит в нестандартном каталоге.
    return ["dotnet", "run", "--project", os.path.join(BASE, "apidrv", "apidrv.csproj"), "--no-build", "--"]


DRV = os.path.join(BASE, "drv", "bin", "Debug", "net10.0", "drv.exe")


def gost_text(s: str) -> str:
    """Нормализовать символы для шрифта КОМПАС (Unicode-минус U+2212 -> ASCII '-')."""
    return str(s).replace("\u2212", "-")


def gost_num(val: float, precision: int | None = None) -> str:
    """Отформатировать число с десятичной запятой и ASCII-минусом по ЕСКД."""
    if precision is not None:
        s = f"{val:.{precision}f}"
    else:
        s = f"{val:g}"
    return s.replace(".", ",").replace("\u2212", "-")


class Dwg:
    def __init__(self, name: str):
        self.name = name
        self.ops: list[dict[str, Any]] = []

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
        self.ops.append({"t": "text", "x": round(x, 3), "y": round(y, 3), "s": gost_text(s),
                         "h": h, "al": al, "vb": vb, "ang": ang})

    def arrow(self, x, y, ang, term=2, L=4.0, w=1.15):
        """Стрелка КОМПАС (ksPointArraw): остриё в точке (x, y) по направлению ang.

        Аргументы L и w сохранены для совместимости (ksPointArraw использует системный размер).
        """
        self.ops.append({"t": "arrow", "x": round(x, 3), "y": round(y, 3),
                         "ang": ang, "term": term})

    def point(self, x, y, ps=1):
        """Точка КОМПАС (ksPoint)."""
        self.ops.append({"t": "point", "x": round(x, 3), "y": round(y, 3), "ps": ps})

    def tol(self, x, y, pre, es="", ei="", h=H, al="l", ang=0.0):
        """Комбинированная запись допуска в API5 (основной текст + дробь отклонений)."""
        self.ops.append({"t": "tol", "x": round(x, 3), "y": round(y, 3),
                         "pre": gost_text(pre), "es": gost_text(es), "ei": gost_text(ei),
                         "h": h, "al": al, "ang": ang})

    # ------------------------------------------------------------ штриховка
    def hatch_at(self, x, y, step=3.0, angle=45.0):
        """Штатная штриховка КОМПАС по замкнутому контуру вокруг точки (x, y)."""
        self.ops.append({"t": "hatch", "x": round(x, 4), "y": round(y, 4),
                         "step": step, "ang": angle})

    def hatch(self, pts, step=3.0, angle=45.0, st="thin"):
        """Штриховка по многоугольнику; параметр st оставлен для совместимости."""
        x, y = _interior_point(pts)
        self.hatch_at(x, y, step, angle)

    # ------------------------------------------------------------ символы
    def tt(self, x, y, lines, h=H, step=6.0, title="Технические требования:"):
        self.text(x, y, title, h)
        for i, s in enumerate(lines, 1):
            self.text(x, y - i * step, "%d. %s" % (i, s), h)

    # ---------------------------------------------------------------- вывод
    def to_dict(self, save: str | None = None) -> dict[str, Any]:
        data: dict[str, Any] = {"ops": list(self.ops)}
        if save:
            data["save"] = save
        return data

    def dump(self, save=None, png=None, out_path=None):
        """Сохранить JSON-сцену в _build/<name>.json (или указанный out_path)."""
        js = out_path or os.path.join(TMP, self.name + ".json")
        os.makedirs(os.path.dirname(os.path.abspath(js)), exist_ok=True)
        with open(js, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(save=save), f, ensure_ascii=False)
        return js


# ------------------------------------------------------------------ штриховка
def _point_in_poly(x, y, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def _interior_point(pts):
    """Точка внутри простого многоугольника: центроид, иначе центр самой широкой хорды."""
    pts = list(pts)
    n = len(pts)
    if n == 0:
        raise ValueError("pts must not be empty")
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
    """Выполнить API5 JSON-скрипт в активном документе КОМПАС через drv."""
    cmd = find_drv() + [js]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("drv: %s %s" % (r.stdout.strip(), r.stderr.strip()))
    return r.stdout


def run_api7(spec: dict[str, Any], name: str = "api7", json_path: str | None = None) -> str:
    """Сохранить API7 JSON и выполнить его в активном чертеже через apidrv."""
    js = json_path or os.path.join(TMP, f"{name}.json")
    os.makedirs(os.path.dirname(os.path.abspath(js)), exist_ok=True)
    with open(js, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=2)
    cmd = find_apidrv() + ["dims", js]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("apidrv: %s %s" % (r.stdout.strip(), r.stderr.strip()))
    return r.stdout


def save_sheet(src_big, dst, width=3000):
    """Уменьшить снимок листа до нужной ширины и сохранить в dst."""
    from PIL import Image
    with Image.open(src_big) as raw:
        im = raw.convert("L")
    h = int(im.height * width / float(im.width))
    im.resize((width, h), Image.LANCZOS).save(dst, optimize=True)
    return dst
