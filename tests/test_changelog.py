"""The change log (CHANGES.md, made with towncrier) knows every release."""

import re
import tomllib
from pathlib import Path

from child_time_keeper import __version__

ROOT = Path(__file__).parent.parent
RELEASES = "https://github.com/niccokunzmann/restricted-screen-time/releases/tag/v"


def test_current_version_is_in_the_change_log():
    # Before a release: towncrier build --version X.Y.Z --yes
    changes = (ROOT / "CHANGES.md").read_text()
    assert f"## [{__version__}]({RELEASES}{__version__}) (" in changes


def test_news_fragments_have_known_types():
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["towncrier"]
    types = {t["directory"] for t in config["type"]}
    for fragment in (ROOT / "news").iterdir():
        if fragment.name.startswith("."):
            continue
        kind = fragment.name.split(".")[1] if fragment.name.count(".") else ""
        assert kind in types, fragment.name


def test_versions_are_newest_first():
    changes = (ROOT / "CHANGES.md").read_text()
    versions = re.findall(r"^## \[(\d+)\.(\d+)\.(\d+)\]", changes, re.MULTILINE)
    numbers = [tuple(map(int, v)) for v in versions]
    assert numbers == sorted(numbers, reverse=True)
    assert len(numbers) == len(set(numbers))
