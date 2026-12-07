#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Версія програми та автооновлення з GitHub Releases — без власного сервера.

APP_BUILD — номер збірки GitHub Actions, він же тег релізу `build-N`.
Крок «Версія» у .github/workflows/build-exe.yml підставляє номер сюди перед
збіркою exe, тому в репозиторії тут лишається 0 — «запущено з коду».
"""

import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

APP_BUILD = 0
APP_VERSION = f"1.0.{APP_BUILD}" if APP_BUILD else "1.0.0-dev"
IS_RELEASE_BUILD = APP_BUILD > 0

GITHUB_REPO = "owllx/xprinter-label-studio"
EXE_NAME = "XprinterLabelStudio.exe"
RELEASES_PAGE = f"https://github.com/{GITHUB_REPO}/releases"
LATEST_PAGE = f"{RELEASES_PAGE}/latest"
LATEST_EXE_URL = f"{LATEST_PAGE}/download/{EXE_NAME}"
LATEST_SHA_URL = f"{LATEST_EXE_URL}.sha256"
LATEST_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"

HTTP_TIMEOUT = 12
USER_AGENT = f"XprinterLabelStudio/{APP_VERSION}"
CHUNK = 1 << 18
FILE_ATTRIBUTE_HIDDEN = 0x02
FILE_ATTRIBUTE_NORMAL = 0x80
SHCNE_ASSOCCHANGED = 0x08000000
SHCNF_IDLIST = 0x0000


def build_version(build):
    """Номер збірки → версія для людини: 8 → «1.0.8»."""
    return f"1.0.{int(build)}"


class UpdateError(Exception):
    """Перевірка чи завантаження не вдалися; текст уже готовий для користувача."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Не ходити за переадресацією — потрібен сам заголовок Location."""

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _open(url, timeout=HTTP_TIMEOUT, method="GET", follow=True):
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"}, method=method
    )
    opener = urllib.request.build_opener(*([] if follow else [_NoRedirect]))
    return opener.open(request, timeout=timeout)


def _reason(exc):
    """Коротка причина збою, зрозуміла користувачеві і без згадок про GitHub."""
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (401, 403, 404):
            return f"оновлення недоступні (код {exc.code})"
        return f"сервер оновлень відповів кодом {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        return "немає зв'язку з сервером оновлень"
    return str(exc) or exc.__class__.__name__


def hide_file(path):
    """Сховати службовий файл, щоб він не муляв очі поруч із програмою (Windows)."""
    if os.name != "nt":
        return
    try:
        ctypes.windll.kernel32.SetFileAttributesW(str(path), FILE_ATTRIBUTE_HIDDEN)
    except Exception:
        pass


def show_file(path):
    """Зняти ознаку «прихований»: сам exe має бути видимий після підміни."""
    if os.name != "nt":
        return
    try:
        ctypes.windll.kernel32.SetFileAttributesW(str(path), FILE_ATTRIBUTE_NORMAL)
    except Exception:
        pass


def refresh_shell_icons():
    """Скинути кеш іконок Провідника.

    Після підміни exe ярлик на робочому столі показує стару іконку, доки
    оболонка не перечитає файл. Цей сигнал змушує її зробити це одразу.
    """
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
    except Exception:
        pass


def _remove(path):
    try:
        Path(path).unlink()
    except OSError:
        pass


def _tag_build(tag):
    match = re.fullmatch(r"\s*build-(\d+)\s*", str(tag or ""))
    return int(match.group(1)) if match else None


def _build_from_url(url):
    match = re.search(r"/releases/tag/([^/?#]+)", str(url or ""))
    return _tag_build(urllib.parse.unquote(match.group(1))) if match else None


