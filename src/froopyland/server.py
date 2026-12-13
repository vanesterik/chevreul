"""Froopyland as an MCP server.

Tools to pick colors from Sanzo Wada's 348 color combinations, derive hue,
chroma and lightness ranges from any color, and render a palette page that a
Claude session publishes as an artifact (a chat can't show color itself).
"""

from collections.abc import Callable
from pathlib import Path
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
render_palette and publish the HTML it returns as an artifact, then give the
user the link. Pass output_path to have the page written to a file instead,
then publish that file."""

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


@mcp.tool(
    annotations=ToolAnnotations(read_only_hint=False, open_world_hint=False),
    structured_output=False,
)
def render_palette(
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
    output_path: Annotated[
        str | None,
        Field(
            description="Write the page to this .html file instead of returning "
            "it; parent folders are created."
        ),
    ] = None,
) -> str:
    """Render a palette as a complete HTML page to publish as an artifact, so the
    user can see the colors. Give either a combination number or a list of colors.
    Returns the HTML, or with output_path, a line saying where it was written."""
    if (combination is None) == (colors is None):
        raise ToolError("give either combination or colors, not both or neither")

    dictionary = wada.load()
    if combination is not None:
        source = _checked(lambda: dictionary.combination(combination)).colors
        default_title = f"Wada combination {combination}"
    else:
        by_hex = {color.hex: color for color in dictionary.colors}
        hexes = _checked(lambda: [normalize_hex(value) for value in colors or []])
        source = [by_hex.get(value) or value for value in hexes]
        default_title = "Color palette"

    swatches = [
        render.Swatch(hex=item.hex, name=item.name, cmyk=item.cmyk)
        if isinstance(item, wada.WadaColor)
        else render.Swatch(hex=item)
        for item in source
    ]
    page = _checked(
        lambda: render.render_palette(
            swatches,
            title=title or default_title,
            note=note,
            modes=modes,
            degrees=degrees,
        )
    )
    if output_path is None:
        return page

    path = Path(output_path).expanduser().resolve()
    if path.suffix.lower() != ".html":
        raise ToolError("output_path must end in .html")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    shown = ", ".join(swatch.hex for swatch in swatches)
    return f"Wrote {title or default_title} ({shown}) to {path}"


def main() -> None:
    """Run the server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
