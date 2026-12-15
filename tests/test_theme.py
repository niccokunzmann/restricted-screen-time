"""Every text and button colour has high contrast, in both themes."""

import pytest

from child_time_keeper import theme

MINIMUM = 4.5  # WCAG AA for normal text


@pytest.mark.parametrize("palette", theme.PALETTES.values(), ids=lambda p: p.name)
@pytest.mark.parametrize("role", theme.ROLES)
def test_text_on_every_background(palette, role):
    for background in (
        palette.background,
        palette.block_background,
        palette.surface,
    ):
        assert theme.contrast(palette.text[role], background) >= MINIMUM, role


@pytest.mark.parametrize("palette", theme.PALETTES.values(), ids=lambda p: p.name)
def test_countdown_on_the_alarm_background(palette):
    for role in (theme.NORMAL, theme.DANGER, theme.MUTED):
        ratio = theme.contrast(palette.text[role], palette.alarm_background)
        assert ratio >= MINIMUM, role


@pytest.mark.parametrize("palette", theme.PALETTES.values(), ids=lambda p: p.name)
@pytest.mark.parametrize("role", theme.ROLES)
def test_button_text(palette, role):
    assert theme.contrast(palette.button_text, palette.button[role]) >= MINIMUM


def test_contrast_formula():
    assert theme.contrast((0, 0, 0, 1), (1, 1, 1, 1)) == pytest.approx(21)
    assert theme.contrast((1, 1, 1, 1), (1, 1, 1, 1)) == pytest.approx(1)


@pytest.mark.parametrize(
    ("appearance", "prefers_dark", "name"),
    [
        ("light", True, "light"),
        ("dark", False, "dark"),
        ("system", True, "dark"),
        ("system", False, "light"),
        ("system", None, "dark"),  # unknown: dark, as before
    ],
)
def test_choose(appearance, prefers_dark, name):
    assert theme.choose(appearance, prefers_dark).name == name
