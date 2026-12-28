# Quickstart & Validation: Email Invites

**Feature**: `004-email-invites` | **Plan**: [plan.md](./plan.md)

How to set up the email account, run the feature, and check that it meets the spec. See the contracts for
[routes and messages](./contracts/http-routes.md) and [the email](./contracts/email.md), and
[data-model.md](./data-model.md) for the tables.

## Set up the email account

Done once by whoever looks after the Sprint Board Gmail account. Use a private browser window signed in
to **only that account**, so nothing is created under another one.

1. Open [Personal mode setup](https://console.cloud.google.com/auth/overview/personal), choose
   **Desktop app**, and continue. Google creates a new project and client. Don't use the sign-in project.
2. Choose **Download JSON**. The secret can't be shown again. Never commit or share this file.
3. In the same project, enable the [Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com).
4. Run `python3 scripts/authorize_invite_email.py <client JSON file>`, and approve "Send email on your
   behalf" as the Sprint Board account.
5. Add the three values it saved to `.env` or the hosting settings, plus two you fill in yourself:
   `INVITE_EMAIL_ADDRESS` (the Gmail address) and `APP_BASE_URL`. All five are needed. Delete both files.

**If emails stop**: the log shows `reason=reauthorize`. Repeat steps 4 and 5.

## Prerequisites

- A working feature 003 setup: see the [003 quickstart](../003-add-stories/quickstart.md).
- Google accounts: **A** owns project P1; **B** has signed in before; **C** and **D** never
  have. D is used only in scenario 10. Without a fourth account, skip it; automated tests cover the same
  case.

## Setup

```bash
flask --app app db upgrade      # adds the three tables (revisions 0004 and 0005)
```

## Pre-merge checks

```bash
pytest                          # unit tests; fails if coverage is below 75%
pytest -m integration --no-cov  # optional: real Postgres; use a disposable TEST_DATABASE_URL
```

The integration tests drop and recreate every table. Never point `TEST_DATABASE_URL` at a database you
want to keep. No automated test contacts Google.

**Expected**: all tests pass and total coverage is at least 75%.

## Run locally

```bash
SESSION_COOKIE_SECURE=false flask --app app run --debug
```

## Manual validation scenarios

| # | Steps | Expected result | Covers |
|---|---|---|---|
| 1 | As **A**, open P1 | "No developers yet." and an invite form in place of the old placeholder | FR-013 |
| 2 | Invite **B**'s address in capitals with spaces around it | B is listed at once; a success message | US1-1, FR-001 |
| 3 | Open B's inbox | The email names A and P1, comes from the Sprint Board account, and links to P1 | FR-005, FR-006, SC-002 |
| 4 | Invite **C**'s address | Listed as pending; C receives an email naming the address to use | US1-2 |
| 5 | Invite an empty value, `x`, `a,b@example.com`, A's own address, then B's again | Each explained next to the field; what was typed is kept; no email | US1-3, research R3 |
| 6 | Choose "Send again" for C twice within a minute | The second is refused; still one invitation | US1-4, FR-008 |
| 7 | Logged out, open the link in C's email and sign in as **B** | P1 opens, because B is on it; C is still pending | US2-2 |
| 8 | Logged out, open the link again and sign in as **C** | C's account is created, P1 opens with a welcome pop-up, and C is listed under Developers. Reloading doesn't show the pop-up again | US2-1, US2-4, FR-015, FR-009, FR-010 |
| 9 | As **B**, open `/`, P1, and a story, then add a story | All work; no invite form, pending list, or email addresses are shown | US3-1 to US3-3 |
| 10 | As **A**, invite an address that has never signed in, cancel it, then sign in with that address and open P1 | Not-found page | US4-1 |
| 11 | As **A**, remove **B** while B has P1 open; B reloads | Not-found page for B; B's story is still listed with B as creator | US4-2, US4-3 |
| 12 | As **B**, open P1's story form directly | The same not-found page | US3-4 |
| 13 | Invite **B** again | B is back on the project | US4-4 |
| 14 | Remove `INVITE_GOOGLE_REFRESH_TOKEN`, restart, and invite an address | The invitation is saved and the page says the email wasn't sent | US1-5, FR-007 |
| 15 | Create a project named `<b>Test</b>` and invite someone | The email shows the name exactly as typed | Edge: special characters |

Direct requests by developers, the 50-a-day limit, simultaneous invitations, unclear answers from Google
and expired sessions are covered by automated tests.

SC-001 is checked by timing scenario 2, and SC-003 by timing scenario 8. SC-007 (90% succeed on the first
attempt) needs feedback from real users after release.
