"""Routes for the dashboard Blueprint: the landing page with the user's roles and projects."""

from flask import render_template

from app.dashboard import bp
from app.guards import login_required
from app.models import PROJECT_LEAD
from app.services.project_service import list_visible_projects
from app.services.session_service import (
    current_display_name,
    current_role_labels,
    current_roles,
    current_user_id,
)


@bp.get("/")
@login_required
def index():
    return render_template(
        "dashboard/index.html",
        display_name=current_display_name(),
        role_labels=current_role_labels(),
        is_project_lead=PROJECT_LEAD in current_roles(),
        projects=list_visible_projects(current_user_id()),
    )
