"""Blueprint "people": invite people to a project and undo it. Only for the project's owner."""

from flask import Blueprint

# The maximum is Postgres's largest integer; a bigger ID would be a database error (002 research R6).
bp = Blueprint("people", __name__, url_prefix="/projects/<int(max=2147483647):project_id>")

from app.people import routes  # noqa: E402,F401
