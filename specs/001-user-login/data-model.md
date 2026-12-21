# Data Model: User Login & Role Visibility

**Feature**: `001-user-login` | **Date**: 2026-12-14 (updated 2026-12-21) | **Plan**: [plan.md](./plan.md)

Persistence: PostgreSQL on Supabase, managed with Alembic migrations (see research R4). Unit tests
use SQLite with the same schema (see research R6 and R9).

## Entity: User (`users`)

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | integer | PK, autoincrement | Internal ID stored in the session |
| `google_sub` | varchar(255) | NOT NULL, UNIQUE | Permanent Google account ID (OIDC `sub`). **The identity key** (FR-002) |
| `email` | varchar(320) | NOT NULL, UNIQUE | Always stored in lowercase (R6). Updated at each login |
| `display_name` | varchar(255) | NOT NULL | From the Google `name` claim; falls back to the part of the email before `@`. Values longer than 255 characters are cut to 255. Updated at each login |
| `created_by_user_id` | integer | NULL, FK → `users.id` ON DELETE SET NULL | Who created the account. **NULL** when the user signed themselves up with Google, which is the only way to create a user in this feature |
| `created_at` | timestamptz | NOT NULL, default now() | When the account was created (first login) |
| `last_login_at` | timestamptz | NOT NULL | Set at each successful login |

**Validation rules**
- A user is created only from a Google ID token with `email_verified == true` (FR-001).
- `email` is lowercased before it is written or compared.
- If the incoming email is already held by a user with a different `google_sub`, the login is
  rejected and nothing changes (R6).

## Entity: Role (`roles`)

Roles are stored as data, not fixed in code (FR-005, research R5), so new roles can be added later
without a schema change.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `name` | varchar(32) | PK | Stable key, e.g. `dev`, `lead`, `admin`. Lowercase letters and underscores only (CHECK); never renamed once in use |
| `display_label` | varchar(64) | NOT NULL, UNIQUE | Text shown to users, e.g. "Developer", "Project Lead", "Administrator" |
| `created_by_user_id` | integer | NULL, FK → `users.id` ON DELETE SET NULL | Who created the role. **NULL** for the seeded rows |
| `created_at` | timestamptz | NOT NULL, default now() | When the role was created |

**Seed data** (inserted by the first migration, with `created_by_user_id` NULL):

| `name` | `display_label` |
|---|---|
| `dev` | Developer |
| `lead` | Project Lead |
| `admin` | Administrator |

**Validation rules**
- Application logic refers to only these three keys: `dev` (the default role, FR-004), `lead`
  (the grant screen and the configured Project Lead list, FR-009/FR-010) and `admin` (the
  configured Administrator list, FR-011). Code keeps them as key constants (`DEVELOPER`,
  `PROJECT_LEAD`, `ADMINISTRATOR`) and never hard-codes labels; labels always come from
  `display_label`.
- Adding, renaming or deleting roles through the app is out of scope for this feature.

## Entity: Role Assignment (`role_assignments`)

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `user_id` | integer | PK (part 1), FK → `users.id` ON DELETE CASCADE | |
| `role` | varchar(32) | PK (part 2), FK → `roles.name` ON DELETE RESTRICT | Only roles that exist in `roles` can be assigned, and a role in use can't be deleted. The composite PK prevents duplicate roles |
| `granted_via` | varchar(16) | NOT NULL, CHECK `IN ('default','lead_list','admin_list','granted')` | How the role was obtained: `default` = first login (FR-004); `lead_list` = configured Project Lead list (FR-009); `admin_list` = configured Administrator list (FR-011); `granted` = granted by a named Project Lead (FR-010) |
| `granted_by_user_id` | integer | NULL, FK → `users.id` ON DELETE SET NULL | Set only when `granted_via = 'granted'` |
| `granted_at` | timestamptz | NOT NULL, default now() | |

**Validation rules**
- `granted_by_user_id` must be set if and only if `granted_via = 'granted'` (CHECK constraint).
- The service layer pairs each source with one role: `default` → `dev`, `lead_list` → `lead`,
  `admin_list` → `admin`, `granted` → `lead`. This is not a database CHECK, because role keys are
  data (R5); unit tests cover it.
- Through the grant screen, only `lead` can be granted, and only by a user whose **session**
  holds `lead` (FR-010). `admin` is never granted in-app; it comes only from the configured
  Administrator list (FR-011).
- No delete or revoke path exists in this feature (FR-010).

## Relationships

```text
users 1 ──< role_assignments >── 1 roles
users 1 ──< role_assignments.granted_by_user_id   (who granted it, optional)
users 1 ──< roles.created_by_user_id              (who created the role, optional)
users 1 ──< users.created_by_user_id              (who created the account, optional; NULL for self sign-up)
```

## Session data (signed cookie, not persisted in the database)

| Key | Type | Set when | Purpose |
|---|---|---|---|
| `user_id` | int | login | Identifies `users.id` |
| `display_name` | str | login | Shown on the landing page |
| `roles` | list[str] | login | Role keys (`Role.name`) cached at login (FR-003); sorted and duplicate-free |
| `role_labels` | list[str] | login | The matching `Role.display_label` values, in the same order, cached so the landing page needs no extra query |
| `login_at` | int (UTC epoch s) | login | Enforces the fixed 7-day lifetime (FR-007) |

## State transitions

### Login (one transaction, research R7)

```text
Google callback ──► token valid & email_verified? ──no──► show error, no session
                           │yes
                           ▼
              user with google_sub exists? ──no──► create user (created_by NULL) + dev(default)
                           │yes                          │
                           ▼                             ▼
                   update email/display_name ◄───────────┘
                           │  (email held by another sub? → abort, no session)
                           ▼
         email in PROJECT_LEAD_EMAILS and no lead? ──yes──► add lead(lead_list)
                           │
                           ▼
         email in ADMIN_EMAILS and no admin? ──yes──► add admin(admin_list)
                           │   (both lists only add roles; nothing is ever removed here)
                           ▼
                 load roles: none? ──yes──► deny login, no session
                           │no
                           ▼
           commit → set session {user_id, display_name, roles, role_labels, login_at}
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
                                   already has lead? ──yes──► "already has the role" (no change)
                                              │no
                                              ▼
                       insert lead(granted, granted_by=current user) → success message
                       (the grantee sees it after their next login)
```
