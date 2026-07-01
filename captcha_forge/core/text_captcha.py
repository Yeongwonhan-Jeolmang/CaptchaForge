"""
Text captcha generator for CaptchaForge.

Draws randomised alphanumeric characters onto a styled background, then
applies layered visual effects (noise, interference lines, wave distortion)
to produce images that are easy for humans but hard for OCR tools.
"""

from __future__ import annotations

import math
import random
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from captcha_forge.core.base import BaseCaptcha, CaptchaResult, Difficulty
from captcha_forge.core.config import CaptchaConfig
from captcha_forge.effects.colors import ColorPalette
from captcha_forge.effects.distortion import DistortionEngine
from captcha_forge.effects.noise import NoiseGenerator

RGB = Tuple[int, int, int]


class TextCaptcha(BaseCaptcha):
    """Text-based captcha generator.

    Generates randomised strings from a configurable character set and
    renders them with per-character rotation, colour variation, size jitter,
    drop shadows, wave distortion, noise, and interference lines.

    Args:
        config:       Optional :class:`~captcha_forge.core.config.CaptchaConfig`.
        palette_name: Colour palette name or ``"random"`` (default).
        seed:         Optional RNG seed for reproducible output.

    Example::

        from captcha_forge import TextCaptcha
        from captcha_forge.core.base import Difficulty

        gen = TextCaptcha(palette_name="midnight")
        result = gen.generate(difficulty=Difficulty.HARD, length=6)
        result.save("captcha.png")
        print(result.answer)
    """

    CAPTCHA_TYPE = "text"

    def __init__(
        self,
        config: Optional[CaptchaConfig] = None,
        palette_name: str = "random",
        seed: Optional[int] = None,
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
        length: Optional[int] = None,
        text: Optional[str] = None,
        palette_name: Optional[str] = None,
        **kwargs,
    ) -> CaptchaResult:
        """Generate a text captcha image.

        Args:
            difficulty:   Scaling factor for all effect intensities.
            length:       Character count; random within config range if omitted.
            text:         Explicit captcha string; overrides *length* and charset.
            palette_name: Override the instance palette for this generation.
            **kwargs:     Additional overrides (``width``, ``height``, etc.).

        Returns:
            A populated :class:`~captcha_forge.core.base.CaptchaResult`.
        """
        palette = ColorPalette(palette_name) if palette_name else self._palette
        mult = difficulty.multiplier

        # --- Resolve captcha text -----------------------------------------
        if text:
            captcha_text = text.upper()
        else:
            n = length or self._rng.randint(
                self.config.min_length, self.config.max_length
            )
            captcha_text = self._random_text(n)

        # --- Canvas setup -------------------------------------------------
        w = kwargs.get("width", self.config.width)
        h = kwargs.get("height", self.config.height)
        image = Image.new("RGB", (w, h), (0, 0, 0))

        # --- Background ---------------------------------------------------
        bg_mode = kwargs.get("bg_mode", self.config.bg_color_mode)
        self._paint_background(image, bg_mode, palette)

        # --- Font ---------------------------------------------------------
        font_path = self.config.resolve_font()
        font_size_min, font_size_max = self.config.font_size_range
        base_font_size = self._rng.randint(font_size_min, font_size_max)

        # --- Draw characters ---------------------------------------------
        text_colours = palette.char_gradient_colours(len(captcha_text))
        image = self._draw_characters(
            image, captcha_text, font_path, base_font_size, text_colours, mult
        )

        # --- Interference lines ------------------------------------------
        min_lines, max_lines = self.config.line_count_range
        n_lines = int(self._rng.randint(min_lines, max_lines) * mult)
        self._noise.add_interference_lines(image, count=max(1, n_lines), curved=True)

        # --- Arc noise ----------------------------------------------------
        if mult > 0.8:
            n_arcs = max(1, int(2 * mult))
            self._noise.add_arc_noise(image, count=n_arcs)

        # --- Dot clusters -------------------------------------------------
        min_dots, max_dots = self.config.dot_count_range
        n_dots = int(self._rng.randint(min_dots, max_dots) * mult)
        self._noise.add_dot_clusters(image, count=max(0, n_dots))

        # --- Pixel noise --------------------------------------------------
        image = self._noise.add_pixel_noise(
            image, density=self.config.noise_density * mult
        )

        # --- Wave distortion ----------------------------------------------
        amp = self.config.wave_amplitude * mult
        freq = self.config.wave_frequency
        image = DistortionEngine.wave_fast(image, amplitude=amp, frequency=freq)

        # --- Shear / perspective (hard+) ---------------------------------
        if mult >= 2.0:
            image = DistortionEngine.shear(
                image,
                shear_x=self._rng.uniform(-0.06, 0.06) * (mult / 2),
                shear_y=self._rng.uniform(-0.03, 0.03) * (mult / 2),
            )

        if mult >= 3.0:
            image = DistortionEngine.perspective(image, strength=0.04)

        # --- Final softening ---------------------------------------------
        image = self._noise.apply_blur(image, radius=0.5 * min(mult, 1.5))

        # --- Border -------------------------------------------------------
        if self.config.border_enabled:
            self._draw_border(image, palette)

        return self._new_result(
            image=image,
            answer=captcha_text,
            captcha_type=self.CAPTCHA_TYPE,
            difficulty=difficulty,
            metadata={
                "text": captcha_text,
                "length": len(captcha_text),
                "palette": palette._name,
                "effects": {
                    "wave_amplitude": amp,
                    "noise_density": self.config.noise_density * mult,
                    "line_count": n_lines,
                },
            },
        )

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    def _random_text(self, length: int) -> str:
        """Return a random uppercase alphanumeric string."""
        return "".join(self._rng.choices(self.config.charset, k=length))

    def _paint_background(
        self,
        image: Image.Image,
        mode: str,
        palette: ColorPalette,
    ) -> None:
        """Paint the image background according to *mode*."""
        if mode == "gradient":
            palette.paint_gradient_background(
                image,
                direction=self._rng.choice(["diagonal", "horizontal", "vertical"]),
            )
        elif mode == "noise":
            palette.paint_noisy_background(image)
        elif mode == "pattern":
            palette.paint_pattern_background(image)
        else:
            from PIL import ImageDraw as _ID

            _ID.Draw(image).rectangle(
                [0, 0, image.width, image.height],
                fill=palette.pick_background(),
            )

    def _draw_characters(
        self,
        image: Image.Image,
        text: str,
        font_path: Optional[str],
        base_size: int,
        colours: list,
        mult: float,
    ) -> Image.Image:
        """Draw each character of *text* individually with jitter and rotation."""
        w, h = image.size
        n = len(text)
        cell_w = w // (n + 1)

        for i, char in enumerate(text):
            # Per-character font size jitter
            size_jitter = int(self._rng.randint(-4, 6) * mult)
            font_size = max(20, base_size + size_jitter)

            try:
                font = ImageFont.truetype(font_path, font_size) if font_path else None
            except Exception:
                font = None

            # Render character on transparent scratch pad
            tmp = Image.new("RGBA", (font_size * 2, font_size * 2), (0, 0, 0, 0))
            tmp_draw = ImageDraw.Draw(tmp)

            colour = colours[i] if colours else (255, 255, 255)

            # Drop shadow
            if self.config.shadow_enabled:
                shadow_offset = max(1, int(2 * mult))
                shadow_colour = tuple(max(0, c - 60) for c in colour)
                tmp_draw.text(
                    (font_size // 2 + shadow_offset, font_size // 4 + shadow_offset),
                    char,
                    font=font,
                    fill=(*shadow_colour, 160),  # type: ignore[arg-type]
                )

            tmp_draw.text(
                (font_size // 2, font_size // 4),
                char,
                font=font,
                fill=(*colour, 255),  # type: ignore[arg-type]
            )

            # Rotation
            rot_min, rot_max = self.config.char_rotation_range
            angle = self._rng.uniform(rot_min * mult, rot_max * mult)
            tmp = tmp.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)

            # Paste onto main image
            jitter = self.config.char_spacing_jitter
            x = cell_w * i + cell_w // 2 + self._rng.randint(-jitter, jitter)
            y = (
                h // 2
                - tmp.height // 2
                + self._rng.randint(-int(6 * mult), int(6 * mult))
            )
            x = max(0, min(w - tmp.width, x))
            y = max(0, min(h - tmp.height, y))

            # Composite RGBA over RGB
            if image.mode != "RGBA":
                base = image.convert("RGBA")
            else:
                base = image
            base.paste(tmp, (x, y), mask=tmp)
            image = base.convert("RGB")

        return image

    def _draw_border(self, image: Image.Image, palette: ColorPalette) -> None:
        """Draw a subtle border around the image."""
        draw = ImageDraw.Draw(image)
        w, h = image.size
        accent = palette.pick_accent()
        draw.rectangle([0, 0, w - 1, h - 1], outline=accent, width=2)
