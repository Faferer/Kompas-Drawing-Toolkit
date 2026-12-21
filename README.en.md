<p align="center">
  <img src="assets/readme-banner.png" alt="Kompas Drawing Toolkit" width="100%">
</p>

<p align="center">
  <a href="README.md">Русский</a> · <strong>English</strong> · <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/releases/latest">Releases</a> · <a href="docs/HOWTO.md">Docs</a> · <a href="docs/DRAWING_GUIDE.md">Drawing guide</a> · <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/issues/new">Issues</a>
</p>

<p align="center">
  <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/releases/latest"><img src="https://img.shields.io/github/v/release/Faferer/Kompas-Drawing-Toolkit?style=flat-square&label=release&labelColor=080d0b&color=16a34a" alt="Release"></a>
  <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faferer/Kompas-Drawing-Toolkit/ci.yml?branch=main&style=flat-square&label=ci%20tests&labelColor=080d0b&color=16a34a" alt="CI Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-16a34a?style=flat-square&labelColor=080d0b" alt="GPL-3.0-or-later"></a>
</p>

Programmatic engineering-drawing toolkit for KOMPAS-3D, written in Python and C#. It creates **native KOMPAS objects** through API5/API7 instead of hand-drawn primitives: real hatching, roughness marks, dimensions with fits/tolerances, position leaders, cut lines, circles, arcs, line styles and title-block fields.

Version **0.2.1**. Tested with KOMPAS-3D v25 x64, .NET 10 and Python 3.10+.

## Features

- **API5 driver (`drv`)**: line segments, polylines, circles, arcs, text, arrows, native hatching via `ksMakeEncloseContoursEx(forHatch=true)` + `ksHatchByParam`.
- **API7 driver (`apidrv`)**: dimensions (with `no_dev` fits and `nominal` overrides), tolerance frames (with datum cells `base`/`base2`), datum bases (`IBase`), roughness signs (`IRough`/`IRoughParams`), position leaders (`IPositionLeader`), leaders (`ILeader`), cut lines (`ICutLine`), title-block `stamp_cells`, and sheet numbering settings.
- **Python layer (`dlib.py`, `ks.py`)**: JSON scene builder, `run_api7()` helper, `point()`/`tol()`/`to_dict()`/`gost_num()`/`gost_text()`, interior contour point detection, context-managed KompasMCP client wrapper with safe attach-to-launch fallback (`KompasMcpError`).
- **KompasMCP version check (`mcp_version_check.py`)**: compares the installed MCP server version with the latest `SergeySklyarov/Kompas3D-MCP` release; `KS()` warns automatically when outdated.
- **GOST-oriented helpers**: simplified ball bearings (ГОСТ 2.420-69) and gear representations (ГОСТ 2.402-68) implemented with native geometry.

## Quick start

Requirements: Windows 10/11 x64, licensed KOMPAS-3D v24/v25, .NET 10 SDK, Python 3.10+, [Kompas3D-MCP](https://github.com/SergeySklyarov/Kompas3D-MCP).

```powershell
git clone https://github.com/Faferer/Kompas-Drawing-Toolkit.git
cd Kompas-Drawing-Toolkit
dotnet build drv\drv.csproj -c Debug
dotnet build apidrv\apidrv.csproj -c Debug
# unpack KompasMcp.Host.exe and DLLs into tools\mcp (or set KOMPAS_MCP_DIR)
copy tools\mcp\kompas-mcp.example.json tools\mcp\kompas-mcp.json
python mcp_version_check.py   # 0 = latest, 1 = update available, 2 = could not check
python examples\demo.py
```

Pass `-p:KompasDir="D:\KOMPAS"` (or set `KOMPAS_DIR`) to `dotnet build` if KOMPAS is installed elsewhere; standard ASCON v25/v24 paths and `F:\kompas` are auto-probed. See [docs/DRAWING_GUIDE.md](docs/DRAWING_GUIDE.md) and [docs/HOWTO.md](docs/HOWTO.md) for GOST layout rules and JSON schemas.

## Feedback and PRs from AI agents

If the toolkit cannot do something natively or KOMPAS returns an API error, do not silently work around it. Use `feedback.py` to file an issue or pull request with sanitized diagnostics and logs:

```powershell
python feedback.py issue --title "..." --description "..." --log _build/run.log --dry-run
python feedback.py issue --title "..." --description "..." --log _build/run.log
python feedback.py pr --title "fix: ..." --description "..." --branch ai/fix-topic
```

See [AGENTS.md](AGENTS.md) for agent rules and `.github/` for issue/PR templates.

## License

GNU GPL v3.0 or later (GPL-3.0-or-later) — see [LICENSE](LICENSE). Derived distributions must stay open-source under the same license. Kompas3D-MCP is a separate MIT/Apache-2.0 dependency and is not bundled. KOMPAS-3D and its SDK belong to ASCON.
