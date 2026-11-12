"""
CaptchaForge — A professional, fully-featured captcha generation library.

Provides text, math, and pattern captcha types with extensive customization,
a modern Flask web GUI, a REST API, and a Click-based CLI.
"""

__version__ = "1.0.0"
__author__ = "CaptchaForge"
__license__ = "GPL-3.0"

from captcha_forge.core.config import CaptchaConfig
from captcha_forge.core.math_captcha import MathCaptcha
from captcha_forge.core.pattern_captcha import PatternCaptcha
from captcha_forge.core.session import SessionManager
from captcha_forge.core.text_captcha import TextCaptcha

__all__ = [
    "CaptchaConfig",
    "MathCaptcha",
    "PatternCaptcha",
    "SessionManager",
    "TextCaptcha",
]
