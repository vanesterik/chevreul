"""Color ranges: a port of the original Go `internal/utils/color.go`.

The conversions follow go-colorful (github.com/lucasb-eyer/go-colorful v1.4.0)
step by step, so a given input produces the same hex values the Go TUI did.
Channels are floats in [0, 1]; Lab lightness and chroma are scaled to [0, 1]
the way go-colorful scales them (so chroma 1.0 is 100 in usual Lab units).
"""

import math
import re
from enum import StrEnum

type Rgb = tuple[float, float, float]

# D65 reference white, as used by go-colorful for Lab and HCL.
_D65 = (0.95047, 1.00000, 1.08883)

# WCAG crossover point where contrast against black and against white is equal.
_DARK_LUMINANCE_THRESHOLD = 0.179

_HEX_PATTERN = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


class ColorMode(StrEnum):
    """The three ways Froopyland varies a color."""

    HUE = "hue"
    CHROMA = "chroma"
    LIGHTNESS = "lightness"


class ContrastGrade(StrEnum):
    """The WCAG 2 level a contrast ratio reaches for text."""

    AAA = "AAA"
    AA = "AA"
    AA_LARGE = "AA Large"
    FAIL = "Fail"


# Lowest ratio for each grade, strongest first (WCAG 2, success criteria 1.4.3/6).
_CONTRAST_GRADES = (
    (7.0, ContrastGrade.AAA),
    (4.5, ContrastGrade.AA),
    (3.0, ContrastGrade.AA_LARGE),
)


def parse_hex(value: str) -> Rgb:
    """Parse `#rgb` or `#rrggbb` (the `#` is optional) into channels in [0, 1]."""
    match = _HEX_PATTERN.match(value.strip())
    if match is None:
        raise ValueError(f"invalid hex color: {value!r}")
    digits = match.group(1)
    if len(digits) == 3:
        return (
            int(digits[0], 16) / 15.0,
            int(digits[1], 16) / 15.0,
            int(digits[2], 16) / 15.0,
        )
    return (
        int(digits[0:2], 16) / 255.0,
        int(digits[2:4], 16) / 255.0,
        int(digits[4:6], 16) / 255.0,
    )


def normalize_hex(value: str) -> str:
    """Return a color as lowercase `#rrggbb`."""
    return to_hex(parse_hex(value))


def to_hex(rgb: Rgb) -> str:
    """Format channels as `#rrggbb`, rounding half up like go-colorful."""
    return "#" + "".join(f"{_to_byte(channel):02x}" for channel in rgb)


def to_rgb255(value: str) -> tuple[int, int, int]:
    """Return a hex color as 0-255 integer channels."""
    red, green, blue = parse_hex(value)
    return (_to_byte(red), _to_byte(green), _to_byte(blue))


def _to_byte(channel: float) -> int:
    return max(0, min(255, int(channel * 255.0 + 0.5)))


def _clamped(rgb: Rgb) -> Rgb:
    red, green, blue = rgb
    return (_clamp01(red), _clamp01(green), _clamp01(blue))


def _clamp01(value: float) -> float:
    return max(0.0, min(value, 1.0))


# --- HSL -------------------------------------------------------------------


def rgb_to_hsl(rgb: Rgb) -> tuple[float, float, float]:
    """Hue in [0, 360), saturation and lightness in [0, 1]."""
    red, green, blue = rgb
    low = min(red, green, blue)
    high = max(red, green, blue)
    lightness = (high + low) / 2

    if low == high:
        return (0.0, 0.0, lightness)

    if lightness < 0.5:
        saturation = (high - low) / (high + low)
    else:
        saturation = (high - low) / (2.0 - high - low)

    if high == red:
        hue = (green - blue) / (high - low)
    elif high == green:
        hue = 2.0 + (blue - red) / (high - low)
    else:
        hue = 4.0 + (red - green) / (high - low)

    hue *= 60
    if hue < 0:
        hue += 360
    return (hue, saturation, lightness)


