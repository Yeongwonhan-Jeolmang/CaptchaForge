"""
Pattern captcha generator for CaptchaForge.

Renders a grid of coloured geometric shapes where one cell contains the
"odd one out" — a shape that differs in colour, form, or size from the rest.
The user must identify the row and column of the different cell.

The answer is encoded as ``"R{row}C{col}"`` (1-indexed) so the session
manager can compare it as a plain string.
"""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw, ImageFont

from captcha_forge.core.base import BaseCaptcha, CaptchaResult, Difficulty
from captcha_forge.core.config import CaptchaConfig
from captcha_forge.effects.colors import ColorPalette
from captcha_forge.effects.noise import NoiseGenerator

RGB = tuple[int, int, int]

# Shape renderers -----------------------------------------------------------


def _draw_circle(
    draw: ImageDraw.ImageDraw, bbox: list, colour: RGB, size_factor: float
) -> None:
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    r = (bbox[2] - bbox[0]) / 2 * 0.65 * size_factor
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=colour)


def _draw_square(
    draw: ImageDraw.ImageDraw, bbox: list, colour: RGB, size_factor: float
) -> None:
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    half = (bbox[2] - bbox[0]) / 2 * 0.55 * size_factor
    draw.rectangle([cx - half, cy - half, cx + half, cy + half], fill=colour)


def _draw_triangle(
    draw: ImageDraw.ImageDraw, bbox: list, colour: RGB, size_factor: float
) -> None:
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    r = (bbox[2] - bbox[0]) / 2 * 0.65 * size_factor
    pts = [
        (cx, cy - r),
        (cx + r * math.sin(2 * math.pi / 3), cy + r * math.cos(2 * math.pi / 3) * -1),
        (cx + r * math.sin(4 * math.pi / 3), cy + r * math.cos(4 * math.pi / 3) * -1),
    ]
    draw.polygon(pts, fill=colour)


def _draw_diamond(
    draw: ImageDraw.ImageDraw, bbox: list, colour: RGB, size_factor: float
) -> None:
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    half_w = (bbox[2] - bbox[0]) / 2 * 0.55 * size_factor
    half_h = (bbox[3] - bbox[1]) / 2 * 0.65 * size_factor
    pts = [(cx, cy - half_h), (cx + half_w, cy), (cx, cy + half_h), (cx - half_w, cy)]
    draw.polygon(pts, fill=colour)


def _draw_star(
    draw: ImageDraw.ImageDraw, bbox: list, colour: RGB, size_factor: float
) -> None:
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    outer = (bbox[2] - bbox[0]) / 2 * 0.62 * size_factor
    inner = outer * 0.45
    pts = []
    n = 5
    for i in range(n * 2):
        angle = math.pi / n * i - math.pi / 2
        r = outer if i % 2 == 0 else inner
        pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    draw.polygon(pts, fill=colour)


def _draw_hexagon(
    draw: ImageDraw.ImageDraw, bbox: list, colour: RGB, size_factor: float
) -> None:
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    r = (bbox[2] - bbox[0]) / 2 * 0.60 * size_factor
    pts = [
        (cx + r * math.cos(math.pi / 3 * i), cy + r * math.sin(math.pi / 3 * i))
        for i in range(6)
    ]
    draw.polygon(pts, fill=colour)


SHAPE_RENDERERS = {
    "circle": _draw_circle,
    "square": _draw_square,
    "triangle": _draw_triangle,
    "diamond": _draw_diamond,
    "star": _draw_star,
    "hexagon": _draw_hexagon,
}

SHAPE_NAMES = list(SHAPE_RENDERERS.keys())


