"""Blueprint "stories": add stories to a project and view them."""

from flask import Blueprint

# The maximum is Postgres's largest integer; a bigger ID would be a database error (002 research R6).
bp = Blueprint(
    "stories", __name__, url_prefix="/projects/<int(max=2147483647):project_id>/stories"
)

from app.stories import routes  # noqa: E402,F401
