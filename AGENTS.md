# AGENTS.md — Kompas Drawing Toolkit

## Перед началом работы в КОМПАС
1. Обязательно проверь версию Kompas3D-MCP: `python mcp_version_check.py` (или `--json`).
2. Коды: `0` — последняя версия; `1` — есть новый релиз (сообщи пользователю ссылку и предложи/выполни обновление из `SergeySklyarov/Kompas3D-MCP` через `Install-KompasMcp.ps1`); `2` — проверить не удалось (сообщи, не блокируй работу без необходимости).
3. `KS()` проверяет версию автоматически при инициализации и пишет предупреждение в `stderr`; кэш `_build/mcp_version_cache.json` (6 ч), пропуск — `KOMPAS_MCP_SKIP_VERSION_CHECK=1`.

Навигация: `dlib.py` — геометрия/штриховка (API5), `apidrv/DimsBuilder.cs` — размеры/допуски/шероховатость/позиции/линии сечения/настройки листа (API7), `feedback.py` — issue/PR с диагностикой, `docs/DRAWING_GUIDE.md` — правила черчения и чек-лист, `docs/HOWTO.md` — установка и JSON-форматы.

## Если что-то невозможно или сломалось

1. Сначала проверьте, нет ли штатного способа в `docs/HOWTO.md` и `docs/DRAWING_GUIDE.md`; не заменяйте штатный объект ручными линиями молча.
2. Если API КОМПАС не поддерживает нужное, тулкит падает или операция не воспроизводится:
   - Соберите короткое описание, шаги, ожидание/факт и путь к логу.
   - Сформируйте issue:
     ```powershell
     python feedback.py issue --title "Кратко о проблеме" --description "..." --steps "..." --expected "..." --log _build/run.log --dry-run
     python feedback.py issue --title "Кратко о проблеме" --description "..." --steps "..." --expected "..." --log _build/run.log
     ```
   - Приложите полученную ссылку на issue в финальном ответе пользователю.
3. Если можете исправить тулкит — сделайте ветку и PR:
   ```powershell
   python feedback.py pr --title "fix: ..." --description "..." --branch ai/fix-... --tests "python -m unittest discover -s tests -v"
   ```
4. Не коммитьте секреты/домашние пути и не добавляйте AI/бот-трейлеры (`Co-authored-by`, `Generated-by` и т. п.) — автор берётся из `git config`, `feedback.py` маскирует пути и токены.

## Лицензия
Проект распространяется под GNU GPL v3.0-or-later (`LICENSE`). Производные версии должны распространяться под той же лицензией с доступным исходным кодом.
