"""The app is published under its official ID and, for old installations,
under its old ID; each installation keeps the ID it was installed with."""

import re
from pathlib import Path

import pytest

from child_time_keeper import autostart, updates
from child_time_keeper.config import APP_ID, APP_IDS, LEGACY_APP_ID, app_id

ROOT = Path(__file__).parent.parent
OFFICIAL = "io.github.niccokunzmann.ChildTimeKeeper"
OLD = "io.github.childtimekeeper.ChildTimeKeeper"


def test_the_ids():
    assert APP_ID == OFFICIAL
    assert LEGACY_APP_ID == OLD
    assert APP_IDS == (OFFICIAL, OLD)


def test_the_old_manifest_differs_only_in_the_app_id():
    new = (ROOT / f"packaging/flatpak/{OFFICIAL}.yml").read_text()
    old = (ROOT / f"packaging/flatpak/{OLD}.yml").read_text()
    assert new.startswith(f"app-id: {OFFICIAL}\n")
    body = re.sub(r"\A(#.*\n)*app-id: .*\n", "", old)
    assert body == new.split("\n", 1)[1], (
        f"packaging/flatpak/{OLD}.yml must be {OFFICIAL}.yml with only the app-id "
        "changed"
    )
    assert f"app-id: {OLD}\n" in old


def test_the_desktop_files_are_installed_under_the_built_id():
    manifest = (ROOT / f"packaging/flatpak/{OFFICIAL}.yml").read_text()
    for suffix in ("desktop", "metainfo.xml", "svg"):
        assert (ROOT / f"packaging/linux/{OFFICIAL}.{suffix}").exists()
        assert f"${{FLATPAK_ID}}.{suffix}" in manifest
    metainfo = (ROOT / f"packaging/linux/{OFFICIAL}.metainfo.xml").read_text()
    assert f"<id>{OFFICIAL}</id>" in metainfo
    assert (
        f"Icon={OFFICIAL}\n"
        in (ROOT / f"packaging/linux/{OFFICIAL}.desktop").read_text()
    )


def test_the_workflow_builds_both_ids():
    workflow = (ROOT / ".github/workflows/build.yml").read_text()
    assert f"APP_ID: {OFFICIAL}\n" in workflow
    assert f"OLD_APP_ID: {OLD}\n" in workflow
    assert 'for id in "$APP_ID" "$OLD_APP_ID"; do' in workflow


def test_the_website_offers_both_flatpakrefs():
    hugo = (ROOT / "website/hugo.toml").read_text()
    assert f'appId = "{OFFICIAL}"' in hugo
    assert f'oldAppId = "{OLD}"' in hugo
    assert f'baseName = "{OLD}"' in hugo


@pytest.mark.parametrize(
    ("flatpak_id", "expected"),
    [(None, OFFICIAL), (OFFICIAL, OFFICIAL), (OLD, OLD), ("org.other.App", OFFICIAL)],
)
def test_an_installation_keeps_its_id(monkeypatch, flatpak_id, expected):
    if flatpak_id is None:
        monkeypatch.delenv("FLATPAK_ID", raising=False)
    else:
        monkeypatch.setenv("FLATPAK_ID", flatpak_id)
    assert app_id() == expected


def test_an_old_installation_updates_itself(monkeypatch):
    import subprocess

    monkeypatch.setenv("FLATPAK_ID", OLD)
    monkeypatch.setattr(updates, "installation", lambda: "--user")
    monkeypatch.setattr(updates, "flatpak_info", dict)
    calls = []

    def host(cmd, _timeout):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(updates, "_host", host)
    updates._host_update(10)
    assert calls[0] == ["flatpak", "update", "--noninteractive", "-y", "--user", OLD]
    assert calls[1][-1] == OLD
    assert autostart.launch_command() == ["flatpak", "run", OLD]


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv("CTK_NO_AUTOSTART", raising=False)
    monkeypatch.delenv("FLATPAK_ID", raising=False)
    monkeypatch.setattr(autostart.sys, "platform", "linux")
    monkeypatch.setattr(autostart.Path, "home", lambda: tmp_path)
    return tmp_path / ".config" / "autostart"


def test_without_flatpak_the_old_entry_is_replaced(home, monkeypatch):
    monkeypatch.setattr(autostart, "in_flatpak", lambda: False)
    home.mkdir(parents=True)
    (home / f"{OLD}.desktop").write_text("[Desktop Entry]\n")
    autostart.set_autostart(configured=True)
    assert not (home / f"{OLD}.desktop").exists()
    assert f"Icon={OFFICIAL}\n" in (home / f"{OFFICIAL}.desktop").read_text()


def test_in_flatpak_the_other_installation_is_left_alone(home, monkeypatch):
    monkeypatch.setattr(autostart, "in_flatpak", lambda: True)
    monkeypatch.setenv("FLATPAK_ID", OLD)
    home.mkdir(parents=True)
    (home / f"{OFFICIAL}.desktop").write_text("[Desktop Entry]\n")
    autostart.set_autostart(configured=True)
    assert (home / f"{OFFICIAL}.desktop").exists()
    text = (home / f"{OLD}.desktop").read_text()
    assert f"Exec=flatpak run {OLD}\n" in text
    assert f"Icon={OLD}\n" in text
