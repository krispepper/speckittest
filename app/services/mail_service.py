"""Sending one email through the Gmail API (specs/004-email-invites/contracts/email.md)."""

from __future__ import annotations

import base64
import enum
import logging
from email import policy
from email.headerregistry import Address
from email.message import EmailMessage

import requests
from flask import current_app
from urllib3.exceptions import NewConnectionError

from app.config import EMAIL_VARIABLES

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
TIMEOUT = (2, 3)  # seconds to connect and to wait for an answer, for each request


class SendResult(enum.Enum):
    SENT = "sent"
    FAILED = "failed"  # certainly not sent
    UNKNOWN = "unknown"  # no answer after the message was handed over; it may have been sent


def _failed(project_id: int, step: str, detail: object, reason: str = "") -> SendResult:
    logger.error("invite_email_failed project=%s step=%s detail=%s%s", project_id, step, detail, reason)
    return SendResult.FAILED


def _build(to: str, subject: str, text: str) -> str:
    """The message as the Gmail API wants it. Raises ValueError for an unsafe address or subject."""
    message = EmailMessage(policy=policy.SMTP)
    message["From"] = Address("Sprint Board", addr_spec=current_app.config["INVITE_EMAIL_ADDRESS"])
    message["To"] = Address(addr_spec=to)  # rejects anything but one plain address (research R3)
    message["Subject"] = subject
    message.set_content(text)
    return base64.urlsafe_b64encode(message.as_bytes()).decode()


def _never_connected(exc: requests.RequestException) -> bool:
    if isinstance(exc, (requests.ConnectTimeout, requests.exceptions.SSLError)):
        return True
    cause = exc.args[0] if exc.args else None
    return isinstance(getattr(cause, "reason", None), NewConnectionError)


def _json(response: requests.Response) -> dict:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def send(to: str, subject: str, text: str, project_id: int) -> SendResult:
    """Send a plain-text email as the Sprint Board account. ``project_id`` is only for the log."""
    config = current_app.config
    missing = [name for name in EMAIL_VARIABLES if not config.get(name)]
    if missing:
        logger.error("invite_email_not_configured missing=%s", ",".join(missing))
        return SendResult.FAILED
    try:
        raw = _build(to, subject, text)
    except Exception as exc:  # the email package raises several unrelated types
        return _failed(project_id, "build", type(exc).__name__)

    try:
        response = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": config["INVITE_GOOGLE_CLIENT_ID"],
                "client_secret": config["INVITE_GOOGLE_CLIENT_SECRET"],
                "refresh_token": config["INVITE_GOOGLE_REFRESH_TOKEN"],
            },
            timeout=TIMEOUT,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        return _failed(project_id, "token", type(exc).__name__)
    body = _json(response)
    access_token = body.get("access_token")
    if response.status_code != 200 or not access_token:
        # The approval was revoked or lapsed: run scripts/authorize_invite_email.py again.
        reason = " reason=reauthorize" if body.get("error") == "invalid_grant" else ""
        return _failed(project_id, "token", response.status_code, reason)

    try:
        response = requests.post(
            SEND_URL,
            json={"raw": raw},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=TIMEOUT,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        if _never_connected(exc):
            return _failed(project_id, "send", type(exc).__name__)
        logger.warning("invite_email_unknown project=%s error=%s", project_id, type(exc).__name__)
        return SendResult.UNKNOWN
    if response.status_code != 200:
        return _failed(project_id, "send", response.status_code)
    logger.info("invite_email_sent project=%s", project_id)
    return SendResult.SENT
