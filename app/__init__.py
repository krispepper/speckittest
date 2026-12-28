"""Sprint Board application factory (constitution Principle I)."""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Mapping

from flask import Flask, redirect, render_template, url_for
from flask_wtf.csrf import CSRFError

from app.config import load_config
from app.extensions import csrf, db, init_oauth, migrate
from app.messages import flash_message
from app.services.session_service import (
    SessionStatus,
    current_display_name,
    end_session,
    validate_session,
)

MIGRATIONS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "migrations")

logger = logging.getLogger("app")


def create_app(config: Mapping | type | None = None) -> Flask:
    """Create and configure the Flask app.

    ``config`` may be a mapping or an object (e.g. ``TestConfig``). When omitted, configuration is
    read from the environment and the app refuses to start if a required variable is missing.
    """
    app = Flask(__name__)
    if config is None:
        app.config.from_mapping(load_config())
    elif isinstance(config, Mapping):
        app.config.from_mapping(config)
    else:
        app.config.from_object(config)

    _configure_logging(app.config.get("LOG_LEVEL", "INFO"))

    db.init_app(app)
    migrate.init_app(app, db, directory=MIGRATIONS_DIR)
    csrf.init_app(app)
    init_oauth(app)

    # Import models so they are registered on the metadata (for migrations).
    from app import models  # noqa: F401
    from app.auth import bp as auth_bp
    from app.dashboard import bp as dashboard_bp
    from app.people import bp as people_bp
    from app.projects import bp as projects_bp
    from app.roles import bp as roles_bp
    from app.stories import bp as stories_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(roles_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(stories_bp)
    app.register_blueprint(people_bp)

    _register_error_handlers(app)

    @app.context_processor
    def signed_in_name():
        """For the top bar. Error pages belong to no route, so this can't be passed by one (005 research R3)."""
        valid = validate_session() is SessionStatus.VALID
        return {"signed_in_name": current_display_name() if valid else None}

    return app


def _configure_logging(level_name: str) -> None:
    """Log to stdout (collected by Vercel) at LOG_LEVEL; configure the handler only once."""
    level = getattr(logging, str(level_name).upper(), logging.INFO)
    logger.setLevel(level)
    if not any(getattr(h, "_sprintboard", False) for h in logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        handler._sprintboard = True  # type: ignore[attr-defined]
        logger.addHandler(handler)


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(CSRFError)
    def csrf_error(error):
        logger.warning("csrf_failed path=%s", getattr(error, "description", ""))
        # The CSRF check runs before login_required, so an expired session ends up here.
        if validate_session() is not SessionStatus.VALID:
            end_session()
            flash_message("session_expired")
            return redirect(url_for("auth.login"))
        return render_template("errors/400.html"), 400

    @app.errorhandler(400)
    def bad_request(error):
        return render_template("errors/400.html"), 400

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        logger.error("unhandled_exception", exc_info=getattr(error, "original_exception", error))
        return render_template("errors/500.html"), 500
