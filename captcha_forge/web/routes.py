"""
Flask route blueprints for CaptchaForge.

``ui_bp``  — serves the single-page GUI (``index.html``).
``api_bp`` — REST API endpoints for captcha generation, verification, and stats.
"""

from __future__ import annotations

import os
import time
from typing import Any

from flask import Blueprint, current_app, jsonify, request, send_from_directory

from captcha_forge.core.base import Difficulty
from captcha_forge.core.config import CaptchaConfig
from captcha_forge.core.math_captcha import MathCaptcha
from captcha_forge.core.pattern_captcha import PatternCaptcha
from captcha_forge.core.text_captcha import TextCaptcha
from captcha_forge.effects.colors import ALL_PALETTE_NAMES

# ---------------------------------------------------------------------------
# Blueprints
# ---------------------------------------------------------------------------

ui_bp = Blueprint("ui", __name__)
api_bp = Blueprint("api", __name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_GENERATORS = {
    "text": TextCaptcha,
    "math": MathCaptcha,
    "pattern": PatternCaptcha,
}


def _config() -> CaptchaConfig:
    return current_app.captcha_config  # type: ignore[attr-defined]


def _sessions():
    return current_app.session_manager  # type: ignore[attr-defined]


def _ok(data: Any, status: int = 200):
    resp = (
        {"ok": True, **data} if isinstance(data, dict) else {"ok": True, "data": data}
    )
    return jsonify(resp), status


def _err(message: str, status: int = 400, code: str = "ERROR"):
    return jsonify({"ok": False, "error": message, "code": code}), status


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------


@ui_bp.route("/")
def index():
    """Serve the single-page GUI."""
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    return send_from_directory(static_dir, "index.html")


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


@api_bp.route("/health")
def health():
    """Simple health-check endpoint."""
    return _ok({"status": "healthy", "timestamp": time.time()})


# ---------------------------------------------------------------------------
# Generate
# ---------------------------------------------------------------------------


@api_bp.route("/generate", methods=["POST"])
def generate():
    """Generate a single captcha.

    Request body (JSON, all optional):

    .. code-block:: json

        {
            "type":        "text",
            "difficulty":  "medium",
            "palette":     "random",
            "length":      6,
            "width":       300,
            "height":      110,
            "create_session": true
        }

    Response:

    .. code-block:: json

        {
            "ok": true,
            "captcha_id": "...",
            "captcha_type": "text",
            "difficulty": "medium",
            "data_uri": "data:image/png;base64,...",
            "session_id": "...",
            "metadata": {}
        }
    """
    body = request.get_json(silent=True) or {}

    captcha_type = body.get("type", "text").lower()
    if captcha_type not in _GENERATORS:
        return _err(
            f"Unknown captcha type '{captcha_type}'. "
            f"Valid: {list(_GENERATORS.keys())}",
            code="INVALID_TYPE",
        )

    difficulty_str = body.get("difficulty", "medium").lower()
    try:
        difficulty = Difficulty.from_str(difficulty_str)
    except ValueError as exc:
        return _err(str(exc), code="INVALID_DIFFICULTY")

    palette = body.get("palette", "random")
    length = body.get("length")
    width = body.get("width", _config().width)
    height = body.get("height", _config().height)
    create_session = body.get("create_session", True)

    try:
        gen_cls = _GENERATORS[captcha_type]
        gen = gen_cls(config=_config(), palette_name=palette)

        kwargs: dict = {"width": width, "height": height}
        if captcha_type == "text" and length:
            kwargs["length"] = int(length)

        result = gen.generate(difficulty=difficulty, **kwargs)
    except Exception as exc:
        return _err(f"Generation failed: {exc}", status=500, code="GENERATION_ERROR")

    payload = result.to_dict(include_image=True)

    if create_session:
        session_id = _sessions().create(result)
        payload["session_id"] = session_id

    return _ok(payload)


# ---------------------------------------------------------------------------
# Verify
# ---------------------------------------------------------------------------


@api_bp.route("/verify", methods=["POST"])
def verify():
    """Verify a user answer against an active session.

    Request body (JSON):

    .. code-block:: json

        { "session_id": "...", "answer": "XYZ4" }
    """
    body = request.get_json(silent=True) or {}
    session_id = body.get("session_id", "").strip()
    answer = body.get("answer", "").strip()

    if not session_id:
        return _err("Missing 'session_id'.", code="MISSING_FIELD")
    if not answer:
        return _err("Missing 'answer'.", code="MISSING_FIELD")

    verify_result = _sessions().verify(session_id, answer)
    status_code = 200 if verify_result.success else 422
    return (
        jsonify({"ok": verify_result.success, **verify_result.to_dict()}),
        status_code,
    )


# ---------------------------------------------------------------------------
# Batch generate
# ---------------------------------------------------------------------------


@api_bp.route("/batch", methods=["POST"])
def batch():
    """Generate multiple captchas in one call.

    Request body (JSON):

    .. code-block:: json

        {
            "count":      5,
            "type":       "text",
            "difficulty": "medium",
            "palette":    "random",
            "create_sessions": true
        }
    """
    body = request.get_json(silent=True) or {}
    count = max(1, min(int(body.get("count", 4)), 20))
    captcha_type = body.get("type", "text").lower()
    difficulty_str = body.get("difficulty", "medium").lower()
    palette = body.get("palette", "random")
    create_sessions = body.get("create_sessions", True)

    if captcha_type not in _GENERATORS:
        return _err(f"Unknown captcha type '{captcha_type}'.", code="INVALID_TYPE")

    try:
        difficulty = Difficulty.from_str(difficulty_str)
    except ValueError as exc:
        return _err(str(exc), code="INVALID_DIFFICULTY")

    results = []
    gen_cls = _GENERATORS[captcha_type]
    gen = gen_cls(config=_config(), palette_name=palette)

    for _ in range(count):
        try:
            result = gen.generate(difficulty=difficulty)
            item = result.to_dict(include_image=True)
            if create_sessions:
                item["session_id"] = _sessions().create(result)
            results.append(item)
        except Exception as exc:
            results.append({"error": str(exc)})

    return _ok({"count": len(results), "items": results})


# ---------------------------------------------------------------------------
# Session info
# ---------------------------------------------------------------------------


@api_bp.route("/session/<session_id>", methods=["GET"])
def session_info(session_id: str):
    """Return metadata for a session (answer is never exposed)."""
    session = _sessions().get(session_id)
    if session is None:
        return _err("Session not found.", status=404, code="NOT_FOUND")
    return _ok(session.to_dict())


@api_bp.route("/sessions", methods=["GET"])
def list_sessions():
    """List active sessions (paginated, answers redacted)."""
    include_used = request.args.get("include_used", "false").lower() == "true"
    sessions = _sessions().list_sessions(include_used=include_used)
    return _ok({"count": len(sessions), "sessions": sessions})


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------


@api_bp.route("/stats", methods=["GET"])
def stats():
    """Return aggregated generation and verification statistics."""
    return _ok(_sessions().stats())


# ---------------------------------------------------------------------------
# Config / meta
# ---------------------------------------------------------------------------


@api_bp.route("/palettes", methods=["GET"])
def palettes():
    """Return available colour palette names."""
    return _ok({"palettes": ALL_PALETTE_NAMES})


@api_bp.route("/types", methods=["GET"])
def captcha_types():
    """Return supported captcha types."""
    return _ok(
        {
            "types": [
                {
                    "id": "text",
                    "label": "Text",
                    "description": "Distorted alphanumeric characters with noise and interference.",
                },
                {
                    "id": "math",
                    "label": "Math",
                    "description": "Arithmetic expression rendered as a distorted image.",
                },
                {
                    "id": "pattern",
                    "label": "Pattern",
                    "description": "Grid of shapes — find the odd one out.",
                },
            ]
        }
    )


@api_bp.route("/config", methods=["GET"])
def get_config():
    """Return the current server configuration (sanitised)."""
    return _ok(_config().to_dict())


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------


@api_bp.errorhandler(404)
def not_found(e):
    return _err("Endpoint not found.", status=404, code="NOT_FOUND")


@api_bp.errorhandler(405)
def method_not_allowed(e):
    return _err("Method not allowed.", status=405, code="METHOD_NOT_ALLOWED")


@api_bp.errorhandler(500)
def internal_error(e):
    return _err("Internal server error.", status=500, code="INTERNAL_ERROR")
