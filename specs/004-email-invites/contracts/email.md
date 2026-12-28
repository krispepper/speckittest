# Contract: Invitation Email

**Feature**: `004-email-invites` | **Plan**: [../plan.md](../plan.md)

## Settings

Environment variables, secret unless noted. They are optional as a group: if any is missing, every email
is reported as not sent (research R10).

| Variable | Meaning |
|---|---|
| `INVITE_EMAIL_ADDRESS` | The Sprint Board Gmail address (not secret, but not committed) |
| `INVITE_GOOGLE_CLIENT_ID` | OAuth client of the Personal mode project, **not** the sign-in client |
| `INVITE_GOOGLE_CLIENT_SECRET` | Its secret |
| `INVITE_GOOGLE_REFRESH_TOKEN` | Printed to a private file by `scripts/authorize_invite_email.py` |
| `APP_BASE_URL` | Where the app is reached, such as `https://example.vercel.app`, without a trailing slash (not secret) |

## Message

Plain text, UTF-8, one recipient. From: `Sprint Board <INVITE_EMAIL_ADDRESS>`.

**Person has an account**

```text
Subject: You've been added to <project> on Sprint Board

<owner's display name> added you to the project "<project>" on Sprint Board.

Open the project:
<APP_BASE_URL>/projects/<id>
```

**Person has no account**

```text
Subject: <owner's display name> invited you to <project> on Sprint Board

<owner's display name> invited you to the project "<project>" on Sprint Board.

To join, open this link and sign in with a Google account that uses this address: <invited address>
<APP_BASE_URL>/projects/<id>

Signing in creates your account. If you weren't expecting this, you can ignore it.
```

Line breaks and control characters in names are replaced with spaces.

## Calls to Google

| Step | Request | Success |
|---|---|---|
| 1 | `POST https://oauth2.googleapis.com/token` with the client ID, secret, refresh token and `grant_type=refresh_token` | `200` with `access_token` |
| 2 | `POST https://gmail.googleapis.com/gmail/v1/users/me/messages/send` with `{"raw": "<base64url message>"}` and the access token | `200` |

| Outcome | Result |
|---|---|
| Setting missing; step 1 fails in any way; step 2 can't connect or returns an error status | `FAILED` |
| Step 2 times out or the connection drops after the request was sent | `UNKNOWN` |
| Step 2 succeeds | `SENT` |

## Logging

| Event | Level | Fields |
|---|---|---|
| `invite_email_sent` | INFO | project ID |
| `invite_email_failed` | ERROR | project ID, step, HTTP status or error type. `reason=reauthorize` when Google answers `invalid_grant` |
| `invite_email_unknown` | WARNING | project ID, error type |
| `invite_email_not_configured` | ERROR | names of the missing settings |

## `scripts/authorize_invite_email.py`

Run by a person, once, and again if Google stops accepting the token. It uses only Python's standard
library, reads the client JSON file downloaded from Google, opens Google's approval page, and receives the
answer on `127.0.0.1`. It asks only for `gmail.send`, checks the `state` value, writes the client ID,
client secret and refresh token to a file only the current user can read, and never prints a secret. The
person adds `INVITE_EMAIL_ADDRESS` and `APP_BASE_URL` themselves. It is not part of the web app.
