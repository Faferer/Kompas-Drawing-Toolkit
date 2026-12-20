# Changelog

## 0.2.0
- `apidrv`: нативная поддержка баз (`bases` -> `IBase`, треугольник `(x0, y0)` + квадрат `(bx, by)`) и ячеек баз в допусках расположения (`tols[].base`, `base2` -> `IToleranceParam.BaseValue1/2`) по ГОСТ Р 2.308-2023.
- `apidrv`: флаг `no_dev` в `dims` для скрытия числовых отклонений на сборочных чертежах (ГОСТ 2.307-2011).
- `apidrv`: секция `stamp_cells` для записи/очистки произвольных граф основной надписи (в т. ч. `Масштаб = ""` / `"Б/М"`), исправлен поиск листа на многолистовых документах при `SheetFirstNumber > 1`.
- `apidrv`: секция `dims` сделана необязательной (можно передавать только `bases`, `docsettings` или `stamp_cells`).
- Документация `docs/HOWTO.md`: описаны новые поля JSON, особенность отображения посадок через дробь (`N9/h9`, `H7/js6`) в КОМПАС, убран дубль строки `nominal` и обновлён `ГОСТ 8338-2022`.

## 0.1.3
- Проверка актуальности Kompas3D-MCP перед работой: `mcp_version_check.py` (GitHub Releases, кэш 6 ч, JSON/quiet/коды возврата).
- `KS()` автоматически сверяет версию Host при инициализации и предупреждает об обновлении.
- Документация и правила для ИИ обновлены; добавлены тесты.

## 0.1.2

- Лицензия переведена на GNU GPL v3.0-or-later (`LICENSE`).
- Добавлен `feedback.py`: issue/PR с санитизацией путей и токенов, диагностикой, prefilled URL, `--dry-run`.
- Добавлены `AGENTS.md`, шаблоны issue/PR, тесты feedback; документация обновлена под обратную связь ИИ.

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
