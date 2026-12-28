# Research: Add Stories

**Feature**: `003-add-stories` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

Decisions from [001](../001-user-login/research.md) and
[002](../002-create-project/research.md) still apply, including plain HTML forms checked in a service
(002 R5), CSRF tokens that last as long as the session (002 R4), and dates shown in UTC (002 R10).
This file covers only what is new. Items marked **Verified** were checked on 2026-12-28 with a small
test program on SQLite and Postgres 16.

## R1. Where the feature lives

- **Decision**: Add a `stories` Blueprint with the prefix `/projects/<project_id>/stories`, and a
  `story_service` module. The project page stays in the `projects` Blueprint, which calls
  `story_service` for the list.
- **Rationale**: Principle I asks for one Blueprint per feature domain, and the landing page already
  uses this pattern. Having the project in the address means every route checks project access first.
  Flask accepts the ID limit from 002 R6 in a Blueprint prefix, and IDs that are too large give `404`
  (**Verified**).
- **Alternatives considered**: `/stories/<id>` hides which project a story belongs to and needs a
  separate way to pass the project to the form. Adding the routes to `projects` mixes two domains.

## R2. Submitting the form twice (FR-009)

- **Problem**: In feature 002 the unique project name made a repeated submission harmless. Two stories
  may share a title, so nothing in a story's content tells a double-click from a second story.
- **Decision**: The form carries a random token (UUID) in a hidden field, created when it is opened and
  kept when it is shown again with errors. The story stores it in `form_token`, with a unique
  constraint on `(project_id, form_token)`. When a token has already been used:
  - **Same content**: treat it as a repeat. Create nothing and respond as if it had just succeeded.
  - **Different content**: create nothing yet. Show the form again with what was typed, a new token,
    and a message saying the first story was already added and how to add this one too.
- **Rationale**: Only a database constraint is safe when two requests arrive together. With eight
  simultaneous inserts on Postgres, exactly one succeeded (**Verified**). The second case matters when
  someone goes Back in the browser and edits the form to write another story: the old token comes with
  it, and reporting success would silently lose what they wrote.
- **Missing or malformed token**: `400`. The app's own form always includes one.
- **Alternatives considered**: Rejecting an identical story within a few seconds is a guess that can
  block a real story and still allows a race. Keeping used tokens in the session cookie fails when two
  requests carry the same cookie. Disabling the button needs JavaScript and is not a guarantee.

## R3. Who can view and create (FR-001, FR-002, FR-012)

- **Decision**: Every route and service function first calls 002's `get_visible_project`. If it returns
  nothing, the response is the standard `404`. No role is checked, so an owner who loses the Project
  Lead role can still add stories. A story is looked up by its ID **and** project ID in one query.
- **Rationale**: One rule in one place, so story access can't drift from project access. For now,
  the people who can see a project are exactly those who can add stories to it.
- **Later**: Developers on a project get both rights from that one function. Administrators are meant
  to *view* every project, but the spec doesn't let them create stories, so the feature that gives
  them access must add a separate creation check. A comment in the code will say so.

## R4. Points (FR-005)

- **Decision**: Store `points` as a nullable small integer with a CHECK that it is one of 1, 2, 3, 5,
  8, 13 or 21. The form uses a drop-down that starts on "Not estimated", which sends an empty value.
  The server accepts only an empty value or exactly one of those numbers as text.
- **Rationale**: NULL keeps "not estimated" separate from any number. The list lives in one constant
  used by the model, service and form; the migration has its own copy, as migrations must not change
  later. The CHECK rejects other values and allows NULL on both databases (**Verified**).
- **Alternatives considered**: A Postgres enum is harder to change. A lookup table is unnecessary for
  a fixed list.
- **Limit**: if someone bypasses the form with an unlisted value, the drop-down can't display it. The
  error is shown and the drop-down returns to "Not estimated".

## R5. Title and description

- **Decision**: As in 002 R5: trim the title and require 1–200 characters; for the description, convert
  `\r\n` to `\n`, trim, allow up to 5,000 characters, and store empty as NULL. Limits are shown as hint
  text, with no `maxlength`. Titles have no unique constraint.

## R6. The story list (FR-010)

- **Decision**: Order by `created_at` descending, then `id` descending, with no paging. Load only the
  ID, title and points for the list.
- **Rationale**: With 300 stories, full descriptions could add up to 1.5 million characters that the
  page never shows. The unique constraint starts with `project_id`, so it also serves as the index.
- **Alternatives considered**: Paging is not needed at the expected size.

## R7. Deleting a project or user

- **Decision**: `project_id` and `creator_user_id` are NOT NULL with `ON DELETE RESTRICT`.
- **Rationale**: The app deletes neither, so this only stops a manual database deletion from removing
  stories by accident, as 002 R8 does for projects. The feature that adds project deletion can choose
  what happens to stories.

## R8. Showing the creation date

- **Decision**: Move the `created_at_utc` property from `Project` into a small mixin used by both
  models.
- **Rationale**: Both pages need the same handling of SQLite and Postgres times. Moving five lines is
  better than copying them, and doesn't affect the database.

## R9. Dependencies

- **Decision**: None added. UUIDs come from Python's standard library and SQLAlchemy's `Uuid` type,
  which stores and returns them correctly on both databases (**Verified**).
