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
        SWATCHES[:1], title="Shades", modes=[ColorMode.LIGHTNESS], degrees=20
    )
    chips = [(cls, hex_value) for cls, hex_value in _parse(page).hexes if "chip" in cls]
    assert [hex_value for _, hex_value in chips] == get_lightness_range("#f9c1ce", 20)
    assert sum("here" in cls for cls, _ in chips) == 1


def _range_headings(page):
    return [
        line.split("<h2>")[1].split("</h2>")[0]
        for line in page.split('<section class="band ranges">')[1:]
    ]


@pytest.mark.parametrize(
    "modes",
    [
        [ColorMode.HUE, ColorMode.CHROMA, ColorMode.LIGHTNESS],
        [ColorMode.CHROMA, ColorMode.HUE, ColorMode.LIGHTNESS],
    ],
)
def test_ranges_always_run_lightness_chroma_hue(modes):
    page = render_palette(SWATCHES, title="All three", modes=modes)
    assert _range_headings(page) == [
        "Lightness range per color",
        "Chroma range per color",
        "Hue range per color",
    ]
    assert page.count('class="range"') == 3 * len(SWATCHES)


def test_a_subset_of_modes_keeps_the_fixed_order():
    page = render_palette(
        SWATCHES[:1], title="Two", modes=[ColorMode.HUE, ColorMode.LIGHTNESS]
    )
    assert _range_headings(page) == [
        "Lightness range per color",
        "Hue range per color",
    ]


def test_palette_and_first_range_are_spaced_like_two_ranges():
    # Between two ranges the band padding counts twice, bottom plus top; the
    # plate has none of its own, so the first range adds the missing band.
    page = render_palette(SWATCHES, title="Spacing", modes=[ColorMode.HUE])
    assert ".band{padding-block:var(--band)" in page
    assert ".plate+.ranges{margin-top:var(--band)}" in page
    # The last strip's own bottom padding would widen only the gaps between
    # ranges, so it is dropped.
    assert ".range:last-child{padding-bottom:0}" in page


def test_each_mode_gets_its_own_default_step():
    page = render_palette(
        SWATCHES[:1], title="Defaults", modes=[ColorMode.HUE, ColorMode.LIGHTNESS]
    )
    assert "hue, 30° steps · 12 colors" in page
    assert "lightness, 10° steps · 11 colors" in page


def test_a_repeated_mode_is_shown_once():
    page = render_palette(
        SWATCHES[:1], title="Twice", modes=[ColorMode.HUE, ColorMode.HUE]
    )
    assert _range_headings(page) == ["Hue range per color"]


@pytest.mark.parametrize("modes", [None, []])
def test_no_ranges_without_modes(modes):
    assert 'class="chip' not in render_palette(SWATCHES, title="Plain", modes=modes)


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
