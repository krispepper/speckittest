# Data Model: Add Stories

**Feature**: `003-add-stories` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

Adds one table, `stories`, in a new Alembic revision `0003` that follows `0002`. No existing table
changes. See the [002 data model](../002-create-project/data-model.md) for `projects` and the
[001 data model](../001-user-login/data-model.md) for `users`.

## Entity: Story (`stories`)

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | integer | PK, autoincrement | Used in the story page URL |
| `project_id` | integer | NOT NULL, FK → `projects.id` ON DELETE RESTRICT | Exactly one project (FR-006; research R7) |
| `creator_user_id` | integer | NOT NULL, FK → `users.id` ON DELETE RESTRICT | Who created it (FR-006) |
| `title` | varchar(200) | NOT NULL, CHECK `title <> ''` | As typed, with outer spaces removed (FR-004) |
| `description` | varchar(5000) | NULL | NULL when left empty |
| `points` | smallint | NULL, CHECK in (1, 2, 3, 5, 8, 13, 21) | NULL means not estimated (FR-005) |
| `form_token` | uuid | NOT NULL | Identifies the form that created the story (research R2). Never shown on the story |
| `created_at` | timestamptz | NOT NULL, default now() | Used for "newest first" and the story page |

**Table constraints**

| Name | Rule | Requirement |
|---|---|---|
| `uq_stories_project_id` | UNIQUE (`project_id`, `form_token`) | FR-009 |
| `ck_stories_title_not_empty` | `title <> ''` | FR-004 |
| `ck_stories_points_allowed` | `points IN (1, 2, 3, 5, 8, 13, 21)` | FR-005 |

Names follow the project's naming convention in `app/extensions.py`. The unique constraint also
serves as the index for listing a project's stories (research R6).

## Validation rules

Checked in `story_service` before saving. All fields are checked, so several errors can be returned
together. Trimming removes spaces and blank lines at the start and end only; everything else is kept as
typed.

| Field | Clean-up | Rule | Error key |
|---|---|---|---|
| `title` | trim | not empty | `story_title_required` |
| `title` | trim | at most 200 characters | `story_title_too_long` |
| `description` | `\r\n` → `\n`, trim, empty → NULL | at most 5,000 characters | `story_description_too_long` |
| `points` | trim, empty → NULL | exactly one of the allowed numbers | `story_points_invalid` |

## Relationships

```text
projects 1 ──< stories.project_id         (every story is in exactly one project)
users    1 ──< stories.creator_user_id    (every story has exactly one creator)
```

## Service interface (`app/services/story_service.py`)

| Function | Returns |
|---|---|
| `create_story(user_id, project_id, form_token, title, description, points)` | `CreateResult(status, story_id, errors)` |
| `list_project_stories(project_id)` | the project's stories, newest first, without descriptions. The caller must already have checked project access |
| `get_project_story(user_id, project_id, story_id)` | the story with its creator and project, or `None` when it doesn't exist, is in another project, or the user can't see the project |

`form_token` is a UUID; the route turns the submitted text into one and answers `400` if it can't.

| `status` | Meaning |
|---|---|
| `CREATED` | Saved, or the same story was already saved from this form. `story_id` is set |
| `INVALID` | See `errors`, a map of field name to error key |
| `FORM_REUSED` | This form already created a different story. Nothing was saved |
| `NOT_FOUND` | The project doesn't exist or the user can't see it |
| `FAILED` | Database error, rolled back and logged |

## State flow: creating a story

```text
project visible to the user? ──no──► NOT_FOUND
          │yes
          ▼
clean and check every field ──problems──► INVALID (nothing saved)
          │ok
          ▼
form_token already used in this project? ──yes──► compare title, description and points
          │no                                          ├─same──────► CREATED (existing story)
          ▼                                            └─different─► FORM_REUSED
   insert and commit ──ok──► CREATED
          │error
          ▼
roll back; is it an integrity error and is the token now used?
          ├─yes─► compare, as above
          └─no──► FAILED (logged)
```

A story has no other states in this feature: it can't be edited, moved, estimated later or deleted.

## Migration

- **Upgrade**: create `stories` with the constraints above. It adds a table only, so existing data is
  unaffected. Run it before deploying the new code, because the project page reads this table.
- **Downgrade**: drop `stories`. This deletes all story data.
