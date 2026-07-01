"""
Noise generation module for CaptchaForge.

Adds pixel noise, interference lines, dot clusters, curve noise, and
Gaussian blur softening to make captcha images harder to OCR.
"""

from __future__ import annotations

import math
import random
from typing import Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RGB = Tuple[int, int, int]


class NoiseGenerator:
    """Collection of static noise-application methods.

    All methods accept a PIL ``Image`` and mutate it in place (or return a
    new image where an in-place edit is not possible).

    Args:
        seed: Optional random seed for reproducible noise.
    """

    def __init__(self, seed: Optional[int] = None) -> None:
        self._rng = random.Random(seed)
        self._np_rng = np.random.default_rng(seed)

    # ------------------------------------------------------------------ #
    # Pixel-level noise
    # ------------------------------------------------------------------ #

    def add_pixel_noise(
        self,
        image: Image.Image,
        density: float = 0.04,
        colour_variance: int = 60,
    ) -> Image.Image:
        """Scatter random coloured pixels across the image.

        Args:
            image:            Target RGB image (modified in place).
            density:          Fraction [0, 1] of pixels to affect.
            colour_variance:  ±variance applied to each channel independently.

        Returns:
            The modified image (same object).
        """
        arr = np.array(image, dtype=np.int32)
        h, w = arr.shape[:2]
        n_pixels = int(h * w * density)
        xs = self._np_rng.integers(0, w, n_pixels)
        ys = self._np_rng.integers(0, h, n_pixels)
        noise = self._np_rng.integers(
            -colour_variance, colour_variance + 1, (n_pixels, 3)
        )
        arr[ys, xs] = np.clip(arr[ys, xs] + noise, 0, 255)
        return Image.fromarray(arr.astype(np.uint8))

    def add_gaussian_noise(
        self,
        image: Image.Image,
        sigma: float = 8.0,
    ) -> Image.Image:
        """Add Gaussian noise to every pixel.

        Args:
            image: Target RGB image.
            sigma: Standard deviation of the Gaussian distribution.

        Returns:
            A new image with noise applied.
        """
        arr = np.array(image, dtype=np.int32)
        noise = self._np_rng.normal(0, sigma, arr.shape).astype(np.int32)
        arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
        return Image.fromarray(arr)

    def add_salt_pepper(
        self,
        image: Image.Image,
        density: float = 0.02,
    ) -> Image.Image:
        """Classic salt-and-pepper noise.

        Args:
            image:   Target RGB image.
            density: Fraction of pixels set to pure white or black.

        Returns:
            The modified image.
        """
        arr = np.array(image, dtype=np.uint8)
        h, w = arr.shape[:2]
        n = int(h * w * density)

        salt_y = self._np_rng.integers(0, h, n)
        salt_x = self._np_rng.integers(0, w, n)
        arr[salt_y, salt_x] = 255

        pepper_y = self._np_rng.integers(0, h, n)
        pepper_x = self._np_rng.integers(0, w, n)
        arr[pepper_y, pepper_x] = 0

        return Image.fromarray(arr)

    # ------------------------------------------------------------------ #
    # Geometric interference
    # ------------------------------------------------------------------ #

    def add_interference_lines(
        self,
        image: Image.Image,
        count: int = 5,
        colour: Optional[RGB] = None,
        width_range: Tuple[int, int] = (1, 3),
        curved: bool = True,
    ) -> None:
        """Draw random straight or curved lines across the image.

        Args:
            image:       Target RGB image (modified in place).
            count:       Number of lines to draw.
            colour:      Line RGB colour; random if ``None``.
            width_range: Min/max line width in pixels.
            curved:      When ``True`` draw Bézier-approximated curves.
        """
        draw = ImageDraw.Draw(image)
        w, h = image.size

        for _ in range(count):
            c = colour or (
                self._rng.randint(80, 220),
                self._rng.randint(80, 220),
                self._rng.randint(80, 220),
            )
            lw = self._rng.randint(*width_range)

            if curved:
                self._draw_bezier_line(draw, w, h, c, lw)
            else:
                x0, y0 = self._rng.randint(0, w), self._rng.randint(0, h)
                x1, y1 = self._rng.randint(0, w), self._rng.randint(0, h)
                draw.line([(x0, y0), (x1, y1)], fill=c, width=lw)

    def add_dot_clusters(
        self,
        image: Image.Image,
        count: int = 40,
        colour: Optional[RGB] = None,
        radius_range: Tuple[int, int] = (1, 3),
    ) -> None:
        """Scatter small filled circles across the image.

        Args:
            image:        Target RGB image (modified in place).
            count:        Total number of dots.
            colour:       Dot colour; random per dot if ``None``.
            radius_range: Min/max dot radius in pixels.
        """
        draw = ImageDraw.Draw(image)
        w, h = image.size

        for _ in range(count):
            c = colour or (
                self._rng.randint(60, 200),
                self._rng.randint(60, 200),
                self._rng.randint(60, 200),
            )
            r = self._rng.randint(*radius_range)
            cx = self._rng.randint(r, w - r)
            cy = self._rng.randint(r, h - r)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c)

    def add_arc_noise(
        self,
        image: Image.Image,
        count: int = 3,
        colour: Optional[RGB] = None,
    ) -> None:
        """Draw random arcs that intersect the text region.

        Args:
            image:  Target RGB image (modified in place).
            count:  Number of arcs to draw.
            colour: Arc colour; random if ``None``.
        """
        draw = ImageDraw.Draw(image)
        w, h = image.size

        for _ in range(count):
            c = colour or (
                self._rng.randint(100, 200),
                self._rng.randint(100, 200),
                self._rng.randint(100, 200),
            )
            x0 = self._rng.randint(-w // 4, w // 2)
            y0 = self._rng.randint(-h // 4, h // 2)
            x1 = self._rng.randint(w // 2, w + w // 4)
            y1 = self._rng.randint(h // 2, h + h // 4)
            start = self._rng.randint(0, 360)
            end = start + self._rng.randint(45, 270)
            draw.arc(
                [x0, y0, x1, y1],
                start=start,
                end=end,
                fill=c,
                width=self._rng.randint(1, 2),
            )

    # ------------------------------------------------------------------ #
    # Softening
    # ------------------------------------------------------------------ #

    @staticmethod
    def apply_blur(image: Image.Image, radius: float = 0.6) -> Image.Image:
        """Apply a mild Gaussian blur to soften sharp edges.

        Args:
            image:  Source image.
            radius: Blur radius (0 = no blur).

        Returns:
            A new blurred image.
        """
        return image.filter(ImageFilter.GaussianBlur(radius=radius))

    @staticmethod
    def apply_sharpen(image: Image.Image) -> Image.Image:
        """Apply an unsharp-mask sharpening pass."""
        return image.filter(ImageFilter.UnsharpMask(radius=1, percent=120, threshold=2))

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    def _draw_bezier_line(
        self,
        draw: ImageDraw.ImageDraw,
        w: int,
        h: int,
        colour: RGB,
        width: int,
    ) -> None:
        """Approximate a cubic Bézier curve with 40 line segments."""
        p0 = (self._rng.randint(0, w // 4), self._rng.randint(0, h))
        p1 = (self._rng.randint(w // 4, w // 2), self._rng.randint(0, h))
        p2 = (self._rng.randint(w // 2, 3 * w // 4), self._rng.randint(0, h))
        p3 = (self._rng.randint(3 * w // 4, w), self._rng.randint(0, h))

        points = []
        steps = 40
        for i in range(steps + 1):
            t = i / steps
            x = (
                (1 - t) ** 3 * p0[0]
                + 3 * (1 - t) ** 2 * t * p1[0]
                + 3 * (1 - t) * t**2 * p2[0]
                + t**3 * p3[0]
            )
            y = (
                (1 - t) ** 3 * p0[1]
                + 3 * (1 - t) ** 2 * t * p1[1]
                + 3 * (1 - t) * t**2 * p2[1]
                + t**3 * p3[1]
            )
            points.append((int(x), int(y)))

        draw.line(points, fill=colour, width=width)
