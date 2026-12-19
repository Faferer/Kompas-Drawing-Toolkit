# Kompas Drawing Toolkit — HOWTO

## Требования

- Windows x64, КОМПАС-3D v24/v25 (установленный и хотя бы раз запущенный пользователем — нужна регистрация COM).
- .NET 10 SDK для сборки `drv` и `apidrv`.
- Python 3.10+.
- [KompasMCP](https://github.com/SergeySklyarov/Kompas3D-MCP): `KompasMcp.Host.exe` + DLL в `tools/mcp` (или `KOMPAS_MCP_DIR`).

## Сборка драйверов

```powershell
dotnet build drv\drv.csproj -c Debug
dotnet build apidrv\apidrv.csproj -c Debug
```

Путь к КОМПАС по умолчанию `F:\kompas`, меняется так:

```powershell
dotnet build apidrv\apidrv.csproj -c Debug -p:KompasDir="D:\KOMPAS"
```

## Конфигурация KompasMCP

Скопируйте `tools\mcp\kompas-mcp.example.json` в `tools\mcp\kompas-mcp.json` и укажите каталоги, куда тулкиту разрешено писать:

```json
"writable_roots": ["C:\\work\\my-drawings"],
"export_roots": ["C:\\work\\my-drawings"]
```

Если `KompasMcp.Host.exe` лежит в другом месте:

```powershell
$env:KOMPAS_MCP_DIR = "C:\tools\kompasmcp"
$env:KOMPAS_MCP_CONFIG = "C:\tools\kompasmcp\kompas-mcp.json"
```

## Базовый сценарий

```python
import json, os, subprocess
from dlib import Dwg, run
from ks import KS

k = KS()
try:
    k.connect()
    k.call("kompas_create_document", {
        "application_id": k.app, "kind": "drawing",
        "sheet_format": "a3", "sheet_orientation": "landscape"})
    k.refresh()
    d = Dwg("demo")
    d.poly([(50, 50), (150, 50), (150, 120), (50, 120)], True, "main")
    d.hatch([(50, 50), (150, 50), (150, 120), (50, 120)], 2.5, 45.0)
    run(d.dump())
    k.refresh()
    api7 = {"dims": [
        {"x1": 50, "y1": 50, "x2": 150, "y2": 50, "x3": 100, "y3": 32}
    ]}
    p = os.path.join("_build", "demo_api7.json")
    json.dump(api7, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run(["dotnet", "run", "--no-build", "--", "dims", p],
                   cwd="apidrv", check=True)
    k.refresh()
    k.op("kompas_save_document", {"target_path": os.path.join("_build", "demo.cdw")})
finally:
    k.close()
```

## Координаты и формат листа

- Миллиметры, начало координат — левый нижний угол листа (x вправо, y вверх).
- A3 альбомная: 420 × 297, рамка 20…415 × 5…292, основная надпись 230…415 × 5…60.
- A4 портретная (спецификация): 210 × 297, рамка 20…205 × 5…292, основная надпись 20…205 × 5…60.
- По умолчанию `KompassMCP` создаёт А3; формат задаётся в `kompas_create_document`.

## `dlib.Dwg` — API5-операции

```python
d = Dwg("scene")
d.line(x1, y1, x2, y2, st="main")      # st: main, thin, axial, hidden, thick
d.poly(pts, closed=True, st="main")
d.circle(x, y, r, st="main")
d.arc(x, y, r, a1, a2, st="main", direction=1)  # градусы, 1=CCW, -1=CW
d.text(x, y, "Текст", h=3.5, al="l", vb="b", ang=0.0)  # al: l/c/r, vb: b/m/t
d.arrow(x, y, ang, term=2, L=4.0)
d.hatch(pts, step=2.5, angle=45.0)      # сам находит точку внутри контура
d.hatch_at(x, y, step=2.5, angle=45.0)  # точка внутри замкнутого контура задаётся вручную
run(d.dump())
```

### Штриховка

`d.hatch` только вычисляет внутреннюю точку многоугольника и кладёт операцию `{"t":"hatch","x":...,"y":...,"step":...,"ang":...}`. Драйвер вызывает `ksMakeEncloseContoursEx(0, x, y, true)` (учитываются основные/утолщённые линии, тонкие не мешают) и `ksHatchByParam`.

Внутри штрихуемой области не должно быть **основных** линий, режущих её на части (например, линия вала через шпонку). Либо разбейте область на несколько `hatch_at`, либо сделайте контур корректным (паз под шпонку).

### Дуги

`ksArcByAngle` принимает углы в градусах; при выходе за 360° КОМПАС обрезает дугу. Для дуг > 180° или переходящих через 0° стройте две дуги, например `arc(cx,cy,r,107.46,360)` + `arc(cx,cy,r,0,72.54)`.

## `apidrv` — API7 JSON

Запуск: `dotnet run --no-build -- dims path\to\json` из каталога `apidrv` (активный документ КОМПАС должен быть создан и открыт).

Пример полного JSON:

```json
{
  "dims": [
    {"x1": 50, "y1": 50, "x2": 150, "y2": 50, "x3": 100, "y3": 32},
    {"x1": 210, "y1": 60, "x2": 210, "y2": 110, "x3": 198, "y3": 85,
     "sign": 1, "tol": "H7/k6"}
  ],
  "tols": [
    {"x": 260, "y": 140, "x2": 210, "y2": 110, "sign": 23, "value": "0,01"}
  ],
  "leaders": [
    {"x": 300, "y": 150, "x2": 270, "y2": 110, "text": "M30x1,5-6g",
     "shelf": 1, "arrow": 2}
  ],
  "roughs": [
    {"x": 70, "y": 120, "s": "Ra 1,6"},
    {"x": 70, "y": 50, "s": "Ra 3,2", "angle": -90}
  ],
  "positions": [
    {"x": 130, "y": 150, "s": "1", "arrow": 1, "shelf": 1,
     "branches": [[[100, 120]]]}
  ],
  "cutlines": [
    {"pts": [[80, 140], [80, 160]], "s": "А", "arrowpos": false,
     "x1": 72, "y1": 145, "x2": 72, "y2": 163}
  ],
  "docsettings": {
    "sheet_auto_number": true,
    "sheet_first_number": 1,
    "sheet_auto_count": false,
    "sheets_count": 2
  }
}
```

### Поля `dims`

| Ключ | Смысл |
|---|---|
| `x1,y1,x2,y2` | измеряемые точки |
| `x3,y3` | точка на размерной линии |
| `sign` | `1` — знак диаметра, `0` — без знака |
| `tol` | текст поля допуска: `k6`, `H7/k6`, `js6`, `N9` |
| `hi, lo` | верхнее/нижнее отклонение в мм (если заданы, выводятся в скобках) |

Для горизонтального размера `y1 == y2`, для вертикального `x1 == x2`; иначе КОМПАС построит наклонный (aligned) размер.

### `roughs`

- `x, y` — точка касания знака; `s` — текст (`Ra 0,8`);
- `angle` — угол оси знака: `90` (по умолчанию, верхняя поверхность), `-90`/`270` (нижняя поверхность), `180` — разворот. Свойство задаётся через позднее связывание, т.к. в interop `IRough.Angle` отсутствует;
- `sign` — тип знака (0 — без обработки).

### `positions`

- `x, y` — начало полки; `s` — номер/текст позиции;
- `shelf` — направление полки: `1` вправо, `-1` влево;
- `arrow` — `1` точка, `2` стрелка;
- `branches` — массив ответвлений; каждое ответвление — массив точек, последняя точка на контуре.

### `cutlines`

- `pts` — массив точек линии разреза;
- `arrowpos` — сторона стрелок (`false` / `true`);
- `s` — буква обозначения; `x1,y1,x2,y2` — координаты букв у первого и второго конца (необязательно; у встроенных букв высота 10 мм);
- если `s` пустая строка — встроенный текст отключается, буквы ставятся отдельно штатным текстом нужной высоты.

### `leaders`

- `x, y` — начало полки; `x2, y2` — точка-стрелка на объекте;
- `text` — текст на полке; `shelf` — направление полки; `arrow` — тип конца.

### `docsettings`

`SheetAutoCount=false, SheetsCount=2` задаёт общее число листов; затем ячейки 7/8 основной надписи (`kompas_set_title_block`) можно записать как `"1"/"2"` и `"2"`. Для одиночного листа графа «Лист» может не заполняться, «Листов» = 1.

## Основная надпись (A3)

Полезные координаты ячеек (рамка 230…415, 5…60):

- ячейка 1 «Наименование»: x=295…365, y=40…55;
- ячейка 2 «Обозначение»: x=365…415, y=40…55;
- ячейка 6 «Масштаб»: x=340…365, y=30…35;
- ячейки «Разраб./Пров.»: подписи — x=248…270, y=30…35 / 25…30, высота 2.5 мм;
- ячейки 7/8 «Лист/Листов»: после `SheetAutoCount=false` доступны для записи.

## ГОСТ-примечания

- Подшипники качения на сборочном чертеже — упрощённо по ГОСТ 2.420-69 (прямоугольник с крестом, как в примере рис. 4.62); ГОСТ 8338-75 задаёт типоразмеры и обозначение.
- Цилиндрическое зубчатое колесо в осевом разрезе — по ГОСТ 2.402-68: тело до окружности впадин заштриховано, зубья не штрихуются, делительная поверхность — штрихпунктир.
- Соседние детали в сборке штрихуются в разных направлениях или с разным шагом (ГОСТ 2.306).
- Размеры на схеме посадок: минус — только ASCII `-`, иначе шрифт КОМПАС может показать «квадрат» вместо глифа.

## Отладка

- `drv.exe` возвращает `ops ok=N fail=M`; при ошибке штриховки — `fail hatch: no closed contour at x,y` (не замкнут контур или внутри основная линия).
- `apidrv` печатает `dims placed / tols placed / leaders placed / roughs placed / positions placed / cutlines placed`.
- Если KOMPAS не найден — проверьте, что он запущен и зарегистрирован COM (`KOMPAS.Application.5` / `.7`).
