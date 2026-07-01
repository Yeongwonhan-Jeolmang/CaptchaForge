"""
Math captcha generator for CaptchaForge.

Generates arithmetic problems (+ − × ÷) rendered as styled images.  The
user must solve the equation; the answer is stored as a string in the
:class:`~captcha_forge.core.base.CaptchaResult`.

Difficulty scales the operand range and introduces optional chained
operations for harder levels.
"""

from __future__ import annotations

import math
import operator
import random
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

from captcha_forge.core.base import BaseCaptcha, CaptchaResult, Difficulty
from captcha_forge.core.config import CaptchaConfig
from captcha_forge.effects.colors import ColorPalette
from captcha_forge.effects.distortion import DistortionEngine
from captcha_forge.effects.noise import NoiseGenerator

RGB = Tuple[int, int, int]

# Map of symbol → (display_symbol, callable)
_OPS = {
    "+": ("+", operator.add),
    "-": ("−", operator.sub),
    "*": ("×", operator.mul),
    "/": ("÷", operator.floordiv),
}


class MathCaptcha(BaseCaptcha):
    """Math captcha generator.

    Generates arithmetic expressions rendered as distorted images.  The
    correct numeric answer is stored (as a string) in
    :attr:`~captcha_forge.core.base.CaptchaResult.answer`.

    Args:
        config:       Optional :class:`~captcha_forge.core.config.CaptchaConfig`.
        palette_name: Colour palette name or ``"random"`` (default).
        seed:         Optional RNG seed.

    Example::

        from captcha_forge import MathCaptcha
        from captcha_forge.core.base import Difficulty

        gen = MathCaptcha()
        result = gen.generate(difficulty=Difficulty.HARD)
        # result.metadata["expression"] → "14 × 3 + 7"
        # result.answer → "49"
    """

    CAPTCHA_TYPE = "math"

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
        palette_name: Optional[str] = None,
        **kwargs,
    ) -> CaptchaResult:
        """Generate a math captcha.

        Args:
            difficulty:   Scales operand range and operation count.
            palette_name: Override instance palette for this call.
            **kwargs:     ``width``, ``height`` canvas overrides.

        Returns:
            A populated :class:`~captcha_forge.core.base.CaptchaResult`.
        """
        palette = ColorPalette(palette_name) if palette_name else self._palette
        mult = difficulty.multiplier

        expression, answer = self._build_expression(mult)
        w = kwargs.get("width", self.config.width)
        h = kwargs.get("height", self.config.height)

        image = Image.new("RGB", (w, h), (0, 0, 0))
        palette.paint_gradient_background(
            image,
            direction=self._rng.choice(["horizontal", "diagonal"]),
        )

        self._render_expression(image, expression, palette, mult)

        # Noise and distortion layers
        n_lines = max(2, int(4 * mult))
        self._noise.add_interference_lines(image, count=n_lines, curved=True)
        self._noise.add_dot_clusters(image, count=int(25 * mult))
        image = self._noise.add_pixel_noise(image, density=0.03 * mult)
        image = DistortionEngine.wave_fast(
            image,
            amplitude=3.5 * mult,
            frequency=0.065,
        )

        if mult >= 2.0:
            image = DistortionEngine.shear(
                image,
                shear_x=self._rng.uniform(-0.05, 0.05),
            )

        image = self._noise.apply_blur(image, radius=0.4)

        if self.config.border_enabled:
            draw = ImageDraw.Draw(image)
            draw.rectangle([0, 0, w - 1, h - 1], outline=palette.pick_accent(), width=2)

        return self._new_result(
            image=image,
            answer=str(answer),
            captcha_type=self.CAPTCHA_TYPE,
            difficulty=difficulty,
            metadata={
                "expression": expression,
                "answer": answer,
                "palette": palette._name,
            },
        )

    # ------------------------------------------------------------------ #
    # Expression builders
    # ------------------------------------------------------------------ #

    def _build_expression(self, mult: float) -> Tuple[str, int]:
        """Build an arithmetic expression and compute its answer.

        Easy/medium → single binary operation.
        Hard/extreme → chained two-step expression.
        """
        max_op = int(self.config.math_max_operand * (1 + mult * 0.8))
        allowed_ops = [op for op in self.config.math_ops if op in _OPS]

        if mult >= 2.0:
            # Two-operation chained expression e.g. "12 + 5 × 3"
            op1_sym = self._rng.choice(allowed_ops)
            op2_sym = self._rng.choice(allowed_ops)
            a, b, c = (
                self._safe_operands(op1_sym, max_op)
                + (self._rng.randint(1, max(2, max_op // 3)),)
            )
            display1, fn1 = _OPS[op1_sym]
            display2, fn2 = _OPS[op2_sym]
            # Evaluate left-to-right (no BODMAS ambiguity)
            intermediate = fn1(a, b)
            answer = fn2(intermediate, c)
            expression = f"{a} {display1} {b} {display2} {c}"
        else:
            a, b = self._safe_operands(self._rng.choice(allowed_ops), max_op)
            op_sym = self._rng.choice(allowed_ops)
            a, b = self._safe_operands(op_sym, max_op)
            display, fn = _OPS[op_sym]
            answer = fn(a, b)
            expression = f"{a} {display} {b}"

        return expression, int(answer)

    def _safe_operands(self, op: str, max_op: int) -> Tuple[int, int]:
        """Generate operands that produce clean integer results."""
        if op == "/":
            b = self._rng.randint(1, max(2, max_op // 4))
            a = b * self._rng.randint(1, max(2, max_op // b))
            return a, b
        a = self._rng.randint(1, max(2, max_op))
        b = self._rng.randint(1, max(2, max_op))
        if op == "-" and b > a:
            a, b = b, a  # keep positive results
        return a, b

    # ------------------------------------------------------------------ #
    # Rendering
    # ------------------------------------------------------------------ #

    def _render_expression(
        self,
        image: Image.Image,
        expression: str,
        palette: ColorPalette,
        mult: float,
    ) -> None:
        """Render the expression string centred on the image."""
        w, h = image.size
        font_path = self.config.resolve_font()

        # Scale font to fit the expression
        target_w = int(w * 0.85)
        font_size = 42
        for fs in range(48, 22, -2):
            try:
                fnt = ImageFont.truetype(font_path, fs) if font_path else None
                if fnt is None:
                    font_size = fs
                    break
                # Estimate width
                bbox = fnt.getbbox(expression)
                if bbox[2] - bbox[0] <= target_w:
                    font_size = fs
                    break
            except Exception:
                font_size = fs
                break

        try:
            font = ImageFont.truetype(font_path, font_size) if font_path else None
        except Exception:
            font = None

        colour = palette.pick_text_color()
        draw = ImageDraw.Draw(image)

        # Shadow
        if self.config.shadow_enabled:
            shadow_c = tuple(max(0, c - 60) for c in colour)
            draw.text(
                (w // 2 + 2, h // 2 + 2),
                expression,
                font=font,
                fill=shadow_c,
                anchor="mm",
            )

        # Slight vertical jitter per character
        for i, char in enumerate(expression):
            x = w // 2 - (len(expression) // 2 - i) * (font_size // 2 + 2)
            y = h // 2 + self._rng.randint(-4, 4) * int(mult)
            jitter_colour = palette.random_char_colour("solid")
            draw.text((x, y), char, font=font, fill=jitter_colour, anchor="mm")
