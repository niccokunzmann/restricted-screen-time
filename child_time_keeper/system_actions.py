"""Lock / standby / log out / restart / shut down the computer on Linux (also
inside Flatpak), Windows and macOS.

On Linux everything goes through D-Bus (systemd-logind and the desktop's
screensaver service), which works from inside the Flatpak sandbox with the
permissions declared in the manifest. Outside the sandbox the usual command
line tools are used as a fallback.

Set CTK_DRY_RUN=1 to only log the action (for development).
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from .i18n import _

if TYPE_CHECKING:
    from collections.abc import Callable

log = logging.getLogger(__name__)


# Why the current action failed, one entry per way that was tried:
# (important, text). "Not available" entries are less important than a
# refusal from the system.
_errors: list[tuple[bool, str]] = []


def failure_reason() -> str:
    """A short, readable reason why the last action failed."""
    important = [text for imp, text in _errors if imp]
    return (important or [text for _imp, text in _errors] or [_("unknown")])[0]


def describe_error(exc: BaseException) -> str:
    """The message of a D-Bus error with its name, or the exception text."""
    name = getattr(exc, "name", None)
    data = getattr(exc, "data", None)
    if name and isinstance(data, tuple) and data and isinstance(data[0], str):
        return f"{data[0]} ({name})"
    return f"{type(exc).__name__}: {exc}"


def dry_run() -> bool:
    return os.environ.get("CTK_DRY_RUN", "") not in ("", "0")


def _run(cmd: list[str]) -> bool:
    if not shutil.which(cmd[0]):
        log.info("Not available: %s", cmd[0])
        _errors.append((False, _("{program} is not available").format(program=cmd[0])))
        return False
    try:
        # Fixed commands from this module, resolved on PATH like a shell would.
        result = subprocess.run(cmd, timeout=15, capture_output=True, check=False)  # noqa: S603
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("Failed: %s: %s", " ".join(cmd), exc)
        _errors.append((True, f"{' '.join(cmd)}: {exc}"))
        return False
    if result.returncode:
        output = (result.stderr or result.stdout).decode(errors="replace").strip()
        log.warning("Failed (%s): %s: %s", result.returncode, " ".join(cmd), output)
        _errors.append(
            (
                True,
                output
                or _("{command} failed ({code})").format(
                    command=" ".join(cmd), code=result.returncode
                ),
            )
        )
        return False
    log.info("Done: %s", " ".join(cmd))
    return True


# ---------------------------------------------------------------- Linux / D-Bus


def dbus_query(
    bus: str,
    name: str,
    path: str,
    interface: str,
    method: str,
    signature: str | None = None,
    body: tuple = (),
) -> tuple:
    """Call a D-Bus method and return the reply's body; raises on failure."""
    from jeepney import DBusAddress, new_method_call
    from jeepney.io.blocking import open_dbus_connection
    from jeepney.wrappers import unwrap_msg

    addr = DBusAddress(path, bus_name=name, interface=interface)
    msg = new_method_call(addr, method, signature, body)
    with open_dbus_connection(bus=bus) as conn:
        return unwrap_msg(conn.send_and_get_reply(msg, timeout=10))


def _dbus_call(
    bus: str,
    name: str,
    path: str,
    interface: str,
    method: str,
    signature: str | None = None,
    body: tuple = (),
) -> bool:
    where = f"{bus.lower()} bus {name} {interface}.{method}{body!r}"
    try:
        dbus_query(bus, name, path, interface, method, signature, body)
    except ImportError:
        log.info("D-Bus is not available (jeepney is missing): %s", where)
        _errors.append((False, _("D-Bus is not available")))
        return False
    except Exception as exc:  # noqa: BLE001 - any D-Bus failure -> try next method
        log.warning("Failed: %s: %s: %s", where, type(exc).__name__, exc)
        reason = describe_error(exc)
        if "Inhibitor" in str(exc):
            blockers = _log_inhibitors()
            if blockers:
                reason = _("{reason}. Blocked by: {programs}").format(
                    reason=reason, programs=", ".join(blockers)
                )
        # A desktop service that does not exist here is just not available.
        unknown = "ServiceUnknown" in str(exc) or "UnknownMethod" in str(exc)
        _errors.append((not unknown, reason))
        return False
    log.info("Done: %s", where)
    return True


def _log_inhibitors() -> list[str]:
    """Log and name the programs that block standby, shutdown or restart."""
    try:
        rows = dbus_query("SYSTEM", *LOGIN1, "ListInhibitors")[0]
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not list the inhibitors: %s", exc)
        return []
    blockers = []
    for what, who, why, mode, uid, pid in rows:
        if mode == "block":
            log.warning(
                "Blocked by %r (pid %s, uid %s) for %s: %s", who, pid, uid, what, why
            )
            blockers.append(f"{who} ({why})" if why else who)
    return blockers


