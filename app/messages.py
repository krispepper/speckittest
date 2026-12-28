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
}


def message_text(key: str) -> str:
    return MESSAGES[key][0]


def flash_message(key: str) -> None:
    text, category = MESSAGES[key]
    flash(text, category)
