# Changelog

## 0.1.1 — 2026-12-19

- Position leaders: endpoint dot moved **inside** part contours (GOST 2.109 clarity on assemblies).
- `apidrv`: multi-point branches via `IBranchs.AddBranch`; `nominal` override for scaled views.
- Removed legacy manual helpers from `dlib.py`; synced docs/examples/screenshots.
- Added `docs/DRAWING_GUIDE.md` — AI/human drawing rules, hatching scheme, layout checklist.
- Fixed title block author cells and sheet numbering in example drawings.

## 0.1.0 — 2026-12-19

- First public release: native KOMPAS API5/API7 drawing toolkit (hatch, roughness, dimensions,
  tolerances, positions, cut lines, document settings), Python wrapper, KompasMCP integration,
  examples, tests, CI, docs.
