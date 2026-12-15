"""The debug report: useful for a bug report, without any secrets."""

import pytest

from child_time_keeper import __main__ as cli
from child_time_keeper import __version__, diagnostics, storage, totp
from child_time_keeper.config import Session, Settings


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("CTK_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(diagnostics.sys, "platform", "test")  # no D-Bus calls
    s = Settings(
        laptop_name="kid-laptop",
        settings_secret=totp.new_secret(),
        sessions=[
            Session(name="Homework", minutes=30, unlock_secret=totp.new_secret())
        ],
    )
    storage.save_settings(s)
    (tmp_path / diagnostics.LOG_FILE).write_text(
        "".join(f"line {i}\n" for i in range(1000))
    )
    return s


def test_report_has_no_secrets(settings):
    text = diagnostics.report(settings, {"state": "blocking"})
    assert settings.settings_secret not in text
    assert settings.sessions[0].unlock_secret not in text
    assert f"version: {__version__}" in text
    assert "kid-laptop" in text
    assert "Homework (30 min)" in text
    assert "'blocking'" in text


def test_report_ends_with_the_log(settings):
    text = diagnostics.report(settings)
    assert text.rstrip().endswith("line 999")
    assert "line 599" not in text  # only the last LOG_LINES lines
    assert f"line {1000 - diagnostics.LOG_LINES}" in text


def test_save_report(settings, tmp_path):
    path = diagnostics.save_report(tmp_path / "Downloads", settings)
    assert path.parent == tmp_path / "Downloads"
    assert path.name.startswith("child-time-keeper-debug-")
    assert path.read_text().startswith("# ")


def test_command_line_report(settings, capsys):
    assert cli.main(["--debug-report"]) == 0
    out = capsys.readouterr().out
    assert "kid-laptop" in out
    assert settings.settings_secret not in out
