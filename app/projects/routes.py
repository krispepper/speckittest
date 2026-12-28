"""Routes for the projects Blueprint (specs/002-create-project/contracts/http-routes.md)."""

from flask import abort, redirect, render_template, request, url_for

from app.guards import login_required, role_required
from app.messages import flash_message, message_text
from app.models import PROJECT_LEAD
from app.projects import bp
from app.services import people_service, project_page_service
from app.services.project_service import CreateStatus, create_project
from app.services.session_service import current_user_id

FIELDS = ("name", "description", "sprint_length_weeks")


def _render_form(values, errors=None, existing_project_id=None):
    messages = {field: message_text(key) for field, key in (errors or {}).items()}
    return render_template(
        "projects/new.html", values=values, errors=messages, existing_project_id=existing_project_id
    )


@bp.get("/new")
@login_required
@role_required(PROJECT_LEAD)
def new():
    return _render_form(dict.fromkeys(FIELDS, ""))


@bp.post("")
@login_required
@role_required(PROJECT_LEAD)
def create():
    values = {field: request.form.get(field, "") for field in FIELDS}
    result = create_project(
        current_user_id(), values["name"], values["description"], values["sprint_length_weeks"]
    )
    if result.status is CreateStatus.CREATED:
        flash_message("project_created")
        return redirect(url_for("projects.show", project_id=result.project_id))
    if result.status is CreateStatus.FAILED:
        flash_message("project_save_failed")
    return _render_form(values, result.errors, result.existing_project_id)


# The maximum is Postgres's largest integer; a bigger ID would be a database error (research R6).
@bp.get("/<int(max=2147483647):project_id>")
@login_required
def show(project_id):
    welcome = request.method == "GET" and people_service.welcome(current_user_id(), project_id)
    page = project_page_service.load(current_user_id(), project_id)
    if page is None:
        abort(404)
    return render_template(
        "projects/show.html", page=page, invite_email="", invite_error=None, welcome=welcome
    )
