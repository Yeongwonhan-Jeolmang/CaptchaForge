"""
Flask application factory for CaptchaForge's web GUI and REST API.

Call :func:`create_app` to get a configured Flask application instance.
The app exposes:

* ``GET  /``                — Single-page GUI
* ``POST /api/generate``    — Generate a captcha
* ``POST /api/verify``      — Verify a session answer
* ``POST /api/batch``       — Batch-generate multiple captchas
* ``GET  /api/session/<id>``— Inspect a session
* ``GET  /api/stats``       — Aggregated statistics
* ``GET  /api/palettes``    — List available colour palettes
* ``GET  /api/health``      — Health check
"""

from __future__ import annotations

import os

from flask import Flask
from flask_cors import CORS

from captcha_forge.core.config import CaptchaConfig
from captcha_forge.core.session import SessionManager


def create_app(
    config: CaptchaConfig | None = None,
    session_manager: SessionManager | None = None,
    debug: bool = False,
) -> Flask:
    """Application factory.

    Args:
        config:          Optional shared :class:`~captcha_forge.core.config.CaptchaConfig`.
        session_manager: Optional shared :class:`~captcha_forge.core.session.SessionManager`.
        debug:           Enable Flask debug mode.

    Returns:
        A fully configured :class:`flask.Flask` instance.
    """
    static_folder = os.path.join(os.path.dirname(__file__), "static")
    app = Flask(__name__, static_folder=static_folder, static_url_path="/static")
    app.config["DEBUG"] = debug
    app.config["JSON_SORT_KEYS"] = False

    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # ---- Shared state (attached to app context) --------------------------
    app.captcha_config = config or CaptchaConfig()  # type: ignore[attr-defined]
    app.session_manager = session_manager or SessionManager(  # type: ignore[attr-defined]
        default_ttl=app.captcha_config.session_ttl,
        max_attempts=app.captcha_config.max_attempts,
    )

    # ---- Register blueprints ---------------------------------------------
    from captcha_forge.web.routes import api_bp, ui_bp

    app.register_blueprint(ui_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    return app


def run_server(
    host: str = "0.0.0.0",
    port: int | None = None,
    debug: bool = False,
    config: CaptchaConfig | None = None,
) -> None:
    """Start the development server.

    Reads ``PORT`` from the environment if *port* is not supplied.

    Args:
        host:   Bind address.
        port:   Bind port (default: env ``PORT`` → 5050).
        debug:  Flask debug mode.
        config: Optional captcha configuration.
    """
    _port = port or int(os.environ.get("PORT", 5050))
    app = create_app(config=config, debug=debug)
    app.run(host=host, port=_port, debug=debug, threaded=True)
