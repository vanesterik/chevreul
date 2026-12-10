from html.parser import HTMLParser

import pytest

from froopyland.colors import ColorMode, get_lightness_range
from froopyland.render import Swatch, render_palette


class _Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.hexes = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
        if "data-hex" in attributes:
            self.hexes.append((attributes.get("class"), attributes["data-hex"]))


def _parse(page):
    collector = _Collector()
    collector.feed(page)
    return collector


SWATCHES = [
    Swatch(hex="#F9C1CE", name="Hermosa Pink", cmyk=(0, 30, 6, 0)),
    Swatch(hex="#1b1f3b", name="Deep Slate"),
]


def test_page_is_complete_html_with_title_and_search_meta():
    page = render_palette(SWATCHES, title="Combination 176")
    assert page.startswith("<!DOCTYPE html>")
    assert "<title>Combination 176</title>" in page
    tags = _parse(page).tags
    search = [a for t, a in tags if t == "meta" and a.get("name") == "claude:search"]
    assert len(search) == 1
    assert "Hermosa Pink" in search[0]["content"]
    assert len(search[0]["content"]) < 600


def test_one_block_per_color_with_readable_ink():
    page = render_palette(SWATCHES, title="Two colors")
    blocks = [hex_value for cls, hex_value in _parse(page).hexes if cls == "block"]
    assert blocks == ["#f9c1ce", "#1b1f3b"]
    assert "background:#f9c1ce;color:#111111" in page
    assert "background:#1b1f3b;color:#ffffff" in page
    assert "cmyk 0 30 6 0" in page
    assert "repeat(2,minmax(0,1fr))" in page


def test_ranges_render_every_step_and_mark_the_closest():
    page = render_palette(
        SWATCHES[:1], title="Shades", mode=ColorMode.LIGHTNESS, degrees=20
    )
    chips = [(cls, hex_value) for cls, hex_value in _parse(page).hexes if "chip" in cls]
    assert [hex_value for _, hex_value in chips] == get_lightness_range("#f9c1ce", 20)
    assert sum("here" in cls for cls, _ in chips) == 1


def test_no_ranges_without_mode():
    assert 'class="chip' not in render_palette(SWATCHES, title="Plain")


def test_values_are_escaped():
    page = render_palette(
        [Swatch(hex="#000000", name="<b>Bold</b>")],
        title='Mine & "yours"',
        note="<script>alert(1)</script>",
    )
    assert "<b>Bold</b>" not in page
    assert "&lt;b&gt;Bold&lt;/b&gt;" in page
    assert "Mine &amp; &quot;yours&quot;" in page
    assert "<script>alert(1)</script>" not in page


def test_unnamed_colors_use_their_hex_and_skip_the_wada_credit():
    page = render_palette([Swatch(hex="abc")], title="Custom")
    assert "<strong>#aabbcc</strong>" in page
    assert "Wada" not in page.split("<footer")[1]


def test_empty_palette_is_rejected():
    with pytest.raises(ValueError):
        render_palette([], title="Nothing")