def hsl_to_rgb(hue: float, saturation: float, lightness: float) -> Rgb:
    """Build a color from hue in degrees, saturation and lightness in [0, 1]."""
    if saturation == 0:
        return (lightness, lightness, lightness)

    if lightness < 0.5:
        t1 = lightness * (1.0 + saturation)
    else:
        t1 = lightness + saturation - lightness * saturation
    t2 = 2 * lightness - t1
    hue /= 360

    def channel(t: float) -> float:
        if t < 0:
            t += 1
        if t > 1:
            t -= 1
        if 6 * t < 1:
            return t2 + (t1 - t2) * 6 * t
        if 2 * t < 1:
            return t1
        if 3 * t < 2:
            return t2 + (t1 - t2) * (2.0 / 3.0 - t) * 6
        return t2

    return (channel(hue + 1.0 / 3.0), channel(hue), channel(hue - 1.0 / 3.0))


# --- Linear RGB, XYZ, Lab, HCL ---------------------------------------------


def _linearize(value: float) -> float:
    if value <= 0.04045:
        return value / 12.92
    return math.pow((value + 0.055) / 1.055, 2.4)


def _delinearize(value: float) -> float:
    if value <= 0.0031308:
        return 12.92 * value
    return 1.055 * math.pow(value, 1.0 / 2.4) - 0.055


def linear_rgb(rgb: Rgb) -> Rgb:
    """Convert sRGB channels to linear RGB."""
    red, green, blue = rgb
    return (_linearize(red), _linearize(green), _linearize(blue))


def _rgb_to_xyz(rgb: Rgb) -> tuple[float, float, float]:
    red, green, blue = linear_rgb(rgb)
    return (
        0.41239079926595948 * red
        + 0.35758433938387796 * green
        + 0.18048078840183429 * blue,
        0.21263900587151036 * red
        + 0.71516867876775593 * green
        + 0.072192315360733715 * blue,
        0.019330818715591851 * red
        + 0.11919477979462599 * green
        + 0.95053215224966058 * blue,
    )


def _xyz_to_rgb(x: float, y: float, z: float) -> Rgb:
    red = 3.2409699419045214 * x - 1.5373831775700935 * y - 0.49861076029300328 * z
    green = -0.96924363628087983 * x + 1.8759675015077207 * y + 0.041555057407175613 * z
    blue = 0.055630079696993609 * x - 0.20397695888897657 * y + 1.0569715142428786 * z
    return (_delinearize(red), _delinearize(green), _delinearize(blue))


def _lab_f(t: float) -> float:
    if t > 6.0 / 29.0 * 6.0 / 29.0 * 6.0 / 29.0:
        return math.cbrt(t)
    return t / 3.0 * 29.0 / 6.0 * 29.0 / 6.0 + 4.0 / 29.0


def _lab_finv(t: float) -> float:
    if t > 6.0 / 29.0:
        return t * t * t
    return 3.0 * 6.0 / 29.0 * 6.0 / 29.0 * (t - 4.0 / 29.0)


def _rgb_to_lab(rgb: Rgb) -> tuple[float, float, float]:
    x, y, z = _rgb_to_xyz(rgb)
    fy = _lab_f(y / _D65[1])
    return (
        1.16 * fy - 0.16,
        5.0 * (_lab_f(x / _D65[0]) - fy),
        2.0 * (fy - _lab_f(z / _D65[2])),
    )


def _lab_to_rgb(lightness: float, a: float, b: float) -> Rgb:
    l2 = (lightness + 0.16) / 1.16
    return _xyz_to_rgb(
        _D65[0] * _lab_finv(l2 + a / 5.0),
        _D65[1] * _lab_finv(l2),
        _D65[2] * _lab_finv(l2 - b / 2.0),
    )


