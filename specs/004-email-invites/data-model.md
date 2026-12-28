# Data Model: Email Invites

**Feature**: `004-email-invites` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

Adds three tables in a new Alembic revision `0004` that follows `0003`. No existing table changes.
Memberships and pending
invitations are kept until someone removes them (FR-014). Times are stored in UTC. Names follow the convention in `app/extensions.py`.

## Entity: ProjectMember (`project_members`)

A developer on a project (FR-002). The owner is never a member.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `project_id` | integer | PK, FK → `projects.id` ON DELETE CASCADE | |
| `user_id` | integer | PK, FK → `users.id` ON DELETE CASCADE, indexed | Index for "projects I'm on" |
| `added_by_user_id` | integer | NOT NULL, FK → `users.id` ON DELETE RESTRICT | The owner who invited them |
| `added_at` | timestamptz | NOT NULL, default now() | |
| `welcomed_at` | timestamptz | NULL | When they were shown the welcome pop-up; NULL until they first open the project (FR-015). Added in revision `0005` |

The primary key keeps each person on a project at most once (SC-005). That the owner isn't a member is
checked in the service, because it involves two tables.

## Entity: ProjectInvitation (`project_invitations`)

A pending invitation. Joining or cancelling deletes the row.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | integer | PK, autoincrement | Used in the resend and cancel URLs |
| `project_id` | integer | NOT NULL, FK → `projects.id` ON DELETE CASCADE | |
| `email` | varchar(320) | NOT NULL, indexed | Trimmed and lowercased, like `users.email` |
| `invited_by_user_id` | integer | NOT NULL, FK → `users.id` ON DELETE RESTRICT | |
| `created_at` | timestamptz | NOT NULL, default now() | |

Constraint `uq_project_invitations_project_id`: UNIQUE (`project_id`, `email`) (FR-002, SC-005).

## Entity: InvitationEmail (`invitation_emails`)

One row per email sent or being sent, used only for the limits in FR-008 (research R4).

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | integer | PK, autoincrement | |
| `project_id` | integer | NOT NULL, FK → `projects.id` ON DELETE CASCADE | |
| `sender_user_id` | integer | NOT NULL, FK → `users.id` ON DELETE CASCADE, indexed | The owner |
| `email` | varchar(320) | NOT NULL | Recipient |
| `claimed_at` | timestamptz | NOT NULL | Set by the app just before sending |

Rows older than 24 hours are deleted the next time that owner sends an invitation.

## Rules

Checked in `people_service`, in this order.

| Rule | Applies to | Result |
|---|---|---|
| The user can't see the project | all | `NOT_FOUND` |
| The user isn't its owner | all | `FORBIDDEN` |
| Address empty or not valid (research R3) | invite | `invite_email_invalid` |
| Address is the owner's own | invite | `invite_self` |
| Address belongs to a developer on the project | invite | `invite_already_member` |
| An email for this project and address was claimed less than 60 seconds ago | invite, resend | no email; `TOO_SOON` |
| The owner has claimed 50 or more emails in the last 24 hours | invite, resend | no email; `DAILY_LIMIT` |

## Service interfaces

### `app/services/people_service.py`

| Function | Returns |
|---|---|
| `invite(owner_id, project_id, email)` | `InviteResult(status, email_status, error)` |
| `resend(owner_id, project_id, invitation_id)` | `InviteResult`; `GONE` when it is no longer pending |
| `cancel(owner_id, project_id, invitation_id)` | `CANCELLED`, `GONE`, `NOT_FOUND`, `FORBIDDEN` or `FAILED` |
| `remove(owner_id, project_id, user_id)` | `REMOVED`, `GONE`, `NOT_FOUND`, `FORBIDDEN` or `FAILED` |
| `accept_invitations(user)` | the IDs of the projects joined, for the log; runs inside the caller's transaction and never commits |
| `welcome(user_id, project_id)` | `True` only the first time that developer opens the project; records it. `False` on a database error, so the page still opens |
| `list_developers(project_id)` | developers in display-name order |
| `list_pending(project_id)` | pending invitations, newest first |

- `InviteResult.status`: `ADDED`, `INVITED`, `INVALID` (see `error`), `GONE`, `NOT_FOUND`, `FORBIDDEN` or
  `FAILED` (database error).
- `InviteResult.email_status`: `SENT`, `NOT_SENT`, `TOO_SOON` or `DAILY_LIMIT`.
- Inviting an address that is already pending is a resend: the status is `INVITED` and no second row is
  created.
- `resend` for an address that has gained an account adds the person and returns `ADDED`.

### Other services

| Function | Change |
|---|---|
| `mail_service.send(to, subject, text, project_id)` | New. `project_id` is only for the log. Returns `SENT`, `FAILED` or `UNKNOWN` (research R2) |
| `project_service.get_visible_project` | Owner **or** developer |
| `project_service.list_visible_projects(user_id)` | Replaces `list_owned_projects`; newest first, each project once |
| `project_page_service.load(user_id, project_id)` | New. Project, stories, developers, whether the user is the owner, and pending invitations for the owner only; `None` if not visible |
| `email_address.normalize_email`, `is_valid_email` | Moved from `role_service`; stricter |

## State flows

```text
invite(address)
  account exists ──► member added (any pending invitation deleted) ──► claim ──► send
  no account ──────► invitation saved, or found if already pending ──► claim ──► send

pending invitation
  ├─ login with that verified address ──► member      (row deleted)
  ├─ cancelled by the owner ────────────► gone        (row deleted)
  └─ sent again ────────────────────────► pending

member ── removed by the owner ──► not on the project; their stories stay
```

## Migration

- **Upgrade**: create the three tables. Existing data is unaffected. Run it before deploying the new
  code, because every login, landing page and project page reads these tables.
- **Revision `0005`**: adds `project_members.welcomed_at`. Run it together with `0004`.
- **Downgrade**: drop them. This deletes all memberships and pending invitations.
