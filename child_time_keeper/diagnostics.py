"""A debug report: what the app knows about itself and this computer.

Settings → Troubleshooting → "Save debug report", or on the command line
``child-time-keeper --debug-report``. The report contains no secrets (no
authenticator keys); it does contain the laptop name, session names and the
paths of this computer.
"""

from __future__ import annotations

import os
import platform
import sys
import time
from datetime import datetime
from pathlib import Path

from . import __version__, system_actions
from .config import APP_NAME, config_dir
from .sleepwatch import SleepWatch

LOG_FILE = "child-time-keeper.log"
LOG_LINES = 400
ENV = (
    "XDG_CURRENT_DESKTOP",
    "XDG_SESSION_DESKTOP",
    "DESKTOP_SESSION",
    "XDG_SESSION_TYPE",
    "XDG_SESSION_ID",
    "WAYLAND_DISPLAY",
    "DISPLAY",
    "FLATPAK_ID",
    "LANG",
)
LOGIN1 = ("org.freedesktop.login1", "/org/freedesktop/login1")
MANAGER = "org.freedesktop.login1.Manager"


def log_path() -> Path:
    return config_dir() / LOG_FILE


def _section(title: str, lines: list[str]) -> str:
    return f"## {title}\n\n" + "\n".join(lines) + "\n"


def _try(func) -> str:
    try:
        return str(func())
    except Exception as exc:  # noqa: BLE001 - the report shows every failure
        return f"ERROR {type(exc).__name__}: {exc}"


def _apparmor_label() -> str:
    """The AppArmor profile the app runs under (D-Bus checks it)."""
    for path in ("/proc/self/attr/apparmor/current", "/proc/self/attr/current"):
        try:
            return Path(path).read_text(encoding="utf-8").strip("\0\n ") or "none"
        except OSError:
            continue
    return "unknown"


def _flatpak_info() -> list[str]:
    info = Path("/.flatpak-info")
    if not info.exists():
        return ["not running in Flatpak"]
    keep = ("name", "runtime", "flatpak-version", "branch", "arch", "app-commit")
    return [
        line
        for line in info.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.split("=", 1)[0] in keep or line.startswith("[")
    ]


def _login1(method: str, signature: str | None = None, body: tuple = ()) -> object:
    return system_actions.dbus_query(
        "SYSTEM", *LOGIN1, MANAGER, method, signature, body
    )[0]


def _session_properties() -> str:
    reply = system_actions.dbus_query(
        "SYSTEM",
        LOGIN1[0],
        "/org/freedesktop/login1/session/auto",
        "org.freedesktop.DBus.Properties",
        "GetAll",
        "s",
        ("org.freedesktop.login1.Session",),
    )[0]
    keep = ("Id", "Name", "Active", "State", "Class", "Type", "Remote", "Desktop")
    return ", ".join(f"{k}={reply[k][1]!r}" for k in keep if k in reply)


def _inhibitors() -> list[str]:
    rows = _login1("ListInhibitors")
    return [
        f"{what} | {mode} | {who}: {why} (uid {uid}, pid {pid})"
        for what, who, why, mode, uid, pid in rows
    ] or ["none"]


def _linux_power() -> list[str]:
    lines = [
        f"CanSuspend: {_try(lambda: _login1('CanSuspend'))}",
        f"CanPowerOff: {_try(lambda: _login1('CanPowerOff'))}",
        f"CanReboot: {_try(lambda: _login1('CanReboot'))}",
        f"Session: {_try(_session_properties)}",
        (
            "Inhibitors (what | mode | who: why). A 'block' inhibitor on 'sleep' "
            "stops standby:"
        ),
    ]
    try:
        lines += [f"  {row}" for row in _inhibitors()]
    except Exception as exc:  # noqa: BLE001
        lines.append(f"  ERROR {type(exc).__name__}: {exc}")
    return lines


def _settings(settings) -> list[str]:
    if settings is None:
        return ["not loaded"]
    s = settings
    return [
        f"laptop name: {s.laptop_name}",
        f"set up: {s.registered}",
        (
            f"when the time is up: {s.block_action}, after {s.grace_seconds} s "
            f"(countdown for the last {s.timer_seconds} s), "
            f"keep in front: {s.maximize_foreground}"
        ),
        f"paused: {s.paused} (until {s.pause_until})",
        "sessions: "
        + (", ".join(f"{x.name} ({x.minutes} min)" for x in s.sessions) or "none"),
        "voice messages: "
        + (", ".join(m.describe(translate=False) for m in s.voice_messages) or "none"),
    ]


def _log_tail() -> list[str]:
    path = log_path()
    if not path.exists():
        return [f"no log file at {path}"]
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return [f"last {min(len(lines), LOG_LINES)} lines of {path}:", ""] + lines[
        -LOG_LINES:
    ]


def report(settings=None, state: dict | None = None) -> str:
    """The whole report as text."""
    now = datetime.now().astimezone()
    parts = [
        (
            f"# {APP_NAME} debug report\n\n"
            f"Created {now:%Y-%m-%d %H:%M:%S %z}. It contains no authenticator keys.\n"
        ),
        _section(
            "App",
            [
                f"version: {__version__}",
                f"python: {sys.version.split()[0]} ({sys.executable})",
                f"system: {platform.platform()}",
                f"settings folder: {config_dir()}",
                f"dry run (no real actions): {system_actions.dry_run()}",
                f"standby can be noticed: {SleepWatch().supported}",
                f"AppArmor label: {_apparmor_label()}",
                f"uptime: {time.monotonic():.0f} s",
            ],
        ),
        _section("Flatpak", _flatpak_info()),
        _section("Desktop", [f"{k}={os.environ.get(k, '')}" for k in ENV]),
        _section("Settings", _settings(settings)),
        _section("Runtime state", [repr(state) if state else "none"]),
    ]
    if sys.platform.startswith("linux"):
        parts.append(_section("Power (systemd-logind)", _linux_power()))
    parts.append(_section("Log", _log_tail()))
    return "\n".join(parts)


def save_report(directory: Path, settings=None, state: dict | None = None) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    name = f"child-time-keeper-debug-{datetime.now().astimezone():%Y%m%d-%H%M%S}.txt"
    path = directory / name
    path.write_text(report(settings, state), encoding="utf-8")
    return path