LOGIN1 = (
    "org.freedesktop.login1",
    "/org/freedesktop/login1",
    "org.freedesktop.login1.Manager",
)
SESSION = "/org/freedesktop/login1/session/auto"


# ---------------------------------------------------------------- ways
#
# Each action has a list of ways to do it, tried in order until one is
# accepted. A new desktop or system needs only one more line in WAYS below.


class Way:
    def run(self) -> bool:
        raise NotImplementedError


@dataclass(frozen=True)
class DBus(Way):
    """A D-Bus method call. Needs the bus name in the Flatpak manifest."""

    bus: str  # "SYSTEM" or "SESSION"
    name: str
    path: str
    interface: str
    method: str
    signature: str | None = None
    body: tuple = ()

    def run(self) -> bool:
        return _dbus_call(
            self.bus,
            self.name,
            self.path,
            self.interface,
            self.method,
            self.signature,
            self.body,
        )


@dataclass(frozen=True)
class Command(Way):
    """A command line on the computer itself: inside the Flatpak through
    ``flatpak-spawn --host``, so the sandbox's limits (for example AppArmor
    rules for sandboxed programs) do not apply. ``$XDG_SESSION_ID`` is
    replaced by this login session's id."""

    args: tuple[str, ...]

    def run(self) -> bool:
        args = list(self.args)
        if "$XDG_SESSION_ID" in args:
            session_id = os.environ.get("XDG_SESSION_ID", "")
            if not session_id:
                _errors.append((False, _("XDG_SESSION_ID is not set")))
                return False
            args = [session_id if a == "$XDG_SESSION_ID" else a for a in args]
        if in_flatpak():
            return _run(["flatpak-spawn", "--host", *args])
        return _run(args)


@dataclass(frozen=True)
class Call(Way):
    """A Python function (Windows API calls)."""

    func: Callable[[], bool]
    description: str

    def run(self) -> bool:
        try:
            ok = bool(self.func())
        except Exception as exc:  # noqa: BLE001 - try the next way
            log.warning("Failed: %s: %s", self.description, exc)
            _errors.append((True, f"{self.description}: {exc}"))
            return False
        if ok:
            log.info("Done: %s", self.description)
        else:
            log.warning("Failed: %s", self.description)
            _errors.append(
                (True, _("{action} was refused").format(action=self.description))
            )
        return ok


def in_flatpak() -> bool:
    return bool(os.environ.get("FLATPAK_ID")) or Path("/.flatpak-info").exists()


def _login1(method: str) -> DBus:
    return DBus("SYSTEM", *LOGIN1, method, "b", (False,))


def _xfce_session(method: str, signature: str | None = None, body=()) -> DBus:
    return DBus(
        "SESSION",
        "org.xfce.SessionManager",
        "/org/xfce/SessionManager",
        "org.xfce.Session.Manager",
        method,
        signature,
        body,
    )


def _gnome_session(method: str, signature: str | None = None, body=()) -> DBus:
    return DBus(
        "SESSION",
        "org.gnome.SessionManager",
        "/org/gnome/SessionManager",
        "org.gnome.SessionManager",
        method,
        signature,
        body,
    )


def _kde_shutdown(method: str) -> DBus:
    return DBus("SESSION", "org.kde.Shutdown", "/Shutdown", "org.kde.Shutdown", method)


