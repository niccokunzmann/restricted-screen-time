"""Register the app to start at login (Linux/Flatpak, Windows, macOS).

The entry is (re)written on every start, so deleting it only helps until the
next manual start. A system wide entry installed by ``make install``
(/etc/xdg/autostart) takes precedence and suppresses the per-user one.
"""

from __future__ import annotations

import logging
import os
import plistlib
import shlex
import shutil
import sys
from pathlib import Path

from .config import APP_IDS, APP_NAME, app_id

log = logging.getLogger(__name__)


def in_flatpak() -> bool:
    return bool(os.environ.get("FLATPAK_ID")) or Path("/.flatpak-info").exists()


def launch_command() -> list[str]:
    if in_flatpak():
        return ["flatpak", "run", app_id()]
    if getattr(sys, "frozen", False):  # PyInstaller build
        return [sys.executable]
    exe = shutil.which("child-time-keeper")
    if exe:
        return [exe]
    python = sys.executable
    if sys.platform == "win32" and python.lower().endswith("python.exe"):
        python = python[:-10] + "pythonw.exe"
    return [python, "-m", "child_time_keeper"]


def _system_entry() -> bool:
    """``make install`` put an entry in /etc/xdg/autostart (any app ID)."""
    return not in_flatpak() and any(
        Path(f"/etc/xdg/autostart/{i}.desktop").exists() for i in APP_IDS
    )


def _old_entries(folder: Path, suffix: str) -> None:
    """Without Flatpak there is one app: remove what an older version wrote
    under the other app ID. (In Flatpak, it belongs to the other installation.)"""
    if in_flatpak():
        return
    for other in APP_IDS:
        if other != app_id():
            (folder / f"{other}{suffix}").unlink(missing_ok=True)


def _linux() -> Path | None:
    if _system_entry():
        return None
    # HOME is the real home directory, also inside Flatpak
    # (permission: --filesystem=xdg-config/autostart:create)
    target = Path.home() / ".config" / "autostart" / f"{app_id()}.desktop"
    target.parent.mkdir(parents=True, exist_ok=True)
    _old_entries(target.parent, ".desktop")
    cmd = " ".join(shlex.quote(c) for c in launch_command())
    target.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        f"Exec={cmd}\n"
        f"Icon={app_id()}\n"
        "X-GNOME-Autostart-enabled=true\n"
        "X-GNOME-Autostart-Delay=2\n"
        "X-KDE-autostart-after=panel\n"
        "NoDisplay=false\n"
        "Hidden=false\n",
        encoding="utf-8",
    )
    return target


def _windows() -> str:
    import winreg  # type: ignore[import-not-found]

    cmd = " ".join(f'"{c}"' if " " in c else c for c in launch_command())
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0,
        winreg.KEY_SET_VALUE,
    )
    with key:
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
    return cmd


def _macos() -> Path:
    target = Path.home() / "Library" / "LaunchAgents" / f"{app_id()}.plist"
    target.parent.mkdir(parents=True, exist_ok=True)
    _old_entries(target.parent, ".plist")
    with target.open("wb") as fh:
        plistlib.dump(
            {
                "Label": app_id(),
                "ProgramArguments": launch_command(),
                "RunAtLoad": True,
                "KeepAlive": False,
            },
            fh,
        )
    return target


def _linux_remove() -> Path | None:
    target = Path.home() / ".config" / "autostart" / f"{app_id()}.desktop"
    _old_entries(target.parent, ".desktop")
    if _system_entry():
        # A system-wide entry: switch it off for this account only.
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            f"[Desktop Entry]\nType=Application\nName={APP_NAME}\nHidden=true\n",
            encoding="utf-8",
        )
        return target
    if target.exists():
        target.unlink()
        return target
    return None


def _windows_remove() -> str | None:
    import winreg  # type: ignore[import-not-found]

    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Run",
        0,
        winreg.KEY_SET_VALUE,
    )
    with key:
        try:
            winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            return None
    return APP_NAME


def _macos_remove() -> Path | None:
    target = Path.home() / "Library" / "LaunchAgents" / f"{app_id()}.plist"
    _old_entries(target.parent, ".plist")
    if target.exists():
        target.unlink()
        return target
    return None


def remove_autostart() -> None:
    """Do not start at login (on this account)."""
    if os.environ.get("CTK_NO_AUTOSTART"):
        return
    try:
        if sys.platform == "win32":
            where = _windows_remove()
        elif sys.platform == "darwin":
            where = _macos_remove()
        elif sys.platform.startswith("linux"):
            where = _linux_remove()
        else:
            return
        if where:
            log.info("Autostart removed: %s", where)
    except Exception:
        log.exception("Could not remove autostart")


def set_autostart(configured: bool) -> None:
    """Start at login only on an account where the app is set up: someone who
    opens the app by accident is not locked out at the next login."""
    if configured:
        ensure_autostart()
    else:
        remove_autostart()


def ensure_autostart() -> None:
    if os.environ.get("CTK_NO_AUTOSTART"):
        return
    try:
        if sys.platform == "win32":
            where = _windows()
        elif sys.platform == "darwin":
            where = _macos()
        elif sys.platform.startswith("linux"):
            where = _linux()
        else:
            return
        log.info("Autostart registered: %s", where or "system wide entry")
    except Exception:
        log.exception("Could not register autostart")
