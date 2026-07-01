"""
CaptchaConfig — Central configuration container for CaptchaForge.

All generator modules read their defaults from a ``CaptchaConfig`` instance.
Values can be overridden per-generation via keyword arguments on
``BaseCaptcha.generate()``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# ---------------------------------------------------------------------------
# Default font search paths (system + bundled)
# ---------------------------------------------------------------------------

_SYSTEM_FONT_DIRS: List[str] = [
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    os.path.expanduser("~/.fonts"),
    "/Library/Fonts",
    "C:/Windows/Fonts",
]

# Monospace / decorative fonts that render well distorted
_PREFERRED_FONT_NAMES = [
    "DejaVuSans-Bold.ttf",
    "DejaVuSansMono-Bold.ttf",
    "FreeMono.ttf",
    "FreeMonoBold.ttf",
    "LiberationMono-Bold.ttf",
    "UbuntuMono-B.ttf",
    "Courier_New_Bold.ttf",
    "Arial_Bold.ttf",
]


def _find_font(font_dir: Optional[str] = None) -> Optional[str]:
    """Locate a usable TTF font file on the host system.

    Searches *font_dir* first (if provided), then system directories.

    Returns:
        An absolute path to a ``.ttf`` file, or ``None`` if nothing is found.
    """
    search_dirs: List[str] = []
    if font_dir:
        search_dirs.append(font_dir)
    search_dirs.extend(_SYSTEM_FONT_DIRS)

    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for name in files:
                if name.lower().endswith(".ttf"):
                    if name in _PREFERRED_FONT_NAMES:
                        return os.path.join(root, name)

    # Fallback: return any TTF we can find
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for name in files:
                if name.lower().endswith(".ttf"):
                    return os.path.join(root, name)

    return None


@dataclass
class CaptchaConfig:
    """All tuneable parameters for captcha generation.

    Attributes:
        width:              Image width in pixels.
        height:             Image height in pixels.
        charset:            Pool of characters drawn for text captchas.
        min_length:         Minimum text length.
        max_length:         Maximum text length.
        font_path:          Explicit path to a TTF font; auto-detected when
                            ``None``.
        font_dir:           Directory searched for fonts during auto-detection.
        font_size_range:    (min, max) font size range in points.
        bg_color_mode:      One of ``"gradient"``, ``"solid"``, ``"noise"``,
                            ``"pattern"``.
        text_color_mode:    One of ``"solid"``, ``"gradient"``, ``"random"``.
        noise_density:      Fraction [0, 1] of pixels turned into noise.
        line_count_range:   (min, max) number of interference lines drawn.
        dot_count_range:    (min, max) number of interference dots drawn.
        wave_amplitude:     Amplitude of the sine-wave distortion in pixels.
        wave_frequency:     Frequency multiplier of the sine-wave distortion.
        char_rotation_range:(min, max) degrees each character can be rotated.
        char_spacing_jitter:Pixel jitter added to horizontal character spacing.
        shadow_enabled:     Draw a drop-shadow behind each character.
        border_enabled:     Draw a subtle border around the image.
        output_format:      PIL format string used when saving (``"PNG"``).
        session_ttl:        Default session time-to-live in seconds (300 = 5 min).
        max_attempts:       Maximum verification attempts per session.
    """

    # ---- Dimensions -------------------------------------------------------
    width: int = 300
    height: int = 110

    # ---- Text / charset ---------------------------------------------------
    charset: str = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    min_length: int = 5
    max_length: int = 7

    # ---- Fonts ------------------------------------------------------------
    font_path: Optional[str] = None
    font_dir: Optional[str] = None
    font_size_range: Tuple[int, int] = (36, 52)

    # ---- Colors -----------------------------------------------------------
    bg_color_mode: str = "gradient"
    text_color_mode: str = "solid"

    # ---- Effects ----------------------------------------------------------
    noise_density: float = 0.04
    line_count_range: Tuple[int, int] = (3, 7)
    dot_count_range: Tuple[int, int] = (20, 60)
    wave_amplitude: float = 5.0
    wave_frequency: float = 0.07
    char_rotation_range: Tuple[int, int] = (-20, 20)
    char_spacing_jitter: int = 4
    shadow_enabled: bool = True
    border_enabled: bool = True

    # ---- Output -----------------------------------------------------------
    output_format: str = "PNG"

    # ---- Session ----------------------------------------------------------
    session_ttl: int = 300
    max_attempts: int = 3

    # ---- Pattern captcha --------------------------------------------------
    grid_cols: int = 4
    grid_rows: int = 3
    cell_size: int = 64

    # ---- Math captcha -----------------------------------------------------
    math_ops: List[str] = field(default_factory=lambda: ["+", "-", "*"])
    math_max_operand: int = 20

    def resolve_font(self) -> Optional[str]:
        """Return a resolved font path, falling back to auto-detection."""
        if self.font_path and os.path.isfile(self.font_path):
            return self.font_path
        return _find_font(self.font_dir)

    @classmethod
    def from_dict(cls, data: dict) -> "CaptchaConfig":
        """Build a ``CaptchaConfig`` from a plain dictionary (e.g. JSON/YAML)."""
        valid_keys = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in valid_keys})

    def to_dict(self) -> dict:
        """Serialise to a plain dictionary."""
        import dataclasses
        return dataclasses.asdict(self)
