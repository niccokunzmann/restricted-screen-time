"""A full disk, a failing save or an error in the interface do not end the app."""

import os
import subprocess
import sys
import textwrap

import pytest

from child_time_keeper import storage
from child_time_keeper.config import Settings, ValidationError


@pytest.fixture
def db(tmp_path):
    return tmp_path / "settings.sqlite3"


def test_reading_needs_no_write_when_nothing_is_pending(db, monkeypatch):
    storage.migrate(db)
    storage._migrated.discard(db.resolve())
    db.chmod(0o400)  # like a full disk: writing fails
    try:
        if os.access(db, os.W_OK):
            pytest.skip("root can write anyway")
        assert storage.migrate(db) == []
        assert storage.load_settings(db) == Settings()
    finally:
        db.chmod(0o600)


def test_a_stale_migration_lock_is_broken(db):
    import sqlite3

    from yoyo import get_backend

    backend = get_backend(storage.yoyo_uri(db))
    backend.ensure_internal_schema_updated()  # an app ended before the first migration
    backend.connection.close()
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO yoyo_lock (locked, ctime, pid) VALUES (1, 0, 1)")
    assert storage.migrate(db)  # applied, not "Database locked"
    assert storage.load_settings(db) == Settings()


@pytest.mark.skipif(sys.platform != "linux", reason="RLIMIT_FSIZE as a full disk")
def test_a_full_disk_keeps_the_settings_readable(tmp_path):
    db = tmp_path / "settings.sqlite3"
    storage.save_settings(Settings(laptop_name="kid-laptop"), db)
    code = textwrap.dedent(f"""
        import resource, signal
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))  # every write fails
        from child_time_keeper import storage
        from child_time_keeper.config import Settings
        from pathlib import Path
        s = storage.load_settings(Path({str(db)!r}))
        assert s.laptop_name == "kid-laptop", s
        try:
            storage.save_settings(Settings(laptop_name="other"), Path({str(db)!r}))
        except Exception as e:
            print("save failed:", type(e).__name__)
        print("read ok")
    """)
    out = subprocess.run(  # noqa: S603 - this Python, our code
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert out.returncode == 0, out.stderr
    assert "read ok" in out.stdout
    assert "save failed" in out.stdout
    assert storage.load_settings(db).laptop_name == "kid-laptop"


# ---- the app ------------------------------------------------------------
# Not child_time_keeper.app: importing it opens Kivy's window, which ends the
# process where there is no display.
from child_time_keeper import resilience as app  # noqa: E402


def full_disk(*_args, **_kw):
    raise OSError(28, "No space left on device")


def test_a_failing_save_is_reported_not_raised(monkeypatch):
    notices = []
    monkeypatch.setattr(app, "_notice", notices.append)
    monkeypatch.setattr(app.storage, "save_settings", full_disk)
    monkeypatch.setattr(app.storage, "save_state", full_disk)
    assert app.save_settings(Settings()) is False
    assert app.save_state({"state": "blocking"}) is False
    assert notices == [_disk_full_text()] * 2


def _disk_full_text():
    return "The settings could not be saved. Is the disk full?"


def test_invalid_settings_still_reach_the_form(monkeypatch):
    def invalid(_settings):
        raise ValidationError("name", "too long")

    monkeypatch.setattr(app.storage, "save_settings", invalid)
    with pytest.raises(ValidationError):
        app.save_settings(Settings())


def test_the_lock_screen_appears_although_saving_fails(monkeypatch):
    """The controller saves the state before it shows the lock screen."""
    from child_time_keeper.controller import BLOCKING, Controller

    monkeypatch.setattr(app, "_notice", lambda _t: None)
    monkeypatch.setattr(app.storage, "save_state", full_disk)
    monkeypatch.setattr(app.storage, "save_settings", full_disk)
    shown = []

    class Listener:
        def __getattr__(self, name):
            return lambda *_a, **_k: shown.append(name)

    from child_time_keeper import totp
    from child_time_keeper.config import Session

    settings = Settings(
        settings_secret=totp.new_secret(),
        sessions=[
            Session(name="Homework", minutes=30, unlock_secret=totp.new_secret())
        ],
    )
    ctrl = Controller(
        settings, Listener(), save=app.save_settings, save_state=app.save_state
    )
    ctrl.start(None)
    ctrl.block_now()
    assert ctrl.state == BLOCKING
    assert "on_state_changed" in shown


def test_errors_in_the_interface_are_passed(monkeypatch):
    from kivy.base import ExceptionManager

    monkeypatch.setattr(app, "_notice", lambda _t: None)
    now = [0.0]
    handler = app.KeepRunning(clock=lambda: now[0])
    assert handler.handle_exception(MemoryError()) == ExceptionManager.PASS
    assert handler.handle_exception(OSError(28, "full")) == ExceptionManager.PASS
    assert handler.handle_exception(SystemExit(0)) == ExceptionManager.RAISE
    assert handler.handle_exception(KeyboardInterrupt()) == ExceptionManager.RAISE


def test_a_loop_of_errors_ends_the_app_for_the_watcher(monkeypatch):
    from kivy.base import ExceptionManager

    monkeypatch.setattr(app, "_notice", lambda _t: None)
    handler = app.KeepRunning(clock=lambda: 0.0)
    results = [handler.handle_exception(ValueError()) for _ in range(app.ERROR_LIMIT)]
    assert set(results) == {ExceptionManager.PASS}
    assert handler.handle_exception(ValueError()) == ExceptionManager.RAISE
