<div align="center">

<img src="docs/icon.png" width="96" alt="">

# Xprinter Label Studio

Редактор і друк наліпок для термопринтерів Xprinter на Windows.

<a href="https://github.com/owllx/xprinter-label-studio/releases/latest/download/XprinterLabelStudio.exe"><img src="https://img.shields.io/badge/Завантажити-XprinterLabelStudio.exe-2563eb?style=for-the-badge&logo=windows&logoColor=white" alt="Завантажити XprinterLabelStudio.exe"></a>

<img src="docs/screenshot.png" width="820" alt="Вікно Xprinter Label Studio">

</div>

## Що вміє

- Наліпки будь-якого розміру: 50×30 мм за замовчуванням, готові пресети від 30×20 до 100×150 мм і власні.
- Текст у кілька рядків (Shift+Enter) з вирівнюванням рядків, QR-коди, штрихкоди Code 128
  і фото з очищенням у чисто чорно-біле для друку.
- Одна кнопка «Розтягнути» (Ctrl+F) розгортає фото на всю допустиму площу наліпки,
  а перемикач «Авто-розтяг» робить це одразу для кожного нового фото.
- Напрямні «як у камері» (Ctrl+G): тонкі лінії центру й третин поверх макета — рівняти на око.
- Кілька наліпок одночасно у вкладках, як у браузері.
- Серійний друк із CSV-таблиці: одна наліпка на кожен рядок.
- Вирівнювання, групове виділення, шари, скасування дій, теми оформлення.
- Встановлює драйвер Xprinter на новому ПК прямо з програми.

## Як почати

1. Натисніть кнопку **Завантажити** вище, щоб отримати `XprinterLabelStudio.exe`.
2. Запустіть файл. Встановлювати нічого не треба. Якщо Windows покаже «Windows захистив ваш ПК», натисніть **Докладніше → Виконати в будь-якому разі**.
3. Підключіть принтер Xprinter по USB. Якщо драйвера ще немає, програма запропонує його встановити.
4. Виберіть розмір наліпки, додайте текст, QR-код або фото і натисніть **Друкувати** (Ctrl+P).

Гарячі клавіші відкриваються клавішею **F1**.

## Збірка з коду

Кожен пуш у `main` автоматично збирає новий exe на GitHub Actions і викладає його в [Releases](https://github.com/owllx/xprinter-label-studio/releases).
Зібрати вручну на Windows: Python 3.10+, потім `label_designer\build_exe.bat`.
