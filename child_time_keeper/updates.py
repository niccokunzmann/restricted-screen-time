"""Updates of the Flatpak.

The app asks the Flatpak portal to install an update of itself
(org.freedesktop.portal.Flatpak.UpdateMonitor.Update). The portal refuses an
update that needs more permissions than the installed version, and fails for
some system-wide installations; then the app runs ``flatpak update`` on the
computer itself (flatpak-spawn --host). The new version runs after a restart;
``restart_latest`` starts it (portal, else ``flatpak run`` on the computer)
and the old process then quits.

Other ways to install (Windows, macOS, ``make install``) have no updates here.
"""

from __future__ import annotations

import configparser
import logging
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .autostart import in_flatpak
from .config import app_id
from .i18n import _

log = logging.getLogger(__name__)

PORTAL = "org.freedesktop.portal.Flatpak"
PORTAL_PATH = "/org/freedesktop/portal/Flatpak"
MONITOR = "org.freedesktop.portal.Flatpak.UpdateMonitor"
SPAWN_LATEST_VERSION = 2  # FLATPAK_SPAWN_FLAGS_LATEST_VERSION
STATUS_RUNNING, STATUS_EMPTY, STATUS_DONE, STATUS_FAILED = 0, 1, 2, 3
# The restarted app waits for the old one to quit (see __main__).
RESTART_ENV = "CTK_RESTARTED"
COMMAND = "child-time-keeper"  # "command" in the Flatpak manifest


@dataclass
class Result:
    updated: bool
    message: str
    failed: bool = False  # try again later


# ---------------------------------------------------------------- network
#
# The desktop's network monitor portal says whether there is an internet
# connection and whether it is metered: NetworkManager marks mobile data
# (and hotspots of phones) as metered. Updates wait for an unmetered one.

NETWORK_MONITOR = "org.freedesktop.portal.NetworkMonitor"
FULL_CONNECTIVITY = 4


@dataclass
class Network:
    available: bool | None = None  # None: unknown
    metered: bool | None = None
    connectivity: int | None = None  # 1 local, 2 limited, 3 captive portal, 4 full

    def wait_reason(self) -> str | None:
        """Why an automatic update should wait, or None to go ahead."""
        if self.available is False or (
            self.connectivity is not None and self.connectivity < FULL_CONNECTIVITY
        ):
            return _("Waiting for an internet connection.")
        if self.metered:
            return _("Waiting for a connection without mobile data.")
        return None


def network() -> Network:
    """Ask the network monitor portal; unknown values stay None."""
    from .system_actions import dbus_query

    def ask(method: str):
        return dbus_query(
            "SESSION",
            "org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop",
            NETWORK_MONITOR,
            method,
        )[0]

    try:
        status = {key: value for key, (_sig, value) in ask("GetStatus").items()}
        return Network(
            status.get("available"), status.get("metered"), status.get("connectivity")
        )
    except Exception as exc:  # noqa: BLE001 - older portals have no GetStatus
        log.debug("GetStatus: %s", exc)
    net = Network()
    for method, field in (
        ("GetAvailable", "available"),
        ("GetMetered", "metered"),
        ("GetConnectivity", "connectivity"),
    ):
        try:
            setattr(net, field, ask(method))
        except Exception as exc:  # noqa: BLE001
            log.debug("%s: %s", method, exc)
    return net


def available() -> bool:
    return in_flatpak()


def _call(conn, path, interface, method, signature, body):
    from jeepney import DBusAddress, new_method_call
    from jeepney.wrappers import unwrap_msg

    address = DBusAddress(path, bus_name=PORTAL, interface=interface)
    message = new_method_call(address, method, signature, body)
    return unwrap_msg(conn.send_and_get_reply(message, timeout=30))


def update(timeout: float = 900) -> Result:
    """Install an update of this app if there is one. Blocks: run in a thread.

    First through the Flatpak portal; if that fails (for example for a
    system-wide installation, or when the computer's AppArmor rules refuse
    the portal), with ``flatpak update`` on the computer itself.
    """
    if not available():
        return Result(False, _("Updates are only available in the Flatpak version."))
    result = _portal_update(timeout)
    if result.failed:
        log.info("%s Trying flatpak update on the computer itself.", result.message)
        host = _host_update(timeout)
        if host is not None:
            return host
    return result


# ---------------------------------------------------------------- host
#
# flatpak-spawn --host runs a command outside the sandbox (permission
# --talk-name=org.freedesktop.Flatpak). Updating an app is allowed for the
# active user also in a system-wide installation (polkit: app-update).


def flatpak_info() -> dict[str, str]:
    """The [Instance] values of /.flatpak-info (app-path, app-commit, ...)."""
    info = Path("/.flatpak-info")
    if not info.exists():
        return {}
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(info.read_text(encoding="utf-8", errors="replace"))
    return dict(parser["Instance"]) if parser.has_section("Instance") else {}


def installation() -> str:
    """--system or --user: where the running app is installed."""
    path = flatpak_info().get("app-path", "")
    return "--user" if "/.local/share/flatpak/" in path else "--system"


