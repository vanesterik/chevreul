"""Sanzo Wada's "A Dictionary of Color Combinations", as data.

The dataset (`data/colors.json`, see `data/LICENSE-colors.md`) lists 159 colors.
Each color names the combinations (numbered 1-348) it belongs to; this module
inverts that into the 348 combinations and offers lookups over both.
"""

import json
import random
import re
from functools import cache
from importlib.resources import files

from coloraide import Color
from pydantic import BaseModel, Field

from froopyland.colors import normalize_hex

COMBINATION_COUNT = 348


class WadaColor(BaseModel, frozen=True):
    """One of the 159 colors in Wada's dictionary."""

    name: str = Field(description="Wada's name for the color.")
    hex: str = Field(description="sRGB hex value, #rrggbb.")
    rgb: tuple[int, int, int] = Field(description="sRGB channels, 0-255.")
    cmyk: tuple[int, int, int, int] = Field(description="CMYK, 0-100 per channel.")
    lab: tuple[float, float, float] = Field(description="CIE L*a*b* (D50).")
    swatch: int = Field(description="Chapter of the dictionary the color is in.")
    combinations: tuple[int, ...] = Field(
        description="Numbers of the combinations that use this color."
    )


class Combination(BaseModel, frozen=True):
    """One of Wada's 348 combinations: two, three or four colors."""

    number: int = Field(description="Combination number, 1-348.")
    colors: tuple[WadaColor, ...]


class ColorMatch(BaseModel, frozen=True):
    """A Wada color and its perceptual distance to a requested color."""

    color: WadaColor
    delta_e: float = Field(
        description="CIEDE2000 distance; below ~2 is barely visible, above ~10 "
        "is clearly a different color."
    )


class Dictionary:
    """The loaded dictionary, with lookups by number, name and color."""

    def __init__(self, colors: list[WadaColor]) -> None:
        self.colors = tuple(colors)
        members: dict[int, list[WadaColor]] = {}
        for color in self.colors:
            for number in color.combinations:
                members.setdefault(number, []).append(color)
        self.combinations = tuple(
            Combination(number=number, colors=tuple(members[number]))
            for number in sorted(members)
        )
        self._by_number = {combo.number: combo for combo in self.combinations}
        self._lab = [Color(color.hex) for color in self.colors]

    def combination(self, number: int) -> Combination:
        """Return combination `number` (1-348)."""
        try:
            return self._by_number[number]
        except KeyError:
            raise ValueError(
                f"combination must be between 1 and {COMBINATION_COUNT}, got {number}"
            ) from None

    def search(self, query: str) -> list[WadaColor]:
        """Colors whose name contains `query`, ignoring case, spaces and dashes."""
        needle = _squash(query)
        if not needle:
            raise ValueError("query must not be empty")
        return [color for color in self.colors if needle in _squash(color.name)]

    def nearest(self, hex_value: str, limit: int = 5) -> list[ColorMatch]:
        """The `limit` Wada colors closest to `hex_value` by CIEDE2000."""
        if limit < 1:
            raise ValueError("limit must be at least 1")
        target = Color(normalize_hex(hex_value))
        matches = [
            ColorMatch(
                color=color, delta_e=round(target.delta_e(lab, method="2000"), 2)
            )
            for color, lab in zip(self.colors, self._lab, strict=True)
        ]
        matches.sort(key=lambda match: match.delta_e)
        return matches[:limit]

    def select(self, size: int | None = None) -> list[Combination]:
        """All combinations, or only those with `size` (2, 3 or 4) colors."""
        if size is None:
            return list(self.combinations)
        if size not in (2, 3, 4):
            raise ValueError("size must be 2, 3 or 4")
        return [combo for combo in self.combinations if len(combo.colors) == size]

    def random(
        self, size: int | None = None, rng: random.Random | None = None
    ) -> Combination:
        """A random combination, optionally with `size` colors."""
        return (rng or random.Random()).choice(self.select(size))


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


@cache
def load() -> Dictionary:
    """Load the bundled dataset once."""
    raw = json.loads(
        files("froopyland").joinpath("data/colors.json").read_text(encoding="utf-8")
    )
    return Dictionary([WadaColor.model_validate(entry) for entry in raw])
