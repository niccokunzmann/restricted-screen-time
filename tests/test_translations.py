"""The website is in English, German, French and Spanish; every text must be
translated. These tests fail when a translation is missing or out of step."""

import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "website"
LANGUAGES = ("de", "fr", "es")
PLACEHOLDER = re.compile(r"\{\{\s*\.(\w+)\s*\}\}")
TAG = re.compile(r"</?([a-z]+)")
# Names that stay the same in every language (data/authenticators.yaml).
SAME_IN_ALL = {
    "Android", "iOS", "Windows", "macOS", "Linux", "Google Play", "F-Droid",
    "Obtainium", "Appteka", "App Store", "winget", "Homebrew", "Flathub",
    "AppImage", "postmarketOS", "Mobian", "OpenStore", "Chum", "Aurora Store",
}  # fmt: skip


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def english_pages():
    return sorted(
        p
        for p in (SITE / "content").rglob("*.md")
        if not re.search(r"\.[a-z]{2}\.md$", p.name)
    )


def headings(text: str):
    """(text, explicit id or None) of the Markdown headings outside code."""
    text = re.sub(r"(?ms)^```.*?^```", "", text)
    for line in re.findall(r"(?m)^#{1,6} (.+)$", text):
        m = re.match(r"(.*?)\s*\{#([\w-]+)\}\s*$", line)
        yield (m.group(1), m.group(2)) if m else (line, None)


def anchor(title: str) -> str:
    """Hugo's default heading id, for the simple headings of this site."""
    title = re.sub(r"[^\w\s-]", "", title.lower())
    return re.sub(r"\s+", "-", title.strip())


def shortcodes(text: str):
    return sorted(re.findall(r"\{\{<[^>]*>\}\}", text))


@pytest.mark.parametrize("lang", LANGUAGES)
def test_template_texts_are_translated(lang):
    english = load(SITE / "i18n" / "en.yaml")
    other = load(SITE / "i18n" / f"{lang}.yaml")
    assert set(other) == set(english)
    for key, text in english.items():
        assert other[key].strip(), key
        assert sorted(PLACEHOLDER.findall(other[key])) == sorted(
            PLACEHOLDER.findall(text)
        ), key
        assert sorted(TAG.findall(other[key])) == sorted(TAG.findall(text)), key


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("page", english_pages(), ids=lambda p: p.name)
def test_pages_are_translated(page, lang):
    translated = page.with_name(page.name[: -len(".md")] + f".{lang}.md")
    assert translated.exists(), f"{translated.relative_to(ROOT)} is missing"
    english, other = page.read_text("utf-8"), translated.read_text("utf-8")
    assert shortcodes(other) == shortcodes(english)
    # Links to a part of a page must work in every language.
    ids = {i for _, i in headings(other) if i}
    seen: dict[str, int] = {}
    for title, explicit in headings(english):
        wanted = explicit or anchor(title)
        # Hugo numbers repeated headings: linux, linux-1, ...
        if wanted in seen:
            seen[wanted] += 1
            wanted = f"{wanted}-{seen[wanted]}"
        else:
            seen[wanted] = 0
        assert wanted in ids, f"{translated.name}: {title} needs {{#{wanted}}}"


def data_texts():
    texts = []
    for p in load(SITE / "data" / "authenticators.yaml"):
        texts += [p["name"], p["intro"]]
        texts += [s["text"] for s in p.get("systems", [])]
        texts += [s["label"] for s in p.get("stores", [])]
        for app in p.get("apps", []):
            texts.append(app["about"])
            texts += [w["label"] for w in app["ways"]]
    gallery = json.loads((SITE / "data" / "gallery.json").read_text("utf-8"))
    for v in gallery["versions"]:
        texts += [v["note"]] if v.get("note") else []
        texts += [t for s in v["shots"] for t in (s["title"], s["caption"])]
    return sorted({t for t in texts if t not in SAME_IN_ALL})


@pytest.mark.parametrize("lang", LANGUAGES)
def test_data_texts_are_translated(lang):
    table = load(SITE / "data" / "translations" / f"{lang}.yaml")
    missing = [t for t in data_texts() if not table.get(t, "").strip()]
    assert not missing, f"data/translations/{lang}.yaml lacks: {missing}"


@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_language_has_gallery_version_pages(lang):
    adapter = SITE / "content" / "gallery" / f"_content.{lang}.gotmpl"
    assert adapter.exists()
