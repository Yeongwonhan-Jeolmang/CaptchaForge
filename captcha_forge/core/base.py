"""
Base classes and data types for CaptchaForge.

Defines the abstract ``BaseCaptcha`` class, the ``CaptchaResult`` value object,
and the ``Difficulty`` enumeration used across all captcha types.
"""

from __future__ import annotations

import base64
import io
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional

from PIL import Image


class Difficulty(Enum):
    """Captcha difficulty levels.

    Each level is mapped to a numeric multiplier that scales noise density,
    distortion strength, and interference line counts.
    """

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    EXTREME = "extreme"

    @property
    def multiplier(self) -> float:
        """Return the numeric scaling multiplier for this difficulty."""
        return {
            Difficulty.EASY: 0.3,
            Difficulty.MEDIUM: 1.0,
            Difficulty.HARD: 2.2,
            Difficulty.EXTREME: 3.8,
        }[self]

    @classmethod
    def from_str(cls, value: str) -> "Difficulty":
        """Parse a difficulty from a string (case-insensitive)."""
        try:
            return cls(value.lower())
        except ValueError:
            raise ValueError(
                f"Unknown difficulty '{value}'. "
                f"Valid options: {[d.value for d in cls]}"
            )


@dataclass
class CaptchaResult:
    """Immutable result object produced by every captcha generator.

    Attributes:
        image:        The generated PIL Image.
        answer:       The correct answer string (or serialised answer for
                      pattern captchas).
        captcha_id:   A unique UUID string for this result.
        captcha_type: Human-readable type tag, e.g. "text", "math".
        difficulty:   The difficulty level used during generation.
        metadata:     Arbitrary extra data attached by the generator
                      (e.g. the raw math expression, character positions).
    """

    image: Image.Image
    answer: str
    captcha_id: str
    captcha_type: str
    difficulty: Difficulty
    metadata: Dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------
    # Serialisation helpers
    # ------------------------------------------------------------------

    def to_base64(self, fmt: str = "PNG") -> str:
        """Encode the captcha image as a Base64 string.

        Args:
            fmt: PIL image format, e.g. "PNG", "JPEG", "GIF".

        Returns:
            A Base64-encoded UTF-8 string of the raw image bytes.
        """
        buf = io.BytesIO()
        self.image.save(buf, format=fmt)
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    def to_data_uri(self, fmt: str = "PNG") -> str:
        """Return an HTML-safe ``data:`` URI for inline ``<img>`` tags."""
        mime = "image/png" if fmt.upper() == "PNG" else f"image/{fmt.lower()}"
        return f"data:{mime};base64,{self.to_base64(fmt)}"

    def save(self, path: str, fmt: Optional[str] = None) -> None:
        """Save the captcha image to disk.

        Args:
            path: Destination file path.
            fmt:  PIL format string. Inferred from the file extension when
                  omitted.
        """
        if fmt is None:
            ext = path.rsplit(".", 1)[-1].upper()
            fmt = ext if ext in ("PNG", "JPEG", "GIF", "BMP", "WEBP") else "PNG"
        self.image.save(path, format=fmt)

    def to_dict(self, include_image: bool = True, img_fmt: str = "PNG") -> Dict[str, Any]:
        """Serialise the result to a plain dictionary (JSON-safe).

        Args:
            include_image: When True the Base64-encoded image is included
                           under the ``image_b64`` key.
            img_fmt:       Image format used for Base64 encoding.

        Returns:
            A dict suitable for ``json.dumps``.
        """
        payload: Dict[str, Any] = {
            "captcha_id": self.captcha_id,
            "captcha_type": self.captcha_type,
            "difficulty": self.difficulty.value,
            "metadata": self.metadata,
        }
        if include_image:
            payload["image_b64"] = self.to_base64(img_fmt)
            payload["data_uri"] = self.to_data_uri(img_fmt)
        return payload


class BaseCaptcha(ABC):
    """Abstract base class for all captcha generators.

    Subclasses must implement :meth:`generate`.  The constructor accepts an
    optional :class:`~captcha_forge.core.config.CaptchaConfig` so callers
    can share a single configuration across multiple generator instances.

    Example::

        from captcha_forge import TextCaptcha, CaptchaConfig, Difficulty

        cfg = CaptchaConfig(width=320, height=120)
        gen = TextCaptcha(config=cfg)
        result = gen.generate(difficulty=Difficulty.HARD)
        result.save("captcha.png")
    """

    def __init__(self, config=None) -> None:
        from captcha_forge.core.config import CaptchaConfig

        self.config: "CaptchaConfig" = config or CaptchaConfig()

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @abstractmethod
    def generate(self, difficulty: Difficulty = Difficulty.MEDIUM, **kwargs) -> CaptchaResult:
        """Generate a new captcha image.

        Args:
            difficulty: Desired difficulty level.
            **kwargs:   Generator-specific keyword arguments.

        Returns:
            A populated :class:`CaptchaResult` instance.
        """

    # ------------------------------------------------------------------
    # Shared utilities
    # ------------------------------------------------------------------

    @staticmethod
    def _new_id() -> str:
        """Return a fresh UUID string."""
        return str(uuid.uuid4())

    def _new_result(
        self,
        image: Image.Image,
        answer: str,
        captcha_type: str,
        difficulty: Difficulty,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> CaptchaResult:
        """Convenience factory for building a :class:`CaptchaResult`."""
        return CaptchaResult(
            image=image,
            answer=answer,
            captcha_id=self._new_id(),
            captcha_type=captcha_type,
            difficulty=difficulty,
            metadata=metadata or {},
        )
