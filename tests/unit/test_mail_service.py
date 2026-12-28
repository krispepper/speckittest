import logging

import pytest
import requests
from urllib3.exceptions import MaxRetryError, NewConnectionError, ProtocolError

from app.services.mail_service import SendResult, send

SECRETS = ("SECRET", "board@example.com", "sam@example.edu", "Private subject", "Private text", "invite-client-id")


def _send(**overrides):
    values = {"to": "sam@example.edu", "subject": "Private subject", "text": "Private text\n", "project_id": 7}
    return send(**{**values, **overrides})


@pytest.fixture(autouse=True)
def logs(caplog):
    caplog.set_level(logging.DEBUG)
    yield caplog
    assert not [secret for secret in SECRETS if secret in caplog.text]


def test_both_requests_match_the_contract(fake_gmail, logs):
    assert _send() is SendResult.SENT
    (token_url, token), (send_url, message) = fake_gmail.requests
    assert token_url == "https://oauth2.googleapis.com/token"
    assert token["data"] == {
        "grant_type": "refresh_token",
        "client_id": "invite-client-id",
        "client_secret": "invite-client-SECRET",
        "refresh_token": "invite-refresh-SECRET",
    }
    assert send_url == "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
    assert message["headers"] == {"Authorization": "Bearer invite-access-SECRET"}
    assert token["timeout"] == message["timeout"] == (2, 3)
    assert "invite_email_sent project=7" in logs.text


def test_message_has_one_recipient_and_keeps_every_character(fake_gmail):
    text = "Zoë invited you to <b>Bøard</b> 😀\n" + "x" * 1200 + "\n"
    _send(subject="Zoë 😀 " + "y" * 200, text=text)
    message = fake_gmail.messages[0]
    assert [a.addr_spec for a in message["To"].addresses] == ["sam@example.edu"]
    assert (message["From"].addresses[0].display_name, message["From"].addresses[0].addr_spec) == (
        "Sprint Board", "board@example.com",
    )
    assert message["Subject"] == "Zoë 😀 " + "y" * 200
    assert message.get_content_type() == "text/plain" and fake_gmail.text() == text
    assert message["Cc"] is None and message["Bcc"] is None


@pytest.mark.parametrize("setting", ["INVITE_EMAIL_ADDRESS", "INVITE_GOOGLE_CLIENT_ID",
                                     "INVITE_GOOGLE_CLIENT_SECRET", "INVITE_GOOGLE_REFRESH_TOKEN", "APP_BASE_URL"])
def test_missing_setting_sends_nothing(app, fake_gmail, logs, setting):
    app.config[setting] = ""
    assert _send() is SendResult.FAILED
    assert fake_gmail.requests == []
    assert f"invite_email_not_configured missing={setting}" in logs.text


@pytest.mark.parametrize("bad", [{"to": "a,b@example.edu"}, {"subject": "a\nBcc: x@y.com"}])
def test_unsafe_message_is_never_sent(fake_gmail, bad):
    assert _send(**bad) is SendResult.FAILED
    assert fake_gmail.requests == []


@pytest.mark.parametrize(
    "answer",
    [
        (400, {"error": "invalid_client"}), (500, b"oops"), (200, b"not json"), (200, {}), (200, []),
        requests.ConnectTimeout(), requests.ReadTimeout(), requests.ConnectionError(),
    ],
)
def test_no_access_token_means_not_sent(fake_gmail, logs, answer):
    fake_gmail.token_answer = answer
    assert _send() is SendResult.FAILED
    assert len(fake_gmail.requests) == 1
    assert "invite_email_failed project=7 step=token" in logs.text and "reauthorize" not in logs.text


def test_revoked_approval_is_named_in_the_log(fake_gmail, logs):
    fake_gmail.token_answer = (400, {"error": "invalid_grant"})
    assert _send() is SendResult.FAILED
    assert "reason=reauthorize" in logs.text


def _never_connected():
    return requests.ConnectionError(MaxRetryError(None, "/", NewConnectionError(None, "refused")))


@pytest.mark.parametrize(
    "answer,result",
    [
        ((403, {"error": {}}), SendResult.FAILED),
        ((503, b""), SendResult.FAILED),
        ((302, b""), SendResult.FAILED),
        (requests.ConnectTimeout(), SendResult.FAILED),
        (requests.exceptions.SSLError(), SendResult.FAILED),
        (_never_connected(), SendResult.FAILED),
        (requests.ReadTimeout(), SendResult.UNKNOWN),
        (requests.ConnectionError(ProtocolError("dropped")), SendResult.UNKNOWN),
        (requests.exceptions.ChunkedEncodingError(), SendResult.UNKNOWN),
    ],
)
def test_send_outcomes(fake_gmail, logs, answer, result):
    fake_gmail.send_answer = answer
    assert _send() is result
    event = "invite_email_unknown" if result is SendResult.UNKNOWN else "invite_email_failed"
    assert f"{event} project=7" in logs.text