LINUX: dict[str, list[Way]] = {
    "lock": [
        DBus(
            "SESSION",
            "org.freedesktop.ScreenSaver",
            "/org/freedesktop/ScreenSaver",
            "org.freedesktop.ScreenSaver",
            "Lock",
        ),
        DBus(
            "SESSION",
            "org.gnome.ScreenSaver",
            "/org/gnome/ScreenSaver",
            "org.gnome.ScreenSaver",
            "Lock",
        ),
        DBus("SYSTEM", LOGIN1[0], SESSION, "org.freedesktop.login1.Session", "Lock"),
        Command(("loginctl", "lock-session")),
        Command(("xdg-screensaver", "lock")),
        Command(("dm-tool", "lock")),  # LightDM
    ],
    "suspend": [
        _login1("Suspend"),
        # KDE Plasma (PowerDevil), Xfce
        DBus(
            "SESSION",
            "org.freedesktop.PowerManagement",
            "/org/freedesktop/PowerManagement",
            "org.freedesktop.PowerManagement",
            "Suspend",
        ),
        _xfce_session("Suspend"),
        Command(("systemctl", "suspend")),
        Command(("loginctl", "suspend")),
    ],
    "shutdown": [
        _login1("PowerOff"),
        _gnome_session("RequestShutdown"),  # GNOME, Budgie, Cinnamon
        _kde_shutdown("logoutAndShutdown"),
        _xfce_session("Shutdown", "b", (True,)),
        Command(("systemctl", "poweroff")),
        Command(("loginctl", "poweroff")),
    ],
    "restart": [
        _login1("Reboot"),
        _gnome_session("RequestReboot"),
        _kde_shutdown("logoutAndReboot"),
        _xfce_session("Restart", "b", (True,)),
        Command(("systemctl", "reboot")),
        Command(("loginctl", "reboot")),
    ],
    "logout": [
        _gnome_session("Logout", "u", (1,)),  # 1 = without asking
        _kde_shutdown("logout"),  # Plasma 6
        DBus(  # Plasma 5
            "SESSION",
            "org.kde.ksmserver",
            "/KSMServer",
            "org.kde.KSMServerInterface",
            "logout",
            "iii",
            (0, 0, 0),
        ),
        _xfce_session("Logout", "bb", (False, True)),  # no dialog, allow saving
        DBus(
            "SYSTEM", LOGIN1[0], SESSION, "org.freedesktop.login1.Session", "Terminate"
        ),
        Command(("loginctl", "terminate-session", "$XDG_SESSION_ID")),
        Command(("gnome-session-quit", "--logout", "--no-prompt")),
        Command(("xfce4-session-logout", "--logout")),
    ],
}


# ---------------------------------------------------------------- Windows


def _win_lock() -> bool:
    import ctypes

    return bool(ctypes.windll.user32.LockWorkStation())


def _win_suspend() -> bool:
    import ctypes

    hibernate = force = disable_wake_events = False
    return bool(
        ctypes.windll.powrprof.SetSuspendState(hibernate, force, disable_wake_events)
    )


def _win_logout() -> bool:
    import ctypes

    ewx_logoff = 0
    return bool(ctypes.windll.user32.ExitWindowsEx(ewx_logoff, 0))


def _powershell(script: str) -> Command:
    return Command(("powershell", "-NoProfile", "-NonInteractive", "-Command", script))


WINDOWS: dict[str, list[Way]] = {
    "lock": [
        Call(_win_lock, "LockWorkStation"),
        Command(("rundll32.exe", "user32.dll,LockWorkStation")),
    ],
    "suspend": [
        Call(_win_suspend, "SetSuspendState"),
        _powershell(
            "Add-Type -AssemblyName System.Windows.Forms; "
            "[System.Windows.Forms.Application]::SetSuspendState("
            "'Suspend', $false, $false)"
        ),
    ],
    "shutdown": [
        Command(("shutdown", "/s", "/t", "0")),
        _powershell("Stop-Computer -Force"),
    ],
    "restart": [
        Command(("shutdown", "/r", "/t", "0")),
        _powershell("Restart-Computer -Force"),
    ],
    "logout": [
        Command(("shutdown", "/l")),
        Call(_win_logout, "ExitWindowsEx"),
    ],
}


# ---------------------------------------------------------------- macOS


def _osascript(script: str) -> Command:
    return Command(("osascript", "-e", script))


MACOS: dict[str, list[Way]] = {
    "lock": [
        _osascript(
            'tell application "System Events" to keystroke "q" '
            "using {control down, command down}"
        ),
        Command(("pmset", "displaysleepnow")),
    ],
    "suspend": [Command(("pmset", "sleepnow"))],
    "shutdown": [_osascript('tell application "System Events" to shut down')],
    "restart": [_osascript('tell application "System Events" to restart')],
    "logout": [_osascript('tell application "System Events" to log out')],
}


# ---------------------------------------------------------------- API

WAYS: dict[str, dict[str, list[Way]]] = {
    "linux": LINUX,
    "win32": WINDOWS,
    "darwin": MACOS,
}


def perform(action: str) -> bool:
    """Run the block action. Returns True on success. ``none`` is a no-op."""
    if action == "none":
        return True
    if dry_run():
        log.warning("DRY RUN: would perform %r", action)
        return True
    platform = (
        "linux" if sys.platform.startswith(("linux", "freebsd")) else sys.platform
    )
    ways = WAYS.get(platform, {}).get(action)
    if not ways:
        log.error("Action %r is not supported on %s", action, sys.platform)
        _errors[:] = [
            (True, _("not supported on {platform}").format(platform=sys.platform))
        ]
        return False
    log.info("Action %r: starting", action)
    _errors.clear()
    ok = any(way.run() for way in ways)
    if ok:
        log.info("Action %r: accepted by the system", action)
    else:
        log.error("Action %r failed: %s", action, failure_reason())
    return ok
