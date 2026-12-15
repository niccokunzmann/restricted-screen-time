"""Updates when the portal fails: flatpak update on the computer itself."""

import subprocess

import pytest

from child_time_keeper import updates
from child_time_keeper.config import APP_ID


def done(stdout="", stderr="", returncode=0):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


@pytest.fixture
def portal_fails(monkeypatch):
    monkeypatch.setattr(updates, "available", lambda: True)
    monkeypatch.setattr(
        updates,
        "_portal_update",
        lambda _t: updates.Result(
            False, "The update failed: not installed", failed=True
        ),
    )
    monkeypatch.setattr(
        updates,
        "flatpak_info",
        lambda: {
            "app-path": "/var/lib/flatpak/app/x/current/aaa/files",
            "app-commit": "aaa",
        },
    )


def host(monkeypatch, *answers):
    calls = []
    answers = list(answers)

    def run(args, _timeout):
        calls.append(args)
        return answers.pop(0)

    monkeypatch.setattr(updates, "_host", run)
    return calls


def test_system_wide_update_with_flatpak(portal_fails, monkeypatch):
    calls = host(monkeypatch, done("Updating..."), done("bbb\n"))
    result = updates.update()
    assert result.updated
    assert calls[0] == [
        "flatpak",
        "update",
        "--noninteractive",
        "-y",
        "--system",
        APP_ID,
    ]
    assert calls[1] == ["flatpak", "info", "--system", "--show-commit", APP_ID]


def test_nothing_new(portal_fails, monkeypatch):
    host(monkeypatch, done("Nothing to do."), done("aaa\n"))
    result = updates.update()
    assert not result.updated
    assert not result.failed


def test_host_update_fails(portal_fails, monkeypatch):
    host(
        monkeypatch,
        done(stderr="error: Unable to connect\nerror: offline", returncode=1),
    )
    result = updates.update()
    assert result.failed
    assert result.message == "The update failed: error: offline"


def test_no_flatpak_spawn_keeps_the_portal_result(portal_fails, monkeypatch):
    def run(_args, _timeout):
        raise FileNotFoundError("flatpak-spawn")

    monkeypatch.setattr(updates, "_host", run)
    assert updates.update().message == "The update failed: not installed"


def test_user_installation(monkeypatch):
    monkeypatch.setattr(
        updates,
        "flatpak_info",
        lambda: {"app-path": "/home/kid/.local/share/flatpak/app/x/current/a/files"},
    )
    assert updates.installation() == "--user"
