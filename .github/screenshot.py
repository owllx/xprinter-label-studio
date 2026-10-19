"""Запускає зібраний exe на Windows-раннері й знімає скриншот його головного вікна.

Використання: python .github/screenshot.py <шлях до exe> <куди зберегти png> [секунд очікування]
"""

import ctypes
import subprocess
import sys
import time
from ctypes import wintypes

from PIL import ImageGrab

sys.stdout.reconfigure(encoding="utf-8")
exe, out = sys.argv[1], sys.argv[2]
wait = float(sys.argv[3]) if len(sys.argv) > 3 else 20

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi
user32.SetProcessDPIAware()

process = subprocess.Popen([exe])
time.sleep(wait)


def tk_windows():
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            name = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, name, 256)
            if name.value == "TkTopLevel":
                rect = wintypes.RECT()
                # DWMWA_EXTENDED_FRAME_BOUNDS — межі без невидимої тіні вікна.
                if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)):
                    user32.GetWindowRect(hwnd, ctypes.byref(rect))
                title = ctypes.create_unicode_buffer(512)
                user32.GetWindowTextW(hwnd, title, 512)
                found.append((hwnd, (rect.left, rect.top, rect.right, rect.bottom), title.value))
        return True

    user32.EnumWindows(callback, 0)
    return found


windows = tk_windows()
for hwnd, box, title in windows:
    print(f"window {hwnd}: {box} {title!r}")
if not windows:
    sys.exit("Вікно програми не знайдено")

hwnd, box, _ = max(windows, key=lambda w: (w[1][2] - w[1][0]) * (w[1][3] - w[1][1]))
user32.SetForegroundWindow(hwnd)
time.sleep(2)
ImageGrab.grab(bbox=box, all_screens=True).save(out)
print(f"saved {out} {box}")

subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], check=False)
