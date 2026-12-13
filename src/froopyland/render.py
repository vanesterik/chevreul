"""Render a palette as one self-contained HTML page, ready to publish as an artifact.

The page behaves like a plate from Wada's dictionary: the colors stand side by
side as tall blocks, each labelled in ink that reads on it. For every mode asked
for, each color also gets that range as a strip of chips, one section per mode,
always lightness, then chroma, then hue; clicking a chip copies its hex. No
external assets except a Google Fonts stylesheet, and every value from data is
escaped.
"""

from dataclasses import dataclass
from functools import cache
from html import escape
from importlib.resources import files
from string import Template

from froopyland.colors import (
    ColorMode,
    get_range,
    is_dark_color,
    normalize_hex,
    parse_hex,
    to_rgb255,
)

_INK_ON_DARK = "#ffffff"
_INK_ON_LIGHT = "#111111"
# Ranges always appear in this order, whatever order they were asked for in.
_RANGE_ORDER = (ColorMode.LIGHTNESS, ColorMode.CHROMA, ColorMode.HUE)


@dataclass(frozen=True)
class Swatch:
    """A color to show: its hex, and its Wada name and CMYK when it has them."""

    hex: str
    name: str | None = None
    cmyk: tuple[int, int, int, int] | None = None


def _ink(hex_value: str) -> str:
    return _INK_ON_DARK if is_dark_color(hex_value) else _INK_ON_LIGHT


def _closest_index(base: str, steps: list[str]) -> int:
    """Index of the step nearest the base color, in plain RGB distance."""
    target = parse_hex(base)

    def distance(step: str) -> float:
        return sum((a - b) ** 2 for a, b in zip(parse_hex(step), target, strict=True))

    return min(range(len(steps)), key=lambda index: distance(steps[index]))


def _plate_block(swatch: Swatch) -> str:
    hex_value = normalize_hex(swatch.hex)
    red, green, blue = to_rgb255(hex_value)
    name = escape(swatch.name) if swatch.name else escape(hex_value)
    details = [f"<span>{hex_value}</span>", f"<span>rgb {red} {green} {blue}</span>"]
    if swatch.cmyk:
        details.append("<span>cmyk " + " ".join(map(str, swatch.cmyk)) + "</span>")
    return (
        f'<button class="block" type="button" data-hex="{hex_value}" '
        f'style="background:{hex_value};color:{_ink(hex_value)}" '
        f'aria-label="Copy {name}, {hex_value}">'
        f"<strong>{name}</strong><small>{''.join(details)}</small></button>"
    )


def _range_strip(swatch: Swatch, mode: ColorMode, degrees: float) -> str:
    hex_value = normalize_hex(swatch.hex)
    steps = get_range(hex_value, mode, degrees)
    closest = _closest_index(hex_value, steps)
    chips = "".join(
        f'<button class="chip{" here" if index == closest else ""}" type="button" '
        f'data-hex="{step}" style="background:{step};color:{_ink(step)}" '
        f'aria-label="Copy {step}">{step}</button>'
        for index, step in enumerate(steps)
    )
    label = escape(swatch.name) if swatch.name else hex_value
    return (
        f'<section class="range"><h3><i style="background:{hex_value}"></i>'
        f"{label} <span>{mode.value}, {degrees:g}° steps · {len(steps)} colors"
        f'</span></h3><div class="chips">{chips}</div></section>'
    )


def _default_degrees(mode: ColorMode) -> float:
    return 30.0 if mode is ColorMode.HUE else 10.0


def _range_section(swatches: list[Swatch], mode: ColorMode, degrees: float) -> str:
    strips = "".join(_range_strip(swatch, mode, degrees) for swatch in swatches)
    return (
        '<section class="band ranges"><h2>'
        f"{mode.value.capitalize()} range per color</h2>"
        "<p>The outlined chip is the step closest to the original color.</p>"
        f"{strips}</section>"
    )


def render_palette(
    swatches: list[Swatch],
    title: str,
    note: str | None = None,
    modes: list[ColorMode] | None = None,
    degrees: float | None = None,
) -> str:
    """Return the complete HTML page for `swatches`.

    Each of `modes` adds a range section under the plate, always in the order
    lightness, chroma, hue; a repeated mode is shown once. `degrees` sets the
    step for every mode; without it hue steps by 30 and chroma and lightness
    by 10.
    """
    if not swatches:
        raise ValueError("at least one color is needed")

    blocks = "".join(_plate_block(swatch) for swatch in swatches)
    ranges = "".join(
        _range_section(swatches, mode, degrees or _default_degrees(mode))
        for mode in _RANGE_ORDER
        if mode in (modes or [])
    )
    safe_title = escape(title)
    note_html = f'<p class="note">{escape(note)}</p>' if note else ""
    names = ", ".join(
        escape(swatch.name or normalize_hex(swatch.hex)) for swatch in swatches
    )
    return _page().substitute(
        title=safe_title,
        search=(
            f"A color palette plate showing {len(swatches)} colors side by side: "
            f"{names}. Each block shows the color name, hex and RGB values, and "
            "clicking a block or chip copies its hex code. Similar to a swatch "
            "card or a page from a color dictionary."
        ),
        note=note_html,
        count=len(swatches),
        blocks=blocks,
        ranges=ranges,
        credit=(
            " Named colors are from Sanzo Wada's"
            " <i>A Dictionary of Color Combinations</i>."
            if any(swatch.name for swatch in swatches)
            else ""
        ),
    )


@cache
def _page() -> Template:
    template = files("froopyland").joinpath("templates/palette.html")
    return Template(template.read_text(encoding="utf-8"))
