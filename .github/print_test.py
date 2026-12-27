"""Перевіряє, що вирівняний і повернений текст друкується там, де його видно на екрані.

Бере справжній скрипт друку з програми, але замість принтера малює в картинку
і порівнює межі надрукованого з рамкою елемента. Працює лише на Windows.

Використання: python .github/print_test.py <папка для картинок>
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "label_designer"))
import label_designer as ld  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
SCALE = 20  # пікселів на міліметр

source = (root / "label_designer" / "label_designer.py").read_text(encoding="utf-8")
handler = re.search(r"(?s)(\$handler = \{.*?\n\})\n\$doc\.add_PrintPage", source).group(1)
script = r'''
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$layout = Get-Content -Raw -LiteralPath $env:TEST_JSON -Encoding UTF8 | ConvertFrom-Json
$brush = [System.Drawing.Brushes]::Black
''' + handler + r'''
$scale = [int]$env:TEST_SCALE
$bitmap = New-Object System.Drawing.Bitmap([int]($layout.label_width_mm * $scale), [int]($layout.label_height_mm * $scale))
$bitmap.SetResolution($scale * 25.4, $scale * 25.4)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
& $handler $null ([pscustomobject]@{ Graphics = $graphics; HasMorePages = $false })
$graphics.Dispose()
$bitmap.Save($env:TEST_PNG)
'''

app = ld.LabelDesigner()
app.update()
failed = []
CASES = [(align, valign, angle, text, False, (0.0, 0.0))
         for text in ("Кава мелена\n250 г", "Ціна 50")
         for align, valign, angle in (
             ("left", "top", 0), ("center", "middle", 0), ("right", "bottom", 0),
             ("left", "middle", 90), ("center", "middle", 90), ("right", "top", 270),
             ("center", "bottom", 180), ("center", "middle", 45), ("right", "middle", 340))]
# «Точно як на екрані» і калібрувальний зсув — для звичайного, вирівняного й поверненого тексту.
CASES += [("left", "top", 0, "Ціна 50", True, (0.0, 0.0)), ("left", "middle", 0, "Ціна 50", True, (2.0, -1.5)),
          ("right", "middle", 0, "Ціна 50", False, (-2.0, 1.0)), ("center", "middle", 90, "Ціна 50", False, (3.0, 1.0))]
for index, (align, valign, angle, text, exact, shift) in enumerate(CASES):
    app.print_exact = exact
    app._set_print_offset("test", *shift)
    app.elements = []
    app._add_text()
    element = app._element()
    element.update(text=text, rotation=float(angle), size=12.0)
    app._align_text("align", align)
    app._align_text("valign", valign)
    layout = app._with_print_offset(app._print_ready_layout(app._layout_data()), "test")
    job, png = out / f"{index}.json", out / f"{index:02d}_{align}_{valign}_{angle}.png"
    job.write_text(json.dumps(layout, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], check=True,
                   env=dict(os.environ, TEST_JSON=str(job), TEST_PNG=str(png), TEST_SCALE=str(SCALE)))
    job.unlink()
    with Image.open(png) as image:
        ink = ImageOps.invert(image.convert("L")).point(lambda v: 255 if v > 100 else 0).getbbox()
    box = tuple(value + shift[i % 2] for i, value in enumerate(app._element_box_mm(element)))
    got = tuple(value / SCALE for value in ink) if ink else None
    print(png.stem, "рамка", [round(v, 2) for v in box], "друк", got)
    # Літери трохи менші за рамку рядка, але не мають вилазити з неї чи з'їжджати від обраного боку.
    # Звичайний лівий текст друкується, як і завжди, з власним відступом GDI+ (до 1/6 кегля праворуч).
    spare = 1.3 if align == "left" and not angle and not exact else 0.4
    ok = got is not None and all((got[i] >= box[i] - 0.4 and got[i + 2] <= box[i + 2] + spare) for i in (0, 1))
    if ok and angle == 0:
        ok = {"left": abs(got[0] - box[0]) < (0.5 if exact else 1.2), "right": abs(got[2] - box[2]) < 0.5,
              "center": abs((got[0] + got[2]) - (box[0] + box[2])) < 0.6}[align]
    if not ok:
        failed.append(png.stem)
app.destroy()
if failed:
    sys.exit("Текст друкується не там, де на екрані: " + ", ".join(failed))
print("aligned/rotated print OK:", len(CASES))
