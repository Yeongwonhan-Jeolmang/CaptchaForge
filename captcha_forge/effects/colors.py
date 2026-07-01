"""
Color palette utilities for CaptchaForge.

Provides themed palettes, gradient painters, and per-character colour pickers
used by all captcha generators.
"""

from __future__ import annotations

import random
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw

# RGB type alias
RGB = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]

# ---------------------------------------------------------------------------
# Named palettes  (background_colors, text_colors)
# ---------------------------------------------------------------------------

PALETTES: dict = {
    "blue_steel": {
        "backgrounds": [(15, 32, 65), (20, 50, 100), (10, 25, 55), (25, 60, 110)],
        "texts": [(200, 220, 255), (180, 210, 255), (220, 235, 255), (160, 200, 240)],
        "accents": [(80, 130, 200), (60, 110, 180), (100, 150, 220)],
    },
    "forest": {
        "backgrounds": [(18, 48, 22), (25, 60, 30), (12, 40, 18), (30, 70, 35)],
        "texts": [(180, 240, 185), (160, 230, 170), (200, 245, 200), (150, 220, 160)],
        "accents": [(60, 160, 70), (80, 180, 90), (50, 140, 60)],
    },
    "sunset": {
        "backgrounds": [(80, 20, 10), (100, 40, 20), (120, 60, 30), (60, 10, 5)],
        "texts": [(255, 220, 170), (255, 200, 150), (255, 240, 190), (250, 180, 130)],
        "accents": [(200, 100, 50), (220, 120, 60), (180, 80, 40)],
    },
    "midnight": {
        "backgrounds": [(8, 8, 24), (12, 12, 36), (5, 5, 20), (15, 15, 45)],
        "texts": [(180, 160, 255), (160, 140, 240), (200, 180, 255), (220, 200, 255)],
        "accents": [(100, 80, 200), (120, 100, 220), (80, 60, 180)],
    },
    "coral": {
        "backgrounds": [
            (240, 220, 210),
            (250, 230, 220),
            (235, 210, 200),
            (245, 225, 215),
        ],
        "texts": [(140, 40, 30), (160, 50, 40), (120, 30, 20), (180, 60, 50)],
        "accents": [(220, 100, 80), (200, 80, 60), (240, 120, 100)],
    },
    "slate": {
        "backgrounds": [(35, 40, 50), (45, 50, 65), (28, 32, 42), (55, 60, 75)],
        "texts": [(210, 220, 235), (195, 210, 225), (225, 235, 245), (180, 200, 220)],
        "accents": [(100, 130, 170), (120, 150, 190), (80, 110, 150)],
    },
    "neon": {
        "backgrounds": [(5, 5, 5), (10, 10, 10), (0, 0, 0), (15, 15, 15)],
        "texts": [(0, 255, 180), (0, 220, 160), (50, 255, 200), (0, 255, 100)],
        "accents": [(255, 0, 100), (200, 0, 80), (255, 50, 120)],
    },
    "parchment": {
        "backgrounds": [
            (235, 225, 195),
            (245, 235, 210),
            (225, 215, 185),
            (240, 230, 205),
        ],
        "texts": [(60, 40, 10), (80, 55, 20), (45, 30, 5), (100, 70, 30)],
        "accents": [(150, 100, 40), (130, 85, 30), (170, 115, 50)],
    },
}

ALL_PALETTE_NAMES = list(PALETTES.keys())


