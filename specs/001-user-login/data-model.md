# Data Model: User Login & Role Visibility

**Feature**: `001-user-login` | **Date**: 2026-12-14 | **Plan**: [plan.md](./plan.md)

Persistence: PostgreSQL on Supabase, managed with Alembic migrations (see research R4). Unit tests
use SQLite with the same schema (see research R6 and R9).

## Entity: User (`users`)

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | integer | PK, autoincrement | Internal ID stored in the session |
| `google_sub` | varchar(255) | NOT NULL, UNIQUE | Permanent Google account ID (OIDC `sub`). **The identity key** (FR-002) |
| `email` | varchar(320) | NOT NULL, UNIQUE | Always stored in lowercase (R6). Updated at each login |
| `display_name` | varchar(255) | NOT NULL | From the Google `name` claim; falls back to the part of the email before `@`. Values longer than 255 characters are cut to 255. Updated at each login |
| `created_at` | timestamptz | NOT NULL, default now() | First login |
| `last_login_at` | timestamptz | NOT NULL | Set at each successful login |

**Validation rules**
- A user is created only from a Google ID token with `email_verified == true` (FR-001).
- `email` is lowercased before it is written or compared.
- If the incoming email is already held by a user with a different `google_sub`, the login is
  rejected and nothing changes (R6).

## Entity: Role (`Role` enum in code)

Fixed values (FR-005), each with a display label:

| Value | Display label |
|---|---|
| `student` | Student |
| `project_lead` | Project Lead |

Roles are not stored in their own table (R5). The database enforces the allowed values with a
`CHECK` constraint on `role_assignments.role`.

## Entity: Role Assignment (`role_assignments`)

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `user_id` | integer | PK (part 1), FK → `users.id` ON DELETE CASCADE | |
| `role` | varchar(32) | PK (part 2), CHECK `role IN ('student','project_lead')` | The composite PK prevents duplicate roles |
| `granted_via` | varchar(16) | NOT NULL, CHECK `IN ('default','config_list','granted')` | How the role was obtained |
| `granted_by_user_id` | integer | NULL, FK → `users.id` ON DELETE SET NULL | Set only when `granted_via = 'granted'` |
| `granted_at` | timestamptz | NOT NULL, default now() | |

**Validation rules**
- `granted_by_user_id` must be set if and only if `granted_via = 'granted'` (CHECK constraint).
- Through the grant screen, only `project_lead` can be granted, and only by a user whose **session**
  holds `project_lead` (FR-010).
- No delete or revoke path exists in this feature (FR-010).

## Relationships

```text
users 1 ──< role_assignments >── (Role enum)
users 1 ──< role_assignments.granted_by_user_id   (who granted it, optional)
```

## Session data (signed cookie, not persisted in the database)

| Key | Type | Set when | Purpose |
|---|---|---|---|
| `user_id` | int | login | Identifies `users.id` |
| `display_name` | str | login | Shown on the landing page |
| `roles` | list[str] | login | Roles cached at login (FR-003); sorted and duplicate-free |
| `login_at` | int (UTC epoch s) | login | Enforces the fixed 7-day lifetime (FR-007) |

## State transitions

### Login (one transaction, research R7)

```text
Google callback ──► token valid & email_verified? ──no──► show error, no session
                           │yes
                           ▼
              user with google_sub exists? ──no──► create user + student(default)
                           │yes                          │
                           ▼                             ▼
                   update email/display_name ◄───────────┘
                           │  (email held by another sub? → abort, no session)
                           ▼
         email in PROJECT_LEAD_EMAILS and no project_lead? ──yes──► add project_lead(config_list)
                           │
                           ▼
                 load roles: none? ──yes──► deny login, no session
                           │no
                           ▼
           commit → set session {user_id, display_name, roles, login_at}
```

### Session lifecycle

```text
(none) ──login──► ACTIVE ──logout──► (none)
                    │
                    ├── now ≥ login_at + 7d ──► EXPIRED → cleared, redirect to login with "session expired"
                    └── roles empty / keys missing ──► INVALID → cleared, redirect to login
```

### Granting Project Lead (FR-010)

```text
Project Lead submits email ─► normalize ─► user exists? ──no──► "user must log in once first"
                                              │yes
                                              ▼
                                   already project_lead? ──yes──► "already has the role" (no change)
                                              │no
                                              ▼
                       insert project_lead(granted, granted_by=current user) → success message
                       (the grantee sees it after their next login)
```
