"""Parity tests: the Python port must match the original Go implementation.

`data/go_golden.json` was produced by running the Go `internal/utils/color.go`
(go-colorful v1.4.0) on the inputs listed in it, before the Go code was removed.
"""

import json
from pathlib import Path

import pytest

from froopyland.colors import (
    ColorMode,
    ContrastGrade,
    contrast_ratio,
    get_chroma_range,
    get_hue_range,
    get_lightness_range,
    get_range,
    grade_contrast,
    is_dark_color,
    normalize_hex,
    to_rgb255,
)

GOLDEN = json.loads((Path(__file__).parent / "data" / "go_golden.json").read_text())

RANGE_FUNCTIONS = {
    "hue": get_hue_range,
    "chroma": get_chroma_range,
    "lightness": get_lightness_range,
}


@pytest.mark.parametrize(
    "case",
    [case for case in GOLDEN if case["fn"] in RANGE_FUNCTIONS],
    ids=lambda case: f"{case['fn']}-{case['hex']}-{case['degrees']}",
)
def test_ranges_match_go(case):
    assert RANGE_FUNCTIONS[case["fn"]](case["hex"], case["degrees"]) == case["out"]


@pytest.mark.parametrize(
    "case",
    [case for case in GOLDEN if case["fn"] == "dark"],
    ids=lambda case: case["hex"],
)
def test_is_dark_matches_go(case):
    assert is_dark_color(case["hex"]) is case["dark"]


@pytest.mark.parametrize("function", RANGE_FUNCTIONS.values())
def test_invalid_hex_raises(function):
    with pytest.raises(ValueError, match="invalid hex color"):
        function("#GGGGGG", 20)


@pytest.mark.parametrize(
    ("function", "degrees"),
    [
        (get_hue_range, 0),
        (get_hue_range, 361),
        (get_chroma_range, 0),
        (get_chroma_range, 101),
        (get_lightness_range, -5),
        (get_lightness_range, 101),
    ],
)
def test_degrees_out_of_bounds_raises(function, degrees):
    with pytest.raises(ValueError, match="degrees must be"):
        function("#ff0000", degrees)


def test_get_range_dispatches_by_mode():
    assert get_range("#ff0000", ColorMode.HUE, 60) == get_hue_range("#ff0000", 60)
    assert get_range("#ff0000", ColorMode.LIGHTNESS, 20) == [
        "#ffffff",
        "#ff9999",
        "#ff3333",
        "#cc0000",
        "#660000",
        "#000000",
    ]


def test_hex_helpers_accept_short_and_hashless_forms():
    assert normalize_hex("F0C") == "#ff00cc"
    assert normalize_hex("#C0FFEE") == "#c0ffee"
    assert to_rgb255("#3a86ff") == (58, 134, 255)


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("#000000", "#ffffff", 21.0),
        ("#ffffff", "#000000", 21.0),
        ("#777777", "#777777", 1.0),
        ("#d6b442", "#111314", 9.29),
        ("#d6b442", "#ffffff", 2.01),
    ],
)
def test_contrast_ratio_follows_wcag(first, second, expected):
    assert contrast_ratio(first, second) == pytest.approx(expected, abs=0.005)


@pytest.mark.parametrize(
    ("ratio", "grade"),
    [
        (21.0, ContrastGrade.AAA),
        (7.0, ContrastGrade.AAA),
        (6.99, ContrastGrade.AA),
        (4.5, ContrastGrade.AA),
        (4.499, ContrastGrade.AA_LARGE),
        (3.0, ContrastGrade.AA_LARGE),
        (2.99, ContrastGrade.FAIL),
        (1.0, ContrastGrade.FAIL),
    ],
)
def test_contrast_grade_never_rounds_up(ratio, grade):
    assert grade_contrast(ratio) is grade
