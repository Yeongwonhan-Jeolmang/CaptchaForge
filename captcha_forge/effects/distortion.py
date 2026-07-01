"""
Distortion effects for CaptchaForge.

Implements wave (sine), ripple, perspective, and barrel distortions that
make captcha text much harder to parse with OCR tools.
"""

from __future__ import annotations

import math
import random
from typing import Tuple

import numpy as np
from PIL import Image


class DistortionEngine:
    """Collection of image-level distortion methods.

    Each method accepts and returns a PIL ``Image``.  The input image is
    *not* modified in place — a new image is always returned so callers can
    chain effects freely.
    """

    # ------------------------------------------------------------------ #
    # Wave / sinusoidal
    # ------------------------------------------------------------------ #

    @staticmethod
    def wave(
        image: Image.Image,
        amplitude: float = 5.0,
        frequency: float = 0.07,
        direction: str = "both",
        phase_x: float = 0.0,
        phase_y: float = 0.0,
    ) -> Image.Image:
        """Apply a sine-wave warp to the image.

        Args:
            image:     Source RGB image.
            amplitude: Displacement amplitude in pixels.
            frequency: Angular frequency (radians per pixel).
            direction: ``"x"`` warps horizontally, ``"y"`` warps vertically,
                       ``"both"`` applies both simultaneously.
            phase_x:   Phase offset for the horizontal wave.
            phase_y:   Phase offset for the vertical wave.

        Returns:
            A new warped image (same size).
        """
        w, h = image.size
        src = np.array(image)
        dst = np.zeros_like(src)

        for y in range(h):
            for x in range(w):
                if direction in ("x", "both"):
                    nx = x + int(amplitude * math.sin(frequency * y + phase_y))
                else:
                    nx = x
                if direction in ("y", "both"):
                    ny = y + int(amplitude * math.sin(frequency * x + phase_x))
                else:
                    ny = y
                nx = max(0, min(w - 1, nx))
                ny = max(0, min(h - 1, ny))
                dst[y, x] = src[ny, nx]

        return Image.fromarray(dst)

    @staticmethod
    def wave_fast(
        image: Image.Image,
        amplitude: float = 5.0,
        frequency: float = 0.07,
    ) -> Image.Image:
        """Vectorised wave distortion (much faster than the pure-Python version).

        Args:
            image:     Source image.
            amplitude: Displacement amplitude.
            frequency: Angular frequency.

        Returns:
            A new warped image.
        """
        w, h = image.size
        src = np.array(image)

        ys = np.arange(h)
        xs = np.arange(w)

        # Horizontal warp: offset x by sin(y)
        x_offset = (amplitude * np.sin(frequency * ys)).astype(np.int32)
        # Vertical warp: offset y by sin(x)
        y_offset = (amplitude * np.sin(frequency * xs)).astype(np.int32)

        dst = np.zeros_like(src)

        for y in range(h):
            src_x = np.clip(xs + x_offset[y], 0, w - 1)
            src_y = np.clip(np.full(w, y) + y_offset, 0, h - 1)
            dst[y, :] = src[src_y, src_x]

        return Image.fromarray(dst)

    # ------------------------------------------------------------------ #
    # Ripple
    # ------------------------------------------------------------------ #

    @staticmethod
    def ripple(
        image: Image.Image,
        amplitude_x: float = 3.0,
        amplitude_y: float = 3.0,
        frequency_x: float = 0.10,
        frequency_y: float = 0.10,
    ) -> Image.Image:
        """Bi-directional ripple distortion.

        Applies independent sine offsets along both axes to create a
        ripple-on-water effect.

        Args:
            image:       Source image.
            amplitude_x: Horizontal ripple amplitude.
            amplitude_y: Vertical ripple amplitude.
            frequency_x: Horizontal ripple frequency.
            frequency_y: Vertical ripple frequency.

        Returns:
            A new distorted image.
        """
        w, h = image.size
        src = np.array(image)
        dst = np.zeros_like(src)

        xs = np.arange(w)
        ys = np.arange(h)

        x_shift = (amplitude_x * np.sin(frequency_x * ys)).astype(np.int32)
        y_shift = (amplitude_y * np.sin(frequency_y * xs)).astype(np.int32)

        for y in range(h):
            for x in range(w):
                nx = np.clip(x + x_shift[y], 0, w - 1)
                ny = np.clip(y + y_shift[x], 0, h - 1)
                dst[y, x] = src[ny, nx]

        return Image.fromarray(dst)

    # ------------------------------------------------------------------ #
    # Barrel / pin-cushion
    # ------------------------------------------------------------------ #

    @staticmethod
    def barrel(
        image: Image.Image,
        strength: float = 0.12,
    ) -> Image.Image:
        """Apply radial barrel (or pin-cushion) distortion.

        Args:
            image:    Source image.
            strength: Positive = barrel distortion; negative = pin-cushion.
                      Typical range: [–0.3, 0.3].

        Returns:
            A new radially distorted image.
        """
        w, h = image.size
        src = np.array(image)
        dst = np.zeros_like(src)

        cx, cy = w / 2.0, h / 2.0
        max_r = math.sqrt(cx ** 2 + cy ** 2)

        for y in range(h):
            for x in range(w):
                dx = (x - cx) / cx
                dy = (y - cy) / cy
                r = math.sqrt(dx ** 2 + dy ** 2)
                factor = 1 + strength * r ** 2
                sx = int(cx + cx * dx * factor)
                sy = int(cy + cy * dy * factor)
                if 0 <= sx < w and 0 <= sy < h:
                    dst[y, x] = src[sy, sx]

        return Image.fromarray(dst)

    # ------------------------------------------------------------------ #
    # Shear
    # ------------------------------------------------------------------ #

    @staticmethod
    def shear(
        image: Image.Image,
        shear_x: float = 0.0,
        shear_y: float = 0.0,
    ) -> Image.Image:
        """Apply an affine shear transformation.

        Args:
            image:   Source image.
            shear_x: Horizontal shear coefficient [-0.4, 0.4].
            shear_y: Vertical shear coefficient [-0.4, 0.4].

        Returns:
            A new sheared image (same size, edges clipped).
        """
        w, h = image.size
        # PIL affine transform: (a, b, c, d, e, f) where
        # x_src = a*x + b*y + c,  y_src = d*x + e*y + f
        data = (1, shear_x, -shear_x * h / 2,
                shear_y, 1, -shear_y * w / 2)
        return image.transform(
            (w, h),
            Image.Transform.AFFINE,
            data,
            resample=Image.Resampling.BILINEAR,
        )

    # ------------------------------------------------------------------ #
    # Perspective
    # ------------------------------------------------------------------ #

    @staticmethod
    def perspective(
        image: Image.Image,
        strength: float = 0.05,
    ) -> Image.Image:
        """Apply a mild random perspective warp.

        Args:
            image:    Source image.
            strength: Maximum corner displacement as a fraction of image size.

        Returns:
            A new perspective-warped image.
        """
        w, h = image.size
        dx = int(w * strength)
        dy = int(h * strength)

        src_pts = [0, 0, w, 0, w, h, 0, h]
        dst_pts = [
            random.randint(0, dx),       random.randint(0, dy),
            w - random.randint(0, dx),   random.randint(0, dy),
            w - random.randint(0, dx),   h - random.randint(0, dy),
            random.randint(0, dx),       h - random.randint(0, dy),
        ]

        coeffs = DistortionEngine._find_perspective_coeffs(src_pts, dst_pts)
        return image.transform(
            (w, h),
            Image.Transform.PERSPECTIVE,
            coeffs,
            resample=Image.Resampling.BILINEAR,
        )

    # ------------------------------------------------------------------ #
    # Composite presets
    # ------------------------------------------------------------------ #

    @classmethod
    def apply_preset(
        cls,
        image: Image.Image,
        intensity: float = 1.0,
    ) -> Image.Image:
        """Apply a randomised combination of distortions.

        Args:
            image:     Source image.
            intensity: Multiplier applied to all effect strengths [0, 4].

        Returns:
            A new distorted image.
        """
        amp = 4.0 * intensity
        freq = 0.06 + random.uniform(0.0, 0.04) * intensity

        image = cls.wave_fast(image, amplitude=amp, frequency=freq)

        if intensity > 0.8 and random.random() > 0.5:
            image = cls.shear(
                image,
                shear_x=random.uniform(-0.08, 0.08) * intensity,
                shear_y=random.uniform(-0.04, 0.04) * intensity,
            )

        if intensity > 1.5 and random.random() > 0.6:
            image = cls.perspective(image, strength=0.04 * intensity)

        return image

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _find_perspective_coeffs(src: list, dst: list) -> list:
        """Solve for 8-parameter perspective transform coefficients."""
        matrix = []
        for (x, y), (X, Y) in zip(
            zip(src[::2], src[1::2]), zip(dst[::2], dst[1::2])
        ):
            matrix.append([x, y, 1, 0, 0, 0, -X * x, -X * y])
            matrix.append([0, 0, 0, x, y, 1, -Y * x, -Y * y])

        A = np.matrix(matrix, dtype=np.float64)
        B = np.array(dst, dtype=np.float64)
        res = np.linalg.lstsq(A, B, rcond=None)[0]
        return list(np.array(res).flatten())