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

log = logging.getLogger(__name__)


def dry_run() -> bool:
    return os.environ.get("CTK_DRY_RUN", "") not in ("", "0")


def _run(cmd: list[str]) -> bool:
    if not shutil.which(cmd[0]):
        log.info("Not available: %s", cmd[0])
        return False
    try:
        # Fixed commands from this module, resolved on PATH like a shell would.
        result = subprocess.run(cmd, timeout=15, capture_output=True, check=False)  # noqa: S603
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("Failed: %s: %s", " ".join(cmd), exc)
        return False
    if result.returncode:
        output = (result.stderr or result.stdout).decode(errors="replace").strip()
        log.warning("Failed (%s): %s: %s", result.returncode, " ".join(cmd), output)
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
        return False
    except Exception as exc:  # noqa: BLE001 - any D-Bus failure -> try next method
        log.warning("Failed: %s: %s: %s", where, type(exc).__name__, exc)
        if "Inhibitor" in str(exc):
            _log_inhibitors()
        return False
    log.info("Done: %s", where)
    return True


def _log_inhibitors() -> None:
    """Name the programs that block standby, shutdown or restart."""
    try:
        rows = dbus_query("SYSTEM", *LOGIN1, "ListInhibitors")[0]
    except Exception as exc:  # noqa: BLE001
        log.warning("Could not list the inhibitors: %s", exc)
        return
    for what, who, why, mode, uid, pid in rows:
        if mode == "block":
            log.warning(
                "Blocked by %r (pid %s, uid %s) for %s: %s", who, pid, uid, what, why
            )


LOGIN1 = (
    "org.freedesktop.login1",
    "/org/freedesktop/login1",
    "org.freedesktop.login1.Manager",
)


def _linux_lock() -> bool:
    attempts = [
        lambda: _dbus_call(
            "SESSION",
            "org.freedesktop.ScreenSaver",
            "/org/freedesktop/ScreenSaver",
            "org.freedesktop.ScreenSaver",
            "Lock",
        ),
        lambda: _dbus_call(
            "SESSION",
            "org.gnome.ScreenSaver",
            "/org/gnome/ScreenSaver",
            "org.gnome.ScreenSaver",
            "Lock",
        ),
        lambda: _dbus_call(
            "SYSTEM",
            "org.freedesktop.login1",
            "/org/freedesktop/login1/session/auto",
            "org.freedesktop.login1.Session",
            "Lock",
        ),
        lambda: _run(["loginctl", "lock-session"]),
        lambda: _run(["xdg-screensaver", "lock"]),
    ]
    return any(a() for a in attempts)


def _linux_suspend() -> bool:
    return _dbus_call("SYSTEM", *LOGIN1, "Suspend", "b", (False,)) or _run(
        ["systemctl", "suspend"]
    )


def _linux_shutdown() -> bool:
    return _dbus_call("SYSTEM", *LOGIN1, "PowerOff", "b", (False,)) or _run(
        ["systemctl", "poweroff"]
    )


def _linux_restart() -> bool:
    return _dbus_call("SYSTEM", *LOGIN1, "Reboot", "b", (False,)) or _run(
        ["systemctl", "reboot"]
    )


def _linux_logout() -> bool:
    session_id = os.environ.get("XDG_SESSION_ID", "")
    attempts = [
        # GNOME, Budgie, Cinnamon (1 = without asking)
        lambda: _dbus_call(
            "SESSION",
            "org.gnome.SessionManager",
            "/org/gnome/SessionManager",
            "org.gnome.SessionManager",
            "Logout",
            "u",
            (1,),
        ),
        # KDE Plasma 6 and 5
        lambda: _dbus_call(
            "SESSION", "org.kde.Shutdown", "/Shutdown", "org.kde.Shutdown", "logout"
        ),
        lambda: _dbus_call(
            "SESSION",
            "org.kde.ksmserver",
            "/KSMServer",
            "org.kde.KSMServerInterface",
            "logout",
            "iii",
            (0, 0, 0),
        ),
        # Xfce (no dialog, allow saving)
        lambda: _dbus_call(
            "SESSION",
            "org.xfce.SessionManager",
            "/org/xfce/SessionManager",
            "org.xfce.Session.Manager",
            "Logout",
            "bb",
            (False, True),
        ),
        # Any desktop: end the login session.
        lambda: _dbus_call(
            "SYSTEM",
            "org.freedesktop.login1",
            "/org/freedesktop/login1/session/auto",
            "org.freedesktop.login1.Session",
            "Terminate",
        ),
        lambda: (
            bool(session_id) and _run(["loginctl", "terminate-session", session_id])
        ),
    ]
    return any(a() for a in attempts)


# ---------------------------------------------------------------- Windows


def _win_lock() -> bool:
    try:
        import ctypes

        return bool(ctypes.windll.user32.LockWorkStation())
    except Exception:  # noqa: BLE001
        return _run(["rundll32.exe", "user32.dll,LockWorkStation"])


def _win_suspend() -> bool:
    try:
        import ctypes

        hibernate = force = disable_wake_events = False
        return bool(
            ctypes.windll.powrprof.SetSuspendState(
                hibernate, force, disable_wake_events
            )
        )
    except Exception:  # noqa: BLE001
        return _run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])


def _win_shutdown() -> bool:
    return _run(["shutdown", "/s", "/t", "0"])


def _win_restart() -> bool:
    return _run(["shutdown", "/r", "/t", "0"])


def _win_logout() -> bool:
    return _run(["shutdown", "/l"])


# ---------------------------------------------------------------- macOS


def _mac_lock() -> bool:
    return _run(
        [
            "osascript",
            "-e",
            (
                'tell application "System Events" to keystroke "q" '
                "using {control down, command down}"
            ),
        ]
    ) or _run(["pmset", "displaysleepnow"])


def _mac_suspend() -> bool:
    return _run(["pmset", "sleepnow"])


def _mac_shutdown() -> bool:
    return _run(["osascript", "-e", 'tell application "System Events" to shut down'])


def _mac_restart() -> bool:
    return _run(["osascript", "-e", 'tell application "System Events" to restart'])


def _mac_logout() -> bool:
    return _run(["osascript", "-e", 'tell application "System Events" to log out'])


# ---------------------------------------------------------------- API

_TABLE = {
    "linux": {
        "lock": _linux_lock,
        "suspend": _linux_suspend,
        "logout": _linux_logout,
        "restart": _linux_restart,
        "shutdown": _linux_shutdown,
    },
    "win32": {
        "lock": _win_lock,
        "suspend": _win_suspend,
        "logout": _win_logout,
        "restart": _win_restart,
        "shutdown": _win_shutdown,
    },
    "darwin": {
        "lock": _mac_lock,
        "suspend": _mac_suspend,
        "logout": _mac_logout,
        "restart": _mac_restart,
        "shutdown": _mac_shutdown,
    },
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
    func = _TABLE.get(platform, {}).get(action)
    if func is None:
        log.error("Action %r is not supported on %s", action, sys.platform)
        return False
    log.info("Action %r: starting", action)
    ok = func()
    if ok:
        log.info("Action %r: accepted by the system", action)
    else:
        log.error("Action %r failed: every way to do it was refused", action)
    return ok
