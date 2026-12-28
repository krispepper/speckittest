# Data Model: Create Project

**Feature**: `002-create-project` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

Adds one table, `projects`, in a new Alembic revision `0002` that follows `0001`. No existing table
changes. The `users` table is defined in the
[001 data model](../001-user-login/data-model.md).

## Entity: Project (`projects`)

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | integer | PK, autoincrement | Used in the project page URL |
| `owner_user_id` | integer | NOT NULL, FK → `users.id` ON DELETE RESTRICT | The creator and only owner (FR-005; research R8) |
| `name` | varchar(100) | NOT NULL, CHECK `name <> ''` | As typed, with outer spaces removed (FR-003) |
| `name_key` | varchar(300) | NOT NULL | `name.casefold()`, used only to compare names (research R2). Never shown |
| `description` | varchar(1000) | NULL | NULL when left empty |
| `sprint_length_weeks` | smallint | NOT NULL, CHECK between 1 and 52 | Stored and displayed only (FR-014) |
| `created_at` | timestamptz | NOT NULL, default now() | Used for "newest first" and the project page |

**Table constraints**

| Name | Rule | Requirement |
|---|---|---|
| `uq_projects_owner_user_id` | UNIQUE (`owner_user_id`, `name_key`) | FR-004, FR-013 |
| `ck_projects_name_not_empty` | `name <> ''` | FR-003 |
| `ck_projects_sprint_length_range` | `sprint_length_weeks BETWEEN 1 AND 52` | FR-014 |

Names follow the project's naming convention in `app/extensions.py`. The unique constraint also
serves as the index for listing an owner's projects (research R9).

## Validation rules

Checked in `project_service` before saving (research R5). All fields are checked, so several errors
can be returned together.

| Field | Clean-up | Rule | Error key |
|---|---|---|---|
| `name` | trim | not empty | `project_name_required` |
| `name` | trim | at most 100 characters | `project_name_too_long` |
| `name` | trim, casefold | not already used by this owner | `project_name_taken` |
| `description` | `\r\n` → `\n`, trim, empty → NULL | at most 1,000 characters | `project_description_too_long` |
| `sprint_length_weeks` | trim | 1–4 ASCII digits, value 1–52 | `project_sprint_length_invalid` |

## Relationships

```text
users 1 ──< projects.owner_user_id      (every project has exactly one owner)
```

## Service interface (`app/services/project_service.py`)

| Function | Returns |
|---|---|
| `create_project(owner_id, name, description, sprint_length)` | `CreateResult(status, project_id, errors, existing_project_id)` |
| `list_owned_projects(user_id)` | the user's projects, newest first |
| `get_visible_project(user_id, project_id)` | the project with its owner, or `None` when it doesn't exist or the user can't see it |

`status` is `CREATED`, `INVALID` (see `errors`, a map of field name to error key) or `FAILED`.
`existing_project_id` is set only with `project_name_taken`.

## State flow: creating a project

```text
raw form values ─► clean and check every field ──problems──► INVALID (nothing saved)
                          │ok
                          ▼
         same owner + name_key exists? ──yes──► INVALID project_name_taken + existing_project_id
                          │no
                          ▼
                   insert and commit ──ok──► CREATED + project_id
                          │error
                          ▼
              roll back; is it an integrity error and does the name now exist?
                          ├─yes─► INVALID project_name_taken + existing_project_id
                          └─no──► FAILED (logged)
```

A project has no other states in this feature: it can't be edited, archived or deleted.

## Migration

- **Upgrade**: create `projects` with the constraints above. It adds a table only, so existing users,
  roles and sessions are unaffected. Run it before deploying the new code.
- **Downgrade**: drop `projects`. This deletes all project data.
