"""Blueprint "dashboard": GET / (the landing page with the user's roles)."""

from flask import Blueprint

bp = Blueprint("dashboard", __name__)

from app.dashboard import routes  # noqa: E402,F401
