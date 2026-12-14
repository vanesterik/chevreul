"""Froopyland as an MCP server.

Tools to pick colors from Sanzo Wada's 348 color combinations, derive hue,
chroma and lightness ranges from any color, and render a palette page that a
Claude session publishes as an artifact (a chat can't show color itself).
"""

import os
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from froopyland import render, wada
from froopyland.colors import ColorMode, get_range, is_dark_color, normalize_hex

INSTRUCTIONS = """\
Froopyland picks colors from Sanzo Wada's "A Dictionary of Color Combinations"
(159 named colors, 348 combinations of two to four colors) and derives shades and
alternatives from any color.

Find a combination with get_combination, find_combinations_by_color,
search_colors, random_combination or list_combinations. Derive variations with
color_range: hue rotates for alternatives, chroma changes saturation, lightness
gives shades and highlights.

The user cannot see colors in the chat. Whenever you show colors, call
render_palette with an absolute output_dir: inside the user's project when the
palette belongs to it (say <project>/docs/palettes/<name>), otherwise a scratch
folder. It writes index.html there. Then publish that index.html as an artifact
when your client can, and give the user the link and the file's path."""

mcp = MCPServer("froopyland", instructions=INSTRUCTIONS)

_READ_ONLY = ToolAnnotations(
    read_only_hint=True, idempotent_hint=True, open_world_hint=False
)

HexColor = Annotated[
    str, Field(description="A color as #rrggbb or #rgb; the # is optional.")
]
CombinationNumber = Annotated[
    int, Field(ge=1, le=wada.COMBINATION_COUNT, description="Combination 1-348.")
]
Size = Annotated[
    int | None,
    Field(ge=2, le=4, description="Only combinations of this many colors (2-4)."),
]


class RangeStep(BaseModel):
    hex: str
    is_dark: bool = Field(description="True when white text reads best on it.")


class ColorRange(BaseModel):
    base: str = Field(description="The color the range was derived from.")
    mode: ColorMode
    degrees: float
    steps: list[RangeStep]


class WrittenPalette(BaseModel):
    output_dir: str = Field(description="The folder the page was written to.")
    index_html: str = Field(
        description="The page's path; empty when there were errors."
    )
    errors: list[str] = Field(
        description="What went wrong; nothing is written when there are any."
    )


class NearestColors(BaseModel):
    query: str
    matches: list[wada.ColorMatch] = Field(
        description="Closest Wada colors first, each listing its combinations."
    )


class ColorSearch(BaseModel):
    query: str
    colors: list[wada.WadaColor]


class CombinationPage(BaseModel):
    total: int = Field(description="Combinations matching the size filter.")
    offset: int
    combinations: list[wada.Combination]


def _checked[T](action: Callable[[], T]) -> T:
    """Run `action`, turning a ValueError into an error the caller can read."""
    try:
        return action()
    except ValueError as error:
        raise ToolError(str(error)) from error


@mcp.tool(annotations=_READ_ONLY)
def get_combination(number: CombinationNumber) -> wada.Combination:
    """Get one of Wada's 348 combinations by its number, with all its colors."""
    return _checked(lambda: wada.load().combination(number))


@mcp.tool(annotations=_READ_ONLY)
def find_combinations_by_color(
    hex: HexColor,
    limit: Annotated[int, Field(ge=1, le=20, description="Colors to return.")] = 5,
) -> NearestColors:
    """Find the Wada colors closest to a color (CIEDE2000), each with the
    combinations it appears in. Use it to build a palette around a given color."""
    matches = _checked(lambda: wada.load().nearest(hex, limit))
    return NearestColors(query=normalize_hex(hex), matches=matches)


@mcp.tool(annotations=_READ_ONLY)
def search_colors(
    query: Annotated[str, Field(description="Part of a color name, e.g. 'pink'.")],
) -> ColorSearch:
    """Search Wada's 159 colors by name, ignoring case, spaces and dashes."""
    return ColorSearch(query=query, colors=_checked(lambda: wada.load().search(query)))


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
def random_combination(size: Size = None) -> wada.Combination:
    """Pick a random Wada combination, optionally with a given number of colors."""
    return _checked(lambda: wada.load().random(size))


@mcp.tool(annotations=_READ_ONLY)
def list_combinations(
    offset: Annotated[int, Field(ge=0, description="Combinations to skip.")] = 0,
    limit: Annotated[int, Field(ge=1, le=50, description="Page size.")] = 20,
    size: Size = None,
) -> CombinationPage:
    """Browse Wada's combinations in order, a page at a time."""
    selected = _checked(lambda: wada.load().select(size))
    return CombinationPage(
        total=len(selected),
        offset=offset,
        combinations=selected[offset : offset + limit],
    )


