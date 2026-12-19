<p align="center">
  <img src="assets/readme-banner.png" alt="Kompas Drawing Toolkit" width="100%">
</p>

<p align="center">
  <strong>Русский</strong> · <a href="README.en.md">English</a> · <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/releases/latest">Скачать релиз</a> · <a href="docs/HOWTO.md">Документация</a> · <a href="docs/DRAWING_GUIDE.md">Рекомендации по черчению</a> · <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/issues/new">Issues</a>
</p>

<p align="center">
  <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/releases/latest"><img src="https://img.shields.io/github/v/release/Faferer/Kompas-Drawing-Toolkit?style=flat-square&label=release&labelColor=080d0b&color=16a34a" alt="Release"></a>
  <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Faferer/Kompas-Drawing-Toolkit/ci.yml?branch=main&style=flat-square&label=ci%20tests&labelColor=080d0b&color=16a34a" alt="CI Tests"></a>
  <a href="https://github.com/Faferer/Kompas-Drawing-Toolkit/stargazers"><img src="https://img.shields.io/github/stars/Faferer/Kompas-Drawing-Toolkit?style=flat-square&label=stars&labelColor=080d0b&color=0d1612" alt="GitHub Stars"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-16a34a?style=flat-square&labelColor=080d0b" alt="GPL-3.0-or-later"></a>
  <img src="https://img.shields.io/badge/KOMPAS--3D-v24%2Fv25-0d1612?style=flat-square&labelColor=080d0b&color=16a34a" alt="KOMPAS-3D">
</p>

Тулкит для программного построения машиностроительных чертежей в КОМПАС-3D из Python и C#. В отличие от «рисования линиями заднего плана», все элементы создаются штатными объектами КОМПАС через API5/API7: настоящая штриховка, знаки шероховатости, размеры с допусками, позиции, линии разреза/сечения, окружности, дуги, штриховые стили и поля основной надписи.

Версия **0.1** — первая публичная сборка ядра и примеров. Проверено на КОМПАС-3D v25 x64, .NET 10 и Python 3.11.

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/shaft.png" alt="Эскиз вала"><br>
      <sub>Вал: штатные размеры, допуски формы, шероховатость, дуги и штриховка</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/assembly.png" alt="Сборочный эскиз"><br>
      <sub>Сборка: позиции, посадки, сечения, подшипники и колесо по ГОСТ</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/screenshots/fits.png" alt="Схемы посадок"><br>
      <sub>Схемы полей допусков со штатной штриховкой</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/screenshots/spec.png" alt="Спецификация"><br>
      <sub>Спецификация по ГОСТ 2.106, форма 1</sub>
    </td>
  </tr>
</table>

## Почему это не «костыли»

Ядро умеет не только `отрезок()` и `текст()`, но и сложные встроенные объекты КОМПАС:

| Что | Как создаётся | Где используется |
|---|---|---|
| Штриховка | `ksMakeEncloseContoursEx(forHatch=true)` + `ksHatchByParam` (API5) | сечения вала, все детали сборки, поля допусков |
| Шероховатость | `view.Roughs.Add()` → `IRough` / `IRoughParams` (API7) | знаки `Ra`, угол 90°/−90° |
| Размеры и допуски | `IDimension` + `IDimensionText`, `ITolerance`, отклонения | линейные, диаметральные, посадки |
| Позиции | `IPositionLeader` (тип 21) | номера позиций; точка ставится внутри контура детали (не на границе) |
| Выноски | `ILeader` (тип 20) | резьба, сварка, примечания |
| Линии сечения | `ICutLine` (толстые концы + стрелки), тело — штатный стиль `осевая` | стрелки и обозначения разрезов |
| Окружности и дуги | `ksCircle`, `ksArcByAngle` | пазы, окружности сечений, скругления |
| Основная надпись | `IStamp` + `IDrawingDocumentSettings` | ячейки 1, 2, 6, 7, 8, 9, подписи, листы |

## Быстрый старт и требования

