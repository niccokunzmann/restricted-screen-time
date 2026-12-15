"""The app is in English, German, French and Spanish: every text wrapped in
_("...") must have a translation in child_time_keeper/locales/<lang>.json."""

import ast
import json
import re
from pathlib import Path

import pytest

from child_time_keeper import i18n

PACKAGE = Path(i18n.__file__).parent
LANGUAGES = [code for code in i18n.LANGUAGES if code != "en"]
PLACEHOLDER = re.compile(r"\{(\w*)\}")


def texts() -> set[str]:
    """Every literal text in a call _("...") in the app's code."""
    found = set()
    for path in PACKAGE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "_"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                found.add(node.args[0].value)
    return found


def test_the_app_has_texts_to_translate():
    assert len(texts()) > 50


@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_text_is_translated(lang):
    table = json.loads((PACKAGE / "locales" / f"{lang}.json").read_text("utf-8"))
    missing = sorted(t for t in texts() if not table.get(t, "").strip())
    assert not missing, f"locales/{lang}.json lacks {len(missing)}: {missing[:10]}"


@pytest.mark.parametrize("lang", LANGUAGES)
def test_placeholders_are_kept(lang):
    table = json.loads((PACKAGE / "locales" / f"{lang}.json").read_text("utf-8"))
    for english, translated in table.items():
        assert sorted(PLACEHOLDER.findall(translated)) == sorted(
            PLACEHOLDER.findall(english)
        ), english


@pytest.mark.parametrize("lang", LANGUAGES)
def test_no_leftover_translations(lang):
    """Texts no longer in the code are removed from the catalogs."""
    table = json.loads((PACKAGE / "locales" / f"{lang}.json").read_text("utf-8"))
    assert not sorted(set(table) - texts())


def test_switching_language():
    try:
        i18n.use("de")
        assert i18n.current == "de"
        some = next(iter(i18n.catalog("de")))
        assert i18n._(some) == i18n.catalog("de")[some]
        i18n.use("en")
        assert i18n._(some) == some
    finally:
        i18n.use("en")


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"LANG": "de_DE.UTF-8"}, "de"),
        ({"LANGUAGE": "fr:en", "LANG": "en_US.UTF-8"}, "fr"),
        ({"LANG": "es_ES.UTF-8"}, "es"),
        ({"LANG": "it_IT.UTF-8"}, "en"),
        ({"LANG": "C.UTF-8"}, "en"),
        ({"LANGUAGE": "nl:es", "LANG": "nl_NL.UTF-8"}, "es"),
    ],
)
def test_system_language(monkeypatch, env, expected):
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(i18n.sys, "platform", "linux")
    assert i18n.system_language() == expected