class ColorPalette:
    """Colour helper used by captcha generators.

    Args:
        palette_name: Key in :data:`PALETTES`.  ``"random"`` (default) picks
                      a different palette for each :meth:`pick_background` call.
    """

    def __init__(self, palette_name: str = "random") -> None:
        self._name = palette_name
        self._palette = self._resolve(palette_name)

    # ------------------------------------------------------------------ #
    # Background
    # ------------------------------------------------------------------ #

    def pick_background(self) -> RGB:
        """Return a random background colour from the active palette."""
        p = self._resolve(self._name)
        return random.choice(p["backgrounds"])

    def pick_text_color(self) -> RGB:
        """Return a random text colour from the active palette."""
        p = self._resolve(self._name)
        return random.choice(p["texts"])

    def pick_accent(self) -> RGB:
        """Return a random accent colour from the active palette."""
        p = self._resolve(self._name)
        return random.choice(p["accents"])

    # ------------------------------------------------------------------ #
    # Gradient helpers
    # ------------------------------------------------------------------ #

    def paint_gradient_background(
        self,
        image: Image.Image,
        c1: Optional[RGB] = None,
        c2: Optional[RGB] = None,
        direction: str = "diagonal",
    ) -> None:
        """Paint a linear gradient onto *image* in place.

        Args:
            image:     Target PIL Image (modified in place).
            c1:        Start colour; random if ``None``.
            c2:        End colour; random if ``None``.
            direction: ``"horizontal"``, ``"vertical"``, or ``"diagonal"``.
        """
        p = self._resolve(self._name)
        c1 = c1 or random.choice(p["backgrounds"])
        c2 = c2 or random.choice(p["backgrounds"])
        w, h = image.size
        draw = ImageDraw.Draw(image)

        for x in range(w):
            for y in range(h):
                t = self._lerp_t(x, y, w, h, direction)
                colour = self._lerp_colour(c1, c2, t)
                draw.point((x, y), fill=colour)

    def paint_noisy_background(
        self,
        image: Image.Image,
        base_colour: Optional[RGB] = None,
        variance: int = 18,
    ) -> None:
        """Paint a solid colour with per-pixel Gaussian jitter."""
        import numpy as np

        p = self._resolve(self._name)
        base = base_colour or random.choice(p["backgrounds"])
        w, h = image.size
        arr = np.full((h, w, 3), base, dtype=np.int32)
        noise = np.random.normal(0, variance, (h, w, 3)).astype(np.int32)
        arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
        image.paste(Image.fromarray(arr, mode="RGB"))

    def paint_pattern_background(
        self,
        image: Image.Image,
        base_colour: Optional[RGB] = None,
    ) -> None:
        """Paint a subtle dot/grid pattern background."""
        p = self._resolve(self._name)
        base = base_colour or random.choice(p["backgrounds"])
        w, h = image.size
        draw = ImageDraw.Draw(image)
        draw.rectangle([0, 0, w, h], fill=base)

        accent = random.choice(p["accents"])
        lighter = self._adjust_brightness(accent, 0.3)

        spacing = random.randint(12, 22)
        for x in range(0, w, spacing):
            for y in range(0, h, spacing):
                draw.ellipse([x - 1, y - 1, x + 1, y + 1], fill=lighter)

    # ------------------------------------------------------------------ #
    # Character colour helpers
    # ------------------------------------------------------------------ #

    def random_char_colour(self, mode: str = "solid") -> RGB:
        """Return a colour suitable for rendering a single character.

        Args:
            mode: ``"solid"`` picks one palette text colour; ``"random"``
                  generates a fully random colour; ``"gradient_step"`` returns
                  a colour from a pre-built per-character gradient.
        """
        p = self._resolve(self._name)
        if mode == "solid":
            return random.choice(p["texts"])
        if mode == "random":
            return (
                random.randint(80, 255),
                random.randint(80, 255),
                random.randint(80, 255),
            )
        return random.choice(p["texts"])

    def char_gradient_colours(self, n: int) -> List[RGB]:
        """Return a list of *n* colours forming a smooth gradient for text."""
        p = self._resolve(self._name)
        c1 = random.choice(p["texts"])
        c2 = random.choice(p["texts"])
        return [self._lerp_colour(c1, c2, i / max(n - 1, 1)) for i in range(n)]

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _resolve(name: str) -> dict:
        if name == "random":
            return random.choice(list(PALETTES.values()))
        return PALETTES.get(name, random.choice(list(PALETTES.values())))

    @staticmethod
    def _lerp_t(x: int, y: int, w: int, h: int, direction: str) -> float:
        if direction == "horizontal":
            return x / max(w - 1, 1)
        if direction == "vertical":
            return y / max(h - 1, 1)
        return (x / max(w - 1, 1) + y / max(h - 1, 1)) / 2

    @staticmethod
    def _lerp_colour(c1: RGB, c2: RGB, t: float) -> RGB:
        return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))  # type: ignore[return-value]

    @staticmethod
    def _adjust_brightness(colour: RGB, factor: float) -> RGB:
        return tuple(max(0, min(255, int(c * factor))) for c in colour)  # type: ignore[return-value]
