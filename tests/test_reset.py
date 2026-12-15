"""Reset: in the settings (storage.reset_all) and on the command line (--reset)."""

import pytest
from filelock import FileLock

from child_time_keeper import __main__ as cli
from child_time_keeper import storage, totp
from child_time_keeper.config import Session, Settings, VoiceMessage, voice_dir


@pytest.fixture
def configured(tmp_path, monkeypatch):
    monkeypatch.setenv("CTK_CONFIG_DIR", str(tmp_path))
    voice_dir().mkdir(parents=True)
    (voice_dir() / "a.wav").write_bytes(b"RIFF")
    storage.save_settings(
        Settings(
            settings_secret=totp.new_secret(),
            sessions=[
                Session(name="Homework", minutes=30, unlock_secret=totp.new_secret())
            ],
            voice_messages=[VoiceMessage(trigger="on_block", file="a.wav")],
        )
    )
    storage.save_state({"state": "unlocked", "remaining": 300, "saved_at": 1.0})
    (tmp_path / storage.LEGACY_JSON).write_text("{}")
    return tmp_path


def assert_reset(folder):
    settings = storage.load_settings()
    assert not settings.registered
    assert settings.sessions == settings.voice_messages == []
    assert settings.settings_secret is None
    assert list(voice_dir().iterdir()) == []
    assert storage.load_state()["state"] == "setup"
    assert storage.legacy_file() is None  # config.json is not offered again
    assert (folder / storage.LEGACY_IMPORTED).exists()


def test_reset_all(configured):
    fresh = storage.reset_all()
    assert not fresh.registered
    assert_reset(configured)


def test_command_line_reset_without_asking(configured, capsys):
    assert cli.main(["--reset", "--yes"]) == 0
    assert "Done" in capsys.readouterr().out
    assert_reset(configured)


def test_command_line_reset_asks_first(configured, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _prompt: "no")
    assert cli.main(["--reset"]) == 1
    assert "Nothing was changed" in capsys.readouterr().out
    assert storage.load_settings().registered

    monkeypatch.setattr("builtins.input", lambda _prompt: " Reset ")
    assert cli.main(["--reset"]) == 0
    assert_reset(configured)


def test_command_line_reset_refuses_while_the_app_runs(configured, capsys):
    with FileLock(configured / ".instance.lock"):
        assert cli.main(["--reset", "--yes"]) == 1
    assert "flatpak kill" in capsys.readouterr().err
    assert storage.load_settings().registered


def test_unknown_options_are_ignored():
    args = cli._arguments(["-psn_0_12345", "--reset"])
    assert args.reset
    assert not args.yes
