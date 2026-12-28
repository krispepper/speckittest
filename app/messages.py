"""Flash message catalogue: stable keys (contracts/http-routes.md) mapped to user-facing text."""

from flask import flash

MESSAGES: dict[str, tuple[str, str]] = {
    "session_expired": ("Your session has expired. Please sign in again.", "info"),
    "login_cancelled": ("Sign-in was cancelled. You can try again whenever you're ready.", "info"),
    "login_failed": (
        "We couldn't sign you in right now. Please try again in a few minutes.",
        "error",
    ),
    "email_unverified": (
        "Your Google account's email address isn't verified. Verify it with Google, then try again.",
        "error",
    ),
    "no_role": (
        "Your account doesn't have a role, so you can't sign in. Ask a Project Lead for access.",
        "error",
    ),
    "logged_out": ("You have been signed out.", "info"),
    "grant_invalid_email": ("Please enter a valid email address.", "error"),
    "grant_unknown_user": (
        "No user with that email has signed in yet. They need to sign in once first.",
        "error",
    ),
    "grant_already_has_role": ("That user is already a Project Lead.", "info"),
    "grant_success": (
        "Project Lead granted. They will see the new role the next time they sign in.",
        "success",
    ),
    "grant_failed": ("Something went wrong granting the role. Please try again.", "error"),
    "project_created": ("Project created.", "success"),
    "project_save_failed": ("We couldn't save your project. Please try again.", "error"),
    # Shown next to the form field, not flashed.
    "project_name_required": ("Enter a project name.", "error"),
    "project_name_too_long": ("Shorten the name to 100 characters or fewer.", "error"),
    "project_name_taken": (
        "You already have a project with this name. Choose a different name.",
        "error",
    ),
    "project_description_too_long": (
        "Shorten the description to 1,000 characters or fewer.",
        "error",
    ),
    "project_sprint_length_invalid": ("Enter a whole number of weeks from 1 to 52.", "error"),
    "story_created": ("Story added.", "success"),
    "story_form_reused": (
        "You already added a story from this form. To add this one as well, choose Add story again.",
        "info",
    ),
    "story_save_failed": ("We couldn't save your story. Please try again.", "error"),
    # Shown next to the form field, not flashed.
    "story_title_required": ("Enter a title.", "error"),
    "story_title_too_long": ("Shorten the title to 200 characters or fewer.", "error"),
    "story_description_too_long": ("Shorten the description to 5,000 characters or fewer.", "error"),
    "story_points_invalid": (
        "Choose points from the list, or leave the story not estimated.",
        "error",
    ),
    # Inviting people. The three field errors are shown next to the field, not flashed.
    "invite_added": ("They're on the project now, and we've emailed them a link.", "success"),
    "invite_sent": (
        "Invitation sent. They'll join when they sign in with that address.",
        "success",
    ),
    "invite_added_not_emailed": (
        "They're on the project now, but we couldn't email them. Please send them the "
        "project's link yourself.",
        "info",
    ),
    "invite_not_emailed": (
        "The invitation is saved, but we couldn't send the email. Please choose Send again "
        "in a minute.",
        "error",
    ),
    "invite_too_soon": (
        "We emailed that address less than a minute ago. Please wait before sending again.",
        "info",
    ),
    "invite_daily_limit": (
        "The invitation is saved, but you've reached today's limit of 50 emails. Please "
        "send it again tomorrow.",
        "error",
    ),
    "invite_save_failed": ("We couldn't save the invitation. Please try again.", "error"),
    "invite_email_invalid": ("Enter a valid email address.", "error"),
    "invite_self": (
        "That's your own address. You're already on this project as its owner.",
        "error",
    ),
    "invite_already_member": ("That person is already on this project.", "error"),
    "invitation_cancelled": ("Invitation cancelled.", "success"),
    "invitation_gone": (
        "That invitation is no longer pending. If the person has already joined, you can "
        "remove them from the project.",
        "info",
    ),
    "developer_removed": ("Removed from the project. Their stories are still here.", "success"),
    "developer_gone": ("That person isn't on the project.", "info"),
    "people_change_failed": (
        "Something went wrong and nothing was changed. Please try again.",
        "error",
    ),
}


def message_text(key: str) -> str:
    return MESSAGES[key][0]


def flash_message(key: str) -> None:
    text, category = MESSAGES[key]
    flash(text, category)