def fetch_latest_build(timeout=HTTP_TIMEOUT):
    """Номер останньої збірки в GitHub Releases.

    Спершу HEAD на /releases/latest: GitHub переадресовує на /releases/tag/build-N,
    тобто номер видно з кінцевої адреси — без API, без його лімітів (60 запитів
    на годину з однієї IP) і без завантаження сторінки. Якщо переадресації немає,
    питаємо API.
    """
    problems = []
    try:
        with _open(LATEST_PAGE, timeout, method="HEAD") as response:
            build = _build_from_url(response.geturl())
            if build is None:
                build = _build_from_url(response.headers.get("Location"))
        if build is not None:
            return build
        problems.append("відповідь без номера версії")
    except urllib.error.HTTPError as exc:
        build = _build_from_url(exc.headers.get("Location")) if exc.headers else None
        if build is not None:
            return build
        problems.append(_reason(exc))
    except (urllib.error.URLError, OSError) as exc:
        problems.append(_reason(exc))

    try:
        with _open(LATEST_API_URL, timeout) as response:
            payload = json.loads(response.read(1 << 20).decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        problems.append(_reason(exc))
        raise UpdateError("; ".join(dict.fromkeys(problems)))
    build = _tag_build(payload.get("tag_name") if isinstance(payload, dict) else None)
    if build is None:
        raise UpdateError("не вдалося визначити номер останньої збірки")
    return build


def fetch_expected_sha256(timeout=HTTP_TIMEOUT):
    """Контрольна сума з релізу; None — якщо реліз її не має (старі збірки)."""
    try:
        with _open(LATEST_SHA_URL, timeout) as response:
            text = response.read(4096).decode("utf-8", "replace")
    except (urllib.error.URLError, OSError):
        return None
    match = re.search(r"\b[0-9a-f]{64}\b", text.lower())
    return match.group(0) if match else None


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url, dest, progress=None, cancelled=None, timeout=HTTP_TIMEOUT):
    """Завантажити у dest.part і лише цілий файл перейменувати в dest."""
    dest = Path(dest)
    part = dest.with_name(dest.name + ".part")
    try:
        with _open(url, timeout) as response:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            with open(part, "wb") as stream:
                hide_file(part)
                while True:
                    if cancelled is not None and cancelled():
                        raise UpdateError("завантаження скасовано")
                    chunk = response.read(CHUNK)
                    if not chunk:
                        break
                    stream.write(chunk)
                    done += len(chunk)
                    if progress is not None:
                        progress(done, total)
        if total and done != total:
            raise UpdateError("файл завантажено не повністю")
        if not done:
            raise UpdateError("сервер оновлень віддав порожній файл")
        os.replace(part, dest)
        hide_file(dest)
        return dest
    except UpdateError:
        _remove(part)
        raise
    except (urllib.error.URLError, OSError) as exc:
        _remove(part)
        raise UpdateError(_reason(exc)) from exc


def running_exe():
    """Шлях до .exe, коли програма запущена як збірка PyInstaller; інакше None."""
    if not getattr(sys, "frozen", False):
        return None
    try:
        return Path(sys.executable).resolve()
    except OSError:
        return Path(sys.executable)


def update_target(exe):
    """Куди качати: поруч із .exe, бо os.replace працює лише в межах одного диска."""
    exe = Path(exe)
    return exe.with_name(f"{exe.stem}.update{exe.suffix or '.exe'}")


def folder_writable(folder):
    """Чи можна писати в папку програми (у Program Files — ні без адміністратора)."""
    probe = Path(folder) / f".xls-write-test-{os.getpid()}"
    try:
        probe.touch()
    except OSError:
        return False
    _remove(probe)
    return True


def swap_exe(exe, new_file):
    """Підмінити запущений .exe новим файлом.

    Windows не дає перезаписати файл запущеної програми, але дає його
    перейменувати: старий стає .old (приберемо при наступному старті),
    новий займає його місце. Якщо другий крок не вдався — вертаємо як було.
    """
    exe, new_file = Path(exe), Path(new_file)
    backup = exe.with_name(f"{exe.name}.old")
    if backup.exists():
        _remove(backup)
        if backup.exists():
            backup = exe.with_name(f"{exe.name}.{int(time.time())}.old")
    os.replace(exe, backup)
    hide_file(backup)
    try:
        os.replace(new_file, exe)
    except OSError:
        os.replace(backup, exe)
        raise
    show_file(exe)
    refresh_shell_icons()
    return backup


def leftovers(exe):
    """Службові файли від минулого оновлення: .old і недокачані .part."""
    if exe is None:
        return []
    exe = Path(exe)
    found = []
    for pattern in (f"{exe.name}*.old", f"{exe.stem}.update*"):
        found.extend(path for path in exe.parent.glob(pattern) if path != exe)
    return found


def cleanup_leftovers(exe):
    """Спробувати стерти їх. Щойно закрита стара версія ще може тримати свій файл."""
    for leftover in leftovers(exe):
        _remove(leftover)


def launch_detached(exe):
    """Запустити нову версію окремим процесом, щоб вона жила після нашого виходу."""
    exe = Path(exe)
    flags = 0
    if os.name == "nt":
        flags = (getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200))
    subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True, creationflags=flags)
