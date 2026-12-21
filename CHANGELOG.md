# Changelog

## 0.2.1
- `drv` (API5): исправлен расчёт ширины текста в операции `tol` (масштабирование `h / 5.0`), пропуск пустого `"save": ""`, возврат ненулевого кода при ошибках операций, проверка обязательных полей `pts`/`branches`, автоопределение `KompasDir` (через `-p:KompasDir`, `KOMPAS_DIR`, `F:\kompas`, стандартные каталоги ASCON v25/v24), убраны мёртвые переменные и неиспользуемые импорты.
- `apidrv` (API7): `DimsBuilder.Run` возвращает код завершения (`0`/`1`/`2`/`3`/`4`) вместо тихого `0` при `attach fail`/`no doc`/`no symbols`; добавлены `try/catch` на каждую операцию, проверки на `null` для `BaseValue1/2`, `IBase.Text`, `stamp_cells`, предупреждение в `stderr` при недоступном `IRough.Angle`, `PreserveSig = false` на `CLSIDFromProgID`, платформа `x64`, автоопределение `KompasDir`.
- `dlib.py`: ленивое создание `_build/`, поиск собранных `drv`/`apidrv` (`KOMPAS_DRV`, `KOMPAS_APIDRV`, `Debug`/`Release`, `x64`), добавлены `run_api7()`, `Dwg.to_dict()`, `Dwg.point()`, `Dwg.tol()`, `gost_text()`, `gost_num()`, `out_path` в `dump()`, исправлен `_point_in_poly` и пустой вход `_interior_point`.
- `ks.py`: контекстный менеджер (`with KS() as k:`), класс ошибки `KompasMcpError`; `connect()` запускает новый экземпляр только при `APPLICATION_DISCONNECTED`/`kompas_process_not_running` (не плодит дубликаты при `AMBIGUOUS_APPLICATION`).
- `mcp_version_check.py`: исправлен импорт `mcp_client` при внешнем `KOMPAS_MCP_DIR`, проброс `timeout` в `installed_version`/`Mcp.init()`, обработка отрицательного возраста кэша.
- `tools/mcp/mcp_client.py`: версия клиента читается из `VERSION`, проверка существования `exe`/`cfg`, корректное закрытие stdin/процесса и контекстный менеджер.
- `feedback.py`: обнаружение сборок `drv`/`apidrv` в `Debug`/`Release`/`x64`, редактирование `api_key`/`api-key`, чистый импорт `os`.
- Документация, `examples/demo.py`, `tools/build_llms_full.py` и `llms-full.txt` приведены к `0.2.1` (исправлены опечатка `KompassMCP`, `ГОСТ 8338-75` -> `ГОСТ 8338-2022`, добавлены `bases`, `stamp_cells`, `no_dev`, `run_api7`); CI компилирует все Python-файлы и проверяет актуальность `llms-full.txt`.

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
