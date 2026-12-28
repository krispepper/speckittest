"""Routes for the stories Blueprint (specs/003-add-stories/contracts/http-routes.md)."""

import uuid

from flask import abort, redirect, render_template, request, url_for

from app.guards import login_required
from app.messages import flash_message, message_text
from app.services.project_service import get_visible_project
from app.services.session_service import current_user_id
from app.services.story_service import (
    POINTS_CHOICES,
    CreateStatus,
    create_story,
    get_project_story,
)
from app.stories import bp

FIELDS = ("title", "description", "points")


def _project_name_or_404(project_id):
    project = get_visible_project(current_user_id(), project_id)
    if project is None:
        abort(404)
    return project.name


def _form_token_or_400():
    try:
        return uuid.UUID(request.form.get("form_token", ""))
    except ValueError:
        abort(400)


def _render_form(project_id, project_name, form_token, values, errors=None):
    return render_template(
        "stories/new.html",
        project_id=project_id,
        project_name=project_name,
        form_token=form_token,
        values=values,
        errors={field: message_text(key) for field, key in (errors or {}).items()},
        points_choices=POINTS_CHOICES,
    )


@bp.get("/new")
@login_required
def new(project_id):
    project_name = _project_name_or_404(project_id)
    return _render_form(project_id, project_name, uuid.uuid4(), dict.fromkeys(FIELDS, ""))


@bp.post("")
@login_required
def create(project_id):
    project_name = _project_name_or_404(project_id)  # first, so a hidden project is always a 404
    form_token = _form_token_or_400()
    values = {field: request.form.get(field, "") for field in FIELDS}
    result = create_story(current_user_id(), project_id, form_token, **values)
    if result.status is CreateStatus.CREATED:
        flash_message("story_created")
        return redirect(url_for("projects.show", project_id=project_id))
    if result.status is CreateStatus.NOT_FOUND:
        abort(404)
    if result.status is CreateStatus.FORM_REUSED:
        flash_message("story_form_reused")
        form_token = uuid.uuid4()
    elif result.status is CreateStatus.FAILED:
        flash_message("story_save_failed")
    return _render_form(project_id, project_name, form_token, values, result.errors)


@bp.get("/<int(max=2147483647):story_id>")
@login_required
def show(project_id, story_id):
    story = get_project_story(current_user_id(), project_id, story_id)
    if story is None:
        abort(404)
    return render_template("stories/show.html", story=story)
