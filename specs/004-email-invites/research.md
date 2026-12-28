# Research: Email Invites

**Feature**: `004-email-invites` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

Decisions from [001](../001-user-login/research.md), [002](../002-create-project/research.md) and
[003](../003-add-stories/research.md) still apply. This file covers only what is new. Items marked
**Verified** were checked on 2026-12-28 by running code. Items marked **Documented** come from Google's
documentation and have not been tried.

## R1. Sending email through Google (FR-005, FR-006)

- **Decision**: Send through the Gmail API as one dedicated Gmail account, with only the `gmail.send`
  permission. Use a **separate Google Cloud project in Personal mode**, owned by that account. A person
  approves it once; the resulting refresh token is stored as a secret environment variable.
- **Rationale** (**Documented**):
  - The sign-in permission (`openid email profile`) cannot send email. `gmail.send` is a *sensitive*
    permission, which normally means a Google review, a warning screen and a 100-user cap.
  - Personal mode avoids all of these, and also the 7-day limit on approvals. Only the account that
    created the project can approve it, which is all we need
    ([when verification is not needed](https://support.google.com/cloud/answer/13464323),
    [audience](https://support.google.com/cloud/answer/15549945)).
  - An existing project can't be switched to Personal mode, so the sign-in project is left alone.
  - A standard account can send [500 messages a day](https://support.google.com/mail/answer/12921167),
    far above the expected volume.
- **Verified** with a real account: a Personal mode project was created with a Desktop client, approved
  for `gmail.send` only, and used to send one email from the account to itself. It arrived in the inbox.
  Getting an access token took 0.12 s and sending took 0.42 s. Google's answer gave no expiry date for
  the refresh token. That it lasts beyond 7 days is still **Documented** only.
- **What can break it** (**Documented**): changing the account's password, revoking the approval, or
  six months without use [stops the token](https://developers.google.com/identity/protocols/oauth2).
  Inviting keeps working, emails are reported as not sent, and someone runs the approval script again.
- **Alternatives considered**: Sending as each owner needs Google's review and stores a token for every
  owner. Email services such as Brevo, Resend and Mailgun mostly expect a verified domain, which the
  project doesn't have. A Gmail app password with SMTP gives wider access to the account, and Google
  advises against app passwords.

## R2. Calling Google

- **Decision**: `mail_service.send(to, subject, text)` makes two HTTPS requests with `requests`: one to
  exchange the refresh token for an access token, and one to send the message. Each waits at
  most 2 seconds to connect and 3 seconds for an answer, and is not retried, so sending takes 10 seconds at
  worst. It returns one of:
  - `SENT`: Google accepted the message.
  - `FAILED`: it was certainly not sent (settings missing, token refused, connection refused, or an
    error response).
  - `UNKNOWN`: the send request was made but no answer came back.
- **Rationale**: `requests` is already installed, and Google's client library is large for two calls. A
  serverless handler has no safe place to keep an access token, and one extra request per email is fine
  at this volume. `UNKNOWN` is separate because the email may have gone out (R4).
- **Alternatives considered**: `google-api-python-client` adds weight to every cold start. Retrying
  inside the request risks duplicates and timeouts.

## R3. Safe addresses and content

- **Decision**:
  - Move the address checks from `role_service` to `email_address`, and tighten them: ASCII only, no
    control characters, no `, ; : < > ( ) [ ] " \`, at most 320 characters.
  - Build messages with Python's `EmailMessage`, and set recipients with `Address(addr_spec=...)`.
  - Collapse line breaks and control characters in the project's and person's names before use.
  - Send plain text only.
- **Rationale** (**Verified**): today's check accepts `a,b@x.com`, and as a plain header that becomes
  **two recipients**. `Address(addr_spec=...)` rejects it, and also rejects `<`, `>`, `;`, control
  characters and non-ASCII addresses. `EmailMessage` refuses a line break in a subject, so a name
  containing one must be cleaned first or the send would fail.
- **Effect on feature 001**: the Grant Project Lead form shows "invalid email" instead of "no user" for
  such addresses. Google accounts don't use them.
- **Limit**: many email apps turn anything that looks like a web address into a link, even in plain
  text. A project named `example.com` may therefore be clickable. Only Project Leads can name projects.

## R4. Sending limits and order of work (FR-007, FR-008)

- **Decision**: Record each attempt in `invitation_emails`, and work in three steps:
  1. **Save**: in one transaction, lock the owner's user row, save the membership or invitation, check
     both limits, and record the email as claimed.
  2. **Send**: after the commit, with no lock or transaction open.
  3. **Release**: if the result is `FAILED`, delete the record so the owner can try again at once. Keep
     it for `SENT` and `UNKNOWN`.
- **Rationale**:
  - The person is added even if sending fails, as FR-007 requires.
  - The lock is needed (**Verified** on Postgres): with 49 emails already sent, 12 simultaneous requests
    without it were all allowed. With it, exactly one was.
  - The lock is `FOR NO KEY UPDATE`. A full `FOR UPDATE` lock deadlocked with a login that was accepting an
    invitation (**Verified** during implementation), because adding a member refers to the owner's row.
  - Only the owner can invite, so locking the owner's row covers both limits.
  - A separate table keeps the one-minute limit working when an invitation is cancelled and sent again,
    or a developer is removed and invited again.
- **If the server stops between steps 1 and 2**: the invitation is listed as pending, and the owner can
  send it again after a minute.
- **Clean-up**: step 1 deletes the owner's records older than 24 hours, so addresses aren't kept longer
  than needed.
- **Alternatives considered**: A queue or background job isn't available on this hosting plan. Sending
  before saving could email someone about an invitation that doesn't exist.

## R5. Joining at login (FR-009)

- **Decision**: `complete_login` calls `people_service.accept_invitations(user)` inside its existing
  transaction, for every login. It deletes the invitations for the verified email with
  `DELETE ... RETURNING` and adds a membership for each, skipping projects the person owns or is
  already on.
- **Rationale**: Access depends on the address Google verified, so a forwarded link gives nothing. The
  delete works on both databases (**Verified**), and only one of two competing requests gets each row, so
  a cancellation and a login can't both succeed. Running at every login covers someone whose Google
  address changes.
- **Rare case**: if someone's very first login happens at the same moment as their invitation, it can
  stay pending although they have an account. It is accepted at their next login, or when the owner
  sends it again.

## R6. Opening the project after login (FR-010)

- **Decision**: The email links to the normal project page. When `login_required` turns away an
  anonymous or expired visitor from that page, it stores the project's ID in the session. After login the
  user goes to that project; the stored ID is used once. A failed or cancelled login keeps it.
- **Rationale**: The link needs no secret token, because it gives no access. Storing an ID instead of an
  address means nobody can use this to redirect people to another site.
- **Only the project page**: feature 001 (FR-006) shows roles on the landing page right after login, so
  every other login still goes there.

## R7. Who can see a project (FR-011, FR-012)

- **Decision**: Widen the condition in `get_visible_project` to "owner, or a row in `project_members`".
  Replace `list_owned_projects` with `list_visible_projects`, using the same condition. Add
  `is_owner` checks only where a rule is owner-only.
- **Rationale**: Every project and story route already uses this function, so developers get exactly the
  access the spec describes, and removal takes effect on the next page load. Membership is read from the
  database each time, not stored in the session.
- **Administrators** are unaffected: they still need to be the owner or on the project.

## R8. The project page and the invite form

- **Decision**: The invite form stays on the project page and posts to the `people` Blueprint. If the
  address is rejected, that route shows the project page again with the error and what was typed. A
  small `project_page_service` collects what the page shows, for both Blueprints.
- **Rationale**: The spec puts inviting on the project page. Blueprints may not import each other, but
  they can share a service and a template.
- **Emails shown to the owner**: next to each developer's name, so an owner can tell apart two people
  with the same name before removing one. Developers see names only.

## R9. The link's web address

- **Decision**: Build links from a new `APP_BASE_URL` setting, not from the incoming request.
- **Rationale**: The request's `Host` header can be faked, which could put another site's address in an
  email sent by Sprint Board. If the setting is missing, emails are reported as not sent.

## R10. Settings

- **Decision**: All five email settings are optional as a group. If any is missing, the app starts and
  inviting works, but emails are reported as not sent and the missing names are logged.
- **Rationale**: Development and tests don't need a Gmail account, and a lost credential must not take
  the whole app down.

## R11. Deleting projects and users

- **Decision**: `project_members` and `project_invitations` use `ON DELETE CASCADE` for the project and
  the member. References to whoever added or invited someone use `RESTRICT`.
- **Rationale**: A membership means nothing without its project or person, as with role assignments in
  feature 001. The person who invited is always the owner, whom feature 002 already protects.
