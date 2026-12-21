"""Routes for the roles Blueprint: GET/POST /roles/grant (contracts/http-routes.md)."""

from flask import redirect, render_template, request, url_for

from app.guards import login_required, role_required
from app.messages import flash_message
from app.models import PROJECT_LEAD
from app.roles import bp
from app.services.role_service import GrantStatus, grant_project_lead
from app.services.session_service import current_user_id

_RERENDER = {
    GrantStatus.INVALID_EMAIL: "grant_invalid_email",
    GrantStatus.UNKNOWN_USER: "grant_unknown_user",
    GrantStatus.FAILED: "grant_failed",
}
_REDIRECT = {
    GrantStatus.ALREADY_HAS_ROLE: "grant_already_has_role",
    GrantStatus.GRANTED: "grant_success",
}


@bp.route("/grant", methods=["GET", "POST"])
@login_required
@role_required(PROJECT_LEAD)
def grant():
    if request.method == "GET":
        return render_template("roles/grant.html", email="")

    email = request.form.get("email", "")
    result = grant_project_lead(current_user_id(), email)
    if result.status in _REDIRECT:
        flash_message(_REDIRECT[result.status])
        return redirect(url_for("roles.grant"))
    flash_message(_RERENDER[result.status])
    return render_template("roles/grant.html", email=email.strip()), 200
