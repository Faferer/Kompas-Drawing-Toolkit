# -*- coding: utf-8 -*-
"""Проверка актуальности установленного Kompas3D-MCP перед работой в КОМПАС-3D.

Использование:
    python mcp_version_check.py            # обычная проверка (код 0/1/2)
    python mcp_version_check.py --json     # машинный вывод
    python mcp_version_check.py --quiet    # только код возврата
    python mcp_version_check.py --no-cache # принудительно спросить GitHub

Коды возврата: 0 — установлена последняя версия; 1 — есть более новый релиз;
2 — не удалось определить/проверить версию.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = "SergeySklyarov/Kompas3D-MCP"
RELEASES_URL = f"https://github.com/{REPO}/releases/latest"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
ROOT = Path(__file__).resolve().parent
CACHE_NAME = "mcp_version_cache.json"
DEFAULT_TTL = 6 * 60 * 60  # 6 часов


def parse_version(value) -> tuple[int, ...] | None:
    """Превращает 'v0.22.0' / '0.19.0-rc1' в кортеж чисел."""
    if not value:
        return None
    m = re.match(r"^\s*v?(\d+(?:\.\d+)*)", str(value).strip(), re.I)
    if not m:
        return None
    return tuple(int(x) for x in m.group(1).split("."))


def compare_versions(installed, latest) -> int | None:
    """-1: установленная старее, 0: совпадает, 1: установленная новее, None: не распарсили."""
    a, b = parse_version(installed), parse_version(latest)
    if not a or not b:
        return None
    n = max(len(a), len(b))
    a = a + (0,) * (n - len(a))
    b = b + (0,) * (n - len(b))
    return (a > b) - (a < b)


def _default_mcp_dir() -> Path:
    return Path(os.environ.get("KOMPAS_MCP_DIR") or (ROOT / "tools" / "mcp"))


def _default_config(mcp_dir: Path) -> Path:
    return Path(os.environ.get("KOMPAS_MCP_CONFIG") or (mcp_dir / "kompas-mcp.json"))


def installed_version(mcp_dir=None, timeout=20) -> dict:
    """Версия реально запускаемого Host (serverInfo.version), с запасным чтением package-check.json."""
    mcp_dir = Path(mcp_dir) if mcp_dir else _default_mcp_dir()
    host = mcp_dir / "KompasMcp.Host.exe"
    cfg = _default_config(mcp_dir)
    result = {"version": None, "source": None, "error": None}
    if host.exists() and cfg.exists():
        old_path = list(sys.path)
        try:
            # mcp_client.py живёт в tools/mcp репозитория даже при внешнем KOMPAS_MCP_DIR.
            toolkit_mcp_dir = str(ROOT / "tools" / "mcp")
            if toolkit_mcp_dir not in sys.path:
                sys.path.insert(0, toolkit_mcp_dir)
            if str(mcp_dir) not in sys.path:
                sys.path.insert(0, str(mcp_dir))
            from mcp_client import Mcp  # type: ignore

            with Mcp(exe=str(host), cfg=str(cfg)) as m:
                info = m.init(timeout=timeout)
                ver = (info or {}).get("serverInfo", {}).get("version")
                if ver:
                    result.update(version=str(ver), source="mcp initialize")
                    return result
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            sys.path[:] = old_path
    pkg = mcp_dir / "package-check.json"
    if pkg.exists():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            ver = data.get("server_info", {}).get("version")
            if ver:
                result.update(version=str(ver), source="package-check.json",
                              error=result["error"] or "Host не запущен, взята резервная версия")
                return result
        except Exception as exc:  # noqa: BLE001
            result["error"] = result["error"] or f"package-check.json: {exc}"
    if not host.exists():
        result["error"] = f"не найден {host}"
    elif not cfg.exists() and not result["error"]:
        result["error"] = f"не найден {cfg}"
    return result


def _cache_path() -> Path:
    return ROOT / "_build" / CACHE_NAME


def _read_cache(max_age: int = DEFAULT_TTL) -> dict | None:
    p = _cache_path()
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        age = time.time() - float(data.get("checked_at", 0))
        if max_age and (age < 0 or age > max_age):
            return None
        return data
    except Exception:  # noqa: BLE001
        return None


def _write_cache(data: dict) -> None:
    try:
        p = _cache_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _fetch_github(timeout: int = 5) -> dict:
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "Kompas-Drawing-Toolkit/mcp_version_check",
                 "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        # Запасной путь, если доступен gh CLI.
        r = subprocess.run(["gh", "api", f"repos/{REPO}/releases/latest"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=max(timeout, 10))
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip()[:300])
        data = json.loads(r.stdout)
    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    if not tag:
        raise RuntimeError("GitHub не вернул tag_name")
    return {"version": tag.lstrip("vV"), "tag": tag,
            "url": data.get("html_url") or RELEASES_URL,
            "published_at": data.get("published_at")}


def latest_version(use_cache: bool = True, timeout: int = 5) -> dict:
    """Последний стабильный релиз Kompas3D-MCP (с кэшем на 6 часов)."""
    max_age = DEFAULT_TTL
    env_ttl = os.environ.get("KOMPAS_MCP_VERSION_TTL")
    if env_ttl and env_ttl.isdigit():
        max_age = int(env_ttl)
    if use_cache and max_age:
        cached = _read_cache(max_age)
        if cached and cached.get("version"):
            cached = dict(cached)
            cached["source"] = "cache"
            return cached
    try:
        data = _fetch_github(timeout=timeout)
        data["checked_at"] = time.time()
        data["source"] = "github"
        _write_cache(data)
        return data
    except Exception as exc:  # noqa: BLE001
        stale = _read_cache(0)
        if stale and stale.get("version"):
            stale = dict(stale)
            stale.update(source="stale-cache", warning=f"GitHub недоступен: {exc}")
            return stale
        raise RuntimeError(f"не удалось получить последний релиз: {exc}") from exc


def warn_if_outdated(installed, quiet: bool = False, timeout: int = 4) -> dict:
    """Автопроверка для ks.py. Никогда не бросает исключение."""
    if os.environ.get("KOMPAS_MCP_SKIP_VERSION_CHECK", "").strip().lower() in ("1", "true", "yes"):
        return {"status": "skipped"}
    try:
        inst = str(installed or "").strip() or None
        lat = latest_version(use_cache=True, timeout=timeout)
        cmp = compare_versions(inst, lat.get("version")) if inst else None
        if not inst or cmp is None:
            status = "unknown"
        elif cmp < 0:
            status = "outdated"
        elif cmp > 0:
            status = "ahead"
        else:
            status = "up_to_date"
        res = {"installed": inst, "latest": lat.get("version"),
               "latest_tag": lat.get("tag"), "url": lat.get("url"),
               "status": status, "source": lat.get("source")}
        if not quiet and status == "outdated":
            print(f"[KompasMCP] ВНИМАНИЕ: установлена {inst}, последняя {res['latest']}. "
                  f"Обновление: {res['url']}", file=sys.stderr)
        elif not quiet and status == "unknown":
            print(f"[KompasMCP] Не удалось проверить версию (установлена {inst or '?'}). "
                  f"Последний релиз: {RELEASES_URL}", file=sys.stderr)
        return res
    except Exception as exc:  # noqa: BLE001
        if not quiet:
            print(f"[KompasMCP] Проверка версии не удалась: {exc}", file=sys.stderr)
        return {"status": "unknown", "error": str(exc)}


def check(mcp_dir=None, use_cache: bool = True, timeout: int = 5) -> dict:
    inst = installed_version(mcp_dir=mcp_dir, timeout=max(timeout, 15))
    try:
        lat = latest_version(use_cache=use_cache, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        return {"status": "unknown", "installed": inst.get("version"),
                "installed_source": inst.get("source"),
                "latest": None, "url": RELEASES_URL, "error": str(exc)}
    if not inst.get("version"):
        return {"status": "unknown", "installed": None, "installed_source": inst.get("source"),
                "latest": lat.get("version"), "latest_tag": lat.get("tag"),
                "url": lat.get("url"), "error": inst.get("error")}
    cmp = compare_versions(inst["version"], lat.get("version"))
    status = "unknown" if cmp is None else ("outdated" if cmp < 0 else ("ahead" if cmp > 0 else "up_to_date"))
    return {"status": status, "installed": inst["version"],
            "installed_source": inst.get("source"), "latest": lat.get("version"),
            "latest_tag": lat.get("tag"), "url": lat.get("url"),
            "latest_source": lat.get("source")}


def format_status(res: dict) -> str:
    st = res.get("status")
    inst = res.get("installed") or "?"
    lat = res.get("latest") or "?"
    if st == "up_to_date":
        return f"Kompas3D-MCP: OK — установлена последняя версия {inst}."
    if st == "outdated":
        return (f"Kompas3D-MCP: ОБНОВЛЕНИЕ — установлена {inst}, последняя {lat}.\n"
                f"  Релиз: {res.get('url') or RELEASES_URL}\n"
                f"  Обновление: Install-KompasMcp.ps1 из последнего релиза (см. INSTALL.md).")
    if st == "ahead":
        return f"Kompas3D-MCP: установлена {inst}, она новее последнего релиза {lat}."
    reason = res.get("error") or "не удалось сравнить версии"
    return (f"Kompas3D-MCP: не удалось проверить (установлена {inst}, последний релиз {lat}): {reason}\n"
            f"  Справка: {RELEASES_URL}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Проверить актуальность Kompas3D-MCP")
    ap.add_argument("--json", action="store_true", help="вывести JSON")
    ap.add_argument("--quiet", action="store_true", help="ничего не печатать (только код возврата)")
    ap.add_argument("--no-cache", action="store_true", help="не использовать кэш GitHub-релиза")
    ap.add_argument("--mcp-dir", default=None, help="каталог установленного Kompas3D-MCP")
    ap.add_argument("--timeout", type=int, default=5, help="таймаут запроса GitHub, сек")
    args = ap.parse_args(argv)
    res = check(mcp_dir=args.mcp_dir, use_cache=not args.no_cache, timeout=args.timeout)
    if not args.quiet:
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(format_status(res))
    return 0 if res.get("status") in ("up_to_date", "ahead") else (1 if res.get("status") == "outdated" else 2)


if __name__ == "__main__":
    raise SystemExit(main())