@mcp.tool(annotations=_READ_ONLY)
def color_range(
    hex: HexColor,
    mode: ColorMode,
    degrees: Annotated[
        float,
        Field(
            gt=0,
            le=360,
            description="Step size: hue in degrees (up to 360); chroma and "
            "lightness in percent (up to 100).",
        ),
    ],
) -> ColorRange:
    """Derive a range from a color. hue: alternatives around the color wheel,
    same saturation and lightness. chroma: from grey to full saturation, same hue
    and lightness. lightness: from white to black, same hue and saturation."""
    steps = _checked(lambda: get_range(hex, mode, degrees))
    return ColorRange(
        base=normalize_hex(hex),
        mode=mode,
        degrees=degrees,
        steps=[RangeStep(hex=step, is_dark=is_dark_color(step)) for step in steps],
    )


def _resolve_dir(output_dir: str) -> Path:
    """`output_dir` as an absolute path. The server runs in its own clone, not
    in the caller's project, so a relative path would land in the wrong place."""
    path = Path(output_dir).expanduser()
    if not path.is_absolute():
        raise ValueError(
            f"output_dir must be an absolute path (or start with ~), got {output_dir!r}"
        )
    return path


def _write_page(out_dir: Path, page: str) -> Path:
    """Write `page` as out_dir/index.html through a temporary file, so a failure
    leaves no partial page and an earlier page stays until the new one is whole."""
    target = out_dir / "index.html"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=out_dir, prefix=".froopyland-") as tmp:
            staged = Path(tmp) / "index.html"
            staged.write_text(page, encoding="utf-8")
            os.replace(staged, target)
    except OSError as error:
        raise ValueError(f"could not write to {out_dir}: {error}") from error
    return target


def _swatches(
    combination: int | None, colors: list[str] | None
) -> tuple[list[render.Swatch], str]:
    """The colors to show and the page's default title."""
    if (combination is None) == (colors is None):
        raise ValueError("give either combination or colors, not both or neither")

    dictionary = wada.load()
    if combination is not None:
        source = dictionary.combination(combination).colors
        default_title = f"Wada combination {combination}"
    else:
        by_hex = {color.hex: color for color in dictionary.colors}
        hexes = [normalize_hex(value) for value in colors or []]
        source = [by_hex.get(value) or value for value in hexes]
        default_title = "Color palette"

    swatches = [
        render.Swatch(hex=item.hex, name=item.name, cmyk=item.cmyk)
        if isinstance(item, wada.WadaColor)
        else render.Swatch(hex=item)
        for item in source
    ]
    return swatches, default_title


@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False,
        destructive_hint=True,
        idempotent_hint=True,
        open_world_hint=False,
    )
)
def render_palette(
    output_dir: Annotated[
        str,
        Field(
            description="Absolute folder (or starting with ~) to write index.html "
            "into; created if missing. An index.html already there is replaced."
        ),
    ],
    combination: Annotated[
        int | None,
        Field(ge=1, le=wada.COMBINATION_COUNT, description="A Wada combination."),
    ] = None,
    colors: Annotated[
        list[str] | None,
        Field(
            min_length=1,
            max_length=12,
            description="Hex colors to show instead of a combination. Colors "
            "that are in Wada's dictionary get their name.",
        ),
    ] = None,
    modes: Annotated[
        list[ColorMode] | None,
        Field(
            max_length=3,
            description="Also show these ranges under every color, one section "
            "per mode, always in the order lightness, chroma, hue.",
        ),
    ] = None,
    degrees: Annotated[
        float | None,
        Field(
            gt=0,
            le=360,
            description="Range step for every mode; defaults to 30 for hue, "
            "10 otherwise.",
        ),
    ] = None,
    title: Annotated[str | None, Field(max_length=80)] = None,
    note: Annotated[
        str | None, Field(max_length=300, description="One line under the title.")
    ] = None,
) -> WrittenPalette:
    """Render a palette as a self-contained HTML page and write it to
    output_dir/index.html, ready to publish as an artifact so the user can see
    the colors. Give either a combination number or a list of colors. Returns
    the page's path, or errors and writes nothing."""
    try:
        out_dir = _resolve_dir(output_dir)
        swatches, default_title = _swatches(combination, colors)
        page = render.render_palette(
            swatches,
            title=title or default_title,
            note=note,
            modes=modes,
            degrees=degrees,
        )
        target = _write_page(out_dir, page)
    except ValueError as error:
        return WrittenPalette(output_dir=output_dir, index_html="", errors=[str(error)])
    return WrittenPalette(output_dir=str(out_dir), index_html=str(target), errors=[])


def main() -> None:
    """Run the server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
