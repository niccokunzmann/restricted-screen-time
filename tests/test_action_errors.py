"""When standby, shutdown, ... fails, the lock screen can say why."""

import pytest

from child_time_keeper import system_actions as sa


class DBusError(Exception):
    """Like jeepney's DBusErrorResponse: a name and the message in data."""

    def __init__(self, name, message):
        super().__init__(f"[{name}] ({message!r},)")
        self.name = name
        self.data = (message,)


@pytest.fixture
def linux(monkeypatch):
    monkeypatch.delenv("CTK_DRY_RUN", raising=False)
    monkeypatch.setattr(sa.sys, "platform", "linux")
    monkeypatch.setattr(sa.shutil, "which", lambda _cmd: None)  # no systemctl


def refuse_with(monkeypatch, error, inhibitors=()):
    def query(_bus, _name, _path, _iface, method, *_args):
        if method == "ListInhibitors":
            return (list(inhibitors),)
        raise error

    monkeypatch.setattr(sa, "dbus_query", query)


def test_apparmor_error_is_the_reason(linux, monkeypatch):
    refuse_with(
        monkeypatch,
        DBusError(
            "org.freedesktop.DBus.Error.FileNotFound",
            "Failed to query AppArmor policy: No such file or directory",
        ),
    )
    assert not sa.perform("suspend")
    assert sa.failure_reason() == (
        "Failed to query AppArmor policy: No such file or directory "
        "(org.freedesktop.DBus.Error.FileNotFound)"
    )


def test_inhibitor_names_the_blocking_program(linux, monkeypatch):
    refuse_with(
        monkeypatch,
        DBusError(
            "org.freedesktop.login1.BlockedByInhibitorLock",
            "Operation denied due to active block inhibitor",
        ),
        inhibitors=[
            ("sleep", "GNOME Software", "Installing updates", "block", 1000, 42),
            ("sleep", "gsd-power", "", "delay", 1000, 43),
        ],
    )
    assert not sa.perform("shutdown")
    reason = sa.failure_reason()
    assert reason.startswith("Operation denied due to active block inhibitor")
    assert reason.endswith("Blocked by: GNOME Software (Installing updates)")
    assert "gsd-power" not in reason  # a delay does not block


def test_missing_desktop_service_is_not_the_reason(linux, monkeypatch):
    calls = []

    def query(_bus, name, *_args):
        calls.append(name)
        if name == "org.freedesktop.ScreenSaver":
            raise DBusError("org.freedesktop.DBus.Error.ServiceUnknown", "no such name")
        raise DBusError("org.example.Error.Denied", "Not allowed")

    monkeypatch.setattr(sa, "dbus_query", query)
    assert not sa.perform("lock")
    assert calls[0] == "org.freedesktop.ScreenSaver"
    assert sa.failure_reason() == "Not allowed (org.example.Error.Denied)"


def test_success_after_a_failure_forgets_the_reason(linux, monkeypatch):
    refuse_with(monkeypatch, DBusError("a.B", "first"))
    assert not sa.perform("suspend")
    monkeypatch.setattr(sa, "dbus_query", lambda *_a: ())
    assert sa.perform("suspend")
    assert sa.failure_reason() == "unknown"


def test_every_dbus_way_is_allowed_by_the_flatpak_manifest():
    from pathlib import Path

    manifest = (
        Path(__file__).parent.parent
        / "packaging/flatpak/io.github.childtimekeeper.ChildTimeKeeper.yml"
    ).read_text()
    for action, ways in sa.LINUX.items():
        for way in ways:
            if isinstance(way, sa.DBus):
                flag = "--talk-name" if way.bus == "SESSION" else "--system-talk-name"
                assert f"{flag}={way.name}\n" in manifest, (action, way.name)
    assert "--talk-name=org.freedesktop.Flatpak\n" in manifest  # flatpak-spawn


def test_commands_run_on_the_host_in_flatpak(linux, monkeypatch):
    ran = []
    monkeypatch.setenv("FLATPAK_ID", "io.github.childtimekeeper.ChildTimeKeeper")
    monkeypatch.setattr(sa, "_run", lambda cmd: ran.append(cmd) or False)
    refuse_with(monkeypatch, DBusError("org.freedesktop.DBus.Error.AccessDenied", "no"))
    assert not sa.perform("suspend")
    assert ran == [
        ["flatpak-spawn", "--host", "systemctl", "suspend"],
        ["flatpak-spawn", "--host", "loginctl", "suspend"],
    ]


def test_ways_are_tried_until_one_works(linux, monkeypatch):
    calls = []

    def query(_bus, name, _path, _iface, method, *_args):
        calls.append((name, method))
        if name == "org.freedesktop.login1":
            raise DBusError("org.freedesktop.DBus.Error.FileNotFound", "AppArmor")
        return ()

    monkeypatch.setattr(sa, "dbus_query", query)
    assert sa.perform("suspend")
    assert calls == [
        ("org.freedesktop.login1", "Suspend"),
        ("org.freedesktop.PowerManagement", "Suspend"),
    ]


def test_session_id_is_filled_in(linux, monkeypatch):
    ran = []
    monkeypatch.delenv("FLATPAK_ID", raising=False)
    monkeypatch.setattr(sa, "in_flatpak", lambda: False)
    monkeypatch.setenv("XDG_SESSION_ID", "c7")
    monkeypatch.setattr(sa, "_run", lambda cmd: ran.append(cmd) or False)
    sa.Command(("loginctl", "terminate-session", "$XDG_SESSION_ID")).run()
    assert ran == [["loginctl", "terminate-session", "c7"]]
    monkeypatch.delenv("XDG_SESSION_ID")
    assert not sa.Command(("loginctl", "terminate-session", "$XDG_SESSION_ID")).run()
    assert len(ran) == 1
