"""Checking email addresses typed by people."""

from __future__ import annotations

import re

MAX_EMAIL_LENGTH = 320

# Leaves out characters that separate or wrap addresses in an email header: "a,b@x.com" would otherwise
# reach two people (004 research R3).
_ATOM = r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+"
_LOCAL_PART = re.compile(rf"{_ATOM}(\.{_ATOM})*")
_DOMAIN = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+")


def normalize_email(email: str | None) -> str:
    return (email or "").strip().lower()


def is_valid_email(email: str) -> bool:
    """Whether ``email`` (already normalized) is one plain address that is safe to send to."""
    if len(email) > MAX_EMAIL_LENGTH:
        return False
    local, _, domain = email.partition("@")
    return bool(_LOCAL_PART.fullmatch(local) and _DOMAIN.fullmatch(domain))
