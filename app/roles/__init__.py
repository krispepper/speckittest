"""Blueprint "roles": GET/POST /roles/grant (Project Leads grant Project Lead)."""

from flask import Blueprint

bp = Blueprint("roles", __name__, url_prefix="/roles")

from app.roles import routes  # noqa: E402,F401
