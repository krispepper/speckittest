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
}


def message_text(key: str) -> str:
    return MESSAGES[key][0]


def flash_message(key: str) -> None:
    text, category = MESSAGES[key]
    flash(text, category)
