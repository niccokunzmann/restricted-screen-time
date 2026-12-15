"""Autostart only on an account where the app is set up."""

import pytest

from child_time_keeper import autostart
from child_time_keeper.config import APP_ID


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv("CTK_NO_AUTOSTART", raising=False)
    monkeypatch.setattr(autostart.sys, "platform", "linux")
    monkeypatch.setattr(autostart.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(autostart, "in_flatpak", lambda: True)
    return tmp_path / ".config" / "autostart" / f"{APP_ID}.desktop"


def test_set_up_starts_at_login(home):
    autostart.set_autostart(configured=True)
    assert "Exec=flatpak run" in home.read_text()


def test_not_set_up_does_not_start_at_login(home):
    autostart.set_autostart(configured=True)
    autostart.set_autostart(configured=False)
    assert not home.exists()
    autostart.set_autostart(configured=False)  # nothing to remove: no error