def rgb_to_hcl(rgb: Rgb) -> tuple[float, float, float]:
    """Hue in [0, 360); chroma and lightness scaled to about [0, 1]."""
    lightness, a, b = _rgb_to_lab(rgb)
    # go-colorful's floating point workaround for a ~= b ~= 0.
    if abs(b - a) > 1e-4 and abs(a) > 1e-4:
        hue = math.fmod(math.degrees(math.atan2(b, a)) + 360.0, 360.0)
    else:
        hue = 0.0
    return (hue, math.sqrt(a * a + b * b), lightness)


def hcl_to_rgb(hue: float, chroma: float, lightness: float) -> Rgb:
    """Build a color from HCL; the result may fall outside the sRGB gamut."""
    radians = 0.01745329251994329576 * hue
    return _lab_to_rgb(
        lightness, chroma * math.cos(radians), chroma * math.sin(radians)
    )


# --- Public ranges ---------------------------------------------------------


def get_hue_range(value: str, degrees: float) -> list[str]:
    """Rotate the hue in HSL by `degrees` steps, keeping saturation and lightness."""
    if degrees <= 0 or degrees > 360:
        raise ValueError("degrees must be > 0 and <= 360")
    hue, saturation, lightness = rgb_to_hsl(parse_hex(value))
    steps = max(1, math.floor(360.0 / degrees))
    return [
        to_hex(
            hsl_to_rgb(math.fmod(hue + index * degrees, 360.0), saturation, lightness)
        )
        for index in range(steps)
    ]


def get_chroma_range(value: str, degrees: float) -> list[str]:
    """Step HCL chroma from 0 to 100, keeping hue and lightness."""
    if degrees <= 0 or degrees > 100:
        raise ValueError("degrees must be > 0 and <= 100")
    hue, _, lightness = rgb_to_hcl(parse_hex(value))
    steps = max(1, math.floor(100.0 / degrees))
    return [
        to_hex(
            _clamped(hcl_to_rgb(hue, min(100.0, index * degrees) / 100.0, lightness))
        )
        for index in range(steps + 1)
    ]


def get_lightness_range(value: str, degrees: float) -> list[str]:
    """Step HSL lightness from 100 down to 0, keeping hue and saturation."""
    if degrees <= 0 or degrees > 100:
        raise ValueError("degrees must be > 0 and <= 100")
    hue, saturation, _ = rgb_to_hsl(parse_hex(value))
    steps = max(1, math.floor(100.0 / degrees))
    return [
        to_hex(
            _clamped(
                hsl_to_rgb(hue, saturation, max(0.0, 100.0 - index * degrees) / 100.0)
            )
        )
        for index in range(steps + 1)
    ]


def get_range(value: str, mode: ColorMode, degrees: float) -> list[str]:
    """Dispatch to the range function for `mode`."""
    match mode:
        case ColorMode.HUE:
            return get_hue_range(value, degrees)
        case ColorMode.CHROMA:
            return get_chroma_range(value, degrees)
        case ColorMode.LIGHTNESS:
            return get_lightness_range(value, degrees)


def relative_luminance(value: str) -> float:
    """WCAG relative luminance: 0 for black, 1 for white."""
    red, green, blue = linear_rgb(parse_hex(value))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def is_dark_color(value: str) -> bool:
    """True when white text reads better than black on this color (WCAG)."""
    return relative_luminance(value) < _DARK_LUMINANCE_THRESHOLD


def contrast_ratio(first: str, second: str) -> float:
    """WCAG contrast ratio between two colors, from 1 (none) to 21; order-free."""
    lighter, darker = sorted(
        (relative_luminance(first), relative_luminance(second)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)


def grade_contrast(ratio: float) -> ContrastGrade:
    """The WCAG grade `ratio` reaches; a ratio just under a threshold misses it."""
    for minimum, grade in _CONTRAST_GRADES:
        if ratio >= minimum:
            return grade
    return ContrastGrade.FAIL