class PatternCaptcha(BaseCaptcha):
    """Pattern / visual captcha — find the odd one out.

    Generates a grid of similar shapes where exactly one cell differs.
    Difference modes (chosen randomly):

    * **colour** — the odd cell uses a different hue.
    * **shape**  — the odd cell uses a different geometric shape.
    * **size**   — the odd cell is noticeably larger or smaller.

    The :attr:`~captcha_forge.core.base.CaptchaResult.answer` is
    ``"R{row}C{col}"`` (both 1-indexed).

    Example::

        from captcha_forge import PatternCaptcha
        gen = PatternCaptcha()
        result = gen.generate()
        # result.answer → "R2C3"
        # result.metadata["odd_row"] → 2  (1-indexed)
        # result.metadata["odd_col"] → 3
    """

    CAPTCHA_TYPE = "pattern"

    def __init__(
        self,
        config: CaptchaConfig | None = None,
        palette_name: str = "random",
        seed: int | None = None,
    ) -> None:
        super().__init__(config)
        self._palette = ColorPalette(palette_name)
        self._noise = NoiseGenerator(seed)
        self._rng = random.Random(seed)

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def generate(
        self,
        difficulty: Difficulty = Difficulty.MEDIUM,
        palette_name: str | None = None,
        **kwargs,
    ) -> CaptchaResult:
        """Generate a pattern captcha.

        Args:
            difficulty:   Scales grid size and similarity of the odd element.
            palette_name: Override instance palette for this call.
            **kwargs:     ``cols``, ``rows``, ``cell_size`` overrides.

        Returns:
            A populated :class:`~captcha_forge.core.base.CaptchaResult`.
        """
        mult = difficulty.multiplier
        palette = ColorPalette(palette_name) if palette_name else self._palette

        cols = kwargs.get("cols", self.config.grid_cols)
        rows = kwargs.get("rows", self.config.grid_rows)
        cell = kwargs.get("cell_size", self.config.cell_size)

        # Harder → bigger grids
        if mult >= 2.0:
            cols = min(cols + 1, 6)
            rows = min(rows + 1, 5)

        w = cols * cell
        h = rows * cell

        # --- Pick dominant shape and colour --------------------------------
        base_shape = self._rng.choice(SHAPE_NAMES)
        palette_data = palette._resolve(palette._name)
        base_colour: RGB = self._rng.choice(palette_data["texts"])

        # --- Choose odd cell position ---------------------------------------
        odd_row = self._rng.randint(0, rows - 1)
        odd_col = self._rng.randint(0, cols - 1)

        # --- Choose difference mode ----------------------------------------
        diff_modes = ["colour", "shape", "size"]
        if mult >= 3.0:
            diff_mode = "colour"  # Hardest: only colour differs
        else:
            diff_mode = self._rng.choice(diff_modes)

        # --- Build image ---------------------------------------------------
        image = Image.new("RGB", (w, h), (20, 20, 30))
        draw = ImageDraw.Draw(image)

        # Background
        for row in range(rows):
            for col in range(cols):
                shade = 22 if (row + col) % 2 == 0 else 30
                x0, y0 = col * cell, row * cell
                draw.rectangle(
                    [x0, y0, x0 + cell - 1, y0 + cell - 1],
                    fill=(shade, shade, shade + 8),
                )

        # Shapes
        for row in range(rows):
            for col in range(cols):
                is_odd = row == odd_row and col == odd_col
                x0, y0 = col * cell, row * cell
                padding = max(6, int(cell * 0.12))
                bbox = [
                    x0 + padding,
                    y0 + padding,
                    x0 + cell - padding,
                    y0 + cell - padding,
                ]

                if is_odd:
                    shape, colour, size_f = self._odd_cell_params(
                        base_shape, base_colour, diff_mode, palette_data, mult
                    )
                else:
                    shape = base_shape
                    colour = self._jitter_colour(
                        base_colour, int(12 * (1 / max(mult, 0.1)))
                    )
                    size_f = 1.0

                SHAPE_RENDERERS[shape](draw, bbox, colour, size_f)

        # Overlay grid lines
        for col in range(1, cols):
            draw.line([(col * cell, 0), (col * cell, h)], fill=(40, 40, 50), width=1)
        for row in range(1, rows):
            draw.line([(0, row * cell), (w, row * cell)], fill=(40, 40, 50), width=1)

        # Add row/column labels
        image = self._add_labels(image, rows, cols, cell)

        # Noise
        if mult >= 1.0:
            image = self._noise.add_pixel_noise(image, density=0.015 * mult)
        if mult >= 2.0:
            self._noise.add_dot_clusters(
                image, count=int(15 * mult), radius_range=(1, 2)
            )

        answer_str = f"R{odd_row + 1}C{odd_col + 1}"

        return self._new_result(
            image=image,
            answer=answer_str,
            captcha_type=self.CAPTCHA_TYPE,
            difficulty=difficulty,
            metadata={
                "rows": rows,
                "cols": cols,
                "odd_row": odd_row + 1,
                "odd_col": odd_col + 1,
                "diff_mode": diff_mode,
                "base_shape": base_shape,
                "answer_format": "R{row}C{col} (1-indexed)",
            },
        )

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    def _odd_cell_params(
        self,
        base_shape: str,
        base_colour: RGB,
        mode: str,
        palette_data: dict,
        mult: float,
    ) -> tuple[str, RGB, float]:
        """Return (shape, colour, size_factor) for the odd cell."""
        if mode == "shape":
            other_shapes = [s for s in SHAPE_NAMES if s != base_shape]
            odd_shape = self._rng.choice(other_shapes)
            return odd_shape, base_colour, 1.0

        if mode == "colour":
            other_colours = [
                c
                for c in palette_data["accents"] + palette_data["backgrounds"]
                if c != base_colour
            ]
            odd_colour = (
                self._rng.choice(other_colours)
                if other_colours
                else (255 - base_colour[0], 255 - base_colour[1], 255 - base_colour[2])
            )
            return base_shape, odd_colour, 1.0

        # size
        size_f = self._rng.choice([0.55, 1.55])
        return base_shape, base_colour, size_f

    def _jitter_colour(self, colour: RGB, variance: int) -> RGB:
        """Apply small per-channel jitter to a colour."""
        return tuple(  # type: ignore[return-value]
            max(0, min(255, c + self._rng.randint(-variance, variance))) for c in colour
        )

    def _add_labels(
        self,
        image: Image.Image,
        rows: int,
        cols: int,
        cell: int,
    ) -> Image.Image:
        """Add row (1…N) and column (A…Z) index labels around the grid."""
        label_size = max(18, cell // 3)
        new_w = image.width + label_size
        new_h = image.height + label_size
        labelled = Image.new("RGB", (new_w, new_h), (15, 15, 20))
        labelled.paste(image, (label_size, label_size))

        draw = ImageDraw.Draw(labelled)
        font_path = self.config.resolve_font()
        font_size = max(10, label_size - 4)
        try:
            fnt = ImageFont.truetype(font_path, font_size) if font_path else None
        except Exception:
            fnt = None

        label_colour = (160, 170, 190)

        for col in range(cols):
            col_label = chr(ord("A") + col)
            x = label_size + col * cell + cell // 2
            draw.text(
                (x, label_size // 2),
                col_label,
                font=fnt,
                fill=label_colour,
                anchor="mm",
            )

        for row in range(rows):
            y = label_size + row * cell + cell // 2
            draw.text(
                (label_size // 2, y),
                str(row + 1),
                font=fnt,
                fill=label_colour,
                anchor="mm",
            )

        return labelled