def _host(args: list[str], timeout: float) -> subprocess.CompletedProcess:
    # Fixed command lines of this module.
    return subprocess.run(  # noqa: S603
        ["flatpak-spawn", "--host", *args],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _host_update(timeout: float) -> Result | None:
    where = installation()
    try:
        done = _host(
            ["flatpak", "update", "--noninteractive", "-y", where, app_id()], timeout
        )
        if done.returncode:
            reason = (done.stderr or done.stdout).strip().splitlines()
            reason = (
                reason[-1]
                if reason
                else _("exit code {code}").format(code=done.returncode)
            )
            log.warning("flatpak update %s failed: %s", where, reason)
            return Result(
                False,
                _("The update failed: {reason}").format(reason=reason),
                failed=True,
            )
        commit = _host(["flatpak", "info", where, "--show-commit", app_id()], 60)
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("flatpak update on the computer failed: %s", exc)
        return None
    newest = commit.stdout.strip()
    running = flatpak_info().get("app-commit", "")
    log.info("flatpak update %s: running %s, installed %s", where, running, newest)
    if newest and running and newest != running:
        return Result(True, _("The new version is installed."))
    return Result(False, _("This is the newest version."))


def _portal_update(timeout: float) -> Result:
    try:
        from jeepney import MatchRule, message_bus
        from jeepney.io.blocking import Proxy, open_dbus_connection

        with open_dbus_connection(bus="SESSION") as conn:
            (monitor,) = _call(
                conn, PORTAL_PATH, PORTAL, "CreateUpdateMonitor", "a{sv}", ({},)
            )
            rule = MatchRule(
                type="signal", interface=MONITOR, member="Progress", path=monitor
            )
            Proxy(message_bus, conn).AddMatch(rule)
            try:
                with conn.filter(rule) as progress:
                    _call(conn, monitor, MONITOR, "Update", "sa{sv}", ("", {}))
                    return _wait(conn, progress, time.monotonic() + timeout)
            finally:
                _call(conn, monitor, MONITOR, "Close", "", ())
    except TimeoutError:
        return Result(False, _("The update did not finish in time."), failed=True)
    except Exception as exc:
        log.exception("Update failed")
        return Result(
            False,
            _("Could not check for updates: {problem}").format(problem=exc),
            failed=True,
        )


def _wait(conn, progress, deadline: float) -> Result:
    while True:
        signal = conn.recv_until_filtered(progress, timeout=deadline - time.monotonic())
        info = {key: value for key, (_sig, value) in signal.body[0].items()}
        status = info.get("status", STATUS_RUNNING)
        if status == STATUS_EMPTY:
            return Result(False, _("This is the newest version."))
        if status == STATUS_DONE:
            return Result(True, _("The new version is installed."))
        if status == STATUS_FAILED:
            reason = (
                info.get("error_message") or info.get("error") or _("unknown error")
            )
            return Result(
                False,
                _("The update failed: {reason}").format(reason=reason),
                failed=True,
            )


# Carried over to the new version: the app's own settings (CTK_DRY_RUN,
# CTK_CONFIG_DIR, ...) and how SDL draws (for tests without a screen).
KEEP_ENV = ("SDL_VIDEODRIVER",)


def _restart_env() -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if (k.startswith("CTK_") or k in KEEP_ENV) and k != "CTK_WATCHED"
    }
    env[RESTART_ENV] = "1"
    return env


def restart_latest() -> bool:
    """Start the newest installed version; the caller then quits."""
    # stdin, stdout and stderr must be passed: without them the portal hands
    # the environment over on fd 0-2, which flatpak refuses (--env-fd).
    null_in = os.open(os.devnull, os.O_RDONLY)
    null_out = os.open(os.devnull, os.O_WRONLY)
    try:
        from jeepney.io.blocking import open_dbus_connection

        with open_dbus_connection(bus="SESSION", enable_fds=True) as conn:
            _call(
                conn,
                PORTAL_PATH,
                PORTAL,
                "Spawn",
                "ayaaya{uh}a{ss}ua{sv}",
                (
                    b"/\0",
                    [COMMAND.encode() + b"\0"],
                    {0: null_in, 1: null_out, 2: null_out},
                    _restart_env(),
                    SPAWN_LATEST_VERSION,
                    {},
                ),
            )
    except Exception:
        log.exception("Restart through the portal failed")
        return _host_restart()
    finally:
        os.close(null_in)
        os.close(null_out)
    return True


def _host_restart() -> bool:
    """Start the newest version with flatpak run on the computer itself. It
    keeps running when this version quits (no --watch-bus)."""
    env = [f"--env={k}={v}" for k, v in _restart_env().items()]
    try:
        # Fixed command line of this module.
        subprocess.Popen(  # noqa: S603
            ["flatpak-spawn", "--host", *env, "flatpak", "run", app_id()],  # noqa: S607
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        log.exception("Restart with flatpak run failed")
        return False
    return True