Нужны Windows 10/11 x64, установленный и лицензированный **КОМПАС-3D v24/v25** (минимум 3D-ядро и 2D-модуль), .NET 10 SDK, Python 3.10+ и сервер **KompasMCP** (отдельный проект: https://github.com/SergeySklyarov/Kompas3D-MCP).

1. **Клонируйте репозиторий:**
   ```powershell
   git clone https://github.com/Faferer/Kompas-Drawing-Toolkit.git
   cd Kompas-Drawing-Toolkit
   ```
2. **Соберите драйверы** (путь к КОМПАС можно переопределить параметром `-p:KompasDir=...`):
   ```powershell
   dotnet build drv\drv.csproj -c Debug
   dotnet build apidrv\apidrv.csproj -c Debug
   ```
3. **Подключите KompasMCP:** распакуйте `KompasMcp.Host.exe` и соседние DLL в `tools\mcp` (или задайте переменные `KOMPAS_MCP_DIR` и `KOMPAS_MCP_CONFIG`). Скопируйте `tools\mcp\kompas-mcp.example.json` в `tools\mcp\kompas-mcp.json` и укажите свои `writable_roots` / `export_roots`.
4. **Проверьте версию KompasMCP** перед работой (и перед каждым запуском ИИ-агента):
   ```powershell
   python mcp_version_check.py
   ```
   Код `0` — установлена последняя версия; `1` — есть новый релиз (скрипт даст ссылку); `2` — проверить не удалось. `KS()` дополнительно пишет предупреждение в stderr, если Host устарел; кэш — `_build/mcp_version_cache.json` (6 ч), отключение — `KOMPAS_MCP_SKIP_VERSION_CHECK=1`.
5. **Запустите пример:**
   ```powershell
   python examples\demo.py
   ```
   Он создаст лист А3, нарисует контуры, штатную штриховку, шероховатости, размеры, позицию, выноску и линию сечения, сохранит `_build\demo.cdw` и `_build\demo.png`.

## Что умеет тулкит

**Черчение и геометрия.** `dlib.Dwg` собирает JSON-операции: отрезки, полилинии, окружности, дуги (`ksArcByAngle`, направление ±1), текст с любым поворотом и привязкой, стрелки, слои/стили линий. Координаты — в миллиметрах, начало в левом нижнем углу листа; А3 альбомная: рамка 20…415 × 5…292, основная надпись 230…415 × 5…60.

**Штриховка.** Нативный объект КОМПАС: Python задаёт точку внутри контура, шаг и угол, C#-драйвер вызывает `ksMakeEncloseContoursEx(..., forHatch=true)` и `ksHatchByParam`. Тонкие и размерные линии не ломают контур. Соседние детали штрихуются в разных направлениях/с разным шагом.

**Размеры, допуски и посадки.** В `apidrv.DimsBuilder` — штатные API7-объекты: линейные и диаметральные размеры, поле допуска (`k6`, `H7/k6`), верхнее/нижнее отклонение, знак диаметра, размерные линии с выносом. Допуски формы/расположения (`ITolerance`) и базы; JSON задаёт положение рамки и точку-выноску.

**Шероховатость.** API7 `IRough`: нативный знак с полкой и текстом, вращение через `Angle` (90° — верхняя поверхность, −90°/270° — нижняя, 180° — разворот). Старый самодельный знак из двух линий не используется.

**Позиции и выноски.** API7 `IPositionLeader` (тип 21) — точки внутри деталей и полки; ветви с изломом; `ILeader` — обычные линии-выноски с текстом на полке и стрелкой. Поддерживаются несколько ответвлений.

**Линии сечения.** API7 `ICutLine`: толстые концы, стрелки, буквы. Штрихпунктирное тело проводится штатным стилем `осевая`; буквы — штатный текст 5 мм (у встроенных букв `ICutLine` фиксированная высота 10 мм, поэтому они отключаются при необходимости).

**Листы и основная надпись.** `IStamp`: номер, наименование, обозначение, масштаб, организация; `IDrawingDocumentSettings`: `SheetAutoCount`, `SheetsCount`, `SheetAutoNumber`, `SheetFirstNumber` для граф «Лист/Листов» без переименования документа.

**Проверка версии KompasMCP.** `mcp_version_check.py` читает фактическую версию из MCP `serverInfo` и сравнивает с последним релизом `SergeySklyarov/Kompas3D-MCP` на GitHub; `KS()` вызывает проверку автоматически при инициализации.

## Пример на Python

```python
import json, os, subprocess
from dlib import Dwg, run
from ks import KS

d = Dwg("demo")
d.poly([(50, 50), (150, 50), (150, 120), (50, 120)], True, "main")
d.hatch([(50, 50), (150, 50), (150, 120), (50, 120)], 2.5, 45.0)  # штатная штриховка
d.circle(210, 85, 25, "main")
d.hatch_at(210, 85, 2.5, 135.0)

api7 = {
    "dims": [
        {"x1": 50, "y1": 50, "x2": 150, "y2": 50, "x3": 100, "y3": 32},
        {"x1": 210, "y1": 60, "x2": 210, "y2": 110, "x3": 198, "y3": 85, "sign": 1},
    ],
    "roughs": [
        {"x": 70, "y": 120, "s": "Ra 1,6"},
        {"x": 70, "y": 50, "s": "Ra 3,2", "angle": -90},
    ],
    "positions": [
        {"x": 130, "y": 150, "s": "1", "arrow": 1, "shelf": 1, "branches": [[[100, 120]]]},
    ],
}

k = KS()
try:
    k.connect()
    k.call("kompas_create_document", {
        "application_id": k.app, "kind": "drawing",
        "sheet_format": "a3", "sheet_orientation": "landscape"})
    k.refresh()
    run(d.dump())
    path = os.path.join("_build", "demo_api7.json")
    json.dump(api7, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run(["dotnet", "run", "--no-build", "--", "dims", path],
                   cwd="apidrv", check=True)
    k.refresh()
    k.op("kompas_save_document", {"target_path": os.path.join("_build", "demo.cdw")})
finally:
    k.close()
```

## Как устроено

```text
Kompas Drawing Toolkit/
├─ dlib.py                 Python-слой: Dwg, операции, нативная штриховка, контуры
├─ ks.py                   Клиент KompasMCP: подключение, создание/сохранение/экспорт
├─ mcp_version_check.py     Проверка актуальности KompasMCP (GitHub Releases)
├─ drv/                    C# API5-драйвер: линии, дуги, окружности, штриховка, разрезы
│  ├─ Program.cs
│  └─ drv.csproj
├─ apidrv/                 C# API7-драйвер: размеры, допуски, шероховатость, позиции, выноски
│  ├─ DimsBuilder.cs
│  ├─ Program.cs
│  └─ apidrv.csproj
├─ tools/mcp/              Минимальный MCP-клиент и пример конфигурации KompasMCP
├─ examples/demo.py        Полный демо-лист А3
├─ docs/HOWTO.md           Установка, JSON-схемы, координаты, ГОСТ-примечания
├─ tests/                  Юнит-тесты Python-слоя
└─ .github/workflows/      CI: компиляция и тесты
```

<details>
<summary>Команды и JSON-интерфейсы</summary>

```powershell
# геометрия и штриховка (API5)
.\drv\bin\Debug\net10.0\drv.exe _build\script.json

# размеры, допуски, шероховатость, позиции, выноски, линии сечения (API7)
dotnet run --project apidrv\apidrv.csproj --no-build -- dims _build\apidrv.json
```

`dlib.Dwg.dump()` сохраняет JSON в `_build\<имя>.json`. Формат: `{"ops": [...], "save": ""}`. Операции: `line`, `poly`, `circle`, `arc`, `text`, `arrow`, `hatch`. API7-вход: `dims`, `tols`, `leaders`, `roughs`, `positions`, `cutlines`, `docsettings` — подробно в [docs/HOWTO.md](docs/HOWTO.md).

Тесты Python-слоя: `python -m unittest discover -s tests -v`.

</details>

## Обратная связь и PR для ИИ

Если тулкит не может выполнить операцию штатным способом или КОМПАС вернул ошибку API — не обходите это молча костылём. Сформируйте issue или PR с диагностикой через `feedback.py` (он маскирует домашние пути и токены, прикладывает версию, ОС, Python/.NET, состояние драйверов и хвост логов):

```powershell
# 1) Предпросмотр тела issue — ничего не создаёт
python feedback.py issue --title "Hatch fails on arc contour" --description "..." --steps "..." --expected "..." --log _build/run.log --dry-run

# 2) Создать issue (если gh авторизован; иначе печатается prefilled URL)
python feedback.py issue --title "..." --description "..." --log _build/run.log

# 3) Если есть исправление — ветка, коммит и PR
python feedback.py pr --title "fix: ..." --description "..." --branch ai/fix-hatch --tests "python -m unittest discover -s tests -v"
```

Правила для ИИ-агентов лежат в [AGENTS.md](AGENTS.md), шаблоны issue/PR — в `.github/`. Пришлите ссылку на созданный issue/PR в ответе пользователю.

## Ограничения версии 0.1.x

- Для API5/API7 нужны interop-сборки из установленного КОМПАС (`Interop.Kompas6API5.dll`, `Interop.Kompas6Constants.dll`, `Interop.KompasAPI7.dll`); путь по умолчанию `F:\kompas`, переопределяется свойством `KompasDir`.
- Запуск и лицензирование КОМПАС обеспечивает KompasMCP; тулкит не содержит его бинарники и не заменяет лицензию КОМПАС.
- Одна дуга КОМПАС строится в пределах 0…360°; дуги больше полукруга/через 0° разбиваются на две.
- Высота букв `ICutLine` по умолчанию 10 мм; для 5-мм букв текст `ICutLine` отключается и ставится штатный текст.
- Масштабированные местные сечения (например, 1:2) требуют масштабирования координат и ручного текста размера; авторазмер меряет чертёжную длину.

## Лицензия и благодарности

Код тулкита распространяется по лицензии **GNU GPL v3.0 или более поздней (GPL-3.0-or-later)** — см. [LICENSE](LICENSE). При распространении производных версий исходный код должен оставаться доступным под той же лицензией. Зависимость [Kompas3D-MCP](https://github.com/SergeySklyarov/Kompas3D-MCP) распространяется отдельно по MIT/Apache-2.0 и не входит в этот репозиторий. КОМПАС-3D и его SDK принадлежат АО «АСКОН».

Справка для ИИ: [`llms.txt`](llms.txt) · [`llms-full.txt`](llms-full.txt)
