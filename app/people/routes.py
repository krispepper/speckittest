"""Routes for the people Blueprint (specs/004-email-invites/contracts/http-routes.md)."""

from flask import abort, redirect, render_template, request, url_for

from app.guards import login_required
from app.messages import flash_message, message_text
from app.people import bp
from app.services import people_service, project_page_service
from app.services.people_service import EmailStatus, PeopleStatus
from app.services.session_service import current_user_id

INVITE_MESSAGES = {
    (PeopleStatus.ADDED, EmailStatus.SENT): "invite_added",
    (PeopleStatus.INVITED, EmailStatus.SENT): "invite_sent",
    (PeopleStatus.INVITED, EmailStatus.NOT_SENT): "invite_not_emailed",
    (PeopleStatus.INVITED, EmailStatus.TOO_SOON): "invite_too_soon",
    (PeopleStatus.INVITED, EmailStatus.DAILY_LIMIT): "invite_daily_limit",
}


def _stop_if_refused(status):
    if status is PeopleStatus.NOT_FOUND:
        abort(404)
    if status is PeopleStatus.FORBIDDEN:
        abort(403)


def _back_to_project(project_id, message_key):
    flash_message(message_key)
    return redirect(url_for("projects.show", project_id=project_id))


def _invite_message(result):
    # Someone who was added can't be emailed again, so every email problem has the same advice.
    return INVITE_MESSAGES.get((result.status, result.email_status), "invite_added_not_emailed")


@bp.post("/invitations")
@login_required
def invite(project_id):
    email = request.form.get("email", "")
    result = people_service.invite(current_user_id(), project_id, email)
    _stop_if_refused(result.status)
    if result.status not in (PeopleStatus.INVALID, PeopleStatus.FAILED):
        return _back_to_project(project_id, _invite_message(result))

    if result.status is PeopleStatus.FAILED:
        flash_message("invite_save_failed")
    page = project_page_service.load(current_user_id(), project_id) or abort(404)
    error = message_text(result.error) if result.error else None
    return render_template("projects/show.html", page=page, invite_email=email, invite_error=error)


@bp.post("/invitations/<int(max=2147483647):invitation_id>/send")
@login_required
def send_again(project_id, invitation_id):
    result = people_service.resend(current_user_id(), project_id, invitation_id)
    _stop_if_refused(result.status)
    if result.status is PeopleStatus.GONE:
        return _back_to_project(project_id, "invitation_gone")
    if result.status is PeopleStatus.FAILED:
        return _back_to_project(project_id, "people_change_failed")
    return _back_to_project(project_id, _invite_message(result))
